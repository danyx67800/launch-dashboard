"""Prove senza rete su sorgente, lettore, interprete, registro e profili. Uso: python test/lettura.py"""
import json, sys, tempfile, unittest
from pathlib import Path

import cv2
import httpx
import numpy as np

RADICE = Path(__file__).parents[1]; sys.path.insert(0, str(RADICE))
from app import sorgente
from app.interprete import Interprete
from app.lettore import POSTI, Lettore, carica
from app.profili import Profili, controlla_zone
from app.registro import Registro

CDN = "https://prod-ec-eu-west-1.video.pscp.tv/a/b/"
PROFILO = lambda n: carica(RADICE / f"app/profili/{n}.json")


class Sorgente(unittest.TestCase):
    def test_indirizzi(self):
        for u in ("https://x.com/i/broadcasts/2YRrVkRznZoApm", CDN + "playlist.m3u8?type=replay"):
            sorgente.tipo(u)
        for u in ("http://x.com/i/broadcasts/2YRrVkRznZoApm", "https://x.com.evil.org/i/broadcasts/2YRrVkRznZoApm", "https://x.com/i/broadcasts/../../a", "http://127.0.0.1/a.m3u8", "https://169.254.169.254/a.m3u8", "file:///etc/passwd",
                  "https://evil.org/.video.pscp.tv/a.m3u8", "https://a.video.pscp.tv.evil.org/a.m3u8", "https://a.video.pscp.tv@evil.org/a.m3u8", "https://u:p@a.video.pscp.tv/a.m3u8", "https://a.video.pscp.tv:8443/a.m3u8", "https://a.video.pscp.tv/a.ts",
                  "https://x.com/i/broadcasts/2YRrVkRznZoApm\n--exec", "-oProxy", "", "https://[::1]/a.m3u8"):
            with self.assertRaises(sorgente.ErroreSorgente, msg=u):
                sorgente.tipo(u)

    def test_segmenti_fuori_dominio(self):
        with self.assertRaises(sorgente.ErroreSorgente):
            sorgente.leggi_playlist("#EXTM3U\n#EXTINF:2,\nhttp://192.168.1.1/x.ts\n", CDN)

    def _flusso(self, risposte):
        c = httpx.Client(transport=httpx.MockTransport(lambda r: risposte(str(r.url))), follow_redirects=False)
        return sorgente.apri("https://x.com/i/broadcasts/2YRrVkRznZoApm", c, lambda u: {"title": "Prova", "formats": [{"height": 720, "url": CDN + "p.m3u8"}]})

    def test_diretta_che_scorre(self):
        """La finestra di una diretta avanza: gli istanti gia' assegnati non cambiano e i nuovi proseguono."""
        stato = {"da": 100}
        def r(u):
            n = stato["da"]; return httpx.Response(200, text=f"#EXTM3U\n#EXT-X-MEDIA-SEQUENCE:{n}\n" + "".join(f"#EXTINF:2,\n{i}.ts\n" for i in range(n, n + 5)))
        f = self._flusso(r); q = f.aggiorna(720); self.assertEqual([s.inizio for s in q.segmenti], [0, 2, 4, 6, 8]); self.assertFalse(q.finita)
        stato["da"] = 103; q = f.aggiorna(720); self.assertEqual([(s.numero, s.inizio) for s in q.segmenti][-3:], [(105, 10), (106, 12), (107, 14)])
        stato["da"] = 110; q = f.aggiorna(720); self.assertEqual((q.segmenti[-1].numero, q.segmenti[-1].inizio), (114, 28))   # tre segmenti persi: il tempo tiene conto del buco

    def test_rimando_non_seguito(self):
        f = self._flusso(lambda u: httpx.Response(302, headers={"location": "http://127.0.0.1/"}))
        with self.assertRaises(sorgente.ErroreSorgente):
            f.aggiorna(720)


class Lettura(unittest.TestCase):
    def test_fotogrammi_annotati(self):
        """Fasce di fotogrammi veri, trascritte a occhio prima di confrontarle con il lettore."""
        voci = json.loads((RADICE / "test/fotogrammi/annotazioni.json").read_text()); lettori = {n: Lettore(PROFILO(n)) for n in ("starship", "falcon-9")}
        for v in voci:
            f = np.zeros((720, 1280), np.uint8); f[620:] = cv2.imread(str(RADICE / "test/fotogrammi" / v["file"]), cv2.IMREAD_GRAYSCALE); r = lettori[v["profilo"]].leggi(f, ritagli=False)
            with self.subTest(v["file"]):
                self.assertEqual([r["posti"][p].get("testo") for p in POSTI], v["numeri"])
                self.assertEqual(r["orologio"] and r["orologio"]["t"], v["orologio"])

    def test_bracci_della_torre(self):
        """Angoli dei due bracci e cattura, misurati a occhio sui fotogrammi a 1080p delle due catture di Flight 16."""
        L = Lettore(PROFILO("starship")); attesi = {"aperti": ("sx_interno", 50, 50, False), "mezzo": ("sx_interno", 38, 18, False), "presa": ("sx_interno", 7, -5, True), "nave-aperti": ("sx_esterno", 50, 50, False), "nave-presa": ("sx_esterno", 2, 1, True)}
        for n, (posto, sx, dx, preso) in attesi.items():
            f = np.zeros((720, 1280), np.uint8); f[620:] = cv2.imread(str(RADICE / f"test/fotogrammi/bracci-{n}.png"), cv2.IMREAD_GRAYSCALE); q = L.leggi(f, ritagli=False)["posti"][posto]
            with self.subTest(n):
                self.assertEqual(q["vista"], "braccia"); self.assertAlmostEqual(q["braccia"][0], sx, delta=3); self.assertAlmostEqual(q["braccia"][1], dx, delta=3); self.assertEqual(q["braccia"][2], preso)

    def test_senza_grafica(self):
        L = Lettore(PROFILO("starship")); caso = np.random.default_rng(1)
        for f in (np.zeros((720, 1280), np.uint8), np.full((720, 1280), 255, np.uint8), cv2.GaussianBlur(caso.integers(0, 255, (720, 1280), np.uint8), (0, 0), 6), caso.integers(0, 255, (720, 1280), np.uint8)):
            r = L.leggi(f); self.assertIsNone(r["orologio"]); self.assertTrue(all(q.get("testo") is None for q in r["posti"].values()))


def lettura(t=None, sx=None, dx=None, nomi=(None, None)):
    o = {"posti": {p: {"vista": None, "somiglia": 0} for p in POSTI}, "nomi": dict(zip(("sx", "dx"), nomi)), "orologio": None if t is None else {"dove": "centro", "t": t, "conf": .9}}
    for lato, v in (("sx", sx), ("dx", dx)):
        for posto, q in (v or {}).items():
            o["posti"][f"{lato}_{posto}"] = q
    return o

num = lambda v, x: {"vista": v, "somiglia": 1, "testo": x, "conf": .9}
mot = lambda k, n, tot: {"vista": f"motori:{k}", "somiglia": 1, "accesi": [i < n for i in range(tot)], "arco": .8}


class Interpretazione(unittest.TestCase):
    def corsa(self, f, durata, passo=.1, profilo="starship"):
        I = Interprete(PROFILO(profilo)); u = []
        for i in range(round(durata / passo)):
            s = i * passo; u += I.aggiungi(s, f(s))
        return I, u + I.svuota()

    def test_valore_impossibile(self):
        """Una lettura assurda viene scartata, non mostrata."""
        def f(s):
            return lettura(int(s) + 60, dx={"interno": num("velocita", "9500" if 5 < s < 5.35 else str(1500 + int(s * 30))), "esterno": num("quota", f"{10 + s * .4:.1f}")}, sx={"esterno": mot("booster", 33, 33)})
        I, u = self.corsa(f, 10); v = [x["nave"]["velocita"] for x in u if x["nave"].get("velocita") is not None]
        self.assertLess(max(v), 1900); self.assertGreater(I.stadi["nave"].n["velocita"].scarti, 0)

    def test_grafica_sparita(self):
        """Senza grafica l'affidabilita' cala, il numero in vista diventa vuoto e l'origine sparisce. Mai uno zero."""
        f = lambda s: lettura(int(s) + 60, dx={"interno": num("velocita", "1500"), "esterno": num("quota", "10.0")}, sx={"esterno": mot("booster", 33, 33)}) if s < 5 else lettura()
        _, u = self.corsa(f, 14); fine = u[-1]
        self.assertIsNone(fine["origine"]); self.assertLess(fine["affidabilita"], .05); self.assertEqual(fine["viste"], {"sx": None, "dx": None}); self.assertGreater(fine["nave"]["eta_velocita"], 7); self.assertEqual(fine["nave"]["velocita"], 1500)
        self.assertEqual(next(x for x in u if x["s"] > 4)["origine"], "WEBCAST")

    def test_bracci_e_cambio_di_stadio(self):
        """I bracci vanno al booster, e quando il pannello passa alla nave la sua quota non finisce mai al booster."""
        def f(s):
            dx = {"interno": num("velocita", str(16000 + int(s * 80))), "esterno": mot("nave", 6, 6)}
            if s < 6:
                return lettura(384 + int(s), {"esterno": mot("booster", 3, 33), "interno": {"vista": "braccia", "somiglia": 1, "braccia": (max(8, 50 - s * 10), -5, s > 5)}}, dx, ("booster", "nave"))
            if s < 6.6:
                return lettura(384 + int(s), None, dx, ("booster" if s < 6.3 else None, "nave"))
            return lettura(384 + int(s), {"esterno": num("velocita", str(16000 + int(s * 80))), "interno": num("quota", "157")}, {"interno": {"vista": "assetto", "somiglia": 1, "asse": None}, "esterno": mot("nave", 6, 6)})
        _, u = self.corsa(f, 12); bracci = [x["booster"].get("braccia") for x in u]
        self.assertTrue(all(x["booster"].get("quota") is None and x["nave"].get("braccia") is None for x in u)); self.assertEqual(u[-1]["nave"]["quota"], 157)
        self.assertEqual(bracci[59][2], True); self.assertEqual(bracci[30][2], False); self.assertGreater(u[-1]["booster"]["eta_braccia"], 5); self.assertEqual(u[30]["viste"]["sx"]["interno"], "braccia:booster")

    def test_hold_e_nuovo_t0(self):
        def f(s):
            t = -40 + int(s) if s < 6 else -34 if s < 16 else -600 + int(s - 16); return lettura(t)
        _, u = self.corsa(f, 26); a = lambda s: min(u, key=lambda x: abs(x["s"] - s))
        self.assertEqual(a(4)["fase"], "conto"); self.assertEqual(a(13)["fase"], "hold"); self.assertAlmostEqual(a(13)["T"], -33.5, delta=.6); self.assertEqual(a(24)["fase"], "conto"); self.assertAlmostEqual(a(24)["T"], -592, delta=1.2)

    def test_t_meno_in_volo(self):
        """In volo il webcast mostra a volte un T- fermo di un altro evento: non deve toccare il tempo di missione."""
        _, u = self.corsa(lambda s: lettura(200 + int(s) if s < 6 else -43200), 14); self.assertAlmostEqual(u[-1]["T"], 200 + u[-1]["s"], delta=1.1); self.assertEqual(u[-1]["fase"], "volo")

    def test_falcon_9(self):
        """Salita con i motori a destra: velocita' e quota a sinistra sono del primo stadio, anche dopo il distacco."""
        q = lambda s, a: f"{a + s * 1.5:.1f}"
        def f(s):
            sx = {"esterno": num("velocita", str(7700 + int(s * 4))), "interno": num("quota", q(s, 58))}
            if s < 5:
                return lettura(140 + int(s), sx, {"interno": num("gforza", "3.6"), "esterno": mot("booster", 9, 9)})
            return lettura(140 + int(s), sx, {"interno": num("velocita", str(7705 + int(s * 9))), "esterno": mot("nave", 1, 1)}, ("booster" if s > 6 else None, "nave"))
        _, u = self.corsa(f, 12, profilo="falcon-9"); viste = {json.dumps(x["viste"]["sx"]) for x in u if x["viste"]["sx"]}
        self.assertTrue(all("nave" not in v for v in viste), viste); self.assertEqual(u[30]["booster"]["gforza"], 3.6); self.assertGreater(u[-1]["nave"]["velocita"], u[-1]["booster"]["velocita"]); self.assertEqual(u[-1]["viste"]["dx"]["nome"], "STAGE 2")


class Archivio(unittest.TestCase):
    def test_registro(self):
        with tempfile.TemporaryDirectory() as d:
            r = Registro(Path(d)); r.apri("Volo di prova", CDN + "x.m3u8", "starship")
            base = {"origine": "WEBCAST", "affidabilita": 1.0, "nave": {}}
            r.scrivi({**base, "s": 1.0, "T": 10.0, "booster": {"velocita": 100, "eta_velocita": 0.0, "quota": 3.0, "eta_quota": 9.0}})
            r.scrivi({**base, "s": 2.0, "T": 11.0, "origine": None, "booster": {"velocita": 5, "eta_velocita": 0.0}}); r.scrivi({**base, "s": 3.0, "T": 12.0, "origine": "SIMULATA", "booster": {"velocita": 5, "eta_velocita": 0.0}})
            n = r.elenco()[0]["id"]; d2 = r.leggi(n); self.assertEqual(len(d2["campioni"]), 1); self.assertEqual(d2["campioni"][0]["booster"], {"velocita": 100})   # la quota era vecchia: non si salva
            t = r.csv(n).splitlines(); self.assertEqual(len(t), 2); self.assertEqual(len(t[0].split(",")), len(t[1].split(","))); self.assertIsNone(r.leggi("../../etc/passwd")); r.chiudi()

    def test_profili(self):
        with tempfile.TemporaryDirectory() as d:
            p = Profili(Path(d)); o = p.carica("starship"); z = json.loads(json.dumps(o["zone"])); z["raggio"] = .04
            p.salva("starship", o | {"zone": controlla_zone(z)}); self.assertEqual(p.carica("starship")["zone"]["raggio"], .04); p.ripristina("starship"); self.assertEqual(p.carica("starship")["zone"]["raggio"], .0345)
            for k, v in (("raggio", float("nan")), ("raggio", 5), ("numero", [0, 0, 1]), ("sx_esterno", ["a", 0]), ("numero", None), ("raggio", True)):
                with self.assertRaises(ValueError):
                    controlla_zone({**z, k: v})
            with self.assertRaises(KeyError):
                p.carica("../starship")
            (Path(d) / "starship.json").write_text("{rotto"); self.assertEqual(p.carica("starship")["zone"]["raggio"], .0345)


if __name__ == "__main__":
    unittest.main()
