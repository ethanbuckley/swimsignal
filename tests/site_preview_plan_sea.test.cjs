// Plan a swim's beaches and sea (docs/DESIGN.md, "Beaches and sea on Plan a swim", 17 December 2026): "Beaches and sea"
// among the kinds of water, and with every water chosen the beaches follow the forecast places. They come from
// water/index.json (water_pages.index: [name, id, where, lat, lon, kind, lifeguards]), nearest first, with no level.
//   TZ=UTC node --test tests/site_preview_plan_sea.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {context} = require('../scripts/prerender_preview.js');
const P = require('../src/dipcast/site/preview/model.js');
const PLANJS = require('../src/dipcast/site/plan.js');

const GEN = '2026-12-10T23:08:00+00:00', DAY = '2026-12-11';
const BUDE = {lat: 50.83, lon: -4.55};
// Real sampling points and RNLI units near Bude (data/raw), and a lake row and a row of an older file (no kind).
const WATERS = {waters: [
  ['Summerleaze', 'ukk3101-18100', 'England', 50.8318, -4.5532, 'sea', 1],
  ['Widemouth Sand', 'ukk3101-17900', 'England', 50.7903, -4.5562, 'sea', 1],
  ['Hartland Quay', 'ukk4202-18400', 'England', 50.9937, -4.5349, 'sea', 0],
  ['Upper Tamar Lake (a test row)', 'test-lake', 'England', 50.87, -4.43, 'lake', 0],
  ['An older row', 'ukk3101-00000', 'England', 50.84, -4.55],
  ['Croyde Bay', 'ukk4304-34200', 'England', 51.1315, -4.2385, 'sea', 1]]};   // about 24 miles from Bude
const spot = (id, lat, lon, kind = 'river') => ({id, name: `Water ${id}`, kind, river: '', area: 'Somewhere', source: 'curated', lat, lon,
  upstream_summary: {overflows: 10}, location: {mode: kind}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.05, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 8},
  days: [{date: DAY, label: 'low', risk: 0.05, rain_48h_mm: 4, expected_spilling_overflows: 0.2, in_validated_season: false}],
  weather: {days: [{date: DAY, tmax: 8, sunrise: '08:00', sunset: '16:00', wind_kmh: 10}]}});
const SPOTS = [spot('fowey', 50.49, -4.58), spot('far', 54.4, -3.0, 'lake')];

function page() {
  const ctx = context(Date.parse(GEN), '');
  ctx.IN = {data: {generated_at: GEN, build: {live_feeds: {polled_at: '2026-12-10 23:00:00+00:00'}}, spots: SPOTS}, waters: WATERS};
  vm.runInContext('PVBuilt.load(IN.data, {}, null);', ctx);
  return (within, kind) => vm.runInContext(`PVBuilt.plan({ day: '${DAY}', within: ${within}, kind: '${kind}', from: { name: 'Bude', lat: ${BUDE.lat}, lon: ${BUDE.lon} } }, IN.waters)`, ctx);
}
const words = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const sea = h => { const m = h.match(/<section class="block sea">[\s\S]*?<\/section>/); return m ? m[0] : ''; };

test('seaNear: only the sea, within the distance, nearest first, with the RNLI flag; an older row is never a beach', () => {
  const r = P.seaNear(WATERS.waters, BUDE, 20, 8);
  assert.deepEqual(r.rows.map(w => w.name), ['Summerleaze', 'Widemouth Sand', 'Hartland Quay']);
  assert.equal(r.count, 3);
  assert.deepEqual(r.rows.map(w => w.lifeguards), [true, true, false]);
  assert.equal(P.seaNear(WATERS.waters, BUDE, 0, 8).count, 4, '0 is any distance');
  assert.equal(P.seaNear(WATERS.waters, BUDE, 20, 1).rows.length, 1);
  assert.deepEqual(P.seaNear(null, BUDE), {rows: [], count: 0});
});

test('"Beaches and sea" is a kind a plan keeps in its address', () => {
  const h = PLANJS.planHash({day: DAY, from: {name: 'Bude', lat: 50.83, lon: -4.55}, within: 20, kind: 'sea'});
  assert.match(h, /kind=sea/);
  assert.equal(PLANJS.readPlan(h, [DAY]).kind, 'sea');
});

test('a plan can start from the westernmost Irish beaches (they were dropped at -8.7, 23 December 2026)', () => {
  const h = PLANJS.planHash({day: DAY, from: {name: 'Trá an Dóilín', lat: 53.2469, lon: -9.6297}, within: 20, kind: 'sea'});
  assert.deepEqual(PLANJS.readPlan(h, [DAY]).from, {name: 'Trá an Dóilín', lat: 53.2469, lon: -9.6297});
});

test('a beaches plan numbers its list as the map does; after the rivers and lakes the beaches have no numbers', () => {
  const html = page()(20, 'sea');
  assert.deepEqual([...html.matchAll(/data-pin="water:([^"]+)"><i class="nx-seanum" aria-hidden="true">(\d+)</g)].map(m => [m[2], m[1]]),
    [['1', 'ukk3101-18100'], ['2', 'ukk3101-17900'], ['3', 'ukk4202-18400']]);
  assert.doesNotMatch(page()(20, 'all'), /nx-seanum/);
});

test('Beaches and sea: the beaches alone, nearest first, the lifeguards and the RNLI licence, no level', () => {
  const html = page()(20, 'sea'), t = words(html);
  assert.match(t, /^Beaches and sea within 20 miles of Bude 3 official bathing waters, nearest first\./);
  assert.ok(t.indexOf('Summerleaze') < t.indexOf('Widemouth Sand') && t.indexOf('Widemouth Sand') < t.indexOf('Hartland Quay'));
  assert.match(t, /Summerleaze England · under a mile \S+ RNLI lifeguards in season/);
  assert.doesNotMatch(t, /Hartland Quay England · \d+ miles \S+ RNLI/, 'no unit listed there');
  assert.match(html, /href="water\/ukk3101-18100\/"/);
  assert.match(html, /GIS Open Data Licence/);
  assert.doesNotMatch(html, /Tamar|An older row|Water fowey/);
  assert.doesNotMatch(html, /lv-(low|moderate|high)|Low risk/, 'the sea has no level');
});

test('All waters: the forecast places first, then the beaches; a seaside start is no longer empty', () => {
  const html = page()(20, 'all'), t = words(html);
  assert.match(t, /^No river or lake SwimSignal forecasts within 20 miles of Bude The nearest is Water fowey/);
  assert.match(words(sea(html)), /^Beaches and sea within 20 miles of Bude 3 official bathing waters/);
  const far = page()(50, 'all');
  assert.ok(far.indexOf('Water fowey') < far.indexOf('Beaches and sea'), 'the forecast places lead');
  assert.match(words(sea(far)), /4 official bathing waters, the nearest 4 here|4 official bathing waters, nearest first/);
});

test('Rivers or lakes alone: no beaches; no beach in reach: the nearest and a wider look', () => {
  assert.equal(sea(page()(20, 'river')), '');
  const none = words(page()(5, 'sea'));
  assert.match(none, /^Beaches and sea within 5 miles of Bude/, 'Summerleaze is under a mile away');
  const ctx = context(Date.parse(GEN), '');
  ctx.IN = {data: {generated_at: GEN, build: {live_feeds: {polled_at: '2026-12-10 23:00:00+00:00'}}, spots: SPOTS}, waters: WATERS};
  vm.runInContext('PVBuilt.load(IN.data, {}, null);', ctx);
  const inland = words(vm.runInContext(`PVBuilt.plan({ day: '${DAY}', within: 20, kind: 'sea', from: { name: 'Keswick', lat: 54.6, lon: -3.14 } }, IN.waters)`, ctx));
  assert.match(inland, /^No beach or sea bathing water within 20 miles of Keswick The nearest is Croyde Bay , \d+ miles south/);
  assert.match(inland, /Look at any distance/);
});

test('the plan form keeps the field and its button in one row, the towns that match below (preview.css)', () => {
  const css = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/preview.css'), 'utf8');
  assert.match(css, /\.view-plan #offers \{ grid-column: 1 \/ -1; grid-row: 2; \}/);
  assert.match(css, /\.view-plan \.ask \.field \{ grid-column: 1; grid-row: 1; \}/);
  assert.match(css, /#offers:empty \{ display: none; \}/);
});

test('a beach rated Poor says so with its year wherever it is listed, and no other does', () => {
  const ctx = context(Date.parse(GEN), '');
  ctx.IN = {data: {generated_at: GEN, build: {live_feeds: {polled_at: '2026-12-10 23:00:00+00:00'}}, spots: SPOTS}, waters: {...WATERS, poor: {'ukk3101-17900': 2026}}};
  const h = vm.runInContext(`PVBuilt.load(IN.data, {}, null); PVBuilt.plan({ day: '${DAY}', within: 20, kind: 'sea', from: { name: 'Bude', lat: ${BUDE.lat}, lon: ${BUDE.lon} } }, IN.waters)`, ctx);
  assert.match(words(h), /Widemouth Sand England · [^·]*? Rated Poor in 2026/);
  assert.equal(h.split('Rated Poor').length, 2);
});
