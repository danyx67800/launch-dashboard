// Barra del tempo: una finestra ingrandita sul lancio, sopra una striscia sottile con tutto il flusso.
// Il server resta l'unica fonte: qui si anticipa solo la posizione richiesta, finche' non arriva la conferma.
import { comando } from './canale.js';
import { conT, ore, leggiTempo, crea } from './testi.js';

const PASSI = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 14400, 21600];
const limita = (v, a, b) => Math.max(a, Math.min(b, v));
const PESO = { liftoff: 0, sep: 1, maxq: 2, seco: 3, booster: 4, landing: 4, 'booster-landing': 4, deploy: 5, 'payload-deploy': 5 };

export class Barra {
  /** @param opz {canale, eventi() -> [{nome,t,id}], istante(), errore(testo)} */
  constructor(el, opz) {
    Object.assign(this, opz); this.el = el; this.a = 0; this.b = 1; this.mia = false; this.voluta = null; this.segni = [];
    const bottone = (t, nome, f, classe = '') => { const x = crea('button', classe, t); x.type = 'button'; x.title = nome; x.setAttribute('aria-label', nome); x.onclick = f; return x; };
    this.pausa = bottone('', 'Pausa (spazio)', () => this.alterna(), 'pausa');
    this.t = crea('b', 'tempo'); this.dove = crea('span', 'dove');
    this.campo = crea('input'); Object.assign(this.campo, { size: 9, placeholder: 'T+2:30', title: 'Scrivi T+2:30, T-0:45 oppure il punto del video, 46:00', autocomplete: 'off', spellcheck: false }); this.campo.setAttribute('aria-label', 'Vai a');
    const vai = crea('form', 'vai', this.campo, bottone('Vai', 'Vai a questo punto', () => {})); vai.lastChild.type = 'submit';
    vai.onsubmit = (e) => { e.preventDefault(); this._scritto(); };
    this.lancio = bottone('Lancio', 'Mostra la zona del lancio', () => this.zona(true)); this.tutto = bottone('Tutto', 'Mostra tutto il flusso', () => { this.mia = true; this._vista(0, this.fondo()); });
    this.diretta = bottone('Torna alla diretta', 'Vai al punto piu\' recente', () => this.vai(this.fondo()), 'diretta');
    this.riga = crea('div', 'riga-comandi', crea('div', 'salti', bottone('−1 min', 'Indietro di un minuto (Maiusc ←)', () => this.salta(-60)), bottone('−10 s', 'Indietro di 10 secondi (←)', () => this.salta(-10)), this.pausa,
      bottone('+10 s', 'Avanti di 10 secondi (→)', () => this.salta(10)), bottone('+1 min', 'Avanti di un minuto (Maiusc →)', () => this.salta(60))),
    crea('div', 'letture', this.t, this.dove), this.diretta, crea('div', 'finestra', this.lancio, this.tutto, bottone('−', 'Riduci', () => this.zoom(1.6)), bottone('+', 'Ingrandisci', () => this.zoom(1 / 1.6)), vai));
    this.eventiEl = crea('div', 'eventi'); this.scala = crea('div', 'scala'); this.fatto = crea('i', 'fatto'); this.cursore = crea('i', 'cursore'); this.mira = crea('i', 'mira'); this.buio = crea('div', 'buio');
    this.pista = crea('div', 'pista', this.buio, this.fatto, this.mira, this.cursore);
    Object.assign(this.pista, { tabIndex: 0 }); for (const [k, v] of [['role', 'slider'], ['aria-label', 'Punto del flusso'], ['aria-valuemin', '0']]) this.pista.setAttribute(k, v);
    this.foto = crea('img'); this.foto.alt = ''; this.scritta = crea('b'); this.sotto = crea('span'); this.fumetto = crea('div', 'fumetto', this.foto, this.scritta, this.sotto); this.fumetto.hidden = true;
    this.riquadro = crea('i', 'riquadro'); this.punto = crea('i', 'punto'); this.lanci = crea('div', 'lanci'); this.striscia = crea('div', 'striscia', this.lanci, this.riquadro, this.punto); this.striscia.title = 'Tutto il flusso: trascina il riquadro per spostare la finestra';
    this.zonaPista = crea('div', 'zona-pista', this.eventiEl, this.pista, this.scala, this.fumetto);
    this.nota = crea('p', 'nota-barra');
    el.classList.add('barra'); el.append(this.riga, this.zonaPista, this.striscia, this.nota);
    this._gesti(); new ResizeObserver(() => { this.largo = this.pista.clientWidth; this.disegnata = null; }).observe(this.pista);
    this.canale.suStato((s) => this._stato(s));
  }

  fondo() { return Math.max(1, this.canale.fondo()); }
  posizione() { return this.trascino ?? this.voluta ?? this.istante(); }
  get occupata() { return this.trascino !== undefined || this.el.matches(':hover') || (this.el.contains(document.activeElement) && document.activeElement !== this.pista && document.activeElement.matches('input')); }

  // ---- comandi -------------------------------------------------------------------------------------
  async _manda(via, corpo) {
    const n = this.giro = (this.giro ?? 0) + 1;
    try { const r = await comando(via, corpo); if (n === this.giro) { this.voluta = r.pos; setTimeout(() => { if (n === this.giro) this.voluta = null; }, 350); } } catch (e) { if (n === this.giro) this.voluta = null; this.errore(e.message === 'Failed to fetch' ? 'Il server non risponde' : e.message); }
  }
  vai(s) { if (!this.canale.stato.aperta) return; this.voluta = limita(s, 0, this.fondo()); this._manda('api/vai', { valore: this.voluta }); this._segui(true); }
  /** I clic ravvicinati si sommano, qui e sul server. */
  salta(di) { if (!this.canale.stato.aperta) return; this.voluta = limita((this.voluta ?? this.istante()) + di, 0, this.fondo()); this._manda('api/salta', { valore: di }); this._segui(true); }
  alterna() { const s = this.canale.stato; if (s.aperta) comando('api/pausa', { si: s.va }).catch((e) => this.errore(e.message)); }
  _scritto() {
    const x = leggiTempo(this.campo.value); let s = x?.s;
    if (x && 'T' in x) { const z = this._zeroDi(x.T); if (z === null) { this.errore('Il T-0 di questo video non e\' ancora noto: scrivi il punto del video, per esempio 46:00'); return; } s = z + x.T; }
    if (s === undefined) { this.errore('Scrivi T+2:30, T-0:45 oppure 46:00'); return; }
    this.campo.value = ''; this.campo.blur(); this.vai(s);
  }
  /** Un T+ puo' cadere in un tratto successivo a un'interruzione: vince il tratto che lo contiene. */
  _zeroDi(T) { const c = (this.canale.stato.tratti ?? []).filter((t) => t.zero !== null); return (c.find((t) => t.zero + T >= t.da && (t.a === null || t.zero + T < t.a)) ?? c[0])?.zero ?? null; }

  // ---- finestra ------------------------------------------------------------------------------------
  _vista(a, b) {
    const f = this.fondo(), l = limita(b - a, 20, f); this.a = limita(a, 0, f - l); this.b = this.a + l; this.disegnata = null;
  }
  zoom(k, perno) { this.mia = true; const p = perno ?? limita(this.posizione(), this.a, this.b), q = (p - this.a) / (this.b - this.a), l = limita((this.b - this.a) * k, 20, this.fondo()); this._vista(p - q * l, p + (1 - q) * l); }
  /** Zona del lancio: da dieci minuti prima all'ultimo evento del volo. */
  zona(chiesta) {
    if (chiesta) this.mia = false;
    const t = (this.canale.stato.tratti ?? []).find((x) => x.zero !== null && x.zero >= x.da - 60);
    if (t) { const e = this.eventi().filter((x) => x.t > 0 && x.t < 2400), u = e.length ? Math.max(...e.map((x) => x.t)) : 900; this._vista(t.zero - 420, t.zero + u + 240); } else { const p = this.istante(), f = this.fondo(); if (f < 10800) this._vista(0, f); else this._vista(p - 1200, p + 2400); }
    this._segui();
  }
  _segui(subito) {
    const p = this.posizione(), l = this.b - this.a;
    if (this.trascino !== undefined || (this.mia && !subito && this.fuori)) return;
    if (p > this.b - l * .03 || p < this.a) this._vista(p - l * .25, p + l * .75);
  }
  _stato(s) {
    if (!s.aperta) { this.flusso = null; return; }
    const zeri = JSON.stringify(s.tratti?.map((t) => [t.da, t.zero === null])) + s.hud + (s.lancio?.id ?? '');
    if (s.url !== this.flusso) { this.flusso = s.url; this.mia = false; this.zeri = null; this.voluta = null; }
    if (zeri !== this.zeri) { this.zeri = zeri; if (!this.mia) this.zona(); }
    this.disegnata = null;
  }

  // ---- gesti ---------------------------------------------------------------------------------------
  _gesti() {
    const p = this.pista, a = (e) => { const r = p.getBoundingClientRect(); return this.a + limita((e.clientX - r.left) / r.width, 0, 1) * (this.b - this.a); };
    const mostra = (e) => { this.mostrato = a(e); this._fumetto(this.mostrato); };
    p.addEventListener('pointerdown', (e) => { if (e.button) return; p.setPointerCapture(e.pointerId); this.trascino = a(e); mostra(e); e.preventDefault(); p.focus({ preventScroll: true }); });
    p.addEventListener('pointermove', (e) => { if (this.trascino !== undefined) this.trascino = a(e); mostra(e); this.x = e.clientX; });
    p.addEventListener('pointerup', () => { if (this.trascino === undefined) return; const s = this.trascino; this.trascino = undefined; this.vai(s); });
    p.addEventListener('pointercancel', () => { this.trascino = undefined; this._fumetto(null); }); p.addEventListener('pointerleave', () => { if (this.trascino === undefined) this._fumetto(null); });
    p.addEventListener('keydown', (e) => { const f = { Home: () => this.vai(0), End: () => this.vai(this.fondo()), PageUp: () => this.salta(300), PageDown: () => this.salta(-300) }[e.key]; if (f) { e.preventDefault(); f(); } });
    this.zonaPista.addEventListener('wheel', (e) => { e.preventDefault(); if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) { this.mia = true; const d = e.deltaX / this.largo * (this.b - this.a); this._vista(this.a + d, this.b + d); this.fuori = true; } else this.zoom(Math.exp(limita(e.deltaY, -60, 60) * .006), a(e)); }, { passive: false });
    const st = this.striscia; let presa = null; const q = (e) => { const r = st.getBoundingClientRect(); return limita((e.clientX - r.left) / r.width, 0, 1) * this.fondo(); };
    const sposta = (e) => { const c = q(e) - presa, l = this.b - this.a; this.mia = true; this.fuori = true; this._vista(c - l / 2, c + l / 2); };
    st.addEventListener('pointerdown', (e) => { st.setPointerCapture(e.pointerId); const c = (this.a + this.b) / 2, x = q(e); presa = Math.abs(x - c) < (this.b - this.a) / 2 ? x - c : 0; sposta(e); }); st.addEventListener('pointermove', (e) => { if (presa !== null) sposta(e); });
    for (const n of ['pointerup', 'pointercancel']) st.addEventListener(n, () => { presa = null; });
  }

  _fumetto(s) {
    if (s === null || !this.canale.stato.aperta) { this.fumetto.hidden = true; this.mira.style.opacity = 0; clearTimeout(this.attesaFoto); return; }
    const x = (s - this.a) / (this.b - this.a) * this.largo, z = this.canale.zero(s), T = z === null ? null : s - z;
    this.fumetto.hidden = false; this.mira.style.opacity = 1; this.mira.style.transform = `translateX(${x}px)`;
    const m = (this.fumetto.offsetWidth || 200) / 2; this.fumetto.style.transform = `translateX(${limita(x, m, this.largo - m) - m}px)`;
    this.scritta.textContent = T === null ? ore(s) : conT(T);
    const v = this.segni.filter((e) => Math.abs(e.s - s) < (this.b - this.a) * .012).sort((e, f) => Math.abs(e.s - s) - Math.abs(f.s - s))[0]; this.sotto.textContent = v ? v.nome : T === null ? '' : ore(s);
    clearTimeout(this.attesaFoto); const k = Math.round(s / 3);
    if (k !== this.chiaveFoto) this.attesaFoto = setTimeout(() => {
      this.chiaveFoto = k; const i = new Image(); i.onload = () => { if (this.chiaveFoto === k) { this.foto.src = i.src; this.foto.classList.add('c'); } }; i.onerror = () => { if (this.chiaveFoto === k) this.foto.classList.remove('c'); }; i.src = `api/anteprima?s=${(k * 3).toFixed(0)}&e=${encodeURIComponent(this.flusso?.slice(-14) ?? '')}`;
    }, 130);
  }

  // ---- disegno -------------------------------------------------------------------------------------
  _griglia() {
    const L = this.largo, l = this.b - this.a, x = (s) => (s - this.a) / l * L, tratti = (this.canale.stato.tratti ?? []).filter((t) => t.da < this.b && (t.a ?? Infinity) > this.a), segni = [], tacche = [], bui = [];
    const passo = PASSI.find((p) => p / l * L >= 78) ?? 43200;
    for (const t of tratti) {
      const z = t.zero ?? 0, da = Math.max(this.a, t.da), a = Math.min(this.b, t.a ?? this.b);
      for (let n = Math.ceil((da - z) / passo); n * passo + z <= a; n++) { const s = n * passo + z, e = crea('span', n === 0 && t.zero !== null ? 'tacca zero' : 'tacca', t.zero === null ? ore(s) : conT(n * passo)); e.style.transform = `translateX(${x(s).toFixed(1)}px)`; tacche.push(e); }
      if (t.da > this.a) { const e = crea('i', 'stacco'); e.title = 'Interruzione nella trasmissione'; e.style.left = `${x(t.da)}px`; bui.push(e); }
      if (t.zero !== null) for (const v of this.eventi()) { const s = t.zero + v.t; if (s >= Math.max(t.da, this.a) && s <= a) segni.push({ ...v, s }); }
    }
    // prima gli eventi importanti: gli altri tengono il segno e il nome compare al passaggio
    const righe = [[], []]; for (const e of [...segni].sort((p, q) => (PESO[p.id] ?? 9) - (PESO[q.id] ?? 9) || p.s - q.s)) { const w = e.nome.length * 7.4 + 18, c = limita(x(e.s), w / 2, L - w / 2); e.riga = righe.findIndex((r) => r.every(([d, v]) => Math.abs(d - c) > (v + w) / 2)); if (e.riga >= 0) { righe[e.riga].push([c, w]); e.spinta = c - x(e.s); } }
    this.segni = segni;
    this.eventiEl.replaceChildren(...segni.map((e) => { const n = crea('span', '', e.nome), b = crea('button', `evento r${e.riga}`, n); b.type = 'button'; b.style.transform = `translateX(${x(e.s).toFixed(1)}px)`; n.style.marginLeft = `${(e.spinta ?? 0).toFixed(0)}px`; b.title = `${e.nome} · ${conT(e.t)} (orario previsto)`; b.setAttribute('aria-label', b.title); b.onclick = () => this.vai(e.s - 3); b.onpointerenter = () => this._fumetto(e.s); b.onpointerleave = () => this._fumetto(null); return b; }));
    this.scala.replaceChildren(...tacche); this.buio.replaceChildren(...bui);
    const f = this.fondo(); this.riquadro.style.left = `${this.a / f * 100}%`; this.riquadro.style.width = `${Math.max(.6, l / f * 100)}%`; this.striscia.classList.toggle('intera', l > f * .97);
    this.lanci.replaceChildren(...(this.canale.stato.tratti ?? []).filter((t) => t.zero !== null && t.zero >= t.da).map((t) => { const i = crea('i'); i.style.left = `${t.zero / f * 100}%`; i.title = 'T-0'; return i; }));
  }

  /** Va chiamata mentre la barra e' visibile. */
  disegna() {
    const s = this.canale.stato; if (!s.aperta || !this.largo) return;
    if (s.diretta && Math.abs(this.fondo() - (this.fondoVisto ?? 0)) > 2) { this.fondoVisto = this.fondo(); this.disegnata = null; }
    this._segui();
    const chiave = `${this.a.toFixed(2)}|${this.b.toFixed(2)}|${this.largo}|${this.eventi().length}`; if (chiave !== this.disegnata) { this.disegnata = chiave; this._griglia(); }
    const p = this.posizione(), x = (p - this.a) / (this.b - this.a) * this.largo, z = this.canale.zero(p);
    if (p >= this.a && p <= this.b) this.fuori = false;
    this.cursore.style.transform = `translateX(${x.toFixed(1)}px)`; this.cursore.style.opacity = x < -8 || x > this.largo + 8 ? 0 : 1; this.fatto.style.transform = `scaleX(${limita(x / this.largo, 0, 1).toFixed(4)})`; this.punto.style.left = `${p / this.fondo() * 100}%`;
    const t = z === null ? ore(p) : conT(p - z), d = z === null ? (s.cerca_t0 ? 'cerco il T-0…' : 'T-0 non trovato') : `${ore(p)} di ${ore(this.fondo())}`;
    if (this.t.textContent !== t) { this.t.textContent = t; this.pista.setAttribute('aria-valuenow', Math.round(p)); this.pista.setAttribute('aria-valuemax', Math.round(this.fondo())); this.pista.setAttribute('aria-valuetext', t); }
    if (this.dove.textContent !== d) this.dove.textContent = d;
    const va = s.va; if (this.va !== va) { this.va = va; this.pausa.dataset.va = va ? 'si' : 'no'; this.pausa.setAttribute('aria-label', va ? 'Pausa (spazio)' : 'Riprendi (spazio)'); this.pausa.title = va ? 'Pausa (spazio)' : 'Riprendi (spazio)'; }
    this.diretta.hidden = !s.diretta || this.fondo() - p < 40;
    const senza = this.segni.length ? 'Eventi agli orari previsti: quelli reali possono spostarsi di qualche secondo.' : ''; if (this.nota.textContent !== senza) this.nota.textContent = senza;
  }

  /** Scorciatoie comuni a tutte le pagine. */
  tasto(e) {
    if (e.target.matches('select, textarea, input:not([type=checkbox]):not([type=range])') || e.metaKey || e.ctrlKey || e.altKey) return false;
    const f = { ArrowLeft: () => this.salta(e.shiftKey ? -60 : -10), ArrowRight: () => this.salta(e.shiftKey ? 60 : 10), ' ': () => { if (e.target.matches('button, a, summary')) return false; this.alterna(); } }[e.key];
    if (!f || !this.canale.stato.aperta || f() === false) return false; e.preventDefault(); return true;
  }
}
