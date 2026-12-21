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
const PARTS = (p, h) => ({ hour: H.atHour(doc, p, h), day: H.allDay(p, h), latest: H.latest(p) });
test('every card says what kind of figure it is, at every hour of six days', () => {
  assert.ok(doc.hours >= 144); assert.ok(H.days(doc).some(d => /Saturday/.test(d.long) && d.hours.some(h => h.clock === '08:00')));
  doc.places.forEach(p => H.hours(doc).forEach(h => {
    const x = PARTS(p, h), html = x.hour + x.day + x.latest;
    assert.equal(/undefined|NaN|null|Infinity/.test(html), false, `${p.id} hour ${h.i}`);
    kinds(x.hour).forEach(k => assert.ok(['Forecast', 'Estimate'].includes(k), k)); kinds(x.latest).forEach(k => assert.ok(['Reported', 'Official', 'Measured'].includes(k), k));
  }));
});
test('spills: the forecast is for a whole day and never among the hour\'s figures', () => {
  const p = doc.places[0], h = H.hours(doc).find(x => x.day === p.spill_days[1].date), t = plain(H.atHour(doc, p, h) + H.chart(doc, p).svg);
  assert.equal(/spill|sewage/i.test(t), false); assert.match(plain(H.allDay(p, h)), /Sewage spills Forecast (Low|Moderate|High|Very high) risk/i);
  assert.equal(H.spillSaid(p, '2027-01-30').v, 'Not made yet'); assert.equal(H.spillSaid({ kind: 'beach' }, h.day).v, 'None made here');
  assert.match(H.spillSaid({ spill_days: [{ date: 'd', label: 'low', likeliest: { p: 0.763, name: 'A' } }] }, 'd').note, /A, 76% chance/);
});
test('spill reports: a monitor with no reading is not known, never quiet', () => {
  const r = o => H.reportsSaid({ spills: { where: 'upstream', window_h: 48, overflows: 3, reading: 3, list: [], ...o } });
  assert.equal(r({}).v, 'None discharging'); assert.equal(r({ reading: 2 }).v, 'None known to be discharging'); assert.match(r({ reading: 2 }).note, /1 not known/);
  assert.equal(r({ reading: 0 }).v, 'Not known'); assert.equal(H.reportsSaid({}).v, 'Not known');
  assert.equal(r({ list: [{ name: 'A', start: '2026-12-21T07:00Z', end: null }] }).v, '1 discharging');
});
test('official advice: a notice is shown first, and an unread list is never said to be empty', () => {
  assert.equal(H.adviceSaid({ warnings: { bathing: { state: 'unread', link: 'https://x' } } }).v, 'Not read');
  assert.equal(H.adviceSaid({ warnings: { bathing: null } }), null);
  const p = doc.places.find(x => (x.warnings.bathing || {}).state === 'notice'); assert.match(H.adviceSaid(p).note, /advice against bathing/);
  assert.equal(H.floodSaid({ warnings: { flood: null } }).v, 'Not known');
  assert.equal(/<img|onerror=x>/.test(H.latest({ warnings: { flood: [{ severity: '<img>', area: '<img>', raised: '2026-12-21T07:00Z', url: 'javascript:1' }], bathing: null } })), false);
});
test('a missing figure is said as missing, never drawn as nought', () => {
  const p = structuredClone(doc.places.at(-1)); for (const k of Object.keys(p.hourly)) p.hourly[k] = p.hourly[k].map(() => null); p.waves.height = p.waves.height.map(() => null); p.tide.times = [];
  const t = plain(H.atHour(doc, p, H.hours(doc)[5])); assert.equal((t.match(/Not known/g) || []).length, 6); assert.equal(/\b0 mph|\bNone /.test(t.replace(/runs.*?hour/g, '')), false);
  const c = H.chart(doc, p); assert.equal(/NaN|undefined|null|Infinity/.test(c.svg + c.side), false); assert.ok((c.svg.match(/sw-gap/g) || []).length >= doc.hours * 5);
});
test('later hours say that their rain is an average, and that UV is not known by the hour', () => {
  const p = doc.places[0], hs = H.hours(doc), t = i => plain(H.atHour(doc, p, hs[i]));
  assert.doesNotMatch(t(doc.coarse_from - 1), /averaged/); assert.match(t(doc.coarse_from), /averaged over three hours/); assert.equal(p.hourly.uv[doc.coarse_from], null);
});
test('the water is the figure for the day picked, or not known', () => {
  const beach = { water: { kind: 'model', km: 1, days: [['2026-12-21', 11], ['2026-12-22', 9]] } }, lake = { water: { kind: 'estimate', temp_c: 6, date: '2026-12-21', within_c: 2 } };
  assert.equal(H.waterSaid(beach, '2026-12-22').v, 'About 9°'); assert.equal(H.waterSaid(beach, '2026-12-25').v, 'Not known');
  assert.equal(H.waterSaid(lake, '2026-12-21').v, 'About 6°'); assert.equal(H.waterSaid(lake, '2026-12-22').v, 'Not known');
});
test('only the beach has waves and a tide', () => {
  doc.places.forEach(p => { const t = plain(H.atHour(doc, p, H.hours(doc)[12])); assert.equal(/Waves/.test(t), p.kind === 'beach', p.id); assert.equal(/Tide/.test(t), p.kind === 'beach', p.id); });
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
