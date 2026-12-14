// countAction in the redesign (preview/app.js): the earlier page's helper (index.html), which the redesign did not
// carry when it became the site on 24 November 2026. Off unless the build put the Worker's address in the page's head;
// then one beacon an action, and nothing where the browser has objected. Each action is counted where it happens.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');
const app = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/app.js'), 'utf8');
const old = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/index.html'), 'utf8');
const worker = fs.readFileSync(path.join(__dirname, '../actions/src/index.js'), 'utf8');
const slice = (src, from) => { const a = src.indexOf(from), b = src.indexOf('\n}\n', src.indexOf('function countAction', a)) + 3; return src.slice(a, b); };
const helper = slice(app, 'const ACTIONS_URL');

function run(calls, {url = 'https://swimsignal-actions.example.workers.dev/', stored = null, gpc, dnt, beacon = true} = {}) {
  const sent = [], fetched = [];
  const document = {querySelector: q => (q === 'meta[name="swimsignal-actions"]' && url ? {content: url} : null)};
  const localStorage = {getItem: k => (k === 'dipcast.count' ? stored : null)};
  const navigator = {globalPrivacyControl: gpc, doNotTrack: dnt, sendBeacon: (u, b) => { sent.push([u, b]); return beacon; }};
  const fetch = (u, o) => { fetched.push([u, o]); return Promise.resolve(); };
  vm.runInNewContext(helper + '\n' + calls, {document, localStorage, navigator, fetch, JSON});
  return {sent, fetched};
}

test("the redesign's helper is the earlier page's, word for word after its address is read", () => {
  const body = s => s.slice(s.indexOf('function countAction'));
  assert.equal(body(helper), body(slice(old, 'const ACTIONS_URL')));
});

test('off with no address in the page; on, one beacon an action; nothing where the browser objected', () => {
  assert.equal(run("countAction('spot', 'a')", {url: null}).sent.length, 0);
  assert.deepEqual(run("countAction('spot', 'wharfe-ilkley'); countAction('search')").sent.map(s => s[1]),
    ['{"event":"spot","spot_id":"wharfe-ilkley"}', '{"event":"search"}']);
  for (const o of [{stored: 'off'}, {gpc: true}, {dnt: '1'}]) assert.equal(run("countAction('save', 'a')", o).sent.length, 0, JSON.stringify(o));
  const r = run("countAction('alerts')", {beacon: false});
  assert.equal(r.fetched.length, 1); assert.equal(r.fetched[0][1].credentials, 'omit');
});

test('a page with no document.querySelector (the build drawing it in Node) reads no address and throws nothing', () => {
  const sent = [];
  vm.runInNewContext(helper + "\ncountAction('spot', 'a')", {document: {}, localStorage: {getItem: () => null}, navigator: {sendBeacon: () => sent.push(1)}, JSON});
  assert.equal(sent.length, 0);
});

test('ten of the eleven actions, each a name the Worker takes; the spill feed has no place here', () => {
  const events = JSON.parse(worker.match(/export const EVENTS = (\[[^\]]+\])/)[1].replace(/'/g, '"'));
  const calls = [...app.matchAll(/countAction\('(\w+)'/g)].map(m => m[1]);
  const either = /countAction\(kind === 'low' \? 'lowalert' : 'dayalert'\)/.test(app) ? ['dayalert', 'lowalert'] : [];
  const used = [...new Set([...calls, ...either])].sort();
  assert.deepEqual(used, events.filter(e => e !== 'feed' && e !== 'embed').sort());   // embed: sent by the card (embed.js), not the app
  assert.deepEqual(calls.filter(c => c === 'alerts').length, 2);   // in the browser, and by email
});

test('each is counted where it happens, and only once', () => {
  // A listed place's page: when it is opened (a new screen), not each time it is drawn again; a point on the map is not a spot.
  assert.match(app, /if \(key !== lastKey && s && listed\(s\.id\)\) countAction\('spot', s\.id\);/);
  assert.match(app, /const listed = id => !!\(DATA && id && DATA\.spots\.some\(p => p\.id === id\)\);/);
  // A day picked: on a listed place's page with its id; on the map only on a phone, as the privacy notice says.
  assert.match(app, /if \(route\.screen === 'place'\) \{ if \(listed\(route\.id\)\) countAction\('day', route\.id\); \}\n  else if \(route\.view === 'map' && phone\(\)\) countAction\('mapday'\);/);
  // Saved: added, not removed.
  assert.match(app, /if \(!on\) countAction\('save', listed\(route\.id\) \? route\.id : undefined\);/);
  // A plan: once for each place it starts from.
  assert.match(app, /if \(at !== planCounted\) \{ planCounted = at; countAction\('plan'\); \}/);
  // Alerts: once the browser's are on, or the email sign-up was taken; a place's alert once the service took it.
  assert.match(app, /alertsSaid = on \? 'Alerts are on for your saved spots\.' : 'Alerts are off\.'; if \(on\) countAction\('alerts'\); \}/);
  assert.match(app, /input\.value = ''; countAction\('alerts'\); \}/);
  const clear = app.slice(app.indexOf('async function mountClear'), app.indexOf('} catch (e) { b.disabled = false;'));
  assert.ok(clear.indexOf("countAction(kind === 'low'") > clear.indexOf('await D.sendDates'), 'after the send, inside the try');
  // "Log a swim" pressed; search opened on a phone (the focus handler returns from 620 px), once until it closes.
  assert.match(app, /el\.querySelector\('#swam'\)\.addEventListener\('click', \(\) => countAction\('logswim'\)\);/);
  assert.match(app, /if \(!main\.classList\.contains\('searching'\)\) countAction\('search'\); main\.classList\.add\('searching'\);/);
});
