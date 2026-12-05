// The terms' and the privacy notice's contents rail is built from the page's own headings, because the build adds
// sections to both as features are switched on (docs/DESIGN.md, "Six prose pages on the wide frame", 5 Dec 2026).
const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const script = name => fs.readFileSync(`src/dipcast/pages/${name}.html`, 'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];

function page(headings, ids = ['main']) {
  const items = [];
  const list = {children: items, appendChild: li => items.push(li)};
  const rail = {hidden: true, querySelector: sel => sel === 'ul' ? list : null};
  const el = () => ({children: [], appendChild(c) { this.children.push(c); }});
  const document = {
    querySelector: sel => sel === 'nav.rail[data-headings]' ? rail : null,
    querySelectorAll: sel => sel === '.wide-text h2' ? headings : [],
    getElementById: id => ids.includes(id) || headings.some(h => h.id === id) ? {} : null,
    createElement: el,
  };
  return {document, rail, items};
}

test('terms and privacy run the same rail script', () => {
  assert.equal(script('terms'), script('privacy'));
});

test('the rail lists every heading, keeps the ids other pages link to and gives the rest unique ones', () => {
  const headings = [{id: '', textContent: 'Who runs SwimSignal'}, {id: 'data', textContent: 'Data credits'},
    {id: '', textContent: 'Who runs SwimSignal'}, {id: '', textContent: '!!'}, {id: '', textContent: 'If you leave a tip'}];
  const {document, rail, items} = page(headings);
  vm.runInNewContext(script('terms'), {document});
  assert.deepEqual(headings.map(h => h.id), ['who-runs-swimsignal', 'data', 'who-runs-swimsignal-2', 'section', 'if-you-leave-a-tip']);
  assert.deepEqual(items.map(li => li.children[0].href), headings.map(h => '#' + h.id));
  assert.deepEqual(items.map(li => li.children[0].textContent), headings.map(h => h.textContent));
  assert.equal(rail.hidden, false);
});

test('an id already on the page is not taken twice', () => {
  const headings = [{id: '', textContent: 'Main'}];
  const {document} = page(headings, ['main']);
  vm.runInNewContext(script('privacy'), {document});
  assert.equal(headings[0].id, 'main-2');
});

test('with no headings the rail stays hidden', () => {
  const {document, rail, items} = page([]);
  vm.runInNewContext(script('privacy'), {document});
  assert.equal(items.length, 0);
  assert.equal(rail.hidden, true);
});
