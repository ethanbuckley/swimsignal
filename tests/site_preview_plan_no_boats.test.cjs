// Plan a swim for a canoe, kayak or paddleboard never suggests a place where they are not allowed or not encouraged
// (docs/DESIGN.md, 25 December 2026): from Grasmere it put Rydal Water first.
//   TZ=UTC node --test tests/site_preview_plan_no_boats.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const {context} = require('../scripts/prerender_preview.js');

const GEN = '2026-12-10T23:08:00+00:00', DAY = '2026-12-11';
const RULE = 'Canoes, kayaks and paddleboards are not allowed on Rydal Water.';
const spot = (id, name, lat, more = {}) => ({id, name, kind: 'lake', river: '', area: 'Lake District', source: 'curated', lat, lon: -3.0,
  upstream_summary: {overflows: 10}, location: {mode: 'lake'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.05, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 8},
  days: [{date: DAY, label: 'low', risk: 0.05, rain_48h_mm: 4, expected_spilling_overflows: 0.2, in_validated_season: false}],
  weather: {days: [{date: DAY, tmax: 8, sunrise: '08:00', sunset: '16:00', wind_kmh: 10}]}, ...more});
const RYDAL = spot('rydal-water', 'Rydal Water', 54.45, {boat_note: {topic: 'paddle', text: RULE, source: 'Park Authority', more: 0, no: true}});
const SPOTS = [RYDAL, spot('grasmere', 'Grasmere', 54.47, {boat_note: {topic: 'paddle', text: 'Allowed.', source: 'Park Authority', more: 0}}), spot('ullswater', 'Ullswater', 54.55)];

function answer(act, spots = SPOTS, more = '') {
  const ctx = context(Date.parse(GEN), '');
  ctx.IN = {generated_at: GEN, build: {live_feeds: {polled_at: '2026-12-10 23:00:00+00:00'}}, spots};
  const [h, list] = vm.runInContext(`PVBuilt.load(IN, {}, null); const list = PVBuilt.plan({ day: '${DAY}', within: 20, kind: 'all', act: '${act}'${more}, from: { name: 'Start', lat: 54.45, lon: -3.0 } }, { waters: [] }); [PVBuilt.answer(), list]`, ctx);
  const [offered, apart = ''] = h.split('Boats and boards not allowed or not encouraged');
  return {offered, apart, h, list};
}

test('a paddle or a board is never offered a place that does not take them: it is listed apart with the rule', () => {
  for (const act of ['paddle', 'sup']) {
    const {offered, apart, list} = answer(act);
    assert.equal(list.split('Boats and boards: not allowed or not encouraged').length, 2, 'the full list says it on that row alone');
    assert.doesNotMatch(offered, /Rydal Water/);
    assert.match(offered, /<h3><a [^>]*>Grasmere<\/a>/);
    assert.ok(offered.includes('Allowed. (Park Authority)') && offered.includes('has not found the rules for boats and boards here'));
    assert.ok(apart.includes('Rydal Water') && apart.includes(`${RULE} (Park Authority)`));
  }
});

test('a swim is not affected, and says nothing about boats', () => {
  const {offered, h, list} = answer('swim');
  assert.ok(!list.includes('Boats and boards'));
  assert.match(offered, /<h3><a [^>]*>Rydal Water<\/a>/);
  assert.ok(!h.includes('Boats and boards') && !h.includes(RULE) && !h.includes('Park Authority'));
});

test('a place the reader picked stays, with the rule on it; with nowhere else, no place is suggested', () => {
  const own = answer('sup', SPOTS, ", spot: 'rydal-water'");
  assert.match(own.offered, /<h3><a [^>]*>Rydal Water<\/a>/);
  assert.ok(own.offered.includes(RULE) && !own.apart);
  const none = answer('sup', [RYDAL]);
  assert.match(none.offered, /No place to suggest/);
  assert.ok(none.apart.includes(RULE));
});
