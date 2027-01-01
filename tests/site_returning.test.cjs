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
  assert.deepEqual(plain(R.readPrefs('{"days":[6,6,9,"1"],"max":"high","water":7,"air":10,"wind":25}')), { days: [6], max: 'low', water: 0, air: 10, wind: 24 });   // 25 km/h, a choice kept before the wind was said in mph
});

test('a day matches only when everything asked for is known and met', () => {
  const { P, R, data, spot } = page(), s = spot(HENLEY), p = { days: [6, 0], max: 'low', water: 0, air: 0, wind: 0 }, at = (o, x = s) => R.suits(P, x, SAT, { ...p, ...o }, data, NOW);
  assert.equal(at({}).state, 'match');
  assert.deepEqual(plain(at({ wind: 15, air: 15 })), { state: 'no', why: ['air under 15 °C'] });
  // The most risk they would look at is met by that level and the ones under it, and by nothing over it.
  const LV = ['low', 'moderate', 'high', 'very high'], RISK = [0.05, 0.3, 0.5, 0.9];
  LV.forEach((label, i) => { const x = { ...s, days: s.days.map(d => (d.date === SAT ? { ...d, label, risk: RISK[i] } : d)) };
    assert.equal(at({}, x).state, i ? 'no' : 'match', `low only: ${label}`);
    assert.equal(at({ max: 'moderate' }, x).state, i > 1 ? 'no' : 'match', `moderate at most: ${label}`); });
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
  assert.equal(r.items[1], 'Sunday: forecast down from high to low risk.');
  assert.match(r.when, /^yesterday at /);
  // A day the last look did not have is new, not a change; one said under a watched swim is left out but not called unchanged.
  was.official = null; was.days = was.days.filter(d => d.date !== SAT);
  assert.deepEqual(plain(R.changesOf(P, was, cur, NOW).items), ['Sunday: forecast down from high to low risk.']);
  const k = R.changesOf(P, was, cur, NOW, [SUN]); assert.equal(k.items.length, 0); assert.equal(k.apart, 1);
});

test('a second look on one day: the last look, then the earlier day where nothing has moved since', () => {
  const { P, R, data, spot } = page(), cur = plain(P.briefNote(spot(HENLEY), data, NOW));
  const morning = { ...structuredClone(cur), at: NOW - 6 * 3600e3, forecast: '2026-11-05T12:00:00Z' };
  const before = { ...structuredClone(cur), at: NOW - 864e5, day: '2026-11-04', forecast: '2026-11-04T20:00:00Z' };
  before.days.find(d => d.date === SAT).level = 'moderate';
  const old = R.sinceFor(P, { cur: morning, prev: before }, cur, NOW); assert.match(old.when, /^yesterday/); assert.equal(old.earlier, true);
  // The forecast already seen today, opened again: still yesterday's changes, and not called the last look.
  assert.equal(R.sinceFor(P, { cur, prev: before }, cur, NOW).earlier, true);
  assert.equal(R.sinceFor(P, { cur: before, prev: null }, cur, NOW).earlier, undefined);
  assert.equal(R.sinceWords([old]), ` since ${old.when}`); assert.equal(R.sinceWords([{ when: 'yesterday at 08:00' }]), ' since you looked yesterday at 08:00');
  assert.equal(R.sinceWords([old, { when: 'today at 09:00' }]), ''); assert.equal(R.sinceWords([{ when: 'a' }, { when: 'b' }]), ' since you looked');
  morning.days.find(d => d.date === SAT).level = 'high';
  const r = R.sinceFor(P, { cur: morning, prev: before }, cur, NOW);
  assert.match(r.when, /^today at /); assert.equal(r.items[0], 'Saturday: forecast down from high to low risk.');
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

test('what changed, in the order a swimmer would act on: the notice, a rise, a fall, then the readings', () => {
  const { P, R, data, spot } = page(), cur = plain(P.briefNote(spot(HENLEY), data, NOW));
  const was = { ...structuredClone(cur), at: NOW - 864e5, day: '2026-11-04', forecast: '2026-11-04T20:00:00Z' };
  cur.days = [['2026-11-05', 'low'], ['2026-11-06', 'high'], [SAT, 'low'], [SUN, null]].map(([date, level]) => ({ date, level }));
  was.days = [['2026-11-05', 'moderate'], ['2026-11-06', 'low'], [SAT, 'low'], [SUN, 'low']].map(([date, level]) => ({ date, level }));
  cur.official = 'EA advice against bathing'; cur.water = 9; was.water = 12;
  const r = R.changesOf(P, was, cur, NOW);
  assert.deepEqual(plain(r.items).slice(1, 4), ['Friday: forecast up from low to high risk.', 'Today: forecast down from moderate to low risk.', 'Sunday: no forecast now, low risk when you looked.']);
  assert.match(r.items[0], /^Official notice now shown/); assert.match(r.items[4], /^Water temperature/); assert.equal(r.top, 0);
});

test('weather that moved is said past a set amount, for the days asked about only, after levels and overflows', () => {
  const { P, R, data, spot } = page(), cur = plain(P.briefNote(spot(HENLEY), data, NOW));
  assert.deepEqual(cur.wx.map(d => d.date), cur.days.map(d => d.date)); assert.ok(cur.wx.some(d => Number.isFinite(d.wind)));
  const was = { ...structuredClone(cur), at: NOW - 864e5, day: '2026-11-04', forecast: '2026-11-04T20:00:00Z' }, on = (n, d) => n.wx.find(x => x.date === d);
  Object.assign(on(was, SAT), { wind: 18, air: 9, rain: 2 }); Object.assign(on(cur, SAT), { wind: 34, air: 12, rain: 14 });
  Object.assign(on(was, SUN), { wind: 10, air: null, rain: null }); Object.assign(on(cur, SUN), { wind: 40, air: 9, rain: 30 });
  assert.deepEqual(plain(R.changesOf(P, was, cur, NOW).items), [], 'no days asked about, nothing said');
  assert.deepEqual(plain(R.changesOf(P, was, cur, NOW, [], [SAT]).items), ["Saturday's weather: wind up from 11 to 21\u00a0mph and 2-day rain up from 2 to 14\u00a0mm."]);
  // A figure either look did not have is not compared.
  assert.deepEqual(plain(R.changesOf(P, was, cur, NOW, [], [SUN]).items), ["Sunday's weather: wind up from 6 to 25\u00a0mph."]);
  was.discharging = 0; cur.discharging = 2; was.water = 12; cur.water = 9; cur.days.find(d => d.date === SUN).level = 'high';
  assert.deepEqual(plain(R.changesOf(P, was, cur, NOW, [], [SAT]).items).map(t => t.split(/[: ]/)[0]), ['Sunday', 'Overflows', "Saturday's", 'Water']);
});

test('a note kept before weather was kept still reads, and is not compared on it; a broken one is dropped', () => {
  const { P, R, data, spot } = page(), cur = plain(P.briefNote(spot(HENLEY), data, NOW)), old = { ...structuredClone(cur), at: NOW - 864e5, day: '2026-11-04', forecast: '2026-11-04T20:00:00Z' };
  delete old.wx; delete old.measured; assert.ok(P.briefNoteOK(old)); assert.ok(P.briefNoteOK(cur));
  cur.measured = { c: 7.6, at: NOW, where: 'at Bures Mill' };
  assert.deepEqual(plain(R.changesOf(P, old, cur, NOW, [], [SAT, SUN]).items), []);
  for (const bad of [{ wx: 'x' }, { wx: [{ date: 'x' }] }, { wx: [null] }, { measured: {} }]) assert.equal(P.briefNoteOK({ ...cur, ...bad }), false);
});

test('a new measured water temperature is said once, with where and when, and not beside the estimate it replaced', () => {
  const { P, R, data, spot } = page(), at = NOW - 3600e3, s = { ...spot(HENLEY), water_temp: { temp_c: 7.6, observed_at: new Date(at).toISOString(), where: 'at Bures Mill' } };
  const cur = plain(P.briefNote(s, data, NOW)), was = { ...structuredClone(cur), at: NOW - 864e5, day: '2026-11-04', forecast: '2026-11-04T20:00:00Z', measured: null, water: 10 };
  assert.deepEqual(cur.measured, { c: 7.6, at, where: 'at Bures Mill' });
  const said = plain(R.changesOf(P, was, cur, NOW).items); assert.equal(said.length, 1); assert.match(said[0], /^Water temperature now measured: 7\.6 °C at Bures Mill, at \d\d:\d\d\.$/);
  assert.deepEqual(plain(R.changesOf(P, { ...was, measured: { ...cur.measured, c: 7.4 }, water: 7.4 }, cur, NOW).items), []);
});

test('the greeting is the clock on the device, and the next swimming day is said only when it is near', () => {
  const { R } = page(), g = h => R.greeting(new Date(2026, 11, 22, h, 30).getTime()), five = ['2026-12-22', '2026-12-23', '2026-12-24', '2026-12-25', '2026-12-26'];
  assert.deepEqual([4, 5, 11, 12, 16, 17, 23].map(g), ['Good evening', 'Good morning', 'Good morning', 'Good afternoon', 'Good afternoon', 'Good evening', 'Good evening']);
  assert.equal(R.comingSaid(five, null), 'Sunday enters the forecast tomorrow.');
  assert.equal(R.comingSaid(['2026-12-21', ...five.slice(0, 4)], null), 'Saturday enters the forecast tomorrow.');
  assert.equal(R.comingSaid(five, { days: [1] }), 'Monday enters the forecast in 2 days.');
  assert.equal(R.comingSaid(five, { days: [2] }), '');   // Tuesday is on the page already; next week's is not promised
  assert.equal(R.comingSaid([], null), '');
});

// Home as it is drawn, with places saved and nothing kept from before.
function home(saved, change = s => s, day = '2026-11-05') {
  const p = page(), spots = p.data.spots.map(s => (saved.includes(s.id) ? change(s) : s)), data = { ...p.data, spots }, V = p.ctx.PVReturn;
  V.init({ P: p.P, data: () => data, now: () => NOW, spot: id => spots.find(s => s.id === id), saved: () => saved, add: () => true, note() {}, link: r => `?${new URLSearchParams(r)}`, route: () => ({}), draw() {}, count() {}, alertsChanged() {} });
  return { hello: V.hello(day), html: V.homeSlot(), ids: spots.map(s => s.id) };
}
const ADVICE = [{ line: 'Advice against bathing: pollution risk', publisher: 'Environment Agency', state: 'checked', checked: '2026-11-05', since: '2026-11-05', restricts: true, link: '' }];

test('nothing saved: app.js keeps its own heading, and Home says what a first save gives', () => {
  const h = home([]); assert.equal(h.hello, null); assert.match(h.html, /What has changed/); assert.match(h.html, /data-ret="find"/); assert.doesNotMatch(h.html, /<table/);
});

test('nothing saved but a swim watched: the greeting names the swim, its day and its level', () => {
  const p = page(), s = p.spot(HENLEY), V = p.ctx.PVReturn, kept = [{ id: HENLEY, day: SAT, hour: '09', was: p.ctx.outingWatchRecord(s, SAT, p.data.generated_at, NOW) }];
  p.ctx.localStorage.getItem = k => (k === 'dipcast.watch' ? JSON.stringify(kept) : null);
  const at = change => { V.init({ P: p.P, data: () => p.data, now: () => NOW, spot: id => (id === HENLEY ? { ...s, ...change } : undefined), saved: () => [], add: () => true, note() {}, link: r => `?${new URLSearchParams(r)}`, route: () => ({}), draw() {}, count() {}, alertsChanged() {} }); return V.hello('2026-11-05'); };
  assert.match(at({}).html, /^<b>Your next swim, Saturday 7 November at 09:00: <a href="[^"]*hour=09">[^<]+<\/a>, low risk\.<\/b>/);
  assert.match(at({ official: ADVICE }).html, /official advice against swimming is in place\. Follow it first\./);
  assert.equal(V.hello(SAT), null, 'another day picked: the page keeps its own heading');
});

test('one place: its days in rows. More: the places in rows on one day, every figure under its own heading', () => {
  const one = home([HENLEY]), two = home([HENLEY, LAKE]), rows = h => (h.match(/<th scope="row"/g) || []).length;
  assert.equal(rows(one.html), 5); assert.doesNotMatch(one.html, /ret-tabs/);
  assert.equal(rows(two.html), 2); assert.equal((two.html.match(/data-ret="day"/g) || []).length, 5);
  assert.match(two.html, new RegExp(`data-day="${SAT}" aria-pressed="true"`), 'the first swimming day is picked');
  for (const h of [one, two]) for (const r of h.html.match(/<tr role="row"(?: class="is-advised")?><th scope="row"[\s\S]*?<\/tr>/g)) assert.equal((r.match(/<td /g) || []).length, 5);
  assert.match(two.hello.html, /Today: .*1 with no daily level/);
});

test('a figure nobody has is a dash that says "Not known"', () => {
  const h = home([HENLEY, LAKE], s => ({ ...s, weather: null, water_temp: null, water_temp_est: null, water_temp_days: null }));
  assert.ok((h.html.match(/>Not known</g) || []).length >= 6); assert.doesNotMatch(h.html, /NaN|undefined|null/);
});

test('official advice against swimming leads the briefing and is not counted at a level', () => {
  const two = home([HENLEY, LAKE], s => (s.id === HENLEY ? { ...s, official: ADVICE } : s)), one = home([HENLEY], s => ({ ...s, official: ADVICE }));
  assert.match(two.hello.html, /Today: 1 where swimming is advised against or not permitted/); assert.doesNotMatch(two.hello.html, /at (low|moderate|high)/);
  assert.match(one.hello.html, /^<b>Official advice against swimming is in place here\. Follow it first\./);
  assert.match(two.html, /Official advice:<\/b>/);
});

test('ten places: six rows and a way to the rest; another day picked is named and not briefed', () => {
  const ids = Array.from({ length: 10 }, (_, i) => `p${i}`), p = page(), s0 = p.data.spots.find(s => s.id === HENLEY), V = p.ctx.PVReturn, spots = ids.map(id => ({ ...s0, id, name: `Place ${id}` })), data = { ...p.data, spots };
  V.init({ P: p.P, data: () => data, now: () => NOW, spot: id => spots.find(s => s.id === id), saved: () => ids, add: () => true, note() {}, link: () => '#', route: () => ({}), draw() {}, count() {}, alertsChanged() {} });
  const h = V.homeSlot(); assert.equal((h.match(/<th scope="row"/g) || []).length, 6); assert.match(h, /Show all 10 places/);
  assert.equal(V.hello(SAT).title, 'Your places'); assert.match(V.hello(SAT).html, /^Saturday 7 November\./);
});

test('a notification button says which place and day it is for', () => {
  const { R } = page(); assert.match(R.notifyHtml('off', false, SAT, {}, HENLEY), new RegExp(`data-id="${HENLEY}" data-day="${SAT}"`));
  assert.match(R.notifyHtml('on', true, SAT, {}, HENLEY), new RegExp(`notify-stop" data-id="${HENLEY}" data-day="${SAT}"`));
});

test('away five days or more: the level of the day looked is beside today\'s, never "nothing has changed"', () => {
  const { P, R, data, spot } = page(), cur = plain(P.briefNote(spot(HENLEY), data, NOW));
  const day = n => new Date(Date.parse(cur.day + 'T12:00:00Z') + n * 864e5).toISOString().slice(0, 10);
  const look = (back, level) => ({ ...cur, day: day(-back), at: NOW - back * 864e5, forecast: new Date(Date.parse(cur.forecast) - back * 864e5).toISOString(), days: cur.days.map((d, i) => ({ date: day(i - back), level })), wx: [] });
  const now = level => ({ ...cur, days: cur.days.map(d => ({ ...d, level })) }), said = (back, a, b) => plain(R.sinceFor(P, { cur: look(back, a), prev: null }, now(b), NOW, [], []));
  for (const back of [5, 10]) {
    assert.deepEqual(said(back, 'low', 'very high').items, ['Today: very high risk. It was low risk on the day you looked.']);
    assert.equal(said(back, 'low', 'very high').top, 1);
    assert.equal(said(back, 'high', 'low').top, 2);
    assert.deepEqual(said(back, 'low', 'low').items, []);
  }
  assert.deepEqual(said(4, 'low', 'high').items, ['Today: forecast up from low to high risk.']);   // four days away, today was still in the forecast looked at
});

test('a spill that began and ended between two looks is said, and a hole in the record stops "nothing has changed"', () => {
  const { R } = page(), m = t => Math.floor(t / 6e4), h = 36e5, since = NOW - 72 * h;
  const file = (spills, holes = [], from = NOW - 336 * h) => ({ from: m(from), to: m(NOW), spills, places: { [HENLEY]: { o: spills.map((x, i) => i), h: holes.map(([a, b]) => [m(a), m(b)]) } } });
  const said = f => plain(R.between(f, HENLEY, since, NOW));
  assert.match(said(file([[[m(NOW - 30 * h), m(NOW - 28 * h), 1]]])).line, /^Overflows upstream that spilled and stopped in between: 1, the last /);
  assert.equal(said(file([[[m(NOW - 80 * h), m(NOW - 70 * h), 1]]])).line, '');                                   // began before the look
  assert.equal(said(file([[[m(NOW - 30 * h), m(NOW - 30 * h) + 59, 1]]])).line, '');                              // under an hour
  assert.match(said(file([[[m(NOW - 30 * h), m(NOW - 30 * h) + 30, 1], [m(NOW - 20 * h), m(NOW - 20 * h) + 30, 0]]])).line, /: 1\.$/);   // two pieces; the last end not exact
  assert.equal(said(file([], [[NOW - 40 * h, NOW - 20 * h]])).gap, true);
  assert.equal(said(file([], [[NOW - 100 * h, NOW - 90 * h]])).gap, false);
  assert.equal(said(file([], [], NOW - 48 * h)).gap, true);                                                        // the record starts after the look
  assert.deepEqual(said(null), { line: '', gap: false });
});

// A note of HENLEY now, or of a look `hours` ago, with fields changed.
function looks() {
  const { P, R, data, spot } = page(), cur = plain(P.briefNote(spot(HENLEY), data, NOW));
  const day = n => new Date(Date.parse(cur.day + 'T12:00:00Z') + n * 864e5).toISOString().slice(0, 10);
  const note = (hours, over = {}) => (hours ? { ...cur, at: NOW - hours * 36e5, forecast: new Date(Date.parse(cur.forecast) - hours * 36e5).toISOString(), discharging: null, river: null, water: null, wx: [], ...over }
    : { ...cur, discharging: null, river: null, water: null, wx: [], ...over });
  return { R, PV: P, note, day };
}

test('a spill that started after the look and is still reported is said, and one from before it is not', () => {
  const { R, PV, note } = looks(), m = t => Math.floor(t / 6e4), h = 36e5, since = NOW - 14 * h;
  const file = starts => ({ from: m(NOW - 336 * h), to: m(NOW), spills: [], places: { [HENLEY]: { o: [], h: [], s: starts.map(m) } } });
  const items = f => { const was = note(14), cur = note(0); return plain(R.changesOf(PV, was, cur, NOW, [], [], f)).items; };
  assert.ok(items(file([NOW - 20 * h])).every(t => !/started spilling/.test(t)));
  assert.match(items(file([NOW - 6 * h, since - h]))[0], /^1 overflow upstream started spilling (today|yesterday) at \d\d:\d\d and is still reported spilling\.$/);
  assert.match(items(file([NOW - 6 * h, NOW - 5 * h]))[0], /^2 overflows upstream have started .* the first (today|yesterday) at /);
});

test('rain at the gauge is said only where it is well off the forecast the look showed', () => {
  const { R, PV, note, day } = looks(), yesterday = day(-1);
  const said = (forecast, measured, over = {}) => {
    const was = note(20, { wx: [{ date: yesterday, mm: forecast }] }), cur = note(0);
    const file = { from: 0, to: 0, spills: [], places: { [HENLEY]: { o: [], h: [], g: { n: 'Grimwith', away: '2 miles north-east', d: { [yesterday]: measured }, part: '', ...over } } } };
    return plain(R.changesOf(PV, was, cur, NOW, [], [], file)).items.filter(t => /rain than forecast/.test(t))[0] || '';
  };
  assert.match(said(7, 18), /^More rain than forecast: the gauge at Grimwith, 2 miles north-east, measured 18\u00a0mm yesterday\. The forecast you saw had 7\u00a0mm\.$/);
  assert.equal(said(7, 11), '');                                  // under 5 mm more
  assert.equal(said(30, 40), '');                                 // not half as much again
  assert.match(said(20, 2), /^Less rain than forecast/);
  assert.equal(said(20, 2, { part: yesterday }), '');             // a part day cannot be less
  assert.match(said(7, 18, { part: yesterday }), /measured already 18|measured already/);
  assert.equal(said(undefined, 18), '');                          // an old note with no forecast kept
});

test('a river change is said against the gauge’s usual range', () => {
  const { R, PV, note } = looks();
  const river = (m, over = {}) => ({ river: { m, station: 'Addingham', at: '', low: 0.2, high: 1.2, ...over } });
  const said = (a, b) => plain(R.changesOf(PV, note(14, a), note(0, b), NOW)).items.filter(t => /^River /.test(t))[0] || '';
  assert.equal(said(river(0.5), river(0.6)), '');                                        // 10 cm of a 1 m range
  assert.equal(said(river(0.5), river(0.74)), 'River up 24\u00a0cm at Addingham.');
  assert.match(said(river(1.15), river(1.25)), /^River up 10\u00a0cm at Addingham, now above its usual range\.$/);
  assert.match(said(river(1.3), river(1.0)), /^River down 30\u00a0cm at Addingham, no longer above/);
});

test('weekend hours on Home: only with limits set, and none under a high risk or a warning', () => {
  const run = (limits, label, extra = {}) => {
    const { ctx, R, P, data, spot } = page();
    ctx.localStorage = { getItem: k => (k === 'swimchoose.limits' ? limits : null), setItem() {}, removeItem() {} };
    vm.runInContext(src('preview/swimwindow.js'), ctx);
    const sat = P.dates(data).find(d => new Date(d + 'T12:00:00Z').getUTCDay() === 6), from = Date.parse(`${sat}T09:00:00Z`) / 36e5;
    ctx.PVReturn.init({ P, data: () => data, now: () => NOW, spot, saved: () => [], add: () => true, note() {}, link: () => '#', route: () => ({}), draw() {}, count() {}, alertsChanged() {} });
    const s = { ...spot(HENLEY), official: undefined, flood_alerts: [], danger_note: [], classification: null, days: spot(HENLEY).days.map(d => ({ ...d, label, risk: { low: 0.05, 'very high': 0.9 }[label] })), ...extra };
    const row = [from, [10, 10, 10], [15, 15, 15], [0, 0, 0], [null, null, null]];
    return R.dayHours(ctx.PVWindow, s, sat, row, JSON.parse(limits), NOW);
  };
  const L = '{"wind":12,"dry":true}';
  assert.equal(run(L, 'low'), '9am to 12pm');
  assert.equal(run('{"wind":3}', 'low'), 'no hours fit');
  assert.equal(run(L, 'very high'), 'no hours, very high sewage risk forecast');
  assert.equal(run(L, 'low', { flood_alerts: [{}] }), 'no hours, a flood alert is in force');
});

test('an estimated water temperature is said only where it moved 2 degrees; a reading, 1', () => {
  const { R, PV, note } = looks(), read = c => ({ c, at: NOW, where: 'nearby' });
  const said = (a, b) => plain(R.changesOf(PV, note(14, a), note(0, b), NOW)).items.filter(t => /^Water temperature/.test(t)).length;
  assert.equal(said({ water: 9 }, { water: 8 }), 0);
  assert.equal(said({ water: 10 }, { water: 8 }), 1);
  assert.equal(said({ water: 9, measured: read(9) }, { water: 8, measured: read(8) }), 1);
});

test('a press under "Since you looked" counts once the first day, then once on a later day, by name alone', () => {
  const { ctx, P, data } = page(), kept = {}, sent = [], clicks = [];
  ctx.localStorage = { getItem: k => kept[k] ?? null, setItem(k, v) { kept[k] = v; }, removeItem() {} };
  let now = NOW;
  vm.runInNewContext(`${src('preview/returning.js').match(/const USED = [\s\S]*?\n}/)[0]}\nthis.used = changesUsed;`, Object.assign(clicks, { localStorage: ctx.localStorage, today: () => new Date(now).toISOString().slice(0, 10), count: e => sent.push(e) }));
  clicks.used(); clicks.used(); now += 864e5; clicks.used(); clicks.used();
  assert.deepEqual(sent, ['changes', 'changesback']);
});

test('with a change at a saved place Home says it over the places, once, one line a place', () => {
  const { ctx, P, data, spot } = page(), cur = plain(P.briefNote(spot(HENLEY), data, NOW));
  const was = { ...cur, day: '2026-10-01', at: NOW - 30 * 864e5, forecast: '2026-10-01T06:00:00Z', official: 'EA advice against bathing', days: [], wx: [] };
  ctx.localStorage = { getItem: k => (k === 'dipcast.morning' ? JSON.stringify({ [HENLEY]: { prev: null, cur: was } }) : null), setItem() {}, removeItem() {} };
  const V = ctx.PVReturn;
  V.init({ P, data: () => data, now: () => NOW, spot, saved: () => [HENLEY], add: () => true, note() {}, link: () => '#', route: () => ({}), draw() {}, count() {}, alertsChanged() {} });
  assert.match(V.changedTop(), /ret-changed/);
  assert.doesNotMatch(V.homeSlot(), /ret-changed/);
  assert.doesNotMatch(V.hello(cur.day).html, /Something has changed/);
});

test('each kind of change line is cut to a short headline with a dated day; an unknown one is shown whole', () => {
  const ctx = vm.createContext({});
  vm.runInContext('var noon = iso => new Date(iso + "T12:00:00"), localDay = ms => new Date(ms).toISOString().slice(0, 10), dayName = iso => noon(iso).toLocaleDateString("en-GB", { weekday: "long" });', ctx);
  vm.runInContext(`{ ${src('preview/returning.js').match(/const dated = [\s\S]*?\nfunction shortly[\s\S]*?\n}/)[0]}; this.short = shortly; }`, ctx);
  const r = { day: '2026-12-26', today: '2027-01-01' }, say = t => plain(ctx.short(t, r));
  assert.deepEqual(say('Today: very high risk. It was high risk on the day you looked.'), ['Very high sewage risk today, Fri 1 Jan', 'It was high on Sat 26 Dec, the day you looked']);
  assert.deepEqual(say('Saturday: forecast up from moderate to high risk.'), ['Sat 2 Jan: up to high sewage risk', 'It was moderate when you looked']);
  assert.deepEqual(say('4 overflows upstream have started spilling since you looked and are still reported spilling, the first yesterday at 05:48.'), ['4 overflows upstream started spilling', 'Still reported spilling. The first started yesterday at 05:48']);
  assert.deepEqual(say('1 overflow upstream started spilling today at 05:48 and is still reported spilling.'), ['1 overflow upstream started spilling', 'Still reported spilling. Started today at 05:48']);
  assert.deepEqual(say('Overflows upstream that spilled and stopped in between: at least 3, the last today at 05:00.'), ['At least 3 overflows spilled and stopped', 'Upstream, since you looked. The last ended today at 05:00']);
  assert.deepEqual(say('More rain than forecast: the gauge at Folly Gates, 3 km north, measured 17\u00a0mm yesterday. The forecast you saw had 4\u00a0mm.'), ['17\u00a0mm of rain yesterday', 'Forecast was 4\u00a0mm. Gauge at Folly Gates, 3 km north']);
  assert.deepEqual(say('River up 22\u00a0cm at Countess Way, now above its usual range.'), ['River up 22\u00a0cm', 'At Countess Way, now above its usual range']);
  assert.deepEqual(say('Official notice now shown: X.'), ['Official notice now shown: X.', '']);
});
