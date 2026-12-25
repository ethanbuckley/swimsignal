// An area's five days in words for a screen reader (docs/DESIGN.md, "An area's five days in words for a screen
// reader", 12 December 2026). A place's card in a list shows its five days as colour marks, the day shown ringed. The
// marks stay hidden from a screen reader; hidden words beside them give each other day and its level, so a level word
// always carries "risk", a day with no forecast says so, and the shown day's level, already in the card's words, is
// not read twice. Nothing on screen changes.
//   node --test tests/site_preview_area_days_sr.test.cjs
process.env.TZ = 'Europe/London';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const SITE = path.join(__dirname, '../src/dipcast/site');
const L = require(path.join(SITE, 'levels.js')), EA = require(path.join(SITE, 'eatoday.js'));
Object.assign(globalThis, L, EA);
const M = require(path.join(SITE, 'preview/model.js'));
const JS = fs.readFileSync(path.join(SITE, 'preview/app.js'), 'utf8'), CSS = fs.readFileSync(path.join(SITE, 'preview/preview.css'), 'utf8');

const GEN = '2026-12-12T00:59:00+00:00', NOW = Date.parse('2026-12-12T09:00:00Z');   // a Saturday
const DAYS = ['2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15', '2026-12-16'];
const RISK = {low: 0.05, moderate: 0.2, high: 0.5, 'very high': 0.8};
const spot = (id, labels, extra = {}) => ({id, name: `River ${id}`, kind: 'river', river: `River ${id}`, area: 'Yorkshire', source: 'curated',
  lat: 53.9, lon: -1.8, upstream_summary: {overflows: 10}, location: {mode: 'river'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: labels[0] || 'low', risk: 0.02, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 8},
  days: labels.map((l, i) => ({date: DAYS[i], label: l, risk: l ? RISK[l] : null, rain_48h_mm: l ? 4 : null, expected_spilling_overflows: l ? 0.2 : null, in_validated_season: false})),
  ...extra});
const tarn = () => spot('tarn', [], {kind: 'lake', river: '', upstream_summary: {overflows: 0}, days: [], now: null,
  error: 'An isolated lake: the river network links no monitored storm overflow to it, so the forecast has nothing to say about it.'});

// The page's own two helpers, run on their own with the page's escaping.
const helpers = () => {
  const src = JS.slice(JS.indexOf('const weekSaid = '), JS.indexOf('const rowLink = '));
  const ctx = vm.createContext({esc: M.esc});
  vm.runInContext(`${src}; this.week = week; this.weekSaid = weekSaid;`, ctx);
  return ctx;
};
const words = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

test("each day of a card's five says its day and its level with \"risk\", or that it has no forecast", () => {
  const a = spot('a', ['low', 'moderate', 'high', 'very high', null]);
  M.prepare({generated_at: GEN, build: {}, spots: [a]}, NOW);
  const r = M.placeRow(a, DAYS[0]);
  assert.deepEqual(r.week.map(d => d.said),
    ['Today: low risk', 'Tomorrow: moderate risk', 'Monday: high risk', 'Tuesday: very high risk', 'Wednesday: no forecast']);
  assert.deepEqual(r.week.map(d => d.cls), ['lv-low', 'lv-moderate', 'lv-high', 'lv-veryhigh', 'lv-none'], 'the marks are unchanged');
  for (const d of r.week) assert.match(d.said, /: (?:(?:low|moderate|high|very high) risk|no forecast)$/);
  for (const d of r.week) assert.doesNotMatch(d.said, /safe|clean|clear/i);
  assert.deepEqual(M.placeRow(tarn(), DAYS[0]).week, [], 'a place with no daily level has no marks and no words for them');
});

test('the marks stay hidden; hidden words read the other days, and the shown day is not read twice', () => {
  const a = spot('a', ['moderate', 'low', 'high', 'moderate', null]);
  M.prepare({generated_at: GEN, build: {}, spots: [a]}, NOW);
  const H = helpers();
  const today = M.placeRow(a, DAYS[0]), html = H.week(today);
  assert.match(html, /^<span class="week" aria-hidden="true">(?:<i class="lv-[a-z]+(?: on)?"><\/i>){5}<\/span><span class="sr">[^<]+<\/span>$/);
  assert.equal(words(html), 'Tomorrow: low risk. Monday: high risk. Tuesday: moderate risk. Wednesday: no forecast.');
  assert.equal((html.match(/ on"/g) || []).length, 1, 'one mark ringed, as before');
  // A later day picked: that day is the card's words, so the words for the marks skip it and keep today.
  assert.equal(words(H.week(M.placeRow(a, DAYS[2]))), 'Today: moderate risk. Tomorrow: low risk. Tuesday: moderate risk. Wednesday: no forecast.');
  // A day past the five: no mark is ringed, so all five are read.
  assert.equal(words(H.week(M.placeRow(a, '2026-12-20'))).split('. ').length, 5);
  assert.equal(H.week(M.placeRow(tarn(), DAYS[0])), '', 'no marks, no words');
  assert.equal(H.week({week: [{date: DAYS[0], cls: 'lv-low', on: true, said: 'Today: low risk'}]}),
    '<span class="week" aria-hidden="true"><i class="lv-low on"></i></span>', 'one day, the shown one: no empty hidden text');
});

test("the words sit inside the card's link, after its marks, in the site's visually hidden class", () => {
  assert.match(JS, /<span class="row-sub">\$\{esc\(\[r\.said, r\.water \|\| \(r\.said \? '' : r\.area\)\]\.filter\(Boolean\)\.join\(' · '\)\)\}<\/span><\/span>\$\{r\.restricts \? '' : week\(r\)\}<\/a>`;/);
  assert.match(CSS, /^\.sr \{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset\(50%\); white-space: nowrap; \}$/m,
    'out of the layout, so the card does not move');
  assert.doesNotMatch(CSS, /\.week \.sr|\.row > \.sr|\.row \.sr/, 'no style of its own');
});
