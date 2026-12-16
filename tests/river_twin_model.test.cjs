// The Wharfe twin prototype's level model (prototypes/river-twin/twin_model.js) on synthetic rivers with known answers.
const test = require("node:test");
const assert = require("node:assert");
const M = require("../prototypes/river-twin/twin_model.js");

function rain(n, seed) {
  let s = seed; const r = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  const P = new Array(n).fill(0);
  for (let t = 0; t < n; t++) if (r() < 0.04) { const len = 3 + Math.floor(r() * 10); for (let k = 0; k < len && t + k < n; k++) P[t + k] += r() * 3; }
  return P;
}

test("the fit recovers the shape of a river made by the model itself", () => {
  const n = 720, P = rain(n, 7);
  const truth = { p: { lag: 3, kq: 6, ks: 96, wet: 0 }, b: [0.4, 0.05, 0.004, 0], wMean: 1 };
  const h = M.physicsSeries(P, truth);
  const rows = Array.from({ length: n - 120 }, (_, i) => i + 120);
  const fit = M.fitPhysics(P, h, rows);
  assert.strictEqual(fit.p.lag, 3);
  assert.strictEqual(fit.p.kq, 6);
  assert.ok(fit.rmse < 1e-3, `rmse ${fit.rmse}`);
});

test("the correction carries a lasting offset forward and the scores beat persistence after rain", () => {
  const n = 720, P = rain(n, 11);
  const truth = { p: { lag: 2, kq: 4, ks: 72, wet: 0 }, b: [0.3, 0.06, 0.003, 0], wMean: 1 };
  const phys = M.physicsSeries(P, truth);
  // observed level: model plus a slowly varying error the physics cannot see
  const h = phys.map((x, t) => x + 0.05 * Math.sin(t / 60));
  const issues = Array.from({ length: 400 }, (_, i) => i + 100);
  const beta = M.fitCorrection(h, phys, issues, 48);
  assert.ok(beta[1] > 0.95 && beta[1] <= 1.2, `beta1 ${beta[1]}`);
  const s = M.scoreLeads(h, phys, beta, issues, [24]);
  assert.ok(s[24].rmse.hybrid < s[24].rmse.physics);
  assert.ok(s[24].rmse.hybrid < s[24].rmse.persistence);
});

test("quantile interpolates and ignores missing values", () => {
  assert.strictEqual(M.quantile([3, null, 1, 2], 0.5), 2);
  assert.strictEqual(M.quantile([0, 10], 0.9), 9);
  assert.strictEqual(M.quantile([null], 0.5), null);
});
