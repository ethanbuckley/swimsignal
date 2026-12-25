// A death in the water a place's guide gives stands above the forecast on its page, with its source, and changes nothing else
// (docs/DESIGN.md, "Deaths in the water stand above the forecast").
//   TZ=UTC node --test tests/site_preview_danger.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const {context} = require('../scripts/prerender_preview.js');

const GEN = '2026-12-10T23:08:00+00:00', DAY = '2026-12-11';
const LINE = 'A man died here in <July> 2020.';
const spot = more => ({id: 'x', name: 'Linton Falls', kind: 'river', river: 'River Wharfe', area: 'Yorkshire', source: 'curated', lat: 54.06, lon: -2.0,
  upstream_summary: {overflows: 10}, location: {mode: 'river'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.05, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 8},
  days: [{date: DAY, label: 'low', risk: 0.05, rain_48h_mm: 4, expected_spilling_overflows: 0.2, in_validated_season: false}], ...more});
const page = more => {
  const ctx = context(Date.parse(GEN), '');
  ctx.IN = {generated_at: GEN, build: {live_feeds: {polled_at: '2026-12-10 23:00:00+00:00'}}, spots: [spot(more)]};
  return vm.runInContext("PVBuilt.load(IN, {}, null); PVBuilt.place('x', {})", ctx);
};
const danger_note = [{text: LINE, source: 'Council', link: 'https://x.example/page'}];
const local_advice = {kind: 'advice', by: 'Estate', brief: 'The estate advises against swimming here', line: 'The estate advises against swimming. This is advice, not a ban.', link: 'https://e.example/', checked: '2026-12-22'};

test('the line and its source come before the level, outside any fold', () => {
  const h = page({danger_note}), at = h.indexOf('A man died here in &lt;July&gt; 2020.');
  assert.ok(at > 0 && at < h.indexOf('class="w-sum"'));
  assert.ok(h.includes('<h2 id="official-h">Danger in the water</h2>') && h.includes('<a href="https://x.example/page">Source: Council</a>'));
  assert.equal(h.slice(0, at).split('<details').length, h.slice(0, at).split('</details>').length);
  assert.doesNotMatch(h, /Follow this|Read this notice first/);   // no advice, so nothing to follow
});

test('beside advice against swimming it is in the same notice, after it', () => {
  const h = page({danger_note, local_advice});
  assert.equal(h.split('class="official"').length, 2);
  assert.ok(h.indexOf('not a ban') < h.indexOf('A man died here') && !h.includes('Danger in the water'));
});

test('without one the page says nothing of it', () => {
  assert.ok(!page({}).includes('class="official"'));
});
