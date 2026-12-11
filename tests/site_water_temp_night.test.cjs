// The water temperature between midnight and the first build of the day (model.js, waterTemp; docs/DESIGN.md, "The
// water temperature after midnight"). The last build's estimate is yesterday's: it is shown with its own day in the
// figure's words, never as today's. A river's figure for the new day from the days ahead comes first. Clocks fixed.
//   TZ=UTC node --test tests/site_water_temp_night.test.cjs
//   TZ=Europe/London node --test tests/site_water_temp_night.test.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
const L = require(path.join(SITE, 'levels.js')), EA = require(path.join(SITE, 'eatoday.js'));
Object.assign(globalThis, L, EA);
const M = require(path.join(SITE, 'preview/model.js'));
const O = require(path.join(SITE, 'outing.js'));

// The build of 23:08 on Thursday 10 December; read at 22:00 that evening and at 00:30 on Friday 11 December.
const GEN = '2026-12-10T23:08:00+00:00', EVENING = Date.parse('2026-12-10T22:00:00Z'), NIGHT = Date.parse('2026-12-11T00:30:00Z');
const THU = '2026-12-10', FRI = '2026-12-11', SAT = '2026-12-12';
const DAYS = [THU, FRI, SAT, '2026-12-13', '2026-12-14'];
const WINTER = 'A provisional estimate, typically within 2 °C in a test on past winters.';
const spot = (extra = {}) => ({id: 'a', name: 'Somewhere', kind: 'lake', area: 'Cumbria', source: 'curated', lat: 54.4, lon: -3.0,
  upstream_summary: {overflows: 4}, location: {mode: 'lake'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.02, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 4},
  water_temp_est: {temp_c: 6, date: THU, route: 'lake_off_season', test: 'winter', typical_c: 1.8, within_c: 2},
  days: DAYS.map(d => ({date: d, label: 'low', risk: 0.02, rain_48h_mm: 2, expected_spilling_overflows: 0, in_validated_season: false})),
  ...extra});
const at = (s, nowMs) => M.prepare({generated_at: GEN, spots: [s]}, nowMs).spots[0];
const water = (s, iso, nowMs) => (M.answer(s, iso, {generated_at: GEN}, nowMs).conditions.find(c => c.k === 'Water') || null);

test('before midnight the estimate is today\'s, as before', () => {
  const s = at(spot(), EVENING);
  assert.equal(L.today(), THU);
  assert.deepEqual(M.waterTemp(s, THU, EVENING), {value: 'About 6 °C', note: WINTER});
});

test('after midnight a lake shows the last estimate with its own day, not blank and not as today\'s', () => {
  const s = at(spot(), NIGHT);
  assert.equal(L.today(), FRI);
  assert.deepEqual(M.waterTemp(s, FRI, NIGHT), {value: 'About 6 °C, estimated for Thursday', dated: THU, note: WINTER});
  assert.deepEqual(water(s, FRI, NIGHT), {k: 'Water', v: 'About 6 °C, estimated for Thursday', note: WINTER});
  // The text for a group chat carries the day with the figure.
  assert.match(M.chatTextOf(s, FRI, {generated_at: GEN}, NIGHT), / Water about 6 °C, estimated for Thursday\./);
  // What each figure was tested on: the estimate's own test, which was for Thursday's water.
  assert.deepEqual(M.figuresShown(s, FRI, NIGHT).filter(k => k.startsWith('water-temp')), ['water-temp-winter']);
  // A later day never takes it.
  assert.equal(M.waterTemp(s, SAT, NIGHT), null);
});

test('after midnight a river with a figure for the new day shows that, from the days ahead', () => {
  const ahead = {give_or_take_c: 3, forecast_at: '2026-12-10T21:00:00+00:00', days: [{date: FRI, lead: 1, temp_c: 7}, {date: SAT, lead: 2, temp_c: 6}]};
  const s = at(spot({kind: 'river', location: {mode: 'river'}, water_temp_days: ahead,
    water_temp_est: {temp_c: 8, date: THU, route: 'river_off_season', test: 'winter', typical_c: 1.63, within_c: 2}}), NIGHT);
  const w = M.waterTemp(s, FRI, NIGHT);
  assert.equal(w.value, 'About 7 °C');
  assert.equal(w.ahead, true);
  assert.equal(w.dated, undefined);
});

test('after midnight a river with no days ahead (a summer estimate) shows the dated one', () => {
  const s = at(spot({kind: 'river', location: {mode: 'river'}, water_temp_est: {temp_c: 15, date: THU, within_c: 2}}), NIGHT);
  assert.deepEqual(M.waterTemp(s, FRI, NIGHT), {value: 'About 15 °C, estimated for Thursday', dated: THU, note: 'An estimate, typically within 2 °C.'});
});

test('an estimate two days old shows nothing', () => {
  const later = Date.parse('2026-12-12T00:30:00Z');
  const s = at(spot(), later);
  assert.equal(L.today(), SAT);
  assert.equal(M.waterTemp(s, SAT, later), null);
});

test('the outing names the estimate\'s day rather than "for today"', () => {
  const s = at(spot(), NIGHT);
  const cell = O.outingCells({s, water: {fig: '6°', unit: 'C, provisional estimate', say: '', forDay: 'Thursday'}, level: null}, {day: FRI, nowMs: NIGHT})[0];
  assert.match(cell, /Provisional estimate for Thursday/);
  assert.doesNotMatch(cell, /for today/);
  const later = O.outingCells({s, water: {fig: '6°', unit: 'C, provisional estimate', say: '', forDay: 'Thursday'}, level: null}, {day: SAT, nowMs: NIGHT})[0];
  assert.match(later, /Thursday's provisional estimate is about 6°C/);
  // Without a day it is today's, as before.
  assert.match(O.outingCells({s, water: {fig: '6°', unit: 'C, provisional estimate', say: ''}, level: null}, {day: FRI, nowMs: NIGHT})[0], /Provisional estimate for today/);
  M.prepare({generated_at: GEN, spots: []}, EVENING);   // the reader's day back to the build's
});
