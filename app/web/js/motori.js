// Disposizioni dei motori, viste da sotto. Raggi relativi al raggio dell'arco esterno (1 = arco),
// angoli in gradi: 0 in alto, senso orario. L'ordine e' quello di comparsa: dal centro verso l'esterno.
const anello = (n, r, primo, d, gruppo) => Array.from({ length: n }, (_, i) => ({ r, a: primo + (360 / n) * i, d, gruppo }));

function ottaweb(cx, scala, base) {
  return [{ x: cx, y: 0, d: 0.085 * scala, gruppo: base }, ...anello(8, 0.3 * scala, 22.5, 0.085 * scala, base)
    .map((m) => ({ x: cx + Math.sin(m.a * Math.PI / 180) * m.r, y: -Math.cos(m.a * Math.PI / 180) * m.r, d: m.d, gruppo: base }))];
}

const DISPOSIZIONI = {
  'super-heavy': [...anello(3, 0.136, 60, 0.088, 0), ...anello(10, 0.381, 18, 0.088, 1), ...anello(20, 0.631, 9, 0.088, 2)],
  starship: [...anello(3, 0.142, 0, 0.09, 0), ...anello(3, 0.47, 60, 0.212, 1)],
  'falcon-9': [{ r: 0, a: 0, d: 0.158, gruppo: 0 }, ...anello(8, 0.505, 22.5, 0.158, 1)],
  'falcon-heavy': [...ottaweb(0, 0.64, 0), ...ottaweb(-0.5, 0.64, 1), ...ottaweb(0.5, 0.64, 2)],
  mvac: [{ r: 0, a: 0, d: 0.13, gruppo: 0 }],
};

/** Posizioni pronte in unita' di raggio: [{x, y, d, gruppo}] */
export function motori(nome) {
  const m = DISPOSIZIONI[nome];
  if (!m) throw new Error(`Disposizione motori sconosciuta: ${nome}`);
  return m.map((e) => (e.x !== undefined ? e : { x: Math.sin(e.a * Math.PI / 180) * e.r, y: -Math.cos(e.a * Math.PI / 180) * e.r, d: e.d, gruppo: e.gruppo }));
}
export const quanti = (nome) => DISPOSIZIONI[nome].length;
