/* Prototype B: routes, the bar, the theme and the stale notice. */
(function () {
  const SS = window.SS;
  const { $, $$, esc, search } = window.B;
  const main = $('#main');

  // stale data: say so in words at the top of every screen
  if (SS.isStale()) {
    const el = $('#stale');
    el.hidden = false;
    el.innerHTML = `<div class="wrap"><strong>Out of date.</strong><span>This forecast was issued ${Math.round(SS.staleHours())} hours ago, at ${SS.clock(SS.ISSUED)} on ${esc(SS.F.wd.format(SS.ISSUED))}, and has not been updated since. Levels may have changed: check the signs at the water.</span></div>`;
  }

  // theme: follows the device unless the reader picks one
  const THEME = 'ss-proto-b-theme';
  try { const t = localStorage.getItem(THEME); if (t) document.documentElement.dataset.theme = t; } catch (e) {}
  if (/[?&]theme=dark\b/.test(location.search)) document.documentElement.dataset.theme = 'dark';

  search($('#bar-search'), { placeholder: 'Search a place, river or area' });
  // the phone's search: a sheet over the screen
  const sheet = $('#search-sheet');
  let sheetInput = null;
  function openSheet() { sheet.hidden = false; if (!sheetInput) sheetInput = search($('#sheet-search'), { inline: true, onDone: closeSheet, placeholder: 'Place, river or area' }); sheetInput.focus(); }
  function closeSheet() { sheet.hidden = true; }
  $('#tab-search').addEventListener('click', openSheet);
  $('#search-close').addEventListener('click', closeSheet);
  sheet.addEventListener('keydown', e => { if (e.key === 'Escape') closeSheet(); });

  function foot() {
    const t = document.documentElement.dataset.theme || 'auto';
    return `<footer class="foot"><div class="wrap">
      <div><p><b style="color:var(--ink)">SwimSignal</b> forecasts sewage pollution risk at swimming places in the UK and Ireland. Free, and no account needed.</p><p>${esc(SS.CAVEAT)}</p></div>
      <div><p>Overflow status from the water companies. Rivers: OS Open Rivers, contains OS data © Crown copyright (Open Government Licence). Land and lakes: Natural Earth. Photos from Geograph, CC BY-SA 2.0, credited where they show.</p><p>Prototype B, on the forecast issued ${SS.clock(SS.ISSUED)} on ${esc(window.B.dlong(SS.TODAY))}.</p></div>
      <div class="theme-switch" role="group" aria-label="Appearance">${[['auto', 'Auto'], ['light', 'Light'], ['dark', 'Dark']].map(([k, w]) => `<button type="button" data-theme-set="${k}" aria-pressed="${t === k}">${w}</button>`).join('')}</div>
    </div></footer>`;
  }

  let current = null;
  function route() {
    const h = location.hash.replace(/^#/, '') || '/';
    const path = h.split('?')[0].replace(/#d\d$/, '');
    const parts = path.split('/').filter(Boolean);
    let nav = 'home';
    document.title = 'SwimSignal · pollution risk forecasts for swim places';
    main.innerHTML = '';
    document.body.dataset.route = parts[0] || 'home';
    if (parts[0] === 'map') { nav = 'map'; current = window.BV.mapView(main); }
    else if (parts[0] === 'you') { nav = 'you'; window.BV.you(main); main.insertAdjacentHTML('beforeend', foot()); }
    else if (parts[0] === 'place' && parts[2] === 'days') { nav = ''; window.BP.days(main, decodeURIComponent(parts[1])); main.insertAdjacentHTML('beforeend', foot()); }
    else if (parts[0] === 'place') { nav = ''; window.BP.place(main, decodeURIComponent(parts[1])); main.insertAdjacentHTML('beforeend', foot()); }
    else { window.BV.home(main); main.insertAdjacentHTML('beforeend', foot()); }
    $$('[data-nav]').forEach(a => { if (a.dataset.nav === nav) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
    const anchor = (h.match(/#(d\d)$/) || [])[1];
    if (anchor && document.getElementById(anchor)) document.getElementById(anchor).scrollIntoView();
    else window.scrollTo(0, 0);
    if (route.count++) main.focus({ preventScroll: true });
  }
  route.count = 0;

  document.addEventListener('click', e => {
    const s = e.target.closest('[data-save]');
    if (s) { const on = SS.toggleSaved(s.dataset.save); s.setAttribute('aria-pressed', String(on)); s.querySelector('span').textContent = on ? 'Saved' : 'Save'; }
    const t = e.target.closest('[data-theme-set]');
    if (t) {
      const v = t.dataset.themeSet;
      try { if (v === 'auto') localStorage.removeItem(THEME); else localStorage.setItem(THEME, v); } catch (err) {}
      if (v === 'auto') delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = v;
      const y = window.scrollY; route(); window.scrollTo(0, y);
    }
  });
  // "/days#d2" deep links: keep the day anchor inside the hash route
  window.addEventListener('hashchange', route);
  route();
})();
