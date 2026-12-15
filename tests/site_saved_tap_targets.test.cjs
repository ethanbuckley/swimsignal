// "How these windows are found" (Find a window, on Saved and Plan) was 23 px tall at 375 px, under the 24 px a tap
// needs. Padding gives it the height and an equal negative margin keeps every pixel where it was.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');

const css = fs.readFileSync(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview', 'preview.css'), 'utf8');

test('the Find a window fold has padding for a tap, taken back by its margin', () => {
  const m = css.match(/\.fw > details\.more > summary \{([^}]*)\}/);
  assert.ok(m, 'rule missing');
  const pad = m[1].match(/padding:\s*(\d+)px 0/), mar = m[1].match(/margin:\s*-(\d+)px 0/);
  assert.ok(pad && mar, m[1]);
  assert.strictEqual(pad[1], mar[1]);
  assert.ok(23 + 2 * +pad[1] >= 24);
});
