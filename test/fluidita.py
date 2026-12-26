"""Misura fotogrammi e costo JS durante le tre sequenze, con Chromium completo e GPU. Server attivo sulla porta 8139."""
import asyncio, glob, json, os
from pathlib import Path
from playwright.async_api import async_playwright
EXE = sorted(glob.glob(str(Path.home() / 'Library/Caches/ms-playwright/chromium-*/chrome-mac*/*.app/Contents/MacOS/*')))[-1]
JS = """async()=>{const r=[];for(const [n,t] of [['1 timeline',-28.6],['2 motori',-8.9],['3 cambio',191.3],['volo',60]]){
 const h=prova.hud,o=Object.getPrototypeOf(h).disegna,js=[];h.disegna=function(s){const a=performance.now();o.call(h,s);js.push(performance.now()-a)};
 prova.regia.vai(t);const d=[];let p=null;const fine=performance.now()+3500;
 await new Promise(k=>{const f=x=>{if(p!==null)d.push(x-p);p=x;performance.now()<fine?requestAnimationFrame(f):k()};requestAnimationFrame(f)});
 delete h.disegna;const q=(a,z)=>+[...a].sort((x,y)=>x-y)[Math.floor(a.length*z)].toFixed(2);
 r.push({n,fps:+(1000*d.length/d.reduce((a,b)=>a+b,0)).toFixed(1),p99:q(d,.99),persi:d.filter(x=>x>25).length,su:d.length,js50:q(js,.5),js99:q(js,.99)})}return r}"""
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=EXE, args=['--headless=new', '--enable-gpu'], ignore_default_args=['--headless', '--disable-gpu'])
        p = await b.new_page(viewport={'width': 1920, 'height': 1080}); await p.goto('http://127.0.0.1:'+os.environ.get('PORTA','8139')+'/sim.html?pulito&t=-31'); await p.wait_for_selector('html[data-pronto]')
        print(await p.evaluate("(()=>{const g=document.createElement('canvas').getContext('webgl'),e=g&&g.getExtension('WEBGL_debug_renderer_info');return e?g.getParameter(e.UNMASKED_RENDERER_WEBGL):'senza webgl'})()"))
        for r in await p.evaluate(JS): print(json.dumps(r))
        c = await p.context.new_cdp_session(p); await c.send('Emulation.setCPUThrottlingRate', {'rate': 6}); print('CPU rallentata 6x')
        for r in await p.evaluate(JS): print(json.dumps(r))
        await b.close()
asyncio.run(main())
