"""Profili di calibrazione: quelli dell'app sono di sola lettura, le modifiche dell'utente stanno nella cartella dati."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

BASE = Path(__file__).parent / "profili"
NOME = re.compile(r"[a-z0-9][a-z0-9-]{0,30}")
QUADRANTI = ("sx_esterno", "sx_interno", "dx_interno", "dx_esterno")
RIQUADRI = ("numero", "etichetta", "nord", "globo", "braccia", "nome_sx", "nome_dx", "orologio_centro", "orologio_angolo")
SCALARI = {"raggio": (.01, .12), "altezza_numero": (.008, .1), "altezza_orologio_centro": (.008, .12), "altezza_orologio_angolo": (.008, .12)}


def controlla_zone(z) -> dict:
    """Accetta solo le chiavi note, con numeri finiti e dentro il fotogramma."""
    if not isinstance(z, dict):
        raise ValueError("Zone mancanti")
    def num(v, lo, hi, nome):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise ValueError(f"Valore fuori limite in {nome}")
        return round(float(v), 5)
    fuori = {}
    for k in QUADRANTI:
        v = z.get(k)
        if not isinstance(v, list) or len(v) != 2:
            raise ValueError(f"Manca {k}")
        fuori[k] = [num(x, 0, 1, k) for x in v]
    for k in RIQUADRI:
        v = z.get(k)
        if not isinstance(v, list) or len(v) != 4:
            raise ValueError(f"Manca {k}")
        fuori[k] = [num(v[0], -.5, 1, k), num(v[1], -.5, 1, k), num(v[2], .004, .5, k), num(v[3], .004, .3, k)]
    for k, (lo, hi) in SCALARI.items():
        fuori[k] = num(z.get(k), lo, hi, k)
    if (v := z.get("compatta")) is not None:                # solo Falcon 9: velocita' e quota ai lati dell'orologio, in orbita
        if not isinstance(v, dict) or set(v) != {"velocita", "quota"} or any(not isinstance(p, list) or len(p) != 2 for p in v.values()):
            raise ValueError("Zona compatta non valida")
        fuori["compatta"] = {n: [num(x, 0, 1, "compatta") for x in v[n]] for n in ("velocita", "quota")}
        fuori["altezza_compatta"] = num(z.get("altezza_compatta"), .008, .1, "altezza_compatta")
    return fuori


class Profili:
    def __init__(self, cartella: Path):
        self.cartella = Path(cartella); self.cartella.mkdir(parents=True, exist_ok=True)

    def elenco(self):
        return [{"id": p.stem, "nome": json.loads(p.read_text())["nome"], "modificato": (self.cartella / p.name).exists()} for p in sorted(BASE.glob("*.json"))]

    def carica(self, nome: str, originale=False) -> dict:
        if not NOME.fullmatch(nome) or not (BASE / f"{nome}.json").is_file():
            raise KeyError(nome)
        p = self.cartella / f"{nome}.json"
        if not originale and p.is_file():
            try:
                d = json.loads(p.read_text()); controlla_zone(d["zone"]); return d
            except (ValueError, KeyError):
                pass                                    # file rovinato: si torna all'originale
        return json.loads((BASE / f"{nome}.json").read_text())

    def salva(self, nome: str, profilo: dict):
        self.carica(nome, True); p = self.cartella / f"{nome}.json"; t = p.with_suffix(".tmp")
        t.write_text(json.dumps(profilo, ensure_ascii=False, indent=1)); os.replace(t, p)

    def ripristina(self, nome: str):
        self.carica(nome, True); (self.cartella / f"{nome}.json").unlink(missing_ok=True)
