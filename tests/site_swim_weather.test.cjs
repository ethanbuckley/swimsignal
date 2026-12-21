// The swimming-weather prototype (prototypes/swim-weather-2026-12, docs/SWIM-WEATHER-2026-12.md).
// On its own: node --test tests/site_swim_weather.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { join } = require('node:path');

const DIR = join(__dirname, '../prototypes/swim-weather-2026-12');
const H = require(join(DIR, 'swim-hours.js')), L = require(join(DIR, 'lake-wind.js')), B = require(join(DIR, 'buoys.js'));
const read = f => JSON.parse(fs.readFileSync(join(DIR, 'data', f), 'utf8'));
const doc = read('forecast.json'), lakes = read('lakes.json').map(l => read(`${l.id}.json`)), buoys = read('buoys.json');
const plain = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
const sun = (p, h) => p.light.find(x => x.date === H.days(doc).find(d => d.hours.some(y => y.i === h.i)).day);
const kinds = html => [...html.matchAll(/data-t="([^"]+)"/g)].map(m => m[1]);

test('the hours follow UK clocks, in summer too', () => {
  assert.equal(H.hours({ start: '2026-07-01T09:00Z', hours: 2 })[0].clock, '10:00');
  assert.equal(H.hours({ start: '2026-12-22T09:00Z', hours: 2 })[0].clock, '09:00');
  assert.equal(H.days(doc).reduce((n, d) => n + d.hours.length, 0), doc.hours);
});
test('three forecast runs are counted, never turned into a percentage', () => {
  assert.match(H.runsSaid(33), /1 of 3/);
  assert.match(H.runsSaid(0), /none of 3/i);
  assert.equal(/%/.test([0, 33, 67, 100].map(H.runsSaid).join(' ')), false);
});
test('every card says whether it is a forecast, a measurement or an estimate', () => {
  const hs = H.hours(doc);
  doc.places.forEach(p => hs.forEach((h, i) => {
    const html = H.cards(p, h, sun(p, h)), cards = (html.match(/class="sw-card"/g) || []).length;
    assert.ok(cards >= 5, p.id); assert.equal(kinds(html).length, cards);
    kinds(html).forEach(k => assert.ok(['Forecast', 'Measured', 'Estimate', 'Worked out'].includes(k), k));
    assert.equal(/undefined|NaN|null/.test(html), false, `${p.id} hour ${i}`);
  }));
});
test('a missing figure is said as missing, never drawn as nought', () => {
  const p = structuredClone(doc.places[0]); for (const k of Object.keys(p.hourly)) p.hourly[k] = p.hourly[k].map(() => null);
  const html = H.cards(p, H.hours(doc)[5], null);
  assert.match(plain(html), /not known|no forecast/i); assert.equal(/\b0 mph|\bNone\b/.test(plain(html)), false);
  const none = H.chart(p, H.days(doc)[1], null, 700).svg; assert.equal(/NaN|undefined|null|Infinity|None forecast/.test(none), false); assert.match(none, /Not known in these hours/);
  const one = structuredClone(doc.places[0]); one.hourly.rain = one.hourly.rain.map((v, i) => (i === 10 ? null : 0)); assert.match(H.chart(one, H.days(doc)[1], null, 700).svg, /A \? marks an hour not known/);
});
test('the sea temperature is the one for the day picked, or not known', () => {
  const beach = { water: { kind: 'model', km: 1, days: [['2026-12-21', 11], ['2026-12-22', 9]] } };
  assert.equal(H.waterSaid(beach, '2026-12-22').v, 'About 9°'); assert.equal(H.waterSaid(beach, '2026-12-25').v, 'Not known');
});
test('only the beach has waves and a tide', () => {
  doc.places.forEach(p => { const t = plain(H.cards(p, H.hours(doc)[12], null)); assert.equal(/Waves/.test(t), p.kind === 'beach', p.id); assert.equal(/Tide/.test(t), p.kind === 'beach', p.id); });
});
test('a point between two directions takes a figure between theirs', () => {
  const l = L.read(lakes[0]), s = l.every_deg, a = L.value(l, 'water', 3, 0), b = L.value(l, 'water', 3, s);
  assert.ok(Math.abs(L.value(l, 'water', 3, s / 2) - (a + b) / 2) < 1e-9);
  assert.equal(L.value(l, 'water', 3, 360), a); assert.equal(L.value(l, 'water', 3, -s), L.value(l, 'water', 3, 360 - s));
});
test('across Windermere, a west wind has more water behind it on the east shore than on the west', () => {
  const l = L.read(lakes.find(x => x.id === 'windermere')), at = n => L.spotIndex(l, l.spots.find(s => s.name.includes(n)).id);
  assert.ok(L.value(l, 'water', at('Millerground'), 270) > 1000); assert.ok(L.value(l, 'water', at('Lakeside'), 270) < 100);
  assert.ok(L.value(l, 'water', at('Lakeside'), 90) > L.value(l, 'water', at('Lakeside'), 270));
});
test('a tap off the lake picks nothing', () => {
  const l = L.read(lakes[0]), [x, y] = l.points[10];
  assert.equal(L.nearest(l, x + 5, y), 10); assert.equal(L.nearest(l, -9999, -9999), -1);
});
test('the lake words give shapes only: no speed, no waves, no verdict', () => {
  for (const raw of lakes) { const l = L.read(raw); for (let p = 0; p < l.count + l.spots.length; p += 7) for (let d = 0; d < 360; d += 45) { const s = L.said(l, p, d); assert.equal(/mph|wave|safe|shelter|calm|NaN|undefined/i.test(s.water + s.land), false, s.water + s.land); } }
});
test('the buoy words match their figures, and a failure is said', () => {
  const by = n => buoys.lakes.find(l => l.name.startsWith(n));
  assert.match(B.verdict(by('Bassenthwaite')), /wrong way round/); assert.match(B.verdict(by('Windermere')), /well/);
  assert.match(B.said(by('Bassenthwaite')), /147% from the south east/);
});
test('the page is marked as a demonstration and kept out of search', () => {
  const h = fs.readFileSync(join(DIR, 'index.html'), 'utf8');
  assert.match(h, /name="robots" content="noindex"/); assert.match(h, /not a live page/); assert.match(h, /Do not use it to decide on a swim/);
  assert.equal(/https?:\/\/(?!doi\.org)/.test(h), false);
});
