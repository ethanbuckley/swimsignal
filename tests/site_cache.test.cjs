// The offline copy's rules (src/dipcast/site/sw.js), run in Node with a stand-in cache and network.
// pytest runs this file (test_site_pages.py); on its own: node --test tests/site_cache.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const vm = require('node:vm');

const SCOPE = 'https://example.org/dipcast/';
const FORECAST = SCOPE + 'data/spots.json';

function worker(fetch, stored = {}) {
  const entries = new Map(Object.entries(stored));
  const handlers = {}, notifications = [], opened = [], added = [];
  const cache = {
    match: async key => entries.get(key)?.clone(),
    put: async (key, res) => { entries.set(key, res); },
    add: async req => { added.push(req); },
  };
  // A worker resolves a relative address against its own; Node's Request needs it absolute.
  class ScopedRequest extends Request { constructor(u, init) { super(typeof u === 'string' ? new URL(u, SCOPE).href : u, init); } }
  const context = vm.createContext({
    fetch, URL, Response, Request: ScopedRequest,
    caches: { open: async name => { opened.push(name); return cache; } },
    self: { registration: { scope: SCOPE, showNotification: async (title, options) => notifications.push({ title, ...options }) }, location: new URL(SCOPE),
            skipWaiting: async () => {}, addEventListener(type, handler) { handlers[type] = handler; } },
    setTimeout() {},   // every case here settles through the network, so the 4 s race never fires
  });
  vm.runInContext(readFileSync(join(__dirname, '../src/dipcast/site/sw.js'), 'utf8'), context);
  return { context, entries, notifications, handlers, opened, added, push: async data => { let pending; handlers.push({ data: { json: () => data }, waitUntil(p) { pending = p; } }); await pending; } };
}

test('a reload asks the server, past the browser cache, and replaces the stored forecast', async () => {
  let asked;
  const { context, entries } = worker(async (_req, init) => { asked = init && init.cache; return new Response('{"generated_at":"new"}'); },
    { [FORECAST]: new Response('{"generated_at":"old"}') });
  const res = await context.networkFirst(new Request(FORECAST));
  assert.equal(asked, 'no-cache');
  assert.equal((await res.json()).generated_at, 'new');
  assert.equal((await entries.get(FORECAST).json()).generated_at, 'new');
});

test('a spot\'s own file brings its traced river into the store; a missing trace is no error', async () => {
  const spot = SCOPE + 'data/spot/avon-warleigh-weir.json', trace = SCOPE + 'data/spot/avon-warleigh-weir-trace.json';
  const asked = [];
  const { context, entries } = worker(async (req) => { const u = typeof req === 'string' ? req : req.url; asked.push(u);
    return u.endsWith('-trace.json') ? new Response('{"lines":[]}') : new Response('{"id":"avon-warleigh-weir"}'); });
  await context.networkFirst(new Request(spot + '?v=1'));
  await new Promise(r => setImmediate(r));
  assert.ok(entries.has(spot + '?v=1') && entries.has(trace), [...entries.keys()].join(' '));
  // The trace itself, asked for by the map, brings nothing more.
  asked.length = 0;
  await context.networkFirst(new Request(trace));
  await new Promise(r => setImmediate(r));
  assert.deepEqual(asked, [trace]);
  // An isolated lake has no trace: the spot's file is stored all the same.
  const lake = SCOPE + 'data/spot/tarn.json';
  const w = worker(async (req) => (typeof req === 'string' ? req : req.url).endsWith('-trace.json') ? new Response('', { status: 404 }) : new Response('{}'));
  await w.context.networkFirst(new Request(lake));
  await new Promise(r => setImmediate(r));
  assert.deepEqual([...w.entries.keys()], [lake]);
});

test('without a connection the stored forecast answers, unchanged', async () => {
  const { context } = worker(async () => { throw new Error('offline'); }, { [FORECAST]: new Response('{"generated_at":"stored"}') });
  assert.equal((await (await context.networkFirst(new Request(FORECAST))).json()).generated_at, 'stored');
});

test('a spot page never opened before is the home page, with a <base> at the scope first', async () => {
  const { context } = worker(async () => { throw new Error('offline'); },
    { [SCOPE]: new Response('<html><head><base href="./"></head><body>App</body></html>') });
  const res = await context.networkFirst({ url: SCOPE + 'spot/ilkley/?source=shared', mode: 'navigate' });
  const html = await res.text();
  assert.equal(res.headers.get('Content-Type'), 'text/html; charset=utf-8');
  assert.ok(html.indexOf(`<base href="${SCOPE}">`) < html.indexOf('<base href="./">'));
});

test('a first visit without a connection fails rather than invent a forecast', async () => {
  const { context } = worker(async () => { throw new Error('offline'); });
  await assert.rejects(context.networkFirst(new Request(FORECAST)), /offline/);
});


test('an expired delivered push displays a check-latest notice, not the old risk', async () => {
  const w = worker(async () => {});
  await w.push({ title: 'Very high today', body: 'Old pollution claim', expires_at: new Date(Date.now() - 1000).toISOString(), url: SCOPE + 'spot/a/' });
  assert.equal(w.notifications[0].title, 'SwimSignal forecast update');
  assert.match(w.notifications[0].body, /expired/);
  assert.equal(w.notifications[0].data.url, SCOPE + 'spot/a/');
  assert.ok(!w.notifications[0].body.includes('Old pollution'));
});

test('a fresh push includes its UK forecast issue time', async () => {
  const w = worker(async () => {});
  await w.push({ title: 'Spot A', body: 'High today', issued_at: '2026-09-30T08:00:00Z', expires_at: new Date(Date.now() + 60000).toISOString() });
  assert.equal(w.notifications[0].title, 'Spot A');
  assert.match(w.notifications[0].body, /High today.*30 Sept.*09:00.*UK time/);
});

test('an invalid explicit expiry cannot show a current pollution claim', async () => {
  const w = worker(async () => {});
  await w.push({ title: 'High today', expires_at: 'not a date' });
  assert.equal(w.notifications[0].title, 'SwimSignal forecast update');
});

test('a legacy notification still works and a null payload cannot crash the handler', async () => {
  const w = worker(async () => {});
  await w.push({ title: 'Legacy', body: 'Message' });
  await w.push(null);
  assert.equal(w.notifications[0].title, 'Legacy');
  assert.equal(w.notifications[1].title, 'SwimSignal');
});

// A fetch event as the browser sends it: what the worker answered, or undefined if it left the
// request to the browser.
function fetchEvent(w, url, mode = 'cors') {
  let answer;
  w.handlers.fetch({ request: { url, method: 'GET', mode }, respondWith(p) { answer = p; } });
  return answer;
}

test('nothing from another site is handled: the map library is this site\'s own', () => {
  const w = worker(async () => new Response('x'));
  assert.equal(fetchEvent(w, 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js'), undefined);
  assert.equal(fetchEvent(w, 'https://tile.openstreetmap.org/7/63/41.png'), undefined);
  assert.equal(fetchEvent(w, SCOPE + 'data/overflows.geojson'), undefined);
  assert.equal(fetchEvent(w, SCOPE + 'data/overflows/505-327.json'), undefined);   // the map's tiles of it
  assert.equal(fetchEvent(w, SCOPE + 'data/overflows/index.json'), undefined);
});

test('the Atom feeds are never stored: they are for feed readers, not the app', () => {
  const w = worker(async () => new Response('x'));
  for (const f of ['feed.xml', 'feed/yorkshire.xml', 'spot/warleigh-weir/feed.xml']) assert.equal(fetchEvent(w, SCOPE + f), undefined, f);
});

test('the map library is the stored copy first, as the fonts are; the site\'s own scripts the network first', async () => {
  const lib = SCOPE + 'vendor/leaflet/leaflet.js', levels = SCOPE + 'levels.js?v=dev';
  const w = worker(async () => new Response('from the network'), { [lib]: new Response('stored'), [levels]: new Response('stored') });
  assert.equal(await (await fetchEvent(w, lib)).text(), 'stored');
  assert.equal(await (await fetchEvent(w, levels)).text(), 'from the network');
});

test('the cache is named by the build and filled from the server, with the scripts at the build\'s stamp', async () => {
  const w = worker(async () => new Response('x'));
  let done;
  w.handlers.install({ waitUntil(p) { done = p; } });
  await done;
  assert.deepEqual(w.opened, ['dipcast-dev']);   // the build writes its stamp over 'dev'
  const urls = w.added.map(r => r.url);
  assert.ok(urls.includes(SCOPE + 'levels.js?v=dev') && urls.includes(SCOPE + 'experience.js?v=dev'), urls.join(' '));
  assert.ok(urls.includes(SCOPE + 'vendor/leaflet/leaflet.js') && urls.includes(SCOPE + 'vendor/leaflet/leaflet.css'), urls.join(' '));
  assert.ok(urls.every(u => u.startsWith(SCOPE)), urls.join(' '));
  assert.ok(w.added.every(r => r.cache === 'no-cache'));
});

// The redesign preview (preview/, docs/DESIGN.md): a second set of pages beside the app, kept as each is opened.
test('a preview page opened with a connection is kept, and answers without one', async () => {
  const page = SCOPE + 'preview/spot/ilkley/';
  let online = true;
  const w = worker(async () => { if (!online) throw new Error('offline'); return new Response('<html><head></head><body>Ilkley, built</body></html>'); });
  await w.context.networkFirst({ url: page + '?day=2026-11-28', mode: 'navigate' });
  assert.ok(w.entries.has(page), 'stored under its address without the day');
  online = false;
  assert.match(await (await w.context.networkFirst({ url: page + '?day=2026-11-29', mode: 'navigate' })).text(), /Ilkley, built/);
  // Its scripts and its two files are the network first, as the site's own are.
  for (const f of ['preview/app.js', 'preview/model.js', 'preview/preview.css', 'preview/hero-photos.json', 'preview/map.json']) {
    const v = worker(async () => new Response('from the network'), { [SCOPE + f]: new Response('stored') });
    assert.equal(await (await fetchEvent(v, SCOPE + f)).text(), 'from the network', f);
  }
});

test("a preview page never opened before is the preview's opening, with a <base> at preview/, never the app's home page", async () => {
  const opening = SCOPE + 'preview/';
  const { context } = worker(async () => { throw new Error('offline'); },
    { [SCOPE]: new Response('<html><head></head><body>App</body></html>'), [opening]: new Response('<html><head></head><body>Where do you swim?</body></html>') });
  const res = await context.networkFirst({ url: opening + 'spot/wastwater/?day=2026-11-28', mode: 'navigate' });
  const html = await res.text();
  assert.match(html, /Where do you swim\?/); assert.doesNotMatch(html, /App/);
  assert.ok(html.includes(`<head>\n<base href="${opening}">`), html);
  // A live spot page still gets the app's home page, at the scope.
  const live = await (await context.networkFirst({ url: SCOPE + 'spot/wastwater/', mode: 'navigate' })).text();
  assert.match(live, /App/); assert.ok(live.includes(`<base href="${SCOPE}">`));
});

test("with nothing of the preview stored, a preview page waits for the network: the app's home page does not stand in", async () => {
  const { context } = worker(async () => { throw new Error('offline'); }, { [SCOPE]: new Response('<html><head></head><body>App</body></html>') });
  await assert.rejects(context.networkFirst({ url: SCOPE + 'preview/spot/wastwater/', mode: 'navigate' }), /offline/);
  await assert.rejects(context.networkFirst({ url: SCOPE + 'preview/', mode: 'navigate' }), /offline/);
});

test('the preview is not among the files every visitor stores at install', () => {
  const sw = readFileSync(join(__dirname, '../src/dipcast/site/sw.js'), 'utf8');
  assert.doesNotMatch(sw.split('const SHELL')[1].split('];')[0], /preview\//);
});

test('with no connection, a page the home page cannot draw says it is not saved; a spot\'s page still gets the home page', async () => {
  const offline = async () => { throw new TypeError('offline'); };
  const { context } = worker(offline, { [SCOPE]: new Response('<head></head><p>home</p>') });
  const nav = path => context.networkFirst({ url: SCOPE + path, mode: 'navigate', method: 'GET' });
  for (const path of ['', '?view=map', 'saved/', 'plan/', 'spot/wharfe-burnsall/?day=2026-12-31']) {
    assert.match(await (await nav(path)).text(), /<p>home<\/p>/, path || 'home');
  }
  for (const path of ['beaches/', 'discover/', 'about.html', 'water/swim-bude-sea-pool/', 'river/river-foss/']) {
    const res = await nav(path), body = await res.text();
    assert.equal(res.status, 503, path);
    assert.match(body, /This page is not saved on this device/, path);
    assert.doesNotMatch(body, /<p>home<\/p>/, path);
  }
});

test('a page of its own that is stored still opens from the store with no connection', async () => {
  const { context } = worker(async () => { throw new TypeError('offline'); }, { [SCOPE + 'about.html']: new Response('<p>about</p>') });
  const res = await context.networkFirst({ url: SCOPE + 'about.html', mode: 'navigate', method: 'GET' });
  assert.match(await res.text(), /<p>about<\/p>/);
});
