// The cold-water line under a place's water figure below 15 °C (model.js, coldSaid; idea 7, docs/DESIGN.md "A cold-water
// line beside the water temperature", wording for Ethan). The RNLI defines water below 15 °C as cold.
//   TZ=UTC node --test tests/site_cold_water.test.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
const L = require(path.join(SITE, 'levels.js')), EA = require(path.join(SITE, 'eatoday.js'));
Object.assign(globalThis, L, EA);
const M = require(path.join(SITE, 'preview/model.js'));

const GEN = '2026-12-11T07:21:00+00:00', NOW = Date.parse('2026-12-11T09:00:00Z');
const DAYS = ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15'];
const spot = (temp, extra = {}) => ({id: 'a', name: 'River Wharfe, Burnsall', kind: 'river', river: 'River Wharfe', area: 'Yorkshire',
  source: 'curated', lat: 54.05, lon: -1.95, upstream_summary: {overflows: 10}, location: {mode: 'river'},
  assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.02, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 8},
  water_temp_est: {temp_c: temp, date: DAYS[0], route: 'river_off_season', test: 'winter', typical_c: 1.63, within_c: 2},
  days: DAYS.map(d => ({date: d, label: 'low', risk: 0.02, rain_48h_mm: 1, expected_spilling_overflows: 0, in_validated_season: false, p_ecoli_gt900: 0.01})),
  ...extra});
const one = s => M.prepare({generated_at: GEN, spots: [s]}, NOW).spots[0];

test('a water figure under 15 °C brings the RNLI line; 15 °C and no figure do not', () => {
  assert.equal(M.answer(one(spot(6)), DAYS[0], {generated_at: GEN}, NOW).cold, M.COLD_LINE);
  assert.equal(M.answer(one(spot(14)), DAYS[0], {generated_at: GEN}, NOW).cold, M.COLD_LINE);
  assert.equal(M.answer(one(spot(15)), DAYS[0], {generated_at: GEN}, NOW).cold, '');
  assert.equal(M.answer(one(spot(6, {water_temp_est: undefined})), DAYS[0], {generated_at: GEN}, NOW).cold, '');
  // A measured reading is said with a decimal, "14.6 °C": still under 15.
  const measured = one(spot(16, {water_temp: {temp_c: 14.6, observed_at: '2026-12-11T08:00:00Z', where: 'at Ilkley'}}));
  assert.equal(M.coldSaid(M.waterTemp(measured, DAYS[0], NOW)), M.COLD_LINE);
  assert.equal(M.coldSaid(null), '');
});

test('the line is the RNLI\'s advice in plain words, with no verdict', () => {
  assert.equal(M.COLD_C, 15);
  assert.match(M.COLD_URL, /^https:\/\/rnli\.org\//);
  assert.match(M.COLD_LINE, /less than a minute/);
  assert.doesNotMatch(M.COLD_LINE, /—|\bsafe|\b(low|moderate|high) risk/i);
});
