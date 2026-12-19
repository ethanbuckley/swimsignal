// Rain day by day on a place's page (docs/DESIGN.md, "Rain day by day on a place's page", 19 December 2026): a tile
// led by the last 7 days' estimated rain, the days as columns (past dark, forecast lighter, the fetch as a line), and a
// sheet with each day's total, the catchment's where the build gives one, what the figures are and the credit.
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {prerender} = require('../scripts/prerender_preview.js');

const BUILT = '2026-12-19T11:00:00+00:00';
const DAYS = ['2026-12-19', '2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23'];
const spot = (extra = {}) => ({id: 'wharfe-test', name: 'River Wharfe, a test reach', kind: 'river', river: 'River Wharfe', source: 'curated',
  lat: 54.05, lon: -1.95, upstream_summary: {overflows: 3}, location: {mode: 'river'}, now: {label: 'low', discharging_upstream: 0, monitored_upstream: 3},
  contributors: [], assumptions: {max_upstream_km: 60, recent_spill_hours: 48}, flood_alerts: [], flow_state: null,
  days: DAYS.map(date => ({date, risk: 0.03, label: 'low', rain_48h_mm: 3})), ...extra});
const TL = (extra = {}) => ({rule: 'rain-days-v1', fetched_at: '2026-12-19T10:30:00+00:00', days: [
  {date: '2026-12-12', fallen: 4.2}, {date: '2026-12-13', fallen: 0}, {date: '2026-12-14', fallen: 0.4}, {date: '2026-12-15', fallen: 6},
  {date: '2026-12-16', fallen: 2.1}, {date: '2026-12-17', fallen: 0}, {date: '2026-12-18', fallen: 5.3},
  {date: '2026-12-19', fallen: 1.2, ahead: 3.4}, {date: '2026-12-20', ahead: 8.6}, {date: '2026-12-21', ahead: 0.2},
  {date: '2026-12-22', ahead: 0}, {date: '2026-12-23', ahead: 1.1}], ...extra});

function place(s, detail = {}) {
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-rd-'));
  try {
    for (const d of ['data/upstream', 'data/spot', 'preview']) fs.mkdirSync(path.join(site, d), {recursive: true});
    fs.writeFileSync(path.join(site, 'data', 'spots-lite.json'), JSON.stringify({generated_at: BUILT, build: {live_feeds: {polled_at: '2026-12-19 10:55:00+00:00'}}, spots: [{...s, detail_file: `spot/${s.id}.json`}]}));
    fs.writeFileSync(path.join(site, 'data', 'spot', `${s.id}.json`), JSON.stringify({id: s.id, contributors: [], ...detail}));
    fs.writeFileSync(path.join(site, 'data', 'upstream', `${s.id}.json`), JSON.stringify({id: s.id, overflows: []}));
    fs.writeFileSync(path.join(site, 'preview', 'hero-photos.json'), '{}');
    return prerender(site, '').spots[s.id];
  } finally { fs.rmSync(site, {recursive: true, force: true}); }
}
const face = html => { const m = html.match(/data-sec="raindays"[^>]*>[\s\S]*?<p class="sec-said">([\s\S]*?)<\/p><div class="sec-body">/); return m ? m[1] : null; };
const sheet = html => { const m = html.match(/data-sec="raindays"[\s\S]*?<div class="sec-body">([\s\S]*?)<\/section>/); return m ? m[1] : null; };
const words = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

test('the tile leads with the last 7 days, estimated, then the forecast in one sentence', () => {
  const f = face(place(spot(), {rain_timeline: TL()}));
  assert.equal(words(f), 'Rain here, last 7 days 18 mm Estimated Forecast Estimated by a weather model, not measured. Forecast: 13 mm from now to Wednesday, most on Sunday.');
});

test('the columns: past dark, forecast lighter, today both, and the fetch as a line in today', () => {
  const f = face(place(spot(), {rain_timeline: TL()}));
  assert.equal((f.match(/class="rd-col /g) || []).length, 12);
  assert.equal((f.match(/rd-col past/g) || []).length, 7);
  assert.equal((f.match(/rd-col ahead/g) || []).length, 4);
  assert.match(f, /rd-col today"><span class="rd-bar"><i class="rd-ahead"[^>]*><\/i><i class="rd-fallen"[^>]*><\/i><i class="rd-now" style="left:44%">/);
  assert.match(f, /<span class="rd-cap" aria-hidden="true"><span style="width:62%">Estimated<\/span><span>Forecast<\/span><\/span>/);   // (7 + 10.5 \/ 24) of 12 days
  assert.match(f, /role="img" aria-label="Rain each day\. Saturday 12: 4 mm estimated; Sunday 13: 0 mm estimated; Monday 14: 0\.4 mm estimated; /);
  assert.match(f, /Saturday 19: 1 mm estimated, then 3 mm forecast; Sunday 20: 9 mm forecast;/);
});

test('the sheet: each day with its total, a key, what the figures are, the fetch time and the credit', () => {
  const s = sheet(place(spot(), {rain_timeline: TL()}));
  assert.match(words(s), /The line marks when the rain was fetched, 10:30 on Sat 19 Dec\./);
  assert.match(words(s), /^.*? 4 Sat 12 0 Sun 13 0\.4 Mon 14 /);   // each day's total over its day
  assert.match(words(s), /Neither part is a rain gauge's reading/);
  assert.match(words(s), /the 2 days to midday, the one the forecast uses/);
  assert.match(s, /Weather data by <a href="https:\/\/open-meteo\.com\/">Open-Meteo\.com<\/a>/);
  assert.match(s, /Met Office data © Crown copyright/);
  assert.doesNotMatch(words(s), /usual|wetter|drier|safe|clean/i);   // no norm exists for these windows
});

test('a gap is said as no figure, never added up as no rain', () => {
  const tl = TL(); tl.days[3] = {date: '2026-12-15', fallen: null}; tl.days[9] = {date: '2026-12-21', ahead: null};
  const h = place(spot(), {rain_timeline: tl});
  assert.equal(words(face(h)), 'Rain here, last 7 days No figure Estimated Forecast A day in the last week has no figure. No forecast total: part of the forecast is missing.');
  assert.match(face(h), /rd-col past none/);
  assert.match(face(h), /Tuesday 15: no estimate; .*Monday 21: no forecast;/);
});

test('the catchment line, where the build gives one', () => {
  const tl = TL({catchment: {gauge: 'Ilkley', river: 'River Wharfe', squares: 5, used: 4, days: TL().days.map(d => ({...d}))}});
  const s = sheet(place(spot(), {rain_timeline: tl}));
  assert.match(words(s), /Across the catchment above the Ilkley gauge on the River Wharfe: 18 mm in the last 7 days, and 13 mm forecast to Wednesday\. The mean of 4 of its 5 forecast squares/);
  assert.match(s, /rd-strip rd-small/);
  assert.doesNotMatch(sheet(place(spot(), {rain_timeline: TL()})), /catchment above/);
});

test('no tile without the days, and none on a dry week said as dry', () => {
  assert.equal(face(place(spot(), {})), null);
  const dry = TL(); dry.days = dry.days.map(d => ({date: d.date, ...('fallen' in d ? {fallen: 0} : {}), ...('ahead' in d ? {ahead: 0} : {})}));
  assert.equal(words(face(place(spot(), {rain_timeline: dry}))), 'Rain here, last 7 days 0 mm Estimated Forecast Estimated by a weather model, not measured. Forecast: under 1 mm from now to Wednesday.');
});
