// Che cosa mostrano gli schermi quando il webcast smette di essere leggibile.
import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { Telemetria } from '../app/web/js/telemetria.js';
import { Simulatore } from '../app/web/js/simulatore.js';
const P = JSON.parse(readFileSync(new URL('../app/web/dati/falcon-9.json', import.meta.url)));
const stadio = (o = {}) => ({ ritagli: {}, eta_velocita: 80, eta_quota: 75, ...o });
function prova(campione) {
  const canale = { stato: { aperta: true, epoca: 1, hud: 'falcon-9', scarto: 0, titolo: 'Prova' }, opzioni: {}, suStato() {}, a: () => campione, zero: () => null };
  const t = new Telemetria(canale); t.profilo = P; t.sim = new Simulatore(P); t.muto = performance.now() - 60000; return t.leggi(0);
}
const base = { T: 590, fase: 'volo', orologio: 'angolo', separato: true, origine: null, viste: { sx: null, dx: null } };
test('volo letto e grafica finita: restano gli ultimi valori, mai quelli simulati', () => {
  const s = prova({ ...base, booster: stadio({ velocita: 1038, quota: 0 }), nave: stadio({ velocita: 26342, quota: 168 }) });
  assert.equal(s.origine, null); assert.equal(s.nave.velocita, 26342); assert.equal(s.nave.eta.velocita, 80); assert.equal(s.T, 590); assert.equal(s.stimato, true); assert.deepEqual(s.viste, { sx: null, dx: null });
});
test('webcast gia\' letto, poi solo il cartello finale: niente valori inventati', () => {
  let c = { ...base, origine: 'WEBCAST', booster: stadio(), nave: stadio() }; const canale = { stato: { aperta: true, epoca: 1, hud: 'falcon-9', scarto: 0, titolo: 'Prova' }, opzioni: {}, suStato() {}, a: () => c, zero: () => null }, t = new Telemetria(canale); t.profilo = P; t.sim = new Simulatore(P); t.leggi(0);
  c = { ...c, origine: null }; t.muto = performance.now() - 60000; const s = t.leggi(1); assert.equal(s.origine, null); assert.equal(s.nave.velocita, null); assert.equal(s.T, 590);
  canale.stato = { ...canale.stato, solo_orologio: true }; assert.equal(t.leggi(2).origine, 'SIMULATA');
});
test('volo mai letto: valori simulati e dichiarati', () => { const s = prova({ ...base, booster: stadio(), nave: stadio() }); assert.equal(s.origine, 'SIMULATA'); assert.ok(s.nave.velocita > 20000); });
