// SwimSignal, coming back: what a swimmer who saves a place gets for it (docs/RETURNING-2026-12.md). window.PVReturn.
//
// Five parts, each drawn into one slot that app.js leaves for it (home, place, saved):
//   - a first save: why to save a place, said where a place can be saved, and what happens next once it is;
//   - the briefing at the head of Home (helloHtml): a greeting, today's levels counted, and whether anything has changed;
//   - what changed at the saved places since this browser last showed them, on Home, what matters most first;
//   - the swimming days ahead: the saved places on one day, the same figures in the same columns, against what the
//     swimmer said suits them. With one place saved, its days instead;
//   - "Watch this swim": one place on one day, and what has changed in its forecast since the watch began.
//
// Nothing here makes a forecast or a level. The levels, the notes of a past look and their comparison are model.js's
// (dayTabs, briefNote, briefSince); a watched day is compared by outingwatch.js; a notification for a day is the alert
// service's own "alerts for a date" (spotdate.js), sent only when its button is pressed. What is kept is kept in this
// browser: WATCH_KEY, PREFS_KEY, and the notes app.js already keeps (NOTES_KEY).
//
// Rules the words follow: a day with something missing is said to be missing and never matches; official advice against
// swimming comes first and never matches; "matches what you chose" is never "safe" or "clean"; no line says why a
// level moved.
(function () {
'use strict';
const WATCH_KEY = 'dipcast.watch', PREFS_KEY = 'dipcast.prefs', NOTES_KEY = 'dipcast.morning';
const MAX_WATCH = 10, PLACES_SHOWN = 6, CHANGED_SHOWN = 3, DAYS_SHOWN = 3;
// Counting a watch, a set of preferences and a return to a saved place (docs/RETURNING-2026-12.md, "Counting it"). The
// action counter's Worker must be deployed first: it refuses a name it does not know. A save is counted already.
const COUNT_RETURNING = true;
const ISO = /^\d{4}-\d{2}-\d{2}$/;
const esc = v => String(v === null || v === undefined ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const read = key => { try { return localStorage.getItem(key); } catch (e) { return null; } };
const write = (key, v) => { try { if (v === null) localStorage.removeItem(key); else localStorage.setItem(key, JSON.stringify(v)); return true; } catch (e) { return false; } };
const parsed = text => { try { return JSON.parse(text || 'null'); } catch (e) { return null; } };
const names = a => a.length < 2 ? a.join('') : `${a.slice(0, -1).join(', ')} and ${a[a.length - 1]}`;
const noon = iso => new Date(iso + 'T12:00:00');
const dow = iso => noon(iso).getDay();   // 0 Sunday to 6 Saturday
const dayName = iso => noon(iso).toLocaleDateString('en-GB', { weekday: 'long' });
const clock = ms => new Date(ms).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
const localDay = ms => { const d = new Date(ms); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
const mph = k => Math.round(k * 0.621371);   // the wind is stored in km/h and said in mph, as on a beach's page
const RANK = { low: 0, moderate: 1, high: 2, 'very high': 3 };

// ------------------------------------------------------------------------------------------------ what suits you
// days: the days of the week someone swims (0 Sunday to 6 Saturday). max: the highest pollution risk they would look at.
// water, air: the least temperature, °C. wind: the most, kept in km/h and said in mph. 0 is "no preference" for the last three.
const PREFS = { days: [6, 0], max: 'low', water: 0, air: 0, wind: 0 };
const CHOICES = {
  max: [['low', 'Low risk only'], ['moderate', 'Low or moderate risk']],
  water: [[0, 'Any'], [6, 'At least 6 °C'], [8, 'At least 8 °C'], [10, 'At least 10 °C'], [12, 'At least 12 °C'], [14, 'At least 14 °C'], [16, 'At least 16 °C']],
  air: [[0, 'Any'], [5, 'At least 5 °C'], [10, 'At least 10 °C'], [15, 'At least 15 °C'], [20, 'At least 20 °C']],
  wind: [[0, 'Any'], [16, 'Up to 10 mph'], [24, 'Up to 15 mph'], [40, 'Up to 25 mph']],
};
// As stored; null when nothing (or nothing readable) is kept, which is "not set", not the defaults.
function readPrefs(text) {
  const v = parsed(text); if (!v || typeof v !== 'object' || !Array.isArray(v.days)) return null;
  const days = [...new Set(v.days.filter(d => Number.isInteger(d) && d >= 0 && d <= 6))];
  if (v.wind === 15 || v.wind === 25) v.wind = v.wind === 15 ? 16 : 24;   // choices kept before 23 December, in km/h
  const pick = k => (CHOICES[k].some(c => c[0] === v[k]) ? v[k] : PREFS[k]);
  return { days: days.length ? days : PREFS.days.slice(), max: pick('max'), water: pick('water'), air: pick('air'), wind: pick('wind') };
}
// A place on a day against the choices: 'match', 'no' (with why) or 'unknown' (with what is missing). Anything the
// forecast does not give is unknown, never a match; so is a place with no daily level, and one under official advice
// against swimming is never compared.
function suits(P, s, iso, p, data, nowMs) {
  const o = P.official(s); if (o && o.restricts) return { state: 'advice', why: [] };
  const no = [], gap = [], tab = P.dayTabs(s, data).find(t => t.date === iso), lv = tab ? tab.level : null;
  if (RANK[lv] === undefined) gap.push('pollution forecast');
  else if (RANK[lv] > RANK[p.max]) no.push(`${lv} pollution risk`);
  if (p.water) { const w = P.waterTemp(s, iso, nowMs), c = w && !w.dated ? parseFloat(String(w.value).replace(/^About /, '')) : NaN;
    if (!Number.isFinite(c)) gap.push('water temperature'); else if (c < p.water) no.push(`water under ${p.water} °C`); }
  const x = (((s.weather || {}).days) || []).find(d => d.date === iso) || {};
  if (p.air) { if (!Number.isFinite(x.tmax)) gap.push('air temperature'); else if (x.tmax < p.air) no.push(`air under ${p.air} °C`); }
  if (p.wind) { if (!Number.isFinite(x.wind_kmh)) gap.push('wind forecast'); else if (mph(x.wind_kmh) > mph(p.wind)) no.push(`wind over ${mph(p.wind)} mph`); }
  return no.length ? { state: 'no', why: no } : gap.length ? { state: 'unknown', why: gap } : { state: 'match', why: [] };
}
const suitsSaid = r => r.state === 'match' ? 'Matches what you chose' : r.state === 'no' ? `Not a match: ${names(r.why)}` : r.state === 'unknown' ? `Cannot say: no ${names(r.why)}` : '';

// ------------------------------------------------------------------------------------------------ what changed
// A place's note from a past look (model.js, briefNote) beside today's: briefSince's lines (today's level, the overflows,
// the river, the water, the rating, the notice) and the later days whose level moved, which briefSince leaves out.
// null when there is no older forecast to compare with.
// skip: days said elsewhere (a watched swim's), left out here and counted in `apart`, so the place is not called unchanged.
// The order is what a swimmer would act on first: the official notice, a level that has risen (the sooner day first),
// spills that came and went, a level that has fallen or gone, the overflows, the weather, then the other readings. `top` is the place of the first line in that order, for sorting places.
function movedSaid(d, was, now, day) {
  const name = d === day ? 'Today' : dayName(d), a = RANK[was], b = RANK[now], said = l => (l ? `${l} risk` : 'no forecast');
  return a === undefined || b === undefined ? `${name}: ${said(now)} now, ${said(was)} when you looked.` : `${name}: forecast ${b > a ? 'up' : 'down'} from ${was} to ${now} risk.`;
}
// The weather is compared on the days in wxDays only (today and the days someone swims), and said only where the forecast
// has moved by this much. The three amounts are a judgement about what would change a swimmer's plan, not a finding.
const WIND_FELT = 24;   // km/h (15 mph): a change between two lighter winds is not said
const WX = [['wind', 'wind', 'mph', 15, mph], ['air', 'air', '°C', 4, Math.round], ['rain', '2-day rain', 'mm', 10, Math.round]];   // the least change said, in the stored unit
function weatherSaid(d, was, now, day) {
  const say = WX.filter(([k, , , least]) => Number.isFinite(was[k]) && Number.isFinite(now[k]) && Math.abs(now[k] - was[k]) >= least && (k !== 'wind' || Math.max(was[k], now[k]) >= WIND_FELT))
    .map(([k, word, unit, , said]) => `${word} ${now[k] > was[k] ? 'up' : 'down'} from ${said(was[k])} to ${said(now[k])}\u00a0${unit}`);
  return say.length ? `${d === day ? 'Today' : dayName(d)}'s weather: ${names(say)}.` : '';
}
// A gauge's reading where the last look had only an estimate, or nothing. Said once: the next look has it to compare with.
function measuredSaid(was, cur) {
  if (was.measured !== null || !cur.measured) return '';
  const m = cur.measured; return `Water temperature now measured: ${m.c.toFixed(1)} °C${m.where ? ` ${m.where}` : ''}, ${localDay(m.at) === cur.day ? '' : 'yesterday '}at ${clock(m.at)}.`;
}
// A spill that came and went goes after a level that has risen and before one that has fallen: it is the one thing the
// page shown today does not otherwise say.
const saidRank = t => (/official notice/i.test(t) ? 0 : /^Level: /.test(t) ? 1 : /started spilling/.test(t) ? 1.2 : /spilled and stopped/.test(t) ? 1.5 : /rain than forecast/.test(t) ? 1.7 : /^River up /.test(t) ? 1.8 : /^Overflows /.test(t) ? 3 : /^River down /.test(t) ? 3.5 : 5);
const whenSaid = (ms, nowMs) => `${localDay(ms) === localDay(nowMs) ? 'today' : localDay(ms) === localDay(nowMs - 864e5) ? 'yesterday' : `on ${noon(localDay(ms)).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' })}`} at ${clock(ms)}`;
// Overflows spilling now whose spill began after the look (since-visit.json, `s`). One that was spilling at the look,
// stopped and started again counts: it has started since.
function begun(file, id, sinceMs, nowMs) {
  const since = Math.floor(sinceMs / 6e4), xs = (((file && file.places) || {})[id] || {}).s || [];
  const got = xs.filter(t => t > since).sort((a, b) => a - b), n = got.length;
  if (!n) return '';
  const first = whenSaid(got[0] * 6e4, nowMs);
  return n === 1 ? `1 overflow upstream started spilling ${first} and is still reported spilling.`
    : `${n} overflows upstream have started spilling since you looked and are still reported spilling, the first ${first}.`;
}
// The rain gauge's day beside what the page said for that day at the look: the forecast, with what the model had
// already counted as fallen. One line, for the day furthest out. Today's total is only so far, so it can only be more.
// The two amounts are a judgement about what would change a swimmer's plan, not a finding.
const RAIN_MORE = { mm: 5, times: 1.5 }, RAIN_LESS = { mm: 10, times: 0.5 };
function rainSaid(file, id, was, nowMs) {
  const g = (((file && file.places) || {})[id] || {}).g;
  if (!g) return '';
  let best = null;
  for (const d of was.wx || []) {
    const got = g.d[d.date], said = d.mm;
    if (!Number.isFinite(got) || !Number.isFinite(said) || d.date > localDay(nowMs)) continue;
    const part = d.date === g.part || d.date === localDay(nowMs), more = got - said >= RAIN_MORE.mm && got >= said * RAIN_MORE.times;
    if (!more && (part || said - got < RAIN_LESS.mm || got > said * RAIN_LESS.times)) continue;
    if (!best || Math.abs(got - said) > Math.abs(best.got - best.said)) best = { day: d.date, got, said, part, more };
  }
  if (!best) return '';
  const day = best.day === localDay(nowMs) ? 'today' : best.day === localDay(nowMs - 864e5) ? 'yesterday' : `on ${dayName(best.day)}`;
  const where = g.n ? `at ${g.n}${g.away ? `, ${g.away},` : ''}` : g.away || 'nearby';
  return `${best.more ? 'More' : 'Less'} rain than forecast: the gauge ${where} measured ${best.part ? 'already ' : ''}${Math.round(best.got)}\u00a0mm ${day}. The forecast you saw had ${Math.round(best.said)}\u00a0mm.`;
}
// A river change worth saying: a fifth of the gap between the gauge's usual low and high levels, or a move above the
// usual high. Without that range, 15 cm. A judgement, not a finding.
function riverSaid(was, cur) {
  const a = was.river, b = cur.river;
  if (!a || !b || a.station !== b.station) return '';
  const d = b.m - a.m, ranged = Number.isFinite(b.low) && Number.isFinite(b.high);
  const over = ranged && b.m > b.high && a.m <= b.high, under = ranged && b.m <= b.high && a.m > b.high;
  if (Math.abs(d) < 0.05 || (!over && !under && Math.abs(d) < (ranged ? Math.max(0.05, 0.2 * (b.high - b.low)) : 0.15))) return '';
  return `River ${d > 0 ? 'up' : 'down'} ${Math.round(Math.abs(d) * 100)}\u00a0cm at ${b.station}${over ? ', now above its usual range' : under ? ', no longer above its usual range' : ''}.`;
}
// What spilled and stopped between the look and now (data/since-visit.json, since_visit.py): the two looks are two
// moments, and a spill between them is in neither. A spill counts where it began after the look and has ended, and its
// overflow's spills since then add up to SPILL_LEAST minutes or more (one storm is often reported in short pieces).
// `gap`: the record has a hole in that time, or does not reach back to the look, so "nothing changed" cannot be said.
const SPILL_LEAST = 60;   // a judgement, not a finding
function between(file, id, sinceMs, nowMs) {
  if (!file || !file.places) return { line: '', gap: false };
  const since = Math.floor(sinceMs / 6e4), now = Math.floor(nowMs / 6e4), at = file.places[id] || { o: [], h: [] };
  let count = 0, last = 0, exact = true;
  for (const i of at.o) {
    const xs = file.spills[i].filter(x => x[0] > since && x[1] <= now).sort((a, b) => a[0] - b[0]);
    let mins = 0, to = 0; for (const [a, b] of xs) if (b > to) { mins += b - Math.max(a, to); to = b; }
    if (mins < SPILL_LEAST) continue;
    count++; const end = xs.reduce((m, x) => (x[1] > m[1] ? x : m));
    if (end[1] > last) { last = end[1]; exact = !!end[2]; }
  }
  const gap = since < file.from || at.h.some(([a, b]) => b > since && a < now);
  if (!count) return { line: '', gap };
  const ms = last * 6e4, when = `${localDay(ms) === localDay(nowMs) ? 'today' : localDay(ms) === localDay(nowMs - 864e5) ? 'yesterday' : `on ${noon(localDay(ms)).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' })}`} at ${clock(ms)}`;
  return { line: `Overflows upstream that spilled and stopped in between: ${since < file.from ? 'at least ' : ''}${count}${exact ? `, the last ${when}` : ''}.`, gap };
}
// An estimated water temperature is a whole degree with a typical error of about 2 °C, so a step of 1 °C is not said:
// on 1 January 2027 it was the only change at most places. A gauge's reading is still said at 1 °C.
const waterMoved = (was, cur) => (was.measured && cur.measured) || Math.abs(cur.water - was.water) >= 2;
function changesOf(P, was, cur, nowMs, skip = [], wxDays = [], file = null) {
  if (!was || !cur || !(Date.parse(was.forecast) < Date.parse(cur.forecast))) return null;
  const started = begun(file, cur.id, was.at, nowMs);
  // The count's line says less than the new spills' line where the count rose, so it is left out there.
  const rose = started && cur.discharging > was.discharging;
  const gauge = measuredSaid(was, cur), base = P.briefSince(was, cur, nowMs), said = (base.state === 'changed' ? base.items : []).filter(t => !/^Today's level: /.test(t) && !/^River level /.test(t) && !(rose && /^Overflows /.test(t)) && !((gauge || !waterMoved(was, cur)) && /^Water temperature: /.test(t)));
  const sky = (cur.wx || []).filter(d => wxDays.includes(d.date)).map(d => { const w = (was.wx || []).find(x => x.date === d.date); return w ? weatherSaid(d.date, w, d, cur.day) : ''; }).filter(Boolean);
  const moved = cur.days.map(d => ({ d, w: was.days.find(x => x.date === d.date) })).filter(x => x.w && x.w.level !== x.d.level);
  const shown = moved.filter(x => !skip.includes(x.d.date)), up = x => RANK[x.d.level] > RANK[x.w.level];
  // Away so long that the last look had no forecast for today (it holds five days): its own day's level beside today's.
  const today0 = cur.days.find(d => d.date === cur.day), then0 = was.days.find(d => d.date === was.day), far = today0 && then0 && !was.days.some(d => d.date === cur.day) && then0.level !== today0.level
    ? [{ t: `Today: ${today0.level ? `${today0.level} risk` : 'no forecast'}. It was ${then0.level ? `${then0.level} risk` : 'without a forecast'} on the day you looked.`, k: RANK[today0.level] > RANK[then0.level] ? 1 : 2 }] : [];
  const spilt = between(file, cur.id, was.at, nowMs);
  const rows = [...[...said, started, spilt.line, rainSaid(file, cur.id, was, nowMs), riverSaid(was, cur), gauge].filter(Boolean).map(t => ({ t, k: saidRank(t) })), ...sky.map(t => ({ t, k: 4 })), ...far, ...shown.map(x => ({ t: movedSaid(x.d.date, x.w.level, x.d.level, cur.day), k: up(x) ? 1 : 2 }))]
    .map((x, i) => ({ ...x, i })).sort((a, b) => a.k - b.k || a.i - b.i);
  return { when: localDay(was.at) === localDay(nowMs) ? `today at ${clock(was.at)}` : base.when, items: rows.map(x => x.t), day: localDay(was.at), today: cur.day, top: rows.length ? rows[0].k : 9, apart: moved.length - shown.length, gap: spilt.gap };
}
// The last look first; where nothing has moved since then, the last look on an earlier day. Each says its own time. The
// second is marked `earlier`, since this browser has looked again since: "since yesterday at 22:17", never "since you looked".
function sinceFor(P, kept, cur, nowMs, skip = [], wxDays = [], file = null) {
  if (!kept) return null;
  const a = changesOf(P, kept.cur, cur, nowMs, skip, wxDays, file); if (a && (a.items.length || a.apart)) return a;
  const anchor = P.briefAnchor(kept, localDay(nowMs)), b = anchor && anchor !== kept.cur ? changesOf(P, anchor, cur, nowMs, skip, wxDays, file) : null;
  return b && (b.items.length || b.apart || !a) ? { ...b, earlier: true } : a;
}

// ------------------------------------------------------------------------------------------------ the days ahead
// The forecast days that fall on the swimmer's days, at most DAYS_SHOWN.
const swimDays = (dates, p) => dates.filter(d => (p || PREFS).days.includes(dow(d))).slice(0, DAYS_SHOWN);
const isWeekend = p => { const d = [...(p || PREFS).days].sort(); return d.length === 2 && d[0] === 0 && d[1] === 6; };

// Whether this is a return, for the count: a saved place shown on an earlier day is on the page now, and this browser had
// shown none of its saved places today when the page loaded. So a browser is counted at most once a day.
function cameBack(opened, saved, shown, day) {
  const seen = id => (opened[id] && opened[id].cur ? opened[id].cur.day : '');
  return shown.some(id => seen(id) && seen(id) < day) && !saved.some(id => seen(id) >= day);
}

// ------------------------------------------------------------------------------------------------ watched swims
// [{ id, day, was, hour, wx }], was being what the place showed when the watch began (outingwatch.js, outingWatchRecord).
// hour ("09") and wx, the weather then forecast at that hour (journey.js, wxNote), are there only where a time was picked.
// A day gone by is dropped when read. ok checks a record as outingwatch.js does.
function readWatches(text, today, ok) {
  const v = parsed(text), seen = new Set();
  return (Array.isArray(v) ? v : []).filter(w => w && typeof w.id === 'string' && ISO.test(w.day || '') && w.day >= today && w.was && w.was.id === w.id && ok(w.was, w.day)
    && !seen.has(`${w.id} ${w.day}`) && seen.add(`${w.id} ${w.day}`)).slice(0, MAX_WATCH).sort((a, b) => (a.day < b.day ? -1 : a.day > b.day ? 1 : 0));
}

// ------------------------------------------------------------------------------------------------ in the page
let spills = null;
let A = null, OPENED = {}, prefsOpen = false, dayPicked = '', allPlaces = false, justSaved = '', keptOK = true, known = null, lastOpened = '', asking = '', watchSaid = '', counted = false;
const P = () => A.P, data = () => A.data(), nowMs = () => A.now();
const today = () => localDay(nowMs());
const mine = () => A.saved().map(A.spot).filter(Boolean);
const prefs = () => readPrefs(read(PREFS_KEY));
let memWatch = null;   // where this browser keeps nothing: for this visit
const recordOK = (r, day) => typeof outingWatchOK === 'function' && outingWatchOK(r, day);
const watches = () => memWatch || readWatches(read(WATCH_KEY), today(), recordOK);
const setWatches = list => { memWatch = write(WATCH_KEY, list.length ? list : null) ? null : list; };
const count = (e, id) => { if (COUNT_RETURNING) A.count(e, id); };
// A place or "more changes" pressed under "Since you looked": 'changes' the first time from this browser, 'changesback'
// again on a later day, at most one a day. Only the day is kept here, and it is not sent.
const USED = 'dipcast.changesused';
function changesUsed() {
  let last = null; try { last = localStorage.getItem(USED); } catch (e) { return; }
  if (last === today()) return;
  try { localStorage.setItem(USED, today()); if (localStorage.getItem(USED) !== today()) return; } catch (e) { return; }   // nothing can be kept: not counted, rather than counted as new each time
  count(last ? 'changesback' : 'changes');
}
const act = (name, words, cls = 'btn', more = '') => `<button type="button" class="${cls}" data-ret="${name}"${more}>${words}</button>`;
const placeLink = (s, day) => `<a href="${A.link({ id: s.id, day })}">${esc(s.name)}</a>`;

// A place that was not saved when the page was last drawn and is now: saved by any of the page's Save buttons.
function noticeSaves() {
  const now = A.saved();
  if (known) { const added = now.filter(id => !known.includes(id)); if (added.length === 1) justSaved = added[0]; else if (added.length) justSaved = ''; if (justSaved && !now.includes(justSaved)) justSaved = ''; }
  known = now.slice();
}
// The one way to save a place: { ok: this browser kept it, added: it was not saved before }.
function save(id) {
  if (!A || !A.spot(id)) return { ok: false, added: false };
  if (A.saved().includes(id)) return { ok: true, added: false };
  keptOK = A.add(id); A.count('save', id); A.draw();
  return { ok: keptOK, added: true };
}

// -------------------------------------------------- Home
const places = n => `${n} ${n === 1 ? 'place' : 'places'}`;
const levelOn = (s, d) => { const t = P().dayTabs(s, data()).find(x => x.date === d); return t ? t.level : null; };
const advised = s => { const o = P().official(s); return !!(o && o.restricts); };
// "2 low, 1 moderate" for a day. A place under official advice against swimming is counted as that and never at a level.
function tallySaid(spots, d) {
  const n = {}; for (const s of spots) { const l = levelOn(s, d), k = advised(s) ? 'advice' : RANK[l] !== undefined ? l : daily(s) ? 'none' : 'plain'; n[k] = (n[k] || 0) + 1; }
  const lv = Object.keys(RANK).filter(k => n[k]).map((k, i) => `${n[k]} at ${k}${i ? '' : ' risk'}`);
  return names([n.advice ? `${n.advice} where swimming is advised against or not permitted` : '', ...lv, n.none ? `${n.none} with no forecast` : '', n.plain ? `${n.plain} with no daily level` : ''].filter(Boolean));
}
const greeting = ms => { const h = new Date(ms).getHours(); return h >= 5 && h < 12 ? 'Good morning' : h >= 12 && h < 17 ? 'Good afternoon' : 'Good evening'; };
// The weather is compared for today, the swimmer's days and a watched day, unless the watch keeps its own weather (wx).
const since = spots => { const seen = watches(), at = today(), swims = swimDays(P().dates(data()).filter(d => d >= at), prefs()); return spots.map(s => { const on = seen.filter(w => w.id === s.id);
  return { s, r: sinceFor(P(), OPENED[s.id], P().briefNote(s, data(), nowMs()), nowMs(), on.filter(w => w.day !== at).map(w => w.day), [at, ...swims, ...on.map(w => w.day)].filter(d => !on.some(w => w.day === d && w.wx)), spills) }; }); };
// The look the changes are counted from, as words after a sentence. Several looks: no time, and no claim about the last one
// where any place is compared with an earlier day.
function sinceWords(rs) {
  const whens = [...new Set(rs.map(r => r.when))], early = rs.some(r => r.earlier);
  return whens.length === 1 ? ` since ${early ? '' : 'you looked '}${whens[0]}` : early ? '' : ' since you looked';
}
// The head of Home for someone with places saved: { title, html }, or null for app.js's own. No name is asked for or
// kept, so none is said. Only today is briefed: another day picked is named, and its levels are under the photos.
function hello(day) {
  if (!A || !data()) return null; noticeSaves();
  const all = mine(); if (!all.length) return nextSwim(day);
  const issued = P().issuedWords(data(), nowMs()).text.replace(/^Issued /, 'Updated ');
  if (day !== today()) return { title: 'Your places', html: `${esc(P().longDate(day))}. ${esc(issued)}. Not a water test.` };
  const adv = all.filter(advised), got = since(all).filter(x => x.r), moved = got.filter(x => x.r.items.length || x.r.apart), at = sinceWords(got.map(x => x.r));
  const one = all[0], lv = levelOn(one, day), say = [];
  if (all.length === 1) say.push(adv.length ? P().official(one).notice ? 'Official advice against swimming is in place here. Follow it first.' : `${P().official(one).brief}. Follow it first.` : RANK[lv] !== undefined ? `${P().levelWords(lv)} today at ${one.name}.` : `${one.name}: ${lowerFirst(P().levelWords(lv))}.`);
  else say.push(`Today: ${tallySaid(all, day)}.`);
  const gap = got.some(x => x.r.gap);
  if (got.length && !(moved.length && changedTop())) say.push(moved.length ? (all.length === 1 ? `Something has changed${at}.` : `${moved.length === all.length && all.length > 2 ? `All ${moved.length}` : places(moved.length)} ${moved.length === 1 ? 'has' : 'have'} changed${at}.`) : `${gap ? 'No change seen' : 'Nothing notable has changed'}${at}.`);
  return { title: greeting(nowMs()), html: `<b>${esc(say.join(' '))}</b> <span>${esc(issued)}. Not a water test.</span>` };
}
// Nothing saved but a swim watched: the greeting says that swim, since "Your next swims" is a screen down on a phone.
function nextSwim(day) {
  const w = day === today() ? watches().find(x => A.spot(x.id)) : null; if (!w) return null;
  const s = A.spot(w.id), k = awaySaid(w.day), said = advised(s) ? P().official(s).notice ? 'official advice against swimming is in place. Follow it first' : `${P().official(s).noun}: ${P().official(s).brief}` : lowerFirst(P().levelWords(levelOn(s, w.day)));
  return { title: greeting(nowMs()), html: `<b>Your next swim, ${esc(/^In /.test(k) ? P().longDate(w.day) : lowerFirst(k))}${esc(hourSaid(w))}: <a href="${A.link({ id: s.id, day: w.day, ...(w.hour ? { hour: w.hour } : {}) })}">${esc(s.name)}</a>, ${esc(said)}.</b> <span>${esc(P().issuedWords(data(), nowMs()).text.replace(/^Issued /, 'Updated '))}. Not a water test.</span>` };
}
const lowerFirst = t => t.charAt(0).toLowerCase() + t.slice(1);

function firstHtml() {
  const s = lastOpened && A.spot(lastOpened);
  return `<section class="ret ret-first" aria-labelledby="ret-first-h"><div><h2 id="ret-first-h">Swim somewhere often? Save it</h2>
    <p>This page then opens on your places. No account: they stay in this browser.</p></div>
    <ul class="ret-why"><li><b>What has changed</b> since you last looked, such as Saturday's risk going up.</li><li><b>Your weekend</b>, with risk, water, air, wind and rain side by side.</li><li><b>One swim to watch</b>, on the day you plan to go.</li></ul>
    <p class="ret-do">${s ? act('save', `Save ${esc(s.name)}`, 'btn', ` data-id="${esc(s.id)}"`) : ''}${act('find', 'Find your place', s ? 'textbtn' : 'btn')}</p></section>`;
}
// A line of "Since you looked" as a few words to scan and a smaller line under them. The sentence is changesOf's; one
// this does not know is shown whole, so a new or reworded line is never lost. A day is named with its date.
const dated = iso => noon(iso).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });
function dayDated(name, today0) {
  for (let k = 0; k < 7; k++) { const iso = localDay(noon(today0).getTime() + k * 864e5); if (name === (k ? dayName(iso) : 'Today')) return k ? dated(iso) : `Today, ${dated(iso)}`; }
  return name;
}
const cap = t => t.charAt(0).toUpperCase() + t.slice(1);
const SHORT = [
  [/^Today: (.+) risk\. It was (.+) risk on the day you looked\.$/, (m, r) => [`${cap(m[1])} sewage risk today, ${dated(r.today)}`, `It was ${m[2]} on ${dated(r.day)}, the day you looked`]],
  [/^(\w+): forecast (up|down) from (.+) to (.+) risk\.$/, (m, r) => [`${dayDated(m[1], r.today)}: ${m[2]} to ${m[4]} sewage risk`, `It was ${m[3]} when you looked`]],
  [/^(\d+) overflows? (?:upstream )?(?:upstream have )?started spilling (?:since you looked )?(?:and are still reported spilling, the first (.+)|(.+) and is still reported spilling)\.$/, m => [`${m[1]} ${m[1] === '1' ? 'overflow' : 'overflows'} upstream started spilling`, `Still reported spilling. ${m[1] === '1' ? 'Started' : 'The first started'} ${m[2] || m[3]}`]],
  [/^Overflows upstream that spilled and stopped in between: (at least )?(\d+)(?:, the last (.+))?\.$/, m => [`${m[1] ? 'At least ' : ''}${m[2]} ${m[2] === '1' ? 'overflow' : 'overflows'} spilled and stopped`, `Upstream, since you looked${m[3] ? `. The last ended ${m[3]}` : ''}`]],
  [/^(More|Less) rain than forecast: the gauge (.+) measured (already )?(\d+\smm) (.+?)\. The forecast you saw had (\d+\smm)\.$/, (m, r) => [`${m[4]} of rain ${m[3] ? 'so far ' : ''}${m[5].replace(/^on (\w+)$/, (x, d) => `on ${d}`)}`, `Forecast was ${m[6]}. Gauge ${m[2].replace(/,$/, '')}`]],
  [/^River (up|down) (\d+\scm) at (.+?)(?:, (now above its usual range|no longer above its usual range))?\.$/, m => [`River ${m[1]} ${m[2]}`, `At ${m[3]}${m[4] ? `, ${m[4]}` : ''}`]],
];
function shortly(t, r) {
  for (const [re, say] of SHORT) { const m = t.match(re); if (m) return say(m, r); }
  return [t, ''];
}
// "since you looked on Saturday" with the date, where the look was before yesterday.
const headDated = (words, r) => (/\d+ (January|February|March|April|May|June|July|August|September|October|November|December)/.test(words) ? words : words.replace(dayName(r.day), `${dayName(r.day)} ${noon(r.day).toLocaleDateString('en-GB', { day: 'numeric', month: 'long' })}`));
// At most this many changes show before one is opened: each changed place's first, then more of the most important.
const TOP_SHOWN = 3;
function shares(moved) {
  const take = moved.slice(0, CHANGED_SHOWN).map(() => 1);
  for (let i = 0, left = TOP_SHOWN - take.length; i < take.length && left > 0; i++) { const k = Math.min(left, moved[i].r.items.length - 1); take[i] += k; left -= k; }
  return take;
}
function changedHtml(spots) {
  const got = since(spots), moved = got.filter(x => x.r && x.r.items.length).sort((a, b) => a.r.top - b.r.top), still = got.filter(x => x.r && !x.r.items.length && !x.r.apart), fresh = got.filter(x => !x.r);
  if (!moved.length && !still.length && got.some(x => x.r)) return '';   // all of it is under the watched swims
  // The time of the look is said once, in the heading, where it is the same for every place.
  const all = [...moved, ...still].map(x => x.r), once = new Set(all.map(r => r.when)).size === 1;
  const take = shares(moved), li = r => t => { const [h, u] = shortly(t, r); return `<li${u ? '' : ' class="is-plain"'}><b>${esc(h)}</b>${u ? `<span>${esc(u)}</span>` : ''}</li>`; };
  const row = ({ s, r }, n) => { const rest = r.items.slice(n);
    return `<li>${placeLink(s)}${once ? '' : `<span class="ret-when">Since ${esc(r.when)}</span>`}<ul class="ret-facts">${r.items.slice(0, n).map(li(r)).join('')}</ul>${rest.length ? `<details class="ret-more"><summary>${rest.length} more ${rest.length === 1 ? 'change' : 'changes'}</summary><ul class="ret-facts">${rest.map(li(r)).join('')}</ul></details>` : ''}</li>`; };
  // First looks only, or the same forecast as last time: said once, in a line.
  const older = fresh.some(x => OPENED[x.s.id]), none = moved.length || still.length ? '' : older ? 'No newer forecast since you last looked.' : `Next time you open SwimSignal, this says what has changed at ${spots.length === 1 ? esc(spots[0].name) : 'your places'} since now.`;
  const quiet = !still.length ? '' : !moved.length ? `No change in risk or notices, and no large change in weather or readings${spots.length === 1 ? '' : ` at ${still.length === spots.length ? 'any of your places' : places(still.length)}`}.` : `Nothing notable at ${still.length === 1 ? esc(still[0].s.name) : `your other ${places(still.length)}`}.`;
  const more = moved.slice(CHANGED_SHOWN), gaps = got.some(x => x.r && x.r.gap) ? ' Overflow reports are missing for part of that time, so a spill may not be listed.' : '';
  return `<section class="ret ret-changed" aria-labelledby="ret-changed-h"><h2 id="ret-changed-h">${once ? esc(P().capFirst(headDated(sinceWords(all).trim(), all[0]))) : 'What has changed'}</h2>
    ${moved.length ? `<ul class="ret-list">${moved.slice(0, CHANGED_SHOWN).map((x, i) => row(x, take[i])).join('')}</ul>` : ''}${more.length ? `<details class="ret-more"><summary>Changes at ${more.length} more ${more.length === 1 ? 'place' : 'places'}</summary><ul class="ret-list">${more.map(x => row(x, 1)).join('')}</ul></details>` : ''}${quiet || none || gaps ? `<p class="meta">${quiet || none}${gaps}</p>` : ''}</section>`;
}

// The days ahead. One table: a place on the day picked, or, with one place saved, that place on each day. Every figure is
// the page's own (dayTabs, waterTemp, the day's weather); one nobody has is "Not known", never a blank or a guess.
const COLS = [['Risk', ''], ['Water', '°C'], ['Air', '°C'], ['Wind', 'mph'], ['Rain', 'mm, 2 days']];
function figures(s, d) {
  const x = (((s.weather || {}).days) || []).find(w => w.date === d) || {}, f = (s.days || []).find(y => y.date === d) || {}, w = P().waterTemp(s, d, nowMs());
  const r = f.rain_48h_mm, known = Number.isFinite(r) && !(f.rain_missing_share > 0);
  return [w && !w.dated ? `${esc(String(w.value).replace(/^About | °C$/g, ''))}${/^About/.test(w.value) ? '' : ' <small>measured</small>'}` : '', Number.isFinite(x.tmax) ? `${Math.round(x.tmax)}` : '', Number.isFinite(x.wind_kmh) ? `${mph(x.wind_kmh)}` : '', known ? (r > 0 && r < 1 ? 'Under 1' : `${Math.round(r)}`) : ''];
}
// notice: false where the place's official notice is already over the table.
function dayRow(s, d, head, p, notice = true) {
  const lv = levelOn(s, d), o = P().official(s), r = p ? suits(P(), s, d, p, data(), nowMs()) : null, fit = r ? suitsSaid(r) : '', plain = RANK[lv] === undefined && !daily(s);
  const notes = [o && notice ? `<b>${esc(o.label)}:</b> ${esc(o.brief)}. ${o.ask}` : '', plain ? `${esc(P().levelWords(lv))}, so no daily level.` : '', fit ? `<span class="ret-fit${r.state === 'match' ? ' is-match' : ''}">${esc(fit)}</span>` : ''].filter(Boolean);
  const cell = (v, i) => `<td role="cell">${v ? v : '<span class="ret-na"><span aria-hidden="true">–</span><span class="sr">Not known</span></span>'}<span class="sr"> ${COLS[i + 1].join(' ')}</span></td>`;
  return `<tr role="row"${o && o.restricts ? ' class="is-advised"' : ''}><th scope="row" role="rowheader" class="ret-place">${head}</th><td role="cell"><span class="ret-lv ${o && o.restricts ? 'lv-none' : RANK[lv] !== undefined || plain ? P().cls(lv) : 'lv-none'}">${esc(plain ? 'No level' : o && o.restricts ? P().apartWords(s, d) : P().shortLevel(lv))}</span></td>${figures(s, d).map(cell).join('')}</tr>
    ${notes.length ? `<tr role="row" class="ret-official"><td role="cell" colspan="6">${notes.map(n => `<div>${n}</div>`).join('')}</td></tr>` : ''}`;
}
// The swimming days in a sentence each, and when the next one not yet forecast arrives.
function outlook(spots, days, all, p) {
  const say = days.map(d => `<b>${d === today() ? 'Today' : esc(dayName(d))}:</b> ${esc(spots.length > 1 ? tallySaid(spots, d) : advised(spots[0]) ? 'swimming is advised against or not permitted' : RANK[levelOn(spots[0], d)] !== undefined ? `${levelOn(spots[0], d)} risk` : lowerFirst(P().levelWords(levelOn(spots[0], d))))}.`);
  return [...say, comingSaid(all, p)].filter(Boolean).join(' ');
}
// "Sunday enters the forecast tomorrow.": the next of the swimmer's days after the last one forecast, within the week.
function comingSaid(all, p) {
  const last = all[all.length - 1]; if (!last) return '';
  for (let k = 1; k <= 7 - all.length; k++) { const d = new Date(noon(last).getTime() + k * 864e5), iso = localDay(d.getTime()); if (!(p || PREFS).days.includes(dow(iso))) continue;
    return `${dayName(iso)} enters the forecast ${k === 1 ? 'tomorrow' : `in ${k} days`}.`; }
  return '';
}
// The weekend's hours within a swimmer's wind and rain limits, for each saved place. The limits are the ones set on
// Choose where to swim ('swimchoose.limits'), the hours are its file (choose/hours.json, one for everyone) and the rule is
// its rule (swimwindow.js, read as choose/rules.js swimHours reads it), so the two pages cannot disagree. No hours are
// said for a day of high, very high or unknown pollution risk, or for a place with a notice, a flood alert, a danger note
// or a Poor rating (as choose/rules.js mayLead). Nothing is said with no limit set, or without the file.
let hoursFile = null;
const limitsSet = () => { const f = parsed(read('swimchoose.limits')); return f && (f.wind || f.dry) ? f : null; };
const hourWords = c => { const h = +c.slice(0, 2); return `${h % 12 || 12}${h < 12 ? 'am' : 'pm'}`; };
function dayHours(W, s, day, row, f, now) {
  const level = levelOn(s, day);   // the level the table shows, which a bathing water's rating can raise above the day's own label
  if (P().official(s) || (s.flood_alerts || []).length || (s.danger_note || []).length) { const o = P().official(s); return `no hours, ${o ? `${lowerFirst(o.label)} applies` : (s.flood_alerts || []).length ? 'a flood alert is in force' : 'a danger warning applies'}`; }
  if (/poor/i.test((s.classification || {}).class || '')) return 'no hours, the water is rated Poor';
  if (!(level in RANK)) return 'no hours, no risk forecast';
  if (RANK[level] > RANK.moderate) return `no hours, ${level} sewage risk forecast`;
  if (!row) return 'can\u2019t say';
  const hours = row[1].map((wind, i) => ({ t: (row[0] + i) * 36e5, wind, gust: row[2][i], rain: row[3][i], air: null, waves: row[4][i] }));
  const d = W.find({ advice: 'none', levels: false, staleLevels: false, days: [{ date: day, level: null, sunrise: '00:00', sunset: '23:59' }], hours, madeAt: null },
    { level: '', wind: f.wind || 0, gust: 0, rain: f.dry ? 0.9 : null, air: null, waves: 0 }, now).days[0];
  return d.state === 'window' ? `${hourWords(d.from)} to ${hourWords(d.to)}` : d.state === 'none' ? 'no hours fit' : 'can\u2019t say';
}
function hoursHtml(spots, all) {
  const f = limitsSet(), W = typeof window !== 'undefined' && window.PVWindow;
  const days = [6, 0].map(n => all.find(d => dow(d) === n)).filter(Boolean).sort();
  if (!f || !W || !hoursFile || !days.length) return '';
  const said = [f.wind ? `wind to ${f.wind} mph` : '', f.dry ? 'dry' : ''].filter(Boolean).join(', ');
  const rows = spots.map(s => {
    const got = days.map(d => dayHours(W, s, d, ((hoursFile.places || {})[s.id] || {})[d], f, nowMs())), short = d => dayName(d).slice(0, 3);
    // Both days alike are said once.
    const text = got.length > 1 && got[0] === got[1] ? `${days.map(short).join(' and ')}: ${got[0]}` : got.map((t, i) => `${short(days[i])}: ${t}`).join(' \u00b7 ');
    const why = got.some(t => t.startsWith('no hours,')) ? ` <a href="${A.link({ id: s.id, day: days[0] })}">${got.some(t => /applies|in force|rated/.test(t)) ? 'View warning' : 'See why'}</a>` : '';
    return `<li><b>${placeLink(s, days[0])}</b><br>${text}${why}</li>`;
  });
  return `<h3 class="ret-hours-h">${esc(said.charAt(0).toUpperCase() + said.slice(1))}</h3><ul class="ret-hours">${rows.join('')}</ul><p class="meta">Wind and rain only, not a safety check. <a href="choose/">Change your limits</a></p>`;
}
function daysHtml(spots) {
  const p = prefs(), all = P().dates(data()).filter(d => d >= today()), days = swimDays(all, p), title = isWeekend(p) ? 'Your weekend' : 'Your swimming days', solo = spots.length === 1;
  const at = all.includes(dayPicked) ? dayPicked : days[0] || all[0], shown = allPlaces ? spots : spots.slice(0, PLACES_SHOWN);
  const tab = d => `<button type="button" data-ret="day" data-day="${d}" aria-pressed="${d === at}"><span class="sr">${esc(P().longDate(d))}</span><span aria-hidden="true">${tabName(d)}</span></button>`;
  const cols = COLS.map(([k, u]) => `<th scope="col" role="columnheader">${k}${u ? ` <small>${u}</small>` : ''}</th>`).join('');
  const rows = solo ? all.map(d => dayRow(spots[0], d, `<a href="${A.link({ id: spots[0].id, day: d })}">${tabName(d)}</a>`, p && days.includes(d) ? p : null, false)) : shown.map(s => dayRow(s, at, placeLink(s, at), p));
  // One place: its notice is the same on every day, so it is said once, over the days.
  const o = solo ? P().official(spots[0]) : null;
  const hours = hoursHtml(shown, all);   // with hours, the heading claims no more than a match on weather
  return `<section class="ret ret-days" aria-labelledby="ret-days-h"><div class="ret-head"><h2 id="ret-days-h">${hours ? 'When the weather fits your limits' : title}</h2>${prefsOpen ? '' : act('prefs', p ? 'Change what suits you' : 'Set what suits you', 'textbtn')}</div>${prefsOpen ? prefsHtml() : ''}
    ${hours || `<p class="ret-outlook">${outlook(spots, days, all, p)}</p>`}
    ${o ? `<p class="ret-solo"><b>${esc(o.label)}:</b> ${esc(o.brief)}. ${o.ask}</p>` : ''}
    ${solo || all.length < 2 ? '' : `<div class="ret-tabs" role="group" aria-label="Day to compare">${all.map(tab).join('')}</div>`}
    <table role="table"${solo ? ' class="is-solo"' : ''}><caption class="sr">${solo ? `${esc(spots[0].name)}, day by day` : `Your places on ${esc(P().longDate(at))}`}</caption><thead role="rowgroup"><tr role="row"><th scope="col" role="columnheader"><span class="sr">${solo ? 'Day' : 'Place'}</span></th>${cols}</tr></thead><tbody role="rowgroup">${rows.join('')}</tbody></table>
    ${spots.length > PLACES_SHOWN ? `<p class="ret-do">${act('all', allPlaces ? 'Show fewer' : `Show all ${spots.length} places`, 'textbtn')}</p>` : ''}
    <p class="meta">Risk is SwimSignal's forecast of sewage pollution, not a water test. Water is an estimate unless it says measured. A dash means no figure for that day.</p></section>`;
}
const radio = (k, label, p) => `<label class="ret-sel">${label}<select name="${k}">${CHOICES[k].map(([v, w]) => `<option value="${v}"${v === p[k] ? ' selected' : ''}>${esc(w)}</option>`).join('')}</select></label>`;
// inSheet: on Plan, under Filters, where the sheet's own Close button is the way out.
function prefsHtml(inSheet = false) {
  const kept = prefs(), p = kept || PREFS, week = [[1, 'Mon'], [2, 'Tue'], [3, 'Wed'], [4, 'Thu'], [5, 'Fri'], [6, 'Sat'], [0, 'Sun']];
  return `<form class="ret-prefs" id="ret-prefs" aria-label="What suits you"><fieldset><legend>Days you swim</legend>${week.map(([d, w]) => `<label><input type="checkbox" name="day" value="${d}"${p.days.includes(d) ? ' checked' : ''}>${w}</label>`).join('')}</fieldset>
    ${radio('max', 'Pollution risk', p)}${radio('water', 'Water', p)}${radio('air', 'Air, warmest that day', p)}${radio('wind', 'Wind', p)}
    <p class="meta">Kept in this browser and sent nowhere. Many places have no water temperature for the days ahead; those days say so and never match.</p>
    <p class="ret-do"><button type="submit" class="btn">Keep these</button>${kept ? act('prefs-clear', 'Clear', 'textbtn') : ''}${inSheet ? '' : act('prefs-close', 'Cancel', 'textbtn')}</p></form>`;
}

// -------------------------------------------------- a watched swim
const watchOf = (id, day) => watches().find(w => w.id === id && w.day === day) || null;
const nowRecord = (s, day) => outingWatchRecord(s, day, data().generated_at, nowMs());
function watchState(w) {
  const s = A.spot(w.id); if (!s) return null;
  const now = nowRecord(s, w.day), r = outingWatchLines(w.was, now), began = `${localDay(w.was.at) === today() ? 'today' : `on ${dayName(localDay(w.was.at))}`} at ${clock(w.was.at)}`;
  // On the day itself, whether the overflow monitors upstream are reporting (model.js, overflowFact, through briefing).
  const f = w.day === today() ? P().briefing(s, data(), nowMs()).facts.find(x => x.k === 'Overflows upstream') : null;
  return { s, began, ...r, unread: !!now.unread, live: f ? `Overflows upstream: ${f.v}. ${f.note}` : '' };
}
const watchLead = r => !r.compared ? `Watching since ${r.began}. When a newer forecast is issued, this says what has changed.` : r.changed ? `${r.changed === 1 ? 'One thing has' : `${r.changed} things have`} changed in the level, the notice or the readings since you began watching ${r.began}.` : `No change in the forecast level${r.unread ? '' : ' or the official notice'} since you began watching ${r.began}.`;
const tabName = d => (d === today() ? 'Today' : `${dayName(d).slice(0, 3)} ${noon(d).getDate()}`);
const awaySaid = d => { const k = Math.round((noon(d) - noon(today())) / 864e5); return k <= 0 ? 'Today' : k === 1 ? 'Tomorrow' : `In ${k} days`; };
const hourSaid = w => (/^\d{2}$/.test(w.hour || '') ? ` at ${w.hour}:00` : '');
// A watched swim on Home: when, where, the level now, the day's weather, and what has moved since the watch began.
function watchedHtml() {
  const rows = watches().map(w => ({ w, r: watchState(w) })).filter(x => x.r); if (!rows.length) return '';
  return `<section class="ret ret-watched" aria-labelledby="ret-watched-h"><h2 id="ret-watched-h">${rows.length === 1 ? 'Your next swim' : 'Your next swims'}</h2><ul class="ret-list">${rows.map(({ w, r }) => {
    const lv = levelOn(r.s, w.day), moved = r.changed ? r.lines.filter(t => /Changed: /.test(t)) : [], o = P().official(r.s), [water, air, wind, rain] = figures(r.s, w.day);
    const sky = [water ? `water ${/measured/.test(water) ? 'measured at' : 'about'} ${parseFloat(water)} °C` : '', air ? `air ${air} °C` : '', wind ? `wind ${wind} mph` : '', rain ? `${lowerFirst(rain)} mm of rain in 2 days` : ''].filter(Boolean).join(', ');
    return `<li><span class="ret-when">${esc(awaySaid(w.day))}, ${esc(P().longDate(w.day))}${esc(hourSaid(w))}</span><b><a href="${A.link({ id: w.id, day: w.day, ...(w.hour ? { hour: w.hour } : {}) })}">${esc(r.s.name)}</a></b>
      ${o ? `<p class="ret-solo"><b>${esc(o.label)}:</b> ${esc(o.brief)}. ${o.ask}</p>` : ''}
      <p class="ret-now"><span class="ret-lv ${RANK[lv] !== undefined ? P().cls(lv) : 'lv-none'}">${esc(P().levelWords(lv))}</span>${sky ? `<span>${esc(P().capFirst(sky))}</span>` : ''}</p>
      ${[...moved, r.live].filter(Boolean).length ? `<ul>${[...moved, r.live].filter(Boolean).map(t => `<li>${esc(t)}</li>`).join('')}</ul>` : ''}${w.hour ? `<p class="jw-wx" data-jwatch data-id="${esc(w.id)}" data-day="${w.day}"></p>` : ''}<p class="meta">${esc(watchLead(r))}</p><div class="ret-notify" data-quiet data-id="${esc(w.id)}" data-day="${w.day}"></div></li>`; }).join('')}</ul><p class="meta" id="ret-said" role="status">${esc(watchSaid)}</p></section>`;
}
// One watched swim: what has changed, then what to do with it. The same on the place's page and on Plan. now: the hour the
// page shows, where it can differ from the one watched.
const J = () => window.PVJourney || null;
const atTime = hour => (hour && J() ? ` at ${J().clock(hour)}` : '');
function swimHtml(s, w, now = w.hour, ask = true) {
  const r = watchState(w), ids = ` data-id="${esc(s.id)}" data-day="${w.day}"`; if (!r) return '';
  return `<div class="ret-on"><h3>Watching ${esc(P().longDate(w.day))}${atTime(w.hour)}</h3><p>${esc(watchLead(r))}</p><ul>${[...r.lines, r.live].filter(Boolean).map(t => `<li>${esc(t)}</li>`).join('')}${w.hour ? `<li data-jwatch${ids}></li>` : ''}</ul>
    <p class="meta">The pollution level is for the whole day${w.hour ? ', the weather for the hour' : ''}.</p>
    <div class="ret-notify"${ids}></div>
    <p class="ret-do">${now && now !== w.hour ? act('watch', `Change to ${J().clock(now)}`, 'btn', `${ids} data-hour="${now}"`) : ''}${act('share-swim', 'Share this swim', 'btn', `${ids} data-hour="${w.hour || ''}"`)}${!ask || A.saved().includes(s.id) ? '' : act('save', 'Save this place', 'textbtn', ` data-id="${esc(s.id)}"`)}${act('unwatch', 'Stop watching', 'textbtn', ids)}</p></div>`;
}
// "Planning a swim here?": the day and the hour of it, which are the page's own (a change to either changes the page and
// its address), the weather at that hour, and Watch this swim.
function watchHtml(s, day, hour = null) {
  if (typeof outingWatchRecord !== 'function') return '';
  const dates = P().dates(data()).filter(d => d >= today()), on = watches().filter(w => w.id === s.id), cur = on.find(w => w.day === day), rest = on.filter(w => w !== cur);
  const when = `<div class="ret-add"><label class="ret-sel">Going on<select id="ret-day">${dates.map(d => `<option value="${d}"${d === day ? ' selected' : ''}>${d === today() ? 'Today' : esc(P().longDate(d))}</option>`).join('')}</select></label>
    ${J() ? `<label class="ret-sel">At<select id="ret-hour">${J().options(hour, day)}</select></label>` : ''}${cur || !dates.includes(day) || watches().length >= MAX_WATCH ? '' : act('watch', 'Watch this swim', 'btn', ` data-id="${esc(s.id)}" data-day="${day}" data-hour="${hour || ''}"`)}</div>
    ${hour && J() ? `<p class="jw-wx" data-jwx="line" data-id="${esc(s.id)}" data-day="${day}" data-hour="${hour}"><b>${J().clock(hour)}</b> Reading the weather…</p>` : ''}`;
  const more = cur ? '' : watches().length >= MAX_WATCH ? `<p class="meta">You are watching ${MAX_WATCH} swims, the most there can be.</p>`
    : '<p class="meta">Home, this page and Plan then say what has changed for that day. Kept in this browser.</p>';
  const others = rest.length ? `<p class="meta">Also watching here: ${rest.map(w => `<a href="${A.link({ id: s.id, day: w.day, hour: w.hour || null })}">${esc(P().longDate(w.day))}${atTime(w.hour)}</a>`).join(', ')}.</p>` : '';
  return `<div class="ret-watch"><h2>Watch a day here</h2>${when}${more}${cur ? swimHtml(s, cur, hour, false) : ''}${others}<p class="meta" id="ret-said" role="status">${esc(watchSaid)}</p></div>`;
}
// Begins a watch, or moves one already on to another hour: what the place showed when it began stays, and the weather is
// noted afresh for the new hour, once its file is read. { ok: it is watched, kept: this browser kept it }.
function watch(id, day, hour = null) {
  const s = A && A.spot(id), old = s && watchOf(id, day); if (!s || !ISO.test(day || '')) return { ok: false, kept: false };
  if (!old && watches().length >= MAX_WATCH) { watchSaid = `You are watching ${MAX_WATCH} swims, the most there can be. Stop one first.`; return { ok: false, kept: false }; }
  const keep = w => setWatches([...watches().filter(x => !(x.id === id && x.day === day)), w].sort((a, b) => (a.day < b.day ? -1 : a.day > b.day ? 1 : 0)));
  if (!old || (hour && old.hour !== hour)) {
    keep({ id, day, was: old ? old.was : nowRecord(s, day), ...(hour ? { hour } : {}) }); if (!old) count('watch');
    if (hour && J()) J().noteFor(id, day, hour).then(wx => { const w = watchOf(id, day); if (wx && w && w.hour === hour && !w.wx) { keep({ ...w, wx }); J().mount(document); } });
  }
  watchSaid = memWatch ? 'Watching for this visit only: this browser is not keeping site data.' : '';   // the panel drawn next says the rest, and takes the focus
  return { ok: true, kept: !memWatch };
}

// -------------------------------------------------- the slots
const wrap = (html, one) => (html ? `<div class="ret-slot${one ? ' is-one' : ''}">${html}</div>` : '');
// Whether this browser showed one of these places on an earlier day: the Home Screen is offered on Home only then.
const returned = spots => spots.some(s => { const k = OPENED[s.id]; return k && [k.prev, k.cur].some(n => n && n.day < today()); });
// With something changed at a saved place, Home says it first, over the places (app.js, nxHome), and not again below.
function changedTop() {
  if (!A || !data()) return '';
  const spots = mine(); if (!spots.length || !since(spots).some(x => x.r && x.r.items.length)) return '';
  return wrap(changedHtml(spots), true);
}
function homeSlot() {
  if (!A || !data()) return ''; noticeSaves();
  const spots = mine(), w = watchedHtml(), c = spots.length && !changedTop() ? changedHtml(spots) : '';
  return wrap(spots.length ? c + w + daysHtml(spots) + (returned(spots) ? '<div class="ret-keep"></div>' : '') : w + firstHtml(), !c || !w);   // one part, or two side by side
}
function savedNote(s) {
  if (!keptOK) return '<p><b>Saved for this visit only.</b> This browser is not keeping site data, so it will be gone when you close the page.</p>';
  const app = window.PVAlerts && window.PVAlerts.where.inApp;
  return `<p><b>Saved.</b> Next time you open SwimSignal, Home says what has changed at ${esc(s.name)} since today. <a href="${A.link({})}">See it on Home</a></p>
    ${app ? `<p class="meta">This is the ${esc(app)} app's own browser, which keeps its places apart. Open this page in ${esc(window.PVAlerts.where.own)} to save it there too.</p>` : ''}`;
}
function placeSlot(s, day, hour = null) {
  if (!A || !data() || !s || s.unlisted) return ''; noticeSaves(); lastOpened = s.id;
  const kept = A.saved().includes(s.id);
  const first = kept ? (justSaved === s.id ? `<div class="ret-saved">${savedNote(s)}</div>` : '')
    : `<div class="ret-ask"><p><b>Swim here often?</b> Save it, and Home opens on it, with what has changed since you last looked. No account.</p><p class="ret-do">${act('save', 'Save this place', 'btn', ` data-id="${esc(s.id)}"`)}</p></div>`;
  return wrap(`<section class="ret ret-placebox" aria-label="Plan, watch or save this place">${watchHtml(s, day, hour)}${first}</section>`);
}
function savedSlot() { if (!A || !data()) return ''; noticeSaves(); const places = mine(); return wrap(watchedHtml() + (places.length ? daysHtml(places) : ''), true); }

// Once drawn: note what was shown, so the next look has something to compare with, and ask the browser about alerts.
function drawn(route, s) {
  if (!A || !data()) return;
  const at = route.day && route.day !== today(), looking = at ? [] : s ? [s].filter(x => A.saved().includes(x.id)) : !route.view && !route.area && !route.q || route.view === 'saved' ? mine() : [];
  if (!counted && cameBack(OPENED, A.saved(), looking.map(x => x.id), today())) { counted = true; if (!window.PVBack || window.PVBack.once()) count('savedback'); }
  if (looking.length) A.note(looking);
  notify();
}

// ------------------------------------------------------------------------------------------------ notifications
// For a watched day, through the alert service's alerts for a date. Nothing is asked of the browser and nothing is sent
// until a button here is pressed; where alerts are off, what would be sent is said first.
const sends = advice => 'This sends SwimSignal\'s alert service your browser\'s push address, your saved places, and this place and day. Nothing else about you. '
  + 'You get a notification if this day\'s forecast moves to or from high or very high risk, or the official notice here changes. A rise for today or tomorrow comes without waiting; other risk changes are sent once a day, from about 6pm. A change in the weather is shown on the page, not sent. Your saved places\' alerts come on too: one when a saved place reaches high or very high risk, at most once a day for each, and once more if it goes from high to very high risk' + (advice ? ', and one when official advice is newly shown at one' : '') + '. '
  + 'Turn it all off under Saved, Alerts. An alert can be late or not come at all, so no alert does not mean the water is clean. ';
function notifyHtml(st, on, day, where, id = '') {
  const d = esc(dayName(day)), of = ` data-id="${esc(id)}" data-day="${day}"`;
  if (st === 'on') return on ? `<p class="meta">A notification is on for ${d}, for changes to or from high risk. ${act('notify-stop', 'Stop it', 'textbtn', of)}</p>` : act('notify', `Notify me about high risk on ${d}`, 'btn', of);
  if (st === 'off') return asking === `${id} ${day}` ? `<div class="ret-consent"><p>${sends(where.advice === true)}<a href="privacy.html">Privacy notice</a>.</p><p class="ret-do">${act('notify-on', 'Allow notifications', 'btn', of)}${act('notify-no', 'Not now', 'textbtn', of)}</p></div>`
    : act('notify-ask', `Notify me about high risk on ${d}`, 'btn', of);
  if (st === 'none') return '';
  const why = st === 'ios' ? 'On iPhone and iPad, notifications work only from the Home Screen app.' : st === 'inapp' ? `Notifications do not work in the ${esc(where.inApp)} app's browser.`
    : st === 'blocked' ? 'Notifications are blocked for this site in your browser settings.' : 'This browser cannot show notifications from websites.';
  return `<p class="meta">${why} Open SwimSignal to see what has changed.</p>`;
}
const keptFor = sub => { const D = SpotDate; return D.keptDates(read(D.DATES_KEY), sub.endpoint, today()); };
async function notify() {
  const slots = [...document.querySelectorAll('.ret-notify')]; if (!slots.length || typeof outingPushState !== 'function' || typeof SpotDate !== 'object') return;
  const st = await outingPushState(), list = st.sub ? keptFor(st.sub) : [];
  // On Home nothing is said where notifications cannot be had: the place's own page says why.
  for (const el of slots) if (el.isConnected) el.innerHTML = 'quiet' in el.dataset && !['on', 'off'].includes(st.state) ? '' : notifyHtml(st.state, SpotDate.hasDate(list, el.dataset.id, el.dataset.day), el.dataset.day, { ...((window.PVAlerts || {}).where || {}), advice: !!(data().push && data().push.advice) }, el.dataset.id);
}
async function setNotify(id, day, want) {
  const st = await outingPushState(); if (!st.sub) throw new Error('alerts are off in this browser');
  const D = SpotDate, next = D.withDate(keptFor(st.sub), id, day, want);
  if (want && next.length > D.MAX_DATES) throw new Error(`there are already notifications for ${D.MAX_DATES} days, the most there can be`);
  await D.sendDates(data().push.url, st.sub, next); D.storeDates(st.sub, next);
}

// ------------------------------------------------------------------------------------------------ presses
const said = t => { watchSaid = t; const el = document.getElementById('ret-said'); if (el) el.textContent = t; };
const focusOn = q => { const el = document.querySelector(q); if (el) { if (!el.matches('a, button, select, input')) el.tabIndex = -1; el.focus({ preventScroll: true }); } };
async function press(b) {
  const what = b.dataset.ret, id = b.dataset.id, day = b.dataset.day, at = () => (A.spot(id) || {}).name;
  if (what === 'day' || what === 'all') { if (what === 'day') dayPicked = day; else allPlaces = !allPlaces; const y = window.scrollY; A.draw(); window.scrollTo(0, y); focusOn(what === 'day' ? `[data-ret="day"][data-day="${day}"]` : '[data-ret="all"]'); return; }
  if (what === 'save') { save(id); focusOn('.ret-saved') ; return; }
  if (what === 'find') { const q = document.getElementById('q'); if (q) q.focus(); return; }
  if (what === 'prefs') { prefsOpen = true; A.draw(); focusOn('#ret-prefs input'); return; }
  if (what === 'prefs-close' || what === 'prefs-clear') { if (what === 'prefs-clear') write(PREFS_KEY, null); prefsOpen = false; A.draw(); focusOn('[data-ret="prefs"]'); return; }
  if (what === 'watch') { const r = watch(id, day, b.dataset.hour || null); A.draw(); if (r.ok) focusOn('.ret-on h3'); return; }
  if (what === 'share-swim') { A.share(id, day, b.dataset.hour || null, said); return; }
  if (what === 'notify-ask') { asking = `${id} ${day}`; await notify(); focusOn('[data-ret="notify-on"]'); return; }
  if (what === 'notify-no') { asking = ''; await notify(); focusOn(`[data-ret="notify-ask"][data-id="${CSS.escape(id)}"][data-day="${day}"]`); return; }
  b.disabled = true; said('');
  try {
    if (what === 'unwatch') {
      // The day's notification goes with the watch. If the service cannot be told, the watch stays, so nothing is on unseen.
      const st = typeof outingPushState === 'function' ? await outingPushState() : {};
      if (st.sub && SpotDate.hasDate(keptFor(st.sub), id, day)) await setNotify(id, day, false);
      setWatches(watches().filter(w => !(w.id === id && w.day === day))); watchSaid = `No longer watching ${P().longDate(day)}.`; A.draw(); focusOn('[data-ret="watch"]'); return;
    }
    if (what === 'notify-on') { await window.PVAlerts.turnOn(data().push, A.saved()); A.alertsChanged(); A.count('alerts'); }
    if (what === 'notify-on' || what === 'notify') { await setNotify(id, day, true); A.count('dayalert'); asking = ''; said(`You will be told if ${dayName(day)}'s forecast at ${at()} changes.`); }
    if (what === 'notify-stop') { await setNotify(id, day, false); said(`The notification for ${dayName(day)} is off.`); }
    await notify();
  } catch (e) {
    b.disabled = false; await notify();
    said(e.answer ? 'Notifications were not allowed, so nothing is sent. The watch still works here.' : `Could not change it: ${e.message}. The watch still works here.`);
  }
}
if (typeof document !== 'undefined' && document.addEventListener) {
  // Before the forecast is read, app.js keeps a press of Save (pressEarly) and only "Find a place" can be done.
  document.addEventListener('click', e => {
    if (A && data() && e.target && e.target.closest && e.target.closest('.ret-changed a, .ret-changed summary')) changesUsed();
    const b = e.target.closest && e.target.closest('[data-ret]'); if (!b) return;
    if (A && data()) press(b); else if (b.dataset.ret === 'find') { const q = document.getElementById('q'); if (q) q.focus(); }
  });
  document.addEventListener('change', e => { const t = e.target; if (!A || !data() || !t || (t.id !== 'ret-day' && t.id !== 'ret-hour')) return;
    watchSaid = ''; const v = q => (document.getElementById(q) || {}).value || null; A.when({ day: v('ret-day'), hour: v('ret-hour') }); });
  document.addEventListener('submit', e => { if (!e.target || e.target.id !== 'ret-prefs') return; e.preventDefault();
    const f = new FormData(e.target), num = k => Number(f.get(k)) || 0;
    const next = readPrefs(JSON.stringify({ days: f.getAll('day').map(Number), max: f.get('max'), water: num('water'), air: num('air'), wind: num('wind') }));
    write(PREFS_KEY, next); prefsOpen = false; count('prefs'); A.draw(); focusOn('[data-ret="prefs"], #ret-prefs [type="submit"]'); });
}
// api: { P, data(), now(), spot(id), saved(), add(id), note(spots), link(route), route(), draw(), count(event, id), alertsChanged(),
//        when({ day, hour }): the page moves to them, share(id, day, hour, said): the share sheet, or the link copied }
// The record between looks: one file for everyone, asked for only where this browser has looked at a place before.
function init(api) {
  A = api; OPENED = A.P.readBriefNotes(read(NOTES_KEY));
  if (limitsSet() && typeof fetch === 'function') fetch('choose/hours.json').then(r => (r.ok ? r.json() : null)).then(f => { if (f) { hoursFile = f; if (A.data()) A.draw(); } }).catch(() => {});
  if (Object.keys(OPENED).length && typeof fetch === 'function') fetch('data/since-visit.json').then(r => (r.ok ? r.json() : null)).then(f => { if (f) { spills = f; if (A.data()) A.draw(); } }).catch(() => {});
}

// watch, watchOf, swimHtml, prefsHtml: Plan's own use of the same watch and the same choices (app.js, nxPlan).
window.PVReturn = { init, hello, changedTop, homeSlot, placeSlot, savedSlot, drawn, save, watch, prefs, prefsHtml, watchOf: (id, day) => (A ? watchOf(id, day) : null), swimHtml: (id, day) => { const s = A && A.spot(id), w = s && watchOf(id, day); return w ? swimHtml(s, w) : ''; }, said: () => watchSaid,
  watches: () => (A ? watches().map(w => ({ id: w.id, day: w.day })) : []),
  rules: { WATCH_KEY, PREFS_KEY, MAX_WATCH, PREFS, greeting, comingSaid, readPrefs, suits, suitsSaid, between, dayHours, changesOf, sinceFor, sinceWords, swimDays, cameBack, readWatches, notifyHtml } };
})();
