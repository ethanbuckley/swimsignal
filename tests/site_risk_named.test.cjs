// A risk says what it is of on Home and in a search, and a phone names the five days' last two rows (25 December 2026).
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const dir = path.join(__dirname, '../src/dipcast/site/preview');
const js = fs.readFileSync(path.join(dir, 'app.js'), 'utf8'), css = fs.readFileSync(path.join(dir, 'waterline.css'), 'utf8');

test('a card names its risk where there is a level, and never under advice against swimming', () => {
  const line = /const wlOf = .*/.exec(js)[0];
  const of = vm.runInNewContext(`const WL_RANK = { low: 1, moderate: 2, high: 3, 'very high': 4 }, isAdvised = s => !!s.advised, dayLevel = s => s.level; ${line}; wlOf`);
  assert.match(of({ level: 'low' }), />of sewage pollution</); assert.match(of({ level: 'very high' }), />of sewage pollution</);
  assert.equal(of({ level: 'none' }), ''); assert.equal(of({ level: 'low', advised: true }), '');
  assert.match(js, /\$\{wlWord\(s, day\)\}\$\{wlOf\(s, day\)\}\$\{wlWater\(s, day\)\}/);
});
test('the places a search finds are followed by what the risk is of', () => {
  assert.match(js, /foundRows\(hits, day\)\}\$\{NEXT && hits\.some\(h => !h\.restricts && WL_RANK\[h\.level\]\) \? '<p class="meta">Each risk is the forecast for sewage pollution, not a safety check\.<\/p>'/);
});
test('both phone layouts show the water and river rows\' names, in the first column', () => {
  const rule = /\.w-rows \{ display: none; \} html\.wl \.w-days \{ --h5: 40px; \} html\.wl \.w-days:not\(\.no-cast, \.bare\) \.w-rows \{ display: grid;/g;
  assert.equal((css.match(rule) || []).length, 2);
  assert.equal((css.match(/\.w-rows span:nth-child\(n\+5\) \{ display: block; align-self: start; width: calc\(100% \/ var\(--n\)\);/g) || []).length, 2);
  assert.match(js, /<span>Water, <i>estimate<\/i><s>est\.<\/s><\/span>/);
});
