// The water temperature on a later day at a river spot, October to December (model.js, waterTemp; the build's
// water_temp_days, PR #902, docs/WATER-TEMP-DAYS-2026-12.md): the figure the build sent for that day, said with the
// error 9 times in 10 the test measured; nothing on a day it did not send, at a lake, or on a day gone.
//   TZ=UTC node --test tests/site_water_temp_days.test.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
const L = require(path.join(SITE, 'levels.js')), EA = require(path.join(SITE, 'eatoday.js'));
Object.assign(globalThis, L, EA);
const M = require(path.join(SITE, 'preview/model.js'));
const {prerender} = require(path.join(__dirname, '../scripts/prerender_preview.js'));
const CAT = JSON.parse(fs.readFileSync(path.join(__dirname, '../data/research/research_catalogue.v1.json'), 'utf8'));
const FIGS = {schema: 'swimsignal.figures', bases: CAT.bases, figures: CAT.figures.map(({quotes, entries, models, ...f}) => f)};

const GEN = '2026-11-24T07:21:00+00:00', NOW = Date.parse('2026-11-24T09:00:00Z');
const DAYS = ['2026-11-24', '2026-11-25', '2026-11-26', '2026-11-27', '2026-11-28'];
const AHEAD = {give_or_take_c: 3, forecast_at: '2026-11-24T05:00:00+00:00',
  days: [{date: DAYS[1], lead: 1, temp_c: 8}, {date: DAYS[2], lead: 2, temp_c: 7}, {date: DAYS[3], lead: 3, temp_c: 7}]};
const spot = (extra = {}) => ({id: 'a', name: 'River Aire, Somewhere', kind: 'river', river: 'River Aire', area: 'Yorkshire', source: 'curated',
  lat: 53.9, lon: -1.8, upstream_summary: {overflows: 10}, location: {mode: 'river'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.02, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 8},
  water_temp_est: {temp_c: 9, date: DAYS[0], route: 'river_off_season', test: 'winter', typical_c: 1.63, within_c: 2},
  water_temp_days: AHEAD,
  days: DAYS.map(d => ({date: d, label: 'moderate', risk: 0.2, rain_48h_mm: 4, expected_spilling_overflows: 1, in_validated_season: false, p_ecoli_gt900: 0.3})),
  ...extra});
const one = s => M.prepare({generated_at: GEN, spots: [s]}, NOW).spots[0];
const SAID = 'A provisional estimate: give or take 3 °C, 9 times in 10, in a test on October to December 2026.';

test('a later day the build sent shows its figure, with the error the test measured', () => {
  const s = one(spot());
  assert.deepEqual(M.waterTemp(s, DAYS[1], NOW), {value: 'About 8 °C', ahead: true, note: SAID});
  assert.equal(M.waterTemp(s, DAYS[3], NOW).value, 'About 7 °C');
  // Today keeps its own line, from today's estimate and its own test.
  assert.deepEqual(M.waterTemp(s, DAYS[0], NOW), {value: 'About 9 °C', note: 'A provisional estimate, typically within 2 °C in a test on past winters.'});
  const water = M.answer(s, DAYS[2], {generated_at: GEN}, NOW).conditions.find(c => c.k === 'Water');
  assert.deepEqual(water, {k: 'Water', v: 'About 7 °C', note: SAID});
  // The text for a group chat says what the page says for the day (model.js, chatTextOf).
  assert.match(M.chatTextOf(s, DAYS[2], {generated_at: GEN}, NOW), / Water about 7 °C\.$/);
  assert.doesNotMatch(SAID, /—|\bsafe|\bcold water\b/i);
});

test('no figure on a day not sent, at a lake, on a day gone or without the error', () => {
  const s = one(spot());
  assert.equal(M.waterTemp(s, DAYS[4], NOW), null);   // the build sent no day +4 (a January day, say)
  const lake = one(spot({kind: 'lake', location: {mode: 'lake'}}));
  assert.equal(M.waterTemp(lake, DAYS[1], NOW), null);
  assert.equal(M.waterTemp(one(spot({water_temp_days: {days: AHEAD.days}})), DAYS[1], NOW), null);   // no error, no figure
  assert.equal(M.waterTemp(one(spot({water_temp_days: undefined})), DAYS[1], NOW), null);
  // Read a day later, the build's day +1 is today: today's own estimate is a day old, so day +1's figure stands.
  const later = Date.parse('2026-11-25T09:00:00Z');
  const s2 = M.prepare({generated_at: GEN, spots: [spot()]}, later).spots[0];
  assert.equal(L.today(), DAYS[1]);
  assert.equal(M.waterTemp(s2, DAYS[1], later).value, 'About 8 °C');
  assert.equal(M.waterTemp(s2, DAYS[0], later), null);   // a day gone has no figure
  M.prepare({generated_at: GEN, spots: []}, NOW);         // the reader's day back to the build's, for the tests after
});

test('the figure has its own row under What each figure was tested on', () => {
  const s = one(spot());
  assert.deepEqual(M.figuresShown(s, DAYS[2], NOW).slice(-1), ['water-temp-days']);
  assert.deepEqual(M.figuresShown(s, DAYS[0], NOW).slice(-1), ['water-temp-winter']);
  assert.ok(!M.figuresShown(s, DAYS[4], NOW).some(k => k.startsWith('water-temp')));
  const rows = M.testedRows(FIGS, s, ['water-temp-days']);
  assert.equal(rows.length, 1);
  assert.equal(rows[0].said, 'Tested on data it never saw');
  assert.match(rows[0].result, /3 °C/);
});

test('the built page shows the later day\'s figure in the day\'s conditions', () => {
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-wtdays-'));
  let out;
  try {
    fs.mkdirSync(path.join(site, 'data', 'spot'), {recursive: true}); fs.mkdirSync(path.join(site, 'data', 'upstream')); fs.mkdirSync(path.join(site, 'data', 'research')); fs.mkdirSync(path.join(site, 'preview'));
    fs.writeFileSync(path.join(site, 'data', 'spots-lite.json'), JSON.stringify({generated_at: GEN, spots: [spot({detail_file: 'spot/a.json'})]}));
    fs.writeFileSync(path.join(site, 'data', 'spot', 'a.json'), JSON.stringify({id: 'a', contributors: []}));
    fs.writeFileSync(path.join(site, 'data', 'research', 'figures.json'), JSON.stringify(FIGS));
    out = prerender(site, '');
  } finally { fs.rmSync(site, {recursive: true, force: true}); }
  // The prerendered page is today's: today's line, not a later day's.
  // "The next five days" (fivedays.js) is its own section and says each later day's estimate with its give or take, so it is
  // taken out: this test is about the day's conditions, which must not carry a later day's figure.
  const page = out.spots.a.replace(/<section class="fivedays[^"]*"[\s\S]*?<\/section>/, '');
  assert.match(page, /About 9 °C/);
  assert.doesNotMatch(page, /give or take 3/);
});
