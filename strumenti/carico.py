"""Misura CPU, memoria e puntualita' della lettura in un container gia' avviato, con sempre meno CPU a disposizione.

    python strumenti/carico.py <container> <http://indirizzo:porta> [quote...]
"""
import json, os, subprocess, sys, time
import httpx

NOME, U = sys.argv[1:3]; QUOTE = [float(x) for x in sys.argv[3:]] or [4, 1, .5]
DOCKER = os.environ.get("DOCKER", "docker"); X = "https://x.com/i/broadcasts/"
VOLI = {"Starship F16": (X + "2YRrVkRznZoApm", 2814 + 60), "Falcon 9 LF-04": (X + "2LPQLRpKyvnjvj", 716 + 60)}


def d(*a): return subprocess.run([DOCKER, *a], capture_output=True, text=True, check=True).stdout


def cpu():
    t = d("exec", NOME, "sh", "-c", "head -1 /sys/fs/cgroup/cpu.stat; cat /sys/fs/cgroup/memory.current; grep ^anon /sys/fs/cgroup/memory.stat | head -1").split()
    return time.time(), int(t[1]) / 1e6, int(t[2]) / 2**20, int(t[4]) / 2**20


with httpx.Client(base_url=U, timeout=90) as c:
    for volo, (url, da) in list(VOLI.items())[:int(os.environ.get('VOLI', 2))]:
        for q in QUOTE:
            d("update", "--cpus", str(q), NOME)
            c.post("/api/chiudi", json={}); t = time.time(); r = c.post("/api/apri", json={"url": url, "da": da}); r.raise_for_status(); aperto = time.time() - t
            time.sleep(8); a = cpu(); minimo, rss = 99, 0
            for _ in range(8):
                time.sleep(1); m = c.get("/api/misure").json(); minimo = min(minimo, m.get("anticipo_s", 99)); rss = max(rss, cpu()[3])
            b = cpu(); print(f"{volo:15} quota {q:<4} apertura {aperto:4.1f} s  CPU {100 * (b[1] - a[1]) / (b[0] - a[0]):5.1f}% di un core  memoria {rss:4.0f} MB  anticipo minimo {minimo} s, finale {m['anticipo_s']} s  {m['al_secondo']} letture/s, {m['letture']['lette']} su {m['letture']['attese']}, segmenti persi {m['segmenti_persi']}", flush=True)
    d("update", "--cpus", str(QUOTE[0]), NOME); c.post("/api/chiudi", json={})
