// Faults found in Safari on a simulated iPhone, 22 December 2026 (iOS 27.3).
'use strict';
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const JS = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/app.js'), 'utf8');

test('no search box lets the phone correct a place name ("ilkley" became "likely")', () => {
  const boxes = JS.match(/<input id="(?:q|from|mq)" type="search"[^>]*/g);
  assert.equal(boxes.length, 5);
  for (const b of boxes) assert.match(b, /autocorrect="off"/);
});

test('a redraw on a touch screen does not focus a list, which would open it again', () => {
  const src = JS.match(/function refocus\(el\) \{[\s\S]*?\n\}/)[0];
  const make = touch => new Function('TOUCH', `${src}; return refocus;`)(touch);
  const thing = (tag, label) => ({ style: {}, focused: 0, matches: q => q === tag, closest: () => label || null, focus() { this.focused++; } });
  const label = thing('label'), list = thing('select', label);
  make(true)(list); assert.deepEqual([list.focused, label.focused, label.tabIndex], [0, 1, -1]);
  const button = thing('button', label); make(true)(button); assert.equal(button.focused, 1);
  const desk = thing('select', label); make(false)(desk); assert.equal(desk.focused, 1);
  assert.match(JS, /if \(again\) \{ refocus\(again\);/);
});

test("Plan's area counts say how far they reach, as Home's count the area's own places", () => {
  assert.match(JS, /\$\{a\.low\} of \$\{a\.total\} <small>within \$\{a\.within\} miles<\/small>/);
});
