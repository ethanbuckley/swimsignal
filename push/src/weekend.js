// Your weekend on the water (README.md, "Your weekend on the water"): for a browser that asked, one message on a Friday
// with the hours on Saturday and Sunday that fit the swimmer's own limits at each saved river or lake, and nearby places
// that fit where no saved one does. If the hours it named stop fitting before they start, one more message says so.
//
// The rule for what fits is the site's own, swimwindow.js, which the pages run too: a message can never name hours the
// page does not. push/src/swimwindow.js is a copy, since only push/ is deployed (tests/site_weekend_message.test.cjs
// holds the two the same). What it reads is data/weekend.json, made by scripts/weekend.js with the page's own functions.
//
// Off unless the build says so: alerts.json `weekend_alerts`, from DIPCAST_PUSH_WEEKEND (switches.toml).
//
// Between 07:00 and 21:00 UK time only. `weekend` in KV holds this weekend's queue and how far the checks have got;
// `weekendtold` what each browser was told. Both go by themselves after the Sunday. Used only in runs whose other alerts
// sent and queued nothing (index.js, quiet).

import './swimwindow.js';   // a plain script: it sets globalThis.PVWindow
import { check, isObject, listKeys, officialMark } from './shared.js';
import { CAVEAT } from './clears.js';
import { sendingHours } from './suits.js';

const W = globalThis.PVWindow;

// The limits the weekend page offers. The risk level is never "no limit" here: a message must not name a high-risk day.
export const CHOICES = { level: ['low', 'moderate'], wind: [0, 8, 12, 15, 20, 25], gust: [0, 20, 25, 35], rain: [null, 0, 1, 4], air: [null, 0, 5, 10, 15] };
const KEYS = Object.keys(CHOICES);
const PER_RUN = 3;          // messages a run: each looks at every saved place, on a budget of 10 ms
const FINDS_PER_RUN = 20;   // places looked at again in one run, for the same reason
const NEAR_LOOKED = 12, NEAR_SHOWN = 2;
const MAX_BODY = 600;

const uk = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', weekday: 'short', year: 'numeric', month: '2-digit', day: '2-digit' });
const addDays = (iso, n) => new Date(Date.parse(`${iso}T12:00:00Z`) + n * 864e5).toISOString().slice(0, 10);
const dayName = (iso) => (new Date(`${iso}T12:00:00Z`).getUTCDay() === 6 ? 'Saturday' : 'Sunday');
// The Saturday of the weekend a message now could be about, and whether today is the Friday. Null from Monday to Thursday.
export function weekendAt(t) {
  const p = Object.fromEntries(uk.formatToParts(t).map((x) => [x.type, x.value])), today = `${p.year}-${p.month}-${p.day}`;
  const ahead = { Fri: 1, Sat: 0, Sun: -1 }[p.weekday];
  return ahead === undefined ? null : { week: addDays(today, ahead), friday: ahead === 1 };
}

// ---- What a page sends, and what a record holds: {level, wind, gust, rain, air} ----

export function cleanWeekend(w) {
  if (w === null) return null;   // off
  check(isObject(w), 'weekend must be an object or null');
  for (const k of KEYS) check(CHOICES[k].includes(w[k]), `weekend ${k} must be one of ${CHOICES[k].join(', ')}`);
  return Object.fromEntries(KEYS.map((k) => [k, w[k]]));
}
export function weekendOf(record) {
  try { return isObject(record?.weekend) ? cleanWeekend(record.weekend) : null; } catch { return null; }
}

// ---- What fits ----

// weekend.json: { generated_at, made_at, spans: [{date, start, hours}], places: {id: {name, lat, lon, url, restricts?,
// unread?, levels: [one a span], light: [[sunrise, sunset]], h: [{wind, gust, rain, air} one a span, an hour each from its start]}} }.
// What each place's days come to under some limits, worked out once a run.
export function lookAt(data, t) {
  const records = new Map(), found = new Map(), out = { data, t, finds: 0 };
  out.place = (id) => {
    if (!records.has(id)) {
      const p = data.places[id], parts = data.spans.map((s, i) => W.record({ restricts: p.restricts, unread: p.unread, dates: [s.date], levelOn: () => p.levels[i],
        doc: p.h && { start: s.start, hours: p.h[i].wind.length, made_at: data.made_at, light: p.light[i] ? [{ date: s.date, sunrise: p.light[i][0], sunset: p.light[i][1] }] : [], hourly: p.h[i] } }));
      records.set(id, { ...parts[0], days: parts.flatMap((x) => x.days), hours: parts.flatMap((x) => x.hours) });
    }
    return records.get(id);
  };
  out.find = (id, limits) => {
    const key = `${id} ${KEYS.map((k) => limits[k]).join()}`;
    if (!found.has(key)) { found.set(key, W.find(out.place(id), limits, t)); out.finds++; }
    return found.get(key);
  };
  // The hours named before, alone: are two in a row among them still within the limits?
  out.still = (id, limits, [date, start, end]) => {
    const place = out.place(id); out.finds++;
    return W.find({ ...place, days: place.days.filter((d) => d.date === date), hours: place.hours.filter((h) => h.t >= start && h.t < end) }, limits, t).days[0];
  };
  return out;
}
const announced = (found) => (found.best?.announce ? found.best : null);

// Nearby places that fit, the nearest to any of these first: [{id, miles, from, day}].
function nearby(look, ids, limits) {
  const spots = Object.entries(look.data.places).map(([id, p]) => ({ id, lat: p.lat, lon: p.lon })), by = new Map();
  for (const id of ids) for (const { spot, miles } of W.candidates({ id, ...look.data.places[id] }, spots)) {
    if (!ids.includes(spot.id) && !(by.get(spot.id)?.miles <= miles)) by.set(spot.id, { id: spot.id, miles, from: id });
  }
  const out = [];
  for (const c of [...by.values()].sort((a, b) => a.miles - b.miles).slice(0, NEAR_LOOKED)) {
    const day = announced(look.find(c.id, limits));
    if (day) out.push({ ...c, day });
    if (out.length === NEAR_SHOWN) break;
  }
  return out;
}

// ---- What a message says ----

const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const span = (d) => `${dayName(d.date)}, ${d.from} to ${d.to}`;
const clock = (t) => W.ukParts(t).clock;
const milesSaid = (m) => (m < 1.5 ? 'about 1 mile' : `${Math.round(m)} miles`);
const SEVERAL = 'saved/';
const onDay = (url, date) => (url.includes('?') ? url : `${url}?day=${date}`);   // the place's page, open at that day

// Whole lines only, with the caveat always last. Returns how many of the lines went in.
function fill(lines, tail, more) {
  const kept = [];
  for (const line of lines) { if ([...kept, line, tail].join('\n').length > MAX_BODY - 40) break; kept.push(line); }
  const left = lines.length - kept.length;
  return { body: [...kept, ...(left ? [more(left)] : []), tail].join('\n'), n: kept.length };
}

// The Friday message for a record, or null: turned off since, or nothing can be said of any saved place. `told` is what it
// named, {id: [date, start, end, 1 if a nearby place, 0]}, which the later checks go by.
export function fridayMessage(look, alerts, siteUrl, record) {
  const limits = weekendOf(record), places = look.data.places;
  const ids = (Array.isArray(record.spots) ? record.spots : []).filter((id) => places[id]);
  if (!limits || !ids.length) return null;
  const is = { fits: [], out: [], cannot: [], advised: [] };
  for (const id of ids) {
    const found = look.find(id, limits), day = announced(found);
    if (day) is.fits.push({ id, day });
    else is[found.days.some((d) => d.state === 'advised') ? 'advised' : found.days.every((d) => d.state === 'none') ? 'out' : 'cannot'].push(id);
  }
  if (is.cannot.length === ids.length) return null;
  const near = is.fits.length ? [] : nearby(look, ids, limits);
  const name = (id) => places[id].name, names = (list) => list.slice(0, 3).map(name).join(', ') + (list.length > 3 ? ` and ${list.length - 3} more` : '');
  const mark = (id) => (officialMark(alerts.spots[id]) ? `${officialMark(alerts.spots[id])} · ` : '');
  // In the order of the days: which place to choose is the swimmer's.
  const named = [...is.fits.sort((a, b) => a.day.start - b.day.start), ...near];
  const lines = named.map(({ id, day, miles, from }) => `${mark(id)}${name(id)}${from ? ` (${milesSaid(miles)} from ${name(from)})` : ''}: ${span(day)}. ${cap(W.why(day))}.`);
  // Official advice first, so that nothing cuts it off. The places that do not fit go last, and are left out if long.
  const head = [is.advised.length ? `Official advice restricts swimming at ${names(is.advised)}.` : '',
    is.fits.length ? '' : `No hours within your limits at your saved places.${near.length ? ' Nearby:' : ''}`].filter(Boolean);
  const rest = [is.fits.length && is.out.length ? `Outside your limits: ${names(is.out)}.` : '', is.cannot.length ? `Cannot say for ${names(is.cannot)}: something is missing.` : ''].filter(Boolean);
  const tail = [...rest, CAVEAT].join('\n');
  const { body, n } = fill([...head, ...lines], tail.length < 300 ? tail : CAVEAT, (left) => (near.length ? `And ${left} more nearby.` : `And ${left} more on your Saved page.`));
  const told = Object.fromEntries(named.slice(0, Math.max(0, n - head.length)).map(({ id, day, from }) => [id, [day.date, day.start, day.end, from ? 1 : 0, 0]]));
  return { title: 'Your weekend on the water', body, url: named.length === 1 ? onDay(places[named[0].id].url, named[0].day.date) : `${siteUrl}${SEVERAL}`, tag: `dipspot-weekend-${look.data.spans[0].date}`,
    told, limits };
}

// Whether the hours named at a place have stopped fitting, and what to say. Null while they fit, once they have started,
// and where a figure is missing: that is no news. entry: as in `told`, its last number 1 once a second day has been offered.
export function changeAt(look, id, limits, entry) {
  const [date, start, end, , second] = entry;
  if (!look.data.places[id] || start <= look.t) return null;
  const now = look.still(id, limits, entry);
  if (!now || now.announce || now.state === 'cannot') return null;
  const found = look.find(id, limits), day = found.days.find((d) => d.date === date);
  if (!day || day.state === 'cannot') return null;
  const other = second ? null : announced(found);
  const moved = day.announce, next = moved ? (second ? null : day) : other;
  const why = moved ? 'Other hours that day fit.' : day.state === 'advised' ? 'Official advice restricts swimming.' : `Now ${day.outside.join(', ')}.`;
  return { date, was: `${dayName(date)}, ${clock(start)} to ${clock(end)}`, moved, why, next: next && next.start > look.t ? next : null };
}

// The second message, for an item's {id: entry}. told: the entries it replaces, null for one no longer named.
export function changeMessage(look, siteUrl, record, gone) {
  const limits = weekendOf(record), places = look.data.places;
  if (!limits) return null;
  const parts = Object.entries(gone).filter(([id, entry]) => entry[3] || record.spots?.includes(id))
    .map(([id, entry]) => ({ id, near: entry[3], c: changeAt(look, id, limits, entry) })).filter((x) => x.c);
  if (!parts.length) return null;
  const line = ({ c }) => `${c.why}${c.next ? ` Within them: ${span(c.next)}. ${cap(W.why(c.next))}.` : ''}`;
  const one = parts.length === 1;
  const { body, n } = fill(parts.map((x) => (one ? `Named before: ${x.c.was}. ${line(x)}` : `${places[x.id].name}, ${x.c.was}. ${line(x)}`)), CAVEAT, (left) => `And ${left} more of the places named.`);
  // The news first: a phone cuts a long title, and some places have long names.
  return { title: one ? `${parts[0].c.moved ? 'Hours changed' : 'No longer within your limits'}: ${dayName(parts[0].c.date)} at ${places[parts[0].id].name}`
      : parts.every((x) => !x.c.moved) ? `No longer within your limits: ${parts.length} places` : `Your weekend has changed at ${parts.length} places`,
    body, url: one ? onDay(places[parts[0].id].url, gone[parts[0].id][0]) : `${siteUrl}${SEVERAL}`, tag: `dipspot-weekend-${look.data.generated_at}`, limits,
    told: Object.fromEntries(parts.map(({ id, near, c }, i) => [id, c.next && i < n ? [c.next.date, c.next.start, c.next.end, near, 1] : null])) };
}

// ---- The cron's part ----

// Every browser that asked, from the list of keys; a record too big for its metadata is read.
async function wanting(env) {
  const items = [];
  for (const { name: key, metadata } of await listKeys(env.PUSH, 'sub:')) {
    if (Array.isArray(metadata?.s)) { if (metadata.f === 1 && metadata.s.length) items.push({ key }); continue; }
    const record = await env.PUSH.get(key, 'json').catch(() => null);
    if (weekendOf(record) && record.spots?.length) items.push({ key });
  }
  return items;
}

const usable = (d, alerts, week) => d?.generated_at === alerts.generated_at && isObject(d.places) && Array.isArray(d.spans) && d.spans.length > 0
  && d.spans.every((s) => s.date === week || s.date === addDays(week, 1));

// Called by index.js in a run whose other alerts sent and queued nothing. readWeekend fetches weekend.json. deliver sends as
// the alerts do, marks an item `sent`, and returns the ones to keep. Null when there was nothing to do.
export async function runWeekend(env, alerts, { log, now, perRun, deliver, readWeekend }) {
  const t = now(), at = weekendAt(t);
  if (alerts.weekend_alerts !== true || !at || !sendingHours(t)) return null;
  const { week } = at, tally = { sent: 0, removed: 0, failed: 0 };
  const save = (key, value) => env.PUSH.put(key, JSON.stringify(value), { expirationTtl: Math.max(60, Math.ceil((Date.parse(`${addDays(week, 2)}T00:00:00Z`) - t) / 1000)) });
  const state = await env.PUSH.get('weekend', 'json');
  if (state?.week !== week) {
    if (!at.friday) return null;   // the Friday was missed: a message on the day itself would come too late to plan by
    const items = await wanting(env);
    await save('weekend', { week, items, checked: '' });   // sending starts next run: KV allows one write a second to a key
    log(`weekend: ${week}: ${items.length} messages to send`);
    return items.length ? { ...tally, queued: items.length } : null;
  }
  const items = at.friday ? state.items : state.items.filter((x) => x.gone);   // a Friday message not sent by then is dropped
  if (!items.length && state.checked === alerts.generated_at) return null;
  const file = async () => { const d = await readWeekend().catch((err) => { log(`weekend: ${err?.message}`); return null; });
    if (usable(d, alerts, week)) return d;
    log('weekend: no weekend.json for this forecast yet'); return null; };

  if (items.length) {
    const batch = [], rest = [];
    for (const item of items) ((item.next_attempt ?? 0) <= t && batch.length < Math.min(perRun, PER_RUN) ? batch : rest).push(item);
    if (!batch.length) return { ...tally, queued: rest.length };
    const data = await file(); if (!data) return { ...tally, queued: items.length };
    const look = lookAt(data, t), made = new Map();
    const messageFor = (record, item) => {
      const m = item.gone ? changeMessage(look, env.SITE_URL, record, item.gone) : fridayMessage(look, alerts, env.SITE_URL, record);
      if (!m) return null;
      const { told, limits, ...message } = m; made.set(item, { told, limits }); return message;
    };
    const left = [...rest, ...await deliver(batch, messageFor, tally)];
    const sent = [...made].filter(([item]) => item.sent);
    if (sent.length) {
      const kept = await env.PUSH.get('weekendtold', 'json'), told = kept?.week === week ? kept.told : {};
      for (const [item, { told: named, limits }] of sent) {
        const p = Object.fromEntries(Object.entries({ ...told[item.key]?.p, ...named }).filter(([, entry]) => entry));
        told[item.key] = { l: KEYS.map((k) => limits[k]), p };
      }
      await save('weekendtold', { week, told });
    }
    await save('weekend', { ...state, items: left });
    log(`weekend: sent ${tally.sent}, removed ${tally.removed}, failed ${tally.failed}; ${left.length} still queued`);
    return { ...tally, queued: left.length };
  }

  // Nothing waiting, and a forecast not looked at yet: do the hours named still fit? A few browsers a run.
  const kept = await env.PUSH.get('weekendtold', 'json');
  const keys = kept?.week === week ? Object.keys(kept.told) : [];
  const data = keys.length ? await file() : null;
  if (keys.length && !data) return null;
  const look = data && lookAt(data, t), found = [];
  let i = state.checking === alerts.generated_at ? state.from ?? 0 : 0;
  for (; i < keys.length && look.finds < FINDS_PER_RUN; i++) {
    const { l, p } = kept.told[keys[i]], limits = Object.fromEntries(KEYS.map((k, j) => [k, l[j]]));
    const gone = Object.fromEntries(Object.entries(p).filter(([id, entry]) => changeAt(look, id, limits, entry)));
    if (Object.keys(gone).length) found.push({ key: keys[i], gone });
  }
  const done = i >= keys.length;
  await save('weekend', { week, items: found, checked: done ? alerts.generated_at : '', ...(done ? {} : { checking: alerts.generated_at, from: i }) });
  if (keys.length) log(`weekend: ${alerts.generated_at}: looked again for ${i} of ${keys.length} browsers, ${found.length} messages to send`);
  return found.length ? { ...tally, queued: found.length } : null;
}
