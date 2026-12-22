// SwimSignal Earth, a prototype (docs/SWIMSIGNAL-EARTH-2026-12.md): the rules in model.js, against small made-up regions and
// against the three committed ones. Run: node --test tests/site_earth_model.test.cjs
'use strict';
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const DIR = path.join(__dirname, '..', 'prototypes', 'swimsignal-earth-2026-12'), M = require(path.join(DIR, 'model.js'));
const load = id => JSON.parse(fs.readFileSync(path.join(DIR, 'data', `${id}.json`), 'utf8')), REGIONS = ['lakes', 'wharfe', 'avon'];
const doc = { now: '2026-12-22T11:00Z', polled: '2026-12-22T10:01Z', past: 48, ahead: 120, replay: { from: '2026-12-14T21:00Z' }, places: [], rain: [], gauges: [], temps: [] };
const minutes = iso => (M.ms(iso) - M.ms('2026-12-20T11:00Z')) / 6e4;

test('a missing gauge reading is missing, except the latest one at the opening hour, which carries its own time', () => {
  const m = Array(49).fill(1); m[10] = null; m[48] = null; const g = { id: 'a', read: true, low: 0, high: 2, m, r: [], last: ['2026-12-22T09:00Z', 1.5] };
  assert.equal(M.level(g, doc, 'now', 10).kind, 'none');
  assert.deepEqual(M.level(g, doc, 'now', 48), { kind: 'measured', m: 1.5, x: .75, at: M.ms('2026-12-22T09:00Z') });
  assert.equal(M.level({ ...g, last: ['2026-12-22T04:00Z', 1.5] }, doc, 'now', 48).kind, 'none', 'seven hours old is not the latest');
  assert.equal(M.level(g, doc, 'now', 60).kind, 'none', 'no reading is carried into the future');
  assert.equal(M.level({ ...g, read: false }, doc, 'now', 20).kind, 'none');
});
test('rain is the hour that has ended, and a gauge never forecasts', () => {
  const g = { read: true, mm: Array(48).fill(0), r: [] }; g.mm[4] = 2.4; g.mm[5] = null;
  assert.equal(M.rainAt(g, doc, 'now', 5).mm, 2.4); assert.equal(M.rainAt(g, doc, 'now', 6).kind, 'none'); assert.equal(M.rainAt(g, doc, 'now', 0).kind, 'none'); assert.equal(M.rainAt(g, doc, 'now', 49).kind, 'none');
});
test('an overflow: on only while reported, unsure when the end is unsure, and nothing after the last reading', () => {
  const o = { feed: true, ev: [{ a: 600, b: 900, maybe: 1100 }], off: [[1500, 1800]] };
  const s = i => M.spill(o, doc, 'now', i);
  assert.deepEqual([5, 12, 16, 20, 27, 40].map(s), ['quiet', 'on', 'maybe', 'recent', 'off', 'recent']);
  assert.equal(s(48), 'recent', 'the opening hour shows the last reading, 59 minutes before'); assert.equal(s(49), 'late');
  assert.equal(M.spill({ feed: false }, doc, 'now', 20), 'none', 'no feed is no record, never quiet');
  const open = { feed: true, ev: [{ a: minutes('2026-12-22T08:00Z'), b: minutes('2026-12-22T10:01Z'), open: true }] };
  assert.equal(M.spill(open, doc, 'now', 60), 'late', 'an open spill is not carried forward');
});
test('a gauge moved by a tide is never picked as the sharpest rise', () => {
  const tide = Array.from({ length: 49 }, (_, i) => 1 + Math.sin(i / 2)), storm = Array.from({ length: 49 }, (_, i) => i < 20 ? .2 : i < 26 ? .2 + (i - 20) * .2 : 1.4 - (i - 26) * .03);
  assert.ok(M.turns({ low: 0, high: 2, m: tide }) >= 4); assert.ok(M.turns({ low: 0, high: 2, m: storm }) < 4);
});
for (const id of REGIONS) {
  const d = load(id), f = M.field(d.field), n = M.span(d, 'now').n;
  test(`${id}: every layer at every hour has a kind and a sentence, and says nothing of arrival`, () => {
    for (const mode of ['now', 'replay']) for (let i = 0; i <= M.span(d, mode).n; i += 3) for (const l of [...M.LAYERS, ...M.TRIALS]) {
      const x = M.layerAt(l.id, d, mode, i, d.places.find(p => p.id === d.opens_on)); assert.ok(x.kind in M.KINDS, l.id); assert.ok(x.said.length > 10); assert.doesNotMatch(x.said, /undefined|NaN|arriv|will reach|safe|clean/i); }
  });
  test(`${id}: no forecast in the past or the replay, and no measurement in the future`, () => {
    const ahead = ['predicted'], back = ['measured', 'reported'], at = (l, m, i) => M.layerAt(l, d, m, i, null).kind;
    for (const l of M.LAYERS) { for (let i = 0; i < 24; i++) assert.ok(!ahead.includes(at(l.id, 'now', i)), `${l.id} ${i}`); for (let i = 50; i <= n; i++) assert.ok(!back.includes(at(l.id, 'now', i)), `${l.id} ${i}`); for (let i = 0; i <= 48; i++) assert.ok(!ahead.includes(at(l.id, 'replay', i)), `${l.id} replay ${i}`); }
  });
  test(`${id}: the file is whole`, () => {
    assert.ok(d.places.some(p => p.id === d.opens_on)); const ids = new Set(d.overflows.map(o => o.id)); assert.equal(ids.size, d.overflows.length);
    for (const g of d.gauges) if (g.read) { assert.equal(g.m.length, 49); assert.equal(g.r.length, 49); if (g.last) assert.ok(M.ms(g.last[0]) <= M.ms(d.now)); }
    for (const r of d.rain) if (r.read) { assert.equal(r.mm.length, 48); assert.equal(r.r.length, 48); }
    assert.equal(f.hours, 121); for (const h of [0, 60, 120]) assert.ok(f.get('air', h, d.places[0].lat, d.places[0].lon) > -20); assert.equal(f.get('u', 0, 10, 10), null);
    for (const p of d.places) { assert.equal(p.days.length, 5); assert.ok(M.weather(p, d, 0)); assert.equal(M.weather(p, d, -1), null); }
    const strip = M.rainStrip(d, f, 'now'); assert.equal(strip[60].kind, 'predicted'); assert.ok(strip.slice(1, 40).every(x => !x || x.kind === 'measured'));
  });
  test(`${id}: the things worth a look point at an hour where their own layer has something`, () => {
    for (const l of M.lookouts(d, f, [['Somewhere', d.box[0], d.box[1]]])) { assert.doesNotMatch(l.head + l.say, /undefined|NaN|safe|clean/i); assert.notEqual(M.layerAt(l.layers[0], d, 'now', Math.min(n, l.i + (l.play || 0)), null).kind, 'none', l.id); }
    assert.match(M.stormSaid(d).say, /overflows reported a spill/);
  });
}
test('the trial model is in the Wharfe replay only, and only after it was issued', () => {
  const d = load('wharfe'), first = d.replay.trial.first; assert.equal(M.layerAt('riverModel', d, 'replay', first - 1).kind, 'none'); assert.equal(M.layerAt('riverModel', d, 'replay', first).word, 'Trial');
  assert.equal(load('lakes').replay.trial ?? null, null); assert.ok(!M.LAYERS.some(l => l.id === 'riverModel'), 'it is not among the layers everyone sees');
});
test('the three groups hold every layer once, and a storm replay opens on rain, rivers and spills', () => {
  assert.deepEqual(M.GROUPS.flatMap(g => g[1]).sort(), M.LAYERS.map(l => l.id).sort()); assert.deepEqual([...M.STORM].sort(), ['levels', 'rain', 'spills']);
});
for (const id of REGIONS) test(`${id}: every stop of a story shows something, in time order, and claims no cause or arrival`, () => {
  const d = load(id), all = M.stories(d, M.field(d.field), [['Somewhere', d.box[0], d.box[1]]]); assert.deepEqual(all.map(s => s.id), ['storm', 'upstream', 'next']);
  for (const s of all) { assert.ok(s.stops.length >= 2); s.stops.forEach((x, k) => { assert.ok(k === 0 || x.i >= s.stops[k - 1].i, `${s.id} runs forward`); assert.ok(x.i >= 0 && x.i <= M.span(d, x.mode).n);
    assert.doesNotMatch(x.head + x.say, /undefined|NaN|because|caused|arriv|safe|clean/i); const p = x.sel && x.sel[0] === 'place' ? d.places.find(q => q.id === x.sel[1]) : null; for (const l of x.layers) assert.notEqual(M.layerAt(l, d, x.mode, x.i, p).kind, 'none', `${s.id} ${k} ${l}`); }); }
});
test('the reading says its age, and that part of its forecast has passed', () => {
  const d = { now: '2026-12-22T11:00Z', ahead: 120 }, t = h => Date.parse(d.now) + h * M.HOUR;
  assert.equal(M.age(d, t(.5)).said, 'under an hour old'); assert.equal(M.age(d, t(1)).said, '1 hour old'); assert.equal(M.age(d, t(47.9)).said, '47 hours old'); assert.equal(M.age(d, t(49)).said, '2 days old');
  assert.equal(M.age(d, t(5.9)).old, false); assert.equal(M.age(d, t(6)).old, true); assert.equal(M.age(d, t(119)).passed, false); assert.equal(M.age(d, t(120)).passed, true);
  assert.deepEqual(M.age(d, t(-3)), { hours: null, old: false, passed: false, said: '' });   // the reader's clock is wrong
});
