"""Lanci SpaceX da Launch Library 2 (The Space Devs). Cache su disco, poche richieste, attesa quando il servizio risponde 429.

Senza chiave il limite e' di circa 15 richieste all'ora: qui se ne fanno al massimo 13, e solo vicino a un lancio.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from datetime import datetime
from pathlib import Path

import httpx

log = logging.getLogger("lanci")
BASE = "https://ll.thespacedevs.com/2.3.0/launches/"
SPACEX = 121
BROADCAST = re.compile(r"https://(?:www\.)?(?:x|twitter)\.com/i/broadcasts/([A-Za-z0-9]{8,20})")
STATI = {1: "Confermato", 2: "Data da confermare", 3: "Riuscito", 4: "Fallito", 5: "Conto fermo", 6: "In volo", 7: "Riuscito in parte", 8: "In attesa di conferma", 9: "Carico rilasciato"}
# abbreviazioni di Launch Library -> etichetta corta della timeline; il resto non si mostra
EVENTI = [(r"^strongback", "STRONGBACK RETRACT"), (r"^(start-?up|startup)$", "STARTUP"), (r"^liftoff", "LIFTOFF"), (r"^max[- ]?q", "MAX Q"), (r"^(stage 2 separation|stage separation|hot[- ]?stag)", "STAGE SEP"), (r"^fairing", "FAIRING SEP"),
          (r"^(entry burn( startup| start)?|stage 1 entry burn( startup)?)$", "ENTRY BURN"), (r"^(landing burn( startup| start)?|stage 1 landing burn( startup)?)$", "LANDING BURN"), (r"^(stage 1 landing|booster landing|booster catch|super heavy landing)", "BOOSTER LANDING"),
          (r"^seco(-1)?$", "SECO"), (r"^(payload separation|payload deploy|starlink deploy|.*deployment( start)?$)", "PAYLOAD DEPLOY")]


def _secondi(d: str) -> float | None:
    m = re.fullmatch(r"(-?)P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?)?", d or "")
    if not m:
        return None
    g, h, mi, s = (float(x or 0) for x in m.groups()[1:])
    return (-1 if m[1] else 1) * (g * 86400 + h * 3600 + mi * 60 + s)


def vettore(nome: str) -> str | None:
    n = (nome or "").lower()
    return "falcon-heavy" if n.startswith("falcon heavy") else "falcon-9" if n.startswith("falcon 9") else "starship" if n.startswith("starship") else None


def _eventi(voci) -> list[dict]:
    visti = {}
    for v in voci or []:
        nome, t = ((v.get("type") or {}).get("abbrev") or "").strip().lower(), _secondi(v.get("relative_time"))
        for r, etichetta in EVENTI:
            if t is not None and re.search(r, nome):
                visti.setdefault(etichetta, t); break
    chiave = {"MAX Q": "maxq", "LIFTOFF": "liftoff", "STAGE SEP": "sep"}
    return [{"id": chiave.get(k, k.lower().replace(" ", "-")), "nome": k, "t": t} for k, t in sorted(visti.items(), key=lambda x: x[1])]


def riduci(x: dict) -> dict | None:
    """Tiene solo cio' che serve. None se non e' un lancio SpaceX con uno dei tre vettori."""
    conf = (x.get("rocket") or {}).get("configuration") or {}
    v = vettore(conf.get("full_name") or conf.get("name"))
    if (x.get("launch_service_provider") or {}).get("id") != SPACEX or not v or not x.get("net"):
        return None
    m, pad, st = x.get("mission") or {}, x.get("pad") or {}, x.get("status") or {}
    casi = [(u.get("priority") or 99, u.get("url") or "") for u in x.get("vid_urls") or []]
    inizi = [datetime.fromisoformat(u["start_time"].replace("Z", "+00:00")).timestamp() for u in x.get("vid_urls") or [] if u.get("start_time")]
    net = datetime.fromisoformat(x["net"].replace("Z", "+00:00")).timestamp(); inizi = [q for q in inizi if net - 7200 <= q <= net]   # alcuni video partono giorni prima
    note = [u.get("comment") for u in x.get("updates") or [] if u.get("comment")]
    return {"id": str(x["id"]), "nome": (m.get("name") or x.get("name", "").split("|")[-1]).strip(), "vettore": v, "vettore_nome": conf.get("full_name") or conf.get("name"),
            "net": datetime.fromisoformat(x["net"].replace("Z", "+00:00")).timestamp(), "precisione": (x.get("net_precision") or {}).get("abbrev") or "",
            "stato": st.get("id"), "stato_nome": STATI.get(st.get("id"), st.get("name") or ""), "motivo": x.get("holdreason") or x.get("failreason") or "",
            "tipo": m.get("type") or "", "descrizione": (m.get("description") or "")[:900], "orbita": (m.get("orbit") or {}).get("name") or "",
            "rampa": pad.get("name") or "", "luogo": (pad.get("location") or {}).get("name") or "", "lat": _num(pad.get("latitude")), "lon": _num(pad.get("longitude")),
            "webcast": next((f"https://x.com/i/broadcasts/{q[1]}" for _, u in sorted(casi) if (q := BROADCAST.match(u))), None), "inizio_webcast": min(inizi) if inizi else None, "in_onda": bool(x.get("webcast_live")),
            "eventi": _eventi(x.get("timeline")), "novita": note[0][:240] if note else ""}


def _num(x):
    try:
        return round(float(x), 4)
    except (TypeError, ValueError):
        return None


class Lanci:
    def __init__(self, cartella: Path, client: httpx.Client | None = None, orologio=time.time):
        self.file = Path(cartella) / "lanci.json"; self.http = client or httpx.Client(timeout=25, follow_redirects=False); self.ora = orologio
        self.dati = {"prossimi": [], "passati": [], "letti": 0.0, "passati_letti": 0.0, "riprova": 0.0, "rinvii": {}}; self.errore = None; self.blocco = threading.Lock()
        try:
            self.dati |= json.loads(self.file.read_text())
        except (OSError, ValueError):
            pass

    # ---- quando aggiornare -----------------------------------------------------------------------
    def _ogni(self) -> float:
        p = self.prossimo(); d = p["net"] - self.ora() if p else 1e9
        return 5 * 60 if -3600 < d < 1800 else 12 * 60 if d < 3 * 3600 else 40 * 60 if d < 86400 else 2 * 3600

    def scaduto(self) -> bool:
        return self.ora() >= self.dati["riprova"] and self.ora() - self.dati["letti"] >= self._ogni()

    def aggiorna(self) -> bool:
        """Una o due richieste. True se e' cambiato qualcosa."""
        with self.blocco:
            prima = json.dumps([self.dati["prossimi"], self.dati["passati"]]); nuovi = self._chiedi("upcoming/", 10)
            if nuovi is not None:
                for n in nuovi:
                    v = next((x for x in self.dati["prossimi"] if x["id"] == n["id"]), None)
                    if v and abs(v["net"] - n["net"]) >= 60 and n["precisione"] in ("SEC", "MIN", "HR"):
                        self.dati["rinvii"][n["id"]] = {"da": v["net"], "a": n["net"], "quando": self.ora()}
                andati = {x["id"] for x in self.dati["prossimi"]} - {x["id"] for x in nuovi}
                self.dati["rinvii"] = {k: v for k, v in self.dati["rinvii"].items() if k in {x["id"] for x in nuovi}}
                self.dati["prossimi"] = nuovi; self.dati["letti"] = self.ora(); self.errore = None
                if andati or self.ora() - self.dati["passati_letti"] > 6 * 3600:
                    vecchi = self._chiedi("previous/", 15)
                    if vecchi is not None:
                        self.dati["passati"] = vecchi; self.dati["passati_letti"] = self.ora()
            t = self.file.with_suffix(".tmp"); t.write_text(json.dumps(self.dati, ensure_ascii=False)); os.replace(t, self.file)
            return prima != json.dumps([self.dati["prossimi"], self.dati["passati"]])

    def _chiedi(self, via, quanti):
        try:
            r = self.http.get(BASE + via, params={"lsp__id": SPACEX, "mode": "detailed", "limit": quanti}, headers={"User-Agent": "launch-dashboard"})
            if r.status_code == 429:
                try:
                    attesa = min(3600.0, max(60.0, float(r.headers.get("retry-after", 1200))))
                except ValueError:
                    attesa = 1200.0
                self.dati["riprova"] = self.ora() + attesa; self.errore = "Launch Library ha chiesto di aspettare: uso i dati salvati"; return None
            r.raise_for_status()
            return [y for x in r.json()["results"] if (y := riduci(x))]
        except (httpx.HTTPError, ValueError, KeyError) as e:
            log.warning("Launch Library: %s", type(e).__name__)
            self.dati["riprova"] = self.ora() + 300; self.errore = "Launch Library non risponde: uso i dati salvati"; return None

    # ---- letture ---------------------------------------------------------------------------------
    def prossimo(self):
        """Il primo lancio non ancora concluso."""
        return next((x for x in self.dati["prossimi"] if x["stato"] not in (3, 4, 7) and x["net"] > self.ora() - 2 * 3600), None)

    def da_url(self, url: str):
        m = BROADCAST.match(url or "")
        return next((x for x in self.dati["prossimi"] + self.dati["passati"] if m and x["webcast"] and x["webcast"].endswith("/" + m[1])), None)

    def pubblico(self):
        p = self.prossimo(); lista = [x for x in self.dati["prossimi"] if not p or x["net"] >= p["net"]]
        return {"prossimi": lista, "passati": self.dati["passati"], "letti": self.dati["letti"], "errore": self.errore, "rinvio": self.dati["rinvii"].get(p["id"]) if p else None}
