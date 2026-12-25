// A place's page says when its flood warnings were not checked (docs/DESIGN.md, "A flood check that failed says so").
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {prerender} = require('../scripts/prerender_preview.js');

const DAYS = ['2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24'];
const spot = (extra = {}) => ({id: 'wharfe-test', name: 'River Wharfe, a test reach', kind: 'river', river: 'River Wharfe', source: 'curated', area: 'Yorkshire',
  lat: 54.05, lon: -1.95, upstream_summary: {overflows: 3}, location: {mode: 'river'}, now: {label: 'low', discharging_upstream: 0, monitored_upstream: 3},
  contributors: [], assumptions: {max_upstream_km: 60, recent_spill_hours: 48}, flood_alerts: [], flow_state: null,
  days: DAYS.map(date => ({date, risk: 0.03, label: 'low', rain_48h_mm: 3})), ...extra});

function place(s) {
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-fl-'));
  try {
    for (const d of ['data', 'preview']) fs.mkdirSync(path.join(site, d), {recursive: true});
    fs.writeFileSync(path.join(site, 'data', 'spots-lite.json'), JSON.stringify({generated_at: '2026-12-20T11:00:00+00:00', build: {live_feeds: {polled_at: '2026-12-20 10:55:00+00:00'}}, spots: [s]}));
    fs.writeFileSync(path.join(site, 'preview', 'hero-photos.json'), '{}');
    return prerender(site, '').spots[s.id];
  } finally { fs.rmSync(site, {recursive: true, force: true}); }
}
const said = s => [...place(s).matchAll(/<p class="meta flood-not">([\s\S]*?)<\/p>/g)].map(m => m[1].replace(/<[^>]+>/g, ''));

test('a check that failed, or an alert that could not be matched, has one quiet line outside the answer', () => {
  assert.deepEqual(said(spot({flood_alerts: null})), ['Flood warnings not checked for this forecast. See the Environment Agency.']);
  assert.equal(said(spot({flood_alerts_unmatched: 1})).length, 1);
  assert.match(said(spot({flood_alerts_unmatched: 1}))[0], /^A flood alert or warning is in force that could not be matched to this spot\./);
  const html = place(spot({flood_alerts: null}));
  assert.ok(html.indexOf('flood-not') > html.indexOf('In the water'));
});

test('a check that was answered says nothing more, whether or not an alert is in force', () => {
  assert.deepEqual(said(spot()), []);
  assert.deepEqual(said(spot({flood_alerts: [{severity: 'Flood alert', area: 'Upper River Wharfe'}]})), []);
});

test('Scotland, which the Environment Agency does not cover, sends the reader to SEPA whatever the Agency answered', () => {
  for (const flood_alerts of [null, []]) assert.deepEqual(said(spot({area: 'Scotland', flood_alerts})), ['Flood warnings are not checked for places in Scotland. See SEPA.']);
});
