// Grafico a linee nel tempo: una grandezza, due stadi, profilo nominale tratteggiato, lettura al passaggio.
import { el } from './svg.js';
import { conT, crea, nf } from './testi.js';

export const TINTE = { booster: '#5a8fd6', nave: '#b98645' };
const M = { su: 12, giu: 26, sx: 30, dx: 62 };
const tondo = (x) => { const e = 10 ** Math.floor(Math.log10(x)), m = x / e; return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 2.5 ? 2.5 : m <= 5 ? 5 : 10) * e; };
const TEMPI = [10, 30, 60, 120, 300, 600, 1200, 1800, 3600, 7200, 14400, 21600, 43200];

export class Grafico {
  /** @param opz {titolo, unita, chiave: 'v'|'q', cifre} */
  constructor(radice, opz) {
    this.opz = opz; this.dati = []; this.nominali = {}; this.nomi = { booster: 'Stage 1', nave: 'Stage 2' }; this.da = 0; this.a = 600; this.adesso = null; this.vede = { booster: true, nave: true };
    this.svg = el('svg', { role: 'img' }); this.titolo = crea('h2', '', `${opz.titolo} `, crea('small', '', opz.unita)); this.legenda = crea('div', 'legenda'); this.box = crea('div', 'box', this.svg); this.info = crea('div', 'info'); this.info.hidden = true; this.box.append(this.info);
    radice.classList.add('grafico'); radice.append(crea('header', '', this.titolo, this.legenda), this.box); this.radice = radice;
    new ResizeObserver(() => { this.l = this.box.clientWidth; this.h = this.box.clientHeight; this.disegna(); }).observe(this.box);
    this.box.addEventListener('pointermove', (e) => { const r = this.box.getBoundingClientRect(); this._indica((e.clientX - r.left - M.sx) / (this.l - M.sx - M.dx)); }); this.box.addEventListener('pointerleave', () => this._indica(null));
  }
  /** nominali: {booster: f(T), nave: f(T), fino: {booster, nave}} */
  imposta(x) { Object.assign(this, x); this.disegna(); }
  _punti(k) { const c = (k === 'booster' ? 'b' : 'n') + this.opz.chiave; return this.dati.filter((p) => p[c] !== undefined && p.T >= this.da && p.T <= this.a && (this.adesso === null || p.T <= this.adesso + .5)).map((p) => [p.T, p[c]]); }

  disegna() {
    const { l, h, svg } = this; if (!l || !h || l < 80 || h < 50) return;
    const L = l - M.sx - M.dx, H = h - M.su - M.giu, serie = {}, nom = {}; let max = 0;
    for (const k of ['booster', 'nave']) {
      serie[k] = this.vede[k] ? this._punti(k) : []; nom[k] = [];
      const f = this.vede[k] && this.nominali[k]; if (f) { const fino = Math.min(this.a, this.nominali.fino?.[k] ?? this.a), n = 120, da = Math.max(this.da, 0); for (let i = 0; i <= n && fino > da; i++) { const T = da + (fino - da) * i / n; nom[k].push([T, Math.max(0, f(T))]); } }
      for (const [, v] of [...serie[k], ...nom[k]]) max = Math.max(max, v);
    }
    const passo = tondo(Math.max(max, 1) * 1.02 / (H > 150 ? 4 : 2)), cima = Math.ceil(Math.max(max, 1) * 1.02 / passo) * passo;
    this.x = (T) => M.sx + (T - this.da) / (this.a - this.da) * L; this.y = (v) => M.su + H - v / cima * H;
    const pezzi = [], num = nf(this.opz.cifre ?? 0);
    for (let v = 0; v <= cima + 1e-6; v += passo) { pezzi.push(el('line', { class: v ? 'griglia' : 'base', x1: M.sx, x2: M.sx + L, y1: this.y(v), y2: this.y(v) })); const t = el('text', { class: 'asse', x: M.sx + L + 8, y: this.y(v) + 4 }); t.textContent = num.format(v); pezzi.push(t); }
    const st = TEMPI.find((s) => s / (this.a - this.da) * L >= 74) ?? 86400;
    for (let T = Math.ceil(this.da / st) * st; T <= this.a; T += st) { const t = el('text', { class: 'asse', x: this.x(T), y: h - 7, 'text-anchor': 'middle' }); t.textContent = conT(T); pezzi.push(t); }
    const linea = (p, buco) => { let d = '', prima = null; for (const [T, v] of p) { d += `${prima === null || T - prima > buco ? 'M' : 'L'}${this.x(T).toFixed(1)} ${this.y(v).toFixed(1)}`; prima = T; } return d; };
    for (const k of ['nave', 'booster']) if (nom[k].length) pezzi.push(el('path', { class: 'nominale', d: linea(nom[k], 1e9), stroke: TINTE[k] }));
    const capi = [], buco = Math.max(15, (this.a - this.da) / 60);
    for (const k of ['nave', 'booster']) if (serie[k].length) {
      pezzi.push(el('path', { class: 'misura', d: linea(serie[k], buco), stroke: TINTE[k] })); const [T, v] = serie[k].at(-1); capi.push([this.x(T), this.y(v), k]); pezzi.push(el('circle', { class: 'capo', cx: this.x(T), cy: this.y(v), r: 4, fill: TINTE[k] }));
    }
    // il nome accanto alla linea, se le due estremita' non si toccano
    if (capi.length < 2 || Math.abs(capi[0][1] - capi[1][1]) > 18) for (const [x, y, k] of capi) { const destra = x < M.sx + L * .72, t = el('text', { class: 'nome-linea', x: x + (destra ? 9 : -9), y: y + (destra ? 4 : -8), 'text-anchor': destra ? 'start' : 'end' }); t.textContent = this.nomi[k]; pezzi.push(t); }
    this.serie = serie; this.nom = nom; this.guida = el('line', { class: 'guida', y1: M.su, y2: M.su + H, visibility: 'hidden' }); pezzi.push(this.guida);
    svg.setAttribute('viewBox', `0 0 ${l} ${h}`); svg.setAttribute('aria-label', `${this.opz.titolo} nel tempo, ${this.opz.unita}`); svg.replaceChildren(...pezzi);
    const misure = serie.booster.length || serie.nave.length, qualche = nom.booster.length || nom.nave.length, voci = [];
    for (const k of ['booster', 'nave']) if (this.vede[k]) { const i = crea('i'); i.style.background = TINTE[k]; voci.push(crea('span', '', i, this.nomi[k])); }
    if (qualche) voci.push(crea('span', '', crea('i', 'tratto'), 'nominale'));
    if (!misure) voci.push(crea('span', 'nessuna', 'nessuna lettura ancora'));
    const c = voci.map((v) => v.textContent).join('|'); if (c !== this.voci) { this.voci = c; this.legenda.replaceChildren(...voci); }
    if (this.f !== undefined && this.f !== null) this._indica(this.f);
  }

  _indica(f) {
    this.f = f; if (f === null || f < 0 || f > 1 || !this.serie) { this.info.hidden = true; this.guida?.setAttribute('visibility', 'hidden'); this.f = null; return; }
    const T = this.da + f * (this.a - this.da), num = nf(this.opz.cifre ?? 0), righe = [], vicino = (p) => p.length ? p.reduce((a, b) => (Math.abs(b[0] - T) < Math.abs(a[0] - T) ? b : a)) : null, soglia = Math.max(12, (this.a - this.da) / 100);
    for (const k of ['booster', 'nave']) {
      const m = vicino(this.serie[k]), n = vicino(this.nom[k]), i = crea('i'); i.style.background = TINTE[k];
      if (m && Math.abs(m[0] - T) <= soglia) righe.push(crea('div', '', i, crea('b', '', num.format(m[1])), ` ${this.nomi[k]}`)); else if (n && Math.abs(n[0] - T) <= soglia) righe.push(crea('div', 'nom', i, crea('b', '', num.format(n[1])), ` ${this.nomi[k]}, nominale`));
    }
    this.info.replaceChildren(crea('strong', '', conT(T)), ...(righe.length ? righe : [crea('div', 'nom', 'nessuna lettura')])); this.info.hidden = false;
    const x = this.x(T); this.guida.setAttribute('x1', x); this.guida.setAttribute('x2', x); this.guida.setAttribute('visibility', 'visible'); const w = this.info.offsetWidth; this.info.style.transform = `translateX(${Math.min(Math.max(0, x + (x > this.l / 2 ? -w - 12 : 12)), this.l - w)}px)`;
  }
}
