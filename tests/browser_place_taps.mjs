// The place page in a real browser, tapped and clicked as a reader does: real pointer input at each control's centre,
// at a phone and a desktop width. On 20 Dec 2026 (#1069's new layout) each tile heading's full-tile ::before covered the
// whole screen, so every tap opened the last one, "From swimmers": Save, the five days and "All places" did nothing else,
// while every Node test and the smoke run (which clicks with element.click()) passed. This fails on that.
//
//   node tests/browser_place_taps.mjs            (Chrome from CHROME_PATH, or the usual install paths)
// tests/browser_smoke.mjs runs it at its end, so the CI browser job (site-tests.yml) runs it.
//
// Same set-up as tests/browser_smoke.mjs: the source pages in src/dipcast/site with the small fixed forecast in
// tests/fixtures/smoke/data, the clock fixed two hours after it, and every request to another host refused.
// For each control: the element under its centre must be the control (or inside it), and real input there must do
// what the control does. The checks:
//   Save            saves the place (dipcast.saved) and says so;
//   a day           the second day of the five becomes the day shown;
//   two tiles       each opens its own sheet, not another; its Close closes it; a link inside the sheet takes the tap;
//   All places      is the element under its centre;
//   Home's search   typed: results in the top half of the screen.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SITE = path.join(ROOT, 'src/dipcast/site'), DATA = path.join(ROOT, 'tests/fixtures/smoke/data');
const lite = JSON.parse(fs.readFileSync(path.join(DATA, 'spots-lite.json'), 'utf8'));
const NOW = Date.parse(lite.generated_at) + 2 * 3600e3;
const SPOT = process.env.SPOT || 'thames-henley';
const EXPLORE = !!process.env.EXPLORE;

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.webp': 'image/webp', '.woff2': 'font/woff2', '.webmanifest': 'application/manifest+json' };
const server = http.createServer((req, res) => {
  let p = decodeURIComponent(new URL(req.url, 'http://x').pathname).replace(/^\/+/, '') || 'index.html';
  if (p.endsWith('/')) p += 'index.html';
  const file = p.startsWith('data/') ? path.join(DATA, p.slice(5)) : path.join(SITE, p);
  if (!file.startsWith(SITE) && !file.startsWith(DATA)) { res.writeHead(403).end(); return; }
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
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'taps-'));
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

const failures = [], passes = [];
const check = (ok, what) => { (ok ? passes : failures).push(what); };

for (const [label, w, h, mobile] of [['phone', 375, 812, true], ['desktop', 1280, 800, false]]) {
  const { result: { targetId } } = await send('Target.createTarget', { url: 'about:blank' });
  const { result: { sessionId: s } } = await send('Target.attachToTarget', { targetId, flatten: true });
  const errors = [];
  const on = m => {
    if (m.sessionId !== s) return;
    if (m.method === 'Runtime.exceptionThrown') { const d = m.params.exceptionDetails;
      errors.push(((d.exception && d.exception.description) || d.text || '').split('\n').slice(0, 3).join(' | ')); }
    if (m.method === 'Fetch.requestPaused') { const u = new URL(m.params.request.url);
      send(u.origin + '/' === BASE ? 'Fetch.continueRequest' : 'Fetch.failRequest',
        u.origin + '/' === BASE ? { requestId: m.params.requestId } : { requestId: m.params.requestId, errorReason: 'BlockedByClient' }, s); }
  };
  handlers.add(on);
  await send('Runtime.enable', {}, s); await send('Page.enable', {}, s);
  await send('Fetch.enable', { patterns: [{ urlPattern: '*' }] }, s);
  await send('Network.enable', {}, s); await send('Network.setBypassServiceWorker', { bypass: true }, s);
  await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile }, s);
  if (mobile) await send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 }, s);
  await send('Page.addScriptToEvaluateOnNewDocument', { source: `try { localStorage.clear(); localStorage.setItem('dipcast.count', 'off'); } catch (e) {}` }, s);
  await send('Page.addScriptToEvaluateOnNewDocument', { source: `(() => { const T = ${NOW}, D = Date;
    class F extends D { constructor(...a) { super(...(a.length ? a : [T + (performance.now() | 0)])); } static now() { return T + (performance.now() | 0); } }
    globalThis.Date = F; })();` }, s);
  // The page under test is the default place page: the next look's new layout (html.nx.pn).
  await send('Page.navigate', { url: `${BASE}preview/?spot=${SPOT}` }, s);

  const ev = async (expr) => { const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true }, s);
    if (r.result && r.result.exceptionDetails) throw new Error(`${label}: ${expr.slice(0, 80)}: ${r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text}`);
    return r.result && r.result.result ? r.result.result.value : undefined; };
  let drawn = false;
  for (let t = 0; t < 40 && !drawn; t++) { await sleep(250); drawn = await ev(`!!document.querySelector('html.pn .pn-place section.sec')`); }
  check(drawn, `${label}: the new place layout draws (html.pn, a tile)`);
  if (!drawn) { handlers.delete(on); await send('Target.closeTarget', { targetId }); continue; }
  await sleep(400);

  // Where a control is on screen, scrolled into view, and what is under its centre. `sel` is evaluated in the page.
  const locate = (sel) => ev(`(async () => { const el = ${sel}; if (!el) return null;
    el.scrollIntoView({ block: 'center', inline: 'nearest' }); await new Promise(r => setTimeout(r, 250));
    const r = el.getBoundingClientRect(); const x = r.x + r.width / 2, y = r.y + Math.min(r.height / 2, 40);
    const top = document.elementFromPoint(x, y);
    return { x, y, hit: !!top && (el === top || el.contains(top)), top: top ? top.tagName + '.' + top.className + ' ' + (top.textContent || '').trim().slice(0, 30) : null }; })()`);
  // Real input at a point: a touch on the phone, a mouse click on the desktop.
  const tap = async ({ x, y }) => {
    if (mobile) {
      await send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }] }, s);
      await send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }, s);
    } else {
      for (const type of ['mouseMoved', 'mousePressed', 'mouseReleased'])
        await send('Input.dispatchMouseEvent', { type, x, y, button: type === 'mouseMoved' ? 'none' : 'left', clickCount: 1 }, s);
    }
    await sleep(350);
  };
  const openSecs = `[...document.querySelectorAll('section.sec.open')].map(x => x.className).join(' / ')`;

  if (EXPLORE) console.log(label, await ev(`({ cls: document.documentElement.className, secs: [...document.querySelectorAll('.pn-place section.sec')].map(x => x.className + ' | ' + (x.querySelector('.sec-h') || {}).textContent), days: [...document.querySelectorAll('.pn-place a[href*="day="]')].map(a => a.getAttribute('href')), save: !![...document.querySelectorAll('button')].find(b => /^Save/.test(b.textContent.trim())) })`));

  // Save.
  const save = await locate(`[...document.querySelectorAll('.pn-place button')].find(b => b.textContent.trim() === 'Save')`);
  check(save && save.hit, `${label}: Save is the element under its centre (found: ${save && save.top})`);
  if (save) { await tap(save);
    const saved = await ev(`({ list: localStorage.getItem('dipcast.saved') || '', open: ${openSecs} })`);
    check(saved.list.includes(SPOT), `${label}: a tap on Save saves the place (saved: ${saved.list}; open sheets: ${saved.open || 'none'})`);
  }

  // A day: the second of the five days becomes the day shown.
  const CELLS = `(document.querySelector('.pn-place a.w-col[data-day]') || {}).parentElement`;
  const day2 = await ev(`((${CELLS} || document).querySelectorAll('a[data-day]')[1] || {}).dataset?.day || null`);
  check(!!day2, `${label}: the five days are links with a day each`);
  const dayAt = day2 && await locate(`${CELLS}.querySelector('a[data-day="${day2}"]')`);
  check(dayAt && dayAt.hit, `${label}: the day ${day2} is the element under its centre (found: ${dayAt && dayAt.top})`);
  if (dayAt) { await tap(dayAt);
    const now = await ev(`({ cur: (${CELLS}.querySelector('a[aria-current]') || {}).dataset?.day || null, url: location.href, open: ${openSecs} })`);
    check(now.cur === day2 && !now.open, `${label}: a tap on ${day2} shows that day (shown: ${now.cur}; open sheets: ${now.open || 'none'})`);
  }

  // Two tiles: each opens its own sheet; Close closes it; a link inside the sheet takes the tap.
  let linked = 0;
  for (const cls of ['upstream', 'record']) {
    const tile = await locate(`document.querySelector('.pn-place section.sec.${cls}')`);
    check(tile && tile.hit, `${label}: the ${cls} tile is the element under its centre (found: ${tile && tile.top})`);
    if (!tile) continue;
    await tap(tile);
    const opened = await ev(openSecs);
    check(opened === `${cls} sec open`, `${label}: a tap on the ${cls} tile opens its sheet and no other (open: ${opened || 'none'})`);
    // A link in the open sheet: the tap must reach it. Following it is stopped, so the page stays.
    const link = await locate(`[...document.querySelectorAll('.pn-place section.sec.${cls}.open .sec-body a[href]')].find(a => a.getClientRects().length)`);
    if (link) {
      check(link.hit, `${label}: a link in the ${cls} sheet is the element under its centre (found: ${link.top})`);
      await ev(`(() => { window.__tapped = null; document.addEventListener('click', e => { const a = e.target.closest('a[href]');
        if (a) { window.__tapped = a.getAttribute('href'); e.preventDefault(); } }, { capture: true, once: true }); })()`);
      await tap(link);
      const got = await ev(`window.__tapped`);
      check(!!got, `${label}: a tap on a link in the ${cls} sheet reaches the link (${got})`);
      linked++;
    }
    const x = await locate(`document.querySelector('.pn-place section.sec.${cls}.open .sheet-x')`);
    check(x && x.hit, `${label}: the ${cls} sheet's Close is the element under its centre (found: ${x && x.top})`);
    if (x) { await tap(x); const left = await ev(openSecs); check(!left, `${label}: Close shuts the ${cls} sheet (open: ${left || 'none'})`); }
  }

  check(linked > 0, `${label}: at least one of the two sheets has a link, and it was tapped`);

  // All places, back at the top: only that it takes the tap (following it would leave the page).
  const back = await locate(`[...document.querySelectorAll('.pn-place a')].find(a => a.textContent.trim() === 'All places')`);
  check(back && back.hit, `${label}: All places is the element under its centre (found: ${back && back.top})`);

  // Home's search, typed: the first result is in the top half of the screen, the photographs are out of the way, and
  // clearing it brings them back. On 21 Dec 2026 results began below the fold on a phone while ?q= looked right.
  await send('Page.addScriptToEvaluateOnNewDocument', { source: `try { localStorage.setItem('dipcast.saved', '["${SPOT}"]'); } catch (e) {}` }, s);
  await send('Page.navigate', { url: `${BASE}preview/` }, s);
  let home = false;
  for (let t = 0; t < 40 && !home; t++) { await sleep(250); home = await ev(`!!document.querySelector('.nx-home .w-lanes a')`); }
  check(home, `${label}: Home draws its places`);
  if (home) {
    await ev(`document.getElementById('q').focus()`); await send('Input.insertText', { text: 'Henley' }, s); await sleep(600);
    const at = await ev(`(() => { const a = document.querySelector('#results .nx-found a'); return a ? Math.round(a.getBoundingClientRect().top) : null; })()`);
    const lanes = `document.querySelector('.nx-home .w-lanes').getClientRects().length > 0`;
    check(at !== null && at < h / 2, `${label}: the first search result is in the top half of the screen (at ${at} of ${h})`);
    check(!(await ev(lanes)), `${label}: the photographs are hidden while searching`);
    await ev(`(() => { const q = document.getElementById('q'); q.value = ''; q.dispatchEvent(new Event('input', { bubbles: true })); })()`); await sleep(300);
    check(await ev(lanes), `${label}: clearing the search brings them back`);
  }

  handlers.delete(on); await send('Target.closeTarget', { targetId });
  for (const e of errors) failures.push(`${label}: script error: ${e}`);
}

browser.close(); chrome.kill(); server.close();
for (const p of passes) console.log(`ok    ${p}`);
for (const f of failures) console.log(`FAIL  ${f}`);
console.log(`${passes.length} passed, ${failures.length} failed`);
process.exit(failures.length ? 1 : 0);
