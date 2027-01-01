const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');

// With enlarged text on a phone, the buttons under the search must wrap, not run off the screen.
test('the ways-to-start buttons can wrap on a narrow screen', () => {
  const css = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/waterline.css'), 'utf8');
  assert.match(css, /@media \(max-width: 519px\) \{ html\.wl\.nx \.nx-quick \{ flex-wrap: wrap; \}/);
});
