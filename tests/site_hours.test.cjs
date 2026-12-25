// The conditions by the hour on a place's page (src/dipcast/site/preview/hours.js; docs/HOURLY-CONDITIONS-2026-12.md).
const { test } = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const H = require('../src/dipcast/site/preview/hours.js');
const SITE = path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview');
const plain = h => h.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
const START = '2026-12-21T21:00Z', N = 144, NEAR = 49, now = Date.parse('2026-12-21T23:20Z');
const list = f => Array.from({ length: N }, (_, i) => f(i));
const file = (over = {}) => ({ schema: 'swimsignal.hourly-weather', id: 'a', made_at: '2026-12-21T21:10Z', start: START, hours: N, coarse_from: NEAR,
  runs: { near: '2026-12-21T18:00Z', later: '2026-12-21T12:00Z', chance: '2026-12-21T17:00Z' },
  light: ['21', '22', '23', '24', '25', '26', '27'].map(d => ({ date: `2026-12-${d}`, sunrise: '08:30', sunset: '15:50' })),
  hourly: { wind: list(i => i % 40), from: list(() => 270), air: list(i => 5 + i % 3), cloud: list(() => 50), uv: list(i => (i < NEAR ? 0.4 : null)), gust: list(i => i % 40 + 10), rain: list(i => (i % 5 ? 0 : 1.2)), chance: list(i => (i < 118 ? 33 : null)) }, ...over });
const dates = ['2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24', '2026-12-25'];
const answer = d => ({ head: 'Low <small>risk from sewage spills</small>', everyDay: false, conditions: d === '2026-12-21' ? [{ k: 'Water', v: 'About 6&nbsp;°C', note: 'An estimate' }] : d === '2026-12-23' ? [{ k: 'Thunder', v: 'Possible', note: 'forecast, some time in the day' }] : [] });

test('the file is read from the hour it is now, and every list moves together', () => {
  const d = H.fromNow(file(), now); assert.equal(H.hours(d)[0].clock, '23:00'); assert.equal(d.hours, N - 2); assert.equal(d.coarse_from, NEAR - 2);
  assert.equal(d.hourly.wind[0], 2); Object.values(d.hourly).forEach(a => assert.equal(a.length, d.hours));
});
test('an old file, a short one or another shape is not drawn', () => {
  assert.equal(H.fromNow(file({ made_at: '2026-12-20T21:10Z' }), now), null); assert.equal(H.fromNow(file({ schema: 'x' }), now), null); assert.equal(H.fromNow(null, now), null);
  assert.equal(H.fromNow(file({ made_at: '2026-12-27T10:00Z' }), Date.parse('2026-12-27T10:00Z')), null);
});
test('it opens now, at 08:00 on a later day, and keeps the clock time picked when the page changes day', () => {
  const d = H.fromNow(file(), now), at = (k, day) => { const h = H.hours(d)[H.opening(d, k, day)]; return `${h.day} ${h.clock}`; };
  assert.equal(at(null, '2026-12-21'), '2026-12-21 23:00'); assert.equal(at(null, '2026-12-23'), '2026-12-23 08:00');
  assert.equal(at({ pageDay: '2026-12-23', clock: '17:00', t: 0 }, '2026-12-24'), '2026-12-24 17:00');
  assert.equal(at({ pageDay: '2026-12-24', clock: '08:00', t: Date.parse('2026-12-26T08:00Z') }, '2026-12-24'), '2026-12-26 08:00');
});
test('the hour has weather only; the pollution level is the page\'s own and is said for the whole day', () => {
  const d = H.fromNow(file(), now);
  H.hours(d).forEach(h => {
    const hour = plain(H.atHour(d, d, h)), day = plain(H.allDay(d, h, dates, answer));
    assert.doesNotMatch(hour, /risk|spill|pollut|undefined|NaN|null/i); assert.doesNotMatch(day, /undefined|NaN|null/);
    // The day's level is at the top of the page, once; here only a day with none made yet is said.
    if (dates.includes(h.day)) assert.doesNotMatch(day, /spill|Sewage pollution risk/); else assert.match(day, /Not made yet The pollution forecast covers five days/);
  });
});
test('thunder is the page\'s, for that day only, and the water is not said twice', () => {
  const d = H.fromNow(file(), now), on = day => plain(H.allDay(d, H.hours(d).find(h => h.day === day), dates, answer));
  assert.match(on('2026-12-23'), /Thunder Forecast Possible/); assert.doesNotMatch(on('2026-12-22'), /Thunder/);
  for (const x of ['2026-12-21', '2026-12-22']) assert.doesNotMatch(on(x), /°C|Water /);   // the water is said in its own section
});
test('a place with one level for every day has no forecast of its own here', () => {
  const d = H.fromNow(file(), now), t = plain(H.allDay(d, H.hours(d)[0], dates, () => ({ head: 'No daily level', everyDay: true, conditions: [] })));
  assert.doesNotMatch(t, /Predicted|Sewage pollution risk|Not made yet/);
});
test('later hours say what they lack', () => {
  const d = H.fromNow(file(), now), hs = H.hours(d), t = i => plain(H.atHour(d, d, hs[i]));
  assert.match(t(10), /In the hour\. 1 of 3 other forecast runs have rain/); assert.match(t(d.coarse_from), /averaged over three hours.*UV index Forecast Not known/); assert.match(t(d.hours - 1), /No other forecast runs reach this hour/);
});
test('a missing figure is not known, never nought', () => {
  const f = file(); for (const k of Object.keys(f.hourly)) f.hourly[k] = f.hourly[k].map(() => null);
  const d = H.fromNow(f, now), t = plain(H.atHour(d, d, H.hours(d)[3])); assert.equal((t.match(/Not known/g) || []).length, 4);
  const c = H.chart(d, d); assert.doesNotMatch(c.svg + c.side, /NaN|undefined|Infinity/);
});
test('no score, no verdict, no shelter', () => {
  const words = fs.readFileSync(path.join(SITE, 'hours.js'), 'utf8').split('\n').filter(l => !/^\s*\/\//.test(l)).join('\n');
  assert.doesNotMatch(words, /\bsafe|shelter|ideal|perfect|good (day|time|conditions)|score/i);
});
test('the page keeps its daily figures until the hours are drawn, and a picked point has no hours', () => {
  const app = fs.readFileSync(path.join(SITE, 'app.js'), 'utf8');
  assert.match(app, /pt \? above : `<div id="hours-slot" hidden><\/div><div id="hours-daily">\$\{above\}<\/div>\$\{window\.LakeWind/);
  assert.match(fs.readFileSync(path.join(SITE, 'index.html'), 'utf8'), /preview\/hours\.js/);
  // The page's own day buttons are found by data-day anywhere on it; these are not that.
  assert.doesNotMatch(fs.readFileSync(path.join(SITE, 'hours.js'), 'utf8'), /data-day=/);
});
