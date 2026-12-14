// Bus and train (docs/DESIGN.md, "Bus and train: the nearest bus stop and station", 11 December 2026): a place's tile
// leads with the nearest bus stop's distance, names it and the nearest station, and its sheet lists the stops from
// NaPTAN with what a stop is not (a timetable, a route) and the licence. Drawn from the place's own file.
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
const GT = {bus_km: 3, rail_km: 25,
  bus: [{name: 'Red Lion Hotel', indicator: 'S-bound', locality: 'Burnsall', lat: 54.0496, lon: -1.9516, m: 69},
        {name: 'Burnsall Bridge', indicator: 'opp', locality: 'Burnsall', lat: 54.0502, lon: -1.9520, m: 81}],
  rail: [{name: 'Skipton', indicator: '', locality: 'Skipton', lat: 53.9585, lon: -2.0257, m: 10914}]};

function place(s, detail = {}) {
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-gt-'));
  try {
    for (const d of ['data/upstream', 'data/spot', 'preview']) fs.mkdirSync(path.join(site, d), {recursive: true});
    fs.writeFileSync(path.join(site, 'data', 'spots-lite.json'), JSON.stringify({generated_at: BUILT, build: {live_feeds: {polled_at: '2026-12-10 22:40:00+00:00'}}, spots: [{...s, detail_file: `spot/${s.id}.json`}]}));
    fs.writeFileSync(path.join(site, 'data', 'spot', `${s.id}.json`), JSON.stringify({id: s.id, contributors: [], ...detail}));
    fs.writeFileSync(path.join(site, 'data', 'upstream', `${s.id}.json`), JSON.stringify({id: s.id, overflows: []}));
    fs.writeFileSync(path.join(site, 'preview', 'hero-photos.json'), '{}');
    return prerender(site, '').spots[s.id];
  } finally { fs.rmSync(site, {recursive: true, force: true}); }
}
const face = (html, k) => { const m = html.match(new RegExp(`data-sec="${k}"[^>]*>[\\s\\S]*?<p class="sec-said">([\\s\\S]*?)</p><div class="sec-body">`)); return m ? m[1] : null; };
const sheet = html => { const m = html.match(/data-sec="getthere"[\s\S]*?<div class="sec-body">([\s\S]*?)<\/section>/); return m ? m[1] : null; };
const words = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

test('the tile leads with the nearest bus stop, named with its place, then the nearest station', () => {
  const f = face(place(spot(), {getting_there: GT}), 'getthere');
  assert.ok(f, 'the tile has a face');
  assert.equal(words(f), 'Nearest bus stop 70 m Red Lion Hotel, Burnsall. Station 6.8 miles: Skipton.');
});

test('with no bus stop near, the station leads; with neither, it says so', () => {
  const rail = face(place(spot(), {getting_there: {...GT, bus: []}}), 'getthere');
  assert.equal(words(rail), 'Nearest railway station 6.8 miles Skipton. No bus stop within 3 km.');
  const none = face(place(spot(), {getting_there: {...GT, bus: [], rail: []}}), 'getthere');
  assert.equal(words(none), 'Nearest bus stop or station None near No bus stop within 3 km and no station within 25 km.');
});

test('the sheet lists the stops, says a stop is not a timetable or a route, and credits NaPTAN under the OGL', () => {
  const s = words(sheet(place(spot(), {getting_there: GT})));
  assert.match(s, /Red Lion Hotel, Burnsall \(southbound\), 70 m\. On a map/);
  assert.match(s, /Burnsall Bridge, 80 m\./, 'no place name twice, and an indicator that needs its landmark left out');
  assert.match(s, /Skipton, 6\.8 miles\./);
  assert.match(s, /not a bus or train that runs/);
  assert.match(s, /A straight line is not a route: the way may cross private land, a river or a road with no path\./);
  assert.match(s, /NaPTAN.*© Crown copyright\. Contains public sector information licensed under the Open Government Licence v3\.0 ?\./);
  assert.ok(!/\bsafe\b/i.test(s) && !/—/.test(s));
});

test('the guide\'s own bus and train notes are pointed to, not repeated; Scotland links Traveline Scotland', () => {
  const guide = {checked: '2026-10-03', how: 'desk', facts: [{topic: 'transport', text: 'Trains run to Ilkley.', status: 'confirmed', source: 'https://example.org/', source_name: 'Northern'}]};
  const html = sheet(place(spot(), {getting_there: GT, guide}));
  assert.match(words(html), /The practical guide has one note on buses and trains, from the operators' own pages, in The place\./);
  assert.ok(!/Trains run to Ilkley/.test(html), 'the note itself stays in The place');
  assert.match(sheet(place(spot({id: 'sepa-1', sepa: {page: 'https://www2.sepa.org.uk/'}}), {getting_there: GT})), /travelinescotland\.com/);
});

test('the tile is called Bus and train, so it does not repeat The place\'s "Getting there and getting in"', () => {
  const html = place(spot(), {getting_there: GT});
  assert.match(html, /<h2 id="getthere-h"><button[^>]*>Bus and train<\/button><\/h2>/, 'the tile');
  assert.match(html, /<b class="sheet-h" aria-hidden="true">Bus and train<\/b>/, 'its sheet');
  assert.ok(!/>Getting there</.test(html));
});

test('a place whose file has no stops gets no tile', () => {
  assert.equal(face(place(spot()), 'getthere'), null);
});
