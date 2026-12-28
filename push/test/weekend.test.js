// Your weekend on the water (README.md, "Your weekend on the water"; src/weekend.js): one message on a Friday with the hours
// that fit a swimmer's own limits, and one more if they stop fitting. No message here leaves this machine.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { handleRequest, runCron, subKey } from '../src/index.js';
import { changeAt, changeMessage, cleanWeekend, fridayMessage, lookAt, runWeekend, weekendAt, weekendOf } from '../src/weekend.js';
import { FakeKV, makeUserAgent, makeVapidEnv } from './helpers.js';

const SITE = 'https://swimsignal.example/', ORIGIN = 'https://swimsignal.example';
const vapid = await makeVapidEnv();
const T = (hm, d = 18) => Date.parse(`2026-12-${d}T${hm}:00Z`);   // 18 December 2026 is a Friday; UK time is UTC
const LIMITS = { level: 'moderate', wind: 15, gust: 0, rain: 1, air: null };
const HOURS = 10, flat = (v) => Array(HOURS).fill(v);
// Wind in km/h. A place's days: {level, wind, rain}, or null for no weather.
const day = (level, wind = 10, rain = 0) => ({ level, wind: Array.isArray(wind) ? wind : flat(wind), rain: Array.isArray(rain) ? rain : flat(rain) });
const place = (name, sat, sun, extra = {}) => ({ name, lat: 54, lon: -2, url: `${SITE}spot/${name.toLowerCase()}/`, levels: [sat.level, sun.level],
  light: [['08:30', '15:45'], ['08:30', '15:45']], h: [sat, sun].map((d) => ({ wind: d.wind, gust: d.wind, rain: d.rain, air: flat(6) })), ...extra });
const SPANS = [{ date: '2026-12-19', start: '2026-12-19T07:00:00.000Z', hours: HOURS }, { date: '2026-12-20', start: '2026-12-20T07:00:00.000Z', hours: HOURS }];
const file = (t, places) => ({ generated_at: new Date(t).toISOString(), made_at: new Date(t).toISOString(), spans: SPANS, places });
const alertsAt = (t, places, extra = {}) => ({ generated_at: new Date(t).toISOString(), weekend_alerts: true,
  spots: Object.fromEntries(Object.keys(places).map((id) => [id, { name: places[id].name, rank: 0, level: 'low', headline: 'Low risk' }])), ...extra });
const friday = (places, spots, limits = LIMITS, t = T('08:00')) => fridayMessage(lookAt(file(t, places), t), alertsAt(t, places), SITE, { spots, weekend: limits });
const far = { lat: 51, lon: 0 };

test('what a page may send: only the limits the weekend page offers, and never "any risk level"', () => {
  assert.deepEqual(cleanWeekend({ ...LIMITS, waves: 0.5, from: { lat: 1 } }), LIMITS, 'the start and the waves are not kept');
  assert.equal(cleanWeekend(null), null);
  for (const bad of [{ level: '' }, { level: 'high' }, { wind: 14 }, { rain: 2 }, { air: '5' }, { gust: undefined }]) assert.throws(() => cleanWeekend({ ...LIMITS, ...bad }), /must be one of/);
  assert.throws(() => cleanWeekend([]), /an object or null/);
  assert.equal(weekendOf({ weekend: { level: 'x' } }), null);
});

test('which weekend a message is about, by the UK date', () => {
  assert.equal(weekendAt(T('12:00', 17)), null);
  assert.deepEqual(weekendAt(T('12:00')), { week: '2026-12-19', friday: true });
  assert.deepEqual(weekendAt(T('12:00', 19)), { week: '2026-12-19', friday: false });
  assert.deepEqual(weekendAt(T('12:00', 20)), { week: '2026-12-19', friday: false });
  assert.deepEqual(weekendAt(Date.parse('2026-06-18T23:30:00Z')), { week: '2026-06-20', friday: true }, 'half past midnight on Friday in British Summer Time');
});

test('the Friday message names the hours that fit, in the order of the days, and why', () => {
  const places = { a: place('Ayr', day('high'), day('low', [10, 10, 10, 10, 10, 40, 40, 40, 40, 40])), b: place('Bee', day('moderate', 15), day('high')), c: place('Cam', day('high'), day('very high')) };
  const m = friday(places, ['a', 'b', 'c']);
  assert.equal(m.title, 'Your weekend on the water');
  assert.equal(m.body, ['Bee: Saturday, 09:00 to 15:00. Moderate risk level, wind to 9 mph, no rain.', 'Ayr: Sunday, 09:00 to 12:00. Low risk level, wind to 6 mph, no rain.',
    'Outside your limits: Cam.', 'A forecast, not a water test: check the signs at the water before you swim.'].join('\n'));
  assert.deepEqual(m.told, { b: ['2026-12-19', T('09:00', 19), T('15:00', 19), 0, 0], a: ['2026-12-20', T('09:00', 20), T('12:00', 20), 0, 0] });
  assert.equal(m.url, `${SITE}saved/`);
  assert.equal(friday(places, ['b']).url, `${SITE}spot/bee/?day=2026-12-19`, 'one place opens at its day');
  assert.doesNotMatch(m.body, /\bsafe\b|\bclean\b|go (for a )?swim|—/i);
});

test('advice, and what is not known, are never a fit', () => {
  const good = day('low');
  const shut = friday({ a: place('Ayr', good, good, { restricts: true }) }, ['a']);
  assert.match(shut.body, /^Official advice restricts swimming at Ayr\.\nNo hours within your limits at your saved places\./); assert.deepEqual(shut.told, {});
  assert.equal(friday({ a: place('Ayr', good, good, { unread: true }) }, ['a']), null, 'official advice that is not read');
  assert.equal(friday({ a: place('Ayr', day('no overflow data'), day('no overflow data')) }, ['a']), null, 'no level by day');
  assert.equal(friday({ a: { ...place('Ayr', good, good), h: undefined } }, ['a']), null, 'no weather');
  const mixed = friday({ a: place('Ayr', good, good), b: place('Bee', good, good, { unread: true }) }, ['a', 'b']);
  assert.match(mixed.body, /Cannot say for Bee: something is missing\./);
});

test('nearby places come only when no saved one fits, the nearest first, two at most, and none that is itself held back', () => {
  const good = day('low'), bad = day('high'), at = (lat) => ({ lat, lon: -2 });
  const places = { a: place('Ayr', bad, bad), n3: place('Three', good, good, at(54.15)), n1: place('One', bad, good, at(54.05)), n2: place('Two', good, good, at(54.1)),
    shut: place('Shut', good, good, { ...at(54.01), restricts: true }), unread: place('Unread', good, good, { ...at(54.02), unread: true }), far: place('Far', good, good, far) };
  const m = friday(places, ['a']);
  assert.match(m.body, /^No hours within your limits at your saved places\. Nearby:\nOne \(3 miles from Ayr\): Sunday, 09:00 to 15:00\..*\nTwo \(7 miles from Ayr\): Saturday/);
  assert.deepEqual(Object.keys(m.told), ['n1', 'n2']); assert.equal(m.told.n1[3], 1);
  assert.doesNotMatch(friday({ ...places, b: place('Bee', good, bad) }, ['a', 'b']).body, /Nearby|One/);
  assert.equal(friday({ a: places.a, far: places.far }, ['a']).body.split('\n')[0], 'No hours within your limits at your saved places.');
});

test('a long list keeps whole lines, the caveat and a bound on its length, and tracks only what it named', () => {
  const places = Object.fromEntries(Array.from({ length: 20 }, (_, i) => [`p${i}`, place(`A place with a rather long name number ${i}`, day('low'), day('low'))]));
  const m = friday(places, Object.keys(places)), named = Object.keys(m.told).length;
  assert.ok(m.body.length <= 600); assert.match(m.body, new RegExp(`And ${20 - named} more on your Saved page\\.\nA forecast, not a water test`));
  assert.equal((m.body.match(/Saturday/g) || []).length, named);
});

test('the second message: only when the hours named no longer hold two that fit, before they start, and never on a gap', () => {
  const good = day('low'), told = ['2026-12-19', T('09:00', 19), T('15:00', 19), 0, 0];
  const change = (sat, sun, { t = T('18:00'), entry = told, extra } = {}) => changeAt(lookAt(file(t, { a: place('Ayr', sat, sun, extra) }), t), 'a', LIMITS, entry);
  assert.equal(change(good, good), null);
  assert.equal(change(day('low', [40, 40, 40, 10, 10, 10, 10, 10, 10, 10]), good), null, 'part of the hours still fits');
  assert.deepEqual({ ...change(day('high'), day('high')) }, { date: '2026-12-19', was: 'Saturday, 09:00 to 15:00', moved: false, why: 'Now high risk level.', next: null });
  assert.match(change(day('low', 40), good).why, /^Now wind to 25 mph\.$/);
  assert.equal(change(day('high'), good).next.date, '2026-12-20', 'the other day is offered');
  assert.equal(change(day('high'), good, { entry: [...told.slice(0, 4), 1] }).next, null, 'but once only');
  assert.equal(change(good, good, { extra: { restricts: true } }).why, 'Official advice restricts swimming.');
  assert.equal(change(day('no forecast'), good), null, 'a level that is missing is no news');
  assert.equal(change(good, good, { extra: { h: undefined } }), null, 'nor is missing weather');
  assert.equal(change(day('high'), good, { t: T('09:00', 19) }), null, 'the hours have started');
  const early = ['2026-12-19', T('09:00', 19), T('11:00', 19), 0, 0], moved = change(day('low', [40, 40, 40, 40, 40, 10, 10, 10, 10, 10]), day('high'), { entry: early });
  assert.equal(moved.why, 'Other hours that day fit.'); assert.equal(moved.next.from, '12:00');
});

test('what the second message says, for one place and for several', () => {
  const t = T('18:00'), entry = ['2026-12-19', T('09:00', 19), T('15:00', 19), 0, 0], look = lookAt(file(t, { a: place('Ayr', day('high'), day('low')), b: place('Bee', day('low', 40), day('high')) }), t);
  const one = changeMessage(look, SITE, { spots: ['a'], weekend: LIMITS }, { a: entry });
  assert.equal(one.title, 'No longer within your limits: Saturday at Ayr');
  assert.equal(one.body, 'Named before: Saturday, 09:00 to 15:00. Now high risk level. Within them: Sunday, 09:00 to 15:00. Low risk level, wind to 6 mph, no rain.\nA forecast, not a water test: check the signs at the water before you swim.');
  assert.deepEqual(one.told, { a: ['2026-12-20', T('09:00', 20), T('15:00', 20), 0, 1] });
  const two = changeMessage(look, SITE, { spots: ['a', 'b'], weekend: LIMITS }, { a: entry, b: entry });
  assert.equal(two.title, 'No longer within your limits: 2 places'); assert.match(two.body, /\nBee, Saturday, 09:00 to 15:00\. Now wind to 25 mph\.\n/); assert.equal(two.told.b, null);
  assert.equal(changeMessage(look, SITE, { spots: [], weekend: LIMITS }, { a: entry }), null, 'no longer saved');
  assert.equal(changeMessage(look, SITE, { spots: ['a'] }, { a: entry }), null, 'turned off since');
  assert.equal(changeMessage(look, SITE, { spots: ['a'], weekend: { ...LIMITS, level: 'low' } }, { a: ['2026-12-20', T('09:00', 20), T('15:00', 20), 0, 0] }), null, 'fits again');
});

// The whole Worker: a browser signs up, builds follow one another, and the cron runs every two minutes.
async function world() {
  const kv = new FakeKV(), env = { PUSH: kv, SITE_URL: SITE, ALLOWED_ORIGIN: ORIGIN, ...vapid }, got = [], browsers = new Map(), w = { kv, env, got, status: 201, file: true };
  w.fetch = async (url, init) => {
    const u = String(url);
    if (u.includes('alerts.json')) return new Response(JSON.stringify(alertsAt(w.at, w.places, w.extra)));
    if (u.includes('weekend.json')) return w.file ? new Response(JSON.stringify(file(w.at, w.places))) : new Response('', { status: 404 });
    if (u.includes('watch.json')) return new Response('', { status: 404 });
    if (w.status === 201) got.push({ to: u, ...browsers.get(u).read(init.body) });
    return new Response(null, { status: w.status });
  };
  w.build = (t, places, extra) => { w.at = t; w.places = places; w.extra = extra; };
  w.join = async (name, body) => { const url = `https://fcm.googleapis.com/fcm/send/${name}`; if (!browsers.has(url)) browsers.set(url, makeUserAgent(url));
    const res = await handleRequest(new Request('https://w.example/subscribe', { method: 'POST', headers: { Origin: ORIGIN, 'Content-Type': 'application/json' }, body: JSON.stringify({ subscription: browsers.get(url).subscription, ...body }) }), env, { now: () => w.now ?? T('06:00') });
    assert.equal(res.status, 204, await res.text()); return subKey(url); };
  w.runs = async (t, n = 4) => { for (let i = 0; i < n; i++) await runCron(env, { fetch: w.fetch, log: () => {}, now: () => t + i * 120e3 }); return got.splice(0); };
  return w;
}
const good = day('low'), bad = day('high');

test('from a sign-up to Sunday: one message on the Friday, one when the hours stop fitting, and nothing else', async () => {
  const w = await world(), a = place('Ayr', good, good), key = await w.join('one', { spots: ['a'], weekly: false, weekend: LIMITS });
  assert.deepEqual(w.kv.meta.get(key), { s: ['a'], f: 1 });
  await w.join('two', { spots: ['a'], weekly: false });
  w.build(T('05:30'), { a }); assert.deepEqual(await w.runs(T('06:00')), [], 'before 07:00');
  const first = await w.runs(T('07:00'));
  assert.equal(first.length, 1); assert.equal(first[0].title, 'Your weekend on the water'); assert.match(first[0].to, /one$/);
  assert.equal(first[0].told, undefined, 'what is tracked is not sent');
  assert.deepEqual(await w.runs(T('08:00')), []);
  w.build(T('12:00'), { a }); assert.deepEqual(await w.runs(T('12:10')), [], 'a new forecast that changes nothing');
  w.build(T('22:00'), { a: place('Ayr', bad, good) }); assert.deepEqual(await w.runs(T('22:10')), [], 'nothing at night');
  w.build(T('03:00', 19), { a: place('Ayr', bad, good) });
  const second = await w.runs(T('07:00', 19));
  assert.equal(second.length, 1); assert.match(second[0].title, /^No longer within your limits: Saturday at Ayr$/); assert.notEqual(second[0].tag, first[0].tag);
  w.build(T('10:00', 19), { a: place('Ayr', bad, good) }); assert.deepEqual(await w.runs(T('10:10', 19)), [], 'told once');
  w.build(T('16:00', 19), { a: place('Ayr', bad, bad) });
  const third = await w.runs(T('16:10', 19)); assert.equal(third.length, 1, 'the Sunday it then offered stops fitting too'); assert.match(third[0].title, /Sunday/);
  w.build(T('18:00', 19), { a }); assert.deepEqual(await w.runs(T('18:10', 19)), []);
  assert.deepEqual(JSON.parse(w.kv.map.get('weekendtold')).told[key].p, {});
  for (const k of ['weekend', 'weekendtold']) assert.ok(w.kv.ttl.get(k) >= 60 && w.kv.ttl.get(k) <= 5 * 86400, 'it goes by itself after the Sunday');
});

test('off means off: without the build\'s word, without the tick, and after it is taken off', async () => {
  const w = await world(), a = place('Ayr', good, good);
  await w.join('one', { spots: ['a'], weekly: false, weekend: LIMITS });
  w.build(T('07:30'), { a }, { weekend_alerts: undefined }); assert.deepEqual(await w.runs(T('08:00')), []);
  assert.equal(w.kv.map.has('weekend'), false, 'and nothing is stored');
  const key = await w.join('one', { weekend: null }); assert.deepEqual(w.kv.meta.get(key), { s: ['a'] });
  w.build(T('08:30'), { a }); assert.deepEqual(await w.runs(T('09:00')), []);
});

test('a request that leaves the choice out keeps it, and a switch-off between queue and send is respected', async () => {
  const w = await world(), a = place('Ayr', good, good), key = await w.join('one', { spots: ['a'], weekly: false, weekend: LIMITS });
  await w.join('one', { spots: ['a', 'b'], weekly: true }); assert.deepEqual(JSON.parse(w.kv.map.get(key)).weekend, LIMITS);
  const x = await world(); await x.join('one', { spots: ['a'], weekly: false, weekend: LIMITS }); x.build(T('07:30'), { a });
  await x.runs(T('08:00'), 1); assert.equal(JSON.parse(x.kv.map.get('weekend')).items.length, 1); await x.join('one', { weekend: null }); assert.deepEqual(await x.runs(T('08:10')), []);
});

test('no weekend.json yet: it waits. A push service that is down: tried again, and tracked only once sent', async () => {
  const w = await world(), a = place('Ayr', good, good), key = await w.join('one', { spots: ['a'], weekly: false, weekend: LIMITS });
  w.build(T('07:30'), { a }); w.file = false; assert.deepEqual(await w.runs(T('08:00')), []);
  w.file = true; w.status = 503; assert.deepEqual(await w.runs(T('08:20'), 1), []); assert.equal(w.kv.map.has('weekendtold'), false);
  w.status = 201; assert.equal((await w.runs(T('09:30'))).length, 1); assert.ok(JSON.parse(w.kv.map.get('weekendtold')).told[key]);
});

test('switched on over the weekend, or not sent by the end of Friday: nothing until the next Friday', async () => {
  const w = await world(), a = place('Ayr', good, good); await w.join('one', { spots: ['a'], weekly: false, weekend: LIMITS });
  w.build(T('07:30', 19), { a }); assert.deepEqual(await w.runs(T('08:00', 19)), []);
  const x = await world(); await x.join('one', { spots: ['a'], weekly: false, weekend: LIMITS }); x.build(T('20:00'), { a }); await x.runs(T('20:56'), 1);
  assert.equal(JSON.parse(x.kv.map.get('weekend')).items.length, 1);
  x.build(T('06:00', 19), { a }); assert.deepEqual(await x.runs(T('08:00', 19)), []);
});

test('many browsers: a few a run, everyone once, and the later check carries on where it stopped', async () => {
  const w = await world(), spots = Object.fromEntries(Array.from({ length: 30 }, (_, i) => [`p${i}`, place(`P${i}`, good, good)]));
  for (let i = 0; i < 10; i++) await w.join(`b${i}`, { spots: [`p${i}`, `p${i + 10}`, `p${i + 20}`], weekly: false, weekend: LIMITS });
  w.build(T('07:30'), spots);
  const got = await w.runs(T('08:00'), 7); assert.equal(got.length, 10); assert.equal(new Set(got.map((g) => g.to)).size, 10);
  w.build(T('12:00'), Object.fromEntries(Object.entries(spots).map(([id, p]) => [id, { ...p, levels: ['high', 'high'] }])));
  const later = await w.runs(T('12:10'), 20); assert.equal(later.length, 10); assert.equal(new Set(later.map((g) => g.to)).size, 10);
  assert.match(later[0].title, /^No longer within your limits: 3 places$/);
});

test('it reads nothing from Monday to Thursday', async () => {
  const kv = { get: () => assert.fail('read'), put: () => assert.fail('wrote') };
  assert.equal(await runWeekend({ PUSH: kv }, { weekend_alerts: true }, { now: () => T('12:00', 16), log() {} }), null);
});
