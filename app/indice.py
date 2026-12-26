"""Mappa di un flusso gia' trasmesso: dove cade T-0 in ogni tratto continuo, e miniature per la barra del tempo.

Legge un solo fotogramma in alcuni punti. Un T-0 vale solo se almeno due punti lontani danno lo stesso risultato:
cosi' un orologio fermo (T- 12:00:00) o una lettura sbagliata non bastano.
"""
from __future__ import annotations

import subprocess
import threading
from bisect import bisect_right
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np

from .catena import ffmpeg
from .lettore import H, W, Lettore
from .sorgente import ErroreSorgente

MASSIMO_TRATTI = 6


def fotogramma(dati: bytes, w: int, h: int, colore=False) -> np.ndarray | None:
    """Primo fotogramma di un segmento."""
    try:
        r = subprocess.run([ffmpeg(), "-hide_banner", "-loglevel", "error", "-threads", "1", "-f", "mpegts", "-i", "pipe:0", "-map", "0:v:0", "-frames:v", "1", "-vf", f"scale={w}:{h}:flags=area",
                            "-pix_fmt", "bgr24" if colore else "gray", "-f", "rawvideo", "pipe:1"], input=dati, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15).stdout
    except subprocess.TimeoutExpired:
        return None
    n = w * h * (3 if colore else 1)
    return np.frombuffer(r[:n], np.uint8).reshape((h, w, 3) if colore else (h, w)) if len(r) >= n else None


def segmento_a(q, s):
    i = bisect_right(q.segmenti, s, key=lambda x: x.inizio) - 1
    return q.segmenti[max(0, i)] if q.segmenti else None


def concorda(letture: list[tuple[float, float]]) -> float | None:
    """Il T-0 su cui sono d'accordo piu' punti distanti. Le letture in volo contano piu' di quelle del conto, che puo' fermarsi."""
    migliore, voto = None, 0
    for s, t in letture:
        z = s - t; vicini = [(a, b) for a, b in letture if abs(a - b - z) < 2.5]
        if len(vicini) < 2 or max(a for a, _ in vicini) - min(a for a, _ in vicini) < 20:
            continue
        v = len(vicini) + 3 * sum(b > 0 for _, b in vicini)
        if v > voto:
            migliore, voto = min(a - b for a, b in vicini), v
    return migliore


class Indice:
    def __init__(self, flusso, altezza, profilo, avvisa):
        self.flusso, self.altezza, self.avvisa = flusso, altezza, avvisa; self.lettore = Lettore(profilo); self.fine = threading.Event()
        q = flusso.qualita[altezza]; self.fondo = q.segmenti[-1].inizio + q.segmenti[-1].durata
        tagli = [0.0] + [s.inizio for s in q.segmenti[1:] if s.salto]; tagli.append(self.fondo)
        lunghi = [(a, b) for a, b in zip(tagli, tagli[1:]) if b - a > 60]
        self.tratti = [{"da": round(a, 2), "a": round(b, 2), "zero": None} for a, b in sorted(sorted(lunghi, key=lambda x: x[0] - x[1])[:MASSIMO_TRATTI])]
        self.cercando = True; self.thread = threading.Thread(target=self._cerca, name="indice", daemon=True)

    def avvia(self):
        self.thread.start()

    def ferma(self):
        self.fine.set()

    def _leggi(self, s):
        if self.fine.is_set():
            return None
        try:
            seg = segmento_a(self.flusso.qualita[self.altezza], s); f = fotogramma(self.flusso.scarica(seg), W, H)
        except ErroreSorgente:
            return None
        for dove in ("orologio_centro", "orologio_angolo"):
            t, _ = self.lettore.orologio(f, dove) if f is not None else (None, 0)
            if t is not None:
                return seg.inizio, t
        return None

    def _cerca(self):
        try:
            for tr in self.tratti:
                durata = min(tr["a"] - tr["da"], 4 * 3600); passo = max(20.0, min(300.0, durata / 14)); punti = [tr["da"] + passo * (i + .5) for i in range(int(durata / passo))]
                letture = []
                # prima larghi, poi in mezzo: di solito bastano pochi punti
                with ThreadPoolExecutor(3, thread_name_prefix="indice") as p:
                    ordine = punti[1::4] + punti[3::4] + punti[::2]
                    for i in range(0, len(ordine), 6):
                        letture += [x for x in p.map(self._leggi, ordine[i:i + 6]) if x]; z = concorda(letture)
                        if self.fine.is_set():
                            return
                        if z is not None and sum(t > 0 for _, t in letture) >= 2:
                            break
                tr["zero"] = None if z is None else round(z, 2); self.avvisa()
        finally:
            self.cercando = False
            if not self.fine.is_set():
                self.avvisa()

    def corregge(self, s, T):
        """La lettura continua e' piu' precisa: aggiorna il tratto in cui ci si trova."""
        for tr in self.tratti:
            if tr["da"] <= s < tr["a"] and (tr["zero"] is None or abs(s - T - tr["zero"]) > .6):
                tr["zero"] = round(s - T, 2); return True
        return False


class Miniature:
    """Fotogrammi piccoli, dalla qualita' piu' bassa, tenuti in memoria."""

    def __init__(self):
        self.pronte: OrderedDict = OrderedDict(); self.posti = threading.Semaphore(2); self.di = None

    def prendi(self, flusso, s) -> bytes | None:
        if self.di is not flusso:
            self.pronte.clear(); self.di = flusso
        h = min(flusso.qualita); q = flusso.qualita[h]
        if not q.segmenti or (not q.finita and s > q.segmenti[-1].inizio):
            q = flusso.aggiorna(h)
        seg = segmento_a(q, s)
        if seg is None:
            return None
        if seg.numero in self.pronte:
            self.pronte.move_to_end(seg.numero); return self.pronte[seg.numero]
        with self.posti:
            f = fotogramma(flusso.scarica(seg), 288, 162, True)
        if f is None:
            return None
        j = cv2.imencode(".jpg", f, [cv2.IMWRITE_JPEG_QUALITY, 74])[1].tobytes(); self.pronte[seg.numero] = j
        while len(self.pronte) > 300:
            self.pronte.popitem(last=False)
        return j
