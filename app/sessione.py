"""Stato unico della visione: quale flusso, a che punto e' la riproduzione, quali campioni. Gli schermi lo copiano."""
from __future__ import annotations

import asyncio
import json
import threading
import time
from collections import deque

from . import sorgente
from .catena import Catena
from .indice import Indice

MEMORIA = 90.0            # secondi di campioni tenuti dietro la riproduzione
PRONTI = 3.0              # quanto deve essere avanti la lettura prima di partire



def punto(c: dict) -> dict | None:
    """Un punto per i grafici, con i soli numeri letti in quell'istante."""
    p = {"T": round(c["T"], 1)}
    for k, a in (("booster", "b"), ("nave", "n")):
        d = c.get(k) or {}
        for n, x in (("velocita", "v"), ("quota", "q")):
            if d.get(n) is not None and d.get("eta_" + n, 0) < .5:
                p[a + x] = d[n]
    return p if len(p) > 1 else None


class Sessione:
    def __init__(self, registro):
        self.registro = registro; self.flusso = self.catena = None; self.profilo = None
        self.blocco = threading.RLock(); self.campioni: deque = deque(); self.schermi: set[asyncio.Queue] = set(); self.loop = None
        self.base, self.base_ora, self.corre, self.attende = 0.0, time.monotonic(), False, False
        self.scarto = 0.0; self.messaggio = None; self.altezza_video = 0; self.epoca = 0; self.creata = None; self.poi_corre = True
        self.indice = None; self.zero = None; self.finita = False; self.origine = None; self.lancio = None; self.serie: dict[int, dict] = {}
        self._conta = threading.Lock(); self._da_sommare = 0.0; self._ultimo_vai = 0; self._zero_mandato = 0.0

    # ---- tempo -----------------------------------------------------------------------------------
    def posizione(self) -> float:
        p = self.base + (time.monotonic() - self.base_ora if self.corre else 0.0); f = self.flusso
        if f and (q := f.qualita[self.altezza]).finita and q.segmenti:             # un replay finisce: il tempo non va oltre
            p = min(p, q.segmenti[-1].inizio + q.segmenti[-1].durata)
        return p

    @property
    def va(self) -> bool:
        """Se la riproduzione corre, o correra' appena la lettura e' pronta."""
        return self.poi_corre if self.attende else self.corre

    def _segna(self, pos, corre):
        self.base, self.base_ora, self.corre = pos, time.monotonic(), corre

    # ---- comandi (bloccanti: vanno chiamati in un thread) ----------------------------------------
    def apri(self, url: str, profilo: dict, da: float | None = None, lettura: int = 720):
        flusso = sorgente.apri(url)
        with self.blocco:
            self._smonta(); self.flusso, self.profilo = flusso, profilo; self.origine = url
            self.altezza = flusso.scegli(lettura); q = flusso.aggiorna(self.altezza)
            if not q.segmenti:
                raise sorgente.ErroreSorgente("Il flusso non ha ancora segmenti video")
            self.finita = q.finita; fondo = q.segmenti[-1].inizio + q.segmenti[-1].durata
            if da is None:
                da = 0.0 if q.finita else max(0.0, fondo - 18)
            self.serie = self.registro.apri(flusso.titolo, url, profilo["id"])
            if q.finita:
                self.indice = Indice(flusso, self.altezza, profilo, self._manda_stato)
            self._parti(min(max(0.0, da), max(0.0, fondo - 4)))
            if self.indice:
                self.indice.avvia()

    def vai(self, pos: float, turno: int | None = None):
        with self.blocco:
            if not self.flusso or (turno is not None and turno != self._ultimo_vai):   # e' gia' arrivata una richiesta piu' nuova
                return
            q = self.flusso.qualita[self.altezza]; ultimo = q.segmenti[-1]
            pos = min(max(0.0, pos), max(0.0, ultimo.inizio + ultimo.durata - (4 if q.finita else 15)))
            # se i campioni ci sono gia' basta spostarsi, altrimenti si riparte da li'
            if self.campioni and self.campioni[0]["s"] + .5 <= pos <= self.campioni[-1]["s"] - PRONTI:
                self._segna(pos, self.va); self.attende = False; self._manda_stato()
            else:
                self._parti(pos, self.va)          # se era in pausa resta in pausa, sul punto nuovo

    def prenota_vai(self) -> int:
        with self._conta:
            self._ultimo_vai += 1; self._da_sommare = 0.0; return self._ultimo_vai

    def prenota_salto(self, di: float):
        """I clic ravvicinati si sommano: il primo comando che arriva al suo turno li fa tutti insieme."""
        with self._conta:
            self._da_sommare += di

    def salta(self):
        with self.blocco:
            with self._conta:
                di, self._da_sommare = self._da_sommare, 0.0
            if di:
                self.vai(self.posizione() + di)

    def pausa(self, si: bool):
        with self.blocco:
            if self.flusso and self.attende:
                self.poi_corre = not si; self._manda_stato()
            elif self.flusso:
                self._segna(self.posizione(), not si); self._manda_stato()

    def correggi(self, scarto: float):
        self.scarto = max(-10.0, min(10.0, scarto)); self._manda_stato()

    def usa_profilo(self, profilo):
        with self.blocco:
            self.profilo = profilo
            if self.catena:
                foto = self.catena.foto; self._parti(self.posizione(), self.va)
                self.catena.foto.extend(foto)              # stesso video: i fotogrammi per la calibrazione restano

    def chiudi(self):
        with self.blocco:
            self._smonta(); self.flusso = None; self.messaggio = None; self._manda_stato()

    def _parti(self, pos, corre=True):
        self.epoca += 1; e = self.epoca
        if self.catena:
            self.catena.ferma()
        self.campioni.clear(); self.messaggio = None
        self._segna(pos, False); self.attende, self.poi_corre = True, corre; self.creata = time.monotonic()
        self.catena = Catena(self.flusso, self.altezza, max(0.0, pos - 1), self.profilo, self.posizione,
                             lambda c: self._campione(e, c), lambda m: self._errore(e, m))
        self.catena.avvia(); self._manda_stato()

    def _smonta(self):
        self.epoca += 1
        if self.catena:
            self.catena.ferma(); self.catena = None
        if self.indice:
            self.indice.ferma(); self.indice = None
        self.zero = None; self.serie = {}; self.lancio = None
        self.campioni.clear(); self.registro.chiudi(); self._segna(0.0, False); self.attende = False

    # ---- dal lettore -----------------------------------------------------------------------------
    def _campione(self, epoca, c):
        # niente self.blocco qui: chi comanda lo tiene mentre aspetta che la catena finisca
        if epoca != self.epoca:
            return
        self.registro.scrivi(c); self.campioni.append(c); pos = self.posizione(); self._aggancia(c)
        if c["origine"] == "WEBCAST" and c["T"] is not None and abs(c["T"]) < 1e6 and (p := punto(c)):
            self.serie[int(c["T"]) if c["T"] < 1500 else int(c["T"]) // 10 * 10] = p
        while self.campioni and self.campioni[0]["s"] < pos - MEMORIA:
            self.campioni.popleft()
        self._a_tutti({"tipo": "campione", "epoca": epoca, "c": c})
        if self.attende and c["s"] >= self.base + PRONTI:
            self.attende = False; self._segna(self.base, self.poi_corre); self._manda_stato()

    def _aggancia(self, c):
        """Il T-0 letto di continuo corregge la mappa del flusso. In un replay il conto fermo prima del lancio non conta."""
        if c["T"] is None or c["eta_T"] is None or c["eta_T"] > .3:
            return
        cambiato = False
        if self.indice:
            cambiato = c["T"] > 0 and self.indice.corregge(c["s"], c["T"])
        elif self.zero is None or abs(c["s"] - c["T"] - self.zero) > .6:
            self.zero = round(c["s"] - c["T"], 2); cambiato = True
        if cambiato and time.monotonic() - self._zero_mandato > 2:
            self._zero_mandato = time.monotonic(); self._manda_stato()

    def _errore(self, epoca, m):
        if epoca == self.epoca:
            self.messaggio = m; self.attende = False; self._segna(self.posizione(), False); self._manda_stato()

    # ---- schermi ---------------------------------------------------------------------------------
    def stato(self) -> dict:
        f = self.flusso; o = {"tipo": "stato", "epoca": self.epoca, "ora": time.monotonic() * 1000, "aperta": bool(f), "scarto": self.scarto, "messaggio": self.messaggio}
        if f:
            q = f.qualita[self.altezza]
            o |= {"titolo": f.titolo, "origine": f.origine, "diretta": not q.finita, "qualita": [h for h in f.qualita if h <= 1080] or list(f.qualita), "lettura": self.altezza,
                  "durata": round(q.segmenti[-1].inizio + q.segmenti[-1].durata, 1) if q.segmenti else 0, "pos": round(self.posizione(), 4), "corre": self.corre, "attende": self.attende, "va": self.va,
                  "profilo": self.profilo["id"], "hud": self.profilo["hud"], "registro": self.registro.nome, "url": self.origine, "lancio": self.lancio, "solo_orologio": bool(self.profilo.get("solo_orologio")),
                  "cerca_t0": bool(self.indice and self.indice.cercando), "tratti": self.indice.tratti if self.indice else [{"da": 0, "a": None, "zero": self.zero}]}
        return o

    def _manda_stato(self):
        self._a_tutti(self.stato())

    def _a_tutti(self, m: dict):
        if not self.loop or not self.schermi:
            return
        t = json.dumps(m, separators=(",", ":"))
        self.loop.call_soon_threadsafe(self._distribuisci, t)

    def _distribuisci(self, t):
        for q in list(self.schermi):
            if q.qsize() > 600:                 # schermo bloccato: si riallinea da capo con lo stato completo
                while not q.empty():
                    q.get_nowait()
                q.put_nowait(None); continue        # la chiusura fa ricollegare lo schermo, che riparte da uno stato pulito
            q.put_nowait(t)

    def punti(self):
        """Curve per i grafici: solo letture vere, un punto al secondo in volo."""
        return [self.serie[k] for k in sorted(list(self.serie))]

    def completo(self) -> str:
        return json.dumps({**self.stato(), "campioni": list(self.campioni)}, separators=(",", ":"))

    def misure(self):
        c = self.catena
        if not c:
            return {}
        n = max(1, c.misure["fotogrammi"])
        return {"fotogrammi": c.misure["fotogrammi"], "al_secondo": c.fps, "lettura_ms": round(c.misure["cpu_lettura"] / n * 1000, 2), "anticipo_s": round(c.misure["fino_a"] - self.posizione(), 1), "segmenti_persi": c.misure["salti"],
                "scarti": {k: {a: q.scarti for a, q in s.n.items()} for k, s in c.interprete.stadi.items()}, "letture": c.interprete.conti}
