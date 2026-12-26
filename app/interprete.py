"""Dalle letture grezze a uno stato credibile.

Regole: non inventa valori. Una lettura impossibile viene scartata, un dato che non si legge piu' resta con la sua eta',
e se la grafica sparisce l'origine diventa None. Lo stato esce con RITARDO secondi di ritardo sul flusso: serve a datare
i cambi di vista dal loro vero inizio, cosi' le animazioni partono insieme a quelle del webcast.
"""
from __future__ import annotations

import math
from collections import deque

from .lettore import POSTI

RITARDO = 2.2         # secondi di flusso tenuti in attesa prima di pubblicare
CONFERMA = 0.38       # una vista nuova deve reggere almeno cosi'
SPARITA = 1.2         # una vista che non si vede da cosi' tanto e' uscita
COMPARSA = 0.6        # dall'inizio dell'animazione a quando un quadrante diventa riconoscibile
MUTO = 4.0            # senza nessuna lettura per cosi' tanto, l'origine non e' piu' WEBCAST
VALIDITA = 3.0        # oltre, un numero in vista non viene piu' mostrato
NUMERI = ("velocita", "quota", "carico", "gforza")
TIENI_ANGOLO = 2.0                     # un angolo non riletto per qualche istante vale ancora: l'icona gira piano
DOPO_DISTACCO = 200                    # a quest'ora il primo stadio di un Falcon si e' gia' staccato
SENZA_GRAFICA = 6.0                    # secondi senza orologio al centro ne' numeri: la grafica di volo non c'e'
SOLO_NAVE = {"falcon-9": 600, "falcon-heavy": 600}   # a quest'ora il primo stadio e' gia' a terra: in volo resta solo la nave (Starship: mezz'ora)


class Orologio:
    """Il tempo di missione scorre da solo; l'orologio del webcast serve ad agganciarlo e a riconoscere hold e nuovi T-0."""

    def __init__(self):
        self.zero = None            # istante del flusso in cui T=0
        self.letture = deque()      # (s, t)
        self.ultima = None          # ultima lettura coerente
        self.fermo = None           # valore bloccato durante un hold
        self.scarti = 0
        self.spostato = None        # (s, differenza) dell'ultimo nuovo T-0 prima del lancio

    def leggi(self, s, t):
        self.letture.append((s, t))
        while self.letture and s - self.letture[0][0] > 12:
            self.letture.popleft()
        T = self.tempo(s)
        if t < 0 and T is not None and T > 5 and self.fermo is None:   # in volo il T- non torna (il webcast lo mostra tra una fase e l'altra)
            self.scarti += 1; return
        rec = [(a, b) for a, b in self.letture if s - a <= 2.6]
        valori = [b for _, b in rec]; diff = [a - b for a, b in rec]
        scorre = s - rec[0][0] > 1.8 and max(valori) - min(valori) >= 2 and max(diff) - min(diff) < 1.15 and all(b <= c for b, c in zip(valori, valori[1:]))
        if self.zero is not None and self.fermo is None and -.35 < s - t - self.zero < 1.35:
            self.ultima = s
            # s - t sta tra zero e zero + 1: il minimo recente e' la stima migliore
            m = sorted(a - b for a, b in self.letture if -.5 < a - b - self.zero < 1.35)
            if len(m) > 8:
                self.zero += max(-.06, min(.06, m[len(m) // 25] - self.zero))
            return
        if scorre:
            nuovo = min(diff)
            if self.zero is not None and t < 0 and abs(nuovo - self.zero) > 5:
                self.spostato = (s, nuovo - self.zero)
            self.zero, self.ultima, self.fermo = nuovo, s, None
            return
        if t < 0 and (T is None or T < 0 or self.fermo is not None):
            fermi = [(a, b) for a, b in self.letture if b == t]
            if s - fermi[0][0] >= 4 and all(b == t for a, b in self.letture if a >= fermi[0][0]):
                self.fermo = t; self.ultima = s; return
        self.scarti += 1

    def tempo(self, s):
        if self.fermo is not None:
            return self.fermo + .5
        return None if self.zero is None else s - self.zero


class Grandezza:
    """Un numero con la sua eta'. Accetta solo passi fisicamente possibili."""

    def __init__(self, nome, limite, g):
        self.nome, self.limite, self.g = nome, limite, g
        self.v = self.s = None; self.dubbi = []; self.scarti = 0

    def _possibile(self, v, da, s, sda, velocita):
        dt = max(.05, s - sda)
        if self.nome == "velocita":
            passo = self.g * 9.81 * 3.6 * dt + 6
        elif self.nome == "quota":
            passo = (velocita if velocita is not None else self.limite) / 3600 * dt * 1.15 + (1.1 if max(v, da) >= 99.5 else .25)
        elif self.nome == "gforza":
            passo = 1.2 + 8 * dt
        else:
            return v >= da
        return abs(v - da) <= passo

    def leggi(self, s, v, velocita=None):
        if not 0 <= v <= self.limite:
            self.scarti += 1; return False
        if self.v is None or s - self.s > 20 or self._possibile(v, self.v, s, self.s, velocita):
            self.v, self.s, self.dubbi = v, s, []; return True
        # valore lontano: lo prende solo se piu' letture di fila si confermano tra loro (taglio nel video, vecchio errore)
        if self.dubbi and not self._possibile(v, self.dubbi[-1][1], s, self.dubbi[-1][0], velocita):
            self.dubbi = []
        self.dubbi.append((s, v)); self.scarti += 1
        if len(self.dubbi) >= 6 and s - self.dubbi[0][0] >= .5:
            self.v, self.s, self.dubbi = v, s, []; return True
        return False


class Stadio:
    def __init__(self, limiti, g):
        self.n = {k: Grandezza(k, limiti.get(k, 1000), g) for k in NUMERI}
        self.motori = self.propellente = self.s_motori = None; self.crollo = -1e9; self.spegne = []
        self.angolo = self.s_angolo = None; self.indizi = []
        self.scorcio = 1.0; self.verso = 0.0              # solo nave: quanto e' lunga l'icona, e quanto siamo sicuri di dove sta la punta
        self.braccia = self.s_braccia = None; self.preso = 0
        self.ritagli = {}
        self.frazione = None


class Interprete:
    def __init__(self, profilo):
        self.p = profilo; lim = profilo["limiti"]; self.solo_orologio = bool(profilo.get("solo_orologio"))
        self.ora = Orologio()
        self.stadi = {k: Stadio(lim[k], lim["g"]) for k in ("booster", "nave")}
        self.viste = {p: None for p in POSTI}; self.viste["orologio"] = None
        self.vedo = {p: {"ultima": None, "cand": None, "da": None, "visto": None} for p in self.viste}
        self.nomi = {"sx": None, "dx": None}; self.nome_visto = {"sx": (None, -1e9), "dx": (None, -1e9)}
        self.cambio = {"sx": -1e9, "dx": -1e9}; self.nome_cambiato = {"sx": -1e9, "dx": -1e9}
        self.pose = []; self.motori = []
        self.acceso = self.meco = False; self.spento = None; self.grafica = -1e9
        self.sospesi = []                                  # numeri letti prima di sapere di quale stadio sono
        self.nave_vista = False; self.separato = False
        self.sx_booster = False                            # Falcon: motori a destra, quindi i numeri a sinistra sono del primo stadio
        self.cambio_di = {p: -1e9 for p in POSTI}
        self.coda = deque(); self.affid = 0.0; self.letto = None; self.s = None
        self.conti = {"attese": 0, "lette": 0}

    # ---- ingresso --------------------------------------------------------------------------------
    def taglio(self):
        """Salto nel flusso: la continuita' dei valori non vale piu'."""
        for st in self.stadi.values():
            for q in st.n.values():
                q.v = q.s = None; q.dubbi = []
            st.angolo = st.s_angolo = st.braccia = st.s_braccia = None; st.indizi = []; st.preso = 0; st.scorcio, st.verso = 1.0, 0.0
        self.ora.letture.clear()

    def aggiungi(self, s: float, r: dict) -> list[dict]:
        dt = .1 if self.s is None else min(1.0, max(.01, s - self.s)); self.s = s
        if self.solo_orologio:                              # quadranti non ancora supportati: si usa solo il tempo di missione
            r = {"orologio": r["orologio"], "nomi": dict.fromkeys(("sx", "dx")), "posti": {p: {"vista": None} for p in POSTI}}
        if (o := r["orologio"]) and o["dove"] == "centro" or any(q.get("testo") for q in r["posti"].values()):
            self.grafica = s
        if s - self.grafica > SENZA_GRAFICA:                # i quadranti senza numeri accompagnano sempre l'orologio al centro: altrove e' solo un'immagine che somiglia
            r = {**r, "posti": {p: q if q["vista"] in NUMERI else {"vista": None} for p, q in r["posti"].items()}}
        voce = {"s": s, "viste": dict(self.viste), "nomi": dict(self.nomi)}
        self.coda.append(voce)
        o = r["orologio"]
        self._vista("orologio", o and o["dove"], s)
        for posto in POSTI:
            self._vista(posto, r["posti"][posto]["vista"], s)
        for lato in ("sx", "dx"):
            self._nome(lato, r["nomi"][lato], s)
        attese = lette = 0; certa = False
        if o:
            self.ora.leggi(s, o["t"]); attese += 1; certa = self.ora.ultima == s; lette += certa
        elif self.viste["orologio"]:
            attese += 1
        viste = {p: r["posti"][p]["vista"] for p in POSTI}
        certe = [self.viste[p] for p in POSTI]              # solo viste confermate: una dissolvenza puo' somigliare ad altro per un istante
        T = self.ora.tempo(s)
        if ("motori:nave" in certe or "globo" in certe or self.nomi["dx"] == "nave") and (T is None or T >= 0):
            self.nave_vista = True
        lim = self.p["limiti"]["booster"]                   # numeri che il primo stadio non raggiunge mai: li' c'e' la nave
        for lato in ("sx", "dx"):
            for posto in (lato + "_esterno", lato + "_interno"):
                q = r["posti"][posto]
                if q["vista"] in ("velocita", "quota") and q["vista"] == self.viste[posto] and q.get("testo") and float(q["testo"]) > lim[q["vista"]] and (T is None or T > DOPO_DISTACCO):
                    self.nave_vista = True
        if T is not None and (T > SOLO_NAVE.get(self.p.get("hud"), 1800) or T > DOPO_DISTACCO and any(q.get("compatta") for q in r["posti"].values())):
            self.nave_vista = self.separato = True; self.sx_booster = False
        if self.viste["dx_esterno"] == "motori:booster":
            self.sx_booster = True
        elif self.sx_booster and self.viste["dx_esterno"] == "motori:nave" and self.viste["dx_interno"] == "gforza" and not self.nomi["sx"]:
            self.sx_booster = False                         # motore e G-FORCE della nave insieme: il booster e' uscito, tutti i quadranti sono della nave
            for q in self.coda:
                if q["s"] > self.cambio["dx"]:
                    q["sx_booster"] = False
        elif not self.viste["sx_esterno"] and not self.viste["sx_interno"]:
            self.sx_booster = False
        if self.viste["dx_esterno"] == "motori:nave" or self.nomi["sx"] or self.nomi["dx"]:
            self.separato = True
        for posto in sorted(POSTI, key=lambda p: r["posti"][p]["vista"] != "velocita"):   # prima la velocita': limita il passo della quota
            q = r["posti"][posto]
            if self.viste[posto] is None and q["vista"] is None:
                continue
            attese += 1
            si = self._leggi(posto, q, viste, s); lette += si; certa = certa or (si and self.viste[posto] == q["vista"])
        if certa:                                           # un'immagine del video puo' somigliare a un quadrante per un istante: non basta
            if self.letto is None:
                self.affid = lette / attese                    # prima lettura: non si parte da zero
            self.letto = s
        self.conti["attese"] += attese; self.conti["lette"] += lette
        self.affid += ((lette / attese if attese else 0.0) - self.affid) * (1 - math.exp(-dt / 1.2))
        voce.update(self._dati(s), sx_booster=self.sx_booster)
        fuori = []
        while self.coda and s - self.coda[0]["s"] >= RITARDO:
            fuori.append(self._pubblica(self.coda.popleft()))
        return fuori

    def svuota(self):
        fuori = [self._pubblica(v) for v in self.coda]; self.coda.clear(); return fuori

    # ---- viste -----------------------------------------------------------------------------------
    def _vista(self, posto, v, s):
        q, ora = self.vedo[posto], self.viste[posto]
        if v == ora:
            q["cand"] = None
            if v is not None:
                q["ultima"] = s
            return
        if v is None:
            if q["cand"] is not None and s - q["visto"] > .6:   # candidata intravista per un istante: non blocca l'uscita della vista
                q["cand"] = None
            if q["cand"] is None and s - (q["ultima"] if q["ultima"] is not None else s) >= SPARITA and posto != "orologio":
                self._cambia(posto, None, q["ultima"])
            return
        if q["cand"] != v:
            q["cand"], q["da"] = v, s
        q["visto"] = s
        if s - q["da"] >= CONFERMA:
            inizio = q["da"] - COMPARSA if ora is None or q["ultima"] is None or q["da"] - q["ultima"] > 1.8 else q["ultima"]
            q["cand"], q["ultima"] = None, s
            self._cambia(posto, v, inizio)

    def _cambia(self, posto, v, da):
        """Applica il cambio alle voci in attesa. Due quadranti dello stesso pannello che cambiano insieme partono insieme."""
        self.viste[posto] = v
        if posto != "orologio":
            lato = posto[:2]
            if abs(da - self.cambio[lato]) < 1.6:
                da = min(da, self.cambio[lato])
                for p in (lato + "_esterno", lato + "_interno"):   # il vicino era gia' cambiato, ma datato un attimo dopo
                    if p != posto and 0 < self.cambio_di[p] - da < 1.6:
                        self.cambio_di[p] = da
                        for q in self.coda:
                            if q["s"] > da + 1e-6:
                                q["viste"][p] = self.viste[p]
            self.cambio[lato] = self.cambio_di[posto] = da
            if self.nome_cambiato[lato] - da < 2.2:        # il nome e' cambiato con questa vista: stessa partenza
                for q in self.coda:
                    if q["s"] > da + 1e-6:
                        q["nomi"][lato] = self.nomi[lato]
        for q in self.coda:
            if q["s"] > da + 1e-6:
                q["viste"][posto] = v

    def _nome(self, lato, n, s):
        v, da = self.nome_visto[lato]
        if n != v:
            self.nome_visto[lato] = (n, s); return
        if n != self.nomi[lato] and s - da >= (.25 if n else .4):
            self.nomi[lato] = n; self.nome_cambiato[lato] = da
            inizio = self.cambio[lato] if s - self.cambio[lato] < 2.6 else da
            for q in self.coda:
                if q["s"] > inizio + 1e-6:
                    q["nomi"][lato] = n

    def _di_chi(self, posto, viste, s):
        """A quale stadio appartiene un quadrante. None = non si puo' ancora dire."""
        lato = posto[:2]
        if self.nomi[lato]:                   # mentre il nome svanisce il pannello sta passando all'altro stadio: il numero aspetta
            return self.nomi[lato] if self.nome_visto[lato][0] == self.nomi[lato] else None
        vicino = f"{lato}_{'interno' if posto.endswith('esterno') else 'esterno'}"; fratello = self.viste[vicino]
        if fratello and fratello.startswith("motori:"):
            return fratello[7:] if viste[vicino] == fratello else None
        if fratello == "globo":
            return "nave"
        if not self.nave_vista and self.sx_booster and (self.meco or (T := self.ora.tempo(s)) is not None and T > DOPO_DISTACCO):
            self.separato = True                            # alcuni webcast (missioni militari) non mostrano mai il secondo stadio
            return "booster"
        if not self.nave_vista:
            # aperto a volo inoltrato: finche' non si vede il primo stadio acceso, il nome puo' ancora comparire
            return "insieme" if "motori:booster" in self.viste.values() or (self.viste[posto] and s - self.cambio[lato] >= (2.0 if self.ora.zero is not None else 3.0)) else None   # il tempo di missione puo' ancora dire che e' tardi
        if lato == "sx" and self.sx_booster:
            return "booster"
        if s - self.cambio[lato] < 2.0 or s - self.nome_visto[lato][1] < .5:
            return None                       # il nome dello stadio compare poco dopo i numeri: meglio aspettarlo
        if "motori:booster" in self.viste.values() or "booster" in self.nomi.values():
            return None if lato == "sx" else "nave"
        return "nave"

    # ---- valori ----------------------------------------------------------------------------------
    def _leggi(self, posto, q, viste, s) -> int:
        v = q["vista"]
        if v is None:
            return 0
        if v.startswith("motori:"):
            if self.viste[posto] != v:                       # in dissolvenza un quadrante puo' somigliare a un altro: i motori contano quando la vista e' certa
                self.motori.append((s, posto, v, q)); return 1
            st = self.stadi[v[7:]]; prima = st.motori or [False] * len(q["accesi"])
            for t, p, vv, x in self.motori:                 # letture dell'ingresso, ora confermate: valgono per i loro istanti
                if p == posto and vv == v and s - t < RITARDO and (voce := next((z for z in self.coda if z["s"] == t), None)):
                    voce.setdefault("poi", {}).update({(v[7:], "motori"): [bool(a) for a in x["accesi"]], (v[7:], "propellente"): x["arco"]})
            self.motori = [z for z in self.motori if z[1] != posto and s - z[0] < RITARDO]
            accesi = sum(bool(a) for a in q["accesi"])
            if sum(prima) - accesi >= 5 and s - st.crollo > .35:   # tanti motori spenti in un colpo: puo' essere un fotogramma rovinato, serve una seconda lettura
                st.crollo = s; return 1
            if v == "motori:nave" and any(prima) and not accesi:   # un quadrante che svanisce sembra spento: vale se dura
                st.spegne = [z for z in st.spegne if s - z[0] < 1.0] + [(s, q["arco"])]
                if s - st.spegne[0][0] < .5:
                    return 1
                letti = dict(st.spegne)                     # confermato: vale da quando si e' visto
                for voce in self.coda:
                    if voce["s"] in letti:
                        voce.setdefault("poi", {}).update({("nave", "motori"): [False] * len(prima), ("nave", "propellente"): letti[voce["s"]]})
            st.spegne = []
            if v == "motori:booster":                       # Falcon: dopo lo spegnimento i numeri sotto i motori del primo stadio sono solo suoi
                self.acceso = self.acceso or sum(prima) >= 5 and accesi >= 5
                self.spento = None if accesi else self.spento or s
                if self.acceso and self.spento and s - self.spento > 2.5:
                    self.meco = True
            st.motori = [p if a is None else a for a, p in zip(q["accesi"], prima)]
            st.propellente, st.s_motori = q["arco"], s
            return 1
        chi = self._di_chi(posto, viste, s)
        if v in NUMERI:
            if q["testo"] is None:
                return 0
            if chi is None:
                self.sospesi.append((self.coda[-1], posto, v, float(q["testo"]))); return 1
            n = float(q["testo"]); ok = False
            for voce, p, vv, x in self.sospesi:
                if p == posto and vv == v and s - voce["s"] < RITARDO:
                    for k in (("booster", "nave") if chi == "insieme" else (chi,)):
                        if not self.stadi[k].n[v]._possibile(x, n, s, voce["s"], None):
                            continue                        # numero ancora incompleto mentre il quadrante compariva
                        voce.setdefault("poi", {})[k, v] = x
            self.sospesi = [z for z in self.sospesi if z[1] != posto and s - z[0]["s"] < RITARDO]
            for k in (("booster", "nave") if chi == "insieme" else (chi,)):
                st = self.stadi[k]; vel = st.n["velocita"]
                ok = st.n[v].leggi(s, n, max(vel.v, 60) if vel.s is not None and s - vel.s < 2 else None) or ok
                if v == "carico" and "arco" in q:
                    st.frazione = q["arco"]
            return int(ok)
        k = "booster" if chi == "insieme" else chi
        if v == "braccia":
            # la torre prende il booster accanto ai suoi motori, la nave accanto alla sua quota: basta il quadrante vicino, senza attendere il nome
            vicino = viste[posto[:3] + ("interno" if posto.endswith("esterno") else "esterno")]
            k = "booster" if "motori:booster" in viste.values() else "nave" if vicino in NUMERI and posto.endswith("esterno") else k
        if k is None:
            if q.get("posa"):
                self.pose.append((s, q["posa"]))            # letta prima di sapere di chi e': si usa appena si sa
            return 1
        st = self.stadi[k]
        if v == "assetto":
            if k == "nave" and q.get("posa"):
                for prima, posa in self.pose:
                    if s - prima < RITARDO:
                        self._posa(st, posa, prima)
                        if (voce := next((z for z in self.coda if z["s"] == prima), None)) and st.s_angolo == prima:
                            voce.setdefault("poi", {}).update({("nave", "angolo"): st.angolo, ("nave", "scorcio"): round(st.scorcio, 2)})
                self.pose = []; self._posa(st, q["posa"], s)
            else:
                self._assetto(st, k, q.get("asse"), s)
        if v == "braccia" and (b := q.get("braccia")):
            fa = s - st.s_braccia if st.s_braccia is not None else 99.0
            if fa > 1 or all(abs(x - y) <= 6 + 40 * fa for x, y in zip(b, st.braccia[:2])):     # un braccio si muove di circa 10 gradi al secondo
                st.preso = min(st.preso + 1, 9) if b[2] else 0                                  # la cattura vale dopo tre letture di fila
                st.braccia, st.s_braccia = [b[0], b[1], st.preso >= 3], s
        if "ritaglio" in q:
            st.ritagli[v] = (s, q["ritaglio"])
        return 1

    def _posa(self, st, posa, s):
        """Nave: la direzione viene dai contorni. L'asse e' quasi sempre netto, la punta a volte no: gli indizi sul verso si sommano nel tempo."""
        g, lungo, somiglia, margine = posa; vicino = lambda a, b: abs((a - b + 180) % 360 - 180)
        if somiglia < .42:
            return
        if lungo > .9 and min(vicino(g, 0), vicino(g, 180)) < 20:   # in piedi e vista di fianco: la punta sta in alto
            margine += .04 if vicino(g, 0) < 90 else -.04
            if margine < 0:
                g, margine = g + 180, -margine
        nuovo = st.angolo is None or s - st.s_angolo > 4
        if nuovo:
            st.indizi = [i for i in st.indizi if s - i[0] < 1.2] + [(s, g, margine)]
            asse = [i for i in st.indizi if min(vicino(i[1], g), vicino(i[1], g + 180)) < 25]
            voto = sum(m if vicino(x, g) < 90 else -m for _, x, m in asse)
            if len(asse) < 3 or s - asse[0][0] < .2 or (abs(voto) < .06 and s - asse[0][0] < 1):
                return
            st.angolo, st.verso, st.scorcio, st.indizi = g if voto >= 0 else g + 180, abs(voto), lungo, []
            letti = {i[0]: i[1] for i in asse}              # le letture che hanno deciso il verso valgono anche per i loro istanti, ancora in attesa
            for voce in self.coda:
                if voce["s"] in letti:
                    x = letti[voce["s"]]; x += 0 if vicino(x, st.angolo) <= 90 else 180
                    voce.setdefault("poi", {}).update({("nave", "angolo"): round((x + 180) % 360 - 180, 1), ("nave", "scorcio"): round(lungo, 2)})
        else:
            concorde = vicino(g, st.angolo) <= 90; dt = s - st.s_angolo
            salto = vicino(g if concorde else g + 180, st.angolo)
            if salto > 14 + 60 * dt + 40 * (1 - lungo):     # di scorcio basta poco per girare molto
                st.indizi = [i for i in st.indizi if s - i[0] < 1] + [(s, g, margine)]
                if len(st.indizi) >= 5 and s - st.indizi[0][0] >= .4 and all(vicino(i[1], g) < 25 for i in st.indizi[-5:]):
                    st.angolo, st.s_angolo, st.verso, st.indizi = g, s, margine, []
                return
            st.indizi = []; st.verso = min(.6, st.verso * math.exp(-dt / 6) + (margine if concorde else -margine))
            arrivo = g if concorde else g + 180
            if st.verso < -.12:                             # gli indizi dicono da tempo il contrario
                st.angolo += 180; arrivo += 180; st.verso = -st.verso
            st.angolo += .6 * ((arrivo - st.angolo + 180) % 360 - 180); st.scorcio += .4 * (lungo - st.scorcio)
        st.angolo, st.s_angolo = round((st.angolo + 180) % 360 - 180, 1), s

    def _assetto(self, st, k, asse, s):
        tipo = "pila" if k == "booster" and not self.separato else k
        lo, hi = self.p["assetto"][tipo]
        if not asse or not lo <= asse[1] <= hi:
            st.indizi = []; return
        g, _, larg = asse; vicino = lambda a, b: abs((a - b + 180) % 360 - 180)
        if st.angolo is not None and s - st.s_angolo < 4:
            if vicino(g, st.angolo) > 90:
                g += 180
            if vicino(g, st.angolo) > 25 + 60 * (s - st.s_angolo):
                return
        elif tipo == "pila":                                # sulla rampa e in salita la punta sta in alto
            if vicino(g, 0) > 90:
                g += 180
        else:                                               # altrimenti serve una coda chiaramente piu' larga, per mezzo secondo
            st.indizi = [i for i in st.indizi if s - i[0] < 1 and vicino(i[1], g) < 40] + [(s, g)] if larg > 1 else []
            if len(st.indizi) < 5 or s - st.indizi[0][0] < .4:
                return
        st.angolo, st.s_angolo = round((g + 180) % 360 - 180, 1), s

    # ---- uscita ----------------------------------------------------------------------------------
    def _dati(self, s):
        T = self.ora.tempo(s); o = {}
        for k, st in self.stadi.items():
            d = {}
            for n, q in st.n.items():
                if q.s is not None:
                    d[n] = q.v; d["eta_" + n] = round(s - q.s, 2)
            if st.motori:
                d["motori"], d["propellente"], d["eta_motori"] = list(st.motori), st.propellente, round(s - st.s_motori, 2)
            if st.frazione is not None:
                d["frazione_carico"] = st.frazione
            d["angolo"] = st.angolo if st.s_angolo is not None and s - st.s_angolo < TIENI_ANGOLO else None
            if k == "nave" and d["angolo"] is not None:
                d["scorcio"] = round(st.scorcio, 2)
            if st.braccia:
                d["braccia"], d["eta_braccia"] = list(st.braccia), round(s - st.s_braccia, 2)
            d["ritagli"] = {v: u for v, (t, u) in st.ritagli.items() if t == s}
            o[k] = d
        nota = None
        if self.ora.fermo is not None:
            nota = "HOLD \u00b7 CONTO ALLA ROVESCIA FERMO"
        elif self.ora.spostato and s - self.ora.spostato[0] < 6:
            m = self.ora.spostato[1] / 60; nota = f"NUOVO T-0 \u00b7 {m:+.0f} MIN" if abs(m) >= 1 else f"NUOVO T-0 \u00b7 {m * 60:+.0f} S"
        return {**o, "T": None if T is None else round(T, 3), "eta_T": None if self.ora.ultima is None else round(s - self.ora.ultima, 2),
                "fase": "hold" if self.ora.fermo is not None else "volo" if (T or -1) >= 0 else "conto", "nota": nota, "separato": self.separato,
                "affidabilita": round(self.affid, 3), "origine": "WEBCAST" if not self.solo_orologio and self.letto is not None and s - self.letto < MUTO else None}

    def _pubblica(self, q):
        viste, nomi, mostra, sx_booster = q.pop("viste"), q.pop("nomi"), {}, q.pop("sx_booster")
        for (k, n), x in q.pop("poi", {}).items():
            q[k][n], q[k]["eta_" + n] = x, 0.0
        if q["T"] is None and self.ora.zero is not None:   # agganciato poco dopo: vale anche per questi istanti
            T = self.ora.tempo(q["s"]); q["T"] = round(T, 3); q["fase"] = "volo" if T >= 0 else "conto"
        for lato in ("sx", "dx"):
            e, i = viste[lato + "_esterno"], viste[lato + "_interno"]
            if not e and not i:
                mostra[lato] = None; continue
            chi = nomi[lato]
            if not chi:
                chi = next((x[7:] for x in (e, i) if x and x.startswith("motori:")), None) or ("booster" if lato == "sx" and (sx_booster or not self.nave_vista) else "nave")
            con = lambda x: x if x and ":" in x else f"{x or 'vuoto'}:{chi}"
            mostra[lato] = {"esterno": con(e), "interno": con(i)}
            if nomi[lato]:
                mostra[lato]["nome"] = self.p["nomi"][nomi[lato]]
        if not self.solo_orologio and q["origine"] is None and self.letto is not None and -MUTO < q["s"] - self.letto <= 0:
            q["origine"] = "WEBCAST"                        # la grafica ricompare entro poco: non e' un vero vuoto
        for k in ("booster", "nave"):                       # un numero in vista ma vecchio non si mostra piu'
            for n in NUMERI:
                if q[k].get("eta_" + n, 0) > VALIDITA and any(v and f"{n}:{k}" in v.values() for v in mostra.values()):
                    q[k][n] = None
        return {**q, "viste": mostra, "orologio": viste["orologio"]}
