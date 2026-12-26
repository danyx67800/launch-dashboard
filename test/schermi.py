"""Piu' schermi insieme, ruoli al volo, disposizioni, barra del tempo, riavvio del server. Serve la rete; avvia da sola un server di prova.
Uso: python test/schermi.py [cartella per le immagini]"""
import asyncio, glob, os, signal, subprocess, sys, tempfile, time
from pathlib import Path

import httpx
from playwright.async_api import async_playwright

RADICE = Path(__file__).parents[1]; EXE = sorted(glob.glob(str(Path.home() / "Library/Caches/ms-playwright/chromium-*/chrome-mac*/*.app/Contents/MacOS/*")))[-1]
PORTA = 8141; U, X = f"http://127.0.0.1:{PORTA}", "https://x.com/i/broadcasts/"; FUORI = Path(sys.argv[1]) if len(sys.argv) > 1 else None
CASA = tempfile.mkdtemp(); esiti = []
def esito(nome, ok, nota=""): esiti.append(bool(ok)); print("OK  " if ok else "NO  ", nome, nota, flush=True)
def server(): return subprocess.Popen([sys.executable, "-m", "uvicorn", "app.server:app", "--port", str(PORTA), "--log-level", "warning"], cwd=RADICE, env={**os.environ, "DATI": CASA, "LANCI": "no"})
async def su(c):
    for _ in range(60):
        try:
            if (await c.get("/salute")).status_code == 200: return
        except httpx.HTTPError: await asyncio.sleep(.15)


async def main():
    s = server()
    async with async_playwright() as pw, httpx.AsyncClient(timeout=40, base_url=U) as c:
        try:
            await su(c); b = await pw.chromium.launch(executable_path=EXE, args=["--headless=new", "--enable-gpu", "--autoplay-policy=no-user-gesture-required"], ignore_default_args=["--headless", "--disable-gpu"]); errori, fuori = [], []
            async def pagina(via, w=1280, h=720):
                p = await (await b.new_context(viewport={"width": w, "height": h})).new_page(); p.on("pageerror", lambda e: errori.append(f"{via}: {e}")); p.on("request", lambda r: fuori.append(r.url) if not r.url.startswith((U, "data:", "blob:")) else None)
                await p.goto(f"{U}/{via}"); await p.wait_for_selector("html[data-pronto]"); return p
            A, B, C = [await pagina(v) for v in ("live", "live", "live")]; K = await pagina("control", 1300, 1000); P = [A, B, C]
            esito("attesa senza calendario: nessun valore inventato", await A.is_visible("#attesa-lancio") and "nessun lancio" in (await A.inner_text("#attesa-lancio")).lower())
            for p in P: await p.evaluate("window.segno = 1")
            await K.click("#preset button:nth-child(3)"); await K.wait_for_timeout(500); r = [await p.evaluate("[prova.ruolo, location.pathname, window.segno]") for p in P]
            esito("tre schermi: ruoli assegnati da /control senza ricaricare", r == [["booster", "/booster", 1], ["live", "/live", 1], ["ship", "/ship", 1]], str(r))

            t0 = 716; await c.post("/api/apri", json={"url": X + "2LPQLRpKyvnjvj", "profilo": "falcon-9", "da": t0 + 190}); pronti = "prova.canale.stato.corre && prova.stato?.origine === 'WEBCAST' && (!prova.player.attivo || (prova.video.readyState >= 3 && !prova.video.paused))"
            await asyncio.gather(*(p.wait_for_function(pronti, timeout=20000) for p in P)); await B.wait_for_timeout(3000); peggio = 0
            for _ in range(12):
                v = await asyncio.gather(*(p.evaluate("prova.stato.t - (performance.timeOrigin + performance.now()) / 1000") for p in P)); peggio = max(peggio, max(v) - min(v)); await asyncio.sleep(.12)
            esito("booster, live e ship allo stesso istante", peggio < .3, f"scarto massimo {peggio * 1000:.0f} ms")
            v = await A.evaluate("prova.stato.booster.velocita"), await C.evaluate("prova.stato.nave.velocita"); esito("ogni schermo ha il suo stadio", 5000 < v[0] < v[1], f"{v[0]:.0f} e {v[1]:.0f} km/h")
            m = [await p.evaluate("[prova.video.muted, prova.player.attivo]") for p in P]; esito("audio solo su /live", m == [[True, False], [False, True], [True, False]], str(m))

            # ruolo cambiato al volo dal menu di /control
            await K.select_option("#elenco li:nth-child(3) select", "mission"); await C.wait_for_function("prova.ruolo === 'mission'"); await C.wait_for_timeout(1500); d = await C.evaluate("[document.querySelectorAll('.misura').length, document.querySelector('.mappa h2').textContent, document.querySelector('.linea-tempo .tempo').textContent]")
            esito("ship diventa missione: grafici, mappa nominale e tempo", d[0] >= 2 and "nominale" in d[1] and d[2].startswith("T+00:03"), str(d))
            if FUORI:
                for n, p in zip(("booster", "live", "mission"), P): await p.screenshot(path=FUORI / f"tre-{n}.png")
                await K.screenshot(path=FUORI / "control.png")

            # barra del tempo su /live
            pos = "prova.canale.stato.pos"; await B.mouse.move(640, 400); await B.mouse.move(644, 404); await B.wait_for_function("prova.barra.largo && prova.canale.stato.tratti[0].zero && document.querySelectorAll('.barra .evento').length > 5", timeout=15000)
            await c.post("/api/pausa", json={"si": True}); await B.wait_for_timeout(500); p0 = await B.evaluate("prova.canale.posizione()")
            for _ in range(6): await B.click("button[title^='Avanti di 10']", delay=5)
            await B.wait_for_timeout(1800); d = await B.evaluate("prova.canale.posizione()") - p0; esito("sei clic rapidi su +10 s", abs(d - 60) < 1.5, f"{d:+.1f} s")
            for _ in range(5): await B.keyboard.press("ArrowLeft")
            await B.wait_for_timeout(1800); d2 = await B.evaluate("prova.canale.posizione()") - p0; esito("cinque volte freccia sinistra", abs(d2 - 10) < 1.5, f"{d2:+.1f} s dal punto di partenza")
            q = await B.locator(".pista").bounding_box(); meta = await B.evaluate("[prova.barra.a, prova.barra.b]"); y = q["y"] + q["height"] / 2; await B.mouse.move(q["x"] + 200, y); await B.mouse.down(); await B.mouse.move(q["x"] + q["width"] * .7, y, steps=6); tm = time.time(); await B.wait_for_function("document.querySelector('.fumetto img').naturalWidth === 288", timeout=8000); tm = time.time() - tm; scritta = await B.inner_text(".fumetto b"); foto = await B.evaluate("document.querySelector('.fumetto img').naturalWidth")
            if FUORI: await B.screenshot(path=FUORI / "barra.png")
            await B.mouse.up(); await B.wait_for_timeout(2500); fermo = await B.evaluate("!prova.canale.stato.corre && !prova.canale.stato.attende && prova.video.paused && Math.abs(prova.hls.playingDate / 1000 - prova.canale.posizione()) < .2 && prova.stato.origine === 'WEBCAST'"); esito("in pausa il salto mostra il punto nuovo e resta in pausa", fermo); atteso = meta[0] + .7 * (meta[1] - meta[0]); d = await B.evaluate("prova.canale.posizione()") - atteso; esito("trascinamento: arriva dove indica, con T+ e miniatura", abs(d) < 2 and scritta.startswith("T+") and foto == 288, f"{d:+.2f} s, {scritta}, {(meta[1] - meta[0]) / q['width']:.2f} s per pixel, miniatura in {tm:.1f} s")
            await B.click(".barra .evento[title^='MAX Q']"); await B.wait_for_timeout(1500); T = await B.evaluate("prova.canale.posizione() - prova.canale.zero(prova.canale.posizione())"); esito("clic su MAX Q", 60 < T < 80, f"T+{T:.0f}")
            for testo, vero in (("T+8:00", 480), ("T-0:30", -30)):
                await B.fill(".vai input", testo); await B.keyboard.press("Enter"); await B.wait_for_timeout(1500); T = await B.evaluate("prova.canale.posizione() - prova.canale.zero(prova.canale.posizione())"); esito(f"campo «{testo}»", abs(T - vero) < 1.5, f"arriva a T{T:+.1f}")
            await B.mouse.move(q["x"] + 300, y); prima = await B.evaluate("prova.barra.b - prova.barra.a"); await B.mouse.wheel(0, -240); await B.wait_for_timeout(200); dopo = await B.evaluate("prova.barra.b - prova.barra.a"); await B.click("button[title^='Mostra tutto']"); await B.wait_for_timeout(200); tutto = await B.evaluate("[prova.barra.b - prova.barra.a, prova.barra.fondo()]"); esito("ingrandisci e mostra tutto", dopo < prima * .9 and abs(tutto[0] - tutto[1]) < 1, f"{prima:.0f} s -> {dopo:.0f} s -> {tutto[0]:.0f} s")
            await c.post("/api/pausa", json={"si": False}); await B.wait_for_timeout(300); await B.mouse.move(640, 20); await B.wait_for_timeout(4200); esito("comandi e cursore spariscono da soli", await B.evaluate("document.body.classList.contains('quieto') && getComputedStyle(document.querySelector('#comandi')).visibility === 'hidden' && getComputedStyle(document.body).cursor === 'none'"))

            # opzioni per tutti
            await K.click("[data-o=overlay]"); await B.wait_for_timeout(400); esito("grafica spenta da /control", await B.evaluate("getComputedStyle(document.querySelector('#hud')).visibility") == "hidden"); await K.click("[data-o=overlay]")

            # ingresso dei bracci: lo strumento e' sempre quello disegnato, anche nel mezzo secondo in cui l'angolo non si legge ancora
            await A.evaluate("""() => { window.visti = { foto: 0, torre: 0 }; const f = () => { for (const x of document.querySelectorAll('.quadro .braccia')) { visti.torre++; if (x.querySelector('.con-originale, image')) visti.foto++; } requestAnimationFrame(f); }; f(); }""")
            await c.post("/api/apri", json={"url": X + "2YRrVkRznZoApm", "profilo": "starship", "da": 2814.98 + 342}); await A.wait_for_function("prova.stato?.T > 347 && prova.stato.T < 360 && prova.stato.booster?.braccia", timeout=25000); v = await A.evaluate("window.visti"); esito("ingresso dei bracci: mai il ritaglio del webcast", v["foto"] == 0 and v["torre"] > 20, str(v))

            # cattura: i bracci della torre letti dal webcast compaiono tra gli strumenti e si chiudono sul booster
            await c.post("/api/apri", json={"url": X + "2YRrVkRznZoApm", "profilo": "starship", "da": 2814.98 + 377}); await A.wait_for_function("prova.canale.stato.hud === 'starship' && prova.stato?.booster?.braccia && prova.stato.T > 377", timeout=20000); x = await A.evaluate("prova.stato.booster.braccia")
            await A.wait_for_function("prova.stato?.booster?.braccia?.preso && document.querySelector('.quadro .braccia.chiusa')", timeout=16000); y = await A.evaluate("[prova.stato.T, prova.stato.booster.braccia.sx, prova.stato.booster.braccia.dx, document.querySelectorAll('.quadro .assetto').length, prova.stato.origine]")
            esito("cattura: bracci letti, chiusi e in vista", x["sx"] > 40 and 387 < y[0] < 391 and abs(y[1] - 8) < 4 and abs(y[2] + 5) < 4 and y[3] == 0 and y[4] == "WEBCAST", f"da {x['sx']:.0f}° a {y[1]:.0f}°/{y[2]:.0f}°, presa a T+{y[0]:.0f}")
            if FUORI: await A.screenshot(path=FUORI / "cattura.png")

            # salto sulla cattura: la grafica del webcast resta coperta anche mentre si aspetta la telemetria del punto nuovo
            await c.post("/api/vai", json={"valore": 2814.98 + 100}); await B.wait_for_function("prova.stato?.T > 100 && prova.stato.T < 130 && 'basso' in document.body.dataset", timeout=20000); await B.wait_for_timeout(600)
            await B.evaluate("""() => { window.scoperti = [0, 0]; const v = document.querySelector('#velo'), f = () => { scoperti[0]++; if (+getComputedStyle(v, '::before').opacity < .95) scoperti[1]++; requestAnimationFrame(f); }; f(); }""")
            await c.post("/api/vai", json={"valore": 2814.98 + 388}); await B.wait_for_function("prova.stato?.T > 389 && prova.stato.T < 400 && prova.stato.booster?.braccia?.preso", timeout=20000); v = await B.evaluate("window.scoperti"); esito("salto sulla cattura: grafica del webcast sempre coperta", v[0] > 30 and v[1] == 0, f"{v[1]} fotogrammi scoperti su {v[0]}")

            # direzione della nave: di scorcio, letta e disegnata, mai il ritaglio del webcast
            await c.post("/api/vai", json={"valore": 80802}); await B.wait_for_function("prova.stato?.T > 78100 && Number.isFinite(prova.stato.nave?.angolo)", timeout=25000); await B.wait_for_timeout(1500)
            v = await B.evaluate("[prova.stato.nave.angolo, prova.stato.nave.scorcio, document.querySelectorAll('.assetto image, .assetto .con-originale').length, prova.stato.viste.dx.interno, document.querySelectorAll('#hud .assetto:not(.ignoto) .ruota').length]"); esito("direzione della nave: letta e disegnata", -155 < v[0] < -130 and v[1] < .8 and v[2] == 0 and v[3] == "assetto:nave" and v[4] >= 1, str(v))
            if FUORI: await B.screenshot(path=FUORI / "nave-direzione.png")

            # Falcon Heavy: si legge solo l'orologio, i valori sono simulati e dichiarati
            await c.post("/api/apri", json={"url": X + "1jxXgBanvZeJZ", "profilo": "falcon-heavy", "da": 4086 + 60}); await A.wait_for_function("prova.canale.stato.hud === 'falcon-heavy' && prova.canale.stato.corre && prova.stato?.origine === 'SIMULATA'", timeout=20000); await A.wait_for_timeout(1500); x = await A.evaluate("[prova.stato.t - (prova.canale.posizione() - 4086.5), document.querySelector('.testa-missione .marca').textContent]")
            esito("Falcon Heavy: orologio vero, valori SIMULATA", abs(x[0]) < 1.5 and x[1] == "SIMULATA", str(x))
            if FUORI: await A.screenshot(path=FUORI / "heavy-booster.png")

            # Falcon 9 in orbita: velocita' e quota accanto all'orologio diventano i quadranti della nave
            await c.post("/api/apri", json={"url": X + "2gqOaJVRyzQolq", "profilo": "falcon-9", "da": 1465.6 + 545}); await B.wait_for_function("prova.stato?.T > 548 && prova.stato.T < 565 && prova.stato.viste.sx", timeout=25000); await B.wait_for_timeout(2500)
            v = await B.evaluate("[prova.stato.origine, prova.stato.viste.sx.esterno, prova.stato.nave.velocita, prova.stato.nave.quota, prova.stato.booster.velocita, getComputedStyle(document.querySelector('#velo'), '::before').opacity]"); esito("grafica compatta in orbita: letta e coperta", v[:2] == ["WEBCAST", "velocita:nave"] and abs(v[2] - 26863) < 4 and 251 < v[3] < 254 and v[4] is None and float(v[5]) > .95, str(v))
            if FUORI: await B.screenshot(path=FUORI / "compatta.png")

            # volo finito: sul cartello di chiusura non compaiono valori simulati
            await c.post("/api/apri", json={"url": X + "2LPQLRpKyvnjvj", "profilo": "falcon-9", "da": 716.2 + 573}); await B.wait_for_function("prova.stato?.origine === 'WEBCAST' && prova.stato.T > 573", timeout=20000); await B.wait_for_function("prova.stato?.T > 597", timeout=30000)
            v = await B.evaluate("[prova.stato.origine, prova.stato.nave?.velocita ?? null, prova.stato.viste.sx, document.querySelectorAll('#hud .simulata').length]"); esito("volo finito: nessun valore simulato", v == [None, None, None, 0], str(v))

            # fine del replay: riepilogo sullo schermo della missione
            await c.post("/api/apri", json={"url": X + "2LPQLRpKyvnjvj", "profilo": "falcon-9", "da": 1312}); await C.wait_for_function("!document.querySelector('#dopo').hidden && document.querySelectorAll('#dopo .numero').length > 1", timeout=30000); await C.wait_for_timeout(1500); f = await C.evaluate("[prova.canale.posizione(), prova.canale.stato.durata]"); esito("a fine replay compare il riepilogo e il tempo si ferma", abs(f[0] - f[1]) < .1, str(f))
            if FUORI: await C.wait_for_timeout(600); await C.screenshot(path=FUORI / "riepilogo.png")

            # riavvio del server: gli schermi tornano da soli, con lo stesso ruolo e numero
            prima = [await p.evaluate("[prova.ruolo, prova.canale.numero]") for p in P]; s.send_signal(signal.SIGINT); s.wait(10); await A.wait_for_function("!prova.canale.collegato"); avviso = await A.inner_text("#attesa"); s = server(); await su(c); t = time.time()
            await asyncio.gather(*(p.wait_for_function("prova.canale.collegato && !prova.canale.stato.aperta", timeout=15000) for p in P)); dopo = [await p.evaluate("[prova.ruolo, prova.canale.numero]") for p in P]; esito("riavvio del server: stessi ruoli e numeri", dopo == prima, f"«{avviso}», tornati in {time.time() - t:.1f} s: {dopo}")
            esito("nessun errore e nessuna richiesta esterna", not errori and not fuori, f"{errori[:3]} {fuori[:3]}"); await b.close()
        finally:
            s.send_signal(signal.SIGINT); s.wait(10)
    print(sum(esiti), "su", len(esiti)); sys.exit(not all(esiti))

asyncio.run(main())
