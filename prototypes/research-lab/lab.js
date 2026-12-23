// Shared by the Research Lab exhibits: the drawn map of Great Britain and the dot-and-interval chart.
// Plain script; its one global is LAB. Each exhibit loads it before its own script.

const LAB = (() => {
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

  // ---------------------------------------------------------------- chart width: the note column, 280 to 520 px
  function noteW() { const n = document.querySelector('.fnote'); return Math.max(280, Math.min(520, Math.round(n ? n.clientWidth : 520))); }

  // ---------------------------------------------------------------- dot-and-interval rows
  // items: [{label, v, ci?: [lo, hi], c?: colour, strong?: bool}]; opts: {max, min = 0, fmt, ref: {v, label}}.
  // A faint track from min to max, a dot at the value, whiskers for an interval, the value written beside it.
  function dots(items, opts = {}) {
    const W = noteW(), narrow = W < 440, row = narrow ? 40 : 30, top = 6, H = items.length * row + top + (opts.ref ? 16 : 4);
    const pl = narrow ? 0 : 176, pr = 64, min = opts.min ?? 0, max = opts.max ?? 1, fmt = opts.fmt || (v => String(v));
    const x = v => pl + (Math.max(min, Math.min(max, v)) - min) / (max - min) * (W - pl - pr);
    let g = '';
    items.forEach((it, i) => {
      const y0 = top + i * row + (narrow ? 16 : 0), cy = y0 + 9, col = it.c || 'var(--rule)';
      g += `<text x="0" y="${narrow ? y0 - 3 : cy + 4}" style="${it.strong ? 'fill:var(--ink);font-weight:600' : ''}">${esc(it.label)}</text>`;
      g += `<line x1="${x(min)}" x2="${x(max)}" y1="${cy}" y2="${cy}" stroke="var(--hair)"/>`;
      if (it.ci) g += `<line x1="${x(it.ci[0])}" x2="${x(it.ci[1])}" y1="${cy}" y2="${cy}" stroke="${col}" stroke-width="2.5" stroke-linecap="round" opacity=".55"/>`;
      g += `<circle cx="${x(it.v)}" cy="${cy}" r="${it.strong ? 6 : 5}" fill="${col}" stroke="var(--paper)" stroke-width="1.5"/>`;
      g += `<text x="${x(Math.max(it.v, it.ci ? it.ci[1] : it.v)) + 10}" y="${cy + 4}" style="fill:var(--ink);font-family:var(--font-mono);font-size:11px">${fmt(it.v)}</text>`;
    });
    if (opts.ref) g += `<line x1="${x(opts.ref.v)}" x2="${x(opts.ref.v)}" y1="2" y2="${H - 14}" stroke="var(--pick)" stroke-dasharray="3 3"/><text x="${x(opts.ref.v)}" y="${H - 2}" text-anchor="middle" style="fill:var(--pick)">${esc(opts.ref.label)}</text>`;
    return `<svg viewBox="0 0 ${W} ${H}" style="max-width:${W}px">${g}</svg>`;
  }

  // ---------------------------------------------------------------- the drawn map
  // England's and its neighbours' outlines from assets/britain.json (ONS, OGL), an equirectangular projection scaled
  // at 53.5°N, and a scale bar on a map that is not a cover. points: [{id, lat, lon, kind: 'pilot'|'hist'|'small', name}].
  let OUTLINE = null;
  const BOX = { w: -6.4, e: 2.0, s: 49.85, n: 55.95 }, K = Math.cos(53.5 * Math.PI / 180);
  async function loadOutline(base) {
    if (!OUTLINE) OUTLINE = await fetch(base + 'assets/britain.json').then(r => r.json());
    return OUTLINE;
  }
  // box: {w, e, s, n} to zoom (default England and Wales); maxH caps the height, widening the box to keep the scale true.
  function project(W, box = BOX, maxH = Infinity) {
    let b = { ...box };
    const k = Math.cos((b.s + b.n) / 2 * Math.PI / 180);
    let sx = W / ((b.e - b.w) * k), H = Math.round((b.n - b.s) * sx);
    if (H > maxH) {   // too tall: keep the height, widen west and east
      sx = maxH / (b.n - b.s); H = maxH;
      const half = W / sx / k / 2, mid = (b.w + b.e) / 2;
      b = { ...b, w: mid - half, e: mid + half };
    }
    return { H, b, k, x: lon => (lon - b.w) * k * sx, y: lat => (b.n - lat) * sx, sx };
  }
  const KMS = [0.5, 1, 2, 5, 10, 20, 50, 100];
  function ringPath(ring, p) {
    let d = '', last = '';
    for (const [lon, lat] of ring) {
      const pt = `${p.x(lon).toFixed(1)},${p.y(lat).toFixed(1)}`;
      if (pt !== last) { d += (d ? 'L' : 'M') + pt; last = pt; }
    }
    return d + 'Z';
  }
  function drawMap(el, points, opts = {}) {
    const W = Math.max(260, Math.round(el.clientWidth || 400)), p = project(W, opts.box || BOX, opts.maxH), H = p.H, b = p.b;
    let g = `<rect width="${W}" height="${H}" fill="var(--sea)"/>`;
    for (const [name, rings] of Object.entries(OUTLINE.countries)) {
      g += `<path d="${rings.map(r => ringPath(r, p)).join('')}" class="land ${name === 'England' ? 'eng' : 'other'}"/>`;
    }
    // lines on the land: [{coords: [[lon, lat], ...], cls}]
    for (const ln of opts.lines || []) g += `<path d="${ringPath(ln.coords, p).slice(0, -1)}" class="ln ${ln.cls || ''}"${ln.id ? ` data-line="${ln.id}"` : ''}/>`;
    // A scale bar on a map a reader works with; none on a cover or an opening's map of England (8 December 2026), and no
    // graticule or north arrow on any: on these maps they said nothing a reader used.
    if (!opts.inert) {
      const km = KMS.find(v => v / 111.32 * p.sx >= W * 0.12) || 100, kmPx = km / 111.32 * p.sx;
      g += `<g class="scalebar" transform="translate(${W - kmPx - 14},${H - 16})"><line x1="0" x2="${kmPx}" y1="0" y2="0" stroke="var(--muted)" stroke-width="1.5"/><line x1="0" x2="0" y1="-4" y2="0" stroke="var(--muted)" stroke-width="1.5"/><line x1="${kmPx}" x2="${kmPx}" y1="-4" y2="0" stroke="var(--muted)" stroke-width="1.5"/><text x="${kmPx / 2}" y="-7" text-anchor="middle" class="gl">${km} km</text></g>`;
    }
    const order = [...points].sort((a, b) => (a.id === opts.selected) - (b.id === opts.selected) || (a.kind === 'pilot') - (b.kind === 'pilot'));
    for (const pt of order) {
      const cx = p.x(pt.lon), cy = p.y(pt.lat), on = pt.id === opts.selected;
      const mark = pt.mark ? pt.mark : pt.kind === 'pilot' ? `<circle r="5" class="pt-pilot"/>` : pt.kind === 'small' ? `<circle r="3.5" class="pt-small"/>` : `<circle r="3.5" class="pt-hist"/>`;
      g += opts.inert   // a cover inside a link: drawn, never a control of its own
        ? `<g transform="translate(${cx.toFixed(1)},${cy.toFixed(1)})">${mark}</g>`
        : `<g class="pt${on ? ' on' : ''}" transform="translate(${cx.toFixed(1)},${cy.toFixed(1)})" data-id="${pt.id}" tabindex="0" role="button" aria-label="${esc(pt.name)}"><title>${esc(pt.name)}</title>${on ? '<circle r="10" class="pt-ring"/>' : ''}${mark}<circle r="12.5" fill="transparent"/></g>`;   // a 25 px target: 22 was under the 24 px minimum on a phone (5 Nov 2026)
    }
    const sel = points.find(pt => pt.id === opts.selected);
    if (sel) {
      // beside the mark where it fits (about 7 px a character), else centred below it, kept inside the map
      const cx = p.x(sel.lon), cy = p.y(sel.lat), text = opts.label || sel.name, tw = text.length * 7;
      let x, y = cy + 4, anchor;
      if (cx + 16 + tw <= W - 4) { x = cx + 16; anchor = 'start'; }
      else if (cx - 16 - tw >= 4) { x = cx - 16; anchor = 'end'; }
      else { x = Math.min(W - 4 - tw / 2, Math.max(4 + tw / 2, cx)); y = cy + (cy > H - 40 ? -16 : 24); anchor = 'middle'; }
      g += `<text x="${x}" y="${y}" text-anchor="${anchor}" class="pt-label">${esc(text)}</text>`;
    }
    el.innerHTML = opts.inert
      ? `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" aria-hidden="true" focusable="false">${g}</svg>`
      : `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="group" aria-label="${esc(opts.aria || 'Map of the sites')}">${g}</svg>`;
    el.querySelectorAll('.pt').forEach(n => {
      n.onclick = () => opts.onPick && opts.onPick(n.dataset.id);
      if (opts.onHover) { n.onmouseenter = () => opts.onHover(n.dataset.id); n.onmouseleave = () => opts.onHover(null); }
      n.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); opts.onPick && opts.onPick(n.dataset.id); } };
    });
  }

  // ---------------------------------------------------------------- "Data as of"
  // The element with data-asof names the parts this page draws on (the folded line gives a part's outcomes end date
  // beside the date it was made, so an export made in November of samples to September is never read as November's); refresh.json (build_site.write_lab_refresh) says
  // when each was made and how it is refreshed. Folded: the dates in one line, how each part is refreshed and when the
  // page was built inside. A part older than its refresh should leave it is said outside the fold, never hidden. Only
  // a site build writes refresh.json: run from the repository there is none, and nothing is shown.
  const day = d => new Date(d.slice(0, 10) + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
  async function asOf() {
    const el = document.querySelector('[data-asof]');
    if (!el) return;
    let doc;
    try { const r = await fetch((el.dataset.base || '') + 'refresh.json'); if (!r.ok) return; doc = await r.json(); } catch { return; }
    const items = el.dataset.asof.split(',').map(k => doc.parts[k]).filter(Boolean);
    if (!items.length) return;
    const age = p => (Date.now() - Date.parse(p.as_of.slice(0, 10) + 'T00:00:00Z')) / 864e5;
    const old = items.filter(p => p.stale_days && age(p) > p.stale_days);
    const built = doc.built ? new Date(doc.built).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/London' }) : '';
    const det = document.createElement('details');
    det.className = 'asof';
    det.innerHTML = `<summary><b>Data as of</b> ${items.map(p => `${esc(p.short || p.label)} ${day(p.as_of)}${p.outcomes_to ? `, outcomes to ${day(p.outcomes_to)}` : ''}`).join(' · ')}</summary>`
      + `<dl>${items.map(p => `<dt>${esc(p.label)}</dt><dd>${day(p.as_of)}${p.outcomes_to ? `, outcomes to ${day(p.outcomes_to)}` : ''}; ${esc(p.refresh)}${p.stale_days ? `, called old after ${p.stale_days} days` : ''}</dd>`).join('')}</dl>`
      + (built ? `<p>This page was built ${built} (UK time). The dates above are when each part's data was made, not this page.</p>` : '');
    el.replaceWith(det);
    if (old.length) det.insertAdjacentHTML('beforebegin', `<p class="stale" role="status"><b>Older than its refresh should leave it:</b> ${old.map(p => `${esc(p.label)}, ${Math.floor(age(p))} days`).join('; ')}.</p>`);
  }
  asOf();

  // ---------------------------------------------------------------- the opening's answer
  // A sentence or two that answers the question; the figures behind it folded under it, one tap away.
  function answer(el, say, more, label = 'The figures behind it') {
    el.innerHTML = `<p class="say">${say}</p>` + (more ? `<details><summary>${label}</summary><p>${more}</p></details>` : '');
    ready();
  }
  // The opening is written: show what lab.css held back under it (lab-ready), now that it no longer moves.
  function ready() { document.body.classList.add('lab-ready'); }

  // A file that would not load: said in the opening, in place of the answer, never a blank page. From the repository the
  // usual cause is a server started in the wrong folder (README.md beside this page).
  function failed(el, err) {
    el.innerHTML = `<p class="say">This page's data could not be loaded${err && err.message ? ` (${esc(err.message)})` : ''}.</p><p>Reload the page to try again. The parts below that need it stay empty.</p>`;
    ready();
  }

  // The site's root, from the header's brand link: relative in a site build, the live site from the repository.
  const site = () => (document.querySelector('.top .brand') || {}).href || 'https://swimsignal.co.uk/';
  const spotURL = id => new URL(`spot/${encodeURIComponent(id)}/`, site()).href;

  // ---------------------------------------------------------------- the places an exhibit holds
  // places.json (build_site.write_lab_places, a site build only): every listed place each exhibit holds. On an exhibit,
  // "Places in this exhibit" before the pager: the count, then each place linked to its forecast and to the exhibit
  // opened on it. Run from the repository there is no file, and nothing is shown. The Lab's root is the crumb's link.
  let PLACES = null;
  const labRoot = () => { const c = document.querySelector('.crumb a'); return c ? c.href : new URL('./', location.href).href; };
  async function placesDoc(root = labRoot()) {
    if (PLACES) return PLACES;
    try { const r = await fetch(new URL('places.json', root)); if (r.ok) PLACES = await r.json(); } catch { /* no file: nothing shown */ }
    return PLACES;
  }
  async function places() {
    const pager = document.querySelector('nav.pager'), crumb = document.querySelector('.crumb a');
    if (!pager || !crumb) return;
    const root = labRoot(), folder = location.href.slice(root.length).split(/[/#?]/)[0];
    const doc = await placesDoc(root), rows = doc && doc.exhibits && doc.exhibits[folder];
    if (!rows || !rows.length) return;
    const sec = document.createElement('section');
    sec.className = 'places-in';
    sec.setAttribute('aria-labelledby', 'places-in-h');
    sec.innerHTML = `<h2 id="places-in-h">${rows.length} ${rows.length === 1 ? 'place' : 'places'} on this page</h2>`
      + `<p class="meta">Each name opens that place's forecast for today. "Here" shows what this page has on it.</p>`
      + `<ul>${rows.map(([id, name, href]) => `<li><a href="${esc(spotURL(id))}">${esc(name)}</a>${href.includes('#') ? ` <a class="here" href="${esc(new URL(href, root).href)}" aria-label="${esc(name)} on this page">Here</a>` : ''}</li>`).join('')}</ul>`;
    pager.before(sec);
    // a link to this page with another place's hash: the exhibit reads its hash once, so load it afresh
    sec.addEventListener('click', e => { const a = e.target.closest('a.here'); if (a) { e.preventDefault(); location.href = a.href; location.reload(); } });
  }
  places();

  // ---------------------------------------------------------------- opened from a place's page (22 December 2026)
  // A reader who followed a link about their own spot met its name 1,500 to 3,500 px down a phone's page. Now the way
  // back to it is over the title, then the question about it, its answer and what that answer cannot say, then the
  // sections about it. What the page says of every spot follows, under its own heading. Only when the address names a
  // place the page holds. `sections`: ids, in order; none, and only the way back and the name are added.
  const NUMBER = ['None', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine'];
  const words = n => NUMBER[n] || String(n);
  function atPlace({ id, name, title, say, limit, sections = [] }) {
    const front = document.querySelector('.front'), h1 = front && front.querySelector('h1'), main = document.querySelector('main'), crumb = document.querySelector('.crumb .wrap');
    if (!h1 || !main || document.body.classList.contains('at-place')) return;
    document.body.classList.add('at-place');
    if (id && crumb) crumb.insertAdjacentHTML('afterbegin', `<a class="to-spot" href="${esc(spotURL(id))}">${crumb.querySelector('svg').outerHTML}${esc(name)}</a>`);
    h1.insertAdjacentHTML('beforebegin', `<p class="at-name">${esc(name)}</p>`);
    if (!sections.length) return;
    const general = h1.textContent;
    h1.textContent = title;
    const rest = document.createElement('section');
    rest.className = 'sec every'; rest.setAttribute('aria-labelledby', 'every-h');
    rest.innerHTML = `<div class="wrap"><h2 id="every-h">Across every spot: ${esc(general.charAt(0).toLowerCase() + general.slice(1))}</h2><div class="front every-in"></div></div>`;
    const box = rest.querySelector('.every-in'), col = h1.parentElement;
    for (const el of [...col.children]) if (el !== h1 && !el.classList.contains('at-name')) box.append(el);
    for (const el of [...col.parentElement.children]) if (el !== col) box.append(el);
    h1.insertAdjacentHTML('afterend', `<p class="at-say">${esc(say)}</p>${limit ? `<p class="at-limit">${esc(limit)}</p>` : ''}`);
    main.prepend(...sections.map(k => document.getElementById(k)).filter(Boolean), rest);
    // Another place chosen on the page: opened afresh, so the title never speaks of one place over another's figures.
    const held = () => { const h = new URLSearchParams(location.hash.slice(1)); return ['spot', 'bw', 'lake'].map(k => h.get(k)).join('|'); }, was = held();
    for (const ev of ['change', 'click']) document.addEventListener(ev, () => setTimeout(() => { if (held() !== was) location.reload(); }, 0));
  }

  return { atPlace, words, esc, day, noteW, dots, loadOutline, drawMap, answer, failed, spotURL, placesDoc, credit: () => OUTLINE && OUTLINE.credit };
})();
