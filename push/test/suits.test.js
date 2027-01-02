// Days that suit you (README.md, "Days that suit you"; src/suits.js): a browser with alerts on picks, at a saved place,
// a spill risk at or below a level, a water temperature, which days and mornings or evenings, and gets one message when
// a coming day in the forecast matches. At most one a place in a UK day, never twice about a day, only between 07:00
// and 21:00 UK time, never today, never while a notice restricting swimming shows.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { handleRequest, runCron, subKey } from '../src/index.js';
import {
  CAVEAT, EVENING_FROM, MAX_SUITS, MORNING_BY, afterTold, cleanSuits, dayMatches, isWeekend, newMatches, sendingHours, suitFromMeta, suitMeta,
  suitPayload, withKept,
} from '../src/suits.js';
import { FakeKV, makeUserAgent, makeVapidEnv } from './helpers.js';

const SITE = 'https://swimsignal.example/', ORIGIN = 'https://swimsignal.example';
const vapid = await makeVapidEnv();
// Thursday 17 December 2026 to Monday 21 December: today, Friday, Saturday, Sunday, Monday.
const DATES = ['2026-12-17', '2026-12-18', '2026-12-19', '2026-12-20', '2026-12-21'];
const WORDS = ['Low risk', 'Usual care: cover cuts, try not to swallow water and wash your hands before eating.', 'Moderate risk: sewage spills',
  'Take more care.', 'High risk: sewage spills', 'Better to choose a lower-risk day or spot.'];
const DAY = { low: ['low', 0, 1], moderate: ['moderate', 2, 3], high: ['high', 4, 5] };
const WINTER = ['08:10', '15:50'], SPRING = ['06:40', '19:20'];
// A place with a daily forecast: its level each day, its sunrise and sunset, and the water estimate for days ahead.
const place = (name, levels, { light = Array(5).fill(WINTER), water = [null, 11, 11, 10, 9], extra = {} } = {}) => ({
  name, rank: 0, level: levels[0], headline: WORDS[DAY[levels[0]][1]], action: WORDS[DAY[levels[0]][2]], url: `${SITE}spot/x/`,
  days: levels.map((l) => DAY[l]), light, ...(water ? { water: { pm: 3, c: water } } : {}), ...extra });
const build = (generated_at, spots, { on = true, dates = DATES } = {}) => ({ generated_at, dates, words: WORDS, spots, ...(on ? { suit_alerts: true } : {}) });
const pick = (spot, o = {}) => ({ spot, max: 'low', min_c: 0, days: 'any', time: 'any', ...o });

test('what a page may send: one set of choices a place, from the fixed lists', () => {
  const ok = [pick('a', { max: 'moderate', min_c: 10, days: 'weekend', time: 'morning', extra: 'dropped' })];
  assert.deepEqual(cleanSuits(ok), [{ spot: 'a', max: 'moderate', min_c: 10, days: 'weekend', time: 'morning' }]);
  assert.throws(() => cleanSuits('a'), /suits must be an array/);
  assert.throws(() => cleanSuits([pick('a'), pick('a')]), /the same place twice/);
  assert.throws(() => cleanSuits([pick('a b')]), /bad spot id/);
  assert.throws(() => cleanSuits([pick('a', { max: 'high' })]), /max must be low risk or moderate risk/);
  assert.throws(() => cleanSuits([pick('a', { min_c: 11 })]), /min_c must be one of/);
  assert.throws(() => cleanSuits([pick('a', { days: 'saturday' })]), /days must be/);
  assert.throws(() => cleanSuits([pick('a', { time: 'night' })]), /time must be/);
  assert.throws(() => cleanSuits(Array.from({ length: MAX_SUITS + 1 }, (_, i) => pick(`s${i}`))), /at most 10 places/);
});

test('the level: at or below the choice, never today, never a plain level, never with a restricting notice', () => {
  const a = build('2026-12-17T08:00:00Z', {
    a: place('A', ['low', 'low', 'moderate', 'high', 'low']),
    plain: { name: 'P', rank: -1, level: 'no overflows', headline: 'No monitored overflow found upstream', action: '', url: '' },
    shut: place('S', ['low', 'low', 'low', 'low', 'low'], { extra: { official: 'EA advice against bathing', official_restricts: true } }),
  });
  const days = (p) => DATES.filter((d) => dayMatches(a, p, d));
  assert.deepEqual(days(pick('a')), ['2026-12-18', '2026-12-21'], 'today (17th) is low but never matches');
  assert.deepEqual(days(pick('a', { max: 'moderate' })), ['2026-12-18', '2026-12-19', '2026-12-21']);
  assert.deepEqual(days(pick('plain', { max: 'moderate' })), [], 'no daily level: nothing to match');
  assert.deepEqual(days(pick('shut')), [], 'a notice restricting swimming');
  assert.deepEqual(DATES.filter((d) => dayMatches({ ...a, suit_alerts: undefined }, pick('a'), d)), [], 'off unless the build turned it on');
  assert.deepEqual(days(pick('gone')), []);
});

test('weekends are Saturday and Sunday; weekdays Monday to Friday', () => {
  assert.deepEqual(DATES.map(isWeekend), [false, false, true, true, false]);
  const a = build('2026-12-17T08:00:00Z', { a: place('A', Array(5).fill('low')) });
  assert.deepEqual(DATES.filter((d) => dayMatches(a, pick('a', { days: 'weekend' }), d)), ['2026-12-19', '2026-12-20']);
  assert.deepEqual(DATES.filter((d) => dayMatches(a, pick('a', { days: 'weekday' }), d)), ['2026-12-18', '2026-12-21']);
});

test('mornings need the sun up by 07:30, evenings a sunset at 18:00 or later; a day without daylight times never matches either', () => {
  assert.deepEqual([MORNING_BY, EVENING_FROM], ['07:30', '18:00']);
  const light = [WINTER, ['07:30', '17:59'], ['07:31', '18:00'], SPRING, null];
  const a = build('2026-03-26T08:00:00Z', { a: place('A', Array(5).fill('low'), { light }) }, { dates: ['2026-03-26', '2026-03-27', '2026-03-28', '2026-03-29', '2026-03-30'] });
  const on = (p) => a.dates.filter((d) => dayMatches(a, p, d));
  assert.deepEqual(on(pick('a', { time: 'morning' })), ['2026-03-27', '2026-03-29'], 'sunrise 07:30 counts, 07:31 does not');
  assert.deepEqual(on(pick('a', { time: 'evening' })), ['2026-03-28', '2026-03-29'], 'sunset 18:00 counts, 17:59 does not');
  assert.deepEqual(on(pick('a', { time: 'any' })), a.dates.slice(1), 'any time does not need the daylight times');
  // A weekend morning: both rules at once.
  assert.deepEqual(on(pick('a', { time: 'morning', days: 'weekend' })), ['2026-03-29']);
});

test('the water: at least the choice, on a day with a figure; a place or day without one never matches a water choice', () => {
  const a = build('2026-12-17T08:00:00Z', { a: place('A', Array(5).fill('low')), dry: place('D', Array(5).fill('low'), { water: null }) });
  const on = (p) => DATES.filter((d) => dayMatches(a, p, d));
  assert.deepEqual(on(pick('a', { min_c: 10 })), ['2026-12-18', '2026-12-19', '2026-12-20']);
  assert.deepEqual(on(pick('a', { min_c: 12 })), []);
  assert.deepEqual(on(pick('dry', { min_c: 8 })), []);
  assert.deepEqual(on(pick('dry')), DATES.slice(1), 'no water choice: no figure needed');
  // The example in the brief: low risk, water at least 10 °C, a weekend morning, in spring light.
  const b = build('2026-12-17T08:00:00Z', { a: place('A', ['low', 'low', 'low', 'moderate', 'low'], { light: Array(5).fill(SPRING) }) });
  assert.deepEqual(DATES.filter((d) => dayMatches(b, pick('a', { min_c: 10, days: 'weekend', time: 'morning' }), d)), ['2026-12-19']);
});

test('one a day: a place told today is not told again today, and a day named once is never named again', () => {
  const a = build('2026-12-17T08:00:00Z', { a: place('A', Array(5).fill('low')) });
  const p = pick('a');
  assert.deepEqual(newMatches(a, p, '2026-12-17'), DATES.slice(1));
  const told = afterTold([p, pick('b')], [{ pick: p, dates: DATES.slice(1, 3) }], '2026-12-17');
  assert.deepEqual(told, [{ ...p, last: '2026-12-17', told: ['2026-12-18', '2026-12-19'] }, { ...pick('b'), told: [] }]);
  assert.deepEqual(newMatches(a, told[0], '2026-12-17'), [], 'already told today');
  assert.deepEqual(newMatches(a, told[0], '2026-12-18'), ['2026-12-20', '2026-12-21'], 'the next day: only days not named before');
  // Past days leave the record when it is next written.
  assert.deepEqual(afterTold(told, [{ pick: told[0], dates: ['2026-12-20'] }], '2026-12-19')[0].told, ['2026-12-19', '2026-12-20']);
});

test('the page sending its list again keeps the day last told, and the days named while the choices are unchanged', () => {
  const old = [{ ...pick('a'), last: '2026-12-17', told: ['2026-12-19'] }];
  assert.deepEqual(withKept([pick('a')], old), [{ ...pick('a'), last: '2026-12-17', told: ['2026-12-19'] }]);
  assert.deepEqual(withKept([pick('a', { days: 'weekend' })], old), [{ ...pick('a', { days: 'weekend' }), last: '2026-12-17' }], 'changed: days named before can be named again, but not today');
  assert.deepEqual(withKept([pick('b')], old), [pick('b')]);
  const full = { ...pick('a-1', { max: 'moderate', min_c: 12, days: 'weekend', time: 'evening' }), last: '2026-12-17', told: ['2026-12-19', '2026-12-20'] };
  assert.deepEqual(suitFromMeta(suitMeta(full)), full);
  assert.deepEqual(suitFromMeta(suitMeta(pick('a'))), { ...pick('a'), told: [] });
});

test('messages go between 07:00 and 21:00 UK time, in winter and in summer', () => {
  assert.equal(sendingHours(Date.parse('2026-12-17T06:59:00Z')), false);
  assert.equal(sendingHours(Date.parse('2026-12-17T07:00:00Z')), true);
  assert.equal(sendingHours(Date.parse('2026-12-17T20:59:00Z')), true);
  assert.equal(sendingHours(Date.parse('2026-12-17T21:00:00Z')), false);
  assert.equal(sendingHours(Date.parse('2026-07-01T05:59:00Z')), false, '06:59 BST');
  assert.equal(sendingHours(Date.parse('2026-07-01T06:00:00Z')), true, '07:00 BST');
  assert.equal(sendingHours(Date.parse('2026-07-01T20:00:00Z')), false, '21:00 BST');
});

test('the words: the day, its level with "risk", the figures and the caveat; never safe, clean or an instruction to swim', () => {
  const a = build('2026-12-17T08:00:00Z', { a: place('River Dart, Spitchwick', ['low', 'low', 'moderate', 'low', 'low'], { light: Array(5).fill(SPRING) }),
    b: place('Ilkley', Array(5).fill('low'), { extra: { official: 'EA advice: algae · checked 16 Dec' } }) });
  const one = suitPayload([{ pick: pick('a', { min_c: 10, time: 'morning' }), dates: ['2026-12-19'] }], a, SITE);
  assert.deepEqual(one, { title: 'River Dart, Spitchwick: Saturday matches your alert',
    body: `Saturday 19 December: Moderate risk: sewage spills. Water about 11 °C, give or take 3 °C. Sunrise 06:40. Take more care. ${CAVEAT}`,
    url: `${SITE}spot/a/#day=2026-12-19`, tag: 'dipspot-a-suits-2026-12-19' });
  const two = suitPayload([{ pick: pick('b', { time: 'evening' }), dates: ['2026-12-19', '2026-12-20'] }], a, SITE);
  assert.equal(two.title, 'Ilkley: Saturday and Sunday match your alert');
  assert.match(two.body, /^Official notice shown · Saturday 19 December: Low risk\. Water about 11 °C, give or take 3 °C\. Sunset 15:50\. Sunday 20 December: Low risk\./);
  assert.doesNotMatch(two.body, /Usual care/, 'what to do is given for a single day only');
  const many = suitPayload([{ pick: pick('a'), dates: ['2026-12-18'] }, { pick: pick('b'), dates: ['2026-12-19'] }], a, SITE);
  assert.equal(many.title, 'Days that match your alerts at 2 places');
  assert.equal(many.body, `River Dart, Spitchwick: Fri 18 Dec, Low risk\nOfficial notice shown · Ilkley: Sat 19 Dec, Low risk\n${CAVEAT}`);
  assert.equal(many.url, `${SITE}saved/`);
  for (const m of [one, two, many]) assert.doesNotMatch(`${m.title} ${m.body}`, /\bsafe\b|\bclean\b|go (for a )?swim/i);
});

async function setup(clock = Date.parse('2026-12-17T08:00:00Z')) {
  const kv = new FakeKV(), env = { PUSH: kv, SITE_URL: SITE, ALLOWED_ORIGIN: ORIGIN, ...vapid }, agents = {}, pushes = [], logs = [];
  let alerts;
  const post = async (name, body) => {
    const endpoint = `https://fcm.googleapis.com/fcm/send/${name}`;
    const ua = Object.values(agents).find((x) => x.name === name) ?? makeUserAgent(endpoint); agents[endpoint] = { name, ...ua };
    return handleRequest(new Request('https://push.example/subscribe', { method: 'POST', headers: { Origin: ORIGIN, 'Content-Type': 'application/json' },
      body: JSON.stringify({ subscription: ua.subscription, ...body }) }), env, { now: () => clock });
  };
  const key = (name) => subKey(`https://fcm.googleapis.com/fcm/send/${name}`);
  const record = async (name) => kv.get(await key(name), 'json');
  const fetch = async (url, init) => {
    if (url.startsWith(`${SITE}data/alerts.json`)) return Response.json(alerts);
    const { issued_at, expires_at, ...payload } = agents[url].read(init.body);
    pushes.push({ to: agents[url].name, ...payload });
    return new Response(null, { status: 201 });
  };
  const run = (a) => { if (a) alerts = a; return runCron(env, { fetch, log: (m) => logs.push(m), now: () => clock }); };
  // A new build, ten minutes after it is issued: the run that finds it, then the run that sends.
  const deliver = async (a) => { clock = Date.parse(a.generated_at) + 600e3; const first = await run(a); clock += 120e3; const second = await run(); return { first, second }; };
  return { kv, post, key, record, run, deliver, pushes, logs, at: (x) => { clock = Date.parse(x); } };
}
const issue = (iso, levels, o = {}) => build(iso, { a: place('River Dart, Spitchwick', levels, o), b: place('Ilkley', Array(5).fill('high')) }, o);

test('the choices are kept beside the saved spots, in the record and its metadata, and the Saved page sending its spots leaves them', async () => {
  const t = await setup();
  assert.equal((await t.post('ann', { spots: ['a'], weekly: true })).status, 204);
  assert.equal((await t.post('ann', { suits: [pick('a', { min_c: 10, days: 'weekend' })] })).status, 204);
  let r = await t.record('ann');
  assert.deepEqual([r.spots, r.weekly, r.suits], [['a'], true, [pick('a', { min_c: 10, days: 'weekend' })]]);
  assert.deepEqual(t.kv.meta.get(await t.key('ann')), { s: ['a'], w: 1, m: ['a low 10 weekend any - -'] });
  await t.post('ann', { spots: [] });
  r = await t.record('ann');
  assert.deepEqual([r.spots, r.suits.length], [[], 1], 'a record with choices left is kept');
  await t.post('ann', { suits: [] });
  assert.equal(await t.record('ann'), null, 'nothing left: deleted');
  assert.equal(await (await t.post('bob', { suits: [pick('a', { max: 'high' })] })).text(), 'max must be low risk or moderate risk');
});

test('one message when a coming day matches, then nothing more that day; the next day only days not named before', async () => {
  const t = await setup();
  await t.post('ann', { spots: ['a'], suits: [pick('a', { days: 'weekend' })] });
  await t.deliver(issue('2026-12-16T08:00:00Z', ['high', 'high', 'high', 'high', 'high']));   // the first build: nothing to compare
  let r = await t.deliver(issue('2026-12-17T08:00:00Z', ['low', 'low', 'low', 'high', 'low']));
  assert.deepEqual([r.first.queued, r.second.sent], [1, 1]);
  assert.equal(t.pushes.length, 1);
  assert.equal(t.pushes[0].title, 'River Dart, Spitchwick: Saturday matches your alert');
  assert.ok(t.logs.some((l) => l.endsWith(', 0 alerts to send, 1 days that suit')), t.logs.join('\n'));
  let rec = await t.record('ann');
  assert.deepEqual([rec.suits[0].last, rec.suits[0].told], ['2026-12-17', ['2026-12-19']]);
  assert.deepEqual(rec.spots, ['a'], 'the write keeps the saved spots');
  // Later the same day Sunday becomes low too: the one-a-day limit holds it.
  r = await t.deliver(issue('2026-12-17T14:00:00Z', ['low', 'low', 'low', 'low', 'low']));
  assert.deepEqual([r.first.queued, t.pushes.length], [0, 1]);
  // The next morning: Sunday, and not Saturday again.
  await t.deliver(build('2026-12-18T08:00:00Z', { a: place('River Dart, Spitchwick', ['low', 'low', 'low', 'low', 'low']) },
    { dates: ['2026-12-18', '2026-12-19', '2026-12-20', '2026-12-21', '2026-12-22'] }));
  assert.equal(t.pushes.length, 2);
  assert.equal(t.pushes[1].title, 'River Dart, Spitchwick: Sunday matches your alert');
  rec = await t.record('ann');
  assert.deepEqual([rec.suits[0].last, rec.suits[0].told], ['2026-12-18', ['2026-12-19', '2026-12-20']]);
});

test('no message in the night, nor when the build has not turned it on, nor for a day that stopped matching before sending', async () => {
  const t = await setup();
  await t.post('ann', { suits: [pick('a')] });
  await t.deliver(issue('2026-12-16T08:00:00Z', ['high', 'high', 'high', 'high', 'high']));
  // 02:00: a match, but outside the hours.
  let r = await t.deliver(issue('2026-12-17T01:50:00Z', ['low', 'low', 'low', 'low', 'low']));
  assert.deepEqual([r.first.queued, t.pushes.length], [0, 0]);
  // Switched off in the build.
  r = await t.deliver(issue('2026-12-17T08:00:00Z', ['low', 'low', 'low', 'low', 'low'], { on: false }));
  assert.deepEqual([r.first.queued, t.pushes.length], [0, 0]);
  // Queued, then the next run's forecast has every day high: nothing is sent and nothing is written.
  t.at('2026-12-17T09:10:00Z');
  r = await t.run(issue('2026-12-17T09:00:00Z', ['low', 'low', 'low', 'low', 'low']));
  assert.equal(r.queued, 1);
  t.at('2026-12-17T09:12:00Z');
  r = await t.run(issue('2026-12-17T09:05:00Z', ['high', 'high', 'high', 'high', 'high']));
  assert.equal(t.pushes.length, 0);
  assert.equal((await t.record('ann')).suits[0].last, undefined);
});

test('two places matching in one build are one message; a "back to low risk" for the same record waits a run, not lost', async () => {
  const t = await setup();
  await t.post('ann', { suits: [pick('a'), pick('c')], clears: ['b'] });
  const spots = (bLevel) => ({ a: place('River Dart, Spitchwick', Array(5).fill('low')), c: place('Ilkley', Array(5).fill('low')),
    b: { ...place('Burnsall', Array(5).fill(bLevel)), rank: bLevel === 'low' ? 0 : 2 } });
  await t.deliver({ ...build('2026-12-16T08:00:00Z', spots('high')), clear_alerts: true });
  const r = await t.deliver({ ...build('2026-12-17T08:00:00Z', spots('low')), clear_alerts: true });
  assert.equal(r.first.queued, 2);
  assert.deepEqual([r.second.sent, r.second.queued], [1, 1], 'one writing item per record a run');
  await t.run();
  assert.equal(t.pushes.length, 2);
  const suits = t.pushes.find((p) => p.title.startsWith('Days that match'));
  assert.equal(suits.title, 'Days that match your alerts at 2 places');
  assert.ok(t.pushes.some((p) => p.title === 'Burnsall: back to low risk'));
  const rec = await t.record('ann');
  assert.deepEqual([rec.clears, rec.suits.map((p) => p.last)], [undefined, ['2026-12-17', '2026-12-17']]);
});
