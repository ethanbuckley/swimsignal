// Five days here (src/dipcast/site/preview/fivedays.js; docs/DESIGN.md, "Five days here"): a grid of the next days by
// readings. A missing figure is "no figure", never 0; a forecast is not drawn as a reading; official advice is said first;
// each input has its own time and "older than usual" only where the page's own rule says it.
'use strict';
process.env.TZ = 'Europe/London';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const SITE = path.join(__dirname, '../src/dipcast/site');
Object.assign(globalThis, require(path.join(SITE, 'levels.js')), require(path.join(SITE, 'eatoday.js')));
global.OUT_AHEAD_BAND = {low: 'low', normal: 'usual', high: 'high', 'very high': 'very high'};
global.aheadCurrent = (rs, nowMs) => (rs.ahead || []).filter(x => x.lead >= 1 && x.lead <= 3 && String(x.day) > new Date(nowMs).toLocaleDateString('en-CA', {timeZone: 'Europe/London'}));
const F = require('../src/dipcast/site/preview/fivedays.js');
const P = require('../src/dipcast/site/preview/model.js');
const R_ = require(path.join(SITE, 'levels.js'));

const NOW = Date.parse('2026-12-21T15:00:00Z');
// The page's "today" reads the clock (levels.js), so the clock stands at NOW: on 22 December 2026 "Tue 22" became "Today 22".
globalThis.Date = class extends Date { constructor(...a) { super(...(a.length ? a : [NOW])); } static now() { return NOW; } };
const DATES = ['2026-12-21', '2026-12-22', '2026-12-23', '2026-12-24', '2026-12-25'];
const data = (extra = {}) => ({generated_at: '2026-12-21T14:08:00+00:00', ...extra});
const spot = (extra = {}) => ({id: 'w', name: 'River Wharfe, Burnsall', kind: 'river', river: 'River Wharfe', source: 'curated', lat: 54, lon: -2,
  upstream_summary: {overflows: 5}, location: {mode: 'river'}, now: {label: 'low', discharging_upstream: 0, monitored_upstream: 5, quiet_by_feed: [{company: 'Yorkshire Water', overflows: 4, updated_at: '2026-12-21T13:29:16+00:00'}]},
  assumptions: {rain_ensemble: {issued_at: '2026-12-21T04:35:00+00:00'}}, flood_alerts: [],
  days: DATES.map((date, i) => ({date, risk: 0.1, label: ['moderate', 'moderate', 'low', 'moderate', 'high'][i], rain_48h_mm: [0.5, 2, 0, 12, 7][i], rain_missing_share: 0, data_status: 'ok'})),
  river_state: {station: 'Netherside Hall', level_m: 0.63, label: 'normal', observed_at: '2026-12-21T13:45:00Z', stale: false,
    ahead: [{day: '2026-12-22', lead: 1, band: 'normal'}, {day: '2026-12-23', lead: 2, band: 'high'}, {day: '2026-12-24', lead: 3, band: 'normal'}]},
  water_temp_est: {temp_c: 7, within_c: 2},
  water_temp_days: {give_or_take_c: 3, forecast_at: '2026-12-21T11:04:38+00:00', days: [{date: '2026-12-22', temp_c: 6}, {date: '2026-12-23', temp_c: 6}, {date: '2026-12-24', temp_c: 7}, {date: '2026-12-25', temp_c: 7}]},
  weather: {days: DATES.map((date, i) => ({date, tmax: 5 + i, wind_kmh: 20 + i, gust_kmh: 40 + i, sunrise: '08:24', sunset: '15:46'}))}, ...extra});
const m = (s = spot(), d = data()) => F.model(s, {...d, spots: [s]}, NOW, P);

test('five columns, one per forecast day, with the day strip\'s own words', () => {
  const x = m();
  assert.equal(x.cols.length, 5);
  assert.deepEqual(x.cols.map(c => c.short), ['Moderate', 'Moderate', 'Low', 'Moderate', 'High']);
  assert.equal(x.cols[0].isToday, true);
});

test('a river shows today\'s reading, then the forecast for three days, then "not forecast"', () => {
  const r = m().cols.map(c => c.river);
  assert.deepEqual(r.map(x => x.said), ['usual', 'usual', 'high', 'usual', 'not forecast']);
  assert.deepEqual(r.map(x => x.kind), ['reading', 'forecast', 'forecast', 'forecast', 'none']);
  assert.match(r[1].why, /not a reading/);
  assert.match(r[0].why, /0\.63 m at Netherside Hall, read 13:45 on Mon 21 Dec/);
});

test('a stale gauge is "no reading", never the old figure as today\'s', () => {
  const x = m(spot({river_state: {...spot().river_state, stale: true}}));
  assert.equal(x.cols[0].river.said, 'no reading');
  assert.match(x.cols[0].river.why, /That is not a level of usual/);
});

test('a lake has no river row', () => {
  const x = m(spot({kind: 'lake', river_state: null}));
  assert.equal(x.hasRiver, false);
  assert.doesNotMatch(F.html(x, '2026-12-21'), /River<small>/);
});

test('missing rain is "no figure" or "part missing", never 0', () => {
  const s = spot(); s.days[1] = {...s.days[1], rain_48h_mm: null}; s.days[2] = {...s.days[2], rain_missing_share: 0.5};
  const c = m(s).cols;
  assert.equal(c[1].rain.said, 'no figure'); assert.equal(c[1].rain.v, null);
  assert.equal(c[2].rain.said, 'part missing');
  assert.match(c[2].rain.why, /not a forecast of no rain/);
  assert.equal(c[0].rain.said, '0.5 mm');
});

test('water is an estimate for every day, and a day with none says so', () => {
  const c = m().cols;
  assert.equal(c[0].water.said, '7°'); assert.match(c[1].water.why, /give or take 3\u00a0°C\. An estimate from the weather, not a reading/);
  assert.equal(c[4].water.tag, 'estimate');
  const s = spot({water_temp_days: null}); assert.equal(m(s).cols[2].water.said, 'no figure');
});

test('a day with no weather says "no figure"', () => {
  const c = m(spot({weather: {days: []}})).cols;
  assert.equal(c[0].air.said, 'no figure'); assert.match(c[0].air.why, /No weather forecast/);
});

test('official advice is said above the grid and the grid never overrides it', () => {
  const x = F.model(spot(), {...data(), spots: [spot()]}, NOW, {...P, official: () => ({restricts: true})});
  assert.match(F.html(x, '2026-12-21'), /Official advice applies here\. <\/b>|Official advice applies here\./);
  assert.match(F.html(x, '2026-12-21'), /is not changed by any of them/);
  assert.doesNotMatch(F.html(m(), '2026-12-21'), /Official advice/);
});

test('each input has its own time; only the forecast and the gauge can be "older than usual"', () => {
  const x = m(), by = Object.fromEntries(x.sources.map(s => [s.k.split(',')[0], s]));
  assert.match(by['Pollution forecast'].text, /^14:08 on Mon 21 Dec$/);
  assert.match(by['River gauge'].text, /^13:45 on Mon 21 Dec$/);
  assert.match(by['Rain forecast'].text, /issued 04:35 on Mon 21 Dec/);
  assert.equal(by['Rain forecast'].note, '');
  const so = spot({river_state: {...spot().river_state, stale: true}}), old = F.model(so, {...data({generated_at: '2026-12-21T02:00:00+00:00'}), spots: [so]}, NOW, P);
  assert.ok(old.sources.find(s => /Pollution/.test(s.k)).old);
  assert.ok(old.sources.find(s => /River gauge/.test(s.k)).old);
});

test('no overflow feed time is said as no current time, not as fresh', () => {
  const x = m(spot({now: {label: 'low', monitored_upstream: 5, quiet_by_feed: []}}));
  const f = x.sources.find(s => s.k === 'Overflow monitors');
  assert.equal(f.t, null); assert.match(f.text, /no feed time/);
});

test('the markup: a labelled table, a button per day, one reading shown, no percentage, the not-a-water-test line', () => {
  const h = F.html(m(), '2026-12-23', c => `?day=${c.date}`);
  assert.equal((h.match(/data-fd="/g) || []).length, 5);
  assert.equal((h.match(/data-fd-read="[^"]*"( hidden)?>/g) || []).filter(x => !/hidden/.test(x)).length, 1);
  assert.match(h, /aria-pressed="true"[^>]*>[^<]*Wed/);
  assert.match(h, /scope="row"/);
  assert.match(h, /not a water test/);
  assert.doesNotMatch(h.replace(/<[^>]+>/g, ' '), /\d\s?%/);
  assert.match(h, /Show Thu above/);
});

test('a place with no daily forecast draws nothing', () => {
  assert.equal(F.model(spot({days: []}), {...data(), spots: []}, NOW, P), null);
  assert.equal(F.html(null), '');
});

test('a day with no pollution level says "No forecast", not a dash', () => {
  const s = spot(); s.days[2] = {...s.days[2], risk: null, label: null, data_status: 'missing'};
  const h = F.html(m(s), '2026-12-21');
  assert.doesNotMatch(h, />–</);
  assert.match(h.replace(/<[^>]+>/g, ' '), /No forecast/);
});

test('a day button\'s accessible name contains its visible text ("Tue 22")', () => {
  const h = F.html(m(), '2026-12-21');
  assert.match(h, /aria-label="Tue 22, moderate risk">Tue<span>22<\/span>/);
  assert.match(h, /aria-label="Today 21, moderate risk"/);
});

test('late coverage: no forecast for the first days but very high on day five is read day by day', () => {
  const none = d => ({date: d, risk: null, label: null, rain_48h_mm: null, rain_missing_share: 1, data_status: 'missing'});
  const s = spot({now: {label: null}, days: DATES.map((d, i) => i < 3 ? none(d) : {date: d, risk: [0, 0, 0, 0.3, 0.9][i], label: ['', '', '', 'moderate', 'very high'][i], rain_48h_mm: 4, rain_missing_share: 0, data_status: 'ok'})});
  const x = m(s);
  const words = x.cols.map(c => c.short);
  assert.deepEqual(words, ['No forecast', 'No forecast', 'No forecast', 'Moderate', 'Very high'], 'each day keeps its own level');
  assert.equal(x.daily, true);
  const h = F.html(x, x.cols[0].date, () => '');
  assert.equal((h.match(/No forecast/g) || []).length >= 3, true, 'each empty day says No forecast');
  assert.match(h, /Very high/);
});

test('a poor rating with a low spill forecast shows High, and the grid says that level is the combined one', () => {
  const s = spot({source: 'designated', classification: {class: 'Poor', year: 2025}, days: DATES.map(d => ({date: d, risk: 0.01, label: 'low', rain_48h_mm: 0, rain_missing_share: 0, data_status: 'ok'}))});
  const spillOnly = R_.risk({...s, classification: undefined}, s.days[1]).level;
  const x = m(s);
  assert.equal(spillOnly, 'low', 'the spill forecast alone is low');
  assert.equal(x.cols[1].short, 'High', 'the day strip shows the combined level');
  const h = F.html(x, x.cols[0].date, () => '');
  assert.doesNotMatch(h, /sewage spills only/);
  assert.match(h.replace(/<[^>]+>/g, ' '), /sewage-spill forecast joined with the water.s standing record/);
  assert.match(h.replace(/<[^>]+>/g, ' '), /a poor rating can show High/);
});
