// A read of every live page on 22 December 2026 (docs/DESIGN.md, "Every page read and used"): what set the level, hours
// that have passed, the order of the areas, and figures that agree with each other.
'use strict';
process.env.TZ = 'Europe/London';
const { test } = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const SITE = path.join(__dirname, '../src/dipcast/site'), src = f => fs.readFileSync(path.join(SITE, f), 'utf8');
Object.assign(globalThis, require(path.join(SITE, 'levels.js')), require(path.join(SITE, 'eatoday.js')));
const M = require(path.join(SITE, 'preview/model.js')), F = require(path.join(SITE, 'preview/fivedays.js'));
const APP = src('preview/app.js');
const DAY = '2026-12-23', place = (extra = {}, label = 'low') => ({ id: 'a', name: 'River Aire, Somewhere', kind: 'river', source: 'curated', upstream_summary: { overflows: 3 },
  days: [{ date: DAY, risk: 0.05, label }], ...extra });

test('the line under the forecast names what set the level', () => {
  assert.match(M.setFrom(place(), DAY), /^Worked out from the rain and the storm overflows upstream, not from a test of the water\.$/);
  assert.match(M.setFrom(place({ classification: { label: 'Poor', class: 'Poor', year: 2026 } }), DAY), /poor rating for 2026, which keeps every day at high risk or above/);
  assert.equal(M.setFrom(place(), '2026-12-30'), '', 'a day with no forecast says nothing');
});

test("today's list of hours leaves out those that have passed, in UK time, and keeps one already chosen", () => {
  const ctx = vm.createContext({ console, Intl, Date, URLSearchParams }); ctx.window = ctx; ctx.PV = M;
  vm.runInContext(src('preview/journey.js'), ctx);
  const hours = (...a) => [...ctx.PVJourney.options(...a).matchAll(/value="(\d\d)"/g)].map(x => x[1]);
  const summer = Date.parse('2026-07-01T17:30:00Z');   // 18:30 in the UK
  assert.equal(hours('', '2026-07-01', summer)[0], '18');
  assert.equal(hours('', '2026-07-02', summer)[0], '05');
  assert.equal(hours('', null, summer)[0], '05', 'no day given: every hour');
  assert.deepEqual(hours('09', '2026-07-01', summer).slice(0, 2), ['09', '18'], 'a chosen hour stays');
});

test('the gap below the highest reading agrees with the two readings shown', () => {
  const { rcGap } = require(path.join(SITE, 'preview/river.js'));
  assert.equal(rcGap(1124, 366), '0.75', '1.12 m and 0.37 m');
  assert.equal(rcGap(1124, 1121), '0.00');
});

test('the day in rows gives each figure its name', () => {
  const c = { rain: { why: 'r' }, river: null, water: { why: 'w' }, air: { why: 'a' } };
  assert.deepEqual(F.factsOf(c), [['Rain', 'r'], ['Water', 'w'], ['Air', 'a']], 'a lake has no river row');
});

test('Near me goes to a named list at the top of the page below the search', () => {
  assert.match(APP, /near\.id = 'near-you'; jump\('near-you'\)/);
  assert.match(APP, /<h2[^>]*tabindex="-1"[^>]*>Near you<\/h2>/);
});

test('no page names a Research Lab page by a title it no longer has', () => {
  const dir = path.join(__dirname, '../src/dipcast'), old = /Where does the pollution go\?|A river's bad days|How good are the forecasts\?|Warm weeks and algae/;
  for (const f of ['pages/about.html', 'pages/clubs.html', 'pages/methods.html', 'pages/partners.html', 'pages/research.html', 'site/lakes.html', 'site/organisers.html'])
    assert.doesNotMatch(fs.readFileSync(path.join(dir, f), 'utf8'), old, f);
});
