// Research Lab exhibit 11, a storm on the Wharfe: a replay of 12 to 19 December 2026, hour by hour. Every figure is
// read from storm_wharfe_2026_12.v1.json (scripts/make_storm_replay.py); the opening and the guided steps are the
// file's own `answer` and `tour`, whose numbers the script computes. Nothing is simulated and nothing is live: the clock
// is always "Replay" with its date, and the forecast appears only once the replay reaches the hour it was made.
(() => {
  'use strict';
  const $ = id => document.getElementById(id), esc = LAB.esc;
  const NS = 'http://www.w3.org/2000/svg';
  const FILE = '../../../data/research/storm_wharfe_2026_12.v1.json';
  const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  // River shade: the gauge's level against its own lowest and highest in the week, light to dark (the site's teal).
  const LIGHT = [205, 226, 232], DARK = [9, 61, 74];
  const LABELLED = new Set(['L1907', 'F1906', 'F1902', 'F2002']);   // gauges always named on the map; the chosen one too
  const SHORT = { 'Netherside Hall': 'Netherside', 'Pool Bridge': 'Pool' };
  const MOVE = 0.05, BACK = 3;    // a gauge is rising or falling when its level moved 5 cm or more in the last 3 hours
  const SPEEDS = [1, 2, 4];
  // The layers, each with what kind of value it is and where it comes from (the file's own source lines).
  const LAYERS = [
    { id: 'levels', name: 'River levels', kind: 'measured, hourly', src: ['levels', 'rivers'],
      note: 'Each stretch takes the shade of the gauge below it, against that gauge\'s own lowest and highest this week. Stretches between gauges were not measured.' },
    { id: 'rain', name: 'Rain at gauges', kind: 'measured, hourly', src: ['levels'],
      note: 'Five rain gauges. A circle grows with the rain in the hour. A gauge with no reading is drawn hollow, never as dry.' },
    { id: 'estimate', name: 'Rain over the land', kind: 'estimate, weather model, to 6 pm 15 Dec', src: ['rain_model'],
      note: 'A weather model\'s rain in each 3 hours, as read for the river model on 15 December. Not radar and not a measurement.' },
    { id: 'overflows', name: 'Storm overflows', kind: 'as reported by the water company', src: ['overflows'],
      note: 'Start and end times the monitors reported. A monitor that was not reporting shows nothing, which does not mean it did not spill.' },
    { id: 'forecast', name: 'Forecast on the chart', kind: 'research model, made 6 pm 15 Dec', src: ['forecast'],
      note: 'Shown from the hour it was made. Tested on 21 months of past levels, this model did worse than assuming the river stays where it is.' },
  ];
  const ON = Object.fromEntries(LAYERS.map(l => [l.id, true]));
  let CG = { W: 1, pl: 0, pr: 0 }, SG = { W: 1, n: 1 };
  let D = null, T0 = 0, N = 0, I = 0, G = 0, STEP = -1, timer = null, SPEED = 0, RAIN = [], ORDER = [];
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  const at = i => new Date(T0 + i * 36e5);
  const clock = d => { const h = d.getUTCHours(); return h === 0 ? 'midnight' : h === 12 ? 'noon' : `${h % 12} ${h < 12 ? 'am' : 'pm'}`; };
  const when = i => { const d = at(i); return `${clock(d)}, ${DAYS[d.getUTCDay()]} ${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]} ${d.getUTCFullYear()}`; };
  const short = i => { const d = at(i); return `${clock(d)} ${DAYS[d.getUTCDay()].slice(0, 3)} ${d.getUTCDate()} Dec`; };
  const mix = f => `rgb(${LIGHT.map((a, k) => Math.round(a + (DARK[k] - a) * f)).join(',')})`;
  const el = (tag, attrs = {}, parent) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };
  const pts = p => { let s = ''; for (let k = 0; k < p.length; k += 2) s += `${p[k]},${p[k + 1]} `; return s; };
  const lastSeen = (arr, i, back = 3) => { for (let k = i; k >= Math.max(0, i - back); k--) if (arr[k] != null) return arr[k]; return null; };
  const range = arr => { const v = arr.filter(x => x != null); return [Math.min(...v), Math.max(...v)]; };
  const frac = (k, i) => { const v = lastSeen(D.gauges[k].level, i), [lo, hi] = M.lo[k]; return v == null ? null : (v - lo) / (hi - lo || 1); };
  // the change in the last 3 hours, or null when either end has no reading
  const moved = (k, i) => { const a = lastSeen(D.gauges[k].level, i), b = i >= BACK ? lastSeen(D.gauges[k].level, i - BACK) : null; return a == null || b == null ? null : a - b; };
  const focus = () => { if (STEP < 0) return null; const s = D.tour[STEP]; return Math.abs(I - s.h) <= 24 ? s.focus : null; };

  // ---------------------------------------------------------------- the map, drawn once; paintMap() only restyles it
  const M = {};
  function drawMap() {
    const { w, h } = D.frame;
    const svg = el('svg', { viewBox: `0 0 ${w} ${h}`, role: 'img', 'aria-label': 'The River Wharfe and its becks above Tadcaster, with river gauges, rain gauges and storm overflows' });
    el('polygon', { points: pts(D.outline), fill: 'var(--paper-2)', stroke: 'var(--rule)', 'stroke-width': 2 }, svg);
    const clip = el('clipPath', { id: 'st-clip' }, el('defs', {}, svg));
    el('polygon', { points: pts(D.outline) }, clip);
    // the weather model's rain estimate: squares inside the catchment, only up to its last hour
    M.est = el('g', { 'clip-path': 'url(#st-clip)' }, svg);
    const [cw, ch] = D.rain_estimate.cell;
    M.cells = D.rain_estimate.xy.map(([x, y]) => el('rect', { x: x - cw / 2, y: y - ch / 2, width: cw, height: ch, fill: 'var(--rain)', opacity: 0 }, M.est));
    // rivers, one group per gauge so a frame restyles ten groups, not 488 lines
    M.rivers = D.gauges.map(() => el('g', { fill: 'none', 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }, svg));
    const none = el('g', { fill: 'none', stroke: 'var(--rule)', 'stroke-linecap': 'round' }, svg);
    for (const l of D.links) el('polyline', { points: pts(l.p), 'stroke-width': (1.6 + 7 * l.w).toFixed(1) }, l.g == null ? none : M.rivers[l.g]);
    // towns, unless a gauge carries the name or sits close enough that the two labels would collide
    const gnames = new Set(D.gauges.map(g => g.name)), near = t => D.gauges.some(g => Math.hypot(g.xy[0] - t.xy[0], g.xy[1] - t.xy[1]) < 50);
    for (const t of D.towns) if (!gnames.has(t.name) && !near(t)) { const e = el('text', { x: t.xy[0], y: t.xy[1] - 14, class: 'gl', 'text-anchor': 'middle' }, svg); e.textContent = t.name; }
    M.ovg = el('g', {}, svg);
    M.ov = D.overflows.map(o => el('rect', { x: o.xy[0] - 6, y: o.xy[1] - 6, width: 12, height: 12 }, M.ovg));
    M.raing = el('g', {}, svg);
    M.rain = D.rain_gauges.map(g => el('circle', { cx: g.xy[0], cy: g.xy[1], r: 8 }, M.raing));
    M.gauge = D.gauges.map((g, k) => {
      const a = el('g', { class: 'gauge', tabindex: 0, role: 'button', 'aria-label': `${g.name} gauge: show on the chart` }, svg);
      el('circle', { class: 'hit', cx: g.xy[0], cy: g.xy[1], r: 34, fill: 'transparent' }, a);
      const look = el('circle', { cx: g.xy[0], cy: g.xy[1], r: 24, fill: 'none', stroke: 'var(--ink)', 'stroke-width': 2.5, 'stroke-dasharray': '5 5', opacity: 0 }, a);
      const ring = el('circle', { cx: g.xy[0], cy: g.xy[1], r: 13, fill: 'none', stroke: 'var(--pick)', 'stroke-width': 4, opacity: 0 }, a);
      el('circle', { cx: g.xy[0], cy: g.xy[1], r: 7, fill: 'var(--ink)', stroke: 'var(--paper)', 'stroke-width': 2.5 }, a);
      // rising: a filled triangle above the gauge; falling: a hollow one pointing down
      const tri = el('path', { fill: 'var(--pick)', stroke: 'var(--paper)', 'stroke-width': 2 }, a);
      const right = g.xy[0] > 0.82 * w, lab = el('text', { x: g.xy[0] + (right ? -16 : 16), y: g.xy[1] + (right ? 54 : 26), 'text-anchor': right ? 'end' : 'start' }, a);
      const pick = () => { stop(); setGauge(k); };
      a.addEventListener('click', pick);
      a.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } });
      return { ring, look, tri, lab, x: g.xy[0], y: g.xy[1] };
    });
    // a 10 km scale bar, bottom right
    const km = D.frame.per_km, sx = w - 24 - 10 * km, sy = h - 22;
    el('path', { d: `M${sx},${sy - 8}V${sy}H${sx + 10 * km}V${sy - 8}`, fill: 'none', stroke: 'var(--muted)', 'stroke-width': 2.5 }, svg);
    el('text', { x: sx + 5 * km, y: sy - 14, class: 'gl', 'text-anchor': 'middle' }, svg).textContent = '10 km';
    M.note = el('text', { x: 16, y: h - 16, class: 'gl' }, svg);
    $('map').appendChild(svg);
    M.lo = D.gauges.map(g => range(g.level));
  }

  function paintMap(i) {
    const f = focus(), fg = new Set(f ? f.gauges : []);
    D.gauges.forEach((g, k) => {
      const v = frac(k, i), m = M.gauge[k], d = moved(k, i);
      M.rivers[k].setAttribute('stroke', v == null || !ON.levels ? 'var(--rule)' : mix(v));
      m.ring.setAttribute('opacity', k === G ? 1 : 0);
      m.look.setAttribute('opacity', fg.has(g.id) ? 1 : 0);
      const up = ON.levels && d != null && d >= MOVE, down = ON.levels && d != null && d <= -MOVE, ty = m.y - 20;
      m.tri.setAttribute('d', up ? `M${m.x - 9},${ty + 4}L${m.x},${ty - 10}L${m.x + 9},${ty + 4}Z` : down ? `M${m.x - 7},${ty - 6}L${m.x},${ty + 4}L${m.x + 7},${ty - 6}Z` : '');
      m.tri.setAttribute('fill', up ? 'var(--pick)' : 'var(--paper)');
      m.tri.setAttribute('stroke', up ? 'var(--paper)' : 'var(--muted)');
      const named = k === G || LABELLED.has(g.id) || fg.has(g.id);
      m.lab.style.display = named ? '' : 'none';
      m.lab.style.fill = k === G ? 'var(--ink)' : '';
      m.lab.textContent = g.name;
    });
    // Open-Meteo's hourly value at time k is the rain of the hour before it, so a 3-hour step j covers this page's
    // hours 3j-1 to 3j+1; the last step ends at the forecast's hour, and nothing of the estimate is drawn after it.
    const step = Math.floor((i + 1) / D.rain_estimate.step_h), est = ON.estimate && i < D.window.issue_i ? D.rain_estimate.mm[step] : null;
    M.est.style.display = est ? '' : 'none';
    if (est) M.cells.forEach((c, k) => c.setAttribute('opacity', est[k] == null ? 0 : Math.min(0.45, est[k] / 10).toFixed(2)));
    M.note.textContent = !ON.estimate ? '' : est ? 'Squares: rain estimate, 3 hours' : `Rain estimate ends ${short(D.window.issue_i)}`;
    M.raing.style.display = ON.rain ? '' : 'none';
    D.rain_gauges.forEach((g, k) => {
      const mm = g.mm[i], c = M.rain[k];
      c.setAttribute('r', mm == null ? 9 : (9 + 9 * Math.sqrt(mm)).toFixed(1));
      c.setAttribute('fill', mm == null ? 'none' : mm > 0 ? 'var(--rain)' : 'var(--paper)');
      c.setAttribute('fill-opacity', mm > 0 ? 0.55 : 1);
      c.setAttribute('stroke', 'var(--rain)');
      c.setAttribute('stroke-width', 3);
      c.setAttribute('stroke-dasharray', mm == null ? '4 4' : '');
    });
    M.ovg.style.display = ON.overflows ? '' : 'none';
    const lo = i * 60, hi = lo + 59;
    D.overflows.forEach((o, k) => {
      const on = o.events.some(e => e[0] <= hi && (e[1] == null || e[1] >= lo)), r = M.ov[k];
      r.setAttribute('fill', on ? 'var(--pick)' : 'var(--paper)');
      r.setAttribute('stroke', on ? 'var(--ink)' : 'var(--muted)');
      r.setAttribute('stroke-width', on ? 2 : 1.5);
      const s = on ? 18 : 8;
      r.setAttribute('width', s); r.setAttribute('height', s);
      r.setAttribute('x', o.xy[0] - s / 2); r.setAttribute('y', o.xy[1] - s / 2);
    });
  }

  // ---------------------------------------------------------------- along the river: every gauge, top to bottom
  function strip(i) {
    const box = $('strip'), W = Math.max(300, Math.round(box.clientWidth)), wide = W >= 620, n = ORDER.length;
    const pl = 4, pr = 4, top = 32, bh = 54, cw = (W - pl - pr) / n, bw = Math.min(30, cw * 0.5), H = top + bh + (wide ? 22 : 36);
    SG = { W, n, pl, pr };
    let s = `<text x="${pl}" y="13" class="ink">Along the river: each gauge against its own week</text>`;
    if (wide) s += `<text x="${W - pr}" y="13" text-anchor="end">empty is its lowest, full its highest</text>`;
    ORDER.forEach((k, c) => {
      const g = D.gauges[k], cx = pl + cw * (c + 0.5), f = ON.levels ? frac(k, i) : null, d = moved(k, i), p = i >= BACK ? frac(k, i - BACK) : null;
      s += `<rect x="${cx - bw / 2}" y="${top}" width="${bw}" height="${bh}" rx="3" fill="var(--paper-2)"/>`;
      if (f != null) {
        const hh = Math.max(2, f * bh);
        s += `<rect x="${cx - bw / 2}" y="${top + bh - hh}" width="${bw}" height="${hh}" rx="3" fill="${mix(f)}"/>`;
        // where it stood 3 hours ago, as a thin mark, so a bar that has just filled shows the gap
        if (p != null && Math.abs(p - f) > 0.02) s += `<line x1="${cx - bw / 2 - 3}" x2="${cx + bw / 2 + 3}" y1="${top + bh - p * bh}" y2="${top + bh - p * bh}" stroke="var(--muted)" stroke-width="1.5" stroke-dasharray="3 2"/>`;
        if (d != null && d >= MOVE) s += `<path d="M${cx - 6},${top - 3}L${cx},${top - 12}L${cx + 6},${top - 3}Z" fill="var(--pick)"/>`;
      }
      if (k === G) s += `<rect x="${cx - bw / 2 - 3}" y="${top - 3}" width="${bw + 6}" height="${bh + 6}" rx="5" fill="none" stroke="var(--pick)" stroke-width="2"/>`;
      const name = SHORT[g.name] || g.name;
      if (wide) s += `<text x="${cx}" y="${top + bh + 16}" text-anchor="middle"${k === G ? ' class="ink"' : ''}>${esc(name)}</text>`;
    });
    if (!wide) {
      s += `<text x="${pl}" y="${top + bh + 16}">${esc(D.gauges[ORDER[0]].name)}</text><text x="${W - pr}" y="${top + bh + 16}" text-anchor="end">${esc(D.gauges[ORDER[n - 1]].name)}</text>`;
      s += `<text x="${W / 2}" y="${top + bh + 32}" text-anchor="middle">top of the river → downstream</text>`;
    }
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`Every gauge's level against its own week at ${when(i)}, from the top of the river to Tadcaster`)}">${s}</svg>`;
  }

  // ---------------------------------------------------------------- the slider's strip: rain, days, the forecast hour
  function timeline(i) {
    const svg = $('tl'), W = Math.max(100, svg.getBoundingClientRect().width), H = 44, x = k => (k / (N - 1)) * W;
    const rmax = Math.max(2, ...RAIN.filter(v => v != null)), bw = Math.max(1, W / N - 0.4);
    let s = '';
    for (let k = 0; k < N; k++) if (RAIN[k]) { const h = RAIN[k] / rmax * 24; s += `<rect x="${x(k) - bw / 2}" y="${30 - h}" width="${bw}" height="${h}" fill="var(--rain)" opacity="${k <= i ? 1 : 0.35}"/>`; }
    s += `<line x1="0" x2="${W}" y1="30" y2="30" stroke="var(--rule)"/>`;
    for (let k = 0; k < N; k++) if (at(k).getUTCHours() === 0) s += `<line x1="${x(k)}" x2="${x(k)}" y1="27" y2="33" stroke="var(--muted)"/><text x="${x(k) + 2}" y="43">${W > 420 ? DAYS[at(k).getUTCDay()].slice(0, 3) + ' ' : ''}${at(k).getUTCDate()}</text>`;
    const xi = x(D.window.issue_i);
    s += `<line x1="${xi}" x2="${xi}" y1="0" y2="34" stroke="var(--brand)" stroke-width="1.5" stroke-dasharray="2 2"/>`;
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    svg.innerHTML = s;
    // step numbers above; two steps a few hours apart lean away from each other instead of printing on top
    const pos = D.tour.map(t => t.h / (N - 1)), close = k => k > 0 && (pos[k] - pos[k - 1]) * W < 14;
    $('marks').innerHTML = D.tour.map((t, k) => `<span style="left:${(pos[k] * 100).toFixed(2)}%;transform:translateX(${close(k) ? '-15%' : close(k + 1) ? '-85%' : '-50%'})"${k === STEP ? ' class="on"' : ''}>${k + 1}</span>`).join('');
  }

  // ---------------------------------------------------------------- layers: switch, kind and source
  function layers() {
    const sw = {
      levels: `<line x1="1" x2="23" y1="7" y2="7" stroke="${mix(0.15)}" stroke-width="5"/><line x1="12" x2="23" y1="7" y2="7" stroke="${mix(1)}" stroke-width="5"/>`,
      rain: '<circle cx="12" cy="7" r="6" fill="var(--rain)" fill-opacity=".55" stroke="var(--rain)" stroke-width="1.5"/>',
      estimate: '<rect x="3" y="1" width="18" height="12" fill="var(--rain)" opacity=".45"/>',
      overflows: '<rect x="7" y="2" width="10" height="10" fill="var(--pick)" stroke="var(--ink)"/>',
      forecast: '<rect x="1" y="2" width="22" height="10" fill="var(--brand)" opacity=".14"/><line x1="1" x2="23" y1="7" y2="7" stroke="var(--brand)" stroke-width="2" stroke-dasharray="4 3"/>',
    };
    $('layers').innerHTML = LAYERS.map(l => `<li><label class="st-layer"><input type="checkbox" data-layer="${l.id}" checked>`
      + `<svg viewBox="0 0 24 14" aria-hidden="true">${sw[l.id]}</svg><span>${esc(l.name)}<small>${esc(l.kind)}</small></span></label>`
      + `<details><summary>Source</summary><p>${esc(l.note)}</p>${l.src.map(k => `<p>${esc(D.sources[k])}</p>`).join('')}</details></li>`).join('')
      + '<li><p class="note" style="margin:8px 0">Gauge marks: a rust triangle means the level rose 5 cm or more in the last 3 hours; a hollow one, it fell. Rust squares are overflows discharging that hour; small white squares, monitors reporting no discharge.</p></li>';
    // On a phone the layers start folded: open, they push the chart a screen down (20 December 2026).
    if (matchMedia('(max-width: 900px)').matches) $('layers-box').open = false;
    $('layers').addEventListener('change', e => { const id = e.target.dataset.layer; if (id) { ON[id] = e.target.checked; show(I); } });
  }
  function setLayer(id, on) { ON[id] = on; const c = document.querySelector(`[data-layer="${id}"]`); if (c) c.checked = on; }

  // ---------------------------------------------------------------- the chart: rain above, the chosen gauge's level below
  function chart(i) {
    const box = $('chart'), W = Math.max(300, Math.round(box.clientWidth)), narrow = W < 520;
    const pl = narrow ? 34 : 44, pr = 10, top = 6, rainH = 46, gap = 18, levH = narrow ? 170 : 210, H = top + rainH + gap + levH + 30;
    const x = k => pl + (k / (N - 1)) * (W - pl - pr);
    CG = { W, pl, pr };
    const g = D.gauges[G], iss = D.window.issue_i, fc = g.fc, showFc = ON.forecast;
    const rmax = Math.max(2, ...RAIN.filter(v => v != null));
    let s = `<text x="${pl}" y="${top + 10}" class="ink">Rain, mean of the gauges (mm an hour)</text>`;
    const bw = Math.max(1, (W - pl - pr) / N - 0.6);
    for (let k = 0; k <= i; k++) if (RAIN[k]) { const hgt = RAIN[k] / rmax * (rainH - 14); s += `<rect x="${x(k) - bw / 2}" y="${top + rainH - hgt}" width="${bw}" height="${hgt}" fill="var(--rain)"/>`; }
    s += `<line x1="${pl}" x2="${W - pr}" y1="${top + rainH}" y2="${top + rainH}" stroke="var(--hair)"/>`;
    s += `<text x="${pl - 6}" y="${top + 18}" text-anchor="end">${rmax.toFixed(0)}</text>`;
    // level: a fixed axis for the whole week, so it never jumps as the replay runs or a layer is switched
    const all = [...g.level, ...fc.p10, ...fc.p90].filter(v => v != null);
    let lo = Math.min(...all), hi = Math.max(...all); const pad = (hi - lo) * 0.08; lo -= pad; hi += pad;
    const y0 = top + rainH + gap, y = v => y0 + levH - (v - lo) / (hi - lo) * levH;
    const stepv = hi - lo > 1.2 ? 0.5 : hi - lo > 0.5 ? 0.2 : 0.1;
    for (let v = Math.ceil(lo / stepv) * stepv; v <= hi; v += stepv) s += `<line x1="${pl}" x2="${W - pr}" y1="${y(v)}" y2="${y(v)}" stroke="var(--hair)"/><text x="${pl - 6}" y="${y(v) + 4}" text-anchor="end">${v.toFixed(1)}</text>`;
    s += `<text x="${pl}" y="${y0 + 12}" class="ink">${esc(g.name)}: river level (m)</text>`;
    for (let k = 0; k < N; k++) if (at(k).getUTCHours() === 0) {
      s += `<line x1="${x(k)}" x2="${x(k)}" y1="${top}" y2="${y0 + levH}" stroke="var(--hair)"/>`;
      s += `<text x="${x(k) + 3}" y="${y0 + levH + 16}">${narrow ? '' : DAYS[at(k).getUTCDay()].slice(0, 3) + ' '}${at(k).getUTCDate()}</text>`;
    }
    // the forecast, once the replay has reached the hour it was made
    if (showFc) {
      s += `<line x1="${x(iss)}" x2="${x(iss)}" y1="${top}" y2="${y0 + levH}" stroke="var(--brand)" stroke-dasharray="2 3"/>`;
      if (i >= iss) {
        const xs = fc.p10.map((_, j) => x(iss + 1 + j));
        s += `<polygon points="${fc.p90.map((v, j) => `${xs[j]},${y(v)}`).join(' ')} ${fc.p10.map((v, j) => `${xs[j]},${y(v)}`).reverse().join(' ')}" fill="var(--brand)" opacity=".14"/>`;
        // the forecast's own line, from its first hour: never joined to the measured line, which is another kind of value
        s += `<polyline points="${fc.p50.map((v, j) => `${xs[j]},${y(v)}`).join(' ')}" fill="none" stroke="var(--brand)" stroke-width="2.2" stroke-dasharray="5 4"/>`;
        s += `<circle cx="${xs[0]}" cy="${y(fc.p50[0])}" r="3.5" fill="var(--paper)" stroke="var(--brand)" stroke-width="2"/>`;
        s += `<text x="${x(iss) + 4}" y="${y0 + levH - 6}" style="fill:var(--brand)">${narrow ? 'Forecast made' : `Forecast made ${esc(short(iss))}`}</text>`;
      } else {
        s += `<text x="${x(iss) + 4}" y="${y0 + levH - 6}" style="fill:var(--brand)">${narrow ? 'Forecast here' : 'A forecast is made here'}</text>`;
      }
    }
    // measured, revealed up to the replay's hour
    let d = '', pen = false;
    for (let k = 0; k <= i; k++) { const v = g.level[k]; if (v == null) { pen = false; continue; } d += `${pen ? 'L' : 'M'}${x(k).toFixed(1)},${y(v).toFixed(1)}`; pen = true; }
    s += `<path d="${d}" fill="none" stroke="var(--ink)" stroke-width="2.2" stroke-linejoin="round"/>`;
    s += `<line x1="${x(i)}" x2="${x(i)}" y1="${top}" y2="${y0 + levH}" stroke="var(--pick)" stroke-width="1.5"/>`;
    if (g.level[i] != null) s += `<circle cx="${x(i)}" cy="${y(g.level[i])}" r="4.5" fill="var(--ink)" stroke="var(--paper)" stroke-width="1.5"/>`;
    if (showFc && i > iss) { const j = i - iss - 1; s += `<circle cx="${x(i)}" cy="${y(fc.p50[j])}" r="4" fill="var(--paper)" stroke="var(--brand)" stroke-width="2"/>`; }
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`${g.name}: measured level to ${when(i)}${showFc && i >= iss ? ', with the forecast made at 6 pm on 15 December' : ''}`)}">${s}</svg>`;
    const sw = inner => `<svg viewBox="0 0 28 12" aria-hidden="true">${inner}</svg>`;
    $('chart-key').innerHTML = `<span>${sw('<line x1="1" x2="27" y1="6" y2="6" stroke="var(--ink)" stroke-width="2.2"/>')}Measured level, hourly mean of 15-minute readings</span>`
      + (showFc ? `<span>${sw('<line x1="1" x2="27" y1="6" y2="6" stroke="var(--brand)" stroke-width="2.2" stroke-dasharray="5 4"/><circle cx="4" cy="6" r="3" fill="#fff" stroke="var(--brand)" stroke-width="1.5"/>')}Forecast made 6 pm 15 Dec, its middle line (research model)</span>`
      + `<span>${sw('<rect x="1" y="1" width="26" height="10" fill="var(--brand)" opacity=".14"/>')}Its range: the level expected inside 8 times in 10</span>` : '')
      + `<span>${sw('<rect x="9" y="2" width="4" height="10" fill="var(--rain)"/><rect x="15" y="5" width="4" height="7" fill="var(--rain)"/>')}Rain, measured at the five gauges</span>`
      + (showFc && i < iss ? '<span>The forecast appears when the replay reaches 6 pm on 15 December, the hour it was made.</span>' : '');
  }

  // ---------------------------------------------------------------- state
  function show(i) {
    I = Math.max(0, Math.min(N - 1, i));
    $('time').value = I;
    $('time').setAttribute('aria-valuetext', when(I));
    $('clock').textContent = when(I); $('clock2').textContent = short(I);
    paintMap(I); strip(I); timeline(I); chart(I);
    const g = D.gauges[G], v = g.level[I], [lo, hi] = M.lo[G];
    $('gauge-line').textContent = `${where(g)}. This week: lowest ${lo.toFixed(2)} m, highest ${hi.toFixed(2)} m.`;
    const d = moved(G, I), trend = d == null ? '' : d >= MOVE ? `, up ${d.toFixed(2)} m in 3 hours` : d <= -MOVE ? `, down ${(-d).toFixed(2)} m in 3 hours` : '';
    let r = `<b>${esc(when(I))}</b> · ${esc(g.name)}: ` + (v == null ? 'no reading this hour' : `<span class="m">${v.toFixed(2)} m measured${trend}</span>`);
    if (ON.forecast && I > D.window.issue_i) { const j = I - D.window.issue_i - 1; r += ` · <span class="f">forecast ${g.fc.p50[j].toFixed(2)} m, range ${g.fc.p10[j].toFixed(2)} to ${g.fc.p90[j].toFixed(2)} m</span>`; }
    $('readout').innerHTML = r;
  }
  // Where a gauge is, in plain words: river distance from Tadcaster's gauge (all ten are on the Wharfe itself).
  function where(g, brief = false) {
    const tad = D.gauges.find(t => t.id === 'F2002');
    return g === tad ? `${g.name}, the lowest gauge on the map` : `${g.name}, ${Math.round(g.dist_km - tad.dist_km)} km upstream of Tadcaster${brief ? '' : ' by river'}`;
  }
  function setGauge(k) { G = k; $('gauge').value = D.gauges[k].id; show(I); }

  function stepCard() {
    const t = D.tour, n = t.length;
    if (STEP < 0) {
      $('step').innerHTML = `<h3>${esc(n)} moments in one week</h3><p>Press Next to step through them, or Play to run the week.</p><p class="look"><b>Look at:</b> the river darkens as it rises, and the bars under the map fill from left to right as a rise travels down.</p>`;
    } else {
      const s = t[STEP];
      $('step').innerHTML = `<h3>${esc(s.title)}</h3><p>${esc(s.text)}</p><p class="look"><b>Look at:</b> ${esc(s.look)}</p>`;
    }
    $('stepno').textContent = STEP < 0 ? `${n} steps` : `${STEP + 1} of ${n}`;
    $('prev').disabled = STEP < 0;
    $('next').disabled = STEP >= n - 1;
  }
  function goStep(k) {
    stop();
    STEP = Math.max(-1, Math.min(D.tour.length - 1, k));
    stepCard();
    if (STEP >= 0) {
      const s = D.tour[STEP];
      for (const l of s.focus.layers) setLayer(l, true);
      if (s.focus.gauges.length) setLayer('levels', true);
      G = Math.max(0, D.gauges.findIndex(g => g.id === s.gauge)); $('gauge').value = D.gauges[G].id;
      show(s.h);
    } else show(I);
  }

  function stop() { if (timer) { clearInterval(timer); timer = null; } $('play').textContent = 'Play'; $('play').setAttribute('aria-pressed', 'false'); }
  function play() {
    if (timer) return stop();
    if (I >= N - 1) show(0);
    $('play').textContent = 'Pause'; $('play').setAttribute('aria-pressed', 'true');
    timer = setInterval(() => { if (I >= N - 1) return stop(); show(I + (reduce ? 6 : SPEEDS[SPEED])); }, reduce ? 600 : 110);
  }
  function speed() {
    SPEED = (SPEED + 1) % SPEEDS.length;
    $('speed').textContent = `${SPEEDS[SPEED]}×`;
    $('speed').setAttribute('aria-label', `Replay speed: ${SPEEDS[SPEED]} hour${SPEEDS[SPEED] > 1 ? 's' : ''} a tick`);
  }

  function init() {
    T0 = Date.parse(D.window.start); N = D.window.hours;
    LAB.answer($('front-answer'), esc(D.answer.say), esc(D.answer.more));
    $('attrib').textContent = Object.values(D.sources).join(' ');
    $('ov-count').textContent = `The ${D.overflows.length}`;
    $('time').max = N - 1;
    // rain over the week: the mean of the gauges that reported each hour
    RAIN = Array.from({ length: N }, (_, k) => { const v = D.rain_gauges.map(r => r.mm[k]).filter(v => v != null); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; });
    ORDER = D.gauges.map((g, k) => k).sort((a, b) => D.gauges[b].dist_km - D.gauges[a].dist_km);
    $('gauge').innerHTML = ORDER.map(k => `<option value="${esc(D.gauges[k].id)}">${esc(where(D.gauges[k], true))}</option>`).join('');
    G = D.gauges.findIndex(g => g.id === 'F2002');
    drawMap(); layers(); stepCard();
    // the time slider sits under the map on a wide screen and in the bottom sheet on a phone
    const mq = matchMedia('(max-width: 900px)'), place = () => { (mq.matches ? $('sheet') : document.querySelector('.st-stage')).appendChild(document.querySelector('.st-dock')); if (D && N) timeline(I); };
    place(); mq.addEventListener('change', place);
    $('gauge').value = D.gauges[G].id;
    $('gauge').addEventListener('change', e => { stop(); setGauge(D.gauges.findIndex(g => g.id === e.target.value)); });
    $('time').addEventListener('input', e => { stop(); show(+e.target.value); });
    $('play').addEventListener('click', play);
    $('speed').addEventListener('click', speed);
    $('prev').addEventListener('click', () => goStep(STEP - 1));
    $('next').addEventListener('click', () => goStep(STEP + 1));
    // a tap on the step numbers above the slider goes to the nearest step
    $('marks').addEventListener('click', e => { const b = $('marks').getBoundingClientRect(), h = (e.clientX - b.left) / b.width * (N - 1);
      let best = 0; D.tour.forEach((t, k) => { if (Math.abs(t.h - h) < Math.abs(D.tour[best].h - h)) best = k; }); goStep(best); });
    // a tap on the strip picks that gauge for the chart
    $('strip').addEventListener('click', e => { const b = $('strip').querySelector('svg').getBoundingClientRect(), px = (e.clientX - b.left) * SG.W / b.width;
      const c = Math.floor((px - SG.pl) / ((SG.W - SG.pl - SG.pr) / SG.n)); if (c >= 0 && c < SG.n) { stop(); setGauge(ORDER[c]); } });
    // Touch and mouse on the chart: tap or drag sideways to move the replay to that hour (vertical drags still scroll
    // the page: touch-action pan-y). Arrow keys when the chart has focus: an hour; with Shift, a day; Home and End.
    const ch = $('chart'), hourAt = e => { const b = ch.querySelector('svg').getBoundingClientRect(), px = (e.clientX - b.left) * CG.W / b.width;
      return Math.round((px - CG.pl) / (CG.W - CG.pl - CG.pr) * (N - 1)); };
    let drag = false;
    ch.addEventListener('pointerdown', e => { if (!ch.querySelector('svg')) return; drag = true; stop(); show(hourAt(e)); });
    ch.addEventListener('pointermove', e => { if (drag || e.pointerType === 'mouse' && e.buttons) show(hourAt(e)); });
    for (const ev of ['pointerup', 'pointercancel', 'pointerleave']) ch.addEventListener(ev, () => { drag = false; });
    ch.addEventListener('keydown', e => {
      const by = { ArrowLeft: -1, ArrowRight: 1, ArrowDown: -1, ArrowUp: 1 }[e.key];
      if (by) { e.preventDefault(); stop(); show(I + by * (e.shiftKey ? 24 : 1)); }
      else if (e.key === 'Home' || e.key === 'End') { e.preventDefault(); stop(); show(e.key === 'Home' ? 0 : N - 1); }
    });
    // The steps from anywhere outside a field: "[" back, "]" next (the buttons themselves take Enter and Space).
    addEventListener('keydown', e => { if ((e.target.closest && e.target.closest('input, select, textarea')) || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === ']') goStep(STEP + 1); else if (e.key === '[') goStep(STEP - 1); });
    let rt; addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(() => show(I), 120); });
    show(0);
  }

  fetch(FILE).then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
    .then(doc => { D = doc; init(); })
    .catch(err => LAB.failed($('front-answer'), err));
})();
