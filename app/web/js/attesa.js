// Attesa: prossimo lancio SpaceX, conto alla rovescia, scheda e lanci successivi.
import { conT, crea, dataLancio, esatto } from './testi.js';

export class Attesa {
  constructor(radice, canale) {
    this.canale = canale; this.t = crea('p', 'conto grande'); this.nome = crea('h1'); this.quando = crea('p', 'quando'); this.stato = crea('p', 'stato-lancio'); this.scheda = crea('dl'); this.testo = crea('p', 'descrizione'); this.poi = crea('ol', 'poi'); this.nota = crea('p', 'nota');
    radice.classList.add('attesa'); radice.append(crea('div', 'primo-lancio', this.nome, this.t, this.quando, this.stato), crea('div', 'scheda', this.scheda, this.testo), crea('div', 'successivi', crea('h2', '', 'Prossimi lanci'), this.poi), this.nota); this.radice = radice;
    canale.su('lanci', (l) => this._elenco(l));
  }
  _elenco(l) {
    const [p, ...altri] = l.prossimi; this.p = p; this.radice.classList.toggle('senza', !p);
    if (!p) { this.nome.textContent = 'Nessun lancio in calendario'; this.t.textContent = ''; this.quando.textContent = ''; this.stato.textContent = l.errore ?? 'Il calendario non è ancora arrivato.'; for (const e of [this.scheda, this.poi]) e.replaceChildren(); this.testo.textContent = ''; this.nota.textContent = ''; return; }
    this.nome.textContent = p.nome; this.quando.textContent = dataLancio(p);
    const r = l.rinvio, sposta = r ? Math.round((r.a - r.da) / 60) : 0; this.stato.textContent = [p.stato_nome, p.motivo, r ? `T-0 spostato di ${sposta > 0 ? '+' : '−'}${Math.abs(sposta) < 120 ? `${Math.abs(sposta)} min` : `${Math.round(Math.abs(sposta) / 60)} ore`}` : '', p.in_onda ? 'webcast in onda' : ''].filter(Boolean).join(' · ');
    this.scheda.replaceChildren(...[['Vettore', p.vettore_nome], ['Rampa', [p.rampa, p.luogo].filter(Boolean).join(', ')], ['Orbita', p.orbita], ['Tipo', p.tipo]].filter(([, v]) => v).flatMap(([k, v]) => [crea('dt', '', k), crea('dd', '', v)]));
    this.testo.textContent = p.descrizione; this.poi.replaceChildren(...altri.slice(0, 6).map((x) => crea('li', '', crea('span', 'n', x.nome), crea('span', 'v', x.vettore_nome), crea('span', 'd', dataLancio(x)))));
    this.nota.textContent = [l.errore, 'Calendario: Launch Library 2, The Space Devs. Progetto non ufficiale, senza legami con SpaceX.'].filter(Boolean).join(' · ');
  }
  disegna() {
    const p = this.p; if (!p) return; const T = Date.now() / 1000 - p.net, t = esatto(p) ? conT(T) : 'Data da fissare'; if (t !== this.v) { this.v = t; this.t.textContent = t; }
    this.t.classList.toggle('scritta', !esatto(p)); const giorni = Math.floor(-T / 86400); if (esatto(p) && giorni >= 4) { const g = `Tra ${giorni} giorni`; if (this.t.textContent !== g) this.t.textContent = g; this.v = null; }
  }
}
