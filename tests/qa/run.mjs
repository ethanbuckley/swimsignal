#!/usr/bin/env node
// Browser checks for SwimSignal (tests/qa/README.md).
//   node tests/qa/run.mjs --quick                      source pages, Chromium, phone and laptop (about 2 minutes)
//   node tests/qa/run.mjs                              source pages, Chromium and WebKit, every size
//   node tests/qa/run.mjs --live https://swimsignal.co.uk/    the published site, read only
// Options: --only journeys|sweep  --browser chromium|webkit  --size <name>  --out <folder>
// Writes results.json and screenshots to --out (default tests/qa/out). Exits 1 if a journey fails or a script errors.
import fs from 'node:fs';
import path from 'node:path';
import { ROOT, SIZES, playwright, serveSource, open, settled, layout, axe, keyboard } from './harness.mjs';
import { JOURNEYS, OFFLINE } from './journeys.mjs';

const args = process.argv.slice(2);
const flag = n => args.includes(n), opt = n => { const i = args.indexOf(n); return i < 0 ? null : args[i + 1]; };
const quick = flag('--quick'), liveUrl = opt('--live'), only = opt('--only');
const out = path.resolve(opt('--out') || path.join(ROOT, 'tests/qa/out'));
const browsers = opt('--browser') ? [opt('--browser')] : quick ? ['chromium'] : ['chromium', 'webkit'];
const sizes = opt('--size') ? [opt('--size')] : quick ? ['phone', 'macbook-13'] : Object.keys(SIZES);
fs.mkdirSync(path.join(out, 'shots'), { recursive: true });

const site = liveUrl ? null : await serveSource();
const base = liveUrl ? liveUrl.replace(/\/?$/, '/') : site.base;
const home = liveUrl ? '' : 'preview/';
const doc = liveUrl ? await (await fetch(base + 'data/spots-lite.json')).json() : site.doc;
const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London' }).format(liveUrl ? new Date() : new Date(doc.generated_at));
// The source pages' clock is fixed two hours after the fixture's forecast, so its five days are current.
const now = liveUrl ? undefined : Date.parse(doc.generated_at) + 2 * 3600e3;
const pick = doc.spots.find(s => s.id === 'thames-henley') || doc.spots.find(s => s.kind === 'river' && (s.days || []).length === 5);
const ctx = { base, home, today, pick, spots: doc.spots };

// The pages swept for layout and accessibility. `wide` pages are swept at every size.
const firstWhere = f => (doc.spots.find(f) || pick).id;
const planAt = `?view=plan#day=${today}&from=Reading&at=51.45%2C-0.97&within=50`;
const PAGES = [
  ['home', home], ['plan', home + planAt], ['map', home + '?view=map'], ['saved-empty', home + '?view=saved'],
  ['saved-three', home + '?view=saved', { 'dipcast.saved': JSON.stringify(doc.spots.slice(0, 3).map(s => s.id)) }],
  ['home-returning', home, { 'dipcast.saved': JSON.stringify(doc.spots.slice(0, 3).map(s => s.id)) }],
  ['search', home + '?q=' + encodeURIComponent(pick.river)],
  ['place-river', `${home}spot/${pick.id}/`],
  ...(liveUrl ? [
    ['place-lake', `spot/${firstWhere(s => s.kind === 'lake' && (s.days || []).length === 5)}/`],
    ['place-no-overflow', `spot/${firstWhere(s => s.error)}/`],
    ['place-official', `spot/${firstWhere(s => (s.official || []).length)}/`],
    ['place-long-name', `spot/${[...doc.spots].sort((a, b) => b.name.length - a.name.length)[0].id}/`],
    ['about', 'about.html'], ['coverage', 'coverage.html'], ['methods', 'methods.html'], ['verification', 'verification.html'], ['feedback', 'feedback.html'],
    ['terms', 'terms.html'], ['privacy', 'privacy.html'], ['support', 'support.html'], ['research', 'research.html'], ['data', 'data.html'],
    ['organisers', `organisers.html#spot=${pick.id}&date=${today}`], ['sites', `sites.html#spots=${doc.spots.slice(0, 3).map(s => s.id).join(',')}&name=QA`],
    ['embed', `embed.html?spot=${pick.id}`], ['record', `record.html#spot=${pick.id}&day=${today}`], ['widget', 'widget.html'],
  ] : doc.spots.filter(s => s.id.startsWith('qa-')).map(s => [s.id, `${home}spot/${s.id}/`])),
];

const results = { base, live: !!liveUrl, when: new Date().toISOString(), forecast: doc.generated_at, browsers, sizes, journeys: [], pages: [], links: [] };
const hrefs = new Map();   // address -> the first page that links to it

for (const browserName of browsers) {
  // A machine that reaches the site only through a proxy (HTTPS_PROXY) needs the browser told of it.
  const proxy = liveUrl && process.env.HTTPS_PROXY ? { server: process.env.HTTPS_PROXY } : undefined;
  const browser = await playwright[browserName].launch({ proxy });
  for (const size of sizes) {
    if (only !== 'sweep') for (const j of [...JOURNEYS, OFFLINE]) {
      if ((j.fixtures && liveUrl) || (j.built && !liveUrl) || (j.live && !liveUrl) || (j.chromium && browserName !== 'chromium') || (j.phone && !SIZES[size].touch)) continue;
      // Journeys run on a phone and a laptop in each browser; other sizes differ only in layout, which the sweep covers.
      if (!['phone', 'macbook-13'].includes(size)) continue;
      const s = await open(browser, size, { base, live: !!liveUrl, now: now && now + (j.later || 0), fail: j.fail, delay: j.delay, seed: j.seed, serviceWorkers: j.id === 'offline' ? 'allow' : 'block' });
      if (liveUrl && j.later) await s.context.clock.setFixedTime(Date.parse(doc.generated_at) + j.later);
      let failed = '';
      try { await j.run(s.page, ctx, s.context); } catch (e) { failed = e.message.replace(/\u001b\[[\d;]*m/g, '').split('\n').slice(0, 4).join(' '); }
      if (failed) await s.page.screenshot({ path: path.join(out, 'shots', `journey-${j.id}-${browserName}-${size}.png`) }).catch(() => {});
      const errors = j.fail ? s.log.errors.filter(e => e.startsWith('script')) : s.log.errors;
      results.journeys.push({ id: j.id, title: j.title, browser: browserName, size, ok: !failed, failed, errors: [...new Set(errors)] });
      console.log(`${failed ? 'FAIL' : 'ok  '} ${browserName} ${size} ${j.id}${failed ? ': ' + failed.slice(0, 200) : ''}`);
      await s.close();
    }
    if (only !== 'journeys') for (const [id, address, seed] of PAGES) {
      const s = await open(browser, size, { base, live: !!liveUrl, now, seed });
      const r = { id, address, browser: browserName, size };
      try {
        await s.page.goto(base + address, { waitUntil: 'domcontentloaded' });
        await settled(s.page);
        if (id === 'map') await s.page.waitForTimeout(1500);
        r.heading = await s.page.locator('h1').first().innerText({ timeout: 2000 }).catch(() => '');
        const shot = `${id}-${browserName}-${size}.png`;
        await s.page.screenshot({ path: path.join(out, 'shots', shot) });
        r.shot = shot;
        r.layout = await layout(s.page);
        // Accessibility rules do not depend on the engine or much on the size: run on a phone and a laptop in Chromium.
        if (browserName === 'chromium' && ['phone', 'macbook-13'].includes(size)) r.axe = await axe(s.page);
        if (['phone', 'macbook-13'].includes(size) && ['home', 'place-river', 'plan', 'saved-three', 'map'].includes(id)) r.keyboard = await keyboard(s.page);
        for (const h of await s.page.locator('a[href]').evaluateAll(as => as.map(a => a.href.baseVal === undefined ? a.href : new URL(a.href.baseVal, document.baseURI).href))) if (h.startsWith(base) && !hrefs.has(h.split('#')[0])) hrefs.set(h.split('#')[0], id);
      } catch (e) { r.failed = e.message.split('\n')[0]; }
      r.errors = [...new Set(s.log.errors)];
      r.bad = [...new Set(s.log.bad)];
      results.pages.push(r);
      const n = r.layout ? r.layout.overflow.length + r.layout.covered.length + r.layout.unnamed.length : 0;
      console.log(`page ${browserName} ${size} ${id}${r.failed ? ' FAILED ' + r.failed : ''}${n ? ` (${n} layout)` : ''}${r.errors.length ? ` (${r.errors.length} errors)` : ''}`);
      await s.close();
    }
  }
  await browser.close();
}

// Internal links: every address a swept page linked to must answer (live) or name a page or place that exists (source).
for (const [h, from] of [...hrefs].slice(0, 600)) {
  if (liveUrl) {
    const res = await fetch(h, { method: 'HEAD' }).catch(e => ({ status: e.message }));
    if (res.status !== 200) results.links.push({ href: h.replace(base, ''), from, status: res.status });
  } else {
    const u = new URL(h), rel = u.pathname.slice(1), id = (rel.match(/(?:^|\/)spot\/([\w-]+)\/$/) || [])[1];
    if (id ? !doc.spots.some(s => s.id === id) : /\.html$/.test(rel) && !['src/dipcast/site', 'src/dipcast/pages'].some(d => fs.existsSync(path.join(ROOT, d, rel))))
      results.links.push({ href: rel, from, status: 'no such page' });
  }
}
results.linksChecked = hrefs.size;

fs.writeFileSync(path.join(out, 'results.json'), JSON.stringify(results, null, 1));
site?.close();
const failedJ = results.journeys.filter(j => !j.ok).length, errored = results.pages.filter(p => p.failed || p.errors.some(e => e.startsWith('script'))).length;
console.log(`\n${results.journeys.length} journey runs, ${failedJ} failed. ${results.pages.length} page views, ${errored} with a script error. ${results.links.length} broken of ${hrefs.size} links.\nResults in ${out}`);
process.exit(failedJ || errored ? 1 : 0);
