"""Preme ogni pulsante del simulatore con tutti i vettori e controlla che non ci siano errori. Server attivo sulla porta 8139 o su PORTA."""
import asyncio, glob, os, sys
from pathlib import Path
from playwright.async_api import async_playwright
EXE = sorted(glob.glob(str(Path.home() / 'Library/Caches/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell')))[-1]
async def uno(b, prof):
    p = await b.new_page(viewport={'width': 1920, 'height': 1080}); err = []; p.on('pageerror', lambda e: err.append(str(e)))
    await p.goto(f'http://127.0.0.1:{os.environ.get("PORTA", "8139")}/sim.html?profilo={prof}&t=-40'); await p.wait_for_selector('html[data-pronto]'); visti = []
    for x in await p.query_selector_all('button'):
        n = (await x.inner_text()).strip()
        if n == 'Nascondi' or not await x.is_visible(): continue
        await x.click(timeout=3000); await p.wait_for_timeout(900)
        s = await p.evaluate("[prova.regia.t, prova.regia.fase]"); visti.append(f'{n}={s[0]:.0f}' + (f'/{s[1]}' if s[1] else ''))
        if n in ('Pausa', 'Hold', 'Scrub'): await x.click()
    await p.keyboard.press('h'); nascosto = not await p.is_visible('button >> nth=1'); print('ok ' if not err and nascosto else 'NO ', prof, err[:2], 'tasto H', nascosto, '|', ', '.join(visti)); return not err and nascosto
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=EXE); r = await asyncio.gather(*(uno(b, x) for x in ('starship', 'falcon-9', 'falcon-heavy'))); await b.close(); return all(r)
sys.exit(0 if asyncio.run(main()) else 1)
