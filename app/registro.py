"""Telemetria salvata per ogni lancio: una riga JSON per campione, esportabile in JSON e CSV. Il video non si salva."""
from __future__ import annotations

import csv
import io
import json
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

NOME = re.compile(r"[a-z0-9][a-z0-9-]{0,80}")
COLONNE = ["T", "s", "origine", "affidabilita"] + [f"{k}_{n}" for k in ("booster", "nave") for n in ("velocita", "quota", "propellente", "motori_accesi", "angolo", "carico", "gforza", "braccio_sx", "braccio_dx", "preso")]


def nome_file(titolo: str, origine: str) -> str:
    chiave = re.sub(r"[^a-z0-9]+", "-", f"{titolo} {origine.rstrip('/').rsplit('/', 1)[-1].removesuffix('.m3u8')}".lower()).strip("-")
    return chiave[:80].strip("-") or "lancio"


class Registro:
    def __init__(self, cartella: Path):
        self.cartella = Path(cartella); self.cartella.mkdir(parents=True, exist_ok=True)
        self.file = None; self.nome = None; self.ultimo = None; self.blocco = threading.Lock()

    def apri(self, titolo, origine, profilo) -> dict[int, dict]:
        """Apre la registrazione e restituisce i punti gia' salvati, per disegnare subito i grafici."""
        from .sessione import punto
        with self.blocco:
            self._chiudi(); self.nome = nome_file(titolo, origine); p = self.cartella / f"{self.nome}.jsonl"
            nuovo = not p.exists(); self.file = p.open("a", encoding="utf-8"); self.ultimo = None
            if nuovo:
                self.file.write(json.dumps({"titolo": titolo, "origine": origine, "profilo": profilo, "creato": datetime.now(timezone.utc).isoformat(timespec="seconds")}, ensure_ascii=False) + "\n"); self.file.flush()
        serie = {}
        for c in [] if nuovo else self.leggi(self.nome)["campioni"]:
            if (q := punto(c)):
                serie[int(c["T"]) if c["T"] < 1500 else int(c["T"]) // 10 * 10] = q
        return serie

    def scrivi(self, c: dict):
        """Solo dati letti davvero. Fitto nella parte veloce del volo, uno al secondo altrove."""
        if c["origine"] != "WEBCAST" or c["T"] is None:
            return
        with self.blocco:
            if not self.file:
                return
            passo = .09 if -60 <= c["T"] <= 1200 else .99
            if self.ultimo is not None and 0 <= c["s"] - self.ultimo < passo:
                return
            self.ultimo = c["s"]; r = {"s": round(c["s"], 2), "T": round(c["T"], 2), "affidabilita": c["affidabilita"]}
            for k in ("booster", "nave"):
                d = c[k]; v = {}
                for n in ("velocita", "quota", "carico", "gforza"):  # solo se letto in questo istante, mai il valore tenuto in memoria
                    if d.get(n) is not None and d.get("eta_" + n, 9) < .15:
                        v[n] = d[n]
                if d.get("motori") and d.get("eta_motori", 9) < .15:
                    v["propellente"], v["motori_accesi"] = d["propellente"], sum(d["motori"])
                if d.get("angolo") is not None:
                    v["angolo"] = d["angolo"]
                if d.get("braccia") and d.get("eta_braccia", 9) < .15:
                    v["braccio_sx"], v["braccio_dx"], v["preso"] = d["braccia"][0], d["braccia"][1], int(d["braccia"][2])
                if v:
                    r[k] = v
            self.file.write(json.dumps(r, separators=(",", ":")) + "\n")

    def _chiudi(self):
        if self.file:
            self.file.close(); self.file = None

    def chiudi(self):
        with self.blocco:
            self._chiudi()

    def elenco(self):
        fuori = []
        for p in sorted(self.cartella.glob("*.jsonl"), key=lambda p: -p.stat().st_mtime):
            with p.open(encoding="utf-8") as f:
                try:
                    testa = json.loads(f.readline())
                except json.JSONDecodeError:
                    continue
            fuori.append({"id": p.stem, "byte": p.stat().st_size, **testa})
        return fuori

    def leggi(self, nome):
        if not NOME.fullmatch(nome) or not (p := self.cartella / f"{nome}.jsonl").is_file():
            return None
        with self.blocco:
            if self.file:
                self.file.flush()
        righe = p.read_text(encoding="utf-8").splitlines(); testa = json.loads(righe[0]); campioni = {}
        for x in righe[1:]:
            try:
                c = json.loads(x); campioni[round(c["s"], 1)] = c      # una rilettura dello stesso istante sostituisce la precedente
            except json.JSONDecodeError:
                continue                                               # riga interrotta da uno spegnimento
        return {**testa, "campioni": [campioni[k] for k in sorted(campioni)]}

    def riepilogo(self, nome):
        """Curve sfoltite e massimi. I massimi vengono da tutte le letture, non dai punti del grafico."""
        from .sessione import punto
        d = self.leggi(nome)
        if d is None:
            return None
        punti, massimi, zero = {}, {}, None
        for c in d.pop("campioni"):
            T = c["T"]; zero = c["s"] - T if zero is None or T <= 1200 else zero
            if (p := punto(c)):
                punti[int(T) if T < 1500 else int(T) // 10 * 10] = p
            for k in ("booster", "nave"):
                for n in ("velocita", "quota", "gforza"):
                    v = c.get(k, {}).get(n)
                    if v is not None and v > massimi.get(f"{k}_{n}", {"v": -1})["v"]:
                        massimi[f"{k}_{n}"] = {"v": v, "T": T}
        ordinati = [punti[t] for t in sorted(punti)]
        return {**d, "id": nome, "zero": zero, "massimi": massimi, "punti": ordinati, "da": ordinati[0]["T"] if ordinati else None, "a": ordinati[-1]["T"] if ordinati else None}

    def csv(self, nome):
        d = self.leggi(nome)
        if d is None:
            return None
        b = io.StringIO(); w = csv.writer(b); w.writerow(COLONNE)
        for c in d["campioni"]:
            w.writerow([c["T"], c["s"], "WEBCAST", c["affidabilita"]] + [c.get(k, {}).get(n, "") for k in ("booster", "nave") for n in ("velocita", "quota", "propellente", "motori_accesi", "angolo", "carico", "gforza", "braccio_sx", "braccio_dx", "preso")])
        return b.getvalue()
