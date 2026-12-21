// The "How reliable is this forecast?" prototype (prototypes/forecast-evidence-2026-12/behind.js).
const test = require('node:test'), assert = require('node:assert');
const B = require('../prototypes/forecast-evidence-2026-12/behind.js');

const AT = '2026-12-21T21:00:00Z', NOW = Date.parse(AT) + 10 * 60000;
const spot = (over = {}) => ({ id: 'a', name: 'A', kind: 'river', source: 'designated', classification: { class: 'poor' },
  query: { issued_at: AT }, upstream_summary: { overflows: 10 }, now: { monitored_upstream: 10, discharging_upstream: 0 },
  days: [0, 1, 2, 3, 4].map(i => ({ date: `2026-12-2${1 + i}`, rain_48h_mm: 1, rain_missing_share: 0, p_ecoli_gt900: 0.1, in_validated_season: false })),
  lab_sample: { taken_at: '2026-09-24T13:00:00Z', ecoli: 380 }, ...over });
const model = (d, ctx = {}) => B.behindModel(d, { generatedAt: AT, now: NOW, ...ctx });
const get = (m, key) => m.rows.find(r => r.key === key);
const words = m => B.behindHTML(m);
const record = r => ({ spots: { a: { 1: { days_checked: 20, days_forecast: 40, first_day: '2026-10-12', last_day: '2026-12-20',
  high_days: 0, other_days: 20, spells: 0, hits: 0, misses: 0, false_alarms: 0, comparable: false, ...r } } } });

test('monitors that are not reporting are counted and named as unknown', () => {
  const m = model(spot({ now: { monitored_upstream: 8, discharging_upstream: 0 } }));
  assert.equal(get(m, 'monitors').status, '8 of 10 reporting');
  assert.ok(get(m, 'monitors').gap);
  assert.ok(m.unknown.some(u => u.startsWith('2 upstream monitors are not reporting')));
});

test('no monitored overflow is a gap, not a clean result', () => {
  assert.ok(get(model(spot({ upstream_summary: { overflows: 0 } })), 'monitors').gap);
});

test('official advice that was not read is never reported as none', () => {
  const r = get(model(spot()), 'official');
  assert.ok(r.gap);
  assert.match(r.status, /has not checked/);
  assert.doesNotMatch(words(model(spot())), /no (official )?(advice|notice|restriction)s? (in force|applies)/i);
});

test('a kept notice shows with the day it was last checked', () => {
  const official = [{ line: 'Environment Agency: advice against bathing', publisher: 'Environment Agency', link: 'https://example.org/a', checked: '2026-10-26', state: 'stale', restricts: true }];
  assert.match(get(model(spot({ official })), 'official').status, /Not re-checked since 26 Oct 2026/);
});

test('missing rain and a missing sample keep their rows', () => {
  const d = spot({ lab_sample: undefined });
  d.days[0].rain_missing_share = 0.3; d.days[3].rain_48h_mm = null;
  const m = model(d);
  assert.match(get(m, 'rain').status, /Missing for 1 day of 5/);
  assert.ok(get(m, 'rain').gap && get(m, 'sample').gap);
});

test('an old page says when its counts were read', () => {
  assert.match(model(spot(), { now: NOW + 9 * 36e5 }).warning, /made 9 h/);
});

test('a failed forecast gives no rain or monitor rows and says the risk is not known', () => {
  const m = model(spot({ error: 'x', days: [] }));
  assert.equal(get(m, 'rain'), undefined);
  assert.deepEqual(m.unknown, ['The sewage spill risk here today is not known.']);
});

test('missed days and false alarms are given only with 10 High days and 10 others', () => {
  assert.equal(B.trackRecord(spot(), record({ high_days: 9, other_days: 11, hits: 3, misses: 6 })).state, 'too_few');
  assert.doesNotMatch(B.trackRecord(spot(), record({ high_days: 9, other_days: 11, hits: 3, misses: 6 })).say.join(' '), /Warned:|Missed:/);
  const full = B.trackRecord(spot(), record({ high_days: 11, other_days: 19, hits: 2, misses: 9, false_alarms: 1 }));
  assert.equal(full.state, 'counts');
  assert.match(full.say.join(' '), /Warned: 2\. Missed: 9\. It forecast High risk 3 times, and 1 of those was a false alarm\./);
  assert.match(full.say.join(' '), /not against water samples/);
});

test('the sample size is always said, and comparisons from development are never', () => {
  const full = record({ high_days: 12, other_days: 12, hits: 6, misses: 6, comparable: true, against_long_run: { verdict: 'closer' } });
  assert.match(B.trackRecord(spot(), record({})).say.join(' '), /We could check 20 of 40 forecasts/);
  assert.doesNotMatch(words(model(spot(), { record: full })), /closer|average|clearly better/);
  assert.equal(B.trackRecord(spot({ id: 'b' }), record({})).state, 'none');
  assert.equal(B.trackRecord(spot(), null).state, 'unavailable');
});

test('no overall score or percentage of confidence', () => {
  assert.doesNotMatch(words(model(spot(), { record: record({}) })), /confidence|accura|\bsafe\b|score/i);
});

test('an official-only place says there is no forecast, and that the last read failed', () => {
  const m = B.officialOnlyModel({ name: 'W', profile: 'https://example.org/w' }, { now: NOW, fetchedAt: '2026-12-04T19:52:00Z', state: 'cached' });
  assert.match(get(m, 'forecast').status, /does not forecast/);
  assert.match(m.warning, /failed/);
  assert.equal(m.record, null);
});

test('names from data are escaped', () => {
  const d = spot({ river_state: { level_m: 1, station: '<img>', observed_at: AT } });
  assert.doesNotMatch(words(model(d)), /<img>/);
});
