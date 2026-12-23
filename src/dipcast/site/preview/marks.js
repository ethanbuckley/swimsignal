// Read-outs on the site's drawings: point at a mark, touch it or step along with the arrow keys, and a small label over
// it gives its figure (docs/DESIGN.md, "Every drawing gives its figures", 23 December 2026). One listener serves every
// page, so a drawing only says what its marks are:
//
//   data-marks="x"     on the drawing: along its width, the nearest mark is read (bars, a dot a year, a column a day)
//   data-marks="xy"    the mark under the pointer, or the nearest within MARK_REACH (a river's overflows, a map's pins)
//   data-say="..."     on each mark: the words
//   data-line="min:value,..." with data-start (epoch ms), data-unit and data-dp: a drawn line's own readings. The
//                      nearest real one is read, and nothing where the gap to it is over data-gap minutes.
//
// The label is for the eye. A drawing's own text for a screen reader (its aria-label, or a table) already holds the
// figures, so the label is hidden from one. With tabindex="0" on the drawing the arrow keys step and Escape puts it away.
// Marks.over(el, find) reads a drawing with its own arithmetic: find(event) gives { words, x, y } on the screen, or null.
//
// A plain script: in Node the last line exports its functions (tests/site_marks.test.cjs).
const Marks = (() => {
const MARK_REACH = 22;   // px from a mark's middle, in "xy"
const MARK_GAP = 8;      // px between the label and its mark

const WHEN = { timeZone: 'Europe/London', weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' };
// "Tue 22 Dec, 14:00", UK time.
function clockSaid(ms) {
  const p = new Intl.DateTimeFormat('en-GB', WHEN).formatToParts(new Date(ms)), v = t => (p.find(x => x.type === t) || {}).value;
  return `${v('weekday')} ${v('day')} ${v('month')}, ${v('hour')}:${v('minute')}`;
}
// "0:512,60:498" as [[0, 512], [60, 498]]; anything that is not a pair of numbers is left out.
const parseLine = text => String(text || '').split(',').map(p => p.split(':')).filter(p => p.length === 2 && p[0] !== '' && p[1] !== '').map(p => p.map(Number)).filter(p => p.every(Number.isFinite));
// The place of the number nearest to `at`, or -1.
const nearest = (list, at) => list.reduce((best, v, i) => (best < 0 || Math.abs(v - at) < Math.abs(list[best] - at) ? i : best), -1);
// Where the label's left edge goes: over the mark, and wholly on the screen.
const place = (x, width, screen) => Math.round(Math.max(8, Math.min(screen - width - 8, x - width / 2)));

if (typeof document === 'undefined' || !document.addEventListener) return { clockSaid, parseLine, nearest, place };

const DRAWN = '[data-marks], [data-line]';
let tip = null, host = null, on = null, step = -1, keep = 0;
function hide() {
  if (on) on.classList.remove('mk-on');
  if (host) host.classList.remove('mk-read');
  if (tip) tip.hidden = true;
  host = null; on = null; step = -1;
}
function show(at, hit) {
  if (!hit) { hide(); return; }
  if (!tip) { tip = document.createElement('div'); tip.className = 'mk-tip'; tip.setAttribute('aria-hidden', 'true'); }
  // A sheet is drawn over the page (a dialog's top layer), so its label goes in the sheet.
  const home = at.closest('dialog') || document.body; if (tip.parentNode !== home) home.appendChild(tip);
  if (on && on !== hit.el) on.classList.remove('mk-on');
  if (host && host !== at) host.classList.remove('mk-read');
  if (hit.along !== undefined) { at.style.setProperty('--mk', `${(hit.along * 100).toFixed(2)}%`); at.classList.add('mk-read'); }   // where a line is read
  host = at; on = hit.el || null; if (on) on.classList.add('mk-on');
  tip.textContent = hit.words; tip.hidden = false;
  const w = tip.offsetWidth, h = tip.offsetHeight, over = hit.y - h - MARK_GAP;
  tip.style.left = `${place(hit.x, w, document.documentElement.clientWidth)}px`;
  tip.style.top = `${Math.round(over < 8 ? (hit.foot || hit.y) + MARK_GAP : over)}px`;
}
const boxOf = el => { const r = el.getBoundingClientRect(); return { el, x: r.left + r.width / 2, y: r.top, foot: r.bottom, mid: r.top + r.height / 2, r }; };
const marksOf = at => [...at.querySelectorAll('[data-say]')].map(boxOf).filter(b => b.r.width || b.r.height);
const markHit = b => ({ words: b.el.dataset.say, x: b.x, y: b.y, foot: b.foot, el: b.el });
function lineHit(at, i) {
  const pts = parseLine(at.dataset.line), p = pts[i]; if (!p) return null;
  const r = at.getBoundingClientRect(), a = pts[0][0], b = pts[pts.length - 1][0], along = (p[0] - a) / ((b - a) || 1);
  const v = p[1] / 10 ** Number(at.dataset.scale || 0);
  return { words: `${v.toFixed(Number(at.dataset.dp || 0))} ${at.dataset.unit || ''}, ${clockSaid(Number(at.dataset.start) + p[0] * 60000)}`, x: r.left + r.width * along, y: r.top, along };
}
function find(at, e) {
  if (at.dataset.line) {
    const pts = parseLine(at.dataset.line), r = at.getBoundingClientRect(); if (pts.length < 2 || !r.width) return null;
    const a = pts[0][0], want = a + (e.clientX - r.left) / r.width * (pts[pts.length - 1][0] - a), i = nearest(pts.map(p => p[0]), want);
    if (Math.abs(pts[i][0] - want) > Number(at.dataset.gap || Infinity)) return null;
    step = i; return lineHit(at, i);
  }
  const under = e.target.closest && e.target.closest('[data-say]'), all = marksOf(at);
  let i = under && at.contains(under) ? all.findIndex(b => b.el === under) : -1;
  if (i < 0 && at.dataset.marks === 'x') i = nearest(all.map(b => b.x), e.clientX);
  if (i < 0 && at.dataset.marks === 'xy') { const d = all.map(b => Math.hypot(b.x - e.clientX, b.mid - e.clientY)); i = nearest(d, 0); if (i >= 0 && d[i] > MARK_REACH) i = -1; }
  step = i; return i < 0 ? null : markHit(all[i]);
}
// The drawing under the pointer. A tile whose whole face is its button (water.html) covers its drawing, so for a mouse the
// drawing is looked for under the button; a touch there still opens the tile, with no label.
function drawn(e) {
  const t = e.target; if (!t || !t.closest) return null;
  const at = t.closest(DRAWN); if (at || e.pointerType !== 'mouse' || !t.closest('button, a')) return at;
  for (const el of document.elementsFromPoint(e.clientX, e.clientY)) { const d = el.closest(DRAWN); if (d) return d; }
  return null;
}
const read = e => { const at = drawn(e); if (at) show(at, find(at, e)); else if (host && !host.markOver) hide(); };
document.addEventListener('pointermove', e => { if (e.pointerType === 'mouse' || e.buttons) read(e); });
document.addEventListener('pointerdown', read);
document.addEventListener('scroll', () => { if (host && Date.now() > keep) hide(); }, { capture: true, passive: true });
// A mark that is also a control opens something over the page, so its label goes.
document.addEventListener('click', e => { if (host && e.target.closest && e.target.closest('[data-marks] a, [data-marks] [data-do]')) hide(); });
document.addEventListener('focusout', e => { if (host && e.target === host) hide(); });
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && host) { hide(); return; }
  const at = e.target && e.target.matches && e.target.matches(DRAWN) ? e.target : null, d = { ArrowLeft: -1, ArrowRight: 1, Home: -Infinity, End: Infinity }[e.key];
  if (!at || d === undefined || e.altKey || e.ctrlKey || e.metaKey) return;
  const all = at.dataset.line ? parseLine(at.dataset.line) : marksOf(at); if (!all.length) return;
  e.preventDefault();
  // The first press reads the newest, at the right.
  const i = Math.max(0, Math.min(all.length - 1, host === at && step >= 0 ? step + d : d === -Infinity ? 0 : all.length - 1));
  show(at, at.dataset.line ? lineHit(at, i) : markHit(all[i])); step = i;
});
// A mouse reads as it moves. A tap is a click, which may pick the mark and slide the drawing along to it, so the label
// stays through that slide.
function over(el, finder, { tap = true } = {}) {
  el.markOver = true;
  el.addEventListener('pointermove', e => { if (e.pointerType === 'mouse') show(el, finder(e)); });
  // tap false: the page answers a tap right beside the drawing, and a label would cover the answer.
  if (tap) el.addEventListener('click', e => { keep = Date.now() + 400; show(el, finder(e)); });
  el.addEventListener('pointerleave', e => { if (host === el && e.pointerType === 'mouse') hide(); });
}
return { clockSaid, parseLine, nearest, place, over, hide };
})();
if (typeof window !== 'undefined') window.Marks = Marks;
if (typeof module !== 'undefined' && module.exports) module.exports = Marks;
