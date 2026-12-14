// A dated satellite reading of a lake's surface in today's Conditions (model.js, lakeSatSaid;
// docs/LAKE-SAT-READING-2026-12.md). An observation beside the water figure, never part of it.
//   TZ=UTC node --test tests/site_lake_sat.test.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
const L = require(path.join(SITE, 'levels.js')), EA = require(path.join(SITE, 'eatoday.js'));
Object.assign(globalThis, L, EA);
const M = require(path.join(SITE, 'preview/model.js'));

const GEN = '2026-12-11T07:21:00+00:00', NOW = Date.parse('2026-12-11T09:00:00Z');
const DAYS = ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15'];
const lake = (extra = {}) => ({id: 'l', name: 'Ullswater, Glenridding', kind: 'lake', area: 'Cumbria', source: 'curated',
  lat: 54.54, lon: -2.95, upstream_summary: {overflows: 2}, location: {mode: 'lake', lake_area_km2: 8.9},
  assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.02, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 2},
  water_temp_est: {temp_c: 6, date: DAYS[0], route: 'lake_off_season', test: 'winter', typical_c: 1.2, within_c: 2},
  days: DAYS.map(d => ({date: d, label: 'low', risk: 0.02, rain_48h_mm: 1, expected_spilling_overflows: 0, in_validated_season: false, p_ecoli_gt900: 0.01})),
  ...extra});
const one = s => M.prepare({generated_at: GEN, spots: [s]}, NOW).spots[0];
const row = (s, day = DAYS[0]) => M.answer(one(s), day, {generated_at: GEN}, NOW).lakeSat;

test('a reading up to 14 days old is its own line, dated, whole degrees', () => {
  const r = row(lake({lake_sat: {date: '2026-11-29', temp_c: 7, platform: 'landsat-9'}}));
  assert.match(r, /^7 °C at the lake surface on Sunday 29 November \(Landsat\)\. /);
  assert.ok(r.includes(M.LAKE_SAT_WINTER), 'November is October to April');
  assert.match(r, /Not part of the estimate\. Landsat Collection 2 Level-2 image courtesy of the U\.S\. Geological Survey\.$/);
  // 14 days old is the last day it shows; 15 is too old; a date after today is never shown.
  assert.ok(row(lake({lake_sat: {date: '2026-11-27', temp_c: 7}})));
  assert.equal(row(lake({lake_sat: {date: '2026-11-26', temp_c: 7}})), '');
  assert.equal(row(lake({lake_sat: {date: '2026-12-12', temp_c: 7}})), '');
});

test('May to September images carry the summer gap; the figures are PR #964\'s', () => {
  const gen = '2026-07-10T07:21:00+00:00', now = Date.parse('2026-07-10T09:00:00Z');
  const days = ['2026-07-10', '2026-07-11', '2026-07-12', '2026-07-13', '2026-07-14'];
  const s = lake({lake_sat: {date: '2026-07-01', temp_c: 19}, water_temp_est: {temp_c: 18, date: days[0], route: 'lake_model', typical_c: 1.9, within_c: 3},
    days: days.map(d => ({date: d, label: 'low', risk: 0.02, rain_48h_mm: 1, expected_spilling_overflows: 0, in_validated_season: true, p_ecoli_gt900: 0.01}))});
  const r = M.answer(M.prepare({generated_at: gen, spots: [s]}, now).spots[0], days[0], {generated_at: gen}, now).lakeSat;
  assert.match(r, /^19 °C at the lake surface on Wednesday 1 July \(Landsat\)\. In May to September/);
  assert.match(M.LAKE_SAT_SUMMER, /about 0\.9 °C warmer .* within about 3 °C .* 9 times in 10\./);
  assert.match(M.LAKE_SAT_WINTER, /only 13 days, when it read about 0\.6 °C colder/);
  assert.equal(M.LAKE_SAT_MAX_AGE_DAYS, 14);
  for (const t of [M.LAKE_SAT_SUMMER, M.LAKE_SAT_WINTER, M.LAKE_SAT_CREDIT]) assert.doesNotMatch(t, /—|\bsafe\b|below the surface/i);
});

test('never mixed in: the Water row, the cold line and the text to copy are as without it', () => {
  const sat = lake({lake_sat: {date: '2026-12-08', temp_c: 3}}), none = lake();
  const a = M.answer(one(sat), DAYS[0], {generated_at: GEN}, NOW), b = M.answer(one(none), DAYS[0], {generated_at: GEN}, NOW);
  assert.ok(a.lakeSat && !b.lakeSat);
  assert.deepEqual(a.conditions, b.conditions);
  assert.equal(a.cold, b.cold);
  assert.deepEqual(M.waterTemp(one(sat), DAYS[0], NOW), M.waterTemp(one(none), DAYS[0], NOW));
  assert.equal(M.chatTextOf(one(sat), DAYS[0], {generated_at: GEN}, NOW, ''), M.chatTextOf(one(none), DAYS[0], {generated_at: GEN}, NOW, ''));
});

test('no line: a later day, a river, no reading, or a reading with no figure', () => {
  assert.equal(row(lake({lake_sat: {date: '2026-12-08', temp_c: 3}}), DAYS[1]), '');
  assert.equal(row(lake({kind: 'river', lake_sat: {date: '2026-12-08', temp_c: 3}})), '');
  assert.equal(row(lake()), '');
  assert.equal(row(lake({lake_sat: {date: '2026-12-08', temp_c: null}})), '');
  assert.equal(row(lake({lake_sat: {date: 'yesterday', temp_c: 3}})), '');
});
