// The API playground: asks the local API and draws the answers. No libraries, nothing fetched from another host.
"use strict";

// Made-up keys for this local prototype (fixtures/demo-keys.json); they open nothing anywhere else.
const DEMO_KEYS = { research: "ss_demo_research_0001", commercial: "ss_demo_organisation_0001" };
const ORIGIN = location.origin.startsWith("http") ? location.origin : "http://127.0.0.1:8813";
const $ = (id) => document.getElementById(id);
const log = [];
const places = new Map();

const el = (tag, attrs = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v; else if (k === "text") n.textContent = v; else n.setAttribute(k, v);
  }
  for (const k of kids) if (k != null) n.append(k);
  return n;
};
const NS = "http://www.w3.org/2000/svg";
const svgEl = (tag, attrs = {}, text) => {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (text != null) n.textContent = text;
  return n;
};
const fmt = (x, d = 3) => (x == null ? "–" : Number(x).toFixed(d));
const levelWord = (l) => (l || "unknown").replace("_", " ");

function snippet(lang, url, key) {
  const full = ORIGIN + url;
  if (lang === "js") {
    return `const r = await fetch("${full}"${key ? `, {\n  headers: { "X-API-Key": "${key}" },\n}` : ""});\nconst body = await r.json();`;
  }
  if (lang === "py") {
    return `import json, urllib.request\n\nreq = urllib.request.Request("${full}"${key ? `,\n    headers={"X-API-Key": "${key}"}` : ""})\n` +
      `with urllib.request.urlopen(req) as r:\n    body = json.load(r)`;
  }
  return `curl -s${key ? ` -H "X-API-Key: ${key}"` : ""} "${full}"`;
}

function drawLog() {
  const lang = $("lang").value;
  $("request-log").replaceChildren(...log.slice(0, 12).map((e) => {
    const code = snippet(lang, e.url, e.key);
    const copy = el("button", { class: "copy", type: "button", text: "Copy" });
    copy.addEventListener("click", () => navigator.clipboard && navigator.clipboard.writeText(code));
    const raw = el("details", {}, el("summary", { text: "Response" }),
      el("pre", {}, el("code", { text: JSON.stringify(e.body, null, 2) })));
    return el("div", { class: "req" },
      el("div", { class: "head" }, el("span", { class: "code-status", text: String(e.status) }),
        el("code", { text: `GET ${e.url}` }), e.rl ? el("span", { class: "small", text: `RateLimit: ${e.rl}` }) : null, copy),
      el("pre", {}, el("code", { text: code })), raw);
  }));
}

async function call(url) {
  const key = DEMO_KEYS[$("key").value] || "";
  const r = await fetch(url, { headers: key ? { "X-API-Key": key } : {} });
  const body = await r.json();
  log.unshift({ url, key, status: r.status, rl: r.headers.get("RateLimit"), body });
  drawLog();
  return { status: r.status, body };
}

function problem(body) {
  return el("p", { class: "withheld" }, el("strong", { text: `${body.status} ${body.title}. ` }), body.detail || "");
}

function withheldBox(part, what) {
  const names = (part.blockers || []).map((b) => `${b.source} (${b.api_status})`).join(", ");
  return el("div", { class: "withheld" }, el("strong", { text: `${what} withheld. ` }),
    `${part.reason} Blocked by: ${names}.`);
}

const isWithheld = (p) => p && p.withheld === true;

// One horizontal scale, 0 to 100, with the ensemble band and the headline score.
function bandSvg(p) {
  const w = 150, h = 22, x = (v) => 4 + (Math.max(0, Math.min(100, v)) / 100) * (w - 8);
  const s = svgEl("svg", { width: w, height: h, viewBox: `0 0 ${w} ${h}`, role: "img",
    "aria-label": `Score ${p.score}; rain ensemble range ${p.rain_ensemble_range ? `${Math.round(p.rain_ensemble_range.low_index * 100)} to ${Math.round(p.rain_ensemble_range.high_index * 100)}` : "not given"}` });
  s.append(svgEl("line", { x1: 4, x2: w - 4, y1: 11, y2: 11, stroke: "currentColor", "stroke-opacity": 0.25 }));
  const r = p.rain_ensemble_range;
  if (r) {
    const a = x(r.low_index * 100), b = x(r.high_index * 100);
    s.append(svgEl("rect", { class: "band", x: a, y: 6, width: Math.max(2, b - a), height: 10, rx: 2 }));
  }
  if (p.score != null) s.append(svgEl("circle", { class: "dot", cx: x(p.score), cy: 11, r: 4 }));
  return s;
}

function drawForecast(res) {
  const box = $("forecast-body");
  if (res.status !== 200) return box.replaceChildren(problem(res.body));
  const d = res.body.data;
  const cap = (places.get(d.place_id) || {}).capabilities || {};
  if (!d.days.length || cap.pollution_forecast === "none") {
    return box.replaceChildren(el("p", { text: cap.pollution_forecast_note ||
      "No pollution forecast for this place in this build." }));
  }
  const days = d.days.map((day) => {
    const card = el("div", { class: "day" }, el("h3", { text: day.date }));
    const p = day.pollution;
    if (isWithheld(p)) card.append(withheldBox(p, "Pollution forecast"));
    else if (p) {
      card.append(el("p", {}, el("span", { class: `level ${p.level}`, text: levelWord(p.level) }),
        document.createTextNode(` · score ${p.score ?? "–"}`)));
      card.append(bandSvg(p));
      card.append(el("p", { class: "small", text: `Overflows expected to spill: ${p.expected_spilling_overflows ?? "–"}` }));
    }
    const rain = day.rain_48h;
    if (isWithheld(rain)) card.append(withheldBox(rain, "Rain"));
    else if (rain) card.append(el("p", { class: "small", text: `Rain, 48 h: ${rain.mm} mm` }));
    const ec = day.ecoli_exceedance;
    if (isWithheld(ec)) card.append(withheldBox(ec, "E. coli chance"));
    else if (ec) {
      card.append(el("p", { class: "small", text: `E. coli over ${ec.threshold_cfu_per_100ml}: ` +
        `${Math.round(ec.probability * 100)}% (${ec.status}${ec.in_validated_season ? "" : ", outside the validated season"})` }));
    }
    return card;
  });
  box.replaceChildren(
    el("p", { class: "small", text: `Issued ${d.issued_at}. Model ${d.model_version}.` }),
    el("div", { class: "days" }, ...days),
    el("p", { class: "small", text: d.uncertainty ? d.uncertainty.explanation : "" }));
}

function drawNow(res) {
  const box = $("now-body");
  if (res.status !== 200) return box.replaceChildren(problem(res.body));
  const d = res.body.data, rows = [];
  const add = (k, v) => rows.push(el("dt", { text: k }), el("dd", {}, v));
  const p = d.pollution;
  if (isWithheld(p)) add("Pollution now", withheldBox(p, "Pollution now"));
  else if (p) {
    add("Pollution now", el("span", {}, el("span", { class: `level ${p.level}`, text: levelWord(p.level) }),
      document.createTextNode(` · score ${p.score ?? "–"}`)));
    const o = p.overflows || {};
    add("Overflows upstream", document.createTextNode(`${o.monitored_upstream ?? "–"} monitored, ` +
      `${o.discharging_now ?? "–"} discharging now, ${o.spilled_last_48h ?? "–"} spilled in the last 48 hours`));
    if (p.main_source) add("Main source", document.createTextNode(`${p.main_source.name}, ${p.main_source.distance_km} km upstream`));
  }
  const rl = d.river_level;
  if (isWithheld(rl)) add("River level", withheldBox(rl, "River level"));
  else if (rl) add("River level", document.createTextNode(`${rl.level_m} m at ${rl.station.name} (${rl.state}, ${rl.trend_6h ? rl.trend_6h.direction : "no trend"})`));
  const wt = d.water_temperature;
  if (isWithheld(wt)) add("Water temperature", withheldBox(wt, "Water temperature"));
  else if (wt) add("Water temperature", document.createTextNode(`${wt.value_c} °C, ${wt.kind}`));
  box.replaceChildren(el("dl", { class: "kv" }, ...rows));
}

// Brier by lead: the forecast against the overflow climatology, both lower-is-better.
function leadChart(rows) {
  const w = 460, h = 180, pad = 34, max = Math.max(...rows.flatMap((r) => [r.brier, r.climatology_brier])) * 1.1;
  const s = svgEl("svg", { width: "100%", viewBox: `0 0 ${w} ${h}`, role: "img",
    "aria-label": "Brier score by days ahead, forecast against climatology" });
  const y = (v) => h - pad - (v / max) * (h - pad - 10);
  const slot = (w - pad - 10) / rows.length;
  rows.forEach((r, i) => {
    const x0 = pad + i * slot + slot * 0.15, bw = slot * 0.33;
    s.append(svgEl("rect", { class: "bar-clim", x: x0, y: y(r.climatology_brier), width: bw, height: y(0) - y(r.climatology_brier) },
      ), svgEl("rect", { class: "bar-skill", x: x0 + bw, y: y(r.brier), width: bw, height: y(0) - y(r.brier) }));
    s.append(svgEl("text", { x: x0 + bw, y: h - pad + 14, "text-anchor": "middle" }, r.lead === 0 ? "same day" : `${r.lead} ahead`));
    s.lastChild.append(svgEl("title", {}, `${r.lead} days ahead: Brier ${fmt(r.brier, 4)} against climatology ${fmt(r.climatology_brier, 4)}, ${r.n} forecasts`));
  });
  s.append(svgEl("line", { x1: pad, x2: w - 10, y1: y(0), y2: y(0), stroke: "currentColor", "stroke-opacity": 0.4 }));
  s.append(svgEl("text", { x: 2, y: y(max / 1.1) + 4 }, fmt(max / 1.1, 3)), svgEl("text", { x: 2, y: y(0) }, "0"));
  return s;
}

function table(cols, rows) {
  return el("div", { class: "table-wrap" }, el("table", {},
    el("thead", {}, el("tr", {}, ...cols.map((c) => el("th", { text: c })))),
    el("tbody", {}, ...rows.map((r) => el("tr", {}, ...r.map((c) => el("td", { text: c ?? "" })))))));
}

function drawAccuracy(res) {
  const box = $("accuracy-body");
  if (res.status !== 200) return box.replaceChildren(problem(res.body));
  const d = res.body.data;
  if (d.status !== "scored") return box.replaceChildren(el("p", { text: d.note }));
  const kids = [el("p", { class: "small", text: `${d.label} ${d.scoring.from_day} to ${d.scoring.to_day}.` })];
  const sp = d.spills;
  if (isWithheld(sp)) kids.push(withheldBox(sp, "Spill counts"));
  else {
    kids.push(el("p", { text: `${sp.scored_overflows} overflows upstream, ${sp.spill_days} spill days among ` +
      `${sp.overflow_days} overflow-days. Of the ${sp.hits + sp.misses} forecasts made for spill days, ${sp.hits} ` +
      `were at or above the ${Math.round(d.scoring.warn_at * 100)}% line; ${sp.false_alarms} forecasts for dry days were too.` }));
  }
  const bl = d.by_lead;
  if (isWithheld(bl)) kids.push(withheldBox(bl, "Scores by lead"));
  else if (bl.rows.length) {
    kids.push(el("p", { class: "small" }, el("span", { text: "■ ", style: "color:#a9c4cc" }), "climatology  ",
      el("span", { text: "■ ", style: "color:#0b5c73" }), "SwimSignal forecast"));
    kids.push(leadChart(bl.rows));
    kids.push(table(["Days ahead", "Forecasts", "Spill share", "Brier", "Climatology Brier"],
      bl.rows.map((r) => [r.lead, r.n, `${(r.spill_share * 100).toFixed(1)}%`, fmt(r.brier, 4), fmt(r.climatology_brier, 4)])));
  }
  const sv = d.service;
  if (sv && !isWithheld(sv) && sv.by_lead.length) {
    kids.push(el("h3", { text: "The whole service, same window" }));
    kids.push(table(["Days ahead", "Forecasts", "Brier", "Climatology Brier"],
      sv.by_lead.map((r) => [r.lead, r.n, fmt(r.brier_cal, 4), fmt(r.climatology_brier, 4)])));
  }
  box.replaceChildren(...kids);
}

function drawIssued(res) {
  const box = $("issued-body");
  if (res.status !== 200) return box.replaceChildren(problem(res.body));
  const d = res.body.data;
  const rows = d.issues.map((iss) => isWithheld(iss)
    ? ["withheld", iss.reason, "", "", "", "", ""]
    : [iss.issued_at.slice(0, 16).replace("T", " "),
      iss.now.score != null ? `${levelWord(iss.now.level)} ${iss.now.score}` : "no figure",
      ...[0, 1, 2, 3, 4].map((i) => (iss.days[i] && iss.days[i].score != null ? `${iss.days[i].score}` : "–"))]);
  box.replaceChildren(el("p", { class: "small", text: `${d.total} issues kept; the latest ${rows.length} shown.` }),
    table(["Issued (UTC)", "Now", "Same day", "1 ahead", "2 ahead", "3 ahead", "4 ahead"], rows));
}

function drawCredits(bodies) {
  const seen = new Map();
  for (const b of bodies) for (const a of ((b && b.meta && b.meta.attribution) || [])) seen.set(a.source, a);
  $("credits-body").replaceChildren(table(["Source", "Licence", "Credit line"],
    [...seen.values()].map((a) => [a.source, a.licence, a.attribution])));
}

async function loadPlace() {
  const pid = $("place").value;
  if (!pid) return;
  const base = `/v1/places/${encodeURIComponent(pid)}`;
  const [fc, now, acc, iss] = await Promise.all([call(`${base}/forecast`), call(`${base}/conditions`),
    call(`${base}/performance`), call(`${base}/forecasts/issued?limit=5`)]);
  drawForecast(fc); drawNow(now); drawAccuracy(acc); drawIssued(iss);
  drawCredits([fc.body, now.body, acc.body, iss.body]);
  const profile = (fc.body.meta || {}).profile;
  const withheld = [fc, now, acc, iss].reduce((n, r) => n + (((r.body.meta || {}).withheld) || []).length, 0);
  $("status").textContent = fc.status === 200
    ? `Profile: ${profile}. ${withheld ? `${withheld} parts withheld under this profile.` : "Nothing withheld."}`
    : `${fc.body.title}: ${fc.body.detail}`;
}

async function loadPlaces(q) {
  const res = await call(`/v1/places?limit=50${q ? `&q=${encodeURIComponent(q)}` : ""}`);
  const sel = $("place");
  if (res.status !== 200) {
    $("status").textContent = `${res.body.title}: ${res.body.detail}`;
    return;
  }
  const list = res.body.data.places;
  for (const p of list) places.set(p.id, p);
  // Places with a forecast first, so the first one shown has something to draw.
  const ranked = [...list].sort((a, b) => (a.capabilities.pollution_forecast === "none") - (b.capabilities.pollution_forecast === "none"));
  const keep = list.some((p) => p.id === sel.value) ? sel.value : (ranked[0] || {}).id;
  sel.replaceChildren(...ranked.map((p) => {
    const none = p.capabilities.pollution_forecast === "none";
    const o = el("option", { value: p.id, text: `${p.name}${p.distance_km != null ? ` (${p.distance_km} km)` : ""}${none ? " (no spill forecast)" : ""}` });
    if (p.id === keep) o.selected = true;
    return o;
  }));
  if (!res.body.data.places.length) $("status").textContent = "No place matches. Try another name or town.";
  else await loadPlace();
}

$("search").addEventListener("submit", (e) => { e.preventDefault(); loadPlaces($("q").value.trim()); });
$("all").addEventListener("click", () => { $("q").value = ""; loadPlaces(""); });
$("place").addEventListener("change", loadPlace);
$("key").addEventListener("change", () => ($("place").value ? loadPlace() : loadPlaces("")));
$("lang").addEventListener("change", drawLog);
loadPlaces("").catch((e) => { $("status").textContent = `The local API did not answer: ${e.message}`; });
