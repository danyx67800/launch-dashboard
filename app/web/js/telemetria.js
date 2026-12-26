// Dai campioni del server allo stato che ogni pagina disegna. Quello che manca resta null; la simulazione e' sempre dichiarata.
import { Simulatore } from './simulatore.js';

const TIENI = 1.5, SIM_DOPO = 8;      // secondi senza lettura: prima resta l'ultimo stato, poi vuoto, infine il profilo nominale

export class Telemetria {
  constructor(canale) {
    this.canale = canale; this.profilo = null; this.sim = null; this.ritagli = {}; this.muto = 0; this.ultimo = null; this.campione = null;
    canale.suStato((s) => { if (s.aperta) this.carica(s.hud); if (s.epoca !== this.epoca) { this.epoca = s.epoca; this.ritagli = {}; this.muto = 0; this.ultimo = null; } });
  }
  async carica(nome) {
    if (this.chiesto === nome) return; this.chiesto = nome;
    const p = await (await fetch(`dati/${nome}.json`)).json();
    if (this.chiesto === nome) { this.profilo = p; this.sim = new Simulatore(p); }
  }
  /** Orari previsti: quelli pubblicati per questo lancio se ci sono, altrimenti quelli tipici del vettore. */
  eventi() {
    const l = this.canale.stato.lancio, s = this.canale.stato;
    return l && s.hud === l.vettore && l.vettore !== 'starship' && l.eventi.length > 4 ? l.eventi : this.profilo?.eventi ?? [];
  }
  get nome() { const s = this.canale.stato; return (s.lancio?.nome ?? s.titolo ?? '').toUpperCase(); }

  _webcast(c) {
    const v = this.profilo.veicolo, o = {};
    for (const k of ['booster', 'nave']) {
      const d = c[k];
      for (const [n, u] of Object.entries(d.ritagli ?? {})) this.ritagli[`${k}:${n}`] = u;
      const pila = !c.separato && k === 'booster' && v[k].pila, r = this.ritagli;
      o[k] = { velocita: d.velocita ?? null, quota: d.quota ?? null, gforza: d.gforza ?? null, motori: d.motori ?? null, propellente: d.propellente ?? null, angolo: d.angolo ?? null, scorcio: d.scorcio ?? 1,
        sagoma: pila || v[k].sagoma, braccia: d.braccia ? { sx: d.braccia[0], dx: d.braccia[1], preso: d.braccia[2] } : null, zampe: 0, luogo: null, eta: { velocita: d.eta_velocita, quota: d.eta_quota, motori: d.eta_motori, braccia: d.eta_braccia },
        carico: d.carico === undefined ? null : { rilasciati: d.carico, totale: d.frazione_carico > 0.02 && d.carico ? d.carico / d.frazione_carico : 1 },
        originali: { globo: r[`${k}:globo`] } };
    }
    return { t: c.T ?? 0, conT: c.T !== null, origine: 'WEBCAST', fase: c.fase, nota: c.nota, missione: this.nome, veicolo: v, eventi: this.eventi(), orologio: c.T === null ? null : c.orologio, viste: c.viste, separato: c.separato, ...o };
  }
  vuoto() { return { t: 0, conT: false, origine: null, fase: 'conto', nota: null, missione: '', veicolo: this.profilo.veicolo, eventi: [], orologio: null, viste: { sx: null, dx: null }, booster: null, nave: null }; }

  /** Stato all'istante p del flusso. null finche' il profilo non e' pronto. */
  leggi(p) {
    if (!this.profilo) return null;
    const s = this.canale.stato, c = this.campione = s.aperta ? this.canale.a(p + s.scarto) : null; let stato;
    if (c?.origine === 'WEBCAST') { this.muto = 0; this.leggibile = s.url ?? s.titolo; stato = this._webcast(c); } else {
      this.muto ||= performance.now(); const da = (performance.now() - this.muto) / 1000, attesa = s.solo_orologio ? 0 : SIM_DOPO;
      // webcast gia' letto e grafica assente (altra inquadratura, volo finito): restano gli ultimi valori con la loro eta', non si passa a quelli simulati
      const letti = Number.isFinite(c?.T) && !s.solo_orologio && ((this.leggibile !== undefined && this.leggibile === (s.url ?? s.titolo)) || (c.T >= 0 && ['booster', 'nave'].some((k) => Number.isFinite(c[k]?.velocita ?? c[k]?.quota))));
      if (letti && !(this.ultimo?.origine === 'WEBCAST' && da <= TIENI)) stato = { ...this._webcast(c), origine: null, conT: false, orologio: null, viste: { sx: null, dx: null } };
      else if (this.canale.opzioni.simulata !== false && Number.isFinite(c?.T) && da >= attesa) stato = { ...this.sim.stato(c.T), missione: this.nome, conT: true, fase: c.fase ?? (c.T < 0 ? 'conto' : 'volo'), nota: c.nota ?? null, separato: c.T >= this.profilo.separazione };
      else if (this.ultimo?.origine === 'WEBCAST' && da <= TIENI && s.aperta) stato = this.ultimo;
      else stato = this.vuoto();
    }
    // tempo di missione anche quando in questo momento non si legge nulla: viene dal T-0 gia' trovato
    const z = s.aperta ? this.canale.zero(p) : null;
    stato.T = stato.conT ? stato.t : Number.isFinite(c?.T) ? c.T : z === null ? null : p + s.scarto - z; stato.stimato = !stato.conT && stato.T !== null;
    return (this.ultimo = stato);
  }
}
