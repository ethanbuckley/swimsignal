// Checks of the river twin phase 2 backtest code (prototypes/river-twin/backtest.js).
const test = require("node:test");
const assert = require("node:assert");
const TM = require("../prototypes/river-twin/twin_model.js");
const B = require("../prototypes/river-twin/backtest.js");

const NH = B.idx(B.BT.END) + 1;
function rain(seed) {
  let s = seed; const r = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  return Array.from({ length: NH }, () => (r() < 0.15 ? r() * 4 : 0));
}

test("continuous states match the prototype's physics series", () => {
  const P = rain(1);
  const model = { p: { lag: 3, kq: 6, ks: 72, wet: 1 }, b: [0.3, 0.05, 0.01, -0.5] };
  const W = TM.wetness(P); model.wMean = W.reduce((a, b) => a + b, 0) / W.length;
  const ref = TM.physicsSeries(P, { p: model.p, b: model.b, wMean: model.wMean });
  const st = B.states(P, model);
  for (const t of [0, 10, 5000, NH - 1]) {
    const lv = model.b[0] + model.b[1] * st.Sq[t] + model.b[2] * st.Ss[t] + model.b[3] * Math.exp(-t / 72);
    assert.ok(Math.abs(lv - ref[t]) < 1e-9);
  }
});

test("a forecast fed the same rain it would have seen equals the continuous run", () => {
  const P = rain(2);
  const model = { p: { lag: 5, kq: 8, ks: 96, wet: 1 }, b: [0.2, 0.04, 0.02, 0] , wMean: 3 };
  const R = { series: [P, P, P, P, P, P] };
  const st = B.states(P, model);
  const ref = TM.physicsSeries(P, model);
  const t = 9000, f = B.forecastPhysics(model, st, R, t, 120);
  for (const l of [0, 1, 4, 5, 6, 30, 120]) assert.ok(Math.abs(f[l] - ref[t + l]) < 1e-9, `lead ${l}`);
});

test("forecast rain after the issue changes the forecast, rain before it does not", () => {
  const P = rain(3), wet = P.map(v => v + 1);
  const model = { p: { lag: 2, kq: 6, ks: 72, wet: 0 }, b: [0, 0.1, 0.01, 0], wMean: 1 };
  const st = B.states(P, model), t = 8000;
  const a = B.forecastPhysics(model, st, { series: [P, P, P, P, P, P] }, t, 48);
  const b = B.forecastPhysics(model, st, { series: [P, wet, wet, wet, wet, wet] }, t, 48);
  assert.ok(Math.abs(a[2] - b[2]) < 1e-12);    // lag 2: leads 1-2 use rain up to t
  assert.ok(b[3] > a[3]);
});

test("a missing forecast hour drops the issue", () => {
  const P = rain(4), Q = P.slice(); Q[8030] = null;
  const model = { p: { lag: 0, kq: 6, ks: 72, wet: 0 }, b: [0, 0.1, 0.01, 0], wMean: 1 };
  const st = B.states(P, model);
  assert.strictEqual(B.forecastPhysics(model, st, { series: [P, P, Q, P, P, P] }, 8000, 120), null);
});

test("pool-adjacent-violators gives a non-increasing fit", () => {
  const y = B.pavaDecreasing([1, 0.2, 0.6, 0, 0.6, 0.3]);
  for (let i = 1; i < y.length; i++) assert.ok(y[i] <= y[i - 1] + 1e-12);
  assert.ok(Math.abs(y.reduce((a, b) => a + b) - 2.7) < 1e-12);
});

test("storm peaks and regimes", () => {
  const h = new Array(200).fill(1);
  for (let t = 50; t < 70; t++) h[t] = 1 + Math.sin((t - 50) / 20 * Math.PI) * 2;
  const { reg, peaks } = B.regimes(h, 2);
  assert.deepStrictEqual(peaks, [60]);
  assert.strictEqual(reg[60], "peak"); assert.strictEqual(reg[63], "peak");
  assert.strictEqual(reg[52], "rising"); assert.strictEqual(reg[66], "falling"); assert.strictEqual(reg[120], "steady");
});
