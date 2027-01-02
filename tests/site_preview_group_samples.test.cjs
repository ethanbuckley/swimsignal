// Samples here by river groups (docs/DESIGN.md, "Samples here by river groups", 14 December 2026): a listed place
// whose own file has group_samples (src/dipcast/group_samples.py) gets a tile that leads with the latest count and
// its date, and a sheet with each group credited and linked, the method, the dates, the counts in ink and the 900 line
// in measured.js's words. No entry, no tile. No level class or level word anywhere in it.
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {prerender} = require('../scripts/prerender_preview.js');

const BUILT = '2026-12-10T22:45:00+00:00';
const DAYS = ['2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-14'];
const spot = (extra = {}) => ({id: 'wharfe-test', name: 'River Wharfe, a test reach', kind: 'river', river: 'River Wharfe', source: 'curated',
  lat: 54.05, lon: -1.95, upstream_summary: {overflows: 3}, location: {mode: 'river'}, now: {label: 'low', discharging_upstream: 0, monitored_upstream: 3},
  contributors: [], assumptions: {max_upstream_km: 60, recent_spill_hours: 48}, flood_alerts: [], flow_state: null,
  weather: {days: DAYS.map(date => ({date, tmax: 8, sunrise: '08:10', sunset: '15:50'}))},
  days: DAYS.map(date => ({date, risk: 0.03, label: 'low', rain_48h_mm: 3})), ...extra});
// The shape group_samples.entry writes (tests/test_group_samples.py checks the Python side).
const ENTRY = {group: 'Example River Group', url: 'https://example.org/results', licence: 'CC-BY-4.0', licence_name: 'CC BY 4.0',
  credit: 'Example River Group, CC BY 4.0', site: 'Old Bridge', river: 'River Wharfe', lat: 54.0472, lon: -1.9531, m: 120,
  method_kind: ['kit'], method: ['IDEXX Colilert-18 Quanti-Tray/2000'], lab: [], samples: 14, first: '2025-06-01', last: '2026-08-20',
  ecoli: {n: 14, over: 5, unknown: 1},
  recent: [{t: '2026-08-20T09:00+01:00', time: true, ecoli: [350, '', 'mpn']},
    {t: '2026-08-02', time: false, ecoli: [2419.6, '>', 'mpn'], enterococci: [40, '', 'mpn']},
    {t: '2026-07-14T08:30+01:00', time: true, ecoli: [500, '>', 'mpn']}]};

function place(s, detail = {}) {
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-gs-'));
  try {
    for (const d of ['data/upstream', 'data/spot', 'preview']) fs.mkdirSync(path.join(site, d), {recursive: true});
    fs.writeFileSync(path.join(site, 'data', 'spots-lite.json'), JSON.stringify({generated_at: BUILT, build: {live_feeds: {polled_at: '2026-12-10 22:40:00+00:00'}}, spots: [{...s, detail_file: `spot/${s.id}.json`}]}));
    fs.writeFileSync(path.join(site, 'data', 'spot', `${s.id}.json`), JSON.stringify({id: s.id, contributors: [], ...detail}));
    fs.writeFileSync(path.join(site, 'data', 'upstream', `${s.id}.json`), JSON.stringify({id: s.id, overflows: []}));
    fs.writeFileSync(path.join(site, 'preview', 'hero-photos.json'), '{}');
    return prerender(site, '').spots[s.id];
  } finally { fs.rmSync(site, {recursive: true, force: true}); }
}
const face = html => { const m = html.match(/data-sec="groupsamples"[^>]*>[\s\S]*?<p class="sec-said">([\s\S]*?)<\/p><div class="sec-body">/); return m ? m[1] : null; };
const sheet = html => { const m = html.match(/data-sec="groupsamples"[\s\S]*?<div class="sec-body">([\s\S]*?)<\/section>/); return m ? m[1] : null; };
const words = h => h.replace(/<[^>]+>/g, ' ').replace(/&nbsp;/g, ' ').replace(/\s+/g, ' ').trim();

test('no group samples: no tile', () => {
  const html = place(spot(), {});
  assert.equal(html.includes('data-sec="groupsamples"'), false);
  assert.equal(place(spot(), {group_samples: []}).includes('data-sec="groupsamples"'), false);
});

test('the last water test gives the latest count, its date, the group and the count over 900, once, and opens the table', () => {
  const html = place(spot(), {group_samples: [ENTRY]});
  assert.equal(face(html), null, 'History does not say it a second time (29 December 2026)');
  assert.match(html, /data-to="groupsamples">Every sample held here</);
  assert.equal(words(html.match(/The last water test<\/h2>([\s\S]*?)<p[^>]*><a href="#groupsamples"/)[1]),
    "E. coli at the latest sample, 20 Aug 2026 350 per 100 ml By Example River Group. 14 samples here, 5 of 14 over 900 E. coli. Past samples, not today's water.");
});

test('the sheet credits and links the group, says where, how and when, and lists the latest results', () => {
  const s = sheet(place(spot(), {group_samples: [ENTRY]}));
  const w = words(s);
  assert.match(s, /<h3><a href="https:\/\/example\.org\/results">Example River Group<\/a><\/h3>/);
  assert.match(w, /Taken at Old Bridge, 120 m in a straight line from where this place is marked, on the River Wharfe\. 14 samples, 2025 to 2026; 5 of 14 E\. coli counts were over 900, and 1 is given only as a limit\./);
  assert.match(w, /Counted by the group with a field test kit, not by a laboratory\. Method: IDEXX Colilert-18 Quanti-Tray\/2000\./);
  assert.match(w, /The latest 3, newest first, per 100 ml\./);
  assert.match(w, /20 Aug 2026 350 No Not tested/);   // "Not tested" for a screen reader; the cell looks empty
  assert.match(w, /2 Aug 2026 over 2,419\.6 Yes 40/);
  assert.match(w, /14 Jul 2026 over 500 Not known Not tested/);
  assert.match(w, /Results: Example River Group, CC BY 4\.0\. The group's own results \./);
  assert.match(w, /SwimSignal did not take or check the samples, and they do not change the forecast\./);
  assert.match(w, /not a pass or fail for one sample/);
});

test('the licence is named once, after a credit that does not name it', () => {
  const s = words(sheet(place(spot(), {group_samples: [{...ENTRY, credit: 'Example River Group'}]})));
  assert.match(s, /Results: Example River Group, CC BY 4\.0\./);
});

test('a laboratory method is said as a laboratory test', () => {
  const s = words(sheet(place(spot(), {group_samples: [{...ENTRY, method_kind: ['lab'], lab: ['ALS'], method: ['Membrane filtration']}]})));
  assert.match(s, /Tested by a laboratory, ALS\. Method: Membrane filtration\./);
});

test('no level colour or level word in the tile or the sheet', () => {
  const html = place(spot(), {group_samples: [ENTRY]});
  const part = face(html) + sheet(html);
  assert.doesNotMatch(part, /class="[^"]*\b(lvl|low|moderate|high|very-high|level-)/);
  assert.doesNotMatch(words(part), /\b(low|moderate|high) risk\b|\bsafe\b/i);
});

test('a point tapped on the map has no such section', () => {
  assert.equal(place(spot({unlisted: true}), {group_samples: [ENTRY]}).includes('data-sec="groupsamples"'), false);
});

test('a point the network check placed is said along the river, with the overflows sentence', () => {
  const s = words(sheet(place(spot(), {group_samples: [{...ENTRY, along_m: 90, direction: 'upstream'}]})));
  assert.match(s, /Taken at Old Bridge, about 90 m upstream of this place along the river, on the River Wharfe\./);
  assert.match(s, /The same monitored storm overflows are upstream of both, and none discharges between them\./);
  assert.match(words(sheet(place(spot(), {group_samples: [{...ENTRY, along_m: 1270, direction: 'downstream'}]}))), /about 1\.3 km downstream of this place/);
});

test('a count published as 0 is said not to mean no bacteria', () => {
  const zero = {...ENTRY, recent: [{t: '2021-08-23', time: false, ecoli: [0, '', 'cfu']}]};
  assert.match(words(sheet(place(spot(), {group_samples: [zero]}))), /A count of 0 is as published: .* 0 does not mean no bacteria\./);
  assert.doesNotMatch(words(sheet(place(spot(), {group_samples: [ENTRY]}))), /A count of 0/);
});
