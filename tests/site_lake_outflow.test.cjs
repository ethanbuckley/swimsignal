// Windermere's reading in words (preview/model.js, waterTemp).
'use strict';
const test = require('node:test'), assert = require('node:assert'), path = require('node:path');
const SITE = path.join(__dirname, '../src/dipcast/site');
Object.assign(globalThis, require(path.join(SITE, 'levels.js')), require(path.join(SITE, 'eatoday.js')));
const P = require(path.join(__dirname, '../src/dipcast/site/preview/model.js'));

test('the reading says where it was taken and how close it came to the lake', () => {
  const now = Date.now(), day = new Date(now).toLocaleDateString('en-CA', { timeZone: 'Europe/London' });
  const w = { temp_c: 7.7, where: 'at Newby Bridge, where the lake flows out', observed_at: new Date(now - 36e5).toISOString(), close: { of: 'south of the lake', within_c: 1.2, days: 123 } };
  const got = P.waterTemp({ kind: 'lake', water_temp: w }, day, now);
  assert.strictEqual(got.value, '7.7 °C');
  assert.match(got.note, /^Measured at Newby Bridge, where the lake flows out, .* ago\. Within 1\.2 °C of UKCEH samples from the south of the lake on 9 days in 10, over 123 days\.$/);
  const plain = P.waterTemp({ kind: 'river', water_temp: { ...w, close: undefined } }, day, now);
  assert.match(plain.note, / ago\.$/);
});

test('the estimate in the five days points to the reading, while it is fresh', () => {
  const src = require('node:fs').readFileSync(path.join(SITE, 'preview/fivedays.js'), 'utf8');
  const outflowOf = new Function('isNum', `${src.match(/const outflowOf = .*/)[0]} return outflowOf;`)(Number.isFinite);
  const w = { temp_c: 7.7, where: 'at Newby Bridge, where the lake flows out', observed_at: new Date().toISOString(), close: {} };
  assert.strictEqual(outflowOf({ water_temp: w }), ' The sensor at Newby Bridge, where the lake flows out, read 7.7\u00a0°C: go by that first.');
  assert.strictEqual(outflowOf({ water_temp: { ...w, observed_at: '2020-01-01T00:00:00Z' } }), '');
  assert.strictEqual(outflowOf({ water_temp: { ...w, close: undefined } }), '');
});
