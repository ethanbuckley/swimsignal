// Wildlife recorded nearby: the sheet's small map (docs/DESIGN.md, "Wildlife recorded nearby", 20 December 2026). The
// build draws the squares, about 2 km across, each with its counts by group and period in data-c (src/dipcast/wildlife.py,
// _map); this shows the two menus and shades each square for the group and the years picked. Without this script the map
// shows every record and the menus stay hidden. The same file runs on a place's page (preview/index.html) and, inline,
// on a water's page (water_tiles.py), so it keeps to plain DOM calls and one listener on the document.
(function () {
'use strict';
function counts(rect) { try { const c = JSON.parse(rect.getAttribute('data-c') || '[]'); return Array.isArray(c) ? c : []; } catch (e) { return []; } }
// How many records a square holds for a group index and a period's first year; '' means any.
function held(c, g, p) { let n = 0; for (const x of c) if ((g === '' || x[0] === +g) && (p === '' || x[1] === +p)) n += x[2]; return n; }
function plural(n, one) { return `${n.toLocaleString('en-GB')} ${n === 1 ? one : one + 's'}`; }
function shade(box) {
  const gs = box.querySelector('select[data-wl="g"]'), ps = box.querySelector('select[data-wl="p"]');
  const g = gs ? gs.value : '', p = ps ? ps.value : '';
  const rects = [...box.querySelectorAll('svg.wl-map rect.c')], ns = rects.map(r => held(counts(r), g, p));
  const top = Math.max(0, ...ns);
  rects.forEach((r, i) => {
    r.setAttribute('fill-opacity', ns[i] ? (0.12 + 0.78 * ns[i] / top).toFixed(2) : '0');
    r.classList.toggle('none', !ns[i]);
    const t = r.querySelector('title'); if (t) t.textContent = plural(ns[i], 'record');
  });
  const out = box.querySelector('.wl-read'); if (!out) return;
  const total = ns.reduce((a, b) => a + b, 0), what = gs && g !== '' ? gs.options[gs.selectedIndex].text.toLowerCase() : 'all groups';
  const when = ps && p !== '' ? ps.options[ps.selectedIndex].text : 'all years';
  out.textContent = total ? `${plural(total, 'record')} of ${what}, ${when}, in ${plural(ns.filter(Boolean).length, 'square')}.`
    : `No record of ${what} kept for ${when}. That is not a sign that none are here.`;
}
function wake(root) {
  for (const pick of (root || document).querySelectorAll('.wl-pick[hidden]')) { pick.hidden = false; }
}
if (typeof document === 'undefined') return;
document.addEventListener('change', e => {
  const s = e.target && e.target.closest ? e.target.closest('select[data-wl]') : null; if (!s) return;
  const box = s.closest('section'); if (box) shade(box);
});
// The page draws its sections after this file loads (a place's page) or before (a water's page): show the menus on
// each, and again when a place's page draws a new one.
wake(document);
if (typeof MutationObserver === 'function') new MutationObserver(() => wake(document)).observe(document.documentElement, { childList: true, subtree: true });
window.WildlifeMap = { held, shade };
})();
