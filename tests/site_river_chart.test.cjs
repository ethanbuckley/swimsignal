// The river level chart on a place's page (src/dipcast/site/preview/river.js; docs/DESIGN.md, "River level over the
// last week on a place's page"): gaps stay gaps, the words come from the page's own rules, the forecast is apart.
// On its own: node --test tests/site_river_chart.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { join } = require('node:path');
const vm = require('node:vm');

const NOW = Date.parse('2026-12-19T14:00:00Z');
const ctx = vm.createContext({ console, Intl, Date });
ctx.window = ctx;
ctx.PV = { gaugeCondition: s => (s.river_state.stale ? { k: 'River level', v: 'No current reading' } : { k: 'River level', v: 'Usual level, rising', note: '' }) };
ctx.levelAhead = (rs, day, name) => `Forecast for ${name}: usual for this gauge`;   // outing.js's, wording a
vm.runInContext(fs.readFileSync(join(__dirname, '../src/dipcast/site/preview/river.js'), 'utf8'), ctx);
const RC = ctx.RiverChart;

// Twelve quarter hours to 14:00 with two missing, as level_history.page_series writes them.
const doc = { source: 'EA', t0: '2026-12-19T11:15:00Z', step_min: 15, mm: [500, 501, 502, 503, 504, null, null, 507, 508, 509, 510, 511],
  range: { low_m: 0.09, high_m: 1.8, from: 'Environment Agency typical range' } };
const rs = { station: 'Ilkley', level_m: 0.511, observed_at: '2026-12-19T14:00:00Z', history: 'levels/F1902-level-stage-i-15_min-m.json',
  same_river: true, distance_km: 1,
  ahead: [{ day: '2026-12-20', lead: 1, band: 'normal', change: 'same', level_m: 0.63 }, { day: '2026-12-23', lead: 4, band: 'normal', level_m: 0.6 }],
  ahead_wording: 'a' };
const spot = { id: 'bw-x', kind: 'river', river_state: rs };

test('a missing reading breaks the line', () => {
  const pts = RC.rcPoints(doc);
  assert.equal(pts.length, 12);
  assert.equal(pts[5].mm, null);
  const runs = RC.rcRuns(pts);
  assert.equal(runs.length, 2);
  assert.equal(JSON.stringify(runs.map(r => r.length)), '[5,5]');
  const path = RC.rcPath(runs, t => (t - NOW) / 6e4, mm => mm);
  assert.equal((path.match(/M/g) || []).length, 2);   // two pieces, nothing drawn across the gap
  const sum = RC.rcSummary(pts);
  assert.equal(sum.gaps, 1); assert.equal(sum.missing, 2); assert.equal(sum.hi.mm, 511); assert.equal(sum.lo.mm, 500);
});

test('the span picked is the readings within it', () => {
  const pts = RC.rcWindow(RC.rcPoints(doc), 1, NOW);
  assert.equal(pts[0].t, NOW - 36e5);
  assert.equal(pts.length, 5);
});

test('an unreadable file draws nothing', () => {
  assert.equal(RC.rcPoints({ t0: 'x', step_min: 15, mm: [1] }).length, 0);
  assert.equal(RC.rcSummary([]), null);
});

test('only days 1 to 3 of the forecast are drawn', () => {
  assert.equal(JSON.stringify(RC.rcAhead(rs).map(a => a.lead)), '[1]');
  assert.equal(RC.rcAhead({}).length, 0);
});

test('the chart says what it shows, and where the band is from', () => {
  const c = RC.chartSvg(doc, rs, 168, NOW, 360);
  assert.match(c.svg, /^<svg class="rc-svg"[^>]* role="img" aria-label="Last 7 days: from 0.50 m to 0.51 m/);
  assert.match(c.said, /One gap where the gauge sent no reading/);
  assert.match(c.said, /usual range 0\.09 to 1\.80 m \(Environment Agency typical range\)/);
  assert.match(c.said, /forecast day means, not readings/);
  assert.match(c.svg, /class="rc-ahead-bar"/);
  const day = RC.chartSvg(doc, rs, 24, NOW, 360);
  assert.doesNotMatch(day.svg, /rc-ahead-bar/);   // the forecast only on the week's chart
  assert.doesNotMatch(day.said, /forecast/);
});

test('the section: today only, a current reading, a file the build wrote', () => {
  const html = RC.slot(spot, true, NOW);
  assert.match(html, /<h2 id="rc-h">River level<\/h2>/);
  assert.match(html, /<b>Usual level, rising<\/b>/);   // the Conditions row's word, not one of its own
  assert.match(html, /0\.51 m, measured Sat 19 Dec, 14:00/);
  assert.match(html, /aria-pressed="true">48 hours/);
  assert.match(html, /Forecast for Sun 20 Dec: usual for this gauge/);
  assert.doesNotMatch(html, /23 Dec/);
  assert.equal(RC.slot(spot, false, NOW), '');
  assert.equal(RC.slot({ ...spot, river_state: { ...rs, stale: true } }, true, NOW), '');
  assert.equal(RC.slot({ ...spot, river_state: { ...rs, history: '../x.json' } }, true, NOW), '');
  assert.equal(RC.slot({ ...spot, river_state: { ...rs, history: undefined } }, true, NOW), '');
});

test('a lake gets its level and no forecast lines', () => {
  const html = RC.slot({ ...spot, kind: 'lake', river_state: { ...rs, water: 'lake' } }, true, NOW);
  assert.match(html, /Lake level/);
  assert.doesNotMatch(html, /Forecast for/);
});

test('axis values are round', () => {
  assert.equal(JSON.stringify(RC.rcTicks(280, 1120)), '[400,600,800,1000]');
});
