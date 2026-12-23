// Beaches through the site (docs/DESIGN.md, 23 December 2026): waves by date, and saved waters kept apart from the spots.
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const DIR = path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview');
const P = require(path.join(DIR, 'model.js')), JS = fs.readFileSync(path.join(DIR, 'app.js'), 'utf8');
const waves = { days: ['2026-12-23', '2026-12-24'], waters: { hove: [1.1, 0.02], half: [0.4] } };

test('a wave is given only for a day and a water the file has', () => {
  assert.equal(P.seaWaves(waves, 'hove', '2026-12-23'), 1.1); assert.equal(P.seaWaves(waves, 'hove', '2026-12-24'), 0.02);
  assert.equal(P.seaWaves(waves, 'hove', '2026-12-25'), null, 'past tomorrow, or an old copy');
  assert.equal(P.seaWaves(waves, 'half', '2026-12-24'), null); assert.equal(P.seaWaves(waves, 'lake', '2026-12-23'), null);
  assert.equal(P.seaWaves(null, 'hove', '2026-12-23'), null); assert.equal(P.seaWaves({}, 'hove', '2026-12-23'), null);
});

test('no figure is nothing said, never flat water', () => {
  assert.equal(P.seaSaid(null), ''); assert.equal(P.seaSaid(1.1), 'Waves about 1.1 m'); assert.equal(P.seaSaid(0.02), 'Hardly any waves');
});

test('saved waters never reach the list the alert service is sent', () => {
  const keep = JS.match(/const WATERS_KEY[\s\S]*?\nfunction savedWatersHtml/)[0];
  assert.match(keep, /'swimsignal\.waters'/); assert.doesNotMatch(keep, /dipcast\.saved|push|fetch/);
});

test('waves carry no level colour, and their note says whose they are and that they are not advice', () => {
  const line = JS.match(/const seaLine = .*\n.*/)[0], note = JS.match(/const seaNote = .*/)[0];
  assert.doesNotMatch(line, /lv-|risk|safe/); assert.match(note, /Copernicus Marine Service Information/); assert.match(note, /not advice on whether to swim/);
});

test("the map's preview of a beach: the next high water today, the first on another day, and none made up", () => {
  const at = s => Date.parse(s) / 1000, highs = ['2026-12-23T01:10Z', '2026-12-23T13:40Z', '2026-12-24T02:05Z', '2026-12-24T14:30Z'].map(at), now = Date.parse('2026-12-23T11:30Z');
  assert.equal(P.nextHigh(highs, '2026-12-23', now), '13:40'); assert.equal(P.nextHigh(highs, '2026-12-24', now), '02:05');
  assert.equal(P.nextHigh(highs, '2026-12-23', Date.parse('2026-12-23T14:00Z')), null); assert.equal(P.nextHigh(undefined, '2026-12-23', now), null);
});

test('overflows near a beach are a count of the monitors that report, and an old reading says nothing', () => {
  const to = Date.parse('2026-12-23T11:29Z') / 1000, now = Date.parse('2026-12-23T11:40Z');
  assert.deepEqual(P.spillsNear([3, 11, 11, to], now), ['Overflows, 48 hours to 11:29', '3 of 11 spilled']);
  assert.deepEqual(P.spillsNear([0, 3, 7, to], now)[1], 'None of 3 spilled, 4 not reporting');
  assert.equal(P.spillsNear([0, 0, 7, to], now), null); assert.equal(P.spillsNear(undefined, now), null);
  assert.equal(P.spillsNear([3, 11, 11, to], now + 7 * 3600e3), null);
});

test('a beach leads with official advice and what is known, with no level and no level colour', () => {
  const quick = JS.match(/function beachQuick[\s\S]*?\n}/)[0], figs = JS.match(/function beachFigs[\s\S]*?\n}/)[0], facts = JS.match(/function beachFacts[\s\S]*?\n}/)[0];
  assert.ok(quick.indexOf('beachAdvice') < quick.indexOf('beachFigs') && quick.indexOf('beachFigs') < quick.indexOf('beachFacts'));
  assert.doesNotMatch(quick + figs + facts, /lv-|wlWord|P\.cls|risk/);
});
