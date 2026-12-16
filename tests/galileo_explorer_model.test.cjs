// Tests for the Galileo Explorer's layer rules (prototypes/galileo-explorer/explorer_model.js).
// node --test tests/galileo_explorer_model.test.cjs
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const EM = require("../prototypes/galileo-explorer/explorer_model.js");

const ax = EM.timeAxis(3, 2);   // hours 0,1,2 are records (2 = now), 3,4 are forecast

test("time axis puts now at the last record hour", () => {
  assert.deepEqual(ax, { BACK: 3, AHEAD: 2, NOW_I: 2, N_H: 5 });
});

test("station flow: records before now keep their kind, forecasts after now carry hindsight apart", () => {
  const st = { kind: "rated", obs: [1, null, 3], p10: [2, 2], p50: [4, 5], p90: [6, 7], after: [4.5, null] };
  assert.deepEqual(EM.stationFlow(st, 0, ax), { v: 1, kind: "rated" });
  assert.equal(EM.stationFlow(st, 1, ax).kind, "none");
  const f = EM.stationFlow(st, 3, ax);
  assert.equal(f.kind, "forecast");
  assert.equal(f.v, 4);
  assert.equal(f.after, 4.5);
  assert.equal(EM.stationFlow(st, 4, ax).after, null);
  assert.equal(EM.stationFlow({ ...st, kind: "measured" }, 0, ax).kind, "measured");
});

test("link flow is area times the donor's flow per km2, with the other donor kept as an alternative", () => {
  const F = {
    q_spec: { F1903: [0.1, 0.2, 0.3], F2002: [0.05, null, 0.1] },
    f_spec: { F1903: { p10: [0.1, 0.1], p50: [0.2, 0.2], p90: [0.4, 0.4] }, F2002: { p10: [0.05, 0.05], p50: [0.1, 0.1], p90: [0.2, 0.2] } },
  };
  const link = { donor: "F1903", area: 10, regulated: false };
  const r0 = EM.linkFlow(link, 0, ax, F);
  assert.equal(r0.kind, "estimated");
  assert.ok(Math.abs(r0.v - 1) < 1e-12 && Math.abs(r0.alt - 0.5) < 1e-12);
  assert.equal(EM.linkFlow(link, 1, ax, F).alt, null);
  const f = EM.linkFlow(link, 3, ax, F);
  assert.equal(f.kind, "forecast");
  assert.deepEqual([f.lo, f.v, f.hi, f.alt], [1, 2, 4, 1]);
  assert.deepEqual(EM.linkFlow({ ...link, regulated: true }, 0, ax, F), { v: null, kind: "none", why: "regulated" });
});

test("confidence classes follow the stated rules", () => {
  assert.equal(EM.confidence({ regulated: true }).cls, "none");
  assert.equal(EM.confidence({ gauge: "F2002", ratio: 1, dist_km: 0 }).cls, "station");
  assert.equal(EM.confidence({ ratio: 0.9, dist_km: 10 }).cls, "higher");
  assert.equal(EM.confidence({ ratio: 0.3, dist_km: 10 }).cls, "medium");
  assert.equal(EM.confidence({ ratio: 0.9, dist_km: 25 }).cls, "medium");
  assert.equal(EM.confidence({ ratio: 0.01, dist_km: 5 }).cls, "lower");
  assert.equal(EM.confidence({ ratio: 1, dist_km: 40 }).cls, "lower");
});

test("risk after now uses the issue known at now, never a later one", () => {
  const startMs = Date.parse("2026-12-15T22:00Z");   // hour 2 (now) = 16 Dec 00:00 UTC
  const place = {
    track: [0, 0, 1, 2, 2],   // a later issue (2) must be ignored after now
    issues: [
      { issued_at: "2026-12-15T21:30Z", now_level: "low", now_score: 5, days: [] },
      { issued_at: "2026-12-16T00:10Z", now_level: "high", now_score: 60, days: [{ date: "2026-12-16", level: "moderate", score: 30 }] },
      { issued_at: "2026-12-16T01:30Z", now_level: "very high", days: [{ date: "2026-12-16", level: "very high" }] },
    ],
  };
  assert.equal(EM.riskAt(place, 0, ax, startMs).level, "low");
  assert.equal(EM.riskAt(place, 2, ax, startMs).level, "high");
  const f = EM.riskAt(place, 3, ax, startMs);
  assert.equal(f.level, "moderate");
  assert.equal(f.issued_at, "2026-12-16T00:10Z");
});

test("London dates follow British Summer Time", () => {
  assert.equal(EM.londonDate(Date.parse("2027-07-01T23:30Z")), "2027-07-02");
  assert.equal(EM.londonDate(Date.parse("2026-12-15T23:30Z")), "2026-12-15");
});

test("after-check scores forecast and persistence on the same hours only", () => {
  const c = EM.afterCheck(1, [1, 2, 3], [0, 1, 2], [2, 3, 4], [1, null, 5]);
  assert.equal(c.n, 2);
  assert.ok(Math.abs(c.rmse - Math.sqrt(2)) < 1e-12);
  assert.ok(Math.abs(c.rmse_persistence - Math.sqrt(8)) < 1e-12);
  assert.equal(c.inside, 0.5);
  assert.deepEqual(EM.afterCheck(1, [1], [0], [2], [null]), { n: 0 });
});

test("disagreement is symmetric and undefined without two positive values", () => {
  assert.equal(EM.disagreement(2, 1), 2);
  assert.equal(EM.disagreement(1, 2), 2);
  assert.equal(EM.disagreement(null, 1), null);
  assert.equal(EM.disagreement(0, 1), null);
});

test("the committed layer file keeps hindsight out of the record and forecast arrays", () => {
  const X = JSON.parse(fs.readFileSync(path.join(__dirname, "../prototypes/galileo-explorer/data/explorer-wharfe-2026-12-15.json"), "utf8"));
  const n = X.time.hours_back, m = X.time.hours_ahead;
  for (const st of Object.values(X.flow.stations)) {
    assert.equal(st.obs.length, n);
    assert.equal(st.p50.length, m);
    assert.equal(st.after.length, m);
  }
  // every place's track never points at an issue made after now
  const nowMs = Date.parse(X.time.now) + 3600e3;
  for (const r of Object.values(X.risk)) {
    for (const k of r.track) if (k != null) assert.ok(Date.parse(r.issues[k].issued_at) < nowMs);
  }
  assert.equal(X.flow.links.length, 488);
  assert.ok(X.flow.area_fit.median_abs_pct_err < 25);
});

test("spatial model: daily water days from 9 am, nothing after now, unfinished day and gaps say why", () => {
  const SP = { dates: ["2026-12-01", "2026-12-02"], links: [[[5, 2, 10, "e"], [null, null, null, "x"]]],
    station_daily: { F2002: [8, 9] } };
  const link = { regulated: false, area: 10 }, now = Date.parse("2026-12-03T18:00Z");
  assert.equal(EM.waterDay(Date.parse("2026-12-02T08:59Z")), "2026-12-01");
  assert.equal(EM.waterDay(Date.parse("2026-12-02T09:00Z")), "2026-12-02");
  assert.deepEqual(EM.spatialAt(SP, link, 0, Date.parse("2026-12-01T12:00Z"), now), { v: 5, lo: 2, hi: 10, kind: "estimated", date: "2026-12-01" });
  assert.equal(EM.spatialAt(SP, link, 0, Date.parse("2026-12-02T12:00Z"), now).why, "small");
  assert.equal(EM.spatialAt(SP, link, 0, Date.parse("2026-12-03T12:00Z"), now).why, "open");
  assert.equal(EM.spatialAt(SP, link, 0, Date.parse("2026-12-03T19:00Z"), now).why, "after");
  assert.equal(EM.spatialAt(SP, { regulated: true }, 0, Date.parse("2026-12-01T12:00Z"), now).why, "regulated");
  const SPm = { dates: ["2026-12-01"], links: [[[24, null, null, "m"]]] };
  assert.deepEqual(EM.spatialAt(SPm, link, 0, Date.parse("2026-12-01T12:00Z"), now), { v: 24, kind: "measured", date: "2026-12-01" });
  const F = { stations: { F2002: { area_km2: 800 } } };
  assert.equal(EM.areaRatioDaily(SP, link, 1, F, "F2002"), 9 / 800 * 10);
});

test("the committed layer file only carries spatial days that had finished by now", () => {
  const X = JSON.parse(fs.readFileSync(path.join(__dirname, "../prototypes/galileo-explorer/data/explorer-wharfe-2026-12-15.json"), "utf8"));
  const SP = X.spatial, nowMs = Date.parse(X.time.now);
  for (const d of SP.dates) assert.ok(Date.parse(d + "T09:00Z") + 24 * 3600e3 <= nowMs, d);
  assert.equal(SP.links.length, X.flow.links.length);
  for (const row of SP.links) assert.equal(row.length, SP.dates.length);
  for (const id of ["F2002", "F1903"]) assert.equal(SP.station_daily[id].length, SP.dates.length);
});
