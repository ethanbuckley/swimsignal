// Fetches the phase 2 backtest inputs (docs/RIVER-TWIN-PHASE2-2026-12.md, sections 1-2) and writes them as one
// gzipped JSON: hourly levels and the six catchment-mean rain series for each gauge, 1 Dec 2023 to 14 Nov 2026.
// Usage: node prototypes/river-twin/fetch_data.cjs OUT.json.gz
const fs = require("fs"), zlib = require("zlib"), path = require("path");
const B = require("./backtest.js");
const grid = JSON.parse(fs.readFileSync(path.join(__dirname, "data", "rain-grid.json"), "utf8"));
(async () => {
  const store = await B.fetchData(grid, m => console.log(m));
  const r = (a, d) => a.map(v => (v == null ? null : +v.toFixed(d)));
  const out = { schema: "swimsignal.river-twin-backtest-inputs", version: 1, start: B.BT.START, end: B.BT.END,
    fetched: store.fetched, gauges: {} };
  for (const id of B.BT.GAUGES) {
    const R = B.gaugeRain(grid, store.rain, id);
    out.gauges[id] = { measure: store.levels[id].measure, level_m: r(store.levels[id].h, 3), day0_gaps: R.day0Gaps,
      rain_points: R.points, rain_mm: R.series.map(s => r(s, 2)) };
  }
  fs.writeFileSync(process.argv[2], zlib.gzipSync(JSON.stringify(out)));
  console.log("wrote", process.argv[2], fs.statSync(process.argv[2]).size, "bytes");
})().catch(e => { console.error(e); process.exit(1); });
