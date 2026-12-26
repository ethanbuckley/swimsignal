// The limits in the level rules, each tried on both sides: how old an algae check or a lab sample may be, how much of
// the water upstream must be watched for "low right now" to stand, when a forecast is called old, and that the page's
// data is aged and moved to the reader's day as it is read. On 25 December 2026 each of these could be changed by one
// step without any test failing.
// On its own: node --test tests/site_rule_limits.test.cjs
process.env.TZ = 'Europe/London';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const L = require('../src/dipcast/site/levels.js');
Object.assign(globalThis, Object.fromEntries(Object.entries(L).filter(([k]) => !(k in globalThis))));   // the page's scripts share levels.js's names
const M = require('../src/dipcast/site/preview/model.js');

const HOUR = 3600e3, BUILT = '2026-08-20T06:00:00+01:00', T = Date.parse(BUILT);
const DAYS = ['2026-08-20', '2026-08-21', '2026-08-22', '2026-08-23', '2026-08-24'];
const spot = (more = {}) => ({ id: 'a', name: 'A', kind: 'river', location: { mode: 'river' }, upstream_summary: { overflows: 10 },
  now: { risk: 0.01, label: 'low', discharging_upstream: 0, monitored_upstream: 10, monitored_weight: 1, upstream_weight: 1 },
  days: DAYS.map(date => ({ date, label: 'low', risk: 0.01 })), ...more });

test('an algae check and a lab sample count for 14 days, and not on the 15th', () => {
  L.setToday(DAYS[0]);
  const algae = date => L.level(spot({ algae: { level: 3, date } }));
  assert.equal(algae('2026-08-06'), 'high'); assert.equal(algae('2026-08-05'), 'low');
  const sample = date => L.level(spot({ lab_sample: { ecoli: 3800, taken_at: date } }));
  assert.equal(sample('2026-08-06'), 'moderate'); assert.equal(sample('2026-08-05'), 'low');
});

test('low right now stands when half the weight upstream is watched, and not under half', () => {
  L.setToday(DAYS[0]);
  const at = share => L.nowUnknown(spot({ now: { ...spot().now, monitored_weight: share } }));
  assert.equal(at(0.5), false); assert.equal(at(0.49), true); assert.equal(at(0.45), true);
});

test('why right now is not known: none reports, or the ones that matter do not', () => {
  const why = (n, w) => L.nowUnknownWhy(spot({ now: { ...spot().now, monitored_upstream: n, monitored_weight: w } }));
  assert.match(why(0, 0), /^no overflow upstream reports live/); assert.match(why(2, 0.1), /^the overflows that matter most/);
});

test('a forecast is old after eight hours', () => {
  assert.equal(M.issuedWords({ generated_at: BUILT }, T + 8 * HOUR).stale, false);
  assert.equal(M.issuedWords({ generated_at: BUILT }, T + 8 * HOUR + 60e3).stale, true);
});

test('the data is aged and moved to the reader\'s day as it is read, the whole file or one place', () => {
  const quiet = () => spot({ now: { ...spot().now, quiet_by_feed: [{ company: 'X', overflows: 9, updated_at: BUILT, weight: 0.8 }] } });
  const now = T + 20 * HOUR, seen = s => {   // 02:00 the next day, the feed's reading 20 hours old
    assert.equal(s.now.monitored_upstream, 1); assert.equal(s.now.stale_upstream, 9);
    assert.ok(Math.abs(s.now.monitored_weight - 0.2) < 1e-9);
    assert.equal(s.days[0].date, DAYS[1]); };
  const data = { generated_at: BUILT, spots: [quiet()] };
  M.prepare(data, now); seen(data.spots[0]);
  const one = quiet(); M.prepareOne(one, { generated_at: BUILT }, now); seen(one);
});

test('a measured water temperature is shown for 24 hours', () => {
  L.setToday(DAYS[0]);
  const s = spot({ water_temp: { temp_c: 17.2, observed_at: BUILT, where: 'here' } });
  assert.match(M.waterTemp(s, DAYS[0], T + 23.9 * HOUR).value, /^17\.2/);
  assert.doesNotMatch(String((M.waterTemp(s, DAYS[0], T + 24.1 * HOUR) || {}).value), /17\.2/);
});

test('each compass point is the right one', () => {
  const at = (lat, lon) => M.compass({ lat: 54, lon: -2 }, { lat: 54 + lat, lon: -2 + lon });
  assert.deepEqual([at(.1, 0), at(.1, .17), at(0, .1), at(-.1, .17), at(-.1, 0), at(-.1, -.17), at(0, -.1), at(.1, -.17)],
    ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west']);
});

test('the weekly note\'s best day is after today, even when today is the lowest', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'best-')), src = path.join(dir, 'spots.json'), out = path.join(dir, 'alerts.json');
  const s = spot(), labels = ['low', 'high', 'moderate', 'high', 'high'];
  s.days.forEach((d, i) => { d.label = labels[i]; d.risk = { low: 0.01, moderate: 0.2, high: 0.5 }[labels[i]]; });
  try {
    fs.writeFileSync(src, JSON.stringify({ generated_at: BUILT, spots: [s] }));
    execFileSync(process.execPath, [path.join(__dirname, '../scripts/alerts.js'), src, out, 'https://example.org/']);
    const { best } = JSON.parse(fs.readFileSync(out, 'utf8')).spots.a;
    assert.equal(best.date, DAYS[2]); assert.equal(best.level, 'moderate');
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});
