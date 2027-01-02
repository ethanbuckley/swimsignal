// Two answers a first-time visitor could not get (31 December 2026): what a bare "High risk" was about, and that Plan's
// first place was not a low-risk one.
const test = require('node:test'), assert = require('node:assert');
const fs = require('node:fs'), { join } = require('node:path');
const SITE = join(__dirname, '..', 'src', 'dipcast', 'site');
const JS = fs.readFileSync(join(SITE, 'preview', 'app.js'), 'utf8');

test('a level the spill forecast did not set says what did, beside the level', () => {
  const src = JS.slice(JS.indexOf('const SET_BY'), JS.indexOf('function headHtml'));
  const setBy = new Function('capFirst', `${src}; return setBy;`)(s => s[0].toUpperCase() + s.slice(1));
  assert.equal(setBy({ by: 'record', head: 'High risk', level: 'high' }), ' <span class="lv-of">rated poor</span>');
  assert.equal(setBy({ by: 'record', head: 'Advice against bathing', level: 'high' }), '', 'official advice keeps its own words');
  assert.equal(setBy({ by: 'spills', head: 'High risk from sewage spills', level: 'high' }), '');
  assert.match(fs.readFileSync(join(SITE, 'preview', 'model.js'), 'utf8'), /out\.score = row\.score; out\.by = r\.by;/);
});

test('Plan says so when no place it can suggest within reach is at low risk, and never counts one under advice', () => {
  assert.match(JS, /planGroup\(A\.best\.level\) !== 2 \|\| !PLAN\.within \? '' : nxNoLow\(p, day, milesOf\)/);
  const fn = JS.slice(JS.indexOf('function nxNoLow'), JS.indexOf('function planWx'));
  assert.match(fn, /!planAdvised\(o\.s\) && !planClosed\(o\.s, d\) && !planNoBoats\(o\.s, PLAN\.act\)/);
});

test('the levels link on a place page has somewhere to land', () => {
  assert.ok(JS.includes('<a href="about.html#levels">What the levels mean</a>'));
  assert.ok(fs.readFileSync(join(SITE, '..', 'pages', 'about.html'), 'utf8').includes('<h3 id="levels">'));
});
