// The counts the site gives (22 December 2026). Three kinds of listed place: one with a daily spill forecast; one with
// five days of data but no monitored overflow counted upstream, which has no daily level; and one with no days at all.
// Only the first is counted as forecast, or in any "N of M at low risk".
const test = require('node:test'), assert = require('node:assert'), fs = require('node:fs'), path = require('node:path');
// In the page levels.js's names are globals, and model.js takes `daily` from it
Object.assign(globalThis, require('../src/dipcast/site/levels.js'), require('../src/dipcast/site/eatoday.js'));
const M = require('../src/dipcast/site/preview/model.js');
const JS = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/app.js'), 'utf8');

const DAYS = ['2026-12-22', '2026-12-23', '2026-12-24', '2026-12-25', '2026-12-26'];
const place = (id, overflows, days, extra = {}) => ({id, name: `Water ${id}`, area: 'Yorkshire', lat: 54, lon: -1.5,
  upstream_summary: {overflows}, location: {mode: 'river'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  days: days ? DAYS.map(date => ({date, label: 'low', risk: 0.02, rain_48h_mm: 1, expected_spilling_overflows: 0.1})) : [], ...extra});
const FORECAST = place('forecast', 4, true), UNLINKED = place('unlinked', 0, true),
  EMPTY = place('empty', 0, false, {error: 'An isolated lake: the river network links no monitored storm overflow to it.'});
const SPOTS = [FORECAST, UNLINKED, EMPTY];

test('only a place with a monitored overflow counted upstream is a forecast place', () => {
  assert.deepEqual(M.forecastPlaces(SPOTS).map(p => p.id), ['forecast']);
  assert.deepEqual(M.forecastPlaces([place('failed', 4, false, {error: 'forecast failed: x'})]), []);
});

test('the other two kinds are in neither half of "N of M at low risk"', () => {
  assert.deepEqual(M.tally(SPOTS, DAYS[0]), {n: 1, low: 1});
  const [a] = M.areas(SPOTS, DAYS[0]);
  assert.deepEqual([a.n, a.forecast, a.low], [3, 1, 1], 'an area lists three, forecasts one');
  const D = M.daysNear(SPOTS, {lat: 54, lon: -1.5}, DAYS, 20);
  assert.deepEqual([D.days[0].n, D.days[0].low, D.plain], [1, 1, 2]);
});

test('the opening says both counts as "more than" the hundred below, and claims no total without one', () => {
  const many = n => Array.from({length: n}, (_, i) => place(`p${i}`, 1, true));
  const listed = [...many(107), ...Array.from({length: 35}, (_, i) => place(`u${i}`, 0, true))];
  assert.equal(M.coverageSaid(listed, 903), 'Explore over 1,000 swimming locations, with five-day sewage spill forecasts at more than 100 river and lake spots.');
  assert.equal(M.coverageSaid(listed, undefined), 'Five-day sewage spill forecasts at more than 100 river and lake spots.');
  assert.match(M.coverageSaid(many(100), 0), /forecasts at 100 river and lake spots/, 'exactly a hundred is not "more than" a hundred');
});

test('Home and Map take their counts from those rules, never from the length of the list', () => {
  assert.match(JS, /\$\{P\.coverageSaid\(DATA\.spots, DATA\.waters_outside\)\} Not a water test\./);
  assert.match(JS, /\$\{P\.forecastPlaces\(DATA\.spots\)\.length\} of them with a daily spill forecast/);
  assert.doesNotMatch(JS, /forecast for \$\{DATA\.spots\.length\}|\$\{DATA\.spots\.length\} places SwimSignal forecasts/);
});

const PLAN = require('../src/dipcast/site/plan.js');

test('Saved, a river and Plan\'s areas say "low of n" of the forecast places only', () => {
  const S = M.savedRows(SPOTS, ['forecast', 'unlinked', 'empty', 'gone'], DAYS[0]);
  assert.deepEqual([S.rows.length, S.n, S.low, S.gone], [3, 1, 1, 1]);
  assert.equal(M.savedRows(SPOTS, ['unlinked', 'empty'], DAYS[0]).n, 0);
  const river = [place('top', 4, true, {river_below: [['mid', 2]]}), place('mid', 4, true, {river_below: [['end', 2]]}), place('end', 0, true)]
    .map(p => ({...p, river: 'River Test'}));
  const R = M.riverStretch(river, river[0], {spots: river}, (a, b) => a.river === b.river);
  assert.deepEqual([R.rows.length, R.days[0].n, R.days[0].low], [3, 2, 2]);
  const [a] = PLAN.planAreas(SPOTS, {kind: 'all', day: DAYS[0]}, () => 0);
  assert.deepEqual([a.total, a.low], [1, 1]);
});

test('no "low of n" on Saved, the river or the windows is taken from the number of rows', () => {
  assert.doesNotMatch(JS, /of \$\{S\.rows\.length\}|of \$\{R\.rows\.length\}|\$\{fwN\} of \$\{mine\.length\}/);
});
