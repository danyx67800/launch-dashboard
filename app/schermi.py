"""Schermi collegati: chi sono, che ruolo hanno, quanto sono in sincronia. Il ruolo lo decide l'URL e /control puo' cambiarlo."""
from __future__ import annotations

import asyncio
import json
import os
import re
import secrets
from pathlib import Path

RUOLI = ("live", "booster", "ship", "mission", "all", "telemetria")
PRESET = {"1": ["all"], "2": ["live", "telemetria"], "3": ["booster", "live", "ship"], "3m": ["booster", "live", "mission"]}
OPZIONI = {"overlay": True, "copri": True, "simulata": True, "auto": True}
ID = re.compile(r"[a-z0-9]{6,16}")


class Schermo:
    def __init__(self, ident, ruolo, numero):
        self.id, self.ruolo, self.numero = ident, ruolo, numero; self.coda: asyncio.Queue = asyncio.Queue(); self.misura = {}; self.agente = ""

    def pubblico(self):
        return {"id": self.id, "ruolo": self.ruolo, "numero": self.numero, "agente": self.agente, **self.misura}


class Schermi:
    def __init__(self, cartella: Path):
        self.file = Path(cartella) / "opzioni.json"; self.voci: dict[str, Schermo] = {}; self.opzioni = dict(OPZIONI); self.ultimi: dict[str, int] = {}
        try:
            self.opzioni |= {k: bool(v) for k, v in json.loads(self.file.read_text()).items() if k in OPZIONI}
        except (OSError, ValueError, AttributeError):
            pass

    def entra(self, ident, ruolo, agente="", voluto=0) -> Schermo:
        if not ID.fullmatch(ident or "") or ident in self.voci:          # scheda duplicata: stesso id, schermo diverso
            ident = secrets.token_hex(5)
        usati = {s.numero for s in self.voci.values()}; n = self.ultimi.get(ident) or (voluto if 0 < voluto < 1000 else 0)
        if ruolo == "control":
            n = 0
        elif not n or n in usati:
            n = next(i for i in range(1, 1000) if i not in usati)
        s = self.voci[ident] = Schermo(ident, ruolo if ruolo in RUOLI or ruolo == "control" else "live", n); s.agente = agente
        if n:
            self.ultimi[ident] = n                                        # chi si ricollega ritrova il suo numero
            while len(self.ultimi) > 200:
                self.ultimi.pop(next(iter(self.ultimi)))
        return s

    def esce(self, s):
        if self.voci.get(s.id) is s:
            del self.voci[s.id]

    def elenco(self):
        return sorted((s for s in self.voci.values() if s.ruolo != "control"), key=lambda s: s.numero)

    def assegna(self, ident, ruolo) -> bool:
        s = self.voci.get(ident)
        if not s or s.ruolo == "control" or ruolo not in RUOLI:
            return False
        s.ruolo = ruolo; s.coda.put_nowait(json.dumps({"tipo": "ruolo", "ruolo": ruolo})); return True

    def preset(self, nome):
        """Assegna i ruoli agli schermi in ordine di numero. Restituisce quelli rimasti senza schermo."""
        ruoli = PRESET[nome]; ci = self.elenco()
        for s, r in zip(ci, ruoli):
            self.assegna(s.id, r)
        return ruoli[len(ci):]

    def imposta(self, nuove: dict):
        self.opzioni |= {k: v for k, v in nuove.items() if k in OPZIONI and isinstance(v, bool)}
        t = self.file.with_suffix(".tmp"); t.write_text(json.dumps(self.opzioni)); os.replace(t, self.file)

    def pubblico(self):
        return {"schermi": [s.pubblico() for s in self.elenco()], "opzioni": self.opzioni}
