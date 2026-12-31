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

test("the band, the direction and yesterday's level", () => {
  const sc = { typicalRangeLow: 0.045, typicalRangeHigh: 1.9 };
  const s = Y.summarise([at(0, 1.82), at(6, 1.9), at(24, 1.2)], sc, NOW);
  const w = Y.plain(s, sc);
  assert.deepEqual([w.word, w.moving], ["High", "Falling"]);
  assert.ok(Math.abs(w.was - 1.2) < 1e-9);
  assert.equal(Y.plain(Y.summarise([at(0, 2.5)], sc, NOW), sc).word, "Very high");
  assert.equal(Y.plain(Y.summarise([at(9, 1)], sc, NOW), sc).word, "No recent reading");
});

test("the curve leaves room for the flood line and the answer reads as one line", () => {
  const pts = [{ t: NOW - 30 * H, v: 0.6 }, { t: NOW, v: 1.82 }];
  const c = Y.shape(pts, 1.9, 2.2, 320, 190);
  assert.ok(c.y(2.2) > 0 && c.y(2.2) < c.y(1.9) && c.y(1.9) < c.y(1.82) && c.y(0) === 190);
  assert.equal(c.days.length, 1);
  assert.equal(Y.headline({ word: "High", moving: "Falling" }), "River high and falling");
  assert.equal(Y.headline({ word: "No recent reading", moving: null }), "No recent reading");
});

test("a high river is said to be a danger of its own, and no other level says it", () => {
  assert.match(Y.force({ word: "High" }), /whatever the sewage forecast says/);
  assert.match(Y.force({ word: "Very high" }), /faster and stronger/);
  for (const word of ["Low", "Usual", "No recent reading"]) assert.equal(Y.force({ word }), "");
});
