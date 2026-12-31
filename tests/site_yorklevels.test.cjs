"use strict";
const test = require("node:test");
const assert = require("node:assert");
const Y = require("../src/dipcast/site/yorklevels.js");

const H = 3600e3, NOW = Date.parse("2026-12-31T12:00:00Z");
const at = (h, value) => ({ dateTime: new Date(NOW - h * H).toISOString(), value });
const scale = { typicalRangeLow: 0.1, typicalRangeHigh: 1.9 };

test("the latest reading, its change over six hours and where it sits", () => {
  const s = Y.summarise([at(0.25, 2.0), at(6.25, 1.8), at(12, 1.0)], scale, NOW);
  assert.equal(s.value, 2.0);
  assert.equal(s.stale, false);
  assert.ok(Math.abs(s.change - 0.2) < 1e-9);
  assert.equal(s.range, "above");
  assert.equal(Y.changeWords(s.change), "Up 0.20 m in six hours.");
});

test("an old reading is marked, a gap gives no change, and nothing gives nothing", () => {
  const s = Y.summarise([at(5, 1.0), at(8, 1.0)], {}, NOW);
  assert.equal(s.stale, true);
  assert.equal(s.change, null);
  assert.equal(s.range, null);
  assert.equal(Y.summarise([], scale, NOW), null);
});

test("small moves read as little change", () => {
  assert.equal(Y.changeWords(0.01), "Little change in six hours.");
  assert.equal(Y.changeWords(-0.5), "Down 0.50 m in six hours.");
});

test("the plain sentence names the band, the direction, yesterday and the flood level", () => {
  const sc = { typicalRangeLow: 0.045, typicalRangeHigh: 1.9 };
  const s = Y.summarise([at(0, 1.82), at(6, 1.9), at(24, 1.2)], sc, NOW);
  const w = Y.plain(s, sc, 2.2);
  assert.equal(w.head, "The Ouse in York is high and falling.");
  assert.match(w.detail, /0\.62 m higher than this time yesterday/);
  assert.match(w.detail, /can flood from 2\.20 m/);
  assert.match(Y.plain(Y.summarise([at(0, 2.5)], sc, NOW), sc, 2.2).head, /is very high\.$/);
  assert.match(Y.plain(Y.summarise([at(9, 1)], sc, NOW), sc, 2.2).head, /can't say/);
  assert.equal(Y.upstreamWords(null), "");
});
