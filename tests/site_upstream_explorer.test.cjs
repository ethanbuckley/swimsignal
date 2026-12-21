// The upstream explorer (src/dipcast/site/upstream-explorer/explorer.js; docs/UPSTREAM-EXPLORER-2026-12.md).
const test = require('node:test'), assert = require('node:assert'), fs = require('node:fs'), path = require('node:path');
const DIR = path.join(__dirname, '../src/dipcast/site/upstream-explorer'), DATA = path.join(__dirname, '../prototypes/upstream-history-2026-12/data');
const X = require(path.join(DIR, 'explorer.js')), JS = fs.readFileSync(path.join(DIR, 'explorer.js'), 'utf8');
const N = 193, flat = v => Array(N).fill(v), gauge = (id, mm, o = {}) => ({ id, name: id, river: 'R', own: true, here: false, km: 5, xy: [1, 1], low: .5, high: 1.5, mm, ...o });
const ov = (id, spills, o = {}) => ({ id, name: id, company: 'C', km: 3, xy: [1, 1], spills, offline: [], feed: true, ...o });
const doc = (o = {}) => ({ kind: 'latest', window: { from: '2026-12-19T21:00Z', hours: 48 }, place: { name: 'P', kind: 'river' }, reach_km: 60, gauges: [], rain: [], overflows: [], polls: {}, map: { lines: [], w: 10, h: 10, per_km: 1, place: [1, 1] }, sources: [], left_out: {}, ...o });
const hump = flat(600).map((v, i) => v + Math.max(0, 300 - Math.abs(i - 90) * 10));

test('a peak needs a rise of 5 cm, and one still rising at the end is not called the highest', () => {
  assert.deepEqual(X.exPeak(gauge('a', hump)), { t: 1350, mm: 900, rise: 300, open: false });
  assert.equal(X.exPeak(gauge('a', flat(600).map((v, i) => v + i % 4 * 10))), null);
  const up = gauge('Top', flat(600).map((v, i) => v + i)); assert.equal(X.exPeak(up).open, true);
  assert.match(X.exEvents(doc({ gauges: [up] }))[0].b, /^Still rising at Top$/);
});
test('events run in time order, and an end nobody reported is said so', () => {
  const e = X.exEvents(doc({ gauges: [gauge('G', hump)], overflows: [ov('A', [{ a: 300, b: 400 }]), ov('B', [{ a: 1500, b: 1600, maybe: 1900 }]), ov('C', [{ a: 2000, b: 2880 }])] }));
  assert.deepEqual(e.map(q => [q.t, q.kind]), [[300, 'spill'], [1350, 'level'], [1500, 'spill'], [2000, 'spill']]);
  assert.match(e[0].s, /ended by 03:40/); assert.match(e[2].s, /end not known/); assert.match(e[3].s, /still reported at the end/);
});
test('spills already on as the window began are one line, and one that may have ended before it is not listed', () => {
  const on = ['A', 'B', 'C'].map(n => ov(n, [{ a: 0, b: 60, before: true }])), gone = ov('D', [{ a: 0, b: 0, before: true, maybe: 500 }]);
  const e = X.exEvents(doc({ overflows: [...on, gone] })); assert.equal(e.length, 1); assert.match(e[0].b, /^3 overflows$/);
});
test('missing readings are said as missing, never as none', () => {
  const d = doc({ gauges: [gauge('G', [...flat(600).slice(0, 100), ...Array(93).fill(null)])], rain: [{ id: 'r', name: 'r', xy: [1, 1], mm: [0, null, ...Array(46).fill(0)] }], overflows: [ov('A', []), ov('B', [], { feed: false }), ov('C', [], { offline: [[0, 2880]] })] });
  const at = t => Object.fromEntries(X.exNow(d, t).map(q => [q.key, q]));
  assert.equal(at(60).rain.v, 'None'); assert.equal(at(120).rain.v, 'No reading'); assert.equal(at(30).rain.v, 'First hour not over');
  assert.equal(at(2880).level.v, 'No reading'); assert.equal(at(600).spill.v, '0 of 1'); assert.match(at(600).spill.s, /2 monitors with no record/);
  assert.equal(X.exNow(doc({ overflows: [ov('B', [], { feed: false })] }), 0)[2].v, 'No usable record');
});
test('a trend needs both readings', () => {
  const g = gauge('G', hump); assert.equal(X.exTrend(g, 60), null); assert.equal(X.exTrend(g, 1350).word, 'rising'); assert.equal(X.exTrend(g, 1560).word, 'falling');
  const h = hump.slice(); h[78] = null; assert.equal(X.exTrend(gauge('G', h), 1350), null);
});
test('a gauge with no usual range is not shaded', () => { assert.equal(X.exLift(gauge('G', hump, { low: null }), 0), null); assert.ok(Math.abs(X.exLift(gauge('G', hump), 0) - .1) < 1e-9); });
test('the spill count at the foot of the timeline counts only spills reported at that time', () => {
  const c = X.exSpilling(doc({ overflows: [ov('A', [{ a: 0, b: 60 }]), ov('B', [{ a: 30, b: 90, maybe: 400 }])] })); assert.deepEqual(c.slice(0, 8), [1, 1, 2, 2, 2, 1, 1, 0]); assert.equal(c.length, 193);
});
test('the four saved places read whole, in both windows', () => {
  const { places } = JSON.parse(fs.readFileSync(path.join(DATA, 'index.json')));
  for (const p of places.filter(q => q.files.includes('latest'))) for (const k of ['latest', 'replay']) {
    const d = JSON.parse(fs.readFileSync(path.join(DATA, `${p.id}.${k}.json`))), e = X.exEvents(d);
    assert.ok(e.every((q, i) => q.t >= 0 && q.t <= 2880 && (!i || q.t >= e[i - 1].t)), p.id); assert.equal(X.exNow(d, 2880).length, 3); assert.ok(X.exCover(d).level > .5, p.id);
  }
});
test('it gives no arrival time and no verdict, and its limits are in view and not folded', () => {
  const said = JS.replace(/^\s*\/\/.*$/gm, '');
  assert.match(said, /does not say when it reaches/); assert.match(said, /not a forecast or advice on swimming/); assert.match(said, /nothing here is given an arrival time/);
  assert.doesNotMatch(said, /\b(safe|clean|plume|bacteria|will reach|hours away|travel time)\b/i); assert.doesNotMatch(said, /—/);
  assert.ok(said.indexOf('ux-limit') < said.indexOf('as a list</summary>'));
});
