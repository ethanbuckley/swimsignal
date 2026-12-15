// River twin phase 2 backtest (rules: docs/RIVER-TWIN-PHASE2-2026-12.md, frozen before any score).
//
// Runs in Node 18+ or a browser page (globals TwinModel and fetch). `fetchData` reads the EA Hydrology API levels and
// Open-Meteo's Previous Runs archive; `run` fits HY1 on the calibration period, forecasts every issue time with the
// rain known then, and scores PERS, PH0, HY0, PH1, HY1 (and Galileo, if given) on the test period.
// The cloud session could not reach either host, so the 15 Dec 2026 run used a browser page on the EA site.

/* global TwinModel */
const TM = (typeof TwinModel !== "undefined") ? TwinModel : require("./twin_model.js");

const BT = {
  START: "2023-12-01T00", END: "2026-11-14T23",          // hours, UTC
  FIT_FROM: "2024-01-01T00", CAL_FROM: "2024-02-01T00", CAL_TO: "2025-01-31T23",
  TEST_FROM: "2025-02-01T00", TEST_TO: "2026-11-14T23",
  GAUGES: ["L1907", "F1906", "F1903", "F1902", "L2009", "L2008", "L2007", "L2005", "F2004", "F2002"],
  LEADS: [3, 6, 12, 24, 48, 72, 120], H: 120, NDAYS: 5,
  KS_HY1: [36, 48, 72, 96, 144, 240],
  PEAK_LEADS: [6, 12, 24, 48], SEED: 20261215, BOOT: 1000,
};
const HOUR = 3600e3;
const ms = k => Date.parse(k + ":00:00Z");
const idx = k => Math.round((ms(k) - ms(BT.START)) / HOUR);
const NH = idx(BT.END) + 1;
const keyOf = i => new Date(ms(BT.START) + i * HOUR).toISOString().slice(0, 13);

async function getJson(url, tries = 5) {
  let last;
  for (let i = 0; i < tries; i++) {
    try {
      const r = await fetch(url);
      const t = await r.text();
      if (r.ok && (t.trim().startsWith("{") || t.trim().startsWith("["))) return JSON.parse(t);
      last = new Error(`HTTP ${r.status} ${t.slice(0, 120)}`);
    } catch (e) { last = e; }
    await new Promise(z => setTimeout(z, 2000 * (i + 1)));
  }
  throw last;
}

// ---------------------------------------------------------------- data
async function hydrologyMeasure(id) {
  const j = await getJson(`https://environment.data.gov.uk/hydrology/id/stations.json?wiskiID=${id}&_limit=5`);
  const m = (j.items[0].measures || []).map(x => (x["@id"] || x).split("/").pop()).find(x => x.includes("-level-i-900-m-qualified"));
  if (!m) throw new Error("no level measure for " + id);
  return m;
}

// Hourly mean levels for one station over [START, END] (section 1 of the rules).
async function fetchLevels(id, log = () => {}) {
  const m = await hydrologyMeasure(id);
  const sum = new Float64Array(NH), cnt = new Uint8Array(NH);
  const from = new Date(ms(BT.START)), to = new Date(ms(BT.END) + HOUR);
  for (let a = from; a < to;) {
    const b = new Date(Math.min(to, Date.UTC(a.getUTCFullYear(), a.getUTCMonth() + 4, 1)));
    const url = `https://environment.data.gov.uk/hydrology/id/measures/${m}/readings.json?min-date=${a.toISOString().slice(0, 10)}&max-date=${b.toISOString().slice(0, 10)}&_limit=100000`;
    const j = await getJson(url);
    for (const x of j.items) {
      if (typeof x.value !== "number" || x.quality === "Missing") continue;
      const i = Math.floor((Date.parse(x.dateTime + (x.dateTime.endsWith("Z") ? "" : "Z")) - ms(BT.START)) / HOUR);
      if (i >= 0 && i < NH) { sum[i] += x.value; cnt[i]++; }
    }
    log(`${id} ${a.toISOString().slice(0, 10)} ${j.items.length}`);
    a = b;
  }
  const h = new Array(NH);
  for (let i = 0; i < NH; i++) h[i] = cnt[i] >= 2 ? sum[i] / cnt[i] : null;
  return { measure: m, h };
}

// Previous-runs rain at the grid points: day0..day5, each an array over [START, END] (section 2).
// `out` keeps what has arrived, so a run stopped by Open-Meteo's daily limit resumes where it stopped.
async function fetchRain(grid, log = () => {}, chunk = 8, out = []) {
  const vars = ["precipitation", ...[1, 2, 3, 4, 5].map(n => `precipitation_previous_day${n}`)];
  for (let c = out.length; c < grid.length; c += chunk) {
    const pts = grid.slice(c, c + chunk);
    const url = "https://previous-runs-api.open-meteo.com/v1/forecast?latitude=" + pts.map(p => p[0]).join(",") +
      "&longitude=" + pts.map(p => p[1]).join(",") + "&hourly=" + vars.join(",") + "&models=best_match&timezone=UTC" +
      `&start_date=${BT.START.slice(0, 10)}&end_date=${BT.END.slice(0, 10)}`;
    let j = await getJson(url);
    if (!Array.isArray(j)) j = [j];
    for (const loc of j) {
      const t0 = loc.hourly.time[0].slice(0, 13);
      if (t0 !== BT.START) throw new Error("rain starts at " + t0);
      out.push(vars.map(v => loc.hourly[v].slice(0, NH)));
    }
    log(`rain ${c + pts.length}/${grid.length}`);
    await new Promise(z => setTimeout(z, 1500));
  }
  return out;   // [point][series 0..5][hour]
}

// `store` keeps what has arrived ({levels, rain}); call again with the same store to resume.
async function fetchData(grid, log = () => {}, store = {}) {
  store.levels ||= {}; store.rain ||= [];
  for (const id of BT.GAUGES) if (!store.levels[id]) store.levels[id] = await fetchLevels(id, log);
  await fetchRain(grid, log, 8, store.rain);
  store.fetched = new Date().toISOString();
  return store;
}

// Catchment-mean rain for one gauge: six series. Missing day0 counts as 0 (counted); missing forecast stays null.
function gaugeRain(grid, rain, id) {
  const pts = grid.map((p, i) => (p[2].includes(id) ? i : -1)).filter(i => i >= 0);
  const series = [];
  let day0Gaps = 0;
  for (let s = 0; s < 6; s++) {
    const a = new Array(NH);
    for (let t = 0; t < NH; t++) {
      let sum = 0, k = 0;
      for (const i of pts) { const v = rain[i][s][t]; if (v != null) { sum += v; k++; } }
      a[t] = k ? sum / k : null;
      if (s === 0 && a[t] == null) { a[t] = 0; day0Gaps++; }
    }
    series.push(a);
  }
  return { series, day0Gaps, points: pts.length };
}

// ---------------------------------------------------------------- model runs
// A model: {p: {lag, kq, ks, wet}, b: [h0, aq, as, ad], wMean}. Continuous states on day0 rain.
function states(P, model) {
  const { p, wMean } = model, n = P.length, d = Math.exp(-1 / TM.KW);
  const dq = Math.exp(-1 / p.kq), ds = Math.exp(-1 / p.ks);
  const W = new Float64Array(n), Sq = new Float64Array(n), Ss = new Float64Array(n);
  let w = 0, q = 0, s = 0;
  for (let t = 0; t < n; t++) { w = w * d + (P[t] || 0); W[t] = w; }
  for (let t = 0; t < n; t++) {
    const src = t - p.lag;
    let e = src >= 0 ? (P[src] || 0) : 0;
    if (p.wet && src >= 0) e *= W[src] / wMean;
    q = q * dq + e; s = s * ds + e; Sq[t] = q; Ss[t] = s;
  }
  return { W, Sq, Ss };
}
const level = (model, q, s, t) => model.b[0] + model.b[1] * q + model.b[2] * s + model.b[3] * Math.exp(-t / model.p.ks);

// Physics forecast from issue t, leads 1..H, with issue-time rain. null if any forecast rain is missing.
function forecastPhysics(model, st, R, t, H) {
  const { p, wMean } = model, d = Math.exp(-1 / TM.KW);
  const dq = Math.exp(-1 / p.kq), ds = Math.exp(-1 / p.ks);
  const Pf = new Float64Array(H + 1), Wf = new Float64Array(H + 1);
  let w = st.W[t];
  for (let k = 1; k <= H; k++) {
    if (t + k >= NH) return null;
    const v = R.series[Math.ceil(k / 24)][t + k];
    if (v == null) return null;
    Pf[k] = v; w = w * d + v; Wf[k] = w;
  }
  const out = new Float64Array(H + 1);
  let q = st.Sq[t], s = st.Ss[t];
  out[0] = level(model, q, s, t);
  for (let k = 1; k <= H; k++) {
    const src = t + k - p.lag;           // hour whose rain enters now
    let e, W;
    if (src <= t) { e = src >= 0 ? R.series[0][src] : 0; W = src >= 0 ? st.W[src] : 0; } else { e = Pf[src - t]; W = Wf[src - t]; }
    if (p.wet) e *= W / wMean;
    q = q * dq + e; s = s * ds + e;
    out[k] = level(model, q, s, t + k);
  }
  return out;
}

function interpBeta(pairs, l) {
  if (l <= pairs[0][0]) return pairs[0][1];
  for (let i = 1; i < pairs.length; i++) if (l <= pairs[i][0]) {
    const [a, va] = pairs[i - 1], [b, vb] = pairs[i];
    return va + (vb - va) * (l - a) / (b - a);
  }
  return pairs[pairs.length - 1][1];
}

// Pool-adjacent-violators for a non-increasing fit, equal weights.
function pavaDecreasing(y) {
  const blocks = [];
  for (const v of y) {
    blocks.push({ s: v, n: 1 });
    while (blocks.length > 1 && blocks[blocks.length - 2].s / blocks[blocks.length - 2].n < blocks[blocks.length - 1].s / blocks[blocks.length - 1].n) {
      const b = blocks.pop(); blocks[blocks.length - 1].s += b.s; blocks[blocks.length - 1].n += b.n;
    }
  }
  return blocks.flatMap(b => Array(b.n).fill(b.s / b.n));
}

function issuesBetween(from, to, h) {
  const out = [];
  for (let t = idx(from); t <= idx(to); t += 12) if (h[t] != null && (keyOf(t).endsWith("T00") || keyOf(t).endsWith("T12"))) out.push(t);
  return out;
}

const q = (a, f) => TM.quantile(a, f);

// Fit HY1 for one gauge on the calibration period only (section 4).
function fitHY1(h, R) {
  const end = idx(BT.CAL_TO);
  const P = R.series[0].slice(0, end + 1), hh = h.slice(0, end + 1);
  const rows = [];
  for (let t = idx(BT.FIT_FROM); t <= end; t++) if (hh[t] != null) rows.push(t);
  const fit = TM.fitPhysics(P, hh, rows, { ks: BT.KS_HY1 });
  const model = { p: fit.p, b: fit.b, wMean: fit.wMean, rmse_fit_m: fit.rmse, n_fit_hours: rows.length };
  const st = states(R.series[0], model);
  const issues = issuesBetween(BT.CAL_FROM, BT.CAL_TO, h);
  const num = new Float64Array(BT.H + 1), den = new Float64Array(BT.H + 1);
  const fcs = new Map();
  for (const t of issues) {
    const f = forecastPhysics(model, st, R, t, BT.H);
    if (!f) continue;
    fcs.set(t, f);
    const r0 = h[t] - f[0];
    for (let l = 1; l <= BT.H; l++) {
      if (t + l > end || h[t + l] == null) continue;   // calibration targets only
      num[l] += r0 * (h[t + l] - f[l]); den[l] += r0 * r0;
    }
  }
  const raw = [];
  for (let l = 1; l <= BT.H; l++) raw.push(den[l] > 0 ? Math.max(0, Math.min(1.2, num[l] / den[l])) : 0);
  const beta = pavaDecreasing(raw);
  const errs = Object.fromEntries(BT.LEADS.map(l => [l, []]));
  for (const [t, f] of fcs) for (const l of BT.LEADS) {
    if (t + l > end || h[t + l] == null) continue;
    errs[l].push(h[t + l] - (f[l] + beta[l - 1] * (h[t] - f[0])));
  }
  model.beta = BT.LEADS.map(l => [l, +beta[l - 1].toFixed(4)]);
  model.beta_all = beta.map(v => +v.toFixed(4));
  model.beta_raw = raw.map(v => +v.toFixed(4));
  model.q10 = BT.LEADS.map(l => [l, +q(errs[l], 0.1).toFixed(4)]);
  model.q90 = BT.LEADS.map(l => [l, +q(errs[l], 0.9).toFixed(4)]);
  model.n_cal_issues = fcs.size;
  return model;
}

function hy0Model(m) { return { p: m.params, b: m.line, wMean: m.wMean, beta: m.beta, q10: m.q10, q90: m.q90 }; }

// ---------------------------------------------------------------- classification
function regimes(h, thr) {
  const n = h.length, reg = new Array(n).fill(null), peaks = [];
  for (let t = 0; t < n; t++) {
    if (h[t] == null || h[t] <= thr) continue;
    let top = true;
    for (let k = Math.max(0, t - 24); k <= Math.min(n - 1, t + 24); k++) if (k !== t && h[k] != null && (h[k] > h[t] || (h[k] === h[t] && k < t))) { top = false; break; }
    if (top) peaks.push(t);
  }
  const nearPeak = new Uint8Array(n);
  for (const p of peaks) for (let k = Math.max(0, p - 3); k <= Math.min(n - 1, p + 3); k++) nearPeak[k] = 1;
  for (let t = 3; t < n; t++) {
    if (h[t] == null) continue;
    if (nearPeak[t]) { reg[t] = "peak"; continue; }
    if (h[t - 3] == null) continue;
    const d = h[t] - h[t - 3];
    reg[t] = d > 0.02 ? "rising" : d < -0.02 ? "falling" : "steady";
  }
  return { reg, peaks };
}

// ---------------------------------------------------------------- the run
function rng(seed) { let s = seed >>> 0; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }

function run(data, grid, frozen, opts = {}) {
  const galileo = opts.galileo || null;   // {gauge: {issueKey: {lead: level}}}
  const CANDS = ["PERS", "PH0", "HY0", "PH1", "HY1", ...(galileo ? ["GAL"] : [])];
  const REGS = ["all", "rising", "peak", "falling", "steady"];
  const testIssuesFrom = idx(BT.TEST_FROM), testTo = idx(BT.TEST_TO);
  // per week, lead, regime, candidate: sse, sae, n   (all candidates on the same targets)
  const acc = new Map();
  const cell = (w, l, r) => { const k = `${w}|${l}|${r}`; if (!acc.has(k)) acc.set(k, Object.fromEntries(CANDS.map(c => [c, [0, 0, 0]]))); return acc.get(k); };
  const cover = {};    // cand|lead -> [inside, below, above, width_sum, n]
  const perGauge = {}; // gauge -> lead -> cand -> [sse, n]
  const peakRows = []; const fitted = {}; const audit = {};
  for (const id of BT.GAUGES) {
    const h = data.levels[id].h, R = gaugeRain(grid, data.rain, id);
    const m0 = hy0Model(frozen.models.HY0[id]), m1 = fitHY1(h, R);
    fitted[id] = m1;
    const s0 = states(R.series[0], m0), s1 = states(R.series[0], m1);
    const calLv = h.slice(idx(BT.CAL_FROM), idx(BT.CAL_TO) + 1).filter(v => v != null);
    const thr = q(calLv, 0.95);
    const { reg, peaks } = regimes(h, thr);
    const issues = issuesBetween(BT.TEST_FROM, BT.TEST_TO, h);
    let dropped = 0;
    const fcByIssue = new Map();
    perGauge[id] = Object.fromEntries(BT.LEADS.map(l => [l, Object.fromEntries(CANDS.map(c => [c, [0, 0]]))]));
    for (const t of issues) {
      const f0 = forecastPhysics(m0, s0, R, t, BT.H), f1 = forecastPhysics(m1, s1, R, t, BT.H);
      if (!f0 || !f1) { dropped++; continue; }
      const r0 = h[t] - f0[0], r1 = h[t] - f1[0];
      const pred = l => {
        const o = { PERS: h[t], PH0: f0[l], HY0: f0[l] + interpBeta(m0.beta, l) * r0, PH1: f1[l], HY1: f1[l] + m1.beta_all[l - 1] * r1 };
        if (galileo) { const g = ((galileo[id] || {})[keyOf(t)] || {})[l]; o.GAL = g == null ? null : g; }
        return o;
      };
      fcByIssue.set(t, pred);
      const week = Math.floor((t - testIssuesFrom) / 168);
      for (const l of BT.LEADS) {
        const u = t + l;
        if (u > testTo || h[u] == null) continue;
        const p = pred(l);
        if (CANDS.some(c => p[c] == null)) continue;
        for (const r of ["all", reg[u]]) {
          if (!r) continue;
          const c = cell(week, l, r);
          for (const k of CANDS) { const e = h[u] - p[k]; c[k][0] += e * e; c[k][1] += Math.abs(e); c[k][2]++; }
        }
        for (const k of CANDS) { const e = h[u] - p[k]; perGauge[id][l][k][0] += e * e; perGauge[id][l][k][1]++; }
        for (const [k, mm] of [["HY0", m0], ["HY1", m1]]) {
          // HY0 as the prototype applied its quantiles (never excluding the middle estimate); HY1 as the rules say
          const a = interpBeta(mm.q10, l), z90 = interpBeta(mm.q90, l);
          const lo = p[k] + (k === "HY0" ? Math.min(0, a) : a), hi = p[k] + (k === "HY0" ? Math.max(0, z90) : z90);
          const z = cover[`${k}|${l}`] ||= [0, 0, 0, 0, 0];
          if (h[u] < lo) z[1]++; else if (h[u] > hi) z[2]++; else z[0]++;
          z[3] += hi - lo; z[4]++;
        }
      }
    }
    // storm peaks in the test period
    for (const pk of peaks) {
      if (pk < testIssuesFrom || pk > testTo) continue;
      for (const L of BT.PEAK_LEADS) {
        let t = pk - L; while (t >= testIssuesFrom && !fcByIssue.has(t)) t--;
        if (t < testIssuesFrom || pk - t > L + 12) continue;
        const pred = fcByIssue.get(t);
        const row = { gauge: id, peak: keyOf(pk), lead: L, obs: h[pk] };
        for (const k of CANDS) {
          let mx = -Infinity;
          for (let u = Math.max(t + 1, pk - 6); u <= Math.min(t + BT.H, pk + 6); u++) { const v = pred(u - t)[k]; if (v != null && v > mx) mx = v; }
          row[k] = mx === -Infinity ? null : mx - h[pk];
        }
        peakRows.push(row);
      }
    }
    audit[id] = { day0_gaps: R.day0Gaps, rain_points: R.points, test_issues: issues.length, dropped_issues: dropped,
      peak_threshold_m: +thr.toFixed(3), test_peaks: peaks.filter(p => p >= testIssuesFrom && p <= testTo).length };
  }
  // pooled scores and bootstrap intervals
  const weeks = [...new Set([...acc.keys()].map(k => +k.split("|")[0]))].sort((a, b) => a - b);
  const pooled = {}, comps = {};
  const PAIRS = [["HY1", "PERS"], ["HY1", "PH1"], ["HY1", "HY0"], ["HY0", "PERS"], ...(galileo ? [["GAL", "HY1"]] : [])];
  const rand = rng(BT.SEED);
  const draws = Array.from({ length: BT.BOOT }, () => weeks.map(() => weeks[Math.floor(rand() * weeks.length)]));
  for (const l of BT.LEADS) for (const r of REGS) {
    const tot = Object.fromEntries(CANDS.map(c => [c, [0, 0, 0]]));
    for (const w of weeks) { const c = acc.get(`${w}|${l}|${r}`); if (c) for (const k of CANDS) for (let j = 0; j < 3; j++) tot[k][j] += c[k][j]; }
    const n = tot.PERS[2];
    pooled[`${l}|${r}`] = { n, ...Object.fromEntries(CANDS.map(k => [k, n ? [+Math.sqrt(tot[k][0] / n).toFixed(4), +(tot[k][1] / n).toFixed(4)] : null])) };
    if (!n) continue;
    for (const [a, b] of PAIRS) {
      const diffs = [];
      for (const dr of draws) {
        let sa = 0, sb = 0, nn = 0;
        for (const w of dr) { const c = acc.get(`${w}|${l}|${r}`); if (c) { sa += c[a][0]; sb += c[b][0]; nn += c[a][2]; } }
        if (nn) diffs.push(Math.sqrt(sa / nn) - Math.sqrt(sb / nn));
      }
      const est = Math.sqrt(tot[a][0] / n) - Math.sqrt(tot[b][0] / n);
      comps[`${a}-${b}|${l}|${r}`] = [+est.toFixed(4), +q(diffs, 0.025).toFixed(4), +q(diffs, 0.975).toFixed(4)];
    }
  }
  const coverage = Object.fromEntries(Object.entries(cover).map(([k, z]) => [k, { n: z[4], inside: +(z[0] / z[4]).toFixed(3), below: +(z[1] / z[4]).toFixed(3), above: +(z[2] / z[4]).toFixed(3), width_m: +(z[3] / z[4]).toFixed(3) }]));
  const peaksOut = {};
  for (const L of BT.PEAK_LEADS) {
    const rows = peakRows.filter(r => r.lead === L);
    peaksOut[L] = { n: rows.length, ...Object.fromEntries(CANDS.map(k => {
      const e = rows.map(r => r[k]).filter(v => v != null);
      return [k, e.length ? [+q(e, 0.5).toFixed(3), +(e.reduce((a, b) => a + Math.abs(b), 0) / e.length).toFixed(3)] : null];
    })) };
  }
  const gaugeRmse = Object.fromEntries(Object.entries(perGauge).map(([id, byL]) => [id, Object.fromEntries(Object.entries(byL).map(([l, byC]) =>
    [l, Object.fromEntries(Object.entries(byC).map(([c, [s, n]]) => [c, n ? +Math.sqrt(s / n).toFixed(4) : null]))]))]));
  return { rules: "docs/RIVER-TWIN-PHASE2-2026-12.md", candidates: CANDS, pooled, comparisons: comps, coverage, peaks: peaksOut,
    per_gauge_rmse: gaugeRmse, audit, hy1: fitted, weeks: weeks.length };
}

// Flood-peak travel between neighbouring gauges on the calibration period (section 9): for each storm peak at the
// upper gauge, the highest level at the lower gauge 0 to 48 hours later.
function peakTravel(data, distOut) {
  const out = [];
  const ids = BT.GAUGES;
  for (let i = 0; i + 1 < ids.length; i++) {
    const up = data.levels[ids[i]].h, dn = data.levels[ids[i + 1]].h;
    const lv = up.slice(idx(BT.CAL_FROM), idx(BT.CAL_TO) + 1).filter(v => v != null);
    const thr = q(lv, 0.95);
    const { peaks } = regimes(up, thr);
    const dist = distOut[ids[i]] - distOut[ids[i + 1]];
    for (const p of peaks) {
      if (p < idx(BT.CAL_FROM) || p > idx(BT.CAL_TO)) continue;
      let best = -1, bv = -Infinity;
      for (let k = p; k <= Math.min(dn.length - 1, p + 48); k++) if (dn[k] != null && dn[k] > bv) { bv = dn[k]; best = k; }
      if (best < 0 || best === p + 48) continue;
      out.push({ up: ids[i], down: ids[i + 1], peak: keyOf(p), level_up: +up[p].toFixed(3), hours: best - p, dist_m: dist,
        speed_ms: best > p ? +(dist / ((best - p) * 3600)).toFixed(3) : null });
    }
  }
  return out;
}

const RiverTwinBacktest = { BT, idx, keyOf, fetchData, fetchLevels, fetchRain, gaugeRain, states, forecastPhysics, pavaDecreasing,
  fitHY1, regimes, run, peakTravel, interpBeta };
if (typeof module !== "undefined") module.exports = RiverTwinBacktest;
if (typeof window !== "undefined") window.RiverTwinBacktest = RiverTwinBacktest;
