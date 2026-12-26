import { el, g, posto, testo } from './svg.js';
import { espo, espoVia, CURVE } from './sequenza.js';

const PX_S = 1.494;          // pixel al secondo su fotogramma 1920: la scala del webcast e' lineare
const META = 560;            // mezza lunghezza della linea
const CURVA_MAX = 1 / 1200;  // dopo la separazione la linea si piega fino a un raggio di 1200 px
const limita = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const liscio = (x) => { const v = limita(x); return v * v * (3 - 2 * v); };

export class Timeline {
  constructor() {
    this.fondo = el('rect', { class: 'fondo-tl', x: -800, y: -70, width: 1600, height: 230, fill: 'url(#fondo-tl)' });
    this.futuro = el('path', { class: 'linea', stroke: 'url(#futuro)' });
    this.passato = el('path', { class: 'linea', stroke: 'url(#passato)', pathLength: 1 });
    this.interna = el('path', { class: 'linea interna', stroke: 'url(#interna)' });
    this.linee = g('linee', this.interna, this.futuro, this.passato);
    this.eventi = g('eventi');
    this.tacca = el('line', { class: 'adesso', y1: -5, y2: 5 });
    this.g = g('timeline', this.fondo, this.linee, this.eventi, this.tacca);
    this.voci = [];
    this._scala = null;
    this._curva = -1;
    this._traccia(0);
  }

  imposta(eventi) {
    const chiave = JSON.stringify(eventi);
    if (chiave === this._chiave) return;
    this._chiave = chiave;
    this.voci = eventi.map((e, i) => {
      const sopra = i % 2 === 0;
      const etichetta = testo('evento', 0, sopra ? -12.4 : 23.8, e.nome);
      const punto = el('circle', { class: 'punto', r: 2.5 });
      const cerchio = el('circle', { class: 'cerchio', r: 6.6 });
      const onda = el('circle', { class: 'onda', r: 6.6 });
      const nodo = g('nodo', onda, cerchio, punto);
      return { ...e, sopra, etichetta, punto, cerchio, onda, nodo, g: g('voce', nodo, etichetta) };
    });
    this.eventi.replaceChildren(...this.voci.map((v) => v.g));
    for (const v of this.voci) v.largo = 1.1 * v.etichetta.getComputedTextLength?.() || v.nome.length * 9;
  }

  _traccia(k) {
    if (Math.abs(k - this._curva) < 2e-7) return;
    this._curva = k;
    const da = (s1, s2, dy) => {
      if (k < 1e-6) return `M${s1} ${dy}L${s2} ${dy}`;
      const R0 = 1 / k, r = R0 - dy, p = (s) => `${(r * Math.sin(s * k)).toFixed(2)} ${(R0 - r * Math.cos(s * k)).toFixed(2)}`;
      return `M${p(s1)}A${r.toFixed(1)} ${r.toFixed(1)} 0 0 1 ${p(s2)}`;
    };
    this.passato.setAttribute('d', da(-META, 0, 0));
    this.futuro.setAttribute('d', da(-META, META, 0));
    this.interna.setAttribute('d', da(-META, META, 32));
    this.interna.style.opacity = limita(k / CURVA_MAX);
  }

  aggiorna(t) {
    this._traccia(CURVA_MAX * liscio((t - 100) / 190));
    const k = this._curva, a0 = this._scala;
    // appena comparsi, gli eventi si distanziano fino alla scala definitiva
    const scala = a0 && a0.currentTime !== null ? 1 - 0.12 * Math.exp(-Math.max(0, a0.currentTime - a0.effect.getTiming().delay) / 300) : 1;
    const prossimo = this.voci.findIndex((v) => v.t > t);
    const occupato = [];
    const ordine = this.voci.map((v, i) => i).sort((a, b) => Math.abs(this.voci[a].t - t) - Math.abs(this.voci[b].t - t));
    for (const i of ordine) {
      const v = this.voci[i], s = (v.t - t) * PX_S * scala, d = Math.abs(s);
      const visibile = d < 520;
      if (visibile !== v._vis) { v.g.style.display = visibile ? '' : 'none'; v._vis = visibile; }
      if (!visibile) { v._prima = t; continue; }
      const a = s * k, x = k < 1e-6 ? s : Math.sin(a) / k, y = k < 1e-6 ? 0 : (1 - Math.cos(a)) / k;
      v.g.setAttribute('transform', `translate(${x.toFixed(2)} ${y.toFixed(2)}) rotate(${(a * 180 / Math.PI).toFixed(3)})`);
      const passato = v.t <= t;
      if (passato !== v._pas) { v.g.classList.toggle('passato', passato); v._pas = passato; }
      const urto = occupato.some((o) => o.sopra === v.sopra && Math.abs(o.s - s) < (o.largo + v.largo) / 2 + 12);
      if (!urto) occupato.push({ s, largo: v.largo, sopra: v.sopra });
      const vivo = i === prossimo || (passato && d < 60);
      if (vivo !== v._vivo) { v.g.classList.toggle('vivo', vivo); v._vivo = vivo; }
      const luce = limita(1 - (d - 120) / 330) * (vivo ? 1 : passato ? 0.9 : 0.8);
      v.etichetta.style.opacity = urto ? 0 : luce.toFixed(3);
      v.nodo.style.opacity = limita((500 - d) / 260).toFixed(3);
      if (v._prima !== undefined && v._prima < v.t && passato && t - v._prima < 3) this._impulso(v);
      v._prima = t;
    }
  }

  /** Passaggio di un evento: il punto si riempie e un'onda si allarga (doppia per MAX Q). */
  _impulso(v) {
    if (this.ridotte) return;
    v.punto.animate([{ transform: 'scale(0)' }, { transform: 'scale(1.5)', offset: 0.6 }, { transform: 'none' }], { duration: 420, easing: 'ease-out' });
    const volte = v.id === 'maxq' ? 3 : 1;
    v.onda.animate([{ transform: 'scale(1)', opacity: 0.9 }, { transform: 'scale(4)', opacity: 0 }], { duration: volte > 1 ? 700 : 1100, iterations: volte, easing: 'cubic-bezier(.1,.6,.3,1)' });
    v.etichetta.animate([{ letterSpacing: '.075em' }, { letterSpacing: '.13em', offset: 0.3 }, { letterSpacing: '.075em' }], { duration: 1200, easing: 'ease-out' });
  }

  entra(s, t) {
    s.aggiungi(this.fondo, [{ opacity: 0 }, { opacity: 1 }], { da: t + 150, durata: 700, curva: 'ease-in-out' });
    s.aggiungi(this.linee, [{ opacity: 0, transform: 'translateY(13px)' }, { opacity: 1, transform: 'translateY(10.5px)', offset: 0.3 }, { opacity: 1, transform: 'none' }], { da: t + 130, durata: 590, curva: 'ease-in-out' });
    s.aggiungi(this.passato, [{ strokeDashoffset: '.9px' }, { strokeDashoffset: '0px' }], { da: t + 110, durata: 2300, curva: espo(2300, 425) });
    s.aggiungi(this.futuro, [{ opacity: 0.15 }, { opacity: 0.35, offset: 0.4 }, { opacity: 1 }], { da: t + 200, durata: 1700 });
    s.aggiungi(this.tacca, [{ transform: 'scaleY(0)' }, { transform: 'none' }], { da: t + 2040, durata: 180, curva: CURVE.esce });
    s.aggiungi(this.eventi, [{ opacity: 0 }, { opacity: 0.62, offset: 0.22 }, { opacity: 0.85, offset: 0.45 }, { opacity: 1 }], { da: t + 1900, durata: 1100 });
  }
  esce(s, t) {
    s.aggiungi(this.eventi, [{ opacity: 1 }, { opacity: 0 }], { da: t, durata: 260 });
    s.aggiungi(this.tacca, [{ transform: 'none' }, { transform: 'scaleY(0)' }], { da: t + 120, durata: 180 });
    s.aggiungi(this.passato, [{ strokeDashoffset: '0px' }, { strokeDashoffset: '1px' }], { da: t + 160, durata: 700, curva: espoVia(700, 180) });
    s.aggiungi(this.linee, [{ opacity: 1 }, { opacity: 1, offset: 0.6 }, { opacity: 0 }], { da: t + 160, durata: 760 });
    s.aggiungi(this.fondo, [{ opacity: 1 }, { opacity: 0 }], { da: t + 500, durata: 700 });
  }
  /** Lega la spaziatura degli eventi alla sequenza appena avviata. */
  segui(sequenza) { this._scala = sequenza?.animazioni.find((a) => a.effect.target === this.eventi) ?? null; }
}
