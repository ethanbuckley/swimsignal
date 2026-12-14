// The river line's time control (docs/DESIGN.md, "Spill water down the river, hour by hour", 14 December 2026). On a
// river page (src/dipcast/river_pages.py) Play and a slider move the river line from 48 hours before the update to 48
// hours after it, as the spill map's slider does on a spot's page (plume.js, docs/PLUME-MAP-2026-10.md). Each reported
// spill starts at its overflow and its water moves down at the forecast's one speed. A listed place is lit while spill
// water may be at it, and keeps a brick ring for 48 hours once it may have passed, as long as the forecast still counts
// a spill whose water has passed. Nothing here says a place is clean.
//
// The build draws the page as it stood at the update, and this script draws the same at the update
// (tests/test_river_play.py runs both), so the page reads in full without it. It only moves the drawing.
//
// The arithmetic is the spill map's: water released at time a is (t - a) x v below its overflow, so a stretch released
// from a to b lies from (t - b) x v to (t - a) x v below it. Up a stream it first runs the stream's length to the river.
// A spill running at the update is drawn on after it, dashed, as if it kept spilling; spills that start after the update
// are not drawn. Its data are the page's (<script type="application/json" id="rp-data">, river_pages.play_data): times
// in seconds from the update, b null for "as if it kept spilling".
//
// A plain script: in Node the last lines export its functions (tests/site_river_play.test.cjs).

const RP_TZ = 'Europe/London';
const RP_STEP_S = 900;   // the slider's step: 15 minutes, on the clock's quarter hours
const RP_PLAY_H = 8;     // hours of the slider a second of Play moves through, as the spill map's
const RP_SVG = 'http://www.w3.org/2000/svg';
const rpRound = x => Math.floor(x + 0.5);   // as Python's floor(x + 0.5), so the page's words and the build's agree

// "Sat 14:00" in UK time; "Sat 12 Dec 14:00" with the date (plume.js's plumeTime).
function rpClock(ms, withDate = false) {
  const p = new Intl.DateTimeFormat('en-GB', { timeZone: RP_TZ, weekday: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
    ...(withDate ? { day: 'numeric', month: 'short' } : {}) }).formatToParts(new Date(ms));
  const v = t => (p.find(x => x.type === t) || {}).value;
  return withDate ? `${v('weekday')} ${v('day')} ${v('month')} ${v('hour')}:${v('minute')}` : `${v('weekday')} ${v('hour')}:${v('minute')}`;
}
// "6 h after the update", "45 min before the update", "1 day 2 h before the update", "at the update" (plumeFromUpdate).
function rpFromUpdate(s) {
  const m = rpRound(s / 60), a = Math.abs(m);
  if (a < 8) return 'at the update';
  const d = Math.floor(a / 1440), h = rpRound((a - d * 1440) / 60);
  const said = a < 60 ? `${a} min` : [d ? `${d} day${d === 1 ? '' : 's'}` : '', h ? `${h} h` : ''].filter(Boolean).join(' ');
  return `${said} ${m > 0 ? 'after' : 'before'} the update`;
}
// "less than an hour", "5 hours", "3 days" (river_pages.hours).
function rpHours(s) {
  const h = s / 3600;
  if (h < 1) return 'less than an hour';
  const n = rpRound(h);
  return n < 48 ? `${n} hour${n === 1 ? '' : 's'}` : `${rpRound(n / 24)} days`;
}
const rpCount = n => (n === 1 ? 'one overflow' : `${n} overflows`);

// The slider's ends, in seconds from the update, on the clock's quarter hours (plume.js's plumeRange), and where the
// update itself falls on it.
function rpRange(d) {
  const g = d.gen / 1000, min = Math.floor((g - d.back * 3600) / RP_STEP_S) * RP_STEP_S - g;
  const max = Math.ceil((g + d.ahead * 3600) / RP_STEP_S) * RP_STEP_S - g;
  return { min, max, step: RP_STEP_S, steps: Math.round((max - min) / RP_STEP_S), now: Math.round(-min / RP_STEP_S) };
}

// Where spill water may be at t (seconds from the update), one entry per stretch a spill released: on the river from
// from_km to to_km (km from its top), or, while all of it is still on its stream, from_km null. `stream` when some of
// it is still on the stream. Water all past the river's end is left out. As river_pages.play_water.
function rpWater(d, t) {
  const out = [];
  d.o.forEach(([km, toM, rel], o) => {
    for (const [a, b, sure] of rel) {
      if (t <= a) continue;   // not released yet
      const last = b === null ? t : Math.min(b, t);
      const head = (t - a) * d.v - toM, tail = (t - last) * d.v - toM;
      const base = { o, sure: !!sure, age_h: (t - last) / 3600, stream: toM > 0 && tail < 0 };
      if (head <= 0) { out.push({ ...base, from_km: null, to_km: null }); continue; }
      const lo = km + Math.max(0, tail) / 1000;
      if (lo >= d.len) continue;
      out.push({ ...base, from_km: lo, to_km: Math.min(d.len, km + head / 1000) });
    }
  });
  return out;
}
// Each listed place at t: 'at' while water from a spill upstream may be at it, else 'past' (water may have passed it in
// the last d.recent hours), else 'coming' (released and on its way, arriving by the slider's end), else null. eta, in
// seconds, is when the next water released may arrive, for 'past' and 'coming'. As river_pages.play_places.
function rpPlaces(d, t) {
  return d.p.map(([pkm]) => {
    let at = false, past = false, eta = null;
    for (const [km, toM, rel] of d.o) {
      if (km > pkm) continue;   // an overflow below the place
      const lag = (toM + (pkm - km) * 1000) / d.v;
      for (const [a, b] of rel) {
        if (t <= a) continue;
        const arrive = a + lag;
        if (t < arrive) { if (arrive <= d.ahead * 3600) eta = eta === null ? arrive - t : Math.min(eta, arrive - t); continue; }
        if (b === null || t < b + lag) at = true;
        else if (t - (b + lag) <= d.recent * 3600) past = true;
      }
    }
    return at ? { state: 'at', eta: null } : { state: past ? 'past' : eta !== null ? 'coming' : null, eta };
  });
}
// The sentence for the time shown: where spill water may be on the river and up the streams that feed it. As
// river_pages.play_said. Never "clean", "clear" or "safe": with none drawn it says what was reported, not what is in
// the water.
function rpSaid(d, t) {
  const ws = rpWater(d, t), on = new Set(ws.filter(w => w.from_km !== null).map(w => w.o));
  const stream = new Set(ws.filter(w => w.from_km === null && !on.has(w.o)).map(w => w.o));
  let s = `${rpClock(d.gen + t * 1000)} (${rpFromUpdate(t)}): `
    + (on.size ? `Water from ${rpCount(on.size)} may be on the river` : "No reported spill's water is modelled to be on the river");
  if (stream.size) s += `${on.size ? ', and' : '; but'} water from ${rpCount(stream.size)} may be on its way down the streams that feed it`;
  return s + (on.size || stream.size ? '. Model estimate.' : '. That is what the feeds reported, not a measurement of the water.');
}
// Each listed place that spill water may be at, be on its way to or have passed at t, down the river: [name, sentence].
// A place with none is left out, not called clear. As river_pages.play_place_lines.
function rpPlaceLines(d, t) {
  const st = rpPlaces(d, t), out = [];
  for (const i of d.p.map((_, i) => i).sort((i, j) => (d.p[i][0] - d.p[j][0]) || (i - j))) {
    const x = st[i], name = d.p[i][1];
    const soon = x.eta === null ? '' : x.eta < 3600 ? 'in less than an hour' : `in about ${rpHours(x.eta)}`;
    if (x.state === 'at') out.push([name, 'Spill water may be reaching it.']);
    else if (x.state === 'coming') out.push([name, `Spill water may reach it ${soon}.`]);
    else if (x.state === 'past') out.push([name, `Spill water may have passed it in the last ${d.recent} hours${soon ? `, and more may reach it ${soon}` : ''}.`]);
  }
  return out;
}
// As Python's html.escape, so the page's words and the build's are the same bytes.
const rpEsc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#x27;' })[c]);
// The words for the time shown, as HTML: the sentence, then the places' lines (river_pages.play_words).
function rpWords(d, t) {
  const lines = rpPlaceLines(d, t).map(([n, x]) => `<li><b>${rpEsc(n)}</b> ${rpEsc(x)}</li>`).join('');
  return `<p>${rpEsc(rpSaid(d, t))}</p>` + (lines ? `<ul class="rp-pl">${lines}</ul>` : '');
}
// Whether an overflow's spill is running at t, as the feed reported it or as if it kept spilling.
const rpSpilling = (rel, t) => rel.some(([a, b]) => a <= t && (b === null || t < b));

// Draw one river line (an svg.rl the build wrote) at t: the water, each spilled overflow's mark, each place's.
function rpDraw(svg, d, t, doc = document) {
  const y0 = Number(svg.dataset.y0), y1 = Number(svg.dataset.y1), X = Number(svg.dataset.x), L = d.len;
  const y = km => y0 + (L ? km / L : 0) * (y1 - y0), minKm = L / Math.max(y1 - y0, 1);
  const marks = svg.__rp || (svg.__rp = {
    g: svg.querySelector('.rl-wt'), ov: [...svg.querySelectorAll('[data-o]')], pl: [...svg.querySelectorAll('[data-p]')],
  });
  const lines = [];
  // the faintest first, so fresher water is drawn over it; water the feed did not confirm first of all (as the build)
  for (const w of rpWater(d, t).sort((p, q) => (p.sure - q.sure) || (q.age_h - p.age_h))) {
    const op = (0.25 + 0.6 * Math.pow(10, -Math.max(w.age_h, 0) / (d.t90 || 72))).toFixed(2), cls = `water${w.sure ? '' : ' unsure'}`;
    if (w.stream) {   // a short stretch from an overflow up a stream to the river while its water is on the stream
      const m = marks.ov.find(c => Number(c.dataset.o) === w.o), cx = m ? Number(m.getAttribute('cx')) : X;
      if (cx !== X) lines.push([cx, y(d.o[w.o][0]), X, y(d.o[w.o][0]), cls, op]);
    }
    if (w.from_km !== null) lines.push([X, y(w.from_km), X, y(Math.max(w.to_km, w.from_km + minKm)), cls, op]);
  }
  const g = marks.g;
  while (g.children.length < lines.length) g.appendChild(doc.createElementNS(RP_SVG, 'line'));
  lines.forEach(([xa, ya, xb, yb, cls, op], i) => {
    const el = g.children[i];
    el.setAttribute('x1', xa.toFixed(1)); el.setAttribute('y1', ya.toFixed(1)); el.setAttribute('x2', xb.toFixed(1)); el.setAttribute('y2', yb.toFixed(1));
    el.setAttribute('class', cls); el.setAttribute('style', `opacity:${op}`);
  });
  while (g.children.length > lines.length) g.removeChild(g.lastChild);
  for (const c of marks.ov) {
    const cls = rpSpilling(d.o[Number(c.dataset.o)][2], t) ? 'ov-dis' : 'ov-rec';
    if (c.getAttribute('class') !== cls) c.setAttribute('class', cls);
  }
  const st = rpPlaces(d, t);
  for (const p of marks.pl) {
    const s = st[Number(p.dataset.p)].state, cls = `plg${s === 'at' || s === 'past' ? ` ${s}` : ''}`;
    if (p.getAttribute('class') !== cls) p.setAttribute('class', cls);
  }
}

// Wire a river page's control: `host` holds the control, the words and both river lines (wide and phone). Under
// reduced motion there is no Play, only the slider, moved by the reader (as the spill map, docs/PLUME-MAP-2026-10.md).
function rpBind(host, d, win = window) {
  const range = host.querySelector('.rp-range input'), play = host.querySelector('.rp-play');
  const when = host.querySelector('.rp-when'), said = host.querySelector('.rp-said');
  if (!range || !play || !d || !d.o.length) return null;
  const still = win.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const svgs = [...host.querySelectorAll('svg.rl')];
  const { min, step, max } = rpRange(d);
  let t = 0, moved = false, raf = 0, last = 0;
  const draw = (at, speak) => {
    t = at;
    host.classList.add('rp-live');   // the build's drawing of the update gives way to this script's
    for (const svg of svgs) if (svg.getClientRects().length) rpDraw(svg, d, t, win.document);
    const w = `${rpClock(d.gen + t * 1000, true)}, ${rpFromUpdate(t)}`;
    when.textContent = w;
    range.setAttribute('aria-valuetext', w);
    // The words sit under the drawing, so a change in their length never moves it. During Play they follow the
    // drawing with aria-busy set, so a screen reader is told only where Play stops.
    const s = rpWords(d, t);
    if (said.__rp !== s) { said.innerHTML = s; said.__rp = s; }
    said.setAttribute('aria-busy', speak === false ? 'true' : 'false');
  };
  const at = () => min + Number(range.value) * step;
  range.addEventListener('input', () => { moved = true; draw(at()); });
  const stop = () => { win.cancelAnimationFrame(raf); raf = 0; play.textContent = 'Play'; play.setAttribute('aria-pressed', 'false'); draw(at()); };
  // Play keeps its own place on the slider: the slider's value snaps to whole steps, so adding a frame's part of a
  // step to it would move a whole step a frame at 60 Hz (twice the speed meant) and none at 90 or 120 Hz.
  let pos = 0;
  const tick = ts => {
    if (!host.isConnected) return stop();
    pos = Math.min(Number(range.max), pos + (last ? (ts - last) / 1000 * RP_PLAY_H * 3600 / step : 0));
    last = ts;
    range.value = String(Math.round(pos));
    draw(min + pos * step, false);
    if (pos >= Number(range.max)) return stop();
    raf = win.requestAnimationFrame(tick);
  };
  if (still) play.hidden = true;
  play.addEventListener('click', () => {
    if (still) return;   // hidden, and never moving the drawing by itself
    if (raf) return stop();
    // the first Play, and Play at the end, start from 48 hours before the update; after the reader has moved the
    // slider, Play goes on from where they left it
    if (!moved || Number(range.value) >= Number(range.max)) range.value = '0';
    moved = true;
    pos = Number(range.value);
    play.textContent = 'Pause'; play.setAttribute('aria-pressed', 'true'); last = 0;
    raf = win.requestAnimationFrame(tick);
  });
  // a phone turned, or a window narrowed past 620 px: the other river line shows, drawn at the time shown
  const narrow = win.matchMedia('(max-width: 619px)');
  const redraw = () => { if (host.classList.contains('rp-live')) draw(t, false); };
  if (narrow.addEventListener) narrow.addEventListener('change', redraw);
  return { draw, stop, range: { min, max, step } };
}

if (typeof document === 'object' && typeof window === 'object') {
  const host = document.getElementById('rp'), data = document.getElementById('rp-data');
  if (host && data) rpBind(host, JSON.parse(data.textContent), window);
}

if (typeof module === 'object' && module.exports) {
  module.exports = { rpClock, rpFromUpdate, rpHours, rpRange, rpWater, rpPlaces, rpSaid, rpPlaceLines, rpWords, rpEsc, rpSpilling, rpDraw, rpBind,
    RP_STEP_S, RP_PLAY_H };
}
