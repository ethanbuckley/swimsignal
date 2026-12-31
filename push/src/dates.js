// Alerts for a date (README.md, "Alerts for a date"): a browser with alerts on asks about up to
// MAX_DATES pairs of a spot and a date, from the organisers' page or an outing on Plan a swim. The cron tells it when that day
// first enters the forecast, and after that only of what could change a plan; a pair is forgotten
// once its date has passed. After the first forecast:
//  - a move to or from high or very high waits for the evening check, the first build from 18:00 UK time
//    (EVENING_HOUR). Low and moderate count as the same step, so moving between them is not sent;
//  - a rise to high or very high for today or tomorrow does not wait;
//  - a change of official notice does not wait either.
// A level often moves back within hours, so a message for every change was often out of date by the swim.
//
// Who to tell is decided once a build, for everyone at once, as the high-risk alerts are: `state`
// keeps, for each spot and each of the forecast's days, the level last told (or first seen) (`days`), each
// spot's official notice (`notices`, shared.js noticeKey) and the day of the last evening check
// (`checked`). Each build is compared with the level last told, not with the build before, so a rise that
// falls back before the evening check sends nothing. A notice holds for the spot, so it is news on every
// day of the forecast already seen. So the cron writes nothing
// for a subscriber it tells, and nothing more than it already wrote for `state`. One consequence: a
// pair asked for while its day is already in the forecast hears only of changes after that.
//
// The levels and words are the page's own: scripts/alerts.js writes the five days (`dates`) and, at
// each spot whose level changes from day to day, each day's [level, headline, action] (`days`, the
// sentences as places in `words`). Elsewhere a day's level is the spot's own.

import { check, isObject, noticeKey, officialMark, officialWords } from './shared.js';

export const MAX_DATES = 10;        // pairs a browser may ask about
export const MAX_AHEAD_DAYS = 400;  // about a year ahead, and a season's bookings
export const EVENING_HOUR = 18;     // UK time: the first build from then is the day's evening check
const SPOT_ID = /^[A-Za-z0-9_-]{1,80}$/;
const ISO = /^\d{4}-\d{2}-\d{2}$/;
// The levels a day can be told in: the four, and the two plain ones ("No monitored overflow found
// upstream", "No river connection"), which do not change but do answer "what will it be".
const ORDER = { low: 0, moderate: 1, high: 2, 'very high': 3 };
const KNOWN = new Set([...Object.keys(ORDER), 'no overflows', 'no river connection']);
// The steps a date alert tells apart: high is 1, very high 2, everything else 0. Very high is its own step
// so that a place never shown below high (a water rated poor) can still warn of getting worse.
export const alertStep = (level) => Math.max((ORDER[level] ?? 0) - 1, 0);

const realDate = (iso) => { if (typeof iso !== 'string' || !ISO.test(iso)) return false; const d = new Date(iso + 'T00:00:00Z'); return !isNaN(d) && d.toISOString().slice(0, 10) === iso; };
export const addDays = (iso, n) => { const d = new Date(iso + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
const london = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit' });
export const londonToday = (t) => london.format(t);
const londonHour = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hour: '2-digit', hourCycle: 'h23' });
// The date of the latest EVENING_HOUR at or before t, UK time. A build whose eveningOf differs from the last
// one compared is the first since that hour, so it is the evening check.
export const eveningOf = (t) => (Number(londonHour.format(t)) >= EVENING_HOUR ? londonToday(t) : addDays(londonToday(t), -1));
export const pairKey = (spot, date) => `${spot} ${date}`;   // a spot id has no space

// What a page sends, checked: [{spot, date}], none passed (UK time) and none more than
// MAX_AHEAD_DAYS ahead, no pair twice. Only the two fields are kept.
export function cleanDates(dates, today) {
  check(Array.isArray(dates), 'dates must be an array');
  check(dates.length <= MAX_DATES, `at most ${MAX_DATES} dates`);
  const last = addDays(today, MAX_AHEAD_DAYS);
  const out = dates.map((d) => {
    check(isObject(d) && typeof d.spot === 'string' && SPOT_ID.test(d.spot), 'bad spot id in dates');
    check(realDate(d.date), 'a date must be yyyy-mm-dd');
    check(d.date >= today, 'that date has passed');
    check(d.date <= last, `that date is more than ${MAX_AHEAD_DAYS} days ahead`);
    return { spot: d.spot, date: d.date };
  });
  check(new Set(out.map((d) => pairKey(d.spot, d.date))).size === out.length, 'the same spot and date twice');
  return out;
}

// A record's pairs as stored, or [] (a record from before dates, or one that never asked).
export const datesOf = (record) => (Array.isArray(record?.dates) ? record.dates.filter((d) => isObject(d) && typeof d.spot === 'string' && typeof d.date === 'string') : []);

// The day in this alerts.json: {level, headline, action}, or null where the day is not in the
// forecast or has no level. An alerts.json from before dates has no `dates`, so nothing is news.
export function dayOf(alerts, id, date) {
  const spot = alerts?.spots?.[id];
  if (!isObject(spot) || !Array.isArray(alerts.dates)) return null;
  const j = alerts.dates.indexOf(date);
  if (j < 0) return null;
  if (Array.isArray(spot.days)) {
    const d = spot.days[j], words = Array.isArray(alerts.words) ? alerts.words : [];
    if (!Array.isArray(d) || !KNOWN.has(d[0])) return null;
    return { level: d[0], headline: words[d[1]] ?? '', action: words[d[2]] ?? '' };
  }
  return KNOWN.has(spot.level) ? { level: spot.level, headline: spot.headline ?? '', action: spot.action ?? '' } : null;
}

// The level kept for each spot and day, {id: {date: level}}, for `state`. With `news` (dateNews's), a day
// already held keeps its level unless it is news now, so what is held is what was last told; without it,
// this build's level is taken. A day with no level in this build keeps the one held, so a day missing from
// one build (its rain forecast late) is not "new" again in the next; days before this build's first are dropped.
export function dayLevels(alerts, prev = {}, news = null) {
  const out = {};
  if (!Array.isArray(alerts.dates) || !alerts.dates.length) return out;
  const first = alerts.dates[0];
  for (const id of Object.keys(alerts.spots)) {
    const levels = {};
    for (const [date, level] of Object.entries(isObject(prev[id]) ? prev[id] : {})) if (date >= first) levels[date] = level;
    for (const date of alerts.dates) {
      const d = dayOf(alerts, id, date);
      if (d && (!news || levels[date] === undefined || news.has(pairKey(id, date)))) levels[date] = d.level;
    }
    if (Object.keys(levels).length) out[id] = levels;
  }
  return out;
}

// Every spot's official notice in this build, {id: noticeKey}, for `state`; null for an alerts.json from
// before dates, which keeps none, so the first build with them is not taken for every notice appearing.
export function noticesOf(alerts) {
  if (!Array.isArray(alerts.dates)) return null;
  const out = {};
  for (const [id, spot] of Object.entries(alerts.spots)) { const k = noticeKey(spot); if (k) out[id] = k; }
  return out;
}

// The days that are news in this build: Map of pairKey -> {from: the level last told (null: first seen)},
// with `notice`, the notice before ('' for none), where the spot's notice changed on a day already seen.
// prev: `state.days`. notices: the last build's noticesOf; undefined in a state from before notices, which
// compares none. evening: this build is the evening check. soon: tomorrow's date; a rise on it or before is
// told without waiting.
export function dateNews(alerts, prev = {}, notices = undefined, { evening = false, soon = '' } = {}) {
  const news = new Map();
  if (!Array.isArray(alerts.dates)) return news;
  for (const id of Object.keys(alerts.spots)) {
    const was = isObject(notices) ? notices[id] ?? '' : undefined;
    const moved = was !== undefined && noticeKey(alerts.spots[id]) !== was;
    for (const date of alerts.dates) {
      const d = dayOf(alerts, id, date), before = isObject(prev[id]) ? prev[id][date] ?? null : null;
      if (!d) continue;
      const notice = moved && before !== null ? { notice: was } : {};
      const step = alertStep(d.level), held = alertStep(before);
      const tell = before === null || 'notice' in notice || (step !== held && evening) || (step > held && date <= soon);
      if (tell) news.set(pairKey(id, date), { from: before, ...notice });
    }
  }
  return news;
}
// Whether a queued pair's notice is still different from the one before, in this run's forecast.
const noticeMoved = (spot, p) => typeof p.notice === 'string' && noticeKey(spot) !== p.notice;
// What became of the notice, as a sentence; '' when the pair is not about one.
function noticeNews(spot, p) {
  if (!noticeMoved(spot, p)) return '';
  return !p.notice ? 'An official notice is new since the last forecast.'
    : !noticeKey(spot) ? 'The official notice shown before is no longer shown.' : 'The official notice has changed since the last forecast.';
}
// A short mark of the notice for a tag, so a notice's news never silently replaces the notification for
// the same level (sw.js sets no renotify): FNV-1a over the key, eight hex digits ('' gives one value too).
// Saved-spot advice alerts (index.js) tag theirs the same way.
export function noticeTag(spot) {
  const text = noticeKey(spot);
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
  return h.toString(16).padStart(8, '0');
}

const dayWords = (iso) => new Date(iso + 'T12:00:00Z').toLocaleDateString('en-GB', { timeZone: 'UTC', weekday: 'long', day: 'numeric', month: 'long' });
const shortDay = (iso) => new Date(iso + 'T12:00:00Z').toLocaleDateString('en-GB', { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short' });
const sentence = (s) => (s && !/[.!?]$/.test(s) ? `${s}.` : s);
const join = (...parts) => parts.filter(Boolean).join(' ');

// One pair: the spot and the day, then the day's headline (it comes first: Android shows about one
// line until the notification is opened), what to do, and whether it is the first forecast or a
// change. The site's worker adds the issue time. It opens the spot's page on that day, where the
// organiser and the swimmer both see the day's level and why; several pairs open the first one's.
// Several pairs in one build: a line each.
export function datePayload(lines, spots, siteUrl, issued) {
  const link = ({ spot, date }) => `${siteUrl}spot/${spot}/#day=${date}`;   // SPOT_ID is the pages' own id rule
  const name = (id) => spots[id]?.name ?? id;
  if (lines.length === 1) {
    const [{ spot, date, from, day }] = lines;
    const level = from === null ? 'This is the first forecast for this day, and it can change.'
      : from === day.level ? '' : ORDER[from] !== undefined ? `Was ${from} risk.` : 'Changed since the last forecast.';
    const what = join(level, noticeNews(spots[spot], lines[0]));
    // While official advice shows, the day's action is that advice (scripts/alerts.js): not added again,
    // but its marker goes first, so a body cut short never shows a bare "Low risk".
    const mark = officialMark(spots[spot]);
    return { title: `${name(spot)} · ${dayWords(date)}`, body: (mark ? `${mark} · ` : '') + (from === null ? join(sentence(day.headline), sentence(day.action), what) : join(sentence(day.headline), what, sentence(day.action))),
      url: link(lines[0]), tag: `dipspot-${spot}-${date}-${day.level.replace(/ /g, '')}${noticeMoved(spots[spot], lines[0]) ? `-n${noticeTag(spots[spot])}` : ''}` };
  }
  // A list gives headlines only: an advised line starts with its marker and ends with the notice, and
  // advised lines come first, so the 600-character cut never leaves a bare level behind a notice.
  const marked = (p) => (officialMark(spots[p.spot]) ? 0 : 1);
  const body = [...lines].sort((a, b) => marked(a) - marked(b)).map((p) => join(
    (officialMark(spots[p.spot]) ? `${officialMark(spots[p.spot])} · ` : '') + `${name(p.spot)} · ${shortDay(p.date)}: ${sentence(p.day.headline)}`,
    noticeNews(spots[p.spot], p), officialWords(spots[p.spot]))).join('\n');
  return { title: `New forecasts for ${lines.length} of your dates`, body: body.length > 600 ? body.slice(0, 599) + '…' : body,
    url: link(lines[0]), tag: `dipspot-dates-${issued}` };
}

// The notice for a queued item ({key, dates: [{spot, date, from, notice?}]}), from this run's forecast:
// only the pairs still asked for, still in the forecast, and new, or whose step or official notice is still
// different from what it was; null when none is left.
export const dateFor = (alerts, siteUrl) => (record, item) => {
  const asked = new Set(datesOf(record).map((d) => pairKey(d.spot, d.date)));
  const lines = (item.dates ?? []).filter((p) => asked.has(pairKey(p.spot, p.date)))
    .map((p) => ({ ...p, day: dayOf(alerts, p.spot, p.date) }))
    .filter((p) => p.day && (p.from === null || alertStep(p.day.level) !== alertStep(p.from) || noticeMoved(alerts.spots[p.spot], p)))
    .sort((a, b) => a.date.localeCompare(b.date) || a.spot.localeCompare(b.spot));
  return lines.length ? datePayload(lines, alerts.spots, siteUrl, alerts.generated_at) : null;
};

