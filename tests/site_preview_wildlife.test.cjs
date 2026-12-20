// Wildlife recorded nearby on a place's page (docs/DESIGN.md, "Wildlife recorded nearby", 20 December 2026): the build
// makes the face and the sheet (src/dipcast/wildlife.py); the page folds them into a tile, and only a section the
// build made is ever shown.
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {prerender} = require('../scripts/prerender_preview.js');

const BUILT = '2026-12-20T11:00:00+00:00';
const DAYS = ['2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24'];
const spot = (extra = {}) => ({id: 'wharfe-test', name: 'River Wharfe, a test reach', kind: 'river', river: 'River Wharfe', source: 'curated',
  lat: 54.05, lon: -1.95, upstream_summary: {overflows: 3}, location: {mode: 'river'}, now: {label: 'low', discharging_upstream: 0, monitored_upstream: 3},
  contributors: [], assumptions: {max_upstream_km: 60, recent_spill_hours: 48}, flood_alerts: [], flow_state: null,
  days: DAYS.map(date => ({date, risk: 0.03, label: 'low', rain_48h_mm: 3})), ...extra});
const W = {month: 12,
  face: '<span class="fig-k">Species recorded nearby</span><span class="fig">412</span><span class="say">Grey Wagtail, Brown Trout and Alder are among the most recorded. Records from 2000 to Aug 2026, not a live count.</span>',
  html: '<section class="theplace wildlife" id="wildlife" aria-labelledby="wildlife-h"><h2 id="wildlife-h">Wildlife recorded nearby</h2>\n<p>Plants and animals that people have recorded.</p>\n</section>'};

function place(s, detail = {}) {
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-wl-'));
  try {
    for (const d of ['data/upstream', 'data/spot', 'preview']) fs.mkdirSync(path.join(site, d), {recursive: true});
    fs.writeFileSync(path.join(site, 'data', 'spots-lite.json'), JSON.stringify({generated_at: BUILT, build: {live_feeds: {polled_at: '2026-12-20 10:55:00+00:00'}}, spots: [{...s, detail_file: `spot/${s.id}.json`}]}));
    fs.writeFileSync(path.join(site, 'data', 'spot', `${s.id}.json`), JSON.stringify({id: s.id, contributors: [], ...detail}));
    fs.writeFileSync(path.join(site, 'data', 'upstream', `${s.id}.json`), JSON.stringify({id: s.id, overflows: []}));
    fs.writeFileSync(path.join(site, 'preview', 'hero-photos.json'), '{}');
    return prerender(site, '').spots[s.id];
  } finally { fs.rmSync(site, {recursive: true, force: true}); }
}
const tileOf = html => { const m = html.match(/data-sec="wildlife"[\s\S]*?<\/section>/); return m ? m[0] : null; };
const words = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

test('the tile shows the build\'s face and folds its section into the sheet', () => {
  const t = tileOf(place(spot(), {wildlife: W}));
  assert.ok(t, 'a tile');
  assert.match(words(t), /Species recorded nearby 412 Grey Wagtail, Brown Trout and Alder are among the most recorded\. Records from 2000 to Aug 2026, not a live count\./);
  assert.match(t, /Plants and animals that people have recorded/);
});

test('no tile without the field, for an unlisted place, or for html the build did not make', () => {
  assert.equal(tileOf(place(spot(), {})), null);
  assert.equal(tileOf(place(spot({unlisted: true}), {wildlife: W})), null);
  assert.equal(tileOf(place(spot(), {wildlife: {...W, html: '<script>x()</script>'}})), null);
});

// The water temperature for the time of year (src/dipcast/water_season.py): shown only while its reading is under 24
// hours old at the page's clock.
const WS = (at) => ({observed_at: at, face: '<span class="fig-k">Against the same weeks in past years</span><span class="fig words">Warmer</span><span class="say">9.1 °C measured at Bures Mill at 11:01.</span>',
  html: '<section class="theplace wseason" id="wseason" aria-labelledby="wseason-h"><h2 id="wseason-h">Water temperature for the time of year</h2><p>x</p></section>'});
const seasonOf = html => { const m = html.match(/data-sec="wseason"[\s\S]*?<\/section>/); return m ? m[0] : null; };

test('the time-of-year tile shows a fresh reading and drops a stale one', () => {
  assert.match(words(seasonOf(place(spot(), {water_season: WS('2026-12-20T10:01:00Z')}))), /Water temperature for the time of year Against the same weeks in past years Warmer 9\.1 °C measured at Bures Mill/);
  assert.equal(seasonOf(place(spot(), {water_season: WS('2026-12-18T10:01:00Z')})), null);
  assert.equal(seasonOf(place(spot(), {})), null);
});

// The lake level for the time of year (water_season.lake_block): its own tile, by the same rules.
const LS = (at) => ({observed_at: at, face: '<span class="fig-k">Against the same weeks in past years</span><span class="fig words">Middle range</span><span class="say">0.98 m on the gauge at Far Sawrey at 16:30.</span>',
  html: '<section class="theplace wseason lseason" id="lseason" aria-labelledby="lseason-h"><h2 id="lseason-h">Lake level for the time of year</h2><p>x</p></section>'});
const lakeOf = html => { const m = html.match(/data-sec="lseason"[\s\S]*?<\/section>/); return m ? m[0] : null; };

test('the lake level tile shows a fresh reading, drops a stale one, and stands beside the water temperature', () => {
  assert.match(words(lakeOf(place(spot(), {lake_season: LS('2026-12-20T10:30:00Z')}))), /Lake level for the time of year Against the same weeks in past years Middle range 0\.98 m on the gauge at Far Sawrey/);
  assert.equal(lakeOf(place(spot(), {lake_season: LS('2026-12-18T10:30:00Z')})), null);
  assert.equal(lakeOf(place(spot(), {lake_season: {...LS('2026-12-20T10:30:00Z'), html: '<section class="theplace wseason"><script>x()</script></section>'}})), null);
  const both = place(spot(), {lake_season: LS('2026-12-20T10:30:00Z'), water_season: WS('2026-12-20T10:01:00Z')});
  assert.ok(lakeOf(both) && seasonOf(both));
});
