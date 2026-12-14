// A long page's sections as folds on a phone (src/dipcast/pages/sections.js; docs/DESIGN.md, "Method and Accuracy fold
// their sections on a phone", 4 December 2026). Method was 29,540 px tall at 390 px. These hold what must stay true of
// the script and its styles: a phone only, nothing folded without the script, the answer never folded, and a link into
// a section opens it.
//   node --test tests/site_sections.test.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const PAGES = path.join(__dirname, '../src/dipcast/pages');
const JS = fs.readFileSync(path.join(PAGES, 'sections.js'), 'utf8'), CSS = fs.readFileSync(path.join(PAGES, 'page.css'), 'utf8');

test('the script is syntactically a script, and does nothing off a phone or on an unmarked page', () => {
  assert.doesNotThrow(() => new Function(JS));
  assert.match(JS, /var main = document\.querySelector\('main\[data-sections="fold"\]'\);\s*if \(!main \|\| !window\.matchMedia \|\| !matchMedia\('\(max-width: 619px\)'\)\.matches\) return;/);
});

test('the answer is never folded: not "In short", and not the live results that open Accuracy', () => {
  assert.match(JS, /!h\.parentElement\.classList\.contains\('summary'\) && !h\.closest\('#top'\)/);
});

test('a heading stays a heading and holds the button that says whether its section is open', () => {
  assert.match(JS, /b = document\.createElement\('button'\); b\.type = 'button'; b\.className = 'sec-h';\s*while \(h\.firstChild\) b\.appendChild\(h\.firstChild\); h\.appendChild\(b\);/);
  assert.match(JS, /b\.setAttribute\('aria-expanded', String\(on\)\)/);
});

test('a link to anything inside a section opens it, from the address or from a link pressed on the page', () => {
  assert.match(JS, /function reveal\(el\) \{[\s\S]*?el\.closest\('section\.sec'\)[\s\S]*?s\.parentElement\.closest\('section\.sec'\)/, 'and the sections around it');
  assert.match(JS, /window\.addEventListener\('hashchange', toHash\)/);
  assert.match(JS, /e\.target\.closest\('a\[href\^="#"\]'\)/);
  assert.match(JS, /if \(el && reveal\(el\)\) el\.scrollIntoView\(\)/);
});

test('a page that draws itself again keeps what was opened, and every section can be opened at once', () => {
  assert.match(JS, /new MutationObserver\(function \(\) \{ if \(busy\) return; busy = true; dress\(\); toHash\(\); busy = false; \}\)\.observe\(main, \{ childList: true, subtree: true \}\)/);
  assert.match(JS, /<button type="button">Open every section<\/button>/);
  assert.match(JS, /var s = h\.parentElement, on = all \|\| open\.has\(key\(s\)\)/);
});

test('the styles fold only what the script marked, and only below 620 px', () => {
  const at = CSS.indexOf('.sec-all { display: none; }'), phone = CSS.indexOf('@media (max-width: 619px) {', at);
  assert.ok(at > 0 && phone > at);
  const block = CSS.slice(phone);
  assert.match(block, /main\.doc section\.sec:not\(\.open\) > :not\(h2\) \{ display: none; \}/);
  assert.match(block, /\.sec-h \{[^}]*min-height: 48px;/, 'a heading is a target a thumb can hit');
  assert.match(block, /\.sec-h:focus-visible \{ outline: 2px solid var\(--brand\)/);
  assert.equal((CSS.match(/section\.sec/g) || []).length, (block.match(/section\.sec/g) || []).length, 'no rule for a folded section outside the phone block');
});
