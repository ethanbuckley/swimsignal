// A lake from space in today's Conditions (model.js, lakeSatviewSaid; docs/LAKE-SATVIEW-2026-12.md): the newest clear
// Sentinel-2 picture all year, and from May to September the frozen weekly algae call. Never a negative from a gap.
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
  assert.equal(v.algae, '', 'no algae line in December');
  assert.ok(!v.how.includes('Algae likely'));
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

test('in season: the three states of the week, each dated, the gap said as a gap', () => {
  const pic = {...PIC, date: '2026-07-17'};
  const likely = said(SUM, {...pic, algae: {week_to: '2026-07-19', image: '2026-07-17', likely: true}});
  assert.equal(likely.algae, 'From space this week: algae likely (image of 17 July).');
  assert.ok(likely.how.includes('19 of those 25 calls were at the Norfolk Broads'));
  assert.ok(likely.how.includes('22 times in 25'));
  const none = said(SUM, {...pic, algae: {week_to: '2026-07-19', image: '2026-07-17', likely: false}});
  assert.equal(none.algae, 'From space this week: no call (image of 17 July). ' + M.SATVIEW_NO_CALL);
  assert.match(M.SATVIEW_NO_CALL, /does not mean there is none/);
  const gap = said(SUM, {...pic, algae: {week_to: '2026-07-19', image: null, likely: null}});
  assert.equal(gap.algae, 'From space this week: no clear image.');
  // A week that is not today's is not shown; the picture still is.
  const stale = said(SUM, {...pic, algae: {week_to: '2026-07-18', image: '2026-07-17', likely: true}});
  assert.equal(stale.algae, ''); assert.ok(stale.img);
});

test('an algae call with no picture still carries the credit; outside May to September no call is shown', () => {
  const v = said(SUM, {algae: {week_to: '2026-07-19', image: '2026-07-17', likely: true}});
  assert.equal(v.img, ''); assert.equal(v.caption, 'Contains modified Copernicus Sentinel data 2026.');
  const oct = {gen: '2026-10-04T07:21:00+00:00', now: Date.parse('2026-10-04T09:00:00Z'),
    days: ['2026-10-04', '2026-10-05', '2026-10-06', '2026-10-07', '2026-10-08']};
  assert.equal(said(oct, {algae: {week_to: '2026-10-04', image: '2026-10-02', likely: true}}), null);
});

test('the words: no toxin claim, no "safe" or "clean", no "no algae", no em-dash', () => {
  for (const t of [M.SATVIEW_NO_CALL, M.SATVIEW_HOW, M.SATVIEW_HOW_ALGAE, M.SATVIEW_CREDIT(2026)]) {
    assert.doesNotMatch(t, /—|\bsafe\b|\bclean\b|\bno algae\b|toxins? (are|is) (absent|low)/i);
  }
  assert.match(M.SATVIEW_HOW_ALGAE, /not blue-green algae, toxins or the shore/);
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
