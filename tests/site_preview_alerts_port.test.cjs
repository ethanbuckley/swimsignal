// Alerts the redesign took over from the earlier app on 1 Dec 2026 (docs/OPPORTUNITIES-2026-12.md, item 1): on a raised
// place's page, alerts for the first day ahead at low risk, or "Tell me when it is back to low risk" once the build turns
// it on; on Saved, the email sign-up once the build turns email on. The rules and words are the earlier app's: the
// place's are lists.js's, shared by both pages, and the email form's are checked here against index.html's, word for word.
//   node --test tests/site_preview_alerts_port.test.cjs
process.env.TZ = 'Europe/London';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
// levels.js as a page has it: its day rules (daily, hasData, risk, rank, today...) are globals there, which lists.js uses.
require('node:vm').runInThisContext(fs.readFileSync(path.join(SITE, 'levels.js'), 'utf8'));
const LISTS = require(path.join(SITE, 'lists.js'));
Object.assign(globalThis, LISTS);
const SD = require(path.join(SITE, 'spotdate.js'));
const JS = fs.readFileSync(path.join(SITE, 'preview/app.js'), 'utf8'), LIVE = fs.readFileSync(path.join(SITE, 'index.html'), 'utf8');

const DAYS = ['2026-11-11', '2026-11-12', '2026-11-13', '2026-11-14', '2026-11-15'];
const RISK = {low: 0.03, moderate: 0.2, high: 0.5, 'very high': 0.72};
const spot = (id, labels, extra = {}) => ({id, name: 'River Dart, Dartington Pontoon', kind: 'river', source: 'curated', lat: 50.44, lon: -3.69,
  upstream_summary: {overflows: 20}, location: {mode: 'river'}, contributors: [], assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 20, monitored_weight: 1, upstream_weight: 1},
  days: DAYS.map((date, i) => ({date, label: labels[i], risk: RISK[labels[i]], expected_spilling_overflows: 0, rain_48h_mm: 1})), ...extra});
const text = h => h.replace(/<[^>]+>/g, ' ').replace(/&#39;/g, "'").replace(/\s+/g, ' ').trim();

// mountClear as app.js has it, against a stand-in page: the slot and its message line, the alert state outing.js would
// give, and what was sent.
const MOUNT = JS.slice(JS.indexOf('const clearMem = new Map();'), JS.indexOf('// ----', JS.indexOf('async function mountClear(s) {')));
function stage({ state = 'on', push = { url: 'https://push.example/', dates: true }, store = new Map(), win = {} } = {}) {
  const sent = [], counted = [], slot = { isConnected: true, html: '', buttons: [], set innerHTML(v) { this.html = v;
    this.buttons = [...v.matchAll(/data-clear="(add|stop)"/g)].map(m => ({ dataset: { clear: m[1] }, disabled: false, focus() {}, addEventListener(_, f) { this.press = f; } })); },
    get innerHTML() { return this.html; }, querySelectorAll() { return this.buttons; }, querySelector() { return this.buttons[0] || null; } };
  const msg = { textContent: '' };
  const document = { getElementById: id => id === 'clear-line' ? slot : id === 'clear-msg' ? msg : null };
  const localStorage = { getItem: k => store.has(k) ? store.get(k) : null, setItem: (k, v) => store.set(k, String(v)), removeItem: k => store.delete(k) };
  const SpotDate = { ...SD, sendDates: async (url, sub, list) => { sent.push({ url, dates: list }); }, storeDates: (sub, list) => store.set(SD.DATES_KEY, JSON.stringify({ endpoint: sub.endpoint, dates: list })) };
  const sub = { endpoint: 'https://push.example/e/1', toJSON: () => ({ endpoint: 'https://push.example/e/1' }) };
  const fetcher = async (url, init) => { sent.push({ url, body: JSON.parse(init.body) }); return { ok: true }; };
  // lists.js's sendClears and forgetClear use the page's own fetch and storage: these, so nothing leaves this machine.
  Object.defineProperty(globalThis, 'fetch', { value: fetcher, configurable: true, writable: true });
  Object.defineProperty(globalThis, 'localStorage', { value: localStorage, configurable: true, writable: true });
  const P = { weekday: iso => new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', { weekday: 'long' }) };
  const make = new Function('document', 'localStorage', 'SpotDate', 'outingPushState', 'DATA', 'route', 'link', 'P', 'fetch', 'AbortSignal', 'countAction', 'window',
    `${MOUNT}\nreturn mountClear;`);
  return { slot, msg, sent, counted, store, mount: (s, route = { id: s.id }) => make(document, localStorage, SpotDate, async () => state === 'on' ? { state, sub } : { state },
    { push }, route, r => r.view === 'saved' ? 'saved/' : '', P, fetcher, { timeout: () => undefined }, e => counted.push(e), win)(s) };
}

test('a raised place with a low day ahead offers alerts for that day, in the earlier app\'s words', async () => {
  setToday(DAYS[0]);
  const s = spot('a', ['very high', 'high', 'moderate', 'low', 'low']), st = stage();
  await st.mount(s);
  assert.equal(st.slot.html, clearAlert({ state: 'on', kind: 'date', date: DAYS[3], on: false, saved: 'saved/#alerts' }), 'lists.js draws it, as on the earlier app');
  assert.match(text(st.slot.html), /^Alert me if Saturday turns high risk Forecast low risk on Saturday\. A message if it rises to high or very high risk, and if it comes back down\.$/);
  assert.equal(st.sent.length, 0, 'nothing is sent until the button is pressed');
  await st.slot.buttons[0].press();
  assert.deepEqual(st.sent, [{ url: 'https://push.example/', dates: [{ spot: 'a', date: DAYS[3] }] }], 'the date alert, the same list and request as the outing');
  assert.equal(st.msg.textContent, 'Alerts are on for Saturday.');
  assert.deepEqual(st.counted, ['dayalert'], 'counted once the alert service took it (preview/app.js, countAction)');
  assert.match(text(st.slot.html), /^Alerts are on for Saturday 14 November here/);
  assert.deepEqual(JSON.parse(st.store.get(SD.DATES_KEY)).dates, [{ spot: 'a', date: DAYS[3] }], 'kept under the earlier app\'s key');
});

test('where "Watch this swim" is loaded, no second way to ask about a day; one already on can still be stopped', async () => {
  setToday(DAYS[0]);
  const s = spot('a', ['very high', 'high', 'moderate', 'low', 'low']), none = stage({ win: { PVReturn: {} } });
  await none.mount(s); assert.equal(none.slot.html, '');
  const store = new Map([[SD.DATES_KEY, JSON.stringify({ endpoint: 'https://push.example/e/1', dates: [{ spot: 'a', date: DAYS[3] }] })]]), on = stage({ store, win: { PVReturn: {} } });
  await on.mount(s); assert.match(text(on.slot.html), /^Alerts are on for Saturday 14 November here/); assert.equal(on.slot.buttons[0].dataset.clear, 'stop');
});

test('alerts off in this browser: one line to the Saved page\'s Alerts, and nothing to press', async () => {
  setToday(DAYS[0]);
  const st = stage({ state: 'off' });
  await st.mount(spot('a', ['high', 'high', 'low', 'low', 'low']));
  assert.equal(text(st.slot.html), "To hear if Friday's forecast here changes, first turn on alerts in this browser, from the Saved page. Go to alerts");
  assert.match(st.slot.html, /<a href="saved\/#alerts" id="clear-to-alerts">/);
  assert.equal(st.slot.buttons.length, 0);
  assert.match(JS, /route\.view === 'saved' && location\.hash === '#alerts'\) \{ const h = document\.getElementById\('alerts-h'\);/, 'Saved opens at its Alerts');
});

test('nothing where it does not apply: a place at low risk, a point on the map, no low day ahead, or notifications not to be had', async () => {
  setToday(DAYS[0]);
  for (const [s, state, why] of [[spot('a', ['low', 'low', 'low', 'low', 'low']), 'on', 'low risk'],
    [spot('b', ['high', 'high', 'high', 'high', 'high']), 'on', 'no low day in the five'],
    [spot('c', ['high', 'low', 'low', 'low', 'low'], { unlisted: true }), 'on', 'a point tapped on the map'],
    [spot('d', ['high', 'low', 'low', 'low', 'low']), 'ios', 'an iPhone outside the Home Screen app'],
    [spot('e', ['high', 'low', 'low', 'low', 'low']), 'blocked', 'blocked']]) {
    const st = stage({ state }); await st.mount(s);
    assert.equal(st.slot.html, '', why);
  }
  const st = stage({ push: null }); await st.mount(spot('f', ['high', 'low', 'low', 'low', 'low']));
  assert.equal(st.slot.html, '', 'no alert service in this build');
});

test('back to low risk, once the build turns it on: one button, the spot\'s id alone sent, and forgotten when seen low', async () => {
  setToday(DAYS[0]);
  const push = { url: 'https://push.example/', dates: true, clears: true }, st = stage({ push });
  await st.mount(spot('a', ['high', 'high', 'high', 'high', 'high']));
  assert.match(text(st.slot.html), /^Tell me when it is back to low risk One message, the first time this spot's forecast level is low risk again\. The forecast's level, not a test of the water\.$/);
  await st.slot.buttons[0].press();
  assert.deepEqual(st.sent.map(x => x.body.clears), [['a']]);
  assert.equal(st.msg.textContent, 'You will be told when this spot is back to low risk.');
  assert.deepEqual(st.counted, ['lowalert']);
  assert.deepEqual(JSON.parse(st.store.get(CLEARS_KEY)).clears.map(c => c.spot), ['a']);
  // Seen at low risk later: the Worker has answered it, so this browser forgets it, as the earlier app does.
  const again = stage({ push, store: st.store }); await again.mount(spot('a', ['low', 'low', 'low', 'low', 'low']));
  assert.deepEqual(JSON.parse(st.store.get(CLEARS_KEY)).clears, []);
});

test('the place page asks under the answer, over "Plan a swim here", and only on a listed place', () => {
  assert.match(JS, /\$\{answerHtml\(s, day\)\}\$\{s\.unlisted \? '' : '<div class="clear-line" id="clear-line"><\/div><p class="meta clear-msg" id="clear-msg" role="status"><\/p><div class="clear-line suit-line" id="suit-line"><\/div><p class="meta clear-msg" id="suit-msg" role="status"><\/p>'\}\$\{canPlanHere\(s\)/);
  assert.match(JS, /mountSwimmers\(s\); mountClear\(s\);/);
  // The earlier app now uses the same rules from lists.js, not a copy of its own.
  assert.doesNotMatch(LIVE, /^function clearAlert|^function clearDay|^const CLEARS_KEY/m);
  assert.match(LIVE, /clearAlert\(\{ state: st\.state, kind, date, on: isOn\(\), saved: savedPath\(\) \}\)/);
});

test('the email sign-up says and sends what the earlier app does, word for word', () => {
  const sentences = ["Signing up sends your email address and the list of your saved spots, and nothing else about you, to SwimSignal\\'s alert service. It emails you a link to confirm, and sends nothing else until you do. ",
    'The emails go out through an email delivery service that acts only for SwimSignal, and carry no tracking. Every email has a link to unsubscribe, which deletes your address at once. ',
    "The alerts cover the spots saved now; to change them, sign up again. An alert can be late or not come at all, so no alert does not mean the water is clean. <a href=\"privacy.html#email-alerts\">Privacy notice</a>.",
    'Email me alerts', 'Check your inbox at ${email}: open the link in the email and press Confirm. Nothing more is sent until you do.',
    'Too many sign-ups from this connection. Try again in an hour.', 'Could not reach the alert service. Check your connection and try again.', 'Enter your email address.'];
  for (const said of sentences) {
    assert.ok(JS.includes(said), `the redesign lost: ${said}`); assert.ok(LIVE.includes(said), `the earlier app no longer says: ${said}`);
  }
  assert.ok(JS.includes("push ? 'Or by email' : 'Your email address'") && LIVE.includes("DATA.push ? 'Or by email' : 'Your email address'"));
  assert.ok(JS.includes("email ? 'notifications' : 'alerts'} work only in the Home Screen app") && LIVE.includes("DATA.email ? 'notifications' : 'alerts'} work only in the Home Screen app"));
  // The same request: the address, the saved places' ids and the bots' field, nothing kept in this browser.
  assert.match(JS, /fetch\(DATA\.email\.url \+ 'email\/subscribe', \{ method: 'POST'[^}]*\},\s*body: JSON\.stringify\(\{ email, spots: knownSaved\(\), website: f\.elements\.website\.value \}\) \}\)/);
  assert.match(LIVE, /body: JSON\.stringify\(\{ email, spots, website: f\.elements\.website\.value \}\)/);
  assert.match(JS, /<input class="hp" type="text" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">/);
  assert.doesNotMatch(JS.slice(JS.indexOf('async function emailSignUp'), JS.indexOf('async function emailSignUp') + 1500), /localStorage/);
  // Off unless the build turns it on: no form, no words about email.
  assert.match(JS, /const push = DATA\.push, email = DATA\.email; if \(!push && !email\) return '';/);
  assert.match(JS, /\$\{email \? emailAlertsHtml\(!!push\) : ''\}/);
});
