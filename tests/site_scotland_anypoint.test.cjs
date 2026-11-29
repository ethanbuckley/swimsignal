// Click-anywhere in Scotland (anypoint.js, scotlandTraced; DIPCAST_SCOTLAND_ANYPOINT, off by default;
// docs/SCOTLAND-ANYPOINT-2026-11.md). Only overflow_days.json's `scotland_trial`, which a build writes with the setting
// and the trial on, lets a tap in Scotland be traced. Without it every answer is as before. The small network of
// tests/test_anypoint.py stands in for Scotland: a shape like outside_england.json's is drawn round its clicks north
// of 54 N. On its own: node --test tests/site_scotland_anypoint.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const A = require('../src/dipcast/site/anypoint.js');
const L = require('../src/dipcast/site/levels.js');

const fixture = name => JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', name), 'utf8'));
const SYN = fixture('anypoint_synthetic.json').modes.lake;
const tilesOf = s => Object.fromEntries(Object.entries(s.files.tiles).map(([k, t]) => {
  const b = Buffer.from(t.index, 'base64');
  return [k, { index: A.decodeIndex(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)), links: t.links, arms: t.arms || {} }];
}));
const MAP = { a: 0.44928584513880876, b: 0.7496750672880154 };
const TRIAL = { company: 'Scottish Water', map: MAP, spill_stamp: '808da63d' };
const base = { cfg: SYN.files.cfg, lakes: SYN.files.lakes, tiles: tilesOf(SYN), outlines: {} };
const od = { ...SYN.files.od, scotland_trial: TRIAL };
// A Scotland-and-Wales polygon (no parts: all "wales_scotland") round the network's clicks north of 54 N.
const shape = (lat, lon) => ({ geometry: { coordinates: [[[[lon - 0.3, lat - 0.3], [lon + 0.3, lat - 0.3], [lon + 0.3, lat + 0.3], [lon - 0.3, lat + 0.3], [lon - 0.3, lat - 0.3]]]] } });
const click = what => SYN.clicks.find(c => c.what === what);
const placeAt = (c, extra = {}) => {
  const outside = shape(c.lat, c.lon), o = extra.od || SYN.files.od;
  const keys = A.needsSquares(c.lat, c.lon, base.lakes, base.cfg, outside, {}, o) ? A.squares(c.lat, c.lon, base.cfg) : [];
  const tiles = Object.fromEntries(keys.map(k => [k, base.tiles[k]]));
  return A.place(c.lat, c.lon, { ...base, od: o, tiles, outside, ...extra });
};

test('without the build\'s scotland_trial a tap in Scotland is not traced: the old answers, word for word', () => {
  const c = click('R1 at 0.5');
  assert.ok(c.lat >= A.WALES_NORTH_LAT && c.rows.length === 1);
  assert.equal(A.scotlandTraced(c.lat, c.lon, shape(c.lat, c.lon), SYN.files.od), false);
  assert.equal(A.needsSquares(c.lat, c.lon, base.lakes, base.cfg, shape(c.lat, c.lon), {}, SYN.files.od), false);
  const trial = placeAt(c, { scotland: true });
  assert.deepEqual([trial.mode, trial.outside, trial.error], ['none', 'scotland_trial', A.OUTSIDE.scotland_trial.error]);
  const off = placeAt(c);
  assert.deepEqual([off.mode, off.outside, off.error], ['none', 'wales_scotland', 'SwimSignal has overflow data for England only, so it has no forecast here.']);
  assert.equal(trial.trial, undefined);
});

test('with it, a tap on a Scottish river is traced as in England and labelled as the trial', () => {
  const c = click('R1 at 0.5');
  assert.equal(A.scotlandTraced(c.lat, c.lon, shape(c.lat, c.lon), od), true);
  const got = placeAt(c, { od, scotland: true });
  assert.equal(got.mode, 'river');
  assert.equal(got.error, undefined);
  assert.deepEqual([got.outside, got.trial, got.name], ['scotland_point', 'scotland', 'Inflow Beck']);
  assert.deepEqual(got.rows.map(r => r.i).length, c.rows.length);   // the same overflows as the API traced
  // Wales keeps "England only" with it: the line is at 54 N (network/nations.py).
  const w = { lat: 52.97, lon: -3.17 };
  const wales = A.place(w.lat, w.lon, { ...base, od, tiles: {}, outside: shape(w.lat, w.lon), scotland: true });
  assert.equal(wales.outside, 'wales_scotland');
  assert.equal(A.scotlandTraced(w.lat, w.lon, shape(w.lat, w.lon), od), false);
});

test('in Scotland no trial overflow upstream is no level, in the words decided for Scotland, never a clear', () => {
  const none = placeAt(click('R1 at 0.15'), { od });
  assert.equal(none.mode, 'none');
  assert.equal(none.outside, 'scotland_point');
  assert.equal(none.error, 'No overflow in the Scotland trial was found within 60 km upstream of this point. Many Scottish overflows have no monitor, so no level is given here.');
  assert.equal(none.rows, undefined);
  const c = click('R1 at 0.5');
  const far = A.place(c.lat, c.lon, { ...base, od, tiles: {}, outside: shape(c.lat, c.lon) });
  assert.equal(far.error, 'No river or loch near this point has an overflow in the Scotland trial within 60 km upstream. Many Scottish overflows have no monitor, so no level is given here.');
  assert.equal(far.outside, 'scotland_point');
  for (const e of [none.error, far.error]) assert.doesNotMatch(e, /no sewage risk|low risk|safe/i);
  assert.match(A.OUTSIDE.scotland_point.see, /Scottish Environment Protection Agency .*href="coverage\.html"/);
});

test('in Scotland a tap on tidal water has no forecast: the trial abstains from tidal rivers, firths and sea lochs', () => {
  const c = click('R1 at 0.5');
  const first = placeAt(c, { od });
  const tiles = {};
  for (const [t, tl] of Object.entries(base.tiles)) {   // the link drawn as OS's tidalRiver, in every square it is in
    const ix = tl.index, meta = Int32Array.from(ix.meta), k = Array.from(ix.lno).indexOf(first.link.lno);
    if (k >= 0) meta[k] = meta[k] - (meta[k] & 3) + 1;
    tiles[t] = { ...tl, index: { ...ix, meta } };
  }
  const got = A.place(c.lat, c.lon, { ...base, od, tiles, outside: shape(c.lat, c.lon) });
  assert.deepEqual([got.mode, got.outside], ['none', 'scotland_point']);
  assert.equal(got.error, 'This point is on tidal water. The Scotland trial does not forecast tidal rivers, firths or sea lochs, so it has no forecast here.');
});

// A loch: no WFD outline in Scotland, so the tap is placed on the centreline; OS names that after a burn, so the loch
// takes only the name of a named loch it is on (names/), else "Unnamed lake", never the link's name.
test('a tap on a Scottish loch is placed on its centreline and never takes the link\'s name', () => {
  const lakes = { ...base.lakes, polygons: [] };
  let at = null;   // the middle of East Pond's centreline, from the link index
  for (const t of Object.values(base.tiles)) {
    const ix = t.index;
    for (let k = 0; k < ix.n && !at; k++) {
      const nm = (ix.meta[k] >> 2) - 1;
      if ((ix.meta[k] & 3) === 2 && nm >= 0 && ix.names[nm] === 'East Pond') {
        const v0 = ix.offsets[k], v1 = ix.offsets[k + 1] - 1;
        at = { lat: (ix.ll[2 * v0 + 1] + ix.ll[2 * v1 + 1]) / 2, lon: (ix.ll[2 * v0] + ix.ll[2 * v1]) / 2 };
      }
    }
  }
  assert.ok(at && at.lat >= A.WALES_NORTH_LAT);
  const outside = shape(at.lat, at.lon), tiles = Object.fromEntries(A.squares(at.lat, at.lon, base.cfg).map(k => [k, base.tiles[k]]));
  const got = A.place(at.lat, at.lon, { ...base, lakes, od, tiles, outside });
  assert.deepEqual([got.mode, got.kind, got.trial], ['lake', 'lake', 'scotland']);
  assert.ok(got.rows.length > 0);
  assert.equal(got.name, 'Unnamed lake');
  // With a named loch round the tap in names/ (scripts/make_outside_names.py), that name.
  const q = 1e-4, deg = 0.25, r = Math.floor(at.lat / deg), c = Math.floor(at.lon / deg);
  const x0 = Math.round((at.lon - 0.001 - c * deg) / q), y0 = Math.round((at.lat - 0.001 - r * deg) / q);
  const names = { q, deg, squares: [{ r, c, names: ['Loch Test'], lines: [], lakes: [[0, x0, y0, 20, 0, 0, 20, -20, 0, 0, -20]] }] };
  assert.equal(A.place(at.lat, at.lon, { ...base, lakes, od, tiles, outside, names }).name, 'Loch Test');
});

test('the trial\'s rows take Scotland\'s map at every lead, in place of England\'s; the others are as before', () => {
  const fx = fixture('anypoint_spot.json');
  const plain = A.forecast(fx.rows, fx.od, fx.cal);
  // No trial company among these rows: the key alone changes nothing.
  assert.deepEqual(A.forecast(fx.rows, { ...fx.od, scotland_trial: TRIAL }, fx.cal), plain);
  const as = { ...fx.od, scotland_trial: { ...TRIAL, company: fx.od.companies[0] } };
  const got = A.forecast(fx.rows, as, fx.cal);
  const raw = i => fx.od.p[i].slice(fx.od.today, fx.od.today + 5).map(v => v === null ? NaN : v / fx.od.scale);
  for (const c of got.contributors) {
    const want = raw(Number(c.site_id)).map(x => Number.isNaN(x) ? null : Math.round(A.calibrate(x, MAP) * 1000) / 1000);
    assert.deepEqual(c.p_spill_days, want, c.site_id);
  }
  // With no lead calibration at all, the map still applies (as scotland_trial.calibrate does after calibrate_by_lead).
  const bare = A.forecast(fx.rows, as, {});
  assert.deepEqual(bare.contributors.map(c => c.p_spill_days), got.contributors.map(c => c.p_spill_days));
});

test('an English tap whose water comes from a trial overflow is labelled as the trial too, and only from such a build', () => {
  const o = { companies: ['Northumbrian Water', 'Scottish Water'], company: [0, 1, 0], scotland_trial: TRIAL };
  assert.equal(A.trialOf({}, [{ i: 0 }, { i: 1 }], o), 'scotland');   // the Tweed at Berwick, below Scottish overflows
  assert.equal(A.trialOf({}, [{ i: 0 }, { i: 2 }], o), null);
  assert.equal(A.trialOf({}, [{ i: 1 }], { ...o, scotland_trial: undefined }), null);
  assert.equal(A.trialOf({ trial: 'scotland' }, [], o), 'scotland');   // a traced tap in Scotland
});

test('a tapped point under the trial says what was and was not checked for it; a listed trial spot is unchanged', () => {
  const spot = { trial: 'scotland', upstream_summary: {} };
  const point = { ...spot, unlisted: true, outside: 'scotland_point', kind: 'river' };
  assert.equal(L.trialWords(point, true), 'Scotland: trial forecast');
  assert.ok(L.trialWords(point).startsWith(L.trialWords(spot) + ' '));
  assert.match(L.trialWords(point), /today's spill chances were also confirmed on Scottish Water's 2021 records, a year the model and map had not seen/);
  assert.match(L.trialWords(point), /The next three days rest on the 2025 check, and the fifth day was not checked\./);
  assert.match(L.trialWords(point), /How spills travel down to this point was not checked in Scotland\.$/);
  assert.doesNotMatch(L.trialWords(point), /loch/);
  assert.match(L.trialWords({ ...point, kind: 'lake' }), /No loch outline is loaded for Scotland, so the loch is followed along its centre line\.$/);
  assert.match(L.trialWords(spot), /Not yet confirmed on live data\.$/);
  const dash = new RegExp(String.fromCharCode(0x2014));   // no em dash in the words
  for (const s of [L.trialWords(point), L.trialWords({ ...point, kind: 'lake' })]) assert.doesNotMatch(s, dash);
});
