// A build whose rain data is missing for a spot. Each day of the forecast rests on that rain, so a day without it has no
// level. Until 25 December 2026 the spot's own level then came from right now's spills alone: "Low risk on every day with
// a forecast", with no such day, and the alerts took it as a fall, so the rain's return sent a second alert.
// On its own: node --test tests/site_missing_rain.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const L = require('../src/dipcast/site/levels.js');

const D = ['2026-12-25', '2026-12-26', '2026-12-27', '2026-12-28', '2026-12-29'];
const RISK = { low: 0.05, moderate: 0.3, high: 0.5, 'very high': 0.9 };
// labels: a day's level, or null where its rain is missing.
const spot = (labels, now = 'low', more = {}) => ({ id: 'a', name: 'A', kind: 'river', lat: 51, lon: -1, location: { mode: 'river' },
  upstream_summary: { overflows: 3 }, now: { label: now, risk: RISK[now], monitored_upstream: 3, discharging_upstream: 0 }, contributors: [],
  days: labels.map((l, i) => ({ date: D[i], label: l || 'unknown', risk: l ? RISK[l] : null, data_status: l ? 'ok' : 'rain unavailable',
    rain_missing_share: l ? 0 : 1, in_validated_season: false })), ...more });
L.setToday(D[0]);

test('with no rain data for today, nothing says low', () => {
  for (const days of [[null, null, null, null, null], [null, 'low', 'low', 'low', 'low'], [null, null, 'low', 'low', 'low']]) {
    const s = spot(days);
    assert.equal(L.level(s), 'no forecast', String(days));
    assert.equal(L.headline(s), 'No forecast for today');
    assert.equal(L.dayLevel(s, D[0]), L.level(s), 'the list and the place agree');
  }
});

test('a raised level stands, and a worse later day is still named', () => {
  assert.equal(L.level(spot([null, null, null, null, null], 'moderate')), 'moderate');
  assert.equal(L.level(spot([null, 'high', 'low', 'low', 'low'])), 'high');
  assert.equal(L.level(spot([null, null, null, null, null], 'low', { classification: { class: 'Poor' } })), 'high');
  assert.equal(L.headline(spot([null, 'low', 'low', 'very high', 'low'])), 'No forecast for today · Very high risk on Monday');
});

test('with today\'s rain in, nothing changes', () => {
  assert.equal(L.headline(spot(['low', 'low', 'low', 'low', 'low'])), 'Low risk for the next five days');
  assert.equal(L.headline(spot(['low', 'low', null, 'low', 'low'])), 'Low risk on every day with a forecast');
  assert.equal(L.atLeast(spot(['low', 'low', null, null, null])), false);
  assert.equal(L.atLeast(spot(['low', null, 'low', 'low', 'low'])), true);
});

test('the sites view still shows the days that have a level', () => {
  const Sites = require('../src/dipcast/site/sites.js');
  assert.match(Sites.week(spot([null, 'low', 'high', 'low', 'low'])), /Fri no forecast, Sat low risk, Sun high risk/);
  assert.equal(Sites.week(spot([null, null, null, null, null])), '');
  assert.equal(Sites.words(spot([null, 'low', 'low', 'low', 'low'])).head, 'No forecast for today');
});

test('high, then a build without rain, then high again: one alert, from the forecast file to the Worker', async () => {
  const { runCron } = await import('../push/src/index.js'), { FakeKV, makeVapidEnv } = await import('../push/test/helpers.js');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rain-')), src = path.join(dir, 'spots.json'), out = path.join(dir, 'alerts.json');
  const kv = new FakeKV(), state = v => kv.put('state', JSON.stringify(v));
  await state({ generated_at: `${D[0]}T07:00:00Z`, ranks: { a: 0 } });
  const env = { PUSH: kv, SITE_URL: 'https://example.org/', ...await makeVapidEnv() };
  const build = async (hour, s) => {
    const at = `${D[0]}T${hour}:00:00Z`;
    fs.writeFileSync(src, JSON.stringify({ generated_at: at, spots: [s] }));
    execFileSync(process.execPath, [path.join(__dirname, '../scripts/alerts.js'), src, out, 'https://example.org/']);
    const body = fs.readFileSync(out, 'utf8');
    return (await runCron(env, { now: () => Date.parse(at) + 60e3, fetch: async () => new Response(body), log: () => {} })).risen;
  };
  try {
    const high = spot(['high', 'high', 'low', 'low', 'low']);
    assert.deepEqual(await build('08', high), ['a']);
    await state({ ...await kv.get('state', 'json'), alerted: {}, told: {} });   // as after the 20 quiet hours
    assert.deepEqual(await build('09', spot([null, null, null, null, null])), []);
    assert.deepEqual(await build('10', spot([null, null, null, null, null], 'moderate')), []);
    assert.deepEqual(await build('11', high), [], 'the rain came back; the level never fell');
    assert.deepEqual(await build('12', spot(['low', 'low', 'low', 'low', 'low'])), []);
    assert.deepEqual(await build('13', high), ['a'], 'a real fall and rise still alerts');
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});
