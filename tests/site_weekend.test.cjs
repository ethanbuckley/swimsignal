// "Where should I swim this weekend?" (site/preview/weekend.js): what counts as within a swimmer's limits, and what
// never does. node --test tests/site_weekend.test.cjs
const test = require('node:test'), assert = require('node:assert/strict'), path = require('path');
const W = require(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview', 'weekend.js'));
const hour = (wind, rain = 0) => ({ wind, gust: wind, rain, air: 8 });
const place = (over = {}) => ({ restricts: false, notice: false, unread: false, level: 'low', rows: [hour(10), hour(12), hour(16)], asked: 3, why: null, stale: false, ...over });
const L = W.DEFAULTS;   // wind 15 mph, rain 1 mm, risk level up to moderate, waves 0.5 m

test('the coming Saturday and Sunday, and Sunday alone on a Sunday', () => {
  assert.deepEqual(W.weekendDays('2026-12-23'), ['2026-12-26', '2026-12-27']);
  assert.deepEqual(W.weekendDays('2026-12-26'), ['2026-12-26', '2026-12-27']);
  assert.deepEqual(W.weekendDays('2026-12-27'), ['2026-12-27']);
});

test('within needs every figure; one that breaks a limit is enough to be outside', () => {
  assert.equal(W.judge(place(), L).state, 'within');
  const windy = W.judge(place({ rows: [hour(40)] }), L);
  assert.equal(windy.state, 'outside');
  assert.match(windy.said, /wind to 25 mph/);
  const short = W.judge(place({ rows: [hour(10), hour(10)] }), L);
  assert.equal(short.state, 'unknown');
  assert.doesNotMatch(short.said, /within your limits/i);
});

test('no level, unread advice and an old forecast are never within', () => {
  assert.equal(W.judge(place({ level: null }), L).state, 'unknown');
  assert.equal(W.judge(place({ level: 'high' }), L).state, 'outside');
  const unread = W.judge(place({ unread: true }), L);
  assert.equal(unread.state, 'unknown');
  assert.match(unread.advice, /not read the official advice/);
  assert.equal(W.judge(place({ stale: true }), L).state, 'unknown');
});

test('a restriction comes first, whatever the figures say', () => {
  assert.equal(W.judge(place({ restricts: true, stale: true }), L).state, 'advised');
  assert.equal(W.placeState([{ state: 'within' }, { state: 'advised' }]), 'advised');
  assert.equal(W.placeState([{ state: 'outside' }, { state: 'within' }]), 'within');
});

const DAY = '2026-12-26', start = Date.parse('2026-12-26T00:00:00Z') / 1000;
const co = (h, w = 8) => ({ start, hours: 48, h: Array(48).fill(h), w: Array(48).fill(w), g: Array(48).fill(w + 4) });
const HOURS = W.WHEN.morning.hours;

test('a beach: rain is not published, so with a rain limit it is never within', () => {
  const calm = W.judgeBeach(co(0.2), DAY, L, HOURS, false);
  assert.equal(calm.state, 'unknown');
  assert.match(calm.said, /No rain figure for beaches/);
  assert.equal(W.judgeBeach(co(0.2), DAY, { ...L, rain: null }, HOURS, false).state, 'within');
  assert.equal(W.judgeBeach(co(1.4), DAY, L, HOURS, false).state, 'outside');
});

test('a beach past the two days its page holds says so', () => {
  const later = W.judgeBeach(co(0.2), '2026-12-29', L, HOURS, false);
  assert.equal(later.state, 'unknown');
  assert.match(later.said, /today and tomorrow/);
  assert.equal(W.judgeBeach(null, DAY, L, HOURS, false).state, 'unknown');
});

test('a clock hour in the UK, in winter and in summer', () => {
  assert.equal(W.ukTime('2026-12-26', '09'), Date.parse('2026-12-26T09:00:00Z') / 1000);
  assert.equal(W.ukTime('2027-06-26', '09'), Date.parse('2027-06-26T08:00:00Z') / 1000);
});

test("a beach page's figures are read from data-co", () => {
  const d = W.coastFigures('<section data-co="{&quot;start&quot;:1,&quot;hours&quot;:2,&quot;h&quot;:[0.1,0.2]}">');
  assert.deepEqual(d.h, [0.1, 0.2]);
  assert.equal(W.coastFigures('<p>nothing</p>'), null);
  assert.equal(W.coastFigures('<p data-co="{broken">'), null);
});

test('a day past a beach forecast is not asked for, and is not called a failed read', () => {
  assert.match(W.judgeBeach(undefined, DAY, L, HOURS, false).said, /today and tomorrow/);
  assert.match(W.judgeBeach(null, DAY, L, HOURS, false).said, /could be read/);
});
