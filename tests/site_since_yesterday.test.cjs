// What changed since yesterday on a place's page (src/dipcast/site/preview/yesterday.js; docs/DESIGN.md, "Since
// yesterday"): every line names its times, missing is said and never zero, and no line says why.
// On its own: node --test tests/site_since_yesterday.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const Y = require('../src/dipcast/site/preview/yesterday.js');

const DOC = { issued_at: '2026-12-20T12:10:07Z', today: '2026-12-20',
  previous: { issue_id: 'a-20261219T1308Z', issued_at: '2026-12-19T13:08:38Z' }, spots: {} };
const ENTRY = { in_previous: true,
  today: { date: '2026-12-20', was: 'moderate', now: 'very high', was_in: true },
  overflows: { was: 0, now: 17, was_gap: false, now_gap: false, was_reporting: 65, now_reporting: 65, upstream: 65 },
  gauge: { station: 'Ilkley', same_river: true, source: 'EA', then_at: '2026-12-19T11:30:00Z', then_mm: 1074, now_at: '2026-12-20T11:30:00Z', now_mm: 515 },
  rain: { yesterday: '2026-12-19', yesterday_mm: 7.8, before: '2026-12-18', before_mm: null } };
const text = e => Y.lines(e, DOC).map(l => l.t).join(' ');

test('the head names both issue times in UK time', () => {
  assert.equal(Y.head(DOC), 'The forecast issued 12:10 today, beside the one issued 13:08 yesterday.');
});

test('no issue in the window: says so, and names the nearest kept before', () => {
  const h = Y.head({ ...DOC, previous: null, why: 'none in window', nearest_before: '2026-12-18T09:00:00Z' });
  assert.match(h, /No forecast was kept from 20 to 28 hours before this one/);
  assert.match(h, /09:00 Friday 18 December/);
});

test('a level change says both issued levels and no reason', () => {
  const t = text(ENTRY);
  assert.match(t, /Today's risk is very high\. The earlier forecast said moderate\./);
  assert.match(t, /17 now, none at the forecast before \(65 of 65 monitors reporting\)/);
  assert.doesNotMatch(t, /because|due to|caused by|so the risk/i);
});

test('the gauge line says the change, worked from the rounded readings', () => {
  assert.match(text(ENTRY), /0\.55 m lower than 24 hours before/);
});

test('missing rain is said as no estimate, never zero', () => {
  const t = text(ENTRY);
  assert.match(t, /7\.8 mm yesterday \(Saturday 19 December\), no estimate on Friday 18 December/);
  assert.match(t, /not a rain gauge/);
});

test('a feed gap is not known, never zero or no change', () => {
  const t = text({ in_previous: true, overflows: { was: null, now: 2, was_gap: true, now_gap: false, now_reporting: 10, upstream: 12 } });
  assert.match(t, /2 now, not known at the forecast before/);
  assert.match(t, /Not known means a feed was down or late/);
  assert.match(text({ in_previous: true, overflows: { was: null, now: null, was_gap: true, now_gap: true } }), /not known at either issue/);
});

test('a stale or missing reading is not compared', () => {
  assert.match(text({ gauge: { station: 'Houghton', source: 'EA', same_river: true, why: 'stale', latest_at: '2026-12-20T05:00:00Z' } }), /more than 6 hours older than this forecast, so it is not compared/);
  assert.match(text({ gauge: { station: 'X', source: 'EA', same_river: false, why: 'missing then', now_at: '2026-12-20T11:30:00Z', now_mm: 400 } }), /on another river\): 0\.40 m .* reading 24 hours before is missing/);
});

test('a place missing from the earlier issue, and a day it did not cover', () => {
  assert.match(text({ in_previous: false }), /not in that forecast/);
  assert.match(text({ in_previous: true, today: { was: null, now: 'low', was_in: false } }), /did not cover today/);
});

test('the foot says coincidence is not cause', () => {
  const h = Y.html(ENTRY, DOC);
  assert.match(h, /data-yd="rain"/); assert.doesNotMatch(Y.html(ENTRY, DOC, true), /data-yd="rain"/);   // its bars stand above
  assert.match(h, /do not show that one caused the other/);
  assert.doesNotMatch(h, /\bsafe\b|\bclean/i);
});

test('text is escaped', () => {
  assert.match(Y.html({ gauge: { station: '<b>', source: 'EA', same_river: true, why: 'no file' } }, DOC), /&lt;b&gt;/);
});

test('brief: only what moved, else nothing', () => {
  assert.equal(Y.brief(ENTRY, DOC), "today's risk very high, moderate in the forecast 23 hours before; river 0.55 m lower than 24 hours before");
  assert.equal(Y.brief({ in_previous: true, today: { was: 'low', now: 'low', was_in: true } }, DOC), null);
});

test('the slot is for a listed place on today only', () => {
  assert.match(Y.slot({ id: 'a' }, true), /id="yd-slot"/);
  assert.equal(Y.slot({ id: 'a' }, false), '');
  assert.equal(Y.slot({ id: 'a', unlisted: true }, true), '');
});

test('brief: with no earlier issue, only readings are worded', () => {
  const nd = { ...DOC, previous: null };
  assert.equal(Y.brief(ENTRY, nd), 'river 0.55 m lower than 24 hours before');
  assert.equal(Y.briefSlot('a<', false), '');
  assert.match(Y.briefSlot('a<', true), /data-yd-id="a&lt;" hidden/);
});

// Both place layouts carry the block: the current one and the one made the default by #1069 (pnPlaceHtml).
test('both place page layouts place the since-yesterday slot and mount it', () => {
  const app = require('fs').readFileSync(require('path').join(__dirname, '../src/dipcast/site/preview/app.js'), 'utf8');
  const body = name => { const i = app.indexOf(`function ${name}(`); assert.ok(i >= 0, name); return app.slice(i, app.indexOf('\nfunction ', i + 1)); };
  assert.match(body('pnPlaceHtml'), /SinceYesterday\.slot\(s, day === today\(\)\)/);
  assert.equal((app.match(/SinceYesterday\.slot\(/g) || []).length, 2);
  assert.match(app, /window\.SinceYesterday\.mount\(app, s, P\.answer\(s, today\(\), DATA, now\(\)\)\.by\)/);
});

test('nothing is said from midnight until the first forecast of the new day, when "today" would name the day before', () => {
  assert.equal(Y.current(DOC, Date.parse('2026-12-20T23:59:00Z')), true);
  assert.equal(Y.current(DOC, Date.parse('2026-12-21T00:03:00Z')), false);
  assert.equal(Y.current({ today: '2026-07-01' }, Date.parse('2026-07-01T23:30:00Z')), false);   // 00:30 on 2 July in the UK
});

test('a level set by the rating is not called a forecast', () => {
  const t = Y.lines(ENTRY, DOC, 'record').find(l => l.k === 'today').t;
  assert.equal(t, "Today's risk level is very high, set by past samples. It was moderate 23 hours before.");
  assert.equal(Y.brief(ENTRY, DOC, 'record'), "today's risk level very high, set by past samples; moderate 23 hours before; river 0.55 m lower than 24 hours before");
  assert.match(Y.brief(ENTRY, DOC, 'spill'), /in the forecast 23 hours before/);
});

test('a place with no level at either issue says nothing about today, and shows no box with nothing in it', () => {
  const e = { in_previous: true, today: { was: null, now: null, was_in: true } };
  assert.deepEqual(Y.lines(e, DOC), []);
  assert.deepEqual(Y.shown({ ...e, rain: ENTRY.rain }, DOC, true), []);
  assert.equal(Y.shown({ ...e, rain: ENTRY.rain }, DOC, false).length, 1);
});

test('the foot is said only when something changed', () => {
  const same = { in_previous: true, today: { was: 'low', now: 'low', was_in: true }, overflows: { was: 0, now: 0, now_reporting: 1, was_reporting: 1, upstream: 1 } };
  assert.doesNotMatch(Y.html(same, DOC), /one caused the other/);
  assert.match(Y.html({ ...same, today: { was: 'low', now: 'high', was_in: true } }, DOC), /one caused the other/);
  assert.match(Y.html({ ...same, overflows: { ...same.overflows, now: 1 } }, DOC), /one caused the other/);
});
