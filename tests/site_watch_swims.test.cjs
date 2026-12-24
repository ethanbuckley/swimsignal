// Watch my swims under Alerts on the Saved page (lists.js myWatchHtml and its helpers; preview/alerts.js setWatch and sync;
// preview/app.js watchChanged; the Worker's push/src/watch.js). Off until the build sets DATA.push.watch (DIPCAST_PUSH_WATCH).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const vm = require('node:vm');
const L = require('../src/dipcast/site/lists.js');
const read = f => fs.readFileSync(path.join(__dirname, '..', 'src', 'dipcast', 'site', f), 'utf8');
const JS = read('preview/app.js'), LIVE = read('index.html'), ALERTS = read('preview/alerts.js');

test('the page offers exactly what the Worker takes, so it can never send a choice it refuses', async () => {
  const W = await import('../push/src/watch.js');
  assert.deepEqual(L.WATCH_LIMITS, W.LIMITS); assert.equal(L.WATCH_BEACHES, W.MAX_BEACHES);
  for (const waves of [0, ...L.WATCH_LIMITS]) for (const waters of [[], ['b1', 'b-2']]) {
    const body = L.watchBody({ river: true, ease: false, waves }, waters);
    assert.deepEqual(W.cleanWatch(body), body);
    assert.equal(body.beaches.length > 0, waves > 0 && waters.length > 0, 'the beaches go only with a wave height');
  }
  assert.equal(L.watchBody(null, ['b1']), null);
});

test('the saved beaches are read as the beach pages keep them, and a broken list is none', () => {
  assert.deepEqual(L.savedWaters(JSON.stringify([['ukk1', 'Bay'], ['ukk1', 'Bay'], ['bad id', 'x'], 'y', ['ukk2', 'Cove']])), ['ukk1', 'ukk2']);
  for (const raw of [null, '', 'no', '{}', '5']) assert.deepEqual(L.savedWaters(raw), []);
  assert.equal(L.savedWaters(JSON.stringify(Array.from({ length: 80 }, (_, i) => [`b${i}`, 'x']))).length, 50);
});

test('the choices: one tick while it is off; the wave height only with a saved beach; the river levels only when the build sends them', () => {
  const off = L.myWatchHtml({ pick: null, beaches: 2, rivers: true });
  assert.equal((off.match(/<input/g) || []).length, 1); assert.doesNotMatch(off, / checked|<select/);
  const on = L.myWatchHtml({ pick: L.WATCH_START, beaches: 0 });
  assert.match(on, /data-watch="on" checked/); assert.match(on, /data-watch="river" checked/); assert.match(on, /data-watch="ease"><span>When it eases: back to low risk\. This brings more messages\./);
  assert.doesNotMatch(on, /<select|usual range|waves/);
  const sea = L.myWatchHtml({ pick: { river: false, ease: true, waves: 1 }, beaches: 3, rivers: true });
  assert.match(sea, /Waves at my 3 saved beaches/); assert.match(sea, /<option value="1" selected>1 m or more/); assert.match(sea, /river above the usual range or rising fast where we have checked the gauge/);
  assert.match(sea, /not breaking waves or rip currents/);
  for (const h of [off, on, sea]) assert.doesNotMatch(h, /\bsafe\b|\bclean\b|go (for a )?swim|—/i);
});

test('the consent words say what it adds, in both apps, and only with the switch on', () => {
  const said = "'Turning on Watch my swims adds only what you choose there and, if you pick a wave height, the list of your saved beaches. ' : '')";
  assert.ok(JS.includes(`(push.watch === true ? ${said}`)); assert.ok(LIVE.includes(`(DATA.push.watch === true ? ${said}`));
  assert.match(JS, /alertsOn && push\.watch === true \? myWatchHtml\(/);
});

// preview/alerts.js in a stand-in browser: what it sends and keeps. Nothing leaves this machine.
function browser(store = {}) {
  const sent = [], sub = { endpoint: 'https://push.example/e', toJSON: () => ({ endpoint: 'https://push.example/e' }), unsubscribe: async () => true };
  const st = new Map(Object.entries(store)), reg = { pushManager: { getSubscription: async () => sub } };
  const ctx = { navigator: { userAgent: 'x', platform: 'x', maxTouchPoints: 0, serviceWorker: { getRegistration: async () => reg } }, matchMedia: () => ({ matches: false }),
    Notification: { permission: 'granted' }, document: { baseURI: 'https://x.example/' }, localStorage: { getItem: k => st.get(k) ?? null, setItem: (k, v) => st.set(k, v), removeItem: k => st.delete(k) },
    AbortSignal, URL, setTimeout, clearTimeout, PushManager: 1, fetch: async (url, init) => { sent.push({ to: url.split('/').pop(), ...JSON.parse(init.body) }); return { ok: ctx.ok !== false, status: 500 }; } };
  ctx.window = ctx; vm.createContext(ctx);
  const lists = read('lists.js'); vm.runInContext(lists.slice(lists.indexOf('// Watch my swims (push/README.md'), lists.lastIndexOf("if (typeof module === 'object'")), ctx);
  vm.runInContext(ALERTS, ctx);
  return { A: ctx.PVAlerts, sent, st, ctx };
}
const PUSH = { url: 'https://w.example/', watch: true }, REC = o => JSON.stringify({ endpoint: 'https://push.example/e', spots: ['a'], weekly: true, at: Date.now(), ...o });
const plain = x => JSON.parse(JSON.stringify(x));

test('turning it on sends the whole request and keeps the choices; a refused request keeps nothing; turning alerts off forgets it', async () => {
  const b = browser({ 'dipcast.push': REC(), 'swimsignal.waters': '[["sea","Bay"]]' });
  assert.equal(b.A.watching(), null);
  await b.A.setWatch(PUSH, { river: true, ease: false, waves: 1 });
  assert.deepEqual(b.sent, [{ to: 'subscribe', subscription: { endpoint: 'https://push.example/e' }, spots: ['a'], weekly: true, watch: { river: true, ease: false, waves: 1, beaches: ['sea'] } }]);
  assert.deepEqual(plain(b.A.watching()), { river: true, ease: false, waves: 1, beaches: ['sea'] });
  b.ctx.ok = false;
  await assert.rejects(b.A.setWatch(PUSH, null)); assert.ok(b.A.watching(), 'still on, as the service has it');
  b.ctx.ok = true;
  await b.A.turnOff(PUSH); assert.equal(b.st.has('swimsignal.watch'), false);
});

test('the page opened: a changed list of beaches is sent, an unchanged one is not, and a forgotten browser is told again', async () => {
  const kept = JSON.stringify({ endpoint: 'https://push.example/e', river: true, ease: false, waves: 1, beaches: ['sea'] });
  const same = browser({ 'dipcast.push': REC(), 'swimsignal.watch': kept, 'swimsignal.waters': '[["sea","Bay"]]' });
  await same.A.sync(PUSH, ['a']); assert.equal(same.sent.length, 0);
  const more = browser({ 'dipcast.push': REC(), 'swimsignal.watch': kept, 'swimsignal.waters': '[["sea","Bay"],["cove","Cove"]]' });
  await more.A.sync(PUSH, ['a']); assert.deepEqual(more.sent.map(x => x.watch.beaches), [['sea', 'cove']]);
  const off = browser({ 'dipcast.push': REC(), 'swimsignal.watch': kept, 'swimsignal.waters': '[]' });
  await off.A.sync({ url: PUSH.url }, ['a']); assert.equal(off.sent.length, 0, 'the switch is off');
  const again = browser({ 'dipcast.push': REC({ spots: [] }), 'swimsignal.watch': kept.replace('1,"beaches":["sea"]', '0,"beaches":[]') });
  await again.A.sync(PUSH, ['b']); assert.deepEqual(again.sent.map(x => [x.spots, !!x.watch]), [[['b'], false], [['b'], true]]);
});
