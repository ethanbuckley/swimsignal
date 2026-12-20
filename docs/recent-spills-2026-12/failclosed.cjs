// Usage: node failclosed.cjs <worktree> <tiles dir (data/overflows) or "live"> <clock ISO> <label>
const { chromium } = require('playwright');
const fs = require('fs');
const [WT, TILES, CLOCK, LABEL] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch(), res = { label: LABEL, clock: CLOCK, tiles: TILES };
  const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
  await p.clock.setFixedTime(new Date(CLOCK));
  for (const f of ['model.js', 'app.js', 'map.js', 'preview.css'])
    await p.route(`**/preview/${f}*`, r => r.fulfill({ contentType: f.endsWith('.css') ? 'text/css' : 'application/javascript', body: fs.readFileSync(`${WT}/src/dipcast/site/preview/${f}`, 'utf8') }));
  const DIR = TILES === 'live' ? `${__dirname}/tiles-fed/data/overflows` : TILES;
  await p.route('**/data/overflows/index.json*', r => r.fulfill({ contentType: 'application/json', body: fs.readFileSync(`${DIR}/index.json`, 'utf8') }));
  if (TILES !== 'live') await p.route(/\/data\/overflows\/\d+-\d+\.json/, r => { const f = `${DIR}/${r.request().url().match(/(\d+-\d+)\.json/)[1]}.json`;
    return fs.existsSync(f) ? r.fulfill({ contentType: 'application/json', body: fs.readFileSync(f, 'utf8') }) : r.fulfill({ status: 404, body: '' }); });
  p.on('pageerror', e => (res.errors = res.errors || []).push(String(e)));
  await p.addInitScript(() => { window.__maps = []; const t = setInterval(() => { if (window.L && L.Map) { L.Map.addInitHook(function () { window.__maps.push(this); }); clearInterval(t); } }, 1); });
  await p.goto('https://swimsignal.co.uk/?view=map', { waitUntil: 'networkidle' }); await p.waitForTimeout(2000);
  const marks = () => p.evaluate(() => { const m = window.__maps.find(x => x.getPane('overflows')); const o = { red: 0, ring: 0, grey: 0, other: 0 };
    m.eachLayer(l => { if (!(l instanceof L.CircleMarker) || l.options.pane !== 'overflows') return; const s = l.options;
      if (s.fillColor === '#c2302f') o.red++; else if (s.color === '#c2302f') o.ring++; else if (s.fillColor === '#5b6470') o.grey++; else o.other++; });
    return { ...o, key: (document.querySelector('#ovkey .ov-n') || {}).textContent || null }; });
  const tick = (k, on = true) => p.evaluate(([k, on]) => { const c = document.getElementById('nxl-' + k); c.checked = on; c.dispatchEvent(new Event('change', { bubbles: true })); }, [k, on]);
  const popups = () => p.evaluate(async () => { const m = window.__maps.find(x => x.getPane('overflows')); const seen = {};
    const ls = []; m.eachLayer(l => { if (l instanceof L.CircleMarker && l.options.pane === 'overflows' && l.getPopup()) ls.push(l); });
    for (const l of ls) { l.openPopup(); await new Promise(r => setTimeout(r, 30)); const t = (l.getPopup().getElement() || {}).innerText || '';
      const line = t.split('\n').filter(Boolean)[1] || ''; const k = line.replace(/\d{1,2}:\d{2} (GMT|BST) on \d+ \w+( \d{4})?/g, 'T').replace(/\d+ \w{3}, \d{2}:\d{2}/g, 'T');
      if (!seen[k]) seen[k] = { n: 0, eg: line }; seen[k].n++; l.closePopup(); }
    return seen; });
  await tick('recent'); await p.waitForTimeout(2500); res.countryRecent = await marks();
  await p.evaluate(() => window.__maps.find(x => x.getPane('overflows')).setView([53.48, -2.24], 13, { animate: false })); await p.waitForTimeout(3000);
  res.zoomedRecent = await marks();
  await tick('overflows'); await p.waitForTimeout(2500); res.zoomedBoth = await marks(); res.popups = await popups();
  fs.writeFileSync(`${__dirname}/failclosed-${LABEL}.json`, JSON.stringify(res, null, 1));
  console.log(JSON.stringify(res, null, 1));
  await b.close();
})();
