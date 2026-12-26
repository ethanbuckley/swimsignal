// The lake map on a lake place's page (src/dipcast/site/preview/lakewind.js; docs/LAKE-WIND-MAP-2026-12.md).
const { test } = require('node:test'), assert = require('node:assert/strict'), fs = require('fs'), path = require('path');
const SITE = path.join(__dirname, '../src/dipcast/site/preview'), L = require(path.join(SITE, 'lakewind.js')), H = require(path.join(SITE, 'hours.js'));
const keys = Object.keys(L.LAKES), doc = k => JSON.parse(fs.readFileSync(path.join(SITE, 'lakes', `${k}.json`), 'utf8'));
const plain = h => h.replace(/<[^>]*>/g, ' ');

test('the list of places is the one in the files, and every place has one lake', () => {
  assert.deepEqual(fs.readdirSync(path.join(SITE, 'lakes')).sort(), [...keys.flatMap(k => [`${k}.json`, `${k}.webp`]), 'calm'].sort());
  assert.deepEqual(fs.readdirSync(path.join(SITE, 'lakes', 'calm')).sort(), L.CALM.map(k => `${k}.json`).sort());
  for (const k of keys) { const d = doc(k); assert.equal(d.name, L.LAKES[k][0]); assert.deepEqual(d.spots.map(s => s.id).sort(), L.LAKES[k].slice(1).sort(), k); }
  const all = keys.flatMap(k => L.LAKES[k].slice(1)); assert.equal(new Set(all).size, all.length);
});
test('a place off these lakes has no map, and neither has a point picked on the map', () => {
  assert.equal(L.slot({ id: 'ilkley' }), ''); assert.equal(L.slot(null), ''); assert.equal(L.slot({ id: 'buttermere', unlisted: true }), '');
  assert.equal(L.lakeOf('Windermere'), null, 'the lake\'s name is not a place');
  assert.match(L.slot({ id: 'buttermere' }), /<details class="lw-open" data-lake="buttermere">/);
});
test('at Windermere a west wind crosses more water to reach the east shore than the west', () => {
  const l = L.read(doc('windermere')), at = n => L.spotIndex(l, l.spots.find(s => s.name.includes(n)).id);
  assert.ok(L.value(l, 'water', at('Millerground'), 270) > 1000); assert.ok(L.value(l, 'water', at('Lakeside'), 270) < 100);
});
test('the words on every lake are shapes only: no speed, wave or verdict', () => {
  for (const k of keys) { const l = L.read(doc(k)); for (let p = 0; p < l.count + l.spots.length; p += 7) for (let d = 0; d < 360; d += 45) { const s = L.said(l, p, d); assert.doesNotMatch(s.water + s.land, /km\/h|mph|wave|safe|shelter|calm|NaN|undefined/i); } }
  // Shelter and safety are named only to say that this does not show them.
  const words = fs.readFileSync(path.join(SITE, 'lakewind.js'), 'utf8').split('\n').filter(l => !/^\s*\/\//.test(l)).join('\n');
  assert.equal((words.match(/shelter|safe/gi) || []).length, 3); assert.match(words, /Little water upwind does not mean shelter or safety/);
});
test('the wind passed on is the picked hour\'s, and an hour without one passes none', () => {
  const start = '2026-12-22T00:00Z', f = { start, hours: 3, hourly: { wind: [10, null, 12], gust: [20, 21, null], from: [270, 270, 90] } }, hs = H.hours(f);
  assert.deepEqual(H.windAt(f, hs[0]), { from: 270, kmh: 10, gust: 20, said: 'Tuesday 22 December, 00:00' });
  assert.equal(H.windAt(f, hs[1]), null); assert.equal(H.windAt(f, hs[2]).gust, null);
});
test('the page asks for the map only through its line, under the hours', () => {
  const app = fs.readFileSync(path.join(SITE, 'app.js'), 'utf8');
  assert.match(app, /window\.LakeWind\.slot\(s\)/); assert.match(app, /onWind: w => \{ if \(window\.LakeWind\) window\.LakeWind\.setWind\(s\.id, w\); \}/);
  assert.match(plain(L.slot({ id: 'grasmere' })), /What the wind crosses on Grasmere/);
});
test('the radar view is there only where it held, matches each lake\'s points, and tells the windward shore from the other', () => {
  for (const k of L.CALM) { const l = L.read(doc(k)), c = L.readCalm(l, doc(`calm/${k}`)); assert.ok(c.pictures >= 100, k); assert.ok(c.v.every(v => v >= 0 && v <= 3), k); }
  assert.ok(!L.CALM.includes('buttermere') && !L.CALM.includes('frensham-great-pond'));
  const l = L.read(doc('windermere')), c = L.readCalm(l, doc('calm/windermere')), share = (deg, want) => { const w = l.points.map((_, p) => p).filter(p => L.value(l, 'water', p, deg) < 150 && L.third(c, p, deg)); return w.filter(p => L.third(c, p, deg) === want).length / w.length; };
  assert.ok(share(270, 1) > share(270, 3), 'under a west wind the water just off the west shore is calm more often than rough');
});
test('a forecast wind outside the checked speeds colours nothing', () => {
  assert.equal(L.calmHolds({ kmh: 8 }, false), false); assert.equal(L.calmHolds({ kmh: 22 }, false), true); assert.equal(L.calmHolds({ kmh: 60 }, false), false);
  assert.equal(L.calmHolds({ kmh: 8 }, true), true, 'a direction the reader chose carries no speed');
});
