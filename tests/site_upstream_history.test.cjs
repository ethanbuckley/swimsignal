// The upstream explorer and "How today compares" (prototypes/upstream-history-2026-12, docs/UPSTREAM-HISTORY-2026-12.md).
// On its own: node --test tests/site_upstream_history.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { join } = require('node:path');

const DIR = join(__dirname, '../prototypes/upstream-history-2026-12');
const U = require(join(DIR, 'upstream.js')), T = require(join(DIR, 'history.js'));
const read = f => JSON.parse(fs.readFileSync(join(DIR, 'data', f), 'utf8'));
const files = k => fs.readdirSync(join(DIR, 'data')).filter(f => f.endsWith(`.${k}.json`));
const ov = o => ({ id: 'x', name: 'X', company: 'C', km: 2, xy: [0, 0], spills: [], offline: [], feed: true, ...o });
const doc = o => ({ kind: 'latest', window: { from: '2026-12-19T21:00Z', to: '2026-12-21T21:00Z', hours: 48 }, place: { kind: 'river', name: 'P' }, reach_km: 60, gauges: [], rain: [], overflows: [], ...o });

test('an overflow with no usable report is never said to be quiet', () => {
  assert.equal(U.upState(ov({ feed: false }), 100), 'none');
  assert.equal(U.upState(ov({ offline: [[0, 200]] }), 100), 'off');
  assert.equal(U.upState(ov({ offline: [[0, 200]] }), 201), 'quiet');
  assert.equal(U.upSaid(ov({ feed: false }), doc({})), 'no live record');
});
test('between the last report of a spill and its end the state is not known', () => {
  const o = ov({ spills: [{ a: 10, b: 60, maybe: 200 }] });
  assert.deepEqual([5, 30, 61, 199, 200].map(t => U.upState(o, t)), ['quiet', 'on', 'maybe', 'maybe', 'quiet']);
  assert.equal(U.upState(ov({ spills: [{ a: 10, b: 60, open: true }] }), 2800), 'maybe');
  assert.match(U.upSaid(o, doc({})), /at least 50 min/);
});
test('overflows with no record are kept out of the count and said beside it', () => {
  const d = doc({ overflows: [ov({ spills: [{ a: 1, b: 2 }] }), ov(), ov({ feed: false }), ov({ offline: [[0, 1000], [1000, 2880]] }), ov({ spills: [{ a: 0, b: 0, maybe: 30, before: true }] })] });
  assert.deepEqual(U.upCounts(d), { all: 5, spilled: 1, unsure: 1, blind: 2, partly: 0, known: 3 });
  const w = U.upWords(d).find(x => x.k === 'Storm overflows');
  assert.equal(w.b, '1 of 3 reported a spill');
  assert.match(w.s, /2 more sent no usable record/);
  assert.equal(U.upWords(doc({ overflows: [ov({ feed: false })] }))[2].b, 'No usable record');
});
test('offline stretches that overlap are counted once', () => assert.equal(U.upCovered([[0, 100], [50, 150], [200, 210]]), 160));

const g = o => ({ id: 'g', name: 'G', river: 'R', own: true, here: false, km: 3, xy: [0, 0], low: 0.2, high: 0.8, mm: Array(193).fill(500), ...o });
test('a missing level has no shade and breaks the line', () => {
  const mm = Array(193).fill(500); mm[4] = null;
  assert.equal(U.upShade(g({ mm }), 60), null);
  assert.equal(U.upShade(g({ mm }), 45), 2);
  assert.equal(U.upShade(g({ low: null, high: null }), 45), null);
  assert.deepEqual([100, 200, 801].map(v => U.upShade(g({ mm: [v] }), 0)), [0, 1, 4]);
  assert.equal((U.upLevelStrip(g({ mm }), 2880, 100).match(/class="uh-line"/g) || []).length, 2);
  assert.match(U.upLevelStrip(g({ mm: Array(193).fill(null) }), 2880, 100), /uh-gap/);
});
test('rain counts only whole hours that have ended, and a gauge marked low is left out', () => {
  const r = { id: 'r', low: false, mm: [1, null, ...Array(46).fill(0)] };
  assert.equal(U.upRain(r, 45), undefined);
  assert.equal(U.upRain(r, 60), 1);
  assert.equal(U.upRain(r, 125), null);
  const d = doc({ rain: [{ ...r, mm: Array(48).fill(1) }, { ...r, low: true, mm: Array(48).fill(0) }] });
  assert.equal(U.upRainHours(d)[0].mm, 1);
  assert.equal(U.upWords(d)[0].b, '48 mm');
  assert.match(U.upWords(d)[0].s, /may be blocked/);
});
test('the summary speaks of the place\'s own gauge first, then its river\'s nearest', () => {
  const a = g({ id: 'a', km: 1, own: false }), b = g({ id: 'b', km: 9 }), c = g({ id: 'c', km: null, here: true });
  assert.equal(U.upLead(doc({ gauges: [a, b, c] })).id, 'c');
  assert.equal(U.upLead(doc({ gauges: [a, b] })).id, 'b');
  assert.equal(U.upLead(doc({ gauges: [a, g({ id: 'd', mm: [null] })] })).id, 'a');
  assert.deepEqual(U.upOrder(doc({ gauges: [a, c, b] })).map(x => x.id), ['b', 'a', 'c']);
});
test('a past window says Replay and an earlier hour says it is looking back', () => {
  assert.equal(U.upClock(doc({ kind: 'replay' }), 2880).tag, 'Replay');
  assert.deepEqual([U.upClock(doc({}), 2880).tag, U.upClock(doc({}), 60).tag], ['Latest', 'Looking back']);
  assert.match(U.upClock(doc({}), 60).when, /Sat 19 Dec, 22:00/);
});

const cells = (years, f) => Object.fromEntries(years.map(y => [y, Array.from({ length: 12 }, (_, i) => f(y, i))]));
const measure = c => ({ key: 'level', unit: 'm', dp: 2, most: 'highest', least: 'lowest', cells: c });
test('months are ranked only from five years, and the years are named', () => {
  const few = measure(cells([2024, 2025], (y, i) => ({ v: i, n: 30 })));
  assert.equal(T.tnSeasonSaid(few, T.tnSeason(few, 2026)), 'Only 2 years of records (2024, 2025), so the months are not ranked.');
  const m = measure(cells([2020, 2021, 2022, 2023, 2024], (y, i) => (i === 11 && y < 2023 ? null : { v: i, n: 30 })));
  const said = T.tnSeasonSaid(m, T.tnSeason(m, 2026));
  assert.match(said, /Highest: November, 10\.00 m/);
  assert.match(said, /1 month has fewer and is not ranked, 2020 to 2024/);
});
test('steps run from less to more and hold a single value', () => {
  const s = T.tnStep(measure({ 2020: [{ v: 0 }, { v: 5 }, { v: 10 }] }));
  assert.deepEqual([0, 5, 10].map(s), [0, 2, 4]);
  assert.equal(T.tnStep(measure({ 2020: [{ v: 3 }] }))(3), 2);
});
test('the forecast record adds up', () => {
  for (const f of files('history')) {
    const r = read(f).record; if (!r) continue;
    const got = T.tnRecord(r);
    assert.equal(got.rows[0][1], r.hits + r.misses);
    assert.equal(got.rows[1][1], r.hits + r.false_alarms);
    assert.ok(r.hits + r.misses + r.false_alarms <= r.forecasts);
  }
});

// Every saved place, every hour: no undefined, no NaN, and none of the words the page must not say.
const BANNED = /\bsafe\b|\bunsafe\b|\bclean\b|all clear|arriv(e|es|ing) (at|in|by)|undefined|NaN|\bnull\b/i;
test('no saved place is described with a word the evidence does not allow', () => {
  for (const f of [...files('latest'), ...files('replay')]) {
    const d = read(f), said = U.upWords(d).flatMap(w => [w.k, w.b, w.s]).concat(d.overflows.map(o => U.upSaid(o, d)));
    for (let t = 0; t <= 2880; t += 60) said.push(U.upClock(d, t).when, ...d.overflows.map(o => U.upState(o, t)));
    said.forEach(s => assert.doesNotMatch(String(s), BANNED, `${f}: ${s}`));
  }
  for (const f of files('history')) {
    const d = read(f), said = [...T.tnToday(d).flatMap(x => [x.v, x.b, x.s]), ...T.tnAfter(d).map(x => x.s), ...T.tnMeasures(d).map(m => T.tnSeasonSaid(m, T.tnSeason(m, 2026))), ...Object.values(d.missing)];
    said.forEach(s => assert.doesNotMatch(String(s), BANNED, `${f}: ${s}`));
  }
});
test('the two scripts say the same limits the document does', () => {
  const src = fs.readFileSync(join(DIR, 'upstream.js'), 'utf8');
  assert.match(src, /does not say when it reaches this place, or whether it does/);
  assert.match(src, /no arrival times/);
  assert.match(fs.readFileSync(join(DIR, 'history.js'), 'utf8'), /A missing record is not a good sign or a bad one/);
});
