// "Put SwimSignal on your website" (widget.html, src/dipcast/site/widget.js): the code a club pastes, the card's
// address and the place list. The card itself is tested in site_embed.test.cjs.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const W = require('../src/dipcast/site/widget.js');

const BASE = 'https://swimsignal.co.uk/';
const place = {id: 'wharfe-burnsall', name: 'River Wharfe, Burnsall'};

test('the code is one iframe and nothing else: no script, the place in its address and its title', () => {
  const c = W.snippet(BASE, place);
  assert.equal(c, '<iframe src="https://swimsignal.co.uk/embed.html?spot=wharfe-burnsall" '
    + 'title="Pollution risk forecast for River Wharfe, Burnsall, from SwimSignal" width="100%" height="1140" '
    + 'style="border:0; max-width:480px" loading="lazy"></iframe>');
  assert.ok(!/<script/i.test(c) && (c.match(/<iframe/g) || []).length === 1);
  assert.ok(!c.includes('preview'), 'the pasted card is counted like any other; only the builder previews');
});

test('the colours go in the address only when not light, escaped for an attribute', () => {
  assert.ok(W.snippet(BASE, place, 'dark').includes('src="https://swimsignal.co.uk/embed.html?spot=wharfe-burnsall&amp;theme=dark"'));
  assert.ok(W.snippet(BASE, place, 'auto').includes('&amp;theme=auto"'));
  assert.ok(!W.snippet(BASE, place, 'light').includes('theme'));
  assert.ok(!W.snippet(BASE, place, 'pink').includes('theme'), 'an unknown choice is light');
  assert.equal(W.cardUrl(BASE, 'a', 'dark', true), 'https://swimsignal.co.uk/embed.html?spot=a&theme=dark&preview');
});

test('a place name cannot break out of the title, and an id that is not a page id is refused', () => {
  const c = W.snippet(BASE, {id: 'x', name: 'Bob\'s "pool" <b>&'});
  assert.ok(c.includes('title="Pollution risk forecast for Bob&#39;s &quot;pool&quot; &lt;b&gt;&amp;, from SwimSignal"'), c);
  assert.throws(() => W.snippet(BASE, {id: 'a"b', name: 'x'}));
  assert.throws(() => W.cardUrl(BASE, '../x'));
});

test("the frame's height is the place's card at 320 px with room to spare, never more than the tallest", () => {
  assert.equal(W.heightFor(700), 820);           // 700 + 120, already a multiple of 20
  assert.equal(W.heightFor(701), 840);           // rounded up, never down
  assert.equal(W.heightFor(1128), W.HEIGHT);     // the tallest measured: capped
  assert.equal(W.heightFor(null), W.HEIGHT);     // not measured: the tallest, so nothing is cut
  assert.equal(W.HEIGHT % 20, 0);
  assert.ok(W.snippet(BASE, place, 'light', 820).includes('height="820"'));
  assert.ok(W.snippet(BASE, place, 'light', 99999).includes(`height="${W.HEIGHT}"`), 'never taller than the tallest');
  assert.ok(W.snippet(BASE, place, 'light', '9" onload="x').includes(`height="${W.HEIGHT}"`));
});

test('the list is every place with a page, by area then by name; others are left out', () => {
  const g = W.groups([{id: 'b', name: 'Bravo', area: 'Yorkshire'}, {id: 'a', name: 'Alpha', area: 'Yorkshire'},
    {id: 'c', name: 'Charlie', area: 'Cumbria'}, {id: 'bad id', name: 'Nope', area: 'Cumbria'}, {id: 'd', name: 'Delta'}]);
  assert.deepEqual(g.map(x => [x.area, x.places.map(p => p.id)]), [['Cumbria', ['c']], ['Other places', ['d']], ['Yorkshire', ['a', 'b']]]);
});

test('the choice after # is read back, and anything else is ignored', () => {
  assert.deepEqual(W.readHash('#spot=wharfe-burnsall&theme=dark'), {id: 'wharfe-burnsall', theme: 'dark'});
  assert.deepEqual(W.readHash('#spot=<x>&theme=neon'), {id: '', theme: 'light'});
  assert.equal(W.writeHash('a', 'light'), '#spot=a');
  assert.equal(W.writeHash('a', 'auto'), '#spot=a&theme=auto');
});

test('with no place chosen the stage is one line, not an empty frame; the colour choices are teal', () => {
  const fs = require('node:fs'), page = fs.readFileSync(require('node:path').join(__dirname, '../src/dipcast/site/widget.html'), 'utf8');
  assert.match(page, /<div class="stage empty" id="stage"><p class="stage-empty">Pick a place above and its card shows here\.<\/p><iframe/);
  assert.match(page, /\.stage\.empty iframe \{ display:none; \}/);
  assert.match(page, /\.pick \.opt input \{[^}]*accent-color:var\(--brand\)/);
  const js = fs.readFileSync(require('node:path').join(__dirname, '../src/dipcast/site/widget.js'), 'utf8');
  assert.match(js, /stage\.classList\.toggle\('empty', !p\);\n\s+if \(!p\) \{/, 'the class follows the choice before the no-place return');
});

test('the code and the address for a beach', () => {
  const W = require('../src/dipcast/site/widget.js');
  assert.equal(W.cardUrl('https://s/', 'ukj2100-15000', 'dark', false, 'beach'), 'https://s/embed.html?beach=ukj2100-15000&theme=dark');
  const code = W.snippet('https://s/', {id: 'ukj2100-15000', name: 'Hove'}, 'light', 900, 'beach');
  assert.ok(code.includes('embed.html?beach=ukj2100-15000') && code.includes('No pollution forecast') && code.includes('height="900"'));
  assert.ok(W.snippet('https://s/', {id: 'a', name: 'A'}, 'light', 5000, 'beach').includes(`height="${W.BEACH_HEIGHT}"`));
  assert.deepEqual(W.readHash('#beach=ukj2100-15000'), {id: 'ukj2100-15000', theme: 'light', kind: 'beach'});
  assert.deepEqual(W.readHash('#beach='), {id: '', theme: 'light', kind: 'beach'});
  assert.equal(W.writeHash('a', 'light', 'beach'), '#beach=a');
  const list = [{area: 'Wales: Pembrokeshire', places: [{id: 'a', name: 'Tenby North'}, {id: 'b', name: 'Newgale'}]}];
  assert.deepEqual(W.matching(list, 'tenby')[0].places.map(p => p.id), ['a']);
  assert.deepEqual(W.matching(list, 'tenby', 'b')[0].places.map(p => p.id), ['a', 'b']);   // the chosen one stays
  assert.deepEqual(W.matching(list, 'zzz'), []);
});
