// SwimSignal, the hours that fit a swimmer's own limits (docs/WEEKEND-2026-12.md). window.PVWindow, or require().
// The one home of the rule, so that a page and a message cannot disagree. No page, DOM, storage or network code.
//
// find(place, limits, now) is a pure function.
//   place: {
//     advice: 'read' | 'none' | 'unread' | 'unchecked' | 'restricts'
//         'read' read today, 'none' no routine advice is read for this place, 'unread' it is read routinely but not today
//         (a designated river bathing water), 'unchecked' this page does not look at warnings (beaches).
//     levels: true where the place has a pollution risk level (rivers and lakes), false for a beach (where waves count),
//     staleLevels: true where the levels are too old to use,
//     days: [{ date: 'YYYY-MM-DD', level: 'low'|'moderate'|'high'|'very high'|null, sunrise: 'HH:MM', sunset: 'HH:MM' }],
//     hours: [{ t: ms at the start of the hour, wind: km/h, gust: km/h, rain: mm, air: °C, waves: m }], null where unknown,
//     madeAt: ms, when the weather was made
//   }
//   limits: { level: 'low'|'moderate'|'', wind: mph, gust: mph, rain: mm, air: °C, waves: m }; 0 or null is no limit,
//           except rain, where 0 is "none".
//   returns { days: [day], best: day | null }, a day being
//     { date, state: 'window' | 'none' | 'cannot' | 'advised', from: '10:00', to: '13:00', start: ms, end: ms,
//       figures: { level, wind, gust, rain, air, waves }, outside: ['wind to 22 mph'], missing: ['waves'],
//       announce: true only where a message may call it a good window }
//   'window': at least two daylight hours in a row are within every limit. 'cannot': a figure a limit needs is not there,
//   so nothing is claimed either way. best: the window with the lowest risk level, then the smallest waves, then the
//   lightest wind, then the soonest. It is a choice among this one place's days, never between places.
(function () {
'use strict';
const RANK = { low: 0, moderate: 1, high: 2, 'very high': 3 };
const DEFAULTS = { level: 'moderate', wind: 15, gust: 0, rain: 1, air: null, waves: 0.5 };
const MIN_HOURS = 2, WEATHER_KEEP = 24 * 36e5, HOUR = 36e5;
const nil = v => v === null || v === undefined || Number.isNaN(v);
const mph = k => (nil(k) ? null : Math.round(k * 0.621371));
const UK = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
const ukParts = t => { const p = Object.fromEntries(UK.formatToParts(t).map(x => [x.type, x.value])); return { date: `${p.year}-${p.month}-${p.day}`, clock: `${p.hour}:${p.minute}` }; };
const mins = c => +c.slice(0, 2) * 60 + +c.slice(3, 5);

// The limits on a single hour. Rain is a total over the window, so it is added up there.
const CHECKS = [
  ['wind', L => !!L.wind, h => mph(h.wind), (v, L) => v <= L.wind, v => `wind to ${v} mph`, 'wind', Math.max],
  ['gust', L => !!L.gust, h => mph(h.gust), (v, L) => v <= L.gust, v => `gusts to ${v} mph`, 'gusts', Math.max],
  ['waves', L => !!L.waves, h => h.waves, (v, L) => v <= L.waves, v => (v < 0.05 ? 'hardly any waves' : `waves to ${v.toFixed(1)} m`), 'waves', Math.max],
  ['air', L => !nil(L.air) && L.air !== '', h => h.air, (v, L) => v >= L.air, v => `air down to ${Math.round(v)} °C`, 'air temperature', Math.min],
];
const rainLimit = L => !nil(L.rain) && L.rain !== '';
const rainOk = (v, L) => (L.rain === 0 ? v < 0.05 : v <= L.rain + 1e-9);
const rainSaid = v => (v < 0.05 ? 'no rain' : `${v.toFixed(1)} mm of rain`);
const round1 = v => Math.round(v * 10) / 10;

// The longest run of hours (each already within the hourly limits) whose rain total keeps to the limit.
function longest(run, L) {
  let best = null;
  for (let a = 0; a < run.length; a++) {
    let rain = 0;
    for (let b = a; b < run.length; b++) {
      rain += rainLimit(L) ? run[b].rain : 0;
      if (rainLimit(L) && !rainOk(round1(rain), L)) break;
      const n = b - a + 1, got = { hours: run.slice(a, b + 1), rain: round1(rain) };
      if (n >= MIN_HOURS && (!best || n > best.hours.length || (n === best.hours.length && got.rain < best.rain))) best = got;
    }
  }
  return best;
}

function dayOf(place, d, L, now) {
  const out = { date: d.date, state: 'cannot', from: null, to: null, start: null, end: null, figures: {}, outside: [], missing: [], announce: false };
  // Once today's daylight has gone nothing else matters about today.
  if (ukParts(now).date === d.date && d.sunset && mins(ukParts(now).clock) + 60 > mins(d.sunset)) return { ...out, state: 'none', outside: ['no daylight left'] };
  if (place.advice === 'restricts') return { ...out, state: 'advised' };
  const useLevel = place.levels && !!L.level;
  if (useLevel) {
    if (place.staleLevels || !(d.level in RANK)) out.missing.push('current risk level');
    else if (RANK[d.level] > RANK[L.level]) return { ...out, state: 'none', outside: [`${d.level} risk level`] };
  }
  if (!nil(place.madeAt) && now - place.madeAt > WEATHER_KEEP) return { ...out, missing: ['current weather forecast'] };
  if (!d.sunrise || !d.sunset) return { ...out, missing: [...out.missing, 'daylight times'] };
  const light = place.hours.filter(h => {
    if (h.t + HOUR <= now) return false;
    const p = ukParts(h.t); return p.date === d.date && mins(p.clock) >= mins(d.sunrise) && mins(p.clock) + 60 <= mins(d.sunset);
  });
  if (!light.length) return ukParts(now).date === d.date ? { ...out, state: 'none', outside: ['no daylight left'] }
    : { ...out, missing: [...out.missing, 'forecast this far ahead'] };
  // Waves are asked about at beaches only: there is no wave forecast for a river or a lake.
  const on = CHECKS.filter(c => c[1](L) && (c[0] !== 'waves' || !place.levels)), gaps = new Set(), broke = new Map(), runs = [[]];
  for (const h of light) {
    let fits = true;
    for (const [key, , get, ok, , name, worst] of on) {
      const v = get(h);
      if (nil(v)) { gaps.add(name); fits = false; } else if (!ok(v, L)) { fits = false; broke.set(key, broke.has(key) ? worst(broke.get(key), v) : v); }
    }
    if (rainLimit(L) && nil(h.rain)) { gaps.add('rain'); fits = false; }
    const run = runs[runs.length - 1];
    if (!fits) { if (run.length) runs.push([]); continue; }
    if (run.length && h.t - run[run.length - 1].t !== HOUR) runs.push([h]); else run.push(h);
  }
  const got = runs.map(r => longest(r, L)).filter(Boolean).sort((a, b) => b.hours.length - a.hours.length || a.rain - b.rain)[0];
  if (!got) {
    for (const [key, , , , say] of on) if (broke.has(key)) out.outside.push(say(broke.get(key)));
    if (rainLimit(L) && !gaps.has('rain')) {
      const total = round1(light.reduce((s, h) => s + h.rain, 0));
      if (!rainOk(total, L)) out.outside.push(rainSaid(total));
    }
    out.missing.push(...gaps);
    // Nothing missing, or every hour broke a limit anyway: there is no window. Otherwise a gap may be hiding one.
    const hidden = light.some(h => on.every(([, , get, ok]) => nil(get(h)) || ok(get(h), L)) && (on.some(([, , get]) => nil(get(h))) || (rainLimit(L) && nil(h.rain))));
    if (!out.missing.length || (!hidden && !out.missing.includes('current risk level'))) out.state = 'none';
    if (out.state === 'none' && !out.outside.length) out.outside.push('not two hours in a row within your limits');
    return out;
  }
  const hs = got.hours, first = ukParts(hs[0].t), last = ukParts(hs[hs.length - 1].t + HOUR);
  const figures = useLevel && d.level in RANK ? { level: d.level } : {};
  // Wind and waves are always said; gusts and air only where the swimmer set a limit on them.
  for (const [key, set, get, , , , worst] of CHECKS) { if (!set(L) && (key === 'gust' || key === 'air')) continue; const a = hs.map(get).filter(v => !nil(v)); if (a.length === hs.length) figures[key] = worst(...a); }
  if (hs.every(h => !nil(h.rain))) figures.rain = round1(hs.reduce((s, h) => s + h.rain, 0));
  const state = out.missing.length || place.advice === 'unread' ? 'cannot' : 'window';
  return { ...out, state, from: first.clock, to: last.clock, start: hs[0].t, end: hs[hs.length - 1].t + HOUR, figures,
    missing: place.advice === 'unread' ? [...out.missing, 'official advice'] : out.missing,
    // A place whose warnings are not looked at (a beach) is never announced as a good window.
    announce: state === 'window' && (place.advice === 'read' || place.advice === 'none') };
}

const order = d => [RANK[d.figures.level] ?? 0, d.figures.waves ?? 0, d.figures.wind ?? 999, d.start];
function find(place, limits, now) {
  const L = { ...DEFAULTS, ...limits }, days = place.days.map(d => dayOf(place, d, L, now));
  const best = days.filter(d => d.state === 'window').sort((a, b) => { const x = order(a), y = order(b); for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return x[i] - y[i]; return 0; })[0] || null;
  return { days, best };
}

// The reason, in plain words: "low risk level, wind to 9 mph, no rain".
function why(d) {
  const f = d.figures, out = f.level ? [`${f.level} risk level`] : [];
  for (const [key, , , , say] of CHECKS) if (!nil(f[key]) && key !== 'air') out.push(say(f[key]));
  if (!nil(f.rain)) out.push(rainSaid(f.rain));
  if (!nil(f.air)) out.push(`air down to ${Math.round(f.air)} °C`);
  return out.join(', ');
}

// Turning the site's files into a place's hours and daylight.
// From an hourly file (data/hourly/<id>.json or water/hours/<id>.json), and for a beach the waves on its page (data-co).
function hoursFrom(doc, co) {
  if (!doc || !doc.hourly) return [];
  const t0 = Date.parse(doc.start), H = doc.hourly, at = (k, i) => (H[k] && !nil(H[k][i]) ? H[k][i] : null);
  return Array.from({ length: doc.hours }, (_, i) => {
    const t = t0 + i * HOUR, k = co ? Math.round(t / 1000 - co.start) / 3600 : -1;
    return { t, wind: at('wind', i), gust: at('gust', i), rain: at('rain', i), air: at('air', i), waves: k >= 0 && k < co.hours && co.h && !nil(co.h[k]) ? co.h[k] : null };
  });
}
const daysFrom = (doc, dates, levelOn) => dates.map(date => { const sun = ((doc && doc.light) || []).find(x => x.date === date) || {}; return { date, level: levelOn ? levelOn(date) : null, sunrise: sun.sunrise, sunset: sun.sunset }; });

// A place record from what a caller knows. o: { restricts, unread, staleLevels, beach, dates, levelOn(date), doc (the
// hourly file), co (a beach page's data-co) }.
function record(o) {
  return { advice: o.restricts ? 'restricts' : o.beach ? 'unchecked' : o.unread ? 'unread' : 'none', levels: !o.beach, staleLevels: !!o.staleLevels,
    days: daysFrom(o.doc, o.dates, o.beach ? null : o.levelOn), hours: hoursFrom(o.doc, o.co), madeAt: o.doc && o.doc.made_at ? Date.parse(o.doc.made_at) : null };
}

// Somewhere else, when a place does not fit. The candidates: the nearest within reach, nearest first. spots: anything
// with id, lat and lon. Then, of those with their records, the ones whose day may be announced, still nearest first.
const NEAR_MILES = 15, LOOKED = 12, SHOWN = 3;
const miles = (a, b) => { const r = Math.PI / 180, x = Math.sin((b.lat - a.lat) * r / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin((b.lon - a.lon) * r / 2) ** 2; return 7917.5 * Math.asin(Math.sqrt(x)); };
const candidates = (from, spots) => spots.filter(s => s.id !== from.id).map(spot => ({ spot, miles: miles(from, spot) }))
  .filter(o => o.miles <= NEAR_MILES).sort((a, b) => a.miles - b.miles).slice(0, LOOKED);
// list: [{ spot, miles, place (a record) }] from candidates(); date: the day wanted. keep: which days count. A beach is
// never announced, so its page asks for every window and leaves out the beaches whose pages carry official advice.
const fitting = (list, limits, now, date, keep = d => d.announce) => list.map(o => ({ ...o, day: find(o.place, limits, now).days.find(d => d.date === date) }))
  .filter(o => o.day && keep(o.day)).slice(0, SHOWN);

const api = { DEFAULTS, RANK, MIN_HOURS, NEAR_MILES, find, why, record, candidates, fitting, hoursFrom, daysFrom, ukParts, mph };
if (typeof module === 'object' && module.exports) module.exports = api; else (typeof window !== 'undefined' ? window : globalThis).PVWindow = api;
})();
