"""Legge la grafica impressa nel webcast. Un fotogramma in, un dizionario di letture grezze fuori.

Non decide che cosa e' plausibile (lo fa interprete.py) e non conosce il video (lo fa catena.py).
Tutte le posizioni arrivano dal profilo di calibrazione, in coordinate normalizzate.
"""
from __future__ import annotations

import base64
import json
import math
from pathlib import Path

import cv2
import numpy as np

from . import posa

W, H = 1280, 720                       # ogni fotogramma arriva gia' scalato a questa misura
POSTI = ("sx_esterno", "sx_interno", "dx_interno", "dx_esterno")
SCALA = 3                              # ingrandimento prima di separare le cifre
CIFRA = (23, 29)                       # larghezza, altezza di un modello di cifra
ETICHETTE = {"SPEED": "velocita", "ALTITUDE": "quota", "PAYLOADS": "carico", "G-FORCE": "gforza"}
SOGLIA_VISTA = 0.62
SOGLIA_GLOBO = 0.78      # il disegno del globo e' piccolo: riflessi e stanze gli somigliano fino a 0,74, quello vero supera sempre 0,8


def _anello(n, r, primo):
    return [(r, primo + 360 / n * i) for i in range(n)]


MOTORI = {  # raggio relativo all'arco, gradi (0 in alto, orario), stesso ordine di web/js/motori.js
    "super-heavy": (0.088, [*_anello(3, .136, 60), *_anello(10, .381, 18), *_anello(20, .631, 9)]),
    "starship": (0.09, [*_anello(3, .142, 0), *_anello(3, .47, 60)]),
    "falcon-9": (0.158, [(0, 0), *_anello(8, .505, 22.5)]),
    "mvac": (0.3, [(0, 0)]),
}


# Bracci della torre visti dall'alto, in unita' di un fotogramma largo 1920 dal centro del quadrante. Contorno del braccio destro chiuso (0 gradi);
# il sinistro e' speculare. Aperto arriva a circa 50 gradi. Stesse misure in web/js/strumenti.js.
BRACCIO = ((20.5, -50.2), (34.5, -37.6), (35.2, 17.1), (22.2, 30.7))
PERNO, GUIDA, BRACCIA_DX = (0.0, 23.4), (18.6, -34.0, 2.0), -1.0
GRADI = np.arange(-12, 64, 1.0)


def _campioni_braccia():
    """Per ogni lato e angolo: punti appena dentro e appena fuori dal bordo esterno, e punti della guida interna."""
    bordo, perno = [], np.array(PERNO)
    for a, b in zip(BRACCIO, BRACCIO[1:]):
        a, b = np.array(a), np.array(b); d = b - a; L = np.hypot(*d); n = np.array([d[1], -d[0]]) / L * 2.6
        bordo += [(a + d * u / L - n, a + d * u / L + n) for u in np.arange(2, L - 1, 2)]
    guida = np.array([[(GUIDA[0] + e, y) for e in (-1.4, -.7, 0, .7, 1.4)] for y in np.arange(GUIDA[1], GUIDA[2], 3)])
    def gira(q):
        c, s = np.cos(np.radians(GRADI)), np.sin(np.radians(GRADI)); q = np.asarray(q) - perno
        x = np.multiply.outer(c, q[..., 0]) - np.multiply.outer(s, q[..., 1]); y = np.multiply.outer(s, q[..., 0]) + np.multiply.outer(c, q[..., 1]) + perno[1]
        return np.stack([np.stack([-x, y], -1), np.stack([x, y], -1)])          # sinistro, destro
    return gira(bordo), gira(guida)


def _b64(a: np.ndarray) -> str:
    return base64.b64encode(cv2.imencode(".png", a)[1]).decode()


def _da_b64(s: str) -> np.ndarray:
    a = cv2.imdecode(np.frombuffer(base64.b64decode(s), np.uint8), cv2.IMREAD_GRAYSCALE)
    if a is None or a.shape[0] > 200 or a.shape[1] > 400:
        raise ValueError("Modello non valido")
    return a


def _norma(a):
    a = a.astype(np.float32).ravel(); a = a - a.mean()
    return a / (np.linalg.norm(a) + 1e-6)


class Lettore:
    def __init__(self, profilo: dict):
        self.p = profilo
        z = profilo["zone"]
        self.centri = {k: (z[k][0] * W, z[k][1] * H) for k in POSTI}
        self.r = z["raggio"] * W
        m = profilo.get("modelli") or {}
        self.cifre = {k: [_da_b64(x) for x in v] for k, v in (m.get("cifre") or {}).items()}
        self._prepara_cifre()
        self.parole = {k: _da_b64(v) for k, v in (m.get("parole") or {}).items()}
        self.segni = {k: _da_b64(v) for k, v in (m.get("segni") or {}).items()}
        self.maschere = {}
        for nome in {profilo["motori"]["booster"], profilo["motori"]["nave"]}:
            self.maschere[nome] = self._maschera(nome)
        self.braccia_punti = _campioni_braccia()

    # ---- ritagli ---------------------------------------------------------------------------------
    @staticmethod
    def _taglia(f, cx, cy, w, h):
        x0, y0 = round(cx - w / 2), round(cy - h / 2)
        x1, y1 = x0 + round(w), y0 + round(h)
        a = f[max(0, y0):max(0, min(H, y1)), max(0, x0):max(0, min(W, x1))]
        if a.shape != (y1 - y0, x1 - x0):
            a = cv2.copyMakeBorder(a, max(0, -y0), max(0, y1 - max(H, y0)), max(0, -x0), max(0, x1 - max(W, x0)), cv2.BORDER_REPLICATE) if a.size else np.zeros((y1 - y0, x1 - x0), np.uint8)
        return a

    def zona(self, f, nome, posto=None, margine=0):
        """Ritaglio di una zona del profilo. Le zone dei quadranti sono relative al centro del quadrante."""
        dx, dy, w, h = self.p["zone"][nome]
        cx, cy = self.centri[posto] if posto else (0, 0)
        return self._taglia(f, cx + dx * W, cy + dy * H, w * W + 2 * margine, h * H + 2 * margine)

    # ---- cifre -----------------------------------------------------------------------------------
    def _prepara_cifre(self):
        self.chiavi = [k for k, v in self.cifre.items() for _ in v]
        self.matrice = np.stack([_norma(a) for v in self.cifre.values() for a in v]) if self.chiavi else None

    @staticmethod
    def componenti(b, alt):
        """Separa i segni di una riga di cifre alte `alt` pixel. Restituisce (immagine normalizzata, cifre, punti)."""
        g = cv2.resize(b, None, fx=SCALA, fy=SCALA, interpolation=cv2.INTER_CUBIC).astype(np.float32)
        fondo, alto = np.percentile(g, 40), np.percentile(g, 99.5)
        if alto - fondo < 45:
            return None
        n = np.clip((g - fondo) / (alto - fondo), 0, 1)
        k, _, st, _ = cv2.connectedComponentsWithStats((n > .5).astype(np.uint8), connectivity=8)
        a = alt * SCALA
        q = [tuple(int(v) for v in st[i]) for i in range(1, k) if st[i][4] >= 18]
        cifre = [c for c in q if .9 * a <= c[3] <= 1.1 * a and .22 * a <= c[2] <= .85 * a]
        if not cifre:
            return None
        base = float(np.median([c[1] + c[3] for c in cifre]))
        cifre = [c for c in cifre if abs(c[1] + c[3] - base) <= .06 * a]
        punti = [c for c in q if c[3] <= .28 * a and c[2] <= .28 * a and c[4] >= .012 * a * a]
        return n, sorted(cifre), [c for c in punti if abs(c[1] + c[3] - base) <= .06 * a], punti

    @staticmethod
    def _pezza(n, c, alt):
        """Ritaglio centrato sulla cifra, riportato sempre alla stessa misura."""
        a = alt * SCALA; lw, lh = .84 * a, 1.06 * a
        cx, cy = c[0] + c[2] / 2, c[1] + c[3] / 2
        M = np.float32([[lw / CIFRA[0], 0, cx - lw / 2], [0, lh / CIFRA[1], cy - lh / 2]])
        s = cv2.blur(n, (3, 3))
        return cv2.warpAffine(s, M, CIFRA, flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderValue=0)

    def _quale(self, pezza):
        s = self.matrice @ _norma(pezza)
        i = int(np.argmax(s)); k = self.chiavi[i]
        altra = max((v for v, c in zip(s, self.chiavi) if c != k), default=0)
        return k, float(min(s[i], .75 + 2 * (s[i] - altra)))

    def numero(self, b, alt):
        """Legge un numero intero o con un decimale. (testo | None, fiducia)"""
        r = self.componenti(b, alt)
        if not r or self.matrice is None:
            return None, 0.0
        n, cifre, punti, _ = r
        testo, conf = "", 1.0
        for c in sorted(cifre + punti):
            if c in punti:
                testo += "."; continue
            k, v = self._quale(self._pezza(n, c, alt)); testo += k; conf = min(conf, v)
        tutti = sorted(cifre + punti)
        centro = (tutti[0][0] + tutti[-1][0] + tutti[-1][2]) / 2
        ok = conf >= .8 and abs(centro - n.shape[1] / 2) <= .27 * alt * SCALA and _forma(testo)
        return (testo if ok else None), conf

    def orologio(self, f, dove):
        """(secondi con segno | None, fiducia). T- 00:00:29 vale -29, T+ 00:01:00 vale 60."""
        alt = self.p["zone"]["altezza_" + dove] * H
        b = self.zona(f, dove, margine=3)
        r = self.componenti(b, alt)
        if not r or self.matrice is None:
            return None, 0.0
        n, cifre, _, punti = r
        if len(cifre) != 6:
            return None, 0.0
        conf, t = 1.0, ""
        for c in cifre:
            k, v = self._quale(self._pezza(n, c, alt)); t += k; conf = min(conf, v)
        for i in (1, 3):  # due punti tra le coppie
            if sum(cifre[i][0] + cifre[i][2] <= p[0] + p[2] / 2 <= cifre[i + 1][0] for p in punti) != 2:
                return None, 0.0
        if conf < .8 or int(t[2:4]) > 59 or int(t[4:]) > 59:
            return None, conf
        segno = self._segno(f, dove, alt)
        if segno is None:
            return None, conf
        s = int(t[:2]) * 3600 + int(t[2:4]) * 60 + int(t[4:])
        return (s if segno > 0 else -s), conf

    def zona_segno(self, f, dove, margine=0):
        """Riquadro del + o del - , a sinistra delle cifre, riportato a una misura fissa."""
        x, y, w, _ = self.p["zone"][dove]; alt = self.p["zone"]["altezza_" + dove] * H
        n = 17 + 2 * margine; lato = .78 * alt * n / 17
        cx, cy = (x - w / 2) * W - (.54 if dove.endswith("centro") else .68) * alt, y * H + .06 * alt; k = lato / n
        M = np.float32([[k, 0, cx - lato / 2 + k / 2], [0, k, cy - lato / 2 + k / 2]])
        return cv2.warpAffine(f, M, (n, n), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)

    def _segno(self, f, dove, alt):
        """+1, -1 o None se i due modelli non si distinguono abbastanza."""
        z = self.zona_segno(f, dove, 3)
        p, m = (self._somiglia(z, self.segni[k]) if k in self.segni else 0 for k in ("piu", "meno"))
        return None if max(p, m) < .6 or abs(p - m) < .06 else 1 if p > m else -1

    # ---- viste -----------------------------------------------------------------------------------
    @staticmethod
    def _somiglia(zona, modello):
        if zona.shape[0] < modello.shape[0] or zona.shape[1] < modello.shape[1]:
            return 0.0
        if float(modello.std()) < 1 or float(zona.max()) - float(zona.min()) < 25:
            return 0.0
        return float(cv2.matchTemplate(zona, modello, cv2.TM_CCOEFF_NORMED).max())

    def _maschera(self, nome):
        d, lista = MOTORI[nome]; n = round(self.r * 1.5) | 1; m = np.zeros((n * 4, n * 4), np.uint8); c = n * 2
        for r, a in lista:
            raggio = .212 if nome == "starship" and r > .3 else d
            cv2.circle(m, (round(c + math.sin(math.radians(a)) * r * self.r * 4), round(c - math.cos(math.radians(a)) * r * self.r * 4)), round(raggio * self.r * 4), 255, -1, cv2.LINE_AA)
        return cv2.resize(m, (n, n), interpolation=cv2.INTER_AREA)

    def _cerchio(self, f, posto):
        """Quota di cerchio sottile visibile. In basso gli archi degli altri quadranti sono aperti, quindi li' deve esserci solo qui."""
        cx, cy = self.centri[posto]; g = np.radians(np.arange(-180, 180, 4)); basso = np.abs(g) < math.radians(48)
        def su(r):
            return cv2.remap(f, (cx - np.sin(g) * r).astype(np.float32)[None], (cy + np.cos(g) * r).astype(np.float32)[None], cv2.INTER_LINEAR)[0].astype(np.float32)
        a = np.stack([su(self.r * k) for k in (.99, 1.01, 1.03, 1.05)]).max(0)
        c = (a - su(self.r * .92) > 5) & (a - su(self.r * 1.12) > 5)
        return float(min(c[basso].mean(), c[~basso].mean() + .1))

    def vista(self, f, posto):
        """(vista | None, somiglianza, tutte). La vista e' 'velocita', 'quota', 'carico', 'motori:booster', 'motori:nave', 'assetto', 'globo', 'braccia'."""
        voti = {}
        z = self.zona(f, "etichetta", posto, 3)
        for parola, v in ETICHETTE.items():
            if parola in self.parole:
                voti[v] = self._somiglia(z, self.parole[parola])
        cx, cy = self.centri[posto]
        for stadio in ("booster", "nave"):
            foto = [m for k, m in self.parole.items() if k.startswith(f"motori:{stadio}")]
            if foto:                                      # disegno senza una forma netta (MVac): confronto con i modelli imparati
                q = self._taglia(f, cx, cy, foto[0].shape[1] + 6, foto[0].shape[0] + 6)
                voti["motori:" + stadio] = max(self._somiglia(q, m) for m in foto) if q.max() > 60 else 0
                continue
            m = self.maschere[self.p["motori"][stadio]]
            q = self._taglia(f, cx, cy, m.shape[1] + 6, m.shape[0] + 6)
            tetto = np.percentile(q, 78) if self.p["motori"][stadio] == "super-heavy" else 160
            voti["motori:" + stadio] = self._somiglia(np.minimum(q, max(60, tetto)).astype(np.uint8), m)
        nord = self._somiglia(self.zona(f, "nord", posto, 3), self.parole["N"]) if "N" in self.parole else 0
        voti["assetto"] = max(min(1, .2 + self._cerchio(f, posto)), nord if nord > .8 else 0)
        for v in ("globo", "braccia"):
            if v in self.parole:
                voti[v] = self._somiglia(self.zona(f, v, posto, 2), self.parole[v])
        k = max(voti, key=voti.get)
        if k == "braccia" and .5 <= voti[k] < SOGLIA_VISTA and self.braccia(f, posto):     # chiusi somigliano meno al modello: decide la misura dei due bordi
            return k, voti[k], voti
        return (k if voti[k] >= (SOGLIA_GLOBO if k == "globo" else SOGLIA_VISTA) else None), voti[k], voti

    # ---- strumenti -------------------------------------------------------------------------------
    def motori(self, f, posto, nome):
        """Luminosita' di ogni motore -> True, False, o None se in accensione/spegnimento."""
        cx, cy = self.centri[posto]; d, lista = MOTORI[nome]; r = self.r; fuori = []
        for rr, a in lista:
            x, y = cx + math.sin(math.radians(a)) * rr * r, cy - math.cos(math.radians(a)) * rr * r
            v = float(cv2.getRectSubPix(f, (5, 5), (x, y)).mean())
            fuori.append(True if v > 188 else False if v < 165 else None)
        return fuori

    def arco(self, f, posto):
        """Frazione bianca dell'arco spesso, 0-1."""
        cx, cy = self.centri[posto]; g = np.radians(np.arange(60, 301)); m = np.zeros(241, np.float32)
        for dr in (-1, 0, 1):
            m = np.maximum(m, cv2.remap(f, (cx - np.sin(g) * (self.r + dr)).astype(np.float32)[None], (cy + np.cos(g) * (self.r + dr)).astype(np.float32)[None], cv2.INTER_LINEAR)[0])
        ultimo = 0
        for i in range(3, 241):
            if m[i] > 205:
                ultimo = i
            elif i - ultimo > 5:
                break
        return round(ultimo / 240, 4)

    def nome_stadio(self, f, lato):
        z = self.zona(f, "nome_" + lato, margine=3)
        v = {s: self._somiglia(z, self.parole[p]) for s, p in self.p["nomi"].items() if p in self.parole}
        k = max(v, key=v.get, default=None)
        return k if k and v[k] > .7 and all(v[k] - x > .04 for s, x in v.items() if s != k) else None

    def assetto(self, f, posto):
        """(gradi 0-180 dell'asse, allungamento, verso) oppure None. Il verso e' +1 se la coda (piu' larga) sta in basso."""
        r = self.r * .9; n = 2 * round(r) + 1; cx, cy = self.centri[posto]
        a = cv2.getRectSubPix(f, (n, n), (float(cx), float(cy))).astype(np.float32); m = n // 2
        yy, xx = np.mgrid[:n, :n] - m; dentro = xx * xx + yy * yy < r * r
        fondo = float(np.median(a[dentro]))
        k = ((a - fondo > max(55, .33 * (float(np.percentile(a[dentro], 99.5)) - fondo))) & dentro).astype(np.uint8)
        k = cv2.morphologyEx(k, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        k[(yy < -.32 * self.r) & (xx < -.28 * self.r) & (xx > -.65 * self.r) & (yy > -.65 * self.r)] = 0   # la N
        q, l, st, _ = cv2.connectedComponentsWithStats(k, connectivity=8)
        if q < 2:
            return None
        grande = 1 + int(np.argmax(st[1:, 4]))
        if st[grande][4] < 60:
            return None
        y, x = np.nonzero(l == grande); p = np.stack([x - m, y - m], 1).astype(np.float64); c = p.mean(0)
        val, vec = np.linalg.eigh(np.cov((p - c).T)); asse = vec[:, 1]
        allung = float(math.sqrt(val[1] / max(val[0], .1)))
        u = (p - c) @ asse; w = np.abs((p - c) @ vec[:, 0]); lim = np.abs(u).max()
        la, lb = w[u > .55 * lim], w[u < -.55 * lim]
        larg = (float(np.percentile(la, 90)) if len(la) > 4 else 0) - (float(np.percentile(lb, 90)) if len(lb) > 4 else 0)
        g = math.degrees(math.atan2(asse[0], -asse[1]))  # 0 in alto, orario; punta = direzione di asse
        if larg > 0:                                      # la coda e' il lato piu' largo: la punta sta dall'altra parte
            g += 180
        return round((g + 180) % 360 - 180, 1), round(allung, 2), round(abs(larg), 2)

    def braccia(self, f, posto):
        """(gradi del braccio sinistro, del destro, veicolo preso) oppure None. 0 = chiuso, circa 50 = aperto."""
        k = W / 1920; cx, cy = self.centri[posto]; cx += BRACCIA_DX * k
        def luce(q):
            q = (q * k + (cx, cy)).astype(np.float32); piatto = q.reshape(len(q), -1, 2)
            return cv2.remap(f, piatto[..., 0], piatto[..., 1], cv2.INTER_LINEAR).reshape(q.shape[:-1]).astype(np.float32)
        gradi, bianche = [], 0
        for bordo, guida in zip(*self.braccia_punti):
            m = luce(bordo); d = m[..., 0] - m[..., 1]; v = np.percentile(d, 25, axis=1) + .3 * np.minimum(d.mean(1), 40)
            i = int(np.argmax(v))
            if v[i] < 18:
                return None
            g = GRADI[i]
            if 0 < i < len(v) - 1 and (c := v[i - 1] - 2 * v[i] + v[i + 1]) < 0:
                g += .5 * (v[i - 1] - v[i + 1]) / c
            gradi.append(round(float(g), 1)); bianche += float(np.median(luce(guida[i:i + 1]).max(-1))) > 165
        return *gradi, bianche == 2

    def ritaglio(self, f, posto):
        lato = round(2.18 * self.r); a = self._taglia(f, *self.centri[posto], lato, lato)
        return "data:image/jpeg;base64," + base64.b64encode(cv2.imencode(".jpg", a, [cv2.IMWRITE_JPEG_QUALITY, 72])[1]).decode()

    # ---- tutto insieme ---------------------------------------------------------------------------
    def leggi(self, f, ritagli=True) -> dict:
        o = {"posti": {}, "nomi": {}, "orologio": None}
        for dove in ("orologio_centro", "orologio_angolo"):
            v, c = self.orologio(f, dove)
            if v is not None:
                o["orologio"] = {"dove": "centro" if dove.endswith("centro") else "angolo", "t": v, "conf": round(c, 3)}
                break
        alt = self.p["zone"]["altezza_numero"] * H
        for posto in POSTI:
            v, s, _ = self.vista(f, posto)
            q = {"vista": v, "somiglia": round(s, 3)}
            if v in ETICHETTE.values():
                t, c = self.numero(self.zona(f, "numero", posto), alt)
                q["testo"], q["conf"] = t, round(c, 3)
                if v == "carico":
                    q["arco"] = self.arco(f, posto)
            elif v and v.startswith("motori:"):
                q["accesi"] = self.motori(f, posto, self.p["motori"][v[7:]]); q["arco"] = self.arco(f, posto)
            elif v == "assetto":
                q["asse"] = self.assetto(f, posto)
            elif v == "braccia":
                q["braccia"] = self.braccia(f, posto)
            if ritagli and v == "globo":
                q["ritaglio"] = self.ritaglio(f, posto)
            o["posti"][posto] = q
        if "compatta" in self.p["zone"] and o["orologio"] and o["orologio"]["dove"] == "centro" and not any(q["vista"] in ETICHETTE.values() for q in o["posti"].values()):
            letti = {v: self.numero(self._taglia(f, x * W, y * H, round(.0656 * W), round(.0333 * H)), self.p["zone"]["altezza_compatta"] * H)
                     for v, (x, y) in self.p["zone"]["compatta"].items()}
            if all(t for t, _ in letti.values()):           # in orbita: niente quadranti, velocita' e quota ai lati dell'orologio. Valgono solo insieme
                o["posti"] = {p: {"vista": None, "somiglia": 0.0} for p in POSTI}
                for (v, (t, c)), posto in zip(letti.items(), ("sx_esterno", "sx_interno")):
                    o["posti"][posto] = {"vista": v, "somiglia": round(c, 3), "testo": t, "conf": round(c, 3), "compatta": True}
        if self.p.get("hud") == "starship":
            for posto, q in o["posti"].items():             # accanto ai motori del booster c'e' il booster, altrimenti la nave
                if q["vista"] == "assetto" and all(o["posti"][posto[:3] + x]["vista"] != "motori:booster" for x in ("esterno", "interno")):
                    q["posa"] = posa.cerca(f, *self.centri[posto])
        for lato in ("sx", "dx"):
            o["nomi"][lato] = self.nome_stadio(f, lato)
        return o

    # ---- apprendimento ---------------------------------------------------------------------------
    def impara_numero(self, b, alt, testo) -> int:
        r = self.componenti(b, alt)
        if not r:
            raise ValueError("In questo riquadro non vedo cifre")
        n, cifre, punti, _ = r
        attese = [c for c in testo if c.isdigit()]
        if len(attese) != len(cifre):
            raise ValueError(f"Vedo {len(cifre)} cifre, ne hai scritte {len(attese)}")
        for k, c in zip(attese, cifre):
            self.cifre.setdefault(k, []).append((self._pezza(n, c, alt) * 255).astype(np.uint8))
        self._prepara_cifre()
        return len(cifre)

    def modelli(self, accorpa=True) -> dict:
        """Modelli da salvare. Con accorpa le copie della stessa cifra diventano la loro media; altrimenti se ne tengono al massimo 6."""
        cifre = {k: [_b64(np.mean(v, 0).round().astype(np.uint8))] if accorpa else [_b64(x) for x in v[:1] + v[1:][-5:]] for k, v in sorted(self.cifre.items())}
        return {"cifre": cifre, "parole": {k: _b64(v) for k, v in self.parole.items()}, "segni": {k: _b64(v) for k, v in self.segni.items()}}


def _forma(t: str) -> bool:
    if not t or t.count(".") > 1 or t[0] == "." or t[-1] == ".":
        return False
    intero, _, dec = t.partition(".")
    return len(intero) <= 5 and len(dec) <= 1 and (intero == "0" or intero[0] != "0")


def carica(percorso: Path) -> dict:
    return json.loads(Path(percorso).read_text())
