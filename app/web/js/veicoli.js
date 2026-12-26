// Sagome originali e semplificate, disegnate in verticale (prua in alto) attorno al centro.
import { el, g } from './svg.js';

const tubo = (x, y, w, h, classe) => el('rect', { x: x - w / 2, y, width: w, height: h, class: classe });
const ogiva = (x, y, w, h, classe) => el('path', { class: classe, d: `M${x - w / 2} ${y}C${x - w / 2} ${y - h * 0.55} ${x - w * 0.16} ${y - h} ${x} ${y - h}C${x + w * 0.16} ${y - h} ${x + w / 2} ${y - h * 0.55} ${x + w / 2} ${y}Z` });
const pinne = (x, y, w) => el('path', { class: 'scuro', d: `M${x - w / 2} ${y}h-3v3.4h3ZM${x + w / 2} ${y}h3v3.4h-3Z` });

const superHeavy = (y) => g('basso', tubo(0, y, 9.6, 62, 'chiaro'), tubo(0, y, 9.6, 5, 'grigio'), pinne(0, y + 7, 9.6), tubo(0, y + 44, 12.4, 18, 'chiaro'),
  el('path', { class: 'riga', d: `M-4 ${y + 45}v16M4 ${y + 45}v16` }), tubo(0, y + 62, 8, 2, 'scuro'));
const starship = (y, nave) => g('alto', ogiva(0, y + 17, 9.6, 17, nave ? 'chiaro' : 'nero'), tubo(0, y + 17, 9.6, 33, nave ? 'chiaro' : 'nero'),
  el('path', { class: nave ? 'grigio' : 'nero', d: `M-4.8 ${y + 13}l-4 4v7l4 1.5ZM4.8 ${y + 13}l4 4v7l-4 1.5ZM-4.8 ${y + 36}l-6 5v9h6ZM4.8 ${y + 36}l6 5v9h-6Z` }));
const nucleo = (x, y, h, classe = 'chiaro') => [tubo(x, y, 6.4, h, classe), tubo(x, y, 6.4, 7, 'nero'), pinne(x, y + 3, 6.4), tubo(x, y + h, 5, 2, 'scuro')];
const falconAlto = (y) => g('alto', ogiva(0, y + 9, 9, 9, 'chiaro'), tubo(0, y + 9, 9, 13, 'chiaro'), tubo(0, y + 22, 6.4, 22, 'chiaro'));
const zampe = (y) => g('zampe', el('path', { d: `M-3 ${y}L-12 ${y + 9}M3 ${y}L12 ${y + 9}` }));

const SAGOME = {
  'pila-starship': () => [starship(-58, false), superHeavy(-8)],
  'super-heavy': () => [el('g', { transform: 'scale(1.5)' }, superHeavy(-32))],
  starship: () => [el('g', { transform: 'scale(1.95)' }, starship(-26, true))],
  'pila-falcon-9': () => [falconAlto(-58), g('basso', ...nucleo(0, -14, 70))],
  'falcon-9': () => [el('g', { transform: 'scale(1.4)' }, g('basso', ...nucleo(0, -35, 70), zampe(30)))],
  'pila-falcon-heavy': () => [falconAlto(-58), g('basso', ...nucleo(0, -14, 70), ...nucleo(-7.6, -12, 68), ...nucleo(7.6, -12, 68))],
  'secondo-stadio': () => [el('g', { transform: 'scale(1.9)' }, falconAlto(-22))],
};

export function veicolo(nome) {
  if (!SAGOME[nome]) throw new Error(`Veicolo sconosciuto: ${nome}`);
  return g('sagoma', ...SAGOME[nome]());
}
