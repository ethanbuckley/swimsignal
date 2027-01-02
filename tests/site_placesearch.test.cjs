// The location search (src/dipcast/site/placesearch.js; docs/LOCATION-SEARCH-2026-12.md).
//   node --test tests/site_placesearch.test.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const S = require(path.join(__dirname, '../src/dipcast/site/placesearch.js'));
const B = require('./search/evaluate.cjs');

const search = B.engine();
const first = (q, n = 5) => search(q).slice(0, n);
const spot = (id, name, lat, lon, extra = {}) => ({id, name, lat, lon, kind: 'river', river: 'River Test', ...extra});

test('the examples the search was asked for', () => {
  assert.match(first('Windemere', 1)[0], /^spot:(bw-ukd1203|osm-windermere)/);
  assert.ok(first('Bowness').some(k => k.startsWith('spot:bw-ukd1203')));
  assert.equal(first('River Thames near Oxford', 1)[0], 'spot:osm-thames-long-bridges');
  assert.deepEqual(first('Lakes near Manchester'), ['spot:hatchmere']);
  assert.match(first('Beaches near Brighton', 1)[0], /^water:ukj2100/);
  assert.match(first('Swimming near NW1', 1)[0], /^spot:bw-uki/);
  assert.ok(first('Coniston boating', 3).includes('spot:bw-ukd1230-45750'));
  assert.ok(first('Loch Lomond').every(k => /^spot:(scot-lomond|sepa-125079)/.test(k)));
});

test('Scottish towns find the places near them', () => {
  assert.equal(first('Aviemore', 1)[0], 'spot:sepa-366986');   // Loch Morlich
  assert.ok(first('beaches near Oban').length);
});

test('the benchmark does not slip', () => {
  const s = B.score(B.run(search, B.queries()));
  assert.ok(s.top1 >= 0.96, `top1 ${s.top1}`);
  assert.ok(s.top3 >= 0.98, `top3 ${s.top3}`);
  assert.ok(s.empty <= 0.01, `empty ${s.empty}`);
  const t = B.score(B.run(search, B.typoQueries()));
  assert.ok(t.top5 >= 0.95, `one-slip top5 ${t.top5}`);
});

test('a level, a notice or a missing reading never moves a result', () => {
  const spots = [spot('a', 'River Test, Upper', 51.1, -1.4), spot('b', 'River Test, Lower', 51.0, -1.4)];
  const worse = spots.map(s => ({...s, now: {label: s.id === 'a' ? 'very high' : 'low'}, days: [], official: s.id === 'a' ? [{restricts: true}] : [], error: s.id === 'b' ? 'no data' : ''}));
  const run = xs => S.createSearch({spots: xs}).search('river test').results;
  assert.deepEqual(run(worse), run(spots));
  for (const r of run(worse)) for (const k of ['level', 'risk', 'label', 'now', 'days']) assert.ok(!(k in r), k);
});

test('each result says what it offers', () => {
  const e = S.createSearch({spots: [spot('a', 'Sandy Cove', 51, -1)], waters: [['Sandy Bay', 'w1', 'Wales', 51, -1.1, 'sea', 0], ['Sandy Cove', 'a', 'Wales']],
    features: [['River Sandle', '', 'river', 'Romsey', 0, 0, 0, 0, 51, -1.5, 10]]});
  const got = e.search('sand').results;
  assert.deepEqual(got.map(r => [r.key, r.capability]), [['spot:a', 'SwimSignal forecast'], ['water:w1', 'Official records only, no forecast'],
    ['map:river sandle', 'No listed place: forecast by tapping the water on the map']]);   // water 'a' is the forecast place 'a'
});

test('near me asks for a position before it answers', () => {
  const e = S.createSearch({spots: [spot('a', 'A', 51, -1, {kind: 'lake'}), spot('b', 'B', 52, -1)]});
  assert.equal(e.search('lakes near me').intent, 'need-location');
  assert.deepEqual(e.search('lakes near me', {here: {lat: 52, lon: -1}}).results.map(r => r.key), ['spot:a']);
});

test('nothing typed, nonsense and a postcode not in the file give nothing', () => {
  for (const q of ['', 'a', 'asdfgh', 'qqqq', 'ZZ99', 'BT1', 'swim', 'swimming near Narnia']) assert.deepEqual(search(q), [], q);
});

test('recent searches: newest first, no repeats, five at most, and a refused storage is no error', () => {
  const m = new Map(), store = {getItem: k => m.get(k) ?? null, setItem: (k, v) => m.set(k, v)}, r = S.recent(store);
  for (const k of ['a', 'b', 'c', 'd', 'e', 'f', 'b']) r.add({key: k, name: k.toUpperCase(), type: 'forecast', id: k, lat: 51});
  assert.deepEqual(r.list().map(x => x.key), ['b', 'f', 'e', 'd', 'c']);
  assert.ok(!('lat' in r.list()[0]));   // a pick is kept, not a position
  const no = S.recent({getItem() { throw new Error('no'); }, setItem() { throw new Error('no'); }});
  no.add({key: 'a', name: 'A'}); assert.deepEqual(no.list(), []);
});

test('the site uses the wider search only where its own search finds nothing, and the build ships what it reads', () => {
  const fs = require('node:fs'), read = f => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
  const app = read('src/dipcast/site/preview/app.js'), build = read('scripts/build_site.py');
  assert.match(app, /if \(!hits\.length && !points\.length && !outside\.length && !named\.length && !\(coast && county\)\) \{[\s\S]{0,400}widerHtml\(q, day\)/);
  assert.match(app, /if \(!hits\.length && !beaches\.length\) \{ {3}\/\/ as Home's/);   // the map's search likewise
  assert.doesNotMatch(read('src/dipcast/site/preview/index.html'), /placesearch/);   // no weight until it is needed
  for (const f of ['placesearch.js', 'places_scotland.json']) assert.ok(build.includes(f), f);
});
