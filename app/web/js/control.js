// Pagina di comando: lancio, schermi, ruoli, disposizioni e opzioni. Lo stato arriva sempre dal server.
import { Canale, comando } from './canale.js';
import { Telemetria } from './telemetria.js';
import { Barra } from './barra.js';
import { conT, crea, dataLancio, esatto } from './testi.js';

const $ = (i) => document.getElementById(i), canale = new Canale({ ruolo: 'control' }), tel = new Telemetria(canale);
const RUOLI = { live: ['Live', 'video a tutto schermo, con audio'], booster: ['Booster', 'strumenti del primo stadio'], ship: ['Ship', 'strumenti del secondo stadio'], mission: ['Missione', 'conto, timeline, grafici e mappa'], telemetria: ['Telemetria', 'i due stadi insieme'], all: ['Tutto', 'video, grafici e mappa in uno'] };
const PRESET = [['1', 'Uno schermo', ['all']], ['2', 'Due schermi', ['live', 'telemetria']], ['3', 'Tre schermi', ['booster', 'live', 'ship']], ['3m', 'Tre, con missione', ['booster', 'live', 'mission']]];
let avviso; const dimmi = (t) => { clearTimeout(avviso); $('avviso').textContent = t; if (t) avviso = setTimeout(() => { $('avviso').textContent = ''; }, 9000); };
const prova = async (f) => { try { dimmi(''); return await f(); } catch (e) { dimmi(e.message === 'Failed to fetch' ? 'Il server non risponde.' : e.message); return null; } };
const bottone = (t, f, classe = '') => { const b = crea('button', classe, t); b.type = 'button'; b.onclick = f; return b; };
const barra = new Barra($('barra'), { canale, eventi: () => tel.eventi(), istante: () => canale.posizione(), errore: dimmi });

// ---- webcast in corso -------------------------------------------------------------------------------
let messaggio = null;
canale.suStato((s) => {
  document.body.classList.toggle('chiusa', !s.aperta); $('titolo').textContent = s.aperta ? s.lancio?.nome ?? s.titolo : 'Nessun webcast aperto';
  if (s.aperta) { $('scarto').textContent = `${s.scarto >= 0 ? '+' : '−'}${Math.abs(s.scarto).toFixed(1).replace('.', ',')} s`; $('csv').href = `api/telemetria/${s.registro}.csv`; $('json').href = `api/telemetria/${s.registro}.json`; $('calibra').href = `calibra.html?profilo=${s.profilo}`; }
  if ((s.messaggio ?? null) !== messaggio) { messaggio = s.messaggio ?? null; if (messaggio) dimmi(messaggio); } racconta();
});
const VETTORI = { starship: 'Starship', 'falcon-9': 'Falcon 9', 'falcon-heavy': 'Falcon Heavy, solo orologio' };
function racconta() {
  const s = canale.stato; let t = canale.collegato ? '' : 'Collegamento perso, riprovo…';
  if (canale.collegato && s.aperta) t = [s.diretta ? 'In diretta' : 'Replay', VETTORI[s.profilo] ?? s.profilo, s.attende ? 'leggo la telemetria…' : s.va ? '' : 'in pausa'].filter(Boolean).join(' · '); else if (canale.collegato) t = 'Gli schermi mostrano il prossimo lancio.';
  if ($('stato').textContent !== t) $('stato').textContent = t;
  const c = s.aperta ? canale.a(canale.posizione() + s.scarto) : null; const f = c?.origine ? `Telemetria letta: ${Math.round(c.affidabilita * 100)}%` : s.aperta ? (s.solo_orologio && c?.T !== null ? 'Si legge solo l\'orologio' : 'Telemetria non leggibile ora') : ''; if ($('fiducia').textContent !== f) $('fiducia').textContent = f;
}
setInterval(racconta, 500); (function giro() { barra.disegna(); requestAnimationFrame(giro); })();
addEventListener('keydown', (e) => barra.tasto(e));
$('chiudi').onclick = () => prova(() => comando('api/chiudi', {}));
const correggi = (d) => prova(() => comando('api/scarto', { valore: Math.round(((canale.stato.scarto ?? 0) + d) * 10) / 10 })); $('meno').onclick = () => correggi(-.1); $('piu').onclick = () => correggi(.1);

// ---- lanci ------------------------------------------------------------------------------------------
let apre = false;
async function apri(url, profilo, b) { if (apre) return; apre = true; b.disabled = true; const t = b.textContent; b.textContent = 'Apro…'; await prova(() => comando('api/apri', { url, ...(profilo ? { profilo } : {}) })); apre = false; b.disabled = false; b.textContent = t; }
$('modulo').onsubmit = (e) => { e.preventDefault(); apri($('url').value.trim(), $('vettore').value, $('apri')); };
let prossimo = null, conto = null;
canale.su('lanci', (l) => {
  prossimo = l.prossimi[0] ?? null; conto = crea('p', 'conto'); const p = prossimo;
  $('prossimo').replaceChildren(...(p ? [crea('p', 'nome', p.nome), conto, crea('p', 'tenue', [dataLancio(p), p.vettore_nome, p.stato_nome, p.luogo].filter(Boolean).join(' · ')),
    p.webcast ? crea('div', 'fila', (() => { const b = bottone('Apri il webcast', () => apri(p.webcast, p.vettore, b)); return b; })(), crea('span', 'tenue', 'Prima dell\'inizio può non essere ancora disponibile.')) : crea('p', 'tenue', 'Il webcast non è ancora pubblicato.')] : [crea('p', 'tenue', l.errore ?? 'Nessun lancio in calendario.')]));
  const visti = l.passati.filter((x) => x.webcast); $('passati').previousElementSibling.hidden = !visti.length; $('passati').replaceChildren(...(visti.length ? visti : []).map((x) => crea('li', '', crea('span', '', x.nome, crea('small', '', `${x.vettore_nome} · ${dataLancio(x)}`)), (() => { const b = bottone('Riguarda', () => apri(x.webcast, x.vettore, b)); b.setAttribute('aria-label', `Riguarda ${x.nome}`); return b; })())));
  tic();
});
function tic() { if (prossimo && conto) { const T = Date.now() / 1000 - prossimo.net, t = !esatto(prossimo) ? 'Data da fissare' : -T > 4 * 86400 ? `Tra ${Math.floor(-T / 86400)} giorni` : conT(T); if (conto.textContent !== t) conto.textContent = t; } } setInterval(tic, 250);

// ---- schermi ----------------------------------------------------------------------------------------
const righe = new Map();
canale.su('schermi', (m) => {
  opzioni(m.opzioni); const vivi = new Set(m.schermi.map((s) => s.id)); for (const [k, r] of righe) if (!vivi.has(k)) { r.remove(); righe.delete(k); }
  if (!m.schermi.length) { $('elenco').replaceChildren(crea('li', 'vuoto', 'Nessuno schermo collegato. Aprine uno dai link qui sotto.')); righe.clear(); return; }
  $('elenco').querySelector('.vuoto')?.remove();
  for (const s of m.schermi) {
    let r = righe.get(s.id);
    if (!r) { r = crea('li', '', crea('b', '', String(s.numero)), crea('span', 'chi', crea('span'), crea('small')), crea('select')); const sel = r.querySelector('select'); sel.setAttribute('aria-label', `Ruolo dello schermo ${s.numero}`); sel.append(...Object.entries(RUOLI).map(([k, [n]]) => new Option(n, k))); sel.onchange = () => prova(() => comando(`api/schermi/${s.id}`, { ruolo: sel.value })); righe.set(s.id, r); $('elenco').append(r); }
    const sel = r.querySelector('select'); if (document.activeElement !== sel || sel.value !== s.ruolo) sel.value = s.ruolo;
    r.querySelector('.chi span').textContent = s.agente; const f = s.sfasamento; r.querySelector('small').textContent = [s.largo ? `${s.largo}×${s.alto}` : '', s.pieno ? 'schermo intero' : '', s.video ? (f === null || f === undefined ? 'video in caricamento' : `video a ${Math.abs(f)} ms dal server`) : ''].filter(Boolean).join(' · ');
  }
});
$('identifica').onclick = () => prova(() => comando('api/identifica', {}));
$('preset').replaceChildren(...PRESET.map(([id, nome, ruoli]) => { const b = bottone('', async () => { const r = await prova(() => comando(`api/preset/${id}`, {})); if (r) $('mancano').textContent = r.mancano.length ? `Mancano ${r.mancano.length === 1 ? 'uno schermo' : `${r.mancano.length} schermi`}: apri ${r.mancano.map((x) => `/${x}`).join(' e ')}.` : 'Ruoli assegnati, in ordine di numero.'; }); b.append(crea('span', 'disegno', ...ruoli.map((x) => crea('i', x === 'live' || x === 'all' ? 'video' : ''))), crea('span', '', nome), crea('small', 'tenue', ruoli.map((x) => RUOLI[x][0]).join(', '))); return b; }));
$('ruoli').replaceChildren(...Object.entries(RUOLI).map(([k, [, d]]) => { const a = crea('a', '', `${location.host}/${k}`); a.href = k; a.target = '_blank'; a.rel = 'noopener'; return crea('li', '', a, crea('small', '', d)); }));

// apertura sui monitor: solo dove il browser la offre (serve HTTPS o localhost)
if (window.isSecureContext && 'getScreenDetails' in window) {
  $('monitor').hidden = false;
  $('monitor').onclick = () => prova(async () => {
    const d = await window.getScreenDetails().catch(() => { throw new Error('Permesso negato: apri gli schermi dai link.'); }), s = [...d.screens].sort((a, b) => a.left - b.left), ruoli = s.length === 1 ? ['all'] : s.length === 2 ? ['live', 'telemetria'] : ['booster', 'live', 'ship'];
    const aperte = ruoli.map((r, i) => window.open(r, `schermo-${r}`, `popup,left=${s[i].availLeft},top=${s[i].availTop},width=${s[i].availWidth},height=${s[i].availHeight}`)); if (aperte.some((w) => !w)) throw new Error('Il browser ha bloccato alcune finestre: consenti i popup per questo sito.');
  });
}

// ---- opzioni ----------------------------------------------------------------------------------------
function opzioni(o) { for (const c of document.querySelectorAll('[data-o]')) c.checked = !!o[c.dataset.o]; } canale.su('opzioni', (m) => opzioni(m.opzioni));
for (const c of document.querySelectorAll('[data-o]')) c.onchange = () => prova(() => comando('api/opzioni', { [c.dataset.o]: c.checked }));
await tel.carica('starship'); window.prova = { canale, tel, barra }; document.documentElement.dataset.pronto = '1';
