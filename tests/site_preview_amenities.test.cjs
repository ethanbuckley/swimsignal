// Toilets and parking (docs/DESIGN.md, "Toilets and car parks from OpenStreetMap", 11 December 2026): where the
// practical guide has no verified parking or toilet note, a tile leads with the nearest toilets, then the nearest car
// park; its sheet lists them with a map link, the caveat and the OSM credit. Where the guide has one, no tile: the
// guide's notes stay first in The place and the mapped ones follow as "Also mapped nearby".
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
const AM = {reach_m: 1000, credit: '© OpenStreetMap contributors', licence: 'ODbL 1.0',
  toilets: [{lat: 54.0496, lon: -1.9516, m: 204, fee: 'no', wheelchair: 'yes'}],
  parking: [{name: 'Burnsall Village Hall', lat: 54.0502, lon: -1.952, m: 347, fee: 'yes'}]};

function place(s, detail = {}) {
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-am-'));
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
const sheet = html => { const m = html.match(/data-sec="toilets"[\s\S]*?<div class="sec-body">([\s\S]*?)<\/section>/); return m ? m[1] : null; };
const words = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const fact = (topic, status = 'confirmed') => ({topic, text: `A ${topic} note.`, status, source: 'https://example.org/', source_name: 'A council'});

test('the tile leads with the nearest toilets, then the nearest car park', () => {
  // Without positions there is no drawing of what is near, so the tile stays.
  const bare = {...AM, toilets: [{...AM.toilets[0], lat: null}]};
  const f = face(place(spot(), {amenities: bare}), 'toilets');
  assert.equal(words(f), 'Toilets 200 m Car park 350 m: Burnsall Village Hall. As mapped, not checked.');
});

test('two or more near things are drawn and listed nearest first, and a row stands in for its tile', () => {
  const html = place(spot(), {amenities: AM});
  assert.match(html, /class="ar-map"[^>]*aria-hidden="true"/);
  assert.match(words(html.match(/<ul class="ar-list">[\s\S]*?<\/ul>/)[0]), /^Toilets 200 m Burnsall Village Hall Car park 350 m$/);
  assert.match(html, /class="ar-row" data-do="jump" data-to="toilets"/);
  assert.doesNotMatch(html, /fig-k">Toilets</, 'no second tile for the same thing');
  assert.match(words(sheet(html)), /Car parks Burnsall Village Hall/, 'the sheet the row opens is there');
  const one = place(spot(), {amenities: {...AM, toilets: []}});
  assert.doesNotMatch(one, /ar-map/, 'one thing is not drawn');
  const pub = {...AM, toilets: [], pub: [{name: 'The Red Lion', lat: 54.051, lon: -1.95, m: 111}]};
  assert.match(words(place(spot(), {amenities: pub})), /No toilets mapped within 1 km\. The nearest of each/);
});

test('with no toilets mapped, the car park leads and the face says so', () => {
  const f = face(place(spot(), {amenities: {...AM, toilets: []}}), 'toilets');
  assert.equal(words(f), 'Car park 350 m Burnsall Village Hall. No toilets mapped within 1 km. As mapped, not checked.');
});

test('the sheet lists each with what is mapped of it and a map link, the caveat and the OSM credit', () => {
  const s = sheet(place(spot(), {amenities: AM}));
  assert.match(words(s), /Toilets Toilets, 200 m, free, wheelchair accessible\. On a map/);
  assert.match(words(s), /Car parks Burnsall Village Hall, 350 m, pay\. On a map/);
  assert.match(s, /openstreetmap\.org\/\?mlat=54\.0496&amp;mlon=-1\.9516/);
  assert.match(words(s), /A mapped toilet may be closed in winter, or gone/);
  assert.match(words(s), /check before you rely on one/);
  assert.match(s, /© OpenStreetMap contributors/);
  assert.match(s, /opendatacommons\.org\/licenses\/odbl/);
});

test('no tile when nothing is mapped near, or for a point that is not a listed place', () => {
  assert.equal(face(place(spot(), {}), 'toilets'), null);
});

test('a verified guide note on parking keeps the guide first: no tile, the mapped ones follow it', () => {
  const html = place(spot(), {amenities: AM, guide: {checked: '2026-10-03', how: 'desk', facts: [fact('parking'), fact('entry')]}});
  assert.equal(face(html, 'toilets'), null);
  const t = words(html);
  assert.ok(t.indexOf('A parking note.') < t.indexOf('Also mapped nearby: Burnsall Village Hall, 350 m'), 'the guide note comes first');
  assert.match(t, /Toilets Also mapped nearby: 200 m \( On a map \)/);
  assert.match(t, /Getting there and getting in: 2 checked notes/, 'mapped lines are not counted as notes');
});

test('a swimmer\'s unchecked suggestion on parking does not stop the tile', () => {
  const f = face(place(spot(), {amenities: AM, guide: {checked: '2026-10-03', facts: [{...fact('parking', 'suggested'), from: 'Sam', on: '2026-09-12'}]}}), 'toilets');
  assert.ok(f, 'the tile is drawn');
});

// Accessible toilet and parking (docs/DESIGN.md, "Accessible toilets and disabled parking from OpenStreetMap",
// 11 December 2026): only what is mapped, said as mapped; a gap is never "not accessible".
const ACC = {...AM, wc: [{name: 'Bridge End', lat: 54.0491, lon: -1.9512, m: 432, wheelchair: 'yes'}],
  badge: [{name: 'Burnsall Village Hall', lat: 54.0502, lon: -1.952, m: 347, 'capacity:disabled': '4'}],
  edge: [{what: 'slipway', lat: 54.0499, lon: -1.9501, m: 60, wheelchair: 'limited'}]};
const accSheet = html => { const m = html.match(/data-sec="access"[\s\S]*?<div class="sec-body">([\s\S]*?)<\/section>/); return m ? m[1] : null; };

test('the access tile leads with the nearest accessible toilet, then disabled parking', () => {
  assert.equal(words(face(place(spot(), {amenities: ACC}), 'access')),
    'Accessible toilet 430 m Disabled parking 350 m: 4 disabled spaces. As mapped, not checked.');
});

test('with only disabled parking mapped, it leads and the face says no accessible toilet is mapped', () => {
  const f = face(place(spot(), {amenities: {...ACC, wc: [], badge: [{lat: 54.05, lon: -1.95, m: 120, bay: true}]}}), 'access');
  assert.equal(words(f), 'Disabled parking 120 m A disabled bay. No accessible toilet mapped within 1 km. As mapped, not checked.');
});

test('the access sheet lists each with a map link, a slipway\'s tag, the caveat and the credit', () => {
  const s = words(accSheet(place(spot(), {amenities: ACC})));
  assert.match(s, /Accessible toilet Bridge End, 430 m, mapped wheelchair accessible\. On a map/);
  assert.match(s, /Disabled parking Burnsall Village Hall, 350 m, 4 disabled spaces\. On a map/);
  assert.match(s, /At the water Slipway, 60 m, mapped as partly wheelchair accessible\. On a map/);
  assert.match(s, /As mapped by volunteers, not checked\. Most toilets and car parks have no access mapped at all/);
  assert.match(s, /Nothing here says whether the way from the road to the water’s edge is step-free/);
  assert.match(s, /© OpenStreetMap contributors/);
  assert.doesNotMatch(s, /\bsafe\b/i);
});

test('no access tile where none is mapped, even with toilets and parking; a verified guide note does not hide it', () => {
  assert.equal(face(place(spot(), {amenities: AM}), 'access'), null);
  assert.ok(face(place(spot(), {amenities: ACC, guide: {checked: '2026-10-03', facts: [fact('parking')]}}), 'access'));
});
