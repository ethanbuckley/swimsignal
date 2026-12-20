// RIVER-LEVEL-AHEAD on Plan's River level cell (outing.js, levelAhead; docs/DESIGN.md, "River level on the next days"):
// days 1 to 3 only, in the wording the switch's letter picks, tagged as an estimate; nothing today, on day 4, at a
// lake, or with the switch off. TZ=UTC node --test tests/site_level_ahead.test.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
const L = require(path.join(SITE, 'levels.js')), EA = require(path.join(SITE, 'eatoday.js'));
Object.assign(globalThis, L, EA);
const M = require(path.join(SITE, 'preview/model.js'));
const O = require(path.join(SITE, 'outing.js'));

const GEN = '2026-12-10T09:08:00+00:00', NOW = Date.parse('2026-12-10T10:00:00Z');
const THU = '2026-12-10', FRI = '2026-12-11', MON = '2026-12-14';
const ahead = [{day: FRI, lead: 1, band: 'high', change: 'higher', level_m: 1.2},
  {day: MON, lead: 4, band: 'high', change: 'higher', level_m: 1.3}];
const spot = (w, kind = 'river') => ({id: 'a', name: 'Ilkley', kind, area: 'Yorkshire', source: 'curated', lat: 53.9, lon: -1.8,
  upstream_summary: {overflows: 4}, location: {mode: kind}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.02, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 4},
  days: [THU, FRI].map(d => ({date: d, label: 'low', risk: 0.02, rain_48h_mm: 2, expected_spilling_overflows: 0})),
  river_state: {station: 'Addingham', label: 'normal', level_m: 0.49, observed_at: '2026-12-10T09:00:00Z', age_hours: 0.1,
    stale: false, ...(kind === 'lake' ? {water: 'lake'} : {}), ahead, ahead_wording: w}});
const cell = (w, day, kind) => {
  const s = M.prepare({generated_at: GEN, spots: [spot(w, kind)]}, NOW).spots[0];
  return O.outingCells({s, water: null, level: {label: kind === 'lake' ? 'Lake level' : 'River level', fig: '0.49', word: 'Usual level'}}, {day, nowMs: NOW})[1];
};

test('the three wordings on day 1, each tagged as an estimate and saying it is a forecast', () => {
  assert.match(cell('a', FRI), /<span class="vt vt-estimate">Forecast for tomorrow: high for this gauge<\/span>/);
  assert.match(cell('b', FRI), /<span class="vt vt-estimate">Forecast: likely higher than today, high for this gauge<\/span>/);
  assert.match(cell('c', FRI), /<span class="vt vt-estimate">River level forecast: high for this gauge, from today's reading and the rain forecast; not a reading<\/span>/);
  for (const w of ['a', 'b', 'c']) assert.doesNotMatch(cell(w, FRI), /\bsafe\b|\bclean\b/i);
});

test('nothing today, on day 4, at a lake, or with the switch off', () => {
  assert.doesNotMatch(cell('a', THU), /forecast/i);
  assert.doesNotMatch(cell('a', MON), /Forecast for/);
  assert.doesNotMatch(cell('a', FRI, 'lake'), /Forecast for/);
  assert.doesNotMatch(cell(undefined, FRI), /Forecast/);
  assert.doesNotMatch(cell('z', FRI), /Forecast/);
  assert.equal(O.levelAhead({ahead: [{day: FRI, lead: 2, band: 'flood', change: 'higher'}], ahead_wording: 'a'}, FRI, 'tomorrow'), '');
});

// The live redesign's Conditions box (preview/model.js, answer): the same wording on its own row on days 1 to 3, under
// a key that is not "River level", so app.js never dates it as today's reading or swaps today's reading in for it.
test('the redesign shows the forecast as its own row on days 1 to 3 only', () => {
  globalThis.levelAhead = O.levelAhead;
  const row = (w, day, kind, extra = {}) => {
    const data = M.prepare({generated_at: GEN, spots: [spot(w, kind)]}, NOW), s = data.spots[0];
    Object.assign(s.river_state, extra);
    return M.answer(s, day, data, NOW).conditions.find(c => /forecast/i.test(c.k));
  };
  try {
    const fri = row('a', FRI);
    assert.equal(fri.k, 'River level forecast');
    assert.equal(fri.v, 'Forecast for tomorrow: high for this gauge');
    assert.match(fri.note, /^Gauge at Addingham\. An estimate .* not a reading\. Not part of the level\.$/);
    assert.match(row('b', FRI).v, /^Forecast: likely higher than today, high for this gauge$/);
    assert.equal(row('a', THU), undefined);                       // today keeps the reading alone
    assert.equal(row('a', MON), undefined);                       // day 4 failed the read
    assert.equal(row('a', FRI, 'lake'), undefined);
    assert.equal(row(undefined, FRI), undefined);                 // switch off
    assert.equal(row('a', FRI, 'river', {stale: true}), undefined);
    const today = M.answer(M.prepare({generated_at: GEN, spots: [spot('a')]}, NOW).spots[0], THU,
      M.prepare({generated_at: GEN, spots: [spot('a')]}, NOW), NOW).conditions;
    assert.ok(!today.some(c => c.k === 'River level forecast'));
  } finally { delete globalThis.levelAhead; }
});
