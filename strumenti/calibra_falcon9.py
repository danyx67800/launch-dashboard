"""Costruisce app/profili/falcon-9.json da fotogrammi del replay Falcon 9 "Amazon Leo LF-04".
Uso: python strumenti/calibra_falcon9.py fotogrammi.npz   (grigio 1280x720, chiavi = secondi di missione)
Quadranti e cifre sono gli stessi di Starship; cambiano parole, nomi degli stadi, motori e segni dell'orologio."""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parents[1]))
from app.lettore import Lettore, W, H, _da_b64

BASE = Path(__file__).parents[1] / "app/profili"
px = lambda x, y, w, h: [round(x / W, 5), round(y / H, 5), round(w / W, 5), round(h / H, 5)]
P = json.loads((BASE / "starship.json").read_text())
vecchi = P.pop("modelli")
P.update(id="falcon-9", nome="Falcon 9", origine="Falcon 9 Amazon Leo LF-04, replay X, 720p", motori={"booster": "falcon-9", "nave": "mvac"},
         nomi={"booster": "STAGE 1", "nave": "STAGE 2"}, limiti={"booster": {"velocita": 10000, "quota": 200, "gforza": 12}, "nave": {"velocita": 30000, "quota": 600, "gforza": 12}, "g": 9},
         assetto={"pila": [5, 20], "booster": [4.5, 14], "nave": [2, 8]}, hud="falcon-9")
P["zone"]["nome_sx"], P["zone"]["nome_dx"] = px(157.5, 701, 46, 10), px(1121.5, 701, 46, 10)
F = {float(k): v for k, v in np.load(sys.argv[1]).items()}
f = lambda t: F[min(F, key=lambda k: abs(k - t))]
L = Lettore(P)
L.cifre = {k: [_da_b64(x) for x in v] for k, v in vecchi["cifre"].items()}; L._prepara_cifre()
media = lambda ts, zona, posto=None: np.mean([L.zona(f(t), zona, posto) for t in ts], 0).round().astype(np.uint8)
centro = lambda ts, n: np.mean([L._taglia(f(t), *L.centri["dx_esterno"], n, n) for t in ts], 0).round().astype(np.uint8)
L.parole = {"SPEED": _da_b64(vecchi["parole"]["SPEED"]), "ALTITUDE": _da_b64(vecchi["parole"]["ALTITUDE"]), "PAYLOADS": _da_b64(vecchi["parole"]["PAYLOADS"]), "N": _da_b64(vecchi["parole"]["N"]),
            "globo": _da_b64(vecchi["parole"]["globo"]), "G-FORCE": media([30, 80, 100, 140], "etichetta", "dx_interno"),
            "STAGE 1": media([175, 250, 420, 470], "nome_sx"), "STAGE 2": media([175, 250, 420, 470], "nome_dx"),
            "motori:nave spento": centro([153.6, 154.4, 155.2, 156], 63), "motori:nave acceso": centro([160, 161, 162, 163], 63)}
med = lambda ts, d: np.mean([L.zona_segno(f(t), d) for t in ts], 0).round().astype(np.uint8)
L.segni = {"piu": med([60, 200, 300], "orologio_centro"), "meno": med([-45, -20, -12], "orologio_centro")}
P["modelli"] = L.modelli()
fuori = BASE / "falcon-9.json"
fuori.write_text(json.dumps(P, ensure_ascii=False, indent=1) + "\n"); print(fuori, fuori.stat().st_size, "byte")
