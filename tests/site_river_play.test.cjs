// The river line's time control (src/dipcast/site/riverplay.js, docs/DESIGN.md "Spill water down the river, hour by
// hour"): the slider's range, Play's speed whatever the screen's refresh rate, reduced motion, and words that never call
// the water clean. tests/test_river_play.py checks the same functions against the build's Python.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const R = require('../src/dipcast/site/riverplay.js');
const P = require('../src/dipcast/site/plume.js');

const GEN = Date.parse('2026-12-14T11:46:45Z');
const H = 3600;
// one overflow at 10 km on the river that spilled from 10 h to 8 h before the update, one up a 3.6 km stream joining at
// 30 km that was spilling at the update since 2 h before it; places at 20 km and 40 km
const data = () => ({ gen: GEN, v: 0.2, t90: 72, len: 60, back: 48, ahead: 48, recent: 48,
  o: [[10, 0, [[-10 * H, -8 * H, 1]]], [30, 3600, [[-2 * H, 0, 1], [0, null, 0]]]],
  p: [[20, 'Upper Pool'], [40, 'Lower Bridge']] });

test('the slider runs 48 hours either side of the update on quarter hours, as the spill map does', () => {
  const r = R.rpRange(data());
  const p = P.plumeRange(GEN);
  assert.equal(r.min * 1000 + GEN, p.min);
  assert.equal(r.max * 1000 + GEN, p.max);
  assert.equal(r.steps, p.steps);
  assert.ok(Math.abs(r.min + r.now * r.step) <= r.step / 2, 'the update sits on its nearest step');
});

test('times are said as the spill map says them', () => {
  for (const s of [-48 * H, -19 * H - 15 * 60, -45 * 60, -300, 0, 400, 26 * H, 48 * H]) {
    assert.equal(R.rpFromUpdate(s), P.plumeFromUpdate(GEN + s * 1000, GEN));
    assert.equal(R.rpClock(GEN + s * 1000, true), P.plumeTime(GEN + s * 1000, true));
  }
});

test('water moves down at the speed given, and up a stream first runs the stream', () => {
  const d = data();
  // at the update the first spill's water lies (8 h .. 10 h) x 0.72 km/h below 10 km
  const [w] = R.rpWater(d, 0).filter(x => x.o === 0);
  assert.ok(Math.abs(w.from_km - (10 + 8 * 0.72)) < 1e-9 && Math.abs(w.to_km - (10 + 10 * 0.72)) < 1e-9);
  // the stream spill: its first water needs 3.6 km / 0.72 km/h = 5 h to reach the river, so at the update (2 h in)
  // all of it is on the stream, and an hour after that it is still not on the river
  assert.ok(R.rpWater(d, 0).filter(x => x.o === 1).every(x => x.from_km === null && x.stream));
  assert.ok(R.rpWater(d, 2 * H).filter(x => x.o === 1).every(x => x.from_km === null && x.stream));
  const later = R.rpWater(d, 4 * H).filter(x => x.o === 1 && x.from_km !== null);   // 6 h in: 1 h of it on the river
  assert.equal(later.length, 1);
  assert.ok(Math.abs(later[0].to_km - (30 + 0.72)) < 1e-9 && later[0].stream);
  // nothing before a spill starts
  assert.equal(R.rpWater(d, -11 * H).length, 0);
});

test('a place lights while water may be at it, then keeps "passed" for 48 hours, and is never called clear', () => {
  const d = data();
  // Upper Pool, 10 km below the first overflow: water arrives 10 km / 0.72 km/h = 13.9 h after it was released
  const lag = 10000 / 0.2;
  const at = s => R.rpPlaces(d, s)[0];
  assert.equal(at(-10 * H + 60).state, 'coming');
  assert.ok(Math.abs(at(-10 * H + 60).eta - (lag - 60)) < 1e-6);
  assert.equal(at(-10 * H + lag + 1).state, 'at');
  assert.equal(at(-8 * H + lag - 1).state, 'at');
  assert.equal(at(-8 * H + lag + 1).state, 'past');
  assert.equal(at(-8 * H + lag + 48 * H - 1).state, 'past');
  assert.equal(at(-8 * H + lag + 48 * H + 1).state, null);
  // the words for the place follow, and a place with nothing is left out, not called clear
  const lines = t => R.rpPlaceLines(d, t);
  assert.deepEqual(lines(-8 * H + lag + 60)[0], ['Upper Pool', 'Spill water may have passed it in the last 48 hours.']);
  assert.match(lines(-10 * H + 60)[0][1], /^Spill water may reach it in about 14 hours\.$/);
  assert.match(lines(-10 * H + lag - 600)[0][1], /^Spill water may reach it in less than an hour\.$/);
  // a spill running at the update goes on as if it kept spilling, so Lower Bridge stays lit from its arrival on
  assert.equal(R.rpPlaces(d, 48 * H)[1].state, 'at');
});

test('the words say what the feeds reported, never clean, clear or safe', () => {
  const d = data();
  const quiet = { ...data(), o: [[55, 0, [[-60 * H, -50 * H, 1]]]] };   // its water has run past the river's end by the update
  for (const s of [-48 * H, -9 * H, 0, 3 * H, 30 * H, 48 * H]) {
    for (const words of [R.rpWords(d, s), R.rpWords(quiet, s)]) {
      assert.doesNotMatch(words, /\b(clean|clear|safe|all clear)\b/i);
    }
  }
  assert.match(R.rpSaid(quiet, 0), /: No reported spill's water is modelled to be on the river\. That is what the feeds reported, not a measurement of the water\.$/);
  assert.match(R.rpSaid(d, 0), /: Water from one overflow may be on the river, and water from one overflow may be on its way down the streams that feed it\. Model estimate\.$/);
  assert.equal(R.rpEsc(`a & b <c> "d" 'e'`), 'a &amp; b &lt;c&gt; &quot;d&quot; &#x27;e&#x27;');
});

// A page's control without a browser: the slider snaps its value to whole steps, as a browser's does.
function fakePage({ reduce = false } = {}) {
  const frames = [];
  const listeners = {};
  const el = (extra = {}) => ({ attrs: {}, setAttribute(k, v) { this.attrs[k] = String(v); }, getAttribute(k) { return this.attrs[k]; },
    addEventListener(t, f) { (listeners[t] = listeners[t] || []).push(f); }, ...extra });
  let v = 0;
  const range = el({ max: '384', get value() { return String(v); }, set value(x) { v = Math.min(384, Math.max(0, Math.round(Number(x)))); } });
  const play = el({ hidden: false, textContent: 'Play', click() { (listeners.click || []).forEach(f => f()); } });
  const parts = { '.rp-range input': range, '.rp-play': play, '.rp-when': el({ textContent: '' }), '.rp-said': el({ innerHTML: '' }) };
  const host = { isConnected: true, classList: { add() {}, contains: () => true }, querySelector: s => parts[s], querySelectorAll: () => [] };
  const win = { matchMedia: q => ({ matches: reduce && q.includes('reduce'), addEventListener() {} }), requestAnimationFrame: f => { frames.push(f); return frames.length; },
    cancelAnimationFrame() {}, document: {} };
  return { host, win, range, play, frames, listeners };
}

test('Play moves 8 hours a second whatever the refresh rate: 60, 90 or 120 Hz', () => {
  for (const hz of [60, 90, 120]) {
    const p = fakePage();
    R.rpBind(p.host, data(), p.win);
    p.play.click();
    assert.equal(p.play.textContent, 'Pause');
    let ts = 1000;
    for (let i = 0; i <= hz; i++) { const f = p.frames.shift(); f(ts); ts += 1000 / hz; }   // one second of frames
    const moved = Number(p.range.value) * 900 / 3600;   // hours along the slider
    assert.ok(Math.abs(moved - 8) <= 0.25, `${hz} Hz moved ${moved} h in a second`);
  }
});

test('under reduced motion there is no Play: it is hidden and never moves the drawing', () => {
  const p = fakePage({ reduce: true });
  R.rpBind(p.host, data(), p.win);
  assert.equal(p.play.hidden, true);
  p.play.click();
  assert.equal(p.frames.length, 0, 'no animation frame asked for');
  assert.equal(p.play.textContent, 'Play');
  // the slider still works, moved by the reader
  p.range.value = '10';
  (p.listeners.input || []).forEach(f => f());
  assert.match(p.host.querySelector('.rp-when').textContent, /before the update$/);
});

test('a page with no spill to play is not wired', () => {
  const p = fakePage();
  assert.equal(R.rpBind(p.host, { ...data(), o: [] }, p.win), null);
});
