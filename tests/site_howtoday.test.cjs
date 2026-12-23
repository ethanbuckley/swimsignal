// How today compares on a place's page (src/dipcast/site/preview/howtoday.js; docs/HOW-TODAY-COMPARES-2026-12.md).
const test = require('node:test'), assert = require('node:assert'), fs = require('node:fs'), path = require('node:path');
const DIR = path.join(__dirname, '../src/dipcast/site/preview'), H = require(path.join(DIR, 'howtoday.js'));
const NOW = Date.parse('2026-12-21T12:00:00Z'), YRS = Array.from({ length: 20 }, (_, i) => 2006 + i);
const level = { v: .38, at: '2026-12-21T11:45:00Z', band: 'low', below: .06, lo: .41, hi: 1.2, years: YRS, days: 620, by_year: YRS.map((y, i) => [y, .5 + i / 40]), gauge: 'Ilkley', km: 1, water: 'river' };
const rain = { v: 141, to: '2026-12-18', by_year: YRS.map((y, i) => [y, 40 + i * 8]), wetter: 13, drier: 7, gauge: 'Silsden', km: 2.4 };
const temp = { v: 8, at: '2026-12-21T11:00:00Z', band: 'middle', lo: 4, hi: 9, years: [2017, 2019, 2020, 2021], days: 120, by_year: [[2017, 6], [2019, 7]], gauge: 'at Bures Mill', km: 10.9, way: 'downstream' };
const detail = (o = {}) => ({ how_today: { day: '2026-12-21', level, rain, lack: ['water temperature'], calendar: 'past/a.json', ...o } });
const text = h => h.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');

test('each comparison names its years and its word', () => {
  const r = H.htRows(detail({ temp }).how_today, NOW);
  assert.deepEqual(r.map(q => [q.key, q.fig, q.head]), [['level', '0.38 m', 'Lower than most'], ['rain', '141 mm', 'Wetter than 13 of 20 years'], ['temp', '8.0 °C', 'Middle range']]);
  assert.match(r[0].said, /9 in 10 days in the same weeks of 2006 to 2025/); assert.match(r[2].said, /4 years between 2017 and 2021/);
});
test('a dry month is said as drier, and a tie as neither', () => {
  assert.equal(H.htRows({ rain: { ...rain, wetter: 3, drier: 17 } }, NOW)[0].head, 'Drier than 17 of 20 years');
  assert.equal(H.htRows({ rain: { ...rain, wetter: 10, drier: 10 } }, NOW)[0].head, 'Middle of past years');
});
test('an old reading is not today: it goes, and with none left there is no section', () => {
  assert.deepEqual(H.htRows(detail().how_today, NOW + 25 * 36e5).map(q => q.key), ['rain']);
  assert.equal(H.slot(detail(), NOW + 8 * 864e5), ''); assert.equal(H.slot(null, NOW), ''); assert.equal(H.slot({}, NOW), '');
});
test('what is missing is said, and never as good', () => {
  const t = text(H.slot(detail(), NOW));
  assert.match(t, /No comparison here for water temperature: .* That is a gap, not a good sign\./);
  assert.doesNotMatch(text(H.slot(detail({ temp }), NOW)), /No comparison here/);
});
test('it gives no verdict, and does not say usual or normal', () => {
  const t = text(H.slot(detail({ temp }), NOW)), rest = t.replace('They say nothing about whether the water is clean or safe to swim in.', '');
  assert.notEqual(rest, t); assert.doesNotMatch(rest, /\b(safe|clean|usual|normal|risk|good|better|worse)\b/i);
});
test('the limits the season tiles gave are kept', () => {
  const t = text(H.slot(detail({ temp }), NOW));
  for (const w of [/not the depth of the water/, /10\.9 km downstream along the river/, /short record/, /not been checked/, /Open Government Licence v3\.0/, /two or three days late/]) assert.match(t, w);
});
test('the season tiles are left out only where this says the same', () => {
  assert.equal(H.covers(detail(), NOW, 'lake_season'), true); assert.equal(H.covers(detail(), NOW, 'water_season'), false);
  assert.equal(H.covers(detail({ temp }), NOW, 'water_season'), true); assert.equal(H.covers(detail(), NOW + 25 * 36e5, 'lake_season'), false);
  assert.match(fs.readFileSync(path.join(DIR, 'app.js'), 'utf8'), /HowToday\.covers\(got\.detail, now\(\), key\)/);
});
test('the chart says its figures in words, stays in its box, and leaves a gap for a missing year', () => {
  const h = H.htChart(H.htRows({ rain: { ...rain, by_year: [[2006, 40], [2008, 80]], wetter: 2, drier: 0 } }, NOW)[0]);
  assert.match(h, /aria-label="Now 141 mm\. By year, the same 30 days: lowest 2006, 40 mm; highest 2008, 80 mm\."/);
  assert.deepEqual([...h.matchAll(/<i data-say="[^"]+" style="left:([\d.]+)%/g)].map(m => m[1]), ['16.67', '83.33']);
  assert.deepEqual([...h.matchAll(/data-say="([^"]+)"/g)].map(m => m[1]), ['2006: 40 mm', '2008: 80 mm', 'Now: 141 mm']);
  for (const m of h.matchAll(/(?:bottom|height):([\d.-]+)%/g)) assert.ok(+m[1] >= 0 && +m[1] <= 100, m[0]);
});
test('names from a file are escaped', () => assert.doesNotMatch(H.slot(detail({ level: { ...level, gauge: '<img src=x>' } }), NOW), /<img/));

const months = (f, n = 12) => Object.fromEntries(YRS.map(y => [y, Array.from({ length: 12 }, (_, i) => (i < n ? [f(y, i), 30] : null))]));
const M = H.htMeasures({ day: '2026-12-21', rain: { gauge: 'Silsden', km: 2, months: { ...months((y, i) => 50 + i * 10), 2026: [...Array(11).fill([60, 30]), null] } }, temp: { gauge: 'Windermere', visits: true, months: { 2020: [null, null, null, null, [12, 3], ...Array(7).fill(null)] } } });
test('the calendar ranks months only from five years', () => {
  assert.match(H.htSeason(M[0]), /^Wettest in the middle year: December, 160 mm\. Driest: January, 50 mm\. From 20 or more years/);
  assert.equal(H.htSeason(M[1]), 'Too few years of records to rank the months.');
});
test('a month with no figure says why', () => {
  assert.match(H.htRead(M[0], 2026, 11, '2026-12-21'), /not over, so it has no total/); assert.match(H.htRead(M[0], 2026, 3, '2026-12-21'), /60 mm, from 30 days/);
  assert.match(H.htRead(M[1], 2020, 0, '2026-12-21'), /only May to September/); assert.match(H.htRead(M[1], 2020, 6, '2026-12-21'), /No record, or too few/);
});
test('the table opens with six years, marks a gap apart from a low month, and can show all', () => {
  const t = H.htTable(M[0], '2026-12-21', false);
  assert.equal((t.match(/scope="row"/g) || []).length, 6); assert.match(t, /Show all 21 years, from 2006/); assert.match(t, /class="ahead"/);
  assert.equal((H.htTable(M[0], '2026-12-21', true).match(/scope="row"/g) || []).length, 21); assert.match(H.htTable(M[1], '2026-12-21', false), /class="gap"/);
});
test('the styles use the page\'s own colours, and none of a level\'s', () => {
  const css = fs.readFileSync(path.join(DIR, 'howtoday.css'), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
  assert.doesNotMatch(css, /--(low|moderate|high|veryhigh|k-|t-)/); assert.deepEqual([...css.matchAll(/#[0-9a-f]{3,8}\b/gi)].map(m => m[0]), ['#fff']);
});
