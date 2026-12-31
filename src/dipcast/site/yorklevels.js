// York's river level cards (york/ and the Ouse's and Foss's pages): each gauge's last two days, read from the
// Environment Agency by the visitor's browser. summarise() is pure and tested in tests/site_yorklevels.test.cjs.
(function (root) {
  "use strict";
  const H = 3600e3, STALE_H = 3, STEADY_M = 0.03;

  // readings: [{dateTime, value}] in any order; scale: the station's {typicalRangeLow, typicalRangeHigh}.
  function summarise(readings, scale, now) {
    const r = (readings || []).filter(x => Number.isFinite(x.value) && !Number.isNaN(Date.parse(x.dateTime)))
      .map(x => ({ t: Date.parse(x.dateTime), v: x.value })).sort((a, b) => a.t - b.t);
    if (!r.length) return null;
    const last = r[r.length - 1];
    const out = { value: last.v, at: last.t, stale: now - last.t > STALE_H * H, change: null, range: null, points: r };
    // The reading nearest six hours before the last one, within half an hour of it.
    let then = null;
    for (const x of r) if (Math.abs(last.t - 6 * H - x.t) <= H / 2 && (!then || Math.abs(last.t - 6 * H - x.t) < Math.abs(last.t - 6 * H - then.t))) then = x;
    if (then) out.change = last.v - then.v;
    const lo = scale && scale.typicalRangeLow, hi = scale && scale.typicalRangeHigh;
    if (Number.isFinite(lo) && Number.isFinite(hi)) out.range = last.v > hi ? "above" : last.v < lo ? "below" : "within";
    return out;
  }

  function changeWords(c) {
    if (c === null) return "No reading six hours earlier to compare.";
    if (Math.abs(c) < STEADY_M) return "Little change in six hours.";
    return (c > 0 ? "Up " : "Down ") + Math.abs(c).toFixed(2) + " m in six hours.";
  }

  // The change since 24 hours before the last reading, from the reading nearest that time within an hour; else null.
  function sinceYesterday(points) {
    const last = points[points.length - 1], want = last.t - 24 * H;
    let then = null;
    for (const p of points) if (Math.abs(p.t - want) <= H && (!then || Math.abs(p.t - want) < Math.abs(then.t - want))) then = p;
    return then ? last.v - then.v : null;
  }

  // The river in plain words, from summarise(): {head, detail}. The bands are the site's own (flows.RiverState.label):
  // where the level sits in the Environment Agency's usual range.
  function plain(s, scale, floodFrom) {
    if (!s) return { head: "The city gauge has not reported in the last two days.", detail: "" };
    if (s.stale) return { head: "The city gauge has not reported recently, so we can't say what the river is doing.", detail: "" };
    const lo = scale && scale.typicalRangeLow, hi = scale && scale.typicalRangeHigh;
    const i = Number.isFinite(lo) && Number.isFinite(hi) && hi > lo ? (s.value - lo) / (hi - lo) : null;
    const band = i === null ? null : i < 0.15 ? "low" : i < 0.6 ? "at a usual level" : i <= 1 ? "high" : "very high";
    const moving = s.change === null ? null : Math.abs(s.change) < STEADY_M ? "steady" : s.change > 0 ? "rising" : "falling";
    const head = "The Ouse in York is " + ([band, moving].filter(Boolean).join(" and ") || "being measured") + ".";
    const d = sinceYesterday(s.points);
    const bits = [s.value.toFixed(2) + " m at the Viking Recorder" + (d === null ? "" : Math.abs(d) < STEADY_M ?
      ", about the same as this time yesterday" : ", " + Math.abs(d).toFixed(2) + " m " + (d > 0 ? "higher" : "lower") + " than this time yesterday") + "."];
    if (Number.isFinite(hi)) bits.push("Its usual range goes up to " + hi.toFixed(2) + " m" +
      (i >= 0.6 && i <= 1 ? ", so it is near the top of it." : "."));
    if (Number.isFinite(floodFrom)) bits.push(s.value >= floodFrom ?
      "It is above " + floodFrom.toFixed(2) + " m, where the Environment Agency says low-lying land can flood." :
      "The Environment Agency says low-lying land can flood from " + floodFrom.toFixed(2) + " m.");
    return { head, detail: bits.join(" ") };
  }

  function upstreamWords(s) {
    if (!s || s.stale || s.change === null) return "";
    const moving = Math.abs(s.change) < STEADY_M ? "steady" : s.change > 0 ? "rising" : "falling";
    return "Upstream at Boroughbridge the Ure is " + moving + ". In December 2026 it tended to move about six hours before York did.";
  }

  function path(points) {
    const t0 = points[0].t, t1 = points[points.length - 1].t;
    const vs = points.map(p => p.v), lo = Math.min(...vs), hi = Math.max(...vs);
    const span = Math.max(hi - lo, 0.1), mid = (hi + lo) / 2;   // a flat river draws flat, not as noise
    return points.map((p, i) => (i ? "L" : "M") + (100 * (p.t - t0) / Math.max(t1 - t0, 1)).toFixed(1) + " " +
      (22 - 36 * (p.v - mid) / span).toFixed(1)).join("");
  }

  const api = { summarise, changeWords, sinceYesterday, plain, upstreamWords, path };
  if (typeof module !== "undefined" && module.exports) { module.exports = api; return; }

  const BASE = "https://environment.data.gov.uk/flood-monitoring/id/";
  const RANGE = { above: "Above its usual range.", within: "Within its usual range.", below: "Below its usual range." };
  const clock = t => new Intl.DateTimeFormat("en-GB", { weekday: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/London" }).format(t);
  const get = async url => { const r = await fetch(url); if (!r.ok) throw new Error(r.status); return (await r.json()).items; };

  async function fill(card) {
    const box = card.querySelector(".now");
    const say = words => { const p = document.createElement("p"); p.className = "say"; p.textContent = words; return p; };
    try {
      const now = Date.now(), since = new Date(now - 48 * H).toISOString().slice(0, 19) + "Z";
      const [station, readings] = await Promise.all([get(BASE + "stations/" + card.dataset.station),
        get(BASE + "measures/" + card.dataset.measure + "/readings?since=" + since + "&_sorted&_limit=500")]);
      const s = summarise(readings, station.stageScale, now);
      if (!s) { box.replaceChildren(say("No reading in the last two days.")); return; }
      const fig = document.createElement("span");
      fig.className = "fig";
      fig.textContent = s.value.toFixed(2) + " m";
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("viewBox", "0 0 100 44");
      svg.setAttribute("preserveAspectRatio", "none");
      svg.setAttribute("role", "img");
      svg.setAttribute("aria-label", "Level over the last 48 hours");
      const line = document.createElementNS("http://www.w3.org/2000/svg", "path");
      line.setAttribute("d", path(s.points));
      svg.append(line);
      const when = say((s.stale ? "Old reading, from " : "At ") + clock(s.at) + ". Last 48 hours above.");
      box.replaceChildren(fig, ...(s.stale ? [] : [say(changeWords(s.change)), say(RANGE[s.range] || "")]), svg, when);
    } catch (e) {
      box.replaceChildren(say("The gauge could not be read just now."));
    }
  }

  async function read(station, measure, now) {
    const since = new Date(now - 48 * H).toISOString().slice(0, 19) + "Z";
    const [st, readings] = await Promise.all([get(BASE + "stations/" + station),
      get(BASE + "measures/" + measure + "/readings?since=" + since + "&_sorted&_limit=500")]);
    return { s: summarise(readings, st.stageScale, now), scale: st.stageScale };
  }

  async function answer(box) {
    const set = (cls, words) => { box.querySelector(cls).textContent = words; };
    const now = Date.now();
    read(box.dataset.station, box.dataset.measure, now).then(r => {
      const w = plain(r.s, r.scale, Number(box.dataset.flood));
      set(".head", w.head); set(".detail", w.detail);
    }).catch(() => set(".head", "The river gauge could not be read just now."));
    read(box.dataset.upStation, box.dataset.upMeasure, now).then(r => set(".up", upstreamWords(r.s))).catch(() => {});
    get(BASE + "floods?lat=53.95095&long=-1.07887&dist=3").then(items => {
      const on = items.filter(f => f.severityLevel <= 3);
      set(".warn", on.length ? "Environment Agency, within 3 km of Blue Bridge: " + on.map(f => f.severity + " for " + f.description).join("; ") + "." :
        "No Environment Agency flood alert or warning is in force within 3 km of Blue Bridge.");
    }).catch(() => set(".warn", "Flood warnings could not be read just now."));
  }

  document.querySelectorAll(".yk-g").forEach(fill);
  document.querySelectorAll(".yk-now").forEach(answer);
})(typeof window === "undefined" ? globalThis : window);
