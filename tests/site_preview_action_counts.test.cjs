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

const EVENTS = JSON.parse(worker.match(/export const EVENTS = (\[[^\]]+\])/)[1].replace(/'/g, '"'));
const KEPT_ON = /const COUNT_KEPT_SWIMS = true;/.test(app);

test('twelve of the actions, each a name the Worker takes; the spill feed has no place here', () => {
  const calls = [...app.matchAll(/countAction\('(\w+)'/g)].map(m => m[1]);
  const either = /countAction\(kind === 'low' \? 'lowalert' : 'dayalert'\)/.test(app) ? ['dayalert', 'lowalert'] : [];
  const used = [...new Set([...calls, ...either])].sort();
  // A swim kept (keptswim) waits behind its switch until the Worker takes the name; then it is one of them.
  const waiting = used.filter(c => !EVENTS.includes(c));
  assert.deepEqual(waiting, KEPT_ON ? [] : ['keptswim'], 'a name the Worker does not take is sent only behind a switch that is off');
  // savedback, watch, prefs: returning.js (tests/site_returning.test.cjs).
  // share, sharedopen, install: keep.js and share.js (checked below).
  // embed: sent by the card on other sites (embed.js), never by the app.
  assert.deepEqual(used.filter(c => EVENTS.includes(c)), EVENTS.filter(e => !['feed', 'embed', 'savedback', 'watch', 'prefs', 'share', 'sharedopen', 'install'].includes(e)).sort());
  assert.deepEqual(calls.filter(c => c === 'alerts').length, 2);   // in the browser, and by email
});

// A swim kept in the journal: the name alone, nothing personal (no place, day, time, level or note), and only while the
// switch is on, which it may be only once the Worker takes the name (actions/patches/count-kept-swims.patch).
test('a kept swim is counted by its name alone, only while its switch is on', () => {
  assert.match(app, /^const COUNT_KEPT_SWIMS = (true|false);$/m);
  if (KEPT_ON) assert.ok(EVENTS.includes('keptswim'), 'switched on before the Worker takes keptswim');
  else assert.ok(!EVENTS.includes('keptswim'), 'the Worker takes keptswim: turn the switch on with the privacy notice (the patch)');
  const line = app.match(/^ {2}el\.querySelector\('#swam'\)\.addEventListener\('jn-kept', [^\n]+\n/m);
  assert.ok(line, 'mountLog listens for a kept swim on the Log a swim button');
  for (const on of [false, true]) {
    const heard = {}, el = { querySelector: q => (q === '#swam' ? { addEventListener: (t, f) => { heard[t] = f; } } : null) };
    const sent = [];
    vm.runInNewContext(`${helper}\nconst COUNT_KEPT_SWIMS = ${on};\n${line[0]}\nheard['jn-kept']({ detail: { note: 'Cold, lovely', date: '2026-12-14' } });`, {
      document: { querySelector: q => (q === 'meta[name="swimsignal-actions"]' ? { content: 'https://swimsignal-actions.example.workers.dev/' } : null) },
      localStorage: { getItem: () => null }, navigator: { sendBeacon: (u, b) => { sent.push(b); return true; } }, fetch: () => Promise.resolve(), JSON, el, heard });
    assert.deepEqual(sent, on ? ['{"event":"keptswim"}'] : [], `switch ${on ? 'on' : 'off'}`);
  }
  // journal.js says a swim was kept with a bare event, after the journal kept it, never with the swim in it.
  const jn = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/journal.js'), 'utf8');
  assert.match(jn, /const ok = journalKeep\(\[\.\.\.journalNow\(\), entry\]\);[\s\S]{0,400}if \(ok\) b\.dispatchEvent\(new Event\('jn-kept'\)\);/);
  assert.doesNotMatch(jn, /CustomEvent|dispatchEvent\(new Event\('jn-kept', /, 'no detail travels with the event');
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

test('sharing: the three names keep.js sends are ones the Worker takes, by the same rules on objecting as countAction', () => {
  const keep = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/keep.js'), 'utf8');
  assert.match(keep, /^const COUNT = true;$/m);
  const names = [...new Set([...keep.matchAll(/(?<![.\w])count\('(\w+)'\)/g)].map(m => m[1]))].sort();
  assert.deepEqual(names, ['install', 'share', 'sharedopen']); for (const n of names) assert.ok(EVENTS.includes(n), n);
  assert.match(keep, /get\('dipcast\.count'\) === 'off' \|\| navigator\.globalPrivacyControl === true \|\| navigator\.doNotTrack === '1'\) return;/);
});

// Home's search: the name alone, never the words. A miss is counted once, after it has stood, until the box is emptied.
test('a search that found nothing is counted once, by its name alone, after two seconds', () => {
  const at = app.indexOf('let missTimer'), end = app.indexOf('\nfunction typed', at);
  const sent = [], timers = [];
  let miss = true;
  const route = {q: ''};
  const ctx = {route, sent, countAction: e => sent.push(e), clearTimeout: () => { timers.length = 0; },
    setTimeout: (f, ms) => { assert.equal(ms, 2000); timers.push(f); }, document: {getElementById: () => ({querySelector: () => (miss ? {} : null)})}};
  vm.runInNewContext(app.slice(at, end) + '\nthis.watch = watchMiss;', ctx);
  const type = v => { route.q = v; ctx.watch(v); };
  const wait = () => timers.splice(0).forEach(f => f());
  type('zz'); type('zzq'); wait();
  assert.deepEqual(sent, ['searchnone'], 'the letters on the way are not counted');
  type('zzqx'); wait();
  assert.equal(sent.length, 1, 'once until the box is emptied');
  type(''); miss = false; type('wharfe'); wait();
  assert.equal(sent.length, 1, 'a search with results is not a miss');
  miss = true; type(''); type('qqq'); wait();
  assert.equal(sent.length, 2);
});

test('a result opened is counted only when something was typed', () => {
  assert.match(app, /if \(route && \(route\.q \|\| ''\)\.trim\(\)\.length >= 2 && e\.target\.closest && e\.target\.closest\(FOUND\[0\]\[1\]\)\) countAction\('searchpick'\);/);
  assert.match(app, /wider === '' && FINDER \? ' data-miss' : ''/);
});
