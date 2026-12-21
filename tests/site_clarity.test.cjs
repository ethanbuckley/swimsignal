// The river's cloudiness in the conditions (experience.js, clarityNow and clarityLine; build_site.attach_clarity;
// docs/SONDE-READINGS-CONTRACT-v1.md, version 1.1; docs/DESIGN.md, "River cloudiness in the conditions"): an EA turbidity
// sensor's word against its own usual, with where the sensor is and when it read, today only and while the reading is
// under a day old. Older says no current reading, as the river level does. Never a forecast, never part of the level,
// never about bacteria beyond saying it is not a bacteria test. On its own: node --test tests/site_clarity.test.cjs
process.env.TZ = 'Europe/London';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const vm = require('node:vm');
const X = require('../src/dipcast/site/experience.js');
const prerender = require('../scripts/prerender_spots.js');
const {prerender: prerenderPreview} = require('../scripts/prerender_preview.js');

const SITE = path.join(__dirname, '../src/dipcast/site');
const BUILT = '2026-12-07T09:00:00+00:00', NOW = Date.parse(BUILT);
// As build_site.attach_clarity wrote it for River Tame, Dosthill on 7 Dec 2026 (the word changed for each case).
const lea = (extra = {}) => ({station_id: 'E06141A', station: 'Lea Marston', river: 'Tame', url: 'https://environment.data.gov.uk/hydrology/station/E06141A',
  direction: 'upstream', river_km: 7.5, ntu: 24.0, observed_at: '2026-12-07T08:15:00Z', age_hours: 0.75, quality: 'Unchecked',
  usual_ntu: 3.99, usual_days: 30, word: 'cloudier', ...extra});
const line = (c, now = NOW, html = false) => X.clarityLine({kind: 'river', clarity: c}, now, html);

test('each word: the sensor, how far up the river, the time, and that it is not a bacteria test', () => {
  assert.equal(line(lea()), 'Cloudier than usual for this river today (EA sensor 7.5 km upstream, 08:15). Not a bacteria test.');
  assert.equal(line(lea({word: 'usual', ntu: 3.5})), 'About as cloudy as usual for this river today (EA sensor 7.5 km upstream, 08:15). Not a bacteria test.');
  assert.equal(line(lea({word: 'clearer', ntu: 1.0})), 'Clearer than usual for this river today (EA sensor 7.5 km upstream, 08:15). Not a bacteria test.');
  assert.equal(line(lea({direction: 'at', river_km: 0.1})), 'Cloudier than usual for this river today (EA sensor at the spot, 08:15). Not a bacteria test.');
  assert.equal(line(lea({river_km: 14.4})), 'Cloudier than usual for this river today (EA sensor 14 km upstream, 08:15). Not a bacteria test.');
});

test('a reading from yesterday names its day; one over a day old, or none, is no current reading', () => {
  assert.equal(line(lea({observed_at: '2026-12-06T22:01:00Z'})), 'Cloudier than usual for this river today (EA sensor 7.5 km upstream, Sun 22:01). Not a bacteria test.');
  const old = lea({observed_at: '2026-12-06T08:00:00Z'});
  assert.equal(line(old), 'River cloudiness: no current reading (EA sensor 7.5 km upstream, last read Sun 08:00).');
  // The build's word is not used once the page finds the reading too old: an hour later than the build is enough.
  assert.equal(line(lea({observed_at: '2026-12-06T09:30:00Z'}), NOW + 3600e3), 'River cloudiness: no current reading (EA sensor 7.5 km upstream, last read Sun 09:30).');
  assert.equal(line(lea({word: null, ntu: null, observed_at: null})), 'River cloudiness: no current reading (EA sensor 7.5 km upstream).');
});

test('a sensor with no usual (quiet for weeks), a lake, an unknown word or no block: nothing', () => {
  assert.equal(line(lea({word: null, ntu: null, observed_at: null, usual_ntu: null, usual_days: 0})), '');
  assert.equal(X.clarityLine({kind: 'lake', clarity: lea()}, NOW), '');
  assert.equal(line(lea({word: 'muddy', usual_ntu: null})), '');
  assert.equal(X.clarityLine({kind: 'river'}, NOW), '');
});

test('escaped in the page; no forecast, no level, no "safe", no em dash in its words', () => {
  assert.equal(line(lea({direction: 'at'}), NOW, true), 'Cloudier than usual for this river today (EA sensor at the spot, 08:15). Not a bacteria test.');
  const src = fs.readFileSync(path.join(SITE, 'experience.js'), 'utf8');
  const part = src.slice(src.indexOf("// The river's cloudiness today at a river spot"), src.indexOf('// A list kept in localStorage'));
  assert.ok(part.length > 500);
  const words = (part.match(/'[^']*'|`[^`]*`/g) || []).join(' ');
  assert.ok(!/\bsafe\b|will run|forecast|—/i.test(words), words);
});

const DAYS = ['2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11'];
const tame = (extra = {}) => ({id: 'tame-dosthill', name: 'River Tame, Dosthill, Tamworth', kind: 'river', river: 'River Tame', source: 'curated',
  lat: 52.6, lon: -1.69, upstream_summary: {overflows: 12}, location: {mode: 'river'}, now: {label: 'low', discharging_upstream: 0, monitored_upstream: 12},
  contributors: [], assumptions: {max_upstream_km: 60, recent_spill_hours: 48}, flood_alerts: [], flow_state: null,
  river_state: {station: 'Tamworth', river: 'River Tame', level_m: 1.2, typical_low_m: 0.8, typical_high_m: 1.9, label: 'normal',
    observed_at: '2026-12-07T08:30:00Z', age_hours: 0.5, stale: false, same_river: true, distance_km: 0.4},
  weather: {days: DAYS.map(date => ({date, tmax: 8, wind_kmh: 10, sunrise: '07:50', sunset: '15:55'}))},
  days: DAYS.map((date, i) => ({date, risk: [0.03, 0.2, 0.5, 0.03, 0.03][i], label: ['low', 'moderate', 'high', 'low', 'low'][i], rain_48h_mm: 3})), ...extra});

function classic(spot, now = NOW) {
  const store = {getItem: () => null, setItem() {}, removeItem() {}}, root = 'https://example.org/swim/';
  const ctx = vm.createContext({console, URL, URLSearchParams, Intl, history: {state: null}, location: new URL(root),
    navigator: {onLine: true}, localStorage: store, sessionStorage: store, addEventListener() {}, setTimeout, clearTimeout,
    ROOT: new URL(root), SITE_ROOT: new URL(root), map: null, TOUCH: false, STILL: false});
  ctx.window = ctx;
  vm.runInContext(`Date.now = () => ${now};`, ctx);
  for (const f of ['eatoday.js', 'experience.js', 'levels.js', 'lists.js']) vm.runInContext(fs.readFileSync(path.join(SITE, f), 'utf8'), ctx);
  vm.runInContext(prerender.reached(fs.readFileSync(path.join(SITE, 'index.html'), 'utf8'), ['conditionsSummary'], ['ROOT', 'SITE_ROOT', 'map', 'TOUCH', 'STILL']), ctx);
  vm.runInContext('setToday("2026-12-07");', ctx);
  ctx.S = spot; ctx.DATA_IN = {generated_at: BUILT, spots: [spot]};
  vm.runInContext('DATA = DATA_IN;', ctx);
  return vm.runInContext('conditionsSummary(S)', ctx);
}

test('classic page: one line under the River level cell, the cell otherwise unchanged, with or without a gauge', () => {
  const plain = classic(tame()), html = classic(tame({clarity: lea()}));
  const want = '<p class="csub clarity">Cloudier than usual for this river today (EA sensor 7.5 km upstream, 08:15). Not a bacteria test.</p>';
  assert.ok(html.includes(want), html);
  assert.equal(html.replace(want, ''), plain);
  const ungauged = classic(tame({river_state: null, clarity: lea()}));
  assert.ok(ungauged.includes(want) && ungauged.includes('No gauge here'));
  assert.equal(classic(tame({clarity: lea({usual_ntu: null, word: null})})), plain);
});

test('the level and the five days are the same with and without the reading', () => {
  const L = require('../src/dipcast/site/levels.js');
  for (const c of [lea(), lea({word: 'clearer'}), lea({word: null})]) {
    const a = tame(), b = tame({clarity: c});
    assert.deepEqual(DAYS.map(d => [L.dayLevel(b, d), L.dayHeadline(b, d)]), DAYS.map(d => [L.dayLevel(a, d), L.dayHeadline(a, d)]));
    assert.equal(L.level(b), L.level(a));
  }
});

function preview(spot) {
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-clarity-'));
  try {
    fs.mkdirSync(path.join(site, 'data', 'upstream'), {recursive: true}); fs.mkdirSync(path.join(site, 'data', 'spot')); fs.mkdirSync(path.join(site, 'preview'));
    fs.writeFileSync(path.join(site, 'data', 'spots-lite.json'), JSON.stringify({generated_at: BUILT, build: {live_feeds: {polled_at: '2026-12-07 08:40:00+00:00'}}, spots: [{...spot, detail_file: `spot/${spot.id}.json`}]}));
    fs.writeFileSync(path.join(site, 'data', 'spot', `${spot.id}.json`), JSON.stringify({id: spot.id, contributors: []}));
    fs.writeFileSync(path.join(site, 'data', 'upstream', `${spot.id}.json`), JSON.stringify({id: spot.id, overflows: []}));
    fs.writeFileSync(path.join(site, 'preview', 'hero-photos.json'), '{}');
    return prerenderPreview(site, '').spots[spot.id];
  } finally { fs.rmSync(site, {recursive: true, force: true}); }
}

test('redesign: a River cloudiness row in today\'s Conditions after the river level; nothing else changes', () => {
  const plain = preview(tame()), page = preview(tame({clarity: lea()}));
  // The place's page draws each condition as a tile marked as a reading or a forecast (PR #1069): a sensor's current
  // word is a reading; no current word is not.
  const row = '<div class="wl-cond k-river-cloudiness pn-read"><dt>River cloudiness<span class="pn-tag">Reading</span></dt><dd>Cloudier than usual<span>EA sensor 7.5 km upstream, 08:15. Not a bacteria test.</span></dd></div>';
  assert.ok(page.includes(row), page.slice(page.indexOf('<dl class="wl-conds'), page.indexOf('</dl>', page.indexOf('<dl class="wl-conds'))));
  assert.ok(page.indexOf(row) > page.indexOf('<dt>River level'), 'after the river level');
  const uncounted = h => h.replace(/wl-conds n\d+/g, 'wl-conds');   // the row's own count of its figures
  assert.equal(uncounted(page.replace(row, '')), uncounted(plain));
  const quiet = preview(tame({clarity: lea({word: null, ntu: null, observed_at: '2026-12-06T07:10:00Z'})}));
  assert.ok(quiet.includes('<div class="wl-cond k-river-cloudiness"><dt>River cloudiness</dt><dd>No current reading<span>EA sensor 7.5 km upstream, last read Sun 07:10</span></dd></div>'));
  assert.equal(preview(tame({clarity: lea({word: null, ntu: null, observed_at: null, usual_ntu: null})})), plain);
});
