// Draws every picture. One function for the preview on the page, the saved image and the print, so they cannot differ.
// kind: year (one picture), cover, swims, places, new (the cards of the yearly summary), lakes, map.
// show: 'count' gives numbers only, 'marks' marks the waters, 'names' names them. It starts at the least a picture can show.
(function () {
const C = { deep: '#07303a', sea: '#0b434b', land: '#3c7a7d', pale: '#f3f7f4', ink: '#0c2a30', muted: '#48626a', orange: '#fe782e', edge: '#7d2f05', white: '#fff', aqua: '#a9dcdc' };
const SHAPES = { story: { W: 1080, H: 1920, n: 'Phone story' }, post: { W: 1080, H: 1350, n: 'Post' }, print: { W: 3508, H: 4961, n: 'A3 print' } };
const CREDIT = 'Contains OS data © Crown copyright and database right 2026. © Environment Agency copyright and/or database right. Open Government Licence v3.0.';
const F = 'Figtree, system-ui, sans-serif';
let relief, logo;
const load = src => new Promise((y, n) => { const i = new Image(); i.onload = () => y(i); i.onerror = () => n(Error('picture missing: ' + src)); i.src = src; });
async function ready() {
  relief = relief || await load('img/lakes.webp');
  const mk = f => load('data:image/svg+xml,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="1781" height="${LOGO_H}" viewBox="0 0 1781 ${LOGO_H}"><g fill="${f}">${window.LOGO}</g></svg>`));
  logo = logo || { light: await mk('#fff'), dark: await mk(C.ink) };
  if (document.fonts) await Promise.all(['500 40px Figtree', '600 40px Figtree', '650 40px Figtree', '450 40px Newsreader', 'italic 500 40px Newsreader'].map(f => document.fonts.load(f)));
}
const LOGO_H = 378;
const wrap = (g, text, w) => { const out = []; let l = ''; for (const t of text.split(' ')) { const n = l ? l + ' ' + t : t; if (l && g.measureText(n).width > w) { out.push(l); l = t; } else l = n; } if (l) out.push(l); return out; };

// The number and its noun for one map. On the Lakes map the number is lakes, and tarns and rivers are said after it.
function tally(ws, map) {
  const on = ws.filter(w => map === 'lakes' ? inLakes(w) : w.E != null || w.lake), n = on.length;
  const k = map === 'lakes' ? on.filter(w => w.lake).length : 0, more = n - k;
  return k ? { on, n: k, noun: k === 1 ? 'lake' : 'lakes', more: more ? `and ${more} other ${more === 1 ? 'place' : 'places'} ` : '' } : { on, n, noun: n === 1 ? 'place' : 'places', more: '' };
}
const inLakes = w => !!w.lake || (w.E > 308 && w.E < 356 && w.N > 478 && w.N < 536);
const centres = {};
function centre(id) {   // middle of a lake's outline on the Lakes map, measured once from the drawn shape
  if (centres[id]) return centres[id];
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); s.style.cssText = 'position:absolute;width:0;height:0'; p.setAttribute('d', SWIMDATA.lakes[id]); s.append(p); document.body.append(s);
  const b = p.getBBox(), L = p.getTotalLength(); let x = 0, y = 0; for (let i = 0; i < 60; i++) { const q = p.getPointAtLength(L * i / 60); x += q.x / 60; y += q.y / 60; } s.remove();
  return centres[id] = { x, y, b };
}
const SIDE = { loweswater: 'l', crummock: 'l', buttermere: 'r', wastwater: 'r', bassenthwaite: 'l', derwentwater: 'r', ullswater: 'd', brothers: 'r', grasmere: 'l', rydal: 'r', windermere: 'r', coniston: 'l' };

function label(g, taken, text, x, y, off, size, lim, first) {
  g.font = `650 ${size}px ${F}`; const w = g.measureText(text).width, h = size;
  const at = { r: [x + off, y - h / 2], l: [x - off - w, y - h / 2], d: [x - w / 2, y + off], u: [x - w / 2, y - off - h] }, order = [first, 'r', 'l', 'd', 'u'].filter(Boolean);
  for (const k of order) { const [a, b] = at[k]; const r = [a - size * .15, b - size * .1, a + w + size * .15, b + h * 1.1]; if (r[0] < lim[0] || r[1] < lim[1] || r[2] > lim[2] || r[3] > lim[3] || taken.some(t => r[0] < t[2] && r[2] > t[0] && r[1] < t[3] && r[3] > t[1])) continue; taken.push(r); return { text, a, b: b + h * .8, size }; }
  return null;
}
function words(g, labs, ink, halo) { g.lineJoin = 'round'; for (const l of labs) { g.font = `650 ${l.size}px ${F}`; g.textAlign = 'left'; g.lineWidth = l.size * .26; g.strokeStyle = halo; g.strokeText(l.text, l.a, l.b); g.fillStyle = ink; g.fillText(l.text, l.a, l.b); } }

const short = n => { const p = n.split(', '); return /^River /.test(p[0]) && p[1] ? p[1] : p[0]; };
const dot = (g, x, y, s) => { g.beginPath(); g.arc(x, y, s, 0, 7); g.fillStyle = C.orange; g.fill(); g.lineWidth = s * .32; g.strokeStyle = '#fff'; g.stroke(); };
function drawBritain(g, r, on, what, u, dark) {
  const k = Math.min(r.w / 660, r.h / 1050), ox = r.x + (r.w - 660 * k) / 2 - 2 * k, oy = r.y + (r.h - 1050 * k) / 2, taken = [], labs = []; let missed = 0;
  g.save(); g.translate(ox, oy); g.scale(k, k); g.fillStyle = dark ? C.land : '#bcd2ca'; g.fill(new Path2D(SWIMDATA.land), 'evenodd'); g.restore();
  if (what === 'count') return 0;
  const pts = on.map(w => { const c = w.lake && centre(w.lake), E = c ? 308 + c.x / 10 : w.E, N = c ? 536 - c.y / 10 : w.N; return { w, x: ox + E * k, y: oy + (1050 - N) * k }; }).sort((a, b) => a.y - b.y);
  for (const p of pts) { dot(g, p.x, p.y, 10 * u); taken.push([p.x - 11 * u, p.y - 11 * u, p.x + 11 * u, p.y + 11 * u]); }
  if (what === 'names') { const area = pts.filter(p => inLakes(p.w)), rest = area.length > 1 ? pts.filter(p => !area.includes(p)) : pts;   // Lake District places sit on top of each other at this size, so they share one name
    if (area.length > 1) { const t = label(g, taken, `Lake District, ${area.length} places`, Math.max(...area.map(p => p.x)), area.reduce((s, p) => s + p.y, 0) / area.length, 17 * u, 25 * u, [r.x, r.y, r.x + r.w, r.y + r.h]); t ? labs.push(t) : missed++; }
    for (const p of rest) { const t = label(g, taken, short(p.w.n), p.x, p.y, 17 * u, 25 * u, [r.x, r.y, r.x + r.w, r.y + r.h]); t ? labs.push(t) : missed++; } words(g, labs, dark ? '#fff' : C.ink, dark ? 'rgba(7,48,58,.92)' : 'rgba(243,247,244,.94)'); }
  return missed;
}

// ---- photos ----
// SwimSignal's own backgrounds. where is told to the person choosing, never written on the picture, because it is not where they swam.
const PHOTOS = [
  { id: 'dusk', where: 'Buttermere at dusk' }, { id: 'mist', where: 'Windermere in mist' }, { id: 'ripples', where: 'Lake ripples' }, { id: 'sea', where: 'Durdle Door at sunrise' },
  { id: 'stream', where: 'A Lake District stream' }, { id: 'jetty', where: 'A jetty on Derwentwater' }].map(p => ({ ...p, src: `img/bg-${p.id}.webp`, thumb: `img/th-${p.id}.webp` }));
const kept = new Map(), photo = p => { if (p.img) return Promise.resolve(p.img); if (!kept.has(p.src)) { const l = load(p.src); l.catch(() => kept.delete(p.src)); kept.set(p.src, l); } return kept.get(p.src); };
const small = (src, x, y, w, h, W, H) => { const c = document.createElement('canvas'); c.width = W; c.height = H; const k = c.getContext('2d', { willReadFrequently: true }); k.imageSmoothingQuality = 'high'; k.drawImage(src, x, y, w, h, 0, 0, W, H); return c; };
// How bright an area is, 0 to 255, ignoring the brightest tenth.
function bright(c, x, y, w, h) { const d = small(c, x, y, w, h, 24, 24).getContext('2d').getImageData(0, 0, 24, 24).data, v = []; for (let i = 0; i < d.length; i += 4) v.push(.21 * d[i] + .72 * d[i + 1] + .07 * d[i + 2]); return v.sort((a, b) => a - b)[Math.floor(v.length * .9)]; }
// How strong a dark layer must be to bring that brightness down to goal, so white words can be read on any photo.
const cover = (v, goal, least) => Math.min(.94, Math.max(least, (v - goal) / Math.max(1, v - 30)));
function backdrop(g, W, H, img, at = .5) {   // fills the frame; at moves the part of the photo that shows, 0 to 1
  const iw = img.naturalWidth || img.width, ih = img.naturalHeight || img.height, k = Math.max(W / iw, H / ih), w = W / k, h = H / k; g.imageSmoothingQuality = 'high'; g.drawImage(img, (iw - w) * at, (ih - h) * at, w, h, 0, 0, W, H);
}
const rr = (g, x, y, w, h, r) => { g.beginPath(); if (g.roundRect) g.roundRect(x, y, w, h, r); else { g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); } };
function glass(g, x, y, w, h, r = 32) {   // the photo, blurred by shrinking it, under a dark tint
  const v = bright(g.canvas, x, y, w, h), a = cover(v, 62, .56), t = small(g.canvas, x, y, w, h, Math.max(4, Math.round(w / 40)), Math.max(4, Math.round(h / 40))), b = small(t, 0, 0, t.width, t.height, Math.round(w / 6), Math.round(h / 6));
  g.save(); g.shadowColor = 'rgba(3,18,25,.42)'; g.shadowBlur = 50; g.shadowOffsetY = 18; g.fillStyle = '#0a2a35'; rr(g, x, y, w, h, r); g.fill(); g.restore();
  g.save(); rr(g, x, y, w, h, r); g.clip(); g.drawImage(b, x, y, w, h); const f = g.createLinearGradient(x, y, x + w * .5, y + h); f.addColorStop(0, `rgba(20,60,72,${a - .06})`); f.addColorStop(1, `rgba(8,34,44,${Math.min(.95, a + .06)})`); g.fillStyle = f; g.fillRect(x, y, w, h); g.restore();
  g.lineWidth = 2; g.strokeStyle = 'rgba(255,255,255,.26)'; rr(g, x + 1, y + 1, w - 2, h - 2, r - 1); g.stroke();
}

// ---- words ----
const serif = (s, w = 450) => `${w} ${s}px Newsreader, Georgia, serif`, sans = (s, w = 500) => `${w} ${s}px ${F}`, PEACH = '#ffa869', SOFT = '#dcebec', AQUA = '#8fd3e6', HOT = '#ff8a4c';
const NUM = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve'], num = n => NUM[n] || String(n), low = n => num(n).toLowerCase(), many = (n, a, b = a + 's') => `${n} ${n === 1 ? a : b}`;
const track = (g, v) => { if ('letterSpacing' in g) g.letterSpacing = v; };
function heading(g, text, x, y, w, size, most = 3) {   // the largest size at which the words fit in so many lines
  let L, s = size; for (; s > 50; s -= 4) { g.font = serif(s); track(g, `${-.022 * s}px`); L = text.split('\n').flatMap(t => wrap(g, t, w)); if (L.length <= Math.max(most, text.split('\n').length) && L.every(l => g.measureText(l).width <= w)) break; } track(g, '0px');
  return { L, s, h: L.length * s, draw(col = '#fff') { g.save(); g.textAlign = 'left'; g.font = serif(s); track(g, `${-.022 * s}px`); g.shadowColor = 'rgba(4,24,32,.4)'; g.shadowBlur = 36; g.fillStyle = col; L.forEach((l, i) => g.fillText(l, x - s * .03, y + s * (.76 + i))); g.restore(); track(g, '0px'); } };
}
const lineOf = (g, t, x, y, font, col, al = 'left') => { g.font = font; g.fillStyle = col; g.textAlign = al; g.fillText(t, x, y); g.textAlign = 'left'; };

// ---- what goes on the glass. Each gives its height, then draws itself. ----
const PAD = 44;
function monthsPart(g, months, w, rowsMost = 7) {   // one dot for each swim, by month
  const most = Math.max(1, ...months), col = (w - 2 * PAD) / 12, step = Math.min(38, rowsMost * 38 / most), r = Math.min(13.5, step * .39), h = most * step + 62;
  return { h, draw(x, y) { months.forEach((n, i) => { const cx = x + PAD + col * (i + .5), by = y + most * step; if (!n) { g.fillStyle = 'rgba(255,255,255,.28)'; g.beginPath(); g.arc(cx, by - step / 2, 4, 0, 7); g.fill(); } for (let k = 0; k < n; k++) { g.fillStyle = HOT; g.beginPath(); g.arc(cx, by - step * (k + .5), r, 0, 7); g.fill(); }
    lineOf(g, 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[i], cx, by + 44, sans(27, 600), n ? '#fff' : 'rgba(220,235,236,.72)', 'center'); }); } };
}
function namesPart(g, names, w, size = 38, most = 4) {   // names run on, whole names only; what does not fit is counted
  g.font = sans(size, 600); const room = w - 2 * PAD, L = []; let l = '', i = 0; const cut = n => n.replace(/ /g, '\u00a0');
  for (; i < names.length; i++) { const t = cut(names[i]) + (i < names.length - 1 ? ',' : ''), n = l ? l + ' ' + t : t; if (g.measureText(n).width <= room) { l = n; continue; } if (L.length === most - 1) break; L.push(l); l = t; }
  const left = names.length - i; if (left) { while (l && g.measureText(`${l} and ${left + (names.length - i - left)} more`).width > room) { const p = l.lastIndexOf(' '); if (p < 0) break; l = l.slice(0, p); i--; } l = `${l.replace(/,$/, '')} and ${names.length - i} more`; } if (l) L.push(l);
  return { h: L.length * size * 1.32, left: names.length - i, draw(x, y) { L.forEach((t, k) => lineOf(g, t, x + PAD, y + size * (.86 + k * 1.32), sans(size, 600), '#fff')); } };
}
const kindsOf = ws => [['lake', 'lake'], ['river', 'river'], ['sea', 'beach', 'beaches']].map(([k, a, b]) => { const n = ws.filter(w => (w.lake ? 'lake' : w.kind) === k).length; return n ? { k, n, t: many(n, a, b).replace(/^\d+ /, '') } : null; }).filter(Boolean);
const kindLine = ws => kindsOf(ws).map(x => `${x.n} ${x.t}`).join(', ');
const GLYPH = { river: 'M12 6c16 6-8 14 6 20 6 3 8 5 6 9M22 4c14 7-8 14 6 20 5 3 7 6 6 9', sea: 'M4 15c5-6 9-6 14 0s10 6 16 0M4 27c5-6 9-6 14 0s10 6 16 0', lake: 'M20 9c9 0 15 5 15 11s-6 11-15 11S5 26 5 20 11 9 20 9Z' };
const glyph = (g, k, x, y, s) => { g.save(); g.translate(x, y); g.scale(s / 40, s / 40); g.strokeStyle = AQUA; g.lineWidth = 3; g.lineCap = 'round'; g.stroke(new Path2D(GLYPH[k])); g.restore(); };
const DROP = 'M0-17C6-6 13 1 13 8a13 13 0 0 1-26 0C-13 1-6-6 0-17Z';
function lakesPart(g, C, w, show, room) {   // eleven drops, or the eleven lake shapes
  const n = C.length, inner = w - 2 * PAD;
  if (show === 'count') { const c = inner / n; return { h: 92, draw(x, y) { C.map(l => l.done).sort((a, b) => b - a).forEach((d, i) => { g.save(); g.translate(x + PAD + c * (i + .5), y + 48); g.scale(2.05, 2.05); const p = new Path2D(DROP); if (d) { g.fillStyle = HOT; g.fill(p); } else { g.lineWidth = 1.4; g.strokeStyle = 'rgba(220,235,236,.6)'; g.stroke(p); } g.restore(); }); } }; }
  const names = show === 'names', cols = 4, rows = Math.ceil(n / cols), ch = Math.min(names ? 232 : 190, room / rows), cw = inner / cols;
  return { h: ch * rows - 10, draw(x, y) { C.forEach((l, i) => { const row = Math.floor(i / cols), inRow = row === rows - 1 ? n - row * cols : cols, cx = x + PAD + cw * (i % cols + .5) + (cols - inRow) * cw / 2, bh = ch - (names ? 66 : 34), { b } = centre(l.id), s = Math.min(bh / b.height, cw * .62 / b.width);
    g.save(); g.translate(cx - (b.x + b.width / 2) * s, y + ch * row + bh / 2 - (b.y + b.height / 2) * s); g.scale(s, s); const p = new Path2D(SWIMDATA.lakes[l.id]); g.lineJoin = 'round'; if (l.done) { g.fillStyle = HOT; g.fill(p, 'evenodd'); } else { g.lineWidth = 2.4 / s; g.strokeStyle = 'rgba(220,235,236,.62)'; g.stroke(p); } g.restore();
    if (names) lineOf(g, l.n.replace(/ (Lake|Water)$/, l.id === 'brothers' ? ' Water' : ''), cx, y + ch * row + bh + 36, sans(29, 600), l.done ? '#fff' : 'rgba(220,235,236,.78)', 'center'); }); } };
}
function figures(g, list, w) { const c = (w - 2 * PAD) / list.length; return { h: 158, draw(x, y) { list.forEach(([n, t], i) => { g.font = serif(124); track(g, '-3px'); g.fillStyle = '#fff'; g.fillText(n, x + PAD + c * i - 4, y + 94); track(g, '0px'); lineOf(g, t, x + PAD + c * i, y + 146, sans(34, 600), SOFT); }); } }; }
const say = (g, t, w, size = 36, col = SOFT, wt = 500) => { g.font = sans(size, wt); const L = wrap(g, t, w - 2 * PAD); return { h: L.length * size * 1.3, draw(x, y) { L.forEach((l, i) => lineOf(g, l, x + PAD, y + size * (.86 + i * 1.3), sans(size, wt), col)); } }; };
const rule = w => ({ h: 2, rule: 1, draw(x, y, g) { g.fillStyle = 'rgba(255,255,255,.2)'; g.fillRect(x + PAD, y, w - 2 * PAD, 2); } });
const gap = h => ({ h, draw() {} });

// The one-line fallback title for each picture. The person may write their own.
function title(o) {
  const t = o.kind;
  if (t === 'cover') return 'My year\nin the water.';
  if (t === 'swims') return `${num(o.year.swims)}\n${o.year.swims === 1 ? 'swim.' : 'swims.'}`;
  if (t === 'places') return `${num(o.year.ws.length)}\n${o.year.ws.length === 1 ? 'place.' : 'places.'}`;
  if (t === 'new') return `${num(o.year.fresh.length)} new\nto me.`;
  if (t === 'year') return 'My year\nin the water.';
  if (t === 'lakes') { const n = o.lakes.filter(l => l.done).length; return n === o.lakes.length ? 'All eleven\nlakes.' : `${num(n)} of the\neleven lakes.`; }
  return o.map === 'lakes' ? 'My Lake District\nswims.' : 'Where\nI have swum.';
}
const when = y => y ? `${y.y}${y.open ? ' so far' : ''}` : '';
const SHOWS = { cover: [], swims: [], places: ['count', 'names'], new: ['count', 'names'], year: ['count', 'names'], lakes: ['count', 'marks', 'names'], map: ['marks', 'names'] };
const showOf = (kind, s) => SHOWS[kind].includes(s) ? s : SHOWS[kind][0] || 'count';
const plain = w => w.lake ? w.n : short(w.n);

// o: { kind, shape, show, map, title, photo: { src | img, at }, ws, lakes, year, example }. Returns the canvas and how many names were left off.
async function draw(o, canvas = document.createElement('canvas')) {
  await ready(); const { W, H } = SHAPES[o.shape]; canvas.width = W; canvas.height = H; const g = canvas.getContext('2d'); g.textBaseline = 'alphabetic';
  const words1 = (o.title || '').trim().slice(0, 60), show = showOf(o.kind, o.show), text = words1 || title(o); let missed = 0;
  if (o.shape === 'print') return print(g, canvas, o, words1, show);
  const story = o.shape === 'story', X = 72, top = story ? 276 : 84, base = story ? 1540 : 1168, w = W - 120, night = o.kind === 'map' && o.map === 'lakes', y = o.year;
  if (night) missed = nightLakes(g, W, H, o.ws.filter(inLakes), show, story); else backdrop(g, W, H, await photo(o.photo), o.photo.at);
  // the glass, measured first
  const parts = [];
  if (o.kind === 'swims') { parts.push(monthsPart(g, y.months, w, 9)); if (y.loose) parts.push(gap(20), say(g, `And ${low(y.loose)} without a month.`, w)); }
  if (o.kind === 'places') { kindsOf(y.ws).forEach((k, i) => { if (i) parts.push(gap(20), rule(w), gap(20)); const ns = y.ws.filter(q => (q.lake ? 'lake' : q.kind) === k.k).map(plain); parts.push({ h: 96, draw(x, yy) { glyph(g, k.k, x + PAD, yy + 10, 76); g.font = serif(104); g.fillStyle = '#fff'; const t = String(k.n); g.fillText(t, x + PAD + 112, yy + 80); const tw = g.measureText(t).width; lineOf(g, k.t, x + PAD + 132 + tw, yy + 78, sans(44, 600), SOFT); } }); if (show === 'names') { const p = namesPart(g, ns, w, 36, story ? 3 : 2); missed += p.left; parts.push(gap(14), p); } }); }
  if (o.kind === 'new') { if (show === 'names') { const most = story ? 7 : 5, L = y.fresh.slice(0, y.fresh.length > most ? most - 1 : most); L.forEach((f, i) => { if (i) parts.push(gap(17), rule(w), gap(17)); parts.push({ h: 48, draw(x, yy) { lineOf(g, f.m, x + w - PAD, yy + 37, sans(34), SOFT, 'right'); lineOf(g, plain(f.w), x + PAD, yy + 37, sans(40, 650), '#fff'); } }); }); if (y.fresh.length > L.length) { missed += y.fresh.length - L.length; parts.push(gap(17), rule(w), gap(17), say(g, `and ${y.fresh.length - L.length} more`, w)); } } else kindsOf(y.fresh.map(f => f.w)).forEach((k, i) => { if (i) parts.push(gap(20), rule(w), gap(20)); parts.push({ h: 96, draw(x, yy) { glyph(g, k.k, x + PAD, yy + 10, 76); g.font = serif(104); g.fillStyle = '#fff'; const t = String(k.n); g.fillText(t, x + PAD + 112, yy + 80); const tw = g.measureText(t).width; lineOf(g, k.t, x + PAD + 132 + tw, yy + 78, sans(44, 600), SOFT); } }); }); }
  if (o.kind === 'year') {
    parts.push(figures(g, [[y.swims, y.swims === 1 ? 'swim' : 'swims'], [y.ws.length, y.ws.length === 1 ? 'place' : 'places'], ...(y.fresh.length ? [[y.fresh.length, 'new to me']] : [])], w), gap(34), rule(w), gap(30), monthsPart(g, y.months, w, story ? 7 : show === 'names' ? 4 : 5), gap(22), rule(w), gap(24));
    if (show === 'names') { const p = namesPart(g, y.ws.map(plain), w, 36, story ? 4 : 3); missed += p.left; parts.push(p); } else parts.push(say(g, kindLine(y.ws), w, 38, '#fff', 600));
  }
  if (o.kind === 'lakes') parts.push(lakesPart(g, o.lakes, w, show, story ? 760 : 640));
  let britain = 0; if (o.kind === 'map' && !night) { britain = story ? 940 : 760; parts.push({ h: britain - 2 * 40, draw(x, yy) { missed = drawBritain(g, { x: x + 24, y: yy - 14, w: w - 48, h: britain - 52 }, o.ws.filter(q => q.E != null || q.lake), show, story ? 1.12 : 1, true); } }); }
  const ph = parts.length ? parts.reduce((s, p) => s + p.h, 0) + 80 : 0, sub = { year: when(y), cover: when(y), swims: `in ${when(y)}`, places: `in ${when(y)}`, new: `in ${when(y)}`, lakes: 'Lake District lakes where swimming is allowed' }[o.kind] || '';
  // the words at the top, on a dark fade strong enough for the photo behind them
  const full = o.kind === "cover", room = base - ph - top - (sub ? 100 : 30) - (o.example ? 84 : 0), size = full ? (story ? 190 : 176) : o.kind === 'swims' ? (story ? 220 : 176) : Math.min(story ? 168 : 136, night ? (story ? 128 : 94) : 999, Math.max(84, room / 2)), hd = heading(g, night && !story ? text.replace('\n', ' ') : text, X, top, W - 2 * X, size, words1 ? 3 : 2), under = top + hd.h + (sub ? 76 : 14) + (o.example ? 86 : 0);
  if (!night) { const a = cover(bright(canvas, 0, top - 20, W, under - top + 20), 104, .22), f = g.createLinearGradient(0, 0, 0, under + 260), q = under / (under + 260); f.addColorStop(0, `rgba(5,28,38,${Math.min(.9, a + .06)})`); f.addColorStop(q * .9, `rgba(5,28,38,${a * .92})`); f.addColorStop(1, 'rgba(5,28,38,0)'); g.fillStyle = f; g.fillRect(0, 0, W, under + 260);
    const fy = base - 60, b = cover(bright(canvas, 0, fy, W, H - fy), 56, .4), f2 = g.createLinearGradient(0, fy - 320, 0, H); f2.addColorStop(0, 'rgba(6,30,39,0)'); f2.addColorStop(.5, `rgba(6,30,39,${b * .85})`); f2.addColorStop(1, `rgba(6,30,39,${Math.min(.95, b + .12)})`); g.fillStyle = f2; g.fillRect(0, fy - 320, W, H - fy + 320); }
  hd.draw(); let yy = top + hd.h;
  if (sub) { const big = /^\d{4}/.test(sub); g.save(); g.shadowColor = 'rgba(4,24,32,.6)'; g.shadowBlur = 20; if (big) { g.font = `italic ${serif(Math.round(hd.s * .56), 500)}`; g.fillStyle = PEACH; g.fillText(sub, X, yy + hd.s * .5); yy += hd.s * .6; } else { lineOf(g, sub, X + 2, yy + 50, sans(42), '#fff'); yy += 68; } g.restore(); }
  if (o.example) { g.font = sans(30, 600); const t = 'Example, invented swims', tw = g.measureText(t).width; rr(g, X, yy + 22, tw + 48, 54, 27); g.fillStyle = 'rgba(14,50,62,.78)'; g.fill(); g.lineWidth = 1.5; g.strokeStyle = 'rgba(255,255,255,.28)'; g.stroke(); lineOf(g, t, X + 24, yy + 59, sans(30, 600), '#fff'); }
  if (ph) { const py = base - ph; glass(g, 60, py, w, ph); let a = py + 40; for (const p of parts) { p.draw(60, a, g); a += p.h; } }
  const fy = base + (story ? 40 : 34), lw = 318; g.drawImage(logo.light, X - 6, fy, lw, lw * LOGO_H / 1781); if (!night) lineOf(g, 'swimsignal.co.uk', W - X, fy + 46, sans(34, 600), '#fff', 'right');
  const credit = [o.kind === 'map' || (o.kind === 'lakes' && show !== 'count') ? CREDIT : '', o.kind === 'lakes' && show !== 'count' ? 'Lakes are not drawn to one scale.' : ''].filter(Boolean).join(' ');
  if (credit) { g.font = sans(17); wrap(g, credit, night ? 560 : W - 2 * X).forEach((l, i) => lineOf(g, l, X, fy + (story ? 98 : 92) + i * 22, sans(17), 'rgba(255,255,255,.74)')); }
  return { canvas, missed, n: o.ws.length, text: text.replace('\n', ' ') };
}
// The Lake District at night: the relief darkened, lakes swum in orange.
function nightLakes(g, W, H, on, show, story) {
  const k = story ? 2.42 : 2.06, ox = story ? -30 : 62, oy = story ? 470 : 218, q = relief.width / 480, deep = '#07222c'; g.fillStyle = deep; g.fillRect(0, 0, W, H);
  const mw = 480 * k, mh = 580 * k; g.imageSmoothingQuality = 'high'; g.drawImage(relief, ox, oy, mw, mh);
  g.save(); g.globalCompositeOperation = 'multiply'; g.fillStyle = '#35717d'; g.fillRect(ox, oy, mw, mh); g.restore(); g.fillStyle = 'rgba(7,34,44,.3)'; g.fillRect(0, 0, W, H);
  const fade = (x0, y0, x1, y1, x, y, w, h) => { const f = g.createLinearGradient(x0, y0, x1, y1); f.addColorStop(0, deep); f.addColorStop(1, 'rgba(7,34,44,0)'); g.fillStyle = f; g.fillRect(x, y, w, h); };
  fade(0, oy, 0, oy + 230, 0, oy - 1, W, 232); fade(0, H - 10, 0, H - (story ? 420 : 300), 0, H - (story ? 420 : 300), W, story ? 420 : 300); if (ox > 0) { fade(ox, 0, ox + 160, 0, ox - 1, 0, 161, H); fade(ox + mw, 0, ox + mw - 160, 0, ox + mw - 160, 0, 161, H); }
  const swum = new Set(on.map(w => w.lake)); g.save(); g.translate(ox, oy); g.scale(k, k); g.lineJoin = 'round';
  for (const [id, d] of Object.entries(SWIMDATA.lakes)) { const p = new Path2D(d); if (!swum.has(id)) { g.fillStyle = 'rgba(143,211,230,.62)'; g.fill(p, 'evenodd'); } }
  for (const id of swum) if (id) { const p = new Path2D(SWIMDATA.lakes[id]); g.save(); g.shadowColor = 'rgba(255,138,76,.85)'; g.shadowBlur = 34; g.fillStyle = HOT; g.fill(p, 'evenodd'); g.restore(); g.lineWidth = 2.2 / k; g.strokeStyle = '#ffd9bf'; g.stroke(p); } g.restore();
  return marks(g, on, show, x => ox + x * k, y => oy + y * k, k, story ? 1.12 : 1, [28, oy + 20, W - 28, H - (story ? 200 : 40)], '#fff', 'rgba(5,28,38,.92)');
}
// Places that are not one of the lakes, and the names. Shared by the night picture and the print.
function marks(g, on, show, X, Y, k, u, lim, ink, halo) {
  const taken = [], labs = [], dots = on.filter(w => !w.lake).map(w => ({ w, x: X((w.E - 308) * 10), y: Y((536 - w.N) * 10) })); let missed = 0;
  for (const d of dots) { dot(g, d.x, d.y, 9 * u); taken.push([d.x - 11 * u, d.y - 11 * u, d.x + 11 * u, d.y + 11 * u]); } if (show !== 'names') return 0;
  const L = on.filter(w => w.lake).map(w => ({ w, c: centre(w.lake) })); for (const l of L) taken.push([X(l.c.x) - 14 * u, Y(l.c.y) - 14 * u, X(l.c.x) + 14 * u, Y(l.c.y) + 14 * u]);
  for (const l of L.sort((a, b) => a.w.n.length - b.w.n.length)) { const s = Math.min(l.c.b.width * k / 2 + 8 * u, 46 * u), t = label(g, taken, l.w.n, X(l.c.x), Y(l.c.y), Math.max(s, 18 * u), 31 * u, lim, SIDE[l.w.lake]); t ? labs.push(t) : missed++; }
  for (const d of dots) { const t = label(g, taken, d.w.n.split(',')[0], d.x, d.y, 15 * u, 25 * u, lim); t ? labs.push(t) : missed++; } words(g, labs, ink, halo); return missed;
}
// The A3 map: pale paper, for a wall.
function print(g, canvas, o, own, show) {
  const W = canvas.width, H = canvas.height, m = 230, u = 2.75, lakes = o.map === 'lakes', t = tally(o.ws, o.map), h = 3700, w = W - 2 * m; let missed; g.fillStyle = C.pale; g.fillRect(0, 0, W, H);
  if (lakes) { const k = w / 480, q = relief.width / 480; g.save(); g.beginPath(); g.rect(m, m, w, h); g.clip(); g.imageSmoothingQuality = 'high'; g.drawImage(relief, 0, 4 * q, 480 * q, h / k * q, m, m, w, h); g.translate(m, m - 4 * k); g.scale(k, k); g.lineJoin = 'round'; for (const x of t.on.filter(x => x.lake)) { const p = new Path2D(SWIMDATA.lakes[x.lake]); g.lineWidth = 7 * u / k; g.strokeStyle = '#fff'; g.stroke(p); g.fillStyle = C.orange; g.fill(p, 'evenodd'); g.lineWidth = 1.5 * u / k; g.strokeStyle = C.edge; g.stroke(p); } g.restore();
    missed = marks(g, t.on, show, x => m + x * k, y => m + (y - 4) * k, k, u, [m + 30, m + 20, W - m - 30, m + h - 20], C.ink, 'rgba(247,251,247,.94)'); g.strokeStyle = C.ink; g.lineWidth = 4; g.strokeRect(m, m, w, h); }
  else missed = drawBritain(g, { x: m, y: m, w, h }, t.on, show, u, false);
  const hd = heading(g, own || (lakes ? 'My Lake District swims' : 'Where I have swum'), m, m + h + 130, w, 300, 1); g.save(); g.shadowColor = 'transparent'; g.font = serif(hd.s); track(g, `${-.022 * hd.s}px`); g.fillStyle = C.ink; g.fillText(hd.L[0], m - hd.s * .03, m + h + 130 + hd.s * .76); track(g, '0px'); g.restore();
  lineOf(g, lakes ? `${many(t.n, t.noun.replace(/s$/, ''))}${t.more ? ' ' + t.more.trim() : ''}` : many(t.n, 'place'), m, m + h + 130 + hd.s + 90, sans(96), C.muted); g.drawImage(logo.dark, W - m - 640, m + h + 130 + hd.s + 6, 640, 640 * LOGO_H / 1781);
  g.font = sans(38); wrap(g, `${o.example ? 'Example with invented swims. ' : ''}A record of places swum, not advice on where it is safe or allowed to swim. ${CREDIT}`, w).forEach((l, i) => lineOf(g, l, m, H - 200 + i * 52, sans(38), C.muted));
  return { canvas, missed, n: t.n, text: hd.L[0] };
}
const blob = (c, type, q) => new Promise((y, n) => c.toBlob(b => b ? y(b) : n(Error('This browser could not make the picture.')), type, q));
// A3 page with the picture filling it. Written by hand: one page, one JPEG.
async function pdf(c) {
  const j = new Uint8Array(await (await blob(c, 'image/jpeg', .93)).arrayBuffer()), parts = [], at = []; let n = 0; const put = x => { const b = typeof x === 'string' ? new TextEncoder().encode(x) : x; parts.push(b); n += b.length; }, obj = s => { at.push(n); put(s); };
  const w = 841.89, h = 1190.55, s = `q ${w} 0 0 ${h} 0 0 cm /I Do Q`;
  put('%PDF-1.4\n'); obj('1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n'); obj('2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n'); obj(`3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 ${w} ${h}]/Resources<</XObject<</I 4 0 R>>>>/Contents 5 0 R>>endobj\n`);
  obj(`4 0 obj<</Type/XObject/Subtype/Image/Width ${c.width}/Height ${c.height}/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/DCTDecode/Length ${j.length}>>stream\n`); put(j); put('\nendstream endobj\n'); obj(`5 0 obj<</Length ${s.length}>>stream\n${s}\nendstream endobj\n`);
  const x = n; put(`xref\n0 6\n0000000000 65535 f \n${at.map(a => String(a).padStart(10, '0') + ' 00000 n \n').join('')}trailer<</Size 6/Root 1 0 R>>\nstartxref\n${x}\n%%EOF`); return new Blob(parts, { type: 'application/pdf' });
}
window.PICTURE = { SHAPES, PHOTOS, SHOWS, showOf, draw, title, blob, pdf, tally, centre, CREDIT, num, low, kindLine };
})();
