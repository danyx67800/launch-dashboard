// Una sola pagina per tutti i ruoli. Il ruolo viene dall'URL; /control puo' cambiarlo senza ricaricare.
import { Hud, DEFINIZIONI } from './hud.js';
import { Canale } from './canale.js';
import { Telemetria } from './telemetria.js';
import { Player } from './player.js';
import { Quadri } from './quadri.js';
import { Curve, Missione } from './missione.js';
import { Attesa } from './attesa.js';
import { Barra } from './barra.js';
import { NOMI, Riepilogo } from './riepilogo.js';

const $ = (i) => document.getElementById(i), B = document.body, D = B.dataset, q = new URLSearchParams(location.search);
$('definizioni').innerHTML = DEFINIZIONI;
const RUOLI = { live: 'Live', booster: 'Booster', ship: 'Ship', mission: 'Missione', all: 'Tutto', telemetria: 'Telemetria' };
const leggi = (k) => { try { return sessionStorage.getItem(k); } catch { return null; } }, scrivi = (k, v) => { try { sessionStorage.setItem(k, v); } catch { /* memoria del browser negata: si va avanti senza */ } };
let ruolo = location.pathname.split('/').pop(); if (!(ruolo in RUOLI)) ruolo = 'live';

const canale = new Canale({ ruolo, id: leggi('schermo') ?? '', numero: Number(leggi('numero')) || null }), tel = new Telemetria(canale), video = $('video'), player = new Player(video, canale), curve = new Curve(canale);
const ridotte = matchMedia('(prefers-reduced-motion: reduce)'), hud = new Hud($('hud')); hud.riduci(ridotte.matches); ridotte.onchange = () => hud.riduci(ridotte.matches);
const quadri = { booster: new Quadri($('booster'), 'booster'), nave: new Quadri($('nave'), 'nave') }, missione = new Missione($('scena'), { curve, ridotte: hud.ridotte });
const attesa = new Attesa($('attesa-lancio'), canale), dopo = new Riepilogo($('dopo'));
let avviso; const dimmi = (t, err) => { clearTimeout(avviso); $('avviso').textContent = t; $('avviso').classList.toggle('errore', !!err); if (t) avviso = setTimeout(() => { $('avviso').textContent = ''; }, err ? 9000 : 4000); };
const barra = new Barra($('barra'), { canale, eventi: () => tel.eventi(), istante: () => player.istante(), errore: (t) => dimmi(t, true) });

barra.riga.append($('attrezzi'));

// ---- ruolo e forma dello schermo --------------------------------------------------------------------
let forma, overlay = true;
const conVideo = () => ruolo === 'live' || ruolo === 'all', verticale = () => forma === 'verticale';
function disponi() {
  const w = innerWidth, h = innerHeight, r = w / h; forma = r < 0.95 ? 'verticale' : r > 2.05 ? 'ultra' : 'largo';
  D.ruolo = ruolo; D.forma = forma; document.title = `${RUOLI[ruolo]} · Launch Dashboard`;
  B.style.setProperty('--tela', $('hud').style.getPropertyValue('--tela') || '100vw');
  $('audio').hidden = !conVideo(); $('grafica').hidden = !conVideo() || verticale(); applica();
}
function applica() {
  const hudVisibile = conVideo() && !verticale() && overlay && canale.opzioni.overlay !== false;
  $('hud').style.visibility = hudVisibile ? '' : 'hidden'; B.classList.toggle('coperta', hudVisibile && canale.opzioni.copri !== false); $('grafica').setAttribute('aria-pressed', hudVisibile); $('grafica').disabled = canale.opzioni.overlay === false;
  player.mostra(conVideo()); audio(conVideo() && vuoleAudio());
}
// l'audio parte da solo soltanto su /live; su /all si accende a mano
const vuoleAudio = () => (leggi('audio') ?? (ruolo === 'live' ? 'si' : 'no')) === 'si';
function audio(si) { player.audio(si); $('audio').setAttribute('aria-pressed', si); if (!si) $('serve-audio').hidden = true; }
player.suAudio = (bloccato) => { $('serve-audio').hidden = !bloccato; $('audio').setAttribute('aria-pressed', !video.muted); };
const cambiaAudio = (si) => { scrivi('audio', si ? 'si' : 'no'); audio(si); };
$('audio').onclick = () => cambiaAudio(video.muted); $('serve-audio').onclick = () => { $('serve-audio').hidden = true; cambiaAudio(true); };
$('grafica').onclick = () => { overlay = !overlay; applica(); };

canale.su('benvenuto', (m) => { scrivi('schermo', m.id); scrivi('numero', m.numero); }).su('opzioni', applica);
canale.su('ruolo', (m) => { ruolo = m.ruolo; history.replaceState(null, '', ruolo + location.search); disponi(); identifica(2500); });
canale.su('identifica', () => identifica(5000));
let mostra; function identifica(ms) { const e = $('identifica'); e.replaceChildren(Object.assign(document.createElement('b'), { textContent: canale.numero ?? '' }), RUOLI[ruolo]); e.hidden = false; clearTimeout(mostra); mostra = setTimeout(() => { e.hidden = true; }, ms); }

// ---- fasi: attesa, volo, dopo ------------------------------------------------------------------------
let messaggio = null;
canale.suStato((s) => { D.aperta = s.aperta ? 'si' : 'no'; $('attesa').hidden = !s.attende; if ((s.messaggio ?? null) !== messaggio) { messaggio = s.messaggio ?? null; if (messaggio) dimmi(messaggio, true); } });
function fase() {
  const s = canale.stato, fine = s.aperta && !s.diretta && canale.posizione() >= s.durata - 0.2 && !s.attende, conDopo = fine && (ruolo === 'mission' || ruolo === 'all');
  $('attesa-lancio').hidden = s.aperta; if ($('dopo').hidden === conDopo) { $('dopo').hidden = !conDopo; if (conDopo) { dopo.id = null; dopo.mostra(s.registro); } }
  D.rete = canale.collegato ? 'si' : 'no'; $('attesa').textContent = canale.collegato ? 'Leggo la telemetria…' : 'Collegamento perso, riprovo…'; $('attesa').hidden = canale.collegato && !s.attende;
}
setInterval(fase, 500);

// ---- disegno -----------------------------------------------------------------------------------------
function velo(c, p) {                 // segue la grafica del video, non la nostra: si guarda anche mezzo secondo avanti
  // grafica che non sappiamo leggere (Falcon Heavy): i numeri veri sono nel video, quindi non li copriamo con quelli simulati
  B.classList.toggle('originale', !!canale.stato.solo_orologio && !!c?.orologio);
  const poi = canale.stato.aperta ? canale.a(p + 0.6) : null, cc = [c, poi].filter((x) => x?.origine);
  // dopo un salto non si sa ancora che cosa mostra il video: resta coperto finche' non arriva la lettura, cosi' la grafica originale non riaffiora
  const s = canale.stato, cieco = !!s.aperta && !s.solo_orologio && (!c || !!s.attende); B.classList.toggle('cieco', cieco);
  const basso = cieco || cc.some((x) => x.orologio === 'centro' || x.viste.sx || x.viste.dx), angolo = cc.some((x) => x.orologio === 'angolo');
  if (basso !== ('basso' in D)) { if (basso) D.basso = ''; else delete D.basso; } if (angolo !== ('angolo' in D)) { if (angolo) D.angolo = ''; else delete D.angolo; }
}
function disegna() {
  requestAnimationFrame(disegna);
  if (!B.classList.contains('quieto')) barra.disegna();
  if (!canale.stato.aperta) attesa.disegna();
  const p = player.istante(), s = tel.leggi(p); if (!s) return;
  const nomi = NOMI[tel.profilo.id], v = verticale();
  if (conVideo() && !v) { hud.disegna(s); velo(tel.campione, p); }
  if (!canale.stato.aperta) return;
  if (ruolo === 'booster' || ruolo === 'telemetria' || (conVideo() && v)) quadri.booster.disegna(s, nomi, hud.ridotte);
  if (ruolo === 'ship' || ruolo === 'telemetria' || (conVideo() && v)) quadri.nave.disegna(s, nomi, hud.ridotte);
  if (ruolo !== 'live' || v) missione.disegna(s, tel, nomi, canale.stato.lancio);
}

// ---- schermo intero, cursore, schermo acceso -----------------------------------------------------------
const pieno = () => { if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen?.().catch(() => dimmi('Il browser non permette lo schermo intero', true)); };
$('pieno').onclick = pieno; $('pieno').hidden = !document.documentElement.requestFullscreen;
document.addEventListener('fullscreenchange', () => { $('pieno').textContent = document.fullscreenElement ? 'Esci da schermo intero' : 'Schermo intero'; });
let blocco = null; async function sveglio() { if (!navigator.wakeLock || document.visibilityState !== 'visible' || (blocco && !blocco.released)) return; try { blocco = await navigator.wakeLock.request('screen'); } catch { blocco = null; } }
sveglio(); document.addEventListener('visibilitychange', sveglio); addEventListener('pointerdown', sveglio);
let fermo; const sveglia = () => { B.classList.remove('quieto'); clearTimeout(fermo); fermo = setTimeout(riposa, 2800); }, riposa = () => { if (barra.occupata || $('attrezzi').matches(':hover') || document.activeElement?.matches('#comandi :focus-visible')) { fermo = setTimeout(riposa, 1000); return; } B.classList.add('quieto'); };
for (const n of ['pointermove', 'pointerdown', 'focusin']) addEventListener(n, sveglia);
addEventListener('keydown', (e) => {
  if (barra.tasto(e)) { sveglia(); return; } if (e.target.matches('input, select') || e.metaKey || e.ctrlKey || e.altKey) return;
  const k = e.key.toLowerCase(); if (k === 'f') pieno(); if (k === 'o' && !$('grafica').hidden) $('grafica').click(); if (k === 'm' && conVideo()) cambiaAudio(video.muted);
});
addEventListener('resize', disponi); new ResizeObserver(() => B.style.setProperty('--tela', $('hud').style.getPropertyValue('--tela'))).observe($('hud'));
setInterval(() => canale.invia({ misura: { sfasamento: player.conta.scarto === null ? null : Math.round(player.conta.scarto * 1000), largo: innerWidth, alto: innerHeight, pieno: !!document.fullscreenElement, video: conVideo() && canale.stato.aperta } }), 2000);

if (q.has('pulito')) $('comandi').style.display = 'none';
window.prova = { hud, canale, tel, barra, conta: player.conta, video, player, missione, istante: () => player.istante(), get stato() { return tel.ultimo; }, get hls() { return player.hls; }, get ruolo() { return ruolo; } };
await tel.carica('starship'); disponi(); requestAnimationFrame(disegna); fase();
document.documentElement.dataset.pronto = '1';
