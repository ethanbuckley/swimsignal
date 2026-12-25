// node scripts/make_town_names.cjs: the towns named over the satellite map, from GeoNames (CC BY 4.0) by npm's all-the-cities 3.1.0.
// Each is [name, lat, lon, the first zoom at which it is shown], worked out here so that no two names overlap at any zoom.
const cities = require(process.argv[2]), fs = require('fs');
const LEAST = { 5: 450000, 6: 250000, 7: 90000, 8: 40000, 9: 15000, 10: 6000, 11: 2500, 12: 1000 };
const ENGLISH = { Luimneach: 'Limerick', 'Kingston upon Hull': 'Hull', 'City of London': '' };
const X = (lo, z) => (lo + 180) / 360 * 2 ** z * 256, Y = (la, z) => { const s = Math.sin(la * Math.PI / 180); return (.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * 2 ** z * 256; };
const all = cities.filter(c => ['GB', 'IE', 'IM', 'JE', 'GG'].includes(c.country) && c.featureCode !== 'PPLX' && c.name !== 'Saint Peters' && c.population > 0)
  .map(c => ({ n: ENGLISH[c.name] || c.name, la: c.loc.coordinates[1], lo: c.loc.coordinates[0], p: c.population })).sort((a, b) => b.p - a.p || a.n.localeCompare(b.n));
for (const z of Object.keys(LEAST).map(Number)) {
  const box = c => { const w = c.n.length * 7.5 + 22, x = X(c.lo, z), y = Y(c.la, z); return [x - w / 2, y - 15, x + w / 2, y + 15]; };
  const held = all.filter(c => c.z).map(box);
  for (const c of all) { if (c.z || c.p < LEAST[z]) continue; const b = box(c);
    if (held.some(h => b[0] < h[2] && b[2] > h[0] && b[1] < h[3] && b[3] > h[1])) continue; c.z = z; held.push(b); } }
const out = all.filter(c => c.z).map(c => [c.n, +c.la.toFixed(3), +c.lo.toFixed(3), c.z]);
fs.writeFileSync(process.argv[3], '[' + out.map(x => JSON.stringify(x)).join(',\n') + ']\n');
console.log(out.length, 'names,', fs.statSync(process.argv[3]).size, 'bytes;', [5, 6, 7].map(z => out.filter(x => x[3] === z).map(x => x[0]).join(' ')).join(' | '));
