// Watch my swims (README.md, "Watch my swims"; src/watch.js): one message when something at a saved place changes, sent
// between 07:00 and 21:00 UK time only, in place of the saved-spot alerts for a browser that asked for it.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { handleRequest, runCron, subKey } from '../src/index.js';
import { LIMITS, MAX_BEACHES, SEA_CAVEAT, changesFor, cleanWatch, compareWatch, watchFor, watchFromMeta, watchMeta, watchOf, wavesAt } from '../src/watch.js';
import { FakeKV, makeUserAgent, makeVapidEnv } from './helpers.js';

const SITE = 'https://swimsignal.example/', ORIGIN = 'https://swimsignal.example';
const vapid = await makeVapidEnv();
const LEVELS = ['low', 'moderate', 'high', 'very high'];
const place = (name, level, extra = {}) => ({ name, rank: LEVELS.indexOf(level), level, headline: `${level[0].toUpperCase()}${level.slice(1)} risk today: sewage spills`,
  action: level === 'low' ? 'Usual care.' : 'Avoid swimming here today.', url: `${SITE}spot/${name.toLowerCase()}/`, ...extra });
const T = (hm, d = 17) => Date.parse(`2026-12-${d}T${hm}:00Z`);   // winter: UK time is UTC
const build = (t, spots, extra = {}) => ({ generated_at: new Date(t).toISOString(), watch_alerts: true, advice_alerts: true, spots, ...extra });
const file = (t, rivers = {}, beaches = {}, d = 17) => ({ generated_at: new Date(t).toISOString(), dates: [`2026-12-${d}`, `2026-12-${d + 1}`], rivers, beaches });
const all = { river: true, ease: true, waves: 1, beaches: ['sea'] };
// Builds one after another: [time, spots, watch.json], and what changed at the last.
const run = (...steps) => { let state = null, changes; for (const [t, spots, w = file(t)] of steps) ({ state, changes } = compareWatch(state, build(t, spots), w, t)); return { state, changes }; };

test('what a page may send, and how it is kept in the key\'s metadata', () => {
  assert.deepEqual(cleanWatch({ ...all, extra: 1 }), all);
  assert.equal(cleanWatch(null), null);
  assert.throws(() => cleanWatch([]), /watch must be an object or null/);
  assert.throws(() => cleanWatch({ ...all, river: 1 }), /must be true or false/);
  assert.throws(() => cleanWatch({ ...all, waves: 1.5 }), /waves must be 0 or one of 0\.5, 1/);
  assert.throws(() => cleanWatch({ ...all, beaches: ['a b'] }), /bad beach id/);
  assert.throws(() => cleanWatch({ ...all, beaches: ['a', 'a'] }), /same beach twice/);
  assert.throws(() => cleanWatch({ ...all, beaches: Array.from({ length: MAX_BEACHES + 1 }, (_, i) => `b${i}`) }), /at most 50 beaches/);
  for (const w of [all, { river: false, ease: false, waves: 0, beaches: [] }]) assert.deepEqual(watchFromMeta(watchMeta(w)), w);
  assert.equal(watchOf({ watch: { broken: true } }), null);
  assert.equal(watchOf({}), null);
});

test('pollution: a rise to high, a step from high to very high, and nothing for a level that stays, dips a little or is missing', () => {
  const at = (...levels) => run(...levels.map((l, i) => [T('08:00') + i * 3600e3, { a: l ? place('A', l) : { name: 'A', rank: -1, level: 'no forecast' } }])).changes.spots;
  assert.deepEqual(at('high'), {}, 'the first look records and says nothing');
  assert.deepEqual(at('low', 'high'), { a: { up: true } });
  assert.deepEqual(at('low', 'moderate'), {});
  assert.deepEqual(at('high', 'very high'), { a: { up: true } }, 'the only rise a place rated poor can have');
  assert.deepEqual(at('low', 'high', 'very high'), { a: { up: true } }, 'worse is told even within the quiet 20 hours');
  assert.deepEqual(at('low', 'high', 'moderate', 'high'), {}, 'back over the line within 20 hours');
  assert.deepEqual(at('low', 'very high', 'high', 'very high'), {}, 'the same very high again');
  assert.deepEqual(at('low', 'high', 'very high', 'moderate', 'high'), {}, 'back and forth within 20 hours');
  assert.deepEqual(at('low', 'high', 'very high', 'moderate', 'high', 'very high'), {}, 'very high was told of already');
  assert.deepEqual(at('low', 'high', 'moderate', 'very high'), { a: { up: true } }, 'only high was told of');
  assert.deepEqual(at('low', 'high', null, 'high'), {}, 'a build with no level changes nothing');
  assert.deepEqual(run([T('08:00'), { a: place('A', 'low') }], [T('09:00'), { a: place('A', 'high') }], [T('12:00', 18), { a: place('A', 'low') }], [T('13:00', 18), { a: place('A', 'high') }]).changes.spots,
    { a: { up: true } }, 'the next day it is told again');
  assert.deepEqual(run([T('08:00'), { a: place('A', 'low') }], [T('09:00'), { a: place('A', 'low'), b: place('B', 'very high') }]).changes.spots, {}, 'a place not seen before');
});

test('back to low risk: only after a rise that was told, only at low, and not while official advice restricts swimming', () => {
  const steps = (...x) => run(...x.map((s, i) => [T('08:00') + i * 3600e3, { a: s }])).changes.spots;
  const low = place('A', 'low'), high = place('A', 'high');
  assert.deepEqual(steps(low, high, low), { a: { low: true } });
  assert.deepEqual(steps(low, high, place('A', 'moderate')), {});
  assert.deepEqual(steps(high, low), {}, 'high since before the first look: it was never told');
  assert.deepEqual(steps(low, high, low, low), {}, 'once');
  const shut = place('A', 'low', { official: 'EA advice against bathing', official_restricts: true });
  assert.equal(steps(low, high, shut).a.low, undefined);
  assert.deepEqual(steps(low, high, shut, low), { a: { low: true } }, 'told when the advice goes');
});

test('official advice: when it is new or changes, never when it lifts', () => {
  const s = (official) => ({ a: place('A', 'low', official ? { official } : {}) });
  const first = run([T('08:00'), s()], [T('09:00'), s('EA advice against bathing')]).changes.spots.a;
  assert.ok(first.advice.length > 0);
  assert.deepEqual(run([T('08:00'), s('EA advice against bathing')], [T('09:00'), s()]).changes.spots, {});
  assert.deepEqual(run([T('08:00'), s('x advice')], [T('09:00'), s('x advice')]).changes.spots, {});
});

test('the river: rising fast, then high; a new flood alert once; what could not be read is not taken for calm', () => {
  const s = { a: place('A', 'low') }, go = (...rows) => run(...rows.map((r, i) => [T('08:00') + i * 3600e3, s, r === null ? null : file(0, r ? { a: r } : {})])).changes.spots;
  assert.deepEqual(go(0, { word: 'rising fast' }), { a: { river: 'rising fast' } });
  assert.deepEqual(go(0, { word: 'rising fast' }, { word: 'high' }), { a: { river: 'high' } });
  assert.deepEqual(go(0, { word: 'high' }, { word: 'rising fast' }), {});
  assert.deepEqual(go(0, { word: 'high' }, 0, { word: 'high' }), {}, 'once in 20 hours');
  const alert = { floods: ['Flood alert: Upper A'] }, both = { floods: ['Flood alert: Upper A', 'Flood warning: A at Mill'] };
  assert.deepEqual(go(0, alert), { a: { flood: alert.floods } });
  assert.deepEqual(go(0, alert, both), { a: { flood: ['Flood warning: A at Mill'] } });
  assert.deepEqual(go(alert, { unread: true }, alert), {}, 'the flood service did not answer in between');
  assert.deepEqual(go({ word: 'high', ...alert }, null, { word: 'high', ...alert }), {}, 'no watch.json in between');
  assert.deepEqual(go(0, 0), {});
});

test('waves: over the height picked, and back under it by a margin; after 18:00 only tomorrow counts', () => {
  assert.deepEqual(LIMITS, [0.5, 1]);
  const sea = (...m) => ({ sea: { name: 'Bay', m } }), go = (...rows) => run(...rows.map(([t, m]) => [t, {}, file(0, {}, m ? sea(...m) : {})])).changes.beaches;
  assert.deepEqual(go([T('08:00'), [0.4, 0.4]], [T('10:00'), [0.4, 1.0]]), { sea: { over: [0.5, 1], under: [] } });
  assert.deepEqual(go([T('08:00'), [1.2, 1.2]], [T('10:00'), [0.9, 0.9]]), {}, 'a little under is not eased');
  assert.deepEqual(go([T('08:00'), [1.2, 1.2]], [T('10:00'), [0.7, 0.7]]), { sea: { over: [], under: [1] } });
  assert.deepEqual(go([T('08:00'), [1.2, 0.2]], [T('18:00'), [1.2, 0.2]]), { sea: { over: [], under: [0.5, 1] } }, 'today is over');
  assert.deepEqual(go([T('08:00'), [0.2, 0.2]], [T('10:00'), null], [T('11:00'), [1.1, 0.2]]), { sea: { over: [0.5, 1], under: [] } }, 'a build without figures keeps the last');
  assert.equal(wavesAt(file(0, {}, sea(null, null)), 'sea', T('08:00')), null);
  assert.equal(wavesAt(file(0, {}, sea(1, null)), 'sea', T('19:00')), null, 'nothing left to say of today');
});

test('a browser hears only what it chose, at places it saved', () => {
  const changes = { spots: { a: { up: true, river: 'high', flood: ['F'], low: true }, b: { low: true } }, beaches: { sea: { over: [0.5], under: [1] } } };
  assert.deepEqual(changesFor(changes, ['a'], { river: false, ease: false, waves: 0, beaches: [] }), { spots: { a: { up: true } } });
  assert.deepEqual(changesFor(changes, ['b'], { river: true, ease: false, waves: 1, beaches: ['sea'] }), null);
  assert.deepEqual(changesFor(changes, ['b'], all), { spots: { b: { low: true } }, beaches: { sea: 'under' } });
  assert.deepEqual(changesFor(changes, [], { ...all, waves: 0.5, ease: false }), { beaches: { sea: 'over' } });
  assert.equal(changesFor(changes, ['c'], { ...all, beaches: [] }), null);
});

test('the words: what changed first, the page\'s own headline and action, what the figure does not cover; never safe, clean or an instruction to swim', () => {
  const t = T('09:00'), record = { spots: ['a', 'b', 'c'], watch: all };
  const a = build(t, { a: place('A', 'very high', { clears: 'The spills should have passed by Saturday 22:47.' }), b: place('B', 'low'), c: place('C', 'moderate') });
  const w = file(t, { a: { word: 'high', station: 'Mill', floods: ['Flood alert: Upper A'] }, c: { word: 'rising fast', rise_m: 0.42, station: 'Weir' } }, { sea: { name: 'Bay', m: [0.6, 1.3] } });
  const say = (watch) => watchFor(a, w, SITE, t)(record, { watch });
  const up = say({ spots: { a: { up: true } } });
  assert.equal(up.title, 'A: very high pollution risk');
  assert.equal(up.body, 'Very high risk today: sewage spills. Avoid swimming here today. The spills should have passed by Saturday 22:47.');
  assert.equal(up.url, `${SITE}spot/a/`);
  const river = say({ spots: { c: { river: 'rising fast' } } });
  assert.equal(river.title, 'C: river rising fast');
  assert.equal(river.body, 'The river is rising fast: up 0.42 m in the last six hours at Weir. Pollution risk is moderate.', 'river news alone still says the level');
  const low = say({ spots: { b: { low: true } } });
  assert.equal(low.title, 'B: back to low risk');
  assert.match(low.body, /A forecast, not a water test/);
  const sea = say({ beaches: { sea: 'over' } });
  assert.deepEqual([sea.title, sea.body, sea.url], ['Bay: waves 1 m or more', `Highest forecast between 7 am and 7 pm: 0.6 m today, 1.3 m tomorrow. ${SEA_CAVEAT}`, `${SITE}water/sea/`]);
  const many = say({ spots: { a: { up: true, flood: ['Flood alert: Upper A'] }, b: { low: true } }, beaches: { sea: 'over' } });
  assert.equal(many.title, 'Changes at 3 of your places');
  assert.deepEqual(many.body.split('\n').slice(0, 3), ['A: very high pollution risk, flood alert or warning.', 'Bay: waves 1 m or more, 1.3 m at the highest.', 'B: back to low risk.'], 'good news last');
  assert.equal(many.url, `${SITE}saved/`);
  for (const m of [up, river, low, sea, many]) assert.doesNotMatch(`${m.title} ${m.body}`, /\bsafe\b|\bclean\b|go (for a )?swim|good to swim/i);
  // Checked again when it is sent: what no longer holds, was taken off the list or was switched off is left out.
  assert.equal(say({ spots: { b: { up: true } } }), null);
  assert.equal(say({ beaches: { sea: 'under' } }), null);
  assert.equal(watchFor(a, w, SITE, t)({ spots: ['b'], watch: all }, { watch: { spots: { a: { up: true } } } }), null);
  assert.equal(watchFor(a, w, SITE, t)({ ...record, watch: { ...all, ease: false } }, { watch: { spots: { b: { low: true } } } }), null);
  assert.equal(watchFor(a, w, SITE, t)({ spots: ['a'] }, { watch: { spots: { a: { up: true } } } }), null, 'turned off since');
  // Many places: whole lines only, and the rest counted.
  const names = Object.fromEntries(Array.from({ length: 30 }, (_, i) => [`s${i}`, place(`A place with quite a long name ${i}`, 'high')]));
  const lots = watchFor(build(t, names), w, SITE, t)({ spots: Object.keys(names), watch: all }, { watch: { spots: Object.fromEntries(Object.keys(names).map((k) => [k, { up: true }])) } });
  assert.ok(lots.body.length <= 640, `${lots.body.length}`);
  assert.match(lots.body, /And \d+ more on your Saved page\./);
});

// The whole Worker, with a fake push service: nothing leaves this machine.
async function world(t0) {
  const kv = new FakeKV(), env = { PUSH: kv, SITE_URL: SITE, ALLOWED_ORIGIN: ORIGIN, ...vapid }, got = [], agents = {}, asked = [];
  const w = { kv, env, got, asked, t: t0, alerts: null, watch: null, watchStatus: 200 };
  const fetcher = async (url, init) => {
    if (String(url).startsWith(`${SITE}data/alerts.json`)) return Response.json(w.alerts);
    if (String(url).startsWith(`${SITE}data/watch.json`)) { asked.push(w.t); return w.watchStatus === 200 ? Response.json(w.watch) : new Response('', { status: w.watchStatus }); }
    const a = agents[String(url)]; got.push({ to: a.name, at: w.t, ...a.read(new Uint8Array(await new Response(init.body).arrayBuffer())) });
    return new Response('', { status: 201 });
  };
  const deps = { fetch: fetcher, now: () => w.t, log: () => {} };
  w.post = async (name, body) => {
    const endpoint = `https://fcm.googleapis.com/fcm/send/${name}`; agents[endpoint] ??= { name, ...makeUserAgent(endpoint) };
    const res = await handleRequest(new Request('https://push.example/subscribe', { method: 'POST', headers: { Origin: ORIGIN, 'Content-Type': 'application/json' },
      body: JSON.stringify({ subscription: agents[endpoint].subscription, ...body }) }), env, deps);
    assert.ok(res.ok, await res.text()); return subKey(endpoint);
  };
  // The cron every two minutes, n times from a time, with a build there (or the last one again).
  w.at = async (t, spots, { rivers, beaches, extra, runs = 4 } = {}) => {
    if (spots) { w.alerts = build(t, spots, extra); w.watch = file(t, rivers, beaches, new Date(t).getUTCDate()); }
    got.length = 0; for (let i = 0; i < runs; i++) { w.t = t + i * 120e3; await runCron(env, deps); }
    return got.map((m) => `${m.to}: ${m.title}`);
  };
  return w;
}

test('end to end: the watcher and an ordinary browser each hear once, of the same rise', async () => {
  const w = await world(T('08:00'));
  const key = await w.post('watcher', { spots: ['a'], weekly: false, watch: { ...all } });
  await w.post('plain', { spots: ['a'] });
  assert.deepEqual(w.kv.meta.get(key).v, [1, 1, 1, 'sea']);
  assert.deepEqual(await w.at(T('08:00'), { a: place('A', 'low') }, { beaches: { sea: { name: 'Bay', m: [0.2, 0.3] } } }), []);
  const rose = await w.at(T('10:00'), { a: place('A', 'high') }, { beaches: { sea: { name: 'Bay', m: [0.2, 1.3] } } });
  assert.equal(rose.length, 2);
  assert.ok(rose.includes('watcher: Changes at 2 of your places'), rose.join());
  assert.deepEqual(await w.at(T('11:00'), { a: place('A', 'very high') }, { beaches: { sea: { name: 'Bay', m: [0.2, 1.3] } } }), ['watcher: A: very high pollution risk'], 'the step the ordinary alert does not tell');
  assert.deepEqual(await w.at(T('11:30'), null), [], 'the same build again');
});

test('the night: held until 07:00, judged on the newest forecast then; one that has gone by sends nothing', async () => {
  const w = await world(T('20:00'));
  await w.post('watcher', { spots: ['a', 'b'], watch: { ...all, ease: false } });
  const low = place('A', 'low'), b = place('B', 'low');
  await w.at(T('20:00'), { a: low, b });
  assert.deepEqual(await w.at(T('23:00'), { a: place('A', 'high'), b: place('B', 'high') }), []);
  assert.deepEqual(await w.at(T('05:00', 18), { a: low, b: place('B', 'high') }), []);
  assert.deepEqual(await w.at(T('06:58', 18), null, { runs: 1 }), []);
  assert.deepEqual(await w.at(T('07:00', 18), null), ['watcher: B: high pollution risk']);
});

test('off without the build\'s flag: the watcher then gets the ordinary alert, at any hour', async () => {
  const w = await world(T('02:00')), extra = { watch_alerts: undefined };
  await w.post('watcher', { spots: ['a'], watch: all });
  await w.at(T('02:00'), { a: place('A', 'low') }, { extra });
  assert.equal((await w.at(T('03:00'), { a: place('A', 'high') }, { extra })).length, 1);
  assert.equal(w.asked.length, 0, 'watch.json is not asked for');
  assert.equal(await w.kv.get('watchstate'), null);
});

test('no watch.json: it waits, then sends the pollution message without it', async () => {
  const w = await world(T('08:00')); w.watchStatus = 404;
  await w.post('watcher', { spots: ['a'], watch: all });
  await w.at(T('09:00'), { a: place('A', 'low') }); await w.at(T('09:46'), null);
  assert.deepEqual(await w.at(T('10:00'), { a: place('A', 'high') }), []);
  assert.deepEqual(await w.at(T('10:46'), null), ['watcher: A: high pollution risk']);
});

test('turning it off, and what a request leaves out', async () => {
  const w = await world(T('08:00'));
  const key = await w.post('x', { spots: ['a'], watch: all });
  await w.post('x', { spots: ['a', 'b'], weekly: true });
  assert.deepEqual((await w.kv.get(key, 'json')).watch, all, 'the saved list sent again keeps it');
  await w.post('x', { watch: null });
  const r = await w.kv.get(key, 'json');
  assert.deepEqual([r.spots, r.weekly, r.watch], [['a', 'b'], true, undefined]);
  await w.post('x', { spots: [], watch: { ...all, beaches: [] , waves: 0 } });
  assert.equal(await w.kv.get(key), null, 'nothing left to watch');
  await w.post('x', { spots: [], watch: all });
  assert.ok(await w.kv.get(key), 'beaches alone are enough');
});

test('a record too big for its metadata is read, and gets the same message once', async () => {
  const w = await world(T('08:00')), many = Array.from({ length: 60 }, (_, i) => `place-number-${i}-long`);
  const key = await w.post('big', { spots: ['a', ...many], watch: all });
  assert.equal(w.kv.meta.get(key), undefined);
  await w.at(T('08:00'), { a: place('A', 'low') });
  assert.deepEqual(await w.at(T('09:00'), { a: place('A', 'high') }), ['big: A: high pollution risk']);
});

test('a run cut short after the queue was written still sends once', async () => {
  const w = await world(T('08:00'));
  await w.post('x', { spots: ['a'], watch: all });
  await w.at(T('08:00'), { a: place('A', 'low') });
  const put = w.kv.put.bind(w.kv); w.kv.put = async (k, ...r) => { if (k === 'watchstate') throw new Error('KV down'); return put(k, ...r); };
  w.alerts = build(T('09:00'), { a: place('A', 'high') }); w.watch = file(T('09:00')); w.t = T('09:00');
  await runCron(w.env, { fetch: async () => Response.json(w.alerts), now: () => w.t, log: () => {} }).catch(() => {});
  w.kv.put = put;
  assert.deepEqual(await w.at(T('09:10'), null), ['x: A: high pollution risk']);
});
