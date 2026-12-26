"""Launch Dashboard: interfaccia, stato unico via WebSocket, proxy HLS, calibrazione e telemetria salvata."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

import cv2
import numpy as np
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .indice import Miniature
from .lanci import Lanci, vettore
from .lettore import POSTI, H, Lettore
from .profili import Profili, controlla_zone
from .registro import Registro
from .schermi import PRESET, RUOLI, Schermi
from .sessione import Sessione
from . import sorgente
from .sorgente import ErroreSorgente

DATI = Path(os.environ.get("DATI", Path(__file__).parents[1] / "dati"))
FINESTRA = 3600.0                                     # quanta riproduzione entra in una playlist
registro, profili = Registro(DATI / "telemetria"), Profili(DATI / "profili")
sessione = Sessione(registro)
schermi, lanci, miniature = Schermi(DATI), Lanci(DATI), Miniature()
log = logging.getLogger("server")
chiusi: set[str] = set()                              # webcast chiusi a mano: non si riaprono da soli
PRIMA, DOPO = 40 * 60, 90 * 60                        # quando provare ad aprire da solo il webcast, se non se ne conosce l'inizio


def ora_del_webcast(p, ora) -> bool:
    da = p["net"] - PRIMA if not p.get("inizio_webcast") else min(p["inizio_webcast"], p["net"] - 300) - 60
    return p["precisione"] in ("SEC", "MIN") and da < ora < p["net"] + DOPO
serratura = asyncio.Lock()                            # un comando alla volta


@asynccontextmanager
async def vita(_):
    sessione.loop = asyncio.get_running_loop(); compiti = [asyncio.create_task(f()) for f in ((segui_lanci, avvisa_control) if LANCI_ATTIVI else (avvisa_control,))]
    yield
    for c in compiti:
        c.cancel()
    await asyncio.gather(*compiti, return_exceptions=True)
    await run_in_threadpool(sessione.chiudi)

LANCI_ATTIVI = os.environ.get("LANCI", "si") != "no"


async def segui_lanci():
    """Tiene fresco il calendario e apre il webcast quando comincia, se lo schermo e' libero."""
    prova_da = 0.0
    while True:
        try:
            if lanci.scaduto():
                await run_in_threadpool(lanci.aggiorna); sessione._a_tutti({"tipo": "lanci", **lanci.pubblico()})
            p = lanci.prossimo(); ora = time.time()
            if p and p["webcast"] and p["webcast"] not in chiusi and schermi.opzioni["auto"] and sessione.flusso is None and ora_del_webcast(p, ora) and ora >= prova_da:
                prova_da = ora + 45
                await comanda(apri_flusso, p["webcast"], p["vettore"])
        except HTTPException:
            pass                                          # il webcast non e' ancora cominciato: si riprova
        except Exception:
            log.exception("calendario dei lanci")
        await asyncio.sleep(10)


async def avvisa_control():
    """Le misure degli schermi cambiano di continuo: a /control bastano una volta al secondo."""
    prima = finita = None
    while True:
        await asyncio.sleep(1)
        if serratura.locked():                            # apertura in corso: lo stato non e' ancora coerente
            continue
        f = sessione.flusso; ora = f and f.qualita[sessione.altezza].finita
        if ora != finita and f:
            sessione._manda_stato()                       # la diretta e' appena diventata un replay
        finita = ora
        c = [s for s in list(schermi.voci.values()) if s.ruolo == "control"]
        if c and (t := json.dumps({"tipo": "schermi", **schermi.pubblico()})) != prima:
            prima = t
            for s in c:
                s.coda.put_nowait(t)
        elif not c:
            prima = None


def apri_flusso(url, profilo=None, da=None):
    l = lanci.da_url(url); nome = profilo or (l and l["vettore"])
    if not nome:                                          # dal titolo del webcast; il Falcon 9 e' il caso piu' comune
        t = sorgente.apri(url).titolo.lower(); nome = "falcon-heavy" if "falcon heavy" in t else "starship" if "starship" in t else "falcon-9"
    sessione.apri(url, profili.carica(nome), da); sessione.lancio = l; sessione._manda_stato()


app = FastAPI(title="Launch Dashboard", lifespan=vita, docs_url=None, redoc_url=None, openapi_url=None)


def stessa_origine(h) -> bool:
    """Un'altra pagina aperta nel browser non deve poter comandare l'app."""
    o = h.get("origin")
    return not o or urlsplit(o).netloc == h.get("host")


@app.middleware("http")
async def protezioni(r: Request, avanti):
    if r.method not in ("GET", "HEAD") and not stessa_origine(r.headers):
        return JSONResponse({"detail": "Richiesta da un'altra origine"}, 403)
    x = await avanti(r)
    x.headers["X-Content-Type-Options"] = "nosniff"
    if r.url.path.startswith(f"/v/{IMPRONTA}/") and x.status_code in (200, 304):
        x.headers["Cache-Control"] = "private, max-age=31536000, immutable"     # l'indirizzo cambia a ogni versione
    elif x.headers.get("content-type", "").startswith("text/html"):
        x.headers["Cache-Control"] = "no-store"             # tornando indietro o riaprendo una scheda il browser non chiede conferma: la pagina non deve restare in memoria
    elif not r.url.path.startswith("/hls/"):
        x.headers["Cache-Control"] = "no-cache"
    return x


async def comanda(f, *a, **k):
    async with serratura:
        try:
            return await run_in_threadpool(f, *a, **k)
        except ErroreSorgente as e:
            raise HTTPException(400, str(e))


def profilo_o_404(nome, originale=False):
    try:
        return profili.carica(nome, originale)
    except KeyError:
        raise HTTPException(404, "Profilo sconosciuto")


# ---- comandi --------------------------------------------------------------------------------------
class Apri(BaseModel):
    url: str = Field(max_length=2000)
    profilo: str | None = None
    da: float | None = Field(None, ge=0, le=1e6)


class Numero(BaseModel):
    valore: float = Field(ge=-1e6, le=1e6)


class Si(BaseModel):
    si: bool


@app.post("/api/apri")
async def apri(x: Apri):
    if x.profilo:
        profilo_o_404(x.profilo)
    chiusi.discard(x.url); await comanda(apri_flusso, x.url, x.profilo, x.da)
    return sessione.stato()


@app.post("/api/vai")
async def vai(x: Numero):
    n = sessione.prenota_vai(); await comanda(sessione.vai, x.valore, n); return {"pos": sessione.posizione()}


@app.post("/api/salta")
async def salta(x: Numero):
    sessione.prenota_salto(x.valore); await comanda(sessione.salta); return {"pos": sessione.posizione()}


@app.post("/api/pausa")
async def pausa(x: Si):
    await comanda(sessione.pausa, x.si); return {"ok": True}


@app.post("/api/scarto")
async def scarto(x: Numero):
    await comanda(sessione.correggi, x.valore); return {"scarto": sessione.scarto}


@app.post("/api/chiudi")
async def chiudi():
    if sessione.origine:
        chiusi.add(sessione.origine)
    await comanda(sessione.chiudi); return {"ok": True}


@app.get("/api/misure")
def misure():
    return sessione.misure()


@app.get("/api/serie")
def serie():
    return {"registro": sessione.registro.nome, "punti": sessione.punti()}


@app.get("/api/anteprima")
def anteprima(s: float):
    f = sessione.flusso
    try:
        j = miniature.prendi(f, s) if f else None
    except ErroreSorgente:
        j = None
    if not j:
        raise HTTPException(404, "Nessuna anteprima")
    return Response(j, media_type="image/jpeg")


# ---- schermi --------------------------------------------------------------------------------------
class Ruolo(BaseModel):
    ruolo: str = Field(max_length=12)


@app.get("/api/schermi")
def elenco_schermi():
    return schermi.pubblico()


@app.post("/api/schermi/{ident}")
async def cambia_ruolo(ident: str, x: Ruolo):
    if x.ruolo not in RUOLI:
        raise HTTPException(422, "Ruolo sconosciuto")
    if not schermi.assegna(ident, x.ruolo):
        raise HTTPException(404, "Schermo non collegato")
    return schermi.pubblico()


@app.post("/api/preset/{nome}")
async def preset(nome: str):
    if nome not in PRESET:
        raise HTTPException(404, "Preset sconosciuto")
    mancano = schermi.preset(nome); return {**schermi.pubblico(), "mancano": mancano}


@app.post("/api/identifica")
async def identifica():
    sessione._a_tutti({"tipo": "identifica"}); return {"ok": True}


@app.post("/api/opzioni")
async def opzioni(x: dict[str, bool]):
    schermi.imposta(x); sessione._a_tutti({"tipo": "opzioni", "opzioni": schermi.opzioni}); return schermi.opzioni


@app.get("/api/lanci")
def elenco_lanci():
    return lanci.pubblico()


@app.get("/salute")
def salute():
    return {"ok": True}


# ---- stato in tempo reale -------------------------------------------------------------------------
@app.websocket("/ws")
async def ws(w: WebSocket, ruolo: str = "live", id: str = "", numero: int = 0, pagine: str = ""):
    if not stessa_origine(w.headers):
        await w.close(1008); return
    await w.accept()
    io = schermi.entra(id, ruolo, agente(w.headers.get("user-agent", "")), numero); q = io.coda
    benvenuto = {"tipo": "benvenuto", "id": io.id, "numero": io.numero, "ruolo": io.ruolo, "pagine": IMPRONTA}
    if not pagine and da_ricaricare(id or f"{ruolo} {io.agente}"):
        q.put_nowait(json.dumps(benvenuto | {"pagine": "precedente"}))
    for m in (benvenuto, {"tipo": "opzioni", "opzioni": schermi.opzioni}, {"tipo": "lanci", **lanci.pubblico()}):
        q.put_nowait(json.dumps(m))
    q.put_nowait(sessione.completo()); sessione.schermi.add(q)

    async def invia():
        while True:
            t = await q.get()
            if t is None:
                return
            await w.send_text(t)

    async def ricevi():
        while True:
            m = json.loads(await w.receive_text())
            if isinstance(m, dict) and isinstance(m.get("ping"), (int, float)):      # per stimare lo scarto tra gli orologi
                await w.send_text(json.dumps({"tipo": "pong", "ping": m["ping"], "ora": time.monotonic() * 1000}))
            if isinstance(m, dict) and isinstance(m.get("misura"), dict):
                io.misura = {k: v for k in ("sfasamento", "largo", "alto", "pieno", "video") if isinstance(v := m["misura"].get(k), (int, float, bool, type(None)))}
    compiti = [asyncio.create_task(invia()), asyncio.create_task(ricevi())]
    try:
        await asyncio.wait(compiti, return_when=asyncio.FIRST_COMPLETED)
    finally:
        sessione.schermi.discard(q); schermi.esce(io)
        for c in compiti:
            c.cancel()
        await asyncio.gather(*compiti, return_exceptions=True)


sollecitate: dict[str, float] = {}


def da_ricaricare(chi: str) -> bool:
    """Le pagine fino alla 1.0.2 non dicono la loro versione e, riprese dalla memoria del browser, non sanno di essere vecchie.
    Si ricaricano se vedono cambiare l'impronta del server: gliene arrivano due diverse. Al massimo una volta al minuto, per non girare a vuoto."""
    ora = time.monotonic()
    for k in [k for k, t in sollecitate.items() if ora - t > 60]:
        del sollecitate[k]
    if chi in sollecitate:
        return False
    sollecitate[chi] = ora; return True


def agente(u: str) -> str:
    """Nome breve del dispositivo, per riconoscere gli schermi in /control."""
    b = next((n for k, n in (("Edg/", "Edge"), ("SamsungBrowser", "Samsung"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"), ("Safari/", "Safari")) if k in u), "Browser")
    s = next((n for k, n in (("iPad", "iPad"), ("iPhone", "iPhone"), ("Android", "Android"), ("Tizen", "TV Samsung"), ("Web0S", "TV LG"), ("Windows", "Windows"), ("Macintosh", "Mac"), ("Linux", "Linux")) if k in u), "")
    return f"{b} su {s}" if s else b


# ---- video ----------------------------------------------------------------------------------------
def _qualita(h):
    f = sessione.flusso
    if not f or h not in f.qualita:
        raise HTTPException(404, "Non trovato")
    return f


@app.get("/hls/{h}/index.m3u8")
async def playlist(h: int, da: float = 0):
    """Playlist riscritta: ogni segmento porta come data l'istante nel flusso, cosi' il player sa sempre a che punto e'."""
    f = _qualita(h)
    try:
        q = await run_in_threadpool(f.aggiorna, h)
    except ErroreSorgente as e:
        raise HTTPException(502, str(e))
    voci = [s for s in list(q.segmenti) if da < s.inizio + s.durata and s.inizio < da + FINESTRA]
    if not voci:
        raise HTTPException(404, "Nessun segmento in questo punto")
    riga = ["#EXTM3U", "#EXT-X-VERSION:6", f"#EXT-X-TARGETDURATION:{int(max(s.durata for s in voci)) + 1}", f"#EXT-X-MEDIA-SEQUENCE:{voci[0].numero}", "#EXT-X-INDEPENDENT-SEGMENTS"]
    if q.finita:
        riga.append("#EXT-X-PLAYLIST-TYPE:VOD")
    for s in voci:
        if s.salto and s is not voci[0]:
            riga.append("#EXT-X-DISCONTINUITY")
        ms = round(s.inizio * 1000); g, r = divmod(ms, 86400000)
        riga += [f"#EXT-X-PROGRAM-DATE-TIME:1970-01-{g + 1:02d}T{r // 3600000:02d}:{r // 60000 % 60:02d}:{r // 1000 % 60:02d}.{r % 1000:03d}Z", f"#EXTINF:{s.durata:.3f},", f"{s.numero}.ts"]
    if q.finita:
        riga.append("#EXT-X-ENDLIST")
    return Response("\n".join(riga) + "\n", media_type="application/vnd.apple.mpegurl", headers={"Cache-Control": "no-store"})


@app.get("/hls/{h}/{numero}.ts")
async def segmento(h: int, numero: int):
    f = _qualita(h); s = f.qualita[h].da_numero.get(numero)
    if not s:
        raise HTTPException(404, "Non trovato")
    try:
        dati = await run_in_threadpool(f.scarica, s)
    except ErroreSorgente as e:
        raise HTTPException(502, str(e))
    return Response(dati, media_type="video/mp2t", headers={"Cache-Control": "private, max-age=600"})


# ---- calibrazione ---------------------------------------------------------------------------------
class Zone(BaseModel):
    s: float
    zone: dict


class Impara(Zone):
    posto: str = Field(max_length=20)
    testo: str = Field(max_length=10, pattern=r"^[0-9.:]+$")


def _pubblico(p):
    return {k: v for k, v in p.items() if k != "modelli"} | {"cifre": {k: len(v) for k, v in p.get("modelli", {}).get("cifre", {}).items()}}


def _foto(s=None):
    c = sessione.catena
    if not c or not c.foto:
        raise HTTPException(409, "Apri prima un flusso: serve un fotogramma")
    foto = list(c.foto); s = sessione.posizione() if s is None else s
    return min(foto, key=lambda f: abs(f[0] - s))


def _lettore(nome, zone):
    p = profilo_o_404(nome)
    try:
        return p | {"zone": controlla_zone(zone)}
    except ValueError as e:
        raise HTTPException(422, str(e))


def _immagine(s):
    s, j = _foto(s); return s, cv2.imdecode(np.frombuffer(j, np.uint8), cv2.IMREAD_GRAYSCALE)


@app.get("/api/calibrazione")
def calibrazioni():
    return profili.elenco()


@app.get("/api/calibrazione/{nome}")
def calibrazione(nome: str):
    return _pubblico(profilo_o_404(nome))


@app.get("/api/fotogramma")
def fotogramma(s: float | None = None):
    s, j = _foto(s)
    return Response(j, media_type="image/jpeg", headers={"X-Istante": f"{s:.3f}"})


@app.post("/api/calibrazione/{nome}/prova")
def prova(nome: str, x: Zone):
    L = Lettore(_lettore(nome, x.zone)); s, f = _immagine(x.s); r = L.leggi(f, ritagli=False)
    for p in POSTI:
        r["posti"][p]["voti"] = {k: round(v, 2) for k, v in L.vista(f, p)[2].items()}
    return {"s": s, **r}


@app.post("/api/calibrazione/{nome}/impara")
async def impara(nome: str, x: Impara):
    p = _lettore(nome, x.zone); L = Lettore(p); _, f = _immagine(x.s)
    if x.posto in POSTI:
        b, alt = L.zona(f, "numero", x.posto), p["zone"]["altezza_numero"] * H
    elif x.posto in ("orologio_centro", "orologio_angolo"):
        b, alt = L.zona(f, x.posto, margine=3), p["zone"]["altezza_" + x.posto] * H
    else:
        raise HTTPException(422, "Posto sconosciuto")
    try:
        n = L.impara_numero(b, alt, x.testo)
    except ValueError as e:
        raise HTTPException(422, str(e))
    p["modelli"] = L.modelli(accorpa=False); await _applica(nome, p)
    return {"imparate": n}


@app.put("/api/calibrazione/{nome}")
async def salva(nome: str, x: Zone):
    p = _lettore(nome, x.zone); await _applica(nome, p); return _pubblico(p)


@app.delete("/api/calibrazione/{nome}")
async def ripristina(nome: str):
    profilo_o_404(nome); profili.ripristina(nome); p = profilo_o_404(nome)
    if sessione.profilo and sessione.profilo["id"] == nome:
        await comanda(sessione.usa_profilo, p)
    return _pubblico(p)


async def _applica(nome, p):
    await run_in_threadpool(profili.salva, nome, p)
    if sessione.profilo and sessione.profilo["id"] == nome:
        await comanda(sessione.usa_profilo, p)


# ---- telemetria salvata ---------------------------------------------------------------------------
@app.get("/api/telemetria")
def telemetrie():
    return registro.elenco()


@app.get("/api/telemetria/{nome}.csv")
def telemetria_csv(nome: str):
    t = registro.csv(nome)
    if t is None:
        raise HTTPException(404, "Non trovata")
    return PlainTextResponse(t, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{nome}.csv"'})


@app.get("/api/telemetria/{nome}.json")
def telemetria_json(nome: str):
    d = registro.leggi(nome)
    if d is None:
        raise HTTPException(404, "Non trovata")
    return JSONResponse(d, headers={"Content-Disposition": f'attachment; filename="{nome}.json"'})


@app.get("/api/riepilogo/{nome}")
def riepilogo(nome: str):
    d = registro.riepilogo(nome)
    if d is None:
        raise HTTPException(404, "Non trovata")
    return d


@app.get("/")
def inizio():
    return RedirectResponse("/control")


PAGINE = Path(__file__).parent / "web"
IMPRONTA = hashlib.sha256(b"".join(f.read_bytes() for f in sorted(PAGINE.rglob("*")) if f.is_file())).hexdigest()[:12]      # se cambia, gli schermi aperti si ricaricano


def _pagina(nome):
    """La pagina con la versione nell'indirizzo dei suoi file: moduli e stili arrivano sempre tutti dalla stessa versione."""
    t = (PAGINE / nome).read_text(); v = f"v/{IMPRONTA}/"
    t = re.sub(r'((?:src|href)=")(js/|[\w-]+\.css")', rf"\g<1>{v}\2", t).replace("'./js/", f"'./{v}js/").replace("<html ", f'<html data-pagine="{IMPRONTA}" ', 1)
    return lambda: HTMLResponse(t)


for _r in RUOLI:
    app.get(f"/{_r}")(_pagina("schermo.html"))
app.get("/control")(_pagina("control.html"))
app.get("/riepilogo")(_pagina("riepilogo.html"))


for _f in PAGINE.glob("*.html"):
    app.get(f"/{_f.name}")(_pagina(_f.name))


app.mount(f"/v/{IMPRONTA}", StaticFiles(directory=PAGINE))
app.mount("/", StaticFiles(directory=PAGINE, html=True))
