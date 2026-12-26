// node --test test/
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { motori, quanti } from '../app/web/js/motori.js';
import { Simulatore, Regia, curva, traccia } from '../app/web/js/simulatore.js';
import { tempo } from '../app/web/js/orologio.js';

const profili = Object.fromEntries(['starship', 'falcon-9', 'falcon-heavy'].map((n) => [n, JSON.parse(readFileSync(new URL(`../app/web/dati/${n}.json`, import.meta.url)))]));
const accesi = (a) => a.filter((x) => x === true).length;

test('numero di motori per vettore', () => {
  assert.deepEqual(['super-heavy', 'starship', 'falcon-9', 'falcon-heavy', 'mvac'].map(quanti), [33, 6, 9, 27, 1]);
});
test('i motori stanno nel quadrante e non si sovrappongono', () => {
  for (const n of ['super-heavy', 'starship', 'falcon-9', 'falcon-heavy', 'mvac']) {
    const m = motori(n);
    m.forEach((a, i) => {
      assert.ok(Math.hypot(a.x, a.y) + a.d < 0.84, `${n} motore ${i} fuori dall'anello`);
      m.slice(i + 1).forEach((b) => assert.ok(Math.hypot(a.x - b.x, a.y - b.y) >= a.d + b.d - 1e-9, `${n}: sovrapposti`));
    });
  }
});
test('orologio', () => {
  assert.deepEqual(tempo(-28.3), { segno: 'T-', cifre: '00:00:29' });
  assert.deepEqual(tempo(0), { segno: 'T+', cifre: '00:00:00' });
  assert.deepEqual(tempo(3725.9), { segno: 'T+', cifre: '01:02:05' });
});
test('curva monotona: nessuna oscillazione tra i nodi', () => {
  const f = curva([[0, 0], [1, 0], [2, 10], [3, 10]]);
  for (let t = 0; t <= 3; t += 0.01) assert.ok(f(t) >= -1e-9 && f(t) <= 10 + 1e-9);
});
test('traccia a terra: parte dal punto dato e resta sotto l inclinazione', () => {
  const o = profili.starship.orbita, [la, lo] = traccia(o, o.t0);
  assert.ok(Math.abs(la - o.lat) < 1e-6 && Math.abs(lo - o.lon) < 1e-6);
  for (let t = 515; t < 12000; t += 60) { const [a, b] = traccia(o, t); assert.ok(Math.abs(a) < 30 && b >= -180 && b <= 180); }
});
for (const [n, p] of Object.entries(profili)) test(`profilo ${n}: stati coerenti e sempre SIMULATA`, () => {
  const s = new Simulatore(p);
  let prima;
  for (let t = -60; t < 1000; t += 0.25) {
    const x = s.stato(t);
    assert.equal(x.origine, 'SIMULATA');
    for (const k of ['booster', 'nave']) {
      const d = x[k];
      for (const c of ['velocita', 'quota', 'propellente', 'angolo']) assert.ok(Number.isFinite(d[c]), `${k}.${c} a ${t}`);
      assert.ok(d.propellente >= 0 && d.propellente <= 1);
      if (prima) assert.ok(Math.abs(d.velocita - prima[k].velocita) < 160, `salto di velocita' ${k} a ${t}`);
    }
    prima = x;
  }
  assert.equal(accesi(s.stato(30).booster.motori), quanti(p.veicolo.booster.motori));
  assert.equal(accesi(s.stato(-10).booster.motori), 0);
});
test('regia: hold ferma il tempo, rinvio lo sposta, scrub toglie i pannelli', () => {
  const r = new Regia(new Simulatore(profili.starship), -20);
  r.hold(); r.avanza(5000); assert.equal(r.t, -20); assert.equal(r.stato().fase, 'hold');
  r.rinvio(600); for (let i = 0; i < 30; i++) r.avanza(50); assert.ok(Math.abs(r.t + 620) < 0.2);
  r.vai(-5); r.scrub(); assert.deepEqual(r.stato().viste, { sx: null, dx: null });
  r.avanza(8000); assert.match(r.stato().nota, /SCRUB/);   // un vecchio timer del rinvio non deve cancellarla
  r.vai(10); r.scrub(); assert.equal(r.fase, null);
});
test('bracci della torre: compaiono solo alla cattura e si chiudono prima della presa', () => {
  const s = new Simulatore(profili.starship), b = (t, k = 'booster') => s.stato(t)[k].braccia;
  assert.equal(b(300), null); assert.deepEqual(b(350), { sx: 50, dx: 50, preso: false });
  assert.ok(b(380).dx < b(380).sx); assert.equal(b(387).preso, false); assert.deepEqual(b(391), { sx: 0, dx: 0, preso: true });
  assert.equal(b(81000, 'nave'), null); assert.equal(b(81131, 'nave').preso, true);
  assert.equal(new Simulatore(profili['falcon-9']).stato(480).booster.braccia, null);
});
