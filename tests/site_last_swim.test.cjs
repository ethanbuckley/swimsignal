// "Compared with your last swim" (preview/model.js, swimCompare) and the wind the journal keeps for it.
// node --test tests/site_last_swim.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const L = require('../src/dipcast/site/levels.js');
const j = require('../src/dipcast/site/journal.js');
const P = require('../src/dipcast/site/preview/model.js');
process.env.TZ = 'Europe/London';

const TODAY = '2026-12-29';
const swim = (date, seen, extra = {}) => ({ id: 'rydal', name: 'Rydal Water', date, time: '10:00', at: `${date}T10:05:00Z`, seen, ...extra });
const seen = (extra = {}) => ({ head: 'Low risk', level: 'low', temp: { c: 10, est: true }, rain: 6, river: { m: 0.5 }, wind: 14.5, ...extra });
const nowFig = (extra = {}) => ({ water: { c: 8, est: true, within: 1.5 }, wind: 25.7, rain: 24.2, river: 0.62, ...extra });
const row = (c, k) => c.rows.find(r => r.k === k);

test('the last swim before today that kept a figure', () => {
  const list = [swim('2026-12-17', seen()), swim('2026-12-20', null), swim(TODAY, seen())];
  const got = P.lastSwim(list, TODAY);
  assert.equal(got.swim.date, '2026-12-17');
  assert.equal(got.newer, true);
  assert.equal(P.lastSwim([swim(TODAY, seen())], TODAY), null, 'today is not the last swim');
  assert.equal(P.lastSwim([swim('2026-12-01', null)], TODAY), null);
  assert.equal(P.lastSwim([], TODAY), null);
});

test('another place: gaps as shown, and no river level', () => {
  const c = P.swimCompare([swim('2026-12-17', seen())], { id: 'elsewhere' }, nowFig(), TODAY);
  assert.equal(c.ago, '12 days ago');
  assert.equal(c.same, false);
  assert.deepEqual([row(c, 'Water').now, row(c, 'Water').then, row(c, 'Water').change], ['about 8 °C', 'about 10 °C', '2 °C colder']);
  assert.deepEqual([row(c, 'Wind').now, row(c, 'Wind').then, row(c, 'Wind').change], ['16 mph', '9 mph', '7 mph stronger']);
  assert.equal(row(c, 'Rain').change, '18 mm more');
  assert.equal(row(c, 'River level'), undefined);
});

test('the same place compares the river level', () => {
  const c = P.swimCompare([swim('2026-12-28', seen())], { id: 'rydal' }, nowFig(), TODAY);
  assert.equal(c.ago, 'yesterday');
  assert.equal(row(c, 'River level').change, '0.12 m higher');
});

test('an estimate inside its error is said to be too close to tell', () => {
  const c = P.swimCompare([swim('2026-12-17', seen({ temp: { c: 9, est: true } }))], { id: 'x' }, nowFig(), TODAY);
  assert.equal(row(c, 'Water').change, 'Too close to tell');
  assert.match(row(c, 'Water').note, /usual error of 1\.5 °C/);
  const m = P.swimCompare([swim('2026-12-17', seen({ temp: { c: 9.4 } }))], { id: 'x' }, nowFig({ water: { c: 8.2 } }), TODAY);
  assert.equal(row(m, 'Water').change, '1.2 °C colder');
  assert.equal(row(m, 'Water').note, '');
});

test('a missing figure has no gap, and no row with both means no section', () => {
  const old = seen(); delete old.wind;
  const c = P.swimCompare([swim('2026-12-17', old)], { id: 'x' }, nowFig(), TODAY);
  assert.deepEqual([row(c, 'Wind').now, row(c, 'Wind').then, row(c, 'Wind').change], ['16 mph', null, null]);
  assert.equal(P.swimCompare([swim('2026-12-17', old)], { id: 'x' }, { water: null, wind: 20, rain: null, river: null }, TODAY), null);
});

test('the journal keeps the wind only where the page gives it', () => {
  const day = d => ({ date: d, label: 'low', risk: 0.05, rain_48h_mm: 1 });
  const spot = { id: 'a', name: 'A', kind: 'river', upstream_summary: { overflows: 0 }, now: { label: 'low' }, days: [day(TODAY)] };
  L.setToday(TODAY);
  const look = () => j.journalSeen(spot, TODAY, TODAY, '2026-12-29T08:00:00Z', '10:00');
  assert.equal('wind' in look(), false, 'switched off: nothing new is kept');
  globalThis.journalWindShown = () => 20;
  const kept = look();
  delete globalThis.journalWindShown;
  assert.equal(kept.wind, 20);
  assert.ok(j.journalSeenWords(kept).includes('wind up to 12 mph'));
  const e = j.journalEntry({ id: 'a', date: TODAY, seen: kept });
  assert.equal(e.seen.wind, 20, 'read back');
  assert.match(j.journalCsv([e]), /Wind forecast, up to \(mph\)[\s\S]*"12"\r\n$/);
  assert.doesNotMatch(j.journalCsv([j.journalEntry({ id: 'a', date: TODAY })]), /Wind forecast/);
});
