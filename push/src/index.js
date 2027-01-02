// SwimSignal push alerts. The site's pages subscribe here; every 2 minutes the cron
// compares the site's alerts.json with the last run and pushes to people whose saved
// spots have just become high, or where official advice has just appeared (newAdvice, once the build
// turns it on). On Thursday evenings, runs with no alert to send also send the weekly note to those who
// asked for it (weekly.js).

import { importEcdhPublic, sendPush, unb64url, vapidSigner } from './webpush.js';
import {
  HIGH, Invalid, MAX_ATTEMPTS, MAX_RETRY_WAIT, check, cleanSpots, forecastExpiry, isObject, listKeys, nextAttempt, noticeKey, officialMark, readJson,
  reply, retryAfter,
} from './shared.js';
import { overSignupLimit } from './limit.js';
import { drainEmails, emailOn, handleEmail, queueEmails } from './email.js';
import { runWeekly } from './weekly.js';
import { addDays, cleanDates, dateFor, dateNews, datesOf, dayLevels, eveningOf, londonToday, noticeTag, noticesOf, pairKey } from './dates.js';
import { DISPATCH_CRON, runDispatch } from './dispatch.js';
import { cleanClears, clearFor, clearedNow, clearsOf, withUntil } from './clears.js';
import { cleanWatch, runWatch, watchMeta, watchOf } from './watch.js';
import { afterTold, cleanSuits, newMatches, sendingHours, suitFor, suitFromMeta, suitMeta, suitsOf, withKept } from './suits.js';

export { forecastExpiry };

// At most one alert a spot in 20 hours: the site is rebuilt several times a day, and a spot near
// the line can cross it, drop back and cross again, which would alert people each time. Official
// advice appearing has its own 20 hours (state `advised`), so a rise this morning cannot hide a notice
// this afternoon, and a notice that comes, goes and comes back alerts once.
// One exception: a spot told of as high in those hours, and now very high, is told of once more (Ethan, 25 December
// 2026), in a build that says so on its pages (alerts.json `worse_alerts`). `told` holds the level each alert was for,
// and the 20 hours start again from the second one, so a level that goes back and forth adds nothing.
const QUIET_MS = 20 * 3600 * 1000;
const CONCURRENCY = 6; // Workers allow six open connections per invocation.
// The browsers' push services. Accepting any https URL would let anyone make the Worker
// POST to a host of their choosing.
const PUSH_HOSTS = ['fcm.googleapis.com', 'updates.push.services.mozilla.com', 'web.push.apple.com'];
const PUSH_SUFFIXES = ['.push.apple.com', '.notify.windows.com'];
// Records whose dates have passed, rewritten without them in one run (dates.js): two KV operations
// each, and at most one write a record a day, since a run that finds news looks at every record.
const TIDY_PER_RUN = 20;

// Two schedules (wrangler.toml): every 2 minutes the alerts, and every 30 the site's build is asked
// for (dispatch.js). Each event names the cron that fired it; at :00 and :30 both fire, separately.
export default {
  fetch: (request, env) => handleRequest(request, env),
  scheduled: (controller, env) => scheduled(controller, env),
};

export async function scheduled(controller, env, deps = {}) {
  if (controller?.cron === DISPATCH_CRON) return runDispatch(env, deps);
  return runCron(env, deps);
}

// ---- HTTP ----

const ROUTES = new Map([['/subscribe', subscribe], ['/unsubscribe', unsubscribe]]);

export async function handleRequest(request, env, { now = Date.now } = {}) {
  const path = new URL(request.url).pathname;
  if (path.startsWith('/email/')) return handleEmail(request, env);   // email.js: off until set up
  const route = ROUTES.get(path);
  if (!route) return reply(404, 'Not found');
  if (request.method !== 'POST' && request.method !== 'OPTIONS') return reply(405, 'Method not allowed', { Allow: 'POST, OPTIONS' });
  // Browsers always send Origin on these requests, so a missing one is not the site either.
  if (request.headers.get('Origin') !== env.ALLOWED_ORIGIN) return reply(403, 'Origin not allowed');
  const cors = { 'Access-Control-Allow-Origin': env.ALLOWED_ORIGIN, Vary: 'Origin' };
  if (request.method === 'OPTIONS') {
    return new Response(null, { status: 204, headers: {
      ...cors,
      'Access-Control-Allow-Methods': 'POST',
      'Access-Control-Allow-Headers': 'Content-Type',
      'Access-Control-Max-Age': '86400',
    } });
  }
  try {
    const refused = await route(await readJson(request), env, { now, request });
    if (refused === 'over-limit') return reply(429, 'Too many changes today. Try again tomorrow.', cors);
    return new Response(null, { status: 204, headers: cors });
  } catch (err) {
    if (err instanceof Invalid) return reply(400, err.message, cors);
    throw err;
  }
}

function checkEndpoint(endpoint) {
  check(typeof endpoint === 'string' && endpoint.length < 1024, 'endpoint must be a string under 1024 characters');
  let url;
  try { url = new URL(endpoint); } catch { throw new Invalid('endpoint is not a URL'); }
  check(url.protocol === 'https:', 'endpoint must be https');
  return endpoint;
}

export function isPushService(endpoint) {
  let url;
  try { url = new URL(endpoint); } catch { return false; }
  const host = url.hostname;
  return url.protocol === 'https:' && url.port === '' && !url.username && !url.password
    && (PUSH_HOSTS.includes(host) || PUSH_SUFFIXES.some((suffix) => host.endsWith(suffix)));
}

function decodeKey(value, name, bytes, maxChars) {
  check(typeof value === 'string' && value.length <= maxChars, `${name} has the wrong length`);
  let raw;
  try { raw = unb64url(value); } catch { throw new Invalid(`${name} is not base64url`); }
  check(raw.length === bytes, `${name} must decode to ${bytes} bytes`);
  return raw;
}

// Keeps only the fields push needs, so nothing else a client sends is ever stored.
async function cleanSubscription(sub) {
  check(isObject(sub), 'subscription missing');
  const endpoint = checkEndpoint(sub.endpoint);
  check(isPushService(endpoint), 'unsupported push service');
  const { expirationTime = null, keys } = sub;
  check(expirationTime === null || Number.isFinite(expirationTime), 'expirationTime must be a number or null');
  check(isObject(keys), 'subscription keys missing');
  const p256dh = decodeKey(keys.p256dh, 'p256dh', 65, 90);
  check(p256dh[0] === 4, 'p256dh must be an uncompressed P-256 point');
  // Catches points that are not on the curve now, rather than failing at every alert.
  try { await importEcdhPublic(p256dh); } catch { throw new Invalid('p256dh is not a P-256 point'); }
  decodeKey(keys.auth, 'auth', 16, 24);
  const strip = (s) => s.replace(/=+$/, '');
  return { endpoint, expirationTime, keys: { p256dh: strip(keys.p256dh), auth: strip(keys.auth) } };
}

export async function subKey(endpoint) {
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(endpoint)));
  return 'sub:' + Array.from(hash, (b) => b.toString(16).padStart(2, '0')).join('');
}

// The app (the Saved page) sends the saved spots and the weekly note, and never dates; the
// organisers' page sends dates alone ("Alerts for a date", dates.js). What a request leaves out is
// kept from the record: the app does not know the dates, and the organisers' page does not know the
// saved spots. A request with spots and no weekly turns the note off, as it always has. A spot's page
// sends the spots to hear about when they are back to low risk alone ("Back to low risk", clears.js),
// kept the same way, and a saved place's page the choices for days that suit you alone ("Days that suit you",
// suits.js). The Saved page sends `watch` ("Watch my swims", watch.js), with the saved spots or alone.
async function subscribe(data, env, { now, request }) {
  check(isObject(data), 'body must be a JSON object');
  const subscription = await cleanSubscription(data.subscription);
  check(data.spots !== undefined || data.dates !== undefined || data.clears !== undefined || data.suits !== undefined || data.watch !== undefined, 'spots must be an array');
  const spots = data.spots === undefined ? undefined : cleanSpots(data.spots);
  // The weekly note (weekly.js): off unless the page says true. Kept only when on.
  check(data.weekly === undefined || typeof data.weekly === 'boolean', 'weekly must be true or false');
  const today = londonToday(now());
  const dates = data.dates === undefined ? undefined : cleanDates(data.dates, today);
  const asked = data.clears === undefined ? undefined : cleanClears(data.clears);
  const suits = data.suits === undefined ? undefined : cleanSuits(data.suits);
  const watch = data.watch === undefined ? undefined : cleanWatch(data.watch);   // Watch my swims (watch.js); null turns it off
  const key = await subKey(subscription.endpoint);
  // Counted only once the request is known to be well formed, and before anything is written to KV.
  if (await overSignupLimit(request, env, now())) return 'over-limit';
  const old = await env.PUSH.get(key, 'json');   // what the request leaves out is kept, and a spot already asked about keeps the day it lapses
  const record = {
    subscription,
    spots: spots ?? (Array.isArray(old?.spots) ? old.spots : []),
    weekly: data.weekly !== undefined ? data.weekly : spots === undefined && old?.weekly === true,
    dates: (dates ?? datesOf(old)).filter((d) => d.date >= today),
    clears: (asked ? withUntil(asked, clearsOf(old), today) : clearsOf(old)).filter((c) => c.until >= today),
    suits: suits ? withKept(suits, suitsOf(old)) : suitsOf(old),
    watch: watch === undefined ? watchOf(old) : watch,
  };
  if (isEmpty(record)) { await env.PUSH.delete(key); return; }
  await putRecord(env, key, record, now);
}

// A record, with its spots, the note's w: 1 and its dates also in the key's metadata (at most 1024
// bytes), so the cron finds who to alert from a list of keys alone instead of reading every
// record. Too many for the metadata, and the cron reads the record. Fields that are off are left
// out, so a record that never asked for the note or a date is as it was before them.
async function putRecord(env, key, { subscription, spots, weekly, dates, clears = [], suits = [], watch = null }, now) {
  const metadata = { s: spots, ...(weekly ? { w: 1 } : {}), ...(dates.length ? { d: dates.map((d) => pairKey(d.spot, d.date)) } : {}),
    ...(clears.length ? { c: clears.map((c) => pairKey(c.spot, c.until)) } : {}),   // each spot to hear about, with the day it lapses
    ...(suits.length ? { m: suits.map(suitMeta) } : {}),   // each place's choices for days that suit you (suits.js)
    ...(watch ? { v: watchMeta(watch) } : {}) };
  const meta = JSON.stringify(metadata).length <= 1024 ? { metadata } : {};
  await env.PUSH.put(key, JSON.stringify({ subscription, spots, ...(weekly ? { weekly: true } : {}), ...(dates.length ? { dates } : {}),
    ...(clears.length ? { clears } : {}), ...(suits.length ? { suits } : {}), ...(watch ? { watch } : {}), updated: new Date(now()).toISOString() }), meta);
}
// A record with nothing left to alert about is deleted rather than kept.
const isEmpty = ({ spots = [], dates = [], clears = [], suits = [], watch = null }) => !spots.length && !dates.length && !clears.length && !suits.length && !watch?.beaches.length;
// The parts of a stored record putRecord writes back, for a rewrite that changes one of them.
const partsOf = (record) => ({ subscription: record.subscription, spots: Array.isArray(record.spots) ? record.spots : [], weekly: record.weekly === true,
  dates: datesOf(record), clears: clearsOf(record), suits: suitsOf(record), watch: watchOf(record) });

async function unsubscribe(data, env) {
  check(isObject(data), 'body must be a JSON object');
  // Never limited, so alerts can always be turned off. Deletes only a record that exists: a read costs far less
  // of the free plan's allowance than a delete, so made-up addresses cannot use up the day's deletes.
  const key = await subKey(checkEndpoint(data.endpoint));
  if (await env.PUSH.get(key) !== null) await env.PUSH.delete(key);
}

// ---- Cron ----
// Every 2 minutes. A run reads alerts.json, then either sends the next batch of queued alerts,
// each checked against that forecast, or, with nothing queued, queues one alert for each
// subscriber of the spots that have just turned high. On the free plan a run gets 50 outgoing
// requests and 10 ms of CPU, and one notification took about 0.3 ms of CPU in Node, so a run
// sends at most SENDS_PER_RUN (15, or the env's; raise it on the Paid plan): about 450 an hour. KV can take a minute to show a write everywhere, and a
// repeat of a batch is silent (a notification with the same tag replaces the last one).
const SENDS_PER_RUN = 15;

// Logs name a subscription by part of its key hash. Its endpoint is enough, with the VAPID key, to
// push to that browser, so it is cut out of any message logged: a push service's reason for
// refusing (a VAPID key mismatch, say) is kept, since without it a failure cannot be diagnosed.
export function redact(text, endpoint) {
  let out = String(text ?? '');
  const parts = [endpoint];
  try { const u = new URL(endpoint); parts.push(u.pathname + u.search, ...u.pathname.split('/'), ...u.searchParams.values()); } catch { /* not a URL */ }
  for (const part of parts.filter((x) => typeof x === 'string' && x.length >= 8).sort((a, b) => b.length - a.length)) out = out.split(part).join('<endpoint>');
  return out.replace(/\s+/g, ' ').trim().slice(0, 200);   // after cutting, so a cut cannot leave half an endpoint
}

// Email alerts (email.js), when set up, ride on the same run: the spots that rose are found once,
// below, and queued for push and email together; then email sends its own next batch, checked
// against the same alerts.json. Its queue is separate because it drains more slowly (the email
// service's daily allowance), and a slow email queue must not hold back the next push alerts.
export async function runCron(env, { fetch = globalThis.fetch, log = console.log, now = Date.now } = {}) {
  const seen = {};
  const result = await runPush(env, { fetch, log, now }, seen);
  // Not in the run that queued them: the queue was just written, and KV allows one write a second to a key.
  if (seen.alerts && emailOn(env) && !seen.emailsQueued) Object.assign(result, await drainEmails(env, seen.alerts, seen.expires, { fetch, log, now }));
  return result;
}

async function runPush(env, { fetch, log, now }, seen) {
  const authorize = vapidSigner(env); // fails on bad config every run, not only when a spot rises
  const configured = Number(env.SENDS_PER_RUN);
  const perRun = Number.isSafeInteger(configured) && configured > 0 ? configured : SENDS_PER_RUN;
  const tally = { sent: 0, removed: 0, failed: 0 };
  const queued = await env.PUSH.get('queue', 'json');
  const t = now();
  // Revalidate even while draining: a queued warning must not outlive a newer lower forecast.
  const res = await fetch(`${env.SITE_URL}data/alerts.json?t=${Math.floor(t / 60000)}`, { signal: AbortSignal.timeout(15000) });
  if (!res.ok) throw new Error(`alerts.json: HTTP ${res.status}`);
  const alerts = await res.json();
  if (typeof alerts?.generated_at !== 'string' || !isObject(alerts.spots)) throw new Error('alerts.json: unexpected shape');
  const issued = Date.parse(alerts.generated_at), expires = forecastExpiry(alerts.generated_at);
  if (!Number.isFinite(issued) || issued > t + 5 * 60e3) throw new Error('alerts.json: invalid or future issue time');
  Object.assign(seen, { alerts, expires });
  if (queued?.items?.length) {
    const state = await env.PUSH.get('state', 'json');
    const checkpointAt = Date.parse(queued.state?.generated_at);
    if (issued < checkpointAt || issued < Date.parse(state?.generated_at)) throw new Error('alerts.json: issue time moved backwards');
    if (queued.state && (!state || Date.parse(state.generated_at) < checkpointAt)) {
      await env.PUSH.put('state', JSON.stringify(queued.state));
    }
    // An expired forecast (8 hours old, or past UK midnight, when "today" in its wording has
    // passed) pauses the queue rather than ending it: every alert is checked against the forecast
    // of the run that sends it, so the next fresh forecast decides what still goes out, in its words.
    if (expires <= t) {
      log(`cron: forecast expired; ${queued.items.length} alerts wait for the next one`);
      return { risen: [], ...tally, queued: queued.items.length };
    }
    return drain(env, queued, perRun, authorize, tally, { fetch, log, now, alerts, expires });
  }
  if (expires <= t) {
    log('cron: forecast expired; nothing compared or sent');
    return { risen: [], ...tally, queued: 0 };
  }
  // A run whose alerts send and queue nothing: its sends go to Watch my swims, or on a Thursday evening to the weekly note.
  const quiet = async (result) => {
    // Watch my swims (watch.js) comes before the weekly note, and only one of them sends in a run.
    const watch = await runWatch(env, alerts, { log, now, perRun, readWatch: async () => {
      const got = await fetch(`${env.SITE_URL}data/watch.json?t=${Math.floor(t / 60000)}`, { signal: AbortSignal.timeout(15000) });
      if (!got.ok) throw new Error(`watch.json: HTTP ${got.status}`);
      return got.json();
    }, deliver: (batch, messageFor, counts) => send(env, batch, authorize, counts, { fetch, log, now, alerts, expires, messageFor }) });
    if (watch) return { ...result, watch };
    const weekly = await runWeekly(env, alerts, { log, now, perRun,
      deliver: (batch, messageFor, counts) => send(env, batch, authorize, counts, { fetch, log, now, alerts, expires, messageFor }) });
    return weekly ? { ...result, weekly } : result;
  };

  const prev = await env.PUSH.get('state', 'json');
  if (issued < Date.parse(prev?.generated_at)) throw new Error('alerts.json: issue time moved backwards');
  if (prev?.generated_at === alerts.generated_at) {
    log(`cron: alerts.json unchanged (${alerts.generated_at})`);
    return quiet({ risen: [], ...tally, queued: 0 });
  }
  // A build whose forecast failed at a spot gives it no level (rank -1). That is not a fall: the level it last had is
  // kept, or a spot that stayed high would count as rising, and be alerted, when its forecast came back. Nor is a lower
  // level a fall where rain data is missing for today or tomorrow (at_least).
  const ranks = {};
  for (const [id, spot] of Object.entries(alerts.spots)) {
    const last = prev?.ranks?.[id] ?? -1, rank = Number.isInteger(spot?.rank) ? spot.rank : -1;
    ranks[id] = rank < 0 || spot.at_least === true ? Math.max(rank, last) : rank;
  }

  const alerted = Object.fromEntries(Object.entries(prev?.alerted ?? {}).filter(([, at]) => t - Date.parse(at) < QUIET_MS));
  const told = Object.fromEntries(Object.entries(prev?.told ?? {}).filter(([id]) => alerted[id]));
  const adviceAt = Object.fromEntries(Object.entries(prev?.advised ?? {}).filter(([, at]) => t - Date.parse(at) < QUIET_MS));
  // Each spot's official notice, and, for alerts for a date (dates.js), whether this build is the evening check: the
  // first from 18:00 UK time. A state from before `checked` only records it.
  const notices = noticesOf(alerts), checked = eveningOf(issued);
  const evening = typeof prev?.checked === 'string' && checked > prev.checked;
  const news = prev ? dateNews(alerts, prev.days, prev.notices, { evening, soon: addDays(londonToday(t), 1) }) : null;
  // The level held for each spot and day: the one last told (dates.js).
  const days = dayLevels(alerts, prev?.days, news);
  let risen = [], advised = [], items = [], tidy = [];
  if (!prev) {
    // A first run has nothing to compare with; alerting now would alert everyone.
    log(`cron: first run, saved ranks for ${Object.keys(ranks).length} spots, sent nothing`);
  } else {
    // Reaching high, or very high from high: a water rated poor is never below high, so that step is its only rise.
    const up = Object.keys(ranks).filter((id) => ranks[id] >= HIGH && ranks[id] > (prev.ranks?.[id] ?? -1));
    // Told of as high in the last 20 hours and very high now. An alert from before `told` was kept counts as told in full.
    const worse = alerts.worse_alerts === true ? up.filter((id) => alerted[id] && told[id] === HIGH && ranks[id] > HIGH) : [];
    risen = up.filter((id) => !alerted[id] || worse.includes(id));
    for (const id of risen) { alerted[id] = new Date(t).toISOString(); told[id] = ranks[id]; }
    // Official advice that has just appeared at a spot that did not rise: its own alert. A spot that rose
    // with it has one alert already, which leads with the notice's marker and gives the notice as what to do.
    const fresh = alerts.advice_alerts === true ? newAdvice(alerts, prev.notices) : [];
    advised = fresh.filter((id) => !risen.includes(id) && !adviceAt[id]);
    for (const id of fresh) if (risen.includes(id) || advised.includes(id)) adviceAt[id] = new Date(t).toISOString();
    const advice = Object.fromEntries(advised.map((id) => [id, noticeKey(alerts.spots[id])]));
    // Back to low risk (clears.js): the spots at low risk in this build, for whoever asked to hear of one. Empty
    // unless the build turned the alert on, so nothing more is read until then.
    const cleared = clearedNow(alerts);
    // Days that suit you (suits.js): looked for at every build the alert is on, between 07:00 and 21:00 UK time.
    const suiting = alerts.suit_alerts === true && sendingHours(t);
    if (risen.length || advised.length || news.size || cleared.size || suiting) ({ items, tidy } = await queueFor(env, alerts, new Set(risen), news, londonToday(t), tally, log, advice, cleared, suiting, new Set(worse)));
    // Before the state below, like the push queue: if the state is not written, the rise is found
    // again next run, and queueEmails merges it with what is already queued for each address.
    if (risen.length && emailOn(env)) seen.emailsQueued = await queueEmails(env, alerts, new Set(risen), new Set(worse));
    const dated = items.filter((x) => x.dates).length, lows = items.filter((x) => x.clears).length, suited = items.filter((x) => x.suits).length;
    log(`cron: ${alerts.generated_at}: ${risen.length} spots rose to high${worse.length ? ` (${worse.length} from high to very high within 20 hours)` : ''}${advised.length ? `, ${advised.length} with new official advice` : ''}, ${items.length - dated - lows - suited} alerts to send${dated ? `, ${dated} date notices` : ''}${lows ? `, ${lows} back to low risk` : ''}${suited ? `, ${suited} days that suit` : ''}${seen.emailsQueued ? `, ${seen.emailsQueued} emails queued` : ''}`);
  }
  const state = { generated_at: alerts.generated_at, ranks, ...(Object.keys(alerted).length ? { alerted } : {}), ...(Object.keys(told).length ? { told } : {}), ...(Object.keys(adviceAt).length ? { advised: adviceAt } : {}),
    ...(Object.keys(days).length ? { days, checked } : {}), ...(notices ? { notices } : {}) };
  // Persist the complete queue BEFORE advancing the comparison state. If this write fails,
  // the previous ranks remain and the next run can discover the rise again. Sending begins
  // next run: putting and then checkpointing the same KV key within a second is rate-limited.
  if (items.length) await env.PUSH.put('queue', JSON.stringify({ items, state }));
  await env.PUSH.put('state', JSON.stringify(state));
  if (tidy.length) await forgetPast(env, tidy, t, log);
  const found = { risen, ...(advised.length ? { advised } : {}) };
  if (!items.length) return quiet({ ...found, ...tally, queued: 0 });
  return { ...found, ...tally, queued: items.length };
}

// The spots whose official notice (alerts.json `official`, compared as shared.js noticeKey, as alerts for a
// date compare it) is new since the last build, or has changed to another: appeared, not lifted. A notice
// lifting sends no saved-spot alert: these alerts are warnings (a spot falling back from high sends none
// either), and "no longer shown" would read as an all-clear, which neither SwimSignal's level nor a
// lifted notice is. The page shows the change. (One message does say a spot is back to low risk, to whoever asked
// for it from that spot's page, hedged as clears.js says; saved-spot alerts still send none.) notices: the last build's noticesOf; none in a state
// from before notices, which compares nothing, so the first build after deploying records only.
export function newAdvice(alerts, notices) {
  if (!isObject(notices)) return [];
  return Object.keys(alerts.spots).filter((id) => { const k = noticeKey(alerts.spots[id]); return k !== '' && k !== (notices[id] ?? ''); });
}

// One alert per subscriber of a risen or newly advised spot, [{key, spots, advice?, worse?}] (advice: the newly
// advised spots' noticeKey, which must still show when it is sent; worse: the spots told of a second time, now very
// high, each with this forecast's issue time), and one notice per subscriber with a
// date that is news (dates.js), [{key, dates: [{spot, date, from, notice?}]}]. The spots and dates come
// from each key's metadata; a record without them (too many to fit) is read. Also the records that
// still hold a date before today, to forget it (tidy), at most TIDY_PER_RUN a run.
async function queueFor(env, alerts, risen, news, today, tally, log, advice = {}, cleared = new Set(), suiting = false, worse = new Set()) {
  const items = [], tidy = [];
  for (const { name: key, metadata } of await listKeys(env.PUSH, 'sub:')) {
    let spots = metadata?.s, dates = (Array.isArray(metadata?.d) ? metadata.d : []).map((p) => { const [spot, date] = String(p).split(' '); return { spot, date }; });
    let clears = (Array.isArray(metadata?.c) ? metadata.c : []).map((p) => { const [spot, until] = String(p).split(' '); return { spot, until }; });
    let suits = (Array.isArray(metadata?.m) ? metadata.m : []).map(suitFromMeta);
    let inFull = null;
    if (!Array.isArray(spots)) {
      const record = inFull = await env.PUSH.get(key, 'json').catch(() => null);
      if (record && !isPushService(record.subscription?.endpoint)) {
        await env.PUSH.delete(key); // stored before its host was dropped from the list
        tally.removed++;
        log(`push ${key.slice(4, 16)}: removed, push service not allowed`);
        continue;
      }
      spots = record?.spots ?? [];
      dates = datesOf(record);
      clears = clearsOf(record);
      suits = suitsOf(record);
    }
    // A browser with Watch my swims on hears of a rise and of new advice from watch.js, so not twice.
    const watched = alerts.watch_alerts === true && (metadata?.v !== undefined || inFull?.watch !== undefined);
    const hits = watched ? [] : spots.filter((id) => risen.has(id) || id in advice), adv = hits.filter((id) => id in advice), again = hits.filter((id) => worse.has(id));
    if (hits.length) items.push({ key, spots: Object.fromEntries(hits.map(id => [id, alerts.spots[id]])),
      ...(adv.length ? { advice: Object.fromEntries(adv.map((id) => [id, advice[id]])) } : {}),
      ...(again.length ? { worse: Object.fromEntries(again.map((id) => [id, alerts.generated_at])) } : {}) });
    const told = dates.filter((d) => news.has(pairKey(d.spot, d.date))).map((d) => ({ ...d, ...news.get(pairKey(d.spot, d.date)) }));
    if (told.length) items.push({ key, dates: told });
    // One message for the spots this subscriber asked to hear about that are at low risk now (clears.js).
    const low = clears.filter((c) => c.until >= today && cleared.has(c.spot)).map((c) => c.spot);
    if (low.length) items.push({ key, clears: low });
    // One message for the places whose choices a coming day newly matches, each not yet told today (suits.js).
    const fits = suiting ? suits.map((p) => ({ spot: p.spot, dates: newMatches(alerts, p, today) })).filter((x) => x.dates.length) : [];
    if (fits.length) items.push({ key, suits: fits });
    if (tidy.length < TIDY_PER_RUN && (dates.some((d) => d.date < today) || clears.some((c) => c.until < today))) tidy.push(key);
  }
  return { items, tidy };
}

// Rewrites each record without its dates before today, or deletes it if nothing is left. After
// `state`, and on its own: a failure here is logged and tried again at the next build with news.
async function forgetPast(env, keys, t, log) {
  const today = londonToday(t);
  for (const key of keys) {
    try {
      const record = await env.PUSH.get(key, 'json');
      if (!record) continue;
      const parts = partsOf(record);
      parts.dates = parts.dates.filter((d) => d.date >= today);
      parts.clears = parts.clears.filter((c) => c.until >= today);   // a request to hear of low risk that lapsed unanswered
      if (isEmpty(parts)) await env.PUSH.delete(key);
      else await putRecord(env, key, parts, () => t);
    } catch (err) { log(`push ${key.slice(4, 16)}: dates not tidied: ${err?.message}`); }
  }
  log(`dates: forgot past dates in ${keys.length} records`);
}

// Sends the first perRun alerts and keeps the rest in 'queue' for the next runs.
async function drain(env, queued, perRun, authorize, tally, { fetch, log, now, alerts, expires }) {
  const batch = [], rest = [], at = now(), writers = new Set();
  // An item that rewrites its record after sending (clears, suits) waits for the next run if another such item for the
  // same record is in this batch: KV takes one write a second to a key, and the second write would read a stale record.
  for (const item of queued.items) {
    const writes = item.clears || item.suits;
    if ((item.next_attempt ?? 0) <= at && batch.length < perRun && !(writes && writers.has(item.key))) { batch.push(item); if (writes) writers.add(item.key); }
    else rest.push(item);
  }
  const alert = alertFor(alerts, env.SITE_URL), date = dateFor(alerts, env.SITE_URL), low = clearFor(alerts, env.SITE_URL, londonToday(at));
  const suit = suitFor(alerts, env.SITE_URL, londonToday(at));
  const messageFor = (record, item) => (item.suits ? suit(record, item) : item.clears ? low(record, item) : item.dates ? date(record, item) : alert(record, item));
  const kept = await send(env, batch, authorize, tally, { fetch, log, now, alerts, expires, messageFor });
  rest.push(...kept); // retries do not block recipients who have not had an attempt yet
  if (rest.length) await env.PUSH.put('queue', JSON.stringify({ ...queued, items: rest }));
  else await env.PUSH.delete('queue');
  log(`cron: sent ${tally.sent}, removed ${tally.removed}, failed ${tally.failed}; ${rest.length} still queued`);
  return { risen: [], ...tally, queued: rest.length };
}

// An alert for a queued item, from this run's forecast: only the spots still saved and still high, or
// still showing the notice that was new when it was queued (a notice lifted before sending says nothing). A spot
// told of a second time must still be very high: back at high, its first alert already said so.
const alertFor = (alerts, siteUrl) => (record, { spots, advice = {}, worse = {} }) => {
  const still = (id) => alerts.spots[id]?.rank >= (id in worse ? HIGH + 1 : HIGH) || (typeof advice[id] === 'string' && noticeKey(alerts.spots[id]) === advice[id]);
  const ids = Object.keys(spots ?? {}).filter(id => record.spots?.includes(id) && still(id));
  return ids.length ? alertPayload(ids, alerts.spots, siteUrl, new Set(ids.filter((id) => typeof advice[id] === 'string')),
    Object.fromEntries(ids.filter((id) => id in worse).map((id) => [id, worse[id]]))) : null;
};

// Returns the alerts to keep in the queue: retries, and any the forecast expired under. messageFor
// makes each one's title, body, link and tag from the record, or null when there is nothing to say
// any more: an alert (alertFor) or the weekly note (weekly.js).
async function send(env, batch, authorize, tally, { fetch, log, now, alerts, expires, messageFor }) {
  const kept = [];
  const fail = (key, why) => { tally.failed++; log(`push ${key.slice(4, 16)}: ${why}`); };
  await eachLimit(batch, CONCURRENCY, async item => {
    const { key } = item;
    const attempt = (item.attempts ?? 0) + 1;
    const retry = (after = 0) => {
      const at = now(), next = nextAttempt(attempt, at, after);
      if (attempt >= MAX_ATTEMPTS) log(`push ${key.slice(4, 16)}: given up after ${attempt} attempts`);
      else if (next - at > MAX_RETRY_WAIT) log(`push ${key.slice(4, 16)}: given up, the push service asked for a wait of over an hour`);
      else kept.push({ ...item, attempts: attempt, next_attempt: next });
    };
    let endpoint;
    try {
      let record;
      try { record = await env.PUSH.get(key, 'json'); }
      catch { fail(key, 'subscription read unavailable'); retry(); return; }
      if (!record) return;
      endpoint = record.subscription?.endpoint;
      const made = messageFor(record, item);
      if (!made) return;
      const { lines, ...message } = made;   // lines: what a suits message told (suits.js suitFor), kept out of the payload
      if (!isPushService(endpoint)) {
        await env.PUSH.delete(key); tally.removed++; return;
      }
      const ttl = Math.floor((expires - now()) / 1000);
      if (ttl <= 0) { kept.push(item); return; }   // expired during this run: waits like the rest
      const payload = { ...message, issued_at: alerts.generated_at, expires_at: new Date(expires).toISOString() };
      // Retry only transient transport/service failures. A malformed subscription or encryption
      // error is permanent and must not keep consuming delivery attempts.
      let res;
      try { res = await sendPush(record.subscription, payload, authorize, { fetch: async (...args) => {
        try { return await fetch(...args); } catch (err) { throw new TransportError(err?.message); }
      }, ttl }); }
      catch (err) { if (err instanceof TransportError) { fail(key, `network failure: ${redact(err.message, endpoint)}`); retry(); return; } throw err; }
      const status = res.status, after = retryAfter(res.headers.get('Retry-After'), now());
      if (status === 404 || status === 410) {
        await res.body?.cancel();
        await env.PUSH.delete(key); tally.removed++;
      } else if (res.ok) {
        await res.body?.cancel();
        tally.sent++;
        // Back to low risk is one message: the spots it answered leave the record (clears.js). A record with
        // nothing else left is deleted, as when its last saved spot goes.
        if (item.clears) await answered(env, key, record, item.clears, now);
        // Days that suit you: the record keeps the day it was told and the days named, for the one-a-day limit (suits.js).
        if (item.suits && lines) await toldSuits(env, key, record, lines, now);
      } else {
        const why = redact(await res.text().catch(() => ''), endpoint);
        fail(key, `HTTP ${status}${why ? `: ${why}` : ''}`);
        if (status === 408 || status === 429 || status >= 500) retry(after);
      }
    } catch (err) {
      fail(key, redact(err?.message || 'failed', endpoint));
    }
  });
  return kept;
}
class TransportError extends Error {}

// The record without the "back to low risk" requests a message has just answered.
async function answered(env, key, record, ids, now) {
  const parts = partsOf(record);
  parts.clears = parts.clears.filter((c) => !ids.includes(c.spot));
  if (isEmpty(parts)) await env.PUSH.delete(key);
  else await putRecord(env, key, parts, now);
}

// The record with today kept as the day each place told was last told about, and the days it named.
async function toldSuits(env, key, record, lines, now) {
  const parts = partsOf(record);
  parts.suits = afterTold(parts.suits, lines, londonToday(now()));
  await putRecord(env, key, parts, now);
}

async function eachLimit(items, limit, fn) {
  let next = 0;
  const lane = async () => { while (next < items.length) await fn(items[next++]); };
  await Promise.all(Array.from({ length: Math.min(limit, items.length) }, lane));
}

// One spot: its headline, then what to do (levels.js levelAction, `action` in alerts.json), as the page
// says them under the level; the site's worker adds the issue time. The headline comes first: Android
// shows about one line until the notification is opened, an iPhone's lock screen about four. An
// alerts.json from before 4 Oct 2026 has no action. Then, after a spill, when it should have cleared
// (levels.js clearWords, `clears`, only while right now is raised). Several spots: their names, since
// each has its own line.
// fresh: the spots alerted for official advice that has just appeared (alertFor). Their marker says the
// notice is new, and their tag carries a mark of it (dates.js noticeTag): the device replaces a
// notification with the same tag silently (sw.js sets no renotify), so a notice must not reuse the tag
// of an earlier high-risk alert, which would replace it without a sound.
// worse: the spots told of a second time (alertFor), whose tag carries the issue time it was found at for the same
// reason; a batch sent twice still has one tag.
export function alertPayload(ids, spots, siteUrl, fresh = new Set(), worse = {}) {
  const again = ids.filter((id) => id in worse), since = again.map((id) => worse[id]).sort().at(-1);
  const mark = (id) => { const m = officialMark(spots[id]); return fresh.has(id) && m === 'Official notice shown' ? 'New official notice' : m; };
  if (ids.length === 1) {
    const [id] = ids;
    const spot = spots[id];
    // While official advice shows, `action` is that advice (scripts/alerts.js), so it is not added again here.
    // The marker goes first, so a body cut short on a lock screen still says there is a notice.
    const said = (spot.headline && spot.action ? `${spot.headline}. ${spot.action}` : spot.headline ?? '') + (spot.clears ? ` ${spot.clears}` : '');
    return { title: spot.name ?? id, body: mark(id) ? `${mark(id)} · ${said}` : said, url: spot.url ?? `${siteUrl}spot/${id}/`,
      tag: `dipspot-${id}${fresh.has(id) ? `-n${noticeTag(spot)}` : ''}${since ? `-w${since}` : ''}` };
  }
  // Advised spots first, each with its marker in front, so the 200-character cut never drops a marker.
  const advised = ids.filter((id) => mark(id));
  const names = [...advised, ...ids.filter((id) => !advised.includes(id))]
    .map((id) => (mark(id) ? `${mark(id)} · ` : '') + (spots[id].name ?? id)).join(', ');
  const high = ids.filter((id) => spots[id]?.rank >= HIGH).length;
  return {
    title: again.length === ids.length ? `${ids.length} of your saved spots are now at very high risk`
      : high === ids.length ? `${ids.length} of your saved spots are at high or very high risk`
      : high === 0 ? `New official advice at ${ids.length} of your saved spots`
      : `${ids.length} of your saved spots: high risk or new official advice`,
    body: names.length > 200 ? names.slice(0, 199) + '…' : names,
    url: `${siteUrl}saved/`,
    tag: (fresh.size ? `dipspot-saved-n${noticeTag({ official: [...fresh].sort().map((id) => noticeKey(spots[id])).join('|') })}` : 'dipspot-saved') + (since ? `-w${since}` : ''),
  };
}
