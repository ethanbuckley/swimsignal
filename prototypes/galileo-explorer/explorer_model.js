// Galileo Explorer: the plain rules behind each layer, with no drawing code, so Node can test them
// (tests/galileo_explorer_model.test.cjs) and the page can use them unchanged.
//
// Every value the page shows carries a "kind" so the drawing code can never mix them up:
//   measured   an instrument's record (EA gauge level, Tadcaster flow, rain gauge, overflow monitor)
//   rated      a measured level turned into flow with a rating curve fitted to EA's own published flows
//   estimated  no instrument at this place: scaled from a measured station (flow on river links)
//   forecast   a model's value for an hour after "now" (twin levels, flows from those levels, rain)
//   published  what SwimSignal told swimmers at the time (its daily risk word, itself a model)
//   after      recorded after "now": hindsight, used only to check forecasts
//   none       nothing known (gap, regulated river, no forecast)
"use strict";

const KINDS = ["measured", "rated", "estimated", "forecast", "published", "after", "none"];

// Hours on the time bar: index 0 is 72 hours before now, NOW_I is now, then 120 forecast hours.
function timeAxis(back, ahead) {
  return { BACK: back, AHEAD: ahead, NOW_I: back - 1, N_H: back + ahead };
}

// Flow at a station for hour index i. Before or at now: the record (measured or rated). After now: the forecast's
// middle value with its 10 to 90% range, and the record after now kept apart as hindsight.
function stationFlow(st, i, ax) {
  if (i <= ax.NOW_I) {
    const v = st.obs[i];
    return { v: v == null ? null : v, kind: v == null ? "none" : st.kind === "rated" ? "rated" : "measured" };
  }
  const l = i - ax.NOW_I - 1;
  const after = st.after ? st.after[l] : null;
  return { v: st.p50[l], lo: st.p10[l], hi: st.p90[l], kind: "forecast", after: after == null ? null : after };
}

// Estimated flow on a river link: its estimated catchment area times the donor station's flow per square
// kilometre at the same hour (the area-ratio method). Regulated rivers (reservoirs upstream) get no estimate.
// `alt` is the same estimate from the other donor, kept for the model-comparison layer.
function linkFlow(link, i, ax, F) {
  if (link.regulated) return { v: null, kind: "none", why: "regulated" };
  const other = link.donor === "F1903" ? "F2002" : "F1903";
  if (i <= ax.NOW_I) {
    const q = F.q_spec[link.donor][i], qa = F.q_spec[other][i];
    return { v: q == null ? null : q * link.area, alt: qa == null ? null : qa * link.area, kind: q == null ? "none" : "estimated" };
  }
  const l = i - ax.NOW_I - 1, f = F.f_spec[link.donor], fa = F.f_spec[other];
  return { v: f.p50[l] * link.area, lo: f.p10[l] * link.area, hi: f.p90[l] * link.area, alt: fa.p50[l] * link.area, kind: "forecast" };
}

// Galileo's spatial estimator (ProjectGalileo PR 18): one value a day for each link, with an 80% interval.
// Days are EA water days, 09:00 to 09:00 UTC, labelled by their start date. A day is shown only once it has closed,
// so the hours since 09:00 on the last day before "now" have no value yet, and nothing after now is estimated.
// Codes in the file: e estimated, x smaller than any training catchment, m measured (a live gauge within 2 km with
// a catchment within 25% of the reach's, scaled by area; no range).
const WD_MS = 9 * 3600e3;
function waterDay(tMs) { return new Date(tMs - WD_MS).toISOString().slice(0, 10); }
function spatialAt(SP, link, li, tMs, nowMs) {
  if (tMs > nowMs) return { v: null, kind: "none", why: "after" };
  if (link.regulated) return { v: null, kind: "none", why: "regulated" };
  const d = waterDay(tMs), k = SP.dates.indexOf(d);
  if (k < 0) return { v: null, kind: "none", why: d > SP.dates[SP.dates.length - 1] ? "open" : "before", date: d };
  const r = SP.links[li][k];
  if (!r || r[3] === "x") return { v: null, kind: "none", why: "small", date: d };
  if (r[0] == null) return { v: null, kind: "none", why: "gap", date: d };
  if (r[3] === "m") return { v: r[0], kind: "measured", date: d };
  return { v: r[0], lo: r[1], hi: r[2], kind: "estimated", date: d };
}
// Area-ratio estimate for the same water day: the link's area times the donor station's daily flow per km2.
function areaRatioDaily(SP, link, k, F, donor) {
  const st = F.stations[donor], q = SP.station_daily[donor][k];
  return q == null ? null : q / st.area_km2 * link.area;
}

// How far to trust an area-ratio estimate. The thresholds are rules of thumb, not fitted: hydrologists usually
// limit area scaling to donors with an area within a factor of 2 (some allow 0.5 to 1.5), and the spatial thread's
// national benchmark (ProjectGalileo PR 18, daily flow, never-gauged sites) found skill falling with distance to the
// nearest gauge (median NSE of log flow about 0.68 within 10 km, 0.64 at 25 km, 0.62 at 50 km).
function confidence(link) {
  if (link.regulated) return { cls: "none", why: "Reservoirs upstream hold and release water, so scaling a natural river's flow says nothing here." };
  if (link.gauge) return { cls: "station", why: "A flow station sits on this reach." };
  const r = link.ratio, d = link.dist_km;
  const inRatio = r >= 0.5 && r <= 2, nearRatio = r >= 0.2 && r <= 5;
  if (inRatio && d <= 15) return { cls: "higher", why: `Catchment ${fmtRatio(r)} the donor's, ${d.toFixed(0)} km away.` };
  if (nearRatio && d <= 30) return { cls: "medium", why: `Catchment ${fmtRatio(r)} the donor's, ${d.toFixed(0)} km away.` };
  return { cls: "lower", why: `Catchment ${fmtRatio(r)} the donor's, ${d.toFixed(0)} km away: small or distant streams respond faster than the big river they are scaled from.` };
}
function fmtRatio(r) {
  if (r >= 0.95 && r <= 1.05) return "about the same size as";
  if (r > 1) return `${r.toFixed(1)} times`;
  const inv = 1 / r;
  return inv >= 100 ? "under 1% of" : `1/${inv.toFixed(inv < 10 ? 1 : 0)} of`;
}

// SwimSignal's published risk at a place for hour index i: the forecast issued most recently before the end of that
// hour (after now: the one known at now). Before or at now it reports the issue's "now" word; after now, the daily
// word for that date in Europe/London.
function riskAt(place, i, ax, startMs) {
  const k = place.track[Math.min(i, ax.NOW_I)];
  if (k == null) return { level: null, kind: "none" };
  const iss = place.issues[k];
  if (i <= ax.NOW_I) return { level: iss.now_level, score: iss.now_score, issued_at: iss.issued_at, kind: "published" };
  const date = londonDate(startMs + i * 3600e3);
  const d = iss.days.find(x => x.date === date);
  return d ? { level: d.level, score: d.score, by: d.by, issued_at: iss.issued_at, kind: "published" } : { level: null, kind: "none" };
}
function londonDate(ms) {
  const p = new Intl.DateTimeFormat("en-GB", { timeZone: "Europe/London", year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(new Date(ms));
  const g = t => p.find(x => x.type === t).value;
  return `${g("year")}-${g("month")}-${g("day")}`;
}

// The forecast against what the gauge recorded after now, over the hours both exist. Persistence ("the level stays
// as it is now") is scored on the same hours, so the two numbers are comparable.
function afterCheck(obsNow, p50, p10, p90, after) {
  let n = 0, se = 0, sp = 0, inside = 0;
  for (let l = 0; l < after.length; l++) {
    const a = after[l];
    if (a == null || p50[l] == null) continue;
    n++; se += (p50[l] - a) ** 2; sp += (obsNow - a) ** 2;
    if (a >= p10[l] && a <= p90[l]) inside++;
  }
  return n ? { n, rmse: Math.sqrt(se / n), rmse_persistence: Math.sqrt(sp / n), inside: inside / n } : { n: 0 };
}

// Donor disagreement on a link: how many times larger one donor's estimate is than the other's.
function disagreement(v, alt) {
  if (v == null || alt == null || v <= 0 || alt <= 0) return null;
  return Math.max(v / alt, alt / v);
}

const ExplorerModel = { KINDS, timeAxis, stationFlow, linkFlow, waterDay, spatialAt, areaRatioDaily, confidence, riskAt, londonDate, afterCheck, disagreement, fmtRatio };
if (typeof module !== "undefined") module.exports = ExplorerModel;
if (typeof window !== "undefined") window.ExplorerModel = ExplorerModel;
