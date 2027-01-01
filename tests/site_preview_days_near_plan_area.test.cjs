// The days-near tile on Plan and on an area's page (docs/DESIGN.md, "The days near a town, on Plan and an area",
// 11 December 2026): the same P.daysNear over Plan's places (its start, its distance, its kind of water) in place of
// the one line naming a better day, and over an area's own places, titled "In <area>", with no distances.
//   TZ=UTC node --test tests/site_preview_days_near_plan_area.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {context} = require('../scripts/prerender_preview.js');

const JS = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/app.js'), 'utf8');
const GEN = '2026-12-10T23:08:00+00:00';
const DAYS = ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14'];
const RISK = {low: 0.05, moderate: 0.2, high: 0.5};
const AMBLESIDE = {lat: 54.43, lon: -2.96};
// A place `north` degrees of latitude north of Ambleside (one degree is about 69 miles).
const spot = (id, north, labels, extra = {}) => ({id, name: `Water ${id}`, kind: 'lake', river: '', area: 'Cumbria and the Lake District', source: 'curated',
  lat: AMBLESIDE.lat + north, lon: AMBLESIDE.lon, upstream_summary: {overflows: 10}, location: {mode: 'lake'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: labels[0], risk: RISK[labels[0]], discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 8},
  days: labels.map((l, i) => ({date: DAYS[i], label: l, risk: RISK[l], rain_48h_mm: 4, expected_spilling_overflows: 0.2, in_validated_season: false})),
  weather: {days: DAYS.map((d, i) => ({date: d, tmax: 6 + i, sunrise: '08:17', sunset: '15:45', wind_kmh: 10 + i}))}, ...extra});
const SPOTS = [spot('near', 0.05, ['high', 'low', 'high', 'low']), spot('mid', 0.15, ['high', 'low', 'moderate', 'high']),
  spot('river', 0.1, ['low', 'low', 'low', 'low'], {kind: 'river', river: 'River Rothay'}),
  spot('far', 0.6, ['low', 'low', 'low', 'low']),   // about 41 miles north: outside 20 miles
  spot('york', -0.5, ['low', 'high', 'high', 'high'], {area: 'Yorkshire'}), spot('dales', -0.4, ['high', 'low', 'low', 'high'], {area: 'Yorkshire'})];

function page() {
  const ctx = context(Date.parse(GEN), '');
  ctx.IN = {data: {generated_at: GEN, build: {live_feeds: {polled_at: '2026-12-10 23:00:00+00:00'}}, spots: SPOTS}};
  vm.runInContext('PVBuilt.load(IN.data, {}, null);', ctx);
  return code => vm.runInContext(code, ctx);
}
const words = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const tile = h => { const m = h.match(/<section class="block daysnear"[\s\S]*?<\/section>/); return m ? m[0] : null; };
const plan = (run, within, kind = 'all') => run(`PVBuilt.plan({ day: '${DAYS[0]}', within: ${within}, kind: '${kind}', from: { name: 'Ambleside', lat: ${AMBLESIDE.lat}, lon: ${AMBLESIDE.lon} } })`);

test('Plan: the tile counts the places within the chosen distance of the start, and the better-day line is gone', () => {
  const run = page(), html = plan(run, 20), t = tile(html);
  assert.ok(t, 'the tile is drawn');
  assert.ok(html.indexOf(t) < html.indexOf('places within 20 miles of Ambleside</h2>'), 'above the list');
  assert.match(words(t), /^Within 20 miles of Ambleside Best on Saturday 3 of 3 places at low risk, more than any other day/);
  assert.match(words(t), /Fri 11 1 of 3 at low risk Water river , \d+ miles? north/);
  assert.match(t, /href="\?view=plan#[^"]*day=2026-12-12/, "a day's link is Plan's on that day");
  assert.ok(!/class="better"/.test(html) && !/More of these are at low risk/.test(html));
});

test('Plan: the kind of water chosen is what is counted, and "Any distance" counts every place of that kind', () => {
  const run = page();
  const lakes = words(tile(plan(run, 20, 'lake')));
  assert.match(lakes, /^Lakes within 20 miles of Ambleside Best on Saturday 2 of 2 places at low risk/);
  const any = words(tile(plan(run, 0, 'lake')));
  assert.match(any, /^Lakes at any distance from Ambleside /);
  assert.match(any, /of 5 at low risk/, 'every lake, Yorkshire included');
});

test('an area\'s page: "Low risk in <area>, day by day", its own places only, no distances, the day links keep the area', () => {
  const run = page();
  const html = run(`PVBuilt.home({ area: 'Yorkshire', day: '${DAYS[0]}' })`), t = tile(html);
  assert.ok(t && html.indexOf(t) < html.indexOf('class="area-page"'), 'the tile, above the area\'s waters');
  const w = words(t);
  assert.match(w, /^Low risk in Yorkshire, day by day Best on Friday 1 of 2 places at low risk, also Saturday and Sunday/);
  assert.match(w, /None of 2 at low risk/);
  assert.doesNotMatch(w, /miles/, 'no distance from the middle of an area');
  assert.match(t, /href="\?area=Yorkshire&amp;day=2026-12-12"|href="\?area=Yorkshire&day=2026-12-12"/);
});

test('one daysNear: the tile on all three is daysNearHtml, and the model has one copy of the counting', () => {
  // Two calls: daysNearHtml, and the next look's Plan day boxes (?ui=next), which read the same counts.
  assert.equal((JS.match(/P\.daysNear\(/g) || []).length, 2);
  assert.equal((JS.match(/daysNearHtml\(/g) || []).length, 6, 'its definition, two home calls, Plan, an area in each look');
  assert.ok(!/betterDay\(/.test(JS));
  // The figure's "Best today" / "Best on <day>" is the one allowed use (Ethan's card, 1 January 2027).
  assert.doesNotMatch(JS.slice(JS.indexOf('function daysNearHtml'), JS.indexOf('// Everything under the day control'))
    .replace(/'Best today' : `Best on \$\{dayNm\(most\.date\)\}`/, '').replace(/\/\/.*$/gm, ''), /—|\bbest\b/i);
});
