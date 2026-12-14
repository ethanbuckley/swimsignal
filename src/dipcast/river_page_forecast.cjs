// The forecast along a river (river_pages.along_river, build_site.write_river_pages): for points on each river's main
// stem, the five days a tap on the map there gives, by anypoint.js's own arithmetic (AnyPoint.point) from the files
// the build has written under data/anypoint/, and each day's level by levels.js (dayLevel), as the map's card shows it.
// Beside river_pages.py, under src/, so a change to it rebuilds the site (site.yml's push paths).
//   node src/dipcast/river_page_forecast.cjs <site> <points.json> YYYY-MM-DD <now ms> > forecast.json
// points.json: {"<slug>": [[lat, lon], ...]}. Out: {"<slug>": [{days: [{date, level}], why}|null, ...]}, one per point:
// `why` is set where the point has no daily forecast (levels.js's word for it, or the point's error).
const fs = require('fs');
const path = require('path');
const [site, file, today, nowArg] = process.argv.slice(2);
const nowMs = Number(nowArg);
// The build's time is the page's now: the live weights (anypoint's right now) are as at the build, not as at this run.
Date.now = () => nowMs;
// fetch from the site's folder: anypoint.js asks for data/anypoint/... and data/verification.json, relative to the page.
global.fetch = async url => {
  const p = path.join(site, String(url).split('?')[0]);
  if (!fs.existsSync(p)) return { ok: false, status: 404, json: async () => { throw new Error('404'); } };
  const buf = fs.readFileSync(p);
  return { ok: true, status: 200, json: async () => JSON.parse(buf.toString('utf8')),
           arrayBuffer: async () => buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength) };
};
const L = require(path.join(__dirname, 'site', 'levels.js'));
const AnyPoint = require(path.join(__dirname, 'site', 'anypoint.js'));
L.setToday(today);
const pts = JSON.parse(fs.readFileSync(file, 'utf8'));

(async () => {
  const out = {};
  for (const [slug, list] of Object.entries(pts)) {
    out[slug] = [];
    for (const [lat, lon] of list) {
      let s;
      try { s = await AnyPoint.point(lat, lon); } catch (e) { out[slug].push({ days: [], why: String(e.message || e) }); continue; }
      const dates = (s.days || []).map(d => d.date).filter(d => d >= today).slice(0, 5);
      const days = dates.map(d => ({ date: d, level: L.dayLevel(s, d) }));
      const lv = L.level(s);
      out[slug].push({ days, ...(L.ORDER[lv] === undefined ? { why: lv } : {}), ...(s.outside ? { outside: s.outside } : {}),
                       name: s.name || null, n: (s.upstream_summary || {}).n_overflows ?? null });
    }
  }
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
