// What a search found is said to a screen reader, and Enter pressed early on Plan is kept (25 December 2026).
'use strict';
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const read = p => fs.readFileSync(path.join(__dirname, '../src/dipcast', p), 'utf8');
const JS = read('site/preview/app.js');
const FOUND = [['q', '#results a.nx-row, #results .outside-list a']];
const foundSaid = new Function('FOUND', `${JS.match(/const foundSaid = [\s\S]*?\n\};/)[0]}; return foundSaid;`)(FOUND);
const box = ({ none, heads = [], first }) => ({
  querySelector: q => q === '.none' ? (none ? { textContent: none } : null) : first ? { textContent: first, querySelector: () => null } : null,
  querySelectorAll: () => heads.map(textContent => ({ textContent })) });

test('a search says its headings and the first result', () => {
  assert.equal(foundSaid(box({ heads: ['One place matches', 'Near Ilkley'], first: 'Wharfe at Cromwheel, Ilkley' })), 'One place matches. Near Ilkley. First: Wharfe at Cromwheel, Ilkley.');
});
test('a search that finds nothing says so in the page\'s words', () => {
  assert.equal(foundSaid(box({ none: ' Nothing found for “zzzz”. ' })), 'Nothing found for “zzzz”.');
  assert.equal(foundSaid(box({})), '');
});
test('it is said once typing stops, for the words still in the box', () => {
  const src = JS.match(/function hearFound\(v\) \{[\s\S]*?\n\}/)[0];
  assert.match(src, /clearTimeout\(hearTimer\)/); assert.match(src, /route\.q \|\| ''\) !== v/);
  assert.match(JS, /hearFound\(v\); nearWords\(v\);/);
});
test('Enter on Plan before the towns are read is kept, and dropped when more is typed', () => {
  assert.match(JS, /else planEnter = e\.target\.value\.trim\(\)\.length > 1;/);
  assert.match(JS.match(/function planTyping\(v\) \{[\s\S]*?\n\}/)[0], /planEnter = false;\s*Promise\.all\(\[loadNear\(v\), loadScotland\(v\)\]\)/);
});
test('a control reached by Tab stops above the bar at the foot of a phone', () => {
  assert.match(read('pages/page.css'), /html \{ scroll-padding-bottom:calc\(84px/);
});

test('the towns arriving late for an earlier letter do not cancel what is said for the whole word', async () => {
  const src = JS.match(/let hearTimer = 0;/)[0] + JS.match(/function hearFound\(v\) \{[\s\S]*?\n\}/)[0].replace(/, 900\);/, ', 5);');
  const said = [], route = { screen: 'find', q: 'ilkley' };
  const hear = new Function('route', 'document', 'foundSaid', 'say', `${src}; return hearFound;`)(route, { getElementById: () => ({}) }, () => 'One place matches.', t => said.push(t));
  hear('ilkley'); hear('il');
  await new Promise(r => setTimeout(r, 30));
  assert.deepEqual(said, ['One place matches.']);
});
