// A place's page in Waterline (21 December 2026): official advice before the forecast, readings marked apart from
// forecasts, what was measured never in the same box as what is predicted, and every part of the page kept.
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const ROOT = path.join(__dirname, '..'), DIR = path.join(ROOT, 'src/dipcast/site/preview');
const APP = fs.readFileSync(path.join(DIR, 'app.js'), 'utf8'), INDEX = fs.readFileSync(path.join(DIR, 'index.html'), 'utf8');
const fn = name => APP.match(new RegExp(`function ${name}\\([^)]*\\) \\{[\\s\\S]*?\\n\\}`))[0];

test('every place with a page of its own has this one, the three with no forecast too; ?ui=current keeps the earlier look', () => {
  assert.match(APP, /if \(NEXT && s && !\(s\.unlisted && s\.error\)\) return pnPlaceHtml\(s\);/);
  assert.match(INDEX, /<html[^>]*class="nx pn wl"/);
  assert.match(INDEX, /=== 'current'\) d\.classList\.remove\('nx', 'pn', 'wl'\)/, 'one switch takes all of it off');
  assert.doesNotMatch(APP + INDEX, /dipcast\.place'|PN_DEFAULT|\blook=/);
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
  const page = fn('pnPlaceHtml'), answer = fn('pnLevel') + fn('pnAnswer'), drawn = page.slice(page.indexOf('return `${nxBar()}'));
  // Check, plan, detail (29 December 2026): the answer; then the hours, alerts and places; then what is behind them.
  const order = ['<h1 id="title"', 'officialHtml(o, s.danger_note)', 'pnLevel(s, day)', 'pnAnswer(s, day)', '${d.html}', 'id="pn-plan"', '${alerts}', '${above}', 'rainDaysTile(s)', '${reviews}', 'id="pn-detail"', 'pnCondTail(s, day)', '${under}', 'pnMeasured(s)', 'upstreamHtml(s, day)', '${foot()}'];
  const at = order.map(x => drawn.indexOf(x));
  assert.match(page, /RiverChart\.slot/); assert.match(page, /pnConds\(s, day, inWater\)/); assert.match(page, /pnConds\(s, day, c => !inWater\(c\)\)/, 'every condition is on one side of the line or the other');
  assert.ok(at.every(i => i > 0), `missing: ${order.filter((x, i) => at[i] < 0)}`);
  assert.deepEqual([...at].sort((a, b) => a - b), at, 'in this order');
  for (const id of ['clear-line', 'suit-line', 'clear-msg', 'chat-said', 'tool-said'])
    assert.match(page, new RegExp(`id="${id}"`), id);
  for (const k of ['share-picture', 'chat-text', 'place-ics', 'keep']) assert.match(page, new RegExp(`data-do="${k}"`), k);
  for (const k of ['behind', 'upstream', 'riverdays', 'record', 'lab', 'groupsamples', 'getthere', 'toilets', 'access', 'after', 'outdoors'])
    assert.match(page, new RegExp(`'${k}'`), k);
  assert.match(page, /logHtml\(s\)/); assert.match(page, /nearbyHtml\(s, day\)/); assert.match(page, /\$\{stale\(\)\}\$\{missed\}/);
  assert.match(answer, /<b>Forecast for \$\{esc\(a\.dateLabel\.replace\(\/\^Today\/, 'today'\)\)\}<\/b><span class="sep"> · <\/span>\$\{esc\(P\.issuedWords\(DATA, now\(\)\)\.text\)\}/);
  assert.match(answer, /\$\{flowHtml\(s\)\}/, 'the river-high hazard stays in the answer');
  assert.match(answer, /\$\{unchecked\}/, 'unchecked official advice stays in the answer');
  assert.match(answer, /<details class="pn-more"><summary>\$\{moreLabel\}<\/summary>/);
  assert.match(answer, /A forecast, not a water test\./);
});

test('alerts sit under the answer, not in the action row, and the groups have visible headings', () => {
  const page = fn('pnPlaceHtml');
  const row = page.slice(page.indexOf('const actions'), page.indexOf('const alerts'));
  assert.doesNotMatch(row, /clear-line|data-do="alerts"/, 'the action row is the same at every level');
  assert.match(page, /<h2 class="pn-gh">/); assert.doesNotMatch(page, /pn-gh sr/);
  for (const g of ['Why this level', 'History', 'Explore']) assert.match(page, new RegExp(`'${g}'`), g);
});

test('predicted and measured are two boxes, each named, and a measurement carries its date or says there is none', () => {
  const page = fn('pnPlaceHtml'), m = fn('pnMeasured');
  assert.match(page, /const mark = s\.error \? 'No forecast' : NOT_BY\[P\.answer\(s, day, DATA, now\(\)\)\.by\] \? 'Level' : 'Predicted';/);
  assert.ok(page.indexOf('class="w-pred"') < page.indexOf('pnMeasured(s)'));
  assert.match(m, /Taken \$\{esc\(P\.longDate/); assert.match(m, /It is a past reading, not today's water/); assert.match(m, /No water test held here/);
  assert.match(fn('pnDays'), /<b>No pollution forecast here<\/b>/);
});

test('nothing material is folded or dropped (review of 20 December 2026)', () => {
  const page = fn('pnPlaceHtml'), answer = fn('pnLevel') + fn('pnAnswer'), conds = fn('pnCondTail');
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

test('the foot comes after every section, and official advice before the forecast in the HTML and on a phone', () => {
  const page = fn('pnPlaceHtml'), css = fs.readFileSync(path.join(DIR, 'waterline.css'), 'utf8');
  assert.ok(page.indexOf('${foot()}') > page.indexOf('${log}'));
  assert.ok(page.lastIndexOf('officialHtml(o)') < page.indexOf('pnLevel(s, day)'));
  const order = c => Number(new RegExp(`\\.w-stage > \\.${c} \\{ order: (\\d)`).exec(css)[1]);
  assert.ok(order('w-head') < order('official') && order('official') < order('w-sum') && order('w-sum') < order('w-days'));
});

test('reviews are one row after the hours (1 January 2027), reached from a line after the forecast, and say first what they are not (22 December 2026)', () => {
  const page = fn('pnPlaceHtml'), part = fn('reviewsPart'), line = fn('rateLine');
  assert.ok(page.indexOf('${above}`}') > 0 || page.indexOf('${above}') < page.indexOf('${reviews}'));
  assert.ok(page.indexOf("pnFold('talk'") < page.indexOf("pnFold('there'"), 'before the practical tiles, not at the foot');
  assert.doesNotMatch(page, /foldSec\(swimmersHtml/, 'not folded on this page');
  for (const part of ['officialHtml(o, s.danger_note)', 'pnLevel(s, day)', 'pnAnswer(s, day)', '${d.html}']) assert.ok(page.indexOf('id="rate-line"') > page.lastIndexOf(part), `the stars come after ${part}`);
  assert.match(fs.readFileSync(path.join(DIR, 'waterline.css'), 'utf8'), /\.w-stage > \.w-rate \{ grid-area: 7 \/ 2 \/ 8 \/ 3; order: 8;/, 'and after them on screen too');
  assert.match(line, /data-do="jump" data-to="swimmers"/); assert.match(line, /if \(!swimRead \|\| !data \|\| !data\.on\) return '';/);
  assert.match(fs.readFileSync(path.join(DIR, 'waterline.css'), 'utf8'), /\.w-rate:empty \{ display: none; \}/, 'no review, no line and no gap: the section says there is none, once (29 December 2026)');
  assert.match(part, /They are not a test of the water, and they do not change the forecast\./);
  assert.match(part, /raised = rank\(a\.level\) >= 1/); assert.match(part, /Good reviews do not change that\./);
  const css = fs.readFileSync(path.join(DIR, 'preview.css'), 'utf8');
  assert.match(css, /\.rv-stars svg \{ display: block; fill: var\(--brand\); \}/, 'stars take the brand colour, never a level\'s');
});

test('a place whose samples are published on a page of their own never says none are held', () => {
  const make = local => new Function('details', 'P', `const esc = String, num = (v, d = 0) => Number(v).toFixed(d), now = () => 0, groupsSaid = () => '', gsDay = d => d; ${APP.match(/^const samplesOnTop = .*$/m)[0]} ${fn('localSaid')}; ${fn('pnMeasured')}; return pnMeasured({ id: 'x' });`)(
    new Map([['x', { detail: { local_samples: local } }]]), { longDate: d => d, isNil: v => v == null });
  const here = { href: 'waterhead.html', place: 'Waterhead, Windermere', by: 'Ambleside Action for a Future', samples: 59, first: '2025-04-16', last: '2026-10-12' };
  const own = make(here);
  assert.match(own, /59 past samples here/); assert.match(own, /not today's water/); assert.match(own, /<a href="waterhead\.html">/);
  assert.doesNotMatch(own, /No water test held|holds no laboratory/); assert.doesNotMatch(own, /\b(safe|clean)\b/i);
  const along = make({ ...here, href: 'wessex-river-samples.html#a-b', along_m: 51, direction: 'downstream', place: 'the River Avon' });
  assert.match(along, /past samples nearby/); assert.match(along, /about 50 m downstream, on the River Avon/);
  for (const bad of [null, { ...here, samples: 0 }, { ...here, href: 'javascript:alert(1)' }]) assert.match(make(bad), /No water test held here/);
});

test('the ten-second check: the water, the wind and the level of the water under the level, each with its kind or time (29 December 2026)', () => {
  const g = fn('pnGlance'), level = fn('pnLevel'), answer = fn('pnAnswer');
  assert.ok(level.indexOf('pnGlance(s, day, a)') > level.indexOf('id="answer-h"'), 'under the level');
  for (const k of ["'Water'", "'Wind, up to'", "'Estimate'", "'Measured'", "'No figure'", "'No reading'", "'Forecast'"]) assert.ok(g.includes(k), k);
  assert.match(g, /if \(s\.unlisted\) return '';/);
  for (const id of ['pn-plan', 'pn-detail', 'hourly', 'inwater']) assert.ok(fn('pnPlaceHtml').includes(`id="${id}"`), id);
  assert.match(answer, /data-to="hourly"[\s\S]*data-to="pn-detail"/);
});
