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
    // On Friday's own tab the day is named, never "tomorrow", which on that tab reads as the day after (19 Dec 2026).
    assert.equal(fri.v, 'Forecast for Friday: high for this gauge');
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

// Expired and superseded rows (outing.js, aheadCurrent; Ethan, 19 Dec 2026): a day already started in the UK, or an
// issue more than AHEAD_MAX_AGE_H old, is not shown. The build shows only its own UTC day's issue
// (river_level_ahead.attach); this is for a page holding an older build's data.
test('a forecast for a day that has started, or from a superseded issue, is not shown', () => {
  const rs = {ahead_wording: 'a', ahead: [
    {day: FRI, lead: 1, band: 'high', level_m: 1.2, issued_at: '2026-12-10T07:20:00Z'},
    {day: '2026-12-12', lead: 2, band: 'normal', level_m: 0.9, issued_at: '2026-12-10T07:20:00Z'}]};
  const days = at => O.aheadCurrent(rs, Date.parse(at)).map(x => x.day).join(',');
  assert.equal(O.AHEAD_MAX_AGE_H, 30);
  assert.equal(days('2026-12-10T10:00:00Z'), '2026-12-11,2026-12-12');   // issued today: both
  assert.equal(days('2026-12-10T23:59:00Z'), '2026-12-11,2026-12-12');
  assert.equal(days('2026-12-11T00:01:00Z'), '2026-12-12');              // Friday has started: expired
  assert.equal(days('2026-12-11T13:19:00Z'), '2026-12-12');              // 29 h 59 min after issue
  assert.equal(days('2026-12-11T13:21:00Z'), '');                        // over 30 h: the next issue replaces it
  assert.equal(O.aheadCurrent(rs).length, 2);                             // no clock, nothing dropped
  const noTime = {ahead_wording: 'a', ahead: [{day: FRI, lead: 1, band: 'high', level_m: 1.2}]};
  assert.equal(O.aheadCurrent(noTime, Date.parse('2026-12-10T10:00:00Z')).length, 1);   // the day rule alone
  assert.equal(O.aheadCurrent(noTime, Date.parse('2026-12-11T09:00:00Z')).length, 0);
  assert.equal(O.levelAhead(rs, FRI, 'Friday', Date.parse('2026-12-11T09:00:00Z')), '');
  assert.equal(O.levelAhead(rs, FRI, 'Friday', Date.parse('2026-12-10T10:00:00Z')), 'Forecast for Friday: high for this gauge');
  // In BST the UK day starts at 23:00 UTC the evening before.
  const june = {ahead_wording: 'a', ahead: [{day: '2027-06-02', lead: 1, band: 'normal', level_m: 0.5, issued_at: '2027-06-01T06:30:00Z'}]};
  assert.equal(O.aheadCurrent(june, Date.parse('2027-06-01T22:59:00Z')).length, 1);
  assert.equal(O.aheadCurrent(june, Date.parse('2027-06-01T23:01:00Z')).length, 0);
});

test('the redesign row follows the same rule', () => {
  globalThis.levelAhead = O.levelAhead;
  try {
    const sp = spot('a');
    sp.river_state.ahead = [{day: FRI, lead: 1, band: 'high', change: 'higher', level_m: 1.2, issued_at: '2026-12-08T07:00:00Z'}];
    const data = M.prepare({generated_at: GEN, spots: [sp]}, NOW);
    assert.equal(M.answer(data.spots[0], FRI, data, NOW).conditions.find(c => c.k === 'River level forecast'), undefined);
  } finally { delete globalThis.levelAhead; }
});
