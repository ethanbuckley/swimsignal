// The next look (?ui=next, src/dipcast/site/preview/app.js), after Ethan's review of #1051 on 19 December 2026.
// The page-level checks (advice never suggested, the day carried to the map) are in tests/browser_smoke.mjs, case
// nx-advice. Here: the reason line, which said "Low risk" beside "The overflow upstream is expected to spill today."
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const APP = fs.readFileSync(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview', 'app.js'), 'utf8');

const nxWhyWith = answer => {
  const src = APP.match(/function nxWhy\(s, day\) \{[\s\S]*?\n\}/)[0];
  return new Function('P', 'DATA', 'now', `${src}; return nxWhy;`)({ answer }, {}, () => 0);
};

test('a low level beside an expected spill says why: little reaches here, with the spill risk', () => {
  const why = nxWhyWith(() => ({ level: 'low', score: 2, why: ['The overflow upstream is expected to spill today.'] }))({}, '2026-12-19');
  assert.equal(why, 'The overflow upstream is expected to spill today, but little of it is modelled to reach here after travel, die-off and dilution: sewage spill risk 2 of 100.');
  assert.match(nxWhyWith(() => ({ level: 'low', score: 0, why: ['About 2 of the 3 overflows upstream are expected to spill today.'] }))({}, 'd'), /sewage spill risk under 1 of 100\.$/);
});

test('any other reason is left as the place page words it', () => {
  for (const a of [{ level: 'moderate', score: 30, why: ['The overflow upstream is expected to spill today.'] },
    { level: 'low', score: 1, why: ['A spill from a nearby overflow upstream is possible today.'] },
    { level: 'low', score: null, why: ['The overflow upstream is expected to spill today.'] }, { level: null, why: [] }])
    assert.equal(nxWhyWith(() => a)({}, 'd'), a.why[0] || '');
});

test('the plan answer and the map card both use it', () => {
  assert.match(APP, /const why = s => esc\(nxWhy\(s, day\)\);/);
  assert.match(APP, /why = nxWhy\(s, day\);/);
});

test('the first suggestion says what it was ranked on, never "Best bet"', () => {
  const body = APP.slice(APP.indexOf('function nxPlanAnswer'), APP.indexOf('function nxPickedFor'));
  assert.doesNotMatch(body, /Best bet/);
  assert.match(APP, /Nearest at low risk\$\{on\}/);
});
