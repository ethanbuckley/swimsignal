// Starts the app: loads the feed, builds the tabs once each, and keeps the address in step so a link can open any screen.
'use strict';
const TABS = [['waters', 'My waters', MyWaters], ['plan', 'Plan', Plan], ['map', 'Map', MapTab], ['journal', 'Journal', Journal]], VIEW = {};
let tab = 'waters', lit = null;
const route = id => { try { history.replaceState(null, '', `#${id ? `place-${id}` : tab}`); } catch {} };
function applyLook() { const dark = Store.s.look === 'dark' || (Store.s.look === 'auto' && matchMedia('(prefers-color-scheme: dark)').matches); $('#screen').classList.toggle('dark', dark); document.documentElement.style.colorScheme = dark ? 'dark' : 'light'; if (dark) litMap(); side(); }
// Dark appearance: the same map as Explore, lit and still, behind the tabs whose panels float over it.
function litMap() { const c = $('.lit'); if (!c) return; if (!lit) { lit = new WaterMap(c, { base: CONFIG.map, look: 'dark', still: true, noLabels: true, v: { lat: 54.3, lon: -2.5, z: 7.6 } }); lit.drawPoint = (g, p, x, y) => { g.beginPath(); g.arc(x, y, 3, 0, 7); g.fillStyle = 'rgba(214,240,240,.55)'; g.fill(); return 3; }; } lit.points = saved(); if (lit.w && saved().length) lit.fit(saved(), 60, 0); lit.draw(); }
function openTab(k) {
  tab = k; $$('.view').forEach(v => { v.hidden = v.dataset.v !== k; }); $$('.tabs button').forEach(b => { if (b.dataset.tab === k) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current'); });
  $('.app').dataset.tab = k; $('.app').classList.remove('inky'); const v = VIEW[k], root = $(`.view[data-v="${k}"]`); if (!v) VIEW[k] = TABS.find(t => t[0] === k)[2](root); else if (v.stale !== undefined ? v.dirty : true) { v.draw(); v.dirty = false; }
  route();
}
const openTabAt = q => { openTab('map'); VIEW.map.go(q, 9.3); };
// Something kept has changed: the open tab is drawn again now, the others when they are next opened.
function redraw(all) { for (const k in VIEW) VIEW[k].dirty = true; if (all) $$('.push').forEach(v => v.remove()); const v = VIEW[tab]; if (v && (all || tab !== 'waters' || !$('.push'))) { v.draw(); v.dirty = false; } if (lit) litMap(); }
Store.on(() => { if (VIEW.waters) VIEW.waters.dirty = true; });
function setScene(k) {
  const s = Store.s, w = 'wharfe-burnsall', f = 'bw-ukj2310-11945'; Scenes.set(k); if (k === 'warning' && s.saved[0] !== f) Store.set({ saved: [f, ...s.saved.filter(x => x !== f)] }); if (k === 'missing' && s.saved[0] !== w) Store.set({ saved: [w, ...s.saved.filter(x => x !== w)] });
  $$('.push, .sheet-wrap').forEach(v => v.remove()); const v = $('.views'); v.inert = false; v.classList.remove('behind'); $('.tabs').classList.remove('away'); for (const t in VIEW) delete VIEW[t]; $$('.view').forEach(x => { const n = x.cloneNode(false); x.replaceWith(n); }); openTab('waters'); if (['warning', 'missing', 'stale', 'slow'].includes(k)) requestAnimationFrame(() => { const p = $('.pager'); if (p && k !== 'stale') p.scrollTo({ left: p.clientWidth, behavior: 'instant' }); }); side();
}
// Beside the phone, on a computer: the same choices as the app's own settings, always in sight.
function side() {
  const s = $('#side'); if (!FEED.ix || getComputedStyle(s).display === 'none') return; const seg = (l, a, on, k) => `<h2>${l}</h2><div class="sg">${a.map(([v, t, d]) => `<button data-${k}="${v}" aria-pressed="${v === on}">${t}${d ? `<small>${d}</small>` : ''}</button>`).join('')}</div>`;
  s.innerHTML = `<h1>SwimSignal for iPhone</h1><p>A working prototype on a saved reading of the live forecast, issued ${stamp(FEED.ix.issued_at)}. Drag, scroll and tap as on a phone.</p>${seg('Show', [['app', 'The app'], ['home', 'Home Screen'], ['lock', 'Lock Screen'], ['watch', 'Apple Watch']], System.on, 'sys')}${seg('Text size', [['1', 'Standard'], ['1.24', 'Large'], ['1.65', 'Largest']], document.documentElement.style.getPropertyValue('--type') || '1', 'type')}${seg('Appearance', [['light', 'Light'], ['dark', 'Dark']], $('#screen').classList.contains('dark') ? 'dark' : 'light', 'look')}${seg('Situation', Scenes.LIST, Scenes.on, 'scene')}<p><button data-calm aria-pressed="${document.documentElement.classList.contains('calm')}">Reduce motion</button></p>`;
  s.onclick = e => { const b = e.target.closest('button'); if (!b) return; const d = b.dataset; if (d.sys) System.show(d.sys); else if (d.type) { document.documentElement.style.setProperty('--type', d.type); bigType(); side(); redraw(); } else if (d.look) { Store.set({ look: d.look }); applyLook(); redraw(); } else if (d.scene) { System.hide(); setScene(d.scene); } else if ('calm' in d) { document.documentElement.classList.toggle('calm'); side(); } };
}
// The largest text sizes do not fit five columns, so the days stand one under another.
const bigType = () => document.documentElement.classList.toggle('xl', parseFloat(getComputedStyle(document.documentElement).fontSize) >= 25);
const fit = () => { bigType(); const w = innerWidth, h = innerHeight, f = w >= 700; document.documentElement.classList.toggle('framed', f); $('#phone').style.transform = f ? `scale(${Math.min(1, (h - 40) / 872)})` : ''; };
(async () => {
  fit(); addEventListener('resize', fit); $('#screen').innerHTML = `<div class="status" aria-hidden="true"><span></span><i></i><em>${'<b></b>'.repeat(3)}<u></u></em></div><div class="app"><div class="views"><canvas class="lit" aria-hidden="true"></canvas>${TABS.map(([k, n]) => `<main class="view" data-v="${k}" aria-label="${n}" hidden></main>`).join('')}</div><nav class="tabs" aria-label="Main">${TABS.map(([k, n]) => `<button data-tab="${k}">${ic(k)}<span>${n}</span></button>`).join('')}</nav></div>`;
  try { [FEED.ix, FEED.hrs] = await Promise.all([getJson('index.json'), getJson('hours.json')]); } catch { $('.view').hidden = false; $('.view').innerHTML = '<div class="scroll plain"><p class="empty">The forecast could not be read. Reload to try again.</p></div>'; return; }
  try { FEED.kept = JSON.parse(localStorage.getItem('swimsignal.app.seen')); } catch {}
  Scenes.set('live'); exampleSwim(); $('.status span').textContent = clock(NOW()); applyLook(); matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { applyLook(); redraw(); });
  $('.tabs').onclick = e => { const b = e.target.closest('button'); if (!b) return; buzz(8); if (b.dataset.tab === tab) { const s = $(`.view[data-v="${tab}"] .scroll, .view[data-v="${tab}"] .pager`); if (s) s.scrollTo({ top: 0, left: 0, behavior: calm() ? 'instant' : 'smooth' }); } else openTab(b.dataset.tab); };
  const h = location.hash.match(/^#(place-)?([\w-]+)/); openTab(h && !h[1] && TABS.some(t => t[0] === h[2]) ? h[2] : 'waters'); if (h && h[1] && head(h[2])) openPlace(h[2]); if (h && ['home', 'lock', 'watch'].includes(h[2])) System.show(h[2]);
  side(); remember(); window.READY = true;
  if (CONFIG.sw && 'serviceWorker' in navigator) navigator.serviceWorker.register(CONFIG.sw).catch(() => {});
})();
