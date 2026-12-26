// Dopo il lancio: massimi, curve e file da scaricare. Solo valori letti dal webcast.
import { comando } from './canale.js';
import { Simulatore } from './simulatore.js';
import { grafici, nominali } from './missione.js';
import { conT, crea, nf } from './testi.js';

const VOCI = [['velocita', 'Velocità massima letta', 'km/h', 0], ['quota', 'Quota massima letta', 'km', 1], ['gforza', 'G massimi letti', 'g', 1]];

export class Riepilogo {
  constructor(radice, { comandi = false, errore = () => {} } = {}) {
    this.titolo = crea('h1'); this.sotto = crea('p', 'quando'); this.numeri = crea('div', 'numeri'); const a = crea('section'), b = crea('section'); this.g = grafici(a, b); this.azioni = crea('div', 'azioni'); this.comandi = comandi; this.errore = errore;
    this.tabella = crea('details', 'tabella'); radice.classList.add('riepilogo'); radice.append(crea('header', '', this.titolo, this.sotto), this.numeri, crea('div', 'pannelli', a, b), this.azioni, this.tabella);
  }
  async mostra(id) {
    if (this.id === id) return; this.id = id; const r = await fetch(`api/riepilogo/${encodeURIComponent(id)}`); if (!r.ok) { this.titolo.textContent = 'Registrazione non trovata'; this.id = null; return; }
    const d = await r.json(), p = await (await fetch(`dati/${d.profilo}.json`)).json(); if (this.id !== id) return;
    const nomi = NOMI[d.profilo] ?? NOMI.starship; this.titolo.textContent = d.titolo; this.sotto.textContent = d.punti.length ? `Telemetria letta dal webcast, da ${conT(d.da)} a ${conT(d.a)}` : 'Nessun valore letto in questa registrazione';
    this.numeri.replaceChildren(...['booster', 'nave'].flatMap((k) => VOCI.map(([n, t, u, c]) => { const m = d.massimi[`${k}_${n}`]; return m ? crea('div', 'numero', crea('span', 'che', `${t}, ${nomi[k]}`), crea('b', '', nf(c).format(m.v), crea('small', '', ` ${u}`)), crea('span', 'q', conT(m.T))) : null; }).filter(Boolean)));
    const volo = d.punti.filter((x) => x.T >= 0 && x.T < 4200), a = Math.max(300, Math.ceil(((volo.at(-1)?.T ?? 600) + 20) / 60) * 60), nom = nominali(new Simulatore(p), p);
    [['velocita', 0], ['quota', 1]].forEach(([n, i]) => this.g[i].imposta({ dati: d.punti, da: 0, a, adesso: null, nominali: nom(n), nomi }));
    const link = (h, t) => { const x = crea('a', 'bottone', t); x.href = h; x.setAttribute('download', ''); return x; }, az = [link(`api/telemetria/${id}.csv`, 'Scarica CSV'), link(`api/telemetria/${id}.json`, 'Scarica JSON')];
    if (this.comandi && d.origine) { const b = crea('button', 'primo', 'Riguarda il lancio'); b.onclick = async () => { b.disabled = true; try { await comando('api/apri', { url: d.origine, profilo: d.profilo, da: d.zero === null ? null : Math.max(0, d.zero - 40) }); location.href = 'all'; } catch (e) { this.errore(e.message); b.disabled = false; } }; az.unshift(b); }
    this.azioni.replaceChildren(...az);
    const f = nf(1), righe = []; for (let T = 0; T <= a; T += 30) { const q = volo.find((x) => x.T >= T && x.T < T + 5); if (q) righe.push(crea('tr', '', crea('td', '', conT(T)), ...['bv', 'bq', 'nv', 'nq'].map((c) => crea('td', '', q[c] === undefined ? '--' : f.format(q[c]))))); }
    this.tabella.replaceChildren(crea('summary', '', 'Valori ogni 30 secondi'), crea('table', '', crea('thead', '', crea('tr', '', ...['Tempo', `${nomi.booster} km/h`, `${nomi.booster} km`, `${nomi.nave} km/h`, `${nomi.nave} km`].map((x) => crea('th', '', x)))), crea('tbody', '', ...righe)));
  }
}
export const NOMI = { starship: { booster: 'Super Heavy', nave: 'Starship' }, 'falcon-9': { booster: 'Stage 1', nave: 'Stage 2' }, 'falcon-heavy': { booster: 'Stage 1', nave: 'Stage 2' } };
