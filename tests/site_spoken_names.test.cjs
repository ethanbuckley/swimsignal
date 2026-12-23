// A link's spoken name starts with the words shown on it, so that voice control can find it (docs/DESIGN.md,
// "Spoken names match the words shown").
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const src = fs.readFileSync(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview', 'app.js'), 'utf8');
const line = src.split('\n').find(l => l.startsWith('const daySaid = '));
const P = { headDay: d => (d === '2026-12-23' ? 'today' : 'other'), tabName: () => 'Thu', longDate: d => (d === '2026-12-23' ? 'Wednesday 23 December' : 'Thursday 24 December') };
const daySaid = new Function('P', `${line}; return daySaid;`)(P);

test('a day is said as it is shown, then its month', () => {
  assert.equal(daySaid('2026-12-24'), 'Thu 24 December');
  assert.equal(daySaid('2026-12-23'), 'Today 23 December');
});

test('the day links and the compare button use the words they show', () => {
  assert.equal((src.match(/daySaid\(/g) || []).length, 4);   // Plan, the map, a search's days, a place's five days
  assert.ok(!src.includes('aria-label="Show the list for'));
  assert.ok(src.includes("aria-label=\"${on ? 'Comparing' : 'Compare'} ${esc(s.name)}\""));
});
