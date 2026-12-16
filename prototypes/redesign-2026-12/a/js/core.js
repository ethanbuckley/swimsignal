/* Prototype A: shared helpers, the level glyph, the kinds of information, search and the tooltip. */
(function () {
  const S = window.SS, D = S.D;
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

  // The level's key as the stylesheet names it.
  const key = l => S.KEY(l);
  const RANK = { low: 1, moderate: 2, high: 3, 'very high': 4 };
  const markVar = l => ({ low: '--l-low', moderate: '--l-mod', high: '--l-high', 'very high': '--l-vh' }[l] || (l === S.NO_OVERFLOWS ? '--l-none' : '--l-unk'));
  const textVar = l => ({ low: '--t-low', moderate: '--t-mod', high: '--t-high', 'very high': '--t-vh' }[l] || (l === S.NO_OVERFLOWS ? '--t-none' : '--t-unk'));

  // The level glyph: a four-step meter, filled to the level, so it reads in greyscale by how many steps are on.
  // No monitored overflow upstream is a teal ring; no forecast is a grey dashed ring.
  function meter(l, size = 'm') {
    const s = { s: [3, 7, 1.5], m: [4, 11, 2], l: [6, 22, 3] }[size];
    const [w, h, g] = s, W = 4 * w + 3 * g;
    if (S.isForecast(l)) {
      const n = RANK[l];
      let r = '';
      for (let i = 0; i < 4; i++) {
        const hh = h * (0.45 + 0.55 * (i + 1) / 4);
        r += `<rect x="${i * (w + g)}" y="${(h - hh).toFixed(2)}" width="${w}" height="${hh.toFixed(2)}" rx="${size === 'l' ? 1 : .6}"${i < n ? ' class="on"' : ''}/>`;
      }
      return `<svg class="meter" width="${W}" height="${h}" viewBox="0 0 ${W} ${h}" aria-hidden="true">${r}</svg>`;
    }
    const d = h, rr = d / 2 - (size === 'l' ? 1.6 : 1);
    if (l === S.NO_OVERFLOWS) return `<svg class="meter" width="${W}" height="${d}" viewBox="0 0 ${W} ${d}" aria-hidden="true"><circle class="ring" cx="${d / 2}" cy="${d / 2}" r="${rr}"/><path class="ring" d="M${d + 2} ${d / 2}H${W}"/></svg>`;
    return `<svg class="meter" width="${W}" height="${d}" viewBox="0 0 ${W} ${d}" aria-hidden="true"><circle class="dash" cx="${d / 2}" cy="${d / 2}" r="${rr}"/></svg>`;
  }
  // A level with its word, always together.
  const lvTag = (l, opts = {}) => `<span class="lv lv-${key(l)}${opts.cls ? ' ' + opts.cls : ''}">${meter(l, opts.size || 'm')}<span>${esc(opts.short ? S.levelShort(l) : opts.text || S.levelWord(l))}</span></span>`;

  // The kinds of information, each with its own glyph, kept apart through the site (brief, rule 4).
  const KINDS = {
    forecast: ['Forecast', '<circle cx="5.5" cy="5.5" r="4.5" fill="none" stroke="currentColor" stroke-width="1.3"/><path d="M5.5 1a4.5 4.5 0 0 1 0 9Z" fill="currentColor"/>'],
    modelled: ['Modelled estimate', '<circle cx="5.5" cy="5.5" r="4.5" fill="none" stroke="currentColor" stroke-width="1.3" stroke-dasharray="1.8 1.6"/>'],
    live: ['Live monitor', '<circle cx="5.5" cy="5.5" r="2.2" fill="currentColor"/><circle cx="5.5" cy="5.5" r="4.6" fill="none" stroke="currentColor" stroke-width="1"/>'],
    measured: ['Direct measurement', '<circle cx="5.5" cy="5.5" r="4.5" fill="currentColor"/>'],
    gauge: ['Gauge reading', '<circle cx="5.5" cy="5.5" r="4.5" fill="currentColor"/>'],
    history: ['Past levels', '<path d="M1 10V6M4 10V3M7 10V7M10 10V4" stroke="currentColor" stroke-width="1.6"/>'],
    official: ['Official advice', '<rect x="1" y="1" width="9" height="9" rx="1" fill="currentColor"/><path d="M5.5 3.2v3.2M5.5 7.9v.1" stroke="var(--page)" stroke-width="1.5" stroke-linecap="round"/>'],
    rating: ['Official rating', '<rect x="1" y="1" width="9" height="9" rx="1" fill="none" stroke="currentColor" stroke-width="1.3"/><path d="M3.3 5.6 5 7.2l2.7-3.4" fill="none" stroke="currentColor" stroke-width="1.3"/>'],
    check: ['Official check', '<rect x="1" y="1" width="9" height="9" rx="1" fill="none" stroke="currentColor" stroke-width="1.3"/><circle cx="5.5" cy="5.5" r="1.6" fill="currentColor"/>'],
    research: ['Experimental research', '<path d="M5.5 1 10 10H1Z" fill="none" stroke="currentColor" stroke-width="1.3"/>'],
  };
  const kind = (k, extra) => { const [w, g] = KINDS[k]; return `<span class="kind"><svg viewBox="0 0 11 11" aria-hidden="true">${g}</svg>${esc(w)}${extra ? `<span aria-hidden="true">·</span>${esc(extra)}` : ''}</span>`; };

  // Small inline icons.
  const ICON = {
    arrow: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8h10M9 4l4 4-4 4"/></svg>',
    back: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M13 8H3M7 4 3 8l4 4"/></svg>',
    save: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.5 3.8h11v16.4L12 16.3l-5.5 3.9Z"/></svg>',
    up: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 13V3M4 7l4-4 4 4"/></svg>',
    down: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3v10M4 9l4 4 4-4"/></svg>',
    same: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8h10"/></svg>',
    pin: '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke-width="1.8"><circle cx="12" cy="12" r="3"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3"/><circle cx="12" cy="12" r="7"/></svg>',
    warn: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4 21 20H3Z"/><path d="M12 10v4.5M12 17.2v.1"/></svg>',
  };

  // Overflow status, from the live feed, in words and a shape that does not need colour.
  function ovStatus(o) {
    if (!o.live || o.st === undefined || o.st === null) return { k: 'unmon', word: 'No live monitor', shape: 'dash' };
    if (o.st === -1 || o.down) return { k: 'noread', word: 'No current reading', shape: 'dash' };
    if (o.st === 1) return { k: 'dis', word: 'Discharging now', shape: 'fill' };
    if (o.le && (S.NOW - new Date(o.le.replace(' ', 'T') + 'Z')) < 48 * 3600e3) return { k: 'recent', word: 'Stopped within 48 h', shape: 'half' };
    return { k: 'quiet', word: 'Not discharging', shape: 'ring' };
  }
  const OV_COL = { dis: '--l-vh', recent: '--l-mod', quiet: '--muted', noread: '--l-unk', unmon: '--l-unk' };
  function ovGlyph(k, size = 12) {
    const c = `var(${OV_COL[k]})`, r = size / 2 - 1.2, m = size / 2;
    const inner = k === 'dis' ? `<circle cx="${m}" cy="${m}" r="${r}" fill="${c}"/>`
      : k === 'recent' ? `<circle cx="${m}" cy="${m}" r="${r}" fill="none" stroke="${c}" stroke-width="1.6"/><circle cx="${m}" cy="${m}" r="${r / 2.2}" fill="${c}"/>`
      : k === 'quiet' ? `<circle cx="${m}" cy="${m}" r="${r}" fill="none" stroke="${c}" stroke-width="1.4"/>`
      : `<circle cx="${m}" cy="${m}" r="${r}" fill="none" stroke="${c}" stroke-width="1.4" stroke-dasharray="2 1.8"/>`;
    return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true">${inner}</svg>`;
  }
  // The company's overflow names, in plain words. model.js's plainName reads codes only after a "/", so names
  // without one ("NEAR SAWREY WwTW") came out as "storm overflow"; this reads the whole name in that case.
  function ovName(n) {
    if (!n) return 'Unnamed overflow';
    if (n.includes('/')) return S.plainName(n);
    const t = n.replace(/\(.*?\)/g, ' ').replace(/[-#]/g, ' ').replace(/\s+/g, ' ').trim();
    const U = t.toUpperCase();
    const k = /\b(STW|WWTW|WTW|WRC|TREATMENT|WORKS)\b/.test(U) ? 'sewage works overflow' : /\b(SPS|PS|PUMP\w*|PUMPING)\b/.test(U) ? 'pumping station overflow' : 'storm overflow';
    const place = t.replace(/\b(STW|WWTW|WwTW|WTW|WRC|SPS|PS|CSO|OV|Waste Water Treatment Works|Pumping Station|pumping station|Sewage Treatment Works)\b.*$/i, '').trim();
    const nice = (place || t).toLowerCase().replace(/\b\w/g, m => m.toUpperCase()).replace(/\bNo\b/g, 'no');
    return `${nice} ${k}`;
  }

  const fmtDate = iso => S.F.dm.format(S.dateOf(iso));
  const fmtDateS = iso => S.F.dms.format(S.dateOf(iso));
  const wd = iso => S.F.wd.format(S.dateOf(iso));
  const mm = v => v == null ? '–' : v < 1 && v > 0 ? '<1' : Math.round(v);
  const isLake = p => p.kind === 'lake';
  const photoUrl = p => `../../../guides/photos/${p.photo.file}`;
  const geoLine = p => [p.kind === 'lake' ? 'Lake' : p.river || 'River', p.area, S.sourceWord(p)].filter(Boolean).join(' · ');
  // Rank across five days: lowest first, for "where and when".
  const weekRank = p => (p.days && p.days.length ? p.days.reduce((a, d, i) => a + S.rankOf(p, i), 0) : 99) + (p.official && p.official.restricts ? 20 : 0);
  const bestDay = p => {
    if (!p.days || !p.days.length || !S.isForecast(S.level(p, 0))) return null;
    let b = 0; for (let i = 1; i < p.days.length; i++) if (S.rankOf(p, i) < S.rankOf(p, b)) b = i;
    return b;
  };

  // ---------- tooltip shared by charts
  const tip = document.getElementById('tip');
  function showTip(html, x, y) {
    tip.innerHTML = html; tip.hidden = false;
    const r = tip.getBoundingClientRect();
    let left = x + 14, top = y - r.height - 12;
    if (left + r.width > innerWidth - 8) left = x - r.width - 14;
    if (left < 8) left = 8;
    if (top < 8) top = y + 16;
    tip.style.left = left + 'px'; tip.style.top = top + 'px';
  }
  const hideTip = () => { tip.hidden = true; };

  // ---------- search over the 142 places by name, river or area
  const norm = s => (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9 ]/g, ' ');
  const INDEX = S.places.map(p => ({ p, n: norm(p.name), r: norm(p.river), a: norm(p.area) }));
  function find(q) {
    const t = norm(q).trim().split(/\s+/).filter(Boolean);
    if (!t.length) return [];
    const out = [];
    for (const e of INDEX) {
      let s = 0, ok = true;
      for (const w of t) {
        const inName = e.n.split(' ').some(x => x.startsWith(w)) ? 3 : e.n.includes(w) ? 2 : 0;
        const inRiver = e.r.split(' ').some(x => x.startsWith(w)) ? 2 : 0;
        const inArea = e.a.split(' ').some(x => x.startsWith(w)) ? 1 : 0;
        const best = Math.max(inName, inRiver, inArea);
        if (!best) { ok = false; break; }
        s += best;
      }
      if (ok) out.push([s, e.p]);
    }
    return out.sort((a, b) => b[0] - a[0] || a[1].name.localeCompare(b[1].name)).slice(0, 12).map(x => x[1]);
  }
  let searchN = 0;
  function searchBox(el, opts = {}) {
    const id = 'sr' + (++searchN);
    el.innerHTML = `<div class="search" role="search">
      <div class="search-field">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5"/></svg>
        <label class="sr" for="${id}-q">Search places by name, river or area</label>
        <input id="${id}-q" type="search" autocomplete="off" spellcheck="false" placeholder="${esc(opts.placeholder || 'A place, river or area')}" role="combobox" aria-expanded="false" aria-controls="${id}-r" aria-autocomplete="list">
        <button class="near" type="button" aria-label="Places near me">${ICON.pin}<span>Near me</span></button>
      </div>
      <ul class="results" id="${id}-r" role="listbox" hidden></ul>
      <p class="search-note" aria-live="polite"></p>
    </div>`;
    const q = el.querySelector('input'), list = el.querySelector('ul'), note = el.querySelector('.search-note');
    let items = [], sel = -1;
    const row = (p, i) => `<li role="option" id="${id}-o${i}" aria-selected="${i === sel}"><a href="#/place/${p.id}"><span>${esc(p.name)}</span><span class="sub">${esc([p.river && p.kind === 'river' ? p.river : (p.kind === 'lake' ? 'Lake' : ''), p.area].filter(Boolean).join(' · '))}${p._km != null ? ' · ' + esc(S.miles(p._km)) + ' away' : ''}</span>${lvTag(S.level(p, 0), { short: true })}</a></li>`;
    function paint() {
      if (!items.length) { list.innerHTML = q.value.trim() ? `<li class="none">No place matches “${esc(q.value.trim())}”. Try a river, such as Wharfe, or an area, such as Cumbria.</li>` : ''; }
      else list.innerHTML = items.map(row).join('');
      const open = !!list.innerHTML;
      list.hidden = !open; q.setAttribute('aria-expanded', open);
      q.setAttribute('aria-activedescendant', sel >= 0 ? `${id}-o${sel}` : '');
    }
    q.addEventListener('input', () => { items = find(q.value); sel = items.length ? 0 : -1; note.textContent = ''; paint(); });
    q.addEventListener('keydown', e => {
      if (e.key === 'ArrowDown') { sel = Math.min(items.length - 1, sel + 1); paint(); e.preventDefault(); }
      else if (e.key === 'ArrowUp') { sel = Math.max(0, sel - 1); paint(); e.preventDefault(); }
      else if (e.key === 'Enter' && items[sel]) { location.hash = '#/place/' + items[sel].id; if (opts.onGo) opts.onGo(); }
      else if (e.key === 'Escape') { q.value = ''; items = []; paint(); }
    });
    list.addEventListener('click', e => { if (e.target.closest('a') && opts.onGo) opts.onGo(); });
    el.querySelector('.near').addEventListener('click', () => {
      if (!navigator.geolocation) { note.textContent = 'Your browser does not share a location here. Search by name instead.'; return; }
      note.textContent = 'Finding the places nearest you…';
      navigator.geolocation.getCurrentPosition(pos => {
        const here = { lat: pos.coords.latitude, lon: pos.coords.longitude };
        items = S.places.map(p => Object.assign(p, { _km: S.distanceKm(here, p) })).sort((a, b) => a._km - b._km).slice(0, 8);
        sel = 0; note.textContent = 'The eight places nearest you. Your location stays on this device.'; paint();
        setTimeout(() => S.places.forEach(p => delete p._km), 0);
      }, () => { note.textContent = 'Location not shared, so nothing is sorted by distance. Search by name, river or area instead.'; }, { timeout: 8000 });
    });
    document.addEventListener('click', e => { if (!el.contains(e.target)) { list.hidden = true; q.setAttribute('aria-expanded', 'false'); } });
    q.addEventListener('focus', () => { if (list.innerHTML) list.hidden = false; });
    return q;
  }

  // ---------- theme
  function isDark() {
    const t = document.documentElement.dataset.theme;
    return t ? t === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  }
  function setTheme(t) {
    document.documentElement.dataset.theme = t;
    try { localStorage.setItem('ssa-theme', t); } catch (e) {}
    themeLabel();
    window.dispatchEvent(new Event('ssa-theme'));
  }
  function themeLabel() {
    const b = document.getElementById('theme');
    if (b) b.setAttribute('aria-label', isDark() ? 'Switch to light appearance' : 'Switch to dark appearance');
  }

  window.A = { S, D, esc, css, key, RANK, markVar, textVar, meter, lvTag, kind, KINDS, ICON, ovStatus, ovGlyph, ovName, fmtDate, fmtDateS, wd, mm, isLake, photoUrl, geoLine, weekRank, bestDay, showTip, hideTip, find, searchBox, isDark, setTheme, themeLabel };
})();
