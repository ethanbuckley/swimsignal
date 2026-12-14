// The listed places' levels for the river pages: today and the days after, by levels.js, from a spots-lite file.
//   node scripts/river_page_levels.cjs spots-lite.json YYYY-MM-DD > levels.json
const fs = require('fs');
const path = require('path');
const L = require(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'levels.js'));
const [file, today] = process.argv.slice(2);
const lite = JSON.parse(fs.readFileSync(file, 'utf8'));
L.setToday(today);
const out = {};
for (const s of lite.spots) {
  const dates = (s.days || []).map(d => d.date).filter(d => d >= today);
  const days = dates.map(d => ({ date: d, day: new Date(d + 'T12:00:00Z').toLocaleDateString('en-GB', { weekday: 'short', timeZone: 'UTC' }),
                                 level: L.dayLevel(s, d) }));
  out[s.id] = { name: s.name, river: s.river || null, kind: s.kind, lat: s.lat, lon: s.lon, level: days.length ? days[0].level : null, days };
}
process.stdout.write(JSON.stringify(out));
