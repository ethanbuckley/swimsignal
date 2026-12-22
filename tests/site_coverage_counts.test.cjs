// The counts the home page gives (22 December 2026): a place listed with no days is not a forecast, and the official
// waters outside the forecast are given only where the build counted them.
const test = require('node:test'), assert = require('node:assert'), fs = require('node:fs'), path = require('node:path');
const M = require('../src/dipcast/site/preview/model.js');
const JS = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/app.js'), 'utf8');

test('an isolated lake, listed with no days, is not counted as a forecast place', () => {
  assert.equal(M.forecastPlaces([{id: 'a', days: [{}]}, {id: 'lake', days: []}, {id: 'none'}]).length, 1);
});

test('the official waters are said to the hundred below, and not at all without a count', () => {
  assert.equal(M.outsideSaid(903), 'Official records for over 900 more bathing waters.');
  assert.equal(M.outsideSaid(1004), 'Official records for over 1,000 more bathing waters.');
  for (const n of [undefined, null, 0, 99]) assert.equal(M.outsideSaid(n), '');
});

test('the home page\'s forecast count is the places with a forecast, not every place listed', () => {
  assert.doesNotMatch(JS, /forecast for \$\{DATA\.spots\.length\}|\$\{DATA\.spots\.length\} places SwimSignal forecasts/);
  assert.match(JS, /Sewage pollution forecast for \$\{P\.forecastPlaces\(DATA\.spots\)\.length\} rivers and lakes/);
});
