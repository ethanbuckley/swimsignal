// The weather figure at a lake with no thermometer (lake_weather.py): the figure with its likely range, on the
// redesign's pages, and the evidence row under it.
//   node --test tests/site_water_temp_lake_weather.test.cjs
process.env.TZ = 'Europe/London';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
Object.assign(globalThis, require(path.join(SITE, 'levels.js')), require(path.join(SITE, 'eatoday.js')));
const M = require(path.join(SITE, 'preview/model.js'));
const CAT = JSON.parse(fs.readFileSync(path.join(__dirname, '../data/research/research_catalogue.v1.json'), 'utf8'));

const NOW = Date.now(), TODAY = new Date(NOW).toLocaleDateString('en-CA', {timeZone: 'Europe/London'});
const lake = e => ({id: 'a', name: 'Coniston', kind: 'lake', days: [], water_temp_est: {temp_c: 15, date: TODAY, route: 'lake_weather', low_c: 14, high_c: 16, typical_c: 1.1, ...e}});

test('the note gives the likely range', () => {
  assert.deepEqual(M.waterTemp(lake(), TODAY, NOW), {value: 'About 15 °C', note: 'A provisional estimate from the forecast weather. Likely 14 to 16 °C.'});
  assert.match(M.waterTemp(lake({low_c: 15, high_c: 15}), TODAY, NOW).note, /Likely about 15 °C\./);
});

test('its own row of evidence, not the failed lake test', () => {
  const keys = M.figuresShown(lake(), TODAY, NOW);
  assert.deepEqual(keys.filter(k => k.startsWith('water')), ['water-temp-weather']);
  const row = CAT.figures.find(f => f.figure === 'water-temp-weather');
  assert.ok(row.kinds.includes('lake'));
});
