// Video HLS che insegue la posizione decisa dal server.
export class Player {
  constructor(video, canale) {
    this.video = video; this.canale = canale; this.hls = null; this.caricato = null; this.conta = { errori: 0, salti: 0, scarto: null }; this.voglioAudio = false; this.altezza = 0; this.attivo = false;
    setInterval(() => this._insegui(), 250);
  }
  mostra(si) { if (this.attivo === si) return; this.attivo = si; this._sorgente(); }
  audio(si) { this.voglioAudio = si; this.video.muted = !si; if (si && this.video.paused && this.canale.stato.corre) this._suona(); }
  /** Quello che si vede davvero: se il video va, comanda lui. */
  istante() {
    const d = this.hls && this.video.readyState >= 3 && !this.video.paused ? this.hls.playingDate : null;
    return d ? d.getTime() / 1000 : this.canale.posizione();
  }
  _sorgente() {
    const s = this.canale.stato, v = this.video, q = s.qualita ?? [720], serve = v.clientHeight * (devicePixelRatio || 1);
    // la qualita' piu' piccola che riempie il riquadro
    const h = this.altezza || q.find((x) => x >= serve * .8) || Math.max(...q), p = this.canale.posizione(), c = this.caricato, fuori = c && (p < c.da - 5 || p > c.da + 3500);
    if (!s.aperta || !this.attivo) { if (c || this.hls) { this.hls?.destroy(); this.hls = null; this.caricato = null; v.removeAttribute('src'); v.load(); } return; }
    if (c && c.flusso === s.url && (c.h === h || h < c.h) && !fuori) return;
    this.hls?.destroy(); const n = this.caricato = { flusso: s.url, h, da: Math.max(0, Math.floor(p - 20)) };
    const x = this.hls = new window.Hls({ startPosition: Math.max(0, p - n.da + (s.corre ? 1.6 : .8)), maxBufferLength: 20, backBufferLength: 60, enableWorker: true });
    x.on(window.Hls.Events.ERROR, (_, d) => { this.conta.errori++; if (!d.fatal || this.hls !== x) return; if (d.type === 'mediaError') x.recoverMediaError(); else setTimeout(() => { if (this.caricato === n) { this.caricato = null; this._sorgente(); } }, 2000); });
    x.loadSource(`hls/${h}/index.m3u8?da=${n.da}`); x.attachMedia(v);
  }
  _suona() {
    const v = this.video; v.play().then(() => this._bloccato(false), (e) => { if (e.name === 'NotAllowedError' && !v.muted) { v.muted = true; this._bloccato(true); v.play().catch(() => {}); } });
  }
  _bloccato(si) { if (this.bloccato !== si && (si || !this.voglioAudio || !this.video.muted)) { this.bloccato = si; this.suAudio?.(si); } }
  /** Piccoli scarti con la velocita', grandi con un salto. */
  _insegui() {
    this._sorgente(); const s = this.canale.stato, v = this.video, x = this.hls;
    if (!x || !s.aperta || !v.duration) { this.conta.scarto = null; return; }
    const p = this.canale.posizione(), d = x.playingDate;
    if (!s.corre) { if (!v.paused) v.pause(); if (d) { const e = p - d.getTime() / 1000; if (Math.abs(e) > .12) v.currentTime += e; } return; }
    if (v.paused && !v.ended) this._suona();
    if (!d || v.readyState < 3) return;
    const e = this.conta.scarto = p - d.getTime() / 1000;
    const ora = performance.now(), meta = v.currentTime + e, pronto = [...Array(v.buffered.length).keys()].some((i) => meta > v.buffered.start(i) && meta + .5 < v.buffered.end(i));
    // un piccolo salto nel video gia' scaricato riporta subito entro i 300 ms; non piu' di uno ogni 3 s, per non inseguirsi sui computer lenti
    if (Math.abs(e) > 1.2 || (Math.abs(e) > .2 && pronto && ora - (this.ultimo ?? -9e9) > 3000)) { this.ultimo = ora; v.currentTime = meta + (pronto ? .05 : .15); this.conta.salti++; v.playbackRate = 1; } else v.playbackRate = Math.abs(e) < .04 ? 1 : 1 + Math.max(-.08, Math.min(.08, e * .35));
  }
}
