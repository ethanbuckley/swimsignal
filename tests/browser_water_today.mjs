// Water Today's page in a real browser, at phone and desktop width: no script error, no request to anywhere, no sideways
// scroll, and the figures on screen are the data file's. Run by hand (needs Chrome, or CHROME_PATH):
//   node tests/browser_water_today.mjs [folder for screenshots]
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'prototypes/water-today-2026-12');
const doc = JSON.parse(fs.readFileSync(path.join(ROOT, 'data/water-today.json'), 'utf8'));
const SHOTS = process.argv[2]; if (SHOTS) fs.mkdirSync(SHOTS, { recursive: true });
const exe = [process.env.CHROME_PATH, '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'].find((p) => p && fs.existsSync(p));
if (!exe) { console.error('No Chrome found: set CHROME_PATH.'); process.exit(2); }

const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'water-today-'));
const chrome = spawn(exe, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run', '--no-default-browser-check',
  '--disable-gpu', '--no-sandbox'], { stdio: ['ignore', 'ignore', 'pipe'] });
const url = await new Promise((ok, no) => { let buf = '';
  chrome.stderr.on('data', (d) => { buf += d; const m = buf.match(/DevTools listening on (ws:\/\/\S+)/); if (m) ok(m[1]); });
  setTimeout(() => no(new Error('Chrome did not start')), 20000); });
const ws = new WebSocket(url); await new Promise((r) => { ws.onopen = r; });
let id = 0; const pending = new Map(), handlers = new Set();
ws.onmessage = (ev) => { const m = JSON.parse(ev.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } else handlers.forEach((f) => f(m)); };
const send = (method, params = {}, sessionId) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params, ...(sessionId ? { sessionId } : {}) })); });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const failures = []; let checks = 0;
await Promise.all([[390, 844, true], [768, 1024, true], [1440, 1000, false]].map(async ([w, h, mobile]) => {
  const { result: { targetId } } = await send('Target.createTarget', { url: 'about:blank' });
  const { result: { sessionId: s } } = await send('Target.attachToTarget', { targetId, flatten: true });
  const errors = [], requests = [];
  handlers.add((m) => { if (m.sessionId !== s) return;
    if (m.method === 'Runtime.exceptionThrown') errors.push((m.params.exceptionDetails.exception || {}).description || m.params.exceptionDetails.text);
    if (m.method === 'Network.requestWillBeSent' && !/^(data|blob):/.test(m.params.request.url)) requests.push(m.params.request.url); });
  await send('Emulation.setFocusEmulationEnabled', { enabled: true }, s);
  await send('Runtime.enable', {}, s); await send('Network.enable', {}, s); await send('Page.enable', {}, s);
  await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile }, s);
  const js = async (expression) => { const r = (await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }, s)).result;
    if (r.exceptionDetails) throw new Error(`${expression}: ${(r.exceptionDetails.exception || {}).description}`); return r.result.value; };
  const is = (what, got, want) => { checks++; if (JSON.stringify(got) !== JSON.stringify(want)) failures.push(`${w}px ${what}: got ${JSON.stringify(got)}, want ${JSON.stringify(want)}`); };
  const shot = async (name) => { if (!SHOTS) return; await sleep(900);
    const { result: { data } } = await send('Page.captureScreenshot', { format: 'webp', quality: 82 }, s); fs.writeFileSync(path.join(SHOTS, `${name}-${w}.webp`), Buffer.from(data, 'base64')); };
  const key = async (k, code) => { for (const type of ['keyDown', 'keyUp']) await send('Input.dispatchKeyEvent', { type, key: k, code: k, windowsVirtualKeyCode: code, ...(k === 'Enter' && type === 'keyDown' ? { text: '\r' } : {}) }, s); };
  const narrow = async (what) => is(`${what}: sideways scroll`, await js('document.documentElement.scrollWidth > innerWidth'), false);

  await send('Page.navigate', { url: pathToFileURL(path.join(ROOT, 'index.html')).href }, s);
  for (let i = 0; i < 100 && !(await js('!!window.WTPage')); i++) await sleep(50);

  // England, then every district and a few catchments: the map's own count at the last hour is the data file's.
  is('England now', await js('WTPage.countAt(168)'), doc.nation.now);
  is('replay by hour', await js('Array.from({length:169},(_,k)=>WTPage.countAt(k))'), doc.hourly);
  is('headline', (await js("document.getElementById('h1').textContent")).startsWith(`${doc.nation.now} of ${doc.nation.live.toLocaleString('en-GB')} storm overflows`), true);
  await narrow('England'); await shot('england');
  for (const d of doc.districts) is(`${d.name} now`, await js(`WTPage.go(${JSON.stringify(d.name)},-1),WTPage.countAt(168)`), d.now);
  for (const i of [0, 30, 60, 89]) { const c = doc.catchments[i];
    is(`${c.name} now`, await js(`WTPage.go(${JSON.stringify(c.district)},${i}),WTPage.countAt(168)`), c.now); await narrow(c.name); }

  // The menus, as a person uses them, and the address that comes back to the same place.
  await js("WTPage.go('',-1);(()=>{const e=document.getElementById('district');e.value='South West';e.dispatchEvent(new Event('change'))})()");
  is('district menu', await js('[WTPage.state.district, location.hash, document.getElementById("catchment").disabled]'), ['South West', '#area=South%20West', false]);
  is('figures follow the district', (await js("document.getElementById('figs').textContent")).includes(`of ${doc.districts.find((x) => x.name === 'South West').live.toLocaleString('en-GB')} overflows`), true);
  await shot('south-west');
  await js("(()=>{const e=document.getElementById('catchment');e.selectedIndex=[...e.options].findIndex(o=>o.text==='Tamar');e.dispatchEvent(new Event('change'))})()");
  is('catchment menu', await js('location.hash'), '#area=South%20West&catchment=Tamar');
  await narrow('Tamar'); await shot('tamar');

  // The replay by keyboard and by its button, then back to the latest reading.
  await js("WTPage.go('',-1);document.getElementById('rslide').focus()");
  for (let i = 0; i < 3; i++) await key('ArrowLeft', 37);
  is('replay by arrow keys', await js('WTPage.state.hour'), 165);
  is('replay count on screen', (await js("document.getElementById('rcount').textContent")).includes(doc.hourly[165].toLocaleString('en-GB')), true);
  await js("document.getElementById('rnow').click()"); is('back to the latest', await js('WTPage.state.hour'), 168);
  await js("document.getElementById('play').click()"); await sleep(600);
  is('play moves', await js('WTPage.state.hour>0&&WTPage.state.hour<168'), true);
  await js("document.getElementById('play').click()");
  const at = await js('WTPage.state.hour'); await sleep(300); is('play stops', await js('WTPage.state.hour'), at);
  await js('WTPage.setHour(168)');

  // The definition of a figure: opened with Enter, closed with Escape, and focus goes back to the figure.
  await js("document.querySelector('[data-how=now]').focus()"); await key('Enter', 13);
  is('definition opens', await js("[document.getElementById('how').open, document.getElementById('how-b').textContent.includes('National Storm Overflow Hub')]"), [true, true]);
  await key('Escape', 27); await sleep(100);
  is('definition closes', await js("[document.getElementById('how').open, document.activeElement.dataset.how]"), [false, 'now']);

  // The map's other layers, the weekly briefing, weeks and months.
  for (const l of ['lev', 'rain']) { await js(`document.querySelector('[data-layer=${l}]').click()`); is(`${l} layer`, await js(`[WTPage.state.layer, document.getElementById('replay').hidden]`), [l, true]); await shot(l === 'lev' ? 'rivers' : 'rain'); }
  await js("document.querySelector('[data-layer=ov]').click();document.querySelector('[data-brief=weekly]').click()");
  is('weekly briefing', await js("[...document.querySelectorAll('#brief p')].map(p=>p.textContent)"), doc.briefing.weekly.map((x) => x.text));
  for (const b of ['week', 'month']) { await js(`document.querySelector('[data-by=${b}]').click()`); is(`${b}s drawn`, await js("document.querySelectorAll('#c-chart path').length>1"), true); await narrow(b); }
  await js("document.querySelector('[data-by=day]').click();document.querySelector('[data-brief=daily]').click()");
  is('no NaN or undefined on the page', await js("/\\b(NaN|undefined|null|Infinity)\\b/.test(document.body.innerText)"), false);
  is('every button has a name', await js("[...document.querySelectorAll('button,select,input')].filter(e=>!(e.getAttribute('aria-label')||e.textContent.trim()||(e.labels&&e.labels.length))).length"), 0);

  // The two downloads: what would be saved is caught before the browser saves it.
  const csv = (b) => js(`new Promise(r=>{const o=URL.createObjectURL;URL.createObjectURL=(x)=>{URL.createObjectURL=o;x.text().then(r);return o.call(URL,x)};HTMLAnchorElement.prototype.click=()=>{};document.getElementById('${b}').click()})`);
  const figs = (await csv('csv-figs')).split('\r\n'), ev = (await csv('csv-ev')).split('\r\n');
  is('figures file', [figs.length, figs[0].includes('PROTOTYPE')], [Object.keys(doc.metrics).length + 2, true]);
  is('discharges file', ev.length, doc.health.spells_wk + 2);

  // Print: the stage's dark map is not needed for the briefing to be readable, and nothing runs off the side.
  if (SHOTS && w === 1440) { const { result } = await send('Page.printToPDF', { printBackground: false, paperWidth: 8.27, paperHeight: 11.69 }, s); fs.writeFileSync(path.join(SHOTS, 'print.pdf'), Buffer.from(result.data, 'base64')); }
  if (SHOTS) for (const q of ['briefing', 'changes', 'regions', 'rivers', 'events', 'notices', 'health']) { await js(`document.documentElement.style.scrollBehavior='auto';document.getElementById('${q}').scrollIntoView()`); await shot(q); }

  is('script errors', errors, []);
  is('requests', requests.filter((u) => !u.startsWith('file://')), []);
  await send('Target.closeTarget', { targetId });
}));
// Feeds that send markup as names: every name on the page gets a tag that would run if it were read as HTML. And the
// weekly page at three times: while it is current, once it is old, and with a clock before the week ended.
const NASTY = `<img src=x onerror="window.pwned=1">'"</b>`;
const poison = `(() => { const bad = ${JSON.stringify(NASTY)}; let D, S;
  Object.defineProperty(window, 'WT', { configurable: true, get: () => D, set(v) { const m = v.map;
    m.waters = m.waters.map((x) => x + bad); m.lev.forEach((g) => { g[3] += bad; g[4] += bad; }); m.places.forEach((p) => { p[0] += bad; p[1] += bad; });
    v.health.feeds.forEach((f) => { f.company += bad; }); v.districts.forEach((d) => { d.name += bad; }); v.catchments.forEach((c) => { c.name += bad; });
    v.advice.forEach((r) => { r.nation += bad; r.publisher += bad; r.why += bad; }); v.samples.forEach((r) => { if (r.why) r.why += bad; });
    Object.values(v.metrics).forEach((q) => { q.label += bad; q.means += bad; q.coverage += bad; }); v.briefing.daily.forEach((q) => { q.text += bad; }); D = v; } });
  Object.defineProperty(window, 'WT_SHAPES', { configurable: true, get: () => S, set(v) { v.catchments.forEach((c) => { c.name += bad; c.district += bad; }); S = v; } }); })()`;
const extra = async (label, file, w, script, run) => {
  const { result: { targetId } } = await send('Target.createTarget', { url: 'about:blank' });
  const { result: { sessionId: s } } = await send('Target.attachToTarget', { targetId, flatten: true });
  const errors = []; handlers.add((m) => { if (m.sessionId === s && m.method === 'Runtime.exceptionThrown') errors.push((m.params.exceptionDetails.exception || {}).description); });
  await send('Runtime.enable', {}, s); await send('Page.enable', {}, s);
  await send('Emulation.setDeviceMetricsOverride', { width: w, height: 1000, deviceScaleFactor: 1, mobile: w < 700 }, s);
  await send('Page.addScriptToEvaluateOnNewDocument', { source: script }, s);
  await send('Page.navigate', { url: pathToFileURL(path.join(ROOT, file)).href }, s);
  const js = async (expression) => { const r = (await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }, s)).result; if (r.exceptionDetails) throw new Error(`${label}: ${(r.exceptionDetails.exception || {}).description}`); return r.result.value; };
  for (let i = 0; i < 100 && (await js('document.readyState')) !== 'complete'; i++) await sleep(50);
  const is = (what, got, want) => { checks++; if (JSON.stringify(got) !== JSON.stringify(want)) failures.push(`${label}, ${what}: got ${JSON.stringify(got)}, want ${JSON.stringify(want)}`); };
  const shot = async (name) => { if (!SHOTS) return; const { result: { data } } = await send('Page.captureScreenshot', { format: 'webp', quality: 82 }, s); fs.writeFileSync(path.join(SHOTS, `${name}-${w}.webp`), Buffer.from(data, 'base64')); };
  await run(js, is, shot, (method, params) => send(method, params, s)); is('script errors', errors, []); await send('Target.closeTarget', { targetId });
};
const WEEK = 'weekly/2026-12-20', week = JSON.parse(fs.readFileSync(path.join(ROOT, WEEK, 'data.json'), 'utf8'));
const clock = (iso) => `(() => { const t = Date.parse('${iso}'); Date.now = () => t; })()`;
await Promise.all([
  extra('hostile names', 'index.html', 1440, poison, async (js, is, shot, cdp) => {
    is('the names are on the page', await js("document.getElementById('e-table').textContent.includes('<img src=x')&&document.getElementById('d-table').textContent.includes('<img src=x')"), true);
    await js("WTPage.go(WT.districts[0].name,-1);WTPage.go(WT.districts[7].name,WT_SHAPES.catchments.findIndex(c=>c.district===WT.districts[7].name));document.querySelector('[data-how=now]').click();document.getElementById('how').close()");
    for (const l of ['ov', 'lev', 'rain']) { await js(`document.querySelector('[data-layer=${l}]').click()`); await sleep(500);
      const seen = await js("(()=>{const c=document.getElementById('map'),b=c.getBoundingClientRect(),got=new Set();for(let x=4;x<b.width;x+=9)for(let y=4;y<b.height;y+=9){c.dispatchEvent(new PointerEvent('pointermove',{clientX:b.left+x,clientY:b.top+y,pointerType:'mouse'}));const t=document.getElementById('tip');if(!t.hidden)got.add(t.textContent.includes('<img'))}return [...got]})()");
      is(`${l} tips show the name as text`, seen.includes(true), true); }
    await sleep(200);
    is('nothing was read as markup', await js("[document.querySelectorAll('img').length, window.pwned===undefined]"), [0, true]); }),
  ...[390, 1440].map((w) => extra(`week at ${w}px`, `${WEEK}/index.html`, w, clock('2026-12-22T09:00:00Z'), async (js, is, shot, cdp) => {
    const vis = "[...document.querySelectorAll('#rivers-table tbody tr')].filter(r=>!r.hidden).length";
    is('list shown, warning hidden', await js("[document.getElementById('list').hidden,document.getElementById('older').hidden]"), [false, true]);
    is('first 50', await js(vis), 50); await shot('week'); await js("document.documentElement.style.scrollBehavior='auto';document.getElementById('list').scrollIntoView()"); await shot('week-list');
    await js("document.getElementById('more').click()"); is('50 more', await js(vis), 100);
    await js("(()=>{const q=document.getElementById('q');q.value='river exe';q.oninput()})()");
    is('find a river', await js(vis), Math.min(50, week.rivers.filter((r) => `${r.water} ${r.catchment}`.toLowerCase().includes('river exe')).length));
    await js("(()=>{const q=document.getElementById('q');q.value='zzz';q.oninput()})()"); is('no match says so', await js("document.getElementById('found').textContent.startsWith('No discharge was reported on a river with that name')"), true);
    await js("(()=>{const q=document.getElementById('q'),d=document.getElementById('dd');q.value='';d.value='Thames';d.onchange()})()");
    is('district', await js("document.getElementById('found').textContent.includes(' of " + week.rivers.filter((r) => r.district === 'Thames').length.toLocaleString('en-GB') + " entries')"), true);
    is('sideways scroll', await js('document.documentElement.scrollWidth > innerWidth'), false); })),
  ...[['old', '2026-12-30T00:00:01Z'], ['clock before the week ended', '2026-12-20T12:00:00Z']].map(([what, at]) => extra(`week, ${what}`, `${WEEK}/index.html`, 1440, clock(at), async (js, is, shot) => {
    is('list hidden, warning shown', await js("[document.getElementById('list').offsetHeight,document.getElementById('older').offsetHeight>0]"), [0, true]); if (what === 'old') await shot('week-old'); })),
]);
ws.close(); const gone = new Promise((r) => chrome.once('exit', r)); chrome.kill(); await gone;
try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch (_) { /* Chrome's helpers can still be writing: the temporary folder is the system's to clear */ }
if (failures.length) { console.error(failures.join('\n')); process.exit(1); }
console.log(`${checks} checks passed at three widths`);
