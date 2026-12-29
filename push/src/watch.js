// Watch my swims (README.md, "Watch my swims"): one message when something at a saved place changes enough to alter a
// plan. For a browser that asked for it, it takes the place of the saved-spot alerts in index.js (a rise to high, new
// official advice) and adds what they do not cover:
// - a rise from high to very high, which is the only rise a place rated poor can have, since its level is never below high;
// - the river above its usual range or rising fast at its own gauge, and flood alerts for its water, if asked for;
// - at UK beaches, waves forecast at or above a height the swimmer picked;
// - back to low risk, or waves back under that height, if asked for.
// It never says a place is safe and never says to swim or not to.
//
// Off unless the build says so: alerts.json `watch_alerts`, from the repository variable DIPCAST_PUSH_WATCH, in the same
// build that offers it on the page and says it in the privacy notice.
//
// Compared and sent between 07:00 and 21:00 UK time only. A change in the night is judged by the first run after 07:00, on
// the latest forecast, so one that has gone by then sends nothing. The comparison is with `watchstate`, its own, because
// `state` moves on in the night. Messages wait in `watchq`, its own too, so one held overnight cannot hold up another alert.
// Both are used only in runs whose other alerts sent and queued nothing (index.js, quiet).

import { HIGH, check, isObject, listKeys, noticeKey, officialMark } from './shared.js';
import { CAVEAT } from './clears.js';
import { sendingHours } from './suits.js';

export const LIMITS = [0.5, 1];   // metres, the heights a swimmer can pick
export const MAX_BEACHES = 50;
const EASE_M = 0.2;                    // waves are back under a height once this far below it, so one near it does not flap
const EVENING_H = 18;                  // from this hour the message is about tomorrow's waves alone
const WAIT_MS = 45 * 60 * 1000;        // how long after a forecast is issued to wait for its watch.json before going on without it
const QUIET_MS = 20 * 3600 * 1000;     // one message a place in this time for each kind of change; a worse level is not held
const SPOT_ID = /^[A-Za-z0-9_-]{1,80}$/;
const RIVER = { 'rising fast': 1, high: 2 };
const MAX_BODY = 600;

const london = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23' });
// The UK date and hour, worked out once a run: asking for it at each of some 640 beaches took most of a run's time.
let clockAt, clockSaid;
const clock = (t) => { if (t !== clockAt) { clockSaid = readClock(t); clockAt = t; } return clockSaid; };
const readClock = (t) => { const p = Object.fromEntries(london.formatToParts(t).map((x) => [x.type, x.value])); return { date: `${p.year}-${p.month}-${p.day}`, hour: Number(p.hour) }; };

// ---- What a page sends, and what a record holds: {river, ease, waves, beaches} ----

export function cleanWatch(w) {
  if (w === null) return null;   // off
  check(isObject(w), 'watch must be an object or null');
  check(typeof w.river === 'boolean' && typeof w.ease === 'boolean', 'watch river and ease must be true or false');
  check(w.waves === 0 || LIMITS.includes(w.waves), `watch waves must be 0 or one of ${LIMITS.join(', ')}`);
  check(Array.isArray(w.beaches) && w.beaches.length <= MAX_BEACHES, `at most ${MAX_BEACHES} beaches`);
  check(w.beaches.every((b) => typeof b === 'string' && SPOT_ID.test(b)), 'bad beach id');
  check(new Set(w.beaches).size === w.beaches.length, 'the same beach twice');
  return { river: w.river, ease: w.ease, waves: w.waves, beaches: w.beaches };
}
export function watchOf(record) {
  try { return isObject(record?.watch) ? cleanWatch(record.watch) : null; } catch { return null; }
}
// In the key's metadata: v, [river, ease, waves, ...beaches].
export const watchMeta = (w) => [w.river ? 1 : 0, w.ease ? 1 : 0, w.waves, ...w.beaches];
export const watchFromMeta = (v) => (Array.isArray(v) ? { river: v[0] === 1, ease: v[1] === 1, waves: Number(v[2]), beaches: v.slice(3) } : null);

// ---- What has changed ----

// The waves a message is about: [{date, m}] for the days still to come, and the highest of them. watch.json `beaches` has
// each day's highest forecast height between 07:00 and 19:00, following its `dates`.
export function wavesAt(watch, id, t) {
  const b = watch?.beaches?.[id], { date, hour } = clock(t);
  if (!isObject(b) || !Array.isArray(b.m) || !Array.isArray(watch.dates)) return null;
  const days = watch.dates.map((d, i) => ({ date: d, m: b.m[i] }))
    .filter((x) => typeof x.m === 'number' && (hour < EVENING_H ? x.date >= date : x.date > date));
  return days.length ? { days, top: Math.max(...days.map((x) => x.m)), today: date } : null;
}
const under = (m, limit) => m < limit - EASE_M + 1e-9;

// Compares this build with the last one compared. Returns the state to keep, and what changed:
//   spots:   {id: {up?, low?, advice?, river?, flood?}}
//   beaches: {id: {over: [limit...], under: [limit...]}}
// With no earlier state, and for a place not seen before, it records and says nothing.
// A place's row in state.spots: r, the level last taken note of (0 when below high); s, 1 while a rise has been told and
// not eased; at, when it was last told, and l, the level it told of; v and vat, the same for the river. Only what is not at rest is kept.
export function compareWatch(prev, alerts, watch, t) {
  const first = !isObject(prev), out = { spots: {}, beaches: {} };
  const state = { generated_at: alerts.generated_at, seen: {}, spots: {}, notices: {}, advised: {}, floods: {}, beaches: {} };
  const recent = (at) => typeof at === 'number' && t - at < QUIET_MS;
  const say = (id, what) => { out.spots[id] = { ...(out.spots[id] ?? {}), ...what }; };
  for (const [id, spot] of Object.entries(alerts.spots)) {
    const fresh = first || !prev.seen?.[id], was = (!fresh && prev.spots?.[id]) || {};
    const row = { r: was.r ?? 0, s: was.s ?? 0, at: was.at, l: was.l, v: was.v ?? 0, vat: was.vat };
    state.seen[id] = 1;
    const rank = Number.isInteger(spot?.rank) ? spot.rank : -1;
    if (fresh) row.r = rank >= HIGH ? rank : 0;
    else if (rank >= 0) {   // no level in this build changes nothing
      if (rank < HIGH) row.r = 0;
      if (row.s && rank === 0 && spot.official_restricts !== true) { say(id, { low: true }); row.s = 0; }
      if (rank >= HIGH && rank > row.r) {
        // Within the quiet hours only a level worse than the one last told of, so one that goes back and forth between
        // moderate and very high is not told of at every turn.
        if (!recent(row.at) || rank > (row.l ?? (row.r || HIGH + 1))) { say(id, { up: true }); row.at = t; row.l = rank; row.s = 1; }
        row.r = rank;
      }
    }
    // Official advice that is new or has changed: never when it lifts, as in index.js, newAdvice.
    const notice = noticeKey(spot), before = prev?.notices?.[id] ?? '';
    if (notice) state.notices[id] = notice;
    if (recent(prev?.advised?.[id])) state.advised[id] = prev.advised[id];
    if (!fresh && notice && notice !== before && !state.advised[id]) { say(id, { advice: notice }); state.advised[id] = t; }
    // The river, from watch.json. A place it does not name is at rest. One whose flood alerts were not read keeps the last,
    // and so does every place when there is no watch.json.
    const river = watch ? watch.rivers?.[id] : { unread: true }, word = watch ? RIVER[river?.word] ?? 0 : row.v;
    if (!fresh && word > row.v && (row.v > 0 || !recent(row.vat))) { say(id, { river: river.word }); row.vat = t; }
    row.v = word;
    const floods = river?.unread ? prev?.floods?.[id] ?? [] : Array.isArray(river?.floods) ? river.floods : [];
    if (floods.length) state.floods[id] = floods;
    const newer = floods.filter((f) => !(prev?.floods?.[id] ?? []).includes(f));
    if (!fresh && newer.length) say(id, { flood: newer });
    if (!recent(row.at)) { delete row.at; delete row.l; }
    if (!recent(row.vat)) delete row.vat;
    if (row.r || row.s || row.at || row.v || row.vat) state.spots[id] = row;
  }
  // Each beach: which of the heights its waves stand at or over, as a string of 0s and 1s in the order of LIMITS.
  for (const id of new Set([...Object.keys(prev?.beaches ?? {}), ...Object.keys(watch?.beaches ?? {})])) {
    const was = prev?.beaches?.[id], now = wavesAt(watch, id, t);
    if (!now) { if (was) state.beaches[id] = was; continue; }   // no figures in this build
    const bits = LIMITS.map((limit, i) => (now.top >= limit ? '1' : under(now.top, limit) ? '0' : was?.[i] ?? '0')).join('');
    state.beaches[id] = bits;
    if (!was) continue;
    const over = LIMITS.filter((_, i) => was[i] === '0' && bits[i] === '1'), eased = LIMITS.filter((_, i) => was[i] === '1' && bits[i] === '0');
    if (over.length || eased.length) out.beaches[id] = { over, under: eased };
  }
  return { state, changes: first ? { spots: {}, beaches: {} } : out };
}

// The part of the changes one browser asked about, or null.
export function changesFor(changes, spots, w) {
  const mine = {}, sea = {};
  for (const id of spots) {
    const c = changes.spots[id]; if (!c) continue;
    const kept = { ...(c.up ? { up: true } : {}), ...(c.advice ? { advice: c.advice } : {}), ...(w.ease && c.low ? { low: true } : {}),
      ...(w.river && c.river ? { river: c.river } : {}), ...(w.river && c.flood ? { flood: c.flood } : {}) };
    if (Object.keys(kept).length) mine[id] = kept;
  }
  if (w.waves) for (const id of w.beaches) {
    const c = changes.beaches[id]; if (!c) continue;
    if (c.over.includes(w.waves)) sea[id] = 'over';
    else if (w.ease && c.under.includes(w.waves)) sea[id] = 'under';
  }
  return Object.keys(mine).length || Object.keys(sea).length
    ? { ...(Object.keys(mine).length ? { spots: mine } : {}), ...(Object.keys(sea).length ? { beaches: sea } : {}) } : null;
}

// ---- What a message says ----

const sentence = (s) => (s && !/[.!?]$/.test(s) ? `${s}.` : s ?? '');
const join = (...parts) => parts.filter(Boolean).join(' ');
const metres = (m) => `${m.toFixed(1)} m`, limitSaid = (m) => `${m} m`;
const RIVER_TITLE = { 'rising fast': 'river rising fast', high: 'river above its usual range' };
export const SEA_CAVEAT = 'Heights are for open water off the beach. They do not cover breaking waves or rip currents. Check at the beach before you swim.';

const riverSaid = (river) => {
  const at = river?.station ? ` at ${river.station}` : '';
  return river?.word === 'high' ? `The river is above its usual range${at}.`
    : river?.word === 'rising fast' ? `The river is rising fast${typeof river.rise_m === 'number' ? `: up ${river.rise_m.toFixed(2)} m in the last six hours` : ''}${at}.` : '';
};
const wavesSaid = (now) => `Highest forecast between 7 am and 7 pm: ${now.days.map((d) => `${metres(d.m)} ${d.date === now.today ? 'today' : 'tomorrow'}`).join(', ')}.`;

// One place's part, from this run's forecast: only what is still so. {title, short, body, url, order}, or null.
function placePart(id, c, alerts, watch, siteUrl) {
  const spot = alerts.spots[id]; if (!isObject(spot)) return null;
  const river = watch?.rivers?.[id], name = spot.name ?? id, mark = officialMark(spot);
  const up = c.up && spot.rank >= HIGH, advice = typeof c.advice === 'string' && noticeKey(spot) === c.advice;
  const low = c.low && spot.rank === 0 && spot.official_restricts !== true;
  const word = c.river && RIVER[river?.word] ? river.word : '', floods = (c.flood ?? []).filter((f) => river?.floods?.includes(f));
  if (!up && !advice && !low && !word && !floods.length) return null;
  const heads = [advice ? 'new official advice' : '', up ? `${spot.level} pollution risk` : '', ...floods.length ? ['flood alert or warning'] : [],
    word ? RIVER_TITLE[word] : '', low ? 'back to low risk' : ''].filter(Boolean);
  // The page's headline and what to do go with a level or a notice. While a notice shows, what to do is that notice.
  const level = up || advice || low ? join(sentence(spot.headline), sentence(spot.action), up ? spot.clears : '') : '';
  const lead = mark ? `${advice && mark === 'Official notice shown' ? 'New official notice' : mark} · ` : '';
  const water = join(...floods.map((f) => `${sentence(f)} From the Environment Agency.`), word ? riverSaid(river) : '');
  // River news alone says what the level is, so that no word on pollution is not taken for good news.
  const aside = !level && water && ['low', 'moderate', 'high', 'very high'].includes(spot.level) ? `Pollution risk is ${spot.level}. ` : '';
  return { title: `${name}: ${heads.join(', ')}`, short: `${lead}${name}: ${heads.join(', ')}.`,
    body: lead + join(water, `${aside}${level}`.trim(), low && !up ? CAVEAT : ''),
    url: spot.url ?? `${siteUrl}spot/${id}/`, order: advice || mark ? 0 : up ? 1 : floods.length || word ? 2 : 4 };
}
function beachPart(id, way, limit, watch, siteUrl, t) {
  const now = wavesAt(watch, id, t); if (!now) return null;
  if (way === 'over' ? under(now.top, limit) : now.top >= limit) return null;   // no longer so
  const name = watch.beaches[id].name ?? id, head = way === 'over' ? `waves ${limitSaid(limit)} or more` : `waves back under ${limitSaid(limit)}`;
  return { title: `${name}: ${head}`, short: `${name}: ${head}, ${metres(now.top)} at the highest.`, body: join(wavesSaid(now), SEA_CAVEAT),
    url: `${siteUrl}water/${id}/`, order: way === 'over' ? 3 : 5 };
}

// The message for a queued item ({key, watch: {spots, beaches}}), from this run's figures and the record as it is now.
// Null when nothing is left to say. Every message has a tag of its own: the device replaces one with the same tag silently.
export const watchFor = (alerts, watch, siteUrl, t) => (record, item) => {
  const w = watchOf(record); if (!w) return null;
  const saved = new Set(Array.isArray(record.spots) ? record.spots : []), asked = item.watch ?? {};
  const parts = [
    ...Object.entries(asked.spots ?? {}).filter(([id]) => saved.has(id))
      .map(([id, c]) => placePart(id, { ...c, ...(w.ease ? {} : { low: false }), ...(w.river ? {} : { river: '', flood: [] }) }, alerts, watch, siteUrl)),
    ...Object.entries(asked.beaches ?? {}).filter(([id, way]) => w.waves && w.beaches.includes(id) && (way === 'over' || w.ease))
      .map(([id, way]) => beachPart(id, way, w.waves, watch, siteUrl, t)),
  ].filter(Boolean).sort((a, b) => a.order - b.order);
  if (!parts.length) return null;
  const tag = `dipspot-watch-${alerts.generated_at}`;
  if (parts.length === 1) return { title: parts[0].title, body: parts[0].body, url: parts[0].url, tag };
  // Several: a line each, official advice first and good news last, whole lines only, with the caveats that apply.
  const tail = join(parts.some((p) => p.order < 3 || p.order === 4) ? CAVEAT : '', parts.some((p) => p.order === 3 || p.order === 5) ? SEA_CAVEAT : '');
  const lines = [];
  for (const p of parts) { if ([...lines, p.short, tail].join('\n').length > MAX_BODY - 40) break; lines.push(p.short); }
  if (lines.length < parts.length) lines.push(`And ${parts.length - lines.length} more on your Saved page.`);
  return { title: `Changes at ${parts.length} of your places`, body: [...lines, tail].join('\n'), url: `${siteUrl}saved/`, tag };
};

// ---- The cron's part ----

// This forecast's watch.json. undefined: not there yet, so wait. null: given up on, and the pollution messages go without it,
// since a browser that watches gets those from here alone.
async function sameBuild(readWatch, alerts, t, log) {
  const watch = await readWatch().catch((err) => { log(`watch: ${err?.message}`); return null; });
  if (watch?.generated_at === alerts.generated_at) return watch;
  const wait = t - Date.parse(alerts.generated_at) < WAIT_MS;
  log(`watch: no watch.json for this forecast; ${wait ? 'waiting' : 'going on without it'}`);
  return wait ? undefined : null;
}

// Every browser that asked and has a change, from the list of keys; a record too big for its metadata is read.
async function wanting(env, changes) {
  const items = [];
  for (const { name: key, metadata } of await listKeys(env.PUSH, 'sub:')) {
    let spots = metadata?.s, w = watchFromMeta(metadata?.v);
    if (!Array.isArray(spots)) {
      const record = await env.PUSH.get(key, 'json').catch(() => null);
      spots = record?.spots ?? []; w = watchOf(record);
    }
    const mine = w && changesFor(changes, spots, w);
    if (mine) items.push({ key, watch: mine });
  }
  return items;
}

// Called by index.js in a run whose other alerts sent and queued nothing. readWatch fetches watch.json. deliver sends as the
// alerts do and returns the messages to keep. Null when there was nothing to do, and the weekly note may have the run.
export async function runWatch(env, alerts, { log, now, perRun, deliver, readWatch }) {
  const t = now();
  if (alerts.watch_alerts !== true || !sendingHours(t)) return null;
  const prev = await env.PUSH.get('watchstate', 'json');
  const queued = await env.PUSH.get('watchq', 'json');
  if (queued?.items?.length) {
    // The state goes on only after the queue is safe, so finish that first if the run that wrote the queue was cut short.
    if (queued.state && (!prev || Date.parse(prev.generated_at) < Date.parse(queued.state.generated_at))) await env.PUSH.put('watchstate', JSON.stringify(queued.state));
    const batch = [], rest = [], tally = { sent: 0, removed: 0, failed: 0 };
    for (const item of queued.items) ((item.next_attempt ?? 0) <= t && batch.length < perRun ? batch : rest).push(item);
    if (!batch.length) return { ...tally, queued: rest.length };
    const watch = await sameBuild(readWatch, alerts, t, log);
    if (watch === undefined) return { ...tally, queued: queued.items.length };
    const left = [...rest, ...await deliver(batch, watchFor(alerts, watch, env.SITE_URL, t), tally)];
    if (left.length) await env.PUSH.put('watchq', JSON.stringify({ items: left, state: queued.state }));
    else await env.PUSH.delete('watchq');
    log(`watch: sent ${tally.sent}, removed ${tally.removed}, failed ${tally.failed}; ${left.length} still queued`);
    return { ...tally, queued: left.length };
  }
  // The hour matters as well as the build: from EVENING_H the waves are tomorrow's alone.
  const { date, hour } = clock(t), part = `${date} ${hour < EVENING_H ? 'day' : 'evening'}`;
  if (prev?.generated_at === alerts.generated_at && prev.part === part) return null;
  if (prev && Date.parse(prev.generated_at) > Date.parse(alerts.generated_at)) return null;   // an older copy of the forecast
  const watch = await sameBuild(readWatch, alerts, t, log);
  if (watch === undefined) return null;
  const { state, changes } = compareWatch(prev, alerts, watch, t);
  state.part = part;
  const any = Object.keys(changes.spots).length + Object.keys(changes.beaches).length;
  const items = any ? await wanting(env, changes) : [];
  if (items.length) await env.PUSH.put('watchq', JSON.stringify({ items, state }));   // before the state, as index.js does
  await env.PUSH.put('watchstate', JSON.stringify(state));
  log(`watch: ${alerts.generated_at}: ${prev ? `${any} places changed, ${items.length} messages to send` : 'first run, recorded and sent nothing'}`);
  return items.length ? { sent: 0, removed: 0, failed: 0, queued: items.length } : null;
}
