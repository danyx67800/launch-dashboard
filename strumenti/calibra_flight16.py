"""Costruisce app/profili/starship.json da fotogrammi del replay di Starship Flight 16.
Uso: python strumenti/calibra_flight16.py fotogrammi.npz   (grigio 1280x720, chiavi = secondi di missione)
Le parole e le cifre da imparare sono scritte qui a mano, dopo averle guardate."""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parents[1]))
from app.lettore import Lettore, W, H

px = lambda x, y, w, h: [round(x / W, 5), round(y / H, 5), round(w / W, 5), round(h / H, 5)]
P = {
    "id": "starship", "nome": "Starship", "versione": 1, "origine": "Starship Flight 16, replay X, 720p",
    "zone": {
        "sx_esterno": [.0810, .9173], "sx_interno": [.1666, .9173], "dx_interno": [.8334, .9173], "dx_esterno": [.9187, .9173], "raggio": .0345,
        "numero": px(0, -1.8, 79, 25), "altezza_numero": round(18.2 / H, 5),
        "etichetta": px(0, -21, 56, 11), "nord": px(-21.5, -21.5, 9, 10), "globo": px(0, 0, 17, 17), "braccia": px(0, 21, 26, 13),
        "nome_sx": px(158, 701, 74, 10), "nome_dx": px(1121.5, 701, 54, 10),
        "orologio_centro": px(653.6, 658.3, 138, 24), "altezza_orologio_centro": round(21.7 / H, 5),
        "orologio_angolo": px(103, 60.3, 102, 19), "altezza_orologio_angolo": round(16.4 / H, 5),
    },
    "motori": {"booster": "super-heavy", "nave": "starship"},
    "nomi": {"booster": "SUPER HEAVY", "nave": "STARSHIP"},
    "limiti": {"booster": {"velocita": 9000, "quota": 200}, "nave": {"velocita": 30000, "quota": 400}, "g": 9},
    "assetto": {"pila": [5, 14], "booster": [4.5, 9], "nave": [3.8, 5.7]},   # allungamento atteso della sagoma
    "hud": "starship",
}
F = {float(k): v for k, v in np.load(sys.argv[1]).items()}
f = lambda t: F[min(F, key=lambda k: abs(k - t))]
L = Lettore(P); alt = P["zone"]["altezza_numero"] * H
for t, posto, testo in [(24, "dx_interno", "361"), (80, "dx_interno", "2204"), (130, "dx_interno", "5481"), (130, "dx_esterno", "47.5"), (200, "sx_interno", "87.8"), (260, "sx_esterno", "2183"), (300, "dx_interno", "10315"), (420, "sx_esterno", "18593"), (500, "sx_interno", "164"), (530, "sx_esterno", "26492"), (530, "sx_interno", "169")]:
    L.impara_numero(L.zona(f(t), "numero", posto), alt, testo)
media = lambda ts, zona, posto=None: np.mean([L.zona(f(t), zona, posto) for t in ts], 0).round().astype(np.uint8)
def stretta(a, largo):
    n = a.shape[1]; k = (n - largo) // 2
    return a[:, k:n - k]
L.parole = {
    "SPEED": stretta(media([60, 80, 200, 260], "etichetta", "dx_interno"), 36), "ALTITUDE": stretta(media([60, 80, 100], "etichetta", "dx_esterno"), 52),
    "PAYLOADS": media([2090, 2300], "etichetta", "sx_interno"), "N": media([60, 188], "nord", "sx_interno"),
    "globo": media([500, 530, 2090, 2300], "globo", "dx_esterno"), "braccia": media([347, 360, 384, 390], "braccia", "sx_interno"),
    "SUPER HEAVY": media([200, 260, 360], "nome_sx"), "STARSHIP": media([200, 260, 360], "nome_dx"),
}
med = lambda ts, d: np.mean([L.zona_segno(f(t), d) for t in ts], 0).round().astype(np.uint8)
L.segni = {"piu": med([60, 200, 300], "orologio_centro"), "meno": med([-55, -35], "orologio_angolo")}
P["modelli"] = L.modelli()
fuori = Path(__file__).parents[1] / "app/profili/starship.json"
fuori.write_text(json.dumps(P, ensure_ascii=False, indent=1) + "\n"); print(fuori, fuori.stat().st_size, "byte; cifre", {k: len(v) for k, v in L.cifre.items()})
