// Save pressed before the forecast is read (preview/app.js, pressEarly and saveEarly): the press was lost without a word
// until 21 December 2026. tests/browser_smoke.mjs presses it on a built page in Chrome (early-save).
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const js = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/app.js'), 'utf8');
const part = js.slice(js.indexOf('let early = null;'), js.indexOf("app.addEventListener('click', e => {\n  if (!DATA && "));

function page({ saved = [], keeps = true } = {}) {
  const said = [], counted = [], words = { textContent: 'Save' }, w = { LISTS: saved.slice(), drawn: 0 };
  const button = id => ({ dataset: id ? { id } : {}, querySelector: () => words, childNodes: [] });
  const ctx = vm.createContext({ route: { id: 'a' }, say: t => said.push(t), spotOf: id => (['a', 'b'].includes(id) ? { id, name: id.toUpperCase() } : null),
    get LISTS() { return w.LISTS; }, savedIds: () => w.LISTS, shownList: () => ({ id: 'l' }), addToList: (l, list, id) => [...l, id],
    setLists: next => { w.LISTS = next; return keeps; }, countAction: (...a) => counted.push(a), listed: () => true, draw: () => { w.drawn++; } });
  vm.runInContext(`${part}\nthis.press = pressEarly; this.done = saveEarly;`, ctx);
  return { ctx, button, said, counted, words, w };
}

test('an early press is kept, said, and saved and counted once when the forecast is in', () => {
  const p = page(); p.ctx.press(p.button()); p.ctx.press(p.button());
  assert.equal(p.words.textContent, 'Saving…'); assert.deepEqual(p.w.LISTS, []);
  p.ctx.done(true); p.ctx.done(true);
  assert.deepEqual([...p.w.LISTS], ['a']); assert.deepEqual(p.counted, [['save', 'a']]); assert.equal(p.w.drawn, 1); assert.equal(p.said.pop(), 'A saved.');
});
test('a Save on a list saves the place it names; a place already saved is never removed', () => {
  const p = page(); p.ctx.press(p.button('b')); p.ctx.done(true); assert.deepEqual([...p.w.LISTS], ['b']);
  const q = page({ saved: ['a'] }); q.ctx.press(q.button()); q.ctx.done(true);
  assert.deepEqual([...q.w.LISTS], ['a']); assert.equal(q.counted.length, 0); assert.equal(q.said.pop(), 'A is already saved.');
});
test('when the forecast cannot be read, or the browser keeps nothing, the page says so', () => {
  const p = page(); p.ctx.press(p.button()); p.ctx.done(false);
  assert.equal(p.words.textContent, 'Save'); assert.deepEqual(p.w.LISTS, []); assert.match(p.said.pop(), /^Not saved/);
  const q = page({ keeps: false }); q.ctx.press(q.button()); q.ctx.done(true); assert.match(q.said.pop(), /^Saved for this visit only/);
});
test('with nothing pressed early, nothing is saved or said', () => { const p = page(); p.ctx.done(true); assert.equal(p.said.length + p.w.drawn, 0); });
test('the page asks both: the press before the forecast, and what to do with it after', () => {
  assert.match(js, /draw\(\{ first: true \}\); saveEarly\(true\);/); assert.match(js, /catch \(e\) \{\n {4}saveEarly\(false\);/);
});
