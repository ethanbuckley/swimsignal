// Your weekend on the water: the one tick under Alerts on the Saved page (lists.js weekendMsgHtml and its helpers;
// preview/alerts.js setWeekend and sync), the file the Worker reads (scripts/weekend.js), and that the Worker and the page
// use one rule. Off until the build sets DATA.push.weekend (DIPCAST_PUSH_WEEKEND).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const vm = require('node:vm');
const { execFileSync } = require('node:child_process');
const ROOT = path.join(__dirname, '..'), read = f => fs.readFileSync(path.join(ROOT, 'src', 'dipcast', 'site', f), 'utf8');
const L = require('../src/dipcast/site/lists.js'), RULE = require('../src/dipcast/site/preview/swimwindow.js');
const JS = read('preview/app.js'), LIVE = read('index.html'), ALERTS = read('preview/alerts.js');

test('the Worker runs the page\'s own rule: its copy is the same file', () => {
  assert.equal(fs.readFileSync(path.join(ROOT, 'push', 'src', 'swimwindow.js'), 'utf8'), read('preview/swimwindow.js'), 'copy src/dipcast/site/preview/swimwindow.js to push/src/swimwindow.js');
});

test('every limit the weekend page offers is one the Worker takes, and no more', async () => {
  const W = await import('../push/src/weekend.js'), html = require('../src/dipcast/site/preview/weekend.js');
  global.localStorage = { getItem: () => null, setItem() {} };
  const page = html.html({ from: null }); delete global.localStorage;
  for (const k of L.WEEKEND_KEYS) {
    const opts = [...page.match(new RegExp(`<select id="we-${k}".*?</select>`, 's'))[0].matchAll(/value="([^"]*)"/g)].map(m => m[1]), sent = new Set();
    for (const v of opts) { const kept = k === 'level' ? v : v === '' ? null : +v;   // as weekend.js keeps a choice
      const body = L.weekendLimits(JSON.stringify({ [k]: kept, from: { name: 'x' }, waves: 1 }), RULE.DEFAULTS);
      assert.deepEqual(W.cleanWeekend(body), body); sent.add(body[k]); }
    assert.deepEqual([...sent].sort(), [...W.CHOICES[k]].sort(), k);
  }
  assert.equal(L.weekendLimits('{"level":""}', RULE.DEFAULTS).level, 'moderate', 'the message never names a high-risk day');
  assert.deepEqual(L.weekendLimits('not json', RULE.DEFAULTS), { level: 'moderate', wind: 15, gust: 0, rain: 1, air: null });
});

test('the tick: one line while off; the limits, the second message and what it cannot name once on', () => {
  const off = L.weekendMsgHtml({ on: false });
  assert.equal((off.match(/<input/g) || []).length, 1); assert.doesNotMatch(off, / checked|class="meta"/);
  const on = L.weekendMsgHtml({ on: true, said: 'up to moderate risk, wind 15 mph', href: './?view=weekend', never: ['Lake & Co'], saved: 2 });
  assert.match(on, / checked/); assert.match(on, /Your limits: up to moderate risk, wind 15 mph\. <a href="\.\/\?view=weekend">Change them/);
  assert.match(on, /It cannot name Lake &amp; Co/); assert.match(on, /can fail to reach you/); assert.match(on, /no pollution forecast for the sea/);
  assert.match(L.weekendMsgHtml({ on: true, never: ['A', 'B', 'C', 'D', 'E'], saved: 5 }), /nothing to say yet: It cannot name A, B, C and 2 more/);
  for (const h of [off, on]) assert.doesNotMatch(h, /\bsafe\b|\bclean\b|—/i);
});

test('the consent words say what it adds, in both apps, and only with the switch on', () => {
  const said = "'Turning on Your weekend on the water adds only your limits for the risk level, wind, gusts, rain and air temperature. ' : '')";
  assert.ok(JS.includes(`(push.weekend === true ? ${said}`)); assert.ok(LIVE.includes(`(DATA.push.weekend === true ? ${said}`));
  assert.match(JS, /alertsOn && push\.weekend === true && window\.PVBest \? weekendMsg\(A\)/);
});

// preview/alerts.js in a stand-in browser. Nothing leaves this machine.
function browser(store = {}) {
  const sent = [], sub = { endpoint: 'https://push.example/e', toJSON: () => ({ endpoint: 'https://push.example/e' }), unsubscribe: async () => true };
  const st = new Map(Object.entries(store)), reg = { pushManager: { getSubscription: async () => sub } };
  const ctx = { navigator: { userAgent: 'x', platform: 'x', maxTouchPoints: 0, serviceWorker: { getRegistration: async () => reg } }, matchMedia: () => ({ matches: false }), PVWindow: RULE,
    Notification: { permission: 'granted' }, document: { baseURI: 'https://x.example/' }, localStorage: { getItem: k => st.get(k) ?? null, setItem: (k, v) => st.set(k, v), removeItem: k => st.delete(k) },
    AbortSignal, URL, setTimeout, clearTimeout, PushManager: 1, fetch: async (url, init) => { sent.push({ to: url.split('/').pop(), ...JSON.parse(init.body) }); return { ok: true }; } };
  ctx.window = ctx; vm.createContext(ctx);
  const lists = read('lists.js'); vm.runInContext(lists.slice(lists.indexOf('// Watch my swims (push/README.md')).replace(/if \(typeof module[\s\S]*?\n}\n/g, ''), ctx);
  vm.runInContext(ALERTS, ctx);
  return { A: ctx.PVAlerts, sent, st };
}
const PUSH = { url: 'https://w.example/', weekend: true }, REC = () => JSON.stringify({ endpoint: 'https://push.example/e', spots: ['a'], weekly: false, at: Date.now() });

test('turning it on sends the limits and nothing of where the swimmer starts; a changed limit is sent at the next visit; off removes it', async () => {
  const b = browser({ 'dipcast.push': REC(), 'swimsignal.weekend': '{"wind":12,"from":{"name":"Leeds","lat":53.8,"lon":-1.5},"within":20}' });
  await b.A.setWeekend(PUSH, true);
  assert.deepEqual(b.sent.pop(), { to: 'subscribe', subscription: { endpoint: 'https://push.example/e' }, spots: ['a'], weekly: false, weekend: { level: 'moderate', wind: 12, gust: 0, rain: 1, air: null } });
  assert.equal(b.A.weekendSent().wind, 12);
  await b.A.sync(PUSH, ['a']); assert.equal(b.sent.length, 0, 'nothing has changed');
  b.st.set('swimsignal.weekend', '{"wind":8}'); await b.A.sync(PUSH, ['a']); assert.equal(b.sent.pop().weekend.wind, 8);
  await b.A.sync({ ...PUSH, weekend: undefined }, ['a']); assert.equal(b.sent.length, 0, 'switch off: nothing is sent');
  await b.A.setWeekend(PUSH, false); assert.equal(b.sent.pop().weekend, null); assert.equal(b.A.weekendSent(), null);
  await b.A.setWeekend(PUSH, true); await b.A.turnOff(PUSH); assert.equal(b.st.has('swimsignal.weekendmsg'), false);
});

test('the file gives the rule what the place\'s page gives it: the same days and hours come out', async () => {
  const levels = require('../src/dipcast/site/levels.js'); Object.assign(globalThis, levels, require('../src/dipcast/site/eatoday.js'));
  const P = require('../src/dipcast/site/preview/model.js'), W = await import('../push/src/weekend.js');
  // The fixture is one place on a Monday: moved to a Friday, and with copies whose advice needs no reading and whose levels are lower.
  const text = fs.readFileSync(path.join(__dirname, 'fixtures', 'suits_spots.json'), 'utf8').replace(/2026-12-(1[4-9])/g, (_, d) => `2026-12-${+d + 4}`);
  const data = JSON.parse(text), one = data.spots[0], open = { ...one, id: 'open', source: 'curated', classification: null }; delete open.classification;
  const days = open.days.map((d, i) => ({ ...d, label: i === 2 ? 'low' : 'moderate' }));
  data.spots.push(open, { ...open, id: 'lower', days }, { ...one, id: 'unread', days, classification: { ...one.classification, class: 'Good' } });
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'we-'));
  const first = data.generated_at.slice(0, 10), start = Date.parse(`${first}T00:00:00Z`), wave = (i, a, b) => a + b * Math.sin(i / 5);
  const made = new Date(Date.parse(data.generated_at) - 36e5).toISOString();
  const doc = id => ({ start: new Date(start).toISOString(), hours: 144, made_at: made, light: Array.from({ length: 7 }, (_, i) => ({ date: new Date(start + i * 864e5).toISOString().slice(0, 10), sunrise: '08:05', sunset: '15:55' })),
    hourly: { wind: Array.from({ length: 144 }, (_, i) => wave(i + id.length, 20, 9)), gust: Array(144).fill(30), rain: Array.from({ length: 144 }, (_, i) => (i % 7 ? 0 : 0.6)), air: Array(144).fill(9) } });
  fs.mkdirSync(path.join(dir, 'hourly')); fs.writeFileSync(path.join(dir, 'spots.json'), JSON.stringify(data));
  for (const s of data.spots) fs.writeFileSync(path.join(dir, 'hourly', `${s.id}.json`), JSON.stringify(doc(s.id)));
  execFileSync('node', [path.join(ROOT, 'scripts', 'weekend.js'), path.join(dir, 'spots.json'), path.join(dir, 'hourly'), path.join(dir, 'weekend.json'), 'https://example.org/']);
  const file = JSON.parse(fs.readFileSync(path.join(dir, 'weekend.json'), 'utf8')), t = Date.parse(data.generated_at) + 6e5, look = W.lookAt(file, t);
  levels.setToday(first); assert.equal(file.generated_at, data.generated_at); assert.equal(Object.keys(file.places).length, data.spots.length);
  const seen = new Set();
  for (const s of data.spots) for (const limits of [{ level: 'low', wind: 0, gust: 0, rain: 4, air: null }, { level: 'moderate', wind: 15, gust: 0, rain: 1, air: null }]) {
    const o = P.official(s), tabs = P.dayTabs(s, data);   // as preview/bestwindow.js, placeOf
    const page = RULE.find(RULE.record({ restricts: !!(o && o.restricts), unread: levels.eaUnchecked(s), dates: file.spans.map(x => x.date), levelOn: d => { const x = tabs.find(y => y.date === d); return x ? x.level : null; }, doc: doc(s.id) }), limits, t);
    assert.deepEqual(JSON.parse(JSON.stringify(look.find(s.id, limits))), JSON.parse(JSON.stringify(page)), s.id); for (const d of page.days) seen.add(d.state);
  }
  assert.ok(seen.has('window') && seen.has('none') && seen.has('cannot'), `more than one answer was compared: ${[...seen]}`);
  fs.rmSync(dir, { recursive: true });
});
