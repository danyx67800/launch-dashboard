// Strumenti grandi di uno stadio. Un numero che il webcast non mostra piu' resta, attenuato, con la sua eta'.
import { STRUMENTI } from './hud.js';
import { el } from './svg.js';
import { Sequenza } from './sequenza.js';
import { crea, fa } from './testi.js';

const SEMPRE = ['velocita', 'quota', 'motori', 'assetto'];

export class Quadri {
  constructor(radice, stadio) { this.radice = radice; this.stadio = stadio; this.nome = crea('h2'); this.griglia = crea('div', 'griglia'); radice.classList.add('quadri'); radice.append(this.nome, this.griglia); this.pezzi = {}; }
  _monta(veicolo, ridotte) {
    const v = veicolo[this.stadio]; this.veicolo = veicolo; this.pezzi = {}; this.griglia.replaceChildren();
    const s = new Sequenza('quadri');
    SEMPRE.forEach((tipo, i) => {
      const q = STRUMENTI[tipo].crea(v, { sagoma: v.sagoma }); q.ferme = ridotte; const eta = crea('span', 'eta'), box = crea('div', `quadro ${tipo}`, el('svg', { viewBox: '-82 -80 164 160', 'aria-hidden': 'true' }, q.g), eta);
      this.griglia.append(box); this.pezzi[tipo] = { q, box, eta }; q.entra(s, i * 90);
    });
    s.avvia({ ridotte }); s.fine.then(() => s.libera());
  }
  disegna(stato, nomi, ridotte) {
    if (this.veicolo !== stato.veicolo) this._monta(stato.veicolo, ridotte);
    const d = stato[this.stadio], n = nomi[this.stadio]; if (this.nome.textContent !== n) this.nome.textContent = n;
    for (const [tipo, p] of Object.entries(this.pezzi)) {
      const vuoto = !d || (tipo === 'velocita' || tipo === 'quota' ? d[tipo] === null : tipo === 'motori' ? !d.motori : d.angolo === null && !d.originali?.assetto), eta = !vuoto && tipo !== 'assetto' ? d.eta?.[tipo] ?? 0 : 0;
      STRUMENTI[tipo].nutri(p.q, d ?? { velocita: null, quota: null, motori: null, propellente: null, angolo: null, sagoma: stato.veicolo[this.stadio].sagoma });
      const t = vuoto ? 'non letto' : eta > 3 ? `letto ${fa(eta)}` : ''; if (p.eta.textContent !== t) p.eta.textContent = t;
      p.box.classList.toggle('vecchio', eta > 3); p.box.classList.toggle('vuoto', vuoto);
    }
  }
}
