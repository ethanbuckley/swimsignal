// At a river water rated poor, a low or moderate E. coli figure carries no band word, no "lower than usual" and no
// colour, and says why not (levels.js, ECOLI_POOR_SAID). The figure and the level are unchanged.
//   node --test tests/site_poor_low_ecoli.test.cjs
process.env.TZ = 'Europe/London';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
const L = require(path.join(SITE, 'levels.js'));
Object.assign(globalThis, L, require(path.join(SITE, 'eatoday.js')));
const M = require(path.join(SITE, 'preview/model.js'));

const DAY = '2027-06-15', NOW = Date.parse('2027-06-15T12:00:00Z');
const spot = (p, { cls = 'poor', usual = 'lower', season = true } = {}) => ({ id: 'a', name: 'River Test at the bridge', kind: 'river',
  source: 'designated', classification: { class: cls, year: 2026 }, location: { mode: 'river' }, upstream_summary: { overflows: 4 },
  assumptions: { max_upstream_km: 60, recent_spill_hours: 48 },
  now: { label: 'low', risk: 0, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 4 },
  days: [{ date: DAY, label: 'low', risk: 0.02, p_ecoli_gt900: p, in_validated_season: season, ecoli_usual: usual, rain_48h_mm: 1 }] });
const row = s => M.ledger(s, DAY, M.prepare({ generated_at: '2027-06-15T11:00:00+00:00', spots: [s] }, NOW), NOW).find(r => r.key === 'ecoli');

test('a low or moderate figure at a water rated poor', () => {
  L.setToday(DAY);
  for (const [p, usual] of [[0.06, 'lower'], [0.2, 'about']]) {
    const s = spot(p, { usual }), r = row(s);
    assert.equal(r.value, `${Math.round(p * 100)}%`);
    assert.equal(r.word, '');
    assert.equal(r.cls, 'lv-ink');
    assert.ok(r.lines.includes(L.ECOLI_POOR_SAID));
    assert.doesNotMatch(r.lines.join(' '), /than usual|about usual|low risk|moderate risk/);
    assert.equal(L.tileLine(s, 'water'), 'The poor rating raises the level to high risk.');
    assert.equal(L.level(s), 'high');
  }
  assert.match(row(spot(0.06, { usual: 'higher' })).lines[0], /That is higher than usual here\./);
});

test('unchanged at a high figure, at other ratings and out of season', () => {
  L.setToday(DAY);
  for (const s of [spot(0.3), spot(0.06, { cls: 'good' }), spot(0.06, { season: false })]) {
    assert.equal(L.poorLowEcoli(s, s.days[0]), false);
    assert.ok(!row(s).lines.includes(L.ECOLI_POOR_SAID));
  }
  assert.equal(row(spot(0.06, { cls: 'good' })).word, 'low');
  assert.match(row(spot(0.06, { cls: 'good' })).lines[0], /lower than usual/);
});
