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
