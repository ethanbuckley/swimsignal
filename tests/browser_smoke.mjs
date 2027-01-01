// The app's pages in a real browser, with a small fixed forecast (tests/fixtures/smoke/data): any uncaught script
// error fails. The Node tests load each script on its own and never ran a page as a browser does, so on 5 Nov 2026
// the organisers' page drew nothing for any spot with overflows (levels.js's WEIGHT_SAID missing from its browser
// list of names) while every test passed. This would have failed then.
//
//   node tests/browser_smoke.mjs            (Chrome from CHROME_PATH, or the usual install paths)
//
// The pages are the source ones in src/dipcast/site, not a build: they run as they are. The clock is fixed two hours
// after the fixture's forecast, so its five days are current whatever day this runs. Nothing leaves the machine:
// every request to another host is refused, so a map tile or the analytics beacon is a refused request, not a failure.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SITE = path.join(ROOT, 'src/dipcast/site'), DATA = path.join(ROOT, 'tests/fixtures/smoke/data');
// The bathing waters outside the forecast (water/index.json, water_pages.index), which a build writes: a few real rows.
const WATER = path.join(ROOT, 'tests/fixtures/smoke/water');
const lite = JSON.parse(fs.readFileSync(path.join(DATA, 'spots-lite.json'), 'utf8'));
const NOW = Date.parse(lite.generated_at) + 2 * 3600e3, DAY = new Date(NOW).toISOString().slice(0, 10);
const IDS = lite.spots.map(s => s.id);
// Henley under official advice against bathing, for the plan-advice case (19 Dec 2026).
// The next look's Plan with Henley under official advice against bathing, planned for the second day (19 Dec 2026):
// the fixture's forecast as served, with only that advice added.
const DAY2 = new Date(Date.parse(DAY + 'T12:00:00Z') + 86400e3).toISOString().slice(0, 10);
const ADVISED = JSON.stringify({ ...lite, spots: lite.spots.map(s => s.id !== 'thames-henley' ? s : { ...s, official: [{ line: 'Advice against bathing: pollution risk',
  publisher: 'Environment Agency', state: 'checked', checked: DAY, since: DAY, restricts: true, link: '' }] }) });

// The pages, with what each must show once drawn (a selector), so a page that drew nothing fails too.
const PAGES = [
  ['index.html', '#spots li, #spots .area'],
  ...IDS.map(id => [`index.html?spot=${id}`, '#result h1']),
  [`organisers.html#spot=${IDS[0]}&date=${DAY}`, '#event h2, #event h3'],
  // The organiser board (21 Dec 2026): a name declared twice in sites.js stopped organisers.html drawing, and no Node test loads the page.
  [`sites.html#spots=${IDS.slice(0, 2).join(',')}&name=Smoke`, '.bd-c, .bd-all'],
  [`embed.html?spot=${IDS[0]}`, 'h1.name'],
  [`record.html#spot=${IDS[0]}&day=${DAY}`, '#record h2, #record table, #record p'],
  // Plan a swim from a town, given by its place, so no place list is needed.
  [`plan/#day=${DAY}&from=Reading&at=51.45%2C-0.97&within=50`, '#dp, #plan-sum b'],
  ['saved/', '.view-saved .empty-saved', 'empty'],
  ['saved/', '#scards .places li', 'saved'],
  // Notifications blocked for the site: the Alerts tile says where to allow them, with no button that cannot work,
  // and gives the button back once they are allowed and the page is in view again.
  ['saved/', '#scards .places li', 'blocked'],
  // The browser's question closed without a choice (requestPermission gives 'default'): what happened and how to be
  // asked again, then, closed again, where to allow them (8 Nov 2026: "Could not change alerts: ...not allowed").
  ['saved/', '#scards .places li', 'dismissed'],
  // An iPhone outside the Home Screen app (no PushManager): the Alerts tile says what to do once; the cards say nothing.
  ['saved/', '#scards .places li', 'iphone'],
  // A saved spot's page says where its alerts are, and "Go to alerts" opens the Saved page at the Alerts tile.
  [`index.html?spot=${IDS[0]}`, '#save-hint', 'spot-alerts'],
  // A town typed in the search: the spots near it, under the spots named for it (fixture places.json; no rivers file).
  ['index.html', '#q', 'search'],
  // One spot saved, first look (outside audit, 17 Nov 2026): the place leads, with no "nothing to compare yet" tile and
  // no line sending to the page its name already links to.
  ['saved/', '#scards .places li', 'one'],
  // The swim journal's form, opened and cancelled: focus and the screen go back to the control that opened it. On a
  // phone that is "Log a swim here" over the five days (Henley is low in the fixture), about 6,000 px over the form.
  ['index.html?spot=thames-henley', '#result h1', 'log-cancel'],
  // The redesign's swim journal (14 Dec 2026): a swim logged on a place's page keeps what the page showed (the level
  // with "risk", the forecast's issue time, the water as the tile shows it), shows on Saved by the place's link to the
  // journal, comes out as a spreadsheet, and is deleted. Every request the page makes meanwhile is recorded: none may
  // be anything but a GET, and none may carry the swim.
  ['preview/?spot=thames-henley', '#swam', 'journal'],
  // Save pressed on a built page while the forecast is still loading (21 Dec 2026): the press was lost without a word.
  ['preview/?spot=thames-henley', '[data-do="keep"]', 'early-save'],
  ['preview/', '#q', 'early-type'],
  ['preview/', '[data-do="locate"]', 'early-press'],
  // The redesign's Plan a swim, typed into a letter at a time (17 Dec 2026): the field keeps its width and the towns
  // that match are listed under it, never beside it (they had taken a column of the form's grid from 620 px, so the
  // field went from 630 to 133 px wide as a name was typed); a town picked draws the plan from it.
  ['preview/?ui=current&view=plan', '#from', 'plan-typing'],
  // From a seaside town with "Beaches and sea": the beaches nearest first, with the RNLI's lifeguards, and no level.
  [`preview/?view=plan#day=${DAY}&from=Bude&at=50.83%2C-4.55&within=20&kind=sea`, '#results .sea li', 'plan-sea'],
  // An outing whose spot is not in its plan (a plan for beaches, the spot a river): its box still shows the spot.
  [`preview/?view=plan#day=${DAY}&from=Bude&at=50.83%2C-4.55&within=20&kind=sea&spot=thames-henley&act=paddle`, '#outing', 'outing-chosen'],
  // Henley under official advice (19 Dec 2026, Ullswater was offered as plan B under advice against bathing): it is
  // never the best bet, plan B or "Also within reach", and is listed apart with its advice.
  [`preview/?ui=current&view=plan#day=${DAY}&from=Reading&at=51.45%2C-0.97&within=0`, '#answer', 'plan-advice'],
  // The next look (?ui=next, 19 Dec 2026): its four pages draw, Saved both empty and with two places. ?ui=next is kept
  // in localStorage; every preview page above has a case, which clears it first, so they still run the current look.
  ['preview/', '#q'],
  [`preview/?view=plan#day=${DAY}&from=Reading&at=51.45%2C-0.97&within=50`, '#from'],
  ['preview/?view=map', '#mq'],
  ['preview/?view=saved', '.nx-empty', 'nx-empty'],
  ['preview/?view=saved', '.nx-scard', 'nx-saved'],
  // Ethan's review of #1051: a place under advice against bathing is never suggested (it was plan B with a green
  // "Low risk" and no warning), and the day planned goes with you to the map (it went back to today).
  [`preview/?view=plan#day=${DAY2}&from=Reading&at=51.45%2C-0.97&within=0`, '.nx-answer', 'nx-advice'],
];

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.webp': 'image/webp', '.woff2': 'font/woff2', '.webmanifest': 'application/manifest+json' };
const server = http.createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, 'http://x').pathname).replace(/^\/+/, '') || 'index.html';
  // The app's own views, which a build writes as copies of the page with a <base> at the site's root: here the view is
  // the page itself, and what it asks for below the view's folder is the site's.
  if (/^(plan|saved)\/?$/.test(p)) p = 'index.html'; else p = p.replace(/^(plan|saved)\//, '');
  if (p.endsWith('/')) p += 'index.html';   // preview/: the redesign's page, which reads the site's files through its <base>
  const file = p.startsWith('data/') ? path.join(DATA, p.slice(5)) : p === 'water/index.json' ? path.join(WATER, 'index.json') : path.join(SITE, p);
  if (!file.startsWith(SITE) && !file.startsWith(DATA) && !file.startsWith(WATER)) { res.writeHead(403).end(); return; }
  fs.readFile(file, (err, body) => {
    if (err) { res.writeHead(404).end(); return; }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] || 'application/octet-stream' }).end(body);
  });
});
await new Promise(r => server.listen(0, '127.0.0.1', r));
const BASE = `http://127.0.0.1:${server.address().port}/`;

const CHROMES = [process.env.CHROME_PATH, '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'].filter(Boolean);
const exe = CHROMES.find(p => fs.existsSync(p));
if (!exe) { console.error('No Chrome found: set CHROME_PATH.'); process.exit(2); }
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'smoke-'));
const chrome = spawn(exe, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', '--no-default-browser-check',
  '--disable-gpu', '--no-sandbox'], { stdio: ['ignore', 'ignore', 'pipe'] });
const wsUrl = await new Promise((ok, no) => { let buf = '';
  chrome.stderr.on('data', d => { buf += d; const m = buf.match(/DevTools listening on (ws:\/\/\S+)/); if (m) ok(m[1]); });
  setTimeout(() => no(new Error('Chrome did not start')), 20000); });
const browser = new WebSocket(wsUrl);
await new Promise(r => browser.onopen = r);
let id = 0; const pending = new Map(), handlers = new Set();
browser.onmessage = ev => { const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } else handlers.forEach(f => f(m)); };
const send = (method, params = {}, sessionId) => new Promise(r => { const i = ++id; pending.set(i, r);
  browser.send(JSON.stringify({ id: i, method, params, ...(sessionId ? { sessionId } : {}) })); });
const sleep = ms => new Promise(r => setTimeout(r, ms));

// Henley's page and Home as the build writes them (scripts/prerender_preview.js), for early-save, early-type and early-press.
const built = fs.mkdtempSync(path.join(os.tmpdir(), 'smoke-built-'));
fs.cpSync(DATA, path.join(built, 'data'), { recursive: true });
const PRE = createRequire(import.meta.url)('../scripts/prerender_preview.js').prerender(built);
const asBuilt = html => fs.readFileSync(path.join(SITE, 'preview/index.html'), 'utf8').replace(/<div id="app">[\s\S]*?<\/main><\/div>/, () => `<div id="app" data-built>${html}</div>`);
const HENLEY_BUILT = asBuilt(PRE.spots['thames-henley']), HOME_BUILT = asBuilt(PRE.home);
fs.rmSync(built, { recursive: true, force: true });
if (![HENLEY_BUILT, HOME_BUILT].every(h => h.includes('data-built') && !h.includes('undefined</div>'))) throw new Error('early-save: the built page was not made');
const EARLY = { 'early-save': HENLEY_BUILT, 'early-type': HOME_BUILT, 'early-press': HOME_BUILT };

const failures = [];
for (const [w, h, mobile] of [[375, 812, true], [1440, 900, false]]) {
  for (const [page, drawn, saved] of PAGES) {
    const { result: { targetId } } = await send('Target.createTarget', { url: 'about:blank' });
    const { result: { sessionId: s } } = await send('Target.attachToTarget', { targetId, flatten: true });
    const errors = [], requests = []; let held = '';
    const on = m => {
      if (m.sessionId !== s) return;
      if (m.method === 'Runtime.exceptionThrown') { const d = m.params.exceptionDetails;
        errors.push(((d.exception && d.exception.description) || d.text || '').split('\n').slice(0, 3).join(' | ')); }
      if (m.method === 'Fetch.requestPaused') { const u = new URL(m.params.request.url);
        if (saved === 'plan-advice' && u.pathname.endsWith('/data/spots-lite.json')) { send('Fetch.fulfillRequest', { requestId: m.params.requestId, responseCode: 200,
          responseHeaders: [{ name: 'Content-Type', value: 'application/json' }], body: Buffer.from(ADVISED).toString('base64') }, s); return; }
        if (EARLY[saved] && u.pathname === '/preview/') { send('Fetch.fulfillRequest', { requestId: m.params.requestId, responseCode: 200,
          responseHeaders: [{ name: 'Content-Type', value: 'text/html' }], body: Buffer.from(EARLY[saved]).toString('base64') }, s); return; }
        if (EARLY[saved] && !held && u.pathname.endsWith('/data/spots-lite.json')) { held = m.params.requestId; return; }   // let go once the page is used
        requests.push({ url: m.params.request.url, method: m.params.request.method, body: m.params.request.postData || '' });
        if (saved === 'nx-advice' && u.pathname.endsWith('/data/spots-lite.json')) { send('Fetch.fulfillRequest', { requestId: m.params.requestId, responseCode: 200,
          responseHeaders: [{ name: 'Content-Type', value: 'application/json' }], body: Buffer.from(ADVISED).toString('base64') }, s); return; }
        send(u.origin + '/' === BASE ? 'Fetch.continueRequest' : 'Fetch.failRequest',
          u.origin + '/' === BASE ? { requestId: m.params.requestId } : { requestId: m.params.requestId, errorReason: 'BlockedByClient' }, s); }
    };
    handlers.add(on);
    await send('Runtime.enable', {}, s); await send('Page.enable', {}, s);
    await send('Fetch.enable', { patterns: [{ urlPattern: '*' }] }, s);
    await send('Network.enable', {}, s); await send('Network.setBypassServiceWorker', { bypass: true }, s);
    await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile }, s);
    // Each page starts with no choice of look kept: a "?ui=current" in its address keeps it, for that page only.
    await send('Page.addScriptToEvaluateOnNewDocument', { source: `try { localStorage.removeItem('dipcast.ui'); } catch (e) {}` }, s);
    await send('Page.addScriptToEvaluateOnNewDocument', { source: `(() => { const T = ${NOW}, D = Date;
      class F extends D { constructor(...a) { super(...(a.length ? a : [T + (performance.now() | 0)])); } static now() { return T + (performance.now() | 0); } }
      globalThis.Date = F; })();` }, s);
    // The Saved route needs a fresh browser state, then two saved spots for the comparison to exist.
    // In a try: it runs in every frame, and a spot page's sandboxed frames may not read storage.
    if (saved) await send('Page.addScriptToEvaluateOnNewDocument', { source: `try { localStorage.clear(); ${['saved', 'blocked', 'dismissed', 'iphone', 'nx-saved'].includes(saved) ? `localStorage.setItem('dipcast.saved', ${JSON.stringify(JSON.stringify(IDS.slice(0, 2)))});` : ''}${['spot-alerts', 'one'].includes(saved) ? `localStorage.setItem('dipcast.saved', ${JSON.stringify(JSON.stringify(IDS.slice(0, 1)))});` : ''} } catch (e) { /* a frame without storage */ }` }, s);
    const notify = setting => send('Browser.setPermission', { permission: { name: 'notifications' }, setting, origin: BASE.slice(0, -1) });
    if (saved === 'blocked') await notify('denied');
    if (saved === 'dismissed') { await notify('prompt');
      await send('Page.addScriptToEvaluateOnNewDocument', { source: `if (self.Notification) Notification.requestPermission = () => Promise.resolve('default');` }, s); }
    if (saved === 'iphone') {
      await send('Emulation.setUserAgentOverride', { userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1' }, s);
      await send('Page.addScriptToEvaluateOnNewDocument', { source: `delete self.PushManager;` }, s); }
    await send('Page.navigate', { url: BASE + page }, s);
    let shown = false;
    for (let t = 0; t < 40 && !shown; t++) { await sleep(250);
      const r = await send('Runtime.evaluate', { expression: `!!document.querySelector(${JSON.stringify(drawn)})`, returnByValue: true }, s);
      shown = !!(r.result && r.result.result && r.result.result.value); }
    // A spot: open each day and close it again, as a reader would, and every fold.
    if (shown && page.includes('?spot=') && saved !== 'journal') {
      await send('Runtime.evaluate', { awaitPromise: true, expression: `(async () => {
        for (const b of [...document.querySelectorAll('button.drow')]) { b.click(); await new Promise(r => setTimeout(r, 120)); }
        const c = document.getElementById('day-close'); if (c) c.click();
        for (const d of document.querySelectorAll('main details')) { d.open = true; d.dispatchEvent(new Event('toggle')); }
        await new Promise(r => setTimeout(r, 600)); })()` }, s);
    }
    // Opened and brought to the top of the screen, the comparison's first two days are in view: on a phone above the tab
    // bar, its selects folded (6 Nov 2026: the selects, the status line and the note had put today's row against the bar,
    // 663 to 748 px here, and the next day under it); on a desktop with its selects shown and no line over them, and no
    // column out of sight.
    if (shown && saved === 'saved') {
      const r = await send('Runtime.evaluate', { awaitPromise: true, returnByValue: true, expression: `(async () => {
        const d = document.querySelector('#compare'); if (!d) return 'no comparison';
        d.open = true; d.dispatchEvent(new Event('toggle')); await new Promise(r => setTimeout(r, 300));
        if (!document.querySelector('#compare-result table')) return 'Saved comparison did not draw a table';
        d.scrollIntoView({ block: 'start' }); await new Promise(r => setTimeout(r, 200));
        const row = d.querySelectorAll('.compare-scroll tbody tr:not(.lab)')[1].getBoundingClientRect(), pick = d.querySelector('.compare-pick');
        const nav = document.querySelector('.bottom-nav'), floor = nav && getComputedStyle(nav).display !== 'none' ? nav.getBoundingClientRect().top : innerHeight;
        const sc = d.querySelector('.compare-scroll'), note = d.querySelector('.compare-note');
        if (!note || !/^Issued .+ A lower forecast level does not mean safe water/.test(note.textContent)) return 'the issue time and caveat are not above the table';
        if (row.bottom > floor) return 'the second day of the comparison ends below the screen (' + Math.round(row.bottom) + ' px, screen ends at ' + Math.round(floor) + ')';
        if (innerWidth <= 800) return !pick || pick.open ? 'the selects did not fold' : true;
        if (pick && (!pick.open || getComputedStyle(pick.querySelector('summary')).display !== 'none')) return 'the selects are folded on a desktop';
        return sc.scrollWidth <= sc.clientWidth || 'two spots scroll sideways on a desktop'; })()` }, s);
      const v = r.result?.result?.value; if (v !== true) errors.push(typeof v === 'string' ? v : 'Saved comparison did not draw a table');
    }
    if (shown && saved === 'early-save') {
      const ev = async expression => (await send('Runtime.evaluate', { returnByValue: true, expression }, s)).result?.result?.value;
      for (let t = 0; t < 40 && !held; t++) await sleep(100);
      const now = await ev(`(() => { const b = document.querySelector('[data-do="keep"]'); b.click(); return { words: b.textContent.trim(), kept: localStorage.getItem('dipcast.saved') }; })()`);
      if (!held || !now || now.words !== 'Saving…' || now.kept) errors.push(`Save pressed before the forecast is read: ${JSON.stringify({ held: !!held, ...now })}`);
      await send('Fetch.continueRequest', { requestId: held }, s);
      let after = null;
      for (let t = 0; t < 40 && !(after && after.kept); t++) { await sleep(100);
        after = await ev(`({ kept: localStorage.getItem('dipcast.saved'), pressed: (document.querySelector('[data-do="keep"]') || document.body).getAttribute('aria-pressed') })`); }
      if (!after || after.kept !== '["thames-henley"]' || after.pressed !== 'true') errors.push(`Save pressed early, once the forecast is read: ${JSON.stringify(after)}`);
    }
    if (shown && (saved === 'early-type' || saved === 'early-press')) {
      const ev = async expression => (await send('Runtime.evaluate', { returnByValue: true, expression }, s)).result?.result?.value, type = saved === 'early-type';
      for (let t = 0; t < 40 && !held; t++) await sleep(100);
      await send('Emulation.setFocusEmulationEnabled', { enabled: true }, s);   // else a tab behind another gets no focus events
      if (!held) errors.push(`${saved}: the forecast was never asked for`);
      await ev(type ? `(() => { const q = window.__q = document.getElementById('q'); q.focus(); q.value = 'Henley'; q.dispatchEvent(new Event('input', { bubbles: true })); })()`
        : `(() => { window.__asked = 0; navigator.geolocation.getCurrentPosition = () => { window.__asked++; }; document.querySelector('[data-do="locate"]').click(); })()`);
      await send('Fetch.continueRequest', { requestId: held }, s);
      const want = type ? `document.activeElement === window.__q && window.__q.value === 'Henley' && /Henley/.test((document.querySelector('#results .nx-row') || {}).textContent || '')` : 'window.__asked === 1';
      let ok = false; for (let t = 0; t < 40 && !ok; t++) { await sleep(100); ok = await ev(want); }
      if (!ok) errors.push(`${saved}: lost once the forecast was read`);
      if (type) { await ev(`(() => { const q = window.__q; q.value = ''; q.dispatchEvent(new Event('input', { bubbles: true })); q.blur(); })()`); await sleep(600);
        if (!await ev(`!document.querySelector('.home.searching') && !window.__q.isConnected && document.getElementById('q').value === ''`)) errors.push('early-type: Home did not come back once the field was left empty'); }
    }
    if (shown && saved === 'blocked') {
      const tile = async () => (await send('Runtime.evaluate', { returnByValue: true, expression: `(() => { const h = document.getElementById('alerts-h'), t = h && h.closest('section');
        return t ? { blocked: (document.getElementById('alerts-blocked') || {}).textContent || '', button: !!document.getElementById('alerts-btn') } : null; })()` }, s)).result?.result?.value;
      const before = await tile();
      if (!before || before.button || !/so alerts cannot be turned on\. To allow them, (tap|click) the icon to the left of the web address/.test(before.blocked))
        errors.push(`Alerts tile with notifications blocked: ${JSON.stringify(before)}`);
      await notify('prompt');
      await send('Runtime.evaluate', { expression: `document.dispatchEvent(new Event('visibilitychange'))` }, s);
      let after = null;
      for (let t = 0; t < 20 && !(after && after.button); t++) { await sleep(100); after = await tile(); }
      if (!after || !after.button || after.blocked) errors.push(`Alerts tile once allowed again: ${JSON.stringify(after)}`);
      await send('Browser.resetPermissions', {});
    }
    if (shown && saved === 'dismissed') {
      const r = await send('Runtime.evaluate', { awaitPromise: true, returnByValue: true, expression: `(async () => {
        const b = document.getElementById('alerts-btn'), m = document.getElementById('alerts-msg'); if (!b) return 'no Turn on alerts button';
        for (let t = 0; t < 40 && b.disabled; t++) await new Promise(r => setTimeout(r, 100));
        const said = [];
        for (const n of [1, 2]) { b.click(); for (let t = 0; t < 30 && (b.disabled || !m.textContent); t++) await new Promise(r => setTimeout(r, 100));
          said.push(m.textContent); }
        return said; })()` }, s);
      const [first, second] = r.result?.result?.value || [];
      if (!/^You did not allow notifications, so alerts are still off\. (Tap|Click) Turn on alerts to be asked again\.$/.test(first || ''))
        errors.push(`Alerts tile, question closed once: ${JSON.stringify(first)}`);
      if (!/^You did not allow notifications, so alerts are still off\. Your browser may not ask again for a while\. To allow them, /.test(second || ''))
        errors.push(`Alerts tile, question closed twice: ${JSON.stringify(second)}`);
      await send('Browser.resetPermissions', {});
    }
    if (shown && saved === 'iphone') {
      const v = (await send('Runtime.evaluate', { returnByValue: true, expression: `(() => { const h = document.getElementById('alerts-h'), t = h && h.closest('section');
        return { cards: [...document.querySelectorAll('#scards [data-alert]')].map(p => p.textContent), tile: t ? t.textContent : '' }; })()` }, s)).result?.result?.value;
      if (!v || !v.cards.length || v.cards.some(c => c)) errors.push(`iPhone: saved cards should say nothing about alerts: ${JSON.stringify(v && v.cards)}`);
      if (!v || (v.tile.match(/work only in the Home Screen app: tap Share \(it may be in the menu by the web address\), then Add to Home Screen \(it may be under View More\)/g) || []).length !== 1) errors.push(`iPhone: Alerts tile: ${JSON.stringify(v && v.tile)}`);
      await send('Emulation.setUserAgentOverride', { userAgent: '' }, s);
    }
    if (shown && saved === 'spot-alerts') {
      const r = await send('Runtime.evaluate', { awaitPromise: true, returnByValue: true, expression: `(async () => {
        const hint = document.getElementById('save-hint');
        if (!/^Alerts for this spot are set up on the Saved page\. Go to alerts$/.test(hint.textContent)) return 'spot page line: ' + hint.textContent;
        document.getElementById('save-alerts').click();
        for (let t = 0; t < 20 && !document.getElementById('alerts-h'); t++) await new Promise(r => setTimeout(r, 100));
        await new Promise(r => setTimeout(r, 400));
        const h = document.getElementById('alerts-h'); if (!h) return 'Go to alerts: no Alerts tile';
        const top = h.getBoundingClientRect().top;
        if (document.activeElement !== h) return 'Go to alerts: the Alerts heading is not focused';
        return (top >= 0 && top < innerHeight) || 'Go to alerts: the Alerts heading is out of view (' + Math.round(top) + ' px)'; })()` }, s);
      const v = r.result?.result?.value; if (v !== true) errors.push(String(v));
    }
    // Empty: where saved spots are kept is said once (outside audit, 17 Nov 2026: the lede and the tile both said it).
    if (shown && saved === 'empty') {
      const n = (await send('Runtime.evaluate', { returnByValue: true, expression: `(document.querySelector('.view-saved .lead').textContent + ' ' + document.querySelector('.empty-saved').textContent).split('in this browser').length - 1` }, s)).result?.result?.value;
      if (n !== 1) errors.push(`Empty Saved says "in this browser" ${n} times, not once`);
    }
    if (shown && saved === 'one') {
      const v = (await send('Runtime.evaluate', { returnByValue: true, expression: `(() => ({ since: !!document.getElementById('since-h'),
        text: document.getElementById('panel').textContent, first: (document.querySelector('#scards') || {}).previousElementSibling?.className || '' }))()` }, s)).result?.result?.value;
      if (!v || v.since || /nothing to compare yet/.test(v.text)) errors.push('One spot, first look: the "Since you last looked" tile is shown with nothing to compare');
      if (!v || /Its page has why/.test(v.text)) errors.push('One spot: the line sending to the page its name links to is still there');
    }
    if (shown && saved === 'log-cancel') {
      const r = await send('Runtime.evaluate', { awaitPromise: true, returnByValue: true, expression: `(async () => {
        const wait = ms => new Promise(r => setTimeout(r, ms));
        const here = document.querySelector('#log-here button'), swam = document.getElementById('swam');
        if (!swam) return 'no Log a swim button';
        if (innerWidth <= 800 && !here) return 'a phone on a low day: no Log a swim here';
        const opener = here || swam;
        opener.click(); await wait(300);
        const box = document.getElementById('jn-box'); if (!box) return 'the form did not open';
        // Quick entry first: the day, the note and the photos come before the time and the minutes, and the draft's
        // notice is not over the first field.
        const order = ['jn-date', 'jn-note', 'jn-pick', 'jn-time', 'jn-min'].map(id => document.getElementById(id)).filter(Boolean);
        for (let i = 1; i < order.length; i++) if (order[i - 1].compareDocumentPosition(order[i]) !== Node.DOCUMENT_POSITION_FOLLOWING) return 'form order: ' + order.map(e => e.id).join(', ');
        const note = [...box.querySelectorAll('p')].find(p => /Unsent answers/.test(p.textContent));
        if (note && note.compareDocumentPosition(document.getElementById('jn-date')) & Node.DOCUMENT_POSITION_FOLLOWING) return 'the unsent-answers notice is above the first field';
        document.getElementById('jn-cancel').click(); await wait(700);
        if (document.getElementById('jn-box')) return 'Cancel left the form open';
        if (document.activeElement !== opener) return 'Cancel moved focus to ' + (document.activeElement.id || document.activeElement.textContent.trim().slice(0, 30)) + ', not the control that opened the form';
        const top = opener.getBoundingClientRect().top;
        return (top >= 0 && top < innerHeight) || 'after Cancel the opener is out of view (' + Math.round(top) + ' px)'; })()` }, s);
      const v = r.result?.result?.value; if (v !== true) errors.push(String(v));
    }
    if (shown && saved === 'journal') {
      const NOTE = 'Cold and still, note 7f3a';
      await send('Browser.setDownloadBehavior', { behavior: 'deny' });   // the spreadsheet is read in the page, not written to disk
      const from = requests.length;
      const r = await send('Runtime.evaluate', { awaitPromise: true, returnByValue: true, expression: `(async () => {
        const wait = ms => new Promise(r => setTimeout(r, ms));
        const until = async (f, what) => { for (let t = 0; t < 40; t++) { const v = f(); if (v) return v; await wait(100); } throw new Error(what); };
        const stored = () => JSON.parse(localStorage.getItem('dipcast.swims') || '[]');
        try {
          document.getElementById('swam').click();
          const box = await until(() => document.getElementById('jn-box'), 'Log a swim did not open the form');
          const kept = box.querySelector('#jn-kept').textContent;
          if (!/Kept with the swim\\s*Low risk.* in the forecast issued /.test(kept)) return 'the form keeps: ' + kept;
          if (!/water about 11°C, estimated/.test(kept)) return 'the form does not keep the water the tile shows: ' + kept;
          box.querySelector('#jn-note').value = ${JSON.stringify(NOTE)};
          box.querySelector('[type=submit]').click();
          await until(() => /^Logged in your swim journal/.test(document.getElementById('swam-msg').textContent), 'no "Logged" line after saving');
          const [swim, more] = stored();
          if (!swim || more) return 'kept ' + stored().length + ' swims, not 1';
          if (swim.id !== 'thames-henley' || swim.note !== ${JSON.stringify(NOTE)} || !/ risk/.test(swim.seen.head) || !swim.seen.issued || !swim.seen.temp || swim.seen.temp.est !== true)
            return 'the swim kept: ' + JSON.stringify(swim);
          const said = document.getElementById('swims-said');
          if (!/^1\\s*swim logged/.test(said.textContent)) return 'Your swims says: ' + said.textContent;
          // The place's link to the journal opens Saved at the journal.
          said.querySelector('a[href$="#journal"]').click();
          const row = await until(() => document.querySelector('#journal li.jn'), 'Saved shows no swim');
          await wait(300);
          const text = row.textContent.replace(/\\s+/g, ' ');
          if (!text.includes(${JSON.stringify(NOTE)}) || !/Low risk.* in the forecast issued /.test(text) || !/water about 11°C, estimated/.test(text)) return 'the row: ' + text;
          if (/\\bsafe\\b|\\bclean\\b/i.test(document.getElementById('journal').textContent)) return 'the journal says safe or clean';
          // The spreadsheet, as the page makes it.
          let blob = null; const make = URL.createObjectURL; URL.createObjectURL = b => { blob = b; return make.call(URL, b); };
          document.getElementById('jn-csv').click();
          await until(() => blob && /^Saved swimsignal-swims-\\d{4}-\\d{2}-\\d{2}\\.csv: one swim, without photos\\./.test(document.getElementById('jn-said').textContent), 'Save as a spreadsheet said: ' + document.getElementById('jn-said').textContent);
          URL.createObjectURL = make;
          const csv = await blob.text(), lines = csv.split('\\r\\n').filter(Boolean);
          if (blob.type !== 'text/csv' || lines.length !== 2 || !lines[0].includes('"SwimSignal said"') || !lines[1].includes('"thames-henley"') || !lines[1].includes(${JSON.stringify(JSON.stringify(NOTE))})
            || !/"Low risk[^"]*"/.test(lines[1]) || !lines[1].includes('"estimated"')) return 'the spreadsheet: ' + csv;
          // Deleted, after asking.
          row.querySelector('[data-jn-delete]').click();
          (await until(() => document.querySelector('#journal [data-jn-sure]'), 'Delete asked nothing')).click();
          await until(() => /^Deleted the swim of /.test((document.getElementById('jn-said') || {}).textContent || ''), 'no "Deleted" line');
          if (document.querySelector('#journal li.jn') || stored().length) return 'the swim is still there after Delete';
          return true;
        } catch (e) { return e.message; } })()` }, s);
      const v = r.result?.result?.value; if (v !== true) errors.push(String(v === undefined ? JSON.stringify(r.result?.exceptionDetails || r.result || r.error).slice(0, 400) : v));
      // Nothing personal sent: while the swim was logged, shown, exported and deleted, the page asked only for files.
      const during = requests.slice(from);
      for (const q of during) {
        if (q.method !== 'GET') errors.push(`the journal sent a ${q.method} to ${q.url}`);
        if ([q.url, q.body].some(x => x.includes('7f3a') || /keptswim|dipcast\.swims/.test(x))) errors.push(`a request carried the swim: ${q.url}`);
      }
    }
    // "Marlow" names no spot; Henley-on-Thames is 5.6 miles away, so it is listed under "1 spot near Marlow" (the count
    // first since 17 Nov 2026, plan.js nearHead) with its own level.
    if (shown && saved === 'plan-typing') {
      await send('Runtime.evaluate', { expression: `try { localStorage.clear(); } catch (e) {} document.getElementById('from').focus()` }, s);
      const box = async () => (await send('Runtime.evaluate', { returnByValue: true, expression: `(() => { const f = document.querySelector('.view-plan .field').getBoundingClientRect(),
        o = document.getElementById('offers').getBoundingClientRect(); return { w: Math.round(f.width), x: Math.round(f.x), bottom: f.bottom, offersTop: o.top, offersH: o.height, value: document.getElementById('from').value }; })()` }, s)).result?.result?.value;
      const first = await box(), seen = [];
      for (const ch of 'Readinx') { await send('Input.insertText', { text: ch }, s); await sleep(250); seen.push(await box()); }
      for (const b of seen) {
        if (b.w !== first.w) { errors.push(`Plan's field changed width as a town was typed: ${first.w} px, then ${b.w} px at "${b.value}"`); break; }
        if (b.offersH > 0 && b.offersTop < b.bottom) { errors.push(`Plan's towns that match are beside the field, not under it, at "${b.value}"`); break; } }
      if (seen.at(-1).value !== 'Readinx') errors.push(`Plan's field lost a letter: "${seen.at(-1).value}"`);
      const r = await send('Runtime.evaluate', { awaitPromise: true, returnByValue: true, expression: `(async () => {
        const f = document.getElementById('from'); f.value = 'Reading'; f.dispatchEvent(new Event('input', { bubbles: true }));
        for (let t = 0; t < 20 && !document.querySelector('#offers button'); t++) await new Promise(r => setTimeout(r, 150));
        const b = document.querySelector('#offers button'); if (!b) return 'no town offered for "Reading"'; b.click();
        await new Promise(r => setTimeout(r, 400));
        const h = [...document.querySelectorAll('#results h2')].map(x => x.textContent).join(' | ');
        // A pick in the search starts a fresh plan with an answer: a best bet in a ring (17 Dec 2026).
        if (!document.querySelector('#answer .bet.best a')) return 'no best bet for Reading';
        return /One place within 20 miles of Reading/.test(h) && /from=Reading/.test(location.hash) || 'Plan from Reading drew: ' + h; })()` }, s);
      const v = r.result?.result?.value; if (v !== true) errors.push(String(v));
    }
    if (shown && saved === 'nx-advice') {
      const r = await send('Runtime.evaluate', { awaitPromise: true, returnByValue: true, expression: `(async () => {
        const ans = document.querySelector('.nx-answer'), best = ans.querySelector('.nx-best h3').textContent, tag = ans.querySelector('.nx-tag').textContent;
        if (/Henley/.test(best)) return 'a place under advice against bathing is the first suggestion';
        if (!/^(Nearest|Lowest)/.test(tag)) return 'the first suggestion does not say what it was ranked on: ' + tag;
        const offered = [...ans.querySelectorAll('.nx-list')].filter(l => !/Swimming advised against or not permitted/.test((l.previousElementSibling || {}).textContent || ''));
        if (offered.some(l => /Henley/.test(l.textContent))) return 'a place under advice against bathing is offered as plan B or within reach';
        const apart = [...ans.querySelectorAll('h3')].find(h => h.textContent === 'Swimming advised against or not permitted');
        const row = apart && apart.nextElementSibling;
        if (!row || !/Henley/.test(row.textContent) || !row.querySelector('.nx-notice.restricts')) return 'the place under advice is not listed with its advice';
        const map = document.querySelector('.nx-tabs a[href*="view=map"]'), go = ans.querySelector('[data-do=plan-map]');
        if (!map.getAttribute('href').includes('day=${DAY2}') || !go.getAttribute('href').includes('day=${DAY2}')) return 'the way to the map drops the day planned';
        go.click();
        for (let t = 0; t < 40 && !document.querySelector('.nx-mdays .daytab.on'); t++) await new Promise(r => setTimeout(r, 150));
        const on = document.querySelector('.nx-mdays .daytab.on');
        return (on && on.dataset.day === '${DAY2}') || 'the map opened on ' + (on && on.dataset.day) + ', not the day planned'; })()` }, s);
      const v = r.result?.result?.value; if (v !== true) errors.push(String(v));
    }
    if (shown && saved === 'plan-sea') {
      const r = await send('Runtime.evaluate', { returnByValue: true, expression: `(() => { const sec = document.querySelector('#results .sea'), t = sec.textContent.replace(/\\s+/g, ' ');
        const names = [...sec.querySelectorAll('li a')].map(a => a.textContent);
        if (names.join() !== 'Summerleaze,Widemouth Sand,Hartland Quay') return 'beaches near Bude: ' + names.join();
        if (!/RNLI lifeguards in season/.test(sec.querySelector('li').textContent) || /RNLI/.test(sec.querySelectorAll('li')[2].textContent)) return 'the RNLI line is on the wrong beaches';
        if (sec.querySelector('[class*="lv-"]')) return 'a beach has a level';
        // Safari on an iPhone zooms the page in on a control under 16 px, and leaves it zoomed (17 Dec 2026).
        const small = [...document.querySelectorAll('main input, main select')].filter(e => e.offsetParent && parseFloat(getComputedStyle(e).fontSize) < 16);
        if (small.length) return 'controls under 16 px, which Safari zooms to: ' + small.map(e => e.id || e.tagName).join();
        const on = [...document.querySelectorAll('[data-do="plan-kind"][aria-pressed="true"]')].map(b => b.dataset.kind).join(); return on === 'sea' || 'the pressed kind of water is not Beaches: ' + (on || 'none'); })()` }, s);
      const v = r.result?.result?.value; if (v !== true) errors.push(String(v));
    }
    if (shown && saved === 'plan-advice') {
      const r = await send('Runtime.evaluate', { returnByValue: true, expression: `(() => { const ans = document.querySelector('#answer .answer');
        if (!ans) return 'no answer drawn';
        const offered = [...ans.querySelectorAll('.bet .bet-h a, h3 + ul.also:not(.advised) li > a')].map(a => a.getAttribute('href'));
        if (offered.some(h => h.includes('thames-henley'))) return 'Henley, under advice, is suggested: ' + offered.join();
        const h3 = [...ans.querySelectorAll('h3')].find(h => h.textContent === 'Swimming advised against or not permitted');
        if (!h3) return 'no "Swimming advised against or not permitted" list';
        const li = [...h3.nextElementSibling.querySelectorAll('li')].find(l => l.querySelector('a[href*="thames-henley"]'));
        return (li && /Official advice:/.test(li.textContent)) || 'Henley is not listed with its advice'; })()` }, s);
      const v = r.result?.result?.value; if (v !== true) errors.push(String(v));
    }
    if (shown && saved === 'outing-chosen') {
      const r = await send('Runtime.evaluate', { returnByValue: true, expression: `(() => {
        const sel = document.querySelector('[data-outing="spot"]');
        if (!sel) return 'no spot box';
        // Until 17 Dec 2026 the box read "Choose a spot" here, with Henley in the outing but not among its options.
        return sel.value === 'thames-henley' || 'the spot box shows ' + JSON.stringify(sel.selectedOptions[0] && sel.selectedOptions[0].textContent); })()` }, s);
      const v = r.result?.result?.value; if (v !== true) errors.push(String(v));
    }
    if (shown && saved === 'search') {
      const r = await send('Runtime.evaluate', { awaitPromise: true, returnByValue: true, expression: `(async () => {
        const q = document.getElementById('q'); q.value = 'Marlow'; q.dispatchEvent(new Event('input', { bubbles: true }));
        for (let t = 0; t < 20 && !document.querySelector('#on-map a[data-id]'); t++) await new Promise(r => setTimeout(r, 150));
        const a = document.querySelector('#on-map a[data-id="thames-henley"]'), h = document.querySelector('#on-map .area-head h3');
        return !!a && /5\\.6 miles from Marlow/.test(a.textContent) && !!a.querySelector('.hl') && !!h && /^\\d+ spots? near Marlow/.test(h.textContent); })()` }, s);
      if (!r.result?.result?.value) errors.push('Searching a town did not list the spot near it');
    }
    await sleep(400);
    handlers.delete(on);
    await send('Target.closeTarget', { targetId });
    const where = `${page}${saved ? ` (${saved})` : ''} at ${w} px`;
    if (!shown) failures.push(`${where}: never drew ${drawn}`);
    for (const e of errors) failures.push(`${where}: ${e}`);
    console.log(`${!shown || errors.length ? 'FAIL' : 'ok  '} ${where}`);
  }
}
browser.close(); server.close();
await new Promise(r => { chrome.once('exit', r); chrome.kill(); });
try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* the OS clears its temp folder */ }
// Then the place page tapped and clicked for real (tests/browser_place_taps.mjs), run from here so the CI's browser job
// runs it too: on 20 Dec 2026 every tap on the place page opened "From swimmers", which element.click() above cannot see.
const taps = await new Promise(r => { const c = spawn(process.execPath, [path.join(ROOT, 'tests/browser_place_taps.mjs')], { stdio: 'inherit' }); c.on('exit', code => r(code)); });
if (taps !== 0) failures.push(`tests/browser_place_taps.mjs exited ${taps}`);
if (failures.length) { console.error('\n' + failures.join('\n')); process.exit(1); }
console.log(`\n${PAGES.length * 2} page loads, no script error; real taps on the place page pass.`);
