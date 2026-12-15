// A lake from space in today's Conditions (model.js, lakeSatviewSaid; docs/LAKE-SATVIEW-2026-12.md): the newest clear
// Sentinel-2 picture all year, and at an often-green lake the lake-level line with its latest clear date. Never a
// negative from a gap, and never a within-lake ("this week", "than usual") claim.
//   TZ=UTC node --test tests/site_lake_satview.test.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
const L = require(path.join(SITE, 'levels.js')), EA = require(path.join(SITE, 'eatoday.js'));
Object.assign(globalThis, L, EA);
const M = require(path.join(SITE, 'preview/model.js'));

const lakeOn = (gen, days, extra = {}) => ({id: 'l', name: 'Ullswater, Glenridding', kind: 'lake', area: 'Cumbria', source: 'curated',
  lat: 54.54, lon: -2.95, upstream_summary: {overflows: 2}, location: {mode: 'lake', lake_area_km2: 8.9},
  assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.02, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 2},
  days: days.map(d => ({date: d, label: 'low', risk: 0.02, rain_48h_mm: 1, expected_spilling_overflows: 0, in_validated_season: false, p_ecoli_gt900: 0.01})),
  ...extra});
const WIN = {gen: '2026-12-15T07:21:00+00:00', now: Date.parse('2026-12-15T09:00:00Z'),
  days: ['2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19']};
const SUM = {gen: '2026-07-19T07:21:00+00:00', now: Date.parse('2026-07-19T09:00:00Z'),
  days: ['2026-07-19', '2026-07-20', '2026-07-21', '2026-07-22', '2026-07-23']};
const said = (when, x, day = when.days[0], extra = {}) => {
  const s = M.prepare({generated_at: when.gen, spots: [lakeOn(when.gen, when.days, {lake_satview: x, ...extra})]}, when.now).spots[0];
  return M.answer(s, day, {generated_at: when.gen}, when.now).satview;
};
const PIC = {date: '2026-11-16', img: 'satview/GB30228955-S2A_T30UWF_20261116T112248_L2A.webp', w: 419, h: 416};

test('a picture up to 45 days old: dated, credited as Copernicus asks, with its size', () => {
  const v = said(WIN, PIC);
  assert.equal(v.img, PIC.img); assert.equal(v.w, 419); assert.equal(v.h, 416);
  assert.equal(v.caption, 'Satellite image, 16 November. Contains modified Copernicus Sentinel data 2026.');
  assert.equal(v.alt, 'Ullswater, Glenridding from space, 16 November');
  assert.equal(v.green, '', 'no green line at a lake not in the often-green file');
  assert.ok(!v.how.includes('Often appears green'));
  // 45 days is the last day it shows; 46 is too old; a date after today never shows; a later day never shows.
  assert.ok(said(WIN, {...PIC, date: '2026-10-31'}));
  assert.equal(said(WIN, {...PIC, date: '2026-10-30'}), null);
  assert.equal(said(WIN, {...PIC, date: '2026-12-16'}), null);
  assert.equal(said(WIN, PIC, WIN.days[1]), null);
});

test('a picture from last year says its year', () => {
  const when = {gen: '2027-01-05T07:21:00+00:00', now: Date.parse('2027-01-05T09:00:00Z'),
    days: ['2027-01-05', '2027-01-06', '2027-01-07', '2027-01-08', '2027-01-09']};
  assert.equal(said(when, {...PIC, date: '2026-12-20'}).caption,
    'Satellite image, 20 December 2026. Contains modified Copernicus Sentinel data 2026.');
});

test('nothing at a river, with no block, or with a path that is not a satview picture', () => {
  assert.equal(said(WIN, PIC, WIN.days[0], {kind: 'river'}), null);
  assert.equal(said(WIN, undefined), null);
  assert.equal(said(WIN, {...PIC, img: 'https://example.com/x.webp'}), null);
  assert.equal(said(WIN, {...PIC, img: 'satview/x.png'}), null);
  assert.equal(said(WIN, {...PIC, w: 0}), null);
});

const GREEN = {season: 2026, clear_weeks: 11, green_weeks: 7};

test('an often-green lake: the lake-level line, what it can and cannot say, and the latest clear date', () => {
  const v = said(WIN, {...PIC, often_green: GREEN, latest_clear: '2026-12-09'});
  assert.equal(v.green, 'This lake often appears green in satellite imagery.');
  assert.equal(v.greenMeans, 'This can be associated with algae, but satellite images cannot confirm harmful blooms or toxin levels.');
  assert.equal(v.latest, 'Latest clear satellite image: 9 December.');
  assert.ok(v.how.includes('7 of the 11 weeks with a clear satellite image'));
  assert.ok(v.how.includes('not this week'));
  // All year: the same line in summer, and no "this week" call of any kind.
  const s = said(SUM, {often_green: GREEN, latest_clear: '2026-07-17'});
  assert.equal(s.green, M.SATVIEW_GREEN); assert.equal(s.latest, 'Latest clear satellite image: 17 July.');
  assert.equal(s.caption, 'Contains modified Copernicus Sentinel data 2026.', 'the credit with no picture');
});

test('a missing or stale date adds nothing and takes nothing away; a lake not in the file gets no line', () => {
  const none = said(WIN, {often_green: GREEN});
  assert.equal(none.green, M.SATVIEW_GREEN); assert.equal(none.latest, '');
  assert.equal(said(WIN, {often_green: GREEN, latest_clear: '2026-10-30'}).latest, '', '46 days old');
  assert.equal(said(WIN, {often_green: GREEN, latest_clear: '2026-12-16'}).latest, '', 'after today');
  assert.equal(said(WIN, PIC).green, '');
  assert.equal(said(WIN, {often_green: {...GREEN, green_weeks: 12}}), null, 'counts that do not add up');
  assert.equal(said(WIN, {often_green: {season: 2026}}), null);
});

test('the old weekly call is never shown, whatever the build sends', () => {
  const v = said(SUM, {...PIC, date: '2026-07-17', algae: {week_to: '2026-07-19', image: '2026-07-17', likely: true}});
  assert.equal(v.green, '');
  assert.ok(!JSON.stringify(v).match(/algae likely|this week|than usual/i));
  assert.equal(said(SUM, {algae: {week_to: '2026-07-19', image: '2026-07-17', likely: true}}), null);
});

test('the words: no toxin claim, no "safe" or "clean", no "no algae", no em-dash, no within-lake claim', () => {
  for (const t of [M.SATVIEW_GREEN, M.SATVIEW_GREEN_MEANS, M.SATVIEW_HOW, M.SATVIEW_HOW_GREEN(7, 11, 2026), M.SATVIEW_CREDIT(2026)]) {
    assert.doesNotMatch(t, /—|\bsafe\b|\bclean\b|\bno algae\b|toxins? (are|is) (absent|low)|greener than usual|algae likely/i);
  }
  assert.match(M.SATVIEW_HOW_GREEN(7, 11, 2026), /not blue-green algae, toxins or the shore/);
  assert.match(M.SATVIEW_HOW, /No picture means no clear image in the last 45 days, not anything about the water\./);
  assert.equal(M.SATVIEW_MAX_AGE_DAYS, 45);
});

test('never mixed in: the conditions, the water figure and the text to copy are as without it', () => {
  const mk = x => M.prepare({generated_at: WIN.gen, spots: [lakeOn(WIN.gen, WIN.days, x ? {lake_satview: x} : {})]}, WIN.now).spots[0];
  const a = M.answer(mk(PIC), WIN.days[0], {generated_at: WIN.gen}, WIN.now), b = M.answer(mk(null), WIN.days[0], {generated_at: WIN.gen}, WIN.now);
  assert.ok(a.satview && !b.satview);
  assert.deepEqual(a.conditions, b.conditions);
  assert.equal(a.lakeSat, b.lakeSat);
  assert.equal(M.chatTextOf(mk(PIC), WIN.days[0], {generated_at: WIN.gen}, WIN.now, ''), M.chatTextOf(mk(null), WIN.days[0], {generated_at: WIN.gen}, WIN.now, ''));
});
