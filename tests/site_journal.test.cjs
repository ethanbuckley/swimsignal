// The swim journal (src/dipcast/site/journal.js): the swims as stored, what the page showed kept with
// each, the copy as a file, and old or odd stored values. The parts that need no page.
// node --test tests/site_journal.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const L = require('../src/dipcast/site/levels.js');
const j = require('../src/dipcast/site/journal.js');

// The swim's day and time are the device's: London's here, as the site's swimmers'.
process.env.TZ = 'Europe/London';
const TODAY = '2026-10-04', ISSUED = '2026-10-04T15:29:52+01:00', LATER = '17:00';
L.setToday(TODAY);
const day = (date, label, risk, rain) => ({ date, label, risk, rain_48h_mm: rain, p_ecoli_gt900: null, in_validated_season: false });
const spot = (extra = {}) => ({
  id: 'stour-dedham', name: 'River Stour, Dedham', kind: 'river', location: { mode: 'river' }, upstream_summary: { overflows: 21 },
  now: { label: 'low', risk: 0.01, discharging_upstream: 0, monitored_upstream: 21 },
  days: [day('2026-10-04', 'low', 0.05, 0), day('2026-10-05', 'moderate', 0.2, 12.4), day('2026-10-06', 'low', 0.1, 3),
    day('2026-10-07', 'low', 0.05, 0.2), day('2026-10-08', 'low', 0.05, 0)],
  river_state: { level_m: 0.197, label: 'low', station: 'Stratford St Mary', observed_at: '2026-10-04T13:45:00Z', typical_low_m: 0.1, typical_high_m: 0.8 },
  water_temp: { temp_c: 14.9, observed_at: '2026-10-04T13:00:00Z', river_km: 2.1, direction: 'upstream', where: 'at Langham' },
  ...extra });
// A photo as a copy holds it: a few bytes of JPEG as a data address.
const pic = (n = 12) => ({ type: 'image/jpeg', full: 'data:image/jpeg;base64,' + Buffer.alloc(n * 3, 7).toString('base64'), thumb: 'data:image/jpeg;base64,' + Buffer.alloc(6, 1).toString('base64') });

test('reads the one-tap log\'s entries, and an older page still reads the new ones', () => {
  const [old] = j.journalEntries(JSON.stringify([{ id: 'wharfe-burnsall', date: '2026-09-30', level: 'low' }]));
  assert.deepEqual(old, { id: 'wharfe-burnsall', date: '2026-09-30', level: 'low', key: 'wharfe-burnsall@2026-09-30', name: '', time: '', minutes: null,
    note: '', photos: 0, at: '', seen: null });
  // The old page kept a swim if it had a string id and date, and showed its level as "<level> risk".
  const s = j.journalNew(spot(), { date: TODAY, time: LATER, minutes: '25', note: 'Cold' }, j.journalSeen(spot(), TODAY, TODAY, ISSUED, LATER), new Date('2026-10-04T16:00:00Z'), () => 0.5);
  const back = JSON.parse(JSON.stringify(s));
  assert.ok(typeof back.id === 'string' && typeof back.date === 'string' && back.level === 'low');
  assert.equal(j.journalEntries(JSON.stringify([back]))[0].key, s.key, 'a new swim keeps its own key');
});

test('old or odd stored values read as absent, never as an error', () => {
  for (const bad of ['', 'not json', '{"id":"a"}', '42', 'null', '"text"', undefined, null]) assert.deepEqual(j.journalEntries(bad), [], String(bad));
  const list = j.journalEntries(JSON.stringify([
    null, 7, 'swim', [], { id: '', date: TODAY }, { id: 'a', date: '2026-02-30' }, { id: 'a', date: '30/09/2026' }, { id: 'a', date: '2026-13-01' }, { id: 5, date: TODAY },
    { id: 'a', date: TODAY, level: 'purple', time: '25:00', minutes: 2.5, note: 'x'.repeat(400), photos: 7, at: 'yesterday', name: { n: 1 },
      seen: { head: 'Low risk', level: 'beige', rain: -3, dis: 4, of: 2, river: { m: 'high' }, temp: { c: 99 }, issued: 1 } },
    { id: 'b', date: TODAY, key: 'k-1234', minutes: '25', photos: -1, seen: 'Low risk' },
    { id: 'c', date: TODAY, key: 'k-1234' },   // the same key again: the first is kept
    { id: 'd', date: TODAY, key: '<script>', minutes: 0 },
  ]));
  assert.deepEqual(list.map(e => e.id), ['a', 'b', 'd']);
  const [a, b, d] = list;
  assert.equal(a.level, null); assert.equal(a.time, ''); assert.equal(a.minutes, null); assert.equal(a.note.length, 280);
  assert.equal(a.photos, 0); assert.equal(a.at, ''); assert.equal(a.name, '');
  assert.deepEqual(a.seen, { head: 'Low risk', level: null, issued: '', rain: null, dis: null, of: null, mon: null, river: null, temp: null });
  assert.equal(b.minutes, null, 'a number as text is not a number'); assert.equal(b.photos, 0); assert.equal(b.seen, null);
  assert.equal(d.key, `d@${TODAY}`, 'a key that is not one is made again from the spot and day'); assert.equal(d.minutes, null);
});

test('newest first: the day, then the time, then when it was logged', () => {
  const e = (id, date, time, at) => ({ id, date, time, at });
  const list = j.journalEntries([e('a', '2026-10-01', '07:15', ''), e('b', '2026-10-04', '', '2026-10-04T18:00:00.000Z'), e('c', '2026-10-04', '07:40', ''),
    e('d', '2026-09-20', '', ''), e('f', '2026-10-04', '18:30', '')]);
  assert.deepEqual(j.journalSort(list).map(x => x.id), ['f', 'c', 'b', 'a', 'd']);
});

test('keeps what the spot\'s page showed on the day of the swim', () => {
  assert.deepEqual(j.journalSeen(spot(), TODAY, TODAY, ISSUED, LATER),
    { head: 'Low risk', level: 'low', issued: ISSUED, rain: 0, dis: 0, of: 21, mon: 21, river: { m: 0.197, word: 'low water' }, temp: { c: 14.9 } });
  const raised = spot({ days: [day(TODAY, 'high', 0.5, 14.26), ...spot().days.slice(1)], now: { label: 'moderate', discharging_upstream: 2 } });
  const s = j.journalSeen(raised, TODAY, TODAY, ISSUED, LATER);
  assert.equal(s.head, 'High risk: sewage spills'); assert.equal(s.level, 'high'); assert.equal(s.rain, 14.3); assert.equal(s.dis, 2);
});

test('right now\'s spills set the level kept where they are worse than the day\'s forecast', () => {
  const s = j.journalSeen(spot({ now: { label: 'very high', discharging_upstream: 3 } }), TODAY, TODAY, ISSUED, LATER);
  // Today is at least right now since 11 Oct 2026 (levels.js, risk), and its reason says so.
  assert.equal(s.head, 'Very high risk: sewage spills right now'); assert.equal(s.level, 'very high'); assert.equal(s.dis, 3);
  // Raised by spills that have stopped, whose water is still counted: the words say so, as the page does.
  const recent = j.journalSeen(spot({ now: { label: 'moderate', discharging_upstream: 0 } }), TODAY, TODAY, ISSUED, LATER);
  assert.equal(recent.head, 'Moderate risk: recent sewage spills'); assert.equal(recent.dis, 0);
  assert.equal(j.journalSeen(spot({ days: [{ ...day(TODAY, null, null, null) }, ...spot().days.slice(1)], now: { label: 'low' } }), TODAY, TODAY, ISSUED, LATER).head,
    'No forecast for this day', 'a low right now does not make a day without a forecast low');
});

test('nothing is kept for another day, or a day the forecast does not cover', () => {
  assert.equal(j.journalSeen(spot(), '2026-10-03', TODAY, ISSUED, LATER), null, 'logged after the day');
  assert.equal(j.journalSeenWhy(spot(), '2026-10-03', LATER, TODAY, ISSUED), 'No forecast: the page has none for the days before today.');
  assert.equal(j.journalSeen(spot(), '2026-10-09', '2026-10-09', ISSUED, LATER), null, 'a forecast that has run out');
  assert.equal(j.journalSeenWhy(spot(), '2026-10-09', LATER, '2026-10-09', ISSUED), 'No forecast: the one on this device does not cover that day.');
  assert.equal(j.journalSeen(spot({ days: [] }), TODAY, TODAY, ISSUED, LATER), null);
});

test('a swim before the forecast was issued, or without a time, keeps no forecast, and the form says why', () => {
  // The seeded screenshot's 07:40 swim had kept "the forecast issued Sun 4 Oct, 15:29", which did not exist then.
  assert.equal(j.journalSeen(spot(), TODAY, TODAY, ISSUED, '07:40'), null);
  assert.equal(j.journalSeenWhy(spot(), TODAY, '07:40', TODAY, ISSUED), 'No forecast: this one was issued at 15:29, after your swim.');
  assert.equal(j.journalSeen(spot(), TODAY, TODAY, ISSUED, '15:29'), null, 'the minute it was issued, but before its second');
  assert.equal(j.journalSeen(spot(), TODAY, TODAY, ISSUED, '15:30').head, 'Low risk');
  assert.equal(j.journalSeen(spot(), TODAY, TODAY, ISSUED, ''), null);
  assert.equal(j.journalSeenWhy(spot(), TODAY, '', TODAY, ISSUED), 'No forecast: without the time of your swim, it may have been before this forecast was issued at 15:29.');
  assert.equal(j.journalSeen(spot(), TODAY, TODAY, ISSUED, '7.40'), null, 'a time that is not one is no time');
  // A forecast issued the evening before covers a morning swim.
  assert.equal(j.journalSeen(spot(), TODAY, TODAY, '2026-10-03T23:10:00+01:00', '07:40').issued, '2026-10-03T23:10:00+01:00');
  const why = j.journalSeenWhy(spot(), TODAY, '07:40', TODAY, ISSUED);
  assert.equal(j.journalKeptHtml(null, why).match(/<p class="rv-meta">(.*)<\/p>/)[1], why, 'the form says it in the same words');
  assert.equal(j.journalSeenWhy(spot(), TODAY, LATER, TODAY, ISSUED), '');
});

test('a reading the page would not show is not kept', () => {
  const s = j.journalSeen(spot({ river_state: { stale: true, level_m: 0.4, label: 'high' }, water_temp: { temp_c: 15, observed_at: 'later', direction: 'upstream', river_km: 1 } }), TODAY, TODAY, ISSUED, LATER);
  assert.equal(s.river, null); assert.equal(s.temp, null);
  assert.equal(j.journalSeen(spot({ river_state: null, water_temp: undefined }), TODAY, TODAY, ISSUED, LATER).river, null);
});

test('a spot with nothing to forecast keeps its plain level, its rain and its readings', () => {
  const plain = spot({ upstream_summary: { overflows: 0 }, now: {}, river_state: undefined });
  assert.deepEqual(j.journalSeen(plain, TODAY, TODAY, ISSUED, LATER),
    { head: 'No monitored overflow found upstream', level: 'no overflows', issued: ISSUED, rain: 0, dis: null, of: null, mon: null, river: null, temp: { c: 14.9 } });
  const lake = { id: 'x', name: 'X', error: 'An isolated lake: no river flows into it', days: [], upstream_summary: { overflows: 0 } };
  assert.equal(j.journalSeen(lake, TODAY, TODAY, ISSUED, LATER).level, 'no river connection');
});

// 11 Oct 2026: "none of the 14 overflows upstream discharging" was not known at Hereford, whose 14 have no
// live feed; and a lake's own gauge is a lake level, not a river's "high water".
test('a swim keeps no overflow count where none reports, and no lake level as a river level', () => {
  const wye = spot({ upstream_summary: { overflows: 14 }, now: { label: 'low', discharging_upstream: 0, monitored_upstream: 0, no_feed_upstream: 14 } });
  const s = j.journalSeen(wye, TODAY, TODAY, ISSUED, LATER);
  assert.equal(s.dis, null); assert.equal(s.of, null);
  assert.ok(!j.journalSeenWords(s).some(w => /overflow/.test(w)));
  const some = j.journalSeen(spot({ upstream_summary: { overflows: 14 }, now: { label: 'low', discharging_upstream: 0, monitored_upstream: 10 } }), TODAY, TODAY, ISSUED, LATER);
  assert.equal(some.of, 14);
  // 6 Nov 2026: nor where too few report (levels.js, nowFew). Sandy Lane kept "none of the 13 overflows upstream
  // discharging" with 1 of 13 reporting. A discharge is still kept.
  const few = now => j.journalSeen(spot({ upstream_summary: { overflows: 13 }, now: { label: 'low', ...now } }), TODAY, TODAY, ISSUED, LATER);
  assert.deepEqual([few({ discharging_upstream: 0, monitored_upstream: 1 }).of, few({ discharging_upstream: 0, monitored_upstream: 1 }).dis], [null, null]);
  assert.deepEqual([few({ discharging_upstream: 1, monitored_upstream: 1 }).dis, few({ discharging_upstream: 1, monitored_upstream: 1 }).of], [1, 13]);
  const lake = spot({ river_state: { station: 'Far Sawrey', river: 'Windermere', level_m: 0.73, label: 'high', water: 'lake', stale: false } });
  assert.equal(j.journalSeen(lake, TODAY, TODAY, ISSUED, LATER).river, null);
});

// PR #648's follow-up (8 Nov 2026): with 10 of 14 reporting, a kept swim said "none of the 14 overflows upstream
// discharging", so the 4 that do not report read as not discharging. It keeps how many reported and says so, in
// the evidence row's words (evidence.js: "1 of 13 report live: none discharging"). All reporting: as before.
test('a kept swim says how many overflows reported, never the ones that did not as not discharging', () => {
  const kept = now => j.journalSeen(spot({ upstream_summary: { overflows: 14 }, now: { label: 'low', ...now } }), TODAY, TODAY, ISSUED, LATER);
  const words = s => j.journalSeenWords(s).find(x => /overflow/.test(x));
  const ten = kept({ discharging_upstream: 0, monitored_upstream: 10 });
  assert.deepEqual([ten.dis, ten.of, ten.mon], [0, 14, 10]);
  assert.equal(words(ten), '10 of 14 overflows upstream report live: none discharging');
  assert.equal(words(kept({ discharging_upstream: 2, monitored_upstream: 10 })), '10 of 14 overflows upstream report live: 2 discharging');
  assert.equal(words(kept({ discharging_upstream: 0, monitored_upstream: 14 })), 'none of the 14 overflows upstream discharging');
  assert.equal(words(kept({ discharging_upstream: 3, monitored_upstream: 14 })), '3 of 14 overflows upstream discharging');
  // A build that gives no count of those reporting is read as all reporting, as levels.js reads it (nowWatched).
  assert.equal(words(kept({ discharging_upstream: 0 })), 'none of the 14 overflows upstream discharging');
  // Too few report (levels.js, nowFew): nothing kept, as before; a discharge is kept with how many reported.
  assert.equal(words(kept({ discharging_upstream: 0, monitored_upstream: 3 })), undefined);
  assert.equal(words(kept({ discharging_upstream: 1, monitored_upstream: 3 })), '3 of 14 overflows upstream report live: 1 discharging');
  // Read back from storage, and through a saved copy: the count of those reporting survives, and a wrong one is dropped.
  const back = x => j.journalEntries([{ id: 'a', date: TODAY, seen: x }])[0].seen;
  assert.equal(back(ten).mon, 10);
  for (const bad of [15, -1, 0, 2.5, '10']) assert.equal(back({ ...ten, mon: bad }).mon, null, String(bad));
  assert.equal(back({ ...ten, dis: 3, mon: 2 }).mon, null, 'fewer reporting than discharging');
  // A swim kept before 8 Nov 2026 has no count of those reporting, so whether all did is not known: a 0 is said
  // as none reported discharging, not as none discharging. A discharge is a reading and its count stays.
  assert.equal(words(back({ ...ten, mon: undefined })), 'no overflow upstream reported discharging');
  assert.equal(words(back({ ...ten, dis: 2, mon: undefined })), '2 of 14 overflows upstream discharging');
  assert.equal(words(back({ head: 'Low risk', dis: 0, of: 1 })), 'the overflow upstream not discharging');   // kept only where it reported
});

test('what was kept, in words', () => {
  const w = s => j.journalSeenWords({ head: 'Low risk', level: 'low', issued: '', rain: null, dis: null, of: null, mon: null, river: null, temp: null, ...s });
  assert.deepEqual(w({ rain: 0, dis: 0, of: 16, mon: 16, river: { m: 0.311, word: 'low water' }, temp: { c: 16.2 } }),
    ['no rain in the last two days', 'none of the 16 overflows upstream discharging', 'river 0.31 m, low water', 'water 16°C']);
  assert.deepEqual(w({ rain: 0.3, dis: 2, of: 15, mon: 15 }), ['under 1 mm of rain in the last two days', '2 of 15 overflows upstream discharging']);
  assert.deepEqual(w({ rain: 14.2, dis: 1, of: 1, mon: 1, river: { m: 1, word: '' } }), ['14 mm of rain in the last two days', 'the overflow upstream discharging', 'river 1.00 m']);
  assert.deepEqual(w({ dis: 0, of: 1, mon: 1 }), ['the overflow upstream not discharging']);
  assert.deepEqual(w({}), []);
});

test('the form\'s checks, in its words', () => {
  const ok = { date: TODAY, time: '07:40', minutes: '25', note: 'Cold' };
  assert.equal(j.journalProblem(ok, TODAY), '');
  assert.equal(j.journalProblem({ ...ok, time: '', minutes: '' }, TODAY), '', 'the time and the minutes are optional');
  assert.match(j.journalProblem({ ...ok, date: '2026-10-05' }, TODAY), /today or before/);
  assert.match(j.journalProblem({ ...ok, date: '' }, TODAY), /today or before/);
  assert.match(j.journalProblem({ ...ok, time: '7.40' }, TODAY), /hours and minutes/);
  for (const m of ['0', '601', '2.5', 'ten', '-5']) assert.match(j.journalProblem({ ...ok, minutes: m }, TODAY), /whole number from 1 to 600/, m);
  assert.match(j.journalProblem({ ...ok, note: 'x'.repeat(281) }, TODAY), /280 characters/);
  assert.match(j.journalProblem(ok, TODAY, j.JOURNAL_LIMITS.swims), /holds 500 swims/);
});

test('a new swim keeps the spot, the draft and what was shown, and no health questions are asked', () => {
  const s = j.journalNew(spot(), { date: TODAY, time: '', minutes: '', note: '  Two herons.  ' }, null, new Date('2026-10-04T16:00:00Z'), () => 0);
  assert.deepEqual({ ...s, key: undefined }, { id: 'stour-dedham', date: TODAY, level: null, key: undefined, name: 'River Stour, Dedham', time: '', minutes: null,
    note: 'Two herons.', photos: 0, at: '2026-10-04T16:00:00.000Z', seen: null });
  assert.match(s.key, /^j[0-9a-z]+$/);
  const form = j.journalFormHtml(TODAY, '17:00');
  assert.ok(!/\b(symptoms?|ill|illness|unwell|doctor|health)\b/i.test(form), 'the form asks nothing about health');
});

test('a copy holds the swims and their photos, and reads back the same', () => {
  const list = j.journalEntries([{ id: 'a', date: TODAY, key: 'k-aaaa', photos: 2, note: 'One' }, { id: 'b', date: '2026-09-30', level: 'moderate' }]);
  const text = j.journalFile(list, { 'k-aaaa-0': pic(), 'k-aaaa-1': pic(20) }, '2026-10-04T16:00:00.000Z');
  const v = JSON.parse(text);
  assert.equal(v.kind, 'swimsignal-journal'); assert.equal(v.version, 1); assert.match(v.about, /keep it private/);
  const back = j.journalRead(text);
  assert.deepEqual(back.swims, list);
  assert.deepEqual(back.photos, { 'k-aaaa': [pic(), pic(20)] });
  assert.deepEqual(j.journalRead(JSON.stringify(list)).swims, list.map(e => ({ ...e, photos: 0 })), 'a bare list of swims is read too, without photos');
});

test('a copy\'s odd parts are dropped, and a file that is not one reads as none', () => {
  for (const t of ['', 'nope', '{}', '{"kind":"other","swims":[]}', '{"kind":"swimsignal-journal","swims":{}}', '7']) assert.equal(j.journalRead(t), null, t);
  const big = { ...pic(), full: 'data:image/jpeg;base64,' + 'A'.repeat(4 * 1024 * 1024 + 4) };
  const text = JSON.stringify({ kind: 'swimsignal-journal', swims: [{ id: 'a', date: TODAY, key: 'k-aaaa', photos: 3 }, { id: 'b', date: 'never' }],
    photos: { 'k-aaaa-0': { ...pic(), type: 'text/html' }, 'k-aaaa-1': pic(), 'k-aaaa-2': big, 'k-zzzz-0': pic(),
      'k-aaaa-3': pic() } });
  const back = j.journalRead(text);
  assert.deepEqual(back.swims.map(e => [e.key, e.photos]), [['k-aaaa', 1]], 'only the good photo, numbered from 0');
  assert.deepEqual(back.photos, { 'k-aaaa': [pic()] });
  assert.equal(j.jnPhotoOk({ ...pic(), full: 'data:image/jpeg;base64,@@@@' }), null);
  assert.equal(j.jnPhotoOk({ ...pic(), thumb: 'data:image/png;base64,AAAA' }), null, 'one type for both');
});

test('adding a copy skips the swims already here, and stops at the journal\'s limits', () => {
  const have = j.journalEntries([{ id: 'a', date: '2026-09-01', key: 'k-0001', photos: 1 }]);
  const incoming = j.journalEntries([{ id: 'a', date: '2026-09-01', key: 'k-0001', photos: 1 }, { id: 'b', date: '2026-09-02', key: 'k-0002', photos: 2 },
    { id: 'c', date: '2026-09-03', key: 'k-0003', photos: 3 }, { id: 'd', date: '2026-09-04', key: 'k-0004' }]);
  const r = j.journalMerge(have, incoming, 3, 4);
  assert.deepEqual(r.added.map(e => [e.key, e.photos]), [['k-0004', 0], ['k-0003', 3]], 'the newest first while there is room');
  assert.equal(r.same, 1); assert.equal(r.over, 1); assert.equal(r.photosLeft, 0);
  assert.equal(r.list.length, 3);
  const r2 = j.journalMerge(have, incoming, 10, 4);
  assert.deepEqual(r2.added.map(e => [e.key, e.photos]), [['k-0004', 0], ['k-0003', 3], ['k-0002', 0]]);
  assert.equal(r2.photosLeft, 2, 'photos past the room left are left out, and said');
});

test('the journal says it is only on this device, and shows what was typed as text', () => {
  const list = j.journalEntries([
    { id: 'stour-dedham', date: TODAY, key: 'k-aaaa', time: '07:40', minutes: 25, note: '<img src=x onerror=alert(1)> cold', photos: 1, name: 'River Stour, Dedham', at: '2026-10-04T16:00:00.000Z',
      seen: { head: 'Moderate risk: sewage spills', level: 'moderate', issued: ISSUED, rain: 14, dis: 2, of: 21, river: null, temp: null } },
    { id: 'gone-spot', date: '2026-09-30', level: 'low', name: '<b>Old</b>' },
    { id: 'x', date: '2026-09-29', key: 'k-late', at: '2026-10-01T10:00:00.000Z' },
  ]);
  const spots = new Map([['stour-dedham', { id: 'stour-dedham', name: 'River Stour, Dedham' }]]);
  const h = j.journalSection(list, { spots, href: id => `/spot/${id}/`, now: new Date('2026-10-04T16:00:00Z') });
  assert.ok(h.includes('<b>Only on this device.</b> 3 swims, newest first') && h.includes('Nothing in it is sent anywhere.'));
  assert.ok(h.includes('&lt;img src=x onerror=alert(1)&gt; cold') && !h.includes('<img src=x'));
  assert.ok(h.includes('&lt;b&gt;Old&lt;/b&gt;') && !h.includes('data-jn-spot="gone-spot"'), 'a spot no longer listed is named, not linked');
  assert.ok(h.includes('<a href="/spot/stour-dedham/" data-jn-spot="stour-dedham">River Stour, Dedham</a> · 25 minutes in the water'));
  assert.ok(h.includes('<span class="badge b-moderate">Moderate risk: sewage spills</span>'));
  assert.ok(h.includes('14 mm of rain in the last two days · 2 of 21 overflows upstream discharging'));
  assert.ok(h.includes('<span class="badge b-low">Low risk</span> <span class="jn-k">in the day\'s forecast</span>'), 'the one-tap log\'s level');
  assert.ok(h.includes('No forecast was kept with this swim.'));
  assert.ok(h.includes('data-jn-photo="k-aaaa-0"') && h.includes('Save a copy') && h.includes('Delete all'));
  assert.ok(!h.includes('jn-all'), 'five or fewer: no "Show all"');
  const many = j.journalEntries(Array.from({ length: 7 }, (_, i) => ({ id: 'a', date: `2026-09-0${i + 1}` })));
  const hm = j.journalSection(many);
  assert.equal((hm.match(/<li class="rv jn" hidden/g) || []).length, 2); assert.ok(hm.includes('Show all 7'));
  const empty = j.journalSection([]);
  assert.ok(empty.includes('Only on this device.') && empty.includes('Add swims from a copy') && !empty.includes('Save a copy') && !empty.includes('Delete all'));
  const form = j.journalFormHtml(TODAY, '17:00');
  assert.ok(form.includes('<b>Only on this device.</b>') && form.includes(`max="${TODAY}"`) && form.includes('value="17:00"') && form.includes('Photos'));
  assert.ok(!j.journalFormHtml(TODAY, '17:00', false).includes('Photos'), 'no photos where the browser cannot keep them');
  assert.ok(j.journalKeptHtml(null, j.journalSeenWhy(spot(), '2026-10-01', '07:00', TODAY, ISSUED)).includes('none for the days before today'));
  assert.ok(!h.includes('Tell Ethan') && !h.includes('feedback.html') && !h.includes('mailto:'), 'a private journal holds no link that sends anything');
});

test('nothing in the journal is sent anywhere', () => {
  const src = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/journal.js'), 'utf8').replace(/^\s*\/\/.*$/gm, '');
  for (const w of ['fetch(', 'XMLHttpRequest', 'sendBeacon', 'WebSocket', 'EventSource', 'method:', 'FormData', '.submit(']) assert.ok(!src.includes(w), w);
  // The page's own hooks into it do not send it either.
  const page = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/index.html'), 'utf8');
  const hooks = page.slice(page.indexOf('// ------------------------------------------------------------------------------ swim journal'), page.indexOf('// ------------------------------------------------------------------------------ a picture to share'));
  assert.ok(hooks.includes('journalLogBind') && !/fetch|sendBeacon|XMLHttpRequest/.test(hooks));
});

// The Saved page with nothing saved is one tile (review of 16 Oct 2026, C7): the journal's tile waits
// behind a "Swim journal" link until a swim is in it, and then its controls are there as before.
test('an empty Saved page shows the journal once a swim exists, or once asked; with spots saved, always', () => {
  const vm = require('node:vm');
  const page = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/index.html'), 'utf8');
  const src = page.slice(page.indexOf('<script>\n') + 9, page.lastIndexOf('</script>')).split('\n');
  const def = n => { const i = src.findIndex(l => l.startsWith(`const ${n} =`) || l.startsWith(`let ${n} =`)); assert.ok(i >= 0, n);
    let k = i + 1; while (k < src.length && /^[\s})\]+|]/.test(src[k])) k++; return src.slice(i, k).join('\n'); };
  const shown = (swims, { spots = [], hash = '', asked = false } = {}) => {
    const ctx = vm.createContext({ location: { hash }, journalNow: () => swims });
    vm.runInContext(`${def('SWIMS_ASKED')}\n${def('swimsShown')}\nSWIMS_ASKED = ${asked};`, ctx);
    return vm.runInContext('swimsShown', ctx)(spots);
  };
  const swim = { key: 'k1', id: 'stour-dedham', date: TODAY };
  assert.equal(shown([]), false, 'nothing saved, no swims: no journal tile');
  assert.equal(shown([swim]), true, 'a swim logged: the tile');
  assert.equal(shown([], { asked: true }), true, 'the "Swim journal" link');
  assert.equal(shown([], { hash: '#journal' }), true, 'saved/#journal, from a link');
  assert.equal(shown([], { spots: [{ id: 'a' }] }), true, 'beside saved spots, as before');
  // The empty tile: one sentence, Find a spot, and the link while the journal is hidden.
  const empty = page.slice(page.indexOf("  else v += `<div class=\"empty-saved tile\">"), page.indexOf("  if (gone) v +="));
  // A first visit says what saving does and where it is kept (2 Nov 2026).
  assert.match(empty, /Save a spot\$\{many \? ` to \$\{named\}` : ''\} from its page and it shows here with the days ahead/);
  assert.match(empty, /Saved spots stay in this browser: nothing is sent to SwimSignal\./);
  assert.match(empty, /id="find">Find a spot<\/a>/);
  assert.match(empty, /<summary>Swim journal<\/summary>/);   // the activity choice is on Plan a swim (31 Oct 2026)
  assert.doesNotMatch(empty, /<h2/, 'one sentence, no heading over it');
  assert.match(page, /below \+= pair\(swimsShown\(spots\) \? swimsCard\(\) : '', passport\);/);
  // With a swim, the journal's controls are the same as ever.
  const h = j.journalSection([{ key: 'k1', id: 'stour-dedham', name: 'River Stour, Dedham', date: TODAY, time: '07:00', note: '', photos: 0 }]);
  for (const id of ['jn-export', 'jn-import', 'jn-clear', 'jn-file']) assert.ok(h.includes(`id="${id}"`), id);
});

// 14 December 2026: the water as the page shows it, a spreadsheet of the swims, and the signal a kept swim sends.
test('the water as the redesign shows it: measured or estimated, said which, and kept through a reload', () => {
  try {
    global.journalWaterShown = () => ({ c: 7.2, est: true });
    const est = j.journalSeen(spot({ water_temp: undefined }), TODAY, TODAY, ISSUED, LATER);
    assert.deepEqual(est.temp, { c: 7.2, est: true });
    assert.ok(j.journalSeenWords(est).includes('water about 7°C, estimated'));
    global.journalWaterShown = () => ({ c: 14.9, est: false });
    const measured = j.journalSeen(spot(), TODAY, TODAY, ISSUED, LATER);
    assert.deepEqual(measured.temp, { c: 14.9 });
    assert.ok(j.journalSeenWords(measured).includes('water 15°C'));
    global.journalWaterShown = () => null;
    assert.equal(j.journalSeen(spot(), TODAY, TODAY, ISSUED, LATER).temp, null, 'no figure on the page: none kept, whatever the file holds');
  } finally { delete global.journalWaterShown; }
  // Without the page's name (the earlier page): the measured river figure, as before.
  assert.deepEqual(j.journalSeen(spot(), TODAY, TODAY, ISSUED, LATER).temp, { c: 14.9 });
  const read = temp => j.journalEntries([{ id: 'a', date: TODAY, seen: { head: 'Low risk', temp } }])[0].seen.temp;
  assert.deepEqual(read({ c: 7.2, est: true }), { c: 7.2, est: true });
  assert.deepEqual(read({ c: 7.2, est: 'yes' }), { c: 7.2 }, 'only true marks an estimate');
});

test('the redesign tells the journal the water its tile shows today, and nothing for a later day or yesterday', () => {
  const vm = require('node:vm');
  const app = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/app.js'), 'utf8');
  const fn = app.slice(app.indexOf('function journalWaterShown'), app.indexOf('\n}\n', app.indexOf('function journalWaterShown')) + 3);
  const shown = (t, s) => JSON.parse(vm.runInNewContext(`${fn}; JSON.stringify(journalWaterShown(s, '${TODAY}'))`, { P: { waterTemp: () => t }, now: () => 0, s, JSON }));
  const s = { water_temp: { temp_c: 9.4 }, water_temp_est: { temp_c: 8 } };
  assert.deepEqual(shown({ value: '9.4 °C', note: 'Measured at Langham, 2 hours ago.' }, s), { c: 9.4, est: false });
  assert.deepEqual(shown({ value: 'About 8 °C', note: 'A provisional estimate, not yet checked in these months.' }, s), { c: 8, est: true });
  assert.equal(shown({ value: 'About 8 °C', ahead: true, note: '' }, s), null);
  assert.equal(shown({ value: 'About 8 °C, estimated for Sunday', dated: '2026-10-03', note: '' }, s), null);
  assert.equal(shown(null, s), null);
  // Windermere's reading is taken where the lake flows out, not where the swim was (lake_outflow.py).
  assert.equal(shown({ value: '7.7 °C', note: 'Measured at Newby Bridge, 1 hour ago.' }, { water_temp: { temp_c: 7.7, close: { within_c: 1.2 } } }), null);
});

// A cell of the spreadsheet's text, read back as a spreadsheet would: quoted, "" for a quote.
const csvRows = csv => csv.replace(/^﻿/, '').split('\r\n').filter(Boolean)
  .map(line => [...line.matchAll(/"((?:[^"]|"")*)"(?:,|$)/g)].map(m => m[1].replace(/""/g, '"')));

test('the spreadsheet: a row a swim, oldest first, what SwimSignal said with its figures, and the note kept as text', () => {
  const swims = j.journalEntries([
    { id: 'stour-dedham', name: 'River Stour, Dedham', key: 'k-0001', date: TODAY, time: '17:00', minutes: 25, photos: 2, at: '2026-10-04T16:05:00.000Z',
      note: '=HYPERLINK("x") "cold", lovely', seen: j.journalSeen(spot(), TODAY, TODAY, ISSUED, LATER) },
    { id: 'wharfe-burnsall', date: '2026-09-30', level: 'moderate' },   // the one-tap log's
    { id: 'gone-place', name: 'Old place', key: 'k-0002', date: '2026-10-01', note: '-5 on the bank, @ dawn', at: '2026-10-01T08:00:00.000Z' },
  ]);
  const csv = j.journalCsv(swims, new Map([['stour-dedham', { id: 'stour-dedham', name: 'Stour at Dedham' }]]));
  assert.ok(csv.startsWith('﻿"Date","Time","Place","Place id"') && csv.endsWith('\r\n'));
  const [head, ...rows] = csvRows(csv);
  assert.deepEqual(head, j.JOURNAL_CSV_HEAD);
  for (const r of rows) assert.equal(r.length, head.length);
  const col = (r, name) => r[head.indexOf(name)];
  assert.deepEqual(rows.map(r => r[0]), ['2026-09-30', '2026-10-01', TODAY], 'oldest first');
  const [tap, gone, kept] = rows;
  assert.equal(col(tap, 'SwimSignal said'), 'Moderate risk');
  assert.equal(col(tap, 'Place'), 'wharfe-burnsall', 'no name kept: the id');
  assert.equal(col(gone, 'Place'), 'Old place');
  assert.equal(col(gone, 'SwimSignal said'), '', 'no forecast kept: an empty cell, not a level');
  assert.equal(col(gone, 'Note'), "'-5 on the bank, @ dawn", 'a note a spreadsheet would run as a formula stays text');
  assert.deepEqual(
    ['Place', 'Place id', 'Time', 'Minutes in the water', 'SwimSignal said', 'Forecast issued', 'Rain in the last two days (mm)', 'Overflows upstream',
      'Overflows reporting live', 'Overflows discharging', 'River level (m)', 'Water temperature (°C)', 'Water temperature was', 'Photos', 'Note'].map(n => col(kept, n)),
    ['Stour at Dedham', 'stour-dedham', '17:00', '25', 'Low risk', ISSUED, '0', '21', '21', '0', '0.197', '14.9', 'measured', '2', `'=HYPERLINK("x") "cold", lovely`]);
  assert.doesNotMatch(csv, /\bsafe\b|\bclean\b|harm/i, 'no word that reads as a verdict on the swim');
  assert.equal(csvRows(j.journalCsv([])).length, 1, 'no swims: the heading row alone');
});

test('Save as a spreadsheet sits beside Save a copy, and only once there are swims', () => {
  const h = j.journalSection([{ key: 'k1', id: 'stour-dedham', name: 'River Stour, Dedham', date: TODAY, time: '07:00', note: '', photos: 0 }]);
  const at = s => h.indexOf(s);
  assert.ok(at('id="jn-export"') < at('id="jn-csv"') && at('id="jn-csv"') < at('id="jn-import"'));
  assert.match(h, /id="jn-csv">Save as a spreadsheet<\/button>/);
  assert.match(h, /The spreadsheet is a CSV file of the swims and notes, without photos, for any spreadsheet app\./);
  const none = j.journalSection([]);
  assert.ok(!none.includes('jn-csv') && !none.includes('spreadsheet'));
  // Made on the device: the file is built in the page and handed to the browser, as the copy is.
  const src = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/journal.js'), 'utf8');
  const save = src.slice(src.indexOf('async function journalSaveCsv'), src.indexOf('// Add swims from a copy'));
  assert.match(save, /new File\(\[journalCsv\(list, jnSpots\(\)\)\], name, \{ type: 'text\/csv' \}\)/);
  assert.match(save, /await jnDeliver\(file\)/);
});

// Wildlife seen (docs/DESIGN.md, "Wildlife in the swim journal", 20 Dec 2026): kept with the swim on the device, in the
// list, the spreadsheet and a copy, and never on a swim that has none.
test('wildlife seen is kept only where written, shown, and in the spreadsheet', () => {
  const e = j.journalEntry({ id: 'stour-dedham', date: TODAY, wild: '  A heron, damselflies  ' });
  assert.equal(e.wild, 'A heron, damselflies');
  assert.ok(!('wild' in j.journalEntry({ id: 'stour-dedham', date: TODAY })));
  assert.ok(!('wild' in j.journalEntry({ id: 'stour-dedham', date: TODAY, wild: 42 })));
  assert.equal(j.journalEntry({ id: 'x-y', date: TODAY, wild: 'a'.repeat(400) }).wild.length, j.JOURNAL_LIMITS.wild);
  assert.match(j.journalItem(e), /<span class="jn-k">Wildlife seen:<\/span> A heron, damselflies/);
  const csv = j.journalCsv([e]);
  assert.match(csv.split('\r\n')[0], /"Note","Wildlife seen"$/);
  assert.match(csv.split('\r\n')[1], /"A heron, damselflies"$/);
  assert.match(j.journalProblem({ date: TODAY, wild: 'a'.repeat(201) }, TODAY), /wildlife you saw to 200 characters/);
});

test('the form asks for wildlife as optional, says it is kept here, and points public records to iRecord', () => {
  const f = j.journalFormHtml(TODAY, '12:00');
  assert.match(f, /<label class="rv-q" for="jn-wild">Wildlife you saw <span class="rv-opt">Optional<\/span><\/label>/);
  assert.match(f, /Kept here with your swim, never sent\. To add a sighting to the public record, send it to <a href="https:\/\/irecord\.org\.uk\/">iRecord<\/a>/);
});
