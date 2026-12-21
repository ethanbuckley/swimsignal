// One self-contained page of the search, to try on a laptop or phone:
//   node prototypes/location-search/build.cjs out.html
// The places are tests/search/snapshot.json and data/raw/; levels, notices and photos are read from the live site.
const fs = require('node:fs'), path = require('node:path');
const ROOT = path.join(__dirname, '../..'), read = f => fs.readFileSync(path.join(ROOT, f), 'utf8'), json = f => JSON.parse(read(f));
const snap = json('tests/search/snapshot.json');
const data = { taken: snap.taken, spots: snap.spots, waters: snap.waters, places: json('data/raw/places.json').places.concat(json('data/raw/places_scotland.json').places),
  features: json('data/raw/waters.json').waters, postcodes: json('data/raw/postcodes.json') };
const script = s => s.replace(/<\/script/gi, '<\\/script');
// The site's own rules, for the words shown (window.PV); placesearch.js sets window.PlaceSearch.
const rules = ['src/dipcast/site/levels.js', 'src/dipcast/site/eatoday.js', 'src/dipcast/site/preview/model.js', 'src/dipcast/site/placesearch.js'].map(read);
const page = read('prototypes/location-search/template.html')
  .replace('<script>/*DATA*/</script>', () => `<script>const DATA = ${script(JSON.stringify(data))};</script>`)
  .replace('<script>/*RULES*/</script>', () => rules.map(r => `<script>${script(r)}</script>`).join('\n'));
const out = process.argv[2] || 'location-search.html';
fs.writeFileSync(out, page);
console.log(`${out}: ${(page.length / 1024).toFixed(0)} KB`);
