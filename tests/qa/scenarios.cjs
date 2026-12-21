// Synthetic forecasts for the quality tests: hard cases a real forecast only sometimes holds.
// Each one is the smoke fixture's River Thames at Henley (tests/fixtures/smoke/data) with one thing changed, so it has
// every field a published spot has. Nothing here is real: the ids start "qa-" and the names say so.
// Used by tests/site_qa_scenarios.test.cjs (Node, every pull request) and tests/qa/run.mjs (real browsers).
'use strict';
const fs = require('node:fs');
const path = require('node:path');

const DATA = path.join(__dirname, '../fixtures/smoke/data');
const published = (file = 'spots-lite.json') => JSON.parse(fs.readFileSync(path.join(DATA, file), 'utf8'));
const clone = x => JSON.parse(JSON.stringify(x));

const RISK = { low: 0.03, moderate: 0.2, high: 0.5, 'very high': 0.85 };
const day = (d, label) => ({ ...d, label, risk: label ? RISK[label] : null, band: label ? { low: RISK[label], high: RISK[label] } : null,
  expected_spilling_overflows: label ? (label === 'low' ? 0.1 : 6) : null, rain_48h_mm: label ? d.rain_48h_mm : null,
  p_ecoli_gt900: null, risk_from_later_spills: 0, source: undefined });
// The same day levels on all five days; a null is a day the forecast gives no level for.
const days = (s, labels) => s.days.map((d, i) => day(d, labels[i]));
const quiet = s => ({ ...s.now, risk: 0.01, label: 'low', discharging_upstream: 0, recent_upstream: 0 });

function scenarios() {
  const doc = published();
  const base = doc.spots.find(s => s.id === 'thames-henley');
  const today = doc.generated_at.slice(0, 10);
  const make = (id, name, change) => {
    const s = clone(base);
    Object.assign(s, { id, name, algae: undefined, lab_sample: undefined, ecoli_typical: undefined, official: undefined, now: quiet(s) });
    s.days = days(s, ['low', 'low', 'low', 'low', 'low']);
    change(s);
    return s;
  };
  const list = [
    make('qa-restricted', 'QA restricted water (made up)', s => {
      s.official = [{ line: 'Advice against bathing: pollution incident (made-up test notice)', publisher: 'Environment Agency', state: 'checked',
        checked: today, since: today, restricts: true, link: 'https://environment.data.gov.uk/bwq/profiles/' }];
    }),
    make('qa-late-high', 'QA late high water (made up)', s => { s.days = days(s, [null, null, 'low', 'high', 'very high']); }),
    make('qa-stale-gauge', 'QA stale gauge water (made up)', s => {
      s.river_state = { ...s.river_state, stale: true, observed_at: '2026-11-01T06:00:00Z', age_hours: 110 };
      s.days = days(s, ['high', 'high', 'moderate', 'low', 'low']);
      s.days[0].rain_48h_mm = 42;
    }),
    make('qa-no-sample', 'QA never sampled water (made up)', s => { delete s.classification; delete s.water_body; delete s.ecoli_scope; delete s.water_temp_est; }),
    make('qa-conflict', 'QA spilling now water (made up)', s => {
      s.now = { ...s.now, risk: 0.9, label: 'very high', discharging_upstream: 3 };
    }),
    make('qa-blind', 'QA silent monitors water (made up)', s => {
      s.now = { ...s.now, monitored_upstream: 0, monitored_weight: 0, quiet_by_feed: [], feed_down: ['Thames Water'],
        feed_down_upstream: s.upstream_summary.with_live_feed };
    }),
    make('qa-long-name', 'QA Llanfairpwllgwyngyllgogerychwyrndrobwllllantysiliogogogoch bathing place below the old packhorse bridge (made up)', s => {
      s.river = 'Afon Llanfairpwllgwyngyllgogerychwyrndrobwll'; delete s.weather; delete s.river_state;
    }),
  ];
  return { doc, list, base };
}

// A published forecast with the scenarios added to it: spots-lite.json, or spots.json (the organisers' pages read it).
function withScenarios(file = 'spots-lite.json') {
  const { list } = scenarios(), doc = published(file);
  return { ...doc, spots: [...doc.spots, ...list], n: doc.spots.length + list.length };
}

module.exports = { DATA, published, scenarios, withScenarios };
