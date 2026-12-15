// Builds the Wharfe twin's model part from raw inputs: hourly gauge levels, hourly rain on a 0.05-degree grid
// (Open-Meteo, past and forecast), Open-Meteo's ECMWF ensemble rain, and Environment Agency rain gauge readings.
//
// Runs anywhere `fetch` exists (Node 18 or later, or a browser page). `fetchInputs` reads the sources;
// `buildModelPart` fits and forecasts from what it read. The overflow records and the river geometry are added by
// prepare_snapshot.py, which reads the build's own state release and the OS Open Rivers network.
//
// Licences: EA flood-monitoring API, Open Government Licence v3.0; Open-Meteo, CC BY 4.0 (data from ECMWF and the
// national weather services Open-Meteo lists).

/* global TwinModel */
const M = (typeof TwinModel !== "undefined") ? TwinModel : require("./twin_model.js");

const EA = "https://environment.data.gov.uk/flood-monitoring";
const LEADS_SCORED = [3, 6, 12, 24, 48, 72, 96, 120];
const HORIZON = 120;   // hours ahead shown
const BACK = 72;       // hours back shown

function hourKey(ms) { return new Date(ms).toISOString().slice(0, 13); }

async function getJson(url, tries = 4) {
  for (let i = 0; i < tries; i++) {
    const r = await fetch(url);
    const t = await r.text();
    if (t.trim().startsWith("{") || t.trim().startsWith("[")) return JSON.parse(t);
    await new Promise(z => setTimeout(z, 1500 * (i + 1)));
  }
  throw new Error("no JSON from " + url);
}

// cfg: {gauges: [{id, measure}], grid: [[lat, lon, [gauge ids]]], rainGaugeIds: [...], days: 30}
async function fetchInputs(cfg) {
  const since = new Date(Date.now() - cfg.days * 86400e3).toISOString().slice(0, 19) + "Z";
  const levels = {};
  for (const g of cfg.gauges) {
    const r = await getJson(`${EA}/id/measures/${g.measure}/readings?_sorted&_limit=10000&since=${since}`);
    const h = {};
    for (const x of r.items) if (typeof x.value === "number") (h[x.dateTime.slice(0, 13)] ||= []).push(x.value);
    levels[g.id] = Object.fromEntries(Object.entries(h).map(([k, v]) => [k, v.reduce((a, b) => a + b, 0) / v.length]));
  }
  const lat = cfg.grid.map(p => p[0]).join(","), lon = cfg.grid.map(p => p[1]).join(",");
  const det = await getJson(`https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&hourly=precipitation&past_days=${cfg.days}&forecast_days=6&timezone=UTC`);
  const ens = await getJson(`https://ensemble-api.open-meteo.com/v1/ensemble?latitude=${lat}&longitude=${lon}&hourly=precipitation&models=ecmwf_ifs025&forecast_days=6&timezone=UTC`);
  const rainGauges = {};
  for (const id of cfg.rainGaugeIds) {
    const r = await getJson(`${EA}/id/stations/${id}/readings?_sorted&_limit=2000&parameter=rainfall&since=${new Date(Date.now() - 4 * 86400e3).toISOString().slice(0, 19)}Z`);
    const h = {};
    for (const x of r.items) if (typeof x.value === "number") h[x.dateTime.slice(0, 13)] = (h[x.dateTime.slice(0, 13)] || 0) + x.value;
    rainGauges[id] = h;
  }
  return { levels, det: Array.isArray(det) ? det : [det], ens: Array.isArray(ens) ? ens : [ens], rainGauges, fetched: new Date().toISOString() };
}

// Mean of the grid points that drain to a gauge, hour by hour, for one series accessor.
function catchmentMean(grid, gaugeId, get, n) {
  const idx = grid.map((p, i) => (p[2].includes(gaugeId) ? i : -1)).filter(i => i >= 0);
  const out = new Array(n).fill(null);
  for (let t = 0; t < n; t++) {
    let s = 0, k = 0;
    for (const i of idx) { const v = get(i, t); if (v != null) { s += v; k++; } }
    out[t] = k ? s / k : null;
  }
  return out;
}

function interpLeadErr(scores, l, key) {
  const ls = LEADS_SCORED.filter(x => scores[x] && scores[x][key] != null);
  if (!ls.length) return 0;
  if (l <= ls[0]) return scores[ls[0]][key];
  for (let i = 1; i < ls.length; i++) {
    if (l <= ls[i]) {
      const a = ls[i - 1], b = ls[i], f = (l - a) / (b - a);
      return scores[a][key] * (1 - f) + scores[b][key] * f;
    }
  }
  return scores[ls[ls.length - 1]][key];
}

// inputs: output of fetchInputs. cfg as for fetchInputs, plus testDays (default 10).
function buildModelPart(inputs, cfg) {
  const time = inputs.det[0].hourly.time.map(s => s.slice(0, 13));
  const n = time.length;
  // "now": the last hour every gauge has a level for
  let N = -1;
  for (let t = n - 1; t >= 0 && N < 0; t--) if (cfg.gauges.every(g => inputs.levels[g.id] && inputs.levels[g.id][time[t]] != null)) N = t;
  if (N < 0) throw new Error("no hour with every gauge");
  const testStart = N - (cfg.testDays || 10) * 24;
  const spin = 120;

  // ensemble members, aligned to `time`
  const ensTime = inputs.ens[0].hourly.time.map(s => s.slice(0, 13));
  const memberKeys = Object.keys(inputs.ens[0].hourly).filter(k => k.startsWith("precipitation"));
  const ensPos = Object.fromEntries(ensTime.map((k, j) => [k, j]));
  const ensIdx = time.map(k => (ensPos[k] == null ? -1 : ensPos[k]));

  const gauges = [];
  for (const g of cfg.gauges) {
    const h = time.map(k => (inputs.levels[g.id] && inputs.levels[g.id][k] != null ? inputs.levels[g.id][k] : null));
    for (let t = N + 1; t < n; t++) h[t] = null;   // nothing after now counts as observed
    const P = catchmentMean(cfg.grid, g.id, (i, t) => inputs.det[i].hourly.precipitation[t], n).map(v => v || 0);
    const fitRows = [];
    for (let t = spin; t < testStart; t++) if (h[t] != null) fitRows.push(t);
    const model = M.fitPhysics(P, h, fitRows);
    const phys = M.physicsSeries(P, model);
    const trainIssues = [], testIssues = [];
    for (let T = spin; T + HORIZON < testStart; T += 3) if (h[T] != null) trainIssues.push(T);
    for (let T = testStart; T < N; T += 3) if (h[T] != null) testIssues.push(T);
    const beta = M.fitCorrection(h, phys, trainIssues, HORIZON);
    const scores = M.scoreLeads(h, phys, beta, testIssues, LEADS_SCORED);
    const trainScores = M.scoreLeads(h, phys, beta, trainIssues, LEADS_SCORED);

    // forecast from N: each ensemble member's rain after N, analysed rain up to N
    const rN = h[N] - phys[N];
    const members = memberKeys.map(key => {
      const Pm = P.slice();
      const mean = catchmentMean(cfg.grid, g.id, (i, t) => {
        const j = ensIdx[t];
        return j >= 0 ? inputs.ens[i].hourly[key][j] : null;
      }, n);
      for (let t = N + 1; t < n; t++) if (mean[t] != null) Pm[t] = mean[t];
      const ph = M.physicsSeries(Pm, model);
      return { P: Pm, lev: Array.from({ length: HORIZON }, (_, i) => { const l = i + 1, t = N + l; return t < n ? ph[t] + beta[l] * rN : null; }) };
    });
    const fc = { p10: [], p50: [], p90: [], ens_p10: [], ens_p90: [] };
    for (let i = 0; i < HORIZON; i++) {
      const l = i + 1;
      const vals = members.map(m => m.lev[i]).filter(v => v != null);
      if (!vals.length) { for (const k in fc) fc[k].push(null); continue; }
      const med = M.quantile(vals, 0.5), lo = M.quantile(vals, 0.1), hi = M.quantile(vals, 0.9);
      const eLo = Math.min(0, interpLeadErr(scores, l, "hybrid_q10")), eHi = Math.max(0, interpLeadErr(scores, l, "hybrid_q90"));
      fc.p50.push(+med.toFixed(3)); fc.p10.push(+(lo + eLo).toFixed(3)); fc.p90.push(+(hi + eHi).toFixed(3));
      fc.ens_p10.push(+lo.toFixed(3)); fc.ens_p90.push(+hi.toFixed(3));
    }
    // catchment rain: analysed before N, ensemble quantiles after
    const rain = { p50: [], p10: [], p90: [] };
    for (let t = N - BACK + 1; t <= N + HORIZON; t++) {
      if (t <= N) { const v = +(P[t] || 0).toFixed(2); rain.p50.push(v); rain.p10.push(v); rain.p90.push(v); continue; }
      const vals = members.map(m => m.P[t]);
      rain.p50.push(+M.quantile(vals, 0.5).toFixed(2)); rain.p10.push(+M.quantile(vals, 0.1).toFixed(2)); rain.p90.push(+M.quantile(vals, 0.9).toFixed(2));
    }
    gauges.push({
      id: g.id,
      obs: h.slice(N - BACK + 1, N + 1).map(v => (v == null ? null : +v.toFixed(3))),
      // the fitted model over the shown past, for comparison only (it saw rain, not this level)
      model_past: phys.slice(N - BACK + 1, N + 1).map(v => +v.toFixed(3)),
      fc, rain,
      fit: { params: model.p, line: model.b.map(v => +v.toPrecision(4)), rmse_fit_m: +model.rmse.toFixed(4), n_fit_hours: fitRows.length },
      correction_beta: [1, 3, 6, 12, 24, 48, 72, 96, 120].map(l => [l, +beta[l].toFixed(3)]),
      scores_test: scores, scores_train: trainScores,
      n_test_issues: testIssues.length, n_train_issues: trainIssues.length,
    });
  }

  // rain field on the grid: 3-hour totals, analysed up to N, Open-Meteo best-match forecast after
  const field = [];
  for (let t = N - BACK + 3; t <= N + HORIZON; t += 3) {
    field.push(cfg.grid.map((_, i) => {
      let s = 0; for (let k = t - 2; k <= t; k++) s += inputs.det[i].hourly.precipitation[k] || 0;
      return Math.round(s * 10);
    }));
  }
  // EA rain gauges: hourly totals over the shown past
  const rg = {};
  for (const [id, hh] of Object.entries(inputs.rainGauges)) {
    rg[id] = Array.from({ length: BACK }, (_, i) => { const k = time[N - BACK + 1 + i]; return hh[k] == null ? null : +hh[k].toFixed(1); });
  }
  return {
    now: time[N] + ":00Z", start: time[N - BACK + 1] + ":00Z", hours_back: BACK, hours_ahead: HORIZON,
    record_start: time[0] + ":00Z", test_start: time[testStart] + ":00Z", fetched: inputs.fetched,
    ensemble_members: memberKeys.length, leads_scored: LEADS_SCORED,
    gauges, rain_field_3h_tenths_mm: field, rain_gauges: rg,
  };
}

const TwinBuild = { fetchInputs, buildModelPart, catchmentMean, LEADS_SCORED };
if (typeof module !== "undefined") module.exports = TwinBuild;
if (typeof window !== "undefined") window.TwinBuild = TwinBuild;
