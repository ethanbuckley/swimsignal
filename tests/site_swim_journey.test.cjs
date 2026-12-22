// One swim from start to finish (docs/SWIM-JOURNEY-2026-12.md): the hour in the address and in every link, the weather at
// that hour beside each place, what counts as a change, and places side by side.
const { test } = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const SITE = path.join(__dirname, '../src/dipcast/site'), src = f => fs.readFileSync(path.join(SITE, f), 'utf8');
const lite = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/smoke/data/spots-lite.json'), 'utf8'));
const NOW = Date.parse(lite.generated_at) + 2 * 3600e3, SAT = '2026-11-07', HENLEY = 'thames-henley', LAKE = 'bw-ukk1302-11760';
const plain = v => JSON.parse(JSON.stringify(v)), words = h => h.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
const START = '2026-11-05T12:00Z', N = 144;
const file = (over = {}, hourly = {}) => { const fill = v => Array.from({ length: N }, () => v);
  return { schema: 'swimsignal.hourly-weather', id: HENLEY, made_at: lite.generated_at, start: START, hours: N, coarse_from: 48, runs: {}, light: [{ date: SAT, sunrise: '07:05', sunset: '16:20' }],
    hourly: { wind: fill(14), from: fill(270), gust: fill(25), rain: fill(0), chance: fill(0), air: fill(9), cloud: fill(50), uv: fill(0), ...hourly }, ...over }; };
function page(at = NOW, kept = {}) {
  const store = { ...kept }, ctx = vm.createContext({ console, fetch: () => Promise.reject(new Error('no network here')), URL, URLSearchParams, Intl, setTimeout, clearTimeout, localStorage: { getItem: k => store[k] ?? null, setItem(k, v) { store[k] = v; }, removeItem(k) { delete store[k]; } } });
  ctx.window = ctx; vm.runInContext(`{ const D = Date; Date = class extends D { constructor(...a) { super(...(a.length ? a : [${at}])); } static now() { return ${at}; } }; }`, ctx);
  for (const f of ['levels.js', 'eatoday.js', 'experience.js', 'since.js', 'outingwatch.js', 'plan.js', 'preview/model.js', 'preview/hours.js', 'preview/journey.js', 'preview/returning.js']) vm.runInContext(src(f), ctx, { filename: f });
  ctx.LITE = structuredClone(lite); const data = vm.runInContext('PV.prepare(LITE, Date.now())', ctx), spot = id => data.spots.find(s => s.id === id), api = { drawn: 0 };
  ctx.PVReturn.init({ P: ctx.PV, data: () => data, now: () => at, spot, saved: () => [], add: () => true, note() {}, link: r => ctx.PV.queryFor(r), route: () => ({}), draw() { api.drawn++; }, count(e) { api.count = [...(api.count || []), e]; }, alertsChanged() {} });
  return { ctx, P: ctx.PV, J: ctx.PVJourney, R: ctx.PVReturn, data, spot, store, api };
}

test('the hour is read from a place\'s and the map\'s address, written back, and nowhere else', () => {
  const { P } = page(), at = (p, q) => plain(P.parseAddress(p, q, '/'));
  assert.deepEqual(at('/spot/a/', `?day=${SAT}&hour=09`), { screen: 'place', id: 'a', day: SAT, hour: '09' });
  assert.equal(at('/', `?view=map&day=${SAT}&hour=17`).hour, '17');
  for (const bad of ['24', '9', 'morning', '', '09:00', '<b>']) assert.equal('hour' in at('/spot/a/', `?hour=${encodeURIComponent(bad)}`), false, bad);
  assert.equal('hour' in at('/', '?view=saved&hour=09'), false); assert.equal('hour' in at('/', '?q=x&hour=09'), false);
  assert.equal(P.queryFor({ id: 'a', day: SAT, hour: '09' }), `spot/a/?day=${SAT}&hour=09`);
  assert.equal(P.queryFor({ view: 'map', day: SAT, hour: '09' }), `?view=map&day=${SAT}&hour=09`);
  assert.equal(P.queryFor({ view: 'saved', hour: '09' }), '?view=saved');
  assert.equal(P.queryFor({ id: 'a', hour: null }), 'spot/a/');
});

test('a plan\'s time: an hour, or a part of the day at one hour of it; the choices keep the one already made', () => {
  const { J } = page();
  assert.equal(J.hourOf('09'), '09'); assert.equal(J.hourOf('evening'), '18'); assert.equal(J.hourOf('25'), null); assert.equal(J.hourOf(undefined), null);
  assert.match(J.options('09'), /value="09" selected/); assert.match(J.options('morning'), /value="morning" selected>Morning/); assert.match(J.options('23'), /value="23" selected>23:00/);
  assert.doesNotMatch(J.options(null), /selected/);
});

test('the weather at an hour: the figures, and a reason wherever there are none', () => {
  const { J } = page(), at = (d, h, f = file(), t = NOW) => J.atHour(f, d, h, t);
  assert.equal(J.wxSaid(at(SAT, '09')), 'Wind 14 km/h, gusts 25, no rain, air 9 °C, light');
  assert.equal(at('2026-11-05', '06').state, 'passed'); assert.equal(at('2026-11-20', '09').state, 'later');
  assert.equal(at(SAT, '09', file({ made_at: '2026-11-03T09:00Z' })).state, 'old'); assert.equal(at(SAT, '09', null).state, 'none');
  const gap = J.wxSaid(at(SAT, '09', file({}, { wind: Array(N).fill(null), rain: Array(N).fill(null), air: Array(N).fill(null) })));
  assert.match(gap, /Wind not known, rain not known, air not known/);
  for (const w of [at(SAT, '09'), at('2026-11-05', '06'), at(SAT, '09', null)]) { assert.doesNotMatch(J.wxSaid(w) + J.wxShort(w), /risk|pollut|spill|undefined|NaN|null/i); }
});

test('a change in the weather is said only when it is large, and a missing figure is never a change', () => {
  const { J } = page(), w = o => ({ state: 'ok', wind: 14, gust: 25, rain: 0, air: 9, light: 'light', ...o }), was = { wind: 14, gust: 25, rain: 0, air: 9 };
  assert.deepEqual(plain(J.wxMoved(was, w({ wind: 20, gust: 35, rain: 0.2, air: 11 }))), []);
  assert.deepEqual(plain(J.wxMoved(was, w({ wind: 30 }))), ['wind 30 km/h, was 14']);
  assert.deepEqual(plain(J.wxMoved(was, w({ rain: 0.4 }))), ['rain 0.4 mm, was none']);
  assert.deepEqual(plain(J.wxMoved(was, w({ wind: null, gust: null, rain: null, air: null }))), []);
  assert.deepEqual(plain(J.wxMoved({ wind: null, gust: null, rain: null, air: null }, w({ wind: 60 }))), []);
  assert.equal(J.wxSince(was, w({ wind: 30 }), '09').changed, true);
  assert.match(J.wxSince(was, w({ wind: 16 }), '09').text, /No large change/); assert.doesNotMatch(J.wxSince(was, w({}), '09').text, /change/);
  assert.match(J.wxSince(was, { state: 'passed' }, '09').text, /this hour has passed/);
});

test('what suits you is asked of the hour\'s wind and air, and of the whole day\'s level', () => {
  const { P, J, R, data, spot } = page(), p = { days: [6], max: 'low', water: 0, air: 0, wind: 25 }, s = spot(HENLEY), ask = w => J.suitsAt(R.rules.suits, P, s, SAT, p, data, NOW, w);
  assert.equal(ask({ state: 'ok', wind: 40, air: 9 }).state, 'no'); assert.equal(ask({ state: 'ok', wind: 10, air: 9 }).state, 'match'); assert.equal(ask({ state: 'ok', wind: null, air: 9 }).state, 'unknown');
  assert.equal(J.suitsAt(R.rules.suits, P, spot(LAKE), SAT, p, data, NOW, { state: 'ok', wind: 1, air: 9 }).state, 'unknown');
});

test('side by side: each kind of thing is named, the level is the whole day\'s, and no place wins', () => {
  const { P, J, spot, ctx } = page(), a = spot(HENLEY), b = spot(LAKE);
  const html = hour => J.compareHtml({ P, day: SAT, hour, spots: [a, b], dayName: 'Saturday', level: s => vm.runInContext('dayLevel', ctx)(s, SAT), away: () => '3 miles away', link: s => `spot/${s.id}/`, water: () => ['No reading', 'No gauge'], prefs: { days: [6] }, fit: () => 'Matches what you chose', main: a.id, backup: null, watched: () => false });
  const t = words(html('09'));
  for (const w of ['2 places, Saturday at 09:00', 'Official notice', 'Predicted for the whole of Saturday, never for one hour', 'Weather at 09:00', 'Forecast for that hour', 'Today, not on the day of the swim', 'At the gauge now']) assert.ok(t.includes(w), w);
  assert.doesNotMatch(t, /\b(best|winner|score|safe|clean|undefined|null)\b/i);
  assert.equal((html('09').match(/data-jwx="cell"/g) || []).length, 2); assert.doesNotMatch(html(null), /data-jwx/); assert.match(words(html(null)), /Pick a time/);
  // A bathing water whose official advice SwimSignal cannot read is "not read", never "none".
  const row = words(html('09').match(/id="pc-off"[\s\S]*?<\/tr><tr>([\s\S]*?)<\/tr>/)[1]); assert.match(row, vm.runInContext('eaUnchecked', ctx)(b) ? /Not read by SwimSignal/ : /None held/);
});

test('watching a swim: its hour goes with it, a new hour keeps what it began from, and ten is the most', () => {
  const { R, store, api } = page(), kept = () => JSON.parse(store['dipcast.watch']);
  assert.equal(R.watch(HENLEY, SAT, '09').ok, true); assert.equal(kept()[0].hour, '09'); const was = kept()[0].was;
  assert.equal(R.watch(HENLEY, SAT, '11').ok, true); assert.equal(kept().length, 1); assert.equal(kept()[0].hour, '11'); assert.deepEqual(kept()[0].was, was);
  R.watch(HENLEY, SAT); assert.equal(kept()[0].hour, '11', 'no time picked leaves the watch\'s own'); assert.deepEqual(api.count, ['watch'], 'counted once');
  assert.match(words(R.swimHtml(HENLEY, SAT)), /Watching Saturday 7 November at 11:00/);
  assert.equal(R.watch('nowhere', SAT).ok, false);
  const many = Array.from({ length: 10 }, (_, i) => ({ id: `x${i}`, day: SAT, was: { ...was, id: `x${i}` } })), full = page(NOW, { 'dipcast.watch': JSON.stringify(many) });
  assert.equal(full.R.watch(HENLEY, SAT, '09').ok, false); assert.match(full.R.said(), /the most there can be/);
});

test('a watch from before there was an hour still reads, and says no hour', () => {
  const first = page(); first.R.watch(HENLEY, SAT); const old = JSON.parse(first.store['dipcast.watch']); assert.equal('hour' in old[0], false);
  const html = page(NOW, { 'dipcast.watch': JSON.stringify(old) }).R.swimHtml(HENLEY, SAT); assert.match(words(html), /Watching Saturday 7 November Watching since/); assert.doesNotMatch(html, /data-jwatch/);
});

test('the place\'s hours open on the address\'s hour, on any day of the file', () => {
  const H = require('../src/dipcast/site/preview/hours.js'), d = H.fromNow(file(), NOW), at = (day, hour, k = null) => { const h = H.hours(d)[H.opening(d, k, day, hour)]; return `${h.day} ${h.clock}`; };
  assert.equal(at(SAT, '09'), `${SAT} 09:00`); assert.equal(at(SAT, null), `${SAT} 08:00`); assert.equal(at(SAT, '21'), `${SAT} 21:00`);
});

test('the time is said in a shared message apart from the level', () => {
  const { P, data, spot } = page(), t = P.chatTextOf(spot(HENLEY), SAT, data, NOW, 'https://x.test/', '09');
  assert.match(t, /Swim at 09:00\. https/); assert.doesNotMatch(P.chatTextOf(spot(HENLEY), SAT, data, NOW, 'https://x.test/'), /Swim at/);
});

test('nothing here gives a pollution figure for an hour or calls a place safe', () => {
  const code = src('preview/journey.js').split('\n').filter(l => !/^\s*\/\//.test(l)).join('\n');
  assert.doesNotMatch(code, /\b(safe|clean|swimmable|hourly pollution)\b/i);
});

test('a watch says official advice is not read where SwimSignal cannot read it, never that there is none', () => {
  const { R, ctx, data } = page(), un = vm.runInContext('eaUnchecked', ctx), s = data.spots.find(x => un(x) && !ctx.PV.official(x)); assert.ok(s, 'the fixture has one');
  R.watch(s.id, SAT, '09'); const t = words(R.swimHtml(s.id, SAT)); assert.match(t, /Official notice: not read by SwimSignal\. Check the Environment Agency/); assert.doesNotMatch(t, /none shown/);
  R.watch(HENLEY, SAT, '09'); if (!un(data.spots.find(x => x.id === HENLEY))) assert.match(words(R.swimHtml(HENLEY, SAT)), /none shown/);
});
