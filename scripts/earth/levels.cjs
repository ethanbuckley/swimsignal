// Each place's level on each forecast day, by the site's own rules (site/levels.js), so this map can never give a
// different level from the place's page. node levels.cjs spots-lite.json > { id: [[iso, level, headline], ...] }
const fs = require('fs'), path = require('path');
const L = require(path.join(__dirname, '../../src/dipcast/site/levels.js'));
const doc = JSON.parse(fs.readFileSync(process.argv[2], 'utf8')), out = {}, first = doc.generated_at.slice(0, 10);
L.setToday(first);
const days = [0, 1, 2, 3, 4].map(i => new Date(Date.parse(first + 'T12:00Z') + i * 864e5).toISOString().slice(0, 10));
for (const s of doc.spots) out[s.id] = days.map(iso => [iso, L.dayLevel(s, iso), L.dayHeadline(s, iso)]);
process.stdout.write(JSON.stringify(out));
