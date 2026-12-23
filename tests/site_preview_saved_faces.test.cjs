// Saved's sections lead with a figure on the redesign (docs/DESIGN.md, "Every tile leads with a figure", 9 December
// 2026): swims logged, Water-wise answered, how many saved places have a window, alerts on or off. The journal, the
// Water-wise card and the window are shared with the current site, whose words stay as they were: the figure is drawn
// only when the redesign asks for it.
'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const { join } = require('node:path');
const L = require('../src/dipcast/site/levels.js');
const W = require('../src/dipcast/site/findwindow.js');
const J = require('../src/dipcast/site/journal.js');

const SITE = join(__dirname, '../src/dipcast/site');
const JS = fs.readFileSync(join(SITE, 'preview/app.js'), 'utf8');
const DATES = ['2026-10-28', '2026-10-29', '2026-10-30', '2026-10-31', '2026-11-01'];
L.setToday(DATES[0]);
const words = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const day = (date, label) => ({ date, risk: label === 'low' ? 0.01 : 0.5, label, expected_spilling_overflows: label === 'low' ? 0 : 2, rain_48h_mm: 1 });
const spot = (id, labels) => ({ id, name: `River ${id}`, kind: 'river', lat: 51, lon: -1, upstream_summary: { overflows: 2 }, assumptions: { max_upstream_km: 15 },
  now: { label: 'low', discharging_upstream: 0 }, contributors: [], days: DATES.map((d, i) => day(d, labels[i])) });

test('the window leads with how many saved places have a low-risk day, the method folded under the rows', () => {
  const a = spot('a', ['low', 'high', 'high', 'high', 'high']), b = spot('b', ['high', 'high', 'high', 'high', 'high']);
  const face = W.fwSection([a, b], DATES, s => `spot/${s.id}/`, { face: true });
  assert.match(face, /<h2 class="sec-h" id="fw-h">Find a window<\/h2><p class="face"><span class="fig">1 of 2<small>with a low-risk day in the forecast<\/small><\/span><\/p><ul class="fw-list">/);
  assert.ok(face.indexOf('</ul><details class="more"><summary>How these windows are found</summary>') > 0, 'the method after the rows');
  const plain = W.fwSection([a, b], DATES, s => `spot/${s.id}/`);
  assert.ok(!plain.includes('class="face"') && plain.includes('<p class="sub">For each spot, the days in the next five'), 'the current site unchanged');
  assert.equal(plain.slice(plain.indexOf('<ul')), face.slice(face.indexOf('<ul'), face.indexOf('<details')) + '</section>', 'the same rows');
});

test('the journal leads with the swims logged and the last of them; with none, what logging one keeps', () => {
  const e = (date, id) => J.journalEntry({ id, name: `River ${id}`, date, time: '09:30', note: '' });
  const spots = new Map([['a', { id: 'a', name: 'River A' }]]);
  const two = J.journalSection([e('2026-10-20', 'b'), e('2026-10-27', 'a')].filter(Boolean), { face: true, spots, now: new Date('2026-10-28T12:00:00') });
  assert.match(words(two), /^Swim journal 2 swims logged The last on Tue 27 Oct, at River A\. Only on this device: nothing in it is sent anywhere\./);
  assert.ok(!two.includes('<p class="sub">'), 'the figure stands in for the sentence');
  const none = J.journalSection([], { face: true });
  assert.match(words(none), /^Swim journal None logged yet Log one from a place's page: the day, a note, photos and the forecast\. Only on this device/);
  const plain = J.journalSection([], {});
  assert.match(plain, /<p class="sub"><b>Only on this device\.<\/b> Log a swim from a spot's page/, 'the current site unchanged');
  assert.ok(!plain.includes('jn-face'));
});

test('Water-wise leads with four questions, or four of four right and the day', () => {
  const ctx = vm.createContext({ console, Intl, Date, localStorage: { getItem: () => null, setItem() {}, removeItem() {} } });
  vm.runInContext(fs.readFileSync(join(SITE, 'passport.js'), 'utf8'), ctx, { filename: 'passport.js' });
  const plain = vm.runInContext('passportLessonCard({})', ctx);
  assert.ok(plain.includes('<p class="sub">Four questions, each answered') && !plain.includes('pp-face'), 'the current site unchanged');
  vm.runInContext('PP_FACE = true', ctx);
  assert.match(words(vm.runInContext('passportLessonCard({})', ctx)), /^Water-wise: reading the forecast 4 questions Each answered in the site's own words\. No points, and nothing sent\./);
  assert.match(words(vm.runInContext('passportLessonCard({ learned: "2026-12-03" })', ctx)), /^Water-wise: reading the forecast 4 of 4 right On .*3 Dec.*\. Kept in this browser only\./);
});

test('the redesign asks for each figure, and Saved\'s alerts lead with on, off or why not', () => {
  assert.match(JS, /if \(typeof JN_FACE !== 'undefined'\) JN_FACE = true; if \(typeof PP_FACE !== 'undefined'\) PP_FACE = true;/);
  assert.match(JS, /fwSection\(mine, dates\(\), s => link\(\{ id: s\.id \}\), \{ face: true \}\)/);
  assert.match(JS, /<h2 id="alerts-h">Alerts<\/h2><p class="face">\$\{alertsFig\(push\)\}<span class="say">\$\{what\}<\/span><\/p>/);
  const fig = JS.slice(JS.indexOf('function alertsFig'), JS.indexOf('function pushAlertsHtml'));
  for (const w of ["'On'", "'Off'", "'Blocked in this browser'", "'In the Home Screen app only'", "'Not in this browser'", "'By email'"]) assert.ok(fig.includes(w), w);
  // Every way alerts can stand in this browser has its figure: the states pushAlertsHtml draws.
  const states = [...JS.slice(JS.indexOf('function pushAlertsHtml'), JS.indexOf('function emailAlertsHtml')).matchAll(/can === '(\w+)'/g)].map(m => m[1]);
  for (const st of new Set(states)) assert.ok(fig.includes(`can === '${st}'`), st);
});

test('Plan with no start shows the areas as tiles with their counts, not a sentence about the search box', () => {
  const fn = JS.slice(JS.indexOf('function planResultsHtml'), JS.indexOf('if (f.here && !here)'));
  assert.ok(!/Where do you start\?|Type a town, a village/.test(fn));
  assert.match(fn, /<h2>Or start from an area<\/h2><p class="meta">Places at low risk \$\{esc\(when\)\}, counted from the middle of each area\.<\/p><ul class="starts">/);
  assert.match(fn, /<span class="fig">\$\{a\.low\} of \$\{a\.total\} <small>within \$\{a\.within\} miles<\/small><\/span>/);
});
