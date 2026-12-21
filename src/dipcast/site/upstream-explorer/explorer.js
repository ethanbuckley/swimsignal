// The upstream explorer: 48 hours on the rivers above one place, played back (docs/UPSTREAM-EXPLORER-2026-12.md).
// Experimental: the build publishes it only with DIPCAST_UPSTREAM_EXPLORER=1. Data and the rules for reading it are the
// upstream demonstration's (upstream.js: upLevel, upRain, upState, upWords...), so the two can never disagree.
//
// - Observed only: rain and levels that were measured, and spills the companies' feeds reported.
// - Nothing moves along a river on this map. Moving marks would read as pollution on its way, with a speed, and we have
//   neither: the held-out test of an upstream notice failed (docs/UPSTREAM-1-TEST-2026-12.md).
// - What is missing is drawn as missing, and counted in the words beside the map.
//
// UpstreamExplorer.mount(element, { latest, replay }) draws it; the handle has destroy() and at(minute).
(function () {
'use strict';
const U = typeof window !== 'undefined' && window.Upstream ? window.Upstream : typeof require === 'function' ? require('../../../../prototypes/upstream-history-2026-12/upstream.js') : null;
const STEP = 15, PLAY_S = 32, HOLD_MS = 900;
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const uk = (ms, o) => new Date(ms).toLocaleString('en-GB', { timeZone: 'Europe/London', ...o });
const hm = ms => uk(ms, { hour: '2-digit', minute: '2-digit' });
const dayName = ms => uk(ms, { weekday: 'short', day: 'numeric', month: 'short' }).replace(',', '');
const n1 = (n, one, many) => `${n} ${n === 1 ? one : many || `${one}s`}`;
const t0Of = doc => Date.parse(doc.window.from), spanOf = doc => doc.window.hours * 60;
const metres = mm => `${(mm / 1000).toFixed(2)} m`;

// ------------------------------------------------------------------ what happened, in order

// The gauge's highest reading, when it stands clear of both ends of the window: a rise that was still going at the end
// has no peak yet, and is said as one. Under 5 cm is no rise.
function exPeak(g, least = 50) {
  const at = g.mm.map((v, i) => [i, v]).filter(p => p[1] !== null); if (at.length < 8) return null;
  const hi = at.reduce((a, b) => (b[1] > a[1] ? b : a)), before = Math.min(...at.filter(p => p[0] <= hi[0]).map(p => p[1])), last = at[at.length - 1];
  const rise = hi[1] - before; if (rise < least) return null;
  return { t: hi[0] * STEP, mm: hi[1], rise, open: last[0] - hi[0] < 4 };
}
// The list beside the map: each thing measured or reported, at the time it was. Spills first known before the window
// are listed at its start, and an end nobody reported is said so.
function exEvents(doc) {
  const out = [], lead = U.upLead(doc), span = spanOf(doc);
  const wet = U.upRainHours(doc).map((h, i) => (h ? { i, mm: h.mm } : null)).filter(Boolean), top = wet.reduce((a, b) => (!a || b.mm > a.mm ? b : a), null);
  if (top && top.mm >= .5) out.push({ t: (top.i + 1) * 60, kind: 'rain', b: 'Wettest hour', s: `${top.mm.toFixed(1)} mm at the middle rain gauge`, key: null });
  const rank = doc.gauges.filter(g => exPeak(g)).sort((a, b) => (b.here - a.here) || (b === lead) - (a === lead) || (b.own - a.own) || exPeak(b).rise - exPeak(a).rise).slice(0, 4);
  for (const g of rank) { const p = exPeak(g); out.push({ t: p.t, kind: 'level', b: p.open ? `Still rising at ${g.name}` : `Highest at ${g.name}`, s: `${metres(p.mm)}, up ${metres(p.rise)}`, key: `g:${g.id}` }); }
  // Those already spilling as the window began come first, as one line where there are more than two.
  const early = doc.overflows.filter(o => o.spills.some(s => s.before && s.b > 0)), many = early.length > 2;
  if (many) out.push({ t: 0, kind: 'spill', b: `${early.length} overflows`, s: 'had already reported a spill as these 48 hours began', key: null });
  for (const o of doc.overflows) for (const s of o.spills) {
    if (s.before && (s.b === 0 || many)) continue;
    const end = s.open || s.maybe !== undefined ? 'end not known' : s.b >= span ? 'still reported at the end' : `ended by ${s.b - s.a >= 720 ? `${uk(t0Of(doc) + s.b * 6e4, { weekday: 'short' })} ` : ''}${hm(t0Of(doc) + s.b * 6e4)}`;
    out.push({ t: s.a, kind: 'spill', b: o.name, s: `${s.before ? 'Spill already reported' : 'Spill reported'}, ${end}`, key: `o:${o.id}` });
  }
  return out.sort((a, b) => a.t - b.t || (a.kind < b.kind ? -1 : 1));
}
// How many overflows had a spill reported at each quarter hour, for the foot of the timeline.
const exSpilling = doc => Array.from({ length: spanOf(doc) / STEP + 1 }, (_, i) => doc.overflows.filter(o => U.upState(o, i * STEP) === 'on').length);
// What the river did in the three hours before minute t, from two real readings. null when either is missing.
function exTrend(g, t) {
  const a = U.upLevel(g, t - 180), b = U.upLevel(g, t); if (t < 180 || a === null || b === null) return null;
  const d = b - a; return { d, word: Math.abs(d) < 20 ? 'steady' : d > 0 ? 'rising' : 'falling' };
}
// The three live figures at minute t.
function exNow(doc, t, hours = U.upRainHours(doc)) {
  const out = [], h = t < 60 ? undefined : hours[Math.floor(t / 60) - 1], g = U.upLead(doc);
  out.push({ key: 'rain', k: 'Rain, last hour', v: h === undefined ? 'First hour not over' : h === null ? 'No reading' : h.hi === 0 ? 'None' : `${h.mm.toFixed(1)} mm`, s: h ? h.hi === 0 ? `at ${n1(h.n, 'gauge')}` : `middle of ${n1(h.n, 'gauge')}, highest ${h.hi.toFixed(1)} mm` : '' });
  if (g) { const l = U.upLevel(g, t), tr = exTrend(g, t);
    out.push({ key: 'level', k: `Level at ${g.name}`, v: l === null ? 'No reading' : metres(l), s: tr ? (tr.word === 'steady' ? 'steady over 3 hours' : `${tr.word}, ${metres(Math.abs(tr.d))} in 3 hours`) : '' }); }
  else out.push({ key: 'level', k: 'River level', v: 'No gauge', s: 'with readings on these rivers' });
  const st = doc.overflows.map(o => U.upState(o, t)), c = k => st.filter(s => s === k).length, unk = c('off') + c('none');
  out.push({ key: 'spill', k: 'Spills reported now', v: st.length ? (unk === st.length ? 'No usable record' : `${c('on')} of ${st.length - unk}`) : 'None mapped',
    s: [c('maybe') ? `${c('maybe')} more not known to have ended` : '', unk && unk < st.length ? `${n1(unk, 'monitor')} with no record` : ''].filter(Boolean).join(', ') });
  return out;
}
// Where a level sits against its usual range, as a number the map can shade: 0 at the bottom, 1 at the top, held a
// little past each end. null with no reading or no range.
function exLift(g, t) {
  const v = U.upLevel(g, t); if (v === null || g.low === null || g.high === null || g.high <= g.low) return null;
  return Math.max(-.15, Math.min(1.35, (v / 1000 - g.low) / (g.high - g.low)));
}
// How much of what the view needs is really there, for one place (docs/UPSTREAM-EXPLORER-2026-12.md, "Data coverage").
function exCover(doc) {
  const c = U.upCounts(doc), slots = gs => { const v = gs.flatMap(g => g.mm); return v.length ? v.filter(x => x !== null).length / v.length : 0; };
  const px = l => { let s = 0; for (let i = 2; i < l.p.length; i += 2) s += Math.hypot(l.p[i] - l.p[i - 2], l.p[i + 1] - l.p[i - 1]); return s; }, all = doc.map.lines.reduce((s, l) => s + px(l), 0);
  return { gauges: doc.gauges.length, level: slots(doc.gauges), rain: doc.rain.length, rainfall: slots(doc.rain), overflows: c.all, known: c.known, shaded: all ? doc.map.lines.filter(l => l.g >= 0).reduce((s, l) => s + px(l), 0) / all : 0 };
}

// ------------------------------------------------------------------ the drawing

const mix = (a, b, f) => a.map((x, i) => Math.round(x + (b[i] - x) * f));
const LOW = [54, 122, 138], MIDL = [116, 200, 214], TOP = [240, 252, 255], SPILL = '#ff8069', RAIN = '140, 190, 255';
const liftRgb = f => (f < .5 ? mix(LOW, MIDL, Math.max(0, f) * 2) : mix(MIDL, TOP, Math.min(1, (f - .5) * 1.6)));

let made = 0;
function mount(el, docs) {
  const id = `ux${++made}`, calm = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
  let doc = docs.latest, t = 0, playing = false, frame = 0, last = 0, picked = null, dead = false, seen = true, speed = 1;
  let view = { w: 0, h: 0, k: 1, x: 0, y: 0, dpr: 1, left: 20, bar: 16 }, hours = [], slotWas = -1, zoom = { s: 1, x: 0, y: 0 }, events = [], shown = { rain: true, level: true, spill: true };
  const $ = s => el.querySelector(s), $$ = s => [...el.querySelectorAll(s)];

  function markup() {
    const span = spanOf(doc), lake = doc.place.kind === 'lake', words = U.upWords(doc), ticks = U.upTicks(doc), pct = x => (x / span * 100).toFixed(2), t0 = t0Of(doc);
    const top = Math.max(4, ...hours.map(h => (h ? h.mm : 0)));
    const on = exSpilling(doc), most = Math.max(1, ...on), foot = `M0 100${on.map((n, i) => `L${i * STEP} ${(100 - n / most * 100).toFixed(1)}L${(i + 1) * STEP} ${(100 - n / most * 100).toFixed(1)}`).join('')}L${span} 100Z`;
    const lead = U.upLead(doc), got = lead ? lead.mm.filter(v => v !== null) : [], lo = Math.min(...got), hi = Math.max(...got), y = v => (92 - (v - lo) / Math.max(100, hi - lo) * 80).toFixed(1);
    const river = lead ? U.upRuns(lead.mm).runs.filter(r => r.length > 1).map(r => `M${r.map(([i, v]) => `${i * STEP} ${y(v)}`).join('L')}`).join('') : '';
    el.innerHTML = `<section class="ux" aria-labelledby="${id}-h"><div class="ux-stage">
      <div class="ux-map"><canvas role="img" aria-label="${esc(`Map of the rivers that lead to ${doc.place.name}, north at the top, with ${n1(doc.gauges.length, 'level gauge')}, ${n1(doc.rain.length, 'rain gauge')} and ${n1(doc.overflows.length, 'storm overflow')}. The figures and the list beside it say the same in words.`)}"></canvas>
        <div class="ux-zoom" role="group" aria-label="Map size"><button type="button" data-z="1" aria-label="Zoom in">+</button><button type="button" data-z="-1" aria-label="Zoom out">−</button></div>
        <p class="ux-pick" aria-live="polite" hidden></p></div>
      <header><p class="ux-tag">Experimental</p><h2 id="${id}-h">${lake ? 'What is flowing into' : 'Upstream of'} ${esc(doc.place.name)}</h2>
        ${docs.replay ? `<div class="ux-seg" role="group" aria-label="Which 48 hours"><button type="button" data-kind="latest" aria-pressed="${doc.kind !== 'replay'}">Latest 48 hours</button><button type="button" data-kind="replay" aria-pressed="${doc.kind === 'replay'}">Highest water in 14 days</button></div>` : ''}</header>
      <div class="ux-side"><p class="ux-clock"><b></b><span></span></p><dl class="ux-now">${exNow(doc, span).map(q => `<div class="is-${q.key}"><dt>${esc(q.k)}</dt><dd><b></b><span></span></dd></div>`).join('')}</dl>
        <div class="ux-layers" role="group" aria-label="Show on the map">${[['rain', 'Rain'], ['level', 'Levels'], ['spill', 'Spills']].map(([k, n]) => `<button type="button" data-layer="${k}" aria-pressed="${shown[k]}"><i class="is-${k}"></i>${n}</button>`).join('')}</div></div>
      <div class="ux-time"><button type="button" class="ux-play" aria-label="Play the 48 hours"><svg viewBox="0 0 24 24" aria-hidden="true"><path class="p" d="M8 5v14l11-7z"/><path class="s" d="M7 5h4v14H7zM13 5h4v14h-4z"/></svg></button>
        <div class="ux-line"><svg viewBox="0 0 ${span} 100" preserveAspectRatio="none" aria-hidden="true">${hours.map((h, i) => (h ? `<rect class="r" x="${i * 60 + 5}" y="${(100 - h.mm / top * 62).toFixed(1)}" width="50" height="${(h.mm / top * 62).toFixed(1)}"/>` : `<rect class="n" x="${i * 60}" y="0" width="60" height="100"/>`)).join('')}<path class="v" d="${river}"/></svg>
          <div class="ux-marks" aria-hidden="true"><svg viewBox="0 0 ${span} 100" preserveAspectRatio="none"><path d="${foot}"/></svg></div>
          <input type="range" min="0" max="${span}" step="${STEP}" aria-label="Time in the 48 hours"><i class="ux-buoy" aria-hidden="true"></i>
          <div class="ux-ticks" aria-hidden="true">${ticks.filter(k => pct(k.t) < 92).map(k => `<span${k.noon ? ' class="noon"' : ''} style="left:${pct(k.t)}%">${k.noon ? '12:00' : esc(k.day)}</span>`).join('')}</div></div>
        <button type="button" class="ux-speed" aria-label="1× speed">1×</button></div></div>
      <div class="ux-below"><div><h3>What happened</h3><p class="ux-sum">${words.map(w => `<span><b>${esc(w.k)}: ${esc(w.b)}</b> ${esc(w.s)}.</span>`).join(' ')}</p>
        ${events.length ? `<ol class="ux-events">${events.map((e, i) => `<li class="is-${e.kind}"><button type="button" data-e="${i}"><time>${esc(`${uk(t0 + e.t * 6e4, { weekday: 'short' })} ${hm(t0 + e.t * 6e4)}`)}</time><span><b>${esc(e.b)}</b> ${esc(e.s)}</span></button></li>`).join('')}</ol>` : '<p>No rise, spill or heavy hour was recorded in these 48 hours. Gaps in the records are listed below.</p>'}</div>
      <div><h3>How to read the map</h3><ul class="ux-key"><li><i class="k-river"></i>River near a gauge: paler and wider as its level climbs through the gauge's typical range</li><li><i class="k-dash"></i>River with no gauge near: not known</li><li><i class="k-rain"></i>Rain in the last hour, at a rain gauge</li><li><i class="k-on"></i>Overflow with a spill reported</li><li><i class="k-maybe"></i>Spill reported, end not known</li><li><i class="k-quiet"></i>No spill reported</li><li><i class="k-none"></i>Monitor offline or no record</li></ul>
        <p class="ux-limit"><b>What this does not tell you.</b> A spill or a rise ${lake ? 'in these rivers' : 'upstream'} does not say when it reaches ${esc(doc.place.name)}, or whether it does. We tested a notice built on upstream gauges and it raised too many false alarms, so nothing here is given an arrival time. With no spill reported, a river can still carry pollution from farms, roads and other sources. This is a record of what was measured and reported. It is not a forecast or advice on swimming.</p>
        <details><summary>All ${n1(doc.overflows.length, 'overflow')}, as a list</summary>${doc.overflows.length ? `<div class="ux-scroll" tabindex="0" role="region" aria-label="All overflows"><table><thead><tr><th scope="col">Overflow</th><th scope="col">Distance</th><th scope="col">In these 48 hours</th></tr></thead><tbody>${doc.overflows.map(o => `<tr><th scope="row">${esc(o.name)}</th><td>${o.km < 1 ? 'under 1' : Math.round(o.km)} km</td><td>${esc(U.upSaid(o, doc))}</td></tr>`).join('')}</tbody></table></div>` : '<p>None is mapped on these rivers.</p>'}</details>
        <details><summary>Where this comes from</summary><p>${Object.entries(doc.polls).map(([c, p]) => `${esc(c)}'s feed was read ${n1(p.n, 'time')} in these 48 hours. The longest time between readings was ${p.longest_gap_h} hours.`).join(' ')} A spill that began and ended between two readings can be missed.${doc.left_out.gauges ? ` ${n1(doc.left_out.gauges, 'more level gauge is', 'more level gauges are')} not shown.` : ''}${doc.left_out.rain ? ` ${n1(doc.left_out.rain, 'more rain gauge is', 'more rain gauges are')} not shown.` : ''}</p><ul>${doc.sources.map(s => `<li><a href="${esc(s.url)}">${esc(s.what)}</a> (${esc(s.kind)}): ${esc(s.who)}. ${esc(s.credit)} ${esc(s.licence)}.</li>`).join('')}</ul></details></div></div></section>`;
  }

  // ---- the canvas. Everything is drawn in the map's own units, then placed by `view` and the reader's zoom.
  function size() {
    const c = $('canvas'), r = c.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1); if (!r.width) return;
    c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr);
    const css = getComputedStyle($('.ux-map')), pad = n => parseFloat(css.getPropertyValue(n)) || 24, L = pad('--l'), R = pad('--r'), T = pad('--t'), B = pad('--b');
    const k = Math.min((r.width - L - R) / doc.map.w, (r.height - T - B) / doc.map.h);
    view = { w: r.width, h: r.height, dpr, k, left: L, bar: pad('--bar'), x: L + (r.width - L - R - doc.map.w * k) / 2, y: T + (r.height - T - B - doc.map.h * k) / 2 };
    zoomTo(zoom.s, zoom.x, zoom.y); draw();
  }
  const X = p => (view.x + p[0] * view.k) * zoom.s + zoom.x, Y = p => (view.y + p[1] * view.k) * zoom.s + zoom.y;
  function zoomTo(s, x, y) {
    s = Math.max(1, Math.min(6, s));
    zoom = { s, x: Math.min(0, Math.max(view.w * (1 - s), x)), y: Math.min(0, Math.max(view.h * (1 - s), y)) };
    const m = $('.ux-map'); m.classList.toggle('zoomed', s > 1); $('[data-z="-1"]').disabled = s <= 1; $('[data-z="1"]').disabled = s >= 6;
  }
  const zoomAt = (f, cx, cy) => { const s = Math.max(1, Math.min(6, zoom.s * f)), q = s / zoom.s; zoomTo(s, cx - (cx - zoom.x) * q, cy - (cy - zoom.y) * q); draw(); };

  function draw(ms = 0) {
    const c = $('canvas'); if (!c || !view.w) return;
    const g = c.getContext('2d'), pulse = playing && !calm() ? (ms % 1600) / 1600 : .35;
    g.setTransform(view.dpr, 0, 0, view.dpr, 0, 0); g.clearRect(0, 0, view.w, view.h); g.lineJoin = g.lineCap = 'round';
    const lifts = doc.gauges.map(q => (shown.level ? exLift(q, t) : null)), trace = p => { g.beginPath(); g.moveTo(X(p), Y(p)); for (let i = 2; i < p.length; i += 2) g.lineTo(X([p[i], p[i + 1]]), Y([p[i], p[i + 1]])); };
    const z = Math.sqrt(zoom.s);
    if (shown.rain) doc.rain.forEach(r => {   // rain first, under the rivers: a soft disc where it was measured, and no farther
      const v = r.low ? null : U.upRain(r, t), x = X(r.xy), y = Y(r.xy);
      if (v) { const R = (22 + 26 * Math.sqrt(v)) * z, f = g.createRadialGradient(x, y, 0, x, y, R), a = Math.min(.75, .28 + v * .09); f.addColorStop(0, `rgba(${RAIN},${a})`); f.addColorStop(.6, `rgba(${RAIN},${a * .45})`); f.addColorStop(1, `rgba(${RAIN},0)`); g.fillStyle = f; g.beginPath(); g.arc(x, y, R, 0, 7); g.fill();
        g.strokeStyle = `rgba(214,232,255,${Math.min(.95, .45 + v * .1)})`; g.lineWidth = 1.4; const n = Math.min(14, 3 + Math.round(v * 2)); g.beginPath();
        for (let i = 0; i < n; i++) { const q = i * 2.39996, d = R * .72 * Math.sqrt((i + .5) / n), fall = calm() || !playing ? 0 : ((ms / 520 + i * .37) % 1) * 9 - 4; const a1 = x + Math.cos(q) * d, b1 = y + Math.sin(q) * d + fall; g.moveTo(a1 + 1.5, b1 - 4); g.lineTo(a1 - 1.5, b1 + 4); } g.stroke(); }
      g.lineWidth = 1.2; g.strokeStyle = `rgba(${RAIN},${v === null ? .5 : .8})`; g.setLineDash(v === null ? [2, 3] : []); g.beginPath(); g.arc(x, y, 3.5, 0, 7); g.stroke(); g.setLineDash([]); });
    for (const pass of [0, 1]) for (const l of doc.map.lines) {
      const f = l.g >= 0 ? lifts[l.g] : null, w = (1 + l.w * 1.15) * z;
      if (f === null) { if (pass) { g.strokeStyle = 'rgba(150,190,196,.55)'; g.lineWidth = Math.max(1, w * .45); g.setLineDash([3, 4]); trace(l.p); g.stroke(); g.setLineDash([]); } continue; }
      const [r, q, b] = liftRgb(f), wide = w * (1 + .75 * Math.max(0, f));
      g.strokeStyle = pass ? `rgb(${r},${q},${b})` : `rgba(${r},${q},${b},${.1 + .14 * Math.max(0, f)})`; g.lineWidth = pass ? wide : wide + 12 * z; trace(l.p); g.stroke();
    }
    if (shown.spill) { const st = doc.overflows.map(o => [o, U.upState(o, t)]), rank = { quiet: 0, off: 1, none: 1, maybe: 2, on: 3 };
      st.sort((a, b) => rank[a[1]] - rank[b[1]]).forEach(([o, s]) => { const x = X(o.xy), y = Y(o.xy);
        if (s === 'quiet') { g.fillStyle = 'rgba(214,240,240,.6)'; g.beginPath(); g.arc(x, y, 1.9 * z, 0, 7); g.fill(); }
        else if (s === 'on') { g.fillStyle = `rgba(255,128,105,${.34 * (1 - pulse)})`; g.beginPath(); g.arc(x, y, (7 + 15 * pulse) * z, 0, 7); g.fill(); g.fillStyle = SPILL; g.strokeStyle = '#07303a'; g.lineWidth = 2; g.beginPath(); g.arc(x, y, 6.5 * z, 0, 7); g.fill(); g.stroke(); }
        else { g.strokeStyle = s === 'maybe' ? SPILL : 'rgba(214,240,240,.6)'; g.lineWidth = s === 'maybe' ? 2 : 1.2; g.setLineDash(s === 'maybe' ? [3, 2.5] : [1.5, 2]); g.beginPath(); g.arc(x, y, (s === 'maybe' ? 5.5 : 3) * z, 0, 7); g.stroke(); g.setLineDash([]); } }); }
    if (shown.level) doc.gauges.forEach((q, i) => { const x = X(q.xy), y = Y(q.xy), v = U.upLevel(q, t), s = 4.2 * z; g.save(); g.translate(x, y); g.rotate(Math.PI / 4); g.beginPath(); g.rect(-s, -s, 2 * s, 2 * s); g.fillStyle = v === null ? '#0b434b' : lifts[i] === null ? '#8fb7bd' : `rgb(${liftRgb(lifts[i])})`; g.fill(); g.lineWidth = 1.6; g.strokeStyle = v === null ? 'rgba(214,240,240,.6)' : '#07303a'; g.setLineDash(v === null ? [2, 2] : []); g.stroke(); g.restore(); });
    g.setLineDash([]);
    const px = X(doc.map.place), py = Y(doc.map.place); g.strokeStyle = '#fff'; g.lineWidth = 2; g.beginPath(); g.arc(px, py, 11, 0, 7); g.stroke(); g.fillStyle = '#fff'; g.beginPath(); g.arc(px, py, 5, 0, 7); g.fill();
    const label = (s, x, y, bold) => { g.font = `${bold ? 700 : 600} ${bold ? 15 : 13}px Figtree, system-ui, sans-serif`; let w = g.measureText(s).width; if (bold && x + 16 + w > view.w - 8 && x - 16 - w < 8) { s = 'This place'; w = g.measureText(s).width; } const right = x + 16 + w > view.w - 8, a = right ? x - 16 - w : x + 16; g.lineWidth = 4; g.strokeStyle = 'rgba(7,48,58,.85)'; g.strokeText(s, a, y + 5); g.fillStyle = '#fff'; g.fillText(s, a, y + 5); };
    label(doc.place.name, px, py, true);
    const lead = U.upLead(doc); if (shown.level && lead && !lead.here && Math.hypot(X(lead.xy) - px, Y(lead.xy) - py) > 40) label(lead.name, X(lead.xy), Y(lead.xy));
    if (picked) { const q = find(picked); if (q) { g.strokeStyle = '#fff'; g.lineWidth = 2; g.beginPath(); g.arc(X(q.xy), Y(q.xy), 14, 0, 7); g.stroke(); if (q !== lead) label(q.name || 'Rain gauge', X(q.xy), Y(q.xy)); } }
    const kmPx = doc.map.per_km * view.k * zoom.s, bar = [1, 2, 5, 10, 20, 50].filter(n => n * kmPx < 110).pop() || 1, bx = view.left, by = view.h - view.bar;
    g.strokeStyle = 'rgba(242,249,248,.8)'; g.lineWidth = 1.5; g.beginPath(); g.moveTo(bx, by - 5); g.lineTo(bx, by); g.lineTo(bx + bar * kmPx, by); g.lineTo(bx + bar * kmPx, by - 5); g.stroke(); g.font = '500 12px Figtree, system-ui, sans-serif'; g.fillStyle = 'rgba(242,249,248,.9)'; g.fillText(`${bar} km`, bx + 6, by - 6);
  }

  // ---- reading one mark
  const find = key => { const a = key[0], i = key.slice(2); return (a === 'g' ? doc.gauges : a === 'r' ? doc.rain : doc.overflows).find(x => x.id === i); };
  const far = q => (q.km === null || q.km === undefined ? 'near here' : `${q.km < 1 ? 'under 1' : q.km < 10 ? q.km.toFixed(1).replace(/\.0$/, '') : Math.round(q.km)} km ${doc.place.kind === 'lake' ? 'away by water' : 'upstream'}`);
  function said(key) {
    const q = find(key);
    if (key[0] === 'g') { const v = U.upLevel(q, t); return `<b>${esc(q.name)}</b> Level gauge${q.river ? `, ${esc(q.river)}` : ''}, ${q.here ? 'at this place' : far(q)}. ${v === null ? 'No reading at this time.' : `${metres(v)}.`}${q.low !== null ? ` Its usual range is ${q.low.toFixed(2)} to ${q.high.toFixed(2)} m.` : ''}`; }
    if (key[0] === 'r') { const v = U.upRain(q, t); return `<b>${esc(q.name || 'Rain gauge')}</b> Rain gauge. ${q.low ? 'It reads far below the others nearby and may be blocked, so it is left out.' : v === undefined ? 'The first hour is not over yet.' : v === null ? 'No whole hour of readings.' : `${v.toFixed(1)} mm in the last whole hour.`}`; }
    return `<b>${esc(q.name)}</b> Storm overflow, ${far(q)}, ${esc(q.company)}. In these 48 hours: ${esc(U.upSaid(q, doc))}.`;
  }
  function pick(key) { picked = key; const p = $('.ux-pick'); p.hidden = !key; if (key) p.innerHTML = said(key); $$('[data-e]').forEach(b => b.classList.toggle('on', !!key && events[+b.dataset.e].key === key)); draw(); }

  // ---- the clock
  function set(to, quiet) {
    const span = spanOf(doc); t = Math.max(0, Math.min(span, to));
    $('.ux-line').style.setProperty('--at', `${t / span * 100}%`);
    const slot = Math.floor(t / STEP) * STEP; if (slot === slotWas) { if (!quiet) draw(); return; } slotWas = slot;   // words change only with a new reading
    const c = U.upClock(doc, slot), ms = t0Of(doc) + slot * 6e4, i = $('.ux-line input');
    $('.ux-clock b').textContent = hm(ms); $('.ux-clock span').textContent = `${dayName(ms)}. ${c.tag}`;
    i.value = slot; i.setAttribute('aria-valuetext', `${c.tag}, ${dayName(ms)}, ${hm(ms)}`);
    exNow(doc, slot, hours).forEach((q, j) => { const d = $$('.ux-now > div')[j]; d.querySelector('b').textContent = q.v; d.querySelector('span').textContent = q.s; });
    let cur = -1; events.forEach((e, j) => { if (e.t <= t) cur = j; }); $$('.ux-events li').forEach((li, j) => { li.classList.toggle('past', j <= cur); });
    if (picked) $('.ux-pick').innerHTML = said(picked);
    if (!quiet) draw();
  }
  function stop() { playing = false; cancelAnimationFrame(frame); const b = $('.ux-play'); if (b) { b.classList.remove('on'); b.setAttribute('aria-label', 'Play the 48 hours'); } }
  // Reduced motion: six hours a step, held, and nothing pulses or falls.
  function tick(ms) {
    if (!playing || dead) return; const dt = Math.min(100, ms - last), slow = calm();
    if (slow) { if (ms - last >= HOLD_MS * 1.6 / speed) { last = ms; set(t + 360); } }
    else { last = ms; if (seen) { set(t + dt / 1000 * spanOf(doc) / PLAY_S * speed, true); draw(ms); } }
    if (t >= spanOf(doc)) { stop(); draw(); return; }
    frame = requestAnimationFrame(tick);
  }
  function play() { if (playing) { stop(); draw(); return; } if (t >= spanOf(doc)) set(0); playing = true; last = performance.now(); const b = $('.ux-play'); b.classList.add('on'); b.setAttribute('aria-label', 'Pause'); frame = requestAnimationFrame(tick); }

  function wire() {
    const map = $('.ux-map'), canvas = $('canvas'), points = new Map(); let from = null, moved = false, gap = 0;
    $('.ux-play').addEventListener('click', play);
    $('.ux-speed').addEventListener('click', e => { speed = speed === 1 ? 2 : speed === 2 ? .5 : 1; e.currentTarget.textContent = `${speed === .5 ? '½' : speed}×`; e.currentTarget.setAttribute('aria-label', `${e.currentTarget.textContent} speed`); });
    $('.ux-line input').addEventListener('input', e => { stop(); set(+e.target.value); });
    $$('[data-kind]').forEach(b => b.addEventListener('click', () => { if (b.getAttribute('aria-pressed') === 'true') return; show(b.dataset.kind); $(`[data-kind="${b.dataset.kind}"]`).focus(); }));
    $$('[data-layer]').forEach(b => b.addEventListener('click', () => { const k = b.dataset.layer; shown[k] = !shown[k]; b.setAttribute('aria-pressed', String(shown[k])); draw(); }));
    $$('[data-z]').forEach(b => b.addEventListener('click', () => zoomAt(b.dataset.z === '1' ? 1.6 : 1 / 1.6, view.w / 2, view.h / 2)));
    $$('[data-e]').forEach(b => b.addEventListener('click', () => { const e = events[+b.dataset.e]; stop(); set(e.t); pick(e.key); $('.ux-stage').scrollIntoView({ block: 'nearest', behavior: calm() ? 'auto' : 'smooth' }); }));
    const at = e => { const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    canvas.addEventListener('pointerdown', e => { points.set(e.pointerId, at(e)); moved = points.size > 1; from = { p: at(e), x: zoom.x, y: zoom.y }; gap = 0; });
    canvas.addEventListener('pointermove', e => {
      if (!points.has(e.pointerId)) return; points.set(e.pointerId, at(e)); const [a, b] = [...points.values()];
      if (b) { const d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (gap) zoomAt(d / gap, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); gap = d; moved = true; }
      else if (Math.hypot(a[0] - from.p[0], a[1] - from.p[1]) > 6) { moved = true; if (zoom.s > 1) { zoomTo(zoom.s, from.x + a[0] - from.p[0], from.y + a[1] - from.p[1]); draw(); } }
    });
    const up = e => { points.delete(e.pointerId); gap = 0; const [a] = [...points.values()]; if (a) from = { p: a, x: zoom.x, y: zoom.y }; };
    ['pointerup', 'pointercancel', 'pointerleave'].forEach(n => canvas.addEventListener(n, up));
    canvas.addEventListener('wheel', e => { if (!e.ctrlKey && !e.metaKey) return; e.preventDefault(); const [x, y] = at(e); zoomAt(Math.exp(-e.deltaY / 200), x, y); }, { passive: false });
    canvas.addEventListener('click', e => { if (moved) return; const [x, y] = at(e);
      const all = [...(shown.level ? doc.gauges.map(q => [`g:${q.id}`, q.xy, 0]) : []), ...(shown.rain ? doc.rain.map(q => [`r:${q.id}`, q.xy, 3]) : []), ...(shown.spill ? doc.overflows.map(o => [`o:${o.id}`, o.xy, ['on', 'maybe'].includes(U.upState(o, t)) ? -6 : 3]) : [])];
      const near = all.map(([k, p, w]) => [Math.hypot(X(p) - x, Y(p) - y), w, k]).filter(q => q[0] < 24).sort((a, b) => a[0] + a[1] - b[0] - b[1])[0]; pick(near && near[2] !== picked ? near[2] : null); });
    map.addEventListener('keydown', e => { if (e.key === 'Escape' && picked) pick(null); });
  }
  function show(kind) {
    stop(); doc = docs[kind]; picked = null; zoom = { s: 1, x: 0, y: 0 }; events = exEvents(doc); hours = U.upRainHours(doc); slotWas = -1; markup(); wire(); speed = 1;
    const lead = U.upLead(doc), p = kind === 'replay' && lead ? U.upEnds(doc.gauges.find(g => g.name === doc.picked.by) || lead) : null;
    set(p ? p.hi[0] * STEP : spanOf(doc), true); size();
  }
  show('latest');
  const ro = typeof ResizeObserver === 'function' ? new ResizeObserver(() => { if (!dead) size(); }) : null; if (ro) ro.observe(el);
  const io = typeof IntersectionObserver === 'function' ? new IntersectionObserver(e => { seen = e[e.length - 1].isIntersecting; }) : null; if (io) io.observe(el);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { if (!dead) draw(); });
  return { at: m => { stop(); set(m); }, show, play, draw, destroy() { dead = true; stop(); if (ro) ro.disconnect(); if (io) io.disconnect(); el.innerHTML = ''; } };
}
const api = { mount, exPeak, exEvents, exTrend, exNow, exSpilling, exLift, exCover };
if (typeof window !== 'undefined') window.UpstreamExplorer = api;
if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
