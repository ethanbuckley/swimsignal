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

  // What the river is doing, from summarise(): the band (the site's own, flows.RiverState.label: where the level sits
  // in the Environment Agency's usual range), the direction over six hours, and the level a day before.
  const direction = c => c === null ? null : Math.abs(c) < STEADY_M ? "Steady" : c > 0 ? "Rising" : "Falling";

  function plain(s, scale) {
    if (!s) return { word: "No reading in two days", moving: null, was: null };
    if (s.stale) return { word: "No recent reading", moving: null, was: null };
    const lo = scale && scale.typicalRangeLow, hi = scale && scale.typicalRangeHigh;
    const i = Number.isFinite(lo) && Number.isFinite(hi) && hi > lo ? (s.value - lo) / (hi - lo) : null;
    const band = i === null ? null : i < 0.15 ? "Low" : i < 0.6 ? "Usual" : i < 1 ? "High" : "Very high";
    const d = sinceYesterday(s.points);
    return { word: band || s.value.toFixed(2) + " m", moving: direction(s.change), was: d === null ? null : s.value - d };
  }

  // Where each mark of the scale sits, in pixels from the bottom of a scale `height` tall.
  function scaleMarks(s, scale, was, floodFrom, height) {
    const lo = scale.typicalRangeLow, hi = scale.typicalRangeHigh, other = was === null ? s.value : was;
    const bottom = Math.min(0, lo, s.value, other), top = Math.max(floodFrom, hi, s.value, other) + 0.2;
    const y = v => Math.round((v - bottom) / (top - bottom) * height);
    const out = { now: y(s.value), lo: y(lo), hi: y(hi), flood: y(floodFrom), was: was === null ? null : y(was) };
    // Yesterday's words move clear of today's where the two levels are close; its line stays where it is.
    out.wasWords = out.was === null ? null : Math.abs(out.now - out.was) >= 40 ? out.was : out.was <= out.now ? out.now - 40 : out.now + 40;
    return out;
  }

  function path(points) {
    const t0 = points[0].t, t1 = points[points.length - 1].t;
    const vs = points.map(p => p.v), lo = Math.min(...vs), hi = Math.max(...vs);
    const span = Math.max(hi - lo, 0.1), mid = (hi + lo) / 2;   // a flat river draws flat, not as noise
    return points.map((p, i) => (i ? "L" : "M") + (100 * (p.t - t0) / Math.max(t1 - t0, 1)).toFixed(1) + " " +
      (22 - 36 * (p.v - mid) / span).toFixed(1)).join("");
  }

  const api = { summarise, changeWords, sinceYesterday, direction, plain, scaleMarks, path };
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

  const ARROW = { Rising: "M12 20V5M6 11l6-6 6 6", Falling: "M12 4v15M6 13l6 6 6-6", Steady: "M4 12h15M13 6l6 6-6 6" };
  const el = (tag, cls, words) => { const n = document.createElement(tag); if (cls) n.className = cls; if (words) n.textContent = words; return n; };

  function arrow(into, moving) {
    into.replaceChildren();
    if (!moving) return;
    const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg"), line = document.createElementNS(ns, "path");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    line.setAttribute("d", ARROW[moving]);
    svg.append(line);
    into.append(svg, document.createTextNode(moving));
  }

  function draw(box, s, scale, was, flood) {
    const m = scaleMarks(s, scale, was, flood, 220);
    const at = (cls, y, words) => { const n = el("div", cls, words); n.style.bottom = y + "px"; return n; };
    const tube = el("div", "yk-tube"), usual = at("yk-usual", m.lo), water = el("div", "yk-water");
    usual.style.height = m.hi - m.lo + "px";
    water.style.height = m.now + "px";
    tube.append(usual, water);
    const now = at("yk-mark yk-left", m.now);
    now.append(el("b", "", s.value.toFixed(2) + " m"), document.createTextNode("now"));
    // The two right-hand labels are one line each and hang above and below their lines, so they never meet.
    const floods = at("yk-right", m.flood - 6, flood.toFixed(2) + " m: low land floods");
    const top = at("yk-right", m.hi - 18, scale.typicalRangeHigh.toFixed(2) + " m: top of usual");
    const parts = [tube, at("yk-flood", m.flood), at("yk-top", m.hi), floods, top, now];
    if (was !== null) parts.push(at("yk-was", m.was), at("yk-mark yk-left", m.wasWords, was.toFixed(2) + " m yesterday"));
    box.replaceChildren(...parts);
    box.setAttribute("aria-label", "River level " + s.value.toFixed(2) + " metres" + (was === null ? "" : ", " + was.toFixed(2) + " this time yesterday") +
      ". Top of the usual range " + scale.typicalRangeHigh.toFixed(2) + " metres. Low land can flood from " + flood.toFixed(2) + " metres.");
    box.hidden = false;
  }

  async function answer(box) {
    const q = cls => box.querySelector(cls);
    const now = Date.now(), flood = Number(box.dataset.flood);
    const city = read(box.dataset.station, box.dataset.measure, now).then(r => {
      const w = plain(r.s, r.scale);
      q(".yk-word").textContent = ["Low", "Usual", "High", "Very high"].includes(w.word) ? "River level: " + w.word.toLowerCase() : w.word;
      arrow(q(".yk-head .yk-move"), w.moving);
      if (r.s) q(".yk-when").textContent = "Ouse at the Viking Recorder, " + clock(r.s.at);
      if (r.s && !r.s.stale && Number.isFinite(r.scale && r.scale.typicalRangeHigh)) draw(q(".yk-scale"), r.s, r.scale, w.was, flood);
      return w;
    }).catch(() => { q(".yk-word").textContent = "Gauge not read"; return null; });
    Promise.all([city, read(box.dataset.upStation, box.dataset.upMeasure, now)]).then(([w, r]) => {
      if (!w || !w.moving || !r.s || r.s.stale || r.s.change === null) return;
      const node = (place, moving) => { const n = el("div", "node", place), a = el("span", "yk-move"); arrow(a, moving); n.append(a); return n; };
      const strip = q(".yk-strip");
      strip.replaceChildren(node("Boroughbridge", direction(r.s.change)), el("div", "gap", "about 6 hours ahead"), node("York", w.moving));
      strip.hidden = false;
    }).catch(() => {});
    get(BASE + "floods?lat=53.95095&long=-1.07887&dist=3").then(items => {
      const on = items.filter(f => f.severityLevel <= 3);
      q(".yk-warn").textContent = on.length ? on.map(f => f.severity + ": " + f.description).join(". ") : "No flood alert or warning within 3 km";
    }).catch(() => { q(".yk-warn").textContent = "Flood warnings could not be read"; });
  }

  document.querySelectorAll(".yk-g").forEach(fill);
  document.querySelectorAll(".yk-now[data-station]").forEach(answer);
})(typeof window === "undefined" ? globalThis : window);
