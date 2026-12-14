// The Upstream tile's small line (docs/DESIGN.md, "A place's pages on a phone, checked together", 11 December 2026):
// a discharging overflow's filled ring is drawn last, so another overflow at the same distance cannot hide it. At Luss
// Bay three Strathblane overflows sit 32.9 km up; the one discharging came first and the two quiet rings covered it,
// under "1 discharging now".
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {prerender} = require('../scripts/prerender_preview.js');

const BUILT = '2026-12-11T21:37:00+00:00';
const DAYS = ['2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14', '2026-12-15'];
const spot = {id: 'loch-test', name: 'Luss Bay, a test', kind: 'lake', source: 'curated', lat: 56.1, lon: -4.64,
  upstream_summary: {overflows: 4}, location: {mode: 'lake'}, now: {label: 'low', discharging_upstream: 1, monitored_upstream: 4},
  contributors: [], assumptions: {max_upstream_km: 60, recent_spill_hours: 48}, flood_alerts: [], flow_state: null,
  weather: {days: DAYS.map(date => ({date, tmax: 4, sunrise: '08:40', sunset: '15:43'}))},
  days: DAYS.map(date => ({date, risk: 0.02, label: 'low', rain_48h_mm: 8}))};
const fed = '2026-12-11T20:00:21+00:00';
const ov = (id, km, status) => ({site_id: id, site_name: `Overflow ${id}`, company: 'Scottish Water', distance_km: km, has_live: true,
  status, data_state: 'live', feed_updated_at: fed, latest_event_end: status ? null : '2026-12-09T10:00:00Z'});

function upstreamFace(overflows) {
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-upface-'));
  try {
    for (const d of ['data/upstream', 'data/spot', 'preview']) fs.mkdirSync(path.join(site, d), {recursive: true});
    fs.writeFileSync(path.join(site, 'data', 'spots-lite.json'), JSON.stringify({generated_at: BUILT, build: {live_feeds: {polled_at: '2026-12-11 21:30:00+00:00'}},
      spots: [{...spot, detail_file: `spot/${spot.id}.json`}]}));
    fs.writeFileSync(path.join(site, 'data', 'spot', `${spot.id}.json`), JSON.stringify({id: spot.id, contributors: []}));
    fs.writeFileSync(path.join(site, 'data', 'upstream', `${spot.id}.json`), JSON.stringify({id: spot.id, overflows}));
    fs.writeFileSync(path.join(site, 'preview', 'hero-photos.json'), '{}');
    const html = prerender(site, '').spots[spot.id];
    const m = html.match(/data-sec="upstream"[^>]*>[\s\S]*?<p class="sec-said">([\s\S]*?)<\/p><div class="sec-body">/);
    assert.ok(m, 'the Upstream tile has a face');
    return m[1];
  } finally { fs.rmSync(site, {recursive: true, force: true}); }
}
const rings = f => [...f.matchAll(/<i class="(mr-[a-z]+)"(?: style="left:([\d.]+)%")?/g)].map(m => [m[1], m[2]]);

test('a discharging overflow at the same distance as quiet ones is drawn on top of them', () => {
  const f = upstreamFace([ov('A', 12.6, 0), ov('S1', 32.9, 1), ov('S2', 32.9, 0), ov('S3', 32.9, 0)]);
  assert.match(f.replace(/<[^>]+>/g, ' '), /1 discharging now/);
  const r = rings(f);
  assert.deepEqual(r.map(x => x[0]), ['mr-quiet', 'mr-quiet', 'mr-quiet', 'mr-spilling', 'mr-here'], 'every overflow drawn, the discharging one last before this place');
  const spill = r.find(x => x[0] === 'mr-spilling');
  assert.equal(r.filter(x => x[1] === spill[1]).length, 3, 'it shares its place on the line with the two quiet ones');
});

test('with none discharging the rings keep the line\'s order, nearest first', () => {
  const f = upstreamFace([ov('A', 12.6, 0), ov('B', 20, 0), ov('C', 40, 0)]);
  assert.match(f.replace(/<[^>]+>/g, ' '), /None discharging now/);
  const left = rings(f).filter(x => x[1]).map(x => Number(x[1]));
  assert.deepEqual(left, [...left].sort((a, b) => b - a), 'nearest (rightmost) first');
});
