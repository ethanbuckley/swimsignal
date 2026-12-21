// Galileo Explorer (research prototype): one river, eight layers, one time slider.
// Reads the Wharfe twin snapshot (../river-twin/data/), the Explorer's layer file and a Sentinel-2 image (data/).
// Rules for every value live in explorer_model.js; this file only draws. Measured, rated, estimated, forecast,
// published and hindsight values each have one style, used everywhere (see the "How to read every value" card).
"use strict";

const Q = new URLSearchParams(location.search);
// Everything the page shows comes through one manifest: which snapshot, which layer file, which satellite image,
// and (for a replay) the guided tour. A live version swaps the manifest, not the page.
const MANIFEST = Q.get("manifest") || "data/replay-wharfe-2026-12.json";
let TWIN, XDATA, SAT, MAN;
const NS = "http://www.w3.org/2000/svg";
const EM = window.ExplorerModel;

const LAYERS = [
  ["rain", "Rainfall"], ["flow", "River flow"], ["level", "Water level"], ["overflow", "Overflow activity"],
  ["quality", "Water quality"], ["satellite", "Satellite"], ["confidence", "Confidence"], ["compare", "Model comparison"],
];
const $ = id => document.getElementById(id);
const el = (tag, attrs = {}, parent) => {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
};
const fmtH = ms => new Date(ms).toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/London" });
const fmtQ = v => (v == null ? "no value" : v >= 10 ? `${v.toFixed(0)} m³/s` : v >= 1 ? `${v.toFixed(1)} m³/s` : `${v.toFixed(2)} m³/s`);

let S, X, SATM, ax, startMs, nowMs, proj, hour, timer = null;
let layer = "flow", sel = { type: "station", id: "F2002" };
// Which estimate the flow layer draws on unmeasured reaches: area ratio (hourly) or Galileo's spatial model (daily).
let est = Q.get("est") === "spatial" ? "spatial" : "ratio";
const spatialOn = () => layer === "flow" && est === "spatial" && X.spatial;
const over = { ov: true, places: true, gauges: true, rain: false };

// ---------------------------------------------------------------- shared rules from the twin
function band(level, g) {
  if (level == null) return null;
  const f = (level - g.typical_low) / (g.typical_high - g.typical_low);
  return f < 0.15 ? "low" : f < 0.6 ? "usual" : f <= 1.0 ? "high" : "vhigh";
}
const BAND_COL = { low: "var(--lv-low)", usual: "var(--lv-usual)", high: "var(--lv-high)", vhigh: "var(--lv-vhigh)" };
const BAND_WORD = { low: "low", usual: "usual", high: "high", vhigh: "very high" };
function levelAt(id, i) {
  const m = S.modelBy[id];
  if (i <= ax.NOW_I) return { v: m.obs[i], kind: m.obs[i] == null ? "none" : "measured" };
  const l = i - ax.NOW_I - 1;
  const after = X.levels_after[id] ? X.levels_after[id][l] : null;
  return { v: m.p50[l], lo: m.p10[l], hi: m.p90[l], kind: "forecast", after };
}
function overflowState(o, t) {   // "on", "off", "offline", or "none" (no observation: future)
  if (t > nowMs) return "none";
  for (const [a, b, kind] of o.events) {
    const s = Date.parse(a), e = b ? Date.parse(b) : (kind === "running" ? nowMs + 1 : s + 15 * 60e3);
    if (s <= t && t < Math.max(e, s + 15 * 60e3)) return "on";
  }
  return o.status_now === -1 && t > nowMs - 3600e3 ? "offline" : "off";
}
const RISK_COL = { low: "var(--risk-low)", moderate: "var(--risk-mod)", high: "var(--risk-high)", "very high": "var(--risk-vhigh)" };
const RISK_N = { low: 0, moderate: 1, high: 2, "very high": 3 };
const CONF_COL = { station: "var(--meas)", higher: "var(--conf-hi)", medium: "var(--conf-mid)", lower: "var(--conf-lo)", none: "var(--conf-none)" };
const CONF_WORD = { station: "flow station on this reach", higher: "higher", medium: "medium", lower: "lower", none: "not estimated" };

// ---------------------------------------------------------------- projection (as the twin)
function makeProj(w, h, pad) {
  let x0 = 180, x1 = -180, y0 = 90, y1 = -90;
  for (const [lon, lat] of S.outline) { x0 = Math.min(x0, lon); x1 = Math.max(x1, lon); y0 = Math.min(y0, lat); y1 = Math.max(y1, lat); }
  const k = Math.cos((y0 + y1) / 2 * Math.PI / 180);
  const sx = (w - 2 * pad) / ((x1 - x0) * k), sy = (h - 2 * pad) / (y1 - y0), s = Math.min(sx, sy);
  const ox = (w - (x1 - x0) * k * s) / 2, oy = (h - (y1 - y0) * s) / 2;
  return { p: (lon, lat) => [ox + (lon - x0) * k * s, oy + (y1 - lat) * s], s, k };
}
const pts = c => c.map(([lon, lat]) => proj.p(lon, lat).map(v => v.toFixed(1)).join(",")).join(" ");

// ---------------------------------------------------------------- map
const G = {};
const LABEL_AT = { F1906: [-14, -8, "end"], F1903: [-12, -14, "end"], F1902: [8, 26, "start"], L2009: [0, 30, "middle"], L2008: [0, -18, "middle"], L2007: [0, 30, "middle"], L2005: [0, 30, "middle"], F2004: [8, -16, "start"], F2002: [-12, 26, "end"] };
function select(s) { sel = s; render(); }
function drawMap() {
  const svg = $("map"), W = 1000, H = 800;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  proj = makeProj(W, H, 30);
  const defs = el("defs", {}, svg);
  const hatch = el("pattern", { id: "hatch", width: 8, height: 8, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, defs);
  el("line", { x1: 0, y1: 0, x2: 0, y2: 8, stroke: "rgba(255,255,255,.55)", "stroke-width": 3 }, hatch);
  const clip = el("clipPath", { id: "catch" }, defs);
  el("polygon", { points: pts(S.outline) }, clip);
  G.base = el("polygon", { points: pts(S.outline), fill: "#eef3f1", stroke: "#c9d4d0", "stroke-width": 1.5 }, svg);
  // satellite image, placed by its longitude/latitude bounds on the same flat projection
  const [w, s, e, n] = SATM.bounds, [x0, y0] = proj.p(w, n), [x1, y1] = proj.p(e, s);
  G.sat = el("g", { "clip-path": "url(#catch)" }, svg);
  el("image", { href: SAT + ".jpg", x: x0, y: y0, width: x1 - x0, height: y1 - y0, preserveAspectRatio: "none", class: "sat-img" }, G.sat);
  el("polygon", { points: pts(S.outline), fill: "none", stroke: "#fff", "stroke-width": 2 }, G.sat);
  G.rain = el("g", { "clip-path": "url(#catch)" }, svg);
  const half = 0.025;
  G.cells = S.rain_grid.map(([lat, lon]) => {
    const [a, b] = proj.p(lon - half, lat + half), [c, d] = proj.p(lon + half, lat - half);
    const g = el("g", {}, G.rain);
    return { r: el("rect", { x: a, y: b, width: c - a, height: d - b }, g), h: el("rect", { x: a, y: b, width: c - a, height: d - b, fill: "url(#hatch)" }, g) };
  });
  G.rivers = el("g", { fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round" }, svg);
  G.hits = el("g", { fill: "none", stroke: "transparent", "stroke-width": 12, style: "cursor:pointer" }, svg);
  G.links = S.links.map((l, i) => {
    const p = el("polyline", { points: pts(l.c) }, G.rivers);
    const name = l.name || "Unnamed stream";
    const h = el("polyline", { points: pts(l.c), tabindex: 0, role: "button", "aria-label": `${name} (reach ${i})` }, G.hits);
    el("title", {}, h).textContent = name;
    h.addEventListener("click", () => select({ type: "link", id: i }));
    h.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { select({ type: "link", id: i }); e.preventDefault(); } });
    return p;
  });
  G.selLink = el("polyline", { fill: "none", stroke: "#e2622b", "stroke-width": 9, "stroke-opacity": 0.45, "stroke-linecap": "round", "pointer-events": "none" }, svg);
  G.places = el("g", {}, svg);
  const gaugeNames = new Set(S.gauges.map(g => g.label));
  for (const t of S.towns) {
    if (gaugeNames.has(t.name)) continue;
    const [x, y] = proj.p(t.lon, t.lat);
    el("text", { x: x - 8, y: t.name === "Grassington" ? y + 22 : y - 8, "text-anchor": "end", "font-size": 14, "font-style": "italic", fill: "#56666f", stroke: "#fff", "stroke-width": 3, "paint-order": "stroke" }, G.places).textContent = t.name;
  }
  G.placeMarks = {};
  for (const p of S.places) {
    const [x, y] = proj.p(p.lon, p.lat);
    const bw = p.kind === "bathing water";
    const grp = el("g", { style: "cursor:pointer", tabindex: 0, role: "button", "aria-label": p.name }, G.places);
    el("circle", { cx: x, cy: y, r: 30, fill: "transparent", stroke: "none" }, grp);   // bigger touch target on phones
    const m = bw ? el("rect", { x: x - 7, y: y - 7, width: 14, height: 14, transform: `rotate(45 ${x} ${y})`, "stroke-width": 2.5 }, grp)
      : el("circle", { cx: x, cy: y, r: 6, "stroke-width": 2.5 }, grp);
    el("title", {}, m).textContent = p.name;
    const lab = el("text", { x: x + 10, y: y - 8, "font-size": 12.5, "font-weight": 700, stroke: "#fff", "stroke-width": 3, "paint-order": "stroke" }, grp);
    grp.addEventListener("click", () => select({ type: "place", id: p.id }));
    grp.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { select({ type: "place", id: p.id }); e.preventDefault(); } });
    G.placeMarks[p.id] = { m, lab };
  }
  G.ov = el("g", {}, svg);
  G.ovMarks = S.overflows.map((o, i) => {
    const m = el("rect", { rx: 1.5, "stroke-width": 1.5, style: "cursor:pointer", tabindex: 0, role: "button", "aria-label": `Storm overflow ${o.id}` }, G.ov);
    el("title", {}, m).textContent = `Storm overflow ${o.id}, to ${o.watercourse}` + (o.snap_m > 100 ? ` (outlet ${o.snap_m} m from the mapped river: position approximate)` : "");
    m.addEventListener("click", () => select({ type: "overflow", id: i }));
    m.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { select({ type: "overflow", id: i }); e.preventDefault(); } });
    return m;
  });
  G.rg = el("g", {}, svg);
  G.rgMarks = S.rain_gauges.map(r => {
    const [x, y] = proj.p(r.lon, r.lat);
    const c = el("circle", { cx: x, cy: y, r: 5, fill: "#fff", stroke: "rgb(32,110,200)", "stroke-width": 2 }, G.rg);
    const t = el("text", { x: x + 7, y: y + 4, "font-size": 12, fill: "rgb(20,80,160)", stroke: "#fff", "stroke-width": 3, "paint-order": "stroke" }, G.rg);
    return { c, t, r, tt: el("title", {}, c) };
  });
  G.gauges = el("g", {}, svg);
  G.gMarks = {};
  for (const g of S.gauges) {
    const [x, y] = proj.p(g.lon, g.lat);
    const grp = el("g", { style: "cursor:pointer", tabindex: 0, role: "button", "aria-label": `Level gauge ${g.label}` }, G.gauges);
    el("circle", { cx: x, cy: y, r: 32, fill: "transparent", stroke: "none" }, grp);   // bigger touch target on phones
    const ring = el("circle", { cx: x, cy: y, r: 14, fill: "none", stroke: "#e2622b", "stroke-width": 3 }, grp);
    const c = el("circle", { cx: x, cy: y, r: 8.5, stroke: "#fff", "stroke-width": 2.5 }, grp);
    const [dx, dy, anc] = LABEL_AT[g.id] || [12, 18, "start"];
    const t = el("text", { x: x + dx, y: y + dy, "text-anchor": anc, "font-size": 14, "font-weight": 700, fill: "#0f1c23", stroke: "#fff", "stroke-width": 3, "paint-order": "stroke" }, grp);
    t.textContent = g.label;
    const sub = el("text", { x: x + dx, y: y + dy + 15, "text-anchor": anc, "font-size": 12, fill: "#0f1c23", stroke: "#fff", "stroke-width": 3, "paint-order": "stroke" }, grp);
    const go = () => select(spatialOn() && X.flow.stations[g.id] ? { type: "link", id: X.flow.stations[g.id].link }
      : layer === "flow" && X.flow.stations[g.id] ? { type: "station", id: g.id } : { type: "gauge", id: g.id });
    grp.addEventListener("click", go);
    grp.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { go(); e.preventDefault(); } });
    G.gMarks[g.id] = { c, ring, t, sub, x, y };
  }
  const px10 = 10000 / 111320 * proj.s;
  el("line", { x1: 40, y1: H - 30, x2: 40 + px10, y2: H - 30, stroke: "#56666f", "stroke-width": 3 }, svg);
  el("text", { x: 40, y: H - 38, "font-size": 13, fill: "#56666f" }, svg).textContent = "10 km";
}

function riverWidth(l) { return Math.max(1, Math.min(7, Math.sqrt(l.up / 1000) * 0.55)); }

function renderMap() {
  const t = startMs + hour * 3600e3, fc = hour > ax.NOW_I;
  const rainOver = over.rain && ["level", "flow", "overflow", "quality"].includes(layer);
  const showRain = layer === "rain" || rainOver, showSat = layer === "satellite";
  G.sat.style.display = showSat ? "" : "none";
  G.base.setAttribute("fill", showSat ? "#dfe6e3" : "#eef3f1");
  // ---- rain cells (rain layer; faint in level layer for context)
  G.rain.style.display = showRain ? "" : "none";
  if (showRain) {
    // 3-hour totals, blended between neighbouring frames so the rain moves smoothly when the replay plays
    const F3 = S.rain_field_3h, k0 = Math.min(F3.length - 1, Math.floor(hour / 3)), k1 = Math.min(F3.length - 1, k0 + 1), w = (hour % 3) / 3;
    const scale = rainOver ? 0.6 : 1;
    G.cells.forEach((c, i) => {
      const mm = (F3[k0][i] || 0) * (1 - w) + (F3[k1][i] || 0) * w, a = mm <= 0.05 ? 0 : scale * Math.min(0.75, 0.1 + Math.sqrt(mm) * 0.2);
      c.r.setAttribute("fill", `rgba(32,110,200,${a.toFixed(2)})`);
      c.h.style.display = fc && mm > 0 ? "" : "none";
    });
  }
  G.rg.style.display = layer === "rain" && !fc ? "" : "none";
  for (const m of G.rgMarks) {
    let s = 0, n = 0;
    for (let j = Math.max(0, hour - 2); j <= Math.min(hour, ax.BACK - 1); j++) { const v = m.r.hourly[j]; if (v != null) { s += v; n++; } }
    m.t.textContent = n && s >= 0.1 ? `${s.toFixed(1)} mm` : "";
    m.c.setAttribute("stroke-dasharray", n ? "" : "2 2");
    m.tt.textContent = `EA rain gauge ${m.r.id}: ${n ? s.toFixed(1) + " mm in the last 3 hours (measured)" : "no reading"}`;
  }
  // ---- rivers
  const F = X.flow;
  G.links.forEach((p, i) => {
    const l = S.links[i], fl = F.links[i];
    let stroke = "#9fb4c0", width = riverWidth(l), dash = "", op = 1;
    if (layer === "level") {
      const g = S.gaugeBy[l.gauge], b = band(levelAt(l.gauge, hour).v, g);
      stroke = b ? BAND_COL[b] : "#c3cbd0"; dash = fc ? "6 4" : "";
    } else if (spatialOn()) {
      const q = EM.spatialAt(X.spatial, fl, i, t, nowMs);
      if (q.v != null) { stroke = q.kind === "measured" ? "var(--meas)" : "var(--est)"; width = 0.8 + 11 * Math.sqrt(q.v / 120); op = 0.85; }
      else if (q.why === "regulated" || q.why === "small") { stroke = "var(--conf-none)"; width = 1.2; dash = "1 3"; }
      else { stroke = "#c9d6dd"; width = Math.max(1, riverWidth(l) * 0.8); }
    } else if (layer === "flow") {
      const q = EM.linkFlow(fl, hour, ax, F);
      if (q.v == null) { stroke = "var(--conf-none)"; width = 1.2; dash = "1 3"; }
      else { stroke = fc ? "var(--model)" : "var(--est)"; width = 0.8 + 11 * Math.sqrt(q.v / 120); dash = fc ? "6 4" : ""; op = 0.85; }
    } else if (layer === "confidence") {
      stroke = CONF_COL[EM.confidence(fl).cls]; width = Math.max(1.6, riverWidth(l));
    } else if (layer === "compare") {
      // Before now: how much the two donors disagree. After now the comparison that matters is forecast against
      // record at the gauges, so the rivers go quiet.
      if (fc) { stroke = "#c9d6dd"; width = Math.max(1.2, riverWidth(l) * 0.8); }
      else {
        const q = EM.linkFlow(fl, hour, ax, F), d = EM.disagreement(q.v, q.alt);
        stroke = d == null ? "var(--conf-none)" : d < 1.25 ? "#c9d6dd" : d < 1.6 ? "#e8b04a" : d < 2.5 ? "#d9722e" : "#a8321e";
        width = Math.max(1.6, riverWidth(l));
      }
    } else if (layer === "satellite") {
      stroke = "rgba(140,220,255,.9)"; width = Math.max(1, riverWidth(l) * 0.8);
    } else {
      stroke = "#9fb4c0";
    }
    p.setAttribute("stroke", stroke); p.setAttribute("stroke-width", width.toFixed(2));
    p.setAttribute("stroke-dasharray", dash); p.setAttribute("stroke-opacity", op);
  });
  if (sel.type === "link") { G.selLink.setAttribute("points", pts(S.links[sel.id].c)); G.selLink.style.display = ""; }
  else G.selLink.style.display = "none";
  // ---- gauges: level gauges, or flow stations in the flow layer
  G.gauges.style.display = over.gauges ? "" : "none";
  for (const g of S.gauges) {
    const m = G.gMarks[g.id], st = X.flow.stations[g.id];
    let fill = "#c3cbd0", dash = "", sub = "", vis = true, r = 8.5;
    if (layer === "flow") {
      if (st) {
        const q = EM.stationFlow(st, hour, ax);
        fill = q.kind === "forecast" ? "#fff" : q.kind === "rated" ? "var(--rated)" : "var(--meas)";
        dash = q.kind === "forecast" ? "3 2" : ""; r = 10;
        sub = q.kind === "forecast" ? `forecast ${fmtQ(q.v)}` : `${q.kind} ${fmtQ(q.v)}`;
        m.c.setAttribute("stroke", q.kind === "forecast" ? "var(--model)" : "#fff");
      } else vis = false;
    } else {
      m.c.setAttribute("stroke", "#fff");
      const lv = levelAt(g.id, hour), b = band(lv.v, g);
      if (layer === "level" || layer === "rain") { fill = b ? BAND_COL[b] : "#c3cbd0"; dash = fc ? "3 2" : ""; }
      if (layer === "level") sub = lv.v == null ? "" : fc ? `forecast ${lv.v.toFixed(2)} m` : `${lv.v.toFixed(2)} m`;
      if (layer === "confidence" && fc) { const w = (lv.hi - lv.lo) * 100; r = 5 + Math.min(16, w / 4); fill = "rgba(61,91,217,.25)"; sub = `range ${w.toFixed(0)} cm`; }
      if (layer === "compare") {
        const m0 = S.modelBy[g.id], after = X.levels_after[g.id] || [];
        const c = EM.afterCheck(m0.obs[ax.NOW_I], m0.p50, m0.p10, m0.p90, after);
        if (c.n) { fill = c.rmse < c.rmse_persistence ? "var(--conf-hi)" : "var(--conf-lo)"; sub = `${(c.rmse * 100).toFixed(0)} vs ${(c.rmse_persistence * 100).toFixed(0)} cm`; }
      }
      if (layer === "overflow" || layer === "quality" || layer === "satellite") { fill = "#fff"; r = 5; }
    }
    m.c.style.display = vis ? "" : "none";
    m.t.style.display = vis && !["quality", "overflow", "satellite"].includes(layer) ? "" : "none";
    m.c.setAttribute("r", r); m.c.setAttribute("fill", fill); m.c.setAttribute("stroke-dasharray", dash);
    m.sub.textContent = vis ? sub : "";
    m.sub.style.display = vis ? "" : "none";
    m.ring.style.display = vis && (sel.type === "gauge" || sel.type === "station") && sel.id === g.id ? "" : "none";
  }
  // ---- overflows
  G.ov.style.display = over.ov || layer === "overflow" ? "" : "none";
  const big = layer === "overflow";
  S.overflows.forEach((o, i) => {
    const st = overflowState(o, t), m = G.ovMarks[i];
    m.setAttribute("fill", st === "on" ? "var(--ov-on)" : st === "none" ? "#fff" : st === "offline" ? "#fff" : "var(--ov-off)");
    m.setAttribute("stroke", st === "on" ? "#7a1515" : st === "none" ? "var(--ov-off)" : st === "offline" ? "#c2302f" : "#fff");
    m.setAttribute("stroke-dasharray", st === "offline" ? "2 2" : "");
    const w = st === "on" ? (big ? 18 : 13) : (big ? 9 : 7);
    m.setAttribute("width", w); m.setAttribute("height", w);
    if (st === "on") G.ov.appendChild(m);
    const [x, y] = proj.p(o.lon, o.lat);
    m.setAttribute("x", x - w / 2); m.setAttribute("y", y - w / 2);
  });
  // ---- places
  G.places.style.display = over.places || layer === "quality" ? "" : "none";
  for (const p of S.places) {
    const pm = G.placeMarks[p.id];
    if (layer === "quality") {
      const r = EM.riskAt(X.risk[p.id], hour, ax, startMs);
      pm.m.setAttribute("fill", r.level ? RISK_COL[r.level] : "#fff");
      pm.m.setAttribute("stroke", "#0f1c23");
      const shortName = p.name.replace(/^Wharfe at (?:Cromwheel,\s*)?/i, "");
      pm.lab.textContent = r.level ? `${shortName}: ${r.level}` : `${shortName}: no forecast`;
      pm.lab.setAttribute("fill", "#0f1c23");
    } else {
      pm.m.setAttribute("fill", "#fff"); pm.m.setAttribute("stroke", "var(--pub)"); pm.lab.textContent = "";
    }
    if (sel.type === "place" && sel.id === p.id) pm.m.setAttribute("stroke", "#e2622b");
  }
  // ---- mode tag and layer line
  const mode = $("mode");
  mode.className = "mode " + (fc ? "fc" : "obs");
  mode.innerHTML = fc ? `Forecast, +${hour - ax.NOW_I} h<small>${fmtH(t)}</small>` : `Records${hour === ax.NOW_I ? ", now" : `, ${ax.NOW_I - hour} h before now`}<small>${fmtH(t)}</small>`;
  $("layerline").innerHTML = layerLine(t, fc);
}

function layerLine(t, fc) {
  const F = X.flow;
  switch (layer) {
    case "rain": return `<strong>Rainfall</strong>${fc ? "Forecast rain, 3 hours (Open-Meteo best match), hatched." : "Rain in 3 hours: squares are a weather-model estimate (Open-Meteo); white circles are EA rain gauges (measured)."}`;
    case "flow": {
      const s = F.stations.F2002, q = EM.stationFlow(s, hour, ax);
      if (spatialOn()) {
        const li = F.stations.F1903.link, a = EM.spatialAt(X.spatial, F.links[li], li, t, nowMs);
        const state = a.why === "after" ? " The spatial model does not forecast, so after now the lines are empty."
          : a.why === "open" ? " Today's water day began at 9 am and had not finished by now, so it has no value yet."
          : a.date ? ` Showing the water day from 9 am on ${dayWord(a.date)}.` : "";
        return `<strong>River flow</strong>Lines: Galileo's spatial model, one value per water day (9 am to 9 am), width = flow. Circles: gauges, hourly.${state}`;
      }
      return `<strong>River flow</strong>Lines: estimated flow where no instrument exists (width = flow). Circles: Tadcaster measured, Addingham rated.${fc ? " After now everything is forecast." : ""}<br>Tadcaster ${q.kind === "forecast" ? "forecast" : q.kind} ${fmtQ(q.v)}.`;
    }
    case "level": return `<strong>Water level</strong>${fc ? "Forecast level (twin model HY0), middle value, dashed." : "Measured level at 10 EA gauges; each reach takes the colour of the gauge below it."}`;
    case "overflow": {
      const n = S.overflows.filter(o => overflowState(o, t) === "on").length;
      return `<strong>Overflow activity</strong>${fc ? "No forecast: monitors are hollow after now." : `${n} of ${S.overflows.length} monitors reporting a discharge (measured, from the live feed).`}`;
    }
    case "quality": return `<strong>Water quality</strong>SwimSignal's published bacterial risk word at each place, as known ${fc ? "at now for this day" : "at this hour"}. A model, not a measurement: no samples are taken in winter.`;
    case "satellite": return `<strong>Satellite</strong>Sentinel-2 true colour, ${SATM.scenes[0].datetime.slice(0, 10)} (a month before now; the image does not move with the slider). Clearest recent pass: ${SATM.scenes.map(s => s.cloud_cover_pct + "%").join(", ")} cloud.`;
    case "confidence": return `<strong>Confidence</strong>${fc ? "Lines: how far to trust the estimated flow. Circles: width of the level forecast's 10 to 90% range." : "Lines: how far to trust the estimated flow on each reach (rules of thumb, see notes)."}`;
    case "compare": return `<strong>Model comparison</strong>${fc ? "" : "Lines: how much two donor stations disagree on estimated flow. "}Gauges: typical error of the twin forecast vs "stays as it is" (cm), checked on the ${X.levels_after.F2002.filter(v => v != null).length} hours recorded after now (green: forecast closer).`;
  }
  return "";
}

// ---------------------------------------------------------------- inspector chart
function chartFrame(svg, yLo, yHi, unit, topPad = 18) {
  const W = 440, H = 300, L = 44, R = 8, T = topPad, B = 24;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.innerHTML = "";
  const pad = (yHi - yLo) * 0.08 || 1;
  const y0 = yLo - pad, y1 = yHi + pad;
  const x = i => L + (W - L - R) * i / (ax.N_H - 1), y = v => T + (H - T - B) * (1 - (v - y0) / (y1 - y0));
  const step = niceStep((y1 - y0) / 4);
  for (let v = Math.ceil(y0 / step) * step; v <= y1; v += step) {
    el("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: "#e6ecee" }, svg);
    el("text", { x: L - 6, y: y(v) + 4, "text-anchor": "end", "font-size": 11, fill: "#56666f" }, svg).textContent = +v.toFixed(step < 0.1 ? 2 : step < 1 ? 1 : 0);
  }
  el("text", { x: 2, y: T - 6, "font-size": 11, fill: "#56666f" }, svg).textContent = unit;
  for (let i = 0; i < ax.N_H; i++) {
    const d = new Date(startMs + i * 3600e3);
    const lHour = Number(new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/London", hour: "2-digit", hour12: false }).format(d));
    if (lHour === 0) {
      el("line", { x1: x(i), x2: x(i), y1: T, y2: H - B, stroke: "#eef2f3" }, svg);
      el("text", { x: x(i) + 3, y: H - 8, "font-size": 11, fill: "#56666f" }, svg).textContent = d.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", timeZone: "Europe/London" });
    }
  }
  const now = () => {
    el("line", { x1: x(ax.NOW_I), x2: x(ax.NOW_I), y1: 4, y2: H - B, stroke: "#0f1c23", "stroke-width": 1.5 }, svg);
    el("text", { x: x(ax.NOW_I) - 4, y: 12, "text-anchor": "end", "font-size": 11, "font-weight": 700 }, svg).textContent = "records";
    el("text", { x: x(ax.NOW_I) + 4, y: 12, "font-size": 11, "font-weight": 700, fill: "var(--model)" }, svg).textContent = "forecast";
    el("line", { x1: x(hour), x2: x(hour), y1: T, y2: H - B, stroke: "#e2622b", "stroke-width": 2 }, svg);
  };
  const line = (vals, i0, attrs) => {
    const p = vals.map((v, j) => (v == null ? null : `${x(i0 + j)},${y(v)}`));
    // break the line at gaps
    let seg = [];
    const segs = [];
    for (const q of p) { if (q) seg.push(q); else if (seg.length) { segs.push(seg); seg = []; } }
    if (seg.length) segs.push(seg);
    for (const s of segs) el("polyline", { points: s.join(" "), fill: "none", ...attrs }, svg);
  };
  const bandPoly = (lo, hi, i0, fill) => {
    const top = [], bot = [];
    for (let j = 0; j < hi.length; j++) if (lo[j] != null && hi[j] != null) {
      top.push(`${x(i0 + j)},${y(hi[j])}`);
      bot.push(`${x(i0 + j)},${y(lo[j])}`);
    }
    if (top.length >= 2) el("polygon", { points: [...top, ...bot.reverse()].join(" "), fill }, svg);
  };
  return { x, y, line, bandPoly, now, W, H, L, R, T, B };
}
function niceStep(r) { const p = Math.pow(10, Math.floor(Math.log10(r))), q = r / p; return (q < 1.5 ? 1 : q < 3.5 ? 2 : q < 7.5 ? 5 : 10) * p; }
const STY = {
  meas: { stroke: "var(--meas)", "stroke-width": 2.5 },
  rated: { stroke: "var(--rated)", "stroke-width": 2.5 },
  est: { stroke: "var(--est)", "stroke-width": 2 },
  fc: { stroke: "var(--model)", "stroke-width": 2.5, "stroke-dasharray": "7 4" },
  alt: { stroke: "#a8321e", "stroke-width": 1.6, "stroke-dasharray": "2 3" },
  after: { stroke: "var(--after)", "stroke-width": 2.5, "stroke-dasharray": "1 4", "stroke-linecap": "round" },
  past: { stroke: "#8f99a1", "stroke-width": 1.5, "stroke-dasharray": "2 3" },
  pers: { stroke: "#56666f", "stroke-width": 1.4, "stroke-dasharray": "10 4" },
};

function defaultSel() {
  const fits = { rain: ["gauge"], flow: ["station", "link"], level: ["gauge"], overflow: ["gauge", "overflow"], quality: ["place"],
    satellite: ["gauge", "link", "place", "station", "overflow"], confidence: ["link", "station", "gauge"], compare: ["gauge", "station", "link"] }[layer];
  if (spatialOn() && sel.type === "station") { sel = { type: "link", id: X.flow.stations[sel.id].link }; return; }
  if (fits.includes(sel.type)) return;
  if (spatialOn()) { sel = { type: "link", id: X.flow.stations.F1903.link }; return; }
  if (sel.type === "gauge" && fits.includes("station") && X.flow.stations[sel.id]) { sel = { type: "station", id: sel.id }; return; }
  if (sel.type === "station" && fits.includes("gauge")) { sel = { type: "gauge", id: sel.id }; return; }
  sel = layer === "quality" ? { type: "place", id: "bw-uke4100-08901" } : layer === "flow" ? { type: "station", id: "F2002" }
    : layer === "confidence" ? { type: "link", id: S.links.findIndex(l => l.name === "River Wharfe" && l.d > 60000) } : { type: "gauge", id: "F1902" };
}

function renderInspector() {
  defaultSel();
  const svg = $("chart"), t = startMs + hour * 3600e3, fc = hour > ax.NOW_I;
  const F = X.flow;
  let note = "";
  if (sel.type === "gauge") {
    const g = S.gaugeBy[sel.id], m = S.modelBy[sel.id], after = X.levels_after[sel.id] || [];
    if (layer === "rain") {
      $("ititle").textContent = `Rain above ${g.label}`;
      $("imeta").textContent = "Mean over the land that drains to this gauge, mm per hour (Open-Meteo: an estimate before now, a forecast after; ECMWF ensemble 10 to 90% range).";
      const rain = [...m.rain_past, ...m.rain_p50], rmax = Math.max(1, ...m.rain_p90, ...m.rain_past);
      const c = chartFrame(svg, 0, rmax, "mm/h");
      const bw = (c.W - c.L - c.R) / ax.N_H;
      for (let i = 0; i < ax.N_H; i++) {
        const f = i > ax.NOW_I;
        if (f) { const hi = m.rain_p90[i - ax.BACK]; if (hi > 0) el("rect", { x: c.x(i) - bw / 2, y: c.y(hi), width: bw, height: c.y(0) - c.y(hi), fill: "rgba(32,110,200,.15)" }, svg); }
        const v = rain[i] || 0;
        if (v > 0) el("rect", { x: c.x(i) - bw / 2, y: c.y(v), width: bw, height: c.y(0) - c.y(v), fill: f ? "rgba(32,110,200,.5)" : "rgba(32,110,200,.9)" }, svg);
      }
      c.now();
      const v = rain[hour] || 0;
      $("readout").innerHTML = `<strong>${fmtH(t)}:</strong> ${v.toFixed(1)} mm in the hour (${fc ? `forecast; 90th percentile ${(m.rain_p90[hour - ax.BACK] || 0).toFixed(1)} mm` : "model estimate of what fell"}).`;
      note = "<p>Before now these bars are still a weather model's estimate, not a measurement. The EA rain gauges on the map are the measured values.</p>";
    } else {
      $("ititle").textContent = `${g.label}: water level`;
      $("imeta").textContent = `EA gauge ${g.id}. Usual range ${g.typical_low} to ${g.typical_high} m. ${(g.dist_out_m / 1000).toFixed(0)} km above Tadcaster.`;
      const showAfter = layer === "compare";
      const vals = [...m.obs, ...m.p10, ...m.p90, ...m.model_past, g.typical_low, g.typical_high, ...(showAfter ? after : [])].filter(v => v != null);
      const c = chartFrame(svg, Math.min(...vals), Math.max(...vals), "level, m");
      el("rect", { x: c.L, y: c.y(g.typical_high), width: c.W - c.L - c.R, height: Math.max(0, c.y(g.typical_low) - c.y(g.typical_high)), fill: "#eef4f6" }, svg);
      const nowV = m.obs[ax.NOW_I];
      if (nowV != null) {
        c.bandPoly([nowV, ...m.p10], [nowV, ...m.p90], ax.NOW_I, "var(--model-band)");
        c.line([nowV, ...m.p50], ax.NOW_I, STY.fc);
      } else {
        c.bandPoly(m.p10, m.p90, ax.NOW_I + 1, "var(--model-band)");
        c.line(m.p50, ax.NOW_I + 1, STY.fc);
      }
      c.line(m.model_past, 0, STY.past);
      c.line(m.obs, 0, STY.meas);
      if (showAfter) {
        if (nowV != null) c.line(new Array(ax.AHEAD).fill(nowV), ax.NOW_I + 1, STY.pers);
        c.line(after, ax.NOW_I + 1, STY.after);
      }
      c.now();
      const lv = levelAt(sel.id, hour), b = band(lv.v, g);
      $("readout").innerHTML = lv.kind === "measured" ? `<strong>${fmtH(t)}:</strong> measured ${lv.v.toFixed(2)} m${b ? `, ${BAND_WORD[b]} for this gauge` : ""}.`
        : lv.kind === "forecast" ? `<strong>${fmtH(t)}:</strong> forecast ${lv.v.toFixed(2)} m (10 to 90%: ${lv.lo.toFixed(2)} to ${lv.hi.toFixed(2)} m)${showAfter && lv.after != null ? `; recorded afterwards ${lv.after.toFixed(2)} m` : ""}.` : `<strong>${fmtH(t)}:</strong> no reading.`;
      if (showAfter) {
        const ck = EM.afterCheck(m.obs[ax.NOW_I], m.p50, m.p10, m.p90, after);
        note = ck.n ? `<p><strong>Checked on ${ck.n} hours recorded after now</strong> (hindsight; the forecast did not see them): typical error ${(ck.rmse * 100).toFixed(0)} cm for the twin's forecast, ${(ck.rmse_persistence * 100).toFixed(0)} cm for "stays as it is" (grey dashes). ${Math.round(ck.inside * 100)}% of those hours fell inside the 10 to 90% band. ${ck.n} hours is one storm's rise at most: an illustration, not a test (the frozen backtest is docs/RIVER-TWIN-PHASE2-RESULTS-2026-12.md).</p>`
          : "<p>No hours recorded after now are available yet for this gauge.</p>";
      } else note = "<p>Black: measured. Grey dots: the same model run over the past from rain alone. Blue dashes and band: the twin's forecast (model HY0 of 15 Dec; HY1 is logged prospectively in production and not shown here).</p>";
    }
  } else if (sel.type === "station") {
    const st = F.stations[sel.id], showAfter = layer === "compare";
    $("ititle").textContent = `${st.label}: river flow`;
    $("imeta").textContent = st.kind === "rated"
      ? `EA ${sel.id}, ${st.area_km2} km² catchment. The live feed gives level only; flow here is that level through a rating fitted to EA's published flows (${st.rating.fit_span.join(" to ")}), median error ${st.rating.check_median_abs_pct_err}% on ${st.rating.check_span.join(" to ")}.`
      : `EA ${sel.id}, ${st.area_km2} km² catchment. Flow measured by EA (live 15-minute feed, hourly means).`;
    const vals = [...st.obs, ...st.p10, ...st.p90, ...(showAfter ? st.after : [])].filter(v => v != null);
    const c = chartFrame(svg, 0, Math.max(...vals), "flow, m³/s");
    const nowV = st.obs[ax.NOW_I];
    if (nowV != null) {
      c.bandPoly([nowV, ...st.p10], [nowV, ...st.p90], ax.NOW_I, "var(--model-band)");
      c.line([nowV, ...st.p50], ax.NOW_I, STY.fc);
    } else {
      c.bandPoly(st.p10, st.p90, ax.NOW_I + 1, "var(--model-band)");
      c.line(st.p50, ax.NOW_I + 1, STY.fc);
    }
    c.line(st.obs, 0, st.kind === "rated" ? STY.rated : STY.meas);
    if (showAfter) c.line(st.after, ax.NOW_I + 1, STY.after);
    c.now();
    const q = EM.stationFlow(st, hour, ax);
    $("readout").innerHTML = `<strong>${fmtH(t)}:</strong> ${q.kind === "forecast" ? `forecast ${fmtQ(q.v)} (10 to 90%: ${fmtQ(q.lo)} to ${fmtQ(q.hi)})${showAfter && q.after != null ? `; recorded afterwards ${fmtQ(q.after)}` : ""}` : `${q.kind} ${fmtQ(q.v)}`}.`;
    note = `<p>The forecast is the twin's level forecast passed through the same rating${st.anchor !== 1 ? `, scaled by ${st.anchor.toFixed(2)} so it starts from the measured flow at now` : ""}: the level model (HY0) is the only forecast; flow is not modelled separately. The rating was fitted on levels ${st.rating.level_range_fit.join(" to ")} m; above that it is extrapolated.</p>`;
  } else if (sel.type === "link") {
    const l = S.links[sel.id], fl = F.links[sel.id], conf = EM.confidence(fl), donor = F.stations[fl.donor];
    const other = F.stations[fl.donor === "F1903" ? "F2002" : "F1903"];
    $("ititle").textContent = `${l.name || "Unnamed stream"}: estimated flow`;
    $("imeta").textContent = `No instrument here. Estimated catchment ${fl.area >= 10 ? fl.area.toFixed(0) : fl.area.toFixed(1)} km² (from ${fl.up_km.toFixed(1)} km of river upstream). Scaled from ${donor.label} (${fl.dist_km} km away). Confidence: ${CONF_WORD[conf.cls]}.`;
    if (spatialOn()) {
      note = spatialInspector(svg, sel.id, l, fl, t);
    } else if (fl.regulated) {
      svg.innerHTML = "";
      $("readout").innerHTML = "<strong>Not estimated.</strong> " + conf.why;
      note = "";
    } else {
      const past = [], alt = [], p10 = [], p50 = [], p90 = [], altF = [];
      for (let i = 0; i < ax.N_H; i++) {
        const q = EM.linkFlow(fl, i, ax, F);
        if (i <= ax.NOW_I) { past.push(q.v); alt.push(q.alt); } else { p10.push(q.lo); p50.push(q.v); p90.push(q.hi); altF.push(q.alt); }
      }
      const showAlt = layer === "compare";
      const vals = [...past, ...p90, ...(showAlt ? [...alt, ...altF] : [])].filter(v => v != null);
      const c = chartFrame(svg, 0, Math.max(...vals), "flow, m³/s");
      const nowV = past[ax.NOW_I];
      if (nowV != null) {
        c.bandPoly([nowV, ...p10], [nowV, ...p90], ax.NOW_I, "rgba(61,91,217,.10)");
        c.line([nowV, ...p50], ax.NOW_I, STY.fc);
      } else {
        c.bandPoly(p10, p90, ax.NOW_I + 1, "rgba(61,91,217,.10)");
        c.line(p50, ax.NOW_I + 1, STY.fc);
      }
      c.line(past, 0, STY.est);
      if (showAlt) { c.line(alt, 0, STY.alt); c.line(altF, ax.NOW_I + 1, STY.alt); }
      c.now();
      const q = EM.linkFlow(fl, hour, ax, F);
      $("readout").innerHTML = `<strong>${fmtH(t)}:</strong> ${q.kind === "forecast" ? "forecast" : "estimated"} ${fmtQ(q.v)}${showAlt ? `; scaled from ${other.label} instead: ${fmtQ(q.alt)}` : ""}.`;
      note = `<p>${conf.why} The estimate copies ${donor.label}'s timing: it does not shift peaks for travel time, so small streams rise earlier and sharper than shown.${showAlt ? ` Red dots: the same estimate scaled from ${other.label}. Where the two disagree, neither is trustworthy.` : ""}</p>`;
    }
  } else if (sel.type === "place") {
    const p = S.places.find(x => x.id === sel.id), R = X.risk[p.id];
    $("ititle").textContent = p.name;
    $("imeta").textContent = "SwimSignal's published bacterial risk word, as it stood at each hour. Before now: its word for that moment. After now: the daily words of the forecast issued at now.";
    const c = chartFrame(svg, 0, 3, "risk", 18);
    svg.querySelectorAll("text").forEach(tx => { if (tx.getAttribute("x") == c.L - 6) tx.remove(); });
    ["low", "moderate", "high", "very high"].forEach((w, k) => el("text", { x: c.L - 6, y: c.y(k) + 4, "text-anchor": "end", "font-size": 10, fill: "#56666f" }, svg).textContent = { low: "low", moderate: "mod.", high: "high", "very high": "v. high" }[w]);
    const bw = (c.W - c.L - c.R) / ax.N_H;
    for (let i = 0; i < ax.N_H; i++) {
      const r = EM.riskAt(R, i, ax, startMs);
      if (!r.level) continue;
      const k = RISK_N[r.level];
      el("rect", { x: c.x(i) - bw / 2, y: c.y(k), width: bw + 0.3, height: c.y(-0.2) - c.y(k), fill: RISK_COL[r.level], opacity: i > ax.NOW_I ? 0.45 : 0.9 }, svg);
    }
    c.now();
    const r = EM.riskAt(R, hour, ax, startMs);
    $("readout").innerHTML = r.level ? `<strong>${fmtH(t)}:</strong> published "${r.level}"${r.by ? `, mainly from ${r.by}` : ""} (forecast issued ${fmtH(Date.parse(r.issued_at))}).` : `<strong>${fmtH(t)}:</strong> no forecast.`;
    note = "<p>These words are a model's output, published to swimmers. Bathing waters are sampled May to September only, so nothing here can be checked against a measurement in December.</p>";
  } else if (sel.type === "overflow") {
    const o = S.overflows[sel.id], st = overflowState(o, t);
    $("ititle").textContent = `Storm overflow ${o.id}`;
    $("imeta").textContent = `Discharges to ${o.watercourse}. ${o.events.length} recorded event${o.events.length === 1 ? "" : "s"} in this window.`;
    svg.innerHTML = "";
    $("readout").innerHTML = `<strong>${fmtH(t)}:</strong> ${st === "on" ? "discharging (measured)" : st === "offline" ? "monitor offline" : st === "none" ? "after now: no forecast" : "not discharging"}.`;
    note = o.events.length
      ? `<p>Recorded discharges: ${o.events.map(([a, b]) => `${fmtH(Date.parse(a))} to ${b ? fmtH(Date.parse(b)) : "ongoing"}`).join("; ")}.</p>`
      : "<p>No discharge events recorded in the 72-hour window before now.</p>";
  }
  if (layer === "satellite") note += `<p>Image: ${SATM.scenes.map(s => `${s.id} (${s.cloud_cover_pct}% cloud, sun ${s.sun_elevation_deg}° up)`).join("; ")}. ${SATM.source}.</p>`;
  $("inote").innerHTML = note;
}

// ---------------------------------------------------------------- Galileo spatial model (daily)
const dayWord = d => new Date(d + "T12:00Z").toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });
const pct = r => `${r > 0 ? "+" : ""}${Math.round(r * 100)}%`;
// Both daily estimates against a flow station's own daily mean, on the station's link. The area ratio comes from
// the other station, since scaling a station from itself would just copy it.
function stationCheck(id) {
  const F = X.flow, SP = X.spatial, st = F.stations[id], li = st.link, other = id === "F1903" ? "F2002" : "F1903";
  return SP.dates.map((d, k) => {
    const r = SP.links[li][k], g = SP.station_daily[id][k];
    return { date: d, gauge: g, sp: r && r[3] === "e" ? r[0] : null, lo: r ? r[1] : null, hi: r ? r[2] : null,
      ar: EM.areaRatioDaily(SP, { area: st.area_km2 }, k, F, other), from: F.stations[other].label };
  }).filter(r => r.gauge != null && r.sp != null);
}
function checkSummary(rows, cut = 15) {
  const hi = rows.filter(r => r.gauge > cut), lo = rows.filter(r => r.gauge <= cut), e = r => r.sp / r.gauge - 1;
  const rng = a => a.length ? `${pct(Math.min(...a.map(e)))} to ${pct(Math.max(...a.map(e)))}` : "none";
  return { n: rows.length, nHi: hi.length, hiRange: rng(hi), loRange: rng(lo), inside: rows.filter(r => r.gauge >= r.lo && r.gauge <= r.hi).length };
}
function spatialCheckHtml() {
  if (!X.spatial) return "";
  const F = X.flow, M = X.spatial.meta;
  const table = id => {
    const st = F.stations[id], rows = stationCheck(id), s = checkSummary(rows);
    if (!rows.length) return `<p><strong>${st.label}</strong>: no completed water days to compare.</p>`;
    return `<p><strong>${st.label}</strong> (${st.kind === "rated" ? "rated from level; no live flow, so the model cannot see this flow" : "measured; a live input to the model, 1 km from this reach"}). Above 15 m³/s (${s.nHi} days): spatial model ${s.hiRange}. Other days: ${s.loRange}. Inside the 80% range: ${s.inside} of ${s.n} days.</p>
    <table class="sk"><thead><tr><th style="text-align:left">Water day</th><th>Gauge</th><th>Spatial model</th><th>80% range</th><th>Area ratio from ${rows[0].from}</th></tr></thead><tbody>
    ${rows.map(r => `<tr><td style="text-align:left">${dayWord(r.date)}</td><td>${r.gauge.toFixed(1)}</td><td>${r.sp.toFixed(1)} (${pct(r.sp / r.gauge - 1)})</td><td>${r.lo.toFixed(1)} to ${r.hi.toFixed(1)}</td><td>${r.ar.toFixed(1)} (${pct(r.ar / r.gauge - 1)})</td></tr>`).join("")}
    </tbody></table>`;
  };
  return `<li><strong>Internal sanity check, not evidence: Galileo's spatial model at Addingham</strong>, daily mean flow in m³/s, water days of December that had finished by now (ProjectGalileo commit ${M.commit}). In the spatial workstream's national test on 501 gauges it was not trained on (October 2022 to September 2026), its median NSE of log flow was 0.64 (0.60 to 0.68). NSE is 1 for a perfect match and 0 for no better than each gauge's average; rain alone scores 0.57. It underestimates high flows: by roughly a quarter or more on flood days, in the spatial workstream's own tests.
    ${table("F1903")}<p>Tadcaster is not in this check: the model's file now takes its reach's value from the gauge itself.</p>
    <p>Read this with care. Addingham is one of the Wharfe gauges kept back for Galileo's river-network research, so scoring a model there is that research's call; this table is a check that the numbers are sensible, not a measure of skill. Fourteen days of one month would not be a test anyway. Addingham's own record up to September 2022 was among the gauges the model learned from, so it is not a never-gauged site. Addingham's "gauge" value is itself a rating (about ${F.stations.F1903.rating.check_median_abs_pct_err}% typical error). Near a gauge on the same river, scaling that gauge's flow is usually the better estimate; the model's strength is in places far from any gauge, which this check cannot show.</p></li>`;
}
function spatialInspector(svg, li, l, fl, t) {
  const F = X.flow, SP = X.spatial, D = SP.dates.length, M = SP.meta;
  const stId = Object.keys(F.stations).find(k => F.stations[k].link === li), st = stId && F.stations[stId];
  const donor = stId ? (stId === "F1903" ? "F2002" : "F1903") : fl.donor;
  $("ititle").textContent = `${l.name || "Unnamed stream"}: daily flow, two estimates`;
  const span = D ? `${dayWord(SP.dates[0])} to ${dayWord(SP.dates[D - 1])}` : "no completed days";
  $("imeta").textContent = `Water days from 9 am (${span}). Estimated catchment ${fl.area >= 10 ? fl.area.toFixed(0) : fl.area.toFixed(1)} km².${st ? ` ${st.label} ${st.kind === "rated" ? "rated" : "measured"} flow on this reach.` : ""}`;
  const q = EM.spatialAt(SP, fl, li, t, nowMs);
  if (q.why === "regulated" || q.why === "small") {
    svg.innerHTML = "";
    $("readout").innerHTML = q.why === "regulated" ? "<strong>Not estimated.</strong> Reservoirs upstream hold and release water; the spatial model treats this river as natural, so we do not show its values."
      : "<strong>No value.</strong> This stream's catchment is smaller than any the model learned from.";
    return "";
  }
  const days = SP.dates.map((d, k) => {
    const r = SP.links[li][k];
    return { d, v: r && (r[3] === "e" || r[3] === "m") ? r[0] : null, m: r && r[3] === "m", lo: r && r[3] === "e" ? r[1] : null, hi: r && r[3] === "e" ? r[2] : null,
      ar: EM.areaRatioDaily(SP, stId ? { area: st.area_km2 } : fl, k, F, donor), g: stId ? SP.station_daily[stId][k] : null };
  });
  const yMax = Math.max(1, ...days.flatMap(x => [x.hi, x.ar, x.g]).filter(v => v != null));
  const W = 440, H = 300, L = 44, R = 8, T = 18, B = 24, N = D + 1;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.innerHTML = "";
  const y1 = yMax * 1.08, x = k => L + (W - L - R) * k / N, y = v => T + (H - T - B) * (1 - v / y1), dw = (W - L - R) / N;
  const step = niceStep(y1 / 4);
  for (let v = 0; v <= y1; v += step) {
    el("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: "#e6ecee" }, svg);
    el("text", { x: L - 6, y: y(v) + 4, "text-anchor": "end", "font-size": 11, fill: "#56666f" }, svg).textContent = +v.toFixed(step < 1 ? 1 : 0);
  }
  el("text", { x: 2, y: T - 6, "font-size": 11, fill: "#56666f" }, svg).textContent = "daily mean flow, m³/s";
  const cur = EM.waterDay(t), kc = SP.dates.indexOf(cur);
  if (kc >= 0) el("rect", { x: x(kc), y: T, width: dw, height: H - T - B, fill: "#fbe3d6" }, svg);
  days.forEach((r, k) => {
    if (k % 2 === 0) el("text", { x: x(k) + dw / 2, y: H - 8, "text-anchor": "middle", "font-size": 11, fill: "#56666f" }, svg).textContent = String(Number(r.d.slice(8)));
    if (r.v != null) {
      if (r.hi != null) el("rect", { x: x(k) + 2, y: y(r.hi), width: dw - 4, height: y(r.lo) - y(r.hi), fill: "var(--est)", opacity: 0.16 }, svg);
      el("line", { x1: x(k) + 2, x2: x(k) + dw - 2, y1: y(r.v), y2: y(r.v), stroke: r.m ? "var(--meas)" : "var(--est)", "stroke-width": 3 }, svg);
    }
    if (r.ar != null) el("line", { x1: x(k) + 3, x2: x(k) + dw - 3, y1: y(r.ar), y2: y(r.ar), ...STY.alt, "stroke-width": 2.2 }, svg);
    if (r.g != null) el("circle", { cx: x(k) + dw / 2, cy: y(r.g), r: 4, fill: st.kind === "rated" ? "var(--rated)" : "var(--meas)", stroke: "#fff", "stroke-width": 1.5 }, svg);
  });
  el("rect", { x: x(D) + 2, y: T, width: dw - 4, height: H - T - B, fill: "#f1f4f5", stroke: "#c9d6dd" }, svg);
  el("text", { x: x(D) + dw / 2, y: H - 8, "text-anchor": "middle", "font-size": 11, fill: "#56666f" }, svg).textContent = String(new Date(Date.parse(SP.dates[D - 1]) + 864e5).getUTCDate());
  el("text", { x: x(D) - 4, y: T + 12, "text-anchor": "end", "font-size": 11, "font-weight": 700 }, svg).textContent = "not finished at now →";
  const r = kc >= 0 ? days[kc] : null, dn = F.stations[donor].label;
  $("readout").innerHTML = !r ? `<strong>${fmtH(t)}:</strong> ${q.why === "after" ? "after now: the spatial model does not forecast." : q.why === "open" ? "this water day had not finished by now." : "no value."}`
    : `<strong>Water day from 9 am ${dayWord(r.d)}:</strong> ${r.m ? `spatial model file: measured ${fmtQ(r.v)} (the gauge, scaled to this reach)` : `spatial model ${fmtQ(r.v)} (80%: ${fmtQ(r.lo)} to ${fmtQ(r.hi)})`}; area ratio from ${dn} ${fmtQ(r.ar)}${r.g != null ? `; ${st.kind === "rated" ? "rated" : "measured"} ${fmtQ(r.g)}` : ""}.`;
  return `<p>Blue bars and band: Galileo's spatial model and its 80% range. Red dashes: the area ratio from ${dn}, as a daily mean.${st ? ` Dots: this reach's ${st.kind === "rated" ? "rated" : "measured"} flow.` : ""} The spatial model learned from ${M.train_rows.toLocaleString("en-GB")} gauge-days across England and reads ${M.n_realtime_inputs} live gauges; in its national test on gauges it never saw it scored 0.64 (NSE of log flow; 0.60 to 0.68), against 0.57 from rain alone. It underestimates high flows, by roughly a quarter or more on flood days. ${!stId && fl.dist_km <= 5 && !fl.regulated ? `This reach is ${fl.dist_km} km from ${F.stations[fl.donor].label}, so the area ratio is probably the better guide here.` : ""}</p>`;
}

// ---------------------------------------------------------------- time strip and legend
function drawStrip() {
  const W = 1000, H = 30, svg = el("svg", { viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: "none" });
  const x = i => W * (i + 0.5) / ax.N_H, bw = W / ax.N_H;
  const m = S.modelBy.F2002, rain = [...m.rain_past, ...m.rain_p50], rmax = Math.max(1, ...rain);
  for (let i = 0; i < ax.N_H; i++) {
    if (rain[i] > 0) el("rect", { x: x(i) - bw / 2, y: 0, width: bw, height: 13 * rain[i] / rmax, fill: i > ax.NOW_I ? "rgba(32,110,200,.45)" : "rgba(32,110,200,.85)" }, svg);
    if (i <= ax.NOW_I) {
      const t = startMs + i * 3600e3 + 1800e3, n = S.overflows.filter(o => overflowState(o, t) === "on").length;
      if (n) el("rect", { x: x(i) - bw / 2, y: H - 3 * Math.min(5, n), width: bw, height: 3 * Math.min(5, n), fill: "var(--ov-on)" }, svg);
    }
  }
  el("line", { x1: x(ax.NOW_I) + bw / 2, x2: x(ax.NOW_I) + bw / 2, y1: 0, y2: H, stroke: "#0f1c23", "stroke-width": 2 }, svg);
  $("strip").appendChild(svg);
  $("strip").title = "Top: catchment rain (dark: model estimate of what fell; light: forecast). Bottom: overflow monitors discharging (records only).";
}
function legend() {
  const L = {
    rain: `<span><i class="sq" style="background:rgba(32,110,200,.5)"></i>rain, 3 h (model)</span><span><i class="sq" style="background:#fff;border:2px solid rgb(32,110,200);border-radius:50%"></i>rain gauge (measured)</span><span><i class="sq" style="background:repeating-linear-gradient(45deg,rgba(32,110,200,.5) 0 3px,#fff 3px 5px)"></i>forecast</span>`,
    flow: `<span><i style="background:var(--est)"></i>estimated flow (width)</span><span><i class="dash"></i>forecast</span><span><i class="sq" style="background:var(--meas);border-radius:50%"></i>measured</span><span><i class="sq" style="background:var(--rated);border-radius:50%"></i>rated</span><span><i style="background:var(--conf-none)"></i>not estimated (reservoirs)</span>`,
    level: `<span><i style="background:var(--lv-low)"></i>low</span><span><i style="background:var(--lv-usual)"></i>usual</span><span><i style="background:var(--lv-high)"></i>high</span><span><i style="background:var(--lv-vhigh)"></i>very high</span><span><i class="dash"></i>forecast</span>`,
    overflow: `<span><i class="sq" style="background:var(--ov-on)"></i>discharging (measured)</span><span><i class="sq" style="background:var(--ov-off)"></i>not discharging</span><span><i class="sq" style="background:#fff;border:1.5px dashed #c2302f"></i>monitor offline</span><span><i class="sq" style="background:#fff;border:1.5px solid var(--ov-off)"></i>after now: no forecast</span>`,
    quality: `<span><i class="sq" style="background:var(--risk-low)"></i>low</span><span><i class="sq" style="background:var(--risk-mod)"></i>moderate</span><span><i class="sq" style="background:var(--risk-high)"></i>high</span><span><i class="sq" style="background:var(--risk-vhigh)"></i>very high</span><span>(published model output)</span>`,
    satellite: `<span>Copernicus Sentinel-2 true colour, ${SATM.scenes[0].datetime.slice(0, 10)}, brightened for display</span>`,
    confidence: `<span><i style="background:var(--conf-hi)"></i>higher</span><span><i style="background:var(--conf-mid)"></i>medium</span><span><i style="background:var(--conf-lo)"></i>lower</span><span><i style="background:var(--conf-none)"></i>not estimated</span><span><i class="sq" style="background:rgba(61,91,217,.25);border-radius:50%"></i>level range (after now)</span>`,
    compare: `<span><i style="background:#c9d6dd"></i>donors agree (within 1.25×)</span><span><i style="background:#e8b04a"></i>1.25-1.6×</span><span><i style="background:#d9722e"></i>1.6-2.5×</span><span><i style="background:#a8321e"></i>over 2.5×</span><span><i class="sq" style="background:var(--conf-hi);border-radius:50%"></i>forecast beat "stays"</span><span><i class="sq" style="background:var(--conf-lo);border-radius:50%"></i>did not</span>`,
  };
  if (spatialOn()) L.flow = `<span><i style="background:var(--est)"></i>spatial model, daily (width)</span><span><i style="background:#c9d6dd"></i>no value for this hour</span><span><i class="sq" style="background:var(--meas);border-radius:50%"></i>measured</span><span><i class="sq" style="background:var(--rated);border-radius:50%"></i>rated</span><span><i style="background:var(--conf-none)"></i>not estimated</span>`;
  $("maplegend").innerHTML = L[layer];
}

// ---------------------------------------------------------------- notes
function renderNotes() {
  const F = X.flow, af = F.area_fit, st = F.stations, n = F.links.length;
  const cls = {}; for (const l of F.links) { const c = EM.confidence(l).cls; cls[c] = (cls[c] || 0) + 1; }
  $("layernotes").innerHTML = `<h2>What each layer is, and how far to trust it</h2>
  <table class="sk"><thead><tr><th>Layer</th><th style="text-align:left">Before now</th><th style="text-align:left">After now</th><th style="text-align:left">Source and limits</th></tr></thead><tbody>
  <tr><td>Rainfall</td><td style="text-align:left">Model estimate (squares); measured at ${S.rain_gauges.length} EA rain gauges</td><td style="text-align:left">Forecast, ECMWF ensemble range in the chart</td><td style="text-align:left">Open-Meteo (CC BY 4.0); EA (OGL). Only one weather model on the map; the multi-model comparison lives in Galileo's weather workstream.</td></tr>
  <tr><td>River flow</td><td style="text-align:left">Measured at Tadcaster; rated at Addingham; estimated on ${n} reaches</td><td style="text-align:left">Forecast from the twin's levels through the ratings</td><td style="text-align:left">Two estimates, switchable: area-ratio scaling (hourly, no travel-time shift) and Galileo's spatial model (daily, 80% range, water days that had finished by now; no forecast). See the check below.</td></tr>
  <tr><td>Water level</td><td style="text-align:left">Measured at 10 EA gauges</td><td style="text-align:left">Forecast, twin model HY0</td><td style="text-align:left">HY0 lost to "stays" at every lead in the frozen 2025-26 backtest; HY1 beat it from 6 h. HY1 is not in this snapshot (it needs rain history the snapshot lacks).</td></tr>
  <tr><td>Overflow activity</td><td style="text-align:left">Measured: ${S.overflows.length} monitors in the live feed</td><td style="text-align:left">None: discharges are not forecast</td><td style="text-align:left">National Storm Overflow Hub, Yorkshire Water (CC BY 4.0), as polled by SwimSignal.</td></tr>
  <tr><td>Water quality</td><td style="text-align:left">Published risk word at the time</td><td style="text-align:left">Published daily words, as issued at now</td><td style="text-align:left">SwimSignal's own forecasts (state release). A model. No samples in winter, so unchecked here.</td></tr>
  <tr><td>Satellite</td><td style="text-align:left" colspan="2">One image, ${SATM.scenes[0].datetime.slice(0, 10)}; does not change with time</td><td style="text-align:left">Copernicus Sentinel-2 L2A via the Earth Search public bucket. December passes were cloudy or low-sun.</td></tr>
  <tr><td>Confidence</td><td style="text-align:left" colspan="2">Flow-estimate confidence on reaches (${cls.higher || 0} higher, ${cls.medium || 0} medium, ${cls.lower || 0} lower, ${cls.none || 0} not estimated); level-forecast range at gauges after now</td><td style="text-align:left">Rules of thumb, not a fitted error model: area within 2× of the donor and within 15 km is "higher". The national never-gauged benchmark (Galileo PR 18) puts median daily NSE of log flow at about 0.68 within 10 km of a gauge, 0.62 at 50 km.</td></tr>
  <tr><td>Model comparison</td><td style="text-align:left">Two donors for every estimated reach</td><td style="text-align:left">Twin forecast against "stays", checked on hours recorded after now</td><td style="text-align:left">Hindsight check covers ${X.levels_after.F2002.filter(v => v != null).length} hours (to ${X.time.after_read_to.replace("T", " ")}): an illustration, not a test.</td></tr>
  </tbody></table>
  <h2>Checks behind the flow layer</h2>
  <ul>
    <li><strong>Catchment areas.</strong> OS Open Rivers gives river length, not area. Area = ${af.k.toFixed(3)} × (km of river upstream)<sup>${af.b.toFixed(3)}</sup>, fitted on ${af.n} EA stations with a published area in and around the Wharfe. Median error ${af.median_abs_pct_err.toFixed(0)}%. At the two flow stations it gives ${st.F2002.area_from_length} km² for Tadcaster (published ${st.F2002.area_km2}) and ${st.F1903.area_from_length} km² for Addingham (published ${st.F1903.area_km2}).</li>
    <li><strong>Ratings.</strong> Fitted on EA's published 15-minute level and flow pairs to ${st.F1903.rating.fit_span[1]}, checked on ${st.F1903.rating.check_span.join(" to ")}: median error ${st.F1903.rating.check_median_abs_pct_err}% at Addingham and ${st.F2002.rating.check_median_abs_pct_err}% at Tadcaster. At Tadcaster, where the live feed has both, the rating applied to live levels was within ${st.F2002.rating.live_check_median_abs_pct_err}% (median) of EA's live flow over ${st.F2002.rating.live_check_hours} hours, which also shows the live and archive levels share a datum there.</li>
    ${spatialCheckHtml()}
    <li><strong>Not done yet.</strong> No leave-one-gauge-out score for these Wharfe stations: they are reserved development systems for Galileo's river-network experiment, so scoring them needs that workstream's agreement.</li>
  </ul>`;
}
function renderAbout() {
  $("about").innerHTML = `<h2>About this prototype</h2>
  <p>A first working Galileo Explorer, built on the River Wharfe twin (SwimSignal PR 1018). It is a snapshot: "now" is ${fmtH(nowMs)}, when every gauge had reported, and nothing updates live. Hours after now that have since been recorded appear only in the model-comparison layer, in their own colour.</p>
  <p>Inputs: twin snapshot <code>${X.made_from.snapshot}</code> (sha256 ${X.made_from.snapshot_sha256.slice(0, 12)}…); SwimSignal issued forecasts <code>${X.made_from.issued}</code> (${X.made_from.issued_sha256.slice(0, 12)}…); EA flood-monitoring and Hydrology APIs (Open Government Licence v3.0); Copernicus Sentinel-2. Cost: £0.</p>
  <p><strong>Attribution.</strong> Contains Environment Agency data licensed under the Open Government Licence v3.0. Contains OS data © Crown copyright and database right 2026 (OS Open Rivers). Weather data by Open-Meteo.com (CC BY 4.0). Storm overflow data: Yorkshire Water via the National Storm Overflow Hub (CC BY 4.0). Contains modified Copernicus Sentinel data 2026. Not published: this folder is outside <code>prototypes/research-lab/</code>, which is the only prototype folder the site build copies, and the page carries noindex.</p>`;
}


// ---------------------------------------------------------------- guided storm replay
// Each step sets the hour (index on the time bar), the layer and the selection. Every number in the text was read
// from the snapshot and the layer file (see the README's "Storm replay" section for how each was checked).
let TOUR = [];   // steps come from the manifest; a live manifest has none
let tourK = -1, auto = false, autoTimer = null;
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
const SPEED = Math.max(0.25, Math.min(4, Number(Q.get("speed")) || 1));   // ?speed=2 halves every wait (for recordings)
function stopPlay() { if (timer) { clearInterval(timer); timer = null; $("play").textContent = "Play"; } }
function stopAuto() { auto = false; clearTimeout(autoTimer); autoTimer = null; $("tourauto").setAttribute("aria-pressed", "false"); $("tourauto").textContent = "Autoplay"; }
function setHour(h) { hour = h; $("slider").value = hour; render(); }
// Move the clock from the current hour to `to`, one hour per frame (about 6 days a minute), then call `done`.
function animateTo(to, done) {
  if (REDUCED || hour === to) { setHour(to); done(); return; }
  const step = () => {
    if (!auto) return;
    setHour(hour + Math.sign(to - hour));
    if (hour === to) done(); else autoTimer = setTimeout(step, 70 / SPEED);
  };
  autoTimer = setTimeout(step, 70 / SPEED);
}
function goStep(k, animate = false) {
  stopPlay();
  clearTimeout(autoTimer);
  tourK = k;
  const st = TOUR[k];
  layer = st.layer; sel = { ...st.sel }; est = st.est || "ratio"; syncEstG();
  over.rain = !!st.rain; $("o-rain").checked = over.rain;
  if (!animate) { hour = st.h; $("slider").value = hour; }
  $("tour").hidden = false;
  $("tourn").textContent = `Storm replay, step ${k + 1} of ${TOUR.length}`;
  $("tourt").textContent = st.title;
  $("tourp").textContent = st.text;
  $("tourback").disabled = k === 0;
  $("tournext").textContent = k === TOUR.length - 1 ? "Finish" : "Next";
  syncButtonsG();
  render();
  if (animate) animateTo(st.h, holdThenNext);
}
// Reading time for a step: about 17 characters a second, at least 7 seconds.
function holdThenNext() {
  if (!auto) return;
  const ms = Math.max(7000, TOUR[tourK].text.length * 60) / SPEED;
  autoTimer = setTimeout(() => { if (!auto) return; if (tourK < TOUR.length - 1) goStep(tourK + 1, true); else stopAuto(); }, ms);
}
function startAuto(fromK) {
  auto = true; $("tourauto").setAttribute("aria-pressed", "true"); $("tourauto").textContent = "Pause";
  goStep(fromK, true);
}
function endTour() { stopAuto(); tourK = -1; $("tour").hidden = true; }
let syncButtonsG = () => {}, syncEstG = () => {};

// ---------------------------------------------------------------- wiring
function render() { syncEstG(); renderMap(); renderInspector(); legend(); }
async function fetchJson(u) {
  const r = await fetch(u);
  if (!r.ok) throw new Error(`Failed to load ${u} (${r.status})`);
  return r.json();
}
async function main() {
  try {
    MAN = await fetchJson(MANIFEST);
    TWIN = MAN.twin; XDATA = MAN.layers; SAT = MAN.satellite; TOUR = MAN.tour || [];
    [S, X, SATM] = await Promise.all([TWIN, XDATA, SAT + ".json"].map(fetchJson));
  } catch (err) {
    $("ititle").textContent = "Could not load data";
    $("readout").textContent = String(err && err.message ? err.message : err);
    return;
  }
  if (!TOUR.length) $("tourbtn").hidden = true;
  ax = EM.timeAxis(S.time.hours_back, S.time.hours_ahead);
  startMs = Date.parse(S.time.start); nowMs = Date.parse(S.time.now); hour = ax.NOW_I;
  S.modelBy = Object.fromEntries(S.model.map(m => [m.id, m]));
  S.gaugeBy = Object.fromEntries(S.gauges.map(g => [g.id, g]));
  if (Q.get("layer") && LAYERS.some(l => l[0] === Q.get("layer"))) layer = Q.get("layer");
  const qh = Number(Q.get("h"));
  if (Q.get("h") != null && Number.isFinite(qh)) hour = Math.max(0, Math.min(ax.N_H - 1, ax.NOW_I + qh));
  const qs = Q.get("sel");
  if (qs) {
    const [type, id] = qs.split(":");
    const ok = (type === "gauge" && S.gaugeBy[id]) || (type === "station" && X.flow.stations[id])
      || (type === "place" && S.places.some(p => p.id === id))
      || (type === "overflow" && Number.isInteger(Number(id)) && Number(id) >= 0 && Number(id) < S.overflows.length)
      || (type === "link" && Number.isInteger(Number(id)) && Number(id) >= 0 && Number(id) < S.links.length);
    if (ok) sel = { type, id: (type === "link" || type === "overflow") ? Number(id) : id };
  }
  const bar = $("layerbtns");
  for (const [k, label] of LAYERS) {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = label; b.setAttribute("role", "radio"); b.dataset.k = k;
    b.addEventListener("click", () => { stopAuto(); layer = k; syncButtons(); render(); });
    bar.appendChild(b);
  }
  bar.addEventListener("keydown", e => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const i = LAYERS.findIndex(l => l[0] === layer), j = (i + (e.key === "ArrowRight" ? 1 : LAYERS.length - 1)) % LAYERS.length;
    layer = LAYERS[j][0]; syncButtons(); render(); bar.children[j].focus(); e.preventDefault();
  });
  function syncButtons() { for (const b of bar.children) { const on = b.dataset.k === layer; b.setAttribute("aria-checked", on); b.tabIndex = on ? 0 : -1; } }
  syncButtons();
  syncButtonsG = syncButtons;
  // Flow estimate switch, shown when the layer file carries the spatial model's estimates
  const eb = $("estbtns");
  for (const [k, label] of [["ratio", "Area ratio (hourly)"], ["spatial", "Galileo spatial model (daily)"]]) {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = label; b.setAttribute("role", "radio"); b.dataset.k = k;
    b.addEventListener("click", () => { stopAuto(); est = k; layer = "flow"; syncButtons(); render(); });
    eb.appendChild(b);
  }
  syncEstG = () => {
    $("estrow").hidden = !X.spatial || layer !== "flow";
    for (const b of eb.children) { const on = b.dataset.k === est; b.setAttribute("aria-checked", on); b.tabIndex = on ? 0 : -1; }
  };
  $("tourbtn").addEventListener("click", () => { setHour(0); startAuto(0); document.querySelector(".stage").scrollIntoView({ block: "start", behavior: REDUCED ? "auto" : "smooth" }); });
  $("tourx").addEventListener("click", endTour);
  $("tourback").addEventListener("click", () => { stopAuto(); if (tourK > 0) goStep(tourK - 1); });
  $("tournext").addEventListener("click", () => { stopAuto(); if (tourK < TOUR.length - 1) goStep(tourK + 1); else endTour(); });
  $("tourauto").addEventListener("click", () => { if (auto) stopAuto(); else startAuto(Math.min(tourK + (tourK >= 0 && hour === TOUR[tourK].h ? 1 : 0), TOUR.length - 1)); });
  drawMap(); drawStrip(); renderNotes(); renderAbout();
  const slider = $("slider");
  slider.value = hour;
  slider.addEventListener("input", () => { stopAuto(); hour = Number(slider.value); render(); });
  for (const [id, key] of [["o-ov", "ov"], ["o-places", "places"], ["o-gauges", "gauges"], ["o-rain", "rain"]]) $(id).addEventListener("change", e => { over[key] = e.target.checked; render(); });
  $("play").addEventListener("click", () => {
    stopAuto();
    if (timer) { stopPlay(); return; }
    if (hour >= ax.N_H - 1) hour = 0;
    $("play").textContent = "Pause";
    timer = setInterval(() => {
      hour += 1; slider.value = hour; render();
      if (hour >= ax.N_H - 1) { clearInterval(timer); timer = null; $("play").textContent = "Play"; }
    }, 120);
  });
  render();
  if (Q.get("tour") != null) goStep(Math.max(0, Math.min(TOUR.length - 1, Number(Q.get("tour")) - 1 || 0)));
  document.documentElement.dataset.ready = "1";
}
main();
