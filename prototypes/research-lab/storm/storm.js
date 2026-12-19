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
  let CG = { W: 1, pl: 0, pr: 0 };
  let D = null, T0 = 0, N = 0, I = 0, G = 0, STEP = -1, timer = null;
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

  // ---------------------------------------------------------------- the map, drawn once; update() only restyles it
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
    M.ov = D.overflows.map(o => el('rect', { x: o.xy[0] - 6, y: o.xy[1] - 6, width: 12, height: 12 }, svg));
    M.rain = D.rain_gauges.map(g => el('circle', { cx: g.xy[0], cy: g.xy[1], r: 8 }, svg));
    M.gauge = D.gauges.map((g, k) => {
      const a = el('g', { class: 'gauge', tabindex: 0, role: 'button', 'aria-label': `${g.name} gauge: show on the chart` }, svg);
      el('circle', { class: 'hit', cx: g.xy[0], cy: g.xy[1], r: 34, fill: 'transparent' }, a);
      const ring = el('circle', { cx: g.xy[0], cy: g.xy[1], r: 13, fill: 'none', stroke: 'var(--pick)', 'stroke-width': 4, opacity: 0 }, a);
      el('circle', { cx: g.xy[0], cy: g.xy[1], r: 7, fill: 'var(--ink)', stroke: 'var(--paper)', 'stroke-width': 2.5 }, a);
      const right = g.xy[0] > 0.82 * w, lab = el('text', { x: g.xy[0] + (right ? -16 : 16), y: g.xy[1] + (right ? 34 : 26), 'text-anchor': right ? 'end' : 'start' }, a);
      lab.textContent = g.name;
      const pick = () => { stop(); setGauge(k); };
      a.addEventListener('click', pick);
      a.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } });
      return { ring, lab };
    });
    M.note = el('text', { x: 16, y: h - 16, class: 'gl' }, svg);
    $('map').appendChild(svg);
    M.lo = D.gauges.map(g => range(g.level));
  }

  function paintMap(i) {
    D.gauges.forEach((g, k) => {
      const v = lastSeen(g.level, i), [lo, hi] = M.lo[k];
      M.rivers[k].setAttribute('stroke', v == null ? 'var(--rule)' : mix((v - lo) / (hi - lo || 1)));
      M.gauge[k].ring.setAttribute('opacity', k === G ? 1 : 0);
      M.gauge[k].lab.style.fill = k === G ? 'var(--ink)' : '';
      M.gauge[k].lab.style.display = k === G || LABELLED.has(g.id) ? '' : 'none';
    });
    // Open-Meteo's hourly value at time k is the rain of the hour before it, so a 3-hour step j covers this page's
    // hours 3j-1 to 3j+1; the last step ends at the forecast's hour, and nothing of the estimate is drawn after it.
    const step = Math.floor((i + 1) / D.rain_estimate.step_h), est = i < D.window.issue_i ? D.rain_estimate.mm[step] : null;
    M.est.style.display = est ? '' : 'none';
    if (est) M.cells.forEach((c, k) => c.setAttribute('opacity', est[k] == null ? 0 : Math.min(0.45, est[k] / 10).toFixed(2)));
    M.note.textContent = est ? 'Squares: rain estimate, 3 hours' : `Rain estimate ends ${short(D.window.issue_i)}; gauges only`;
    D.rain_gauges.forEach((g, k) => {
      const mm = g.mm[i], c = M.rain[k];
      c.setAttribute('r', mm == null ? 9 : (9 + 9 * Math.sqrt(mm)).toFixed(1));
      c.setAttribute('fill', mm == null ? 'none' : mm > 0 ? 'var(--rain)' : 'var(--paper)');
      c.setAttribute('fill-opacity', mm > 0 ? 0.55 : 1);
      c.setAttribute('stroke', 'var(--rain)');
      c.setAttribute('stroke-width', 3);
      c.setAttribute('stroke-dasharray', mm == null ? '4 4' : '');
    });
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

  function key() {
    const sw = (inner) => `<svg viewBox="0 0 22 12" aria-hidden="true">${inner}</svg>`;
    $('key').innerHTML = [
      [sw(`<line x1="1" x2="21" y1="6" y2="6" stroke="${mix(0.1)}" stroke-width="4"/>`) + sw(`<line x1="1" x2="21" y1="6" y2="6" stroke="${mix(1)}" stroke-width="4"/>`), 'River, low to high for its gauge this week (measured)'],
      [sw('<circle cx="11" cy="6" r="4" fill="var(--ink)" stroke="#fff" stroke-width="1.5"/>'), 'River gauge'],
      [sw('<circle cx="11" cy="6" r="5" fill="var(--rain)" fill-opacity=".55" stroke="var(--rain)" stroke-width="1.5"/>'), 'Rain gauge, rain in the hour (measured)'],
      [sw('<rect x="4" y="1" width="14" height="10" fill="var(--rain)" opacity=".45"/>'), 'Rain estimate, weather model, to 6 pm 15 Dec'],
      [sw('<rect x="6" y="1" width="10" height="10" fill="var(--pick)" stroke="var(--ink)"/>'), 'Overflow reporting a discharge'],
      [sw('<rect x="8" y="3" width="6" height="6" fill="#fff" stroke="var(--muted)"/>'), 'Overflow monitor, no discharge reported'],
    ].map(([s, t]) => `<li>${s}<span>${esc(t)}</span></li>`).join('');
  }

  // ---------------------------------------------------------------- the chart: rain above, the chosen gauge's level below
  function chart(i) {
    const box = $('chart'), W = Math.max(300, Math.round(box.clientWidth)), narrow = W < 520;
    const pl = narrow ? 34 : 44, pr = 10, top = 6, rainH = 46, gap = 18, levH = narrow ? 170 : 210, H = top + rainH + gap + levH + 30;
    const x = k => pl + (k / (N - 1)) * (W - pl - pr);
    CG = { W, pl, pr };
    const g = D.gauges[G], iss = D.window.issue_i, fc = g.fc;
    // rain: the mean of the gauges that reported that hour
    const rain = Array.from({ length: N }, (_, k) => { const v = D.rain_gauges.map(r => r.mm[k]).filter(v => v != null); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; });
    const rmax = Math.max(2, ...rain.filter(v => v != null));
    let s = `<text x="${pl}" y="${top + 10}" class="ink">Rain, mean of the gauges (mm an hour)</text>`;
    const bw = Math.max(1, (W - pl - pr) / N - 0.6);
    for (let k = 0; k <= i; k++) if (rain[k]) { const hgt = rain[k] / rmax * (rainH - 14); s += `<rect x="${x(k) - bw / 2}" y="${top + rainH - hgt}" width="${bw}" height="${hgt}" fill="var(--rain)"/>`; }
    s += `<line x1="${pl}" x2="${W - pr}" y1="${top + rainH}" y2="${top + rainH}" stroke="var(--hair)"/>`;
    s += `<text x="${pl - 6}" y="${top + 18}" text-anchor="end">${rmax.toFixed(0)}</text>`;
    // level: a fixed axis for the whole week, so it never jumps as the replay runs
    const all = [...g.level, ...fc.p10, ...fc.p90].filter(v => v != null);
    let lo = Math.min(...all), hi = Math.max(...all); const pad = (hi - lo) * 0.08; lo -= pad; hi += pad;
    const y0 = top + rainH + gap, y = v => y0 + levH - (v - lo) / (hi - lo) * levH;
    const stepv = hi - lo > 1.2 ? 0.5 : hi - lo > 0.5 ? 0.2 : 0.1;
    for (let v = Math.ceil(lo / stepv) * stepv; v <= hi; v += stepv) s += `<line x1="${pl}" x2="${W - pr}" y1="${y(v)}" y2="${y(v)}" stroke="var(--hair)"/><text x="${pl - 6}" y="${y(v) + 4}" text-anchor="end">${v.toFixed(1)}</text>`;
    s += `<text x="${pl}" y="${y0 + 12}" class="ink">${esc(g.name)}: river level (m)</text>`;
    // days
    for (let k = 0; k < N; k++) if (at(k).getUTCHours() === 0) {
      s += `<line x1="${x(k)}" x2="${x(k)}" y1="${top}" y2="${y0 + levH}" stroke="var(--hair)"/>`;
      s += `<text x="${x(k) + 3}" y="${y0 + levH + 16}">${narrow ? '' : DAYS[at(k).getUTCDay()].slice(0, 3) + ' '}${at(k).getUTCDate()}</text>`;
    }
    // the forecast, once the replay has reached the hour it was made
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
    // measured, revealed up to the replay's hour
    let d = '', pen = false;
    for (let k = 0; k <= i; k++) { const v = g.level[k]; if (v == null) { pen = false; continue; } d += `${pen ? 'L' : 'M'}${x(k).toFixed(1)},${y(v).toFixed(1)}`; pen = true; }
    s += `<path d="${d}" fill="none" stroke="var(--ink)" stroke-width="2.2" stroke-linejoin="round"/>`;
    s += `<line x1="${x(i)}" x2="${x(i)}" y1="${top}" y2="${y0 + levH}" stroke="var(--pick)" stroke-width="1.5"/>`;
    if (g.level[i] != null) s += `<circle cx="${x(i)}" cy="${y(g.level[i])}" r="4.5" fill="var(--ink)" stroke="var(--paper)" stroke-width="1.5"/>`;
    if (i > iss) { const j = i - iss - 1; s += `<circle cx="${x(i)}" cy="${y(fc.p50[j])}" r="4" fill="var(--paper)" stroke="var(--brand)" stroke-width="2"/>`; }
    box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`${g.name}: measured level to ${when(i)}${i >= iss ? ', with the forecast made at 6 pm on 15 December' : ''}`)}">${s}</svg>`;
    const sw = inner => `<svg viewBox="0 0 28 12" aria-hidden="true">${inner}</svg>`;
    $('chart-key').innerHTML = `<span>${sw('<line x1="1" x2="27" y1="6" y2="6" stroke="var(--ink)" stroke-width="2.2"/>')}Measured level, hourly mean of 15-minute readings</span>`
      + `<span>${sw('<line x1="1" x2="27" y1="6" y2="6" stroke="var(--brand)" stroke-width="2.2" stroke-dasharray="5 4"/><circle cx="4" cy="6" r="3" fill="#fff" stroke="var(--brand)" stroke-width="1.5"/>')}Forecast made 6 pm 15 Dec, its middle line (research model)</span>`
      + `<span>${sw('<rect x="1" y="1" width="26" height="10" fill="var(--brand)" opacity=".14"/>')}Its range: the level expected inside 8 times in 10</span>`
      + `<span>${sw('<rect x="9" y="2" width="4" height="10" fill="var(--rain)"/><rect x="15" y="5" width="4" height="7" fill="var(--rain)"/>')}Rain, measured at the five gauges</span>`
      + (i < iss ? '<span>The forecast appears when the replay reaches 6 pm on 15 December, the hour it was made.</span>' : '');
  }

  // ---------------------------------------------------------------- state
  function show(i) {
    I = Math.max(0, Math.min(N - 1, i));
    $('time').value = I;
    $('time').setAttribute('aria-valuetext', when(I));
    $('clock').textContent = when(I);
    paintMap(I);
    chart(I);
    const g = D.gauges[G], v = g.level[I], [lo, hi] = M.lo[G];
    $('gauge-line').textContent = `${where(g)}. This week: lowest ${lo.toFixed(2)} m, highest ${hi.toFixed(2)} m.`;
    let r = `<b>${esc(when(I))}</b> · ${esc(g.name)}: ` + (v == null ? 'no reading this hour' : `<span class="m">${v.toFixed(2)} m measured</span>`);
    if (I > D.window.issue_i) { const j = I - D.window.issue_i - 1; r += ` · <span class="f">forecast ${g.fc.p50[j].toFixed(2)} m, range ${g.fc.p10[j].toFixed(2)} to ${g.fc.p90[j].toFixed(2)} m</span>`; }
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
      $('step').innerHTML = `<h3>${esc(n)} moments in the week</h3><p>Press Next to step through what happened, or Play to run the week an hour at a time. You can also drag the slider or pick a gauge on the map.</p>`;
    } else {
      const s = t[STEP];
      $('step').innerHTML = `<h3>${esc(s.title)}</h3><p>${esc(s.text)}</p>`;
    }
    $('stepno').textContent = STEP < 0 ? `${n} steps` : `Step ${STEP + 1} of ${n}`;
    $('prev').disabled = STEP < 0;
    $('next').disabled = STEP >= n - 1;
  }
  function goStep(k) {
    stop();
    STEP = Math.max(-1, Math.min(D.tour.length - 1, k));
    stepCard();
    if (STEP >= 0) { const s = D.tour[STEP]; G = Math.max(0, D.gauges.findIndex(g => g.id === s.gauge)); $('gauge').value = D.gauges[G].id; show(s.h); }
  }

  function stop() { if (timer) { clearInterval(timer); timer = null; } $('play').textContent = 'Play'; $('play').setAttribute('aria-pressed', 'false'); }
  function play() {
    if (timer) return stop();
    if (I >= N - 1) show(0);
    $('play').textContent = 'Pause'; $('play').setAttribute('aria-pressed', 'true');
    timer = setInterval(() => { if (I >= N - 1) return stop(); show(I + (reduce ? 6 : 1)); }, reduce ? 600 : 110);
  }

  function init() {
    T0 = Date.parse(D.window.start); N = D.window.hours;
    LAB.answer($('front-answer'), esc(D.answer.say), esc(D.answer.more));
    $('attrib').textContent = Object.values(D.sources).join(' ');
    $('ov-count').textContent = `The ${D.overflows.length}`;
    $('time').max = N - 1;
    const order = D.gauges.map((g, k) => k).sort((a, b) => D.gauges[b].dist_km - D.gauges[a].dist_km);
    $('gauge').innerHTML = order.map(k => `<option value="${esc(D.gauges[k].id)}">${esc(where(D.gauges[k], true))}</option>`).join('');
    G = D.gauges.findIndex(g => g.id === 'F2002');
    drawMap(); key(); stepCard();
    $('gauge').value = D.gauges[G].id;
    $('gauge').addEventListener('change', e => { stop(); setGauge(D.gauges.findIndex(g => g.id === e.target.value)); });
    $('time').addEventListener('input', e => { stop(); show(+e.target.value); });
    $('play').addEventListener('click', play);
    $('prev').addEventListener('click', () => goStep(STEP - 1));
    $('next').addEventListener('click', () => goStep(STEP + 1));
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
    let rt; addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(() => chart(I), 120); });
    show(0);
  }

  fetch(FILE).then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
    .then(doc => { D = doc; init(); })
    .catch(err => LAB.failed($('front-answer'), err));
})();
