// Tempi e testi condivisi tra le pagine.
const due = (n) => String(n).padStart(2, '0');
export const ore = (t) => { const s = Math.max(0, Math.floor(t + 1e-6)); return `${due(Math.floor(s / 3600))}:${due(Math.floor(s / 60) % 60)}:${due(s % 60)}`; };
/** T+02:31, T-00:45, T+22:31:05 */
export function conT(t) {
  const n = t < 0, s = n ? Math.ceil(-t - 1e-6) : Math.floor(t + 1e-6), h = Math.floor(s / 3600);
  return `T${n && s ? '-' : '+'}${h ? `${due(h)}:` : ''}${due(Math.floor(s / 60) % 60)}:${due(s % 60)}`;
}
/** Legge "T+2:30", "T-0:45", "+150", "46:00", "1:02:30". Restituisce {T} oppure {s}, null se non si capisce. */
export function leggiTempo(x) {
  const m = x.trim().replace(/−/g, '-').match(/^(t\s*)?([+-])?\s*(?:(?:(\d{1,3}):)?(\d{1,3}):)?(\d{1,6})$/i);
  if (!m || (m[1] && !m[2] && x.length < 2)) return null;
  const v = (Number(m[3] ?? 0) * 60 + Number(m[4] ?? 0)) * 60 + Number(m[5]);
  if (m[4] !== undefined && Number(m[5]) > 59) return null;
  return m[1] || m[2] ? { T: m[2] === '-' ? -v : v } : { s: v };
}
export const nf = (cifre = 0) => new Intl.NumberFormat('it-IT', { maximumFractionDigits: cifre });
export const fa = (s) => (s < 90 ? `${Math.round(s)} s fa` : s < 5400 ? `${Math.round(s / 60)} min fa` : `${Math.round(s / 3600)} ore fa`);
export const crea = (nome, classe, ...figli) => { const e = document.createElement(nome); if (classe) e.className = classe; e.append(...figli.filter((f) => f !== null && f !== undefined)); return e; };
/** Data del lancio, con la precisione che si conosce davvero. */
export function dataLancio(l) {
  const d = new Date(l.net * 1000), f = (o) => new Intl.DateTimeFormat('it-IT', o).format(d);
  if (['SEC', 'MIN'].includes(l.precisione)) return f({ weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  if (l.precisione === 'HR') return `${f({ weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit' })} circa`;
  if (l.precisione === 'DAY') return f({ weekday: 'short', day: 'numeric', month: 'short' });
  return `non prima di ${f({ month: 'long', year: 'numeric' })}`;
}
export const esatto = (l) => ['SEC', 'MIN', 'HR'].includes(l?.precisione);
