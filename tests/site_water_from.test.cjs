// "Where your water comes from": what the page reads off a storm's record (src/dipcast/site/water-from/water.js).
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const W = require('../src/dipcast/site/water-from/water.js');

const o = (x) => ({ spills: [], offline: [], feed: true, ...x });

test('an overflow is spilling, quiet or cannot be read, never assumed quiet', () => {
  assert.strictEqual(W.stateAt(o({ spills: [{ a: 60, b: 120 }] }), 1), 'on');
  assert.strictEqual(W.stateAt(o({ spills: [{ a: 60, b: 120 }] }), 3), 'quiet');
  assert.strictEqual(W.stateAt(o({ spills: [{ a: 60, b: 120, maybe: 300 }] }), 3), 'blind');
  assert.strictEqual(W.stateAt(o({ spills: [{ a: 60, b: 120, open: true }] }), 30), 'blind');
  assert.strictEqual(W.stateAt(o({ offline: [[0, 600]] }), 2), 'blind');
  assert.strictEqual(W.stateAt(o({ feed: false }), 2), 'blind');
});

test('counts leave out overflows with no usable record for the whole window', () => {
  const doc = { storm: { hours: 10 }, overflows: [o({ spills: [{ a: 0, b: 5 }] }), o({}), o({ feed: false }), o({ offline: [[0, 600]] })] };
  assert.deepStrictEqual(W.counts(doc), { all: 4, known: 2, spilled: 1 });
});

test('rain is the mean of the gauges that sent the hour, and null with none', () => {
  const doc = { storm: { rain: [{ mm: [2, null], total: 2 }, { mm: [4, null], total: 4 }] } };
  assert.strictEqual(W.rainAt(doc, 1), 3);
  assert.strictEqual(W.rainAt(doc, 2), null);
  assert.strictEqual(W.meanRain(doc), 3);
});

test('the Ilkley file holds what the page needs, and the page writes no arrival words', () => {
  const d = JSON.parse(fs.readFileSync(path.join(__dirname, '../data/research/water_from/bw-uke4100-08901.v1.json')));
  assert.ok(d.area_km2 > 400 && d.area_km2 < 500);   // NRFA's area for the gauge at Ilkley is 443 km2
  assert.strictEqual(d.storm.gauges.filter(g => g.own).length, 1);
  for (const g of d.storm.gauges) assert.strictEqual(g.m.length, d.storm.hours + 1);
  for (const r of d.storm.rain) assert.strictEqual(r.mm.length, d.storm.hours);
  const words = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/water-from/water.js'), 'utf8').replace(/^\s*\/\/.*$/gm, '');
  assert.doesNotMatch(words, /arrives? (at|in)\b|will reach|reaches? (you|here) (in|at|by)|plume/i);
});

test('the marker takes the spot name, and a live state says when it was read', () => {
  assert.strictEqual(W.shortName('Wharfe at Cromwheel, Ilkley'), 'Cromwheel, Ilkley');
  assert.strictEqual(W.shortName('Frensham Great Pond'), 'Frensham Great Pond');
  const read = Date.parse('2026-12-31T13:46:00Z');
  assert.strictEqual(W.asOf(read, read + 36e5), 'Now');
  assert.strictEqual(W.asOf(read, read + 5 * 36e5), 'Thu 31 Dec, 13:46');
});
