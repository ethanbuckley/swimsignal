// SwimSignal, the redesign preview (src/dipcast/site/preview/). This file is the model: plain functions over the
// published data, with no document, so tests/site_preview.test.cjs can run them in Node. app.js draws what they return.
//
// Two files of rules are loaded before this one, because a level or an official notice must never read differently
// here: ../levels.js (the level, its words, what to do) and ../eatoday.js (official advice and its reviewed wording).
// Only names those two files define are used. The place-first shape and the river as a line come from the /next/
// trial (PR #729), whose model this began as.
(function () {
'use strict';

// ------------------------------------------------------------------------------------------------ small helpers
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const capFirst = s => { s = String(s ?? ''); return s.charAt(0).toUpperCase() + s.slice(1); };
const isNil = v => v === null || v === undefined;
const httpsLink = u => /^https:\/\/[^\s"<>]+$/.test(u || '');
const fold = s => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
const list = a => a.length <= 1 ? (a[0] || '') : `${a.slice(0, -1).join(', ')} and ${a[a.length - 1]}`;
const noon = iso => new Date(iso + 'T12:00:00');
const dayNm = iso => dayWord(iso).replace(/^on /, '');                       // "today", "tomorrow", "Sunday"
const longDate = iso => noon(iso).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
const weekday = iso => noon(iso).toLocaleDateString('en-GB', { weekday: 'long' });
const shortDate = iso => { const d = new Date(String(iso).length === 10 ? iso + 'T12:00:00' : iso);
  return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', ...(d.getFullYear() === new Date().getFullYear() ? {} : { year: 'numeric' }) }); };
const clock = iso => new Date(iso).toLocaleString('en-GB', { weekday: 'short', hour: '2-digit', minute: '2-digit' });
const hm = iso => new Date(iso).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
const feedTime = iso => new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const agoWords = (ms, nowMs) => { const m = Math.max(0, Math.round((nowMs - ms) / 60000));
  return m < 60 ? `${m} min` : m < 48 * 60 ? `${Math.round(m / 60)} h` : `${Math.round(m / 1440)} days`; };
const num = (v, dp = 0) => Number(v).toLocaleString('en-GB', { minimumFractionDigits: dp, maximumFractionDigits: dp });
// A tab's name for a day: "Today", then the short weekday. The date beside it is the day of the month.
const tabName = iso => iso === today() ? 'Today' : noon(iso).toLocaleDateString('en-GB', { weekday: 'short' });
// A day as a sentence uses it: "today", "tomorrow", "on Saturday" (levels.js, dayWord); as a heading: "Saturday".
const headDay = iso => iso === today() ? 'today' : weekday(iso);

// Two of levels.js's own one-liners that it does not export, said again here in its words: how many monitored
// overflows the trace found upstream, and whether the water is rated poor.
const upstreamCount = s => (s.upstream_summary || {}).overflows || 0;
const ratedPoor = s => !!(s.classification && s.classification.class) && String(s.classification.class).toLowerCase() === 'poor';

// ------------------------------------------------------------------------------------------------ distance
const KM_PER_MILE = 1.609344;
const mph = k => Math.round(k * 0.621371);   // the wind is stored in km/h and said in mph, as on a beach's page
function kmBetween(a, b) {
  const R = 6371, rad = x => x * Math.PI / 180, dLat = rad(b.lat - a.lat), dLon = rad(b.lon - a.lon);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}
const COMPASS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
function compass(a, b) {
  const rad = x => x * Math.PI / 180, y = Math.sin(rad(b.lon - a.lon)) * Math.cos(rad(b.lat));
  const x = Math.cos(rad(a.lat)) * Math.sin(rad(b.lat)) - Math.sin(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.cos(rad(b.lon - a.lon));
  return COMPASS[Math.round(((Math.atan2(y, x) * 180 / Math.PI) + 360) % 360 / 45) % 8];
}
// Straight-line miles, said as such where they show: "6 miles north-west", "under a mile east".
const milesSaid = (km, dir = '') => { const m = km / KM_PER_MILE;
  return `${m < 1 ? 'under a mile' : `${Math.round(m)} mile${Math.round(m) === 1 ? '' : 's'}`}${dir ? ' ' + dir : ''}`; };

// ------------------------------------------------------------------------------------------------ the data, as read
// Readings age where the page is read, as on the live page (index.html, ageReadings): a company's quiet feed stops
// counting as a live "not discharging" unless its time is current by the map's rule (feedNow: a full time with its
// zone, not after now, at most six hours old). Until 20 December 2026 only a readable time over six hours old was aged,
// so a missing, unreadable, zoneless or future time counted as current (cross-PR review of #1087). Once per spot.
const FEED_CURRENT_MS = 6 * 3600e3;
function ageSpot(s, nowMs) {
  const n = s.now; if (!n || !Array.isArray(n.quiet_by_feed)) return s;
  n.aged = n.aged || [];
  for (const f of n.quiet_by_feed) {
    if (feedNow({ feed_updated_at: f.updated_at }, nowMs) || n.aged.includes(f.company)) continue;
    n.aged.push(f.company);
    n.monitored_upstream = Math.max(0, (n.monitored_upstream || 0) - f.overflows);
    if (Number.isFinite(n.monitored_weight) && Number.isFinite(f.weight)) n.monitored_weight = Math.max(0, n.monitored_weight - f.weight);
    n.stale_upstream = (n.stale_upstream || 0) + f.overflows; }
  return s;
}
// The data file made ready: the reader's day (levels.js, readerDay), each spot aged and moved on to that day.
function prepare(data, nowMs) {
  const day = readerDay(data.generated_at, nowMs), built = String(data.generated_at).slice(0, 10);
  setToday(day);
  for (const s of data.spots) { ageSpot(s, nowMs); fromDay(s, day, built); }
  return data;
}
// One place that is not in the forecast's list (a point tapped on the map, worked out in the browser by anypoint.js),
// made ready as the listed ones are: its readings aged, its days from the reader's own day.
function prepareOne(s, data, nowMs) {
  ageSpot(s, nowMs); fromDay(s, readerDay(data.generated_at, nowMs), String(data.generated_at).slice(0, 10));
  return s;
}
// A place page's title, word for word as the build writes it (build_site.spot_title; index.html's spotTitle): "sewage"
// and "swimming" are the words people search with. No spill forecast where the trace found no overflow upstream.
function placeTitle(s) {
  const none = (s.error && !String(s.error).startsWith('forecast failed')) || (s.upstream_summary || {}).overflows === 0;
  return `${s.name}: ${none ? 'swimming and sewage overflows' : 'sewage spill risk for swimming'} · SwimSignal`;
}
// The dates the forecast covers, from the spot with the most days left: after a build across midnight some have four.
const dates = data => data.spots.reduce((m, s) => daily(s) && s.days.length > m.length ? s.days : m, []).slice(0, 5).map(d => d.date);
// When the companies' live feeds were last read by the build, in ms; NaN without it. The file writes a space where
// ISO has a T, which Safari's Date.parse refuses.
const polledMs = data => Date.parse(String(((data || {}).build || {}).live_feeds ? data.build.live_feeds.polled_at || '' : '').replace(' ', 'T'));
const pollAt = data => { const t = polledMs(data); return Number.isFinite(t) ? clock(t) : ''; };
// "Issued Tue 13:21, 14 min ago". A forecast over eight hours old is said to be old: builds are a median 4.6 h apart.
const STALE_MS = 8 * 3600e3;
function issuedWords(data, nowMs) {
  const t = Date.parse(data.generated_at);
  if (!Number.isFinite(t)) return { text: 'Issue time not given', stale: true, note: 'This forecast gives no issue time, so its age is not known.' };
  const stale = nowMs - t > STALE_MS, sameDay = new Date(t).toDateString() === new Date(nowMs).toDateString();
  return { text: `Issued ${sameDay ? hm(t) : clock(t)}, ${agoWords(t, nowMs)} ago`, stale,
    note: stale ? `This forecast is ${agoWords(t, nowMs)} old, older than usual. Levels and live readings may have changed since it was issued.` : '' };
}

// ------------------------------------------------------------------------------------------------ official advice
// A reviewed official notice comes before the forecast and is never folded into it (eatoday.js has the rules and
// the words). `restricts`: its reviewer marked it as restricting swimming; only then "advice" and "follow".
function official(s) {
  const items = eaTodayAdvice(s);
  if (!items.length) return null;
  const restricts = eaTodayRestricts(s);
  // `label` names the notice wherever its short form is shown ("Official advice", "Local rule"), `ask` what to do about it,
  // `notice` whether any of it is an official pollution notice (local advice alone is not: eatoday.js, eaTodayLocal).
  return { restricts, title: eaTodayTitle(s), label: eaTodayLabel(s), noun: eaTodayNoun(s), lead: eaTodayLead(s), mark: eaTodayMark(s), ask: restricts ? 'Follow it first.' : 'Read it first.', notice: eaTodayNotices(s).length > 0,
    items: items.map(o => ({ line: o.line, publisher: o.publisher, link: httpsLink(o.link) ? o.link : '', checked: eaTodayChecked(o) })),
    first: `${restricts ? `Follow this ${eaTodayWhat(s)} first` : 'Read this notice first'}. It is not SwimSignal's, and the forecast below does not include it.`,
    act: eaTodayAct(s), brief: eaTodayBrief(s) };
}

// ------------------------------------------------------------------------------------------------ the five days
const levelWords = l => COVER[l] || (ORDER[l] !== undefined ? `${capFirst(l)} risk` : 'No forecast for this day');
// The level where swimming is advised against or not permitted. "Low risk" there reads as leave to swim, so the words
// say what the level is of: the spill risk where that set it, else the pollution risk (a rating, a sample, the estimate).
function apartWords(s, iso) {
  const l = dayLevel(s, iso); if (ORDER[l] === undefined) return levelWords(l);
  const row = dayRows(s).find(d => d.date === iso);
  return `${row && spillSet(s, row.r) ? 'Sewage spill' : 'Pollution'} risk: ${l}`;
}
const shortLevel = l => ORDER[l] !== undefined ? capFirst(l) : plainLevel(l) ? 'No daily level' : 'No forecast';
const cls = l => ORDER[l] !== undefined ? 'lv-' + l.replace(' ', '') : plainLevel(l) ? 'lv-clear' : 'lv-none';
// The rain runs' range on days 3 to 5, where the bar is the spill risk's own (index.html, bandPlace and bandSaid).
function bandFor(s, x, i, r) {
  const b = x.band;
  if (i < 2 || !b || isNil(b.low) || isNil(b.high) || isNil(x.risk) || !(b.high - b.low >= 0.02) || !r.level || r.level !== x.label) return null;
  const a = spillLevel(b.low), z = spillLevel(b.high);
  return { low: b.low, high: b.high, said: `Range from three other Met Office rain runs: ${a === z ? `${a} risk` : `${a} to ${z} risk`}.` };
}
// One row for each day with a forecast: the level (levels.js, risk), what set it, and the sewage spill risk as shown.
function dayRows(s) {
  if (!daily(s)) return [];
  return (s.days || []).slice(0, 5).map((x, i) => { const has = !isNil(x.risk), r = has ? risk(s, x) : { level: null, by: null };
    return { date: x.date, x, r, level: r.level, score: has ? Math.round(x.risk * 100) : null, own: has ? x.label : null, band: bandFor(s, x, i, r) }; });
}
// The five tabs for a place: every date the forecast covers, with this place's level on it. A place with no daily
// forecast has one level for every day, and its tabs say so.
function dayTabs(s, data) {
  const rows = dayRows(s), by = new Map(rows.map(r => [r.date, r])), l = level(s), o = official(s), apart = o && o.restricts;   // apart: the level says what it is of
  return dates(data).map(d => { const r = by.get(d), lv = daily(s) ? (r && r.level) || NO_FORECAST : l;
    return { date: d, name: tabName(d), dom: noon(d).getDate(), level: lv, cls: daily(s) ? cls(lv) : '', short: daily(s) ? shortLevel(lv) : '',
      said: `${capFirst(longDate(d))}: ${daily(s) ? (r && r.level ? apart ? apartWords(s, d).replace(/^./, x => x.toLowerCase()) : `${r.level} risk` : 'no forecast') : levelWords(l).toLowerCase() + ', the same every day'}` }; });
}
// The first later day whose level is lower than the day shown: [date, level], low first, else moderate. Never at a
// water rated poor (every day is at least high) or under official advice restricting swimming. Never a day before the
// water from right now's spills has passed (now.clears_at, a UK date): only today carries right now's level, so a later
// day can read lower while the spill is still on its way (levels.js, backToLow, 5 Nov 2026; until 1 Dec 2026 the
// redesign offered "Low risk here tomorrow" under "should have passed and died off by Thursday 00:39").
const UK_DAY = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit' });
function clearsDay(s, nowMs = Date.now()) {
  const c = s.now && s.now.clears_at, t = c ? Date.parse(c) : NaN;
  return Number.isFinite(t) && t > nowMs ? UK_DAY.format(new Date(t)) : null;
}
function lowerDay(s, iso, nowMs = Date.now()) {
  const o = official(s);
  if (!daily(s) || (o && o.restricts) || ratedPoor(s)) return null;
  const rows = dayRows(s).filter(r => r.level), at = rows.find(r => r.date === iso), passed = clearsDay(s, nowMs);
  if (!at || rank(at.level) < 1) return null;
  for (const want of [0, 1]) { const hit = rows.find(r => r.date !== iso && rank(r.level) === want && rank(r.level) < rank(at.level) && !(passed && r.date < passed));
    if (hit) return { date: hit.date, level: hit.level }; }
  return null;
}
// How many overflows upstream are expected to spill on a day, as a clause (index.html, spilling): under one on a low
// day is a spill that is possible but not expected. The day comes first, so the sentence does not end "possible today, not expected".
// some: more overflows are upstream than the forecast counts (levels.js, tooFar: their weight here is too small), so
// "the overflows upstream" would read as all of them beside Upstream's longer list. Said as the ones it counts.
function spillingSaid(x, total, when = '', some = false) {
  const e = x.expected_spilling_overflows; if (isNil(e) || !total) return '';
  const k = Math.round(e), w = when ? ' ' + when : '';
  const up = some ? 'the forecast counts here' : 'upstream';
  return k >= total ? (total === 1 ? `the ${some ? 'one ' : ''}overflow ${up} is expected to spill${w}` : `${total === 2 ? 'both' : `all ${total}`} overflows ${up} are expected to spill${w}`)
    : k >= 1 ? `about ${k} of the ${total} overflows ${up} ${k === 1 ? 'is' : 'are'} expected to spill${w}`
    : ORDER[x.label] ? `a spill from a nearby overflow upstream is possible${w}`
    : `a spill${w} is possible but not expected from ${total === 1 ? `the overflow ${some ? up : 'upstream'}` : `any of the ${total} overflows ${up}`}`;
}
// The water temperature estimate, worded by what was measured for its route and nothing more (index.html, waterEstHow).
const WT_ROUTES = new Set(['river_model', 'lake_model', 'lake_curve', 'river_off_season', 'lake_off_season', 'lake_weather']);
// A line under the water temperature (src/dipcast/water_dates.py): where samples near this date fell. Today only, and only
// on the day the range was built for.
function waterDates(d, iso, nowMs, est) {
  const out = [], today = new Date(nowMs).toLocaleDateString('en-CA', { timeZone: 'Europe/London' });
  if (!d || iso !== today) return out;
  if (d.day === iso && typeof d.low === 'number' && Array.isArray(d.years)) {
    const range = d.low === d.high ? `about ${d.low} °C` : `${d.low} to ${d.high} °C`;
    out.push(`Water samples near here around this date, ${d.years[0]} to ${d.years[1]}: 8 in 10 read ${range}.${d.ukceh ? ' Includes UKCEH data, Open Government Licence.' : ''}`);
    // Past winters, October to April: when the estimate was above this range, the water was mostly colder than the estimate.
    if (est && /_off_season$/.test(est.route || '') && est.date === iso && est.temp_c > d.high) out.push("Today's estimate is above that. On past days like this, the water was mostly colder than the estimate.");
  }
  return out;
}
// The range a weather estimate at a lake came with (lake_weather.py): 8 readings in 10 fell inside it in the test.
const likely = e => e.low_c === e.high_c ? `about ${e.low_c} °C` : `${e.low_c} to ${e.high_c} °C`;
function waterTemp(s, iso, nowMs) {
  const w = s.water_temp, e = s.water_temp_est;
  if (w && typeof w.temp_c === 'number' && w.observed_at && nowMs - Date.parse(w.observed_at) < 24 * 3600e3 && iso === today())
    return { value: `${num(w.temp_c, 1)} °C`, note: `Measured ${w.where || 'nearby'}, ${agoWords(Date.parse(w.observed_at), nowMs)} ago.${w.close ? ` Within ${num(w.close.within_c, 1)} °C of UKCEH samples from the ${w.close.of} on 9 days in 10, over ${w.close.days} days.` : ''}` };
  const est = e && typeof e.temp_c === 'number' && iso === today() && (WT_ROUTES.has(e.route) || (!e.route && s.kind === 'river' && typeof e.within_c === 'number'));
  const how = !est ? '' : !e.route || e.route === 'river_model' ? `An estimate, typically within ${num(e.within_c ?? 2)} °C.`
    : e.route === 'lake_weather' ? `A provisional estimate from the forecast weather. Likely ${likely(e)}.`
    : e.test === 'winter' && typeof e.typical_c === 'number' ? `A provisional estimate, typically within ${num(e.within_c ?? 2)} °C in a test on past winters.`
    : e.route.endsWith('_off_season') || typeof e.typical_c !== 'number' ? 'A provisional estimate, not yet checked in these months.'
    : `A provisional estimate; typical error ${num(e.typical_c, 1)} °C at ${e.route.startsWith('river') ? 'rivers' : 'lakes'} in a summer test.`;
  if (est && e.date === iso) return { value: `About ${e.temp_c} °C`, note: how };
  // A later day at a river spot, October to December: the same estimate from the forecast's air, with the error 9 times
  // in 10 that PR #902 measured for days 1 to 4 ahead (docs/WATER-TEMP-DAYS-2026-12.md). The build holds the month
  // gate (water_temp_ahead.py) and sends only the days it covers, so a day it did not send has no figure here.
  const d = iso >= today() ? daysAhead(s, iso) : null;
  if (d) return { value: `About ${d.temp_c} °C`, ahead: true,
    note: `A provisional estimate: give or take ${num(s.water_temp_days.give_or_take_c)} °C, 9 times in 10, in a test on October to December 2026.` };
  // After midnight, until the first build of the day (levels.js, readerDay): the last build's estimate is for
  // yesterday. It is shown with its own day in the figure's words, so it is never read as today's, and with the error
  // its own test measured, which was for that day's water. Only the day before: an older page shows none.
  if (est && e.date === dayBefore(iso)) return { value: `About ${e.temp_c} °C, estimated for ${weekday(e.date)}`, dated: e.date, note: how };
  return null;
}
// A dated satellite reading of a lake's surface (docs/LAKE-SAT-READING-2026-12.md; build_site.attach_lake_sat, behind
// DIPCAST_LAKE_SAT): an observation under today's Conditions, a full-width line as the lake shore's is, never part of
// the water figure, so the Water row, the cold-water line, the picture, the text to copy and the journal never read
// it. The page checks the image's age again with its own date, so a page read days after its build shows nothing
// stale. The gap sentence is PR #964's measured gap, by the months the image was taken in; its pooled figure mixes the
// seasons, so it is not used.
const LAKE_SAT_MAX_AGE_DAYS = 14;
const LAKE_SAT_SUMMER = 'In May to September it reads about 0.9 °C warmer than EA water samples taken the same day, and within about 3 °C of them 9 times in 10.';
const LAKE_SAT_WINTER = 'In October to April it has been checked against EA water samples on only 13 days, when it read about 0.6 °C colder.';
const LAKE_SAT_CREDIT = 'Landsat Collection 2 Level-2 image courtesy of the U.S. Geological Survey.';   // USGS's own wording
function lakeSatSaid(s, iso) {
  const x = s && s.lake_sat;
  if (!x || s.kind !== 'lake' || typeof x.temp_c !== 'number' || !/^\d{4}-\d{2}-\d{2}$/.test(x.date || '') || iso !== today()) return '';
  const age = Math.round((noon(iso) - noon(x.date)) / 864e5), m = +x.date.slice(5, 7);
  if (!(age >= 0 && age <= LAKE_SAT_MAX_AGE_DAYS)) return '';
  return `${x.temp_c} °C at the lake surface on ${longDate(x.date)} (Landsat). ${m >= 5 && m <= 9 ? LAKE_SAT_SUMMER : LAKE_SAT_WINTER} Not part of the estimate. ${LAKE_SAT_CREDIT}`;
}
// A lake from space (docs/LAKE-SATVIEW-2026-12.md; build_site.attach_lake_satview, behind DIPCAST_LAKE_SATVIEW): the
// newest clear Sentinel-2 picture of the lake, dated and credited as Copernicus asks, and at a lake in the often-green
// file (amendment 2) the lake-level line "This lake often appears green in satellite imagery." with the date of the
// latest clear image. Three kinds of algae evidence stay apart (docs/DESIGN.md, 15 December): this one, from past
// images; "greener than usual for this lake", a change within one lake, which has no code and stays off until it is
// validated; and an official confirmed report (Northern Ireland's line, northern_ireland.py, unchanged). Today only,
// like every line in Conditions. The page checks every date's age again with its own date. A missing image is never
// a reading: it never adds or takes away a line.
const SATVIEW_MAX_AGE_DAYS = 45;
const SATVIEW_CREDIT = year => `Contains modified Copernicus Sentinel data ${year}.`;   // Copernicus's own wording
const SATVIEW_GREEN = 'This lake often appears green in satellite imagery.';
const SATVIEW_GREEN_MEANS = 'This can be associated with algae, but satellite images cannot confirm harmful blooms or toxin levels.';
const SATVIEW_HOW = 'The picture is the newest Sentinel-2 image in which at least 9 in 10 of the lake was clear of cloud and the lake itself looked dark, as open water does. It is a picture of that day, not a measurement, and it says nothing about whether the water is fit to swim in. No picture means no clear image in the last 45 days, not anything about the water.';
const SATVIEW_HOW_GREEN = (green, clear, season) => `"Often appears green" describes this lake over the ${season} season, not this week. From May to September ${season}, ${green} of the ${clear} weeks with a clear satellite image showed water green enough for a model to estimate 20 µg/l of chlorophyll or more. We say it only where that was at least a third of at least 6 such weeks. Satellite readings like this have told lakes apart better than they have told one week from another at the same lake, so this line does not say whether today is better or worse than usual. It reads open water, not blue-green algae, toxins or the shore. Follow any official notice and the signs at the water first.`;
const dayMonth = (iso, todayIso) => { const d = noon(iso), y = d.getFullYear();
  return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'long' }) + (String(y) === String(todayIso).slice(0, 4) ? '' : ` ${y}`); };
function lakeSatviewSaid(s, iso) {
  const x = s && s.lake_satview;
  if (!x || s.kind !== 'lake' || iso !== today()) return null;
  const out = { img: '', w: 0, h: 0, alt: '', caption: '', green: '', greenMeans: '', latest: '', how: SATVIEW_HOW };
  const ok = d => /^\d{4}-\d{2}-\d{2}$/.test(d || '');
  if (ok(x.date) && typeof x.img === 'string' && /^satview\/[\w.-]+\.webp$/.test(x.img) && x.w > 0 && x.h > 0) {
    const age = Math.round((noon(iso) - noon(x.date)) / 864e5);
    if (age >= 0 && age <= SATVIEW_MAX_AGE_DAYS) {
      Object.assign(out, { img: x.img, w: x.w, h: x.h, alt: `${s.name} from space, ${dayMonth(x.date, iso)}`,
        caption: `Satellite image, ${dayMonth(x.date, iso)}. ${SATVIEW_CREDIT(x.date.slice(0, 4))}` });
    }
  }
  const g = x.often_green, n = k => Number.isInteger(g && g[k]) && g[k] >= 0;
  if (g && n('season') && n('clear_weeks') && n('green_weeks') && g.green_weeks <= g.clear_weeks && g.clear_weeks > 0) {
    out.green = SATVIEW_GREEN;
    out.greenMeans = SATVIEW_GREEN_MEANS;
    const d = x.latest_clear, age = ok(d) ? Math.round((noon(iso) - noon(d)) / 864e5) : -1;
    // No date, or one too old, says nothing: a read that stopped early is not evidence that no clear image exists.
    if (age >= 0 && age <= SATVIEW_MAX_AGE_DAYS) out.latest = `Latest clear satellite image: ${dayMonth(d, iso)}.`;
    out.how += ' ' + SATVIEW_HOW_GREEN(g.green_weeks, g.clear_weeks, g.season);
    // The credit is owed for any product made from the data, so the line carries it with no picture too.
    if (!out.img) out.caption = SATVIEW_CREDIT(age >= 0 && age <= SATVIEW_MAX_AGE_DAYS ? d.slice(0, 4) : g.season);
  }
  return out.img || out.green ? out : null;
}
// The cold-water line beside a water figure under 15 °C (idea 7, docs/USEFUL-IDEAS-2026-12.md; wording for Ethan to
// sign off, docs/DESIGN.md "A cold-water line beside the water temperature"). The RNLI's page defines water below 15 °C
// as cold and says the first effects pass in less than a minute, then "Relax and Float to Live". The same words are on
// a water's page (water_tiles.py, COLD_LINE); a test holds them equal.
const COLD_C = 15;
const COLD_URL = 'https://rnli.org/water-safety/know-the-risks/cold-water-shock';
const COLD_LINE = "Below 15 °C is cold water, the RNLI says. The shock can make you gasp and breathe fast. It passes in less than a minute: don't try to swim straight away, relax and float.";
function coldSaid(wt) {
  const t = wt ? parseFloat(String(wt.value).replace(/^About /, '')) : NaN;
  return Number.isFinite(t) && t < COLD_C ? COLD_LINE : '';
}
const dayBefore = iso => { const d = noon(iso); d.setDate(d.getDate() - 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
function daysAhead(s, iso) {
  const w = s.water_temp_days;
  if (s.kind !== 'river' || !w || !Array.isArray(w.days) || typeof w.give_or_take_c !== 'number') return null;
  return w.days.find(d => d.date === iso && typeof d.temp_c === 'number') || null;
}
// A day's rain in the 2 days to midday, as the answer and the picture both say it.
const rainSaid = mm => `${num(mm, mm < 1 ? 1 : 0)} mm`;
// The answer for one day at one place: every line the opening of a place's page shows. `iso` is a date the forecast
// covers; a place with no daily forecast has one level for every day, and its date still sets the conditions.
function answer(s, iso, data, nowMs) {
  const o = official(s), isToday = iso === today(), l = level(s);
  const out = { date: iso, dateLabel: isToday ? `Today, ${longDate(iso)}` : capFirst(longDate(iso)), everyDay: false, lead: '', head: '', why: [],
    cls: 'lv-none', level: null, act: '', modelled: '', clears: '', apart: '', score: null, conditions: [], shore: '', notes: [], unchecked: null };
  if (!daily(s)) {
    const [h, why] = headParts(s);
    out.everyDay = true; out.head = h; out.cls = cls(l); out.level = l;
    if (why) out.why.push(capFirst(why) + '.');
    out.act = o ? o.act : levelAction(s);
    if (plainLevel(l)) out.why.push(isolated(s) ? ISOLATED_WHY : `The trace found no monitored storm overflow within ${(s.assumptions || {}).max_upstream_km ?? 60} km upstream of here, so there is no daily level to give.`);
    else if (COVER[l] && s.error) out.why.push(String(s.error));
    // Today only, where the build put it (a river spot with no overflow upstream): the rain word, then what it rests on
    // after the other risks (levels.js, rainUsual; docs/RAIN-WORD-NO-OVERFLOW-2026-11.md). It sets nothing.
    const rw = isToday ? rainUsual((s.days || []).find(d => d.date === iso)) : '';
    if (rw) out.why.push(rw);
    // The same place, the same rule, at a lake bathing water that bench read 1 scored: whether today's lake estimate is
    // higher or lower than usual there (levels.js, lakeOrder; docs/LAKE-ORDER-NO-OVERFLOW-2026-11.md). It sets nothing.
    const lw = isToday ? lakeOrder((s.days || []).find(d => d.date === iso)) : '';
    if (lw) out.why.push(lw);
    if (plainLevel(l)) out.notes.push(OTHER_RISKS);
    if (rw) out.notes.push(RAIN_USUAL_SAID);
    if (lw) out.notes.push(LAKE_ORDER_SAID);
  } else {
    const row = dayRows(s).find(d => d.date === iso), r = row ? row.r : { level: null };
    if (!row || !r.level) { out.head = 'No forecast for this day'; out.act = o ? o.act : PLAIN_ACTION; }
    else {
      const spills = spillSet(s, r), cover = liveCover(s), blind = isToday && cover && cover.kind === 'none';
      const x = row.x, total = (s.upstream_summary || {}).overflows || 0, say = spillingSaid(x, total, dayWord(iso), tooFar(s) > 0);
      out.cls = cls(r.level); out.level = r.level; out.score = row.score; out.by = r.by;
      out.head = spills ? `${capFirst(r.level)} ${HEAD_SCOPE}` : `${capFirst(r.level)} risk`;
      if (o && o.restricts) { out.head = apartWords(s, iso); out.cls = 'lv-ink'; }
      if (r.by === 'record') out.why.push(ratedPoor(s) && inBathingSeason(iso) ? 'Rated poor, with advice against bathing. Every day here is at least high risk.' : 'Rated poor, so every day here is at least high risk.');
      else if (!spills) out.why.push(capFirst(dayBecause(s, r)) + '.');
      else if (r.now) out.why.push(capFirst(nowBecause(s, r)) + '.');
      if (say && r.by !== 'record') out.why.push(capFirst(say) + '.');
      // At a lake spot whose range is withheld, today's lake word (levels.js, lakeOrder; LAKE-ORDER-OVERFLOW-LAKES).
      const lw = isToday && s.ecoli_range_withheld ? lakeOrder(x) : '';
      if (lw) { out.why.push(lw); out.notes.push(LAKE_ORDER_UP_SAID); }
      out.act = o ? o.act : dayAction(s, iso);
      if (isToday) {
        if (blind || nowUnknown(s)) { out.lead = liveHead(s) || 'Live sewage spill status not known'; out.modelled = MODELLED_FROM + '.'; }
        out.clears = clearWords(s, nowMs);
      }
    }
    if (walesWords(s)) out.notes.push(walesWords(s));
    if (trialWords(s)) out.notes.push(trialWords(s));
  }
  const x = (s.days || []).find(d => d.date === iso), w = ((s.weather || {}).days || []).find(d => d.date === iso);
  if (x && !isNil(x.rain_48h_mm)) out.conditions.push({ k: 'Rain', v: rainSaid(x.rain_48h_mm), note: 'in the 2 days to midday' });
  if (w) out.conditions.push({ k: 'Air', v: `${w.tmax}°`, note: isNil(w.wind_kmh) ? 'high' : `high; wind ${mph(w.wind_kmh)} mph` }, { k: 'Daylight', v: `${w.sunrise} to ${w.sunset}`, note: '' });
  // Thunder and a high UV from the same daily figures, and at a lake which shore the day's wind falls on (levels.js).
  for (const c of [thunderSaid(w), uvSaid(w)]) if (c) out.conditions.push(c);
  out.shore = s.kind === 'lake' ? shoreSaid(w, s.lake_shore) : '';
  const wt = waterTemp(s, iso, nowMs);
  if (wt) out.conditions.push({ k: 'Water', v: wt.value, note: wt.note });
  out.lakeSat = lakeSatSaid(s, iso);   // its own line under the grid, never mixed into the water figure
  out.satview = lakeSatviewSaid(s, iso);   // the lake from space, beside it (docs/LAKE-SATVIEW-2026-12.md)
  out.cold = coldSaid(wt);
  // The gauge's level, for today only and only while its reading is fresh: the swimmer's other question after
  // pollution is whether the river is up. It was four sections down, under The place. Not part of the level.
  const gauge = isToday && gaugeCondition(s, nowMs);
  if (gauge) out.conditions.push(gauge);
  // RIVER-LEVEL-AHEAD on a later day (days 1 to 3 only, rivers only, while DIPCAST_RIVER_LEVEL_AHEAD is a, b or c):
  // the wording is outing.js's levelAhead, the one Ethan picked by the switch's letter. Its own row, never the
  // "River level" key, so it is not taken for today's reading (app.js, conditionValue) or replaced by it. An estimate,
  // never part of the level (docs/DESIGN.md, "River level on the next days").
  const rs = s.river_state, river = rs && !rs.stale && rs.water !== 'lake' && s.kind !== 'lake';
  // The day by its name, never "tomorrow": on a later day's tab the reader is already looking at that day, and
  // "Forecast for tomorrow" on Sunday's tab reads as Monday (19 Dec 2026). Rows no longer current are dropped
  // (outing.js, aheadCurrent).
  const rla = !isToday && river && typeof levelAhead === 'function' ? levelAhead(rs, iso, weekday(iso), nowMs) : '';
  if (rla) out.conditions.push({ k: 'River level forecast', v: rla,
    note: `${rs.station ? `Gauge at ${rs.station}. ` : ''}An estimate from a recent reading and the rain forecast, not a reading. Not part of the level.` });
  // The river's cloudiness, today only: an EA turbidity sensor on the spot's own river against that sensor's usual
  // (experience.js, clarityNow; docs/DESIGN.md, "River cloudiness in the conditions"). Not part of the level.
  const cl = iso === today() && typeof clarityNow === 'function' ? clarityNow(s, nowMs) : null;
  if (cl) out.conditions.push({ k: 'River cloudiness', v: cl.value,
    note: cl.word ? `${cl.where}, ${cl.when}. Not a bacteria test.` : `${cl.where}${cl.when ? `, last read ${cl.when}` : ''}` });
  if (o) out.apart = `This level is SwimSignal's forecast. The ${o.noun} above is separate.`;
  // The Environment Agency's own advice for today cannot be read by the build or the page: said, with where to look.
  if (!(o && o.notice) && eaUnchecked(s)) out.unchecked = { text: "SwimSignal cannot see today's official advice here.", link: httpsLink((s.classification || {}).url) ? s.classification.url : '', words: "Check the Environment Agency's advice" };
  return out;
}

// ------------------------------------------------------------------------------------------------ a picture to share
// Everything the picture of a place says on the day shown, in the order app.js draws it (drawPicture). The layout and
// the fixed sentences are the earlier version's (index.html, shareImage); the level, the headline, why and the days are
// this page's own (answer, dayTabs), so the picture and the page cannot disagree. An official notice comes first, in
// the earlier picture's words (index.html, shareNotice), and its short notes are its own (docs/DESIGN.md, "What to do").
// Under each day the rain, never the E. coli estimate: the earlier picture showed its percentage in the tested season
// only, and that is not carried. A place with no daily forecast has no level on any day, only its rain. The site's
// host and the place's address are added where it is drawn.
const PICTURE_DAYS = 'Pollution risk each day, and rain in the 2 days to midday.', PICTURE_RAIN = 'Rain in the 2 days to midday.';
const PICTURE_NOT = 'A pollution risk forecast, not a water test: check the signs at the water.';
// Which of the page's colours a level takes: "--k-<tone>" for its words, "--<tone>" for its mark.
const toneOf = l => ORDER[l] !== undefined ? l.replace(' ', '') : plainLevel(l) ? 'clear' : 'na';
function pictureOf(s, iso, data, nowMs) {
  const a = answer(s, iso, data, nowMs), on = daily(s), brief = eaTodayBrief(s), t = Date.parse(data.generated_at);
  const days = dayTabs(s, data).map(d => { const x = (s.days || []).find(y => y.date === d.date), lv = on && ORDER[d.level] !== undefined ? d.level : null;
    return { date: d.date, name: d.name, level: lv, tone: lv ? toneOf(lv) : 'na', word: !on ? '–' : lv ? capFirst(lv) : 'No data', risk: lv ? 'risk' : '',
      rain: x && !isNil(x.rain_48h_mm) ? rainSaid(x.rain_48h_mm) : '–' }; });
  return { brand: 'SwimSignal', name: s.name, on,
    notice: brief ? `${eaTodayLead(s)}: ${brief}. ${eaTodayFirst(s)}; the level is SwimSignal's sewage forecast only.` : '',
    when: a.dateLabel + (a.everyDay ? '. The level here is the same every day.' : ''),
    lead: a.lead ? a.lead.replace(/\.?$/, '.') : '', head: a.head, level: a.level, tone: a.cls === 'lv-ink' ? 'ink' : toneOf(a.level),
    why: [a.modelled, ...a.why].filter(Boolean),
    // Today's advice not checked where the page says so (not under an official notice), in the picture's short words.
    notes: [walesWords(s, true), trialWords(s, true), a.unchecked ? "Today's EA advice not shown: see the EA's page" : ''].filter(Boolean),
    days, caption: days.length ? (on ? PICTURE_DAYS : PICTURE_RAIN) : '',
    issued: `${Number.isFinite(t) ? `Forecast issued ${new Date(t).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' })}, ${hm(t)}. ` : ''}${PICTURE_NOT}` };
}

// ------------------------------------------------------------------------------------------------ a text for a group chat
// Most swims are arranged in a WhatsApp or Messenger group (docs/USEFUL-IDEAS-2026-12.md, idea 4). One short message
// for the day shown: the place and the day, an official notice first where there is one, the page's own headline
// with the forecast caveat once, then the day's weather and the water temperature only where the page shows them,
// and the place's page for that day. Every figure is answer()'s, so the text and the page cannot disagree.
const CHAT_NOT = 'SwimSignal forecast, not a water test';
// hour ("09"): the time of the swim, said apart from the level, which is for the whole day.
function chatTextOf(s, iso, data, nowMs, url, hour = null) {
  const a = answer(s, iso, data, nowMs), o = official(s), on = daily(s), l = level(s);
  const day = noon(iso).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });
  const lower = t => t.charAt(0).toLowerCase() + t.slice(1);
  // The level as the page heads it. With no daily forecast: the plain level says there is none, never "low"; a
  // standing level (a poor rating, algae at the last check) keeps its reason, as the page puts it under the level.
  const head = !on && plainLevel(l) ? `${a.head}, so no sewage spill level here`
    : !on && / risk$/.test(a.head) && a.why[0] ? `${a.head}, ${lower(a.why[0]).replace(/\.$/, '')}` : a.head;
  const parts = [`${s.name}, ${day}:`];
  if (o && o.brief) parts.push(`${o.lead}: ${o.brief}. ${eaTodayFirst(s)}. ${o.restricts && !a.lead ? "SwimSignal's" : 'SwimSignal:'}`);
  parts.push(`${a.lead ? `${a.lead.replace(/\.$/, '')}. ` : ''}${o && o.restricts && !a.lead ? lower(head) : head} (${o && o.brief ? 'a forecast, not a water test' : CHAT_NOT}).`);
  const w = ((s.weather || {}).days || []).find(d => d.date === iso);
  if (w && !isNil(w.tmax) && !isNil(w.wind_kmh) && w.sunrise && w.sunset) parts.push(`Air up to ${w.tmax}°, wind ${mph(w.wind_kmh)} mph, light ${w.sunrise} to ${w.sunset}.`);
  const wt = waterTemp(s, iso, nowMs);
  if (wt) parts.push(`Water ${lower(wt.value)}.`);
  if (hour) parts.push(`Swim at ${hour}:00.`);
  if (url) parts.push(url);
  return parts.join(' ');
}

// What a day's level was worked out from, in one line under the day's figures. It names what set the level, so a poor
// rating's "High risk" is never said to come from the rain and the overflows. '' where the day has no level.
function setFrom(s, iso) {
  const row = dayRows(s).find(d => d.date === iso), r = row && row.r; if (!r || !r.level) return '';
  const c = s.classification || {};
  return r.by === 'record' ? `The level is set by the Environment Agency's poor rating${c.year ? ` for ${c.year}` : ''}, which keeps every day at high risk or above.`
    : r.by === 'water' ? 'The level is set by the E. coli estimate, a model of the river and not a count.'
    : r.by === 'sample' ? 'The level is set by a recent Environment Agency sample over 900 E. coli per 100 ml.'
    : r.by === 'algae' ? "The level is set by algae at the Environment Agency's last check."
    : r.now && r.old ? `The level is set by ${nowBecause(s, r)}. ${oldSpills(s.now).stopped}. It is not a test of the water.`
    : r.now ? `The level is set by ${nowBecause(s, r)}, from the overflows' live readings. It is not a test of the water.`
    : 'Worked out from the rain and the storm overflows upstream, not from a test of the water.';
}

// ------------------------------------------------------------------------------------------------ behind the level
// Three things a level word alone runs together, kept apart: the level and what set it; the modelled sewage spill
// risk, 0 to 100, with its own word; and what the forecast could not see (overflows with no live reading, water
// across a border, overflows too far up). Each row: { key, label, value, cls, lines, meter }.
// The E. coli row's value out of season, where today carries the winter word (levels.js RIVER_USUAL_WINTER).
const WINTER_VALUE = { higher: 'Higher than usual', lower: 'Lower than usual', about: 'About usual' };
// The companies upstream whose forecasts count their overflows' polled status: the build's `live_status`, written only
// while DIPCAST_LIVE_STATUS is on (docs/LIVE-FORECAST-2026-12.md). Empty while it is off.
const statusCompanies = (s, data) => { const on = (((data || {}).live_status || {}).companies) || [];
  return ((s.upstream_summary || {}).companies || []).filter(c => on.includes(c)); };
// Under a later day's live readings: what that day's level comes from. With the switch off, the rain and past spills,
// as before. With it on, these readings too, where they are current, so a spill running now can raise the day.
function laterFrom(s, iso, data) {
  const day = capFirst(weekday(iso)), cos = statusCompanies(s, data);
  if (!cos.length) return `These are readings from now. ${day}'s level comes from the rain forecast and each overflow's past spills.`;
  const all = (s.upstream_summary || {}).companies || [];
  const where = cos.length < all.length ? `for ${list(cos)}'s overflows whose readings have been current all week` : "where an overflow's readings have been current all week";
  return `These are readings from now. ${day}'s level comes from the rain forecast, each overflow's past spills and, ${where}, these readings too. A spill running now can raise ${day} as well as today.`;
}
// One line for the tile, where the level is not the score's own band: "21 of 100", moderate, on a page that says very high.
const setApart = rows => { const lv = rows.find(r => r.key === 'level'), sp = rows.find(r => r.key === 'spill');
  if (!lv || !sp || !sp.word || lv.cls === 'lv-ink' || !lv.lines.length || lv.value.toLowerCase() === `${sp.word} risk`) return '';
  const by = lv.lines[0].split('. ')[0].replace(/\.$/, '').replace(' below', '');      // the rows it points down to are in the sheet
  return /^Set by /.test(by) ? `The level shown is ${lv.value.toLowerCase().replace(/ risk$/, '')}, ${by.replace('Set by', 'set by')}.` : ''; };
function ledger(s, iso, data, nowMs) {
  const rows = [], isToday = iso === today(), when = dayWord(iso), o = official(s);
  if (!daily(s)) {
    const l = level(s), [h, why] = headParts(s);
    rows.push({ key: 'level', label: 'Level, every day', value: h, cls: cls(l),
      lines: [plainLevel(l) ? 'Not a low level: there is no forecast to give here, low or high.' : why ? `Set by: ${why}.` : ''].filter(Boolean) });
    rows.push({ key: 'spill', label: 'Sewage spill risk, modelled', value: 'None here', cls: 'lv-none',
      lines: [isolated(s) ? 'The model has no overflow to work from at this lake.' : 'The model works from monitored overflows upstream, and the trace found none.'] });
    // A lake bathing water with its own level and no overflow upstream: the lake range (levels.js, lakeRangeRow).
    const lr = lakeRangeRow(s, (s.days || []).find(d => d.date === iso), when);
    if (lr) rows.push(lr);
    rows.push({ key: 'cover', label: 'Not covered', value: 'Everything else', cls: 'lv-none',
      lines: ['Unmonitored outfalls, treated sewage from sewage works, septic tanks and other private sewage, runoff from farmland and roads, wildlife and other bathers.', privateSewageHere(s)].filter(Boolean) });
    return rows;
  }
  const row = dayRows(s).find(d => d.date === iso), r = row ? row.r : { level: null }, total = upstreamCount(s);
  if (!row || !r.level) {
    rows.push({ key: 'level', label: `Level ${when}`, value: 'No forecast', cls: 'lv-none', lines: ['This update has no forecast for this day here.'] });
    return rows;
  }
  const c = s.classification || {};
  const setBy = r.by === 'record' ? `Set by the Environment Agency's rating: poor${c.year ? ` for ${c.year}` : ''}. The rating keeps every day at high risk or above.`
    : r.by === 'spill' ? (r.now ? `Set by ${nowBecause(s, r)}, from the overflows' live readings.` : 'Set by the sewage spill risk below.')
    : r.by === 'water' ? 'Set by the E. coli estimate below, which is higher than the sewage spill risk.'
    : r.by === 'sample' ? 'Set by a recent Environment Agency sample over 900 E. coli per 100 ml.'
    : r.by === 'algae' ? "Set by algae at the Environment Agency's last check." : '';
  rows.push({ key: 'level', label: `Level ${when}`, value: o && o.restricts ? apartWords(s, iso) : `${capFirst(r.level)} risk`, cls: o && o.restricts ? 'lv-ink' : cls(r.level),
    lines: [setBy, o ? `SwimSignal's forecast. The ${o.noun} is separate and comes first.` : ''].filter(Boolean) });
  // The modelled score: its own word, which the level above may be higher than.
  const x = row.x, say = spillingSaid(x, total, when, tooFar(s) > 0), join = tileLine(s, 'spill', iso);
  rows.push({ key: 'spill', label: 'Sewage spill risk, modelled', value: `${row.score} of 100`, word: row.own, cls: cls(row.own),
    week: dayRows(s).map(d => ({ date: d.date, name: tabName(d.date), score: d.score, cls: cls(d.own || NO_FORECAST), on: d.date === iso })),
    meter: { score: row.score, cuts: SPILL_CUTS.map(v => Math.round(v * 100)), band: row.band ? [Math.round(row.band.low * 100), Math.round(row.band.high * 100)] : null },
    lines: [[join && join !== 'This sets the level above.' ? join : '', say ? capFirst(say) + '.' : ''].filter(Boolean).join(' '), row.band ? row.band.said : '',
      'A score for sewage from upstream reaching here, after travel time, die-off and dilution. Not a probability.',
      x.rain_missing_share > 0 ? 'Part of the rain data for this day is missing.' : ''].filter(Boolean) });
  // The E. coli estimate, where the model gives one: in season it can set the level; out of season it is not counted.
  // Out of season, where the day shown carries the winter word (today's day; days 1 to 4 too behind a second switch that
  // is off, DIPCAST_RIVER_WINTER_DAYS, worded for that day by levels.js), the row says what the earlier
  // page's tile says (ecoliOffSaid in levels.js), and its value is the word: "Out of season" over a sentence saying
  // the estimate is higher than usual read as a contradiction (1 December 2026). In ink: the word is not a level, so it
  // takes no level's colour. Any other day out of season reads "Out of season", as before.
  if (ecoliBand(s, x)) rows.push(ecoliUntested(x)
    ? { key: 'ecoli', label: 'E. coli estimate, experimental', ...(WINTER_VALUE[riverUsualWinter(x) ? x.ecoli_usual_winter : ''] ? { value: WINTER_VALUE[x.ecoli_usual_winter], cls: 'lv-ink' } : { value: 'Out of season', cls: 'lv-none' }),
        lines: [riverUsualWinter(x) ? `${riverUsualWinter(x)} ${riverUsualWinterSaid(x)}` : 'Tested only for May to September, so it is not counted in the level now.'] }
    : { key: 'ecoli', label: 'E. coli estimate, experimental', value: `${Math.round(x.p_ecoli_gt900 * 100)}%`, word: poorLowEcoli(s, x) ? '' : ecoliBand(s, x), cls: poorLowEcoli(s, x) ? 'lv-ink' : cls(ecoliBand(s, x)),
        lines: [`Chance a water sample would show over 900 E. coli per 100 ml ${when}. ${riverUsualAt(s, x)}`.trim(), poorLowEcoli(s, x) ? ECOLI_POOR_SAID : '', tileLine(s, 'water', iso)].filter(Boolean) });
  // At a lake the chance stays unshown (no skill there); the likely reading and its 8-in-10 range instead (levels.js).
  const lr = lakeRangeRow(s, x, when);
  if (lr) rows.push(lr);
  // What was not seen: live readings missing, and what the trace leaves out.
  const cover = liveCover(s), n = s.now || {}, gaps = [];
  if (cover) {
    const rest = cover.total - cover.mon, k = Math.min(cover.mon, n.discharging_upstream || 0), at = pollAt(data);
    const value = oldSpills(n) ? 'A feed has stopped updating' : cover.kind === 'none' ? 'No live reading' : cover.kind === 'full' ? (cover.total === 1 ? 'The one overflow reports' : `All ${cover.total} report`) : `${cover.mon} of ${cover.total} report`;
    const lines = [];
    if (cover.kind === 'none') lines.push(`${cover.total === 1 ? 'The overflow upstream does not report live' : `None of the ${cover.total} overflows upstream reports live`}, so a spill would not be seen. The level is modelled from rain and past spills.`);
    else if (oldSpills(n)) lines.push(`${oldSpillWords(oldSpills(n))}.${rest ? ` ${rest} ${rest === 1 ? 'does' : 'do'} not report, so could be spilling unseen.` : ''}`);
    else lines.push(`${k ? `${k} spilling` : cover.total === 1 ? 'Not spilling' : 'None spilling'} at the last poll${at ? ` (${at})` : ''}.${rest ? ` ${rest} ${rest === 1 ? 'does' : 'do'} not report, so could be spilling unseen.` : ''}`);
    if (!isToday) lines.push(laterFrom(s, iso, data));
    if (n.aged && n.aged.length) lines.push(`${list(n.aged)}'s feed is over six hours old, so its readings are not counted as current.`);
    rows.push({ key: 'cover', label: 'Live readings upstream', value, cls: cover.kind === 'full' && !oldSpills(n) ? 'lv-ink' : 'lv-gap', lines });
  }
  if (walesWords(s)) gaps.push(walesWords(s));
  if (tooFarSaid(s)) gaps.push(tooFarSaid(s));
  if (trialWords(s)) gaps.push(trialWords(s));
  const here = privateSewageHere(s);   // levelScope ends with it; here it is a line of its own
  gaps.push(levelScope(s, iso).replace(/^This forecast counts[^.]*\.\s*/, '').replace(here, '').trim(), here);
  rows.push({ key: 'gaps', label: 'Not counted', value: '', cls: 'lv-none', lines: gaps.filter(Boolean) });
  return rows;
}

// ------------------------------------------------------------------------------------------------ what each figure was tested on
// The figures this place's page shows on a day, by the keys the research catalogue's rows name (data/research/
// figures.json, build_site.figures_doc; docs/RESEARCH-ON-THE-SITE-2026-11.md). Each key follows the line that draws the
// figure: the ledger's rows above (the sewage spill risk; the E. coli estimate in season, its winter word, or "Out of
// season"), each overflow's chance and weight on the line upstream, and the water temperature as waterTemp words it. A
// reading (a sensor's temperature, a gauge, a sample) is a measurement and has no key. A new figure on the page adds its
// key here, where it is drawn, and a row to the catalogue; a beach's would add its own with "kinds": ["coast"].
function figuresShown(s, iso, nowMs) {
  const keys = [];
  const row = daily(s) ? dayRows(s).find(d => d.date === iso) : null, x = row && row.x;
  if (row && row.r && row.r.level) {
    keys.push('spill');
    if (upstreamCount(s)) keys.push('travel');
    if (ecoliBand(s, x)) keys.push(!ecoliUntested(x) ? 'ecoli' : riverUsualWinter(x) ? 'ecoli-winter' : 'ecoli-off');
  }
  const e = s.water_temp_est, wt = waterTemp(s, iso, nowMs);
  if (wt && wt.ahead) keys.push('water-temp-days');
  else if (wt && e && !/^Measured/.test(wt.note))   // the same order of tests as waterTemp's wording
    keys.push(!e.route || e.route === 'river_model' ? 'water-temp-river' : e.route === 'lake_weather' ? 'water-temp-weather' : e.test === 'winter' && typeof e.typical_c === 'number' ? 'water-temp-winter'
      : e.route.endsWith('_off_season') || typeof e.typical_c !== 'number' ? 'water-temp-untested' : 'water-temp-lake');
  return keys;
}
// The rows for those keys at this kind of water, in the page's order. A key with no row is left out, never guessed.
function testedRows(doc, s, keys) {
  const fs = (doc && Array.isArray(doc.figures)) ? doc.figures : [], kind = s.kind === 'coast' ? 'coast' : s.kind === 'lake' ? 'lake' : 'river';
  return keys.map(k => fs.find(f => f.figure === k && (f.kinds || []).includes(kind))).filter(Boolean)
    .map(f => ({ ...f, said: (doc.bases || {})[f.basis] || '' })).filter(f => f.said);
}

// ------------------------------------------------------------------------------------------------ upstream: the river as a line
const runningAtLastAnswer = c => c.status === -3 && c.last_status === 1;
// An overflow's live status in words (index.html, statusText): a reading from a feed over six hours old says when
// it last updated, never "not discharging".
// A spill given a start and no end that the forecast still counts (forecast.lost_since): said with the status, since there is
// no "last spill ended" to give. Nothing without a full time that has passed.
const noEndSaid = (c, nowMs) => noEndWords(c, t => endSaid(t, nowMs));
function statusSaid(c, nowMs) {
  const t = Date.parse(c.feed_updated_at), aged = c.status === 0 && c.data_state === 'live' && Number.isFinite(t) && nowMs - t > FEED_CURRENT_MS;
  if (runningAtLastAnswer(c)) return `discharging when the feed last answered${c.feed_down_since ? `, ${feedTime(c.feed_down_since)}` : ''}`;
  if (aged) return `not discharging at ${feedTime(c.feed_updated_at)}, over six hours ago, so not current`;
  if (c.data_state === 'stale') return c.status === 1 ? `discharging at its last update, ${c.feed_updated_at ? feedTime(c.feed_updated_at) : 'time not given'}`
    : c.feed_updated_at ? `no update since ${feedTime(c.feed_updated_at)}` : 'no update time from the company';
  if (c.status === -2 && c.data_state === 'offline') return 'not in the company’s live feed';
  return ({ 1: 'discharging now', 0: 'not discharging', '-1': 'monitor offline', '-2': 'no live feed', '-3': 'company feed down' })[c.status] ?? 'status not given';
}
// An overflow's status in one line for the map's popup: Upstream's words, with its last spill as Upstream says it
// ("Last spill ended 18 Dec") when it is not discharging. Without it, an overflow that spilled yesterday on water with no
// river page and no place below read only "Not discharging." (docs/RIVER-MOUTH-AUDIT-2026-12.md, 20 Dec 2026).
function statusLine(c, nowMs) {
  // No end beside a spill the feed still gives as running ("discharging when the feed last answered").
  const ended = c.status !== 1 && !runningAtLastAnswer(c) ? endSaid(c.latest_event_end, nowMs) : '';
  const open = noEndSaid(c, nowMs);
  return `${capFirst(statusSaid(c, nowMs))}${open || (ended ? `. Last spill ended ${ended}` : '')}.`;
}
// When a spill ended, in UK time with its zone ("15:20 GMT on 18 Dec"), from the feed's own time. The minute only
// where the feed gives a full time with its offset. A date alone, or a time with no offset (whose zone is not known),
// gives the source's date only; anything else, nothing, as is an end later than nowMs (or a date after nowMs's UK date).
// The year where it is not nowMs's.
const UK = 'Europe/London';
const FULL_TIME = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})$/, DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/;
const ukDate = (ms, nowMs) => { const y = d => new Intl.DateTimeFormat('en-GB', { timeZone: UK, year: 'numeric' }).format(new Date(d));
  return new Intl.DateTimeFormat('en-GB', { timeZone: UK, day: 'numeric', month: 'short', ...(y(ms) === y(nowMs) ? {} : { year: 'numeric' }) }).format(new Date(ms)); };
const ukClock = ms => new Intl.DateTimeFormat('en-GB', { timeZone: UK, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(new Date(ms));   // the time alone
const ukDay = ms => new Intl.DateTimeFormat('en-CA', { timeZone: UK, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(ms));
const ukTime = ms => new Intl.DateTimeFormat('en-GB', { timeZone: UK, hour: '2-digit', minute: '2-digit', timeZoneName: 'short' }).format(new Date(ms));
function endSaid(v, nowMs) {
  const t = String(v ?? '').trim();
  if (FULL_TIME.test(t) && Number.isFinite(Date.parse(t))) return Date.parse(t) <= nowMs ? `${ukTime(Date.parse(t))} on ${ukDate(Date.parse(t), nowMs)}` : '';
  const d = t.slice(0, 10);
  if ((t.length === 10 || t[10] === 'T') && DATE_ONLY.test(d) && Number.isFinite(Date.parse(d + 'T12:00:00Z'))) return d <= ukDay(nowMs) ? ukDate(Date.parse(d + 'T12:00:00Z'), nowMs) : '';
  return '';
}
// How it is drawn: 'spilling', 'quiet' (a current "not discharging") or 'unknown' (everything else: never drawn as dry).
function markOf(c, nowMs) {
  if (c.status === 1 || runningAtLastAnswer(c)) return 'spilling';
  const t = Date.parse(c.feed_updated_at);
  return c.status === 0 && (!c.data_state || c.data_state === 'live') && !(Number.isFinite(t) && nowMs - t > FEED_CURRENT_MS) ? 'quiet' : 'unknown';
}
// The map's own marks and words, which fail closed (map.js, homeOverflows; the build puts each overflow's feed time on
// its tile, build_site.write_overflow_tiles). markOf and statusSaid read a missing feed time as current, because the
// place pages' lists they serve may not carry one; the map does not. An overflow is a current "not discharging" there
// only while its feed's last update is a full time with its zone, not after nowMs and at most six hours before it.
// Otherwise it is drawn as not known, and the words say why. A discharge stays red, with the time of its reading.
function feedNow(c, nowMs) {
  const v = c && c.feed_updated_at, t = typeof v === 'string' && FULL_TIME.test(v) ? Date.parse(v) : NaN;
  return Number.isFinite(t) && t <= nowMs && nowMs - t <= FEED_CURRENT_MS;
}
const mapMark = (c, nowMs) => { const m = markOf(c, nowMs); return m === 'quiet' && !feedNow(c, nowMs) ? 'unknown' : m; };
// An overflow's status in words, failing closed as mapMark does: "not discharging" only on a current feed time. The map's
// popup (mapLine) and a place's Upstream list (riverLine) say the same. Lower case, no stop, as statusSaid.
function statusNow(c, nowMs) {
  const m = markOf(c, nowMs), live = (c.status === 0 || c.status === 1) && (!c.data_state || c.data_state === 'live');
  if (!live || feedNow(c, nowMs)) return statusSaid(c, nowMs);
  const v = c.feed_updated_at, t = typeof v === 'string' && FULL_TIME.test(v) ? Date.parse(v) : NaN;
  const when = !Number.isFinite(t) ? null : t > nowMs ? 'future' : `${ukTime(t)} on ${ukDate(t, nowMs)}`;
  if (m === 'spilling') return when && when !== 'future' ? `discharging at the reading of ${when}, over six hours ago, so it may have stopped`
    : `discharging at the last reading, which has no time that can be checked against this device's clock`;
  if (!when) return 'no current reading: the feed gives no update time that can be checked';
  if (when === 'future') return "no current reading: the feed's update time is later than this device's clock";
  return `not discharging at ${when}, over six hours ago, so not current`;
}
// When the last spill ended, for a line that gives it after the status: nothing beside a spill under way or one the
// feed still gives as running, and nothing after nowMs (endSaid).
// A live-feed reading whose time is missing, unreadable, in the future or over six hours old (statusNow words it).
const readingOld = (c, nowMs) => (c.status === 0 || c.status === 1) && (!c.data_state || c.data_state === 'live') && !feedNow(c, nowMs);
const endedNow = (c, nowMs) => c.status !== 1 && !runningAtLastAnswer(c) ? endSaid(c.latest_event_end, nowMs) : '';
function mapLine(c, nowMs) {
  const live = (c.status === 0 || c.status === 1) && (!c.data_state || c.data_state === 'live');
  if (!live || feedNow(c, nowMs)) return statusLine(c, nowMs);
  const open = noEndSaid(c, nowMs), ended = open || markOf(c, nowMs) === 'spilling' ? '' : endSaid(c.latest_event_end, nowMs);
  return `${capFirst(statusNow(c, nowMs))}${open}.${ended ? ` Last spill ended ${ended}.` : ''}`;
}
// The map's "Spills in the last 48 hours" (map.js, homeOverflows), from the tiles' index alone, at every zoom
// (build_site.recent_spills: polled_at, and per stop [site_id, lat, lon, minutes from the stop to the poll, minutes from
// its feed's last update to the poll]). Fails closed. There are no stops where the poll time is missing, cannot be
// read or is after nowMs, or where the poll is more than feed_h hours before nowMs (then `old` says so). A stop is
// kept only while its feed's last update is at most feed_h hours before nowMs and not after it, and its spill ended at
// most RECENT_H hours before nowMs and not after it. A row that cannot be read is dropped. null: the index has no list.
const RECENT_H = 48, RECENT_FEED_H = 6;
function recentStops(idx, nowMs) {
  if (!idx || typeof idx !== 'object') return null;
  if (!Array.isArray(idx.recent)) return idx.recent_withheld ? { withheld: String(idx.recent_withheld), stops: [], ids: new Set() } : null;
  const at = Date.parse(idx.polled_at), h = Number.isFinite(idx.recent_h) ? idx.recent_h : RECENT_H, fh = Number.isFinite(idx.feed_h) ? idx.feed_h : RECENT_FEED_H;
  const none = why => ({ at: Number.isFinite(at) ? at : null, h, fh, stops: [], ids: new Set(), unread: null, [why]: true });
  if (typeof idx.polled_at !== 'string' || !FULL_TIME.test(idx.polled_at) || !Number.isFinite(at)) return none('invalid');
  if (at > nowMs) return none('future');
  if (nowMs - at > fh * 3600e3) return none('old');
  const ok = r => Array.isArray(r) && r.length >= 5 && typeof r[0] === 'string' && r[0] && [1, 2, 3, 4].every(i => typeof r[i] === 'number' && Number.isFinite(r[i])) && r[3] >= 0 && r[4] >= 0;
  const stops = idx.recent.filter(ok).map(r => ({ id: r[0], lat: r[1], lon: r[2], end: at - r[3] * 60e3, fed: at - r[4] * 60e3 }))
    .filter(x => x.fed <= nowMs && nowMs - x.fed <= fh * 3600e3 && x.end <= nowMs && nowMs - x.end <= h * 3600e3);
  return { at, h, fh, stops, ids: new Set(stops.map(x => x.id)), unread: Number.isFinite(idx.recent_unread) ? idx.recent_unread : null };
}
// Zoomed in: an overflow is drawn as a recent stop only when the index, checked as above, lists it. Its tile has no
// feed time for a live overflow, so the tile alone could never show its reading is still current.
const recentStop = (c, stops) => !!(c && stops && stops.ids && c.status === 0 && stops.ids.has(String(c.site_id)));
// The words under the map for the layer, zoomed out. r: recentStops; now: the discharging count at the reading.
// The reading's time, as the layer's words lead with it: its age too once over STALE_MS, or once the reading is too old
// for stops (r.old). r: recentStops.
function readingSaid(r, nowMs) {
  const at = r && Number.isFinite(r.at) ? r.at : null;
  return at !== null ? `At the reading of ${ukTime(at)} on ${ukDate(at, nowMs)}${r.old || nowMs - at > STALE_MS ? `, ${agoWords(at, nowMs)} ago` : ''}` : 'At the last reading';
}
// Zoomed in, the count's words for the stops: how many are drawn, or that none can be (r: recentStops).
const recentInView = (r, n) => r && !r.withheld && !r.invalid && !r.future && !r.old
  ? `, ${num(n || 0)} stopped in the last ${r.h} hours` : '; spills that have stopped are not shown, with no current reading';
function recentSaid(r, now, nowMs) {
  const dis = `${readingSaid(r, nowMs)}, ${now ? num(now) : 'no'} overflow${now === 1 ? ' was' : 's were'} discharging.`;
  if (!r) return `${dis} Spills that have stopped are not in this data, so none is shown.`;
  if (r.withheld || r.invalid) return `${dis} Spills that have stopped are not shown: this data has no reading time that can be checked.`;
  if (r.future) return `${dis} Spills that have stopped are not shown: the reading's time is later than this device's clock.`;
  if (r.old) return `${dis} Spills that have stopped are not shown: the reading is over ${r.fh} hours old, and one may have started again.`;
  const n = r.stops.length;
  return `${dis} ${n ? num(n) : 'None'} had stopped in the last ${r.h} hours, on a reading under ${r.fh} hours old (rings, not discharging).${r.unread ? ` ${num(r.unread)} more had stopped but have no current reading, so are not shown.` : ''}`;
}
const hoursSaid = h => h < 36 ? `about ${Math.max(1, Math.round(h))} hour${Math.round(h) <= 1 ? '' : 's'}` : `about ${Math.round(h / 24)} days`;
const alongKm = c => (Number(c.distance_km) || 0) + (Number(c.lake_distance_km) || 0);
const kmSaid = km => km < 0.1 ? 'Here' : `${num(km, km < 10 ? 1 : 0)} km`;
// The line: every monitored overflow the trace found, nearest first, and the listed places on the same water as
// waypoints to move to. `up` is data/upstream/<id>.json's list, `detail` data/spot/<id>.json (its ten heaviest
// overflows carry the forecast's chance of a spill on each day); either may be missing, and the line says what it has.
// `iso` picks the day whose chance each overflow shows.
// The listed river places below a place, [[id, km]]: the build's river order (stretches.py `river_below`), which keeps a
// place the forecast traces from a main channel; a paddle's finishes (`downstream`) leave that place out. Older files
// have only `downstream`.
const riverBelow = p => (p && (p.river_below || p.downstream)) || [];
function riverLine(s, up, detail, spots, nowMs, iso = null) {
  const extra = new Map(((detail || {}).contributors || []).map(c => [c.site_id, c]));
  const source = Array.isArray(up) && up.length ? up : ((detail || {}).contributors || []);
  const di = Math.max(0, (s.days || []).slice(0, 5).findIndex(d => d.date === (iso || today())));
  const overflowsList = source.map(c => ({ ...c, ...(extra.get(c.site_id) || {}) })).map(c => {
    const nm = overflowNames(c), other = c.receiving_watercourse && c.receiving_watercourse !== '#N/A' && fold(c.receiving_watercourse) !== fold(s.river) ? c.receiving_watercourse : '';
    return { kind: 'overflow', id: String(c.site_id ?? ''), km: alongKm(c), kmSaid: kmSaid(alongKm(c)), name: nm.plain, own: nm.own, company: companyName(c.company), into: other ? nameCase(other) : '',
      // Fails closed on the feed's time, as the map does (mapMark, statusNow): a place page never says "not discharging"
      // without a current one. No end beside a spill still given as running, and none after now.
      where: overflowWhere(c) + travelSaid(c, hoursSaid), mark: mapMark(c, nowMs), status: statusNow(c, nowMs) + noEndSaid(c, nowMs), old: readingOld(c, nowMs) || runningAtLastAnswer(c) || (c.status === 1 && c.data_state === 'stale'),
      long: longSpill(c, nowMs) ? LONG_SPILL : '', ended: !noEndSaid(c, nowMs) && endedNow(c, nowMs) && c.latest_event_end ? shortDate(c.latest_event_end) : '',
      spills: isNil(c.lta_spills) ? null : c.lta_spills, hours: isNil(c.spill_hours) ? null : c.spill_hours, weight: isNil(c.weight) ? null : c.weight,
      chance: Array.isArray(c.p_spill_days) && !isNil(c.p_spill_days[di]) ? c.p_spill_days[di] : null, upgrade: c.upgrade || null };
  });
  const byId = new Map((spots || []).map(p => [p.id, p])), day = iso || today();
  const above = (spots || []).filter(p => p.id !== s.id && riverBelow(p).some(([id]) => id === s.id))
    .map(p => ({ kind: 'place', id: p.id, km: riverBelow(p).find(([id]) => id === s.id)[1], name: p.name, level: levelWords(dayLevel(p, day)), cls: cls(dayLevel(p, day)) }));
  const below = riverBelow(s).filter(([id]) => byId.has(id)).map(([id, km]) => { const p = byId.get(id);
    return { id, km, name: p.name, level: levelWords(dayLevel(p, day)), cls: cls(dayLevel(p, day)) }; }).sort((a, b) => a.km - b.km);
  for (const p of above) p.kmSaid = kmSaid(p.km);
  const items = [...overflowsList, ...above].sort((a, b) => a.km - b.km || (a.kind === 'place' ? -1 : 1));
  const withHours = overflowsList.filter(o => o.hours !== null);
  // A discharging reading over six hours old stays a filled ring, as on the map, but is not counted as "discharging now".
  return { items, below, total: overflowsList.length, spilling: overflowsList.filter(o => o.mark === 'spilling' && !o.old).length,
    spillingOld: overflowsList.filter(o => o.mark === 'spilling' && o.old).length,
    quiet: overflowsList.filter(o => o.mark === 'quiet').length, unknown: overflowsList.filter(o => o.mark === 'unknown').length,
    hours: withHours.length ? { sum: withHours.reduce((a, o) => a + o.hours, 0), of: withHours.length } : null,
    reach: (s.assumptions || {}).max_upstream_km ?? 60, more: countedSaid(s, overflowsList.length) };
}
// Where some of the overflows listed upstream weigh too little here to count: how many the forecast counts, said of
// the list itself. "N more overflows are upstream" (tooFarSaid) is right beside the answer's count, but under a list
// that already holds them it counted them twice (Windermere at Lakeside YMCA, 1 Dec 2026: 6 listed, 2 counted).
function countedSaid(s, listed) {
  const n = tooFar(s), k = upstreamCount(s);
  if (!n) return '';
  if (listed !== n + k) return tooFarSaid(s);
  return `The forecast counts ${k === 1 ? 'one' : k} of them. ${n === 1 ? 'The other is' : `The other ${n} are`} far enough upstream that ${n === 1 ? 'its' : 'their'} model weight here is too small to count.${reportSaid(s, k)}`;
}
// Of the ones the forecast counts, how many report live: a third count beside "60 upstream" and "counts 59" (22 December
// 2026). Said only where some do not, and by the summary's own figures (upstream_summary: with_live_feed).
function reportSaid(s, k) {
  const live = (s.upstream_summary || {}).with_live_feed;
  return typeof live !== 'number' || live >= k || k < 2 ? '' : live === 0 ? ` None of those ${k} reports live.` : ` Of those ${k}, ${live} ${live === 1 ? 'reports' : 'report'} live.`;
}

// ------------------------------------------------------------------------------------------------ elsewhere: other places on a day
// One row for a place in a list, on one day: its level then, its five days as marks, and its distance from a point.
// Each mark carries its day in words for a screen reader ("Sunday: moderate risk", "Monday: no forecast"), as a
// place's day strip says them (dayTabs). A day's name is worked out once a day: toLocaleDateString makes a new
// formatter on each call, and placeRow runs for every place on every day (705 rows took 43 ms, not 2 ms, without it).
const markDays = new Map();
const markDay = iso => { const k = `${today()} ${iso}`; if (!markDays.has(k)) markDays.set(k, capFirst(dayNm(iso))); return markDays.get(k); };
function placeRow(p, iso, from = null, data = null) {
  const l = dayLevel(p, iso), o = official(p), km = from ? kmBetween(from, p) : null;
  return { id: p.id, name: p.name, water: p.river && !fold(p.name).includes(fold(p.river)) ? p.river : '', area: p.area || '', km,
    said: km === null ? '' : milesSaid(km, compass(from, p)), level: l, words: o && o.restricts ? apartWords(p, iso) : levelWords(l), cls: cls(l), notice: o ? o.brief : '', noticeLabel: o ? o.lead : '', restricts: !!(o && o.restricts),
    week: daily(p) ? dayRows(p).map(r => ({ date: r.date, cls: cls(r.level || NO_FORECAST), on: r.date === iso,
      said: `${markDay(r.date)}: ${r.level ? `${r.level} risk` : 'no forecast'}` })) : [],
    group: o && o.restricts ? 'advice' : ORDER[l] === undefined ? 'plain' : l === 'low' ? 'low' : 'raised' };
}
// Other listed places from a point, on one day, in four groups that are never mixed: low risk that day (nearest
// first); a higher level that day; under official advice restricting swimming, whatever the level; and places with
// no daily level, which are never "low". Within `miles`; where that holds under three, the nearest eight instead.
function elsewhere(spots, from, iso, miles = 20, skip = null, hereLevel = null) {
  const rows = spots.filter(p => p.id !== skip).map(p => placeRow(p, iso, from)).sort((a, b) => a.km - b.km);
  let near = rows.filter(r => r.km <= miles * KM_PER_MILE), widened = false;
  if (near.length < 3) { near = rows.slice(0, 8); widened = true; }
  const g = k => near.filter(r => r.group === k), raised = g('raised').sort((a, b) => rank(a.level) - rank(b.level) || a.km - b.km);
  // Seen from a place at high or very high risk, a moderate place is a lower one, and is offered as such; from a
  // low or moderate place it is not. A place at high or very high risk is never offered as lower (docs/DESIGN.md,
  // "Lower risk nearby never offers a spot at high or very high risk").
  const lowerThan = rank(hereLevel) >= 2, moderate = raised.filter(r => r.level === 'moderate');
  return { low: g('low'), moderate, lowerThan, folded: lowerThan ? raised.filter(r => r.level !== 'moderate') : raised, raised, advice: g('advice'), plain: g('plain'), widened, miles, n: near.length };
}
// What to do next from a place on a day, in order: the buttons under the answer. Each { kind, label, date? }.
// A lower place is offered only where one is at low risk that day and not under advice restricting swimming; a lower
// day only where this place has one. A low day, or a place with no daily level, has nothing to steer away from.
function nextSteps(s, iso, spots, miles = 20) {
  const o = official(s), l = dayLevel(s, iso), raised = rank(l) >= 1, E = elsewhere(spots, s, iso, miles, s.id, l), out = [];
  const where = E.widened ? 'nearby' : `within ${miles} miles`, lower = E.low.length + (E.lowerThan ? E.moderate.length : 0);
  if (raised || (o && o.restricts)) {
    // "Lower-risk" only where this place's own level is raised: under official advice at a low-risk place they are
    // simply the places at low risk.
    if (lower) out.push({ kind: 'nearby', n: lower, label: raised ? `${lower === 1 ? 'One lower-risk place' : `${lower} lower-risk places`} nearby`
      : `${lower === 1 ? 'One place' : `${lower} places`} at low risk nearby` });
    const d = lowerDay(s, iso);
    if (d) out.push({ kind: 'day', date: d.date, label: `${capFirst(d.level)} sewage risk ${dayWord(d.date)}` });
    if (!lower) out.push({ kind: 'nearby-none', label: `No listed place ${where} is at lower risk ${dayWord(iso)}`, nearest: E.widened ? null : nearestLower(spots, s, iso, miles, l) });
  }
  return out;
}
// Where nothing within the reach is lower: the nearest place that is, by the same rule, out to the widest reach the
// page offers (FAR_MILES, Elsewhere's largest chip). On November 2026's 08:00 issues, 325 of 1,348 raised place-days
// showed no lower-risk place, and 231 of those had one within 40 miles (docs/ALTERNATIVES-NEARBY-2026-12.md). Null
// beyond that, and where the reach has already widened to the nearest eight.
const FAR_MILES = 40;
function nearestLower(spots, s, iso, miles, l) {
  if (miles >= FAR_MILES) return null;
  const F = elsewhere(spots, s, iso, FAR_MILES, s.id, l);
  return F.low.concat(F.lowerThan ? F.moderate : []).filter(r => r.km <= FAR_MILES * KM_PER_MILE).sort((a, b) => a.km - b.km)[0] || null;
}

// ------------------------------------------------------------------------------------------------ the days near a point
// "When can I swim near here?" (11 December 2026; docs/USEFUL-IDEAS-2026-12.md): for each day the forecast covers, how
// many of the listed places within reach of a town, a postcode or where you are are at low risk, the nearest of them,
// and that place's weather on the day. Within `miles`; where no listed place is that near, within FAR_MILES. A day with
// none at low risk within reach names the nearest place that is, out to FAR_MILES, as a place's page does (nextSteps,
// nearestLower). Low is placeRow's group, so official advice restricting swimming is never low, and nor is a place with
// no daily level. A day's marks are its counted places' levels, low first, so they read as a stack; the words carry the
// count. A place under advice against swimming is grey, as it is counted and never low (23 December 2026: it was green).
// `most` is the first day with the most places at low risk, or null when no day has one. Null with no place in reach.
const DN_ORDER = ['lv-low', 'lv-moderate', 'lv-high', 'lv-veryhigh', 'lv-clear', 'lv-none'];
const dnRank = c => { const i = DN_ORDER.indexOf(c); return i < 0 ? DN_ORDER.length : i; };
function dayWeather(p, iso) {
  const w = ((p && p.weather) || {}).days, d = Array.isArray(w) ? w.find(x => x.date === iso) : null;
  if (!d) return '';
  const parts = [];
  if (!isNil(d.tmax)) parts.push(`Air up to ${d.tmax}°`);
  if (!isNil(d.wind_kmh)) parts.push(`wind ${mph(d.wind_kmh)} mph`);
  if (d.sunrise && d.sunset) parts.push(`light ${d.sunrise} to ${d.sunset}`);
  return parts.join(', ');
}
function daysNear(spots, from, dates, miles = 20) {
  if (!from || !Number.isFinite(from.lat) || !Number.isFinite(from.lon) || !Array.isArray(dates) || !dates.length) return null;
  const at = spots.filter(p => Number.isFinite(p.lat) && Number.isFinite(p.lon)).map(p => ({ p, km: kmBetween(from, p) })).sort((a, b) => a.km - b.km);
  let reach = miles, near = at.filter(o => o.km <= reach * KM_PER_MILE);
  if (!near.length && reach < FAR_MILES) { reach = FAR_MILES; near = at.filter(o => o.km <= reach * KM_PER_MILE); }
  if (!near.length) return null;
  const far = at.filter(o => o.km <= FAR_MILES * KM_PER_MILE), byId = new Map(at.map(o => [o.p.id, o.p]));
  const days = dates.map(iso => {
    const rows = near.map(o => placeRow(o.p, iso, from)), n = near.filter(o => daily(o.p)).length, low = rows.filter(r => r.group === 'low');
    const place = low[0] || (reach < FAR_MILES ? far.slice(near.length).map(o => placeRow(o.p, iso, from)).find(r => r.group === 'low') || null : null);
    return { date: iso, n, low: low.length, marks: near.map((o, i) => daily(o.p) && (rows[i].restricts ? 'lv-none' : rows[i].cls)).filter(Boolean).sort((a, b) => dnRank(a) - dnRank(b)),
      place, beyond: !low.length && !!place, weather: place ? dayWeather(byId.get(place.id), iso) : '' };
  });
  const most = days.reduce((b, d) => (d.low > (b ? b.low : 0) ? d : b), null);
  // `also`: the later days with the same top count. `farther`: with no place at low risk within reach on any day, the
  // nearest that is at low risk on one of them, out to FAR_MILES, with its first such day; null when there is none.
  const also = most ? days.filter(d => d !== most && d.low === most.low).map(d => d.date) : [];
  const farther = most ? null : days.filter(d => d.place).reduce((b, d) => (!b || d.place.km < b.place.km ? { place: d.place, date: d.date } : b), null);
  return { miles: reach, n: near.length, plain: near.filter(o => !daily(o.p)).length, days, most: most ? most.date : null,
    also, farther, far: FAR_MILES };
}

// ------------------------------------------------------------------------------------------------ the waters, for browsing
// The listed places of one area, grouped by their water: a river's places in order from the top of the river down
// (from each place's `river_below` list, riverBelow), a lake's together, and the rest one by one.
function waters(spots, iso) {
  const groups = new Map();
  for (const p of spots) { const key = p.river || (/^(.*?)(?:,| at | in )/.exec(p.name) || [])[1] || p.name;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(p); }
  return [...groups.entries()].map(([name, ps]) => {
    // Further up the river means more of the group's places lie downstream of it, counted through the others: a
    // place lists only the ones within the trace's reach, so the chain is followed from each to the next.
    const ids = new Set(ps.map(p => p.id)), byId = new Map(ps.map(p => [p.id, p])), memo = new Map();
    const below = p => { if (memo.has(p.id)) return memo.get(p.id);
      const seen = new Set(); memo.set(p.id, seen);
      for (const [id] of riverBelow(p)) if (ids.has(id) && id !== p.id) { seen.add(id); for (const x of below(byId.get(id))) seen.add(x); }
      return seen; };
    const sorted = [...ps].sort((a, b) => below(b).size - below(a).size || a.name.localeCompare(b.name));
    // Said to be in order only where each place leads to the next: a river whose places are too far apart to link is not.
    const ordered = ps.length > 1 && sorted.slice(0, -1).every((p, i) => below(p).has(sorted[i + 1].id));
    return { name, river: !!ps[0].river, ordered, rows: sorted.map(p => placeRow(p, iso)) };
  }).sort((a, b) => b.rows.length - a.rows.length || a.name.localeCompare(b.name));
}
// A river from the top down over the days (11 December 2026; docs/DESIGN.md, "A river from the top down"): the places
// on the same river as `s` that the `downstream` lists link to it, through each other, in the area page's order
// (waters, above), each with its level on each day. `same` is outing.js's outingSameRiver, the rule a plan's backup is
// called "same river" by. Null under three places, or where the lists do not put them in one line from the top down
// (two arms of a river). `left`: places of the river's name in the same catchment that no list links to these.
function riverStretch(spots, s, data, same) {
  if (!s || typeof same !== 'function' || !same(s, s)) return null;
  const on = spots.filter(p => same(s, p)), byId = new Map(on.map(p => [p.id, p])), next = new Map(on.map(p => [p.id, new Set()]));
  for (const p of on) for (const [id] of riverBelow(p)) if (byId.has(id) && id !== p.id) { next.get(p.id).add(id); next.get(id).add(p.id); }
  const seen = new Set([s.id]), todo = [s.id];
  while (todo.length) for (const id of next.get(todo.pop()) || []) if (!seen.has(id)) { seen.add(id); todo.push(id); }
  const ds = dates(data);
  if (seen.size < 3 || !ds.length) return null;
  const w = waters(on.filter(p => seen.has(p.id)), ds[0])[0];
  if (!w || !w.ordered) return null;
  const rows = w.rows.map(r => { const p = byId.get(r.id);
    return { id: p.id, name: p.name, here: p.id === s.id, cells: ds.map(d => { const x = placeRow(p, d); return { date: d, level: x.level, cls: x.cls, group: x.group }; }) }; });
  const n = forecastPlaces(rows.map(r => byId.get(r.id))).length;
  const days = ds.map((d, i) => ({ date: d, low: rows.filter(r => r.cells[i].group === 'low').length, n }));
  const top = Math.max(...days.map(d => d.low)), most = top ? days.find(d => d.low === top).date : null;
  return { river: s.river, rows, days, most, also: most ? days.filter(d => d.low === top && d.date !== most).map(d => d.date) : [],
    left: on.filter(p => !seen.has(p.id) && (!s.catchment || p.catchment === s.catchment)).map(p => p.name) };
}
// How many places are at low risk on a day, of all of them: the one line the opening keeps of the earlier home page's
// count. Low is a row's own group (placeRow), so a place under official advice, one with no monitored overflow
// found upstream and one with no forecast for the day are never counted as low.
// The places with a daily spill forecast (levels.js, daily: a monitored overflow counted upstream). A listed place
// without one can have five days of rain and river data and still has no daily level, so no count of forecasts and no
// "N of M at low risk" takes it in (22 December 2026).
const forecastPlaces = spots => spots.filter(daily);
function tally(spots, iso) { const f = forecastPlaces(spots); return { n: f.length, low: f.filter(p => placeRow(p, iso).group === 'low').length }; }
// The home page's opening. Counts are said as "more than" the hundred below, so a place added or lost in a build does
// not make them wrong. `outside` is the official bathing waters not listed (spots.json `waters_outside`); without it,
// no total is claimed.
const moreThan = n => n > 100 ? `more than ${(Math.floor((n - 1) / 100) * 100).toLocaleString('en-GB')}` : String(n);
function coverageSaid(spots, outside) {
  const f = moreThan(forecastPlaces(spots).length), total = spots.length + (outside || 0);
  const tail = `five-day sewage spill forecasts at ${f} river and lake spots.`;
  return outside >= 0 && total > 100 ? `Explore ${moreThan(total).replace('more than', 'over')} swimming locations, with ${tail}`
    : capFirst(tail);
}
function areas(spots, iso) {
  const names = [...new Set(spots.map(p => p.area).filter(Boolean))];
  return names.map(a => { const ps = spots.filter(p => p.area === a), rows = ps.map(p => placeRow(p, iso));
    return { name: a, n: ps.length, forecast: forecastPlaces(ps).length, low: rows.filter(r => r.group === 'low').length, plain: rows.filter(r => r.group === 'plain').length, ids: ps.map(p => p.id) }; }).sort((a, b) => b.forecast - a.forecast || b.n - a.n || a.name.localeCompare(b.name));
}

// ------------------------------------------------------------------------------------------------ finding a place
// The words of a name or of what was typed, folded, with apostrophes dropped: "Devil's" and "devils" are one word.
const wordsOf = s => fold(s).replace(/['’]/g, '').split(/[^a-z0-9]+/).filter(Boolean);
// Every word typed starts a word of the name: "Wharf" finds the Wharfe and "aire some" River Aire, Somewhere. A word
// inside another does not count: "Chester" found Grantchester Meadows (11 December 2026). whole: every word typed is a
// whole word, for text that names a town exactly (townNamed), so "York" no longer lists the Yorkshire places first,
// while "Yorkshire" still does.
const wordsMatch = (typed, hay, whole) => typed.every(w => hay.some(h => whole ? h === w : h.startsWith(w)));
// whole null: the towns file is not read yet, so whether the words name a town is not known. Whole words are used where
// all that word starts would add is found by its area alone ("York" and the Yorkshire places): the list a slow phone
// drew first was 16 places long and shrank to York's two under the finger when the file arrived (1 January 2027).
function findSpots(spots, q, whole = false) {
  const words = wordsOf(q);
  if (!words.length) return [];
  const match = w => spots.filter(p => wordsMatch(words, wordsOf(`${p.name} ${p.river || ''} ${p.area || ''}`), w));
  if (whole !== null) return match(whole);
  const exact = match(true), loose = match(false);
  return exact.length && loose.every(p => exact.includes(p) || !wordsMatch(words, wordsOf(`${p.name} ${p.river || ''}`), false)) ? exact : loose;
}
// The order of findSpots' matches, best first: a place on the river typed, or whose name starts with what was typed
// ("river ouse" is a River Ouse before the Great Ouse); then one with the words in its name or its river's; then one
// found by its area alone. Among equals, a place where swimming is advised against or not permitted comes after the
// rest, still listed with its notice. A level never moves a result. Otherwise the order stays the file's.
function rankSpots(spots, q) {
  const words = wordsOf(q), typed = fold(q).trim(), need = meaning(q).filter(w => !RIVER_GENERIC.has(w));
  const tier = p => {
    const core = meaning(p.river || '').filter(w => !RIVER_GENERIC.has(w));
    if (fold(p.name).startsWith(typed) || (need.length && need.every((w, i) => (core[i] || '').startsWith(w)))) return 0;
    return wordsMatch(words, wordsOf(`${p.name} ${p.river || ''}`), false) ? 1 : 2;
  };
  return spots.map((p, i) => ({ p, i, tier: tier(p), held: official(p)?.restricts ? 1 : 0 }))
    .sort((a, b) => a.tier - b.tier || a.held - b.held || a.i - b.i).map(x => x.p);
}
// Whether what was typed is a town's whole name (findTowns' exact hit): "York", not "Yor".
const townNamed = (places, q) => Array.isArray(places) && fold(q).trim().length >= 3 && places.some(p => fold(p[0]) === fold(q).trim());
// A postcode typed in full or in part, as the keys of data/postcodes.json: its sector ("LS29 9") and district ("LS29").
function postcodeKeys(q) {
  const m = /^\s*([A-Za-z]{1,2}\d[A-Za-z\d]?)\s*(\d)?([A-Za-z]{0,2})\s*$/.exec(q || '');
  if (!m) return null;
  const district = m[1].toUpperCase();
  return { district, sector: m[2] ? `${district} ${m[2]}` : null };
}
function findTowns(places, q, max = 2, wider = null) {
  const f = fold(q).trim();
  if (f.length < 3 || !Array.isArray(places)) return [];
  // A name typed in full finds that town alone: "Leeds" found Leedstown too, in Cornwall, and its beaches were listed
  // above the places near Leeds (11 December 2026). Two towns of one name ("St Ives, Dorset", "St Ives, Cornwall") are
  // not typed in full, so both are still found.
  const exact = places.filter(p => fold(p[0]) === f), hit = exact.length ? exact : places.filter(p => fold(p[0]).startsWith(f));
  const point = p => ({ name: p[0], lat: p[1], lon: p[2] });
  const sorted = hit.sort((a, b) => (fold(a[0]) === f ? 0 : 1) - (fold(b[0]) === f ? 0 : 1) || a[0].length - b[0].length).map(point);
  // The file is mostly England's, so "Hull" found Hullbridge in Essex, "Perth" Perthy in Shropshire, "Waterford" a
  // village in Hertfordshire and "Newcastle" a hamlet by Bridgend (25 December 2026). `wider` (preview/towns.json: Britain
  // and Ireland, each with the zoom its name shows from, the bigger the town the lower) says which town of the name is
  // the largest, "upon" and "on" its river included. That one leads, from this file where it is here within 10 km.
  // Names that only start the same are dropped then.
  const top = !hit.length || !Array.isArray(wider) ? null : wider.filter(p => { const n = fold(p[0]); return n === f || (n.startsWith(f) && /^[ -](upon|on)[ -]/.test(n.slice(f.length))); }).sort((a, b) => a[3] - b[3])[0];
  if (!top) return sorted.slice(0, max);
  const named = sorted.filter(p => fold(p.name).split(',')[0] === f || fold(p.name) === fold(top[0])), at = point(top);
  const here = named.find(p => kmBetween(p, at) < 10);
  return [here || at, ...named.filter(p => p !== here)].slice(0, max);
}
// A county, a country or a stretch of coast typed as itself, and the part of the beaches page that lists its beaches
// (beaches_page.py, slug). "Cornwall" found one beach, Seaton (Cornwall); "Kent" answered for Kentrigg in Cumbria and
// "Wales" for a village by Sheffield (25 December 2026). [what is typed, the page's part, its name in a sentence];
// a fourth value marks one that is a town's name too, whose own answer stays under this one.
const COASTS = [['Northumberland'], ['Tyne and Wear'], ['Durham', 'durham-and-teesside', 'Durham and Teesside', 1], ['Teesside', 'durham-and-teesside', 'Durham and Teesside'],
  ['Yorkshire'], ['North Yorkshire', 'yorkshire', 'Yorkshire'], ['East Yorkshire', 'yorkshire', 'Yorkshire'], ['Lincolnshire'], ['Norfolk'], ['Suffolk'], ['Essex'], ['Kent'], ['Sussex'], ['East Sussex', 'sussex', 'Sussex'], ['West Sussex', 'sussex', 'Sussex'],
  ['Hampshire'], ['Isle of Wight', 'isle-of-wight', 'the Isle of Wight'], ['Dorset'], ['Devon'], ['North Devon', 'devon', 'Devon'], ['South Devon', 'devon', 'Devon'], ['Cornwall'], ['Somerset'], ['Merseyside'], ['Lancashire'], ['Cumbria'],
  ['Anglesey'], ['Ynys Mon', 'anglesey', 'Anglesey'], ['Gwynedd'], ['Snowdonia', 'gwynedd', 'Gwynedd, which has most of Snowdonia'], ['Eryri', 'gwynedd', 'Gwynedd, which has most of Eryri'],
  ['Conwy', 'conwy-and-denbighshire', 'Conwy and Denbighshire', 1], ['Denbighshire', 'conwy-and-denbighshire', 'Conwy and Denbighshire'], ['Ceredigion'], ['Pembrokeshire'], ['Carmarthenshire'],
  ['Swansea', 'swansea-and-gower', 'Swansea and Gower', 1], ['Gower', 'swansea-and-gower', 'Swansea and Gower'], ['Vale of Glamorgan', 'vale-of-glamorgan', 'the Vale of Glamorgan'],
  ['East Lothian', 'borders-east-lothian-and-edinburgh', 'the Borders, East Lothian and Edinburgh'], ['Fife'], ['Angus', 'dundee-and-angus', 'Dundee and Angus'], ['Aberdeenshire', 'aberdeen-and-aberdeenshire', 'Aberdeen and Aberdeenshire'],
  ['Moray', 'moray-and-the-highlands', 'Moray and the Highlands'], ['Highlands', 'moray-and-the-highlands', 'Moray and the Highlands'], ['Argyll', 'argyll-ayrshire-and-the-clyde', 'Argyll, Ayrshire and the Clyde'], ['Ayrshire', 'argyll-ayrshire-and-the-clyde', 'Argyll, Ayrshire and the Clyde'],
  ['Dumfries and Galloway'], ['Galloway', 'dumfries-and-galloway', 'Dumfries and Galloway'], ['County Antrim', 'county-antrim-and-the-north-coast', 'County Antrim and the north coast'], ['County Down'],
  ...['Louth', 'Dublin', 'Wicklow', 'Wexford', 'Waterford', 'Cork', 'Galway', 'Sligo', 'Donegal'].map(n => [n, n.toLowerCase(), `County ${n}`, 1]),
  ...['Meath', 'Kerry', 'Clare', 'Mayo'].map(n => [n, n.toLowerCase(), `County ${n}`]),
  ['England'], ['Wales'], ['Scotland'], ['Northern Ireland'], ['Ireland', 'ireland', 'the Republic of Ireland'], ['Republic of Ireland', 'ireland', 'the Republic of Ireland']]
  .map(([typed, id, name, town]) => ({ typed: fold(typed), id: id || typed.toLowerCase().replace(/[^a-z]+/g, '-'), name: name || typed, town: !!town }));
function coastNamed(q) {
  const f = fold(q).replace(/\b(the|best|beach|beaches|in)\b/g, ' ').replace(/\s+/g, ' ').trim();
  return COASTS.find(c => c.typed === f) || COASTS.find(c => `county ${c.typed}` === f || `co ${c.typed}` === f) || null;
}
// Bathing waters outside the forecast (water/index.json: [name, id, where]) where every word typed starts a word of the
// name ("chester" no longer finds Chichester), a name that starts with what was typed first, then A to Z. Three letters
// at least: two would list half a coast.
function findWaters(waters, q, max = 6) {
  const f = fold(q).trim(), words = wordsOf(q);
  if (f.length < 3 || !Array.isArray(waters)) return [];
  const hit = waters.filter(w => wordsMatch(words, wordsOf(w[0]), false));
  return hit.sort((a, b) => (fold(a[0]).startsWith(f) ? 0 : 1) - (fold(b[0]).startsWith(f) ? 0 : 1) || fold(a[0]).localeCompare(fold(b[0])))
    .slice(0, max).map(w => ({ name: w[0], id: w[1], where: waterWhere(w) }));
}
// River pages (river/<slug>/) for the search: river/find.json, one row a page, [slug, title, river's name, Welsh name,
// length in km, storm overflows, points [lat, lon] about every 2 km down the river] (river_pages.find_index). Until
// 31 December 2026 the search read places and towns only, so a river page with no listed place could not be found by
// any words, and "York" led to neither the Ouse nor the Foss.
const RIVER_GENERIC = new Set(['river', 'afon']);
const RIVER_JOINS = new Set(['the', 'at', 'in', 'near', 'by', 'on', 'of', 'and', 'upon']);
const RIVER_NEAR_KM = 4, RIVER_NAMED_TOWN_KM = 8;   // a town's rivers; a river said with a town ("Ouse Selby")
const meaning = s => wordsOf(s).filter(w => !RIVER_JOINS.has(w));
const RIVER_INDEX = new WeakMap();
function riverRows(doc) {
  if (!doc || !Array.isArray(doc.rivers)) return [];
  let rows = RIVER_INDEX.get(doc);
  if (!rows) RIVER_INDEX.set(doc, rows = doc.rivers.map(([slug, title, name, welsh, km, overflows, line]) => {
    const own = meaning(`${name} ${welsh || ''}`);
    return { slug, title, name, km, overflows, line: line || [], full: [meaning(name).join(' '), meaning(welsh || '').join(' ')].filter(Boolean),
      own, core: own.filter(w => !RIVER_GENERIC.has(w)), told: meaning((/\(([^)]*)\)\s*$/.exec(title) || [])[1] || '') };
  }));
  return rows;
}
// The straight-line distance from a point to a river, by its points.
const riverKm = (r, at) => r.line.reduce((best, p) => Math.min(best, kmBetween(at, { lat: p[0], lon: p[1] })), Infinity);
// The rivers whose name the words are, best first: the whole name ("River Foss"), then every word a whole word of the
// name or of what tells two of a name apart ("Ouse York"), then words still being typed ("Wharf"). Where none is,
// the words that are left over may be a town on the river ("Ouse Selby"), read from data/places.json.
function riversNamed(doc, q, places = null) {
  const typed = meaning(q), need = typed.filter(w => !RIVER_GENERIC.has(w));
  if (!need.length || need.join('').length < 3) return [];
  const said = typed.join(' ');
  const rank = (r, words) => {
    // The whole name, its last letters perhaps still to come: "Ous" ranks the two River Ouses as "Ouse" does, so the
    // list does not reorder on the last letter. "Ouse Burn" has a word more, and waits.
    if (r.full.includes(said) || (r.core.length === words.length && words.every((w, i) => r.core[i] === w || (w.length >= 3 && r.core[i].startsWith(w))))) return 0;
    if (!words.some(w => r.core.some(c => c === w || (w.length >= 3 && c.startsWith(w))))) return null;
    if (words.every(w => r.own.includes(w) || r.told.includes(w))) return 1;
    return words.every(w => w.length >= 3 && (r.own.some(c => c.startsWith(w)) || r.told.some(c => c.startsWith(w)))) ? 2 : null;
  };
  const order = list => list.sort((a, b) => a.rank - b.rank || b.r.overflows - a.r.overflows || a.r.title.localeCompare(b.r.title)).map(x => x.r);
  const byName = order(riverRows(doc).map(r => ({ r, rank: rank(r, need) })).filter(x => x.rank !== null));
  if (byName.length || need.length < 2 || !Array.isArray(places)) return byName;
  // "Wharfe Ilkley", "Ilkley Wharfe": the town's words at one end, the river's at the other.
  for (let i = 1; i < need.length; i++) for (const [name, town] of [[need.slice(0, i), need.slice(i)], [need.slice(i), need.slice(0, i)]]) {
    const at = places.filter(p => meaning(String(p[0]).split(',')[0]).join(' ') === town.join(' ')).map(p => ({ lat: p[1], lon: p[2] }));
    if (!at.length) continue;
    const found = order(riverRows(doc).filter(r => name.every(w => r.core.includes(w)) && at.some(a => riverKm(r, a) <= RIVER_NAMED_TOWN_KM)).map(r => ({ r, rank: 1 })));
    if (found.length) return found;
  }
  return [];
}
// The rivers that pass a town or a postcode: those through it first, then the longer first, so York's Ouse and Foss
// come before the becks beside them.
function riversNear(doc, at, n = 6) {
  if (!at) return [];
  return riverRows(doc).map(r => ({ r, km: riverKm(r, at) })).filter(x => x.km <= RIVER_NEAR_KM)
    .sort((a, b) => (a.km > 1.5) - (b.km > 1.5) || b.r.km - a.r.km || a.r.title.localeCompare(b.r.title)).slice(0, n).map(x => x.r);
}
// water/index.json less any water that is a forecast place under its own id, or 'bw-' and it (water_pages.forecast_place):
// the Scotland trial's Dores, Loch Morlich and Luss Bay (11 December 2026). The map and the search show each as that
// place, linked, so none is drawn as a ring or listed as a water SwimSignal does not forecast.
function outsideWaters(waters, spots) {
  const ids = new Set((spots || []).map(s => s.id));
  return (Array.isArray(waters) ? waters : []).filter(w => !ids.has(w[1]) && !ids.has('bw-' + w[1]));
}
// The bathing waters outside the forecast nearest a town or a postcode, within `maxMiles` in a straight line, nearest
// first. A water with no position in the file is left out.
// A paid venue, or a free swimming place with no official test (swim_places.py), says so wherever it is listed among
// the official waters.
const EXTRA = { venue: 'Paid venue', place: 'Not checked' };
const isExtra = w => Object.hasOwn(EXTRA, w[5]);
const waterWhere = w => isExtra(w) ? `${EXTRA[w[5]]}, ${w[2]}` : w[2];
// Rows that name one in `where`: the headings and notes over them then say so. extraWord: 'venues' where all are paid.
const hasVenue = rows => rows.some(w => /^(Paid venue|Not checked),/.test(String(w.where)));
const extraWord = rows => rows.some(w => String(w.where).startsWith('Not checked,')) ? 'other places' : 'venues';
const extraPage = rows => extraWord(rows) === 'venues' ? "A paid venue's page says what to know before you go." : 'The other pages say what to know before you go.';
function watersNear(waters, at, maxMiles = 15, n = 4) {
  if (!Array.isArray(waters) || !at) return [];
  return waters.filter(w => Number.isFinite(w[3]) && Number.isFinite(w[4])).map(w => ({ name: w[0], id: w[1], where: waterWhere(w), km: kmBetween(at, { lat: w[3], lon: w[4] }), dir: compass(at, { lat: w[3], lon: w[4] }) }))
    .filter(w => w.km <= maxMiles * KM_PER_MILE).sort((a, b) => a.km - b.km).slice(0, n);
}
// A beach's waves on a day (water/index.json's "waves", coast_hours.daily): the highest from 07:00 to 19:00 in open water
// off it, in metres. null for a water or a day without one: the file holds today and tomorrow, by date, so an old copy
// never passes for today's. seaSaid: in words.
function seaWaves(waves, id, day) {
  const i = waves && Array.isArray(waves.days) ? waves.days.indexOf(day) : -1, row = i >= 0 && waves.waters ? waves.waters[id] : null;
  return Array.isArray(row) && Number.isFinite(row[i]) ? row[i] : null;
}
const seaSaid = m => m === null ? '' : m < 0.05 ? 'Hardly any waves' : `Waves about ${m.toFixed(1)} m`;
// The next high water at a gauge on a day, "13:40", from its times in unix seconds; on today's date the next to come.
// null when the list has none left that day.
function nextHigh(times, day, now) {
  const t = (Array.isArray(times) ? times : []).map(x => new Date(x * 1000)).find(x => ukDay(x) === day && x > now);
  return t ? ukClock(t) : null;
}
// Every high water at a gauge on a day, "01:05, 13:30", from the same times. "" when the list has none that day.
const highsOn = (times, day) => (Array.isArray(times) ? times : []).map(x => x * 1000).filter(x => ukDay(x) === day).map(ukClock).join(', ');
// The overflows near a beach, [label, words], from [spilled, monitors reporting, monitors, the reading's unix seconds]:
// a count, and which monitors it is of. null where none is known or the reading is over 6 hours old.
function spillsNear(s, now) {
  if (!Array.isArray(s) || !(s[1] > 0) || now - s[3] * 1000 > 6 * 3600e3) return null;
  return [`Overflows, 48 hours to ${ukClock(s[3] * 1000)}`, `${s[0] || 'None'} of ${s[1]} spilled${s[1] < s[2] ? `, ${s[2] - s[1]} not reporting` : ''}`];
}
// Plan a swim's beaches and sea (app.js, planSeaHtml): the bathing waters outside the forecast that are the sea (a
// coastal or an estuary water: water/index.json's sixth field, water_pages.INDEX_KINDS) within `maxMiles` of `at`
// (0 or less: any distance), nearest first, at most `n`, each with `lifeguards` where the RNLI lists a unit at it
// (its seventh field). A file from before those fields (rows of five) has no kind, so it gives none: a beach is never
// guessed from its name. `count` is how many there are before the cut.
function seaNear(waters, at, maxMiles = 20, n = 8) {
  if (!Array.isArray(waters) || !at) return { rows: [], count: 0 };
  const all = waters.filter(w => w[5] === 'sea' && Number.isFinite(w[3]) && Number.isFinite(w[4]))
    .map(w => ({ name: w[0], id: w[1], where: w[2], lifeguards: w[6] === 1, km: kmBetween(at, { lat: w[3], lon: w[4] }), dir: compass(at, { lat: w[3], lon: w[4] }) }))
    .filter(w => !(maxMiles > 0) || w.km <= maxMiles * KM_PER_MILE).sort((a, b) => a.km - b.km || a.name.localeCompare(b.name));
  return { rows: all.slice(0, n), count: all.length };
}
// Plan a swim's official lakes and rivers with no forecast (22 December 2026): the waters that are not the sea
// (water/index.json's sixth field: lake, river, inland) within `maxMiles` of the start (0 or less: any distance),
// nearest first. kind: the plan's choice of water; a lake or a river plan takes that kind alone, and a plan for the
// sea or for designated bathing waters takes none. `count` is how many there are before the cut.
function inlandNear(waters, at, maxMiles = 20, n = 6, kind = 'all') {
  const takes = { all: ['lake', 'river', 'inland', 'venue'], lake: ['lake', 'venue'], river: ['river'] }[kind];
  if (!takes || !Array.isArray(waters) || !at) return { rows: [], count: 0 };
  const all = waters.filter(w => takes.includes(w[5]) && Number.isFinite(w[3]) && Number.isFinite(w[4]))
    .map(w => ({ name: w[0], id: w[1], where: waterWhere(w), km: kmBetween(at, { lat: w[3], lon: w[4] }), dir: compass(at, { lat: w[3], lon: w[4] }) }))
    .filter(w => !(maxMiles > 0) || w.km <= maxMiles * KM_PER_MILE).sort((a, b) => a.km - b.km || a.name.localeCompare(b.name));
  return { rows: all.slice(0, n), count: all.length };
}
// The official waters within `maxMiles` of any of an area's places, each once, nearest its place first: what the
// area's page lists under its forecast places.
function watersByPlaces(waters, places, maxMiles = 10, n = 8) {
  if (!Array.isArray(waters) || !places) return { rows: [], count: 0 };
  const all = [];
  for (const w of waters) { if (!Number.isFinite(w[3]) || !Number.isFinite(w[4])) continue;
    let best = null; for (const p of places) { const km = kmBetween(p, { lat: w[3], lon: w[4] }); if (!best || km < best.km) best = { km, p }; }
    if (best && best.km <= maxMiles * KM_PER_MILE) all.push({ name: w[0], id: w[1], where: waterWhere(w), km: best.km, dir: compass(best.p, { lat: w[3], lon: w[4] }), by: best.p.name }); }
  all.sort((a, b) => a.km - b.km || a.name.localeCompare(b.name));
  return { rows: all.slice(0, n), count: all.length };
}
const nearest = (spots, from, iso, n = 5) => spots.map(p => placeRow(p, iso, from)).sort((a, b) => a.km - b.km).slice(0, n);

// ------------------------------------------------------------------------------------------------ saved, plan and map
// The saved places on a day, in the order they were saved. An id the forecast no longer lists is counted, not shown.
function savedRows(spots, ids, iso) {
  const by = new Map(spots.map(p => [p.id, p])), rows = ids.filter(id => by.has(id)).map(id => placeRow(by.get(id), iso));
  // `n` is what "low of n" is said of: the saved places with a daily forecast, not every row
  return { rows, n: forecastPlaces(ids.filter(id => by.has(id)).map(id => by.get(id))).length, gone: ids.length - rows.length,
    low: rows.filter(r => r.group === 'low').length };
}
// A plan's places as rows, in the live site's four groups (plan.js, planSpots: low risk; no monitored overflow found
// upstream; moderate or higher; no level). `found` is planSpots' answer; each row says how far it is from the start.
const PLAN_HEADS = ['Low risk', 'No monitored overflow found upstream', 'Moderate risk or higher', 'No level'];
function planRows(found, iso, from) {
  const far = o => { const m = o.miles, n = m < 10 ? Math.round(m * 10) / 10 : Math.round(m);
    return `${m < 1 ? 'under a mile' : `${n} mile${n === 1 ? '' : 's'}`}${from ? ' ' + compass(from, o.s) : ''}`; };
  return found.groups.map((g, i) => ({ key: ['low', 'plain', 'raised', 'none'][i], head: PLAN_HEADS[i], rows: g.map(o => ({ ...placeRow(o.s, iso), km: o.miles * KM_PER_MILE, said: far(o) })) })).filter(g => g.rows.length);
}
// Every place as a point for the map, on one day: where it is, its level's class and whether official advice rings it.
const mapPoints = (spots, iso) => spots.filter(p => Number.isFinite(p.lat) && Number.isFinite(p.lon)).map(p => { const l = dayLevel(p, iso), o = official(p);
  return { id: p.id, name: p.name, lat: p.lat, lon: p.lon, level: l, cls: cls(l), words: o && o.restricts ? `${o.brief}. ${apartWords(p, iso)}` : levelWords(l), advised: !!o }; });
// The overflows upstream as points for the map: the line's own items (riverLine) at their positions in the upstream
// file, so the map's mark, name and words for an overflow are the line's and the two cannot disagree.
function overflowPoints(items, up) {
  const at = new Map((Array.isArray(up) ? up : []).filter(c => Number.isFinite(c.lat) && Number.isFinite(c.lon)).map(c => [String(c.site_id ?? ''), c]));
  return (items || []).filter(i => i.kind === 'overflow' && at.has(i.id)).map(i => ({ id: i.id, name: i.name, lat: at.get(i.id).lat, lon: at.get(i.id).lon, mark: i.mark,
    said: `${capFirst(i.status)}. ${i.kmSaid === 'Here' ? 'At this place' : `${i.kmSaid} upstream`}.`, company: i.company, record: recordHref(i.id) }));
}
// An overflow's record page, overflow/<id>/, or '' for an id that has none: the build writes one only for an id
// that can be a folder name (profile.py, OVERFLOW_PAGE), for every overflow upstream of a place with a page.
const RECORD_ID = /^[A-Z]{3}\d{5}$/;
const recordHref = id => RECORD_ID.test(String(id ?? '')) ? `overflow/${encodeURIComponent(id)}/` : '';
// The lines with links in an overflow's words on the home map (map.js, popLinks): the listed places it is counted at,
// nearest first, as its record page lists them, which the build puts on its tile (build_site.overflow_spots); then
// the record itself. "Counted in the forecast at", not "downstream": an overflow into a lake reaches places across
// it. p: the tile's properties; spots: the places (DATA.spots); href(place): the link to one. Names are joined with
// semicolons, since a place's name may hold a comma. An overflow with no record page has neither line.
function overflowLinks(p, spots, href, shown = 3) {
  const rec = recordHref(p && p.site_id), ids = p && Array.isArray(p.spots) ? p.spots.map(String) : [];
  if (!rec || !ids.length) return [];
  const byId = new Map((spots || []).map(s => [String(s.id), s])), named = ids.map(id => byId.get(id)).filter(Boolean).slice(0, shown);
  const more = ids.length - named.length, out = [];
  if (named.length) out.push(['Counted in the forecast at ',
    ...named.flatMap((s, i) => [...(i ? ['; '] : []), { text: s.name, href: href(s) }]), more ? ` and ${more} more.` : '.']);
  out.push([{ text: "This overflow's record", href: rec }]);
  return out;
}
// An encoded line (src/dipcast/trace.py, encode) as [lat, lon] points: the river the forecast traced upstream.
function decodeLine(str) {
  const pts = []; let i = 0, lat = 0, lon = 0; str = String(str || '');
  const next = () => { let shift = 0, res = 0, b; do { b = str.charCodeAt(i++) - 63; res |= (b & 31) << shift; shift += 5; } while (b >= 32 && i <= str.length); return res & 1 ? ~(res >> 1) : res >> 1; };
  while (i < str.length) { lat += next(); lon += next(); pts.push([lat / 1e5, lon / 1e5]); }
  return pts;
}

// ------------------------------------------------------------------------------------------------ the address
// A place has an address of its own, "spot/<id>/?day=<date>", under where these pages are published, so the build can
// write a page there for a reader without scripts and for a link's preview (build_site.write_preview). The opening is
// "?q=<text>&day=<date>" or "?area=<name>", and "?view=map", "?view=saved" or "?view=plan" its three other views.
// "?spot=<id>" still opens a place: the links made before places had addresses. A link someone shares keeps its day, so the
// person who opens it sees the day that was meant; a day that has passed is said. A plan's own choices (where it
// starts, how far, which waters) sit after the #, as on the live site (plan.js), so they never reach a server.
const VIEWS = ['map', 'plan', 'saved'];
// "#point=<lat>,<lon>" is a point tapped on the map that is not a listed place: its forecast is worked out in the
// browser (anypoint.js). Where someone tapped is theirs, so it sits after the #, which never reaches a server (the
// live page keeps it out of the address altogether; here a link to it can be kept or sent). To five places, within
// Britain and Ireland.
const POINT_ID = /^point-(-?\d{1,2}\.\d{1,5}),(-?\d{1,2}\.\d{1,5})$/;
function pointOf(text) {
  const m = String(text || '').match(/^(-?\d{1,2}(?:\.\d{1,6})?),(-?\d{1,2}(?:\.\d{1,6})?)$/); if (!m) return null;
  const lat = Number(m[1]), lon = Number(m[2]);
  return lat > 49 && lat < 61.5 && lon > -11 && lon < 2.5 ? { lat, lon, id: `point-${lat.toFixed(5)},${lon.toFixed(5)}` } : null;
}
function parseQuery(search) {
  const q = new URLSearchParams(String(search || '').replace(/^\?/, '')), d = /^\d{4}-\d{2}-\d{2}$/.test(q.get('day') || '') ? q.get('day') : null;
  const id = /^[A-Za-z0-9_-]+$/.test(q.get('spot') || '') ? q.get('spot') : null, view = VIEWS.includes(q.get('view')) ? q.get('view') : '';
  const r = id ? { screen: 'place', id, day: d } : { screen: 'find', view, day: d, q: view ? '' : q.get('q') || '', area: view ? '' : q.get('area') || '' };
  return id || view === 'map' ? withHour(r, q) : r;
}
// "hour=09": the hour of the swim, on a place and on the map (Plan has its own, "when": plan.js). It picks the weather
// shown and nothing else: the pollution level is for the whole day. In the route only where the address has a real one.
function withHour(r, q) { const h = q.get('hour'); return /^(?:[01]\d|2[0-3])$/.test(h || '') ? { ...r, hour: h } : r; }
// The address in the bar, read against where the pages are published (base, a path ending in "/").
// "plan/" and "saved/" are the live site's addresses for its Plan a swim and its Saved page: where these pages are the
// site's own, a link to either opens that view here. So does "?map=1", the live site's link to its map.
function parseAddress(pathname, search, base, hash = '') {
  const path = String(pathname || ''), rel = base && path.startsWith(base) ? path.slice(base.length) : '';
  const m = rel.match(/^spot\/([A-Za-z0-9_-]+)\/(?:index\.html)?$/), r = parseQuery(search);
  // The live page's links to a place on a day end "#day=2026-11-28" (a shared place, an outing's calendar file): read too.
  const hd = (String(hash || '').match(/^#day=(\d{4}-\d{2}-\d{2})$/) || [])[1] || null;
  const at = x => withHour(x, new URLSearchParams(String(search || '').replace(/^\?/, '')));
  if (m) return at({ screen: 'place', id: m[1], day: r.day || hd });
  const pt = rel === '' || rel === 'index.html' ? pointOf((String(hash || '').match(/^#point=([^&]+)$/) || [])[1]) : null;
  if (pt) return { screen: 'place', id: pt.id, point: [pt.lat, pt.lon], day: r.day };   // a point has no weather by the hour
  const v = rel.match(/^(plan|saved)\/(?:index\.html)?$/);
  if (r.screen === 'find' && !r.view) { if (v) return { ...r, view: v[1], q: '', area: '' };
    if (new URLSearchParams(String(search || '').replace(/^\?/, '')).get('map') === '1') return { ...r, view: 'map', q: '', area: '' }; }
  // "?view=map#at=50.8305,-4.5537": the map opened on a named water, from that water's own page (water_pages.py).
  // A place the link names, never where the reader is.
  const spot = r.screen === 'find' && r.view === 'map' ? pointOf((String(hash || '').match(/^#at=([^&]+)$/) || [])[1]) : null;
  if (spot) return { ...r, at: [spot.lat, spot.lon] };
  return r;
}
// An address for a link, relative to where the pages are published: every page carries a <base> there.
function queryFor(r) {
  const q = new URLSearchParams(), pt = r.id ? String(r.id).match(POINT_ID) : null;
  if (!r.id) { if (VIEWS.includes(r.view)) q.set('view', r.view); else { if (r.q) q.set('q', r.q); if (r.area) q.set('area', r.area); } }
  if (r.day && r.day !== today()) q.set('day', r.day);
  if (r.hour && !pt && (r.id || r.view === 'map')) q.set('hour', r.hour);
  const s = q.toString();
  if (pt) return `${s ? '?' + s : './'}#point=${pt[1]},${pt[2]}`;
  return r.id ? `spot/${r.id}/${s ? '?' + s : ''}` : s ? '?' + s : './';
}

// ------------------------------------------------------------------------------------------------ the morning briefing
// The home page with places saved (docs/DESIGN.md, "Your places first: a morning briefing", 15 December 2026): each
// saved place as one card a regular swimmer can read in a few seconds. Everything on it is already on the place's own
// page: the answer's headline (answer), the next three days' levels (dayTabs), the live overflow status, the river
// gauge, the water temperature and the rain. What it adds is when each reading was taken, kept apart from when
// SwimSignal last updated, and what has changed since this browser last showed the place on an earlier day.
const BRIEF_DAYS = 3;
const MONTH = iso => noon(iso).toLocaleDateString('en-GB', { month: 'long' });
// When each source was read, as a clock time on the same day and a weekday and time otherwise.
const atWords = (ms, nowMs) => (new Date(ms).toDateString() === new Date(nowMs).toDateString() ? hm(ms) : clock(ms));
// The overflow feeds' own update times for this place (now.quiet_by_feed, one per company), oldest first. A company
// whose overflow is discharging is not in that list, so the build's poll time stands in where the list is empty.
// Only current times (feedNow), so "Feeds updated" never gives a time after now or one that has aged.
function feedTimes(s, nowMs) {
  return ((s.now || {}).quiet_by_feed || []).filter(f => feedNow({ feed_updated_at: f.updated_at }, nowMs))
    .map(f => Date.parse(f.updated_at)).sort((a, b) => a - b);
}
function overflowFact(s, data, nowMs) {
  const c = liveCover(s), n = s.now || {};
  if (!c) return null;
  const k = Math.min(c.mon, n.discharging_upstream || 0), rest = c.total - c.mon, recent = Number.isInteger(n.recent_upstream) ? n.recent_upstream : 0;
  // Under partial coverage a quiet count is never said as "none": only the reporting monitors indicate no spill, and
  // the overflows that do not report could be spilling unseen (Ethan's review of PR 1009, 15 December 2026).
  const o = oldSpills(n);
  const v = c.kind === 'none' ? 'Live status unavailable' : o ? `${o.k} spilling at the last update` : k ? `${k} spilling` : c.kind === 'full' ? 'None spilling' : 'No spills indicated by reporting monitors';
  const notes = [c.kind === 'none' ? `0 of ${c.total} monitors reporting.`
    : `${c.kind === 'full' ? (c.total === 1 ? '1 of 1 monitor' : `${c.total} of ${c.total} monitors`) : `${c.mon} of ${c.total} monitors`} reporting${rest ? `; ${rest} could be spilling unseen` : ''}.`];
  if (o) notes.unshift(`${oldSpillWords(o)}.`);
  if (recent > 0) notes.push(`${recent === 1 ? '1 spill' : `${recent} spills`} upstream ended in the last 48 hours.`);
  if (lostWords(s)) notes.push(lostWords(s));
  const t = feedTimes(s, nowMs), polled = polledMs(data);
  const at = c.kind === 'none' ? '' : t.length ? (t[t.length - 1] - t[0] > 15 * 60e3 ? `Feeds updated ${atWords(t[0], nowMs)} to ${atWords(t[t.length - 1], nowMs)}` : `Feeds updated ${atWords(t[t.length - 1], nowMs)}`)
    : Number.isFinite(polled) ? `Feeds read ${atWords(polled, nowMs)}` : '';
  return { k: 'Overflows upstream', v, note: notes.join(' '), at };
}
const RS_WORDS = { low: 'Low', normal: 'Usual level', high: 'High', 'very high': 'Very high' };
// Use absolute UK times in the built page. The browser adds elapsed time as the page ages.
function gaugeCondition(s, nowMs) {
  const rs = s.river_state;
  if (!rs || !RS_WORDS[rs.label] || !Number.isFinite(rs.level_m)) return null;
  const lake = rs.water === 'lake' || s.kind === 'lake', k = lake ? 'Lake level' : 'River level';
  const t = Date.parse(rs.observed_at), age = nowMs - t;
  const uk = (ms, date = false) => new Date(ms).toLocaleString('en-GB', { timeZone: 'Europe/London',
    ...(date ? { day: 'numeric', month: 'short', year: 'numeric' } : {}), hour: '2-digit', minute: '2-digit' });
  if (!Number.isFinite(age) || age < 0) return { k, v: 'No current reading', note: 'Reading time unavailable' };
  if (rs.stale || age > 24 * 36e5) return { k, v: 'No current reading', note: `Last reading ${uk(t, true)}` };
  const from = Date.parse(rs.rise_from), to = Date.parse(rs.rise_to), r = rs.rise_6h_m;
  const trend = !lake && rs.same_river === true && Number.isFinite(r) && to - from >= 36e5 && to - from <= 6 * 36e5
    && to <= nowMs && nowMs - to <= 6 * 36e5;
  const moving = !trend ? '' : r >= 0.05 ? ', rising' : r <= -0.05 ? ', falling' : ', steady';
  const change = !trend ? '' : Math.round(Math.abs(r) * 100) === 0 ? 'No change to the centimetre'
    : `${r > 0 ? 'Rose' : 'Fell'} ${num(Math.abs(r), 2)} m`;
  const station = rs.station ? ` at ${rs.station}` : '';
  const note = `${num(rs.level_m, 2)} m${station}${rs.same_river === false ? ', on a different watercourse' : ''}. Measured ${uk(t, true)}.`;
  return { k, v: RS_WORDS[rs.label] + moving, note: note + (trend ? ` ${change}, ${uk(from)} to ${uk(to)}.` : '') };
}
function riverFact(s, nowMs) {
  const rs = s.river_state;
  if (!rs || !RS_WORDS[rs.label] || isNil(rs.level_m)) return null;
  const t = Date.parse(rs.observed_at), k = rs.water === 'lake' ? 'Lake level' : 'River level';
  if (rs.stale) return { k, v: 'No current reading', note: `Gauge at ${rs.station}.`, at: Number.isFinite(t) ? `Last reading ${clock(t)}` : '' };
  const r = rs.rise_6h_m, moving = isNil(r) ? '' : r >= 0.05 ? ', rising' : r <= -0.05 ? ', falling' : ', steady';
  return { k, v: RS_WORDS[rs.label] + moving, note: `${num(rs.level_m, 2)} m at ${rs.station}${rs.same_river === false ? ', a different watercourse' : ''}.`,
    at: Number.isFinite(t) ? `Reading ${atWords(t, nowMs)}` : '' };
}
function waterFact(s, iso, nowMs) {
  const wt = waterTemp(s, iso, nowMs);
  if (!wt) return null;
  const measured = /^Measured/.test(wt.note);
  return { k: 'Water', v: wt.value, note: wt.note, at: measured ? '' : 'Estimate, not a reading' };
}
function rainFact(s, iso, nowMs) {
  const x = (s.days || []).find(d => d.date === iso);
  if (!x || isNil(x.rain_48h_mm)) return null;
  const t = Date.parse((s.assumptions || {}).rain_issued_at);
  return { k: 'Rain', v: rainSaid(x.rain_48h_mm), note: 'In the 2 days to midday, rain fallen and forecast.', at: Number.isFinite(t) ? `Rain forecast issued ${atWords(t, nowMs)}` : '' };
}
// What the card cannot say, or says with less behind it in winter: kept in view, one line each, never folded.
function briefLimits(s, iso) {
  const out = [], l = level(s);
  if (l === NO_FORECAST && !daily(s)) out.push('Forecast unavailable here in this update.');
  else if (!daily(s)) out.push(`No daily sewage spill forecast here: ${plainLevel(l) ? 'no monitored overflow was found upstream' : 'the forecast does not cover it'}. Other risks still apply.`);
  else {
    const x = (s.days || []).find(d => d.date === iso);
    if (x && ecoliUntested(x)) out.push(`No E. coli estimate in ${MONTH(iso)}: it is tested only for May to September, when the Environment Agency takes samples, so it does not set this level.`);
    if (!dayRows(s).some(r => r.date === iso && r.level)) out.push('No forecast for today in this update.');
  }
  return out;
}
function briefing(s, data, nowMs) {
  const iso = today(), a = answer(s, iso, data, nowMs), o = official(s);
  const days = daily(s) ? dayTabs(s, data).slice(0, BRIEF_DAYS).map(t => ({ date: t.date, name: capFirst(dayNm(t.date)), cls: t.cls, short: t.short })) : [];
  const facts = [overflowFact(s, data, nowMs), riverFact(s, nowMs), waterFact(s, iso, nowMs), rainFact(s, iso, nowMs)].filter(Boolean);
  return { id: s.id, name: s.name, kind: s.kind, area: s.area || '', water: s.river && !fold(s.name).includes(fold(s.river)) ? s.river : '',
    head: a.head, cls: a.cls, lead: a.lead, why: a.why[0] || '', official: o ? { brief: o.brief, restricts: o.restricts, label: o.label, ask: o.ask } : null,
    days, facts, cold: a.cold || '', limits: briefLimits(s, iso) };
}

// What changed since this browser last showed a place on an earlier day. The note is the briefing's own facts, kept
// in this browser's local storage (app.js, MORNING_KEY) and sent nowhere: one from today, replaced at each look, and
// the last one from an earlier day, which is what today is compared with. A first look, or a browser that keeps
// nothing, has nothing to compare and says so; this never stands in for a check of the water. wx and measured were
// added on 22 December 2026: a note kept before then has neither, and is not compared on them.
function briefNote(s, data, nowMs) {
  const n = s.now || {}, c = liveCover(s), rs = s.river_state, wt = waterTemp(s, today(), nowMs);
  const k = n.discharging_upstream, known = !!c && c.kind !== 'none' && Number.isInteger(k) && (k > 0 || (!n.feed_down_upstream && !n.stale_upstream)) && !oldSpills(n);
  const cl = s.classification, o = eaTodayBrief({ official: s.official });   // not local advice: it stands all year
  return { id: s.id, day: today(), at: nowMs, forecast: String(data.generated_at),
    days: daily(s) ? dayRows(s).map(r => ({ date: r.date, level: r.level || null })) : [],
    plain: daily(s) ? null : level(s), discharging: known ? k : null,
    river: rs && !rs.stale && !isNil(rs.level_m) && rs.station ? { m: Number(rs.level_m), station: String(rs.station).slice(0, 80), at: String(rs.observed_at || '').slice(0, 40), ...usualRange(rs) } : null,
    water: wt && !wt.ahead && !wt.dated ? parseFloat(String(wt.value).replace(/^About /, '')) : null,
    measured: wt && /^Measured/.test(wt.note) ? { c: s.water_temp.temp_c, at: Date.parse(s.water_temp.observed_at), where: String(s.water_temp.where || '').slice(0, 80) } : null,
    wx: noteWeather(s, data),
    rating: cl && cl.class ? `${String(cl.class).toLowerCase()} ${cl.year}` : null, official: o ? o.slice(0, 300) : null };
}
// The gauge's usual low and high level, where it has both: what "a big rise" is measured against (returning.js).
function usualRange(rs) {
  const lo = rs.typical_low_m, hi = rs.typical_high_m;
  return Number.isFinite(lo) && Number.isFinite(hi) && hi > lo ? { low: lo, high: hi } : {};
}
// Each forecast day's weather, for a note: the warmest air, the wind, and two days' rain where none of it is missing.
function noteWeather(s, data) {
  const wx = ((s.weather || {}).days) || [], fc = s.days || [], n = v => (Number.isFinite(v) ? v : null);
  return dates(data).filter(d => d >= today()).slice(0, 5).map(d => { const x = wx.find(w => w.date === d) || {}, f = fc.find(y => y.date === d) || {};
    return { date: d, air: n(x.tmax), wind: n(x.wind_kmh), rain: f.rain_missing_share > 0 ? null : n(f.rain_48h_mm), ...(n(x.rain_mm) === null ? {} : { mm: x.rain_mm }) }; });
}
const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;
function briefNoteOK(x) {
  return !!x && typeof x === 'object' && typeof x.id === 'string' && ISO_DAY.test(x.day || '') && Number.isFinite(x.at)
    && typeof x.forecast === 'string' && Number.isFinite(Date.parse(x.forecast)) && Array.isArray(x.days) && x.days.length <= 5
    && x.days.every(d => d && ISO_DAY.test(d.date || '') && (d.level === null || ORDER[d.level] !== undefined))
    && (x.plain === null || typeof x.plain === 'string') && (x.discharging === null || (Number.isInteger(x.discharging) && x.discharging >= 0))
    && (x.river === null || (x.river && Number.isFinite(x.river.m) && typeof x.river.station === 'string'))
    && (x.water === null || Number.isFinite(x.water))
    && (x.measured === undefined || x.measured === null || (Number.isFinite(x.measured.c) && Number.isFinite(x.measured.at) && typeof x.measured.where === 'string'))
    && (x.wx === undefined || (Array.isArray(x.wx) && x.wx.length <= 5 && x.wx.every(d => d && ISO_DAY.test(d.date || ''))))
    && (x.rating === null || typeof x.rating === 'string') && (x.official === null || typeof x.official === 'string');
}
// The kept notes, { id: { prev, cur } }, from the stored text; anything else reads as nothing kept.
function readBriefNotes(text) {
  let o = null; try { o = JSON.parse(text || 'null'); } catch (e) { o = null; }
  const out = {};
  if (!o || typeof o !== 'object' || Array.isArray(o)) return out;
  for (const [id, v] of Object.entries(o)) {
    if (!v || typeof v !== 'object') continue;
    const prev = briefNoteOK(v.prev) && v.prev.id === id ? v.prev : null, cur = briefNoteOK(v.cur) && v.cur.id === id ? v.cur : null;
    if (prev || cur) out[id] = { prev, cur };
  }
  return out;
}
// The note today is compared with: the latest from a day before today.
function briefAnchor(kept, iso) {
  if (!kept) return null;
  if (kept.cur && kept.cur.day < iso) return kept.cur;
  return kept.prev && kept.prev.day < iso ? kept.prev : null;
}
// The notes after a look: today's replaces today's; a note from an earlier day becomes the one compared with. Only the
// places still saved are kept.
function keepBriefNotes(kept, notes, saved) {
  const out = {};
  for (const id of saved) { const k = kept[id], n = notes.find(x => x.id === id);
    if (!n) { if (k) out[id] = k; continue; }
    out[id] = { prev: briefAnchor(k, n.day), cur: n }; }
  return out;
}
const lookedOn = (note, nowMs) => {
  const back = Math.round((noon(today()) - noon(note.day)) / 864e5), t = hm(note.at);
  return back === 1 ? `yesterday at ${t}` : back > 1 && back < 7 ? `on ${weekday(note.day)} at ${t}` : `on ${shortDate(note.day)} at ${t}`;
};
const lvSaid = l => (l ? (ORDER[l] !== undefined ? `${l} risk` : (COVER[l] || 'no level').toLowerCase()) : 'no forecast');
const spillingWords = k => (k === 0 ? 'none' : `${k}`);
function briefSince(prev, cur, nowMs) {
  if (!cur) return null;
  if (!prev) return { state: 'none', text: 'Nothing to compare with yet. From tomorrow this card says what changed since today.' };
  const when = lookedOn(prev, nowMs), items = [];
  const d0 = cur.days[0], was = d0 && prev.days.find(d => d.date === d0.date);
  if (d0 && was && was.level !== d0.level) items.push(`Today's level: ${lvSaid(was.level)} in the forecast you saw then, ${lvSaid(d0.level)} now.`);
  else if (!d0 && prev.plain !== cur.plain && cur.plain) items.push(`Level: ${lvSaid(prev.plain)} then, ${lvSaid(cur.plain)} now.`);
  if (prev.discharging !== null && cur.discharging !== null && prev.discharging !== cur.discharging)
    items.push(`Overflows reported spilling upstream: ${spillingWords(prev.discharging)} then, ${spillingWords(cur.discharging)} now.`);
  if (prev.river && cur.river && prev.river.station === cur.river.station) {
    const dm = cur.river.m - prev.river.m;
    if (Math.abs(dm) >= 0.05) items.push(`River level ${dm > 0 ? 'up' : 'down'} ${num(Math.abs(dm), 2)} m at ${cur.river.station}.`);
  }
  if (prev.water !== null && cur.water !== null && Math.abs(cur.water - prev.water) >= 1)
    items.push(`Water temperature: about ${num(prev.water)} °C then, about ${num(cur.water)} °C now.`);
  if (prev.rating && cur.rating && prev.rating !== cur.rating) items.push(`Rating: ${prev.rating} then, ${cur.rating} now.`);
  if (prev.official !== cur.official) items.push(cur.official ? `Official notice now shown: ${cur.official}.` : 'The official notice shown then is no longer shown. That is not an all-clear.');
  const checked = [d0 ? 'today\'s level' : 'the level', cur.discharging !== null && prev.discharging !== null ? 'the overflows reported spilling upstream' : '',
    prev.river && cur.river ? 'the river level' : '', prev.water !== null && cur.water !== null ? 'the water temperature' : ''].filter(Boolean);
  return items.length ? { state: 'changed', when, items }
    : { state: 'quiet', when, text: `No change in ${list(checked)}.` };
}

// ------------------------------------------------------------------------------ compared with your last swim
// Today's water, wind, rain and river against what the swim journal kept with the swimmer's last swim
// (journal.js, journalSeen; DIPCAST_SWIM_COMPARE). No level, spill or notice is compared: those are today's, shown
// above, and a gap from another day says nothing about them.
const isNum = v => typeof v === 'number' && Number.isFinite(v);
const KEPT_FIGURES = e => !!(e && e.seen && (e.seen.temp || isNum(e.seen.wind) || isNum(e.seen.rain)));
const daysBetween = (a, b) => Math.round((noon(b) - noon(a)) / 86400e3);
// The newest swim before `day` that kept a figure, and whether a newer one kept none. A swim logged today is not
// "last": today's figures against themselves say nothing.
function lastSwim(entries, day) {
  const before = (entries || []).filter(e => e && e.date < day)
    .sort((a, b) => `${b.date} ${b.time || '00:00'} ${b.at}`.localeCompare(`${a.date} ${a.time || '00:00'} ${a.at}`));
  const at = before.findIndex(KEPT_FIGURES);
  return at < 0 ? null : { swim: before[at], newer: at > 0 };
}
// The gap between two figures as they are shown (each rounded first, so the three numbers on a row always agree).
// `near`: a gap under this is called about the same.
function swimGap(nowV, thenV, near, unit, more, less) {
  if (!isNum(nowV) || !isNum(thenV)) return null;
  const d = Math.round((nowV - thenV) * 100) / 100;
  if (Math.abs(d) < near) return 'About the same';
  return `${num(Math.abs(d), Number.isInteger(d) ? 0 : unit === 'm' ? 2 : 1)} ${unit} ${d > 0 ? more : less}`;
}
// s: the place; nowFig: { water: { c, est, within }, wind (km/h), rain (mm), river (m) }, each absent where the page
// has no figure today. Returns null where there is no swim to compare with or no row with both figures.
function swimCompare(entries, s, nowFig, day) {
  const got = lastSwim(entries, day); if (!got) return null;
  const e = got.swim, then = e.seen, same = e.id === s.id, rows = [], missing = [];
  const water = w => w ? `${w.est ? 'about ' : ''}${num(w.c, w.est || Number.isInteger(w.c) ? 0 : 1)} °C` : null;
  const shownC = w => w ? (w.est || Number.isInteger(w.c) ? Math.round(w.c) : Math.round(w.c * 10) / 10) : null;
  const row = (k, a, b, change, note) => {
    if (a === null && b === null) return;
    if (a === null) missing.push(`no ${k.toLowerCase()} figure today`);
    else if (b === null) missing.push(`no ${k.toLowerCase()} figure was kept with that swim`);
    rows.push({ k, now: a, then: b, change, note: note || '' });
  };
  const w = nowFig.water || null, t = then.temp || null, est = !!((w && w.est) || (t && t.est));
  // Where either side is an estimate, a gap inside its usual error may not be a real one.
  const within = est ? (w && isNum(w.within) ? w.within : 2) : 0;
  const wGap = swimGap(shownC(w), shownC(t), est ? 0.5 : 0.3, '°C', 'warmer', 'colder');
  const unsure = est && wGap && wGap !== 'About the same' && Math.abs(shownC(w) - shownC(t)) <= within;
  const close = unsure || (est && wGap === 'About the same');
  row('Water', water(w), water(t), close ? 'Too close to tell' : wGap, !wGap || !est ? ''
    : close ? `The gap is no bigger than an estimate's usual error of ${num(within, Number.isInteger(within) ? 0 : 1)} °C.`
    : 'From an estimate, so the gap is rough.');
  const mphOf = v => isNum(v) ? mph(v) : null, said = v => v === null ? null : `${v} mph`;
  const wn = mphOf(nowFig.wind), wt = mphOf(then.wind);
  row('Wind', said(wn), said(wt), swimGap(wn, wt, 3, 'mph', 'stronger', 'lighter'));
  const mm = v => isNum(v) ? Math.round(v) : null, mmSaid = v => v === null ? null : `${v} mm`;
  const rn = mm(nowFig.rain), rt = mm(then.rain);
  row('Rain', mmSaid(rn), mmSaid(rt), swimGap(rn, rt, 2, 'mm', 'more', 'less'));
  // A river level is measured from one gauge's own zero: it means something only at the same place.
  if (same && then.river) {
    const a = isNum(nowFig.river) ? nowFig.river : null, m = v => v === null ? null : `${num(v, 2)} m`;
    row('River level', m(a), m(then.river.m), a === null ? null : swimGap(Math.round(a * 100) / 100, Math.round(then.river.m * 100) / 100, 0.05, 'm', 'higher', 'lower'));
  }
  if (!rows.some(r => r.now !== null && r.then !== null)) return null;
  const ago = daysBetween(e.date, day);
  return { id: e.id, name: e.name || e.id, date: e.date, ago: ago === 1 ? 'yesterday' : `${ago} days ago`, same, newer: got.newer, rows, missing };
}

const api = { lastSwim, swimCompare, waterDates, spillingSaid, countedSaid, esc, capFirst, fold, list, num, longDate, weekday, shortDate, tabName, headDay, dayNm, kmBetween, compass, milesSaid, ageSpot, prepare, dates, issuedWords,
  official, levelWords, shortLevel, cls, dayRows, dayTabs, lowerDay, spillingSaid, waterTemp, gaugeCondition, answer, pictureOf, chatTextOf, ledger, setApart, statusSaid, statusLine, endSaid, markOf, riverLine, placeRow, elsewhere,
  mph, nextSteps, clearsDay, nearestLower, FAR_MILES, daysNear, dayWeather, waters, riverBelow, riverStretch, setFrom, areas, tally, forecastPlaces, coverageSaid, findSpots, rankSpots, townNamed, postcodeKeys, findTowns, coastNamed, COASTS, riversNamed, riversNear, riverKm, findWaters, outsideWaters, watersNear, isExtra, hasVenue, extraWord, extraPage, seaWaves, seaSaid, nextHigh, highsOn, spillsNear, seaNear, inlandNear, watersByPlaces, nearest, parseQuery, parseAddress, queryFor, pointOf, prepareOne, placeTitle, pollAt, httpsLink, isNil,
  apartWords, savedRows, planRows, PLAN_HEADS, mapPoints, overflowPoints, recordHref, overflowLinks, decodeLine, VIEWS, figuresShown, testedRows, coldSaid, COLD_C, COLD_URL, COLD_LINE,
  lakeSatSaid, LAKE_SAT_MAX_AGE_DAYS, LAKE_SAT_SUMMER, LAKE_SAT_WINTER, LAKE_SAT_CREDIT,
  lakeSatviewSaid, SATVIEW_MAX_AGE_DAYS, SATVIEW_CREDIT, SATVIEW_GREEN, SATVIEW_GREEN_MEANS, SATVIEW_HOW, SATVIEW_HOW_GREEN,
  briefing, briefNote, briefNoteOK, readBriefNotes, briefAnchor, keepBriefNotes, briefSince,
  recentStop, recentStops, recentSaid, RECENT_H, RECENT_FEED_H, feedNow, mapMark, mapLine, readingSaid, recentInView, statusNow, readingOld, overflowFact, feedTimes };
if (typeof module === 'object' && module.exports) module.exports = api;
else window.PV = api;
})();
