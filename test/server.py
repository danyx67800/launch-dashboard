"""Prove senza rete sulla fase 5: calendario dei lanci, T-0 automatico, schermi e ruoli, salti sommati, riepilogo. Uso: python test/server.py"""
import json, sys, tempfile, threading, time, types, unittest
from pathlib import Path

import httpx

RADICE = Path(__file__).parents[1]; sys.path.insert(0, str(RADICE))
from app.indice import concorda
from app.interprete import Interprete
from app.lanci import Lanci, _secondi, riduci
from app.lettore import POSTI, carica
from app.registro import Registro
from app.schermi import Schermi
from app.sessione import Sessione


def lancio(i="a", net="2026-12-30T01:20:00Z", spx=121, nome="Falcon 9 Block 5", **x):
    return {"id": i, "name": f"{nome} | Missione {i}", "net": net, "net_precision": {"abbrev": "MIN"}, "status": {"id": 1, "name": "Go"}, "launch_service_provider": {"id": spx}, "rocket": {"configuration": {"full_name": nome}},
            "mission": {"name": f"Missione {i}", "orbit": {"name": "LEO"}}, "pad": {"name": "SLC-40", "latitude": "28.56", "longitude": "-80.57", "location": {"name": "Cape"}},
            "vid_urls": [{"priority": 1, "url": "https://www.youtube.com/watch?v=x"}, {"priority": 10, "url": "https://x.com/i/broadcasts/2LPEklXbaRzaPX"}], "timeline": [{"type": {"abbrev": "Max-Q"}, "relative_time": "PT1M8S"}, {"type": {"abbrev": "Startup"}, "relative_time": "-PT1M"}, {"type": {"abbrev": "Boh"}, "relative_time": "PT5M"}], **x}


class Calendario(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp()); self.ora = 1798500000.0; self.richieste = []; self.risposta = lambda r: httpx.Response(200, json={"results": [lancio()]})
        def servi(r): self.richieste.append(r); return self.risposta(r)
        self.l = Lanci(self.dir, httpx.Client(transport=httpx.MockTransport(servi)), lambda: self.ora)

    def test_riduzione(self):
        x = riduci(lancio()); self.assertEqual((x["vettore"], x["webcast"], x["nome"]), ("falcon-9", "https://x.com/i/broadcasts/2LPEklXbaRzaPX", "Missione a")); self.assertEqual([(e["nome"], e["t"]) for e in x["eventi"]], [("STARTUP", -60), ("MAX Q", 68)])
        self.assertIsNone(riduci(lancio(spx=44))); self.assertIsNone(riduci(lancio(nome="Electron"))); self.assertEqual(riduci(lancio(nome="Starship V3"))["vettore"], "starship")
        self.assertIsNone(riduci(lancio(vid_urls=[{"url": "https://x.com.evil.org/i/broadcasts/2LPEklXbaRzaPX"}]))["webcast"]); self.assertEqual(_secondi("P1DT2H3M4S"), 93784); self.assertIsNone(_secondi("boh"))

    def test_richieste_poche_e_solo_spacex(self):
        self.l.aggiorna(); self.assertEqual(len(self.richieste), 2); self.assertTrue(all("lsp__id=121" in str(r.url) and r.url.host == "ll.thespacedevs.com" and "@" not in r.headers["user-agent"] for r in self.richieste)); self.assertFalse(self.l.scaduto())
        t0 = self.l.prossimo()["net"]                       # simula sei ore attorno al lancio, controllando ogni 10 secondi
        quando = []; self.richieste.clear(); self.ora = t0 - 5 * 3600
        while self.ora < t0 + 3600:
            if self.l.scaduto():
                n = len(self.richieste); self.l.aggiorna(); quando += [self.ora] * (len(self.richieste) - n)
            self.ora += 10
        piene = max(sum(a <= q < a + 3600 for q in quando) for a in quando); self.assertLessEqual(piene, 14, "oltre il limite di 15 all'ora")

    def test_429_e_disco(self):
        self.l.aggiorna(); self.ora += 9999; self.risposta = lambda r: httpx.Response(429, headers={"retry-after": "900"}); self.assertTrue(self.l.scaduto()); self.l.aggiorna()
        self.assertEqual(len(self.l.pubblico()["prossimi"]), 1); self.assertIn("aspettare", self.l.errore); self.assertFalse(self.l.scaduto()); self.ora += 901; self.assertTrue(self.l.scaduto())
        altro = Lanci(self.dir, httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))), lambda: self.ora); self.assertEqual(altro.prossimo()["id"], "a")

    def test_ora_del_webcast(self):
        import os; os.environ.update(DATI=str(self.dir), LANCI="no"); from app.server import ora_del_webcast as f
        p = {"net": 10000, "precisione": "SEC", "inizio_webcast": 6400}; self.assertEqual([f(p, t) for t in (6000, 6500, 9999, 15000, 16000)], [False, True, True, True, False]); self.assertFalse(f(p | {"precisione": "DAY"}, 9000)); self.assertEqual([f(p | {"inizio_webcast": None}, t) for t in (7000, 8000)], [False, True])
        self.assertEqual(riduci(lancio(vid_urls=[{"url": "https://x.com/i/broadcasts/2LPEklXbaRzaPX", "start_time": "2026-12-30T00:20:00Z"}]))["inizio_webcast"], riduci(lancio())["net"] - 3600)

    def test_rinvio(self):
        self.l.aggiorna(); self.ora += 9999; self.risposta = lambda r: httpx.Response(200, json={"results": [lancio(net="2026-12-30T02:05:00Z")]}); self.l.aggiorna(); r = self.l.pubblico()["rinvio"]; self.assertEqual(r["a"] - r["da"], 45 * 60)


class Pagine(unittest.TestCase):
    def test_versione_nei_file(self):
        """Ogni pagina non resta in memoria e chiama solo file con la versione nell'indirizzo: dopo un aggiornamento non si mescolano."""
        import asyncio, os, re; os.environ.update(DATI=tempfile.mkdtemp(), LANCI="no"); from app import server
        async def giro():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="http://app") as c:
                for via in ("live", "booster", "ship", "mission", "telemetria", "all", "control", "riepilogo", "calibra.html", "sim.html"):
                    r = await c.get("/" + via); file = re.findall(r"""["']([^"']+\.(?:js|css))["']""", r.text)
                    self.assertEqual((r.status_code, r.headers["cache-control"]), (200, "no-store"), via); self.assertIn(f'data-pagine="{server.IMPRONTA}"', r.text); self.assertTrue(file, via)
                    for f in file:
                        self.assertTrue(f.removeprefix("./").startswith(f"v/{server.IMPRONTA}/"), f"{via}: {f}"); x = await c.get("/" + f.removeprefix("./")); self.assertEqual(x.status_code, 200); self.assertIn("immutable", x.headers["cache-control"])
                x = await c.get("/v/altra/js/hud.js"); self.assertEqual(x.status_code, 404); self.assertNotIn("immutable", x.headers["cache-control"])
        asyncio.run(giro())

    def test_pagine_vecchie_sollecitate_una_volta(self):
        from app.server import da_ricaricare, sollecitate
        sollecitate.clear(); self.assertEqual([da_ricaricare("a"), da_ricaricare("a"), da_ricaricare("b")], [True, False, True])


class Visione(unittest.TestCase):
    def test_t0(self):
        self.assertAlmostEqual(concorda([(100, -600), (400, -300), (1000, 299.4)]), 700, delta=1); self.assertIsNone(concorda([(100, -43200), (400, -43200), (900, -43200)]), "un orologio fermo non da' il T-0"); self.assertIsNone(concorda([(100, -600)]))
        self.assertAlmostEqual(concorda([(0, -2400), (300, -2100), (600, -1800), (1500, 0.5), (1800, 300.5)]), 1499.5, delta=1, msg="dopo un hold conta il T-0 del volo")

    def test_salti_sommati(self):
        s = Sessione(types.SimpleNamespace(nome="x")); s.flusso = types.SimpleNamespace(qualita={720: types.SimpleNamespace(finita=True, segmenti=[types.SimpleNamespace(inizio=0, durata=5000)])}); s.altezza = 720; s._segna(100, False); partenze = []
        def lento(pos, corre=True): time.sleep(.05); partenze.append(pos); s._segna(pos, False)
        s._parti = lento; t = []
        for _ in range(6):
            s.prenota_salto(10); t.append(threading.Thread(target=s.salta)); t[-1].start(); time.sleep(.01)
        [x.join() for x in t]; self.assertEqual(s.posizione(), 160); self.assertLess(len(partenze), 6, "i clic vicini vanno raggruppati")
        n1, n2 = s.prenota_vai(), s.prenota_vai(); s.vai(900, n1); self.assertEqual(s.posizione(), 160, "una richiesta superata non si esegue"); s.vai(1200, n2); self.assertEqual(s.posizione(), 1200); s.prenota_vai(); s.vai(1e6); self.assertLessEqual(s.posizione(), 5000)

    def _letture(self, profilo, viste, secondi, testo):
        i = Interprete(carica(RADICE / f"app/profili/{profilo}.json")); fuori = []
        for n in range(int(secondi * 10)):
            s = n / 10; posti = {p: {"vista": viste.get(p), "testo": testo.get(p)} for p in POSTI}; fuori += i.aggiungi(s, {"orologio": {"dove": "orologio_centro", "t": int(170 + s)}, "nomi": {"sx": "booster" if s > .8 and viste else None, "dx": "nave" if s > .8 and viste else None}, "posti": posti})
        return fuori

    def test_partenza_a_volo_inoltrato(self):
        """I numeri letti prima che compaia il nome dello stadio non finiscono all'altro stadio."""
        v = {"sx_esterno": "velocita", "dx_interno": "velocita"}; o = self._letture("falcon-9", v, 6, {"sx_esterno": "7450", "dx_interno": "8035"})
        self.assertEqual({c["booster"].get("velocita") for c in o} - {None}, {7450.0}); self.assertEqual({c["nave"].get("velocita") for c in o} - {None}, {8035.0})

    def test_solo_orologio(self):
        o = self._letture("falcon-heavy", {"sx_esterno": "velocita"}, 8, {"sx_esterno": "7450"}); u = o[-1]
        self.assertIsNone(u["origine"]); self.assertAlmostEqual(u["T"], 170 + u["s"], delta=1.1); self.assertNotIn("velocita", u["booster"]); self.assertEqual(u["viste"], {"sx": None, "dx": None})

    def test_riepilogo(self):
        r = Registro(Path(tempfile.mkdtemp())); r.apri("Prova", "https://x.com/i/broadcasts/abcdefgh1", "falcon-9")
        for n in range(400):
            r.scrivi({"s": 700 + n / 10, "T": n / 10, "origine": "WEBCAST", "affidabilita": 1, "booster": {"velocita": 5000 - abs(n - 203), "eta_velocita": 0}, "nave": {}})
        nome = r.nome; r.chiudi(); d = r.riepilogo(nome); self.assertEqual(d["massimi"]["booster_velocita"], {"v": 5000, "T": 20.3}); self.assertEqual(len(d["punti"]), 40); self.assertAlmostEqual(d["zero"], 700); self.assertIsNone(r.riepilogo("../x"))
        self.assertEqual(len(r.apri("Prova", "https://x.com/i/broadcasts/abcdefgh1", "falcon-9")), 40, "riaprendo, i grafici ripartono da cio' che c'e'"); r.chiudi()


class GliSchermi(unittest.TestCase):
    def test_numeri_e_ruoli(self):
        d = Path(tempfile.mkdtemp()); s = Schermi(d); self.assertEqual(Schermi(d).entra("cccccccc", "ship", "", 7).numero, 7); c = s.entra("control1", "control"); a = s.entra("aaaaaaaa", "live"); b = s.entra("bbbbbbbb", "live"); copia = s.entra("aaaaaaaa", "live"); male = s.entra("<script>", "nave")
        self.assertEqual([a.numero, b.numero, copia.numero, c.numero, male.ruolo], [1, 2, 3, 0, "live"]); self.assertEqual(len({x.id for x in (a, b, copia, male)}), 4); s.esce(male)
        self.assertEqual(s.preset("3"), []); self.assertEqual([x.ruolo for x in s.elenco()], ["booster", "live", "ship"]); self.assertEqual(json.loads(a.coda.get_nowait()), {"tipo": "ruolo", "ruolo": "booster"})
        s.esce(copia); s.esce(b); self.assertEqual(s.preset("3m"), ["live", "mission"]); self.assertEqual(s.entra("bbbbbbbb", "live").numero, 2, "chi torna ritrova il suo numero"); self.assertFalse(s.assegna("aaaaaaaa", "admin")); self.assertFalse(s.assegna("control1", "live"))
        s.imposta({"auto": False, "altro": True, "copri": "no"}); self.assertEqual(Schermi(d).opzioni, {"overlay": True, "copri": True, "simulata": True, "auto": False})


if __name__ == "__main__":
    unittest.main()
