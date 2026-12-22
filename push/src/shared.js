// What push (index.js) and email (email.js) share: the checks on what a page sends, and the rules
// for when an alert may go out. Whether a spot has just risen is decided once a run, in index.js,
// and both queues are filled from that one decision; at sending, both check the latest forecast
// with the same rank (HIGH) and the same expiry, so the two can never disagree.

import { concat } from './webpush.js';

const MAX_BODY = 8 * 1024;
export const MAX_SPOTS = 100;
const SPOT_ID = /^[A-Za-z0-9_-]{1,80}$/;
export const HIGH = 2;

export class Invalid extends Error {}
export const check = (ok, reason) => { if (!ok) throw new Invalid(reason); };
export const isObject = (v) => typeof v === 'object' && v !== null && !Array.isArray(v);
export const reply = (status, text, headers = {}) =>
  new Response(text, { status, headers: { 'Content-Type': 'text/plain; charset=utf-8', ...headers } });

// Reads at most max bytes, so an oversized body is refused without buffering it.
export async function readText(request, max = MAX_BODY) {
  check(!(Number(request.headers.get('Content-Length')) > max), 'Body too large');
  const chunks = [];
  let size = 0;
  const reader = request.body?.getReader();
  while (reader) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > max) { await reader.cancel(); throw new Invalid('Body too large'); }
    chunks.push(value);
  }
  return new TextDecoder().decode(concat(...chunks));
}
export async function readJson(request) {
  const text = await readText(request);
  try { return JSON.parse(text); } catch { throw new Invalid('Body is not JSON'); }
}

// Reviewed official advice at a spot, as a message says it, in scripts/alerts.js's words: alerts.json
// `official` (eatoday.js eaTodayBrief) becomes "Official: EA advice against bathing (harmful algae) ·
// since 19 Jun · checked 26 Oct. Follow it first; the level is SwimSignal's sewage forecast only." For
// the texts that do not carry `action` (which already says it): the weekly note, a list of dates, a
// combined push and the email. '' when the spot has none, and in an alerts.json from before the field.
// Words only: it never decides who is told or when, except through noticeKey below, for alerts for a date.
const officialBrief = (spot) => (isObject(spot) && typeof spot.official === 'string' ? spot.official : '');
// The notice itself, to tell when it changes (dates.js): the brief without its check, so a daily re-check
// or a check going stale is not news, while a notice appearing, lifting or changing is. '' without one.
export const noticeKey = (spot) => officialBrief(spot).split(' · ').filter((p) => !/^(checked|not re-checked since) /.test(p)).join(' · ');
// Standing local advice (alerts.json `local_advice`: "Local advice: Oxford City Council advises against swimming here"),
// said where there is no official notice. Never news, so it is not in noticeKey.
const localBrief = (spot) => (isObject(spot) && typeof spot.local_advice === 'string' ? spot.local_advice : '');
export const officialWords = (spot) => (!officialBrief(spot) && localBrief(spot)
  ? `${localBrief(spot)}. Follow it first; the level is SwimSignal's sewage forecast only.` : officialBrief(spot)
  ? `Official: ${officialBrief(spot)}. ${spot.official_restricts === true ? 'Follow it first' : 'Read the official notice first'}; the level is SwimSignal's sewage forecast only.` : '');   // alerts.json official_restricts (scripts/alerts.js)
// The short marker that goes in front of an advised spot's name wherever a text may be cut short, so a
// cut never leaves a bare level: "Official notice shown", or, when eaTodayBrief says the check is old or
// failed (stale, unverified, gone, changed), "Official notice, not re-checked since 19 Oct". '' without.
export function officialMark(spot) {
  const brief = officialBrief(spot), old = /not re-checked since ([^·]+?)\s*(?:·|$)/.exec(brief);
  return !brief ? (localBrief(spot) ? 'Advised against or not permitted' : '') : old ? `Official notice, not re-checked since ${old[1]}` : 'Official notice shown';
}

export function cleanSpots(spots) {
  check(Array.isArray(spots), 'spots must be an array');
  check(spots.length <= MAX_SPOTS, `at most ${MAX_SPOTS} spots`);
  check(spots.every((s) => typeof s === 'string' && SPOT_ID.test(s)), 'bad spot id');
  check(new Set(spots).size === spots.length, 'duplicate spot id');
  return spots;
}

export const MAX_FORECAST_AGE = 8 * 3600e3; // same freshness limit as the site's warning
const londonDate = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit' });
const londonOffset = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', timeZoneName: 'shortOffset' });

export function forecastExpiry(issued) {
  const at = Date.parse(issued);
  if (!Number.isFinite(at)) return NaN;
  const parts = Object.fromEntries(londonDate.formatToParts(at).map(p => [p.type, p.value]));
  const midnight = Date.UTC(+parts.year, +parts.month - 1, +parts.day + 1);
  // At 00:00 UTC the offset still matches the approaching local midnight on both DST changes.
  const offset = londonOffset.formatToParts(midnight).find(p => p.type === 'timeZoneName').value === 'GMT+1' ? 3600e3 : 0;
  return Math.min(at + MAX_FORECAST_AGE, midnight - offset);
}

export async function listKeys(kv, prefix) {
  const keys = [];
  let cursor;
  do {
    const page = await kv.list({ prefix, cursor });
    keys.push(...page.keys);
    cursor = page.list_complete ? undefined : page.cursor;
  } while (cursor);
  return keys;
}

export function retryAfter(value, at) {
  if (!value) return 0;
  const seconds = Number(value);
  const time = Number.isFinite(seconds) ? at + Math.max(0, seconds) * 1000 : Date.parse(value);
  return Number.isFinite(time) ? time : 0;
}

// A queued alert's next try: 2, 4, then 8 minutes after this one, or later if the service asked.
export const MAX_ATTEMPTS = 4;
// A service's Retry-After longer than this gives that alert up: while anything is queued, no new
// rise is looked for, so one slow recipient must not hold everyone else's next alert.
export const MAX_RETRY_WAIT = 3600e3;
export const nextAttempt = (attempt, at, after = 0) => Math.max(at + 120000 * 2 ** (attempt - 1), after);
