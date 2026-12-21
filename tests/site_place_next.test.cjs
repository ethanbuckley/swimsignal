// The place page's next look (?place=next), a preview for review (20 December 2026): off unless asked for, official
// advice before the name, readings marked apart from forecasts, and every part of the current page kept.
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const ROOT = path.join(__dirname, '..'), DIR = path.join(ROOT, 'src/dipcast/site/preview');
const APP = fs.readFileSync(path.join(DIR, 'app.js'), 'utf8'), INDEX = fs.readFileSync(path.join(DIR, 'index.html'), 'utf8');
const fn = name => APP.match(new RegExp(`function ${name}\\([^)]*\\) \\{[\\s\\S]*?\\n\\}`))[0];

test('the default since PR #1069: ?place=current turns it off in this browser, ?place=next back on, and the prerender draws it', () => {
  assert.match(APP, /const PN_DEFAULT = true;/);
  assert.match(APP, /const PN = \(\(\) => \{ const c = document\.documentElement\.classList; return c \? NEXT && c\.contains\('pn'\) : NEXT && PN_DEFAULT; \}\)\(\);/);
  assert.match(INDEX, /if \(p === 'current'\) localStorage\.setItem\('dipcast\.place', 'current'\); else if \(p === 'next'\) localStorage\.removeItem\('dipcast\.place'\);/);
  assert.match(INDEX, /if \(localStorage\.getItem\('dipcast\.place'\) !== 'current'\) d\.classList\.add\('pn'\);/);
  assert.doesNotMatch(INDEX, /<html[^>]*class="[^"]*\bpn\b/);
  assert.match(APP, /if \(PN && s && !s\.unlisted && !s\.error\) return pnPlaceHtml\(s\);/);
});

test('a reading is marked as a reading, a model\'s figure as a forecast or estimate', () => {
  const pnTag = new Function(`${fn('pnTag')}; return pnTag;`)();
  assert.equal(pnTag({ k: 'River level', v: 'Usual level' }), 'Reading');
  assert.equal(pnTag({ k: 'Lake level', v: 'Very high' }), 'Reading');
  assert.equal(pnTag({ k: 'River level', v: 'No current reading' }), '');
  assert.equal(pnTag({ k: 'Water', v: '9.1 °C', note: 'Measured at Ilkley, 2 h ago.' }), 'Reading');
  assert.equal(pnTag({ k: 'Water', v: 'About 8 °C', note: 'A provisional estimate' }), 'Estimate');
  assert.equal(pnTag({ k: 'River level forecast', v: 'Likely to fall' }), 'Forecast');
  assert.equal(pnTag({ k: 'Rain', v: '9 mm' }), 'Fallen and forecast');
  assert.equal(pnTag({ k: 'River cloudiness', v: 'Clear', note: 'Turbidity sensor at Ilkley. Not a bacteria test.' }), 'Reading');
  assert.equal(pnTag({ k: 'River cloudiness', v: 'Not known', note: 'No current reading.' }), '');
  assert.equal(pnTag({ k: 'Air', v: '8°' }), 'Forecast');
  assert.equal(pnTag({ k: 'Daylight', v: '08:23 to 15:46' }), '');
});

test('the page keeps every part: advice first, the dated forecast, alerts, sharing, the log, the chart, rain and upstream', () => {
  const page = fn('pnPlaceHtml'), answer = fn('pnAnswer');
  const order = ['officialHtml(o)', '<h1 id="title"', 'pnAnswer(s, day)', '${alerts}', '${actions}', 'pnConds(s, day)', 'RiverChart.slot', 'rainDaysTile(s)', 'upstreamHtml(s, day)'];
  const at = order.map(x => page.indexOf(x));
  assert.ok(at.every(i => i > 0), `missing: ${order.filter((x, i) => at[i] < 0)}`);
  assert.deepEqual([...at].sort((a, b) => a - b), at, 'in this order');
  for (const id of ['clear-line', 'suit-line', 'clear-msg', 'chat-said', 'tool-said'])
    assert.match(page, new RegExp(`id="${id}"`), id);
  for (const k of ['share-picture', 'chat-text', 'place-ics', 'keep']) assert.match(page, new RegExp(`data-do="${k}"`), k);
  for (const k of ['behind', 'upstream', 'riverdays', 'record', 'lab', 'groupsamples', 'getthere', 'toilets', 'access', 'after', 'outdoors', 'swimmers'])
    assert.match(page, new RegExp(`'${k}'`), k);
  assert.match(page, /logHtml\(s\)/); assert.match(page, /nearbyHtml\(s, day\)/); assert.match(page, /\$\{stale\(\)\}\$\{missed\}/);
  assert.match(answer, /<b>Forecast for \$\{esc\(a\.dateLabel\)\}<\/b> · \$\{esc\(P\.issuedWords\(DATA, now\(\)\)\.text\)\}/);
  assert.match(answer, /\$\{flowHtml\(s\)\}/, 'the river-high hazard stays in the answer');
  assert.match(answer, /\$\{unchecked\}/, 'unchecked official advice stays in the answer');
  assert.match(answer, /<details class="pn-more"><summary>More about this level<\/summary>/);
  assert.match(answer, /A forecast, not a water test\./);
});

test('alerts sit under the answer, not in the action row, and the four groups have visible headings', () => {
  const page = fn('pnPlaceHtml');
  const row = page.slice(page.indexOf('const actions'), page.indexOf('const alerts'));
  assert.doesNotMatch(row, /clear-line|data-do="alerts"/, 'the action row is the same at every level');
  assert.match(page, /<h2 class="pn-gh">/); assert.doesNotMatch(page, /pn-gh sr/);
  for (const g of ['Why this level', 'History', 'Around here', 'Swimmers']) assert.match(page, new RegExp(`group\\('${g}'`), g);
});

test('while it is off by default, the page says it is a preview and links back to the current page', () => {
  const page = fn('pnPlaceHtml');
  assert.match(page, /PN_DEFAULT \? '' : `<p class="pn-flag" role="note"><b>Preview\.<\/b>/);
  assert.match(page, /href="\$\{esc\(pnBackHref\(\)\)\}">Back to the current page<\/a>/);
  assert.match(fn('pnBackHref'), /q\.set\('place', 'current'\); return `\$\{location\.pathname\}\?\$\{q\}\$\{location\.hash\}`/);
  assert.ok(page.indexOf('${flag}') < page.indexOf('officialHtml(o)'), 'the label is above everything, official advice next');
});

test('nothing material is folded or dropped (review of 20 December 2026)', () => {
  const page = fn('pnPlaceHtml'), answer = fn('pnAnswer'), conds = fn('pnConds');
  assert.match(page, /placeSec\(s, placeFactsHtml\(s\)\)/, 'The place: rating, algae check, flood alerts, Thames stream, access');
  for (const k of ['a.lakeSat', 'a.satview', 'a.cold', 'a.shore']) assert.ok(conds.includes(k), k);
  const fold = answer.indexOf('<details class="pn-more">');
  for (const k of ['a.lead', 'a.modelled', 'a.apart', 'a.notes.map', 'act-plain', "rest ? ' ' + esc(rest)", '${unchecked}', 'flowHtml(s)'])
    assert.ok(answer.indexOf(k) > 0 && answer.indexOf(k) < fold, `${k} is in view, before the fold`);
  assert.match(answer, /const more = \[\.\.\.a\.why\.slice\(1\), a\.clears\]\.filter\(Boolean\);/, 'only other reasons and when it clears fold');
});

test('a tile\'s full-tile tap area stays inside its tile, not over the whole page (20 December 2026)', () => {
  const css = fs.readFileSync(path.join(DIR, 'next.css'), 'utf8'), base = fs.readFileSync(path.join(DIR, 'preview.css'), 'utf8');
  assert.match(base, /button\.sec-h::before \{ content: ""; position: absolute; inset: 0;/, 'the heading button stretches over its tile');
  assert.match(css, /html\.nx\.pn \.pn-place section\.sec \{ position: relative; \}/, 'so every tile on the place page must be positioned');
});

test('the footer sits under everything, and the share sheet under Share (premium pass, 21 December 2026)', () => {
  const css = fs.readFileSync(path.join(DIR, 'next.css'), 'utf8');
  // From 960 px the page is a block: the top (name, advice, photo beside the answer), then the cards, then the foot.
  assert.match(css, /html\.nx\.pn \.pn-left \{ display: grid; grid-template-columns: minmax\(0, 7fr\) minmax\(0, 5fr\); grid-template-areas: "head head" "off off" "hero sum";/);
  assert.match(css, /html\.nx\.pn \.pn-right \{ display: grid; grid-template-columns: minmax\(0, 1fr\) minmax\(0, 1fr\);/);
  assert.match(css, /html\.nx\.pn \.pn-groups \{ grid-column: 1 \/ -1;/);
  const page = fn('pnPlaceHtml');
  assert.ok(page.indexOf('${foot()}') > page.indexOf('<div class="pn-groups">'), 'the foot comes after every section');
  assert.ok(page.indexOf('${share}') > page.indexOf('${actions}') && page.indexOf('${share}') < page.indexOf('<div class="pn-right">'), 'the share sheet opens under Share');
  assert.ok(page.indexOf('officialHtml(o)') < page.indexOf('pnAnswer(s, day)'), 'official advice comes before the forecast');
});
