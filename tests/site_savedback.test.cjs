// preview/savedback.js and the beach pages' Save button: a saved beach and a return to one are counted, at most one
// return a day, and nothing from a browser that objected or that a test is driving.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');
const read = f => fs.readFileSync(path.join(__dirname, '../src/dipcast', f), 'utf8');
const JS = read('site/preview/savedback.js');
const SAVE = read('water_pages.py').match(/SAVE_SCRIPT = """[\s\S]*?<script>(\(\(\) => \{[\s\S]*?)<\/script>"""/)[1];

// A browser: its storage, its clock's day, and what it sends.
function browser({store = {}, nav = {}, url = 'https://swimsignal-actions.example.workers.dev/'} = {}) {
  const sent = [], at = {day: '2026-12-29'};
  const localStorage = {getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); }, removeItem: k => { delete store[k]; }};
  const navigator = {sendBeacon: (u, b) => { sent.push(JSON.parse(b)); return true; }, ...nav};
  // A page load: its own window, over the same storage.
  const load = () => {
    class Clock extends Date { constructor(...a) { super(...(a.length ? a : [`${at.day}T12:00:00`])); } }
    const document = {querySelector: () => (url ? {content: url} : null)}, window = {};
    const ctx = vm.createContext({window, document, localStorage, navigator, Date: Clock, JSON, fetch: () => Promise.resolve()});
    vm.runInContext(JS, ctx); return {PVBack: window.PVBack, ctx, window};
  };
  return {store, sent, at, load};
}
// A beach's own page, with its Save button.
function beach(b, id) {
  const {ctx} = b.load(), on = {}, said = {}, button = {dataset: {saveWater: id, name: 'Hove'}, lastChild: {}, setAttribute() {}, addEventListener: (k, f) => { on[k] = f; }, parentNode: {hidden: true, querySelector: () => said}};
  ctx.document.querySelector = q => (q === '[data-save-water]' ? button : {content: 'https://swimsignal-actions.example.workers.dev/'});
  ctx.addEventListener = () => {};
  vm.runInContext(SAVE, ctx);
  return {press: () => on.click()};
}

test("a beach page's Save is counted once with the water's id; removing it is not", () => {
  const b = browser(), p = beach(b, 'hove');
  p.press();
  assert.deepEqual(b.sent, [{event: 'save', spot_id: 'hove'}]);
  p.press();
  assert.equal(b.sent.length, 1);
  assert.deepEqual(JSON.parse(b.store['swimsignal.waters']), []);
});

test('a return to a saved beach: not on the day it is saved, once on a later day, once a day over several beaches', () => {
  const b = browser();
  beach(b, 'hove').press(); beach(b, 'saunton').press(); beach(b, 'hove');
  assert.equal(b.sent.filter(e => e.event === 'savedback').length, 0);
  b.at.day = '2026-12-30';
  beach(b, 'hove'); beach(b, 'saunton'); beach(b, 'hove');
  assert.equal(b.sent.filter(e => e.event === 'savedback').length, 1);
  b.at.day = '2027-01-02';
  beach(b, 'saunton');
  assert.equal(b.sent.filter(e => e.event === 'savedback').length, 2);
});

test('a beach saved before this was counted: noted on its first showing, a return from the next day', () => {
  const b = browser({store: {'swimsignal.waters': '[["hove","Hove"]]'}});
  beach(b, 'hove'); assert.equal(b.sent.length, 0);
  b.at.day = '2026-12-30'; beach(b, 'hove');
  assert.deepEqual(b.sent, [{event: 'savedback'}]);
});

test('saved spots and saved beaches share the one return a day', () => {
  const b = browser();
  b.load().PVBack.saved('hove');
  b.at.day = '2026-12-30';
  assert.equal(b.load().PVBack.once(), true);                  // returning.js counted a saved spot first
  assert.equal(b.load().PVBack.looked(['hove'], ['hove']), false);
  assert.equal(b.sent.length, 0);
});

test('nothing is sent or kept where the counter is off, the browser objected, or a test drives it', () => {
  for (const o of [{url: ''}, {store: {'dipcast.count': 'off'}}, {nav: {globalPrivacyControl: true}}, {nav: {doNotTrack: '1'}},
    {nav: {webdriver: true}}, {nav: {userAgent: 'Mozilla/5.0 HeadlessChrome/131.0'}}]) {
    const c = browser(structuredClone(o)), {PVBack} = c.load();
    PVBack.saved('hove'); c.at.day = '2026-12-30'; PVBack.send('save', 'hove');
    assert.equal(PVBack.looked(['hove'], ['hove']), false); assert.equal(PVBack.once(), false);
    assert.equal(c.sent.length, 0, JSON.stringify(o));
    assert.equal(c.store['swimsignal.waters.seen'], undefined); assert.equal(c.store['dipcast.savedback'], undefined);
  }
});
