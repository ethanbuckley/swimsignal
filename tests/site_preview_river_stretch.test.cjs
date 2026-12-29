// A river from the top down (docs/DESIGN.md, "A river from the top down", 11 December 2026): on a river place's page,
// the places on the same river that the downstream lists link, in the area page's order, a row each and a column a
// day; the face leads with the day that has the most at low risk. Drawn with the page's own code (PVBuilt.place).
//   TZ=UTC node --test tests/site_preview_river_stretch.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {context} = require('../scripts/prerender_preview.js');

const SITE = path.join(__dirname, '../src/dipcast/site');
const JS = fs.readFileSync(path.join(SITE, 'preview/app.js'), 'utf8'), MODEL = fs.readFileSync(path.join(SITE, 'preview/model.js'), 'utf8');
const OUTING = require(path.join(SITE, 'outing.js'));
const GEN = '2026-12-10T23:08:00+00:00';
const DAYS = ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14'];
const RISK = {low: 0.05, moderate: 0.2, high: 0.5};
// A Wharfe place; `down` lists the ids below it with km, as the build's downstream lists do.
const spot = (id, n, labels, down = [], extra = {}) => ({id, name: `River Wharfe, ${id}`, kind: 'river', river: 'River Wharfe', area: 'Yorkshire', source: 'curated', catchment: 'c1',
  lat: 54.1 - n * 0.05, lon: -2 + n * 0.05, downstream: down, upstream_summary: {overflows: 10}, location: {mode: 'river'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: labels[0], risk: RISK[labels[0]], discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 8},
  days: labels.map((l, i) => ({date: DAYS[i], label: l, risk: RISK[l], rain_48h_mm: 4, expected_spilling_overflows: 0.2, in_validated_season: false})),
  weather: {days: DAYS.map(d => ({date: d, tmax: 6, sunrise: '08:17', sunset: '15:45'}))}, ...extra});
// Top to bottom: linton, apple, bolton, ilkley. Burnsall has no list and nobody lists it. A different River Wharfe
// (another catchment) and a lake are not on it.
const WHARFE = [spot('ilkley', 3, ['high', 'low', 'high', 'low']), spot('bolton', 2, ['high', 'low', 'moderate', 'high'], [['ilkley', 11]]),
  spot('linton', 0, ['high', 'low', 'high', 'high'], [['apple', 8], ['bolton', 15.8]]), spot('apple', 1, ['low', 'high', 'high', 'high'], [['bolton', 7.8], ['ilkley', 18.8]]),
  spot('burnsall', 0.5, ['low', 'low', 'low', 'low']), spot('other', 4, ['low', 'low', 'low', 'low'], [], {catchment: 'c2'}),
  spot('tarn', 5, ['low', 'low', 'low', 'low'], [], {kind: 'lake', river: ''})];

function place(spots, id) {
  const ctx = context(Date.parse(GEN), '');
  ctx.IN = {data: {generated_at: GEN, build: {live_feeds: {polled_at: '2026-12-10 23:00:00+00:00'}}, spots}};
  vm.runInContext('PVBuilt.load(IN.data, {}, null);', ctx);
  ctx.IN = {id};
  return vm.runInContext('PVBuilt.place(IN.id, { detail: null, up: null })', ctx);
}
const sec = html => { const m = html.match(/<section class="riverdays[^"]*"[\s\S]*?<\/section>/); return m ? m[0] : null; };
const face = html => { const m = html.match(/data-sec="riverdays"[^>]*>[\s\S]*?<p class="sec-said">([\s\S]*?)<\/p><div class="sec-body">/); return m ? m[1] : null; };
const words = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

test('the face leads with the day that has the most places on the river at low risk', () => {
  const f = face(place(WHARFE, 'bolton'));
  assert.ok(f, 'the tile is drawn');
  assert.equal(words(f), 'Best day along the river Saturday 3 of 4 places on the Wharfe at low risk, more than any other day');
  // With none at low risk on any day, no day is the figure.
  const high = WHARFE.map(p => ({...p, now: {...p.now, label: 'high', risk: 0.5}, days: p.days.map(d => ({...d, label: 'high', risk: 0.5}))}));
  assert.equal(words(face(place(high, 'bolton'))), 'Down the river None at low risk of 4 places on the Wharfe, on any of the next 4 days');
});

test('the sheet: a row a place from the top down, a column a day, the short word and the full one for a screen reader', () => {
  const s = sec(place(WHARFE, 'bolton'));
  const names = [...s.matchAll(/<th scope="row">([\s\S]*?)<\/th>/g)].map(m => words(m[1]));
  assert.deepEqual(names, ['River Wharfe, linton', 'River Wharfe, apple', 'River Wharfe, bolton this place', 'River Wharfe, ilkley']);
  assert.equal((s.match(/<th scope="col"/g) || []).length, 1 + DAYS.length);
  // 11 December 2026: the table is named by the sheet's heading, so a screen reader says which table it is in.
  assert.match(s, /<h2 id="riverdays-h">/); assert.match(s, /<table class="rs-table" aria-labelledby="riverdays-h">/);
  assert.match(s, /<td class="lv-moderate"><i class="rs-mark" aria-hidden="true"><\/i><span aria-hidden="true">Moderate<\/span><span class="sr">[^<]*13 December[^<]*: moderate risk<\/span><\/td>/);
  assert.match(words(s), /Each row is the forecast at that place, not along the water between them\./);
  assert.match(words(s), /Not in this order, because the route data does not link it to these: River Wharfe, burnsall\./);
  assert.ok(!/other|tarn/.test(names.join()), 'another catchment\'s River Wharfe and a lake are not on it');
  assert.doesNotMatch(s, /—|\bsafe\b(?! check)/);
});

test('nothing under three linked places, nothing for a lake, and nothing where the order is not one line', () => {
  assert.equal(sec(place(WHARFE.filter(p => !['linton', 'apple'].includes(p.id)), 'bolton')), null);
  assert.equal(sec(place(WHARFE, 'tarn')), null);
  assert.equal(sec(place(WHARFE, 'burnsall')), null, 'linked to nothing');
  // Two arms below one place: neither leads to the other, so there is no top-down order to show.
  const fork = [spot('a', 0, ['low'], [['b', 5], ['c', 6]]), spot('b', 1, ['low']), spot('c', 2, ['low'])];
  assert.equal(sec(place(fork, 'a')), null);
});

test('the river rule is outing.js\'s, and the order is the area page\'s', () => {
  assert.equal(OUTING.outingSameRiver(WHARFE[0], WHARFE[1]), true);
  assert.equal(OUTING.outingSameRiver(WHARFE[0], WHARFE[6]), false);
  assert.match(JS, /P\.riverStretch\(DATA\.spots, s, DATA, outingSameRiver\)/);
  assert.match(MODEL, /const w = waters\(on\.filter\(p => seen\.has\(p\.id\)\), ds\[0\]\)\[0\];/);
  assert.match(fs.readFileSync(path.join(SITE, 'outing.js'), 'utf8'), /const river = outingSameRiver\(m, b\)/);
});
