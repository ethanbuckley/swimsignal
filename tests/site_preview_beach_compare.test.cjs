// Saved beaches side by side (docs/DESIGN.md, "Saved beaches side by side", 29 December 2026). The figures are
// water/quick.json's and water/index.json's; nothing with the switch off; no figure is made up for a day with none.
//   TZ=UTC node --test tests/site_preview_beach_compare.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const {context} = require('../scripts/prerender_preview.js');
const P = require('../src/dipcast/site/preview/model.js');

const GEN = '2026-12-10T23:08:00+00:00', DAYS = ['2026-12-11', '2026-12-12', '2026-12-13'];
const at = s => Date.parse(s) / 1000;
const WATERS = {waters: [['Hove', 'a', 'England', 50.82, -0.17, 'sea', 1], ['Brighton <Central>', 'b', 'England', 50.82, -0.14, 'sea', 1], ['A lake', 'c', 'England', 52, -1, 'lake', 0]],
  waves: {days: DAYS.slice(0, 2), waters: {a: [0.6, 0.02]}}};
const BEACHES = {tides: {Brighton: [at('2026-12-13T06:30:00Z'), at('2026-12-13T19:05:00Z')]}, waters: {
  a: {r: ['Excellent', 2026], w: {[DAYS[0]]: 23, [DAYS[2]]: 8}, t: {[DAYS[0]]: 10}, g: 'Brighton'},
  b: {a: 'Advice against bathing applies here.'}}};
const spot = {id: 'r', name: 'A river', kind: 'river', river: '', area: 'Somewhere', source: 'curated', lat: 51, lon: -1,
  upstream_summary: {overflows: 1}, location: {mode: 'river'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.05, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 1},
  days: DAYS.map(date => ({date, label: 'low', risk: 0.05, rain_48h_mm: 4, expected_spilling_overflows: 0.2, in_validated_season: false}))};

function page(on, saved) {
  process.env.DIPCAST_BEACH_COMPARE = on ? '1' : '';
  const ctx = context(Date.parse('2026-12-11T09:00:00Z'), '');
  ctx.localStorage = {getItem: k => k === 'swimsignal.waters' ? JSON.stringify(saved) : null, setItem() {}, removeItem() {}};
  ctx.IN = {data: {generated_at: GEN, build: {live_feeds: {polled_at: '2026-12-10 23:00:00+00:00'}}, spots: [spot]}, WATERS, BEACHES};
  vm.runInContext('PVBuilt.load(IN.data, {}, null);', ctx);
  return day => vm.runInContext(`PVBuilt.compare('${day}', IN.WATERS, IN.BEACHES)`, ctx);
}
const words = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const SAVED = [['a', 'Hove'], ['b', 'Brighton Central'], ['c', 'A lake']];

test('off unless the build switches it on', () => { assert.equal(page(false, SAVED)(DAYS[0]), ''); });

test('one column a saved sea beach, with official advice above and nothing made up', () => {
  const h = page(true, SAVED)(DAYS[0]), w = words(h);
  assert.equal((h.match(/scope="col"/g) || []).length, 2, 'the lake is not a column');
  assert.match(h, /Brighton &lt;Central&gt;/);
  assert.match(w, /official advice now\. Advice against bathing applies here\./);
  assert.match(w, /Waves 0\.6 m No forecast/);
  assert.match(w, /Wind 23 mph No forecast/);
  assert.match(w, /Official rating Excellent 2026 None here/);
});

test('a later day says it has no waves that far ahead, and lists both high waters', () => {
  const w = words(page(true, SAVED)(DAYS[2]));
  assert.match(w, /Waves Not this far ahead Not this far ahead/);
  assert.match(w, /Wind 8 mph/);
  assert.match(w, /High water 06:30, 19:05 at Brighton No times/);
  assert.doesNotMatch(w, /Sewage overflows/, 'the count is for today only');
  assert.equal(P.highsOn(BEACHES.tides.Brighton, DAYS[0]), '');
});

test('one saved beach says to save another; none draws nothing to read', () => {
  assert.match(words(page(true, [['a', 'Hove']])(DAYS[0])), /Save another beach/);
  assert.equal(words(page(true, [['c', 'A lake']])(DAYS[0])), '');
});
