// Coste: Natural Earth 110m (pubblico dominio), convertite da world-atlas.
let attesa;
export const terre = () => (attesa ??= fetch(new URL('../dati/terre.json', import.meta.url)).then((r) => r.json()));

const RAD = Math.PI / 180;

/** Proiezione ortografica centrata su (lat, lon). I punti oltre l'orizzonte scorrono sul bordo. */
export function proietta(poligoni, lat, lon, r) {
  const s0 = Math.sin(lat * RAD), c0 = Math.cos(lat * RAD);
  let d = '';
  for (const poli of poligoni) {
    let visibile = false, pezzo = '', px = null, py = null;
    for (const [lo, la] of poli) {
      const l = (lo - lon) * RAD, s = Math.sin(la * RAD), c = Math.cos(la * RAD);
      let x = c * Math.sin(l), y = c0 * s - s0 * c * Math.cos(l);
      if (s0 * s + c0 * c * Math.cos(l) < 0) { const m = Math.hypot(x, y) || 1; x /= m; y /= m; } else visibile = true;
      x *= r; y *= -r;
      if (px !== null && Math.abs(x - px) + Math.abs(y - py) < 0.5) continue;
      pezzo += `${px === null ? 'M' : 'L'}${x.toFixed(1)} ${y.toFixed(1)}`; px = x; py = y;
    }
    if (visibile) d += `${pezzo}Z`;
  }
  return d;
}
