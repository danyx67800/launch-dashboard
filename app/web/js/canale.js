/** Dietro umbrelOS, quando scade l'accesso, ogni richiesta viene rimandata alla pagina di accesso: ricaricando ci si arriva e poi si torna qui. */
export function rimandata(r) { if (r.type !== 'opaqueredirect') return false; location.reload(); return true; }

const MIA = document.documentElement.dataset.pagine ?? '';
/** Il server ha un'altra versione dell'app: la pagina va ricaricata. Una volta sola per versione, se no una cache ostinata la farebbe girare a vuoto. */
export function superata(pagine) {
  if (!pagine || !MIA || pagine === MIA) return false;
  try { if (sessionStorage.getItem('ricaricata') === pagine) return false; sessionStorage.setItem('ricaricata', pagine); } catch { return false; }
  return true;
}

// Collegamento allo stato unico del server: stato completo all'arrivo, poi aggiornamenti; dopo una caduta si riallinea da solo.
export class Canale {
  constructor({ ruolo = 'control', id = '', numero = null } = {}) {
    this.ruolo = ruolo; this.id = id; this.numero = numero; this.opzioni = {}; this.lanci = null; this.avvisi = {};
    this.stato = { aperta: false }; this.campioni = []; this.ascolti = new Set(); this.collegato = false;
    this.diff = null; this.prove = []; this.attesa = 500;
    this._apri();
  }
  /** Messaggi che non riguardano la visione: ruolo, opzioni, lanci, schermi, identifica, benvenuto. */
  su(tipo, f) { (this.avvisi[tipo] ??= new Set()).add(f); if (tipo === 'opzioni' && Object.keys(this.opzioni).length) f({ opzioni: this.opzioni }); if (tipo === 'lanci' && this.lanci) f(this.lanci); return this; }
  invia(m) { if (this.ws.readyState === 1) this.ws.send(JSON.stringify(m)); }
  suStato(f) { this.ascolti.add(f); f(this.stato); }
  _avvisa() { for (const f of this.ascolti) f(this.stato); }

  _apri() {
    const w = this.ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws?ruolo=${this.ruolo}&id=${this.id}&numero=${this.numero ?? 0}&pagine=${MIA}`);
    let aperto = false;
    w.onopen = () => { aperto = this.collegato = true; this.attesa = 500; this.prove = []; for (let i = 0; i < 5; i++) setTimeout(() => this._ping(), i * 120); this._battito = setInterval(() => this._ping(), 5000); this._avvisa(); };
    w.onmessage = (e) => this._ricevi(JSON.parse(e.data));
    w.onclose = () => { if (!aperto) fetch('/salute', { redirect: 'manual', cache: 'no-store' }).then(rimandata, () => {}); clearInterval(this._battito); this.collegato = false; this._avvisa(); setTimeout(() => this._apri(), this.attesa); this.attesa = Math.min(8000, this.attesa * 1.7); };
  }
  _ping() { if (this.ws.readyState === 1) this.ws.send(JSON.stringify({ ping: performance.now() })); }

  _ricevi(m) {
    if (m.tipo === 'pong') {
      const ora = performance.now(), giro = ora - m.ping;
      this.prove.push([giro, m.ora + giro / 2 - ora]); this.prove = this.prove.slice(-12);
      this.diff = [...this.prove].sort((a, b) => a[0] - b[0])[0][1];      // la prova piu' veloce e' la piu' precisa
    } else if (m.tipo === 'stato') {
      if (this.diff === null) this.diff = m.ora - performance.now();
      if (m.campioni) this.campioni = m.campioni;
      else if (m.epoca !== this.stato.epoca) this.campioni = [];
      this.stato = m; this._avvisa();
    } else if (m.tipo !== 'campione') {
      if (m.tipo === 'opzioni') this.opzioni = m.opzioni;
      if (m.tipo === 'lanci') this.lanci = m;
      if (m.tipo === 'benvenuto') { if (superata(m.pagine)) return location.reload(); this.id = m.id; this.numero = m.numero; }
      if (m.tipo === 'ruolo') this.ruolo = m.ruolo;
      for (const f of this.avvisi[m.tipo] ?? []) f(m);
    } else if (m.tipo === 'campione' && m.epoca === this.stato.epoca) {
      this.campioni.push(m.c);
      const via = this.posizione() - 90;
      if (this.campioni.length > 200 && this.campioni[100].s < via) this.campioni.splice(0, 100);
    }
  }

  /** Istante del flusso che ogni schermo deve mostrare adesso. Il manuale si somma: positivo = telemetria piu' avanti. */
  posizione() {
    const s = this.stato;
    if (!s.aperta) return 0;
    const p = s.pos + (s.corre ? this._passati() : 0);
    return s.diretta ? p : Math.min(p, s.durata);
  }
  _passati() { return (performance.now() + (this.diff ?? 0) - this.stato.ora) / 1000; }
  /** Fine del flusso: in diretta si allunga mentre si guarda. */
  fondo() { const s = this.stato; return !s.aperta ? 0 : s.durata + (s.diretta ? this._passati() : 0); }
  /** T-0 del tratto che contiene p, oppure null. */
  zero(p) { const t = this.stato.tratti?.find((x) => p >= x.da && (x.a === null || p < x.a)); return t?.zero ?? null; }

  /** Campione all'istante p, con i numeri interpolati tra due letture vere. */
  a(p) {
    const c = this.campioni;
    if (!c.length || p < c[0].s - 0.5) return null;
    let i = 0, j = c.length;
    while (j - i > 1) { const m = (i + j) >> 1; if (c[m].s <= p) i = m; else j = m; }
    const u = c[i], v = c[i + 1];
    if (!v) return p - u.s < 1.5 ? u : null;                              // la lettura e' rimasta indietro
    const f = Math.max(0, Math.min(1, (p - u.s) / (v.s - u.s)));
    const o = { ...u };
    if (u.T !== null && v.T !== null && v.T >= u.T && v.T - u.T < 1) o.T = u.T + (v.T - u.T) * f;
    for (const k of ['booster', 'nave']) {
      const a = u[k], b = v[k], d = { ...a };
      for (const n of ['velocita', 'quota', 'propellente', 'angolo', 'scorcio']) {
        if (Number.isFinite(a[n]) && Number.isFinite(b[n])) {
          let q = b[n] - a[n]; if (n === 'angolo') q = ((q + 540) % 360) - 180;
          d[n] = a[n] + q * f;
        }
      }
      if (a.braccia && b.braccia) d.braccia = [...[0, 1].map((n) => a.braccia[n] + (b.braccia[n] - a.braccia[n]) * f), a.braccia[2]];
      o[k] = d;
    }
    return o;
  }
}

export async function comando(via, corpo, metodo = 'POST') {
  const r = await fetch(via, { redirect: 'manual', method: metodo, headers: { 'Content-Type': 'application/json' }, body: corpo === undefined ? undefined : JSON.stringify(corpo) });
  if (rimandata(r)) throw new Error('Accesso a Umbrel scaduto');
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'Richiesta non valida');
  return d;
}
