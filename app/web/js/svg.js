const NS = 'http://www.w3.org/2000/svg';

export function el(nome, attributi = {}, ...figli) {
  const e = document.createElementNS(NS, nome);
  for (const [k, v] of Object.entries(attributi)) if (v !== undefined && v !== null) e.setAttribute(k, v);
  for (const f of figli.flat()) if (f) e.append(f);
  return e;
}
export const g = (classe, ...figli) => el('g', { class: classe }, ...figli);
export const posto = (x, y, ...figli) => el('g', { transform: `translate(${x} ${y})` }, ...figli);
/** Le lettere del webcast sono piu' larghe del font incluso: `largo` le allarga in orizzontale. */
export function testo(classe, x, y, t, { largo = 1.1, ...extra } = {}) {
  const e = el('text', { class: classe, x: (x / largo).toFixed(2), y, transform: `scale(${largo} 1)`, ...extra });
  e.textContent = t;
  return e;
}

/** Punto su una circonferenza: 0 gradi in basso, senso orario. */
export const polo = (r, gradi) => { const a = gradi * Math.PI / 180; return [-Math.sin(a) * r, Math.cos(a) * r]; };

/** Arco senso orario da g1 a g2 (0 in basso). */
export function arco(r, g1, g2) {
  const [x1, y1] = polo(r, g1), [x2, y2] = polo(r, g2);
  return `M${x1.toFixed(2)} ${y1.toFixed(2)}A${r} ${r} 0 ${g2 - g1 > 180 ? 1 : 0} 1 ${x2.toFixed(2)} ${y2.toFixed(2)}`;
}

/** Numeri a celle fisse: ogni cifra ha la stessa larghezza, il punto e i due punti sono piu' stretti. */
export class Cifre {
  constructor({ classe, corpo, passo, stretto, larghezza = 1.13, ancora = 'centro' }) {
    Object.assign(this, { passo, stretto, larghezza, ancora });
    this.testo = el('text', { class: classe, 'text-anchor': 'middle', 'font-size': corpo, transform: `scale(${larghezza} 1)`, y: (corpo * 0.35).toFixed(2) });
    this.g = g(null, this.testo);
    this.valore = null;
  }
  scrivi(s) {
    if (s === this.valore) return;
    const passi = [...s].map((c) => (c === '.' || c === ':' ? this.stretto : this.passo));
    const tot = passi.reduce((a, b) => a + b, 0);
    let x = this.ancora === 'centro' ? -tot / 2 : 0;
    const centri = passi.map((p) => { const c = x + p / 2; x += p; return (c / this.larghezza).toFixed(2); });
    if (s.length !== this.valore?.length || s.replace(/\d/g, '0') !== this.valore.replace(/\d/g, '0')) this.testo.setAttribute('x', centri.join(' '));
    this.testo.textContent = s;
    this.valore = s;
  }
}

let n = 0;
export const id = (p) => `${p}-${++n}`;
