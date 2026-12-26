// A place the Environment Agency rates Poor never shows a level under high, whatever the sewage forecast says. The
// ratings are read from the file the site is built from, so a new year's file with a class the pages do not know, or a
// place that has lost its rating, fails here before it is published.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const L = require('../src/dipcast/site/levels.js');

const RATINGS = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'raw', 'bathing_water_classifications.json'), 'utf8')).sites;
const DAYS = ['2026-12-26', '2026-12-27', '2026-12-28', '2026-12-29', '2026-12-30'];
const rated = Object.entries(RATINGS).filter(([, r]) => r.class);
// A dry week: every day low, nothing discharging, every overflow reporting.
const dry = (id, classification) => ({ id: `bw-${id}`, name: id, kind: 'river', source: 'designated', classification,
  upstream_summary: { overflows: 4 }, now: { risk: 0, label: 'low', discharging_upstream: 0, monitored_upstream: 4 },
  days: DAYS.map(date => ({ date, risk: 0.02, label: 'low', rain_available: true })) });
// The same place with no overflow upstream, so no daily forecast.
const noForecast = (id, classification) => ({ ...dry(id, classification), upstream_summary: { overflows: 0 }, now: null, days: [] });

L.setToday(DAYS[0]);

test('every rating in the file is one the levels know', () => {
  assert.ok(rated.length > 0);
  for (const [id, r] of rated) assert.ok(L.standingLevel(dry(id, r)).level, `${id}: ${r.class}`);
});

test('a dry week at a Poor water is high on every day and in its headline', () => {
  const poor = rated.filter(([, r]) => r.class === 'poor');
  assert.ok(poor.length > 0);
  for (const [id, r] of poor) {
    const s = dry(id, r);
    assert.ok(L.rank(L.level(s)) >= L.rank('high'), `${id}: ${L.level(s)}`);
    for (const d of s.days) assert.ok(L.rank(L.risk(s, d).level) >= L.rank('high'), `${id} on ${d.date}: ${L.risk(s, d).level}`);
    assert.ok(L.rank(L.level(noForecast(id, r))) >= L.rank('high'), `${id} with no forecast: ${L.level(noForecast(id, r))}`);
  }
});

test('the same dry week is low without the Poor rating, so the rating is what raises it', () => {
  const s = dry('x', { class: 'good', year: 2026 });
  assert.equal(L.level(s), 'low');
});
