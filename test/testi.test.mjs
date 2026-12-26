import test from 'node:test'; import assert from 'node:assert/strict';
import { conT, dataLancio, leggiTempo, ore } from '../app/web/js/testi.js';
import { finestra } from '../app/web/js/missione.js';
test('tempi scritti a mano', () => {
  const c = { 'T+2:30': { T: 150 }, 't-0:45': { T: -45 }, '+150': { T: 150 }, 'T−1:02:03': { T: -3723 }, '46:00': { s: 2760 }, '1:02:30': { s: 3750 }, 'T+22:31:05': { T: 81065 }, '90': { s: 90 } };
  for (const [k, v] of Object.entries(c)) assert.deepEqual(leggiTempo(k), v, k);
  for (const k of ['', 'T', 'ciao', '1:75', '::', '1:2:3:4']) assert.equal(leggiTempo(k), null, k);
});
test('tempi mostrati', () => { assert.equal(conT(150.4), 'T+02:30'); assert.equal(conT(-44.2), 'T-00:45'); assert.equal(conT(0), 'T+00:00'); assert.equal(conT(81065), 'T+22:31:05'); assert.equal(ore(84280), '23:24:40'); });
test('la data non promette piu\' precisione di quella nota', () => { const net = Date.UTC(2027, 0, 31) / 1000; assert.match(dataLancio({ net, precisione: 'M' }), /gennaio 2027/); assert.doesNotMatch(dataLancio({ net, precisione: 'M' }), /31/); });
test('finestra dei grafici', () => { assert.deepEqual(finestra(null, 520), [0, 600]); assert.deepEqual(finestra(2000, 520), [0, 2100]); assert.deepEqual(finestra(81000, 520), [80100, 81300]); });
