// SwimSignal Earth, a prototype: the rules. What each layer may show at each hour, and in which words. No page, no map,
// no clock: the hour is always passed in, so the same file always gives the same answer. Tested in
// tests/site_earth_model.test.cjs. window.EarthModel in the page, module.exports in Node.
//
// Three rules hold for every layer:
//   1. a figure has a kind (measured, reported, predicted, estimated, picture), and the kind is always said;
//   2. an hour with no figure says so. Nothing is carried forward, and a missing reading is never drawn as calm;
//   3. nothing is said about when, or whether, water or sewage from upstream reaches a place (docs/UPSTREAM-1-TEST-2026-12.md).
(function () {
'use strict';
const HOUR = 36e5, RECENT_H = 48;
const KINDS = { measured: 'Measured', reported: 'Reported', predicted: 'Predicted', estimated: 'Estimated', picture: 'Picture', listed: 'On record', none: 'Nothing here' };
const LAYERS = [
  { id: 'pollution', name: 'Pollution forecast', short: 'Pollution' }, { id: 'spills', name: 'Sewage spills', short: 'Spills' },
  { id: 'rain', name: 'Rain', short: 'Rain' }, { id: 'levels', name: 'River levels', short: 'Rivers' },
  { id: 'wind', name: 'Wind', short: 'Wind' }, { id: 'temp', name: 'Water temperature', short: 'Water °C' },
  { id: 'notices', name: 'Official ratings and notices', short: 'Official' }, { id: 'satellite', name: 'Lakes from space', short: 'From space' },
  { id: 'upstream', name: 'Water upstream', short: 'Upstream' }];
// The nine layers in three groups, in the order they are listed.
const GROUPS = [['Water quality', ['pollution', 'spills', 'notices']], ['Rivers and weather', ['rain', 'levels', 'wind', 'temp']], ['Wider view', ['upstream', 'satellite']]];
const STORM = ['rain', 'levels', 'spills'];   // what a storm replay opens with
const TRIALS = [{ id: 'riverModel', name: 'River level model', short: 'Trial' }];

const zone = o => new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', ...o });
const F = { day: zone({ weekday: 'short', day: 'numeric', month: 'short' }), time: zone({ hour: '2-digit', minute: '2-digit', hour12: false }), wd: zone({ weekday: 'short' }), d: zone({ day: 'numeric' }),
  date: zone({ day: 'numeric', month: 'long' }), iso: new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit' }) };
const ms = s => Date.parse(s);
const clock = t => F.time.format(t), dayName = t => F.day.format(t).replace(',', ''), isoDay = t => F.iso.format(t), when = t => `${dayName(t)}, ${clock(t)}`;
const isoSaid = iso => F.date.format(ms(iso + 'T12:00Z'));
const nil = v => v === null || v === undefined;

// The hours of a view. "now": the 48 hours before the reading and the 120 after it. "replay": 48 stored hours.
function span(doc, mode) {
  const t0 = mode === 'replay' ? ms(doc.replay.from) : ms(doc.now) - doc.past * HOUR;
  return { t0, n: mode === 'replay' ? 48 : doc.past + doc.ahead, now: mode === 'replay' ? null : doc.past };
}
// Hour i of a view as { t, h }: the time, and in "now" the hours from the reading (negative: before it).
const at = (doc, mode, i) => { const s = span(doc, mode); return { t: s.t0 + i * HOUR, h: mode === 'replay' ? null : i - doc.past }; };

// How old the reading is by the reader's own clock, and whether part of its forecast has already passed. The one rule here
// that needs a clock, so the clock is passed in. A clock set wrong, before the reading, gives no age rather than a false one.
const OLD_H = 6;
function age(doc, clockMs) {
  const h = (clockMs - ms(doc.now)) / HOUR;
  if (!(h >= -.25)) return { hours: null, old: false, passed: false, said: '' };
  const n = h < 1 ? 0 : h < 48 ? Math.floor(h) : Math.floor(h / 24);
  return { hours: h, old: h >= OLD_H, passed: h >= doc.ahead, said: h < 1 ? 'under an hour old' : h < 48 ? `${n} ${n === 1 ? 'hour' : 'hours'} old` : `${n} days old` };
}

// ------------------------------------------------------------------------------------------------ one figure at an hour
const ORDER = { low: 1, moderate: 2, high: 3, 'very high': 4 };
function pollution(p, doc, mode, i) {
  if (mode === 'replay') return { kind: 'none', why: 'No forecast is replayed.' };
  const { t } = at(doc, mode, i), d = p.days.find(x => x[0] === isoDay(t));
  if (!d) return { kind: 'none', why: isoDay(t) < p.days[0][0] ? 'The forecast starts today.' : 'The forecast stops after five days.' };
  if (!(d[1] in ORDER)) return { kind: 'none', plain: true, level: d[1], why: d[2] };
  return { kind: 'predicted', level: d[1], rank: ORDER[d[1]], said: d[2], day: d[0] };
}
// A gauge at an hour. share: where the level stands in the Agency's typical range, 0 at its low and 1 at its high.
const share = (g, m) => nil(m) || nil(g.low) || nil(g.high) || g.high <= g.low ? null : (m - g.low) / (g.high - g.low);
const rangeSaid = x => x === null ? '' : x > 1 ? 'above its usual range' : x < 0 ? 'below its usual range' : x > .66 ? 'high in its usual range' : x < .2 ? 'low in its usual range' : 'within its usual range';
function level(g, doc, mode, i) {
  if (!g.read) return { kind: 'none', why: 'This gauge was not read.' };
  const { t, h } = at(doc, mode, i);
  if (mode !== 'replay' && h > 0) { const a = ahead(g, doc, t); return a || { kind: 'none', why: 'No level is forecast for this gauge.' }; }
  const m = mode === 'replay' ? g.r[i] : g.m[i];
  if (nil(m) && h === 0 && latest(g, doc)) return { kind: 'measured', m: g.last[1], x: share(g, g.last[1]), at: ms(g.last[0]) };
  if (nil(m)) return { kind: 'none', why: 'No reading at this hour.', last: g.last };
  return { kind: 'measured', m, x: share(g, m) };
}
// At the hour the map opens on, and there only, a gauge or sensor that has not sent that hour's figure yet shows its latest
// one, up to LATE_H hours old, with the time it was taken. Many of the Agency's gauges send a few times a day.
const LATE_H = 6;
const latest = (g, doc) => !!g.last && ms(doc.now) - ms(g.last[0]) <= LATE_H * HOUR;
// The site's own river level forecast: one figure a day, one to three days ahead, at the gauges its places read.
function ahead(g, doc, t) {
  const iso = isoDay(t);
  for (const p of doc.places) if (p.gauge && p.gauge.id === g.id) for (const a of p.gauge.ahead) if (a[0] === iso) return { kind: 'predicted', m: a[2], x: share(g, a[2]), band: a[1], change: a[3], day: iso };
  return null;
}
// Rain in the hour that ends at i.
function rainAt(g, doc, mode, i) {
  if (!g.read) return { kind: 'none', why: 'This gauge was not read.' };
  if (mode !== 'replay' && i > doc.past) return { kind: 'none', why: 'A gauge measures; it does not forecast.' };
  const v = i < 1 ? null : (mode === 'replay' ? g.r : g.mm)[i - 1];
  if (nil(v)) return { kind: 'none', why: i < 1 ? 'The hour before this view starts.' : 'No full hour of readings.' };
  return { kind: 'measured', mm: v, low: !!g[mode === 'replay' ? 'low_r' : 'low_mm'] };
}
function sensor(s, doc, mode, i) {
  if (mode === 'replay' || i > doc.past) return { kind: 'none' };
  if (nil(s.c[i])) return i === doc.past && latest(s, doc) ? { kind: 'measured', c: s.last[1], at: ms(s.last[0]) } : { kind: 'none' };
  return { kind: 'measured', c: s.c[i] };
}
function waterTemp(p, doc, mode, i) {
  if (mode === 'replay' || !p.temp) return { kind: 'none', why: 'No water temperature.' };
  const iso = isoDay(at(doc, mode, i).t);
  if (iso === p.temp.date) return { kind: 'estimated', c: p.temp.c, off: p.temp.typical, tested: p.temp.tested };
  const a = p.temp.ahead.find(x => x[0] === iso);
  if (a) return { kind: 'predicted', c: a[1], off: p.temp.ahead_within };
  return { kind: 'none', why: iso < p.temp.date ? 'No estimate is kept for earlier days.' : p.kind === 'lake' ? 'Lake temperature is not forecast.' : 'No figure this far ahead.' };
}
// An overflow at an hour. on: its company reported a spill then. maybe: it had spilled and the end is not known.
// recent: a spill that ended in the 48 hours before. quiet: no spill reported. off, none: nothing can be relied on.
// late: after the last reading of the company's feed.
function spill(o, doc, mode, i) {
  if (!o.feed) return 'none';
  const m = i * 60, polled = (ms(doc.polled) - span(doc, 'now').t0) / 6e4, re = mode === 'replay';
  if (!re && m > polled + 60) return 'late';
  const at_ = re ? m : Math.min(m, polled), ev = (re ? o.rev : o.ev) || [], off = (re ? o.roff : o.off) || [];
  if (ev.some(s => at_ >= s.a && at_ <= s.b && (!s.open || at_ === s.a))) return 'on';
  if (ev.some(s => at_ > s.b && ((s.maybe !== undefined && at_ < s.maybe) || s.open))) return 'maybe';
  if (off.some(q => at_ >= q[0] && at_ <= q[1])) return 'off';
  if (ev.some(s => (s.maybe ?? s.b) <= at_)) return 'recent';
  return 'quiet';
}
const SPILL_SAID = { on: 'Reported a spill', maybe: 'Spilled; the end is not known', recent: 'Not discharging; a spill ended earlier in this view', quiet: 'No spill reported', off: 'Monitor offline', none: 'No live record', late: 'After the last reading' };
function spillCounts(doc, mode, i) {
  const n = { on: 0, maybe: 0, recent: 0, quiet: 0, off: 0, none: 0, late: 0 };
  for (const o of doc.overflows) n[spill(o, doc, mode, i)]++;
  return n;
}

// ------------------------------------------------------------------------------------------------ the forecast grid
const bytes = s => typeof atob === 'function' ? Uint8Array.from(atob(s), c => c.charCodeAt(0)) : new Uint8Array(Buffer.from(s, 'base64'));
function field(f) {
  const n = f.nx * f.ny, a = { u: bytes(f.u), v: bytes(f.v), gust: bytes(f.gust), rain: bytes(f.rain), air: bytes(f.air) }, [s, w, no, e] = f.box;
  const back = { u: x => x - 128, v: x => x - 128, gust: x => x, rain: x => x / 10, air: x => (x - 40) / 2 };
  // One figure at a point, from the four grid points round it; null outside the grid or its hours.
  const get = (k, h, lat, lon) => {
    if (h < 0 || h >= f.hours) return null;
    const x = (lon - w) / (e - w) * (f.nx - 1), y = (no - lat) / (no - s) * (f.ny - 1);
    if (x < 0 || y < 0 || x > f.nx - 1 || y > f.ny - 1) return null;
    const c = Math.min(f.nx - 2, Math.floor(x)), r = Math.min(f.ny - 2, Math.floor(y)), dx = x - c, dy = y - r, g = (rr, cc) => back[k](a[k][h * n + rr * f.nx + cc]);
    return (g(r, c) * (1 - dx) + g(r, c + 1) * dx) * (1 - dy) + (g(r + 1, c) * (1 - dx) + g(r + 1, c + 1) * dx) * dy;
  };
  const cell = (k, h, r, c) => back[k](a[k][h * n + r * f.nx + c]);
  const mean = (k, h) => { if (h < 0 || h >= f.hours) return null; let t = 0; for (let i = 0; i < n; i++) t += back[k](a[k][h * n + i]); return t / n; };
  const most = (k, from = 0, to = f.hours) => { let b = { v: -1 }; for (let h = from; h < to; h++) for (let i = 0; i < n; i++) { const v = back[k](a[k][h * n + i]);
    if (v > b.v) b = { v, h, lat: no - Math.floor(i / f.nx) / (f.ny - 1) * (no - s), lon: w + (i % f.nx) / (f.nx - 1) * (e - w) }; } return b; };
  const wind = (h, lat, lon) => { const u = get('u', h, lat, lon), v = get('v', h, lat, lon); return u === null ? null : { u, v, kmh: Math.hypot(u, v), from: (Math.atan2(-u, -v) * 180 / Math.PI + 360) % 360, gust: get('gust', h, lat, lon) }; };
  return { ...f, get, cell, mean, most, wind };
}
// A place's own hour from the site's hourly weather file: the same figures as on its live page, not read off the grid. The grid
// is for the picture: it samples the 2 km model every 3.5 km, and in the fells it can differ from the place's own square.
// kmh, from, air: at the hour. rain: in the hour that ends then. gust: the strongest in the hour after.
function weather(p, doc, h) {
  const w = p.hourly, j = w ? h + Math.round((ms(doc.now) - ms(w.start)) / HOUR) : -1;
  if (h < 0 || j < 0 || nil(w.wind[j])) return null;
  return { kmh: w.wind[j], from: w.from[j], gust: w.gust[j], air: w.air[j], rain: j > 0 ? w.rain[j - 1] : null, coarse: j > w.coarse_from };
}
const COMPASS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
const compass = d => COMPASS[Math.round(d / 45) % 8];

// ------------------------------------------------------------------------------------------------ a layer at an hour
// { kind, said }: whether the layer has anything at this hour, what kind it is, and one sentence on it.
function layerAt(id, doc, mode, i, picked) {
  const re = mode === 'replay', { t, h } = at(doc, mode, i), none = said => ({ kind: 'none', said });
  if (id === 'pollution') {
    if (re) return none('The replay has no forecast in it. It shows what was measured and reported.');
    if (isoDay(t) < doc.places[0].days[0][0]) return none('The forecast starts today. Nothing is drawn for earlier days.');
    if (isoDay(t) > doc.places[0].days[4][0]) return none('The forecast covers five days. This is past the last one.');
    return { kind: 'predicted', said: `One level for the whole of ${dayName(t)}, not for this hour. Issued ${when(ms(doc.issued))}.` };
  }
  if (id === 'spills') {
    if (!re && t > ms(doc.polled) + HOUR) return none('Single overflows are not forecast. The pollution forecast counts how likely they are to spill.');
    const n = spillCounts(doc, mode, i);
    return { kind: 'reported', said: `${n.on} of ${doc.overflows.length} overflows reported a spill ${!re && t > ms(doc.polled) ? `at the last reading, ${clock(ms(doc.polled))}` : 'at this time'}.${n.off + n.none ? ` ${n.off + n.none} had no usable record.` : ''}` };
  }
  if (id === 'rain') {
    if (!re && h > 0) return { kind: 'predicted', said: `Weather model, in the hour to ${clock(t)}.${h > doc.field.coarse_from ? ' Beyond two days it is a coarser model and a 3-hour average.' : ''}` };
    const got = doc.rain.map(g => rainAt(g, doc, mode, i)), ok = got.filter(x => x.kind === 'measured');
    if (!ok.length) return none(i < 1 ? 'The first hour of rain ends an hour from here.' : 'No rain gauge has a full hour of readings here.');
    return { kind: 'measured', said: `${ok.length} of ${doc.rain.length} gauges, in the hour to ${clock(t)}.` };
  }
  if (id === 'levels') {
    if (!re && h > 0) { const n = doc.gauges.filter(g => ahead(g, doc, t)).length;
      return n ? { kind: 'predicted', said: `One figure for the day at ${n} of ${doc.gauges.length} gauges. The rest have no forecast.` } : none('Levels are forecast for the next three days only, at a few gauges.'); }
    const got = doc.gauges.map(g => level(g, doc, mode, i)).filter(x => x.kind === 'measured'), n = got.length, old = got.filter(x => x.at).length;
    return n ? { kind: 'measured', said: `${n} of ${doc.gauges.length} gauges at ${clock(t)}.${old ? ` ${old} had not sent that hour yet and show their latest reading, up to ${LATE_H} hours old.` : ''}` } : none('No gauge has a reading at this hour.');
  }
  if (id === 'wind') {
    if (re) return none('No wind is stored with the replay.');
    if (h < 0) return none('The wind starts from the reading. Measured wind is not held.');
    return h < doc.field.hours ? { kind: 'predicted', said: `Weather model at ${clock(t)}. Hills and shores change the wind in ways it does not see.` } : none('The wind forecast stops here.');
  }
  if (id === 'temp') {
    if (re) return none('No water temperature is stored with the replay.');
    const s = doc.temps.filter(x => sensor(x, doc, mode, i).kind === 'measured').length, est = doc.places.map(p => waterTemp(p, doc, mode, i)).filter(x => x.kind !== 'none');
    if (!est.length && !s) return none('No figure for this day.');
    const sensors = s ? ` ${s} sensors in streams and rivers, measured and not yet checked by the Agency.` : h > 0 ? '' : doc.temps.length ? ' No sensor has a reading at this hour.' : ' The Environment Agency has no working sensor in this region.';
    if (!est.length) return { kind: 'measured', said: sensors.trim() };
    return est[0].kind === 'estimated' ? { kind: 'estimated', said: `Worked out from air temperature, for the whole day.${sensors}` } : { kind: 'predicted', said: `${est.length} river places, for the whole day. Lakes have no figure ahead.` };
  }
  if (id === 'notices') {
    if (re) return none('Notices are not stored with the replay.');
    const n = doc.places.filter(p => p.official.length).length;
    return { kind: 'listed', said: `${n ? `${n} places have a notice.` : 'No notice is on record for the places here.'} ${doc.official.england === 'advice_unavailable' ? "The Environment Agency's daily advice could not be read, so this is not an all-clear." : ''}`.trim() };
  }
  if (id === 'satellite') return doc.satellite.length ? { kind: 'picture', said: `${doc.satellite.length} lakes, each on its own date, not at the time on the slider.` } : none('No lake here has a picture. SwimSignal keeps them for its larger lakes.');
  if (id === 'upstream') {
    if (!picked) return none('Pick a place to see the water that reaches it.');
    if (!picked.trace) return none(`No river is mapped into ${picked.name}, so nothing can be traced.`);
    return { kind: 'listed', word: 'Mapped', said: `Every mapped river and stream above ${picked.name}, up to 60 km. It shows what is connected, not what is on its way.` };
  }
  if (id === 'riverModel') {
    const r = doc.replay.trial;
    if (!r) return none('Only the River Wharfe replay has it.');
    if (!re) return none('It is in the storm replay only.');
    return i >= r.first ? { kind: 'predicted', word: 'Trial', said: `A trial. Its forecast of ${when(ms(r.issue))}, beside what the gauges then measured.` } : none(`Its forecast was made at ${when(ms(r.issue))}.`);
  }
  return none('');
}
// The trial model's figure at a gauge in the replay: { p10, p50, p90 } in metres, or null.
function trialAt(doc, g, i) {
  const r = doc.replay.trial, f = r && r.gauges[g.id], k = r ? i - r.first : -1;
  return f && k >= 0 && k < f.p50.length ? { p10: f.p10[k], p50: f.p50[k], p90: f.p90[k] } : null;
}

// ------------------------------------------------------------------------------------------------ things worth a look
const near = (names, lat, lon) => { let b = null, d = 1e9; for (const n of names) { const q = Math.hypot(n[1] - lat, (n[2] - lon) * Math.cos(lat * Math.PI / 180)); if (q < d) { d = q; b = n; } } return b ? b[0].split(',')[0] : ''; };
const RISE_H = 6;
// A gauge whose level goes up and down again and again in two days is moved by a tide, a pump or a gate, not by rain:
// four or more turns of a tenth of its range. It is drawn like any other and never picked as the sharpest rise.
function turns(g) { let n = 0, dir = 0, ref = null; for (const m of g.m) { const x = share(g, m); if (x === null) continue; if (ref === null) { ref = x; continue; }
  if (dir >= 0 && x < ref - .1) { n++; dir = -1; ref = x; } else if (dir <= 0 && x > ref + .1) { n++; dir = 1; ref = x; } else if ((dir > 0 && x > ref) || (dir < 0 && x < ref)) ref = x; } return n; }
// Facts picked from the data by fixed rules, each with where and when to look. Never a verdict on the water.
function lookouts(doc, f, names) {
  const out = [], now = doc.past;
  const fresh = doc.gauges.filter(g => g.read && g.last && ms(doc.now) - ms(g.last[0]) <= 3 * HOUR).map(g => ({ g, x: share(g, g.last[1]) })).filter(o => o.x !== null).sort((a, b) => b.x - a.x);
  if (fresh.length) { const { g, x } = fresh[0];
    out.push({ id: 'high', kind: 'measured', head: `${g.river} at ${g.name}`, say: `${g.last[1].toFixed(2)} m at ${clock(ms(g.last[0]))}, ${rangeSaid(x)}. The highest on this map against its own range.`, i: now, layers: ['levels'], at: [g.lat, g.lon], sel: ['gauge', g.id] }); }
  let rise = null;
  for (const g of doc.gauges) if (g.read && turns(g) < 4) for (let i = RISE_H; i <= now; i++) { const a = g.m[i - RISE_H], b = g.m[i]; if (nil(a) || nil(b)) continue; const d = share(g, b) - share(g, a); if (!rise || d > rise.d) rise = { g, d, i, cm: Math.round((b - a) * 100) }; }
  if (rise && rise.d > .1) out.push({ id: 'rise', kind: 'measured', head: `${rise.g.river} rose ${rise.cm} cm in ${RISE_H} hours`, say: `At ${rise.g.name}, by ${when(at(doc, 'now', rise.i).t)}. The sharpest rise on this map in 48 hours against a gauge's own range.`, i: Math.max(0, rise.i - RISE_H), play: RISE_H, layers: ['levels', 'rain'], at: [rise.g.lat, rise.g.lon], sel: ['gauge', rise.g.id] });
  const wet = doc.rain.filter(g => g.read && !g.low_mm).map(g => { const v = g.mm.slice(-24).filter(x => !nil(x)); return { g, n: v.length, mm: v.reduce((a, b) => a + b, 0) }; }).filter(o => o.n >= 22).sort((a, b) => b.mm - a.mm)[0];
  if (wet && wet.mm >= 1) out.push({ id: 'wet', kind: 'measured', head: `${wet.mm.toFixed(1)} mm of rain`, say: `At ${wet.g.name}, in the 24 hours to ${clock(ms(doc.now))}. The most of any gauge on this map.${wet.n < 24 ? ` ${24 - wet.n} of the hours had no reading.` : ''}`, i: now, layers: ['rain'], at: [wet.g.lat, wet.g.lon], sel: ['rain', wet.g.id] });
  const g = f.most('gust'), gt = at(doc, 'now', now + g.h);
  out.push({ id: 'gust', kind: 'predicted', head: `Gusts of ${Math.round(g.v)} km/h`, say: `Near ${near(names, g.lat, g.lon)} on ${dayName(gt.t)} about ${clock(gt.t)}. The strongest in the five-day forecast here.`, i: now + g.h, layers: ['wind'], at: [g.lat, g.lon] });
  let r = { v: -1 }; for (let h = 0; h < f.hours; h++) { const v = f.mean('rain', h); if (v > r.v) r = { v, h }; }
  if (r.v >= .3) { const t = at(doc, 'now', now + r.h + 1).t; out.push({ id: 'rain', kind: 'predicted', head: `Rain most widespread on ${dayName(t)}`, say: `About ${r.v.toFixed(1)} mm an hour across the region near ${clock(t)}. A forecast, so the hour may move.`, i: Math.max(now, now + r.h - 5), play: 12, layers: ['rain', 'pollution'], at: null }); }
  const n = spillCounts(doc, 'now', now);
  out.push({ id: 'spills', kind: 'reported', head: n.on ? `${n.on} ${n.on === 1 ? 'overflow' : 'overflows'} reported spilling` : 'No overflow reported spilling', say: `At ${clock(ms(doc.polled))}. ${n.recent + n.maybe} more spilled in the 48 hours before. Every other mark is a monitor with no spill reported, or no record.`, i: now, layers: ['spills'], at: null });
  if (doc.satellite.length) { const s = [...doc.satellite].sort((a, b) => a.date < b.date ? 1 : -1)[0];
    out.push({ id: 'space', kind: 'picture', head: `${s.lake} from space`, say: `Taken on ${isoSaid(s.date)}, the newest clear picture here.`, i: now, layers: ['satellite'], box: s.box }); }
  return out;
}
// The 48 hours of the replay in one sentence, from its own figures.
function stormSaid(doc) {
  const wet = doc.rain.filter(g => g.read && !g.low_r).map(g => ({ g, n: g.r.filter(x => !nil(x)).length, mm: g.r.reduce((a, b) => a + (b || 0), 0) })).filter(o => o.n >= 44).sort((a, b) => b.mm - a.mm)[0];
  const over = doc.gauges.filter(g => g.read && Math.max(...g.r.map(m => share(g, m) ?? -9)) > 1).length, sp = doc.overflows.filter(o => (o.rev || []).length).length;
  return { from: ms(doc.replay.from), to: ms(doc.replay.to), over, spilled: sp, wet: wet ? { name: wet.g.name, mm: wet.mm } : null,
    say: `${wet ? `Up to ${wet.mm.toFixed(0)} mm of rain, at ${wet.g.name}. ` : ''}${over} river ${over === 1 ? 'gauge' : 'gauges'} went above ${over === 1 ? 'its' : 'their'} usual range. ${sp} overflows reported a spill.` };
}
// Guided stories: a few stops, each a time, a set of layers and a sentence made from the region's own figures. A stop is left
// out when its figures are not there. They say what was recorded and when, never that one thing caused another.
function stories(doc, f, names) {
  const out = [], T = i => when(at(doc, 'replay', i).t), strip = rainStrip(doc, f, 'replay'), stop = [];
  let wet = null; strip.forEach((x, i) => { if (x && (!wet || x.v > wet.v)) wet = { v: x.v, i }; });
  if (wet && wet.v > 0) stop.push({ mode: 'replay', i: wet.i, layers: ['rain'], head: 'The heaviest hour of rain', say: `In the hour to ${T(wet.i)} the gauges here averaged ${wet.v.toFixed(1)} mm. A bigger circle is more rain.` });
  let r = null; for (const g of doc.gauges) if (g.read && !/reservoir/i.test(g.name) && turns({ ...g, m: g.r }) < 4) for (let i = 12; i <= 48; i++) { const a = share(g, g.r[i - 12]), b = share(g, g.r[i]); if (a !== null && b !== null && (!r || b - a > r.d)) r = { d: b - a, g, i }; }
  if (r && r.d > .1) stop.push({ mode: 'replay', i: r.i, from: r.i - 12, layers: ['rain', 'levels'], at: [r.g.lat, r.g.lon], sel: ['gauge', r.g.id], head: `${r.g.river} rose ${Math.round((r.g.r[r.i] - r.g.r[r.i - 12]) * 100)} cm in 12 hours`, say: `At ${r.g.name}, by ${T(r.i)}. It was the sharpest rise on this map in the replay, against each gauge's own range.` });
  let sp = { n: 0, i: 0 }; for (let i = 0; i <= 48; i++) { const n = spillCounts(doc, 'replay', i).on; if (n > sp.n) sp = { n, i }; }
  if (sp.n) { const c = spillCounts(doc, 'replay', sp.i); stop.push({ mode: 'replay', i: sp.i, layers: ['spills', 'levels'], head: `${sp.n} overflows reported a spill at once`, say: `At ${T(sp.i)}, the most in these 48 hours. ${c.off + c.none ? `${c.off + c.none} more had no usable record, so the true number may be higher.` : ''}`.trim() });
    const e = spillCounts(doc, 'replay', 48), hi = doc.gauges.filter(g => (level(g, doc, 'replay', 48).x ?? 0) > 1).length; stop.push({ mode: 'replay', i: 48, layers: ['spills', 'levels'], head: 'Where it stood at the end', say: `At ${T(48)}, ${e.on} ${e.on === 1 ? 'overflow' : 'overflows'} still reported a spill, and ${hi} ${hi === 1 ? 'gauge was' : 'gauges were'} above ${hi === 1 ? 'its' : 'their'} usual range. These records do not show what reached any swimming place.` }); }
  stop.sort((a, b) => a.i - b.i);
  if (stop.length > 1) out.push({ id: 'storm', kind: 'replay', name: `Follow the storm of ${dayName(ms(doc.replay.from)).slice(4)}`, stops: stop });
  const p = doc.places.find(x => x.id === doc.opens_on), now = doc.past, up = [];
  if (p && p.trace) { const s = pollution(p, doc, 'now', now), g = p.gauge && doc.gauges.find(x => x.id === p.gauge.id), here = doc.overflows.filter(o => p.trace.overflows.includes(o.id)), n = here.filter(o => spill(o, doc, 'now', now) === 'on').length, short = p.name.replace(/^(River \w+|Windermere), /, '');
    const base = { mode: 'now', i: now, sel: ['place', p.id] };
    up.push({ ...base, layers: ['upstream'], fit: true, head: `The water above ${short}`, say: 'Every mapped river and stream that drains to it, up to 60 km. Rain that falls beside any of these lines can end up in one of them.' });
    if (here.length) up.push({ ...base, layers: ['upstream', 'spills'], fit: true, head: `${here.length} monitored overflows ${here.length === 1 ? 'is' : 'are'} on that water`.replace('overflows is', 'overflow is'), say: `${n || 'None'} of them reported a spill at the last reading, ${when(ms(doc.polled))}. This says nothing about when, or whether, a spill reaches ${short}.` });
    const x = g && level(g, doc, 'now', now); if (x && x.kind === 'measured') up.push({ ...base, layers: ['upstream', 'levels'], at: [p.lat, p.lon], head: `The nearest gauge read ${x.m.toFixed(2)} m`, say: `${g.river} at ${g.name}, ${when(x.at || ms(doc.now))}${x.x === null ? '' : `, ${rangeSaid(x.x)}`}.` });
    if (s.kind === 'predicted') up.push({ ...base, layers: ['pollution'], at: [p.lat, p.lon], head: `The forecast for ${dayName(ms(doc.now))}: ${s.level} risk`, say: 'One level for the whole day, worked out from rain and sewage records. It is an estimate, not a water test.' });
    out.push({ id: 'upstream', kind: 'listed', name: `What drains to ${short}`, stops: up }); }
  const l = Object.fromEntries(lookouts(doc, f, names).map(x => [x.id, x])), next = ['gust', 'rain'].map(k => l[k]).filter(Boolean).sort((a, b) => a.i - b.i).map(x => ({ mode: 'now', i: x.id === 'rain' ? x.i + 5 : x.i, layers: x.layers, at: x.at, head: x.head, say: x.say }));
  const worst = doc.places.flatMap(q => q.days.map(d => ({ q, d, r: ORDER[d[1]] || 0 }))).sort((a, b) => b.r - a.r || (a.d[0] < b.d[0] ? -1 : 1))[0];
  if (worst && worst.r > 1) { const same = doc.places.filter(q => q.days.some(d => d[0] === worst.d[0] && d[1] === worst.d[1])).length; next.push({ mode: 'now', i: worst.d[0] === isoDay(ms(doc.now)) ? now : Math.round((ms(worst.d[0] + 'T12:00Z') - at(doc, 'now', 0).t) / HOUR), layers: ['pollution'], at: null, head: `The highest pollution level is ${worst.d[1]}`, say: `${same} of the ${doc.places.length} places here ${same === 1 ? 'has' : 'have'} it on ${dayName(ms(worst.d[0] + 'T12:00Z'))}. Each level is for a whole day.` }); }
  next.sort((a, b) => a.i - b.i);
  if (next.length > 1) out.push({ id: 'next', kind: 'predicted', name: 'Look at the next five days', stops: next });
  return out;
}
// Rain across the region for each hour of a view: { v, kind } or null. Measured: the mean of the gauges with that hour, when at
// least half have it. Predicted: the mean of the weather model's grid. The two are different things and are drawn differently.
function rainStrip(doc, f, mode) {
  const s = span(doc, mode), out = [];
  for (let i = 0; i <= s.n; i++) {
    if (mode !== 'replay' && i > doc.past) { const v = f.mean('rain', i - doc.past - 1); out.push(v === null ? null : { v, kind: 'predicted' }); continue; }
    const got = doc.rain.map(g => rainAt(g, doc, mode, i)).filter(x => x.kind === 'measured' && !x.low);
    out.push(got.length && got.length >= doc.rain.length / 2 ? { v: got.reduce((a, x) => a + x.mm, 0) / got.length, kind: 'measured' } : null);
  }
  return out;
}
// Google's encoded polyline, as the trace files hold them: [[lat, lon], ...].
function decode(s) { const out = []; let i = 0, la = 0, lo = 0; const next = () => { let r = 0, b, k = 0; do { b = s.charCodeAt(i++) - 63; r |= (b & 31) << k; k += 5; } while (b >= 32); return r & 1 ? ~(r >> 1) : r >> 1; };
  while (i < s.length) { la += next(); lo += next(); out.push([la / 1e5, lo / 1e5]); } return out; }

const api = { HOUR, OLD_H, age, LATE_H, KINDS, LAYERS, GROUPS, STORM, TRIALS, ORDER, SPILL_SAID, RECENT_H, span, at, pollution, share, rangeSaid, level, ahead, rainAt, sensor, waterTemp, spill, spillCounts, field, compass, weather, turns, layerAt, trialAt, lookouts, stories, stormSaid, rainStrip, decode, clock, dayName, isoDay, isoSaid, when, ms, nil, wd: t => F.wd.format(t), dnum: t => F.d.format(t) };
if (typeof module === 'object' && module.exports) module.exports = api; else window.EarthModel = api;
})();
