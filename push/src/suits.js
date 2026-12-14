// Days that suit you (README.md, "Days that suit you"): on a saved place's page, a browser with alerts on picks what
// suits it there (a spill risk at or below a level, the water at least so warm, which days of the week, mornings or
// evenings by the daylight) and gets a message when a coming day in the issued forecast matches. At most one message
// for each place in a UK day, and never twice about the same day.
//
// Like back to low risk (clears.js) it is hedged the way the page is:
// - it is sent only when the build says so (alerts.json `suit_alerts`, from the repository variable DIPCAST_PUSH_SUITS),
//   in the same build that offers it on the page and says it in the privacy notice;
// - never while official advice restricting swimming shows at the place (`official_restricts`);
// - the level is the page's own for that day (dates.js dayOf), at a place with a daily forecast only (`days`), and
//   only the plain risk levels count: "No monitored overflow found upstream" never matches "low risk";
// - the water figure is the page's own for that day (scripts/alerts.js `water`, the river estimates the page shows for
//   the days ahead): a day without one never matches a water choice;
// - its words are the page's (the day's headline and what to do) with the page's caveat. It says the day matches the
//   choices, never that the water is safe or clean, and never tells anyone to swim.
// Today is never a match: a message about today could come after the morning or the evening it names. Messages go
// only between 07:00 and 21:00 UK time, so a build in the night tells no one; the first build after 07:00 does.
// Who to tell is decided once a build, as every alert is. After a message the cron writes the record once, to keep the
// day it was sent (`last`) and the days it named (`told`): one write for one message.

import { check, isObject, officialMark } from './shared.js';
import { dayOf } from './dates.js';

export const MAX_SUITS = 10;          // places a browser may set this up for
export const LEVELS = ['low', 'moderate'];   // "at or below": a higher choice would be an alert for a raised day
export const WATER_C = [0, 8, 10, 12, 14, 16];   // 0: any temperature
export const DAYS = ['any', 'weekend', 'weekday'];
export const TIMES = ['any', 'morning', 'evening'];
// The daylight rules, on the forecast's sunrise and sunset for the place (Open-Meteo's, as the page shows them):
// a morning suits when the sun is up by 07:30, an evening when it sets at 18:00 or later.
export const MORNING_BY = '07:30';
export const EVENING_FROM = '18:00';
// The UK hours in which a message may go: [from, until).
export const SEND_FROM_H = 7, SEND_UNTIL_H = 21;
export const CAVEAT = 'A forecast, not a water test: check the signs at the water before you swim.';
const ORDER = { low: 0, moderate: 1, high: 2, 'very high': 3 };
const SPOT_ID = /^[A-Za-z0-9_-]{1,80}$/;
const ISO = /^\d{4}-\d{2}-\d{2}$/;

const londonHour = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hour: '2-digit', hourCycle: 'h23' });
// May a message go at time t (ms)?
export const sendingHours = (t) => { const h = Number(londonHour.format(t)); return h >= SEND_FROM_H && h < SEND_UNTIL_H; };

// What a page sends, checked: [{spot, max, min_c, days, time}], one each place. Only those fields are kept.
export function cleanSuits(list) {
  check(Array.isArray(list), 'suits must be an array');
  check(list.length <= MAX_SUITS, `at most ${MAX_SUITS} places with days that suit you`);
  const out = list.map((p) => {
    check(isObject(p) && typeof p.spot === 'string' && SPOT_ID.test(p.spot), 'bad spot id in suits');
    check(LEVELS.includes(p.max), 'max must be low risk or moderate risk');
    check(WATER_C.includes(p.min_c), `min_c must be one of ${WATER_C.join(', ')}`);
    check(DAYS.includes(p.days), 'days must be any, weekend or weekday');
    check(TIMES.includes(p.time), 'time must be any, morning or evening');
    return { spot: p.spot, max: p.max, min_c: p.min_c, days: p.days, time: p.time };
  });
  check(new Set(out.map((p) => p.spot)).size === out.length, 'the same place twice in suits');
  return out;
}

const sameChoice = (a, b) => a.max === b.max && a.min_c === b.min_c && a.days === b.days && a.time === b.time;
// A record's choices as stored, or [] (a record from before them, or one that never set any).
export const suitsOf = (record) => (Array.isArray(record?.suits)
  ? record.suits.filter((p) => isObject(p) && typeof p.spot === 'string' && LEVELS.includes(p.max) && WATER_C.includes(p.min_c)
    && DAYS.includes(p.days) && TIMES.includes(p.time))
    .map((p) => ({ ...p, told: Array.isArray(p.told) ? p.told.filter((d) => typeof d === 'string' && ISO.test(d)) : [] })) : []);

// The list a page sent, merged with what the record held: a place keeps the day it was last told about (so changing a
// choice cannot send a second message that day) and, while its choices are unchanged, the days already named.
export const withKept = (list, old) => list.map((p) => {
  const was = old.find((o) => o.spot === p.spot);
  return { ...p, ...(was?.last ? { last: was.last } : {}), ...(was && sameChoice(was, p) && was.told.length ? { told: was.told } : {}) };
});

// The key's metadata form, one string a place: "<spot> <max> <min_c> <days> <time> <last or -> <told,... or ->", so the
// cron finds who might match from the list of keys alone. A spot id and the levels have no space ('moderate' does not).
export const suitMeta = (p) => [p.spot, p.max, p.min_c, p.days, p.time, p.last || '-', p.told?.length ? p.told.join(',') : '-'].join(' ');
export function suitFromMeta(text) {
  const [spot, max, c, days, time, last, told] = String(text).split(' ');
  return { spot, max, min_c: Number(c), days, time, ...(last && last !== '-' ? { last } : {}), told: told && told !== '-' ? told.split(',') : [] };
}

const weekdayOf = (iso) => new Date(iso + 'T12:00:00Z').getUTCDay();   // 0 Sunday, 6 Saturday
export const isWeekend = (iso) => [0, 6].includes(weekdayOf(iso));

// The day's figures for a place, from alerts.json: its level and words (dates.js dayOf), its sunrise and sunset
// (`light`, [sunrise, sunset] in UK time), and the water figure (`water`: {pm, c: [...]}, the river estimate for days
// ahead). Null where the place or the day is not in this forecast.
export function dayFacts(alerts, id, date) {
  const spot = alerts?.spots?.[id];
  if (!isObject(spot) || !Array.isArray(spot.days) || !Array.isArray(alerts.dates)) return null;
  const j = alerts.dates.indexOf(date), d = j < 0 ? null : dayOf(alerts, id, date);
  if (!d) return null;
  const light = Array.isArray(spot.light) && Array.isArray(spot.light[j]) ? spot.light[j] : null;
  const c = isObject(spot.water) && Array.isArray(spot.water.c) && typeof spot.water.c[j] === 'number' ? spot.water.c[j] : null;
  return { ...d, sunrise: light?.[0] ?? null, sunset: light?.[1] ?? null, water_c: c, water_pm: c === null ? null : spot.water.pm ?? null };
}

// Does this day at this place match these choices? Today (the forecast's first day) never does.
export function dayMatches(alerts, pick, date) {
  if (alerts?.suit_alerts !== true || !Array.isArray(alerts.dates) || alerts.dates.indexOf(date) < 1) return false;
  const spot = alerts.spots?.[pick.spot];
  if (!isObject(spot) || spot.official_restricts === true) return false;
  const f = dayFacts(alerts, pick.spot, date);
  if (!f || ORDER[f.level] === undefined || ORDER[f.level] > ORDER[pick.max]) return false;
  if (pick.days === 'weekend' && !isWeekend(date)) return false;
  if (pick.days === 'weekday' && isWeekend(date)) return false;
  if (pick.time === 'morning' && !(typeof f.sunrise === 'string' && f.sunrise <= MORNING_BY)) return false;
  if (pick.time === 'evening' && !(typeof f.sunset === 'string' && f.sunset >= EVENING_FROM)) return false;
  if (pick.min_c > 0 && !(typeof f.water_c === 'number' && f.water_c >= pick.min_c)) return false;
  return true;
}

// The coming days that match a place's choices and that it has not been told about, in date order; [] when the place
// was already sent a message today (UK date), the one-a-day limit.
export function newMatches(alerts, pick, today) {
  if (pick.last === today || !Array.isArray(alerts?.dates)) return [];
  const told = new Set(pick.told ?? []);
  return alerts.dates.filter((date) => !told.has(date) && dayMatches(alerts, pick, date));
}

const dayWords = (iso) => new Date(iso + 'T12:00:00Z').toLocaleDateString('en-GB', { timeZone: 'UTC', weekday: 'long', day: 'numeric', month: 'long' });
const weekday = (iso) => new Date(iso + 'T12:00:00Z').toLocaleDateString('en-GB', { timeZone: 'UTC', weekday: 'long' });
const shortDay = (iso) => new Date(iso + 'T12:00:00Z').toLocaleDateString('en-GB', { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short' });
const sentence = (s) => (s && !/[.!?]$/.test(s) ? `${s}.` : s);
const andList = (ws) => (ws.length < 2 ? ws[0] : `${ws.slice(0, -1).join(', ')} and ${ws.at(-1)}`);

// The figures behind a match, as the page says them: the water as an estimate with its spread, and the daylight the
// choice was about (both times for "any time").
function factsSaid(f, pick) {
  const water = typeof f.water_c === 'number' ? `Water about ${f.water_c} °C${typeof f.water_pm === 'number' ? `, give or take ${f.water_pm} °C` : ''}.` : '';
  const light = pick.time === 'morning' ? (f.sunrise ? `Sunrise ${f.sunrise}.` : '') : pick.time === 'evening' ? (f.sunset ? `Sunset ${f.sunset}.` : '')
    : f.sunrise && f.sunset ? `Sunrise ${f.sunrise}, sunset ${f.sunset}.` : '';
  return [water, light].filter(Boolean).join(' ');
}

// One place: its name and the days, then each day's headline and figures, what to do for a single day, and the
// caveat. It opens the place's page on the first day. Several places: a line each, opening the Saved page.
export function suitPayload(lines, alerts, siteUrl) {
  const spots = alerts.spots, name = (id) => spots[id]?.name ?? id, mark = (id) => officialMark(spots[id]);
  if (lines.length === 1) {
    const [{ pick, dates }] = lines, id = pick.spot;
    const facts = dates.map((d) => ({ date: d, f: dayFacts(alerts, id, d) }));
    const days = facts.map(({ date, f }) => [`${dayWords(date)}: ${sentence(f.headline)}`, factsSaid(f, pick)].filter(Boolean).join(' '));
    const act = dates.length === 1 ? sentence(facts[0].f.action) : '';
    const said = [...days, act, CAVEAT].filter(Boolean).join(' ');
    return { title: `${name(id)}: ${andList(dates.map(weekday))} ${dates.length === 1 ? 'matches' : 'match'} your alert`,
      body: mark(id) ? `${mark(id)} · ${said}` : said, url: `${siteUrl}spot/${id}/#day=${dates[0]}`, tag: `dipspot-${id}-suits-${dates[0]}` };
  }
  const body = lines.map(({ pick, dates }) => (mark(pick.spot) ? `${mark(pick.spot)} · ` : '') + `${name(pick.spot)}: `
    + dates.map((d) => `${shortDay(d)}, ${dayFacts(alerts, pick.spot, d).headline}`).join('; ')).join('\n') + `\n${CAVEAT}`;
  return { title: `Days that match your alerts at ${lines.length} places`, body: body.length > 600 ? body.slice(0, 599) + '…' : body,
    url: `${siteUrl}saved/`, tag: `dipspot-suits-${alerts.generated_at}` };
}

// The message for a queued item ({key, suits: [{spot, dates}]}), from this run's forecast and the record as it is now:
// only places still set up, not told today, and only the days that still match and were not named before. Null when
// none is left. Returns the lines too, so the cron can write what it told.
export const suitFor = (alerts, siteUrl, today) => (record, { suits }) => {
  const picks = suitsOf(record);
  const lines = (suits ?? []).map((q) => {
    const pick = picks.find((p) => p.spot === q.spot);
    if (!pick) return null;
    const now = newMatches(alerts, pick, today), dates = (q.dates ?? []).filter((d) => now.includes(d));
    return dates.length ? { pick, dates } : null;
  }).filter(Boolean);
  return lines.length ? { ...suitPayload(lines, alerts, siteUrl), lines } : null;
};

// The record's choices once a message has gone: each place told keeps today as `last` and the days named, past days
// dropped.
export const afterTold = (picks, lines, today) => picks.map((p) => {
  const line = lines.find((l) => l.pick.spot === p.spot), told = (p.told ?? []).filter((d) => d >= today);
  return line ? { ...p, last: today, told: [...new Set([...told, ...line.dates])].sort() } : { ...p, told };
});
