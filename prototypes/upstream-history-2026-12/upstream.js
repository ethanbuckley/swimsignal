// "What is happening upstream": the river above one place over 48 hours (docs/UPSTREAM-HISTORY-2026-12.md).
// Data: <place>.latest.json and <place>.replay.json, written by scripts/upstream_history/build.py.
//
// - Observed only: measured levels and rain, and what the water companies' feeds reported. Nothing here is modelled.
// - It never says when, or whether, anything upstream reaches the place. The held-out test of an upstream-gauge notice
//   failed (docs/UPSTREAM-1-TEST-2026-12.md), so distances are given and arrival times are not.
// - What is missing is drawn (a grey block, or a dashed ring) and said. It is never drawn as quiet or as zero.
//
// Upstream.mount(element, { latest, replay }) draws it; the returned handle has destroy(). Styles: upstream-history.css.
// In Node (tests/site_upstream.test.cjs) the pure functions are read from the same object.
(function () {
const UP_STEP = 15, UP_PLAY_MS = 260, UP_PLAY_STEP = 30, UP_ROWS = 5;
const upEsc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const upUk = (ms, o) => new Date(ms).toLocaleString('en-GB', { timeZone: 'Europe/London', ...o });
const upTime = ms => upUk(ms, { hour: '2-digit', minute: '2-digit' });
const upWhen = ms => `${upUk(ms, { weekday: 'short', day: 'numeric', month: 'short' }).replace(',', '')}, ${upTime(ms)}`;
const upM = mm => `${(mm / 1000).toFixed(2)} m`;
const upKm = km => (km < 0.95 ? 'under 1 km' : `${km < 10 ? km.toFixed(1).replace(/\.0$/, '') : Math.round(km)} km`);
const upN = (n, one, many) => `${n} ${n === 1 ? one : many || one + 's'}`;

const upT0 = doc => Date.parse(doc.window.from);
const upSpan = doc => doc.window.hours * 60;

// ------------------------------------------------------------------ what the data says at one minute of the window

// A gauge's reading at minute t: the slot at or before it, and only that slot. null is a missing reading.
function upLevel(g, t) {
  const v = g.mm[Math.floor(t / UP_STEP)];
  return v === undefined ? null : v;
}
// Where a level sits against the gauge's usual range: 0 below it, 1 to 3 in its lower, middle and upper third, 4 above.
// null with no reading or no range.
function upShade(g, t) {
  const v = upLevel(g, t);
  if (v === null || g.low === null || g.high === null) return null;
  const f = (v / 1000 - g.low) / (g.high - g.low);
  return f < 0 ? 0 : f > 1 ? 4 : Math.min(3, 1 + Math.floor(f * 3));
}
// Rain in the last whole hour that had ended by minute t. undefined before the first hour is over; null when missing.
const upRain = (r, t) => (t < 60 ? undefined : r.mm[Math.floor(t / 60) - 1]);
// An overflow at minute t. "off" and "none" both mean that no report can be relied on, "maybe" that a spill had been
// reported and its end is not known, "quiet" that the feed was running and reported no spill. Never "clear".
function upState(o, t) {
  if (o.spills.some(s => t >= s.a && t <= s.b)) return 'on';
  if (o.spills.some(s => t > s.b && ((s.maybe !== undefined && t < s.maybe) || s.open))) return 'maybe';
  if (o.offline.some(([a, b]) => t >= a && t <= b)) return 'off';
  return o.feed ? 'quiet' : 'none';
}
// How much of the window a set of [a, b] stretches covers, in minutes, overlaps counted once.
function upCovered(list) {
  let sum = 0, end = -1;
  for (const [a, b] of [...list].sort((x, y) => x[0] - y[0])) { if (b > end) { sum += b - Math.max(a, end); end = b; } }
  return sum;
}
// A spill the feed showed before the window and never again: it may have run into these 48 hours, or stopped before them.
const upSure = s => !(s.before && s.b === 0);
const upSpilled = o => o.spills.some(upSure);
// The counts the summary gives. "unsure": the only spill is one that may have ended before the window began. "blind": no usable record for the whole window, unless a spill was reported in it.
function upCounts(doc) {
  const all = doc.overflows, spilled = all.filter(upSpilled), unsure = all.filter(o => o.spills.length && !upSpilled(o));
  const blind = all.filter(o => !o.spills.length && (!o.feed || upCovered(o.offline) >= upSpan(doc) - 1));
  const partly = all.filter(o => !blind.includes(o) && upCovered(o.offline) > 0);
  return { all: all.length, spilled: spilled.length, unsure: unsure.length, blind: blind.length, partly: partly.length, known: all.length - blind.length };
}
const upEnds = g => {
  const at = g.mm.map((v, i) => [i, v]).filter(p => p[1] !== null);
  return at.length ? { first: at[0], last: at[at.length - 1], hi: at.reduce((a, b) => (b[1] > a[1] ? b : a)), missing: g.mm.length - at.length } : null;
};
// The gauge the summary speaks of: the place's own, else the nearest on its river, else the nearest with readings.
function upLead(doc) {
  const got = doc.gauges.filter(g => upEnds(g));
  const near = got.filter(g => g.km !== null).sort((a, b) => a.km - b.km);
  return got.find(g => g.here) || near.find(g => g.own) || near[0] || null;
}
// The gauges in the order the water meets them: farthest up the river first, the place's own last.
const upOrder = doc => [...doc.gauges].sort((a, b) => (a.km === null) - (b.km === null) || b.km - a.km);
// The rows shown before "Show all": the place's own gauge, its river's, then the nearest.
function upFirstRows(doc, most = UP_ROWS) {
  const rank = [...doc.gauges].sort((a, b) => (b.here - a.here) || ((upEnds(a) ? 0 : 1) - (upEnds(b) ? 0 : 1)) || (b.own - a.own) || a.km - b.km).slice(0, most);
  return new Set(rank.map(g => g.id));
}
// A lake's rivers can come in lower down than the place, so on a lake a distance is "by water" and never "upstream".
const upFrom = (km, doc) => `${upKm(km)} ${doc.place.kind === 'lake' ? 'by water' : 'upstream'}`;
function upGaugeWhere(g, doc) {
  if (g.here && doc.place.kind === 'lake') return 'on the lake';
  return g.km === null ? 'near here' : upFrom(g.km, doc);
}

// ------------------------------------------------------------------ the words

function upWords(doc) {
  const out = [], fit = doc.rain.filter(r => !r.low), full = fit.filter(r => r.mm.every(v => v !== null)), short = fit.length - full.length, low = doc.rain.length - fit.length;
  if (full.length) {
    const sums = full.map(r => r.mm.reduce((a, b) => a + b, 0)), lo = Math.min(...sums), hi = Math.max(...sums);
    const mm = v => (v > 0 && v < 1 ? 'under 1' : String(Math.round(v)));
    out.push({ k: 'Rain', b: hi === 0 ? 'None recorded' : mm(lo) === mm(hi) ? `${mm(hi)} mm` : `${mm(lo)} to ${mm(hi)} mm`.replace(/^u/, 'U'),
      s: `at ${upN(full.length, 'rain gauge')}${short ? `. ${upN(short, 'more has', 'more have')} hours missing, so no total` : ''}${low ? `. ${upN(low, 'more reads', 'more read')} far below the others and may be blocked` : ''}` });
  } else out.push({ k: 'Rain', b: 'No full record', s: doc.rain.length ? `${upN(doc.rain.length, 'rain gauge has', 'rain gauges have')} hours missing` : 'no rain gauge on these rivers' });
  const g = upLead(doc);
  if (g) {
    const e = upEnds(g), d = e.last[1] - e.first[1], part = e.first[0] > 4 || e.last[0] < g.mm.length - 5;
    out.push({ k: doc.place.kind === 'lake' && g.here ? 'Lake level' : 'River level',
      b: Math.abs(d) < 20 ? 'Little change' : `${d > 0 ? 'Up' : 'Down'} ${upM(Math.abs(d))}`,
      s: `at ${g.name}, ${upGaugeWhere(g, doc)}: ${upM(e.first[1])} to ${upM(e.last[1])}${part ? ', with readings missing at one end' : ''}` });
  } else out.push({ k: 'River level', b: 'No readings', s: 'from any gauge on these rivers' });
  const c = upCounts(doc);
  if (!c.all) out.push({ k: 'Storm overflows', b: 'None mapped', s: `within ${doc.reach_km} km ${doc.place.kind === 'lake' ? 'by water' : 'upstream'}` });
  else out.push({ k: 'Storm overflows', b: c.known ? `${c.spilled} of ${c.known} reported a spill` : 'No usable record',
    s: `${c.blind ? `${upN(c.blind, 'more', 'more')} sent no usable record` : 'every overflow sent a record'}${c.partly ? `, and ${c.partly} had gaps` : ''}${c.unsure ? `. ${upN(c.unsure, 'more', 'more')} may have been spilling as the window began` : ''}` });
  return out;
}
function upClock(doc, t) {
  const ms = upT0(doc) + t * 60000;
  if (doc.kind === 'replay') return { tag: 'Replay', when: upWhen(ms) };
  return t >= upSpan(doc) ? { tag: 'Latest', when: upWhen(ms) } : { tag: 'Looking back', when: upWhen(ms) };
}
const UP_SAID = { on: 'Reported a spill', maybe: 'Spill reported, end not known', off: 'Monitor offline', none: 'No live record', quiet: 'No spill reported' };
// An overflow's 48 hours in one line, for the list that stands in for the map.
function upSaid(o, doc) {
  const bits = [];
  const sure = o.spills.filter(upSure);
  if (o.spills.length > sure.length) bits.push('was spilling before these 48 hours, end not known');
  if (sure.length) {
    const mins = sure.reduce((s, x) => s + x.b - x.a, 0), vague = sure.some(s => s.maybe !== undefined || s.open);
    const h = mins < 60 ? `${Math.max(1, mins)} min` : `${(mins / 60).toFixed(1).replace(/\.0$/, '')} h`;
    bits.push(`${upN(sure.length, 'spill')}, ${vague ? 'at least ' : ''}${h} in all`);
  }
  const off = upCovered(o.offline);
  if (off >= upSpan(doc) - 1) bits.push('monitor offline throughout');
  else if (off) bits.push(`monitor offline for ${(off / 60).toFixed(1).replace(/\.0$/, '')} h`);
  if (!o.feed) bits.push('no live record');
  return bits.length ? bits.join('; ') : 'no spill reported';
}

// ------------------------------------------------------------------ the strips: one row each, 48 hours across

// Runs of readings with nothing missing inside, and the runs of missing slots between them, as [from, to] slots.
function upRuns(mm) {
  const runs = [], gaps = []; let r = null, g = null;
  mm.forEach((v, i) => {
    if (v === null) { r = null; if (!g) gaps.push(g = [i, i]); g[1] = i; } else { g = null; if (!r) runs.push(r = []); r.push([i, v]); }
  });
  return { runs, gaps };
}
// Every level row has the same height for the same metres, so a small stream's rise looks small beside the river's.
function upScale(gauges) {
  const spans = gauges.map(g => g.mm.filter(v => v !== null)).filter(v => v.length).map(v => Math.max(...v) - Math.min(...v));
  return Math.max(100, ...spans);
}
const upStrip = (span, h, inner) => `<svg class="uh-strip" viewBox="0 0 ${span} ${h}" preserveAspectRatio="none" aria-hidden="true" focusable="false">${inner}</svg>`;
function upLevelStrip(g, span, scale) {
  const H = 40, { runs, gaps } = upRuns(g.mm), got = g.mm.filter(v => v !== null);
  if (!got.length) return upStrip(span, H, `<rect class="uh-gap" x="0" y="0" width="${span}" height="${H}"/>`);
  const lo = Math.min(...got), y = v => (H - 3 - (v - lo) / scale * (H - 7)).toFixed(1), x = i => i * UP_STEP;
  return upStrip(span, H, gaps.map(([a, b]) => `<rect class="uh-gap" x="${x(a) - UP_STEP / 2}" y="0" width="${x(b - a) + UP_STEP}" height="${H}"/>`).join('')
    + runs.map(r => {
      const p = r.map(([i, v]) => `${x(i)} ${y(v)}`).join('L');
      return r.length > 1 ? `<path class="uh-water" d="M${x(r[0][0])} ${H}L${p}L${x(r[r.length - 1][0])} ${H}Z"/><path class="uh-line" d="M${p}"/>` : `<path class="uh-line" d="M${x(r[0][0]) - 6} ${y(r[0][1])}h12"/>`;
    }).join(''));
}
// Rain by the hour: the middle of the gauges that sent a whole hour. An hour no gauge sent is a grey block.
function upRainHours(doc) {
  return Array.from({ length: doc.window.hours }, (_, i) => {
    const v = doc.rain.filter(r => !r.low).map(r => r.mm[i]).filter(x => x !== null && x !== undefined).sort((a, b) => a - b);
    if (!v.length) return null;
    const m = v.length >> 1;
    return { mm: v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2, hi: v[v.length - 1], n: v.length };
  });
}
function upRainStrip(hours, span) {
  const H = 56, top = Math.max(4, ...hours.map(h => (h ? h.hi : 0))), bar = v => v / top * (H - 4);
  return upStrip(span, H, hours.map((h, i) => (!h ? `<rect class="uh-gap" x="${i * 60}" y="0" width="60" height="${H}"/>`
    : `<rect class="uh-rain-hi" x="${i * 60 + 6}" y="${(H - bar(h.hi)).toFixed(1)}" width="48" height="${bar(h.hi).toFixed(1)}"/><rect class="uh-rain" x="${i * 60 + 6}" y="${(H - bar(h.mm)).toFixed(1)}" width="48" height="${bar(h.mm).toFixed(1)}"/>`)).join(''));
}
function upSpillStrip(o, span) {
  const H = 12, box = (c, a, b) => `<rect class="${c}" x="${a}" y="1" width="${Math.max(0, b - a)}" height="${H - 2}"/>`;
  return upStrip(span, H, `<path class="uh-rest" d="M0 ${H / 2}H${span}"/>` + (o.feed ? '' : box('uh-gap', 0, span)) + o.offline.map(([a, b]) => box('uh-gap', a, b)).join('')
    + o.spills.map(s => (s.maybe !== undefined ? box('uh-maybe', s.b, s.maybe) : s.open ? box('uh-maybe', s.b, span) : '') + box('uh-spill', s.a, s.b)).join(''));
}
// Midnights and noons in UK time, so the day names fall where the day changes.
function upTicks(doc) {
  const out = [], t0 = upT0(doc);
  for (let t = 0; t <= upSpan(doc); t += 60) {
    const h = +upUk(t0 + t * 60000, { hour: '2-digit', hourCycle: 'h23' });
    if (h === 0) out.push({ t, day: upUk(t0 + t * 60000, { weekday: 'short', day: 'numeric' }) });
    else if (h === 12) out.push({ t, noon: true });
  }
  return out;
}

// ------------------------------------------------------------------ the drawing

let upCount = 0;
function mount(el, docs) {
  const id = `uh${++upCount}`, reduced = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
  let doc = docs.latest, t = upSpan(doc), timer = 0, dots = [], allG = false, allO = false, picked = null, k = 1;
  const $ = s => el.querySelector(s), $$ = s => [...el.querySelectorAll(s)];

  function markup() {
    const lake = doc.place.kind === 'lake', span = upSpan(doc), words = upWords(doc), t0 = upT0(doc), first = upFirstRows(doc);
    const scale = upScale(doc.gauges), spilled = doc.overflows.filter(upSpilled), blind = upCounts(doc).blind, hours = upRainHours(doc);
    const feeds = Object.entries(doc.polls).map(([c, p]) => `${c}'s feed was read ${upN(p.n, 'time')} in these 48 hours, and the longest time between readings was ${p.longest_gap_h} hours`);
    const ticks = upTicks(doc), pct = x => `${(x / span * 100).toFixed(2)}%`;
    const row = (key, name, where, strip, extra = '') => `<li class="uh-row${extra}" data-row="${upEsc(key)}"><button type="button" class="uh-name" aria-pressed="false"><b>${upEsc(name)}</b> <span>${upEsc(where)}</span></button><span class="uh-val"></span>${strip}</li>`;
    el.innerHTML = `<section class="uh uh-up" aria-labelledby="${id}-h">
      <h2 id="${id}-h">${lake ? 'What is flowing into the lake' : 'What is happening upstream'}</h2>
      <p class="uh-lede">${doc.kind === 'replay' ? `A replay of 48 hours, ${upEsc(upWhen(t0))} to ${upEsc(upWhen(t0 + span * 60000))}: the highest level at ${upEsc(doc.picked.by)} in the last ${doc.picked.days} days.`
        : `The 48 hours to ${upEsc(upWhen(t0 + span * 60000))}. Every figure was measured or reported. None is a forecast.`}</p>
      ${docs.replay ? `<div class="uh-chips" role="group" aria-label="Which 48 hours">
        <button type="button" class="uh-chip" data-kind="latest" aria-pressed="${doc.kind !== 'replay'}">Last 48 hours</button>
        <button type="button" class="uh-chip" data-kind="replay" aria-pressed="${doc.kind === 'replay'}">Highest in 14 days</button></div>` : ''}
      <dl class="uh-sum">${words.map(w => `<div><dt>${upEsc(w.k)}</dt><dd><b>${upEsc(w.b)}</b> <span>${upEsc(w.s)}</span></dd></div>`).join('')}</dl>
      <div class="uh-ctl"><button type="button" class="uh-play" aria-label="Play the 48 hours"><svg viewBox="0 0 24 24" aria-hidden="true"><path class="uh-i-play" d="M8 5v14l11-7z"/><path class="uh-i-stop" d="M7 5h4v14H7zM13 5h4v14h-4z"/></svg></button>
        <div class="uh-slide"><p class="uh-clock"><b></b> <span></span></p>
        <input type="range" min="0" max="${span}" step="${UP_STEP}" value="${t}" aria-label="Time in the 48 hours"></div></div>
      <div class="uh-two"><div class="uh-mapbox"><div class="uh-map"></div>
        <p class="uh-pick" aria-live="polite"></p>
        <ul class="uh-key" aria-label="Key to the map">
          <li><i class="uh-k-lv"></i>River level, from low to above its usual range</li><li><i class="uh-k-un"></i>River with no gauge near</li>
          <li><i class="uh-k-on"></i>Spill reported</li><li><i class="uh-k-maybe"></i>Spill, end not known</li><li><i class="uh-k-quiet"></i>No spill reported</li><li><i class="uh-k-none"></i>No usable record</li><li><i class="uh-k-rain"></i>Rain in the last hour</li></ul></div>
      <div class="uh-rows">
        <h3>Rain <span>each hour, in mm</span></h3>
        ${doc.rain.length ? `<ul><li class="uh-row uh-r-rain"><span class="uh-name"><b>${upN(doc.rain.filter(r => !r.low).length, 'gauge')}</b> <span>middle one, with the highest behind it</span></span><span class="uh-val"></span>${upRainStrip(hours, span)}</li></ul>` : '<p class="uh-none">There is no rain gauge on these rivers.</p>'}
        <h3>River levels <span>${lake ? 'farthest first' : 'farthest upstream first'}, all to one scale</span></h3>
        ${doc.gauges.length ? `<ul class="uh-levels">${upOrder(doc).map(g => row(`g:${g.id}`, g.name, `${g.river && !g.own ? `${g.river}, ` : ''}${upGaugeWhere(g, doc)}`, upLevelStrip(g, span, scale), first.has(g.id) ? '' : ' uh-more')).join('')}</ul>` : '<p class="uh-none">There is no level gauge on these rivers.</p>'}
        ${doc.gauges.length > first.size ? `<button type="button" class="uh-textbtn" data-all="g">Show all ${doc.gauges.length} gauges</button>` : ''}
        <h3>Storm overflows that reported a spill <span>nearest first</span></h3>
        ${spilled.length ? `<ul class="uh-spills">${spilled.map((o, i) => row(`o:${o.id}`, o.name, upKm(o.km), upSpillStrip(o, span), i < UP_ROWS ? '' : ' uh-more')).join('')}</ul>` : `<p class="uh-none">${doc.overflows.length ? `None reported a spill${blind ? `, but ${blind} of ${doc.overflows.length} sent no usable record` : ''}.` : 'No storm overflow is mapped on these rivers.'}</p>`}
        ${spilled.length > UP_ROWS ? `<button type="button" class="uh-textbtn" data-all="o">Show all ${spilled.length}</button>` : ''}
        <div class="uh-axis" aria-hidden="true">${ticks.map(k2 => `<span class="${k2.noon ? 'noon' : ''}" style="left:${pct(k2.t)}">${k2.noon ? '12:00' : upEsc(k2.day)}</span>`).join('')}</div>
        <p class="uh-gapkey"><i></i>Grey block: no reading, or the monitor was offline.</p>
        <div class="uh-cur" aria-hidden="true"></div></div></div>
      <p class="uh-limit"><b>What this does not tell you.</b> A spill or a rise ${lake ? 'in these rivers' : 'upstream'} does not say when it reaches this place, or whether it does. We tested a notice built on upstream gauges and it raised too many false alarms, so we give distances and no arrival times. A river with no spill reported can still carry pollution from other sources.</p>
      <details class="uh-fold"><summary>All ${upN(doc.overflows.length, 'overflow')} ${lake ? 'that can reach the lake' : 'upstream'}, as a list</summary>${doc.overflows.length ? `<div class="uh-scroll" tabindex="0" role="region" aria-label="All overflows"><table><thead><tr><th scope="col">Overflow</th><th scope="col">Distance</th><th scope="col">In these 48 hours</th></tr></thead><tbody>${doc.overflows.map(o => `<tr><th scope="row">${upEsc(o.name)}</th><td>${upKm(o.km)}</td><td>${upEsc(upSaid(o, doc))}</td></tr>`).join('')}</tbody></table></div>` : '<p>None is mapped.</p>'}</details>
      <details class="uh-fold"><summary>Where this comes from</summary>
        <p>${feeds.length ? `${upEsc(feeds.join('. '))}. A spill that began and ended between two readings can be missed.` : ''} Distances run along the river${doc.place.kind === 'lake' ? ', then straight across the lake' : ''}. Rivers, gauges and overflows are shown up to ${doc.reach_km} km away.${doc.left_out.gauges ? ` ${upN(doc.left_out.gauges, 'more level gauge is', 'more level gauges are')} not shown.` : ''}${doc.left_out.rain ? ` ${upN(doc.left_out.rain, 'more rain gauge is', 'more rain gauges are')} not shown.` : ''}</p>
        <ul>${doc.sources.map(s => `<li><a href="${upEsc(s.url)}">${upEsc(s.what)}</a> (${upEsc(s.kind)}): ${upEsc(s.who)}. ${upEsc(s.credit)} ${upEsc(s.licence)}.</li>`).join('')}</ul></details>
    </section>`;
  }

  // The map is drawn once for its size; moving the clock only changes classes and radii.
  function drawMap() {
    const box = $('.uh-map'), { w, h } = doc.map, wide = box.clientWidth || 340;
    k = Math.max(w / wide, h / 520);
    const px = n => (n * k).toFixed(1), at = p => `cx="${p[0]}" cy="${p[1]}"`;
    const path = p => { let d = `M${p[0]} ${p[1]}`; for (let i = 2; i < p.length; i += 2) d += `L${p[i]} ${p[i + 1]}`; return d; };
    const bar = [1, 2, 5, 10, 20].filter(n => n * doc.map.per_km <= w * 0.3).pop() || 1;
    const [x, y] = doc.map.place, right = x > w * 0.6;
    const n = doc.map.lines.filter(l => l.g >= 0).length;
    box.innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${upEsc(`Map of the rivers that lead to ${doc.place.name}, north at the top, with ${upN(doc.gauges.length, 'level gauge')}, ${upN(doc.rain.length, 'rain gauge')} and ${upN(doc.overflows.length, 'storm overflow')}. ${n ? 'Rivers near a gauge are shaded by its level.' : ''} The rows and the list give the same facts in words.`)}" style="max-height:520px">
      <g class="uh-rivers">${doc.map.lines.map(l => `<path d="${path(l.p)}" data-g="${l.g}" style="stroke-width:${(1 + l.w * 1.1).toFixed(1)}px"${l.g < 0 ? ' class="uh-un"' : ''}/>`).join('')}</g>
      <g class="uh-m-rain">${doc.rain.map(r => `<circle ${at(r.xy)} r="0"/>`).join('')}</g>
      <g class="uh-m-ov">${doc.overflows.map(o => `<circle ${at(o.xy)} r="${px(3)}" class="quiet"/>`).join('')}</g>
      <g class="uh-m-g">${doc.gauges.map(g => `<rect x="${(g.xy[0] - 5 * k).toFixed(1)}" y="${(g.xy[1] - 5 * k).toFixed(1)}" width="${px(10)}" height="${px(10)}" rx="${px(2)}"/>`).join('')}</g>
      <circle class="uh-m-sel" r="${px(12)}" cx="-999" cy="-999"/>
      <circle class="uh-m-ring" ${at([x, y])} r="${px(9)}"/><circle class="uh-m-place" ${at([x, y])} r="${px(4.5)}"/>
      <text class="uh-m-t" x="${x + (right ? -14 : 14) * k}" y="${y + 5 * k}" text-anchor="${right ? 'end' : 'start'}" style="font-size:${px(14)}px;stroke-width:${px(4)}px">${upEsc('This place')}</text>
      <g class="uh-m-bar" style="font-size:${px(12)}px"><path d="M${px(10)} ${h - 10 * k}h${(bar * doc.map.per_km).toFixed(1)}"/><text x="${px(10)}" y="${h - 16 * k}">${bar} km</text></g></svg>`;
    dots = $$('.uh-m-ov circle');
    pick(picked, true);
  }

  const things = () => [...doc.gauges.map(g => ({ key: `g:${g.id}`, xy: g.xy })), ...doc.rain.map(r => ({ key: `r:${r.id}`, xy: r.xy })), ...doc.overflows.map(o => ({ key: `o:${o.id}`, xy: o.xy }))];
  const find = key => { const [a, ...b] = key.split(':'), i = b.join(':'); return [a, (a === 'g' ? doc.gauges : a === 'r' ? doc.rain : doc.overflows).find(x => x.id === i)]; };
  function saidAt(key) {
    const [a, x] = find(key);
    if (a === 'g') {
      const v = upLevel(x, t), r = x.low !== null ? ` Its usual range is ${x.low.toFixed(2)} to ${x.high.toFixed(2)} m.` : '';
      return [x.name, `${x.river ? `${x.river}, ` : ''}${upGaugeWhere(x, doc)}. ${v === null ? 'No reading at this time.' : `${upM(v)}.`}${r}`];
    }
    if (a === 'r') { const v = upRain(x, t); return [x.name || 'Rain gauge', v === undefined ? 'Rain gauge. The first hour is not over yet.' : v === null ? 'Rain gauge. No whole hour of readings.' : x.low ? 'Rain gauge. It reads far below the others nearby and may be blocked, so it is left out.' : `Rain gauge. ${v} mm in the hour to ${upTime(upT0(doc) + Math.floor(t / 60) * 36e5)}.`]; }
    return [x.name, `Storm overflow, ${upFrom(x.km, doc)}, ${x.company}. ${UP_SAID[upState(x, t)]} at this time. In these 48 hours: ${upSaid(x, doc)}.`];
  }
  function pick(key, quiet) {
    picked = key;
    const p = $('.uh-pick'), sel = $('.uh-m-sel');
    $$('.uh-row[data-row] .uh-name').forEach(b => b.setAttribute('aria-pressed', String(b.parentNode.dataset.row === key)));
    if (!key) { if (!quiet || !p.textContent) p.textContent = 'Tap a mark on the map, or a name beside it, to read it.'; return; }
    const [n, s] = saidAt(key), [, x] = find(key);
    p.innerHTML = `<b>${upEsc(n)}</b> ${upEsc(s)}`;
    if (sel) { sel.setAttribute('cx', x.xy[0]); sel.setAttribute('cy', x.xy[1]); }
  }

  function setTime(to) {
    t = Math.max(0, Math.min(upSpan(doc), Math.round(to / UP_STEP) * UP_STEP));
    const c = upClock(doc, t), i = $('.uh-ctl input');
    $('.uh-clock b').textContent = c.tag; $('.uh-clock span').textContent = c.when;
    i.value = t; i.setAttribute('aria-valuetext', `${c.tag}, ${c.when}`);
    i.style.setProperty('--at', `${t / upSpan(doc) * 100}%`);
    $('.uh-cur').style.left = `${t / upSpan(doc) * 100}%`;
    const shade = doc.gauges.map(g => upShade(g, t));
    $$('.uh-rivers path').forEach(p => { const g = +p.dataset.g; if (g >= 0) p.setAttribute('class', shade[g] === null ? 'uh-un' : `s${shade[g]}`); });
    $$('.uh-m-rain circle').forEach((m, j) => { const v = doc.rain[j].low ? null : upRain(doc.rain[j], t); m.setAttribute('class', v === null ? 'none' : ''); m.setAttribute('r', ((v === null ? 5 : v ? 5 + 5 * Math.sqrt(v) : 0) * k).toFixed(1)); });
    dots.forEach((m, j) => { const s = upState(doc.overflows[j], t); if (m.getAttribute('class') !== s) { m.setAttribute('class', s); m.setAttribute('r', ((s === 'on' ? 6.5 : s === 'maybe' ? 5.5 : 3) * k).toFixed(1)); if (s === 'on' || s === 'maybe') m.parentNode.append(m); } });   // a spill is drawn over its quiet neighbours
    $$('.uh-m-g rect').forEach((m, j) => m.setAttribute('class', upLevel(doc.gauges[j], t) === null ? 'none' : ''));
    $$('.uh-row[data-row]').forEach(li => {
      const [a, x] = find(li.dataset.row), v = li.querySelector('.uh-val');
      if (a === 'g') { const l = upLevel(x, t); v.textContent = l === null ? 'no reading' : upM(l); } else { const s = upState(x, t); v.textContent = { on: 'spilling', maybe: 'not known', off: 'offline', none: 'no record', quiet: 'none reported' }[s]; li.classList.toggle('is-on', s === 'on'); }
    });
    const rv = $('.uh-r-rain .uh-val');
    if (rv) { const h = t < 60 ? undefined : upRainHours(doc)[Math.floor(t / 60) - 1]; rv.textContent = h === undefined ? '' : h === null ? 'no reading' : `${h.mm.toFixed(1)} mm`; }
    if (picked) pick(picked, true);
  }

  function stop() {
    clearInterval(timer); timer = 0;
    const b = $('.uh-play'); if (b) { b.classList.remove('on'); b.setAttribute('aria-label', 'Play the 48 hours'); }
  }
  function play() {
    if (timer) return stop();
    if (t >= upSpan(doc)) setTime(0);
    const b = $('.uh-play'); b.classList.add('on'); b.setAttribute('aria-label', 'Pause');
    const slow = reduced();      // with reduced motion the hours step past, six at a time, and nothing slides
    timer = setInterval(() => { setTime(t + (slow ? 360 : UP_PLAY_STEP)); if (t >= upSpan(doc)) stop(); }, slow ? 1500 : UP_PLAY_MS);
  }

  function wire() {
    $('.uh-play').addEventListener('click', play);
    $('.uh-ctl input').addEventListener('input', e => { stop(); setTime(+e.target.value); });
    $$('.uh-chip').forEach(b => b.addEventListener('click', () => { if (b.getAttribute('aria-pressed') !== 'true') { show(b.dataset.kind); $(`.uh-chip[data-kind="${b.dataset.kind}"]`).focus(); } }));
    $$('[data-all]').forEach(b => b.addEventListener('click', () => { if (b.dataset.all === 'g') allG = true; else allO = true; folds(); }));
    $$('.uh-row[data-row] .uh-name').forEach(b => b.addEventListener('click', () => { const key = b.parentNode.dataset.row; if (picked === key) { $('.uh-m-sel').setAttribute('cx', -999); pick(null); } else pick(key); }));
    $('.uh-map').addEventListener('click', e => {
      const s = $('.uh-map svg'), m = s.getScreenCTM(); if (!m) return;
      const x = (e.clientX - m.e) / m.a, y = (e.clientY - m.f) / m.d;
      const near = things().map(q => [Math.hypot(q.xy[0] - x, q.xy[1] - y), q.key]).sort((a, b) => a[0] - b[0])[0];
      if (near && near[0] <= 24 * k) pick(near[1]);
    });
    // The strips read by touch or mouse as well: across moves the clock, up and down still scrolls the page.
    const rows = $('.uh-rows'); let down = false;
    const move = e => { const r = rows.getBoundingClientRect(); setTime((e.clientX - r.left) / r.width * upSpan(doc)); };
    rows.addEventListener('pointerdown', e => { if (e.target.closest('svg') && !e.target.closest('button')) { down = true; stop(); move(e); } });
    rows.addEventListener('pointermove', e => { if (down) move(e); });
    ['pointerup', 'pointercancel', 'pointerleave'].forEach(n => rows.addEventListener(n, () => { down = false; }));
  }
  function folds() {
    el.querySelector('.uh').classList.toggle('all-g', allG); el.querySelector('.uh').classList.toggle('all-o', allO);
    $$('[data-all]').forEach(b => { b.hidden = b.dataset.all === 'g' ? allG : allO; });
  }
  function show(kind) {
    stop(); doc = docs[kind]; picked = null; allG = allO = false;
    markup(); drawMap(); wire(); folds(); pick(null);
    // A replay opens at the high water it was chosen for; the last 48 hours open at the latest reading.
    const lead = kind === 'replay' && doc.gauges.find(g => g.name === doc.picked.by), e = lead && upEnds(lead);
    setTime(e ? e.hi[0] * UP_STEP : upSpan(doc));
  }
  show('latest');
  let wide = 0;
  const ro = typeof ResizeObserver === 'function' ? new ResizeObserver(() => { const w = $('.uh-map').clientWidth; if (w && Math.abs(w - wide) > 4) { wide = w; drawMap(); setTime(t); } }) : null;
  if (ro) ro.observe(el);
  return { show, setTime, stop, destroy() { stop(); if (ro) ro.disconnect(); el.innerHTML = ''; } };
}

const api = { mount, upLevel, upShade, upRain, upState, upCovered, upCounts, upLead, upEnds, upOrder, upFirstRows, upSpilled, upWords, upClock, upSaid, upRuns, upScale, upRainHours, upSpillStrip, upLevelStrip, upTicks };
if (typeof window !== 'undefined') window.Upstream = api;
if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
