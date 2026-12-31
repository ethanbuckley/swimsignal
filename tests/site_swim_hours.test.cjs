// Swim hours on Choose where to swim (DIPCAST_SWIM_WINDOW): the hours choose_map.cjs writes, and what rules.js makes of
// them with preview/swimwindow.js, the one rule for which hours fit.
const test = require('node:test'), assert = require('node:assert');
const R = require('../src/dipcast/site/choose/rules.js'), W = require('../src/dipcast/site/preview/swimwindow.js');
const { hoursOf } = require('../scripts/choose_map.cjs');

const DAY = '2026-07-04', T0 = Date.parse(`${DAY}T08:00:00Z`) / 36e5, NOW = Date.parse(`${DAY}T00:00:00Z`);   // 9am BST
const row = (wind, rain = wind.map(() => 0), waves = wind.map(() => null)) => [T0, wind, wind, rain, waves];
const lake = { kind: 'lake' }, beach = { kind: 'sea' };
const sum = { level: 'low', rain: 0, wind: [5, 30], gust: 30, waves: null, temp: 16 };
const limits = o => ({ ...R.NONE, ...o });

test('a calm morning before a windy afternoon fits, with its hours, where the whole day did not', () => {
  const f = limits({ wind: 10 }), w = R.swimHours(W, lake, DAY, row([8, 8, 10, 45, 45]), f, NOW);
  assert.strictEqual(w.state, 'window');
  assert.strictEqual(w.end - w.start, 3 * 36e5);
  assert.strictEqual(R.fits(lake, sum, f), 'no');
  assert.strictEqual(R.fits(lake, sum, f, w), 'yes');
});

test('one hour is not enough, and a missing figure is not a pass', () => {
  const f = limits({ wind: 10 });
  assert.strictEqual(R.fits(lake, sum, f, R.swimHours(W, lake, DAY, row([8, 45, 8, 45]), f, NOW)), 'no');
  assert.strictEqual(R.fits(lake, sum, f, R.swimHours(W, lake, DAY, row([null, null, null]), f, NOW)), 'unknown');
});

test('rain is added up over the hours, and waves are asked at beaches only', () => {
  const dry = limits({ dry: true });
  assert.strictEqual(R.swimHours(W, lake, DAY, row([8, 8, 8], [0.6, 0.6, 0.6]), dry, NOW).state, 'none');
  const waves = limits({ waves: 0.5 });
  assert.strictEqual(R.swimHours(W, lake, DAY, row([8, 8, 8]), waves, NOW).state, 'window');
  assert.strictEqual(R.swimHours(W, beach, DAY, row([8, 8, 8]), waves, NOW).state, 'cannot');
  assert.strictEqual(R.swimHours(W, beach, DAY, row([8, 8, 8], [0, 0, 0], [1.4, 1.4, 1.4]), waves, NOW).state, 'none');
});

test('pollution, water temperature and distance are not changed by the hours', () => {
  const w = R.swimHours(W, lake, DAY, row([8, 8, 8]), limits({ wind: 10 }), NOW);
  assert.strictEqual(R.fits(lake, { ...sum, level: 'high' }, limits({ wind: 10, pollution: 'low' }), w), 'no');
  assert.strictEqual(R.fits(lake, sum, limits({ temp: 17 })), 'no');
  assert.strictEqual(R.fits(lake, { ...sum, temp: null }, limits({ temp: 10 })), 'unknown');
  const d = { days: [DAY], places: [{ id: 'near', kind: 'lake', lat: 54.4, lon: -3 }, { id: 'far', kind: 'lake', lat: 51, lon: 0 }] };
  assert.deepStrictEqual(R.choose(d, { from: { lat: 54.4, lon: -3 }, day: DAY, limits: limits({ far: 10 }) }).fit.map(x => x.p.id), ['near']);
});

test('the build writes daylight hours still to come, with the waves of their own hour', () => {
  const start = `${DAY}T00:00:00Z`, fill = v => Array(24).fill(v);
  const doc = { start, hours: 24, light: [{ date: DAY, sunrise: '04:45', sunset: '21:40' }], hourly: { wind: fill(9.6), gust: fill(15), rain: fill(0.04), air: fill(15) } };
  const co = { start: Date.parse(start) / 1000 + 12 * 3600, h: [0.44, 0.9] };
  const [first, wind, , rain, waves] = hoursOf(doc, [DAY], co, Date.parse(`${DAY}T10:30:00Z`))[DAY];
  assert.strictEqual(first, Date.parse(`${DAY}T10:00:00Z`) / 36e5);   // 11am UK, the hour now part gone included
  assert.strictEqual(wind.length, 10);                                // to the hour that ends at 9pm
  assert.deepStrictEqual([wind[0], rain[0]], [10, 0]);
  assert.deepStrictEqual(waves.slice(0, 5), [null, null, 0.4, 0.9, null]);
});

test('up to three lead, each differing in one way, and none with a high risk or a warning', () => {
  const place = (id, m, level, temp, extra = {}) => ({ p: { id, kind: 'lake', ...extra }, s: { level, temp }, m, w: null });
  const fit = [place('warned', 1, 'low', 20, { danger: {} }), place('high', 2, 'high', 20), place('near', 3, 'moderate', 8), place('same', 4, 'moderate', 8),
    place('clean', 5, 'low', 8), place('warm', 6, 'moderate', 11), place('unknown', 7, null, 25)];
  assert.deepStrictEqual(R.leads(fit, false).map(x => [x.p.id, x.why]), [
    ['near', 'Nearest with no high risk or warning'], ['clean', 'Low pollution risk'], ['warm', 'Warmer water, about 11 °C']]);
  assert.deepStrictEqual(R.leads(fit.slice(2, 4), false).map(x => x.p.id), ['near']);   // nothing differs: one only
  assert.deepStrictEqual(R.leads(fit.slice(0, 2), false), []);
  assert.strictEqual(R.mayLead({ kind: 'sea' }, { level: null }), true);
});
