// After a swim, and Parks, access and nature (docs/DESIGN.md, "Pubs, ice cream, baths, parks and nature near a place",
// 17 December 2026): pubs, ice cream and baths or saunas within 1 km from OpenStreetMap (the place's amenities), and the
// national park, National Landscape, open access land and protected nature sites from Natural England (its outdoors).
// Only what is mapped: no entry, no tile, and no line saying a place is not in a park.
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
const AM = {reach_m: 1000, credit: '© OpenStreetMap contributors', licence: 'ODbL 1.0', toilets: [], parking: [],
  pub: [{name: 'The Red Lion', lat: 54.0496, lon: -1.9516, m: 120}, {name: 'The Devonshire Fell', lat: 54.06, lon: -1.95, m: 840}],
  icecream: [{name: 'Riverside Ices', lat: 54.0502, lon: -1.952, m: 60, seasonal: 'summer'}]};
const OUT = {park: 'Yorkshire Dales', access_m: 0, credit: '© Natural England copyright', licence: 'OGL v3.0',
  nature: [{name: 'River Wharfe', kind: 'sssi', m: 0, link: 'https://designatedsites.naturalengland.org.uk/SiteDetail.aspx?SiteCode=S1000000'},
    {name: 'Grass Wood', kind: 'nnr', m: 640}]};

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
const sheet = (html, k) => { const m = html.match(new RegExp(`data-sec="${k}"[\\s\\S]*?<div class="sec-body">([\\s\\S]*?)</section>`)); return m ? m[1] : null; };
const words = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

test('After a swim: the nearest of the three leads, the others counted; the sheet names each with a map link and the credit', () => {
  const html = place(spot(), {amenities: AM});
  assert.match(html, /class="ar-row" data-do="jump" data-to="after"/, 'both are drawn, and a row opens the sheet');
  // Without positions there is no drawing, so the tile stays.
  const bare = place(spot(), {amenities: {...AM, icecream: AM.icecream.map(x => ({...x, lat: null}))}});
  assert.match(words(face(bare, 'after')), /^Ice cream 60 m Riverside Ices\. Also pub 120 m\. As mapped, not checked\.$/);
  const t = words(sheet(html, 'after'));
  assert.match(t, /Pubs The Red Lion, 120 m\. On a map The Devonshire Fell, 840 m\. On a map Ice cream Riverside Ices, 60 m, seasonal\./);
  assert.match(t, /may have closed, or open only in summer/);
  assert.match(sheet(html, 'after'), /openstreetmap\.org\/copyright[\s\S]*ODbL/);
  assert.doesNotMatch(t, /Baths and saunas/, 'a kind with nothing mapped has no row');
});

test('Parks, access and nature: the park leads; access land and sites as found; the rules caveat and the OGL credit', () => {
  const html = place(spot(), {outdoors: OUT});
  assert.match(words(face(html, 'outdoors')), /^National park Yorkshire Dales River Wharfe here\. Open access land here\.$/);
  const t = words(sheet(html, 'outdoors'));
  assert.match(t, /In the Yorkshire Dales National Park\./);
  assert.match(t, /River Wharfe , Site of Special Scientific Interest: here\. Grass Wood, National Nature Reserve: 640 m away\./);
  assert.match(t, /does not give a right to swim, launch a boat or park/);
  assert.match(t, /Natural England copyright[\s\S]*Open Government Licence v3\.0/);
  assert.match(sheet(html, 'outdoors'), /href="https:\/\/designatedsites\.naturalengland\.org\.uk\/SiteDetail\.aspx\?SiteCode=S1000000"/);
});

test('The Broads is named as it is called; a site alone leads when there is no park', () => {
  const broads = place(spot(), {outdoors: {park: 'The Broads'}});
  assert.match(words(sheet(broads, 'outdoors')), /In The Broads\./);
  const lnr = place(spot(), {outdoors: {nature: [{name: 'Hollow Wood', kind: 'lnr', m: 300}]}});
  assert.match(words(face(lnr, 'outdoors')), /^Local Nature Reserve Hollow Wood 300 m away\.$/);
});

test('nothing found: no tile, and nothing says the place is not in a park', () => {
  const html = place(spot(), {amenities: {...AM, pub: [], icecream: []}});
  assert.equal(face(html, 'after'), null);
  assert.equal(face(html, 'outdoors'), null);
  assert.doesNotMatch(html, /not in a national park|No national park/i);
});
