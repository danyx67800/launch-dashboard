"""Editor di calibrazione su un fotogramma vero (serve la rete e il server su 8138). Lavora sul profilo Falcon 9 e alla fine ripristina l'originale.
Uso: python test/calibrazione.py [cartella per le immagini]"""
import asyncio, glob, os, sys
from pathlib import Path

import httpx
from playwright.async_api import async_playwright

EXE = sorted(glob.glob(str(Path.home() / "Library/Caches/ms-playwright/chromium-*/chrome-mac*/*.app/Contents/MacOS/*")))[-1]
U = f"http://127.0.0.1:{os.environ.get('PORTA', 8138)}"; FUORI = Path(sys.argv[1]) if len(sys.argv) > 1 else None; esiti = []
def esito(nome, ok, nota=""): esiti.append(bool(ok)); print("OK  " if ok else "NO  ", nome, nota, flush=True)


async def main():
    async with async_playwright() as pw, httpx.AsyncClient(timeout=40, base_url=U) as c:
        if (await c.get("/api/calibrazione")).json()[0]["modificato"]:
            sys.exit("Il profilo Falcon 9 ha modifiche dell'utente: non le tocco.")
        b = await pw.chromium.launch(executable_path=EXE, args=["--headless=new"], ignore_default_args=["--headless"]); p = await b.new_page(viewport={"width": 1440, "height": 1040}); err = []
        p.on("pageerror", lambda e: err.append(str(e))); p.on("dialog", lambda d: asyncio.ensure_future(d.accept()))
        await c.post("/api/chiudi", json={}); await p.goto(U + "/calibra.html?profilo=falcon-9"); await p.wait_for_selector("html[data-pronto]"); esito("senza flusso lo dice", await p.is_visible("#niente"))
        r = await c.post("/api/apri", json={"url": "https://x.com/i/broadcasts/2LPQLRpKyvnjvj", "profilo": "falcon-9", "da": 717 + 250}); assert r.status_code == 200, r.text
        await asyncio.sleep(4); await c.post("/api/pausa", json={"si": True}); await p.click("#adesso"); await p.wait_for_function("document.querySelectorAll('#esito tr').length == 6"); await p.wait_for_timeout(300)
        righe = lambda: p.evaluate("[...document.querySelectorAll('#esito tr')].map(r => r.cells[1].textContent.trim())")
        r0 = await righe(); esito("legge il fotogramma", r0[0].startswith("SPEED 69") and r0[1] == "ALTITUDE 116" and "STAGE 1 / STAGE 2" in r0[5], r0)
        await p.select_option("#zona", "numero"); q = await p.locator(".scelta .z").bounding_box(); x, y = q["x"] + q["width"] / 2, q["y"] + q["height"] / 2
        await p.mouse.move(x, y); await p.mouse.down(); await p.mouse.move(x + 14, y + 9, steps=6); await p.mouse.up(); await p.wait_for_timeout(700); r1 = await righe(); esito("riquadro spostato: non legge e non inventa", all("non letto" in x for x in r1[:4]), r1[:4])
        if FUORI: await p.screenshot(path=FUORI / "calibra.png")
        await p.click("#annulla"); await p.wait_for_timeout(600); esito("annulla", (await righe())[:2] == r0[:2])
        m = await p.locator(".maniglia").bounding_box(); await p.mouse.move(m["x"] + 2, m["y"] + 2); await p.mouse.down(); await p.mouse.move(m["x"] + 8, m["y"] + 4, steps=4); await p.mouse.up(); w = float(await p.input_value("[data-c=w]")); esito("ridimensiona", w > 85, f"larghezza {w}"); await p.click("#annulla")
        await p.keyboard.press("ArrowRight"); await p.click("#salva"); await p.wait_for_function("document.querySelector('#modificato').textContent.startsWith('Modificato')", timeout=8000); await p.wait_for_timeout(500); esito("salva e continua a leggere", (await righe())[:2] == r0[:2], await p.inner_text("#avviso"))
        await p.fill("#testo", "1"); await p.click("#modulo button"); await p.wait_for_timeout(600); a = await p.inner_text("#avviso"); esito("rifiuta un testo che non torna", "Vedo 4 cifre" in a, a)
        await p.fill("#testo", r0[0].split()[-1]); await p.click("#modulo button"); await p.wait_for_function("document.querySelector('#avviso').textContent.startsWith('Imparate')", timeout=8000); await p.wait_for_timeout(1500); r2 = await righe(); esito("insegna le cifre", r2[:2] == r0[:2], f"{await p.inner_text('#avviso')} {r2[:2]}")
        await p.click("#originale"); await p.wait_for_function("document.querySelector('#modificato').textContent == 'Originale'", timeout=8000); esito("torna all'originale", not (await c.get("/api/calibrazione")).json()[0]["modificato"])
        await c.post("/api/chiudi", json={}); esito("nessun errore", not err, err[:3]); await b.close()
    print(sum(esiti), "su", len(esiti)); sys.exit(not all(esiti))

asyncio.run(main())
