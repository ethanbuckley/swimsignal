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
  assert.match(js, /draw\(\{ first: true, typing \}\); saveEarly\(true\);/); assert.match(js, /catch \(e\) \{\n.*\n {4}saveEarly\(false\);/);
});

// 25 December 2026: on a slow phone the built page is readable about four seconds before its scripts are in. A press on any
// other button then did nothing, and words typed in Home's search went when Home was drawn. In Chrome: early-type, early-press.
const html = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/index.html'), 'utf8');
test('the built page keeps the last button pressed from before any script file is in', () => {
  const at = html.indexOf('window.PVEarly'), first = html.indexOf('<script src=');
  assert.ok(at > html.indexOf('<div id="app">') && at < first, 'after the page it listens to, before the first file');
  let on; const el = (tag = 'BUTTON') => ({ tagName: tag, a: {}, setAttribute(k, v) { this.a[k] = v; }, removeAttribute(k) { delete this.a[k]; }, closest() { return this; } });
  const root = new Set(), app = { hasAttribute: () => true, addEventListener: (t, f) => { on = f; } }, w = {};
  const code = /window\.PVEarly = [\s\S]*?\(document\);/.exec(html)[0];
  vm.runInNewContext(code, { window: w, location: { search: '?view=map' }, document: { getElementById: () => app, documentElement: { classList: { add: c => root.add(c) } } } });
  assert.ok(root.has('pv-opening'), 'the map\'s address does not show Home first');
  const a = el(), b = el(); on({ target: a }); on({ target: b });
  assert.equal(w.PVEarly.press.el, b); assert.deepEqual([a.a, b.a], [{}, { 'aria-busy': 'true' }]);
  on({ target: { closest: () => null } }); assert.equal(w.PVEarly.press.el, b);
  w.PVEarly.on = false; on({ target: a }); assert.equal(w.PVEarly.press.el, b, 'once the page works it keeps nothing');
});
test('a press is made again once, a Save goes its own way, and typing waits for the forecast', () => {
  const part2 = js.slice(js.indexOf('const pressOf ='), js.indexOf('// Typing in Home'));
  const clicked = [], saved = [], ctx = vm.createContext({ CSS: { escape: v => v }, window: {}, pressEarly: b => saved.push(b), app: { querySelector: sel => ({ click: () => clicked.push(sel) }) } });
  vm.runInContext(`${part2}\nthis.take = takePress; this.again = pressAgain;`, ctx);
  const b = (attrs, save) => ({ tagName: 'BUTTON', id: '', attributes: attrs, removeAttribute() {}, matches: () => save });
  ctx.window.PVEarly = { on: true, press: { el: b([{ name: 'class', value: 'nx-pill' }, { name: 'data-do', value: 'locate' }], false) } };
  ctx.again(ctx.take()); ctx.again(ctx.take()); assert.deepEqual(clicked, ['button[data-do="locate"]']); assert.equal(ctx.window.PVEarly.on, false);
  ctx.window.PVEarly = { on: true, press: { el: b([{ name: 'data-do', value: 'keep' }], true) } };
  assert.equal(ctx.take(), ''); assert.equal(saved.length, 1);
  assert.match(js, /function typed\(v\) \{\n {2}if \(!DATA\) return;/);
});

test('a link to another day does not show today while the scripts load', () => {
  const code = /window\.PVEarly = [\s\S]*?\(document\);/.exec(html)[0];
  const run = (search, built) => { const root = new Set();
    const app = { addEventListener() {}, querySelector: q => q === 'a.w-col' ? built : q.includes(`data-day="${built}"`) };
    vm.runInNewContext(code, { window: {}, location: { search }, setTimeout() {}, document: { getElementById: () => app, documentElement: { classList: { add: c => root.add(c), remove: c => root.delete(c) } } } });
    return root.has('pv-opening'); };
  assert.equal(run('?day=2027-01-03', '2027-01-01'), true);
  assert.equal(run('?day=2027-01-01', '2027-01-01'), false);
  assert.equal(run('', '2027-01-01'), false);
  assert.equal(run('?day=2027-01-03', null), false, 'Home and the other shells have no day columns');
});
