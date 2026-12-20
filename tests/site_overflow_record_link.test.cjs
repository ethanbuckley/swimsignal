// A place page's upstream line (preview/app.js) links "This overflow's record" only where the build writes one,
// by the map's own rule (model.js recordHref). Until 20 December 2026 it linked every overflow, so the Scottish
// places linked 61 record pages that do not exist (Scottish Water's CSO ids, found by scripts/check_links.py).
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const P = require(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview', 'model.js'));
const APP = fs.readFileSync(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview', 'app.js'), 'utf8');

test('a record page for an English overflow id, none for a Scottish Water CSO id', () => {
  assert.equal(P.recordHref('WXW00568'), 'overflow/WXW00568/');
  assert.equal(P.recordHref('CSO001616'), '');
});

test("the place page's line asks recordHref, never links overflow/<id>/ by itself", () => {
  assert.match(APP, /\$\{P\.recordHref\(it\.id\) \? `<br><a href="\$\{P\.recordHref\(it\.id\)\}">This overflow's record<\/a>` : ''\}/);
  assert.doesNotMatch(APP, /href="overflow\/\$\{/);
});
