// A link to a live webcam, first under "In the water" on a lake or river's page (preview/app.js, pnWebcam;
// docs/WEBCAMS-2026-12.md). The build writes the words, and only with DIPCAST_WEBCAMS on.
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {prerender} = require('../scripts/prerender_preview.js');

const SITE = path.join(__dirname, '../src/dipcast/site');
const BUILT = '2026-11-29T22:45:00+00:00';
const DAYS = ['2026-11-29', '2026-11-30', '2026-12-01', '2026-12-02', '2026-12-03'];

const spot = (extra = {}) => ({id: 'wharfe-test', name: 'River Wharfe, a test reach', kind: 'river', river: 'River Wharfe', source: 'curated',
  lat: 53.93, lon: -1.82, upstream_summary: {overflows: 12}, location: {mode: 'river'}, now: {label: 'low', discharging_upstream: 0, monitored_upstream: 12},
  contributors: [], assumptions: {max_upstream_km: 60, recent_spill_hours: 48}, flood_alerts: [], flow_state: null,
  weather: {days: DAYS.map(date => ({date, tmax: 8, sunrise: '07:40', sunset: '16:00'}))},
  days: DAYS.map(date => ({date, risk: 0.03, label: 'low', rain_48h_mm: 3})), ...extra});

function place(s, detail = {}) {
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-faces-'));
  try {
    for (const d of ['data/upstream', 'data/spot', 'preview']) fs.mkdirSync(path.join(site, d), {recursive: true});
    fs.writeFileSync(path.join(site, 'data', 'spots-lite.json'), JSON.stringify({generated_at: BUILT, build: {live_feeds: {polled_at: '2026-11-29 22:40:00+00:00'}}, spots: [{...s, detail_file: `spot/${s.id}.json`}]}));
    fs.writeFileSync(path.join(site, 'data', 'spot', `${s.id}.json`), JSON.stringify({id: s.id, contributors: [], ...detail}));
    fs.writeFileSync(path.join(site, 'data', 'upstream', `${s.id}.json`), JSON.stringify({id: s.id, overflows: []}));
    fs.writeFileSync(path.join(site, 'preview', 'hero-photos.json'), '{}');
    return prerender(site, '').spots[s.id];
  } finally { fs.rmSync(site, {recursive: true, force: true}); }
}
const CAM = {page: 'https://example.org/a?b=1&c=2', site: 'Example', value: 'Coniston Sailing Club',
  line: 'The lake and the jetty. Working when we checked on Sat 26 Dec.', button: 'Open the webcam'};
const water = html => (html.match(/<section class="w-inwater"[\s\S]*?<\/section>/) || [''])[0];

test('the row stands first in the water, a link and words only', () => {
  const w = water(place(spot(), {webcam: CAM}));
  assert.match(w, /<dl class="wl-conds n\d+"><div class="wl-cond k-webcam"><dt>Live webcam<\/dt><dd>Coniston Sailing Club</);
  assert.match(w, /href="https:\/\/example\.org\/a\?b=1&amp;c=2" target="_blank" rel="noopener noreferrer">Open the webcam</);
  assert.doesNotMatch(w.match(/k-webcam[\s\S]*?<\/div>/)[0], /<(img|iframe|video|script)/);
});

test('no camera, or an address that is not https, draws no row', () => {
  assert.doesNotMatch(place(spot()), /k-webcam/);
  assert.doesNotMatch(place(spot(), {webcam: {...CAM, page: 'javascript:alert(1)'}}), /k-webcam/);
});
