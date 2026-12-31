import { test } from 'node:test';
import assert from 'node:assert/strict';
import { handleRequest, runCron, subKey } from '../src/index.js';
import { cleanDates, dateFor, dateNews, dayLevels, dayOf, eveningOf, noticesOf } from '../src/dates.js';
import { noticeKey } from '../src/shared.js';
import { FakeKV, makeUserAgent, makeVapidEnv } from './helpers.js';

const SITE = 'https://swimsignal.example/', ORIGIN = 'https://swimsignal.example';
const vapid = await makeVapidEnv();

// The sentences as scripts/alerts.js writes them: `words`, and each day [level, headline, action].
const WORDS = ['Low risk', 'Usual care: cover cuts, try not to swallow water and wash your hands before eating.',
  'Moderate risk: sewage spills', 'Take more care: young children, older people and anyone with a weakened immune system may want a lower-risk day or spot.',
  'High risk: sewage spills', 'Better to choose a lower-risk day or spot. If you do swim, try not to swallow any water.'];
const DAY = { low: ['low', 0, 1], moderate: ['moderate', 2, 3], high: ['high', 4, 5] };
const addDays = (iso, n) => { const d = new Date(iso + 'T00:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
// A build issued at 06:00 UK time on `first`, whose five days start then. levels: {spot: [five levels or null]}.
function build(first, levels = {}) {
  const dates = [0, 1, 2, 3, 4].map((n) => addDays(first, n));
  const daily = (id, name) => ({ name, rank: 0, level: 'low', headline: 'Low risk for the next five days', action: WORDS[1], url: `${SITE}spot/${id}/`,
    days: (levels[id] ?? ['low', 'low', 'low', 'low', 'low']).map((l) => (l ? DAY[l] : null)) });
  return { generated_at: `${first}T05:00:00.000Z`, dates, words: WORDS, spots: {
    a: daily('a', 'Wharfe at Cromwheel, Ilkley'), b: daily('b', 'Thames at Henley'),
    c: { name: 'Semerwater', rank: -1, level: 'no overflows', headline: 'No sewage risk from monitored overflows',
      action: 'After heavy rain, wait a couple of days before swimming if you can.', url: `${SITE}spot/c/` } } };
}
const at = (iso) => Date.parse(`${iso}T05:10:00Z`);   // ten minutes after that day's build
// A later build on `first`, issued at `hour` UTC (in June, an hour behind UK time).
const later = (first, hour, levels) => ({ ...build(first, levels), generated_at: `${first}T${String(hour).padStart(2, '0')}:00:00.000Z` });

async function setup({ clock = at('2027-06-07'), status = () => 201 } = {}) {
  const kv = new FakeKV();
  const env = { PUSH: kv, SITE_URL: SITE, ALLOWED_ORIGIN: ORIGIN, ...vapid };
  const agents = {};
  const post = async (path, name, body) => {
    if (!agents[name]) { const ua = makeUserAgent(`https://fcm.googleapis.com/fcm/send/${name}`); agents[name] = ua; agents[ua.subscription.endpoint] = { name, ...ua }; }
    return handleRequest(new Request(`https://push.example/${path}`, { method: 'POST', headers: { Origin: ORIGIN, 'Content-Type': 'application/json' },
      body: JSON.stringify(path === 'unsubscribe' ? { endpoint: agents[name].subscription.endpoint } : { subscription: agents[name].subscription, ...body }) }), env, { now: () => clock });
  };
  const subscribe = async (name, body) => { const res = await post('subscribe', name, body); assert.equal(res.status, 204, await res.text()); };
  const pushes = [], logs = [];
  let alerts;
  const fetch = async (url, init) => {
    if (url.startsWith(`${SITE}data/alerts.json`)) return Response.json(alerts);
    const agent = agents[url];
    const { issued_at, expires_at, ...payload } = agent.read(init.body);
    pushes.push({ to: agent.name, payload, issued_at });
    return new Response(null, { status: status(agent.name) });
  };
  const run = (a) => { if (a) alerts = a; return runCron(env, { fetch, log: (m) => logs.push(m), now: () => clock }); };
  // A new build: the run that finds the news and queues it, then the run two minutes later that sends.
  const deliver = async (a) => { const first = await run(a); clock += 120e3; const second = await run(); return { first, second }; };
  const key = (name) => subKey(`https://fcm.googleapis.com/fcm/send/${name}`);
  const record = async (name) => kv.get(await key(name), 'json');
  return { kv, env, post, subscribe, run, deliver, pushes, logs, key, record, at: (t) => { clock = t; } };
}

test('a page subscribes with dates; the app\'s requests, which never send dates, keep them', async () => {
  const t = await setup();
  await t.subscribe('ann', { spots: ['b'], weekly: true });
  // The organisers' page sends the dates alone: the saved spots and the weekly note stay.
  await t.subscribe('ann', { dates: [{ spot: 'a', date: '2027-06-12' }, { spot: 'c', date: '2027-07-01' }] });
  let r = await t.record('ann');
  assert.deepEqual([r.spots, r.weekly, r.dates], [['b'], true, [{ spot: 'a', date: '2027-06-12' }, { spot: 'c', date: '2027-07-01' }]]);
  assert.deepEqual(t.kv.meta.get(await t.key('ann')), { s: ['b'], w: 1, d: ['a 2027-06-12', 'c 2027-07-01'] });
  // The app sends its spots again, without dates: the dates stay; without weekly: the note is off, as always.
  await t.subscribe('ann', { spots: ['b', 'c'] });
  r = await t.record('ann');
  assert.deepEqual([r.spots, 'weekly' in r, r.dates.length], [['b', 'c'], false, 2]);
  // Removing every saved spot keeps a record that still has dates; with none left either, it goes.
  await t.subscribe('ann', { spots: [] });
  assert.deepEqual((await t.record('ann')).spots, []);
  assert.deepEqual(t.kv.meta.get(await t.key('ann')), { s: [], d: ['a 2027-06-12', 'c 2027-07-01'] });
  await t.subscribe('ann', { dates: [] });
  assert.equal(await t.record('ann'), null);
  // A browser with no record yet may ask about a date alone.
  await t.subscribe('bob', { dates: [{ spot: 'a', date: '2027-06-12' }] });
  assert.deepEqual(await t.record('bob').then((x) => [x.spots, x.dates]), [[], [{ spot: 'a', date: '2027-06-12' }]]);
  // Turning alerts off deletes everything, dates too.
  assert.equal((await t.post('unsubscribe', 'bob')).status, 204);
  assert.equal(await t.record('bob'), null);
});

test('dates are checked: none passed, none over 400 days ahead, at most 10, each a real date and a listed kind of id', async () => {
  const t = await setup({ clock: Date.parse('2027-06-07T22:30:00Z') });   // 23:30 in the UK: still 7 June there
  const refuse = async (body, why) => { const res = await t.post('subscribe', 'ann', body); assert.equal(res.status, 400, why); assert.match(await res.text(), why); };
  await refuse({ dates: [{ spot: 'a', date: '2027-06-06' }] }, /that date has passed/);
  await refuse({ dates: [{ spot: 'a', date: addDays('2027-06-07', 401) }] }, /more than 400 days ahead/);
  await refuse({ dates: Array.from({ length: 11 }, (_, i) => ({ spot: 'a', date: addDays('2027-06-08', i) })) }, /at most 10 dates/);
  await refuse({ dates: [{ spot: 'a', date: '2027-02-30' }] }, /yyyy-mm-dd/);
  await refuse({ dates: [{ spot: 'a', date: '12/06/2027' }] }, /yyyy-mm-dd/);
  await refuse({ dates: [{ spot: 'a b', date: '2027-06-12' }] }, /bad spot id/);
  await refuse({ dates: [{ spot: 'a', date: '2027-06-12' }, { spot: 'a', date: '2027-06-12' }] }, /twice/);
  await refuse({ dates: 'a 2027-06-12' }, /dates must be an array/);
  await refuse({}, /spots must be an array/);   // neither: as an old page's mistake was answered
  await t.subscribe('ann', { dates: [{ spot: 'a', date: '2027-06-07' }, { spot: 'a', date: addDays('2027-06-07', 400) },
    ...Array.from({ length: 8 }, (_, i) => ({ spot: 'b', date: addDays('2027-06-08', i) }))] });
  assert.equal((await t.record('ann')).dates.length, 10);
  // Only the two fields are kept.
  assert.deepEqual(cleanDates([{ spot: 'a', date: '2027-06-12', note: 'x' }], '2027-06-07'), [{ spot: 'a', date: '2027-06-12' }]);
});

test('the day the date enters the forecast, one notice with its level and what to do; then a move to or from high at the evening check', async () => {
  const t = await setup();
  await t.subscribe('ann', { dates: [{ spot: 'a', date: '2027-06-12' }] });
  await t.subscribe('bob', { spots: ['a'] });                                  // saved the spot, asked about no date
  await t.subscribe('cat', { dates: [{ spot: 'a', date: '2027-06-13' }] });    // a later day
  await t.run(build('2027-06-07'));                                              // first run: state only
  assert.equal(t.pushes.length, 0);
  assert.deepEqual((await t.kv.get('state', 'json')).days.a, { '2027-06-07': 'low', '2027-06-08': 'low', '2027-06-09': 'low', '2027-06-10': 'low', '2027-06-11': 'low' });
  // The next morning's build reaches Saturday 12 June.
  t.at(at('2027-06-08'));
  const { first, second } = await t.deliver(build('2027-06-08', { a: ['low', 'low', 'low', 'low', 'moderate'] }));
  assert.deepEqual([first.queued, second.sent, second.queued], [1, 1, 0]);
  assert.ok(t.logs.includes('cron: 2027-06-08T05:00:00.000Z: 0 spots rose to high, 0 alerts to send, 1 date notices'));
  assert.deepEqual(t.pushes.map((p) => p.to), ['ann']);
  assert.deepEqual(t.pushes[0].payload, {
    title: 'Wharfe at Cromwheel, Ilkley · Saturday 12 June',
    body: `Moderate risk: sewage spills. ${WORDS[3]} This is the first forecast for this day, and it can change.`,
    url: `${SITE}spot/a/#day=2027-06-12`, tag: 'dipspot-a-2027-06-12-moderate' });
  assert.equal(t.pushes[0].issued_at, '2027-06-08T05:00:00.000Z');
  // A later build the same day: Saturday, four days off, rises to high. It waits for the evening.
  const risen = { a: ['low', 'low', 'low', 'low', 'high'] };
  t.at(Date.parse('2027-06-08T09:10:00Z'));
  assert.equal((await t.deliver(later('2027-06-08', 9, risen))).first.queued, 0);
  // The first build from 18:00 UK time tells it, against the level last told.
  t.at(Date.parse('2027-06-08T17:10:00Z'));
  await t.deliver(later('2027-06-08', 17, risen));
  assert.equal(t.pushes.length, 2);
  assert.deepEqual(t.pushes[1].payload, {
    title: 'Wharfe at Cromwheel, Ilkley · Saturday 12 June',
    body: `High risk: sewage spills. Was moderate risk. ${WORDS[5]}`,
    url: `${SITE}spot/a/#day=2027-06-12`, tag: 'dipspot-a-2027-06-12-high' });
  // Back down the next morning: a fall waits for the evening too. 13 June enters the forecast: told at once.
  t.at(at('2027-06-09'));
  await t.deliver(build('2027-06-09'));
  assert.deepEqual(t.pushes.slice(2).map((p) => p.to), ['cat']);
  t.at(Date.parse('2027-06-09T17:10:00Z'));
  await t.deliver(later('2027-06-09', 17));
  assert.equal(t.pushes.length, 4);
  assert.deepEqual([t.pushes[3].to, t.pushes[3].payload.body], ['ann', `Low risk. Was high risk. ${WORDS[1]}`]);
  assert.deepEqual(t.pushes.slice(0, 2).map((p) => p.to), ['ann', 'ann']);
});

test('no notice when the day\'s level is unchanged, nor when its rain forecast is late for one build', async () => {
  const t = await setup();
  await t.subscribe('ann', { dates: [{ spot: 'a', date: '2027-06-10' }] });
  await t.run(build('2027-06-07', { a: ['low', 'low', 'low', 'moderate', 'low'] }));   // already in the forecast when asked
  for (const [h, levels] of [[9, ['low', 'low', 'low', 'moderate', 'low']], [13, ['low', 'low', 'low', null, 'low']], [17, ['low', 'low', 'low', 'moderate', 'low']]]) {
    const hh = String(h).padStart(2, '0');
    t.at(Date.parse(`2027-06-07T${hh}:10:00Z`));
    const r = await t.run({ ...build('2027-06-07', { a: levels }), generated_at: `2027-06-07T${hh}:00:00.000Z` });
    assert.equal(r.queued, 0, `${h}:00`);
  }
  assert.equal(t.pushes.length, 0);
  assert.equal(await t.kv.get('queue'), null);
});

test('a pair is forgotten after its date: the record loses it, or goes if nothing is left', async () => {
  const t = await setup();
  await t.subscribe('ann', { spots: ['b'], dates: [{ spot: 'a', date: '2027-06-08' }, { spot: 'a', date: '2027-06-20' }] });
  await t.subscribe('bob', { dates: [{ spot: 'a', date: '2027-06-08' }] });
  await t.run(build('2027-06-07'));
  t.at(at('2027-06-09'));   // 8 June has passed; the new build has news (11 to 13 June)
  await t.run(build('2027-06-09'));
  const ann = await t.record('ann');
  assert.deepEqual([ann.spots, ann.dates], [['b'], [{ spot: 'a', date: '2027-06-20' }]]);
  assert.deepEqual(t.kv.meta.get(await t.key('ann')), { s: ['b'], d: ['a 2027-06-20'] });
  assert.equal(await t.record('bob'), null);
  assert.ok(t.logs.includes('dates: forgot past dates in 2 records'));
  // A page sending its old list again cannot bring a passed date back.
  const res = await t.post('subscribe', 'ann', { dates: [{ spot: 'a', date: '2027-06-08' }] });
  assert.equal(res.status, 400);
  // The app's request without dates drops any that have passed while it is about it.
  await t.kv.put(await t.key('ann'), JSON.stringify({ ...ann, dates: [{ spot: 'a', date: '2027-06-01' }, { spot: 'a', date: '2027-06-20' }] }));
  await t.subscribe('ann', { spots: ['b'] });
  assert.deepEqual((await t.record('ann')).dates, [{ spot: 'a', date: '2027-06-20' }]);
});

test('records and builds from before dates work as they did', async () => {
  const t = await setup();
  // An old record, written by the Worker before dates, and an old alerts.json without `dates`.
  const ua = makeUserAgent('https://fcm.googleapis.com/fcm/send/old');
  await t.kv.put(await subKey(ua.subscription.endpoint), JSON.stringify({ subscription: ua.subscription, spots: ['a'], updated: 'x' }), { metadata: { s: ['a'] } });
  const old = (gen, rank) => ({ generated_at: gen, spots: { a: { name: 'Wharfe', rank, level: rank >= 2 ? 'high' : 'low', headline: 'h', url: `${SITE}spot/a/` } } });
  await t.run(old('2027-06-07T05:00:00.000Z', 0));
  assert.deepEqual(await t.kv.get('state', 'json'), { generated_at: '2027-06-07T05:00:00.000Z', ranks: { a: 0 } });   // no days
  assert.deepEqual(dayLevels(old('x', 0)), {});
  assert.equal(dayOf(old('x', 0), 'a', '2027-06-07'), null);
  // A new build with days: the old record asked about no date, so it hears only its high-risk alert.
  t.at(Date.parse('2027-06-07T09:10:00Z'));
  const risen = { ...build('2027-06-07', { a: ['high', 'high', 'low', 'low', 'low'] }), generated_at: '2027-06-07T09:00:00.000Z' };
  risen.spots.a = { ...risen.spots.a, rank: 2, level: 'high', headline: 'High risk today: sewage spills', action: WORDS[5] };
  const agents = { [ua.subscription.endpoint]: ua };
  const pushes = [];
  const fetch = async (url, init) => url.startsWith(SITE) ? Response.json(risen) : (pushes.push(agents[url].read(init.body)), new Response(null, { status: 201 }));
  await runCron(t.env, { fetch, log: () => {}, now: () => Date.parse('2027-06-07T09:10:00Z') });
  await runCron(t.env, { fetch, log: () => {}, now: () => Date.parse('2027-06-07T09:12:00Z') });
  assert.deepEqual(pushes.map((p) => [p.title, p.tag]), [['Wharfe at Cromwheel, Ilkley', 'dipspot-a']]);
  // An old subscribe body (spots, weekly) is answered as before.
  const res = await handleRequest(new Request('https://push.example/subscribe', { method: 'POST', headers: { Origin: ORIGIN },
    body: JSON.stringify({ subscription: ua.subscription, spots: ['a'], weekly: true }) }), t.env);
  assert.equal(res.status, 204);
  assert.deepEqual(t.kv.meta.get(await subKey(ua.subscription.endpoint)), { s: ['a'], w: 1 });
  assert.equal('dates' in JSON.parse(t.kv.map.get(await subKey(ua.subscription.endpoint))), false);
});

test('several dates with news in one build make one notice; a pair dropped or changed back before sending is skipped', async () => {
  const t = await setup();
  await t.subscribe('ann', { dates: [{ spot: 'a', date: '2027-06-12' }, { spot: 'c', date: '2027-06-12' }, { spot: 'b', date: '2027-06-12' }] });
  await t.subscribe('bob', { dates: [{ spot: 'a', date: '2027-06-12' }] });
  await t.run(build('2027-06-07'));
  t.at(at('2027-06-08'));
  const b8 = build('2027-06-08', { a: ['low', 'low', 'low', 'low', 'moderate'], b: ['low', 'low', 'low', 'low', null] });   // b has no level yet
  const queued = await t.run(b8);
  assert.equal(queued.queued, 2);
  await t.subscribe('bob', { dates: [] });   // bob stops it before it goes
  t.at(at('2027-06-08') + 120e3);
  await t.run();
  assert.deepEqual(t.pushes.map((p) => p.to), ['ann']);
  assert.deepEqual(t.pushes[0].payload, { title: 'New forecasts for 2 of your dates',
    body: 'Wharfe at Cromwheel, Ilkley · Sat 12 Jun: Moderate risk: sewage spills.\nSemerwater · Sat 12 Jun: No sewage risk from monitored overflows.',
    url: `${SITE}spot/a/#day=2027-06-12`, tag: 'dipspot-dates-2027-06-08T05:00:00.000Z' });
  // Queued as a change, then changed back in the build that sends it: nothing to say.
  t.at(Date.parse('2027-06-08T17:10:00Z'));
  const nob = ['low', 'low', 'low', 'low', null];
  assert.equal((await t.run(later('2027-06-08', 17, { a: ['low', 'low', 'low', 'low', 'high'], b: nob }))).queued, 1);
  t.at(Date.parse('2027-06-08T17:12:00Z'));
  const r = await t.run({ ...later('2027-06-08', 17, { a: ['low', 'low', 'low', 'low', 'moderate'], b: nob }), generated_at: '2027-06-08T17:01:00.000Z' });
  assert.deepEqual([r.sent, r.queued], [0, 0]);
  assert.equal(t.pushes.length, 1);
});

test('the news is decided from the levels alone: new days, changed days, and days with no level', () => {
  const prev = dayLevels(build('2027-06-07', { a: ['low', 'low', 'low', 'moderate', null] }));
  assert.deepEqual(prev.a, { '2027-06-07': 'low', '2027-06-08': 'low', '2027-06-09': 'low', '2027-06-10': 'moderate' });
  assert.deepEqual(prev.c['2027-06-11'], 'no overflows');
  const next = build('2027-06-08', { a: ['low', 'low', 'high', null, 'low'] });
  const news = dateNews(next, prev, undefined, { evening: true });
  // 10 June changed; 11 June has no level in either build; 12 June is new.
  assert.deepEqual([...news].filter(([k]) => k.startsWith('a ')), [['a 2027-06-10', { from: 'moderate' }], ['a 2027-06-12', { from: null }]]);
  assert.deepEqual(dayLevels(next, prev).a, { '2027-06-08': 'low', '2027-06-09': 'low', '2027-06-10': 'high', '2027-06-12': 'low' });
  // A day missing from one build keeps its last level, so it is not new in the next.
  const gap = dayLevels(build('2027-06-08', { a: ['low', null, 'high', null, 'low'] }), dayLevels(next, prev));
  assert.equal(gap.a['2027-06-09'], 'low');
  assert.equal(dateNews(build('2027-06-08', { a: ['low', 'low', 'high', null, 'low'] }), gap).has('a 2027-06-09'), false);
});

test('date notices share the alerts\' queue: SENDS_PER_RUN a run, and no KV write for each one told', async () => {
  const t = await setup();
  for (let i = 0; i < 20; i++) await t.subscribe(`u${String(i).padStart(2, '0')}`, { dates: [{ spot: 'a', date: '2027-06-12' }] });
  await t.run(build('2027-06-07'));
  t.at(at('2027-06-08'));
  const writes = [];
  for (let i = 0; i < 4; i++) {
    const before = t.kv.writes, r = await t.run(i === 0 ? build('2027-06-08') : undefined);
    writes.push([r.sent, r.queued, t.kv.writes - before]);
    t.at(at('2027-06-08') + (i + 1) * 120e3);
  }
  // Queue and state; then the queue after each batch (deleted when empty); then nothing.
  assert.deepEqual(writes, [[0, 20, 2], [15, 5, 1], [5, 0, 1], [0, 0, 0]]);
  assert.equal(new Set(t.pushes.map((p) => p.to)).size, 20);
  // A build with nothing new for anyone lists no keys.
  t.at(Date.parse('2027-06-08T09:10:00Z'));
  let listed = 0; const list = t.kv.list.bind(t.kv); t.kv.list = (o) => { listed++; return list(o); };
  await t.run({ ...build('2027-06-08'), generated_at: '2027-06-08T09:00:00.000Z' });
  assert.equal(listed, 0);
});

// Official advice (#379, #392), as scripts/alerts.js writes `official`: the brief with its check.
const NOTICE = 'EA advice against bathing (harmful algae) · since 19 Jun';
const advised = (b, id, brief) => ({ ...b, spots: { ...b.spots, [id]: { ...b.spots[id], official: brief } } });

test('noticeKey: the notice without its check, so a re-check or a stale check is the same notice', () => {
  assert.equal(noticeKey({ official: `${NOTICE} · checked 26 Oct` }), NOTICE);
  assert.equal(noticeKey({ official: `${NOTICE} · not re-checked since 19 Oct` }), NOTICE);
  assert.equal(noticeKey({ official: `${NOTICE} · checked 27 Oct · 1 more` }), `${NOTICE} · 1 more`);
  for (const s of [{}, { official: '' }, { official: 3 }, null]) assert.equal(noticeKey(s), '');
});

test('a notice appearing, lifting or changing is news on each day already seen, at the same level', () => {
  const prev = dayLevels(build('2027-06-07'));
  const plain = build('2027-06-08');
  const on = advised(plain, 'a', `${NOTICE} · checked 8 Jun`);
  // Before notices were kept (a state from the last Worker): nothing about notices is news.
  assert.equal([...dateNews(on, prev, undefined).keys()].filter((k) => k.startsWith('a ') && k !== 'a 2027-06-12').length, 0);
  assert.equal(noticesOf({ spots: on.spots }), null);   // an alerts.json from before dates keeps none
  assert.deepEqual(noticesOf(on), { a: NOTICE });
  // Appears: the four days already seen are news, with the notice before (none); 12 June is only new.
  const news = dateNews(on, prev, noticesOf(plain));
  assert.deepEqual([...news].filter(([k]) => k.startsWith('a ')), [
    ['a 2027-06-08', { from: 'low', notice: '' }], ['a 2027-06-09', { from: 'low', notice: '' }],
    ['a 2027-06-10', { from: 'low', notice: '' }], ['a 2027-06-11', { from: 'low', notice: '' }], ['a 2027-06-12', { from: null }]]);
  assert.equal([...news.keys()].some((k) => k.startsWith('b ') && k !== 'b 2027-06-12'), false);
  // Re-checked, or gone stale: the same notice, nothing to say.
  const seen = dayLevels(on, prev);
  for (const brief of [`${NOTICE} · checked 9 Jun`, `${NOTICE} · not re-checked since 8 Jun`]) {
    assert.equal(dateNews(advised(build('2027-06-08'), 'a', brief), seen, noticesOf(on)).size, 0);
  }
  // Lifted, and changed.
  assert.deepEqual(dateNews(plain, seen, noticesOf(on)).get('a 2027-06-09'), { from: 'low', notice: NOTICE });
  const other = advised(plain, 'a', 'EA advice against bathing (pollution incident) · since 8 Jun · checked 8 Jun');
  assert.deepEqual(dateNews(other, seen, noticesOf(on)).get('a 2027-06-09'), { from: 'low', notice: NOTICE });
  // A level change and a notice together: one entry with both.
  const both = advised(build('2027-06-08', { a: ['low', 'high', 'low', 'low', 'low'] }), 'a', `${NOTICE} · checked 8 Jun`);
  assert.deepEqual(dateNews(both, prev, noticesOf(plain)).get('a 2027-06-09'), { from: 'low', notice: '' });
});

test('the cron tells who asked when a notice appears and when it lifts; a re-check sends nothing', async () => {
  const t = await setup();
  await t.subscribe('ann', { dates: [{ spot: 'a', date: '2027-06-10' }] });
  await t.subscribe('bob', { dates: [{ spot: 'b', date: '2027-06-10' }] });
  await t.run(build('2027-06-07'));
  t.at(at('2027-06-08'));
  const on = advised(build('2027-06-08'), 'a', `${NOTICE} · checked 8 Jun`);
  const r = await t.deliver(on);
  assert.deepEqual([r.first.queued, r.second.sent], [1, 1]);
  assert.deepEqual(t.pushes.map((p) => p.to), ['ann']);
  const p = t.pushes[0].payload;
  assert.equal(p.title, 'Wharfe at Cromwheel, Ilkley · Thursday 10 June');
  assert.ok(p.body.startsWith('Official notice shown · Low risk.'), p.body);
  assert.ok(p.body.includes('An official notice is new since the last forecast.'), p.body);
  assert.ok(!p.body.includes('Was low risk'), p.body);
  assert.match(p.tag, /^dipspot-a-2027-06-10-low-n[0-9a-f]{8}$/);
  assert.deepEqual((await t.kv.get('state', 'json')).notices, { a: NOTICE });
  // The next build re-checks it: the same notice, nothing queued.
  t.at(Date.parse('2027-06-08T09:10:00Z'));
  assert.equal((await t.run({ ...advised(build('2027-06-08'), 'a', `${NOTICE} · checked 9 Jun`), generated_at: '2027-06-08T09:00:00.000Z' })).queued, 0);
  // Lifted: told again, under a tag of its own, so it does not silently replace the first.
  t.at(Date.parse('2027-06-08T13:10:00Z'));
  await t.deliver({ ...build('2027-06-08'), generated_at: '2027-06-08T13:00:00.000Z' });
  assert.equal(t.pushes.length, 2);
  const lifted = t.pushes[1].payload;
  assert.ok(lifted.body.startsWith('Low risk.'), lifted.body);
  assert.ok(lifted.body.includes('The official notice shown before is no longer shown.'), lifted.body);
  assert.notEqual(lifted.tag, p.tag);
  assert.deepEqual((await t.kv.get('state', 'json')).notices, {});
});

test('a queued notice is dropped if the notice is back as it was before sending', () => {
  const plain = build('2027-06-08'), record = { dates: [{ spot: 'a', date: '2027-06-10' }] };
  const item = { dates: [{ spot: 'a', date: '2027-06-10', from: 'low', notice: '' }] };
  assert.equal(dateFor(plain, SITE)(record, item), null);
  const msg = dateFor(advised(plain, 'a', `${NOTICE} · checked 8 Jun`), SITE)(record, item);
  assert.ok(msg.body.includes('An official notice is new since the last forecast.'));
  // In a list of several dates, the line says so too.
  const two = { dates: [...item.dates, { spot: 'b', date: '2027-06-10', from: 'low', notice: '' }] };
  const both = advised(advised(plain, 'a', `${NOTICE} · checked 8 Jun`), 'b', `${NOTICE} · checked 8 Jun`);
  const list = dateFor(both, SITE)({ dates: [{ spot: 'a', date: '2027-06-10' }, { spot: 'b', date: '2027-06-10' }] }, two);
  assert.equal(list.title, 'New forecasts for 2 of your dates');
  assert.equal(list.body.split('\n').filter((l) => l.includes('An official notice is new since the last forecast.')).length, 2);
});

// Builds in turn, each ten minutes after it is issued: how many date notices each queues. days: five levels for spot a.
async function queuedBy(t, builds) {
  const out = [];
  for (const [first, hour, days] of builds) {
    t.at(Date.parse(`${first}T${String(hour).padStart(2, '0')}:10:00Z`));
    out.push((await t.deliver(later(first, hour, { a: days }))).first.queued);
  }
  return out;
}
const L = 'low', M = 'moderate', H = 'high', V = ['very high', 2, 3];
const day5 = (level) => [L, L, L, L, level];

test('a rise to high today or tomorrow is told at once; further off, or a fall, waits for the evening', async () => {
  for (const [date, now] of [['2027-06-07', 1], ['2027-06-08', 1], ['2027-06-09', 0]]) {
    const t = await setup();
    await t.subscribe('ann', { dates: [{ spot: 'a', date }] });
    const j = Number(date.slice(-2)) - 7;
    const days = (level) => [0, 1, 2, 3, 4].map((n) => (n === j ? level : L));
    // 09:00 UK: first run. 11:00: rises to high. 13:00: falls back.
    assert.deepEqual(await queuedBy(t, [['2027-06-07', 8, days(L)], ['2027-06-07', 10, days(H)], ['2027-06-07', 12, days(L)]]), [0, now, 0], date);
    // The evening: told of the fall if it was told of the rise; a rise that fell back unsent is never sent.
    assert.deepEqual(await queuedBy(t, [['2027-06-07', 17, days(L)]]), [now], date);
  }
});

test('low and moderate count as one step, and only the first build from 18:00 UK time is the evening check', async () => {
  const t = await setup();
  await t.subscribe('ann', { dates: [{ spot: 'a', date: '2027-06-11' }] });
  assert.deepEqual(await queuedBy(t, [['2027-06-07', 8, day5(L)],
    ['2027-06-07', 16, day5(M)],    // 17:00 UK
    ['2027-06-07', 17, day5(M)],    // 18:00: the check; low to moderate is not news
    ['2027-06-07', 19, day5(H)],    // after the check: waits for the next evening
    ['2027-06-08', 8, [L, L, L, H, L]], ['2027-06-08', 17, [L, L, L, H, L]]]), [0, 0, 0, 0, 0, 1]);
  assert.equal(t.pushes[0].payload.body, `High risk: sewage spills. Was low risk. ${WORDS[5]}`);
});

test('high to very high is a step of its own', () => {
  const build5 = (level) => ({ ...build('2027-06-07'), spots: { a: { ...build('2027-06-07').spots.a, days: [level, level, level, level, level] } } });
  const held = dayLevels(build5(DAY.high));
  assert.equal(dateNews(build5(V), held).size, 0);
  assert.equal(dateNews(build5(V), held, undefined, { soon: '2027-06-08' }).size, 2);
  assert.equal(dateNews(build5(V), held, undefined, { evening: true }).size, 5);
});

test('the evening is 18:00 UK time on either side of a clock change', () => {
  const of = (iso) => eveningOf(Date.parse(iso));
  assert.deepEqual([of('2027-03-27T17:59:00Z'), of('2027-03-27T18:00:00Z')], ['2027-03-26', '2027-03-27']);   // GMT
  assert.deepEqual([of('2027-03-28T16:59:00Z'), of('2027-03-28T17:00:00Z')], ['2027-03-27', '2027-03-28']);   // BST
  assert.deepEqual([of('2027-10-31T17:59:00Z'), of('2027-10-31T18:00:00Z')], ['2027-10-30', '2027-10-31']);   // GMT again
});

test('a state from the last Worker records the evening and does not check on its first build', async () => {
  const t = await setup();
  await t.subscribe('ann', { dates: [{ spot: 'a', date: '2027-06-11' }] });
  await t.run(build('2027-06-07'));
  const { checked, ...old } = await t.kv.get('state', 'json');
  assert.equal(checked, '2027-06-06');
  await t.kv.put('state', JSON.stringify(old));
  assert.deepEqual(await queuedBy(t, [['2027-06-07', 19, day5(H)], ['2027-06-08', 17, [L, L, L, H, L]]]), [0, 1]);
});
