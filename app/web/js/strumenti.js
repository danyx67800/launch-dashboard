import { el, g, posto, testo, arco, polo, Cifre, id } from './svg.js';
import { espo, espoVia, CURVE } from './sequenza.js';
import { motori } from './motori.js';
import { veicolo } from './veicoli.js';
import { terre, proietta } from './globo.js';

export const R = 66.2;            // raggio medio dell'arco spesso, su fotogramma 1920x1080
const R_DISCO = 75, R_SOTTILE = 55.6;
const PIENO = 1900;               // durata utile della curva esponenziale degli archi

const disco = () => el('circle', { class: 'disco', r: R_DISCO, fill: 'url(#fondo-disco)' });

/** Parte comune: disco, arco grigio, arco bianco proporzionale, tacche alle estremita'. */
class ConArco {
  constructor() {
    const d = arco(R, 60, 300);
    this.disco = disco();
    this.traccia = el('path', { class: 'arco traccia', d, pathLength: 240 });
    this.pieno = el('path', { class: 'arco pieno', d, pathLength: 240 });
    const tacca = (gradi, classe) => { const [x1, y1] = polo(R + 2, gradi), [x2, y2] = polo(R - 7, gradi); return el('line', { class: `tacca ${classe}`, x1, y1, x2, y2 }); };
    this.inizio = tacca(60, 'pieno');
    this.termine = tacca(300, 'traccia');
    this.arco = g('archi', this.traccia, this.termine, this.pieno, this.inizio);
    this.g = g('strumento');
  }
  frazione(f) {
    const v = f === null || !Number.isFinite(f) ? 0 : Math.max(0, Math.min(1, f));
    if (Math.abs(v - (this._f ?? -1)) > 0.0004) { this._f = v; this.pieno.style.setProperty('--val', v.toFixed(4)); }
  }
  entraArco(s, t) {
    const riv = [{ '--riv': 0 }, { '--riv': 1 }], c = { da: t, durata: PIENO, curva: espo(PIENO) };
    s.aggiungi(this.traccia, riv, c).aggiungi(this.pieno, riv, c);
    s.aggiungi(this.inizio, [{ opacity: 0, transform: 'scale(1.04)' }, { opacity: 1, transform: 'none' }], { da: t - 170, durata: 90 });
    s.aggiungi(this.termine, [{ opacity: 0 }, { opacity: 1 }], { da: t + 1350, durata: 350 });
  }
  esceArco(s, t) {
    const via = [{ '--riv': 1 }, { '--riv': 0 }], c = { da: t, durata: 270, curva: espoVia(270, 85) };
    s.aggiungi(this.traccia, via, c).aggiungi(this.pieno, via, c);
    s.aggiungi(this.termine, [{ opacity: 1 }, { opacity: 0 }], { da: t, durata: 40 });
    s.aggiungi(this.inizio, [{ opacity: 1 }, { opacity: 0 }], { da: t + 255, durata: 50 });
  }
  entraDisco(s, t) {
    s.aggiungi(this.disco, [{ opacity: 0, transform: 'scale(.6)' }, { opacity: 0.7, transform: 'scale(.9)', offset: 0.4 }, { opacity: 1, transform: 'none' }], { da: Math.max(0, t - 35), durata: 560, curva: 'ease-out' });
  }
  esceDisco(s, t) { s.aggiungi(this.disco, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'scale(.9)' }], { da: t, durata: 220 }); }
}

export class Valore extends ConArco {
  /** @param opz {etichetta, unita, formato(v), massimo} */
  constructor(opz) {
    super();
    this.opz = opz;
    this.etichetta = testo('etichetta', 0, -26.2, opz.etichetta);
    this.unita = testo('etichetta', 0, 33.8, opz.unita);
    this.cifre = new Cifre({ classe: 'cifre', corpo: 40, passo: 22.3, stretto: 12.4 });
    this.numero = g('numero', posto(0, -2.2, this.cifre.g));
    this.scritte = g('scritte', this.etichetta, this.unita);
    this.g.append(this.disco, this.arco, this.scritte, this.numero);
    this.valore(null);
  }
  valore(v, massimo = this.opz.massimo) {
    const vuoto = v === null || v === undefined;
    this.cifre.scrivi(vuoto ? '--' : this.opz.formato(v));
    this.frazione(vuoto ? 0 : v / massimo);
  }
  entra(s, t) {
    this.entraDisco(s, t);
    s.aggiungi(this.scritte, [{ opacity: 0, transform: 'scale(.86)' }, { opacity: 0.68, transform: 'scale(.985)', offset: 0.24 }, { opacity: 0.8, transform: 'none', offset: 0.5 }, { opacity: 1, transform: 'none' }], { da: t + 40, durata: 1100 });
    s.aggiungi(this.numero, [{ opacity: 0 }, { opacity: 0.42, offset: 0.12 }, { opacity: 0.62, offset: 0.36 }, { opacity: 0.88, offset: 0.68 }, { opacity: 1 }], { da: t + 490, durata: 930 });
    this.entraArco(s, t + 530);
  }
  esce(s, t) {
    s.aggiungi(this.numero, [{ opacity: 1 }, { opacity: 0 }], { da: t, durata: 130 });
    this.esceArco(s, t);
    s.aggiungi(this.scritte, [{ opacity: 1 }, { opacity: 0 }], { da: t + 150, durata: 200 });
    this.esceDisco(s, t + 170);
  }
}

export class Motori extends ConArco {
  constructor(nome) {
    super();
    this.lista = motori(nome);
    this.sottile = el('circle', { class: 'sottile', r: R_SOTTILE, pathLength: 100, transform: 'rotate(-90)' });
    this.punti = this.lista.map((m) => el('circle', { class: 'motore', r: (m.d * R).toFixed(2) }));
    this.gusci = this.punti.map((p) => g('guscio', p));
    this.g.append(this.disco, this.arco, this.sottile);
    if (nome === 'mvac') {                                   // un solo motore: anello dell'ugello e alone quando e' acceso
      const c = id('alone');
      this.alone = el('circle', { class: 'alone', r: (0.63 * R).toFixed(2), fill: `url(#${c})` });
      this.ugello = el('circle', { class: 'sottile', r: (0.63 * R).toFixed(2), pathLength: 100 });
      this.g.append(el('radialGradient', { id: c }, el('stop', { offset: 0.1, 'stop-color': '#fff', 'stop-opacity': 0.8 }), el('stop', { offset: 1, 'stop-color': '#fff', 'stop-opacity': 0 })), this.alone, this.ugello);
    }
    this.g.append(
      ...this.gusci.map((c, i) => posto((this.lista[i].x * R).toFixed(2), (this.lista[i].y * R).toFixed(2), c)));
  }
  /** accesi: array di true / false / null (null = motore non piu' presente) */
  accesi(a) {
    this.punti.forEach((p, i) => {
      const v = a ? a[i] : false;
      if (p._v === v) return;
      p.classList.toggle('acceso', v === true);
      p.classList.toggle('assente', v === null);
      this.alone?.classList.toggle('acceso', v === true);
      if (v === true && p._v === false && !this.ferme) p.animate([{ transform: 'scale(.86)' }, { transform: 'scale(1.16)', offset: 0.35 }, { transform: 'none' }], { duration: 260, easing: 'ease-out' });
      p._v = v;
    });
  }
  /** Ordine di comparsa dentro il gruppo: in senso orario dall'alto. */
  _gruppi() {
    const gr = new Map();
    this.lista.forEach((m, i) => { if (!gr.has(m.gruppo)) gr.set(m.gruppo, []); gr.get(m.gruppo).push(i); });
    const ang = (i) => (Math.atan2(this.lista[i].x, -this.lista[i].y) + 2 * Math.PI) % (2 * Math.PI);
    return [...gr.entries()].sort((a, b) => a[0] - b[0]).map(([, v]) => v.sort((a, b) => ang(a) - ang(b)));
  }
  entra(s, t) {
    this.entraDisco(s, t);
    s.aggiungi(this.sottile, [{ strokeDashoffset: '100px' }, { strokeDashoffset: '0px' }], { da: t, durata: 740, curva: 'cubic-bezier(.4,.1,.5,1)' });
    if (this.ugello) for (const c of [this.ugello, this.alone]) s.aggiungi(c, [{ transform: 'scale(.3)', visibility: 'hidden' }, { transform: 'none', visibility: 'visible' }], { da: t + 190, durata: 420, curva: 'ease-out' });
    const quando = [[190, 90], [560, 80], [950, 80]];
    this._gruppi().forEach((gruppo, k) => {
      const [da, arcoTempo] = quando[k] ?? [990 + (k - 2) * 200, 120];
      gruppo.forEach((i, j) => s.aggiungi(this.gusci[i], [{ opacity: 0, transform: 'scale(.2)' }, { opacity: 1, transform: 'none' }],
        { da: t + da + (arcoTempo * j) / gruppo.length, durata: 110, curva: 'ease-out' }));
    });
    this.entraArco(s, t + 525);
  }
  esce(s, t) {
    s.aggiungi(this.sottile, [{ strokeDashoffset: '0px' }, { strokeDashoffset: '100px' }], { da: t, durata: 105, curva: 'cubic-bezier(.4,0,.9,.7)' });
    if (this.ugello) for (const c of [this.ugello, this.alone]) s.aggiungi(c, [{ transform: 'none', visibility: 'visible' }, { transform: 'scale(.3)', visibility: 'hidden' }], { da: t, durata: 95 });
    for (const c of this.gusci) s.aggiungi(c, [{ opacity: 1, transform: 'none' }, { opacity: 0.8, transform: 'scale(.62)', offset: 0.75 }, { opacity: 0, transform: 'scale(.3)' }], { da: t + 15, durata: 85 });
    this.esceArco(s, t);
    this.esceDisco(s, t + 110);
  }
}

/** Comparsa e uscita per gli strumenti senza arco. */
class Semplice {
  constructor(classe) { this.g = g(`strumento ${classe}`); this.corpo = g('corpo'); this.g.append(this.corpo); }
  /** Ritaglio del webcast al posto del disegno, quando la lettura non e' affidabile. null = torna al disegno. */
  originale(url) {
    url ??= null;
    if (url === (this._url ?? null)) return;
    this._url = url; this.corpo.classList.toggle('con-originale', !!url);
    if (!url) return;
    if (!this.foto) {
      const c = id('tondo');
      this.foto = el('image', { x: -72.2, y: -72.2, width: 144.4, height: 144.4, 'clip-path': `url(#${c})`, preserveAspectRatio: 'none' });
      this.corpo.append(g('originale', el('clipPath', { id: c }, el('circle', { r: 68.5 })), this.foto));
    }
    this.foto.setAttribute('href', url);
  }
  entra(s, t) { s.aggiungi(this.corpo, [{ opacity: 0, transform: 'scale(.66)' }, { opacity: 0.5, transform: 'scale(.78)', offset: 0.09 }, { opacity: 0.66, transform: 'scale(.93)', offset: 0.25 }, { opacity: 0.82, transform: 'none', offset: 0.55 }, { opacity: 1, transform: 'none' }], { da: t + 45, durata: 1200 }); }
  esce(s, t) { s.aggiungi(this.corpo, [{ opacity: 1, transform: 'none' }, { opacity: 0.75, transform: 'scale(.88)', offset: 0.42 }, { opacity: 0.4, transform: 'scale(.78)', offset: 0.75 }, { opacity: 0, transform: 'scale(.7)' }], { da: t, durata: 155 }); }
}

export class Assetto extends Semplice {
  constructor(tipo) {
    super('assetto');
    this.ruota = g('ruota');
    this.scie = g('scie', [-15, -8, 0, 8, 15].map((x, i) => el('line', { x1: x, x2: x, y1: -62, y2: 62, pathLength: 100, style: `animation-delay:${-i * 0.23}s` })));
    this.corpo.append(disco(),
      el('path', { class: 'cielo', d: 'M-67 0A67 67 0 0 1 67 0A67 27 0 0 0 -67 0Z' }),
      el('circle', { class: 'filo', r: 67 }), el('ellipse', { class: 'filo piano', rx: 67, ry: 27 }),
      el('path', { class: 'filo', d: 'M-59 11L59 -13M-29 -24L31 25' }),
      testo('etichetta nord', -31, -28.5, 'N'), this.scie, this.ruota);
    this.tipo(tipo);
  }
  tipo(nome) {
    if (nome === this._tipo) return;
    const prima = this._tipo, vecchio = this.sagoma;
    this._tipo = nome;
    this.sagoma = veicolo(nome);
    this.ruota.append(this.sagoma);
    const separa = prima?.startsWith('pila') && !nome.startsWith('pila') && !this.ferme;   // il secondo stadio si allontana lungo l'asse
    if (!vecchio) return;
    if (!separa) { vecchio.remove(); return; }
    const alto = vecchio.querySelector('.alto'), basso = vecchio.querySelector('.basso');
    this.sagoma.animate([{ opacity: 0 }, { opacity: 0, offset: 0.7 }, { opacity: 1 }], { duration: 1500 });
    basso?.animate([{ opacity: 1 }, { opacity: 1, offset: 0.7 }, { opacity: 0 }], { duration: 1500, fill: 'forwards' });
    const a = alto?.animate([{ transform: 'none', opacity: 1 }, { transform: 'translateY(-26px)', opacity: 0 }], { duration: 1500, easing: 'cubic-bezier(.4,0,.8,.6)', fill: 'forwards' });
    if (a) a.finished.then(() => vecchio.remove()); else vecchio.remove();
  }
  /** Direzione della punta; scorcio = lunghezza apparente, 1 di fianco e 0 verso chi guarda. Se non si conosce resta la sfera senza veicolo, mai il ritaglio del webcast. */
  angolo(gradi, scorcio = 1) {
    const ignoto = gradi === null || gradi === undefined; this.g.classList.toggle('ignoto', ignoto);
    if (ignoto || (Math.abs(gradi - (this._a ?? 1e9)) < 0.05 && Math.abs(scorcio - this._k) < 0.005)) return;
    this._a = gradi; this._k = scorcio;
    this.ruota.setAttribute('transform', `rotate(${gradi.toFixed(2)}) scale(1 ${Math.max(0.3, scorcio).toFixed(3)})`);
  }
  rientro(si, direzione = 0) { this.scie.classList.toggle('attive', !!si); this.scie.setAttribute('transform', `rotate(${direzione})`); }
}

/** Bracci della torre visti dall'alto, sulle misure del webcast (le stesse di app/lettore.py). Angoli: 0 = chiuso, circa 50 = aperto. */
export class Braccia extends Semplice {
  constructor() {
    super('braccia');
    const c = id('braccio'), b = id('base');
    const braccio = () => g('braccio', el('path', { fill: `url(#${c})`, d: 'M20.5 -50.2L34.5 -37.6L35.2 17.1L22.2 30.7L10.9 34.8L1.7 24.6Q3 18.4 7.6 15.7L21.2 10.2L21.2 -50Z' }), el('path', { class: 'guida', d: 'M18.6 -37L18.6 5' }));
    this.dx = braccio(); this.sx = braccio();
    this.veicolo = el('circle', { class: 'preso', cy: -15.3, r: 15.9, pathLength: 140 });
    this.corpo.append(
      el('linearGradient', { id: c, gradientUnits: 'userSpaceOnUse', x1: 0, x2: 0, y1: -50, y2: 35 }, el('stop', { offset: 0, 'stop-color': '#a9acb0' }), el('stop', { offset: 0.55, 'stop-color': '#8a8d92' }), el('stop', { offset: 1, 'stop-color': '#54575c' })),
      el('linearGradient', { id: b, gradientUnits: 'userSpaceOnUse', x1: 0, x2: 0, y1: 25, y2: 82 }, el('stop', { offset: 0, 'stop-color': '#43464b' }), el('stop', { offset: 0.5, 'stop-color': '#2b2d31' }), el('stop', { offset: 1, 'stop-color': '#2b2d31', 'stop-opacity': 0 })),
      disco(), el('path', { class: 'torre', fill: `url(#${b})`, d: 'M-6 25.6Q-8.4 26-9.8 29L-16 46L-21 82H21L16 46L9.8 29Q8.4 26 6 25.6Z' }), this.dx, g('specchio', this.sx), this.veicolo);
    this.leggi(null);
  }
  /** b: {sx, dx, preso} oppure null se non letto: allora resta solo la torre, mai il ritaglio del webcast. */
  leggi(b) {
    this.g.classList.toggle('ignoto', !b);
    if (!b) return;
    this.g.classList.toggle('chiusa', !!b.preso);
    const gira = (e, a, k) => { if (Math.abs(a - (this[k] ?? 1e9)) > 0.05) { this[k] = a; e.setAttribute('transform', `rotate(${a.toFixed(2)} 0 23.4)`); } };
    gira(this.sx, b.sx, '_sx'); gira(this.dx, b.dx, '_dx'); gira(this.veicolo, (b.dx - b.sx) / 2, '_v');
  }
}

export class Vuoto extends Semplice { constructor() { super('vuoto'); this.corpo.append(disco()); } }

export class Globo extends Semplice {
  constructor() {
    super('globo');
    this.terre = el('path', { class: 'terre' });
    this.corpo.append(el('circle', { class: 'mare', r: 68 }), this.terre, el('circle', { r: 68, fill: 'url(#ombra-globo)' }),
      el('circle', { class: 'luogo', r: 6.4 }), el('circle', { class: 'luogo-centro', r: 3.4 }));
    terre().then((p) => { this.poligoni = p; if (this._p) this.posizione(...this._p, true); });
  }
  posizione(lat, lon, forza) {
    if (!forza && this._p && Math.hypot(lat - this._p[0], lon - this._p[1]) < 0.25) return;
    this._p = [lat, lon];
    if (this.poligoni) this.terre.setAttribute('d', proietta(this.poligoni, lat, lon, 68));
  }
}
