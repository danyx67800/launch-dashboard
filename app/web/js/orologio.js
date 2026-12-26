import { el, g, posto, testo, Cifre } from './svg.js';
import { espoVia, espo } from './sequenza.js';

export function tempo(t) {
  if (t === null) return { segno: 'T', cifre: '--:--:--' };
  const s = t < 0 ? Math.ceil(-t - 1e-6) : Math.floor(t + 1e-6);
  const due = (n) => String(n).padStart(2, '0');
  return { segno: t < 0 && s > 0 ? 'T-' : 'T+', cifre: `${due(Math.floor(s / 3600))}:${due(Math.floor(s / 60) % 60)}:${due(s % 60)}` };
}

/** Linguetta in alto a sinistra. Coordinate del fotogramma 1920x1080. */
export class OrologioAngolo {
  constructor() {
    this.linguetta = el('path', { class: 'linguetta', d: 'M-260 59.8H303Q319 59.8 310 71L262 110Q252 118.6 238 118.6H-260Z' });
    this.segno = testo('segno', 41, 97.8, 'T-', { 'font-size': 25, largo: 1.06 });
    this.cifre = new Cifre({ classe: 'cifre', corpo: 36, passo: 21, stretto: 13, ancora: 'inizio' });
    this.nome = testo('missione', 38, 143.6, '');
    this.gTempo = g(null, this.segno, posto(74.5, 89.2, this.cifre.g));
    this.gNome = g(null, this.nome);
    this.g = g('orologio-angolo', this.linguetta, this.gTempo, this.gNome);
  }
  aggiorna(t, nome, nota) {
    const v = tempo(t), riga = nota || nome;
    if (this.segno.textContent !== v.segno) this.segno.textContent = v.segno;
    this.cifre.scrivi(v.cifre);
    if (this.nome.textContent !== riga) this.nome.textContent = riga;
  }
  esce(s, t) {
    // linguetta e nome corrono piu' delle cifre, come nel video B
    for (const [e, x] of [[this.linguetta, -210], [this.gNome, -250], [this.gTempo, -140]])
      s.aggiungi(e, [{ transform: 'none' }, { transform: `translateX(${x}px)` }], { da: t, durata: 375, curva: espoVia(375, 104) });
    s.aggiungi(this.g, [{ opacity: 1 }, { opacity: 0.62, offset: 0.55 }, { opacity: 0 }], { da: t + 130, durata: 260 });
  }
  entra(s, t) {
    for (const [e, x] of [[this.linguetta, -210], [this.gNome, -250], [this.gTempo, -140]])
      s.aggiungi(e, [{ transform: `translateX(${x}px)` }, { transform: 'none' }], { da: t, durata: 500, curva: espo(500, 110) });
    s.aggiungi(this.g, [{ opacity: 0 }, { opacity: 1 }], { da: t, durata: 220 });
  }
}

export class OrologioCentro {
  constructor() {
    this.segno = testo('segno', 833, 997.6, 'T-', { 'font-size': 30, largo: 1.06 });
    this.cifre = new Cifre({ classe: 'cifre', corpo: 49, passo: 29.3, stretto: 18.4, ancora: 'inizio' });
    this.gTempo = g('tempo', this.segno, posto(873.7, 987, this.cifre.g));
    this.nome = testo('missione', 880.5, 1028, '');
    this.nota = testo('missione nota', 880.5, 1028, '');
    this.gNome = g(null, this.nome, this.nota);
    this.g = g('orologio-centro', this.gTempo, this.gNome);
  }
  aggiorna(t, nome, nota) {
    const v = tempo(t);
    if (this.segno.textContent !== v.segno) this.segno.textContent = v.segno;
    this.cifre.scrivi(v.cifre);
    if (nome.length !== this._l) { this._l = nome.length; this.nome.style.fontSize = nome.length > 40 ? `${Math.max(9, 14.6 * 40 / nome.length).toFixed(1)}px` : ''; }
    if (this.nome.textContent !== nome) this.nome.textContent = nome;
    if (nota && this.nota.textContent !== nota) this.nota.textContent = nota;
    this.gNome.classList.toggle('con-nota', !!nota);
  }
  entra(s, t) {
    s.aggiungi(this.gTempo, [{ opacity: 0 }, { opacity: 0.45, offset: 0.2 }, { opacity: 0.8, offset: 0.6 }, { opacity: 1 }], { da: t, durata: 900 });
    s.aggiungi(this.gNome, [{ opacity: 0 }, { opacity: 0.8, offset: 0.6 }, { opacity: 1 }], { da: t + 150, durata: 900 });
  }
  esce(s, t) { for (const e of [this.gTempo, this.gNome]) s.aggiungi(e, [{ opacity: 1 }, { opacity: 0 }], { da: t, durata: 300 }); }
}
