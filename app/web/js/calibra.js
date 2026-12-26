import { comando } from './canale.js';

const $ = (i) => document.getElementById(i), W = 1280, H = 720, NS = 'http://www.w3.org/2000/svg';
const QUAD = { sx_esterno: 'Quadrante sinistro esterno', sx_interno: 'Quadrante sinistro interno', dx_interno: 'Quadrante destro interno', dx_esterno: 'Quadrante destro esterno' };
// relative = riquadri ripetuti dentro ogni quadrante: si regolano su uno e valgono per tutti
const RELATIVE = { numero: 'Numero nel quadrante', etichetta: 'Etichetta (SPEED, ALTITUDE…)', nord: 'Lettera N dell\'assetto', globo: 'Punto al centro del globo', braccia: 'Perno delle braccia' };
const FISSE = { nome_sx: 'Nome dello stadio a sinistra', nome_dx: 'Nome dello stadio a destra', orologio_centro: 'Orologio al centro', orologio_angolo: 'Orologio nell\'angolo' };
const SPIEGA = { numero: 'Deve contenere tutte le cifre, senza etichetta e unità di misura.', etichetta: 'Serve a capire che cosa mostra il quadrante.', nord: 'La lettera N dell\'indicatore di assetto.', globo: 'Il segnaposto sul globo.', braccia: 'Il perno in basso tra le braccia della torre.',
  orologio_centro: 'Solo le sei cifre e i due punti, senza T+ o T−.', orologio_angolo: 'Solo le sei cifre e i due punti, senza T+ o T−.', nome_sx: 'Il nome sotto i due quadranti.', nome_dx: 'Il nome sotto i due quadranti.' };
const ALTEZZE = { numero: 'altezza_numero', orologio_centro: 'altezza_orologio_centro', orologio_angolo: 'altezza_orologio_angolo' };
const VISTE = { velocita: 'SPEED', quota: 'ALTITUDE', carico: 'PAYLOADS', gforza: 'G-FORCE', assetto: 'Assetto', globo: 'Globo', braccia: 'Braccia', 'motori:booster': 'Motori booster', 'motori:nave': 'Motori nave' };

let nome, profilo, zone, salvate, scelta = 'sx_esterno', posto = 'sx_esterno', s = null, base = null, sporco = false;
const svg = $('disegno'), img = $('fotogramma');
const dimmi = (t, err) => { $('avviso').textContent = t; $('avviso').classList.toggle('errore', !!err); };
const prova = async (f) => { try { await f(); return true; } catch (e) { dimmi(e.message === 'Failed to fetch' ? 'Il server non risponde' : e.message, true); return false; } };
const el = (t, a) => { const e = document.createElementNS(NS, t); for (const [k, v] of Object.entries(a)) e.setAttribute(k, v); return e; };

/** Rettangolo in pixel (1280x720) di una zona; per quelle relative serve il quadrante. */
function rett(k, p = posto) {
  if (k in QUAD) { const r = zone.raggio * W; return [zone[k][0] * W - r, zone[k][1] * H - r, 2 * r, 2 * r]; }
  const [x, y, w, h] = zone[k], [cx, cy] = k in RELATIVE ? zone[p] : [0, 0];
  return [(cx + x) * W - w * W / 2, (cy + y) * H - h * H / 2, w * W, h * H];
}

function disegna() {
  svg.replaceChildren();
  if (!zone) return;
  const metti = (k, p) => {
    const [x, y, w, h] = rett(k, p), mia = k === scelta && (!(k in RELATIVE) || p === posto), g = el('g', { class: mia ? 'scelta' : '' });
    const a = { class: `z${k in RELATIVE && p !== posto ? ' copia' : ''}`, 'data-k': k, 'data-p': p ?? '', tabindex: 0 };
    g.append(k in QUAD ? el('circle', { ...a, cx: x + w / 2, cy: y + h / 2, r: w / 2 }) : el('rect', { ...a, x, y, width: w, height: h }));
    if (mia) g.append(el('rect', { class: 'maniglia', x: x + w - 4, y: y + h - 4, width: 8, height: 8, 'data-k': k, 'data-p': p ?? '' }));
    svg.append(g);
  };
  for (const k in QUAD) metti(k);
  if (scelta in RELATIVE) for (const p in QUAD) metti(scelta, p);
  for (const k in FISSE) metti(k);
  if (scelta in FISSE) svg.append([...svg.children].find((g) => g.className.baseVal === 'scelta'));
  campi(); lente();
}

function campi() {
  const d = $('campi'); if (d.contains(document.activeElement)) return;
  const [x, y, w, h] = rett(scelta), v = scelta in QUAD ? [['Centro X', 'x', x + w / 2], ['Centro Y', 'y', y + h / 2], ['Raggio', 'r', w / 2]]
    : [['X', 'x', x + w / 2], ['Y', 'y', y + h / 2], ['Larghezza', 'w', w], ['Altezza', 'h', h], ...(ALTEZZE[scelta] ? [['Cifre alte', 'a', zone[ALTEZZE[scelta]] * H]] : [])];
  d.replaceChildren(...v.map(([t, c, n]) => { const l = document.createElement('label'), i = document.createElement('input'); l.textContent = t; i.type = 'number'; i.step = '0.1'; i.value = n.toFixed(1); i.dataset.c = c; l.append(i); return l; }));
  $('spiega').textContent = scelta in QUAD ? 'Il cerchio deve coincidere con l\'arco spesso. Il raggio è lo stesso per tutti e quattro.' : SPIEGA[scelta];
  $('impara').hidden = !(scelta in ALTEZZE);
}

const r5 = (v) => Math.round(v * 1e5) / 1e5, tra = (v, a, b) => Math.max(a, Math.min(b, v));
/** Cambia la zona scelta: dx, dy in pixel, oppure valori assoluti. */
function imposta(c, v) {
  const z = zone[scelta], rel = scelta in RELATIVE ? zone[posto] : [0, 0];
  if (c === 'x') z[0] = r5(tra(v / W, 0, 1) - rel[0]);
  if (c === 'y') z[1] = r5(tra(v / H, 0, 1) - rel[1]);
  if (c === 'r') zone.raggio = r5(tra(v / W, 0.01, 0.12));
  if (c === 'w') z[2] = r5(tra(v / W, 0.004, 0.5));
  if (c === 'h') z[3] = r5(tra(v / H, 0.004, 0.3));
  if (c === 'a') zone[ALTEZZE[scelta]] = r5(tra(v / H, 0.008, 0.1));
}
function cambiata() { sporco = JSON.stringify(zone) !== salvate; $('salva').disabled = $('annulla').disabled = !sporco; disegna(); piuTardi(); }

function lente() {
  const c = $('ingrandita'), x = c.getContext('2d'); c.hidden = !$('lente').checked; x.clearRect(0, 0, c.width, c.height);
  if (!base || c.hidden) return;
  const [a, b, w, h] = rett(scelta), m = 10, k = Math.min(c.width / (w + 2 * m), c.height / (h + 2 * m)), kx = base.naturalWidth / W, ky = base.naturalHeight / H, ox = (c.width - (w + 2 * m) * k) / 2;
  x.imageSmoothingQuality = 'high'; x.drawImage(base, (a - m) * kx, (b - m) * ky, (w + 2 * m) * kx, (h + 2 * m) * ky, ox, 0, (w + 2 * m) * k, (h + 2 * m) * k);
  x.strokeStyle = '#ffd36b'; x.lineWidth = 2; x.beginPath(); if (scelta in QUAD) x.arc(ox + (m + w / 2) * k, (m + h / 2) * k, w / 2 * k, 0, 7); else x.rect(ox + m * k, m * k, w * k, h * k); x.stroke();
}

// ---- trascinamento e tastiera -----------------------------------------------------------------------
let presa = null;
const punto = (e) => { const r = svg.getBoundingClientRect(); return [(e.clientX - r.left) / r.width * W, (e.clientY - r.top) / r.height * H]; };
svg.addEventListener('pointerdown', (e) => {
  const k = e.target.dataset?.k; if (!k) return;
  e.preventDefault(); scegli(k, e.target.dataset.p || (k in QUAD ? k : posto));
  const [x, y, w, h] = rett(scelta); presa = { da: punto(e), cx: x + w / 2, cy: y + h / 2, w, h, misura: e.target.classList.contains('maniglia') }; svg.setPointerCapture(e.pointerId);
});
svg.addEventListener('pointermove', (e) => {
  if (!presa) return;
  const [x, y] = punto(e), dx = x - presa.da[0], dy = y - presa.da[1];
  if (!presa.misura) { imposta('x', presa.cx + dx); imposta('y', presa.cy + dy); } else if (scelta in QUAD) imposta('r', presa.w / 2 + (dx + dy) / 2); else { imposta('w', presa.w + 2 * dx); imposta('h', presa.h + 2 * dy); }
  cambiata();
});
for (const n of ['pointerup', 'pointercancel']) svg.addEventListener(n, () => { presa = null; });
addEventListener('keydown', (e) => {
  const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
  if (!d || !zone || e.target.matches('input, select')) return;
  e.preventDefault(); const [x, y, w, h] = rett(scelta), p = e.shiftKey ? 5 : 1;
  imposta('x', x + w / 2 + d[0] * p); imposta('y', y + h / 2 + d[1] * p); cambiata();
});
$('campi').addEventListener('input', (e) => { const v = Number(e.target.value); if (e.target.value !== '' && Number.isFinite(v)) { imposta(e.target.dataset.c, v); cambiata(); } });
function scegli(k, p) { scelta = k; if (p in QUAD) posto = p; if (k in QUAD) posto = k; $('zona').value = k; document.activeElement?.blur?.(); disegna(); }
$('zona').onchange = (e) => { scelta = e.target.value; if (scelta in QUAD) posto = scelta; disegna(); };

// ---- server -----------------------------------------------------------------------------------------
let conto; const piuTardi = () => { clearTimeout(conto); conto = setTimeout(leggi, 220); };
async function leggi() {
  if (s === null || !zone) return;
  await prova(async () => {
    const r = await comando(`api/calibrazione/${nome}/prova`, { s, zone }), righe = [];
    for (const [p, t] of Object.entries(QUAD)) {
      const q = r.posti[p], v = q.testo !== undefined ? q.testo ?? 'non letto' : q.accesi ? `${q.accesi.filter(Boolean).length} accesi, ${Math.round(q.arco * 100)}%` : q.asse ? `asse ${q.asse[0]}°` : '';
      righe.push([t.replace('Quadrante ', ''), q.vista ? `${VISTE[q.vista]} ${v}` : '--', q.conf ? `${Math.round(q.conf * 100)}%` : `${Math.round(q.somiglia * 100)}%`]);
    }
    const o = r.orologio, a = Math.abs(o?.t ?? 0), due = (n) => String(Math.floor(n)).padStart(2, '0');
    righe.push(['orologio', o ? `T${o.t < 0 ? '−' : '+'}${due(a / 3600)}:${due(a / 60 % 60)}:${due(a % 60)}` : '--', o ? `${Math.round(o.conf * 100)}%` : '']);
    righe.push(['stadi', ['sx', 'dx'].map((l) => (r.nomi[l] ? profilo.nomi[r.nomi[l]] : '--')).join(' / '), '']);
    $('esito').tBodies[0].replaceChildren(...righe.map((x) => { const t = document.createElement('tr'); t.append(...x.map((y) => { const d = document.createElement('td'); d.textContent = y; return d; })); return t; }));
  });
}
async function prendi(quando) {
  const r = await fetch(`api/fotogramma${quando === undefined ? '' : `?s=${quando}`}`);
  if (!r.ok) { $('niente').hidden = false; img.hidden = true; s = null; return; }
  s = Number(r.headers.get('X-Istante')); const u = URL.createObjectURL(await r.blob()); img.src = u; await img.decode(); base = img; URL.revokeObjectURL(u);
  img.hidden = false; $('niente').hidden = true; $('istante').textContent = `Punto del flusso: ${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`; lente(); await leggi();
}
async function apri(n) {
  nome = n; profilo = await comando(`api/calibrazione/${n}`, undefined, 'GET'); prendiZone(profilo.zone);
  const e = (await comando('api/calibrazione', undefined, 'GET')).find((x) => x.id === n); $('modificato').textContent = e.modificato ? 'Modificato da te' : 'Originale'; $('originale').disabled = !e.modificato;
}
function prendiZone(z) { zone = structuredClone(z); salvate = JSON.stringify(z); cambiata(); }
$('profilo').onchange = (e) => prova(() => apri(e.target.value));
$('prima').onclick = () => prova(() => prendi((s ?? 0) - 1)); $('dopo').onclick = () => prova(() => prendi((s ?? 0) + 1)); $('adesso').onclick = () => prova(() => prendi());
$('lente').onchange = lente;
$('salva').onclick = () => prova(async () => { await comando(`api/calibrazione/${nome}`, { s: s ?? 0, zone }, 'PUT'); await apri(nome); dimmi('Salvato. Il lettore usa già questa calibrazione.'); });
$('annulla').onclick = () => { zone = JSON.parse(salvate); cambiata(); dimmi(''); };
$('originale').onclick = () => { if (confirm('Vuoi tornare alla calibrazione originale? Le tue modifiche a questo profilo andranno perse.')) prova(async () => { await comando(`api/calibrazione/${nome}`, undefined, 'DELETE'); await apri(nome); dimmi('Calibrazione originale ripristinata.'); }); };
$('modulo').onsubmit = (e) => { e.preventDefault(); prova(async () => {
  if (s === null) throw new Error('Serve un fotogramma');
  const r = await comando(`api/calibrazione/${nome}/impara`, { s, zone, posto: scelta === 'numero' ? posto : scelta, testo: $('testo').value.trim() });
  await apri(nome); $('testo').value = ''; dimmi(`Imparate ${r.imparate} cifre e calibrazione salvata.`); }); };
addEventListener('beforeunload', (e) => { if (sporco) e.preventDefault(); });

await prova(async () => {
  $('zona').append(...Object.entries({ ...QUAD, ...RELATIVE, ...FISSE }).map(([k, t]) => new Option(t, k))); $('zona').value = scelta;
  const e = await comando('api/calibrazione', undefined, 'GET'); $('profilo').append(...e.map((x) => new Option(x.nome, x.id)));
  const v = new URLSearchParams(location.search).get('profilo'); const n = e.some((x) => x.id === v) ? v : 'starship'; $('profilo').value = n; await apri(n); await prendi();
});
document.documentElement.dataset.pronto = '1';
