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
  assert.equal(D.days[1].weather, 'Air up to 7°, wind 7 mph, light 08:17 to 15:45', "that place's own weather that day");
  // None within 20 miles: the nearest at low risk out to 40 miles is named, and said to be beyond the reach.
  assert.equal(D.days[0].place.id, 'far'); assert.equal(D.days[0].beyond, true); assert.equal(D.days[1].beyond, false);
  // The first day with the most at low risk, alone: no other day ties it, and nothing farther is named.
  assert.equal(D.most, DAYS[1]); assert.deepEqual(D.also, []); assert.equal(D.farther, null);
  // A day's marks are its places' levels, low first.
  assert.deepEqual(D.days[2].marks, ['lv-moderate', 'lv-high']);
  assert.deepEqual(D.days[3].marks, ['lv-low', 'lv-high']);
});

test('days that share the top count: the first is the figure, the rest are named after it', () => {
  const spots = [spot('a', 0.1, ['high', 'low', 'high', 'low']), spot('b', 0.15, ['high', 'low', 'high', 'low']), spot('c', 0.2, ['low', 'high', 'high', 'high'])];
  M.prepare({generated_at: GEN, build: {}, spots}, NOW);
  const D = M.daysNear(spots, LEEDS, DAYS, 20);
  assert.deepEqual(D.days.map(d => d.low), [1, 2, 0, 2]);
  assert.equal(D.most, DAYS[1], 'Saturday, the first of the two with two');
  assert.deepEqual(D.also, [DAYS[3]], 'Monday ties it');
  assert.equal(D.farther, null);
  // Three days on one count: the first, then the other two.
  const flat = [spot('x', 0.1, ['low', 'low', 'low', 'high'])];
  M.prepare({generated_at: GEN, build: {}, spots: flat}, NOW);
  const F = M.daysNear(flat, LEEDS, DAYS, 20);
  assert.equal(F.most, DAYS[0]); assert.deepEqual(F.also, [DAYS[1], DAYS[2]]);
});

test('no place at low risk within reach on any day: no day is the figure, and the nearest farther out is named with its day', () => {
  // Within 20 miles, never low; at about 28 miles, low on Sunday; at about 35 miles, low on Saturday. The nearer is named.
  const spots = [spot('raised', 0.1, ['high', 'high', 'moderate', 'high']), spot('sunday', 0.4, ['high', 'high', 'low', 'high']), spot('saturday', 0.5, ['high', 'low', 'high', 'high'])];
  M.prepare({generated_at: GEN, build: {}, spots}, NOW);
  const D = M.daysNear(spots, LEEDS, DAYS, 20);
  assert.equal(D.most, null); assert.deepEqual(D.also, []);
  assert.equal(D.farther.place.id, 'sunday'); assert.equal(D.farther.date, DAYS[2]);
  assert.match(D.farther.place.said, /^2\d miles north$/);
  // Nothing at low risk within 40 miles either: none named.
  const none = [spot('raised', 0.1, ['high', 'high', 'high', 'high']), spot('beyond', 0.7, ['low', 'low', 'low', 'low'])];   // about 48 miles
  M.prepare({generated_at: GEN, build: {}, spots: none}, NOW);
  const N = M.daysNear(none, LEEDS, DAYS, 20);
  assert.equal(N.most, null); assert.equal(N.farther, null); assert.equal(N.miles, 20); assert.equal(N.far, 40);
  // The reach already at 40 miles: nothing farther is looked for.
  const wide = [spot('thirty', 0.45, ['high', 'high', 'high', 'high'])];
  M.prepare({generated_at: GEN, build: {}, spots: wide}, NOW);
  const W = M.daysNear(wide, LEEDS, DAYS, 20);
  assert.equal(W.miles, 40); assert.equal(W.most, null); assert.equal(W.farther, null);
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
  // The strip draws the places the words count, and no green where none is low: until 23 December 2026 it drew all three,
  // the advised one green.
  assert.deepEqual(D.days[0].marks, ['lv-high', 'lv-none']);
  assert.ok(D.days.every(d => d.marks.length === d.n && d.marks.filter(m => m === 'lv-low').length === d.low));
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
  assert.match(JS, /function daysNearHtml\(from, name, day, o = \{\}\)/);
  assert.match(JS, /if \(here && q\.length < 2\) out \+= daysNearHtml\(here, 'where you are', day\);/);
  assert.match(JS, /let nearOut = points\.length \? daysNearHtml\(points\[0\], points\[0\]\.name, day\) : '';/);
  const fn = JS.slice(JS.indexOf('function daysNearHtml'), JS.indexOf('// Everything under the day control'));
  assert.match(fn, /`Within \$\{D\.miles\} miles of \$\{esc\(name\)\}`/);
  assert.match(fn, /Low risk is the forecast for sewage pollution, not a safety check\./);
  assert.match(fn, /no daily forecast and /);
  assert.match(fn, /class="dn-bar" aria-hidden="true"/, 'the bar is a glance: the words carry the count');
  assert.match(fn, /data-day="\$\{d\.date\}"/, "a day's name shows the list for that day");
  // The figure's line: "1 of 5 places at low risk, more than any other day"; on a tie "also Monday"; with none, no day.
  assert.match(fn, /\$\{most\.low\} of \$\{places\(most\.n\)\} at low risk, \$\{D\.also\.length \? `also \$\{esc\(P\.list\(D\.also\.map\(dayNm\)\)\)\}` : 'more than any other day'\}/);
  assert.match(fn, /: `None at low risk<small>on any of the next \$\{D\.days\.length\} days<\/small>`/);
  assert.match(fn, /Nearest at low risk: <a href="\$\{link\(\{ id: f\.place\.id, day: f\.date \}\)\}">\$\{esc\(f\.place\.name\)\}<\/a>\$\{away\(f\.place\)\}, \$\{esc\(dayWord\(f\.date\)\)\}\./);
  assert.match(fn, /No listed place within \$\{D\.far\} miles is at low risk on any of these days either\./);
  assert.match(fn, /const farther = most \|\| D\.miles >= D\.far \? ''/, 'nothing farther is said while a day has one, or when the reach is already 40 miles');
  assert.doesNotMatch(fn, /the most</, 'the old line is gone');
  // "Best today" and "Best on <day>" are the one allowed use, on Ethan's card of 1 January 2027 (DESIGN.md).
  assert.match(fn, /'Best today' : `Best on \$\{dayNm\(most\.date\)\}`/);
  assert.doesNotMatch(fn.replace(/'Best today' : `Best on \$\{dayNm\(most\.date\)\}`/, '').replace(/^\s*\/\/.*$/gm, ''), /\bsafe\b(?! check)|\bclean\b|\bbest\b/i);
  assert.doesNotMatch(fn, /—/);
  // Another town's beaches are not measured against the first town (Leeds found Leedstown's beaches first).
  assert.match(JS, /km\(outside\.filter\(w => !w\.from \|\| w\.from === points\[0\]\.name\)\.map\(away\)\)/);
  // Every size in the tile's rules is a token, and nothing the app look bans.
  const css = CSS.slice(CSS.indexOf('/* The days near a town'));
  assert.ok(css.length > 200);
  assert.doesNotMatch(css, /font(?:-size)?:[^;]*?\d+px/); assert.doesNotMatch(css, /box-shadow|gradient|uppercase/);
});

test('a town the places file lacks is never answered with the village whose name starts the same (25 December 2026)', () => {
  const places = [['Hullbridge', 51.62, 0.62], ['Perthy', 52.92, -2.9], ['Newcastle', 51.51, -3.58], ['Newcastle upon Tyne', 54.98, -1.61], ['Leeds', 53.8, -1.55], ['St Ives, Cornwall', 50.21, -5.48], ['Bradford', 53.79, -1.75], ['Bradford-on-Avon', 51.35, -2.25]];
  const wider = [['Hull', 53.745, -0.335, 7], ['Perth', 56.395, -3.431, 8], ['Leeds', 53.796, -1.548, 6], ['St Ives', 50.211, -5.48, 11], ['Newcastle upon Tyne', 54.973, -1.614, 9], ['Newcastle', 54.218, -5.89, 10], ['Bradford', 53.794, -1.752, 9], ['Bradford-on-Avon', 51.35, -2.25, 11], ['Dublin', 53.33, -6.25, 5]];
  const names = (q, w = wider) => M.findTowns(places, q, 2, w).map(t => `${t.name} ${t.lat}`);
  assert.deepEqual(names('Hull'), ['Hull 53.745']);
  assert.deepEqual(names('Perth'), ['Perth 56.395']);
  assert.deepEqual(names('Hull', null), ['Hullbridge 51.62']);   // that list not read: as before
  assert.deepEqual(names('Leeds'), ['Leeds 53.8']);              // its own file first
  assert.deepEqual(names('St Ives'), ['St Ives, Cornwall 50.21']);
  assert.deepEqual(M.findTowns([['St Ives, Dorset', 50.83, -1.84], ['St Ives, Cornwall', 50.21, -5.48], ['St Ives, Huntingdonshire', 52.33, -0.08]], 'St Ives', 2,
    wider).map(t => t.name), ['St Ives, Cornwall', 'St Ives, Dorset']);   // the one on the map's list, not the shortest name
  assert.deepEqual(names('Bradford'), ['Bradford 53.79']);        // the city, not the town on the Avon
  assert.deepEqual(names('Dublin'), []);                         // nothing starts the same: the wider search answers
  assert.deepEqual(names('Newcastle'), ['Newcastle upon Tyne 54.973', 'Newcastle 51.51']);
});

test('a county or a country typed is answered with its beaches', () => {
  assert.deepEqual([M.coastNamed('Cornwall').id, M.coastNamed('cornwall beaches').id, M.coastNamed('beaches in Devon').id, M.coastNamed('Isle of Wight').id, M.coastNamed('Co Kerry').id], ['cornwall', 'cornwall', 'devon', 'isle-of-wight', 'kerry']);
  assert.equal(M.coastNamed('Wales').town, false); assert.equal(M.coastNamed('Cork').town, true);
  for (const q of ['Corn', 'Kentmere', 'Leeds', 'Wharfe', 'beach', '']) assert.equal(M.coastNamed(q), null, q);
  assert.match(JS, /href="beaches\/#\$\{coast\.id\}"/);
});
