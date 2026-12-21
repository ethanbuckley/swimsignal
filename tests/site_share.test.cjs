// preview/share.js and preview/keep.js: the links they make, when they offer the Home Screen, and when they reload.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const SITE = path.join(__dirname, '..', 'src', 'dipcast', 'site');
function load({ ua = 'Mozilla/5.0 (X11; Linux x86_64)', home = '', online = true, store = {} } = {}) {
  const win = { addEventListener() {}, PVAlerts: { where: {} } };
  const ctx = vm.createContext({ console, URL, Date, window: win, navigator: { userAgent: ua, onLine: online },
    localStorage: { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = v; } }, location: new URL('https://x.example/saved/'),
    history: { replaceState() {}, state: null },
    document: { baseURI: 'https://x.example/', documentElement: { dataset: { home } }, addEventListener() {}, querySelector: () => null, activeElement: null } });
  for (const f of ['lists.js', 'preview/share.js', 'preview/keep.js']) vm.runInContext(fs.readFileSync(path.join(SITE, f), 'utf8'), ctx, { filename: f });
  return { share: win.PVShare, keep: win.PVKeep, ctx };
}

test('a plan for friends holds the places and the day, and reads back as a shared list', () => {
  const { share, ctx } = load();
  const url = new URL(share.tripLink(['a', 'b'], '2026-11-08'));
  assert.equal(url.pathname, '/saved/');
  const read = vm.runInContext(`readShared(${JSON.stringify(url.hash)}, ['2026-11-07', '2026-11-08'])`, ctx);
  assert.deepEqual([read.name, [...read.spots], read.day], ['Swim on Sunday', ['a', 'b'], '2026-11-08']);
  assert.match(share.tripText([{ name: 'Henley' }], '2026-11-08'), /^Swim on Sunday 8 November\? Henley\. .*not water tests/);
});

test('the day offered first is the next weekend day after today', () => {
  const { share } = load();
  assert.equal(share.nextWeekend(['2026-11-05', '2026-11-06', '2026-11-07', '2026-11-08']), '2026-11-07');
  assert.equal(share.nextWeekend(['2026-11-09', '2026-11-10']), '2026-11-09');
});

test('a place link names its day, under preview/ too', () => {
  assert.equal(load().share.placeUrl({ id: 'a' }, '2026-11-08'), 'https://x.example/spot/a/?day=2026-11-08&via=share');
  assert.equal(load({ home: 'preview/' }).share.placeUrl({ id: 'a' }, '2026-11-08'), 'https://x.example/preview/spot/a/?day=2026-11-08&via=share');
});

test('the Home Screen advice fits the browser', () => {
  const { keep } = load({ ua: 'Mozilla/5.0 (Linux; Android 15)' });
  assert.equal(keep.installKind({}, 'Android'), 'menu');
  assert.equal(keep.installKind({ ios: true }, 'iPhone'), 'ios');
  assert.equal(keep.installKind({ ios: true, inApp: 'Facebook' }, 'iPhone'), 'inapp');
  assert.equal(keep.installKind({ app: true, ios: true }, 'iPhone'), '');
  assert.equal(keep.installKind({}, 'X11; Linux'), '');
  keep.setOffer({ prompt() {} });
  assert.equal(keep.installKind({}, 'Android'), 'prompt');
});

test('a page is loaded afresh only after half an hour, and only online', () => {
  const t = 1e9;
  assert.equal(load().keep.due(t + 29 * 60e3, t), false);
  assert.equal(load().keep.due(t + 31 * 60e3, t), true);
  assert.equal(load({ online: false }).keep.due(t + 31 * 60e3, t), false);
});

test('opening from the Home Screen stores nothing: the privacy notice says counting stores nothing', () => {
  const store = {};
  const win = { addEventListener() {}, PVAlerts: { where: { app: true } } };
  const ctx = vm.createContext({ URL, Date, window: win, navigator: { userAgent: 'iPhone', onLine: true },
    localStorage: { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = v; } }, location: new URL('https://x.example/'),
    history: { replaceState() {} }, document: { addEventListener() {}, querySelector: () => null } });
  vm.runInContext(fs.readFileSync(path.join(SITE, 'preview/keep.js'), 'utf8'), ctx);
  assert.deepEqual(Object.keys(store), []);
});

// A canvas and a photo that only write down what was asked of them.
function drawing({ photoFails = false, asked = [] } = {}) {
  const win = { addEventListener() {}, PV: { waterTemp: () => null, pictureOf: () => ({ name: 'Plankey Mill', notice: '', when: 'Saturday', lead: '', head: 'Low', tone: 'low',
    why: [], notes: [], days: [], caption: '', issued: 'Forecast issued today' }) } };
  const said = [];
  const g = { measureText: t => ({ width: t.length * 10 }), fillText: t => said.push(t), fillRect() {}, save() {}, restore() {}, beginPath() {}, rect() {}, clip() {}, drawImage() {} };
  class Image { set src(u) { asked.push(u); setImmediate(() => { this.width = 640; this.height = 480; (photoFails ? this.onerror : this.onload)(); }); } }
  const ctx = vm.createContext({ URL, Date, Image, window: win, getComputedStyle: () => ({ getPropertyValue: () => 'x' }),
    document: { baseURI: 'https://x.example/', documentElement: { dataset: {} }, createElement: () => ({ getContext: () => g }) } });
  vm.runInContext(fs.readFileSync(path.join(SITE, 'preview/share.js'), 'utf8'), ctx);
  return { share: win.PVShare, said };
}
const PHOTO = { file: 'a.jpg', credit: 'Anthony Foster', title: 'River Allen at Plankey Mill', taken: '2025-05-31',
  source: 'https://www.geograph.org.uk/photo/8063787', licence: 'https://creativecommons.org/licenses/by-sa/2.0/', licence_name: 'CC BY-SA 2.0' };

test('a card with a photo carries what its licence asks for', async () => {
  const { share, said } = drawing();
  const made = await share.draw({ id: 'a' }, '2026-11-07', {}, PHOTO, 'post', 0);
  assert.equal(made.photo, true);
  const text = said.join(' ');
  for (const part of ['River Allen at Plankey Mill', 'Anthony Foster', 'Cropped', 'CC BY-SA 2.0', 'creativecommons.org/licenses/by-sa/2.0/', 'geograph.org.uk/photo/8063787'])
    assert.ok(text.includes(part), part);
});

test('a card with no photo, or one whose licence is unknown, names no photographer', async () => {
  for (const [opts, photo] of [[{ photoFails: true }, PHOTO], [{}, { ...PHOTO, licence_name: '' }]]) {
    const { share, said } = drawing(opts);
    const made = await share.draw({ id: 'a' }, '2026-11-07', {}, photo, 'story', 0);
    assert.equal(made.photo, false);
    assert.ok(!said.join(' ').includes('Anthony Foster'));
  }
});

test('a card asks for the larger copy of a photo where one is held', async () => {
  for (const [photo, want] of [[PHOTO, 'guides/photos/a.jpg'], [{ ...PHOTO, lg: [1024, 768] }, 'guides/photos/sizes/a-lg.webp']]) {
    const asked = [], { share } = drawing({ asked });
    await share.draw({ id: 'a' }, '2026-11-07', {}, photo, 'post', 0);
    assert.deepEqual(asked, [`https://x.example/${want}`]);
  }
});
