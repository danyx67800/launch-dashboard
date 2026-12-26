// Traiettoria nominale sulla mappa: non e' una posizione letta dal webcast, e lo dice.
import { el } from './svg.js';
import { terre } from './globo.js';
import { curva, traccia } from './simulatore.js';
import { crea } from './testi.js';

export class Mappa {
  constructor(radice) {
    this.svg = el('svg', { preserveAspectRatio: 'xMidYMid slice', role: 'img', 'aria-label': 'Traiettoria nominale' }); this.coste = el('path', { class: 'coste' }); this.reticolo = el('path', { class: 'reticolo' }); this.rotta = el('path', { class: 'rotta' }); this.fatta = el('path', { class: 'rotta fatta' });
    this.rampa = el('circle', { class: 'rampa' }); this.ora = el('circle', { class: 'ora' }); this.svg.append(this.reticolo, this.coste, this.rotta, this.fatta, this.rampa, this.ora);
    this.titolo = crea('h2', '', 'Traiettoria nominale'); this.nota = crea('p'); radice.classList.add('mappa'); radice.append(crea('header', '', this.titolo), crea('div', 'box', this.svg), this.nota); this.box = radice.children[1];
    let d = ''; for (let x = -180; x <= 180; x += 30) d += `M${x} -90V90`; for (let y = -90; y <= 90; y += 30) d += `M-180 ${y}H180`; this.reticolo.setAttribute('d', d);
    terre().then((p) => this.coste.setAttribute('d', p.map((a) => { let q = '', u = null; for (const [lo, la] of a) { q += `${u === null || Math.abs(lo - u) > 180 ? 'M' : 'L'}${lo.toFixed(1)} ${(-la).toFixed(1)}`; u = lo; } return q; }).join('')));
    this.vista = null; new ResizeObserver(() => { this.scala = null; if (this.vista) this._inquadra(this.vista, true); }).observe(this.box);
  }
  _dove(T) { const p = this.p; return T < p.orbita.t0 ? [this.lat(T), this.lon(T)] : traccia(p.orbita, T); }
  _linea(da, a, n) { let d = '', u = null; for (let i = 0; i <= n; i++) { const [la, lo] = this._dove(da + (a - da) * i / n); d += `${u === null || Math.abs(lo - u) > 180 ? 'M' : 'L'}${lo.toFixed(2)} ${(-la).toFixed(2)}`; u = lo; } return d; }
  _inquadra(v, subito) {
    const w = this.box.clientWidth, h = this.box.clientHeight; if (!w || !h) return;
    let [x, y, L, H] = v; if (L / H < w / h) { const n = H * w / h; if (n > 360) { const alta = 360 * h / w; y = Math.max(-84, Math.min(84 - alta, -(this.latitudine ?? 0) - alta / 2)); x = -180; L = 360; H = alta; } else { x -= (n - L) / 2; L = n; } } else { const n = L * h / w; y -= (n - H) / 2; H = n; }
    const meta = [x, y, L, H], prima = this.adesso; cancelAnimationFrame(this.moto); const metti = (m) => { this.adesso = m; this.svg.setAttribute('viewBox', m.map((q) => q.toFixed(2)).join(' ')); const u = m[2] / w; this.rampa.setAttribute('r', 5 * u); this.ora.setAttribute('r', 6 * u); };
    if (!prima || subito || this.ridotte) { metti(meta); return; }
    const t0 = performance.now(), giro = (t) => { const k = Math.min(1, (t - t0) / 1600), e = k * k * (3 - 2 * k); metti(prima.map((q, i) => q + (meta[i] - q) * e)); if (k < 1) this.moto = requestAnimationFrame(giro); }; this.moto = requestAnimationFrame(giro);
  }
  disegna(p, T, lancio) {
    const chiave = p.id + (lancio?.id ?? '');
    if (chiave !== this.chiave) {
      this.chiave = chiave; this.p = p; this.lat = curva(p.salita.map((q) => [q[0], q[1]])); this.lon = curva(p.salita.map((q) => [q[0], q[2]]));
      const [, la, lo] = p.salita[0], r = Number.isFinite(lancio?.lat) ? [lancio.lat, lancio.lon] : [la, lo]; this.stessa = Math.hypot(r[0] - la, r[1] - lo) < 1.5; this.r = r;
      this.rampa.setAttribute('cx', r[1]); this.rampa.setAttribute('cy', -r[0]); this.rotta.setAttribute('d', this.stessa ? this._linea(0, p.orbita.t0, 40) + this._linea(p.orbita.t0, p.orbita.t0 + p.orbita.periodo, 180) : '');
      this.nota.textContent = this.stessa ? 'Rotta tipica del vettore, non una posizione letta dal webcast.' : `Rampa: ${lancio.luogo}. Per questa rampa non c'è una rotta nominale.`; this.vista = null; this.fatta.setAttribute('d', '');
      this.ora.style.display = 'none';
    }
    const vola = this.stessa && T !== null && T > 0, ascesa = !vola || T < p.orbita.t0 + 40; if (!ascesa) this.latitudine = Math.round(this._dove(T)[0] / 10) * 10; const nome = ascesa ? 'salita' : `orbita ${this.latitudine}`;
    if (nome !== this.nomeVista || !this.vista) { this.nomeVista = nome; if (ascesa) { const la = this.stessa ? p.salita.map((q) => q[1]) : [this.r[0]], lo = this.stessa ? p.salita.map((q) => q[2]) : [this.r[1]]; const x1 = Math.min(...lo) - 9, x2 = Math.max(...lo) + 9, y1 = -Math.max(...la) - 7, y2 = -Math.min(...la) + 7; this.vista = [x1, y1, x2 - x1, y2 - y1]; } else this.vista = [-180, -75, 360, 150]; this._inquadra(this.vista, !this.adesso); }
    if (vola !== this.vola) { this.vola = vola; this.ora.style.display = vola ? '' : 'none'; }
    if (vola && Math.abs(T - (this.T ?? -1e9)) > .5) { this.T = T; const [la, lo] = this._dove(T); this.ora.setAttribute('cx', lo); this.ora.setAttribute('cy', -la); const o = p.orbita, da = Math.max(0, T - o.periodo * .9); this.fatta.setAttribute('d', da < o.t0 ? this._linea(da, Math.min(T, o.t0), 30) + (T > o.t0 ? this._linea(o.t0, T, 120) : '') : this._linea(da, T, 150)); } else if (!vola) { this.T = null; this.fatta.setAttribute('d', ''); }
  }
}
