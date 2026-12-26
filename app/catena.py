"""Dal flusso alle letture: segmenti -> ffmpeg -> fotogrammi grigi 1280x720 -> Lettore -> Interprete.

Gira in thread propri. Lavora poco piu' avanti della riproduzione (ANTICIPO), cosi' ogni campione e' pronto quando
il video arriva a quel punto. Nessuna shell: ffmpeg riceve una lista di argomenti fissi e i dati dallo standard input.
"""
from __future__ import annotations

import logging
import os
import queue
import shutil
import subprocess
import threading
import time
from collections import deque

import cv2
import numpy as np

from .interprete import Interprete
from .lettore import H, W, Lettore
from .sorgente import ErroreSorgente, Flusso, Segmento

log = logging.getLogger("dash.catena")
ANTICIPO = 14.0
FPS, FPS_RISPARMIO, PASSO = 10, 5, 2.0       # letture al secondo; ogni quanti secondi di flusso si controlla se il computer tiene il passo
FERMO = object()


def ffmpeg() -> str:
    if p := os.environ.get("FFMPEG") or shutil.which("ffmpeg"):
        return p
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


class Catena:
    def __init__(self, flusso: Flusso, altezza: int, da: float, profilo: dict, posizione, pubblica, errore):
        self.flusso, self.altezza, self.da = flusso, altezza, da
        self.posizione, self.pubblica, self.errore = posizione, pubblica, errore
        self.lettore, self.interprete = Lettore(profilo), Interprete(profilo)
        self.fine = threading.Event(); self.finito = False
        self.coda: queue.Queue = queue.Queue(maxsize=3)
        self.foto: deque = deque(maxlen=40)         # (s, jpeg) uno al secondo, per l'editor di calibrazione
        self.misure = {"fotogrammi": 0, "cpu_lettura": 0.0, "fino_a": da, "salti": 0}
        self.risparmio = getattr(flusso, "risparmio", False) or os.environ.get("RISPARMIO") == "si"; self.fps = FPS_RISPARMIO if self.risparmio else FPS
        self.metro = None                           # (istante, secondo di flusso) da cui si misura la velocita' di lettura
        self.proc = None
        self.thread = [threading.Thread(target=self._protetto, args=(f,), name=f"catena-{f.__name__}", daemon=True) for f in (self._scarica, self._decodifica)]

    def avvia(self):
        for t in self.thread:
            t.start()

    def ferma(self):
        """Non aspetta: un segmento lento non deve bloccare il salto. Cio' che arriva dopo ha un'epoca vecchia e viene ignorato."""
        self.fine.set()
        if self.proc:
            self.proc.kill()

    def _protetto(self, f):
        try:
            f()
        except ErroreSorgente as e:
            if not self.fine.is_set():
                self.errore(str(e))
        except Exception:
            if not self.fine.is_set():
                log.exception("catena interrotta"); self.errore("Lettura interrotta da un errore interno (vedi log)")
        finally:
            if f == self._scarica:
                self._metti(FERMO)

    def _metti(self, x):
        while not self.fine.is_set():
            try:
                self.coda.put(x, timeout=.3); return
            except queue.Full:
                pass

    # ---- 1: segmenti in ordine -------------------------------------------------------------------
    def _scarica(self):
        ultimo, errori = None, 0
        while not self.fine.is_set():
            q = self.flusso.aggiorna(self.altezza)
            nuovi = [s for s in list(q.segmenti) if (s.numero > ultimo if ultimo is not None else s.inizio + s.durata > self.da)]
            for s in nuovi:
                while s.inizio > self.posizione() + ANTICIPO and not self.fine.is_set():
                    self.fine.wait(.1)
                if self.fine.is_set():
                    return
                try:
                    dati = self.flusso.scarica(s); errori = 0
                except ErroreSorgente:
                    errori += 1
                    if errori > 5:
                        raise
                    self.misure["salti"] += 1; ultimo = s.numero; continue
                buco = ultimo is not None and s.numero != ultimo + 1
                ultimo = s.numero
                self._metti((s, dati, s.salto or buco))
            if q.finita and (not q.segmenti or ultimo == q.segmenti[-1].numero or not nuovi):
                return
            self.fine.wait(1.0)

    # ---- 2: decodifica e lettura -----------------------------------------------------------------
    def _apri(self):
        # solo la luminosita': basta per leggere e pesa un terzo
        return subprocess.Popen([ffmpeg(), "-hide_banner", "-loglevel", "error", "-threads", "1", *(["-skip_loop_filter", "all"] if self.risparmio else []), "-f", "mpegts", "-i", "pipe:0", "-map", "0:v:0", "-an",
                                 "-vf", f"fps={self.fps},scale={W}:{H}:flags=area", "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1"],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)

    def _decodifica(self):
        cv2.setNumThreads(1)
        resto = None
        while not self.fine.is_set():
            primo = resto or self._prossimo()
            if primo is FERMO or primo is None:
                break
            resto = self._tratto(primo)
            if resto is None:
                break
            if resto[2]:
                self.interprete.taglio()
        for c in self.interprete.svuota():
            self.pubblica(c)
        self.finito = True

    def _prossimo(self):
        while not self.fine.is_set():
            try:
                return self.coda.get(timeout=.3)
            except queue.Empty:
                pass
        return None

    def _tratto(self, primo):
        """Un processo ffmpeg per ogni tratto continuo. Restituisce il segmento che apre il tratto successivo."""
        p = self.proc = self._apri(); inizio = primo[0].inizio; fps = self.fps; self.metro = None; esito = {"resto": None}

        def alimenta():
            voce = primo
            try:
                while voce not in (None, FERMO):
                    p.stdin.write(voce[1]); p.stdin.flush()
                    voce = self._prossimo()
                    if voce not in (None, FERMO) and (voce[2] or self.fps != fps):
                        esito["resto"] = voce; break
            except (BrokenPipeError, ValueError):
                pass
            finally:
                try:
                    p.stdin.close()
                except OSError:
                    pass
        t = threading.Thread(target=alimenta, name="catena-alimenta", daemon=True); t.start()
        n, peso = 0, W * H
        try:
            while not self.fine.is_set():
                b = p.stdout.read(peso)
                if len(b) < peso:
                    break
                self._fotogramma(inizio + n / fps, np.frombuffer(b, np.uint8).reshape(H, W)); n += 1
        finally:
            p.kill(); p.wait(); t.join(timeout=2)
        if n == 0 and not self.fine.is_set():
            raise ErroreSorgente("ffmpeg non riesce a decodificare il flusso")
        return esito["resto"]

    def _passo(self, s):
        """Se ci sono segmenti gia' scaricati in coda ma la lettura non corre piu' del video, il computer e' lento: si dimezza il lavoro."""
        ora = time.monotonic()
        if self.risparmio or self.coda.empty() or self.metro is None:
            self.metro = (ora, s)
        elif s - self.metro[1] >= PASSO:
            if ora - self.metro[0] > .8 * (s - self.metro[1]):
                log.warning("computer lento: letture ridotte a %d al secondo", FPS_RISPARMIO)
                self.risparmio = self.flusso.risparmio = True; self.fps = FPS_RISPARMIO        # vale dal prossimo segmento
            self.metro = (ora, s)

    def _fotogramma(self, s, f):
        self._passo(s); t = time.thread_time()
        r = self.lettore.leggi(f, ritagli=round(s * self.fps) % 3 == 0)
        for c in self.interprete.aggiungi(s, r):
            self.pubblica(c)
        self.misure["fotogrammi"] += 1; self.misure["fino_a"] = s
        if not self.foto or s - self.foto[-1][0] >= 1:
            self.foto.append((s, cv2.imencode(".jpg", f, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tobytes()))
        self.misure["cpu_lettura"] += time.thread_time() - t
