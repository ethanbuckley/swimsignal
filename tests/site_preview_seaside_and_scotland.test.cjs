// A seaside town's own beaches lead its search, and Plan's start finds Scottish towns (docs/DESIGN.md, 25 December 2026).
//   TZ=UTC node --test tests/site_preview_seaside_and_scotland.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {context} = require('../scripts/prerender_preview.js');
const PLANJS = require('../src/dipcast/site/plan.js');

const GEN = '2026-12-10T23:08:00+00:00', DAY = '2026-12-11';
const spot = (id, lat, lon) => ({id, name: `River ${id}`, kind: 'river', river: '', area: 'Kent', source: 'curated', lat, lon,
  upstream_summary: {overflows: 10}, location: {mode: 'river'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.05, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 8},
  days: [{date: DAY, label: 'low', risk: 0.05, rain_48h_mm: 4, expected_spilling_overflows: 0.2, in_validated_season: false}],
  weather: {days: [{date: DAY, tmax: 8, sunrise: '08:00', sunset: '16:00', wind_kmh: 10}]}});
const PLACES = {places: [['Margate', 51.39, 1.39], ['Whitstable', 51.36, 1.03]]};
const beach = (name, id, lat, lon) => [name, id, 'England', lat, lon, 'sea', 0];

function search(q, waters, spots = [spot('Stour', 51.28, 1.08)]) {
  const ctx = context(Date.parse(GEN), '');
  ctx.IN = {data: {generated_at: GEN, build: {live_feeds: {polled_at: '2026-12-10 23:00:00+00:00'}}, spots}, places: PLACES, waters: {waters}};
  const h = vm.runInContext(`PVBuilt.load(IN.data, {}, null); PVBuilt.search('${q}', IN.places, IN.waters)`, ctx);
  return {river: h.indexOf('River Stour'), sea: h.indexOf('with no pollution forecast')};
}

test('beaches that carry the town\'s name go above river places further away', () => {
  const r = search('Margate', [beach('Margate Main Sands', 'm1', 51.391, 1.38), beach('Margate Fulsam Rock', 'm2', 51.392, 1.386)]);
  assert.ok(r.sea >= 0 && r.sea < r.river);
});

test('a beach of the name that is further off than the river places stays below them', () => {
  const r = search('Margate', [beach('Margate Sands, far away', 'x', 53.0, -3.0)]);
  assert.ok(r.river >= 0 && r.river < r.sea);
});

test('Plan finds Scottish towns among the rest by size, and says which country a shared name is in', () => {
  const read = f => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'raw', f), 'utf8'));
  const index = PLANJS.placeIndex(PLANJS.placesJoined(read('places.json'), read('places_scotland.json')));
  for (const [typed, name] of [['edin', 'Edinburgh'], ['glas', 'Glasgow'], ['inverness', 'Inverness'], ['aviem', 'Aviemore'], ['pitlo', 'Pitlochry'], ['perth', 'Perth'], ['bath', 'Bath'], ['leeds', 'Leeds'], ['newport', 'Newport'], ['york', 'York']])
    assert.equal(PLANJS.placeMatches(index, typed, 6)[0].name, name);
  assert.ok(index.some(p => p.name === 'Wick, Scotland'));
  assert.equal(PLANJS.placeMatches(PLANJS.placeIndex(PLANJS.placesJoined({places: [['Kendal', 54.33, -2.75]]}, null)), 'ken', 6).length, 1, 'Scotland not read leaves the rest');
});
