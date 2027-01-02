// "Choose where to swim" (choose/): which places a swimmer is offered, and which fit the limits they set. No page here, so
// node can test it (tests/site_choose_rules.test.cjs). Nothing is scored: a place fits or it does not, one with no figure
// for a limit is counted apart, and the order is distance and nothing else. docs/DESIGN.md, "Choose where to swim".
(function () {
'use strict';
const LEVELS = { low: ['Low', '#2f9e5f'], moderate: ['Moderate', '#d8980a'], high: ['High', '#e2622b'], 'very high': ['Very high', '#c2302f'] };
const BANDS = { low: 'Low', normal: 'Normal', high: 'High', 'very high': 'Very high' };   // against the gauge's own usual range
const REGIONS = [['Lake District', 54.48, -3.05], ['Yorkshire', 54.05, -1.85], ['Eryri', 53.02, -3.98], ['Peak District', 53.3, -1.75], ['Cornwall', 50.35, -4.95],
  ['Devon', 50.65, -3.75], ['Thames', 51.6, -1.1], ['South coast', 50.85, -0.6], ['Loch Lomond', 56.12, -4.55], ['East Anglia', 52.4, 1.1]];
const inWords = n => ['Lake District', 'Peak District', 'Thames'].includes(n) ? `the ${n}` : n === 'South coast' ? 'the south coast' : n;
const NONE = { pollution: 'any', wind: 0, waves: 0, dry: false, calmAdvice: false, temp: 0, far: 0 };
const active = f => (f.pollution !== 'any') + !!f.wind + !!f.waves + !!f.dry + !!f.calmAdvice + !!f.temp + !!f.far;
const timedLimits = f => !!(f.wind || f.waves || f.dry);   // the limits that are asked hour by hour
const poor = p => !!(p.rating && /poor/i.test(p.rating[0]));

// The UK day and hour of a moment (ms), on whatever clock the phone keeps.
const UK = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23' });
function ukNow(ms) { const p = Object.fromEntries(UK.formatToParts(ms).map(x => [x.type, x.value])); return { day: `${p.year}-${p.month}-${p.day}`, hour: +p.hour }; }
// The days on offer: those of the sheet that are not over. Today only while two hours of its 9am to 4pm are left.
function openDays(d, ms) { const n = ukNow(ms); return d.days.filter(day => day > n.day || (day === n.day && n.hour < d.to - 2)); }

// Between midnight and the next build the reader's today is a later day than the file's first, and overflows running now
// count towards it: each place takes the level the build worked out for that (scripts/choose_map.cjs). Once, on loading.
function turnTo(d, ms) {
  const day = ukNow(ms).day; if (day === d.days[0]) return d;
  for (const p of d.places) { const t = (p.turned || {})[day]; if (!t) continue;
    p.levels = { ...p.levels, [day]: t[0] }; p.why = { ...p.why, [day]: t[1] }; }
  return d;
}

// One place's figures on one day. A figure the site does not hold is null, never nought.
function daySum(d, p, day) {
  const v = (p.sums && p.sums[d.days.indexOf(day)]) || [], n = x => x === undefined ? null : x;
  return { level: (p.levels || {})[day] || null, rain: n(v[0]), wind: v[1] == null ? null : [v[1], v[2]], gust: n(v[3]), waves: n(v[4]),
    temp: p.temp ? n(p.temp.days[day]) : null, river: (p.river || {})[day] || null };
}
// Why a place is not offered on a day: 'advice' (swimming advised against, not permitted, or asked not to) or 'closed'
// (its season). The build works this out with Plan a swim's own rules (plan.js planAdvised, planClosed), so the two pages
// leave out the same places. null: it is offered.
const leftOut = (p, day) => (p.off || {})[day] || null;
const RANK = ['low', 'moderate', 'high', 'very high'];
// The place's daylight hours on a day, as preview/swimwindow.js reads them. rows: [first hour, wind, gust, rain, waves].
const hoursOf = row => row ? row[1].map((wind, i) => ({ t: (row[0] + i) * 36e5, wind, gust: row[2][i], rain: row[3][i], air: null, waves: row[4][i] })) : [];
// The hours of a day that fit the weather limits (wind, waves, rain): at least two in a row. The rule is swimwindow.js's
// (W); pollution, water temperature, distance and notices stay with fits(). null: no hours are held for the place.
function swimHours(W, p, day, row, f, now) {
  if (!row) return null;
  const limits = { level: '', wind: f.wind || 0, gust: 0, rain: f.dry ? 0.9 : null, air: null, waves: p.kind === 'sea' ? f.waves || 0 : 0 };
  const place = { advice: 'none', levels: p.kind !== 'sea', staleLevels: false, days: [{ date: day, level: null, sunrise: '00:00', sunset: '23:59' }], hours: hoursOf(row), madeAt: null };
  return W.find(place, limits, now).days[0];
}
// 'yes' fits, 'no' does not, 'unknown' has no figure for a limit that is set. w: the place's swim hours, where they are
// held: the weather limits are then met by any two daylight hours, not by the whole day.
function fits(p, s, f, w) {
  let gap = false;
  if (w && timedLimits(f)) { if (w.state === 'none') return 'no'; if (w.state === 'cannot') gap = true; f = { ...f, wind: 0, waves: 0, dry: false }; }
  if (f.temp) { if (s.temp === null) gap = true; else if (s.temp < f.temp) return 'no'; }
  if (f.pollution !== 'any') { if (!s.level) gap = true; else if (RANK.indexOf(s.level) > RANK.indexOf(f.pollution)) return 'no'; }
  if (f.wind) { if (!s.wind) gap = true; else if (s.wind[1] > f.wind) return 'no'; }
  if (f.waves && p.kind === 'sea') { if (s.waves === null) gap = true; else if (s.waves > f.waves + 1e-9) return 'no'; }
  if (f.dry) { if (s.rain === null) gap = true; else if (s.rain >= 1) return 'no'; }
  if (f.calmAdvice && (p.notice || p.official || p.danger || (p.flood || []).length || poor(p))) return 'no';
  return gap ? 'unknown' : 'yes';
}
function miles(a, b) { const r = Math.PI / 180, x = (b.lon - a.lon) * r * Math.cos((a.lat + b.lat) / 2 * r), y = (b.lat - a.lat) * r; return Math.hypot(x, y) * 3958.8; }
const farSaid = m => m < 1 ? 'Under a mile' : m < 1.5 ? '1 mile' : `${Math.round(m)} miles`;
const ofKind = (p, kind) => kind === 'all' || (kind === 'lake' ? ['lake', 'inland', 'venue'].includes(p.kind) : p.kind === kind);
// Every place of the kind asked for, nearest first. gap: those that lack a figure for a limit. off: those not offered
// that day, however good their figures are.
function choose(d, { from, day, kind = 'all', limits = NONE, hours = () => null }) {
  const fit = [], gap = [], off = [];
  for (const p of d.places) {
    if (!ofKind(p, kind)) continue;
    const s = daySum(d, p, day), m = miles(from, p), why = leftOut(p, day);
    if (limits.far && m > limits.far) continue;
    if (why) { off.push({ p, s, m, why }); continue; }
    const w = hours(p, day), k = fits(p, s, limits, w); if (k !== 'no') (k === 'yes' ? fit : gap).push({ p, s, m, w });
  }
  const near = (a, b) => a.m - b.m;
  return { fit: fit.sort(near), gap: gap.sort(near), off: off.sort(near) };
}
// The places left out that are about as near as those on show: within the 12th place's distance, and at least 10 miles.
const offNear = r => { const reach = Math.max(10, (r.fit[Math.min(11, r.fit.length - 1)] || { m: 30 }).m); return r.off.filter(x => x.m <= reach); };

// Up to three places to lead with, each with the one way it differs from those before it. Not a score: nearest, then a
// lower pollution risk, warmer water by the estimate and more hours that fit, each only where it is true. Looked for among
// the places that fit, within reach. None leads with a high, very high or unforecast risk (a beach has no forecast and
// may), or with a notice, a warning, a flood alert or a Poor rating held for it.
const mayLead = (p, s) => !(p.notice || p.official || p.danger || (p.flood || []).length || poor(p)) && (p.kind === 'sea' || (!!s.level && RANK.indexOf(s.level) < 2));
function leads(fit, timed) {
  const reach = Math.max(25, (fit[Math.min(11, fit.length - 1)] || { m: 0 }).m), pool = fit.filter(x => x.m <= reach && mayLead(x.p, x.s));
  if (!pool.length) return [];
  const out = [{ ...pool[0], by: 'near', // a beach has no pollution forecast, so its words claim nothing about risk
    why: pool[0] === fit[0] ? 'Nearest' : pool[0].p.kind === 'sea' ? 'Nearest beach with no warning held' : 'Nearest with no high risk or warning' }];
  const length = x => timed && x.w && x.w.state === 'window' ? Math.round((x.w.end - x.w.start) / 36e5) : null;
  // [the measure (higher is better, null is unknown), how much more counts as different, the words]
  const ways = [
    [x => x.s.level ? -RANK.indexOf(x.s.level) : null, 1, x => `${LEVELS[x.s.level][0]} pollution risk`],
    [x => x.s.temp === null ? null : Math.round(x.s.temp), 1, x => `Warmer water, about ${Math.round(x.s.temp)} °C`],
    [length, 2, x => `${length(x)} hours that fit`],
  ];
  for (const [measure, step, say] of ways) {
    if (out.length > 2) break;
    const had = out.map(measure).filter(v => v !== null); if (!had.length) continue;   // nothing to differ from
    const top = Math.max(...had); let best = null;
    for (const x of pool) { const v = measure(x); if (v !== null && v >= top + step && !out.some(o => o.p === x.p) && (!best || v > measure(best))) best = x; }
    if (best) out.push({ ...best, by: 'differs', why: say(best) });
  }
  return out;
}

// What must be read before the figures, worst first: { kind, short (for a card), text (in full), by, link }. A place that
// is not offered on the day has its reason first.
function warnings(p, day) {
  const w = [], why = leftOut(p, day), said = p.season || [], add = (kind, short, text, by, link) => w.push({ kind, short, text, by: by || null, link: link || null });
  if (why === 'closed') for (const s of said) add('closed', 'Closed to swimmers on this day', s.text, s.source);
  if (p.notice) add('advice', p.notice.short, p.notice.line, p.notice.by, p.notice.link);
  if (p.official && !poor(p)) add('advice', 'Official advice against bathing', p.official);
  if (p.danger) add('danger', p.danger.short, p.danger.text, p.danger.source, p.danger.link);
  for (const f of p.flood || []) add('flood', `${f[0]} in force`, `${f[0]} in force: ${f[1]}.`, null, f[2]);
  if (poor(p)) add('rating', `Rated Poor in ${p.rating[1]}`, `Rated Poor in ${p.rating[1]}. ${p.official || 'Waters rated Poor carry official advice against bathing in the bathing season.'}`);
  if (why !== 'closed') for (const s of said) add('terms', s.text.length <= 60 ? s.text : 'Only open to some swimmers, or at set times', s.text, s.source);
  return w;
}
const API = { LEVELS, BANDS, REGIONS, NONE, timedLimits, hoursOf, swimHours, mayLead, leads, inWords, active, poor, ukNow, openDays, turnTo, daySum, leftOut, fits, miles, farSaid, ofKind, choose, offNear, warnings };
if (typeof module === 'object' && module.exports) module.exports = API; else window.ChooseRules = API;
})();
