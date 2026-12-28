// Two faults on the redesign's place page (docs/OPPORTUNITIES-2026-12.md, items 5 and 6): "From swimmers" said reviews
// were not being taken beside the tile that asks for one, and the script swapped the build's search title for a
// shorter one.
//   node --test tests/site_preview_page_faults.test.cjs
process.env.TZ = 'Europe/London';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
const L = require(path.join(SITE, 'levels.js')), EA = require(path.join(SITE, 'eatoday.js'));
Object.assign(globalThis, L, EA);
const M = require(path.join(SITE, 'preview/model.js'));
const G = require(path.join(SITE, 'guide.js'));
const JS = fs.readFileSync(path.join(SITE, 'preview/app.js'), 'utf8');
const RV = fs.readFileSync(path.join(SITE, 'reviews.js'), 'utf8'), VN = fs.readFileSync(path.join(SITE, 'visits.js'), 'utf8');
const REFUSAL = 'Reviews and notes are not being taken just now.';

// mountSwimmers as app.js has it, run against a stand-in page. An element here is its markup; a class is found in it.
const MOUNT = JS.slice(JS.indexOf('function mountSwimmers(s) {'), JS.indexOf('// ----', JS.indexOf('function mountSwimmers(s) {')));
function stage(draw) {
  let el = null;
  const fake = () => ({ id: '', html: '', set innerHTML(v) { this.html = v; }, get innerHTML() { return this.html; },
    insertAdjacentHTML(_, h) { this.html += h; },
    querySelector(sel) {
      const self = this, hit = sel.split(',').some(q => new RegExp(`class="[^"]*\\b${q.trim().slice(1)}\\b`).test(self.html));
      return hit ? { remove() { self.html = self.html.replace(/<p class="meta swim-wait">[^<]*<\/p>/, ''); } } : null;
    } });
  const document = { getElementById: id => (id === 'swimmers-slot' ? { replaceWith() {} } : null), createElement: () => (el = fake()) };
  const mount = new Function('document', 'reviewsLoad', 'mountReviews', 'mountVisits', 'mountIllness', 'setTimeout',
    `let swim = null;\n${MOUNT}\nreturn mountSwimmers;`)(document, () => Promise.resolve(), s => draw(el, s), undefined, undefined, f => f());
  return async s => { mount(s); await new Promise(r => setImmediate(r)); return el.html; };
}
const place = {id: 'serpentine', name: 'The Serpentine, Hyde Park'};

test('a place with no review gets the invitation and never the refusal beside it', async () => {
  // reviews.js and visits.js put a place with nothing yet in the shared "Know this spot?" tile (guide.js).
  for (const s of [RV, VN]) assert.match(s, /typeof knowAdd === 'function' && knowAdd\('/);
  const html = await stage((el, s) => el.insertAdjacentHTML('beforeend', G.knowTile(s, ['visits', 'reviews'])))(place);
  assert.match(html, /<section class="tile know"/);
  assert.ok(html.includes('Write a review') && html.includes('Say what it\'s like today'));
  assert.ok(!html.includes(REFUSAL), 'the refusal contradicts the tile that asks for a review');
  assert.ok(!html.includes('swim-wait'), 'the waiting line goes');
});

test('a place with reviews shows them, and no refusal', async () => {
  assert.match(RV, /sec\.className = 'tile rv-tile'/);
  const html = await stage(el => el.insertAdjacentHTML('beforeend', '<section class="tile rv-tile" id="reviews"></section>'))(place);
  assert.ok(!html.includes(REFUSAL));
});

test('the refusal shows alone when the reviews service is down', async () => {
  // reviews.js draws nothing when its list cannot be read or reviews are off (`!data || !data.on`).
  assert.match(RV, /if \(turn !== reviewTurn \|\| !data \|\| !data\.on\) return;/);
  const html = await stage(() => {})(place);
  assert.ok(html.includes(REFUSAL));
  assert.ok(!/class="[^"]*\b(know|rv-tile)\b/.test(html), 'nothing invites a review beside it');
});

test('a place keeps the build\'s search title after the script runs', () => {
  // The four kinds, as build_site.spot_title writes them (tests/test_preview_site.py runs both on the same spots).
  const river = {name: 'Wharfe at Cromwheel, Ilkley', kind: 'river', upstream_summary: {overflows: 23}};
  const none = {name: 'River Coquet, Warkworth', kind: 'river', upstream_summary: {overflows: 0}};
  const lake = {name: 'Loughrigg Tarn', kind: 'lake', upstream_summary: {overflows: 0},
    error: 'An isolated lake: the river network links no monitored storm overflow to it, so the forecast has nothing to say about it.'};
  const scot = {name: 'River Tweed at the Cobby, Kelso', kind: 'river', trial: 'scotland', source: 'curated', upstream_summary: {overflows: 4}};
  assert.equal(M.placeTitle(river), 'Wharfe at Cromwheel, Ilkley: sewage spill risk for swimming · SwimSignal');
  assert.equal(M.placeTitle(none), 'River Coquet, Warkworth: swimming and sewage overflows · SwimSignal');
  assert.equal(M.placeTitle(lake), 'Loughrigg Tarn: swimming and sewage overflows · SwimSignal');
  assert.equal(M.placeTitle(scot), 'River Tweed at the Cobby, Kelso: sewage spill risk for swimming · SwimSignal');
  assert.equal(M.placeTitle({...river, error: 'forecast failed: timeout'}), 'Wharfe at Cromwheel, Ilkley: sewage spill risk for swimming · SwimSignal');
  // The earlier page's own rule (index.html, spotTitle) gives the same titles.
  const LIVE = fs.readFileSync(path.join(SITE, 'index.html'), 'utf8');
  const spotTitle = new Function('BRAND', LIVE.slice(LIVE.indexOf('function spotTitle(d) {'), LIVE.indexOf('function render(d) {')) + '; return spotTitle;')('SwimSignal');
  for (const s of [river, none, lake, scot]) assert.equal(M.placeTitle(s), spotTitle(s), s.name);
  // The page's script writes it for a place; the other screens keep their short names, and a picked area has its own.
  assert.match(JS, /document\.title = `\$\{s \? P\.placeTitle\(s\) : `\$\{\(\{ map: 'Map', plan: 'Plan a swim', saved: 'Saved', weekend: 'This weekend' \}\)\[route\.view\] \|\| \(route\.screen === 'find' && pickedArea\(homeDay\(\)\) \? route\.area : 'Where do you swim\?'\)\} · SwimSignal`\}\$\{PREVIEW \? ' preview' : ''\}`;/);
});
