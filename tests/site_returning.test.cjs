// Coming back (preview/returning.js; docs/RETURNING-2026-12.md): the rules behind "What has changed", the swimming days,
// what suits you and watched swims. model.js's own functions are used, so a level here is the page's.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const SITE = path.join(__dirname, '../src/dipcast/site');
const lite = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/smoke/data/spots-lite.json'), 'utf8'));
const NOW = Date.parse(lite.generated_at) + 2 * 3600e3, src = f => fs.readFileSync(path.join(SITE, f), 'utf8');
const plain = v => JSON.parse(JSON.stringify(v));

function page(at = NOW) {
  const ctx = vm.createContext({ console, URL, URLSearchParams, Intl, setTimeout, clearTimeout, localStorage: { getItem: () => null, setItem() {}, removeItem() {} } });
  ctx.window = ctx; vm.runInContext(`Date.now = () => ${at}; { const D = Date; Date = class extends D { constructor(...a) { super(...(a.length ? a : [${at}])); } static now() { return ${at}; } }; }`, ctx);
  for (const f of ['levels.js', 'eatoday.js', 'experience.js', 'since.js', 'outingwatch.js', 'preview/model.js', 'preview/returning.js']) vm.runInContext(src(f), ctx, { filename: f });
  ctx.LITE = structuredClone(lite); const data = vm.runInContext('PV.prepare(LITE, Date.now())', ctx);
  return { ctx, P: ctx.PV, R: ctx.PVReturn.rules, data, spot: id => data.spots.find(s => s.id === id) };
}
const SAT = '2026-11-07', SUN = '2026-11-08', HENLEY = 'thames-henley', LAKE = 'bw-ukk1302-11760';

test('preferences: read back safely, and nothing kept is "not set"', () => {
  const { R } = page();
  for (const t of [null, '', 'x{', '[]', '{}', '{"days":1}']) assert.equal(R.readPrefs(t), null, String(t));
  assert.deepEqual(plain(R.readPrefs('{"days":[6,6,9,"1"],"max":"high","water":7,"air":10,"wind":25}')), { days: [6], max: 'low', water: 0, air: 10, wind: 25 });
});

test('a day matches only when everything asked for is known and met', () => {
  const { P, R, data, spot } = page(), s = spot(HENLEY), p = { days: [6, 0], max: 'low', water: 0, air: 0, wind: 0 }, at = (o, x = s) => R.suits(P, x, SAT, { ...p, ...o }, data, NOW);
  assert.equal(at({}).state, 'match');
  assert.deepEqual(plain(at({ wind: 15, air: 15 })), { state: 'no', why: ['air under 15 °C'] });
  assert.deepEqual(plain(at({ water: 8 })), { state: 'unknown', why: ['water temperature'] });
  assert.equal(at({}, { ...s, weather: null }).state, 'match');
  assert.deepEqual(plain(at({ air: 5, wind: 40 }, { ...s, weather: null }).why), ['air temperature', 'wind forecast']);
  // No daily level (no monitored overflow upstream) is unknown, never "low"; so is a day the forecast lost.
  assert.deepEqual(plain(at({}, spot(LAKE))), { state: 'unknown', why: ['pollution forecast'] });
  assert.equal(at({}, { ...s, days: s.days.filter(d => d.date !== SAT) }).state, 'unknown');
  // Something known to fail is a "no", whatever else is missing.
  assert.equal(at({ water: 8, air: 15 }).state, 'no');
});

test('official advice against swimming is never compared, so it can never match', () => {
  const { P, R, data, spot } = page();
  const s = { ...spot(HENLEY), official: [{ line: 'Advice against bathing: pollution risk', publisher: 'Environment Agency', state: 'checked', checked: '2026-11-05', since: '2026-11-05', restricts: true, link: '' }] };
  assert.equal(R.suits(P, s, SAT, R.PREFS, data, NOW).state, 'advice');
  assert.equal(R.suitsSaid({ state: 'advice', why: [] }), '');
});

test('what changed: a later day that moved is said, with both levels; the same or an older forecast compares nothing', () => {
  const { P, R, data, spot } = page(), cur = plain(P.briefNote(spot(HENLEY), data, NOW));
  const was = { ...structuredClone(cur), at: NOW - 864e5, day: '2026-11-04', forecast: '2026-11-04T20:00:00Z' };
  assert.equal(R.changesOf(P, cur, cur, NOW), null);
  assert.equal(R.changesOf(P, { ...was, forecast: '2026-11-06T00:00:00Z' }, cur, NOW), null);
  assert.deepEqual(plain(R.changesOf(P, was, cur, NOW).items), []);
  was.days.find(d => d.date === SUN).level = 'high'; was.official = 'EA advice against bathing';
  const r = R.changesOf(P, was, cur, NOW);
  assert.match(r.items[0], /not an all-clear/, 'the notice first');
  assert.equal(r.items[1], 'Sunday: low risk now, high risk then.');
  assert.match(r.when, /^yesterday at /);
  // A day the last look did not have is new, not a change; one said under a watched swim is left out but not called unchanged.
  was.official = null; was.days = was.days.filter(d => d.date !== SAT);
  assert.deepEqual(plain(R.changesOf(P, was, cur, NOW).items), ['Sunday: low risk now, high risk then.']);
  const k = R.changesOf(P, was, cur, NOW, [SUN]); assert.equal(k.items.length, 0); assert.equal(k.apart, 1);
});

test('a second look on one day: the last look, then the earlier day where nothing has moved since', () => {
  const { P, R, data, spot } = page(), cur = plain(P.briefNote(spot(HENLEY), data, NOW));
  const morning = { ...structuredClone(cur), at: NOW - 6 * 3600e3, forecast: '2026-11-05T12:00:00Z' };
  const before = { ...structuredClone(cur), at: NOW - 864e5, day: '2026-11-04', forecast: '2026-11-04T20:00:00Z' };
  before.days.find(d => d.date === SAT).level = 'moderate';
  assert.match(R.sinceFor(P, { cur: morning, prev: before }, cur, NOW).when, /^yesterday/);
  morning.days.find(d => d.date === SAT).level = 'high';
  const r = R.sinceFor(P, { cur: morning, prev: before }, cur, NOW);
  assert.match(r.when, /^today at /); assert.equal(r.items[0], 'Saturday: low risk now, high risk then.');
  assert.equal(R.sinceFor(P, null, cur, NOW), null);
});

test('the swimming days are the chosen days the forecast has, at most three', () => {
  const { R } = page(), d = ['2026-11-05', '2026-11-06', SAT, SUN, '2026-11-09'];
  assert.deepEqual(plain(R.swimDays(d, null)), [SAT, SUN]);
  assert.deepEqual(plain(R.swimDays(d, { days: [0, 1, 2, 3, 4, 5, 6] })), d.slice(0, 3));
  assert.deepEqual(plain(R.swimDays(d, { days: [2] })), []);
});

test('watched swims: passed days, doubles and unreadable records are dropped; soonest first', () => {
  const { R } = page(), w = (id, day) => ({ id, day, was: { id } }), ok = () => true, rd = (v, t = '2026-11-06') => plain(R.readWatches(JSON.stringify(v), t, ok)).map(x => `${x.id} ${x.day}`);
  assert.deepEqual(rd([w('a', SUN), w('a', SAT), w('a', SAT), w('b', '2026-11-05'), { id: 'c', day: SAT }, null]), [`a ${SAT}`, `a ${SUN}`]);
  assert.deepEqual(rd('nonsense'), []);
  assert.deepEqual(plain(R.readWatches('{', SAT, ok)), []);
  assert.equal(R.readWatches(JSON.stringify([w('a', SAT)]), SAT, () => false).length, 0);
});

test('notifications: what is sent is said before the browser is asked, and nothing is offered where it cannot work', () => {
  const { R } = page(), where = { inApp: 'Facebook' }, no = /data-ret="notify/;
  assert.match(R.notifyHtml('off', false, SAT, where), /data-ret="notify-ask"/);
  assert.doesNotMatch(R.notifyHtml('off', false, SAT, where), /notify-on/);
  assert.match(R.notifyHtml('on', true, SAT, where), /notify-stop/);
  assert.match(R.notifyHtml('inapp', false, SAT, where), /Facebook app's browser/);
  for (const st of ['ios', 'inapp', 'blocked', 'cannot', 'none']) assert.doesNotMatch(R.notifyHtml(st, false, SAT, where), no, st);
});

test('the words never call a place or a day safe or clean', () => {
  const text = src('preview/returning.js').split('\n').filter(l => !/^\s*\/\//.test(l)).join('\n');
  assert.doesNotMatch(text.replace('does not mean the water is clean', ''), /\b(safe|clean|swimmable)\b/i);
});

test('counting: three names, sent only once the switch is on, which waits for the Worker to take them', () => {
  const js = src('preview/returning.js'), worker = fs.readFileSync(path.join(__dirname, '../actions/src/index.js'), 'utf8');
  const names = [...js.matchAll(/(?<![.\w])count\('(\w+)'/g)].map(m => m[1]).sort();
  assert.deepEqual(names, ['prefs', 'savedback', 'watch']);
  const on = /^const COUNT_RETURNING = true;$/m.test(js), events = worker.match(/export const EVENTS = \[([^\]]+)\]/)[1];
  for (const n of names) assert.equal(events.includes(`'${n}'`), on, `${n}: the switch and the Worker's list change together`);
});

test('a return is counted once a day for a browser, and never on the day a place is first shown', () => {
  const k = day => ({ cur: { day } }), back = page().R.cameBack;
  assert.equal(back({}, ['a'], ['a'], '2026-12-21'), false);                                                       // saved just now
  assert.equal(back({ a: k('2026-12-21') }, ['a'], ['a'], '2026-12-21'), false);                                   // a second look today
  assert.equal(back({ a: k('2026-12-20') }, ['a'], ['a'], '2026-12-21'), true);
  assert.equal(back({ a: k('2026-12-20') }, ['a'], [], '2026-12-21'), false);                                      // no saved place on the page
  assert.equal(back({ a: k('2026-12-21'), b: k('2026-12-19') }, ['a', 'b'], ['a', 'b'], '2026-12-21'), false);     // a's page this morning, Home now
});
