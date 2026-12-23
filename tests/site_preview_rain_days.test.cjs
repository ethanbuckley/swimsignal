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
  assert.equal(words(f), 'Rain here, last 7 days 18 mm S S M T W T F S S M T W Estimated Forecast Estimated by a weather model, not measured. Forecast: 13 mm from now to Wednesday, most on Sunday.');
});

test('the columns: past dark, forecast lighter, today both, and the fetch as a line in today', () => {
  const f = face(place(spot(), {rain_timeline: TL()}));
  assert.equal((f.match(/class="rd-col /g) || []).length, 12);
  assert.equal((f.match(/rd-col past/g) || []).length, 7);
  assert.equal((f.match(/rd-col ahead/g) || []).length, 4);
  assert.match(f, /rd-col today" data-say="Saturday 19 December: [^"]+"><span class="rd-bar"><i class="rd-ahead"[^>]*><\/i><i class="rd-fallen"[^>]*><\/i><i class="rd-now" style="left:44%">/);
  assert.match(f, /<span class="rd-cap" aria-hidden="true"><span style="width:62%">Estimated<\/span><span>Forecast<\/span><\/span>/);   // (7 + 10.5 \/ 24) of 12 days
  assert.match(f, /role="img" data-marks="x" aria-label="Rain each day\. Saturday 12: 4 mm estimated; Sunday 13: 0 mm estimated; Monday 14: 0\.4 mm estimated; /);
  assert.match(f, /Saturday 19: 1 mm estimated, then 3 mm forecast; Sunday 20: 9 mm forecast;/);
});

test('the sheet: each day with its total, a key, what the figures are, the fetch time and the credit', () => {
  const s = sheet(place(spot(), {rain_timeline: TL()}));
  assert.match(words(s), /The line marks when the rain was fetched, 10:30 on Sat 19 Dec\./);
  assert.match(words(s), /^.*? 4 Sat 12 0 Sun 13 0\.4 Mon 14 /);   // each day's total over its day
  assert.match(words(s), /The columns are not a rain gauge's reading/);
  assert.match(words(s), /the 2 days to midday, the one the forecast uses/);
  assert.match(s, /Weather data by <a href="https:\/\/open-meteo\.com\/">Open-Meteo\.com<\/a>/);
  assert.match(s, /Met Office data © Crown copyright/);
  assert.doesNotMatch(words(s), /usual|wetter|drier|safe|clean/i);   // no norm exists for these windows
});

test('a gap is said as no figure, never added up as no rain', () => {
  const tl = TL(); tl.days[3] = {date: '2026-12-15', fallen: null}; tl.days[9] = {date: '2026-12-21', ahead: null};
  const h = place(spot(), {rain_timeline: tl});
  assert.equal(words(face(h)), 'Rain here, last 7 days No figure S S M T W T F S S M T W Estimated Forecast A day in the last week has no figure. No forecast total: part of the forecast is missing.');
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
  assert.equal(words(face(place(spot(), {rain_timeline: dry}))), 'Rain here, last 7 days 0 mm S S M T W T F S S M T W Estimated Forecast Estimated by a weather model, not measured. Forecast: under 1 mm from now to Wednesday.');
});

test('the face names each column by its day, today marked; the face itself stays one tap target', () => {
  const f = face(place(spot(), {rain_timeline: TL()}));
  assert.equal((f.match(/class="rd-l( on)?" aria-hidden="true">/g) || []).length, 12);
  assert.match(f, /<span class="rd-l on" aria-hidden="true">S<\/span>/);   // Saturday 19, today
  assert.equal((f.match(/class="rd-l on"/g) || []).length, 1);
  assert.doesNotMatch(f, /<button/);   // a tap on the face opens the sheet, as on every tile
});

test('in the sheet each column is a button that gives its day in words; a gap is no figure, never 0', () => {
  const tl = TL(); tl.days[3] = {date: '2026-12-15', fallen: null};
  const s = sheet(place(spot(), {rain_timeline: tl}));
  assert.equal((s.match(/<button class="rd-col[^"]*" type="button"/g) || []).length, 12);
  assert.match(s, /role="group" aria-label="Rain each day: pick a day for its figures"/);
  assert.match(s, /data-rd="Saturday 12 December: 4\.2 mm, estimated\."/);
  assert.match(s, /data-rd="Tuesday 15 December: no figure, estimated\."/);
  assert.match(s, /data-rd="Saturday 19 December: 1\.2 mm estimated to 10:30, then 3\.4 mm forecast\."/);
  assert.match(s, /data-rd="Tuesday 22 December: 0 mm, forecast\."/);
  assert.match(s, /<p class="rd-read" aria-live="polite">Tap a day for its figures\.<\/p>/);
});

const M = (extra = {}) => ({gauge: 'Ilkley', ref: 'g1', km: 3.2, away: '2 miles west', state: 'ok', latest: '2026-12-19T10:45:00+00:00',
  from: '2026-12-15T11:00:00+00:00', mm_24h: 5.6, days: [{date: '2026-12-18', mm: 5.1}, {date: '2026-12-19', mm: 1.4, to: '2026-12-19T10:45:00+00:00'}], ...extra});

test('the measured gauge is its own block under the estimate, never in the columns', () => {
  const s = sheet(place(spot(), {rain_timeline: TL({measured: M()})}));
  assert.match(words(s), /Measured at the Ilkley gauge, 2 miles west 5\.6 mm in the 24 hours to 10:45 on Sat 19 Dec\. Fri 18: 5\.1 mm · Sat 19 to 10:45: 1\.4 mm/);
  assert.match(words(s), /It is not part of the columns above\. Environment Agency rainfall data/);
  assert.match(s, /Open Government Licence v3\.0/);
  // The columns are the estimate's alone: the same 12, the same totals as without the gauge.
  const cols = h => h.match(/<div class="rd-strip rd-big"[\s\S]*?<\/div>/)[0];
  assert.equal(cols(s), cols(sheet(place(spot(), {rain_timeline: TL()}))));
  assert.match(face(place(spot(), {rain_timeline: TL({measured: M()})})), /Estimated by a weather model, not measured/);
});

test('a gauge with gaps gives no total, and a stale one says when it last read, never 0', () => {
  assert.match(words(sheet(place(spot(), {rain_timeline: TL({measured: M({mm_24h: null, days: []})})}))),
    /Readings missing in the 24 hours to 10:45 on Sat 19 Dec, so no total\./);
  const st = words(sheet(place(spot(), {rain_timeline: TL({measured: {gauge: null, away: 'under a mile north', state: 'no recent reading', latest: '2026-12-19T03:00:00+00:00'}})})));
  assert.match(st, /Measured at an Environment Agency gauge, under a mile north No reading since 03:00 on Sat 19 Dec\. That is not a reading of no rain\./);
});

// The week against the same weeks in 2023 to 2025 (rain_week.py; docs/DESIGN.md, "The week's rain against the same
// weeks in 2023 to 2025"). The tile's past 7 days above add to 18.0 mm.
const WK = (extra = {}) => ({rule: 'rain-week-2023-2025-v1', word: 'wetter', years: [2023, 2025], mm: 18, low: 3.1, high: 9.4,
  from: '2026-12-12', to: '2026-12-18', ...extra});

test('the week names its years on the face and the statistic in the sheet, never "usual"', () => {
  const h = place(spot(), {rain_timeline: TL({week: WK()})});
  const f = words(face(h)), s = words(sheet(h));
  assert.match(f, /Wetter than this week in 2023 to 2025/);
  assert.match(s, /Wetter than this week in 2023 to 2025\. 18 mm in the 7 days to Friday 18 December, against 3 to 9 mm/);
  assert.match(s, /25th to 75th percentile of the 7-day totals ending within 15 days of 18 December in 2023, 2024 and 2025/);
  assert.doesNotMatch(f + s, /usual/i);
});

test('drier and about the same say so; a week that is not the tile\'s own says nothing', () => {
  assert.match(words(face(place(spot(), {rain_timeline: TL({week: WK({word: 'drier', low: 25, high: 40})})}))), /Drier than this week in 2023 to 2025/);
  assert.match(words(face(place(spot(), {rain_timeline: TL({week: WK({word: 'same', low: 10, high: 30})})}))), /About the same as this week in 2023 to 2025/);
  const off = words(face(place(spot(), {rain_timeline: TL({week: WK({mm: 12})})})));
  assert.doesNotMatch(off, /2023 to 2025/);
  const none = place(spot(), {rain_timeline: TL()});
  assert.doesNotMatch(words(face(none)) + words(sheet(none)), /2023|usual/i);
});

test('whole mm only where rounding keeps the word true', () => {
  const s = words(sheet(place(spot(), {rain_timeline: TL({week: WK({high: 17.8})})})));
  assert.match(s, /Wetter than this week in 2023 to 2025\./);
  assert.doesNotMatch(s, /against \d+ to \d+ mm/);
});
