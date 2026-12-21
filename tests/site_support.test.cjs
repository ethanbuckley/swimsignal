// The tip journey in the app (src/dipcast/site/preview/app.js). The app draws its own foot over the prerendered one,
// so until 20 December 2026 the "Support SwimSignal" link that build_site.add_support_links puts in every static foot
// vanished from Home, Plan, Map, Saved and every place page once the script ran. With tips on (DATA.support) the foot
// links the support page after Feedback, and Home shows a short section; with tips off, neither.
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const APP = fs.readFileSync(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview', 'app.js'), 'utf8');

const grab = re => { const m = APP.match(re); assert.ok(m, `app.js has lost ${re}`); return m[0]; };
const load = DATA => {
  const src = [grab(/const FOOT_LINKS = [\s\S]*?\]\];\n/), grab(/const footLinks = [\s\S]*?\(MIT\)';\n/),
    grab(/const supportHtml = [\s\S]*?<\/section>`;\n/)].join('');
  const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
  return new Function('DATA', 'esc', 'IC', 'NX_IC', `${src}; return { footLinks, supportHtml };`)(DATA, esc, { heart: '<svg></svg>' }, { chev: '<svg></svg>' });
};

test('tips on: the foot links Support SwimSignal straight after Feedback', () => {
  const f = load({ support: 'support.html' }).footLinks();
  assert.match(f, /<a href="feedback\.html">Feedback<\/a> · <a href="support\.html">Support SwimSignal<\/a> · <a href="terms\.html">/);
  assert.equal((f.match(/Support SwimSignal/g) || []).length, 1);
});

test('tips off or no data yet: no support link, the foot as before', () => {
  for (const D of [{}, null]) {
    const { footLinks, supportHtml } = load(D);
    assert.doesNotMatch(footLinks(), /support/i);
    assert.equal(supportHtml(), '');
  }
});

test("Home's section: a labelled region, says it stays free, links the support page (never Ko-fi directly)", () => {
  const h = load({ support: 'support.html' }).supportHtml();
  assert.match(h, /<section class="nx-sec nx-support" aria-labelledby="support-h"><h2 id="support-h">Support SwimSignal<\/h2>/);
  assert.match(h, /stays free whether or not you tip/);
  assert.match(h, /<a class="nx-tip" href="support\.html">/);
  assert.doesNotMatch(h, /ko-fi/i);
});

test('Home draws the section after the tally line, only on the first look (not under a search)', () => {
  const body = APP.slice(APP.indexOf('function nxResults'), APP.indexOf('function wlDots'));
  assert.match(body, /nx-issued[\s\S]*\$\{supportHtml\(\)\}<\/div>`;/);
  assert.ok(body.indexOf('supportHtml()') > body.indexOf("return `<div class=\"nx-found\">"));
});
