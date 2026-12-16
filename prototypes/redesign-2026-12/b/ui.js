/* Prototype B: the small parts every screen uses. */
(function () {
  const SS = window.SS, D = SS.D;
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  const key = l => SS.KEY(l);                     // low, moderate, high, very-high, none-upstream, unknown
  const today = p => SS.level(p, 0);
  const QUART = { low: 1, moderate: 2, high: 3, 'very high': 4 };

  // The level mark: a ring filled by quarters, so the level reads in greyscale; teal ring with a bar for
  // "nothing monitored upstream"; a dashed grey ring for no forecast. Its word always goes beside it.
  function sector(n) {
    if (n >= 4) return '<circle class="fill" cx="10" cy="10" r="6.2"/>';
    const a = n * Math.PI / 2, r = 6.2;
    const x = 10 + r * Math.sin(a), y = 10 - r * Math.cos(a);
    return `<path class="fill" d="M10 10V${10 - r}A${r} ${r} 0 ${n > 2 ? 1 : 0} 1 ${x.toFixed(2)} ${y.toFixed(2)}z"/>`;
  }
  function mark(l, size = 16) {
    const k = key(l);
    let inner = '';
    if (QUART[l]) inner = `<circle class="ring" cx="10" cy="10" r="8.6"/>` + sector(QUART[l]);
    else if (l === SS.NO_OVERFLOWS) inner = `<circle class="ring" cx="10" cy="10" r="8.6"/><path class="bar0" d="M5.5 10h9" stroke-width="2.2" stroke-linecap="round"/>`;
    else inner = `<circle class="ring" cx="10" cy="10" r="8.6" stroke-dasharray="3 2.4"/>`;
    return `<svg class="mk mk-${k}" viewBox="0 0 20 20" width="${size}" height="${size}" aria-hidden="true">${inner}</svg>`;
  }
  // The level in words with its mark. short: "High" under a heading that names risk; otherwise "High risk".
  function lv(l, opt = {}) {
    const word = opt.text || (opt.short ? SS.levelShort(l) : opt.compact ? (SS.isForecast(l) ? SS.levelWord(l) : l === SS.NO_OVERFLOWS ? 'Nothing monitored upstream' : 'No forecast') : SS.levelWord(l));
    return `<span class="lv lv-${key(l)}">${mark(l, opt.size || 16)}<span>${esc(word)}</span></span>`;
  }

  // Official advice against bathing wins over any level, in every list and card.
  const restricts = p => !!(p.official && p.official.restricts);
  const SHIELD = '<svg viewBox="0 0 11 11" width="15" height="15" aria-hidden="true"><path d="M5.5 1 9.5 2.6v3c0 2.4-1.8 4-4 4.6-2.2-.6-4-2.2-4-4.6v-3z" fill="currentColor"/></svg>';
  function lvOrAdvice(p, day, opt = {}) {
    if (restricts(p)) return `<span class="lv lv-advice">${SHIELD}<span>Advice against bathing</span></span>`;
    return lv(SS.level(p, day), opt);
  }

  // Kinds of information, each with its own glyph and word (BRIEF rule 4).
  const KINDS = {
    measured: ['Measured', '<rect x="1.5" y="1.5" width="8" height="8" fill="currentColor"/>'],
    live: ['Live monitor', '<circle cx="5.5" cy="5.5" r="2.6" fill="currentColor"/><circle cx="5.5" cy="5.5" r="4.6" fill="none" stroke="currentColor" stroke-width="1.1"/>'],
    modelled: ['Modelled estimate', '<circle cx="5.5" cy="5.5" r="4.4" fill="none" stroke="currentColor" stroke-width="1.3"/><path d="M5.5 1.1a4.4 4.4 0 0 1 0 8.8z" fill="currentColor"/>'],
    forecast: ['Forecast', '<path d="M1.5 1.5 9.5 5.5 1.5 9.5z" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/>'],
    history: ['Past levels', '<path d="M1 9.5h9M2.5 9V6M5.5 9V2.5M8.5 9V5" stroke="currentColor" stroke-width="1.4" fill="none"/>'],
    official: ['Official', '<path d="M5.5 1 9.5 2.6v3c0 2.4-1.8 4-4 4.6-2.2-.6-4-2.2-4-4.6v-3z" fill="currentColor"/>'],
    research: ['Experimental', '<path d="M3.8 1.2h3.4M4.5 1.2v3L1.6 9.4h7.8L6.5 4.2v-3" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round"/>'],
  };
  function kind(k, extra, label) {
    const [w, g] = KINDS[k];
    return `<span class="kind kind-${k}"><svg viewBox="0 0 11 11" aria-hidden="true">${g}</svg><b>${esc(label || w)}</b>${extra ? `<span>${esc(extra)}</span>` : ''}</span>`;
  }

  // ---- dates
  const F = SS.F;
  const dlong = iso => `${F.wd.format(SS.dateOf(iso))} ${F.dm.format(SS.dateOf(iso))}`;
  const dshort = iso => F.dms.format(SS.dateOf(iso));
  const dayName = (iso) => SS.dayWord(iso, true).replace(/^On /, '');
  const fmtStamp = s => { // "2026-12-15 21:18" (UTC) to "Tue 21:18"
    if (!s) return null;
    const d = new Date(s.replace(' ', 'T') + 'Z');
    const days = Math.round((SS.dateOf(SS.iso(d)) - SS.dateOf(SS.TODAY)) / 864e5);
    const when = days === 0 ? 'today' : days === -1 ? 'yesterday' : `${F.wds.format(d)} ${F.dms.format(d)}${d.getUTCFullYear() !== SS.ISSUED.getUTCFullYear() ? ' ' + d.getUTCFullYear() : ''}`;
    return { d, text: `${when} ${SS.clock(d)}`, days };
  };

  function issuedHTML(extra = '') {
    const stale = SS.isStale();
    return `<p class="issued${stale ? ' stale-now' : ''}"><span class="fresh">${esc(SS.issuedLine())}${stale ? ': out of date' : ''}</span>${extra}</p>`;
  }

  // ---- thumbnails: the photo, muted while the risk is raised; or the place's own water, drawn
  function photoURL(p) { return p.photo ? `../../../guides/photos/${p.photo.file}` : null; }
  function raised(p, day = 0) { const l = SS.level(p, day); return l === 'high' || l === 'very high'; }
  function thumb(p, opt = {}) {
    const cls = `th${opt.cls ? ' ' + opt.cls : ''}${p.photo && raised(p, opt.day || 0) ? ' muted' : ''}`;
    if (p.photo) {
      return `<div class="${cls}"><img src="${photoURL(p)}" alt="${esc(opt.alt === false ? '' : p.photo.title)}" loading="lazy" decoding="async" width="${p.photo.w}" height="${p.photo.h}">${opt.credit ? `<span class="credit-over">${esc(p.photo.credit)}</span>` : ''}</div>`;
    }
    return `<div class="${cls} nophoto">${sketch(p, opt.ratio || 0.75)}</div>`;
  }

  // The drawn river: OS Open Rivers and Natural Earth lakes around the place, and its traced path where we have it.
  let GB = null;
  function geoIndex() {
    if (GB) return GB;
    const G = window.SS_GEO;
    const box = flat => { let x0 = 180, y0 = 90, x1 = -180, y1 = -90; for (let i = 0; i < flat.length; i += 2) { const x = flat[i], y = flat[i + 1]; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; } return [x0, y0, x1, y1]; };
    GB = {};
    for (const k of ['r1', 'r2', 'r3', 'lakes', 'land']) GB[k] = G[k].map(f => ({ f, b: box(f) }));
    return GB;
  }
  const sketchCache = new Map();
  function sketch(p, ratio = 0.75) {
    const ck = p.id + ratio;
    if (sketchCache.has(ck)) return sketchCache.get(ck);
    const I = geoIndex();
    const W = 100, H = Math.round(100 * ratio);
    const k = Math.cos(p.lat * Math.PI / 180);
    const spanLon = 0.22, spanLat = spanLon * k * ratio;
    const x0 = p.lon - spanLon / 2, x1 = p.lon + spanLon / 2, y0 = p.lat - spanLat / 2, y1 = p.lat + spanLat / 2;
    const px = lon => ((lon - x0) / (x1 - x0) * W).toFixed(1), py = lat => ((y1 - lat) / (y1 - y0) * H).toFixed(1);
    const hits = (b) => !(b[2] < x0 || b[0] > x1 || b[3] < y0 || b[1] > y1);
    const d = arr => arr.filter(g => hits(g.b)).map(g => { let s = ''; for (let i = 0; i < g.f.length; i += 2) s += (i ? 'L' : 'M') + px(g.f[i]) + ' ' + py(g.f[i + 1]); return s; }).join('');
    let svg = `<svg class="sketch" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><rect class="land" width="${W}" height="${H}"/>`;
    for (let gx = 12.5; gx < W; gx += 12.5) svg += `<path class="grid" d="M${gx} 0V${H}"/>`;
    for (let gy = 12.5; gy < H; gy += 12.5) svg += `<path class="grid" d="M0 ${gy}H${W}"/>`;
    const lakes = d(I.lakes); if (lakes) svg += `<path class="lake" d="${lakes}z"/>`;
    const r3 = d(I.r3), r2 = d(I.r2), r1 = d(I.r1);
    if (r3) svg += `<path class="riv" stroke-width=".5" d="${r3}"/>`;
    if (r2) svg += `<path class="riv" stroke-width=".9" d="${r2}"/>`;
    if (r1) svg += `<path class="riv" stroke-width="1.5" d="${r1}"/>`;
    const tp = D.paths[p.id];
    if (tp) svg += `<path class="path" d="${tp.map(f => { let s = ''; for (let i = 0; i < f.length; i += 2) s += (i ? 'L' : 'M') + px(f[i]) + ' ' + py(f[i + 1]); return s; }).join('')}"/>`;
    svg += `<circle class="here-ring" cx="50" cy="${H / 2}" r="4.2"/><circle class="here" cx="50" cy="${H / 2}" r="1.9"/></svg>`;
    sketchCache.set(ck, svg);
    return svg;
  }

  // Overflow names: model.js's plainName, and for a company name with no slash (United Utilities' "NEAR SAWREY
  // WwTW", "Hawkshead Pumping Station (Site ID HWKSH) (LAK0107)") the same rule applied to the words themselves.
  function ovName(n) {
    if (!n || n.includes('/')) return SS.plainName(n);
    const clean = n.replace(/\(.*?\)/g, '').trim();
    const m = clean.match(/^(.*?)\s*\b(WwTW|WWTW|STW|WTW|Waste Water Treatment Works|Wastewater Treatment Works|Sewage Treatment Works|Pumping Station|PS|SPS|CSO)\b/i);
    if (!m || !m[1]) return SS.plainName(n);
    const place = m[1].toLowerCase().replace(/\b\w/g, c => c.toUpperCase()).trim();
    const k = /pump|^s?ps$/i.test(m[2]) ? 'pumping station overflow' : /cso/i.test(m[2]) ? 'storm overflow' : 'sewage works overflow';
    return `${place} ${k}`;
  }

  // ---- where a place is
  const placeMeta = p => [p.kind === 'lake' ? 'Lake' : (p.river || 'River'), p.area].filter(Boolean).join(' · ');
  const href = p => `#/place/${p.id}`;

  // Real towns, for "near a town" (coordinates of the town centre).
  const TOWNS = [
    ['Ambleside', 54.433, -2.962], ['Bath', 51.381, -2.359], ['Birmingham', 52.481, -1.9], ['Bristol', 51.454, -2.588],
    ['Cambridge', 52.205, 0.119], ['Cardiff', 51.481, -3.179], ['Carlisle', 54.892, -2.932], ['Durham', 54.776, -1.575],
    ['Edinburgh', 55.953, -3.189], ['Exeter', 50.718, -3.534], ['Glasgow', 55.861, -4.251], ['Guildford', 51.236, -0.57],
    ['Harrogate', 53.992, -1.541], ['Hereford', 52.056, -2.716], ['Inverness', 57.478, -4.224], ['Keswick', 54.6, -3.134],
    ['Kendal', 54.327, -2.746], ['Lancaster', 54.047, -2.801], ['Leeds', 53.801, -1.549], ['London', 51.507, -0.128],
    ['Manchester', 53.481, -2.242], ['Newcastle', 54.978, -1.618], ['Norwich', 52.63, 1.297], ['Oxford', 51.752, -1.258],
    ['Plymouth', 50.375, -4.143], ['Reading', 51.454, -0.978], ['Sheffield', 53.381, -1.47], ['Skipton', 53.962, -2.017],
    ['Stirling', 56.117, -3.937], ['York', 53.96, -1.082],
  ].map(([name, lat, lon]) => ({ name, lat, lon }));

  // ---- search over the places by name, river and area
  function norm(s) { return String(s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[’']/g, ''); }
  const INDEX = SS.places.map(p => ({ p, hay: norm([p.name, p.river, p.area, p.kind === 'lake' ? 'lake' : 'river', p.source === 'designated' ? 'bathing water designated' : ''].join(' ')) }));
  function find(q) {
    const t = norm(q).trim().split(/\s+/).filter(Boolean);
    if (!t.length) return { places: [], areas: [] };
    const scored = [];
    for (const it of INDEX) {
      if (!t.every(w => it.hay.includes(w))) continue;
      const n = norm(it.p.name);
      const s = (n.startsWith(t[0]) ? 0 : n.includes(t[0]) ? 1 : norm(it.p.river).includes(t[0]) ? 2 : 3) + SS.rankOf(it.p, 0) / 20;
      scored.push([s, it.p]);
    }
    scored.sort((a, b) => a[0] - b[0]);
    const areas = [...new Set(SS.places.map(p => p.area))].filter(a => t.every(w => norm(a).includes(w)));
    return { places: scored.slice(0, 8).map(x => x[1]), areas };
  }
  let searchN = 0;
  function search(host, opt = {}) {
    const id = 'sr' + (++searchN);
    host.innerHTML = `<div class="search${opt.big ? ' big' : ''}" role="search">
      <label class="vh" for="${id}-in">Search 142 places by name, river or area</label>
      <div class="search-field"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5"/></svg>
      <input id="${id}-in" type="search" autocomplete="off" spellcheck="false" placeholder="${esc(opt.placeholder || 'Search a place, river or area')}"
        role="combobox" aria-expanded="false" aria-controls="${id}-list" aria-autocomplete="list"></div>
      <ul class="results" id="${id}-list" role="listbox" hidden></ul></div>`;
    const input = $('input', host), list = $('ul', host);
    let items = [], sel = -1;
    const close = () => { list.hidden = !opt.inline || !input.value; if (!opt.inline) list.hidden = true; input.setAttribute('aria-expanded', 'false'); sel = -1; };
    function render() {
      const q = input.value;
      if (!q.trim()) { list.innerHTML = ''; list.hidden = true; input.setAttribute('aria-expanded', 'false'); items = []; return; }
      const r = find(q);
      items = [...r.areas.map(a => ({ area: a })), ...r.places.map(p => ({ p }))];
      let html = '';
      if (!items.length) html = `<li class="empty" role="option" aria-disabled="true">No place matches “${esc(q)}”. Try a river, such as Wharfe, or an area, such as Yorkshire.</li>`;
      if (r.areas.length) html += `<li class="group" role="presentation">Areas</li>` + r.areas.map((a, i) => `<li role="option" id="${id}-o${i}" data-i="${i}"><span class="th area-ic"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6.5 8.5 4l7 2.5L21 4v13.5L15.5 20l-7-2.5L3 20z"/></svg></span><span><span class="t">${esc(a)}</span><span class="s">${SS.places.filter(p => p.area === a).length} places · show on the map</span></span><span></span></li>`).join('');
      if (r.places.length) html += (r.areas.length ? `<li class="group" role="presentation">Places</li>` : '') + r.places.map((p, j) => { const i = j + r.areas.length; return `<li role="option" id="${id}-o${i}" data-i="${i}">${thumb(p, { alt: false })}<span><span class="t">${esc(p.name)}</span><span class="s">${esc(placeMeta(p))}</span></span>${lvOrAdvice(p, 0, { compact: true, size: 14 })}</li>`; }).join('');
      list.innerHTML = html; list.hidden = false; input.setAttribute('aria-expanded', 'true'); sel = -1;
    }
    function go(i) {
      const it = items[i]; if (!it) return;
      input.value = ''; render();
      if (opt.onDone) opt.onDone();
      if (it.area) location.hash = `#/map?area=${encodeURIComponent(it.area)}`; else location.hash = href(it.p);
    }
    function mark_(i) {
      sel = i;
      $$('li[role="option"]', list).forEach(li => li.setAttribute('aria-selected', String(+li.dataset.i === i)));
      const li = $(`#${id}-o${i}`); if (li) { input.setAttribute('aria-activedescendant', li.id); li.scrollIntoView({ block: 'nearest' }); }
    }
    input.addEventListener('input', render);
    input.addEventListener('keydown', e => {
      if (e.key === 'ArrowDown') { mark_(Math.min(items.length - 1, sel + 1)); e.preventDefault(); }
      else if (e.key === 'ArrowUp') { mark_(Math.max(0, sel - 1)); e.preventDefault(); }
      else if (e.key === 'Enter') { go(sel >= 0 ? sel : 0); e.preventDefault(); }
      else if (e.key === 'Escape') { input.value = ''; render(); }
    });
    list.addEventListener('mousedown', e => { const li = e.target.closest('li[data-i]'); if (li) { e.preventDefault(); go(+li.dataset.i); } });
    if (!opt.inline) input.addEventListener('blur', () => setTimeout(close, 120));
    return input;
  }

  // ---- a rail of cards: swipe on a phone, arrow buttons and the keyboard elsewhere
  function rail(id, cards, label) {
    return `<div class="rail-wrap"><div class="rail" id="${id}" tabindex="0" role="region" aria-label="${esc(label)}">${cards}</div></div>`;
  }
  function railCtl(id) {
    return `<div class="rail-ctl" data-rail="${id}"><button type="button" data-d="-1" aria-label="Scroll back"><svg viewBox="0 0 20 20"><path d="M12.5 4 6.5 10l6 6"/></svg></button><button type="button" data-d="1" aria-label="Scroll on"><svg viewBox="0 0 20 20"><path d="M7.5 4l6 6-6 6"/></svg></button></div>`;
  }
  function wireRails(root) {
    $$('.rail-ctl', root).forEach(c => {
      const r = document.getElementById(c.dataset.rail); if (!r) return;
      const [b0, b1] = $$('button', c);
      const upd = () => { b0.disabled = r.scrollLeft < 4; b1.disabled = r.scrollLeft + r.clientWidth > r.scrollWidth - 4; };
      c.addEventListener('click', e => { const b = e.target.closest('button'); if (b) r.scrollBy({ left: +b.dataset.d * r.clientWidth * 0.85, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); });
      r.addEventListener('scroll', upd, { passive: true }); upd();
    });
  }

  // A place card: the level reads first, the photo after it, muted while the risk is raised.
  function card(p, opt = {}) {
    const day = opt.day || 0;
    const l = SS.level(p, day);
    const when = opt.when || (day === 0 ? 'Today' : SS.dayShort(SS.dates[day]));
    return `<a class="pcard" href="${href(p)}">
      <div class="pc-level">${lvOrAdvice(p, day, { size: 18 })}<span class="when">${esc(when)}</span></div>
      ${thumb(p, { day, credit: true, alt: false })}
      <div class="pc-body"><span class="pc-name">${esc(p.name)}</span><span class="pc-meta">${esc(opt.meta || placeMeta(p))}</span>${opt.strip ? strip5(p) : ''}</div></a>`;
  }
  function strip5(p) {
    if (!p.days || !p.days.length) return `<div class="pc-meta" style="margin-top:6px">${esc(SS.NO_FORECAST)}</div>`;
    return `<div class="strip5" aria-label="Next five days">${SS.dates.map((d, i) => `<span>${mark(SS.level(p, i), 14)}<span>${esc(SS.dayShort(d))}</span><span class="vh">${esc(SS.levelWord(SS.level(p, i)))}</span></span>`).join('')}</div>`;
  }
  function row(p, opt = {}) {
    const day = opt.day || 0;
    return `<a class="prow${opt.cls ? ' ' + opt.cls : ''}" href="${href(p)}" data-id="${p.id}">${thumb(p, { day, alt: false })}<span><span class="n">${esc(p.name)}</span><br><span class="m">${esc(opt.meta || placeMeta(p))}</span></span><span class="r">${lvOrAdvice(p, day, { short: !!opt.short, compact: true, size: 15 })}${opt.right ? `<span class="m">${esc(opt.right)}</span>` : ''}</span></a>`;
  }

  // Colours for the canvas, read from the page so dark mode follows.
  function cssv(n) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); }
  function levelColours() {
    return { low: cssv('--low'), moderate: cssv('--mod'), high: cssv('--high'), 'very high': cssv('--vhigh'), [SS.NO_OVERFLOWS]: cssv('--none'), null: cssv('--unk') };
  }
  function isDark() { const t = document.documentElement.dataset.theme; return t ? t === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches; }

  // The map's look: warm land, slate sea, lake water; places as level marks, with the word at closer zooms.
  function mapStyle(opt = {}) {
    const dark = isDark(), C = levelColours();
    const ink = cssv('--ink'), paper = cssv('--paper'), raise = cssv('--raise');
    const st = dark
      ? { sea: '#0a1317', land: '#17242a', landEdge: '#2a3b42', lake: '#1f4552', lakeEdge: '#2c5866', river: ['#4c8fa8', '#3f7a90', '#35677a'] }
      : { sea: '#cfdadc', land: '#efe9dc', landEdge: '#c9c2b2', lake: '#a9c6cf', lakeEdge: '#8fb2bd', river: ['#5b93ab', '#7aa8bb', '#9bbdca'] };
    const font = w => `${w} 12px Archivo, sans-serif`;
    function drawMark(ctx, l, x, y, r, sel) {
      const c = C[l] || C.null;
      ctx.lineWidth = sel ? 3 : 2;
      ctx.beginPath(); ctx.arc(x, y, r + 1.5, 0, 7); ctx.fillStyle = raise; ctx.fill();
      ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.strokeStyle = c;
      if (!QUART[l] && l !== SS.NO_OVERFLOWS) ctx.setLineDash([3, 2.5]);
      ctx.stroke(); ctx.setLineDash([]);
      const q = QUART[l];
      if (q) { ctx.beginPath(); ctx.moveTo(x, y); ctx.arc(x, y, r - 2.2, -Math.PI / 2, -Math.PI / 2 + q * Math.PI / 2); ctx.closePath(); ctx.fillStyle = c; ctx.fill(); }
      else if (l === SS.NO_OVERFLOWS) { ctx.beginPath(); ctx.moveTo(x - r * 0.55, y); ctx.lineTo(x + r * 0.55, y); ctx.lineWidth = 2.4; ctx.strokeStyle = c; ctx.stroke(); }
      if (sel) { ctx.beginPath(); ctx.arc(x, y, r + 5, 0, 7); ctx.lineWidth = 2; ctx.strokeStyle = ink; ctx.stroke(); }
    }
    function label(ctx, text, x, y, weight, color) {
      ctx.font = font(weight); ctx.textBaseline = 'middle';
      ctx.lineWidth = 3.5; ctx.strokeStyle = paper; ctx.lineJoin = 'round'; ctx.strokeText(text, x, y);
      ctx.fillStyle = color; ctx.fillText(text, x, y);
    }
    return Object.assign(st, {
      showR2: 7.0, showR3: 8.6, clusterUntil: opt.clusterUntil || 7.2, clusterPx: opt.clusterPx || 44,
      overflow: { 1: C['very high'], 2: C.moderate, 3: dark ? '#5d676b' : '#a6adb0', 0: dark ? '#46545a' : '#8d989c' },
      pathColor: cssv('--teal'), pathWidth: 4,
      drawPlace(ctx, p, x, y, s, sel, hov) {
        const l = SS.level(p, s.day);
        const r = s.z > 8 ? 8 : 7;
        if (p.official && p.official.restricts) { ctx.save(); ctx.beginPath(); ctx.rect(x - r - 4, y - r - 4, 2 * r + 8, 2 * r + 8); ctx.fillStyle = C['very high']; ctx.fill(); ctx.restore(); }
        drawMark(ctx, l, x, y, sel || hov ? r + 1.5 : r, sel);
        if (opt.noLabels) return;
        if (s.z >= 8.2 || sel || hov) {
          const word = p.official && p.official.restricts ? 'Advice against bathing' : SS.levelShort(l);
          const name = s.z >= 9.3 || sel || hov ? p.name : null;
          const off = r + (sel ? 11 : 7);
          label(ctx, name || word, x + off, y - (name ? 7 : 0), 650, ink);
          if (name) label(ctx, word, x + off, y + 8, 600, cssv('--' + ({ low: 'low', moderate: 'mod', high: 'high', 'very high': 'vhigh', [SS.NO_OVERFLOWS]: 'none' }[l] || 'unk') + '-w'));
        }
      },
      drawCluster(ctx, ps, x, y, s) {
        const r = 11 + Math.min(9, Math.sqrt(ps.length) * 2.2);
        ctx.beginPath(); ctx.arc(x, y, r + 2, 0, 7); ctx.fillStyle = raise; ctx.fill();
        // a ring split by level, in the order of risk, so the cluster says what is in it
        const order = ['low', 'moderate', 'high', 'very high', SS.NO_OVERFLOWS, null];
        let a = -Math.PI / 2;
        for (const k of order) {
          const n = ps.filter(p => (SS.level(p, s.day) ?? null) === k || (k === null && !SS.isForecast(SS.level(p, s.day)) && SS.level(p, s.day) !== SS.NO_OVERFLOWS)).length;
          if (!n) continue;
          const b = a + n / ps.length * Math.PI * 2;
          ctx.beginPath(); ctx.arc(x, y, r - 2, a, b); ctx.lineWidth = 4.5; ctx.strokeStyle = C[k] || C.null; ctx.stroke();
          a = b;
        }
        ctx.font = font(720); ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillStyle = ink; ctx.fillText(String(ps.length), x, y + 0.5); ctx.textAlign = 'left';
      },
    }, opt.extra || {});
  }

  window.B = { esc, $, $$, key, today, mark, lv, kind, KINDS, dlong, dshort, dayName, fmtStamp, issuedHTML, photoURL, raised, thumb, sketch,
    placeMeta, href, ovName, restricts, lvOrAdvice, SHIELD, TOWNS, find, search, rail, railCtl, wireRails, card, strip5, row, cssv, levelColours, isDark, mapStyle, QUART };
})();
