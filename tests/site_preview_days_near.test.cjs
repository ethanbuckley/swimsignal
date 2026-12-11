// The days near a town (docs/DESIGN.md, "The days near a town", 11 December 2026): over the places near a town, a
// postcode or where you are, one tile with a row a day: how many of the listed places within reach are at low risk,
// the nearest of them, and that place's weather. These hold the rules that are about truth: low is the level's own
// low and nothing else, a place with no daily level and a place under official advice restricting swimming are never
// counted low, the reach is said, and a town typed in full finds that town alone.
//   node --test tests/site_preview_days_near.test.cjs
process.env.TZ = 'Europe/London';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
const L = require(path.join(SITE, 'levels.js')), EA = require(path.join(SITE, 'eatoday.js'));
Object.assign(globalThis, L, EA);
const M = require(path.join(SITE, 'preview/model.js'));
const JS = fs.readFileSync(path.join(SITE, 'preview/app.js'), 'utf8'), CSS = fs.readFileSync(path.join(SITE, 'preview/preview.css'), 'utf8');

const GEN = '2026-12-10T23:08:00+00:00', NOW = Date.parse('2026-12-11T08:00:00Z');
const DAYS = ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14'];
const RISK = {low: 0.05, moderate: 0.2, high: 0.5, 'very high': 0.8};
const LEEDS = {lat: 53.8, lon: -1.55};
// A place `north` degrees of latitude north of Leeds (one degree is about 69 miles).
const spot = (id, north, labels, extra = {}) => ({id, name: `River ${id}`, kind: 'river', river: `River ${id}`, area: 'Yorkshire', source: 'curated',
  lat: LEEDS.lat + north, lon: LEEDS.lon, upstream_summary: {overflows: 10}, location: {mode: 'river'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: labels[0], risk: RISK[labels[0]], discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 8},
  days: labels.map((l, i) => ({date: DAYS[i], label: l, risk: RISK[l], rain_48h_mm: 4, expected_spilling_overflows: 0.2, in_validated_season: false})),
  weather: {days: DAYS.map((d, i) => ({date: d, tmax: 6 + i, sunrise: '08:17', sunset: '15:45', wind_kmh: 10 + i, gust_kmh: 30}))}, ...extra});
const tarn = (id, north) => spot(id, north, [], {kind: 'lake', river: '', upstream_summary: {overflows: 0}, days: [], now: null,
  error: 'An isolated lake: the river network links no monitored storm overflow to it, so the forecast has nothing to say about it.'});
const NOTICE = [{line: 'Environment Agency: advice against bathing (harmful algae) since 19 Jun 2026', publisher: 'Environment Agency',
  link: 'https://environment.data.gov.uk/bwq/profiles/profile.html?site=ukj2310-11945', since: '2026-06-19', checked: '2026-12-10', state: 'checked', restricts: true}];

test('each day counts the places within reach at low risk, names the nearest, and gives its weather there', () => {
  const spots = [spot('near', 0.1, ['high', 'low', 'moderate', 'high']), spot('mid', 0.2, ['high', 'low', 'high', 'low']),
    spot('far', 0.5, ['low', 'low', 'low', 'low'])];   // about 35 miles north: outside 20 miles
  M.prepare({generated_at: GEN, build: {}, spots}, NOW);
  const D = M.daysNear(spots, LEEDS, DAYS, 20);
  assert.equal(D.miles, 20); assert.equal(D.n, 2);
  assert.deepEqual(D.days.map(d => d.low), [0, 2, 0, 1]);
  assert.equal(D.days[1].place.id, 'near', 'the nearest at low risk is named');
  assert.equal(D.days[3].place.id, 'mid');
  assert.match(D.days[1].place.said, /^\d+ miles north$/);
  assert.equal(D.days[1].weather, 'High 7°, wind 11 km/h, light 08:17 to 15:45', "that place's own weather that day");
  // None within 20 miles: the nearest at low risk out to 40 miles is named, and said to be beyond the reach.
  assert.equal(D.days[0].place.id, 'far'); assert.equal(D.days[0].beyond, true); assert.equal(D.days[1].beyond, false);
  // The first day with the most at low risk.
  assert.equal(D.most, DAYS[1]);
  // A day's marks are its places' levels, low first.
  assert.deepEqual(D.days[2].marks, ['lv-moderate', 'lv-high']);
  assert.deepEqual(D.days[3].marks, ['lv-low', 'lv-high']);
});

test('a place with no daily level, or under official advice restricting swimming, is never counted low', () => {
  const spots = [tarn('tarn', 0.05), spot('advised', 0.08, ['low', 'low', 'low', 'low'], {official: NOTICE}), spot('raised', 0.1, ['high', 'high', 'high', 'high'])];
  M.prepare({generated_at: GEN, build: {}, spots}, NOW);
  const D = M.daysNear(spots, LEEDS, DAYS, 20);
  assert.equal(D.n, 3);
  assert.deepEqual(D.days.map(d => d.low), [0, 0, 0, 0]);
  assert.equal(D.most, null, 'no day has a place at low risk, so none is the most');
  assert.equal(D.plain, 1, 'the place with no monitored overflow upstream is counted apart');
  assert.ok(D.days.every(d => !d.place || d.place.id !== 'advised' && d.place.id !== 'tarn'));
  assert.ok(D.days[0].marks.includes('lv-clear') && !D.days[0].marks.slice(0, 1).includes('lv-clear'), 'no monitored overflow is drawn after the levels');
});

test('the reach widens to 40 miles only when no place is within 20, and there is no tile past 40', () => {
  const spots = [spot('thirty', 0.45, ['low', 'high', 'high', 'high'])];
  M.prepare({generated_at: GEN, build: {}, spots}, NOW);
  const D = M.daysNear(spots, LEEDS, DAYS, 20);
  assert.equal(D.miles, M.FAR_MILES); assert.equal(D.n, 1); assert.equal(D.days[0].low, 1); assert.equal(D.days[1].place, null);
  assert.equal(M.daysNear([spot('sixty', 0.9, ['low', 'low', 'low', 'low'])], LEEDS, DAYS, 20), null);
  assert.equal(M.daysNear(spots, null, DAYS, 20), null);
  assert.equal(M.daysNear(spots, LEEDS, [], 20), null);
});

test('a town typed in full finds that town alone; two of a name not typed in full are both found', () => {
  const places = [['Leeds', 53.8, -1.55], ['Leedstown', 50.15, -5.36], ['Leeds, Maidstone', 51.25, 0.62], ['St Ives, Cornwall', 50.21, -5.48], ['St Ives, Dorset', 50.83, -1.8]];
  assert.deepEqual(M.findTowns(places, 'Leeds').map(t => t.name), ['Leeds']);
  assert.deepEqual(M.findTowns(places, 'leeds').map(t => t.name), ['Leeds']);
  assert.deepEqual(M.findTowns(places, 'Leed').map(t => t.name), ['Leeds', 'Leedstown']);
  assert.deepEqual(M.findTowns(places, 'St Ives').map(t => t.name), ['St Ives, Dorset', 'St Ives, Cornwall']);
});

test('the page draws the tile over the places near a town and near you, with its words and the reach said', () => {
  assert.match(JS, /function daysNearHtml\(from, name, day\)/);
  assert.match(JS, /if \(here && q\.length < 2\) out \+= daysNearHtml\(here, 'where you are', day\);/);
  assert.match(JS, /let nearOut = points\.length \? daysNearHtml\(points\[0\], points\[0\]\.name, day\) : '';/);
  const fn = JS.slice(JS.indexOf('function daysNearHtml'), JS.indexOf('// Everything under the day control'));
  assert.match(fn, /Within \$\{D\.miles\} miles of/);
  assert.match(fn, /Low risk is the forecast for sewage pollution, not a safety check\./);
  assert.match(fn, /no monitored overflow upstream, so no daily level/);
  assert.match(fn, /class="dn-bar" aria-hidden="true"/, 'the bar is a glance: the words carry the count');
  assert.match(fn, /data-day="\$\{d\.date\}"/, "a day's name shows the list for that day");
  assert.doesNotMatch(fn, /\bsafe\b(?! check)|\bclean\b|\bbest\b/i);
  assert.doesNotMatch(fn, /—/);
  // Another town's beaches are not measured against the first town (Leeds found Leedstown's beaches first).
  assert.match(JS, /km\(outside\.filter\(w => !w\.from \|\| w\.from === points\[0\]\.name\)\)/);
  // Every size in the tile's rules is a token, and nothing the app look bans.
  const css = CSS.slice(CSS.indexOf('/* The days near a town'));
  assert.ok(css.length > 200);
  assert.doesNotMatch(css, /font(?:-size)?:[^;]*?\d+px/); assert.doesNotMatch(css, /box-shadow|gradient|uppercase/);
});
