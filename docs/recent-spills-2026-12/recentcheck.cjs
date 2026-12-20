// Usage: node recentcheck.cjs <worktree> <index.json to serve> <out dir>
const { chromium } = require('playwright');
const fs = require('fs');
const [WT, INDEX, OUT] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch(), res = {};
  const page = async (scale = 1) => { const p = await b.newPage({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: scale });
    for (const f of ['model.js', 'app.js', 'map.js', 'preview.css'])
      await p.route(`**/preview/${f}*`, r => r.fulfill({ contentType: f.endsWith('.css') ? 'text/css' : 'application/javascript', body: fs.readFileSync(`${WT}/src/dipcast/site/preview/${f}`, 'utf8') }));
    await p.route('**/data/overflows/index.json*', r => r.fulfill({ contentType: 'application/json', body: fs.readFileSync(INDEX, 'utf8') }));
    p.on('pageerror', e => (res.errors = res.errors || []).push(String(e)));
    await p.addInitScript(() => { window.__maps = []; const t = setInterval(() => { if (window.L && L.Map) { L.Map.addInitHook(function () { window.__maps.push(this); }); clearInterval(t); } }, 1); });
    await p.goto('https://swimsignal.co.uk/?view=map', { waitUntil: 'networkidle' }); await p.waitForTimeout(2000); return p; };
  const marks = p => p.evaluate(() => { const m = window.__maps.find(x => x.getPane('overflows')); const o = { filled: 0, ring: 0, grey: 0, other: 0, popups: 0 };
    m.eachLayer(l => { if (!(l instanceof L.CircleMarker) || l.options.pane !== 'overflows') return; const s = l.options;
      if (s.fillColor === '#c2302f') o.filled++; else if (s.color === '#c2302f') o.ring++; else if (s.fillColor === '#5b6470') o.grey++; else o.other++; if (l.getPopup()) o.popups++; });
    return { ...o, zoom: m.getZoom(), key: (document.querySelector('#ovkey .ov-n') || {}).textContent || null, keyHidden: (document.getElementById('ovkey') || {}).hidden }; });
  const tick = (p, k, on = true) => p.evaluate(([k, on]) => { const c = document.getElementById('nxl-' + k); if (!c) return 'no ' + k; c.checked = on; c.dispatchEvent(new Event('change', { bubbles: true })); return 'ok'; }, [k, on]);
  const p = await page(2);
  res.checkbox = await p.evaluate(() => { const c = document.getElementById('nxl-recent'); return c ? { checked: c.checked, label: c.closest('label').innerText.replace(/\n+/g, ' | ') } : null; });
  res.default = await marks(p);
  res.tickRecent = await tick(p, 'recent'); await p.waitForTimeout(2500);
  res.countryRecent = await marks(p);
  // the Layers sheet with its key, as a reader sees it
  await p.screenshot({ path: `${OUT}/recent-country.png` });
  // zoom to a recent stop and open its popup
  const idx = JSON.parse(fs.readFileSync(INDEX, 'utf8')), at = Date.parse(idx.at);
  const pick = (idx.recent || []).filter(r => r[3] < 600).map(r => r.slice(1)).sort((a, c) => Math.hypot(a[0] - 53.48, a[1] + 2.24) - Math.hypot(c[0] - 53.48, c[1] + 2.24))[0];   // near Manchester, stopped within 10 h
  res.pick = pick;
  if (pick) {
    res.zoomed = await p.evaluate(async ([lat, lon]) => { const m = window.__maps.find(x => x.getPane('overflows')); m.setView([lat, lon], 13, { animate: false }); await new Promise(r => setTimeout(r, 3000));
      const ll = L.latLng(lat, lon); let best = null, d = 1e9; m.eachLayer(l => { if (l instanceof L.CircleMarker && l.options.pane === 'overflows' && l.getPopup()) { const x = l.getLatLng().distanceTo(ll); if (x < d) { d = x; best = l; } } });
      if (!best) return { found: false }; best.openPopup(); await new Promise(r => setTimeout(r, 400));
      return { found: true, metres: Math.round(d), ring: best.options.color === '#c2302f' && best.options.fillColor !== '#c2302f', popup: best.getPopup().getElement().innerText.replace(/\n+/g, ' | ') }; }, [pick[0], pick[1]]);
    res.zoomedMarks = await marks(p);
    await p.screenshot({ path: `${OUT}/recent-zoomed-popup.png` });
    res.tickBoth = await tick(p, 'overflows'); await p.waitForTimeout(2500); res.zoomedBoth = await marks(p);
    res.untickRecent = await tick(p, 'recent', false); await p.waitForTimeout(2500); res.zoomedOverflowsOnly = await marks(p);
    await tick(p, 'overflows', false); await p.waitForTimeout(1500); res.zoomedNone = await marks(p);
  }
  fs.writeFileSync(`${OUT}/recentcheck.json`, JSON.stringify(res, null, 1));
  console.log(JSON.stringify(res, null, 1));
  await b.close();
})();
