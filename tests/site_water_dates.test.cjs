// The line under today's water temperature (preview/model.js, waterDates).
'use strict';
const test = require('node:test'), assert = require('node:assert'), path = require('node:path');
const P = require(path.join(__dirname, '../src/dipcast/site/preview/model.js'));
const NOW = Date.parse('2026-12-23T09:00:00Z');
const D = { day: '2026-12-23', low: 6, high: 8, years: [2005, 2025] };

test('the line names the years', () => {
  const got = P.waterDates(D, '2026-12-23', NOW);
  assert.deepStrictEqual(got, ['Water samples near here around this date, 2005 to 2025: 8 in 10 read 6 to 8 °C.']);
  assert.doesNotMatch(got[0], /usual|safe/i);
});

test('nothing on another day, and a range built for yesterday is not shown', () => {
  assert.deepStrictEqual(P.waterDates(D, '2026-12-24', NOW), []);
  assert.deepStrictEqual(P.waterDates(null, '2026-12-23', NOW), []);
  assert.deepStrictEqual(P.waterDates({ ...D, day: '2026-12-22' }, '2026-12-23', NOW), []);
});

test('one figure when the range rounds to one, and the credit where the samples include UKCEH', () => {
  const [line] = P.waterDates({ day: '2026-12-23', low: 7, high: 7, years: [2007, 2025], ukceh: true }, '2026-12-23', NOW);
  assert.match(line, /8 in 10 read about 7 °C\. Includes UKCEH data/);
});

test('an estimate above the range says the water was mostly colder, in winter and only then', () => {
  const at = (temp_c, route = 'lake_off_season', date = '2026-12-23') => P.waterDates(D, '2026-12-23', NOW, { temp_c, route, date });
  assert.match(at(9)[1], /^Today's estimate is above that\. .*mostly colder than the estimate\.$/);
  assert.strictEqual(at(8).length, 1);
  assert.strictEqual(at(9, 'lake_model').length, 1);
  assert.strictEqual(at(9, 'lake_off_season', '2026-12-22').length, 1);
});
