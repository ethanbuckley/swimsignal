// Usage: node placecheck.cjs <model.js to serve or "live"> <clock ISO or "real"> <spot id>...
const { chromium } = require('playwright');
const fs = require('fs');
const [MODEL, CLOCK, ...IDS] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch(), out = [];
  for (const id of IDS) {
    const p = await b.newPage({ viewport: { width: 1280, height: 900 } }), errs = [];
    if (CLOCK !== 'real') await p.clock.setFixedTime(new Date(CLOCK));
    if (MODEL !== 'live') await p.route('**/preview/model.js*', r => r.fulfill({ contentType: 'application/javascript', body: fs.readFileSync(MODEL, 'utf8') }));
    if (MODEL !== 'live') await p.route('**/preview/app.js*', r => r.fulfill({ contentType: 'application/javascript', body: fs.readFileSync(MODEL.replace(/model\.js$/, 'app.js'), 'utf8') }));
    p.on('pageerror', e => errs.push(String(e)));
    await p.goto(`https://swimsignal.co.uk/spot/${id}/`, { waitUntil: 'networkidle' }); await p.waitForTimeout(2500);
    const r = await p.evaluate(() => { const u = document.querySelector('#upstream'); const st = [...document.querySelectorAll('#upstream li.stop')];
      const c = {}; for (const li of st) { const k = (li.className.match(/is-(\w+)/) || [])[1]; c[k] = (c[k] || 0) + 1; }
      const words = {}; for (const e of document.querySelectorAll('#upstream li.stop .st:not(.st-row)')) { const t = e.textContent.replace(/\d{1,2}:\d{2} (GMT|BST) on \d+ \w+/g, 'T').replace(/ended \d+ \w+( \d{4})?/, 'ended D'); words[t] = (words[t] || 0) + 1; }
      return { lede: u && (u.querySelector('.sec-lede') || {}).textContent, marks: c, words, fig: [...document.querySelectorAll('.fig')].map(e => e.textContent).join(' / '), oldList: document.querySelectorAll('.ov-meta').length }; });
    out.push({ id, ...r, errors: errs }); await p.close();
  }
  console.log(JSON.stringify(out, null, 1)); await b.close();
})();
