// A spill whose monitor went offline before its feed gave an end (transport.lost_spill): the pages say so, and a tap on
// the map counts it as the build does.
const test = require('node:test'), assert = require('node:assert/strict');
const L = require('../src/dipcast/site/levels.js');
Object.assign(globalThis, L, require('../src/dipcast/site/eatoday.js'));
const P = require('../src/dipcast/site/preview/model.js'), A = require('../src/dipcast/site/anypoint.js');
const fx = require('./fixtures/anypoint_spot.json');

const now = Date.parse('2026-12-25T22:40:00Z');
const c = { site_id: 'UUP00769', site_name: 'Galloper Pool PS', company: 'United Utilities', status: -1, has_live: true, data_state: 'offline',
  latest_event_end: null, no_end_since: '2026-12-25T00:26:52+00:00' };

test('the map line says it went offline during a spill', () => {
  assert.equal(P.mapLine(c, now), 'Monitor offline. It went offline during a spill that began 00:26 GMT on 25 Dec.');
  assert.equal(P.statusLine(c, now), P.mapLine(c, now));
  assert.equal(P.mapLine({ ...c, status: 0, data_state: 'live', feed_updated_at: '2026-12-25T22:30:00Z' }, now),
    'Not discharging. No end was given for the spill that began 00:26 GMT on 25 Dec.');
});
test('an end from an earlier spill is not given as this one\'s', () => {
  assert.doesNotMatch(P.mapLine({ ...c, latest_event_end: '2026-10-24T18:19:04+00:00' }, now), /ended/);
});
test('nothing is said for one still running, or without the field', () => {
  assert.doesNotMatch(P.mapLine({ ...c, status: 1, data_state: 'live', feed_updated_at: '2026-12-25T22:30:00Z' }, now), /No end|offline/);
  assert.equal(P.mapLine({ ...c, no_end_since: undefined }, now), 'Monitor offline.');
});
test('the count beside the level', () => {
  assert.equal(L.lostWords({ now: { lost_upstream: 0 } }), '');
  assert.match(L.lostWords({ now: { lost_upstream: 1 } }), /^1 spill upstream has no reported end/);
  assert.match(L.lostWords({ now: { lost_upstream: 2 } }), /^2 spills upstream have no reported end/);
});
test('a tap on the map counts it, and not as finished', () => {
  const i = fx.rows[0].i, blank = { ...fx.od, ended_h: fx.od.ended_h.map(() => null), status: fx.od.status.map(() => 0) };
  const od = { ...blank, status: blank.status.map((s, k) => k === i ? -1 : s), ended_h: blank.ended_h.map((h, k) => k === i ? 1 : h) };
  const at = (o) => A.forecast(fx.rows, o, fx.cal, Date.parse(fx.od.generated_at));
  const lost = at({ ...od, no_end: { [i]: '2026-10-04T00:00:00+00:00' } }), ended = at(od);
  assert.ok(lost.now.risk > 0);
  assert.equal(lost.now.risk, ended.now.risk);
  assert.deepEqual([lost.now.recent_upstream, lost.now.lost_upstream], [0, 1]);
  assert.deepEqual([ended.now.recent_upstream, ended.now.lost_upstream], [1, 0]);
});
