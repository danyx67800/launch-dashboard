// Sequenze componibili sopra la Web Animations API.
// Tutte le animazioni di una sequenza hanno la stessa durata totale (endDelay),
// quindi si fermano, si spostano e si invertono insieme.

const LINEAR_OK = typeof CSS !== 'undefined' && CSS.supports?.('animation-timing-function', 'linear(0, 1)');

/** Avvicinamento esponenziale, come gli archi del webcast: 1 - exp(-t/tau). */
export function espo(durata, tau = 300) {
  if (!LINEAR_OK) return 'cubic-bezier(.16,1,.3,1)';
  const n = 40, fine = 1 - Math.exp(-durata / tau);
  return `linear(${Array.from({ length: n + 1 }, (_, i) => ((1 - Math.exp(-(i / n) * durata / tau)) / fine).toFixed(4)).join(',')})`;
}

/** Speculare di espo: parte piano e scatta via. */
export function espoVia(durata, tau) {
  if (!LINEAR_OK) return 'cubic-bezier(.7,0,.84,0)';
  const n = 40, z = Math.exp(-durata / tau);
  return `linear(${Array.from({ length: n + 1 }, (_, i) => ((Math.exp(-(1 - i / n) * durata / tau) - z) / (1 - z)).toFixed(4)).join(',')})`;
}

export const CURVE = { esce: 'cubic-bezier(.2,.7,.2,1)', entra: 'cubic-bezier(.6,0,.9,.4)', dolce: 'cubic-bezier(.65,0,.35,1)' };

if (typeof CSS !== 'undefined' && CSS.registerProperty) {
  for (const [name, initialValue] of [['--riv', '1'], ['--val', '0']]) {
    try { CSS.registerProperty({ name, syntax: '<number>', inherits: false, initialValue }); } catch { /* gia' registrata */ }
  }
}

export class Sequenza {
  constructor(nome) {
    this.nome = nome;
    this.pezzi = [];
    this.animazioni = [];
    this.stato = 'pronta';
    this.fine = new Promise((r) => { this._risolvi = r; });
  }

  get durata() { return this.pezzi.reduce((m, p) => Math.max(m, p.da + p.durata), 0); }

  /** Aggiunge un pezzo. Una sola animazione per proprieta' e per elemento. */
  aggiungi(el, fotogrammi, { da = 0, durata = 300, curva = 'linear' } = {}) {
    this.pezzi.push({ el, fotogrammi, da, durata, curva });
    return this;
  }

  /** Innesta un'altra sequenza (non ancora avviata) a partire da un istante. */
  unisci(altra, da = 0) {
    for (const p of altra.pezzi) this.pezzi.push({ ...p, da: p.da + da });
    return this;
  }

  avvia({ ridotte = false } = {}) {
    if (this.stato !== 'pronta') throw new Error(`Sequenza ${this.nome} gia' avviata`);
    this.stato = 'attiva';
    const tot = this.durata;
    this.animazioni = this.pezzi.map(({ el, fotogrammi, da, durata, curva }) => el.animate(fotogrammi, {
      delay: da, duration: durata, endDelay: tot - da - durata, fill: 'both', easing: curva,
    }));
    if (ridotte) for (const a of this.animazioni) a.finish();
    this._attendi();
    return this;
  }

  _attendi() {
    const giro = (this._giro = (this._giro ?? 0) + 1);
    Promise.all(this.animazioni.map((a) => a.finished)).then(() => {
      if (giro === this._giro && this.stato === 'attiva') this._chiudi(this._indietro ? 'inversa' : 'completa');
    }, () => {});
  }

  _chiudi(esito) {
    this.stato = esito;
    this._risolvi(esito);
  }

  /** Torna indietro dal punto in cui si trova. */
  inverti() {
    if (this.stato !== 'attiva') return;
    this._indietro = !this._indietro;
    for (const a of this.animazioni) a.reverse();
    this._attendi();
  }

  ferma() { for (const a of this.animazioni) a.pause(); }
  riprendi() { for (const a of this.animazioni) a.play(); }

  /** Porta la sequenza a un istante preciso e la lascia ferma. */
  vai(ms) {
    for (const a of this.animazioni) { a.pause(); a.currentTime = Math.min(ms, this.durata - 0.01); }
  }

  /** Accorcia l'attesa quando c'e' gia' un'altra vista in coda. */
  affretta(volte = 3) { for (const a of this.animazioni) a.updatePlaybackRate(volte * (this._indietro ? -1 : 1)); }

  /** Interrompe: chi la usa decide che cosa fare degli elementi. */
  interrompi() {
    if (this.stato === 'attiva') this._chiudi('interrotta');
  }

  /** Toglie ogni effetto: gli elementi tornano al loro stile di base. */
  libera() { for (const a of this.animazioni) a.cancel(); this.animazioni = []; }
}
