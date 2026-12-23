// The listed places' levels for the river pages (river_pages.LEVELS_JS, build_site.write_river_pages): today and the
// days after, by levels.js. Beside river_pages.py, under src/, so a change to it rebuilds the site (site.yml's push paths).
//   node src/dipcast/river_page_levels.cjs spots-lite.json YYYY-MM-DD > levels.json
const fs = require('fs');
const path = require('path');
const L = require(path.join(__dirname, 'site', 'levels.js'));
const EA = require(path.join(__dirname, 'site', 'eatoday.js'));   // a reviewed official notice goes with the level
const [file, today] = process.argv.slice(2);
const lite = JSON.parse(fs.readFileSync(file, 'utf8'));
L.setToday(today);
const out = {};
for (const s of lite.spots) {
  const dates = (s.days || []).map(d => d.date).filter(d => d >= today);
  const days = dates.map(d => ({ date: d, day: new Date(d + 'T12:00:00Z').toLocaleDateString('en-GB', { weekday: 'short', timeZone: 'UTC' }),
                                 level: L.dayLevel(s, d) }));
  out[s.id] = { name: s.name, river: s.river || null, kind: s.kind, trial: s.trial || null, lat: s.lat, lon: s.lon,
                level: days.length ? days[0].level : null, days };
  const official = EA.eaTodayBrief(s);
  if (official) out[s.id].official = `${EA.eaTodayLead(s)}: ${official}. ${EA.eaTodayFirst(s)}.`;
}
process.stdout.write(JSON.stringify(out));
