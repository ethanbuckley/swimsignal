// River-level model for the Wharfe twin prototype: a small physical model plus a learned correction.
//
// Plain functions with no imports, so the same file runs in Node (tests, a rebuild) and pasted into a browser page
// (how the snapshot of 15 Dec 2026 was made: the cloud session could not reach the EA or Open-Meteo hosts itself).
//
// Physical part (F_physics). Hourly catchment rain P_t (mm) fills two linear stores, a fast one (surface and
// near-surface runoff, time constant kq hours) and a slow one (groundwater, ks hours), after a delay of `lag` hours.
// Wet ground sheds more rain than dry ground, so the rain that reaches the stores is scaled by a wetness index
// W_t (rain of the last few days, decaying with time constant KW hours) when `wet` is 1. The gauge level is a
// straight line in the two stores: h_t = h0 + aq * Sq_t + as * Ss_t + ad * exp(-t/ks). The last term stands in for
// the slow store's unknown content at the start of the record. A straight line in the stores is a simplification:
// a real rating curve bends, so the model is fitted on the level a gauge reports and nothing else.
//
// Learned part (F_neural in the brief). At a forecast's issue time T the model's error r_T = h_T - physics_T is
// known. The correction at lead l is beta_l * r_T, with one beta for each lead, fitted by least squares on the
// training issue times. With 30 days of one river this is the most the data can support; a neural network
// would have more weights than there are independent storms in the record.

const KW = 72; // wetness index time constant, hours

function wetness(P) {
  const d = Math.exp(-1 / KW);
  const W = new Array(P.length);
  let w = 0;
  for (let t = 0; t < P.length; t++) { w = w * d + (P[t] || 0); W[t] = w; }
  return W;
}

// The two stores for a rain series, with parameters {lag, kq, ks, wet}. wMean scales W so that "wet" is
// relative to the record's own mean wetness.
function stores(P, p, wMean) {
  const W = wetness(P);
  const n = P.length;
  const dq = Math.exp(-1 / p.kq), ds = Math.exp(-1 / p.ks);
  const Sq = new Array(n), Ss = new Array(n);
  let q = 0, s = 0;
  for (let t = 0; t < n; t++) {
    const src = t - p.lag;
    let e = src >= 0 ? (P[src] || 0) : 0;
    if (p.wet && src >= 0) e *= W[src] / wMean;
    q = q * dq + e; s = s * ds + e;
    Sq[t] = q; Ss[t] = s;
  }
  return { Sq, Ss };
}

// Least squares for y = X b, with X given as columns; returns b (normal equations, small systems only).
function lstsq(cols, y, rows) {
  const k = cols.length;
  const A = Array.from({ length: k }, () => new Array(k).fill(0));
  const v = new Array(k).fill(0);
  for (const t of rows) {
    for (let i = 0; i < k; i++) {
      v[i] += cols[i][t] * y[t];
      for (let j = 0; j < k; j++) A[i][j] += cols[i][t] * cols[j][t];
    }
  }
  for (let i = 0; i < k; i++) A[i][i] += 1e-9;
  // Gaussian elimination with partial pivoting
  for (let c = 0; c < k; c++) {
    let piv = c;
    for (let r = c + 1; r < k; r++) if (Math.abs(A[r][c]) > Math.abs(A[piv][c])) piv = r;
    [A[c], A[piv]] = [A[piv], A[c]]; [v[c], v[piv]] = [v[piv], v[c]];
    for (let r = c + 1; r < k; r++) {
      const f = A[r][c] / A[c][c];
      for (let j = c; j < k; j++) A[r][j] -= f * A[c][j];
      v[r] -= f * v[c];
    }
  }
  const b = new Array(k).fill(0);
  for (let r = k - 1; r >= 0; r--) {
    let s = v[r];
    for (let j = r + 1; j < k; j++) s -= A[r][j] * b[j];
    b[r] = s / A[r][r];
  }
  return b;
}

function design(P, p, wMean) {
  const { Sq, Ss } = stores(P, p, wMean);
  const n = P.length;
  const one = new Array(n).fill(1);
  const decay = Array.from({ length: n }, (_, t) => Math.exp(-t / p.ks));
  return [one, Sq, Ss, decay];
}

function predictWith(cols, b) {
  const n = cols[0].length;
  const out = new Array(n);
  for (let t = 0; t < n; t++) { let s = 0; for (let i = 0; i < cols.length; i++) s += cols[i][t] * b[i]; out[t] = s; }
  return out;
}

// Fit the physical part on the hours in `fitRows` (indices into P and h where h is known). Grid search over the
// shape parameters, least squares for the line. Stores must not drain the wrong way, so fits with a negative
// store weight are skipped.
function fitPhysics(P, h, fitRows, opts = {}) {
  const W = wetness(P);
  const wMean = W.reduce((a, b) => a + b, 0) / W.length || 1;
  let best = null;
  for (const lag of [0, 1, 2, 3, 4, 6, 8, 10, 12]) {
    for (const kq of [2, 3, 4, 6, 8, 12, 16, 24]) {
      for (const ks of opts.ks || [36, 48, 72, 96, 144, 240, 480]) {
        for (const wet of [0, 1]) {
          const p = { lag, kq, ks, wet };
          const cols = design(P, p, wMean);
          const b = lstsq(cols, h, fitRows);
          if (b[1] < 0 || b[2] < 0) continue;
          const pred = predictWith(cols, b);
          let sse = 0;
          for (const t of fitRows) sse += (h[t] - pred[t]) ** 2;
          if (!best || sse < best.sse) best = { p, b, sse, wMean };
        }
      }
    }
  }
  best.rmse = Math.sqrt(best.sse / fitRows.length);
  return best;
}

function physicsSeries(P, model) {
  return predictWith(design(P, model.p, model.wMean), model.b);
}

// beta_l for l = 1..L from the issue times in `issues`, each with an observed level at the issue time and at T+l.
function fitCorrection(h, phys, issues, L) {
  const beta = new Array(L + 1).fill(0);
  beta[0] = 1;
  for (let l = 1; l <= L; l++) {
    let num = 0, den = 0;
    for (const T of issues) {
      if (h[T] == null || h[T + l] == null) continue;
      const r0 = h[T] - phys[T], rl = h[T + l] - phys[T + l];
      num += r0 * rl; den += r0 * r0;
    }
    beta[l] = den > 0 ? Math.max(0, Math.min(1.2, num / den)) : 0;
  }
  return beta;
}

// Errors of three forecasts at the listed leads over the issue times: persistence (the level at T held), the
// physical model alone, and physical plus correction. Rain after T is the analysed rain, not the forecast that was
// available at T, so these are hindcast errors and flatter the model at the longer leads.
function scoreLeads(h, phys, beta, issues, leads) {
  const out = {};
  for (const l of leads) {
    const e = { persistence: [], physics: [], hybrid: [] };
    for (const T of issues) {
      if (h[T] == null || h[T + l] == null) continue;
      const r0 = h[T] - phys[T];
      e.persistence.push(h[T + l] - h[T]);
      e.physics.push(h[T + l] - phys[T + l]);
      e.hybrid.push(h[T + l] - (phys[T + l] + beta[l] * r0));
    }
    const rmse = a => a.length ? Math.sqrt(a.reduce((s, x) => s + x * x, 0) / a.length) : null;
    const q = (a, f) => { if (!a.length) return null; const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(f * s.length))]; };
    out[l] = { n: e.hybrid.length, rmse: { persistence: rmse(e.persistence), physics: rmse(e.physics), hybrid: rmse(e.hybrid) },
      hybrid_q10: q(e.hybrid, 0.1), hybrid_q90: q(e.hybrid, 0.9) };
  }
  return out;
}

function quantile(a, f) {
  const s = a.filter(x => x != null).sort((x, y) => x - y);
  if (!s.length) return null;
  const i = (s.length - 1) * f, lo = Math.floor(i), hi = Math.ceil(i);
  return s[lo] + (s[hi] - s[lo]) * (i - lo);
}

const TwinModel = { KW, wetness, stores, lstsq, design, predictWith, fitPhysics, physicsSeries, fitCorrection, scoreLeads, quantile };
if (typeof module !== "undefined") module.exports = TwinModel;
if (typeof window !== "undefined") window.TwinModel = TwinModel;
