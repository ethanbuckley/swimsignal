// What the browser checks share (run.mjs): a server for the source pages, a browser that can change nothing outside
// this machine, and the checks run inside a page.
//
// Safety: every request that is not a GET to the site under test is refused before it leaves, sendBeacon does
// nothing, and the action counter is told this browser opted out. So a run against the live site reads it and
// writes nothing.
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
const HERE = path.dirname(fileURLToPath(import.meta.url));
export const ROOT = path.resolve(HERE, '../..');
const SITE = path.join(ROOT, 'src/dipcast/site');
const PAGES = path.join(ROOT, 'src/dipcast/pages');
const WATER = path.join(ROOT, 'tests/fixtures/smoke/water');
export const playwright = require('playwright');
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const { DATA, withScenarios } = require('./scenarios.cjs');

export const SIZES = {
  'phone': { width: 375, height: 812, touch: true },
  'phone-large': { width: 430, height: 932, touch: true },
  'tablet': { width: 820, height: 1180, touch: true },
  'macbook-13': { width: 1280, height: 800, touch: false },
  'macbook-15': { width: 1440, height: 900, touch: false },
  'zoom-200': { width: 640, height: 400, touch: false },   // a 1280 x 800 window at 200% zoom
  'reflow-320': { width: 320, height: 640, touch: true },  // WCAG 1.4.10
};

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.css': 'text/css',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.webp': 'image/webp', '.woff2': 'font/woff2', '.webmanifest': 'application/manifest+json' };

// The source pages with the smoke forecast and the made-up scenarios as their data.
export async function serveSource() {
  const doc = withScenarios(), lite = JSON.stringify(doc), full = JSON.stringify(withScenarios('spots.json'));
  const server = http.createServer((req, res) => {
    let p = decodeURIComponent(new URL(req.url, 'http://x').pathname).replace(/^\/+/, '');
    const send = (body, type) => res.writeHead(200, { 'Content-Type': type }).end(body);
    if (p === 'data/spots-lite.json') return send(lite, TYPES['.json']);
    if (p === 'data/spots.json') return send(full, TYPES['.json']);
    // A place's own page, which the build writes: the preview's page with its <base> three folders up.
    if (/^preview\/spot\/[\w-]+\/$/.test(p)) return send(fs.readFileSync(path.join(SITE, 'preview/index.html'), 'utf8').replace('<base href="../">', '<base href="../../../">'), TYPES['.html']);
    if (p === '' || p.endsWith('/')) p += 'index.html';
    p = p.replace(/^data\/upstream\/qa-[\w-]+\.json$/, 'data/upstream/thames-henley.json');
    // The fonts and page.css live beside the prose pages' templates; the build copies them to the root.
    if (/^(fonts\/|page\.css$)/.test(p)) return fs.readFile(path.join(PAGES, p), (err, body) => err ? res.writeHead(404).end() : send(body, TYPES[path.extname(p)]));
    const file = p.startsWith('data/') ? path.join(DATA, p.slice(5)) : p === 'water/index.json' ? path.join(WATER, 'index.json') : path.join(SITE, p);
    if (![SITE, DATA, WATER].some(d => file.startsWith(d + path.sep))) return res.writeHead(403).end();
    fs.readFile(file, (err, body) => err ? res.writeHead(404).end() : send(body, TYPES[path.extname(file)] || 'application/octet-stream'));
  });
  await new Promise(r => server.listen(0, '127.0.0.1', r));
  return { base: `http://127.0.0.1:${server.address().port}/`, doc, close: () => server.close() };
}

// Live reads are kept in memory for the run, so a sweep of many sizes asks the site for each file once.
const cache = new Map();

// A context that can read the site and nothing else. `rewrite(url, body)` may change a JSON answer; `fail(url)` gives
// a status to answer with instead. `now` fixes the page's clock.
export async function open(browser, size, { base, live = false, now, rewrite, fail, serviceWorkers = 'block', seed, delay } = {}) {
  const s = SIZES[size], context = await browser.newContext({ viewport: { width: s.width, height: s.height }, hasTouch: s.touch,
    serviceWorkers, timezoneId: 'Europe/London', locale: 'en-GB' });
  const origin = new URL(base).origin, log = { errors: [], refused: [], bad: [] };
  await context.addInitScript(({ seed }) => {
    navigator.sendBeacon = () => true;
    try { if (!sessionStorage.getItem('qa.seeded')) { sessionStorage.setItem('qa.seeded', '1'); localStorage.setItem('dipcast.count', 'off');
      for (const [k, v] of Object.entries(seed || {})) localStorage.setItem(k, v); } } catch (e) { /* a frame without storage */ }
  }, { seed });
  if (now) await context.clock.setFixedTime(now);
  await context.route('**/*', async route => {
    const req = route.request(), url = new URL(req.url());
    if (url.protocol === 'data:' || url.protocol === 'blob:') return route.continue();
    if (url.origin !== origin || req.method() !== 'GET') {
      log.refused.push(`${req.method()} ${url.origin}${url.pathname}`);
      return route.abort('blockedbyclient');
    }
    const status = fail && fail(url);
    if (status) return route.fulfill({ status, body: '' });
    if (delay) { const ms = delay(url); if (ms) await new Promise(r => setTimeout(r, ms)); }
    if (!live && !rewrite) return route.continue();
    try {
      let hit = cache.get(req.url());
      if (!hit) {
        const res = await route.fetch({ timeout: 30000 });
        hit = { status: res.status(), headers: res.headers(), body: await res.body() };
        if (hit.status === 200) cache.set(req.url(), hit);
      }
      let body = hit.body;
      if (rewrite) { const text = rewrite(url, body); if (text !== undefined) body = text; }
      return route.fulfill({ status: hit.status, headers: hit.headers, body });
    } catch (e) { return route.abort().catch(() => {}); }
  });
  const page = await context.newPage();
  page.on('pageerror', e => log.errors.push(`script error: ${e.message.split('\n')[0]}`));
  page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|blocked|ERR_FAILED|access control|cancelled/i.test(m.text())) log.errors.push(`console: ${m.text().slice(0, 200)}`); });
  page.on('response', r => { if (r.status() >= 400 && new URL(r.url()).origin === origin) log.bad.push(`${r.status()} ${new URL(r.url()).pathname}`); });
  return { context, page, log, close: () => context.close() };
}

// The page has drawn: the app's own script has replaced the opening line and nothing is still loading.
export async function settled(page) {
  await page.waitForLoadState('load').catch(() => {});
  await page.waitForFunction(() => document.querySelector('main h1, main h2') && !/Reading the forecast…/.test(document.body.textContent), null, { timeout: 15000 }).catch(() => {});
  await page.waitForTimeout(350);
}

// ---------------------------------------------------------------------------------------------- checks inside a page
export async function layout(page) {
  return page.evaluate(async () => {
    const name = el => { const id = el.id ? '#' + el.id : '', cls = typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/).join('.') : '';
      return `${el.tagName.toLowerCase()}${id}${cls}`.slice(0, 80); };
    const words = el => (el.getAttribute('aria-label') || el.textContent || el.value || '').replace(/\s+/g, ' ').trim().slice(0, 60);
    const shown = el => { const r = el.getBoundingClientRect(), c = getComputedStyle(el);
      return r.width > 1 && r.height > 1 && c.visibility !== 'hidden' && c.display !== 'none' && Number(c.opacity) > 0.01 && !el.closest('[inert],[aria-hidden="true"],.sr'); };
    const out = { overflow: [], clipped: [], covered: [], small: [], unnamed: [], duplicateIds: [], anchors: [] };
    const vw = document.documentElement.clientWidth;
    const contained = el => { for (let a = el.parentElement; a && a !== document.body; a = a.parentElement) if (/(auto|scroll|hidden|clip)/.test(getComputedStyle(a).overflowX)) return true; return false; };
    if (document.documentElement.scrollWidth > vw + 1) {
      for (const el of document.body.querySelectorAll('*')) { const r = el.getBoundingClientRect();
        if (shown(el) && r.right > vw + 1 && !contained(el)) { out.overflow.push(`${name(el)} ends ${Math.round(r.right - vw)} px past the edge: "${words(el)}"`); if (out.overflow.length > 5) break; } }
      if (!out.overflow.length) out.overflow.push(`page is ${document.documentElement.scrollWidth - vw} px wider than the screen`);
    }
    for (const el of document.body.querySelectorAll('*')) {
      if (!shown(el) || el.closest('.leaflet-container') || ![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
      const c = getComputedStyle(el), x = /(hidden|clip)/.test(c.overflowX) && el.scrollWidth > el.clientWidth + 1, y = /(hidden|clip)/.test(c.overflowY) && el.scrollHeight > el.clientHeight + 3;
      if (x || y) out.clipped.push(`${name(el)} ${c.textOverflow === 'ellipsis' || c.webkitLineClamp !== 'none' ? '(shortened on purpose)' : '(cut off)'}: "${words(el)}"`);
    }
    const controls = [...document.querySelectorAll('a[href], button, input:not([type=hidden]), select, textarea, summary, [role="button"], [role="tab"]')];
    const y0 = window.scrollY;
    for (const el of controls) {
      if (!shown(el) || el.disabled || el.closest('details:not([open]) > :not(summary)')) continue;
      if (!el.matches('input, select, textarea') && !(el.getAttribute('aria-label') || el.textContent.trim() || el.getAttribute('title') || el.getAttribute('aria-labelledby') || el.querySelector('img[alt]:not([alt=""]), svg title'))) out.unnamed.push(name(el));
      if (el.matches('input, select, textarea') && !(el.labels?.length || el.getAttribute('aria-label') || el.getAttribute('aria-labelledby') || el.title)) out.unnamed.push(name(el));
      el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' });
      const r = el.getClientRects()[0];
      if (!r) continue;
      const px = r.left + r.width / 2, py = r.top + r.height / 2;
      if (px < 0 || py < 0 || px > innerWidth || py > innerHeight) continue;
      const at = document.elementFromPoint(px, py);
      const ok = at && (at === el || el.contains(at) || [...(el.labels || [])].some(l => l === at || l.contains(at)));
      // A map's marks overlap one another by nature; the skip link and a control inside a closed sheet are not on screen.
      if (!ok && at && !el.closest('.leaflet-marker-pane, .leaflet-overlay-pane, .skip') && !el.classList.contains('skip'))
        out.covered.push(`${name(el)} "${words(el)}" is under ${name(at)}`);
      const inline = el.tagName === 'A' && getComputedStyle(el).display === 'inline' && el.closest('p, li, td, small, span.meta');
      if (!inline && !el.matches('input[type=checkbox], input[type=radio]') && !el.closest('.leaflet-control-attribution') && (r.width < 24 || r.height < 24))
        out.small.push(`${name(el)} "${words(el)}" is ${Math.round(r.width)} x ${Math.round(r.height)} px`);
    }
    window.scrollTo(0, y0);
    const ids = {}; for (const el of document.querySelectorAll('[id]')) ids[el.id] = (ids[el.id] || 0) + 1;
    out.duplicateIds = Object.entries(ids).filter(([, n]) => n > 1).map(([id, n]) => `#${id} x${n}`);
    for (const a of document.querySelectorAll('a[href^="#"]')) { const id = a.getAttribute('href').slice(1); if (id && !id.includes('=') && !document.getElementById(id)) out.anchors.push(`#${id} ("${words(a)}")`); }
    return out;
  });
}

export async function axe(page) {
  await page.evaluate(AXE);
  return page.evaluate(async () => (await window.axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa', 'best-practice'], resultTypes: ['violations'] }))
    .violations.map(v => ({ id: v.id, impact: v.impact, help: v.help, n: v.nodes.length, where: v.nodes.slice(0, 3).map(n => n.target.join(' ')), why: (v.nodes[0].failureSummary || '').split('\n').slice(1, 3).join(' ').trim() })));
}

// Tab through the page: each stop must be on the screen, not under another element, and drawn differently when focused.
export async function keyboard(page, stops = 30) {
  const out = [];
  await page.evaluate(() => { document.activeElement?.blur(); window.scrollTo(0, 0); });
  for (let i = 0; i < stops; i++) {
    await page.keyboard.press(page.context().browser().browserType().name() === 'webkit' ? 'Alt+Tab' : 'Tab');
    const at = await page.evaluate(() => {
      const el = document.activeElement;
      if (!el || el === document.body) return null;
      const r = el.getBoundingClientRect(), c = getComputedStyle(el);
      const label = `${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''} "${(el.getAttribute('aria-label') || el.textContent || el.placeholder || '').replace(/\s+/g, ' ').trim().slice(0, 40)}"`;
      const off = r.bottom <= 0 || r.top >= innerHeight || r.right <= 0 || r.left >= innerWidth || r.width < 1;
      const at = document.elementFromPoint(Math.min(innerWidth - 1, Math.max(0, r.left + Math.min(r.width / 2, 20))), Math.min(innerHeight - 1, Math.max(0, r.top + r.height / 2)));
      // A ring may be drawn by the element, a box around it, or either one's ::before or ::after.
      const drawn = s => (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== 'none';
      const ring = n => !!n && [null, '::before', '::after'].some(p => drawn(getComputedStyle(n, p)));
      return { label, off, hidden: !off && at && !(el === at || el.contains(at) || at.contains(el)), noRing: !ring(el) && !ring(el.parentElement) && !ring(el.parentElement?.parentElement) };
    });
    if (!at) continue;
    if (at.off) out.push(`focus goes off screen: ${at.label}`);
    else if (at.hidden) out.push(`focus is covered: ${at.label}`);
    else if (at.noRing) out.push(`no visible focus mark: ${at.label}`);
  }
  return [...new Set(out)];
}
