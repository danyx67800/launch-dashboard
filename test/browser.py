"""Prove nel browser: sequenze, interruzioni, momenti, formati, fluidita'. Il server deve essere attivo sulla porta 8138 o su PORTA."""
import asyncio, glob, os, sys
from pathlib import Path
from playwright.async_api import async_playwright

EXE = sorted(glob.glob(str(Path.home() / 'Library/Caches/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell')))
PORTA = os.environ.get('PORTA', '8138')
U = f'http://127.0.0.1:{PORTA}/sim.html?pulito&'
FUORI = Path(sys.argv[1]) if len(sys.argv) > 1 else None
ESITI = []
def esito(n, ok, d=''): ESITI.append(ok); print('ok ' if ok else 'NO ', n, d)

async def apri(b, q='', w=1920, h=1080, **k):
    p = await b.new_page(viewport={'width': w, 'height': h}, **k); p.errori = []; p.fuori = []
    p.on('pageerror', lambda e: p.errori.append(str(e)))
    p.on('console', lambda m: p.errori.append(m.text) if m.type == 'error' else None)
    p.on('request', lambda r: p.fuori.append(r.url) if not r.url.startswith((f'http://127.0.0.1:{PORTA}', 'data:')) else None)
    await p.goto(U + q); await p.wait_for_selector('html[data-pronto]'); return p
foto = lambda p, n: p.screenshot(path=str(FUORI / f'{n}.png')) if FUORI else asyncio.sleep(0)
PAN = "(()=>{const s=prova.hud.sx;return{occupato:!!s.seq,vista:s.vista&&s.vista.esterno,montati:s.strumenti.children.length,disp:s.g.style.display}})()"

async def inversa(b):
    p = await apri(b, 't=180')
    await p.wait_for_timeout(2600); await p.evaluate("prova.regia.vai(191.6)"); await p.wait_for_timeout(700)
    await p.evaluate("prova.regia.vai(188)"); await p.wait_for_timeout(1500); s = await p.evaluate(PAN)
    esito('interruzione: torna alla vista di partenza', s['vista'] == 'motori:booster' and not s['occupato'] and s['montati'] == 2, s); esito('interruzione: nessun errore', not p.errori, p.errori[:2])
async def raffica(b):
    p = await apri(b, 't=-40')
    for t in (-9, 60, 192, -40, 346, 400, 500, -9, 192): await p.evaluate(f"prova.regia.vai({t})"); await p.wait_for_timeout(170)
    await p.evaluate("prova.regia.corre=false"); await p.wait_for_timeout(6000); s = await p.evaluate(PAN)
    n = await p.evaluate("document.getAnimations().filter(a=>a.playState==='running').length")
    esito('salti rapidi: stato finale corretto', s['vista'] == 'velocita:booster' and s['montati'] == 2 and not s['occupato'], s); esito('salti rapidi: nessuna animazione rimasta', n == 0 and not p.errori, (n, p.errori[:2]))
async def momenti(b, prof, tempi):
    p = await apri(b, f'profilo={prof}&t=-6')
    for t in tempi:
        await p.evaluate(f"prova.regia.vai({t})"); await p.wait_for_timeout(2700); await foto(p, f'm_{prof}_{t}')
    esito(f'momenti {prof}', not p.errori, p.errori[:3]); esito(f'nessuna richiesta esterna {prof}', not p.fuori, p.fuori[:2])
async def conto(b):
    p = await apri(b, 't=-20'); await p.wait_for_timeout(3500)
    await p.evaluate("prova.regia.hold()"); a = await p.evaluate("prova.regia.t"); await p.wait_for_timeout(1200); esito('hold: tempo fermo', a == await p.evaluate("prova.regia.t")); await foto(p, 'hold')
    await p.evaluate("prova.regia.hold();prova.regia.rinvio()"); await p.wait_for_timeout(1900); esito('rinvio: nuovo conto', await p.evaluate("prova.regia.t") < -600); await p.wait_for_timeout(1500); esito('rinvio: nota visibile', 'NUOVO T-0' in await p.evaluate("document.querySelector('.orologio-angolo .missione').textContent")); await foto(p, 'rinvio')
    await p.evaluate("prova.regia.vai(-6)"); await p.wait_for_timeout(2500); await p.evaluate("prova.regia.scrub()"); await p.wait_for_timeout(2600); s = await p.evaluate(PAN)
    esito('scrub: pannelli usciti', s['vista'] is None and s['disp'] == 'none' and s['montati'] == 0, s); await foto(p, 'scrub'); esito('scrub: nota visibile', 'SCRUB' in await p.evaluate("document.querySelector('.con-nota .nota')?.textContent||''")); esito('conto: nessun errore', not p.errori, p.errori[:2])
async def ridotte(b):
    p = await apri(b, 't=-10', reduced_motion='reduce'); await p.wait_for_timeout(2400)
    n = await p.evaluate("document.getAnimations().filter(a=>a.playState==='running').length"); s = await p.evaluate(PAN); esito('riduci animazioni: vista pronta, nulla in moto', n == 0 and s['vista'] == 'motori:booster', (n, s))
async def formato(b, n, w, h):
    p = await apri(b, 't=230', w, h); await p.wait_for_timeout(2800); await foto(p, n)
    r = await p.evaluate("""[...document.querySelectorAll('.lato .strumento, .orologio-centro')].every(e=>{const q=e.getBoundingClientRect();return q.left>=-2&&q.right<=innerWidth+2&&q.bottom<=innerHeight+2})"""); esito(f'formato {n}: tutto dentro lo schermo', r)

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=EXE[-1])
        await asyncio.gather(inversa(b), raffica(b), conto(b), ridotte(b),
            momenti(b, 'starship', (138, 141, 149.5, 320, 379, 389, 2500, 79900, 81124)), momenti(b, 'falcon-9', (30, 170, 395, 496, 910)), momenti(b, 'falcon-heavy', (30, 151.5, 200, 498)),
            formato(b, 'ultrawide', 2560, 1080), formato(b, 'verticale', 1080, 1920), formato(b, 'tablet', 1024, 768))
        await b.close()
asyncio.run(main()); print(f'{sum(ESITI)}/{len(ESITI)}'); sys.exit(0 if all(ESITI) else 1)
