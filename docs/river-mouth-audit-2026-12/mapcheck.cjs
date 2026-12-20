// Usage: node mapcheck.cjs <csv of id,lat,lon> [screenshot id]
const { chromium } = require('playwright');
const fs = require('fs');
const [file, shotId] = process.argv.slice(2);
const pts = fs.readFileSync(file, 'utf8').trim().split('\n').map(l => l.split(','));
(async () => {
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 });
  if (process.env.LOCAL) for (const f of ['model.js', 'app.js'])
    await p.route(`**/preview/${f}*`, r => r.fulfill({ contentType: 'application/javascript', body: require('fs').readFileSync(require("path").join(__dirname, "..", "..", "src", "dipcast", "site", "preview", f), 'utf8') }));
  await p.addInitScript(() => { window.__maps = []; const t = setInterval(() => { if (window.L && L.Map) { L.Map.addInitHook(function () { window.__maps.push(this); }); clearInterval(t); } }, 1); });
  await p.goto('https://swimsignal.co.uk/?view=map', { waitUntil: 'networkidle' });
  await p.waitForTimeout(2000);
  // The overflow layer is off by default (19 Dec 2026): turn it on as a reader would, by its checkbox in Layers.
  const on = await p.evaluate(() => { const c = document.getElementById('nxl-overflows'); if (!c) return 'no checkbox';
    c.checked = true; c.dispatchEvent(new Event('change', { bubbles: true })); return 'on'; });
  console.log('overflow layer:', on); await p.waitForTimeout(1500);
  const out = [];
  for (const [id, lat, lon] of pts) {
    const r = await p.evaluate(async ([lat, lon]) => {
      const m = window.__maps.find(x => x.getPane('overflows')); if (!m) return { err: 'no map with an overflows pane', maps: window.__maps.length };
      m.setView([+lat, +lon], 15, { animate: false }); await new Promise(r => setTimeout(r, 2500));
      const ll = L.latLng(+lat, +lon), marks = [];
      m.eachLayer(l => { if (l instanceof L.CircleMarker && l.options.pane === 'overflows' && l.getPopup()) marks.push(l); });
      const hit = marks.filter(l => l.getLatLng().distanceTo(ll) < 2);
      if (!hit.length) return { found: false, marks: marks.length };
      hit[0].openPopup(); await new Promise(r => setTimeout(r, 300));
      return { found: true, marks: marks.length, popup: hit[0].getPopup().getElement().innerText.replace(/\n+/g, ' | ') };
    }, [lat, lon]);
    out.push({ id, ...r });
    if (id === shotId) await p.screenshot({ path: `shots/map-${id}.png` });
  }
  fs.writeFileSync('map_coverage.json', JSON.stringify(out, null, 1));
  const f = out.filter(o => o.found).length; console.log(`found ${f} of ${out.length}`); console.log(JSON.stringify(out.filter(o => o.id === shotId || !o.found).slice(0, 5)));
  await b.close();
})();
