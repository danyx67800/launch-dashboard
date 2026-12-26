import { el, g, posto, testo } from './svg.js';
import { Sequenza, espo } from './sequenza.js';
import { Valore, Motori, Assetto, Braccia, Globo, Vuoto } from './strumenti.js';
import { Timeline } from './timeline.js';
import { OrologioAngolo, OrologioCentro } from './orologio.js';

const Y = 990.7;
const POSTI = { sx: { esterno: 155.5, interno: 319.9 }, dx: { esterno: 1764, interno: 1600 } };

export const DEFINIZIONI = `
  <radialGradient id="fondo-disco"><stop offset="0" stop-color="#000" stop-opacity=".6"/><stop offset=".9" stop-color="#000" stop-opacity=".33"/><stop offset=".965" stop-color="#000" stop-opacity=".28"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
  <radialGradient id="ombra-globo" cx=".45" cy=".22" r=".85"><stop offset="0" stop-color="#fff" stop-opacity=".16"/><stop offset=".45" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".82"/></radialGradient>
  <radialGradient id="fondo-tl" gradientUnits="userSpaceOnUse" cx="0" cy="150" r="710" gradientTransform="translate(0 150) scale(1 .31) translate(0 -150)"><stop offset="0" stop-color="#000" stop-opacity=".9"/><stop offset=".5" stop-color="#000" stop-opacity=".56"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
  <linearGradient id="passato" gradientUnits="userSpaceOnUse" x1="-545" x2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".55" stop-color="#fff" stop-opacity=".95"/><stop offset="1" stop-color="#fff"/></linearGradient>
  <linearGradient id="futuro" gradientUnits="userSpaceOnUse" x1="-530" x2="530"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".3" stop-color="#fff" stop-opacity=".34"/><stop offset=".5" stop-color="#fff" stop-opacity=".46"/><stop offset=".75" stop-color="#fff" stop-opacity=".34"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
  <linearGradient id="interna" gradientUnits="userSpaceOnUse" x1="-545" x2="545"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".3" stop-color="#fff" stop-opacity=".3"/><stop offset=".7" stop-color="#fff" stop-opacity=".26"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
  <linearGradient id="metallo"><stop offset="0" stop-color="#8d9095"/><stop offset=".35" stop-color="#f4f5f6"/><stop offset=".7" stop-color="#dadcdf"/><stop offset="1" stop-color="#6f7378"/></linearGradient>
  <linearGradient id="piastre"><stop offset="0" stop-color="#17191d"/><stop offset=".35" stop-color="#53575e"/><stop offset="1" stop-color="#0d0f12"/></linearGradient>`;

/** Che cosa mostra ogni strumento, dato lo stato dello stadio. */
export const STRUMENTI = {
  velocita: { crea: (v) => new Valore({ etichetta: 'SPEED', unita: 'KM/H', massimo: v.vMax, formato: (x) => String(Math.round(x)) }), nutri: (s, d) => s.valore(d.velocita) },
  quota: { crea: (v) => new Valore({ etichetta: 'ALTITUDE', unita: 'KM', massimo: v.qMax, formato: (x) => (x >= 99.95 ? String(Math.round(x)) : x.toFixed(1)) }), nutri: (s, d) => s.valore(d.quota) },
  gforza: { crea: (v) => new Valore({ etichetta: 'G-FORCE', unita: 'G', massimo: v.gMax ?? 5, formato: (x) => x.toFixed(1) }), nutri: (s, d) => s.valore(d.gforza) },
  vuoto: { crea: () => new Vuoto(), nutri: () => {} },
  carico: { crea: () => new Valore({ etichetta: 'PAYLOADS', unita: 'DEPLOYED', massimo: 1, formato: (x) => String(Math.round(x)) }), nutri: (s, d) => s.valore(d.carico?.rilasciati ?? null, d.carico?.totale ?? 1) },
  motori: { crea: (v) => new Motori(v.motori), nutri: (s, d) => { s.accesi(d.motori); s.frazione(d.propellente); } },
  assetto: { crea: (v, d) => new Assetto(d.sagoma ?? v.sagoma), nutri: (s, d) => { s.tipo(d.sagoma); s.angolo(d.angolo); s.originale(d.angolo === null ? d.originali?.assetto : null); s.rientro(d.rientro, d.angolo ?? 0); s.g.style.setProperty('--zampe', d.zampe ?? 0); } },
  braccia: { crea: () => new Braccia(), nutri: (s, d) => { s.originale(d.braccia === null ? d.originali?.braccia : null); s.chiusura(d.braccia ?? 0); } },
  globo: { crea: () => new Globo(), nutri: (s, d) => { s.originale(d.luogo ? null : d.originali?.globo); if (d.luogo) s.posizione(...d.luogo); } },
};

class Pannello {
  constructor(lato, hud) {
    this.lato = lato; this.hud = hud;
    this.verso = lato === 'sx' ? -1 : 1;
    const sx = 'M-700 900H345Q376 900 399 917L590 1080H-700Z';
    this.sfondo = el('path', { class: 'pannello', d: sx });
    this.telaio = g('telaio', lato === 'sx' ? this.sfondo : el('g', { transform: 'translate(1920 0) scale(-1 1)' }, this.sfondo));
    this.strumenti = g('strumenti');
    this.nome = testo('stadio', (POSTI[lato].esterno + POSTI[lato].interno) / 2, 1051, '');
    this.gNome = g('nome-stadio', this.nome);
    this.g = g(`lato ${lato}`, this.telaio, this.strumenti, this.gNome);
    this.vista = null; this.montati = {}; this.uscenti = [];
    this.g.style.display = 'none';
  }

  static chiave(v) { return v ? `${v.esterno}|${v.interno}|${v.nome ?? ''}` : ''; }

  mostra(v) {
    const k = Pannello.chiave(v);
    if (this.seq) {
      if (k === Pannello.chiave(this.verso_a)) return;
      this.poi = v;
      if (k === Pannello.chiave(this.da) && !this.seq._indietro) { this.poi = undefined; this.seq.inverti(); [this.da, this.verso_a] = [this.verso_a, this.da]; } else this.seq.affretta();
      return;
    }
    if (k === Pannello.chiave(this.vista)) return;
    this._vai(v);
  }

  _monta(v, dove) {
    const [tipo, stadio] = v[dove].split(':'), def = STRUMENTI[tipo];
    if (!def) throw new Error(`Strumento sconosciuto: ${tipo}`);
    const s = def.crea(this.hud.veicolo[stadio], this.hud.ultimo?.[stadio] ?? {});
    s.ferme = this.hud.ridotte;
    s.posto = posto(POSTI[this.lato][dove], Y, s.g);
    s.def = def; s.stadio = stadio;
    this.strumenti.append(s.posto);
    this._nutri(s, this.hud.ultimo);
    return s;
  }

  _vai(v) {
    const s = new Sequenza(`pannello ${this.lato}`), prima = this.vista;
    const cambia = ['esterno', 'interno'].filter((d) => prima?.[d] !== v?.[d]);
    const nuovi = {}, vecchi = {};
    let base = 0;
    if (!prima) {
      this.g.style.display = '';
      const da = `translateX(${this.verso * 400}px)`;
      s.aggiungi(this.telaio, [{ transform: da }, { transform: 'none' }], { durata: 1500, curva: espo(1500, 300) });
      s.aggiungi(this.sfondo, [{ opacity: 0 }, { opacity: 1 }], { durata: 330 });
      base = 470;
    } else {
      for (const d of cambia) vecchi[d] = this.montati[d];
      if (vecchi.esterno) vecchi.esterno.esce(s, 0);
      if (vecchi.interno) vecchi.interno.esce(s, vecchi.interno instanceof Valore || !vecchi.esterno ? 0 : 215);
      base = 560;
    }
    if (v) {
      for (const d of cambia) nuovi[d] = this._monta(v, d);
      nuovi.esterno?.entra(s, base);
      nuovi.interno?.entra(s, base + (!prima && nuovi.interno instanceof Valore ? 170 : 0));
    } else {
      s.aggiungi(this.telaio, [{ transform: 'none' }, { transform: `translateX(${this.verso * 640}px)` }], { da: 300, durata: 600, curva: 'cubic-bezier(.6,0,.9,.5)' });
    }
    const nomePrima = prima?.nome ?? '', nomeDopo = v?.nome ?? '';
    if (nomePrima !== nomeDopo) {
      const mostra = nomeDopo && !nomePrima;
      if (nomeDopo) this.nome.textContent = nomeDopo;
      s.aggiungi(this.gNome, nomeDopo && nomePrima ? [{ opacity: 0 }, { opacity: 1 }] : mostra ? [{ opacity: 0, transform: 'translateY(6px)' }, { opacity: 0.55, transform: 'translateY(4px)', offset: 0.18 }, { opacity: 0.8, transform: 'translateY(1px)', offset: 0.5 }, { opacity: 1, transform: 'none' }] : [{ opacity: 1 }, { opacity: 0 }], { da: mostra ? 1050 : 0, durata: mostra ? 900 : 220 });
    } else if (!nomeDopo) this.nome.textContent = '';
    this.seq = s; this.da = prima; this.verso_a = v; this.uscenti = Object.values(vecchi);
    this.nuovi = Object.values(nuovi);
    const montatiDopo = v ? { ...this.montati, ...nuovi } : {};
    const montatiPrima = this.montati;
    this.montati = montatiDopo;
    s.avvia({ ridotte: this.hud.ridotte });
    s.fine.then((esito) => {
      const avanti = esito === 'completa';
      const resta = avanti ? v : prima;
      for (const x of avanti ? Object.values(vecchi) : Object.values(nuovi)) x.posto.remove();
      if (avanti && !v) for (const x of Object.values(montatiPrima)) x.posto.remove();
      this.montati = avanti ? montatiDopo : montatiPrima;
      this.nome.textContent = resta?.nome ?? '';
      if (!resta) this.g.style.display = 'none';
      s.libera();
      this.vista = resta; this.seq = null; this.uscenti = [];
      if (this.poi !== undefined) { const p = this.poi; this.poi = undefined; this.mostra(p); }
    });
  }

  _nutri(s, stato) { if (stato?.[s.stadio]) s.def.nutri(s, stato[s.stadio]); }
  aggiorna(stato) { for (const s of [...Object.values(this.montati), ...this.uscenti]) this._nutri(s, stato); }
}

export class Hud {
  constructor(radice, { ridotte = matchMedia('(prefers-reduced-motion: reduce)').matches } = {}) {
    this.radice = radice; this.ridotte = ridotte;
    radice.classList.add('hud');
    this.angolo = new OrologioAngolo(); this.centro = new OrologioCentro(); this.timeline = new Timeline();
    this.sx = new Pannello('sx', this); this.dx = new Pannello('dx', this);
    this.gCentro = g('centro', posto(960, 932.7, this.timeline.g), this.centro.g);
    this.gCentro.style.display = 'none'; this.angolo.g.style.display = 'none';
    const tela = (classe, ...figli) => el('svg', { class: `tela ${classe}`, viewBox: '0 0 1920 1080', 'aria-hidden': 'true' }, ...figli);
    const definizioni = el('defs'); definizioni.innerHTML = DEFINIZIONI;
    this.badge = document.createElement('div'); this.badge.className = 'origine';
    radice.append(tela('t-centro', definizioni, this.gCentro), tela('t-sx', this.sx.g, this.angolo.g), tela('t-dx', this.dx.g), this.badge);
    this.orologio = null;
    this._misura = new ResizeObserver(() => this._disponi()); this._misura.observe(radice);
    this._disponi();
  }

  /** Su 16:9 coincide con il webcast; su schermi piu' larghi i pannelli restano ai bordi. */
  _disponi() {
    const { clientWidth: w, clientHeight: h } = this.radice;
    if (w && h) this.radice.style.setProperty('--tela', `${Math.min(w, h * 16 / 9)}px`);
  }

  riduci(si) { this.ridotte = si; this.timeline.ridotte = si; this.radice.classList.toggle('ridotte', si); for (const p of [this.sx, this.dx]) for (const s of Object.values(p.montati)) s.ferme = si; }

  _cambiaOrologio(nuovo) {
    if (this.seqOra) {
      if (nuovo === this.versoOra) this.poiOra = undefined;
      else if (this.poiOra !== nuovo) { this.poiOra = nuovo; this.seqOra.affretta(4); }
      return;
    }
    if (nuovo === this.orologio) return;
    const s = new Sequenza('orologio'), da = this.orologio;
    let t = 0;
    if (da === 'angolo') { this.angolo.esce(s, 0); t = 610; }
    if (da === 'centro') { this.centro.esce(s, 0); this.timeline.esce(s, 0); t = 600; }
    if (!da) t = 0;
    if (nuovo === 'angolo') { this.angolo.g.style.display = ''; this.angolo.entra(s, t); }
    if (nuovo === 'centro') { this.gCentro.style.display = ''; this.timeline.entra(s, t); this.centro.entra(s, t + 480); }
    this.seqOra = s; this.versoOra = nuovo;
    s.avvia({ ridotte: this.ridotte });
    this.timeline.segui(nuovo === 'centro' ? s : null);
    s.fine.then(() => {
      if (nuovo !== 'angolo') this.angolo.g.style.display = 'none';
      if (nuovo !== 'centro') this.gCentro.style.display = 'none';
      s.libera(); this.timeline.segui(null);
      this.orologio = nuovo; this.seqOra = null;
      if (this.poiOra !== undefined) { const p = this.poiOra; this.poiOra = undefined; this._cambiaOrologio(p); }
    });
  }

  /** Disegna uno stato completo. Va chiamata a ogni fotogramma; le sequenze partono dalle differenze. */
  disegna(stato) {
    this.ultimo = stato; this.veicolo = stato.veicolo;
    const c = this.radice.classList;
    if (this._origine !== stato.origine) {
      this._origine = stato.origine;
      c.toggle('simulata', stato.origine === 'SIMULATA'); c.toggle('assente', !stato.origine);
      this.badge.textContent = stato.origine ?? 'NESSUN DATO';
    }
    if (this._fase !== stato.fase) { c.remove(`fase-${this._fase}`); c.add(`fase-${stato.fase}`); this._fase = stato.fase; }
    this.timeline.imposta(stato.eventi);
    this._cambiaOrologio(stato.orologio);
    this.sx.mostra(stato.viste?.sx ?? null); this.dx.mostra(stato.viste?.dx ?? null);
    this.sx.aggiorna(stato); this.dx.aggiorna(stato);
    this.timeline.aggiorna(stato.t);
    this.angolo.aggiorna(stato.t, stato.missione, stato.nota); this.centro.aggiorna(stato.t, stato.missione, stato.nota);
  }
}
