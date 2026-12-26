"""Aggiornamento dell'app con il browser gia' aperto: nessuna scheda deve restare con i file della versione precedente.
Accende da sola i server che le servono, sulla porta 8146 e seguenti. Uso: python test/aggiornamento.py"""
import asyncio, glob, os, shutil, subprocess, sys, tarfile, io, tempfile
from pathlib import Path

import httpx
from playwright.async_api import async_playwright

RADICE = Path(__file__).parents[1]; EXE = sorted(glob.glob(str(Path.home() / "Library/Caches/ms-playwright/chromium-*/chrome-mac*/*.app/Contents/MacOS/*")))[-1]
CASA = Path(tempfile.mkdtemp()); esiti = []
def esito(nome, ok, nota=""): esiti.append(bool(ok)); print("OK  " if ok else "NO  ", nome, nota, flush=True)


def versione(nome):
    d = CASA / nome
    if nome.startswith("v"):
        tarfile.open(fileobj=io.BytesIO(subprocess.run(["git", "archive", nome, "app"], cwd=RADICE, stdout=subprocess.PIPE, check=True).stdout)).extractall(d, filter="data")
    else:
        shutil.copytree(RADICE / "app", d / "app", ignore=shutil.ignore_patterns("__pycache__"))
    if nome == "successiva":
        f = d / "app/web/js/schermo.js"; f.write_text(f.read_text() + "\nwindow.successiva = true;\n")
    return d


async def su(d, porta):
    s = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.server:app", "--port", str(porta), "--log-level", "error"], cwd=d, env={**os.environ, "DATI": str(CASA / f"dati{porta}"), "LANCI": "no"})
    async with httpx.AsyncClient() as c:
        for _ in range(80):
            try: await c.get(f"http://127.0.0.1:{porta}/salute"); return s
            except httpx.HTTPError: await asyncio.sleep(.1)

async def giu(s): s.terminate(); await asyncio.to_thread(s.wait, 10)


async def caso(pw, porta, prima, dopo, modo, pagina):
    U = f"http://127.0.0.1:{porta}"; s = await su(CASA / prima, porta)
    c = await pw.chromium.launch_persistent_context(tempfile.mkdtemp(dir=CASA), executable_path=EXE, args=["--headless=new"], ignore_default_args=["--headless"])
    try:
        p = c.pages[0]; await p.goto(f"{U}/{pagina}"); await p.wait_for_selector("html[data-pronto]"); await p.wait_for_timeout(600)
        if modo != "aperta": await p.goto("data:text/html,altrove")
        await giu(s); s = await su(CASA / dopo, porta); caricamenti = []; p.on("domcontentloaded", lambda *_: caricamenti.append(1))
        if modo == "indietro": await p.go_back()
        if modo == "indirizzo": await p.goto(f"{U}/{pagina}")
        await p.wait_for_timeout(5500); await p.wait_for_selector("html[data-pronto]")
        async with httpx.AsyncClient() as h: attesa = (await h.get(f"{U}/{pagina}")).text.split('data-pagine="')[1].split('"')[0]
        v = await p.evaluate("[document.documentElement.dataset.pagine ?? null, performance.getEntriesByType('resource').map((r) => new URL(r.name)).filter((u) => /\\.(js|css)$/.test(u.pathname)).map((u) => u.pathname), window.successiva ?? false]")
        ok = v[0] == attesa and v[1] and all(x.startswith(f"/v/{attesa}/") for x in v[1]) and len(caricamenti) <= 2 and (dopo != "successiva" or pagina != "live" or v[2])
        esito(f"{prima} -> {dopo}, /{pagina}, {modo}", ok, f"{len(caricamenti)} caricamenti" if ok else str((v[0], attesa, v[1][:3], len(caricamenti))))
    finally:
        await c.close(); await giu(s)


async def main():
    for n in ("v1.0.1", "v1.0.2", "nuova", "successiva"): versione(n)
    casi = [(a, b, m, "live") for a, b in (("v1.0.1", "nuova"), ("v1.0.2", "nuova"), ("nuova", "successiva")) for m in ("aperta", "indietro", "indirizzo")] + [("v1.0.2", "nuova", "indietro", "control"), ("nuova", "successiva", "indietro", "control"), ("nuova", "successiva", "aperta", "telemetria")]
    async with async_playwright() as pw:
        async def fila(k):
            for x in casi[k::3]: await caso(pw, 8146 + k, *x)
        await asyncio.gather(*(fila(k) for k in range(3)))
    shutil.rmtree(CASA, ignore_errors=True); print(sum(esiti), "su", len(esiti)); sys.exit(not all(esiti))

asyncio.run(main())
