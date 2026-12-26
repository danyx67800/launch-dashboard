// Simulatore offline: funzione pura del tempo di missione. Stesso t, stesso stato.
// I valori sono nominali e lo stato e' sempre marcato SIMULATA.
import { motori } from './motori.js';

const RAD = Math.PI / 180;

/** Interpolazione cubica monotona (Fritsch-Carlson): niente oscillazioni tra i nodi. */
export function curva(nodi) {
  const n = nodi.length, x = nodi.map((p) => p[0]), y = nodi.map((p) => p[1]);
  const d = [], m = new Array(n).fill(0);
  for (let i = 0; i < n - 1; i++) d.push((y[i + 1] - y[i]) / (x[i + 1] - x[i]));
  if (n > 1) { m[0] = d[0]; m[n - 1] = d[n - 2]; }
  for (let i = 1; i < n - 1; i++) m[i] = d[i - 1] * d[i] <= 0 ? 0 : 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]);
  return (t) => {
    if (t <= x[0]) return y[0];
    if (t >= x[n - 1]) return y[n - 1];
    let a = 0, b = n - 1;
    while (b - a > 1) { const c = (a + b) >> 1; if (x[c] <= t) a = c; else b = c; }
    const h = x[b] - x[a], s = (t - x[a]) / h, s2 = s * s, s3 = s2 * s;
    return y[a] * (2 * s3 - 3 * s2 + 1) + h * m[a] * (s3 - 2 * s2 + s) + y[b] * (3 * s2 - 2 * s3) + h * m[b] * (s3 - s2);
  };
}

const gradino = (nodi, t) => { let v = nodi[0][1]; for (const [q, x] of nodi) { if (q <= t) v = x; else break; } return v; };
const tra = (finestre, t) => (finestre ?? []).some(([a, b]) => t >= a && t < b);

/** Punto a terra su un'orbita circolare, tenendo conto della rotazione terrestre. */
export function traccia({ t0, lat, lon, azimut, periodo }, t) {
  const d = 2 * Math.PI * (t - t0) / periodo, f = lat * RAD, a = azimut * RAD;
  const la = Math.asin(Math.sin(f) * Math.cos(d) + Math.cos(f) * Math.sin(d) * Math.cos(a));
  const lo = lon * RAD + Math.atan2(Math.sin(a) * Math.sin(d) * Math.cos(f), Math.cos(d) - Math.sin(f) * Math.sin(la)) - (t - t0) * 7.2921e-5;
  return [la / RAD, ((lo / RAD + 540) % 360) - 180];
}

export class Simulatore {
  constructor(profilo) {
    this.p = profilo;
    this.gruppi = {};
    for (const s of ['booster', 'nave']) {
      const m = motori(profilo.veicolo[s].motori), gr = [];
      m.forEach((e, i) => { (gr[e.gruppo] ??= []).push(i); });
      this.gruppi[s] = { gr, n: m.length };
    }
    this.f = {};
    for (const s of ['booster', 'nave']) for (const k of ['velocita', 'quota', 'propellente', 'angolo', 'braccia', 'zampe']) {
      const nodi = profilo[s][k];
      if (nodi) (this.f[s] ??= {})[k] = curva(nodi);
    }
    this.luogo = ['lat', 'lon'].map((_, i) => curva(profilo.salita.map((q) => [q[0], q[1 + i]])));
  }

  _accesi(stadio, t) {
    const { gr, n } = this.gruppi[stadio], v = gradino(this.p[stadio].motori, t), a = new Array(n).fill(false);
    v.forEach((q, k) => {
      if (q === null) gr[k].forEach((i) => { a[i] = null; });
      else if (Array.isArray(q)) q.forEach((j) => { a[gr[k][j]] = true; });
      else for (let j = 0; j < q; j++) a[gr[k][j]] = true;
    });
    return a;
  }

  _pila(s, t) {
    const v = this.p.veicolo[s];
    return v.laterali && t >= v.laterali[0] ? v.laterali[1] : v.pila ?? v.sagoma;
  }

  /** I due bracci si muovono uno dopo l'altro; il veicolo risulta preso poco dopo la chiusura. null finche' la torre non serve. */
  _braccia(s, t) {
    const n = this.p[s].braccia, f = this.f[s].braccia; if (!n || t < n[0][0]) return null;
    return { sx: 50 * (1 - f(t - 1.5)), dx: 50 * (1 - f(t)), preso: t >= n.at(-1)[0] + 2.5 };
  }

  _stadio(s, t) {
    const p = this.p[s], f = this.f[s], v = (k) => (f[k] ? f[k](t) : null);
    // accelerazione avvertita: spinta reale piu' la componente di peso lungo l'asse finche' un motore spinge o si sta sulla rampa
    const dv = (f.velocita(t + 0.5) - f.velocita(t - 0.5)) / 3.6 / 9.81, accesi = this._accesi(s, t), pila = t < this.p.separazione ? this._accesi('booster', t) : accesi;
    const gforza = t < 0 ? 1 : pila.some(Boolean) ? Math.abs(dv) + Math.abs(Math.cos((f.angolo?.(t) ?? 90) * RAD)) : v('quota') < 60 ? Math.abs(dv) : 0;
    return {
      gforza, velocita: Math.max(0, v('velocita')), quota: Math.max(0, v('quota')), propellente: v('propellente'), angolo: v('angolo'),
      motori: accesi, sagoma: t < this.p.separazione ? this._pila(s, t) : this.p.veicolo[s].sagoma,
      rientro: tra(p.rientro, t), braccia: this._braccia(s, t), zampe: v('zampe') ?? 0,
    };
  }

  stato(t) {
    const p = this.p, nave = this._stadio('nave', t);
    nave.luogo = t < p.orbita.t0 ? [this.luogo[0](t), this.luogo[1](t)] : traccia(p.orbita, t);
    if (p.carico) nave.carico = { totale: p.carico.totale, rilasciati: t < p.carico.da ? 0 : Math.min(p.carico.totale, 1 + Math.floor((t - p.carico.da) / p.carico.ogni)) };
    const v = [...p.viste].reverse().find((q) => q.t <= t) ?? p.viste[0];
    return { t, origine: 'SIMULATA', fase: t < 0 ? 'conto' : 'volo', missione: p.missione, veicolo: p.veicolo, eventi: p.eventi,
      orologio: v.orologio ?? 'centro', viste: { sx: v.sx ?? null, dx: v.dx ?? null }, booster: this._stadio('booster', t), nave };
  }
}

/** Regia della prova: scorre il tempo e aggiunge hold, scrub e rinvii. */
export class Regia {
  constructor(sim, t = -35) { this.sim = sim; this.t = t; this.passo = 1; this.corre = true; this.fase = null; this.nota = null; }
  avanza(ms) {
    if (this.rulla) {
      const r = this.rulla; r.fatto = Math.min(1, r.fatto + ms / 1400);
      const e = 1 - (1 - r.fatto) ** 3; this.t = r.da + (r.a - r.da) * e;
      if (r.fatto === 1) { this.rulla = null; this.scade = 5000; }
      return;
    }
    if (this.scade && (this.scade -= ms) <= 0) { this.scade = 0; this.nota = null; }
    if (this.corre && !this.fase) this.t += (ms / 1000) * this.passo;
  }
  vai(t) { this.t = t; this.fase = null; this.nota = null; this.rulla = null; this.scade = 0; }
  hold() { this.scade = 0; this.rulla = null; if (this.fase === 'hold') { this.fase = null; this.nota = null; } else if (this.t < 0) { this.fase = 'hold'; this.nota = 'HOLD \u00b7 CONTO ALLA ROVESCIA FERMO'; } }
  scrub() { this.scade = 0; this.rulla = null; if (this.t < 0 || this.fase === 'scrub') { const via = this.fase === 'scrub'; this.fase = via ? null : 'scrub'; this.nota = via ? null : 'SCRUB \u00b7 LANCIO ANNULLATO'; } }
  rinvio(s = 600) { if (this.t < 0) { this.fase = null; this.rulla = { da: this.t, a: this.t - s, fatto: 0 }; this.nota = `NUOVO T-0 \u00b7 +${Math.round(s / 60)} MIN`; } }
  stato() {
    const s = this.sim.stato(this.t);
    if (this.fase) s.fase = this.fase;
    if (this.fase === 'scrub') s.viste = { sx: null, dx: null };
    s.nota = this.nota;
    return s;
  }
}
