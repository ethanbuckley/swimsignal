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
ctx.PV = { dayNm: d => (d === '2026-12-20' ? 'tomorrow' : 'Monday'), gaugeCondition: s => (s.river_state.stale ? { k: 'River level', v: 'No current reading' } : { k: 'River level', v: 'Usual level, rising', note: '' }) };
ctx.levelAhead = (rs, day, name) => `Forecast for ${name}: usual for this gauge`;   // outing.js's, wording a
ctx.aheadCurrent = require('../src/dipcast/site/outing.js').aheadCurrent;   // outing.js's: which rows are still current
vm.runInContext(fs.readFileSync(join(__dirname, '../src/dipcast/site/preview/river.js'), 'utf8'), ctx);
const RC = ctx.RiverChart;

// Twelve quarter hours to 14:00 with two missing, as level_history.page_series writes them.
const doc = { source: 'EA', t0: '2026-12-19T11:15:00Z', step_min: 15, mm: [500, 501, 502, 503, 504, null, null, 507, 508, 509, 510, 511],
  range: { low_m: 0.09, high_m: 1.8, from: 'according to the Environment Agency' } };
const rs = { station: 'Ilkley', level_m: 0.511, observed_at: '2026-12-19T14:00:00Z', history: 'levels/F1902-level-stage-i-15_min-m.json',
  same_river: true, distance_km: 1,
  ahead: [{ day: '2026-12-20', lead: 1, band: 'normal', change: 'same', level_m: 0.63, issued_at: '2026-12-19T07:20:00Z' },
    { day: '2026-12-23', lead: 4, band: 'normal', level_m: 0.6, issued_at: '2026-12-19T07:20:00Z' }],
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

test('a change is over the hours the readings cover, not the hours picked', () => {
  const only = { ...rs, ahead: [] }, day = { ...doc, t0: '2026-12-18T14:15:00Z', mm: Array.from({ length: 96 }, (_, i) => 400 + i) };
  const full = RC.chartSvg(day, only, 24, NOW, 360);
  assert.match(full.said, /^Last 24 hours: from/); assert.match(full.figs, /Over 24 hours/);
  const part = RC.chartSvg(day, only, 48, NOW, 360);
  assert.match(part.said, /^Since Fri 18 Dec, 14:15: from/); assert.match(part.figs, /<span>Since Fri 14:15<\/span>/);
  assert.doesNotMatch(part.said + part.figs, /48 hours/);
});

test('the chart says what it shows, and where the range is from', () => {
  const c = RC.chartSvg(doc, rs, 168, NOW, 360);
  assert.match(c.said, /^Since Sat 19 Dec, 11:15: from 0\.50 m to 0\.51 m/);
  assert.match(c.said, /One gap where the gauge sent no reading/);
  // The usual range is taller than everything drawn: no shading, a sentence instead, with its source and the caveat.
  assert.doesNotMatch(c.svg, /rc-band/);
  assert.equal(c.note, 'Every reading in the last 7 days and the forecast were inside the usual range according to the Environment Agency (0.09 to 1.80 m; the EA does not publish the years it covers).');
  assert.match(c.said, /Bars after the dotted line: daily average forecast, not readings\. Forecast issued 07:20 today, before the latest readings\./);
  assert.match(c.svg, />Issued 07:20<\/text>/);
  assert.match(c.svg, />Daily average forecast<\/text>/);
  // The forecast is a bar a day wide from midnight, never a line from the last reading.
  assert.equal((c.svg.match(/class="rc-fc-bar"/g) || []).length, 1);
  assert.equal((c.svg.match(/<path /g) || []).length, 1);
  const bar = Number(c.svg.match(/class="rc-fc-bar" x="([\d.]+)"/)[1]);
  assert.ok(bar > c.geo.nowX, 'the bar starts after now');
  const day = RC.chartSvg(doc, rs, 24, NOW, 360);
  assert.doesNotMatch(day.svg, /rc-fc-bar/);   // the forecast only on the week's chart
  assert.doesNotMatch(day.said, /forecast/);
});

test('a forecast the readings have left behind says so', () => {
  const up = { ...rs, level_m: 1.11, label: 'normal', observed_at: '2026-12-19T13:45:00Z' };
  // 1.11 m against day 1's 0.63 m: more than the 0.12 m rule (twice day 1's backtest error).
  assert.equal(RC.rcApart(up, Date.parse(up.observed_at)).dir, 'above');
  assert.match(RC.slot({ ...spot, river_state: up }, true, NOW), /<p class="rc-issued rc-warn"><b>Forecast issued 07:20 today, before the latest readings\.<\/b> Readings since then are well above this forecast\.<\/p>/);
  // Within 0.12 m and the same band word: no warning.
  assert.equal(RC.rcApart({ ...up, level_m: 0.70 }, Date.parse(up.observed_at)), null);
  // Another band word, however close: a warning.
  assert.equal(RC.rcApart({ ...up, level_m: 0.70, label: 'high' }, Date.parse(up.observed_at)).dir, 'above');
  // Issued after the reading, or with no issue time: nothing to say.
  assert.equal(RC.rcApart({ ...up, observed_at: '2026-12-19T07:00:00Z' }, Date.parse('2026-12-19T07:00:00Z')), null);
  assert.equal(RC.rcApart({ ...up, ahead: [{ ...rs.ahead[0], issued_at: undefined }] }, Date.parse(up.observed_at)), null);
});

test('the inspector reads real readings only', () => {
  const c = RC.chartSvg(doc, rs, 24, NOW, 360), g = c.geo;
  const near = p => RC.rcAt(g, p.x + 1);
  const first = g.pts[0];
  assert.equal(near(first).words, '0.50 m, measured Sat 19 Dec, 11:15');
  const gapX = g.slots.find(s => s.gap).x;
  assert.equal(RC.rcAt(g, gapX), null);   // in a gap: nothing
  assert.equal(RC.rcAt(g, g.w), null);   // after the last reading, with no forecast drawn: nothing
  const w = RC.chartSvg(doc, rs, 168, NOW, 360).geo, f = w.ahead[0];
  assert.match(RC.rcAt(w, (f.x0 + f.x1) / 2).words, /^Daily average forecast for Sun 20 Dec: 0\.63 m, issued 07:20\. Not a reading\.$/);
});

test('the section: today only, a current reading, a file the build wrote', () => {
  const html = RC.slot(spot, true, NOW);
  assert.match(html, /<h2 id="rc-h">River level<\/h2>/);
  assert.match(html, /<b>Usual level, rising<\/b>/);   // the Conditions row's word, not one of its own
  assert.match(html, /0\.51 m, measured Sat 19 Dec, 14:00/);
  assert.match(html, /aria-pressed="true">48 hours/);
  assert.match(html, /<li><span class="sr"><span class="vt vt-estimate">Forecast for tomorrow: usual for this gauge<\/span><\/span>/);   // model.js's day name
  assert.match(html, /<span class="rc-day" aria-hidden="true"><small>Sun 20<\/small><b>Usual<\/b><\/span>/);
  assert.match(html, /An estimate from a recent reading and the rain forecast, not a reading\. Not part of the level\./);
  assert.match(html, /Forecast issued 07:20 today, before the latest readings\./);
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

test('the chart ends at the reading the page shows', () => {
  // The file runs past the page's reading: the line stops at it, and the words end on it.
  const later = { ...rs, level_m: 0.508, observed_at: '2026-12-19T13:15:00Z' };
  const c = RC.chartSvg(doc, later, 24, NOW, 360);
  assert.match(c.said, /to 0\.51 m \(the reading above, 13:15\)/);
  assert.doesNotMatch(c.said, /Highest 0\.51 m \(Sat 19 Dec, 14:00\)/);
  // The page's reading is newer than the file's last: added at its own time, after a gap, not joined by a line.
  const pts = RC.rcUpTo(RC.rcPoints(doc), { level_m: 0.6, observed_at: '2026-12-19T15:00:00Z' }, 9e5);
  assert.equal(pts[pts.length - 1].mm, 600);
  assert.equal(pts[pts.length - 2].mm, null);
  assert.equal(RC.rcRuns(pts).pop().length, 1);
  // The next slot is joined.
  const next = RC.rcUpTo(RC.rcPoints(doc), { level_m: 0.512, observed_at: '2026-12-19T14:15:00Z' }, 9e5);
  assert.equal(next[next.length - 2].mm, 511);
});

test('a band narrower than the chart is only named', () => {
  const c = RC.chartSvg({ ...doc, range: { low_m: 0.2, high_m: 0.505, from: 'according to the Environment Agency' } }, { ...rs, ahead: [] }, 24, NOW, 360);
  assert.match(c.svg, /class="rc-band"/);
  assert.equal(c.note, 'Shaded: the usual range according to the Environment Agency (0.20 to 0.51 m; the EA does not publish the years it covers).');
  const sepa = RC.chartSvg({ ...doc, source: 'SEPA', range: { low_m: 0.2, high_m: 0.505, from: 'from SEPA daily means, 2021 to 2026' } }, { ...rs, ahead: [] }, 24, NOW, 360);
  assert.equal(sepa.note, 'Shaded: the usual range from SEPA daily means, 2021 to 2026 (0.20 to 0.51 m).');
  const over = RC.chartSvg({ ...doc, range: { low_m: 0.1, high_m: 0.3, from: 'according to the Environment Agency' } }, { ...rs, ahead: [] }, 24, NOW, 360);
  assert.match(over.note, /^Every reading in the last 24 hours was above the usual range/);
  assert.doesNotMatch(over.svg, /rc-band/);
});

test('no issue time, no claim about it', () => {
  const c = RC.chartSvg(doc, { ...rs, ahead: [{ day: '2026-12-20', lead: 1, band: 'normal', level_m: 0.63 }] }, 168, NOW, 360);
  assert.match(c.said, /The forecast's issue time is not on this page\./);
  assert.match(c.svg, />Issue time not given</);
});

// PR #1044 puts a "River level forecast" row in a later day's Conditions (model.js, answer). This section gives the same
// days on today's tab only. On no tab may both appear. Runs model.js and outing.js as the page does. (Checked against
// #1044's model.js on 19 Dec 2026: its row is on the 20th, these lines on the 19th.)
test('the forecast row and these lines are never on the same tab', () => {
  const SITE = join(__dirname, '../src/dipcast/site');
  const L = require(join(SITE, 'levels.js')), EA = require(join(SITE, 'eatoday.js'));
  Object.assign(globalThis, L, EA);
  const M = require(join(SITE, 'preview/model.js')), O = require(join(SITE, 'outing.js'));
  const GEN = '2026-12-19T13:30:00Z', T = Date.parse('2026-12-19T14:00:00Z');
  const days = ['2026-12-19', '2026-12-20', '2026-12-21', '2026-12-22'];
  const raw = { id: 'a', name: 'Ilkley', kind: 'river', area: 'Yorkshire', source: 'curated', lat: 53.9, lon: -1.8,
    upstream_summary: { overflows: 4 }, location: { mode: 'river' }, assumptions: { max_upstream_km: 60, recent_spill_hours: 48 },
    now: { label: 'low', risk: 0.02, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 4 },
    days: days.map(d => ({ date: d, label: 'low', risk: 0.02, rain_48h_mm: 2, expected_spilling_overflows: 0 })),
    river_state: { ...rs, label: 'normal', age_hours: 0.1, stale: false } };
  globalThis.levelAhead = O.levelAhead;
  const real = vm.createContext({ console, Intl, Date, levelAhead: O.levelAhead });
  real.window = real; real.PV = M;
  vm.runInContext(fs.readFileSync(join(SITE, 'preview/river.js'), 'utf8'), real);
  try {
    L.setToday(days[0]); const today = L.today();   // the page sets it from the data; never the machine's date
    const data = M.prepare({ generated_at: GEN, spots: [raw] }, T), sp = data.spots[0];
    let lines = 0;
    for (const d of days) {
      const row = M.answer(sp, d, data, T).conditions.some(c => /forecast/i.test(c.k));
      const here = /Forecast for/.test(real.RiverChart.slot(sp, d === today, T));
      lines += here;
      assert.ok(!(row && here), `both on ${d}`);
    }
    assert.equal(lines, 1);   // the lines are on today's tab, and only there
  } finally { delete globalThis.levelAhead; }
});

test('an expired day or a superseded issue is not drawn or listed', () => {
  // 19 Dec's issue, read the next morning: Sunday has started, so only Monday is left; a day later, nothing.
  const two = { ...rs, ahead: [rs.ahead[0], { day: '2026-12-21', lead: 2, band: 'normal', level_m: 0.51, issued_at: '2026-12-19T07:20:00Z' }] };
  const names = t => RC.rcAhead(two, Date.parse(t)).map(a => a.day).join(',');
  assert.equal(names('2026-12-19T14:00:00Z'), '2026-12-20,2026-12-21');
  assert.equal(names('2026-12-20T09:00:00Z'), '2026-12-21');
  assert.equal(names('2026-12-20T13:30:00Z'), '');
  const lines = RC.aheadLines({ ...spot, river_state: two }, Date.parse('2026-12-20T09:00:00Z'));
  assert.doesNotMatch(lines, /tomorrow/);
  assert.match(lines, /Forecast for Monday/);
  assert.equal(RC.rcApart({ ...two, level_m: 2 }, Date.parse('2026-12-20T09:00:00Z'), Date.parse('2026-12-20T09:00:00Z')), null);   // no day 1 left to compare
  assert.equal(RC.aheadLines({ ...spot, river_state: two }, Date.parse('2026-12-20T13:30:00Z')), '');
});

// "Since the highest reading" (docs/DESIGN.md, "Since the peak"): measured facts in words, never a forecast, never "safe".
const facts = (o) => ({ rule: 'recovery-observed-v1', from: '2026-12-13T12:15:00Z', to: '2026-12-20T11:30:00Z', slots: 672, missing: 0,
  peak_mm: 1950, peak_at: '2026-12-15T03:15:00Z', peak_at_start: false, now_mm: 520, below_peak_mm: 1430,
  range: { low_m: 0.09, high_m: 1.8 }, ever_above: true, ...o });
test('since the peak: back inside, with its time and how long after the peak', () => {
  const w = RC.rcSinceWords(facts({ above_from: '2026-12-14T22:00:00Z', above_from_start: false, above_now: false,
    back_at: '2026-12-16T18:30:00Z', back_gap: false, last_above_at: '2026-12-16T18:15:00Z', hours_after_peak: 39.3 }));
  assert.equal(w.k, 'back');
  assert.match(w.said, /highest reading in the last 7 days was 1\.95 m, at Tue 15 Dec, 03:15/);
  assert.match(w.said, /came back inside it \(top 1\.80 m\) at Wed 16 Dec, 18:30, 39 hours after/);
  assert.doesNotMatch(w.said, /safe|clean|forecast/i);
  assert.doesNotMatch(RC.rcSince({ recovery: facts({ ever_above: false }) }), /\b(safe|clean)\b/i);
});
test('since the peak: still above says no time is forecast', () => {
  const w = RC.rcSinceWords(facts({ above_from: '2026-12-20T10:15:00Z', above_now: true, over_top_mm: 30, now_mm: 1830, below_peak_mm: 120 }));
  assert.equal(w.k, 'above');
  assert.match(w.said, /still 0\.03 m above its top/);
  assert.match(w.said, /When it will be back inside is not forecast here/);
});
test('since the peak: a return across missing readings is a span', () => {
  const w = RC.rcSinceWords(facts({ above_from: '2026-12-14T22:00:00Z', above_now: false, back_at: '2026-12-16T19:00:00Z',
    back_gap: true, last_above_at: '2026-12-16T17:00:00Z', hours_after_peak: 39.8, missing: 7 }));
  assert.match(w.said, /between Wed 16 Dec, 17:00 and Wed 16 Dec, 19:00 \(readings are missing/);
  assert.match(w.said, /7 of 672 readings are missing/);
});
test('since the peak: nothing without facts or a usual range; the water-quality line always comes with it', () => {
  assert.equal(RC.rcSince({}), '');
  assert.equal(RC.rcSince({ recovery: facts({ range: null, ever_above: null }) }), '');
  const h = RC.rcSince({ recovery: facts({ ever_above: false }) });
  assert.match(h, /No reading was above the usual range/);
  assert.match(h, /not a measure of water quality/);
  assert.match(RC.slot({ ...spot, river_state: { ...rs, recovery: facts({ ever_above: false }) } }, true, NOW), /Since the highest reading/);
});
test('since the peak: a lake is called a lake', () => {
  const h = RC.rcSince({ recovery: facts({ above_from: '2026-12-20T10:15:00Z', above_now: true, over_top_mm: 30 }) }, true);
  assert.match(h, /The lake has been above/);
  assert.match(h, /The lake level is not a measure of water quality/);
  assert.doesNotMatch(h, /river/i);
});
test('since the peak: a reading just over the top is told apart from it, and a short spell is under an hour', () => {
  const w = RC.rcSinceWords(facts({ peak_mm: 209, now_mm: 140, below_peak_mm: 69, range: { low_m: 0.05, high_m: 0.207 },
    above_from: '2026-12-19T14:00:00Z', above_now: false, back_at: '2026-12-19T14:15:00Z', back_gap: false, hours_after_peak: 0.2 }));
  assert.match(w.said, /\(top 0\.207 m\)/);
  assert.match(w.said, /less than an hour after the highest reading/);
});
test('since the peak: the figures say what the sentence says, once for a screen reader', () => {
  const back = RC.rcSince({ recovery: facts({ above_from: '2026-12-14T22:00:00Z', above_now: false, back_at: '2026-12-16T18:30:00Z', back_gap: false, hours_after_peak: 39.3 }) });
  assert.match(back, /<b>1\.95 m<\/b><small>Tue 15 Dec, 03:15<\/small>/);
  assert.match(back, /<b>Back inside<\/b><small>Since Wed 16 Dec, 18:30\. Top is 1\.80 m<\/small>/);
  assert.match(back, /class="rc-figs" aria-hidden="true"/);
  assert.match(RC.rcSince({ recovery: facts({ ever_above: false, missing: 7 }) }), /<b>Not above it<\/b>[\s\S]*7 of 672 readings are missing/);
  const above = RC.rcSince({ recovery: facts({ above_from: '2026-12-20T10:15:00Z', above_now: true, over_top_mm: 30, now_mm: 1830, below_peak_mm: 120 }) });
  assert.match(above, /<b>0\.03 m above<\/b>/);
  assert.match(above, /<p class="meta" aria-hidden="true">When it will be back inside is not forecast here\./);
});

test('a forecast issued yesterday is not said to be from today, whatever day the reading is from', () => {
  // 00:03 on 23 December 2026: a reading of 23:15 on the 22nd, and "Forecast issued 07:11 today".
  const at = Date.parse('2026-12-19T23:15:00Z'), two = { ...rs, ahead: [{ ...rs.ahead[0], day: '2026-12-21', lead: 2 }] };
  assert.match(RC.rcIssued(two, at, Date.parse('2026-12-19T23:30:00Z')).said, /07:20 today/);
  assert.match(RC.rcIssued(two, at, Date.parse('2026-12-20T00:03:00Z')).said, /07:20 on Sat 19 Dec/);
});
