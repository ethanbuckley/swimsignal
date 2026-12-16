// River Wharfe twin prototype: draws one snapshot (data/wharfe-2026-12-15.json) on a time slider.
// Observed hours (left of "now") show only what instruments recorded; hours after "now" show only model output,
// drawn dashed or hatched. The pollution spread layer is a model with no validation and is off by default.
"use strict";

const SNAPSHOT = new URLSearchParams(location.search).get("data") || "data/wharfe-2026-12-15.json";
const NS = "http://www.w3.org/2000/svg";
const BACK = 72, AHEAD = 120, NOW_I = BACK - 1, N_H = BACK + AHEAD;
const PULSE = { waterShare: 0.6, halfLifeH: 24, maxAgeH: 96 };   // assumptions, see the layer's note
// Flood-peak arrival times down the main river, hours after the peak at Netherside Hall (F1906), against distance
// above Tadcaster's outlet point (m). Medians of storm peaks in Feb 2024 to Jan 2025 (EA Hydrology API, hourly;
// docs/RIVER-TWIN-PHASE2-2026-12.md section 9). "usual": the Netherside peak inside its usual range; "above": over
// its top. The test period (Feb 2025 to Nov 2026) gave the same medians within an hour at every gauge.
const PEAK_ARRIVAL = {
  usual: [[84876, 0], [60010, 3], [56798, 3.2], [44802, 5], [39450, 6], [31665, 7], [19963, 9], [13262, 10], [2717, 14]],
  above: [[84876, 0], [60010, 2], [56798, 3], [44802, 4], [39450, 5], [31665, 7], [19963, 9], [13262, 10], [2717, 15]],
};
const EDGE_SPEED = { up: 2.3, down: 0.73 };   // m/s beyond the table: its first and last reach
// Hours for a flood peak to go from distance a to distance b (b < a, metres above the outlet point).
function peakHours(table, a, b) {
  const T = x => {
    if (x >= table[0][0]) return -(x - table[0][0]) / EDGE_SPEED.up / 3600;
    const last = table[table.length - 1];
    if (x <= last[0]) return last[1] + (last[0] - x) / EDGE_SPEED.down / 3600;
    for (let i = 1; i < table.length; i++) if (x >= table[i][0]) {
      const [x0, t0] = table[i - 1], [x1, t1] = table[i];
      return t0 + (t1 - t0) * (x0 - x) / (x0 - x1);
    }
    return 0;
  };
  return T(b) - T(a);
}
// Metres downstream from distance a reached after `hours` (search on the monotone arrival curve).
function reach(table, a, hours, maxM) {
  if (hours <= 0) return 0;
  let lo = 0, hi = maxM;
  if (peakHours(table, a, a - hi) <= hours) return hi;
  for (let k = 0; k < 40; k++) { const mid = (lo + hi) / 2; if (peakHours(table, a, a - mid) < hours) lo = mid; else hi = mid; }
  return lo;
}

const $ = id => document.getElementById(id);
const el = (tag, attrs = {}, parent) => {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
};
const fmtH = ms => new Date(ms).toLocaleString("en-GB", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/London" });

let S, startMs, nowMs, proj, sel = "F1902", hour = NOW_I, timer = null;
const layers = { rain: true, ov: true, places: true, pulse: false };

// ---------- level bands (the site's rule, flows.RiverState.label: position in the gauge's usual range)
function band(level, g) {
  if (level == null) return null;
  const f = (level - g.typical_low) / (g.typical_high - g.typical_low);
  return f < 0.15 ? "low" : f < 0.6 ? "usual" : f <= 1.0 ? "high" : "vhigh";
}
const BAND_COL = { low: "var(--lv-low)", usual: "var(--lv-usual)", high: "var(--lv-high)", vhigh: "var(--lv-vhigh)" };
const BAND_WORD = { low: "low", usual: "usual", high: "high", vhigh: "very high" };

function levelAt(id, i) {
  const m = S.modelBy[id];
  if (i <= NOW_I) return { v: m.obs[i], kind: "obs" };
  const l = i - NOW_I;
  return { v: m.p50[l - 1], lo: m.p10[l - 1], hi: m.p90[l - 1], kind: "fc" };
}

// ---------- projection
function makeProj(w, h, pad) {
  let x0 = 180, x1 = -180, y0 = 90, y1 = -90;
  for (const [lon, lat] of S.outline) { x0 = Math.min(x0, lon); x1 = Math.max(x1, lon); y0 = Math.min(y0, lat); y1 = Math.max(y1, lat); }
  const k = Math.cos((y0 + y1) / 2 * Math.PI / 180);
  const sx = (w - 2 * pad) / ((x1 - x0) * k), sy = (h - 2 * pad) / (y1 - y0), s = Math.min(sx, sy);
  const ox = (w - (x1 - x0) * k * s) / 2, oy = (h - (y1 - y0) * s) / 2;
  return { p: (lon, lat) => [ox + (lon - x0) * k * s, oy + (y1 - lat) * s], s, k };
}
const pts = c => c.map(([lon, lat]) => proj.p(lon, lat).map(v => v.toFixed(1)).join(",")).join(" ");

// ---------- paths downstream from each overflow, for the spread layer
function lineLengths(c) {   // metres along a lon/lat polyline, flat-earth
  const out = [0];
  for (let i = 1; i < c.length; i++) {
    const dx = (c[i][0] - c[i - 1][0]) * 111320 * Math.cos(c[i][1] * Math.PI / 180), dy = (c[i][1] - c[i - 1][1]) * 110540;
    out.push(out[i - 1] + Math.hypot(dx, dy));
  }
  return out;
}
function buildPath(o) {
  // points from the overflow to the outlet, each with metres downstream of the overflow
  const path = [];
  let link = S.links[o.link], first = true, acc = 0;
  while (link) {
    const L = lineLengths(link.c), tot = L[L.length - 1] || 1, scale = link.len / tot;
    const fromM = first ? o.frac * link.len : 0;
    for (let i = 0; i < link.c.length; i++) {
      const m = L[i] * scale;
      if (m < fromM) continue;
      path.push([link.c[i][0], link.c[i][1], acc + m - fromM]);
    }
    acc += link.len - fromM; first = false;
    link = link.next == null ? null : S.links[link.next];
  }
  return path;
}
function slicePath(path, a, b) {   // part of the path between a and b metres downstream
  const out = [];
  const at = m => {
    for (let i = 1; i < path.length; i++) if (path[i][2] >= m) {
      const p = path[i - 1], q = path[i], f = (m - p[2]) / ((q[2] - p[2]) || 1);
      return [p[0] + f * (q[0] - p[0]), p[1] + f * (q[1] - p[1])];
    }
    return null;
  };
  const end = path.length ? path[path.length - 1][2] : 0;
  a = Math.max(0, a); b = Math.min(end, b);
  if (b <= a) return out;
  const pa = at(a); if (pa) out.push(pa);
  for (const p of path) if (p[2] > a && p[2] < b) out.push([p[0], p[1]]);
  const pb = at(b); if (pb) out.push(pb);
  return out;
}

// ---------- map
let G = {};
const LABEL_AT = { F1906: [-14, -8, "end"], F1903: [-12, -12, "end"], F1902: [8, 26, "start"], L2009: [0, 30, "middle"], L2008: [0, -18, "middle"], L2007: [0, 30, "middle"], L2005: [0, 30, "middle"], F2004: [8, -16, "start"], F2002: [10, 24, "start"] };   // hand-placed so neighbouring labels do not collide
function drawMap() {
  const svg = $("map"), W = 1000, H = 800;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  proj = makeProj(W, H, 30);
  const defs = el("defs", {}, svg);
  const hatch = el("pattern", { id: "hatch", width: 8, height: 8, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, defs);
  el("rect", { width: 8, height: 8, fill: "rgba(255,255,255,0)" }, hatch);
  el("line", { x1: 0, y1: 0, x2: 0, y2: 8, stroke: "rgba(255,255,255,.55)", "stroke-width": 3 }, hatch);
  el("polygon", { points: pts(S.outline), fill: "#eef3f1", stroke: "#c9d4d0", "stroke-width": 1.5 }, svg);
  const clip = el("clipPath", { id: "catch" }, defs);
  el("polygon", { points: pts(S.outline) }, clip);
  G.rain = el("g", { "clip-path": "url(#catch)" }, svg);
  // rain cells: 0.05 degree squares
  const half = 0.025;
  G.cells = S.rain_grid.map(([lat, lon]) => {
    const [x0, y0] = proj.p(lon - half, lat + half), [x1, y1] = proj.p(lon + half, lat - half);
    const g = el("g", {}, G.rain);
    const r = el("rect", { x: x0, y: y0, width: x1 - x0, height: y1 - y0 }, g);
    const h = el("rect", { x: x0, y: y0, width: x1 - x0, height: y1 - y0, fill: "url(#hatch)" }, g);
    return { r, h };
  });
  G.rivers = el("g", { fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round" }, svg);
  G.links = S.links.map(l => {
    const w = Math.max(1, Math.min(7, Math.sqrt(l.up / 1000) * 0.55));
    return el("polyline", { points: pts(l.c), "stroke-width": w.toFixed(2) }, G.rivers);
  });
  G.pulse = el("g", { fill: "none", "stroke-linecap": "round" }, svg);
  G.places = el("g", {}, svg);
  const gaugeNames = new Set(S.gauges.map(g => g.label));
  for (const t of S.towns) {
    if (gaugeNames.has(t.name)) continue;
    const [x, y] = proj.p(t.lon, t.lat);
    el("text", { x: x - 8, y: t.name === "Grassington" ? y + 22 : y - 8, "text-anchor": "end", "font-size": 14, "font-style": "italic", fill: "#56666f", stroke: "#fff", "stroke-width": 3, "paint-order": "stroke" }, G.places).textContent = t.name;
  }
  for (const p of S.places) {
    const [x, y] = proj.p(p.lon, p.lat);
    const bw = p.kind === "bathing water";
    const m = bw ? el("rect", { x: x - 6, y: y - 6, width: 12, height: 12, transform: `rotate(45 ${x} ${y})`, fill: "#fff", stroke: "#0b6e78", "stroke-width": 2.5 }, G.places)
      : el("circle", { cx: x, cy: y, r: 4.5, fill: "#fff", stroke: "#0b6e78", "stroke-width": 2 }, G.places);
    el("title", {}, m).textContent = p.name + (bw ? " (designated bathing water: Environment Agency samples May to September)" : "");
  }
  G.ov = el("g", {}, svg);
  G.ovMarks = S.overflows.map(o => {
    const [x, y] = proj.p(o.lon, o.lat);
    const m = el("rect", { x: x - 4, y: y - 4, width: 8, height: 8, rx: 1.5, "stroke-width": 1.5 }, G.ov);
    el("title", {}, m).textContent = `Storm overflow ${o.id}, to ${o.watercourse}` + (o.snap_m > 100 ? ` (outlet ${o.snap_m} m from the mapped river: position approximate)` : "");
    return m;
  });
  G.gauges = el("g", {}, svg);
  G.gMarks = {};
  for (const g of S.gauges) {
    const [x, y] = proj.p(g.lon, g.lat);
    const grp = el("g", { class: "gauge", style: "cursor:pointer", tabindex: 0, role: "button", "aria-label": `Gauge ${g.label}` }, G.gauges);
    const ring = el("circle", { cx: x, cy: y, r: 13, fill: "none", stroke: "#0f1c23", "stroke-width": 2.5 }, grp);
    const c = el("circle", { cx: x, cy: y, r: 8.5, stroke: "#fff", "stroke-width": 2.5 }, grp);
    const [dx, dy, anc] = LABEL_AT[g.id] || [12, 18, "start"];
    const t = el("text", { x: x + dx, y: y + dy, "text-anchor": anc, "font-size": 14, "font-weight": 700, fill: "#0f1c23", stroke: "#fff", "stroke-width": 3, "paint-order": "stroke" }, grp);
    t.textContent = g.label;
    grp.addEventListener("click", () => { sel = g.id; render(); });
    grp.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { sel = g.id; render(); e.preventDefault(); } });
    G.gMarks[g.id] = { c, ring };
  }
  G.rg = el("g", {}, svg);
  G.rgMarks = S.rain_gauges.map(r => {
    const [x, y] = proj.p(r.lon, r.lat);
    const c = el("circle", { cx: x, cy: y, r: 5, fill: "#fff", stroke: "rgb(32,110,200)", "stroke-width": 2 }, G.rg);
    const t = el("text", { x: x + 7, y: y + 4, "font-size": 12, fill: "rgb(20,80,160)", stroke: "#fff", "stroke-width": 3, "paint-order": "stroke" }, G.rg);
    return { c, t, r, tt: el("title", {}, c) };
  });
  // scale bar, 10 km
  const [sx, sy] = proj.p(S.outline.reduce((a, p) => Math.min(a, p[0]), 9), S.outline.reduce((a, p) => Math.min(a, p[1]), 99));
  const px10 = 10000 / 111320 * proj.k * proj.s / Math.cos(54 * Math.PI / 180) * Math.cos(54 * Math.PI / 180);
  el("line", { x1: 40, y1: H - 30, x2: 40 + px10, y2: H - 30, stroke: "#56666f", "stroke-width": 3 }, svg);
  el("text", { x: 40, y: H - 38, "font-size": 13, fill: "#56666f" }, svg).textContent = "10 km";
  void sx; void sy;
}

function overflowState(o, t) {   // "on", "off", or "none" (no observation: future)
  if (t > nowMs) return "none";
  for (const [a, b, kind] of o.events) {
    const s = Date.parse(a), e = b ? Date.parse(b) : (kind === "running" ? nowMs + 1 : s + 15 * 60e3);
    if (s <= t && t < Math.max(e, s + 15 * 60e3)) return "on";
  }
  return o.status_now === -1 && t > nowMs - 3600e3 ? "offline" : "off";
}

function renderMap() {
  const t = startMs + hour * 3600e3, fc = hour > NOW_I;
  // rain
  G.rain.style.display = layers.rain ? "" : "none";
  const k = Math.min(S.rain_field_3h.length - 1, Math.floor(hour / 3));
  const f = S.rain_field_3h[k];
  G.cells.forEach((c, i) => {
    const mm = f[i] || 0;
    const a = mm <= 0 ? 0 : Math.min(0.7, 0.08 + Math.sqrt(mm) * 0.18);
    c.r.setAttribute("fill", `rgba(${getComputedStyle(document.documentElement).getPropertyValue("--rain")}, ${a.toFixed(2)})`);
    c.h.style.display = fc && mm > 0 ? "" : "none";
  });
  G.rg.style.display = layers.rain && !fc ? "" : "none";
  for (const m of G.rgMarks) {
    let s = 0, n = 0;
    for (let j = Math.max(0, hour - 2); j <= Math.min(hour, BACK - 1); j++) { const v = m.r.hourly[j]; if (v != null) { s += v; n++; } }
    m.t.textContent = n && s >= 0.1 ? `${s.toFixed(1)} mm` : "";   // dry hours show no label, to keep the map readable
    m.c.setAttribute("stroke-dasharray", n ? "" : "2 2");
    m.tt.textContent = `Environment Agency rain gauge ${m.r.id}: ${n ? s.toFixed(1) + " mm in the last 3 hours (record)" : "no reading for these hours"}`;
  }
  // rivers
  G.links.forEach((p, i) => {
    const l = S.links[i], g = S.gaugeBy[l.gauge], lv = levelAt(l.gauge, hour), b = band(lv.v, g);
    p.setAttribute("stroke", b ? BAND_COL[b] : "#c3cbd0");
    p.setAttribute("stroke-dasharray", fc ? "6 4" : "");
  });
  // gauges
  for (const g of S.gauges) {
    const lv = levelAt(g.id, hour), b = band(lv.v, g), m = G.gMarks[g.id];
    m.c.setAttribute("fill", b ? BAND_COL[b] : "#c3cbd0");
    m.c.setAttribute("stroke-dasharray", fc ? "3 2" : "");
    m.ring.style.display = g.id === sel ? "" : "none";
  }
  // overflows
  G.ov.style.display = layers.ov ? "" : "none";
  S.overflows.forEach((o, i) => {
    const st = overflowState(o, t), m = G.ovMarks[i];
    m.setAttribute("fill", st === "on" ? "var(--ov-on)" : st === "none" ? "#fff" : "var(--ov-off)");
    m.setAttribute("stroke", st === "on" ? "#7a1515" : st === "none" ? "var(--ov-off)" : "#fff");
    const w = st === "on" ? 14 : 8;
    m.setAttribute("width", w); m.setAttribute("height", w);
    if (st === "on") G.ov.appendChild(m);
    const [x, y] = proj.p(o.lon, o.lat);
    m.setAttribute("x", x - w / 2); m.setAttribute("y", y - w / 2);
  });
  G.places.style.display = layers.places ? "" : "none";
  // modelled spread
  G.pulse.innerHTML = "";
  if (layers.pulse) {
    for (const o of S.overflows) for (const [a, b, kind] of o.events) {
      const s = Date.parse(a);
      if (s > t || s > nowMs) continue;
      const e = b ? Math.min(Date.parse(b), t) : (kind === "running" ? Math.min(t, nowMs) : s + 15 * 60e3);
      const ageH = (t - s) / 3600e3, sinceEndH = Math.max(0, (t - Math.max(e, s + 15 * 60e3)) / 3600e3);
      if (sinceEndH > PULSE.maxAgeH) continue;
      // Water released between s and e. Far edge: as fast as a flood peak travels (measured, by the level at the
      // overflow's gauge when it started); near edge: the last water at 0.6 of that speed (a wide channel's mean
      // velocity is about 3/5 of its flood-wave speed), counted from the end of the discharge.
      const g = S.gaugeBy[S.links[o.link].gauge], lv = levelAt(g.id, Math.max(0, Math.min(NOW_I, Math.round((s - startMs) / 3600e3))));
      const table = lv.v != null && (lv.v - g.typical_low) / (g.typical_high - g.typical_low) > 1 ? PEAK_ARRIVAL.above : PEAK_ARRIVAL.usual;
      const len = o.path.length ? o.path[o.path.length - 1][2] : 0;
      const far = reach(table, o.dist_out_m, ageH, len), near = reach(table, o.dist_out_m, sinceEndH * PULSE.waterShare, len);
      const seg = slicePath(o.path, near, far);
      if (seg.length < 2) continue;
      const op = 0.85 * Math.pow(0.5, sinceEndH / PULSE.halfLifeH);
      el("polyline", { points: pts(seg), stroke: "var(--pulse)", "stroke-opacity": op.toFixed(2), "stroke-width": 7 }, G.pulse);
    }
  }
  // mode tag
  const mode = $("mode");
  mode.className = "mode " + (fc ? "fc" : "obs");
  mode.innerHTML = fc ? `Modelled forecast, +${hour - NOW_I} h<small>${fmtH(t)}</small>` : `Observed${hour === NOW_I ? ", now" : `, ${NOW_I - hour} h ago`}<small>${fmtH(t)}</small>`;
}

// ---------- chart
function renderChart() {
  const svg = $("chart"), W = 440, H = 330, L = 40, R = 8, T = 84, B = 24;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.innerHTML = "";
  const g = S.gaugeBy[sel], m = S.modelBy[sel];
  $("gtitle").textContent = `${g.label} gauge`;
  $("gmeta").textContent = `Environment Agency station ${g.id}. Usual range ${g.typical_low} to ${g.typical_high} m; highest on record ${g.max_on_record} m. ${(g.dist_out_m / 1000).toFixed(0)} km above Tadcaster.`;
  const lv = [...m.obs, ...m.p10, ...m.p90, ...m.model_past, g.typical_low, g.typical_high].filter(v => v != null);
  let y0 = Math.min(...lv), y1 = Math.max(...lv);
  const padY = (y1 - y0) * 0.08; y0 -= padY; y1 += padY;
  const x = i => L + (W - L - R) * i / (N_H - 1), y = v => T + (H - T - B) * (1 - (v - y0) / (y1 - y0));
  // usual range shading
  el("rect", { x: L, y: y(g.typical_high), width: W - L - R, height: Math.max(0, y(g.typical_low) - y(g.typical_high)), fill: "#eef4f6" }, svg);
  el("text", { x: W - R - 4, y: y(g.typical_high) + 13, "text-anchor": "end", "font-size": 11, fill: "#56666f" }, svg).textContent = "usual range";
  // y ticks
  const step = niceStep((y1 - y0) / 4);
  for (let v = Math.ceil(y0 / step) * step; v <= y1; v += step) {
    el("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: "#e6ecee" }, svg);
    el("text", { x: L - 6, y: y(v) + 4, "text-anchor": "end", "font-size": 11, fill: "#56666f" }, svg).textContent = v.toFixed(step < 0.1 ? 2 : 1);
  }
  el("text", { x: 2, y: T - 8, "font-size": 11, fill: "#56666f" }, svg).textContent = "level, m";
  // day ticks
  for (let i = 0; i < N_H; i++) {
    const d = new Date(startMs + i * 3600e3);
    if (d.getUTCHours() === 0) {
      el("line", { x1: x(i), x2: x(i), y1: T, y2: H - B, stroke: "#eef2f3" }, svg);
      el("text", { x: x(i) + 3, y: H - 8, "font-size": 11, fill: "#56666f" }, svg).textContent = d.toLocaleDateString("en-GB", { weekday: "short", day: "numeric", timeZone: "UTC" });
    }
  }
  // rain bars at top (mm per hour, catchment mean above this gauge)
  const rain = [...m.rain_past, ...m.rain_p50], rmax = Math.max(2, ...m.rain_p90, ...m.rain_past);
  const ry = v => 8 + 46 * (v / rmax), bw = (W - L - R) / N_H;
  for (let i = 0; i < N_H; i++) {
    const v = rain[i] || 0, fc = i > NOW_I;
    if (fc) {
      const hi = m.rain_p90[i - BACK] || 0;
      if (hi > 0) el("rect", { x: x(i) - bw / 2, y: 8, width: bw, height: ry(hi) - 8, fill: "rgba(32,110,200,.15)" }, svg);
    }
    if (v > 0) el("rect", { x: x(i) - bw / 2, y: 8, width: bw, height: ry(v) - 8, fill: fc ? "rgba(32,110,200,.55)" : "rgba(32,110,200,.9)" }, svg);
  }
  el("text", { x: 2, y: 20, "font-size": 11, fill: "rgb(20,80,160)" }, svg).textContent = "rain";
  el("text", { x: 2, y: 33, "font-size": 9, fill: "#56666f" }, svg).textContent = `to ${rmax.toFixed(1)}`;
  el("text", { x: 2, y: 44, "font-size": 9, fill: "#56666f" }, svg).textContent = "mm/h";
  el("line", { x1: L, x2: W - R, y1: 58, y2: 58, stroke: "#e6ecee" }, svg);
  // forecast band
  let band = "";
  for (let l = 1; l <= AHEAD; l++) band += `${x(NOW_I + l)},${y(m.p90[l - 1])} `;
  for (let l = AHEAD; l >= 1; l--) band += `${x(NOW_I + l)},${y(m.p10[l - 1])} `;
  band = `${x(NOW_I)},${y(m.obs[NOW_I])} ` + band;
  el("polygon", { points: band, fill: "var(--model-band)" }, svg);
  const line = (vals, i0) => vals.map((v, j) => (v == null ? null : `${x(i0 + j)},${y(v)}`)).filter(Boolean).join(" ");
  el("polyline", { points: line(m.model_past, 0), fill: "none", stroke: "#8f99a1", "stroke-width": 1.5, "stroke-dasharray": "2 3" }, svg);
  el("polyline", { points: `${x(NOW_I)},${y(m.obs[NOW_I])} ` + line(m.p50, NOW_I + 1), fill: "none", stroke: "var(--model)", "stroke-width": 2.5, "stroke-dasharray": "7 4" }, svg);
  el("polyline", { points: line(m.obs, 0), fill: "none", stroke: "var(--obs)", "stroke-width": 2.5 }, svg);
  // now and cursor
  el("line", { x1: x(NOW_I), x2: x(NOW_I), y1: 4, y2: H - B, stroke: "#0f1c23", "stroke-width": 1.5 }, svg);
  el("text", { x: x(NOW_I) - 4, y: T - 6, "text-anchor": "end", "font-size": 11, "font-weight": 700 }, svg).textContent = "observed";
  el("text", { x: x(NOW_I) + 4, y: T - 6, "font-size": 11, "font-weight": 700, fill: "var(--model)" }, svg).textContent = "modelled";
  el("line", { x1: x(hour), x2: x(hour), y1: 4, y2: H - B, stroke: "#e2622b", "stroke-width": 2 }, svg);
  // readout
  const cur = levelAt(sel, hour), b = band2(cur.v, g);
  const t = startMs + hour * 3600e3;
  $("readout").innerHTML = cur.kind === "obs"
    ? `<strong>${fmtH(t)}:</strong> recorded ${cur.v == null ? "no reading" : cur.v.toFixed(2) + " m"}${b ? `, ${b} for this gauge` : ""}.`
    : `<strong>${fmtH(t)}:</strong> model's middle estimate ${cur.v.toFixed(2)} m (10 to 90% range ${cur.lo.toFixed(2)} to ${cur.hi.toFixed(2)} m)${b ? `, ${b} for this gauge` : ""}. ${skillWord(m, hour - NOW_I)}`;
}
const band2 = (v, g) => { const b = band(v, g); return b ? BAND_WORD[b] : null; };
function niceStep(r) { const p = Math.pow(10, Math.floor(Math.log10(r))), q = r / p; return (q < 1.5 ? 1 : q < 3.5 ? 2 : q < 7.5 ? 5 : 10) * p; }

function nearestLead(m, l) {
  const ls = Object.keys(m.scores_test).map(Number).sort((a, b) => a - b);
  return ls.reduce((a, b) => (Math.abs(b - l) < Math.abs(a - l) ? b : a), ls[0]);
}
function skillWord(m, l) {
  const k = nearestLead(m, l), s = m.scores_test[k];
  if (!s) return "";
  const [, pers, , hyb] = s;
  return hyb < pers ? `On the 10 held-back days, at about ${k} h ahead the model beat "the level stays as it is" (typical error ${(hyb * 100).toFixed(0)} cm against ${(pers * 100).toFixed(0)} cm).`
    : `On the 10 held-back days, at about ${k} h ahead the model did no better than "the level stays as it is" (${(hyb * 100).toFixed(0)} cm against ${(pers * 100).toFixed(0)} cm).`;
}

// ---------- time strip under the slider: catchment rain and overflow monitors discharging
function drawStrip() {
  const W = 1000, H = 30, svg = el("svg", { viewBox: `0 0 ${W} ${H}`, preserveAspectRatio: "none" });
  const x = i => W * (i + 0.5) / N_H, bw = W / N_H;
  const m = S.modelBy.F2002, rain = [...m.rain_past, ...m.rain_p50], rmax = Math.max(1, ...rain);
  for (let i = 0; i < N_H; i++) {
    if (rain[i] > 0) el("rect", { x: x(i) - bw / 2, y: 0, width: bw, height: 13 * rain[i] / rmax, fill: i > NOW_I ? "rgba(32,110,200,.45)" : "rgba(32,110,200,.85)" }, svg);
    if (i <= NOW_I) {
      const t = startMs + i * 3600e3 + 1800e3;
      const n = S.overflows.filter(o => overflowState(o, t) === "on").length;
      if (n) el("rect", { x: x(i) - bw / 2, y: H - 3 * Math.min(5, n), width: bw, height: 3 * Math.min(5, n), fill: "var(--ov-on)" }, svg);
    }
  }
  el("rect", { x: x(NOW_I) + bw / 2, y: 0, width: W - x(NOW_I) - bw / 2, height: H, fill: "url(#striphatch)", opacity: 0.0 }, svg);
  el("line", { x1: x(NOW_I) + bw / 2, x2: x(NOW_I) + bw / 2, y1: 0, y2: H, stroke: "#0f1c23", "stroke-width": 2 }, svg);
  $("strip").appendChild(svg);
  $("strip").title = "Top: catchment rain (dark: Open-Meteo's estimate of what fell; light: forecast). Bottom: overflow monitors discharging (records only).";
}

// ---------- skill table and notes
function renderSkill() {
  const leads = [3, 6, 24, 72, 120];
  const fitFrom = new Date(Date.parse(S.time.record_start) + 120 * 3600e3).toISOString().slice(0, 10);   // first 5 days spin the model up
  let h = `<p>Each gauge's model was fitted on ${fitFrom} to ${S.time.test_start.slice(0, 10)} and scored on <strong>${S.time.test_start.slice(0, 10)} to ${S.time.now.slice(0, 10)}</strong>, which it did not see.
  The table gives the typical error (root mean square, in centimetres) of three forecasts made every 3 hours: <em>stays</em> (the level now held flat),
  <em>physics</em> (the rain-driven model alone) and <em>model</em> (physics plus the learned correction, the line on the chart).
  Green: the model beat "stays". <strong>These scores flatter the model</strong>: the test used the rain that fell, as Open-Meteo estimated it afterwards,
  not the forecast rain that was known at the time. Ten days is a short test: one more storm could change these numbers a lot.</p>`;
  h += `<table class="sk"><thead><tr><th>Gauge</th>${leads.map(l => `<th colspan="3">${l} h ahead</th>`).join("")}</tr><tr><th></th>${leads.map(() => "<th>stays</th><th>physics</th><th>model</th>").join("")}</tr></thead><tbody>`;
  for (const g of S.gauges) {
    const m = S.modelBy[g.id];
    h += `<tr><td>${g.label}</td>`;
    for (const l of leads) {
      const s = m.scores_test[l];
      if (!s) { h += "<td></td><td></td><td></td>"; continue; }
      const [, p, ph, hy] = s;
      h += `<td>${(p * 100).toFixed(0)}</td><td>${(ph * 100).toFixed(0)}</td><td class="${hy < p ? "better" : "worse"}">${(hy * 100).toFixed(0)}</td>`;
    }
    h += "</tr>";
  }
  h += "</tbody></table>";
  const wins = S.gauges.map(g => S.modelBy[g.id].scores_test).map(s => leads.map(l => s[l] && s[l][3] < s[l][1]));
  const byLead = leads.map((l, j) => `${wins.filter(w => w[j]).length} of ${wins.length} at ${l} h`);
  h += `<p>The model beat "stays" at ${byLead.join(", ")}. Close to now the river changes little, so "stays" is hard to beat at the lower gauges; the model earns its place a day or more ahead, after rain.</p>`;
  $("skilltable").innerHTML = h;
}

function renderAbout() {
  const c = S.counts;
  $("about").innerHTML = `<h2>What this is</h2>
  <p><strong>One river, as a working model.</strong> The Wharfe above Tadcaster: ${c.km_of_river} km of mapped river (OS Open Rivers), 10 Environment Agency level gauges,
  ${S.rain_gauges.length} EA rain gauges with readings, and ${c.overflows} storm overflow monitors whose outlets drain to it (all Yorkshire Water).
  Inputs were read at ${fmtH(Date.parse(S.time.inputs_read))}; "now" is the last hour every gauge had reported.</p>
  <h2>Why the Wharfe</h2>
  <ul>
    <li><strong>Dense, live gauges.</strong> Ten level gauges from Kettlewell to Tadcaster, about one every 10 km of main river, all reporting every 15 minutes. Five of them are already in SwimSignal's river-level research set.</li>
    <li><strong>Overflow records with start and stop times.</strong> All ${c.overflows} monitors are in the national live feed SwimSignal already polls, and Yorkshire Water publishes its own event history under CC BY 4.0, a second record to check the first against.</li>
    <li><strong>Independent water-quality data.</strong> Two designated bathing waters (Ilkley since 2021, Wetherby since 2024) with about 20 Environment Agency E. coli samples a season, plus the iWharfe citizen-science series (2019 to 2021, OGL, already in the repository). The Thames has more sensors, but its lower river is lock-managed and tidal and would need a far bigger model; the Wye has no designated river bathing water and its Welsh half needs Dŵr Cymru's permission; the Dart has no designated river bathing water.</li>
    <li><strong>A fast river.</strong> The upper Wharfe rises within hours of rain on the Dales, so a 5-day window shows whole storms passing through.</li>
  </ul>
  <h2>How the model works</h2>
  <p><strong>Physics part.</strong> For each gauge, hourly rain over the land that drains to it fills two "buckets": a fast one (water running off the surface, emptying over hours) and a slow one (water through the soil and rock, emptying over days). Rain on wet ground counts for more. The gauge level is a weighted sum of the two buckets. A handful of numbers per gauge (a delay, two emptying times, whether wetness matters, and the weights of each bucket) are fitted to the level record.</p>
  <p><strong>Learned part.</strong> At the moment of each forecast the physics part is wrong by a known amount. A correction, fitted on past forecasts, says how much of that error to carry forward at each hour ahead. With 30 days of one river this is the most the data supports: a neural network would have more weights than there are storms to learn from. A larger record (years of the EA Hydrology archive) is the next step before a learned model can do more.</p>
  <p><strong>Uncertainty.</strong> The forecast is run once for each of the ${S.ensemble_members} members of ECMWF's ensemble rain forecast, then the band is widened by the 10th and 90th percentiles of the held-back errors. It widens further ahead because the rain forecasts spread apart.</p>
  <h2>What is observed and what is modelled</h2>
  <ul>
    <li><strong>Observed:</strong> gauge levels before now (solid black line, solid river colours), EA rain gauge totals (white circles, before now only), and overflow monitors' reported discharges (red squares).</li>
    <li><strong>Modelled, past and future:</strong> the rain squares come from Open-Meteo's weather models, an estimate even before now; after now they are forecasts and drawn hatched. River colours after now are the forecast's middle estimate, drawn dashed.</li>
    <li><strong>Not modelled:</strong> overflows after now. The model does not forecast new discharges, so every monitor shows hollow after now.</li>
    <li><strong>Modelled and unvalidated:</strong> the pollution spread layer (off by default). See its note.</li>
  </ul>
  <h2>Limits</h2>
  <ul>
    <li>Thirty days of records hold only a few storms; one gauge's whole fit rests on them. The scores above are a development check on seen data, not a frozen test.</li>
    <li>The level is a straight-line sum of the buckets, and the record held no large flood, so floods above the usual range are untested.</li>
    <li>${S.overflows.filter(o => o.snap_m > 100).length} overflow outlets lie more than 100 m from the mapped river and are placed approximately. The build's hand-checked joins are not applied here.</li>
    <li>When the build missed the end of a discharge, its end is taken from the next poll, which can be hours later (${S.overflows.reduce((a, o) => a + o.events.filter(e => e[2] === "next poll").length, 0)} such events in this window).</li>
  </ul>
  <h2>Sources and licences</h2>
  <ul>${Object.values(S.sources).map(s => `<li>${s}</li>`).join("")}</ul>`;
}

function render() { renderMap(); renderChart(); }

async function main() {
  S = await (await fetch(SNAPSHOT)).json();
  startMs = Date.parse(S.time.start); nowMs = Date.parse(S.time.now);
  S.modelBy = Object.fromEntries(S.model.map(m => [m.id, m]));
  S.gaugeBy = Object.fromEntries(S.gauges.map(g => [g.id, g]));
  for (const o of S.overflows) o.path = buildPath(o);
  const q = new URLSearchParams(location.search);
  if (q.get("h") != null) hour = Math.max(0, Math.min(N_H - 1, NOW_I + Number(q.get("h"))));
  if (q.get("gauge") && S.gaugeBy[q.get("gauge")]) sel = q.get("gauge");
  if (q.get("pulse") === "1") { layers.pulse = true; $("l-pulse").checked = true; $("pulsenote").hidden = false; }
  drawMap(); drawStrip(); renderSkill(); renderAbout();
  $("maplegend").innerHTML = `<span><i style="background:var(--lv-low)"></i>low</span><span><i style="background:var(--lv-usual)"></i>usual</span><span><i style="background:var(--lv-high)"></i>high</span><span><i style="background:var(--lv-vhigh)"></i>very high</span>
    <span><i class="dash"></i>forecast level</span><span><i class="sq" style="background:var(--ov-on)"></i>overflow discharging (record)</span><span><i class="sq" style="background:var(--ov-off)"></i>not discharging</span>
    <span><i class="sq" style="background:rgba(32,110,200,.5)"></i>rain, 3 hours (model estimate)</span><span><i class="sq" style="background:#fff;border:2px solid rgb(32,110,200);border-radius:50%"></i>rain gauge, last 3 hours (record)</span><span><i class="sq" style="background:#fff;border:2px solid #0b6e78;transform:rotate(45deg)"></i>bathing water</span>`;
  const slider = $("slider");
  slider.value = hour;
  slider.addEventListener("input", () => { hour = Number(slider.value); render(); });
  for (const [id, key] of [["l-rain", "rain"], ["l-ov", "ov"], ["l-places", "places"], ["l-pulse", "pulse"]]) {
    $(id).addEventListener("change", e => { layers[key] = e.target.checked; if (key === "pulse") $("pulsenote").hidden = !e.target.checked; render(); });
  }
  $("play").addEventListener("click", () => {
    if (timer) { clearInterval(timer); timer = null; $("play").textContent = "Play"; return; }
    if (hour >= N_H - 1) hour = 0;
    $("play").textContent = "Pause";
    timer = setInterval(() => {
      hour += 1; slider.value = hour; render();
      if (hour >= N_H - 1) { clearInterval(timer); timer = null; $("play").textContent = "Play"; }
    }, 120);
  });
  render();
}
main();
