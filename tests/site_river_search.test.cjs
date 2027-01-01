// The search finds river pages by name and by town (docs/DESIGN.md, "Search finds river pages", 31 December 2026).
//   TZ=UTC node --test tests/site_river_search.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const {context} = require('../scripts/prerender_preview.js');
// The model reads levels.js's and eatoday.js's functions as globals, as in the page.
Object.assign(globalThis, require('../src/dipcast/site/levels.js'), require('../src/dipcast/site/eatoday.js'));
const P = require('../src/dipcast/site/preview/model.js');

// [slug, title, river, Welsh, km, overflows, points down the river]
const YORK = [53.958, -1.082];
const river = (slug, title, name, overflows, line, km = 50, welsh = '') => [slug, title, name, welsh, km, overflows, line];
const FIND = {rivers: [
  river('river-ouse-york', 'River Ouse (York)', 'River Ouse', 200, [[54.03, -1.20], YORK, [53.78, -1.07]], 100),
  river('river-ouse-haywards-heath', 'River Ouse (Haywards Heath)', 'River Ouse', 60, [[51.00, -0.10], [50.80, 0.05]], 60),
  river('river-great-ouse', 'River Great Ouse', 'River Great Ouse', 300, [[52.20, -0.20], [52.75, 0.40]], 200),
  river('river-foss', 'River Foss', 'River Foss', 20, [[54.08, -1.05], [53.956, -1.078]], 30),
  river('holgate-beck', 'Holgate Beck', 'Holgate Beck', 5, [[53.955, -1.12]], 6),
  river('river-wharfe', 'River Wharfe', 'River Wharfe', 80, [[53.93, -1.82], [53.85, -1.20]], 90),
  river('river-wye', 'River Wye', 'River Wye', 80, [[52.0, -3.0]], 90, 'Afon Gwy'),
]};
const slugs = list => list.map(r => r.slug);
const PLACES = [['York', 53.96, -1.08], ['Selby', 53.78, -1.07], ['Ilkley', 53.93, -1.82]];

test('a river is found by its whole name, a repeated name gives every river of it, and the town tells them apart', () => {
  assert.deepEqual(slugs(P.riversNamed(FIND, 'River Foss')), ['river-foss']);
  assert.deepEqual(slugs(P.riversNamed(FIND, 'river ouse')).slice(0, 2), ['river-ouse-york', 'river-ouse-haywards-heath']);
  assert.ok(slugs(P.riversNamed(FIND, 'Ouse')).includes('river-great-ouse'));
  for (const q of ['Ouse York', 'York Ouse', 'River Ouse (York)', 'the Ouse in York', 'ouse yor']) assert.deepEqual(slugs(P.riversNamed(FIND, q)), ['river-ouse-york'], q);
  assert.deepEqual(slugs(P.riversNamed(FIND, 'Afon Gwy')), ['river-wye']);
  assert.deepEqual(slugs(P.riversNamed(FIND, 'Wharf')), ['river-wharfe']);
});
test('a town on a river tells it apart too, when the title does not name that town', () => {
  assert.deepEqual(slugs(P.riversNamed(FIND, 'Ouse Selby', PLACES)), ['river-ouse-york']);
  assert.deepEqual(slugs(P.riversNamed(FIND, 'Ilkley Wharfe', PLACES)), ['river-wharfe']);
});
test('a town, a word that only says a kind, and nonsense name no river', () => {
  for (const q of ['York', 'river', 'zzqx', 'Ou']) assert.deepEqual(P.riversNamed(FIND, q, PLACES), [], q);
  assert.deepEqual(P.riversNamed(null, 'River Foss'), []);
});
test('a town leads to the rivers through it, the longer first, and not to rivers elsewhere', () => {
  assert.deepEqual(slugs(P.riversNear(FIND, {lat: 53.96, lon: -1.08})), ['river-ouse-york', 'river-foss', 'holgate-beck']);
});

// Home's results, drawn: the page with its towns, waters and river list read.
const GEN = '2026-12-10T23:08:00+00:00', DAY = '2026-12-11';
const spot = (id, name, lat, lon, on) => ({id, name, kind: 'river', river: on, area: 'Yorkshire', source: 'curated', lat, lon,
  upstream_summary: {overflows: 10}, location: {mode: 'river'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.05, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 8},
  days: [{date: DAY, label: 'low', risk: 0.05, rain_48h_mm: 4, expected_spilling_overflows: 0.2, in_validated_season: false}],
  weather: {days: [{date: DAY, tmax: 8, sunrise: '08:00', sunset: '16:00', wind_kmh: 10}]}});
function html(q) {
  const ctx = context(Date.parse(GEN), '');
  ctx.IN = {data: {generated_at: GEN, build: {live_feeds: {polled_at: '2026-12-10 23:00:00+00:00'}},
    spots: [spot('foss', 'Janet’s Foss', 54.06, -2.15, 'Gordale Beck')]}, find: FIND, places: {places: PLACES}, q};
  return vm.runInContext('PVBuilt.load(IN.data, {}, null); PVBuilt.search(IN.q, IN.places, [], IN.find)', ctx);
}
const at = (h, s) => h.indexOf(s);

test('"River Foss" shows the river; "Foss" shows Janet’s Foss, then the river', () => {
  const whole = html('River Foss'), part = html('Foss');
  assert.ok(at(whole, 'river/river-foss/') >= 0 && at(whole, 'Janet') < 0);
  assert.ok(at(part, 'Janet') >= 0 && at(part, 'Janet') < at(part, 'river/river-foss/'));
});
test('a place that matches is above the rivers at every letter typed, the last one too', () => {
  for (const q of ['Gor', 'Gordale', 'Gordale Beck', 'Holg', 'Holgate Beck']) {
    const h = html(q), r = at(h, 'river-found'), p = at(h, 'Janet');
    if (p >= 0 && r >= 0) assert.ok(p < r, q);
  }
});
test('the rivers found keep their order as the last letter is typed', () => {
  assert.deepEqual(slugs(P.riversNamed(FIND, 'river ous')), slugs(P.riversNamed(FIND, 'river ouse')));
});
test('places on the river typed lead; then others with the word; an advised-against place after its equals', () => {
  const s = (id, name, on, area = 'East', advised = false) => ({ id, name, river: on, area,
    ...(advised ? { local_advice: { kind: 'advice', by: 'National Trust', brief: 'b', line: 'l', link: 'https://x.example/', checked: '2026-10-26' } } : {}) });
  const spots = [s('mill', 'River Great Ouse, Mill', 'River Great Ouse', 'East', true), s('sussex', 'River Ouse (Sussex), Barcombe', 'River Ouse'),
    s('little', 'Little Ouse, Santon', 'Little Ouse River'), s('york', 'River Ouse at Blue Bridge, York', 'River Ouse'), s('over', 'River Great Ouse, Overcote', 'River Great Ouse')];
  for (const q of ['ous', 'ouse', 'river ous', 'river ouse']) assert.deepEqual(P.rankSpots(P.findSpots(spots, q), q).map(x => x.id), ['sussex', 'york', 'little', 'over', 'mill'], q);
  assert.deepEqual(P.rankSpots(P.findSpots(spots, 'great ouse'), 'great ouse').map(x => x.id), ['over', 'mill']);
});
test('"York" shows the rivers at York, and "Ouse York" the Ouse, with nothing said to be missing', () => {
  const y = html('York');
  assert.ok(at(y, 'Rivers at York') >= 0 && at(y, 'river/river-ouse-york/') >= 0 && at(y, 'river/river-foss/') >= 0);
  const o = html('Ouse York');
  assert.ok(o.includes('river/river-ouse-york/') && !o.includes('Nothing found'));
});
