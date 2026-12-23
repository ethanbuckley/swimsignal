// The labels on the site's drawings (src/dipcast/site/preview/marks.js; docs/DESIGN.md, "Every drawing gives its figures").
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const DIR = path.join(__dirname, '../src/dipcast/site/preview'), M = require(path.join(DIR, 'marks.js'));
test('a time is said in UK time, in winter and in summer', () => {
  assert.equal(M.clockSaid(Date.UTC(2026, 11, 22, 14)), 'Tue 22 Dec, 14:00');
  assert.equal(M.clockSaid(Date.UTC(2026, 6, 1, 14)), 'Wed 1 Jul, 15:00');
});
test('a line is read as pairs, and a broken pair is left out', () => {
  assert.deepEqual(M.parseLine('0:512,60:498,120:,x:4,180:0'), [[0, 512], [60, 498], [180, 0]]);
  assert.deepEqual(M.parseLine(undefined), []);
});
test('the nearest mark, and none of none', () => { assert.equal(M.nearest([0, 10, 20], 14), 1); assert.equal(M.nearest([], 3), -1); });
test('the label stays on the screen at both edges', () => { assert.equal(M.place(5, 100, 390), 8); assert.equal(M.place(385, 100, 390), 282); assert.equal(M.place(200, 100, 390), 150); });
test('every script that draws with marks loads after marks.js', () => {
  const page = fs.readFileSync(path.join(DIR, 'index.html'), 'utf8'), at = n => page.indexOf(`preview/${n}.js"`);
  for (const n of ['howtoday', 'rain', 'hours', 'app']) assert.ok(at('marks') > 0 && at('marks') < at(n), n);
});
test('Enter in the search opens a result by the class its rows have now', () => {
  const app = fs.readFileSync(path.join(DIR, 'app.js'), 'utf8'), list = app.match(/const FOUND = \[\['q', '([^']+)'\]/)[1];
  assert.match(list, /a\.nx-row/); assert.match(app, /class="nx-row/); assert.match(list, /\.outside-list a/); assert.match(app, /class="outside-list"/);
});
