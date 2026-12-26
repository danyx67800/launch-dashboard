"""Prova completa sul replay vero (serve la rete e il server acceso su 8138): tre schermi, sincronia, caduta e ripresa, video contro HUD.
Uso: python test/diretta.py [cartella per le immagini]"""
import asyncio, base64, glob, json, os, sys
from pathlib import Path

import cv2
import httpx
import numpy as np
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).parents[1]))
from app.lettore import Lettore, carica

EXE = sorted(glob.glob(str(Path.home() / "Library/Caches/ms-playwright/chromium-*/chrome-mac*/*.app/Contents/MacOS/*")))[-1]
U, X = f"http://127.0.0.1:{os.environ.get('PORTA', 8138)}", "https://x.com/i/broadcasts/"
VOLI = {"starship": ("2YRrVkRznZoApm", 2814), "falcon-9": ("2LPQLRpKyvnjvj", 717)}
FUORI = Path(sys.argv[1]) if len(sys.argv) > 1 else None
esiti = []
def esito(nome, ok, nota=""): esiti.append(bool(ok)); print("OK  " if ok else "NO  ", nome, nota, flush=True)

CATTURA = """() => new Promise((fine) => prova.video.requestVideoFrameCallback((ora, m) => {
  const c = document.createElement('canvas'); c.width = 1280; c.height = 720; c.getContext('2d').drawImage(prova.video, 0, 0, 1280, 720);
  const s = prova.stato, d = prova.hls.playingDate.getTime() / 1000 - (prova.video.currentTime - m.mediaTime);
  const a = prova.canale.a(d + prova.canale.stato.scarto); fine({ img: c.toDataURL('image/png').split(',')[1], fotogramma: d, hud: prova.istante(), T: s.t, a: a && { booster: a.booster, nave: a.nave, viste: a.viste } }); }))"""


async def pronta(p):
    try:
        await p.wait_for_function("prova.canale.stato.corre && prova.video.readyState >= 3 && !prova.video.paused && prova.stato?.origine === 'WEBCAST'", timeout=20000)
    except Exception:
        print(await p.evaluate("JSON.stringify([prova.canale.stato, prova.video.readyState, prova.video.paused, prova.stato?.origine, prova.conta, prova.canale.collegato, prova.canale.campioni.length, prova.canale.posizione(), prova.hls?.url])")); raise


async def main():
    async with async_playwright() as pw, httpx.AsyncClient(timeout=40, base_url=U) as c:
        b = await pw.chromium.launch(executable_path=EXE, args=["--headless=new", "--enable-gpu", "--autoplay-policy=no-user-gesture-required"], ignore_default_args=["--headless", "--disable-gpu"])
        errori, fuori = [], []
        async def pagina(w=1280, h=720):
            p = await (await b.new_context(viewport={"width": w, "height": h})).new_page()
            p.on("pageerror", lambda e: errori.append(str(e))); p.on("request", lambda r: fuori.append(r.url) if not r.url.startswith((U, "data:", "blob:")) else None)
            await p.goto(U + "/live?pulito"); await p.wait_for_selector("html[data-pronto]"); return p
        await c.post("/api/chiudi", json={})
        P = list(await asyncio.gather(pagina(), pagina(), pagina(390, 844)))

        # senza rete: il webcast non si legge ma il tempo di missione e' noto -> profilo nominale dichiarato; se lo si disattiva, nessun valore
        await P[0].evaluate("""() => { const c = prova.canale; c._stato = c.stato; c.stato = { ...c.stato, aperta: true, titolo: 'Prova', scarto: 0 }; c._a = c.a; c.a = () => ({ s: 1, T: 100, origine: null, affidabilita: 0, viste: { sx: null, dx: null }, booster: {}, nave: {} }); }""")
        guarda = "[prova.stato.origine, document.querySelector('.origine').textContent, Math.round(prova.stato.nave?.velocita ?? -1)]"
        await P[0].wait_for_timeout(1500); prima = await P[0].evaluate(guarda); await P[0].wait_for_timeout(7800); dopo = await P[0].evaluate(guarda)
        if FUORI: await P[0].screenshot(path=FUORI / "simulata.png")
        await P[0].evaluate("prova.canale.opzioni = { ...prova.canale.opzioni, simulata: false }; null"); await P[0].wait_for_timeout(300); spenta = await P[0].evaluate(guarda); await P[0].evaluate("prova.canale.opzioni = { ...prova.canale.opzioni, simulata: true }; prova.canale.stato = prova.canale._stato; prova.canale.a = prova.canale._a; null")
        esito("webcast illeggibile", prima[0] is None and prima[2] == -1 and dopo[0] == "SIMULATA" and "SIMULATA" in dopo[1] and dopo[2] > 1000 and spenta[0] is None and spenta[2] == -1, f"{prima} -> {dopo} -> {spenta}")

        async def apri(volo, T):
            i, t0 = VOLI[volo]; r = await c.post("/api/apri", json={"url": X + i, "profilo": volo, "da": t0 + T}); assert r.status_code == 200, r.text
        async def confronta(volo, attesi):
            """Rilegge il fotogramma mostrato dal browser e lo confronta con il dato che l'HUD associa a quell'istante."""
            L = Lettore(carica(Path(__file__).parents[1] / f"app/profili/{volo}.json")); diff = []
            for _ in range(attesi):
                r = await P[0].evaluate(CATTURA); f = cv2.imdecode(np.frombuffer(base64.b64decode(r["img"]), np.uint8), cv2.IMREAD_GRAYSCALE); z = L.leggi(f, ritagli=False)["posti"]
                for posto in ("sx_esterno", "dx_interno"):
                    v = (r["a"]["viste"][posto[:2]] or {}).get(posto[3:], "")
                    if z[posto]["vista"] == "velocita" and z[posto].get("testo") and v.startswith("velocita:"):
                        diff.append(r["a"][v[9:]]["velocita"] - float(z[posto]["testo"]))
                await P[0].wait_for_timeout(260)
            return diff

        await apri("starship", 118); await asyncio.gather(*map(pronta, P)); await P[0].wait_for_timeout(4000)
        d = await confronta("starship", 14); acc = 95           # km/h al secondo in questo tratto
        esito("HUD e video sullo stesso fotogramma (Starship, T+120)", len(d) >= 10 and max(map(abs, d)) < acc * .3, f"scarto massimo {max(map(abs, d)):.0f} km/h = circa {max(map(abs, d)) / acc * 1000:.0f} ms, {len(d)} confronti")

        async def sfasamento(n=20):
            m = []
            for _ in range(n):
                q = await asyncio.gather(*(p.evaluate("[prova.istante() - (performance.timeOrigin + performance.now()) / 1000, prova.stato.t - prova.istante()]") for p in P)); x = [a for a, _ in q]; m.append(max(x) - min(x)); await asyncio.sleep(.15)
            return max(m) * 1000
        s = await sfasamento(); esito("tre schermi insieme", s < 300, f"scarto massimo {s:.0f} ms")

        await P[1].evaluate("prova.canale.ws.close()"); await P[1].wait_for_timeout(100); giu = await P[1].evaluate("!prova.canale.collegato")
        await P[1].wait_for_function("prova.canale.collegato", timeout=6000); await P[1].wait_for_timeout(1200); s = await sfasamento(8); esito("caduta e ripresa di uno schermo", giu and s < 300, f"scarto dopo la ripresa {s:.0f} ms")
        await P[2].reload(); await P[2].wait_for_selector("html[data-pronto]"); await pronta(P[2]); await P[2].wait_for_timeout(3000); s = await sfasamento(8); esito("schermo ricaricato", s < 300, f"scarto {s:.0f} ms")

        await c.post("/api/scarto", json={"valore": 1.5}); await P[0].wait_for_timeout(400); v = await P[0].evaluate("prova.stato.t - (prova.istante() - 2814)"); await c.post("/api/scarto", json={"valore": 0}); await P[0].wait_for_timeout(400); v0 = await P[0].evaluate("prova.stato.t - (prova.istante() - 2814)")
        esito("correzione manuale", abs(v - v0 - 1.5) < .1, f"{v - v0:+.2f} s")
        await c.post("/api/pausa", json={"si": True}); await P[0].wait_for_timeout(700); a = await P[0].evaluate("[prova.istante(), prova.video.paused]"); await P[0].wait_for_timeout(600); a2 = await P[0].evaluate("[prova.istante(), prova.video.paused]"); esito("pausa", a[1] and a2[0] == a[0]); await c.post("/api/pausa", json={"si": False})
        await c.post("/api/vai", json={"valore": VOLI["starship"][1] + 480}); await P[0].wait_for_timeout(500); await pronta(P[0]); await P[0].wait_for_timeout(2500); t = await P[0].evaluate("prova.stato.t"); esito("salto a T+480", 478 < t < 492, f"T+{t:.0f}")
        if FUORI: await P[0].screenshot(path=FUORI / "starship-480.png")
        m = (await c.get("/api/misure")).json(); esito("lettura al passo", m["lettura_ms"] < 40 and m["segmenti_persi"] == 0, json.dumps({k: m[k] for k in ("lettura_ms", "anticipo_s", "segmenti_persi", "letture")}))

        await apri("falcon-9", 126); await P[0].wait_for_timeout(500); await pronta(P[0]); await P[0].wait_for_timeout(3500); d = await confronta("falcon-9", 10); acc = 125
        esito("HUD e video sullo stesso fotogramma (Falcon 9, T+130)", len(d) >= 8 and max(map(abs, d)) < acc * .3, f"scarto massimo {max(map(abs, d)):.0f} km/h = circa {max(map(abs, d)) / acc * 1000:.0f} ms, {len(d)} confronti")
        if FUORI: await P[0].screenshot(path=FUORI / "falcon-130.png")
        await c.post("/api/chiudi", json={}); await P[0].wait_for_timeout(600); o = await P[0].evaluate("[prova.stato.origine, document.querySelector('.origine')?.textContent]"); esito("chiuso: nessun dato, nessun valore inventato", o[0] is None and "NESSUN DATO" in (o[1] or ""), str(o))
        esito("nessun errore e nessuna richiesta esterna", not errori and not fuori, f"{errori[:3]} {fuori[:3]}"); await b.close()
    print(sum(esiti), "su", len(esiti)); sys.exit(not all(esiti))

asyncio.run(main())
