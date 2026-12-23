// The satellite map (docs/DESIGN.md, "A satellite map", 23 December 2026): preview/map.js draws a square that has no picture
// of its own from the nearest zoom out that has one.
//   node --test tests/site_satellite.test.cjs
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const SRC = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/map.js'), 'utf8');
const window = {};
vm.runInNewContext(SRC, {window, matchMedia: () => ({matches: false}), document: {documentElement: {classList: {contains: () => true}}}});
const at = (...a) => { const t = window.PVMap.satAt(...a); return t && [t.z, t.x, t.y, t.up]; };
// Zoom 11, column 1000: rows 640 to 642 and 650. Zoom 9 has the square over 1004/652, and zoom 6 the one over all of them.
const INDEX = {6: {31: [20, 1]}, 9: {251: [163, 1]}, 11: {1000: [640, 3, 650, 1]}};

test('a square with a picture is its own', () => {
  assert.deepEqual(at(INDEX, 11, 1000, 640), [11, 1000, 640, 0]);
  assert.deepEqual(at(INDEX, 11, 1000, 642), [11, 1000, 642, 0]);
  assert.deepEqual(at(INDEX, 11, 1000, 650), [11, 1000, 650, 0]);
});

test('one without is a part of the nearest further out', () => {
  assert.deepEqual(at(INDEX, 13, 4001, 2562), [11, 1000, 640, 2]);
  assert.deepEqual(at(INDEX, 11, 1004, 652), [9, 251, 163, 2]);
  assert.deepEqual(at(INDEX, 11, 1000, 643), [6, 31, 20, 5], 'the gap between two runs is not in the index');
});

test('open sea with no picture at any zoom is left to the sea colour behind it', () => {
  assert.equal(at(INDEX, 11, 10, 10), null);
  assert.equal(at({}, 5, 15, 10), null);
});

test('the choice is not kept in the browser, and streets take over where the pictures go soft', () => {
  assert.doesNotMatch(SRC, /(local|session)Storage/);
  assert.match(SRC, /const sat = !!SAT && LOOK === 'sat' && m\.map\.getZoom\(\) <= SHARP;/);
});
