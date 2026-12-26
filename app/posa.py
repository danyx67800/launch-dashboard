"""Direzione della nave nel quadrante dell'assetto.

L'icona del webcast e' un modello 3D: puo' essere in ombra, su un fondo chiaro o vista di scorcio. Si confrontano i contorni con quelli di una
nave geometrica disegnata qui (corpo, ali, lato d'acciaio e lato di piastrelle), in tutte le direzioni. Nessuna immagine del webcast nel programma.
Unita': pixel di un fotogramma largo 1280, dal centro del quadrante."""
import math
from functools import lru_cache

import cv2
import numpy as np

LATO = 101                                               # ritaglio quadrato intorno al centro
U, V = np.arange(-38, 38.1, 1.3), np.arange(-18, 18.1, 1.3)   # griglia nel riferimento della nave: u verso la punta, v di traverso
PASSO = 4                                                # gradi tra una direzione e l'altra
SCORCI, ROLLII = range(-75, 76, 15), range(0, 360, 30)   # inclinazione verso chi guarda; lato d'acciaio
FORMA = dict(L=64.75, R=6.175, naso=.22, coda=.26, apertura_coda=.863, muso=(.78, .86), apertura_muso=.1, centro=.51, punta=.925, scuro=.25, esp=1.115)
_uu, _vv = (a.ravel() for a in np.meshgrid(U, V, indexing="ij"))
_A = np.radians(np.arange(0, 360, PASSO)); _S, _C = np.sin(_A)[:, None], np.cos(_A)[:, None]
_MX = (LATO // 2 + _S * _uu + _C * _vv).astype(np.float32); _MY = (LATO // 2 - _C * _uu + _S * _vv).astype(np.float32)


def disegna(phi, rho, sc=3):
    """La nave con la punta in alto, a due toni: acciaio 1, piastrelle 'scuro', fondo 0. sc = campioni per pixel."""
    q = FORMA; L, R = q["L"], q["R"]; alto, largo = 84 * sc + 1, 44 * sc + 1; m = np.zeros((alto, largo), np.float32); c, s = math.cos(phi), math.sin(phi)
    punto = lambda u, v: (round((v + 22) * sc * 8), round((42 - u) * sc * 8))
    raggio = lambda z: np.where(z < 1 - q["naso"], 1., np.clip(1 - ((z - 1 + q["naso"]) / q["naso"]) ** 2, 0, 1) ** q["esp"]) * R
    ali = []
    for lato in (1, -1):
        fv, fn = -lato * math.sin(rho), lato * math.cos(rho)
        for z0, z1, d in ((0, q["coda"], q["apertura_coda"]), (*q["muso"], q["apertura_muso"])):
            bordo = [(z0, R * .8), (z0, R * (1 + d)), (z0 + (z1 - z0) * .45, R * (1 + d)), (z1, R * .9)]
            ali.append((fn, np.array([punto((z - q["centro"]) * L * c - e * fn * s, e * fv) for z, e in bordo], np.int32)))
    tono = 1. if math.sin(rho) > 0 else q["scuro"]
    for fn, a in ali:
        if fn <= 0:
            cv2.fillPoly(m, [a], tono, shift=3)
    for z in np.linspace(0, 1, int(L * sc * 1.2)):
        r = float(raggio(z)); cv2.ellipse(m, punto((z - q["centro"]) * L * c, 0), (max(1, int(r * sc * 8)), max(1, int(r * abs(s) * sc * 8))), 0, 0, 360, q["scuro"], -1, shift=3)
    z, a = np.meshgrid(np.linspace(0, q["punta"], int(L * sc * 1.6)), np.radians(np.arange(-89, 90, 3)), indexing="ij"); r = raggio(z); ok = np.sin(a + rho) > 0
    y = np.round((42 - (z - q["centro"]) * L * c + r * np.cos(a) * s) * sc).astype(int)[ok]; x = np.round((r * np.sin(a) + 22) * sc).astype(int)[ok]
    acciaio = np.zeros((alto, largo), np.uint8); acciaio[y.clip(0, alto - 1), x.clip(0, largo - 1)] = 255
    m[cv2.morphologyEx(acciaio, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)) > 0] = 1
    for fn, a in ali:
        if fn > 0:
            cv2.fillPoly(m, [a], tono, shift=3)
    return m


@lru_cache(1)
def _modelli():
    uu, vv = np.meshgrid(U, V, indexing="ij"); mx, my = ((vv + 22) * 3).astype(np.float32), ((42 - uu) * 3).astype(np.float32); T = []
    for p in SCORCI:
        for r in ROLLII:
            m = cv2.GaussianBlur(disegna(math.radians(p), math.radians(r)), (0, 0), 2.85)
            g = [np.abs(cv2.remap(cv2.Sobel(m, cv2.CV_32F, *d), mx, my, cv2.INTER_LINEAR)).ravel() for d in ((0, 1), (1, 0))]
            forza = np.hypot(*g); t = np.concatenate(g) / np.tile(forza + .35 * forza.max(), 2); t -= t.mean(); T.append(t / np.linalg.norm(t))
    return np.array(T, np.float32).T


@lru_cache(1)
def _linee():
    """Peso basso sulle linee fisse del quadrante (cerchio, ellisse, assi, N), che non appartengono alla nave."""
    k = 1280 / 1920; m = np.zeros((LATO, LATO), np.uint8); q = lambda x, y: (round((LATO // 2 + x * k) * 16), round((LATO // 2 + y * k) * 16)); r = lambda x: round(x * k * 16)
    cv2.ellipse(m, q(0, 0), (r(67), r(27)), 0, 0, 360, 255, 3, cv2.LINE_AA, 4); cv2.circle(m, q(0, 0), r(67), 255, 4, cv2.LINE_AA, 4)
    cv2.line(m, q(-59, 11), q(59, -13), 255, 3, cv2.LINE_AA, 4); cv2.line(m, q(-29, -24), q(31, 25), 255, 3, cv2.LINE_AA, 4); cv2.rectangle(m, (24, 23), (35, 35), 255, -1)
    y, x = np.mgrid[:LATO, :LATO] - LATO // 2
    return 1 - .7 * cv2.GaussianBlur(m, (0, 0), .7).astype(np.float32) / 255, x * x + y * y < 38 * 38


def cerca(f, cx, cy):
    """(direzione della punta in gradi, scorcio 0-1, somiglianza, vantaggio sul verso opposto). 0 gradi = in alto, orario."""
    g = cv2.GaussianBlur(cv2.getRectSubPix(f, (LATO, LATO), (float(cx), float(cy))).astype(np.float32), (0, 0), .9)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0) / 8, cv2.Sobel(g, cv2.CV_32F, 0, 1) / 8; forza = np.hypot(gx, gy); linee, dentro = _linee()
    w = linee / (forza + max(1.2, float(np.percentile(forza[dentro], 80))))
    X, Y = cv2.remap(gx * w, _MX, _MY, cv2.INTER_LINEAR), cv2.remap(gy * w, _MX, _MY, cv2.INTER_LINEAR)
    F = np.concatenate([np.abs(X * _S - Y * _C), np.abs(X * _C + Y * _S)], 1); F -= F.mean(1, keepdims=True); F /= np.linalg.norm(F, axis=1, keepdims=True) + 1e-6
    P = F @ _modelli(); n = len(_A); i, j = divmod(int(P.argmax()), P.shape[1]); M = P.max(1)
    a, b, c = float(M[i - 1]), float(M[i]), float(M[(i + 1) % n]); d = a - 2 * b + c; o = .5 * (a - c) / d if d < 0 else 0.
    opposto = max(float(M[(i + n // 2 + k) % n]) for k in range(-3, 4))
    # scorcio: media tra le inclinazioni vicine, pesata sulla somiglianza
    voti = P[i].reshape(len(SCORCI), -1).max(1); peso = np.clip(voti - b + .03, 0, None); lungo = float((peso * np.cos(np.radians(list(SCORCI)))).sum() / peso.sum())
    return round(((i + o) * PASSO + 180) % 360 - 180, 1), round(lungo, 2), round(b, 3), round(b - opposto, 3)
