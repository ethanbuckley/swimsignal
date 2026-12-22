// Official bathing waters with no forecast on Plan a swim and on an area's page (22 December 2026).
const test = require('node:test'), assert = require('node:assert'), fs = require('node:fs'), path = require('node:path');
const M = require('../src/dipcast/site/preview/model.js');
const JS = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/app.js'), 'utf8');

const AT = {lat: 53, lon: -8};
const row = (name, lat, kind) => [name, name, 'Republic of Ireland', lat, -8, kind, 0];
const WATERS = [row('far-lake', 54, 'lake'), row('lake', 53.1, 'lake'), row('river', 53.05, 'river'), row('beach', 53.01, 'sea'), ['old', 'old', 'x', 53, -8]];

test('a plan takes the lakes and rivers it asked for, nearest first, and never the sea', () => {
  const names = (...a) => M.inlandNear(WATERS, AT, ...a).rows.map(w => w.name);
  assert.deepEqual(names(20), ['river', 'lake']);
  assert.deepEqual(names(20, 6, 'lake'), ['lake']);
  assert.deepEqual(names(20, 6, 'river'), ['river']);
  assert.deepEqual(names(20, 6, 'sea'), []);
  assert.deepEqual(names(20, 6, 'designated'), []);
  assert.deepEqual(names(0), ['river', 'lake', 'far-lake']);
  assert.equal(M.inlandNear(WATERS, AT, 20, 1).count, 2);
});

test('an area lists each water near any of its places once, with the place it is nearest', () => {
  const places = [{name: 'A', lat: 53, lon: -8}, {name: 'B', lat: 53.1, lon: -8}];
  const r = M.watersByPlaces(WATERS, places, 10);
  assert.deepEqual(r.rows.map(w => [w.name, w.by]), [['lake', 'B'], ['old', 'A'], ['beach', 'A'], ['river', 'A']]);
  assert.equal(r.count, 4);
  assert.deepEqual(M.watersByPlaces(null, places), {rows: [], count: 0});
});

test('both pages use them, with no level', () => {
  assert.match(JS, /const sea = planInlandHtml\(start, name\) \+/);
  assert.match(JS, /\$\{areaOfficialHtml\(ps\)\}/);
});
