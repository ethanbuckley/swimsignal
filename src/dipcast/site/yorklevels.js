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

  function path(points) {
    const t0 = points[0].t, t1 = points[points.length - 1].t;
    const vs = points.map(p => p.v), lo = Math.min(...vs), hi = Math.max(...vs);
    const span = Math.max(hi - lo, 0.1), mid = (hi + lo) / 2;   // a flat river draws flat, not as noise
    return points.map((p, i) => (i ? "L" : "M") + (100 * (p.t - t0) / Math.max(t1 - t0, 1)).toFixed(1) + " " +
      (22 - 36 * (p.v - mid) / span).toFixed(1)).join("");
  }

  const api = { summarise, changeWords, path };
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

  document.querySelectorAll(".yk-g").forEach(fill);
})(typeof window === "undefined" ? globalThis : window);
