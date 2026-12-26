// Plan a swim never suggests a place on a day its guide says it is closed to swimmers (docs/DESIGN.md, 25 December
// 2026): from Hyde Park it put The Serpentine first on Christmas Day.
//   TZ=UTC node --test tests/site_preview_plan_season.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const {context} = require('../scripts/prerender_preview.js');
const {planClosed} = require('../src/dipcast/site/plan.js');

const WORDS = 'Closed for winter: the last public swim was on 24 September.';
const season = {closed: ['09-25', '05-14'], says: [{text: WORDS, source: 'The Parks'}]};
const spot = (day, id, name, lat, more = {}) => ({id, name, kind: 'lake', river: '', area: 'London', source: 'curated', lat, lon: -0.17,
  upstream_summary: {overflows: 10}, location: {mode: 'lake'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.05, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 8},
  days: [{date: day, label: 'low', risk: 0.05, rain_48h_mm: 4, expected_spilling_overflows: 0.2, in_validated_season: false}],
  weather: {days: [{date: day, tmax: 8, sunrise: '08:00', sunset: '16:00', wind_kmh: 10}]}, ...more});

function plan(day, {more = '', only = false, season: its = season} = {}) {
  const gen = `${day}T09:00:00+00:00`, ctx = context(Date.parse(gen), '');
  const spots = [spot(day, 'serp', 'The Serpentine', 51.505, {season: its}), ...(only ? [] : [spot(day, 'open', 'Open Lake', 51.55), spot(day, 'third', 'Third Lake', 51.6)])];
  ctx.IN = {generated_at: gen, build: {live_feeds: {polled_at: `${day} 08:50:00+00:00`}}, spots};
  const [h, list] = vm.runInContext(`PVBuilt.load(IN, {}, null); const list = PVBuilt.plan({ day: '${day}', within: 20, kind: 'all'${more}, from: { name: 'Start', lat: 51.505, lon: -0.17 } }, { waters: [] }); [PVBuilt.answer(), list]`, ctx);
  const [offered, apart = ''] = h.split('Closed to swimmers on this day');
  return {offered, apart, list};
}

test('the days closed run over the new year, both ends closed', () => {
  const s = {season};
  for (const [d, shut] of [['2026-09-24', false], ['2026-09-25', true], ['2026-12-25', true], ['2027-01-01', true], ['2027-05-14', true], ['2027-05-15', false], ['2027-07-01', false]])
    assert.equal(planClosed(s, d), shut, d);
  assert.equal(planClosed({season: {closed: ['06-01', '06-30']}}, '2027-06-15'), true);
  assert.equal(planClosed({season: {closed: ['06-01', '06-30']}}, '2027-07-01'), false);
  assert.equal(planClosed({season: {closed: ['2026-09-28']}}, '2027-07-01'), true, 'no opening day known');
  assert.equal(planClosed({season: {closed: ['2026-09-28']}}, '2026-09-27'), false);
  assert.equal(planClosed({season: {says: [{text: 'Members only.'}]}}, '2026-12-25'), false, 'who may swim is not a closure');
  assert.equal(planClosed({}, '2026-12-25'), false);
});

test('a closed place is not offered: it is listed apart with the words of its guide', () => {
  const {offered, apart, list} = plan('2026-12-25');
  assert.doesNotMatch(offered, /The Serpentine/);
  assert.match(offered, /<h3><a [^>]*>Open Lake<\/a>/);
  assert.ok(apart.includes('The Serpentine') && apart.includes(`${WORDS} (The Parks)`));
  assert.equal(list.split('Season: closed to swimmers on this day').length, 2);
});

test('in its season it is offered, with the same words beside it', () => {
  const {offered, apart, list} = plan('2027-07-01');
  assert.match(offered, /<h3><a [^>]*>The Serpentine<\/a>/);
  assert.ok(offered.includes(WORDS) && !apart && !list.includes('closed to swimmers'));
});

test('a place open only to some is offered with that said', () => {
  const {offered} = plan('2026-12-25', {only: true, season: {says: [{text: 'Open to members and their guests only.', source: 'The Club'}]}});
  assert.ok(offered.includes('The Serpentine') && offered.includes('Open to members and their guests only. (The Club)'));
});

test('one the reader picked stays, with the words on it; with nowhere else, no place is suggested', () => {
  const own = plan('2026-12-25', {more: ", spot: 'serp'"});
  assert.match(own.offered, /<h3><a [^>]*>The Serpentine<\/a>/);
  assert.ok(own.offered.includes(WORDS) && !own.apart);
  const none = plan('2026-12-25', {only: true});
  assert.match(none.offered, /No place to suggest/);
  assert.ok(none.apart.includes(WORDS));
});
