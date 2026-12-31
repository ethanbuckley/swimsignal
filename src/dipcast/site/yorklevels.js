// York's river level cards (the Ouse's and Foss's pages): each gauge's last two days, read from the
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

  // The filled curve: readings {t, v} on a chart w by h, with room for the flood line above them. Days start at
  // midnight in London.
  function shape(points, hi, floodFrom, w, h) {
    const t0 = points[0].t, t1 = points[points.length - 1].t;
    const top = Math.max(floodFrom + 0.45, hi, ...points.map(p => p.v)) + 0.1, bottom = Math.min(0, ...points.map(p => p.v));
    const x = t => 4 + (w - 12) * (t - t0) / Math.max(t1 - t0, 1), y = v => h - h * (v - bottom) / (top - bottom);
    const line = points.map((p, i) => (i ? "L" : "M") + x(p.t).toFixed(1) + " " + y(p.v).toFixed(1)).join("");
    const london = new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/London", weekday: "short", hour: "2-digit", hourCycle: "h23" });
    const days = [];
    for (let t = Math.ceil(t0 / H) * H; t <= t1; t += H) {
      const parts = london.formatToParts(t), part = n => parts.find(p => p.type === n).value;
      if (part("hour") === "00") days.push({ x: x(t), name: part("weekday") });
    }
    return { x, y, line, days };
  }

  // "River high and falling": the answer in one line.
  function headline(w) {
    const band = { "Low": "low", "Usual": "at a usual level", "High": "high", "Very high": "very high" }[w.word];
    if (!band) return w.word;
    return "River " + band + (w.moving ? " and " + w.moving.toLowerCase() : "");
  }

  function path(points) {
    const t0 = points[0].t, t1 = points[points.length - 1].t;
    const vs = points.map(p => p.v), lo = Math.min(...vs), hi = Math.max(...vs);
    const span = Math.max(hi - lo, 0.1), mid = (hi + lo) / 2;   // a flat river draws flat, not as noise
    return points.map((p, i) => (i ? "L" : "M") + (100 * (p.t - t0) / Math.max(t1 - t0, 1)).toFixed(1) + " " +
      (22 - 36 * (p.v - mid) / span).toFixed(1)).join("");
  }

  // Said first when the river is high: the water is a danger of its own, ahead of anything the sewage figures say.
  const force = w => w.word === "High" || w.word === "Very high" ?
    "High water runs faster and stronger. That is a danger whatever the sewage forecast says." : "";

  const api = { force, summarise, changeWords, sinceYesterday, direction, plain, shape, headline, path };
  if (typeof module !== "undefined" && module.exports) { module.exports = api; return; }

  const BASE = "https://environment.data.gov.uk/flood-monitoring/id/";
  const RANGE = { above: "Above its usual range.", within: "Within its usual range.", below: "Below its usual range." };
  const clock = t => new Intl.DateTimeFormat("en-GB", { weekday: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/London" }).format(t);
  const get = async url => { const r = await fetch(url); if (!r.ok) throw new Error(r.status); return (await r.json()).items; };

  // The readings the build saved into the page, in the shape the Agency's own come in; {} where there are none.
  function savedReadings(el) {
    let all = {};
    try { all = JSON.parse(el.textContent); } catch (e) { /* none saved */ }
    const out = {};
    for (const [station, v] of Object.entries(all || {})) out[station] = {
      scale: v.scale || {}, readings: (v.readings || []).map(r => ({ dateTime: r[0], value: r[1] })) };
    return out;
  }
  const tag = document.getElementById("yk-saved");
  const SAVED = tag ? savedReadings(tag) : {};

  // A gauge's saved reading, summarised as of now, so an old one is marked old; null where none was saved.
  function savedFor(station, now) {
    const v = SAVED[station];
    const s = v ? summarise(v.readings, v.scale, now) : null;
    return s ? { s, scale: v.scale } : null;
  }

  async function read(station, measure, now, hours) {
    const since = new Date(now - hours * H).toISOString().slice(0, 13) + ":00:00Z";
    const [st, readings] = await Promise.all([get(BASE + "stations/" + station),
      get(BASE + "measures/" + measure + "/readings?since=" + since + "&_sorted&_limit=800")]);
    return { s: summarise(readings, st.stageScale, now), scale: st.stageScale };
  }

  // The Agency's answer, unless it is older than the one already on the page.
  const newer = (live, shown) => live.s && (!shown || live.s.at >= shown.s.at);
  const WAITING = " Saved reading; asking for a newer one.", FAILED = " Saved reading; a newer one could not be fetched.";

  function gauge(card, r, note) {
    const box = card.querySelector(".now");
    const say = words => { const p = document.createElement("p"); p.className = "say"; p.textContent = words; return p; };
    const s = r.s, fig = document.createElement("span");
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
    const when = say((s.stale ? "Old reading, from " : "At ") + clock(s.at) + ". Last 48 hours above." + note);
    box.replaceChildren(fig, ...(s.stale ? [] : [say(changeWords(s.change)), say(RANGE[s.range] || "")]), svg, when);
  }

  async function fill(card) {
    const box = card.querySelector(".now"), now = Date.now();
    const say = words => { const p = document.createElement("p"); p.className = "say"; p.textContent = words; box.replaceChildren(p); };
    const shown = savedFor(card.dataset.station, now);
    if (shown) gauge(card, shown, WAITING);
    try {
      const live = await read(card.dataset.station, card.dataset.measure, now, 48);
      if (newer(live, shown)) gauge(card, live, "");
      else if (shown) gauge(card, shown, FAILED);
      else say("No reading in the last two days.");
    } catch (e) {
      if (shown) gauge(card, shown, FAILED);
      else say("The gauge could not be read just now.");
    }
  }

  // The level as a filled curve over quiet bands. Every value written into the markup is a number or a weekday.
  function draw(into, s, scale, flood) {
    const w = Math.max(into.clientWidth || 320, 260), h = 190, lo = scale.typicalRangeLow, hi = scale.typicalRangeHigh;
    const c = shape(s.points, hi, flood, w, h), n = v => v.toFixed(1), last = s.points[s.points.length - 1];
    const band = (cls, from, to) => `<rect class="${cls}" x="0" width="${w}" y="${n(from)}" height="${n(to - from)}"/>`;
    into.innerHTML = `<svg viewBox="0 0 ${w} ${h + 20}" aria-hidden="true">` +
      band("flood", 0, c.y(flood)) + band("above", c.y(flood), c.y(hi)) + band("usual", c.y(hi), h) +
      c.days.map(d => `<path class="grid" d="M${n(d.x)} 0V${h}"/><text class="day" x="${n(d.x + 4)}" y="${h + 16}">${d.name}</text>`).join("") +
      `<path class="water" d="${c.line}L${n(c.x(last.t))} ${h}L${n(c.x(s.points[0].t))} ${h}Z"/><path class="line" d="${c.line}"/>` +
      `<circle class="dot" cx="${n(c.x(last.t))}" cy="${n(c.y(last.v))}" r="6"/>` +
      `<text class="tf" x="8" y="${n(c.y(flood) - 8)}">Low land floods from ${flood.toFixed(2)} m</text>` +
      `<text class="ta" x="8" y="${n(c.y(hi) - 7)}">Above usual</text>` +
      `<text class="tu" x="8" y="${n(c.y(hi) + 17)}">Usual, up to ${hi.toFixed(2)} m</text></svg>`;
    into.setAttribute("aria-label", "River level over five days, last reading " + s.value.toFixed(2) + " metres. Top of the usual range " +
      hi.toFixed(2) + " metres. Low land can flood from " + flood.toFixed(2) + " metres.");
  }

  async function answer(box) {
    const q = cls => box.querySelector(cls);
    const now = Date.now(), flood = Number(box.dataset.flood);
    // The level, its chart and the headline. An old saved reading gives no headline about the river now.
    const level = (r, note) => {
      const w = plain(r.s, r.scale);
      q(".yk-word").textContent = note && r.s.stale ? "Checking the river…" : headline(w);
      q(".yk-force").textContent = force(w);
      q(".yk-card").hidden = false;
      q(".yk-fig").textContent = r.s.value.toFixed(2) + " m";
      const d = w.was === null ? null : r.s.value - w.was;
      q(".yk-when").textContent = "Viking Recorder, " + clock(r.s.at) + (d === null || r.s.stale ? "." : Math.abs(d) < STEADY_M ?
        ". About the same as yesterday." : ". " + (d > 0 ? "Up " : "Down ") + Math.abs(d).toFixed(2) + " m since this time yesterday.") + note;
      if (Number.isFinite(r.scale && r.scale.typicalRangeHigh)) draw(q(".yk-chart"), r.s, r.scale, flood);
      return w;
    };
    const upstream = (w, r) => {
      if (!w || !w.moving || !r || !r.s || r.s.stale || r.s.change === null) return;
      q(".yk-up").textContent = "Upstream at Boroughbridge the Ure is " + direction(r.s.change).toLowerCase() +
        ". In December it ran about 6 hours ahead of York.";
    };
    const shown = savedFor(box.dataset.station, now), shownUp = savedFor(box.dataset.upStation, now);
    if (shown) upstream(level(shown, WAITING), shownUp);
    get(BASE + "floods?lat=53.95095&long=-1.07887&dist=3").then(items => {
      const on = items.filter(f => f.severityLevel <= 3), say = q(".yk-warn");
      say.classList.toggle("on", on.length > 0);
      say.textContent = on.length ? on.map(f => f.severity + ": " + f.description).join(". ") : "No flood alert or warning within 3 km";
    }).catch(() => { q(".yk-warn").textContent = "Flood warnings could not be read"; });
    const city = read(box.dataset.station, box.dataset.measure, now, 120).then(live => {
      if (newer(live, shown)) return level(live, "");
      if (shown) return level(shown, FAILED);
      q(".yk-word").textContent = headline(plain(null));
      return null;
    }).catch(() => {
      if (shown) return level(shown, FAILED);
      q(".yk-word").textContent = "The river gauge could not be read";
      return null;
    });
    Promise.all([city, read(box.dataset.upStation, box.dataset.upMeasure, now, 48)]).then(([w, live]) => upstream(w, newer(live, shownUp) ? live : shownUp)).catch(() => {});
  }

  document.querySelectorAll(".yk-g").forEach(fill);
  document.querySelectorAll(".yk-now[data-station]").forEach(answer);
})(typeof window === "undefined" ? globalThis : window);
