// Strumenti grandi di uno stadio. Un numero che il webcast non mostra piu' resta, attenuato, con la sua eta'.
import { STRUMENTI } from './hud.js';
import { el, testo } from './svg.js';
import { Sequenza } from './sequenza.js';
import { crea, fa } from './testi.js';

const SEMPRE = ['velocita', 'quota', 'motori', 'assetto'];
const in_vista = (stato, che) => [stato.viste?.sx, stato.viste?.dx].some((v) => v && (v.esterno === che || v.interno === che));

export class Quadri {
  constructor(radice, stadio) { this.radice = radice; this.stadio = stadio; this.nome = crea('h2'); this.griglia = crea('div', 'griglia'); radice.classList.add('quadri'); radice.append(this.griglia, this.nome); this.pezzi = {}; }

  _strumento(tipo) { const v = this.veicolo[this.stadio], q = STRUMENTI[tipo].crea(v, { sagoma: v.sagoma }); q.ferme = this.ridotte; q.tipoVista = tipo; return q; }
  _monta(veicolo) {
    this.veicolo = veicolo; this.pezzi = {}; this.griglia.replaceChildren(); this.postoBraccia = null; const s = new Sequenza('quadri');
    SEMPRE.forEach((tipo, i) => {
      const q = this._strumento(tipo), eta = testo('eta', 0, 88, ''), svg = el('svg', { viewBox: '-80 -80 160 172', role: 'img' }, q.g, eta), box = crea('div', `quadro ${tipo}`, svg);
      this.griglia.append(box); this.pezzi[tipo] = { q, svg, box, eta }; q.entra(s, i * 90);
    });
    s.avvia({ ridotte: this.ridotte }); s.fine.then(() => s.libera());
  }

  /** Alla cattura i bracci prendono il posto di cio' che il webcast toglie: l'assetto del booster, la velocita' della nave. */
  _braccia(stato, d) {
    const vede = in_vista(stato, `braccia:${this.stadio}`), attive = vede || (!!d?.braccia && (d.angolo === null || (d.eta?.braccia ?? 0) < 3));
    if (!attive) this.postoBraccia = null; else if (vede) this.postoBraccia = in_vista(stato, `assetto:${this.stadio}`) ? 'velocita' : 'assetto'; else this.postoBraccia ??= 'assetto';
  }
  /** Cambio di strumento nello stesso posto, con le sequenze del webcast. */
  _cambia(p, tipo) {
    if (p.seq || p.q.tipoVista === tipo) return;
    const vecchio = p.q, s = p.seq = new Sequenza('quadro'); p.q = this._strumento(tipo); p.svg.prepend(p.q.g); vecchio.esce(s, 0); p.q.entra(s, 560); s.avvia({ ridotte: this.ridotte });
    s.fine.then(() => { vecchio.g.remove(); s.libera(); p.seq = null; });
  }

  disegna(stato, nomi, ridotte) {
    this.ridotte = ridotte; if (this.veicolo !== stato.veicolo) this._monta(stato.veicolo);
    const d = stato[this.stadio], n = nomi[this.stadio]; if (this.nome.textContent !== n) this.nome.textContent = n; this._braccia(stato, d);
    for (const [posto, p] of Object.entries(this.pezzi)) {
      this._cambia(p, posto === this.postoBraccia ? 'braccia' : posto); const tipo = p.q.tipoVista;
      const vuoto = !d || (tipo === 'velocita' || tipo === 'quota' ? d[tipo] === null : tipo === 'motori' ? !d.motori : tipo === 'braccia' ? !d.braccia && !d.originali?.braccia : d.angolo === null && !d.originali?.assetto);
      const eta = !vuoto && tipo !== 'assetto' ? d.eta?.[tipo] ?? 0 : 0;
      STRUMENTI[tipo].nutri(p.q, d ?? { velocita: null, quota: null, motori: null, propellente: null, angolo: null, braccia: null, sagoma: stato.veicolo[this.stadio].sagoma });
      const t = eta > 3 ? `letto ${fa(eta)}` : ''; if (p.eta.textContent !== t) p.eta.textContent = t;
      p.box.classList.toggle('vecchio', eta > 3); p.box.classList.toggle('vuoto', vuoto);
    }
  }
}
