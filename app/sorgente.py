"""Sorgente video. E' l'unico modulo che sa come si arriva al flusso: se X cambia, si cambia solo questo file.

Contratto usato dal resto dell'app:
    apri(url)                -> Flusso   (URL di un broadcast X oppure di una playlist HLS incollata a mano)
    Flusso.aggiorna()        -> rilegge la playlist (serve per le dirette)
    Flusso.segmenti          -> lista di Segmento in ordine, con l'istante di inizio nel flusso
    Flusso.scarica(segmento) -> bytes MPEG-TS
"""
from __future__ import annotations

import logging
import re
import threading
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urljoin, urlsplit

import httpx

BROADCAST = re.compile(r"https://(?:www\.)?(?:x|twitter)\.com/i/broadcasts/[A-Za-z0-9]{8,20}/?")
HOST_FLUSSO = re.compile(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.video\.pscp\.tv")
MAX_PLAYLIST, MAX_SEGMENTO = 20 << 20, 60 << 20

MUTO = logging.getLogger("dash.yt_dlp"); MUTO.setLevel(logging.CRITICAL)      # gli errori arrivano gia' come ErroreSorgente


class ErroreSorgente(Exception):
    """Errore da mostrare all'utente cosi' com'e'."""


@dataclass(frozen=True)
class Segmento:
    numero: int      # media sequence: resta stabile anche quando una diretta scorre
    inizio: float    # secondi dall'inizio del flusso
    durata: float
    url: str
    orario: float | None = None   # PROGRAM-DATE-TIME in secondi epoch
    salto: bool = False           # EXT-X-DISCONTINUITY prima di questo segmento


def controlla_flusso(url: str) -> str:
    """Solo https verso il CDN previsto, senza porta ne' credenziali. Vale per ogni indirizzo, anche quelli letti dalle playlist."""
    try:
        u = urlsplit(url)
        ok = u.scheme == "https" and u.port is None and not u.username and not u.password and HOST_FLUSSO.fullmatch(u.hostname or "")
    except ValueError:
        ok = False
    if not ok:
        raise ErroreSorgente("Indirizzo non ammesso: accetto solo x.com/i/broadcasts/... oppure una playlist HLS su *.video.pscp.tv")
    return url


def tipo(url: str) -> str:
    if BROADCAST.fullmatch(url):
        return "x"
    controlla_flusso(url)
    if not urlsplit(url).path.endswith(".m3u8"):
        raise ErroreSorgente("L'indirizzo del flusso deve finire con .m3u8")
    return "hls"


def leggi_playlist(testo: str, base: str) -> tuple[list[tuple[int, str]], list[Segmento], bool]:
    """Restituisce (varianti [(altezza, url)], segmenti con inizio relativo al primo, finita)."""
    if not testo.lstrip().startswith("#EXTM3U"):
        raise ErroreSorgente("La risposta non e' una playlist HLS")
    varianti, segmenti = [], []
    numero, inizio, durata, orario, salto, altezza = 0, 0.0, None, None, False, None
    for riga in map(str.strip, testo.splitlines()):
        if not riga:
            continue
        if riga.startswith("#EXT-X-STREAM-INF:"):
            m = re.search(r"RESOLUTION=\d+x(\d+)", riga)
            altezza = int(m[1]) if m else 0
        elif riga.startswith("#EXT-X-MEDIA-SEQUENCE:"):
            numero = int(riga.split(":", 1)[1])
        elif riga.startswith("#EXT-X-PROGRAM-DATE-TIME:"):
            try:
                orario = datetime.fromisoformat(riga.split(":", 1)[1].replace("Z", "+00:00")).timestamp()
            except ValueError:
                orario = None
        elif riga == "#EXT-X-DISCONTINUITY":
            salto = True
        elif riga.startswith("#EXTINF:"):
            durata = float(riga[8:].split(",", 1)[0])
        elif not riga.startswith("#"):
            url = controlla_flusso(urljoin(base, riga))
            if altezza is not None:
                varianti.append((altezza, url)); altezza = None
            elif durata is not None:
                segmenti.append(Segmento(numero, inizio, durata, url, orario, salto))
                numero += 1; inizio += durata
                orario = orario + durata if orario is not None else None
                durata, salto = None, False
    return varianti, segmenti, "#EXT-X-ENDLIST" in testo


def _estrai_x(url: str) -> dict:
    from yt_dlp import YoutubeDL
    try:
        with YoutubeDL({"quiet": True, "no_warnings": True, "logger": MUTO, "cachedir": False, "socket_timeout": 15, "retries": 2}) as y:
            return y.extract_info(url, download=False)
    except Exception as e:  # yt-dlp solleva molti tipi diversi
        if m := re.search(r"scheduled to start(?: at \d{4}-(\d\d)-(\d\d) (\d\d:\d\d)(?::\d\d)?(?: ([A-Z]{2,5}))?)?", str(e)):
            raise ErroreSorgente("Il webcast non è ancora cominciato" + (f": X lo indica per il {m[2]}/{m[1]} alle {m[3]}{' ' + m[4] if m[4] else ''}." if m[1] else ".")) from e
        raise ErroreSorgente(f"X non ha dato il flusso ({str(e).splitlines()[0][:160]}). Puoi incollare a mano l'URL .m3u8.") from e


@dataclass
class Qualita:
    altezza: int
    url: str
    segmenti: list[Segmento] = field(default_factory=list)
    finita: bool = False
    da_numero: dict[int, Segmento] = field(default_factory=dict)


class Flusso:
    def __init__(self, titolo: str, origine: str, qualita: dict[int, str], client: httpx.Client):
        self.titolo, self.origine, self.http = titolo, origine, client
        self.qualita = {h: Qualita(h, controlla_flusso(u)) for h, u in sorted(qualita.items())}
        self._blocco = threading.Lock()

    def scegli(self, altezza: int) -> int:
        """La qualita' piu' alta che non supera quella chiesta (o la piu' bassa disponibile)."""
        sotto = [h for h in self.qualita if h <= altezza]
        return max(sotto) if sotto else min(self.qualita)

    def aggiorna(self, altezza: int) -> Qualita:
        q = self.qualita[altezza]
        if q.finita:
            return q
        _, nuovi, finita = leggi_playlist(self._prendi(q.url, MAX_PLAYLIST).decode("utf-8", "replace"), q.url)
        with self._blocco:
            # una diretta mostra solo una finestra: l'istante di inizio si aggancia ai segmenti gia' noti
            scarto = 0.0
            for s in nuovi:
                if s.numero in q.da_numero:
                    scarto = q.da_numero[s.numero].inizio - s.inizio
                    break
            else:
                if q.segmenti and nuovi:
                    u = q.segmenti[-1]
                    buco = nuovi[0].numero - u.numero - 1
                    scarto = u.inizio + u.durata * (1 + max(0, buco)) - nuovi[0].inizio
            for s in nuovi:
                if s.numero not in q.da_numero:
                    s = Segmento(s.numero, s.inizio + scarto, s.durata, s.url, s.orario, s.salto)
                    q.da_numero[s.numero] = s; q.segmenti.append(s)
            q.finita = finita
        return q

    def scarica(self, s: Segmento) -> bytes:
        return self._prendi(s.url, MAX_SEGMENTO)

    def _prendi(self, url: str, massimo: int) -> bytes:
        controlla_flusso(url)
        ultimo = None
        for _ in range(3):
            try:
                with self.http.stream("GET", url) as r:
                    if r.status_code != 200:
                        ultimo = f"il CDN ha risposto {r.status_code}"
                        if r.status_code in (403, 404, 410):
                            break
                        continue
                    pezzi, n = [], 0
                    for b in r.iter_bytes():
                        n += len(b)
                        if n > massimo:
                            raise ErroreSorgente("Risposta troppo grande dal CDN")
                        pezzi.append(b)
                    return b"".join(pezzi)
            except httpx.HTTPError as e:
                ultimo = type(e).__name__
        raise ErroreSorgente(f"Flusso non raggiungibile: {ultimo}")


def nuovo_client(**k) -> httpx.Client:
    # niente redirect: un rimando potrebbe portare fuori dai domini previsti
    return httpx.Client(timeout=20, follow_redirects=False, limits=httpx.Limits(max_connections=6), **k)


def apri(url: str, client: httpx.Client | None = None, estrattore=_estrai_x) -> Flusso:
    url = url.strip()
    t = tipo(url)
    client = client or nuovo_client()
    if t == "x":
        d = estrattore(url)
        q = {int(f["height"]): f["url"] for f in d.get("formats") or [] if f.get("height") and f.get("url")}
        if not q:
            raise ErroreSorgente("X non ha restituito nessuna qualita' video")
        return Flusso(d.get("title") or "Broadcast", url, q, client)
    prova = Flusso("Flusso HLS", url, {0: url}, client)
    varianti, _, _ = leggi_playlist(prova._prendi(url, MAX_PLAYLIST).decode("utf-8", "replace"), url)
    return Flusso("Flusso HLS", url, {h: u for h, u in varianti if h} or {0: url}, client)
