// Vista missione: tempo, prossimo evento, timeline, grafici e mappa nominale.
import { Grafico } from './grafico.js';
import { Mappa } from './mappa.js';
import { Timeline } from './timeline.js';
import { OrologioCentro } from './orologio.js';
import { el, posto } from './svg.js';
import { conT, crea } from './testi.js';

/** Punti dei grafici: salvati dal server piu' quelli in arrivo. Mai oltre l'istante che si sta guardando. */
export class Curve {
  constructor(canale) {
    this.canale = canale; this.punti = new Map(); this.versione = 0;
    canale.suStato((s) => { const k = s.aperta ? `${s.registro}|${s.epoca}` : null; if (k === this.chiave) return; const cambia = !k || s.registro !== this.registro; this.chiave = k; this.registro = s.registro; if (cambia) { this.punti.clear(); this.versione++; } if (k) this._chiedi(k); });
  }
  async _chiedi(k) { try { const r = await (await fetch('api/serie')).json(); if (this.chiave !== k || r.registro !== this.registro) return; for (const p of r.punti) this.punti.set(Math.floor(p.T), p); this.versione++; } catch { /* si riprova al prossimo cambio */ } }
  avanza() {
    for (const c of this.canale.campioni.slice(-160)) {
      if (c.origine !== 'WEBCAST' || c.T === null || c.s <= (this.visto?.[0] === this.chiave ? this.visto[1] : -1)) continue;
      const p = { T: c.T }; for (const [k, a] of [['booster', 'b'], ['nave', 'n']]) for (const [n, x] of [['velocita', 'v'], ['quota', 'q']]) if (Number.isFinite(c[k][n]) && (c[k][`eta_${n}`] ?? 0) < .5) p[a + x] = c[k][n];
      if (Object.keys(p).length > 1) { this.punti.set(Math.floor(c.T), p); this.versione++; } this.visto = [this.chiave, c.s];
    }
    if (this.fatta !== this.versione) { this.fatta = this.versione; this.lista = [...this.punti.values()].sort((a, b) => a.T - b.T); }
    return this.lista ?? [];
  }
}

export function nominali(sim, p) {
  const fine = p.eventi.find((e) => e.id === 'seco')?.t ?? 520, giu = p.booster.velocita.at(-1)[0];
  return (n) => ({ booster: sim.f.booster[n], nave: sim.f.nave[n], fino: { booster: giu, nave: fine * 1.15 } });
}
/** Finestra di tempo dei grafici: la salita, poi il volo, poi la fase in corso. */
export function finestra(T, fine) { const f = Math.ceil(fine * 1.15 / 60) * 60; return T === null || T <= f ? [0, f] : T <= 4200 ? [0, Math.ceil(T / 300) * 300] : [T - 900, T + 300]; }

export function grafici(a, b) { return [new Grafico(a, { titolo: 'Velocità', unita: 'km/h', chiave: 'v' }), new Grafico(b, { titolo: 'Quota', unita: 'km', chiave: 'q', cifre: 1 })]; }

export class Missione {
  constructor(radice, { curve, ridotte }) {
    this.curve = curve; this.ridotte = ridotte;
    this.dopo = crea('p', 'dopo'); this.origine = crea('span', 'marca'); this.testa = crea('header', 'testa-missione', this.dopo, this.origine);
    // la stessa composizione al centro del webcast: arco degli eventi, tempo di missione, nome del lancio
    this.linea = new Timeline(); this.linea.fondo.remove(); this.linea.ridotte = ridotte; this.ora = new OrologioCentro();
    this.riga = crea('div', 'linea-tempo', el('svg', { viewBox: '400 890 1120 158', role: 'img' }, posto(960, 932.7, this.linea.g), this.ora.g));
    const [a, b, c] = [crea('section'), crea('section'), crea('section')]; this.g = grafici(a, b); this.mappa = new Mappa(c); this.mappa.ridotte = ridotte; this.pannelli = crea('div', 'pannelli', a, b, c);
    radice.append(this.testa, this.riga, this.pannelli);
  }
  disegna(stato, tel, nomi, lancio) {
    const T = stato.T, p = tel.profilo, metti = (e, t) => { if (e.textContent !== t) e.textContent = t; }, eventi = tel.eventi();
    this.ora.aggiorna(T, tel.nome, stato.nota); this.ora.g.classList.toggle('stimato', !!stato.stimato);
    const prossimo = T === null ? null : eventi.find((e) => e.t > T);
    metti(this.dopo, (prossimo ? `${prossimo.nome} tra ${conT(prossimo.t - T).slice(2)}` : T === null ? 'Orologio non ancora letto' : ''));
    metti(this.origine, stato.origine ?? (tel.canale.stato.attende ? 'LEGGO' : 'NESSUN DATO')); this.origine.classList.toggle('simulata', stato.origine === 'SIMULATA'); this.origine.classList.toggle('niente', !stato.origine);
    this.linea.imposta(eventi); this.linea.g.style.visibility = T === null ? 'hidden' : ''; if (T !== null) this.linea.aggiorna(T);
    if (!this.g[0].box.clientWidth) return;
    const ora = performance.now(); if (ora - (this.fatto ?? -1e9) < 500) return; this.fatto = ora;
    const dati = this.curve.avanza(), fine = p.eventi.find((e) => e.id === 'seco')?.t ?? 520, [da, a] = finestra(T, fine), nom = (this.nom ??= new Map()).get(p) ?? this.nom.set(p, nominali(tel.sim, p)).get(p);
    const nomiLunghi = nomi; this.g[0].imposta({ dati, da, a, adesso: T ?? -1e9, nominali: nom('velocita'), nomi: nomiLunghi }); this.g[1].imposta({ dati, da, a, adesso: T ?? -1e9, nominali: nom('quota'), nomi: nomiLunghi });
    this.mappa.disegna(p, T, lancio);
  }
}
