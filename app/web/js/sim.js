import { Hud } from './hud.js';
import { Simulatore, Regia } from './simulatore.js';

const $ = (i) => document.getElementById(i);
const q = new URLSearchParams(location.search);
const hud = new Hud($('hud'));
let regia, ultimo = 0;

const MOMENTI = {
  starship: { sequenze: [['1 · Timeline', -29.5], ['2 · Motori', -9.8], ['3 · Dati booster', 190.4], ['3 inversa', 344.2]],
    momenti: [['Accensione', -4], ['MAX Q', 60], ['MECO e separazione', 136.5], ['Boostback', 146], ['Rientro booster', 330], ['Landing burn', 365.5], ['Catch', 380], ['SECO', 485], ['Deploy', 2084], ['Rientro nave', 79796], ['Catch nave', 81108]] },
  falcon: { sequenze: [['1 · Timeline', -29.5], ['2 · Motori', -9.8]], momenti: [['Accensione', -4], ['MAX Q', 70], ['MECO e separazione', 143], ['Entry burn', 383], ['Atterraggio', 476], ['SECO', 513], ['Deploy', 897]] },
};

async function carica(nome, t) {
  const p = await (await fetch(new URL(`../dati/${nome}.json`, import.meta.url))).json();
  const prima = regia;
  regia = new Regia(new Simulatore(p), t ?? -35);
  if (prima) { regia.corre = prima.corre; regia.passo = prima.passo; }
  if (nome === 'falcon-heavy') MOMENTI['falcon-heavy'] = { ...MOMENTI.falcon, momenti: [['Accensione', -4], ['MAX Q', 70], ['Booster laterali', 148], ['MECO e separazione', 184], ['Entry burn', 408], ['Atterraggio', 476], ['SECO', 513], ['Deploy', 897]] };
  const m = MOMENTI[nome] ?? MOMENTI.falcon;
  for (const k of ['sequenze', 'momenti']) $(k).replaceChildren(...m[k].map(([n, s]) => { const b = document.createElement('button'); b.textContent = n; b.onclick = () => regia.vai(s); return b; }));
  $('nota').textContent = p.nota;
  $('profilo').value = nome;
}

function giro(ora) {
  const ms = Math.min(100, ora - ultimo); ultimo = ora;
  regia.avanza(ms); hud.disegna(regia.stato());
  requestAnimationFrame(giro);
}

function comandi(si) { $('regia').classList.toggle('via', !si); document.body.classList.toggle('con-regia', si); }
$('nascondi').onclick = () => comandi(false);
$('profilo').onchange = (e) => carica(e.target.value);
$('corre').onclick = () => { regia.corre = !regia.corre; $('corre').textContent = regia.corre ? 'Pausa' : 'Riprendi'; };
$('passo').onchange = (e) => { regia.passo = Number(e.target.value); };
$('hold').onclick = () => regia.hold(); $('scrub').onclick = () => regia.scrub(); $('rinvio').onclick = () => regia.rinvio();
$('ridotte').checked = hud.ridotte; hud.riduci(hud.ridotte);
$('ridotte').onchange = (e) => hud.riduci(e.target.checked);
addEventListener('keydown', (e) => {
  if (e.target.matches('select, input')) return;
  if (e.key === 'h' || e.key === 'H') comandi($('regia').classList.contains('via'));
  if (e.key === ' ' && !e.target.matches('button')) { e.preventDefault(); $('corre').click(); }
});

comandi(!q.has('pulito'));
if (q.has('confronto')) $('hud').classList.add('confronto');
await carica(q.get('profilo') ?? 'starship', q.has('t') ? Number(q.get('t')) : undefined);
// ?manuale: nessun orologio interno, i fotogrammi si chiedono da fuori (confronto con i video)
window.prova = { hud, get regia() { return regia; } };
if (!q.has('manuale')) requestAnimationFrame((o) => { ultimo = o; giro(o); });
document.documentElement.dataset.pronto = '1';
