// Thunder, UV and the wind at a lake's shore on a day's conditions (levels.js thunderSaid, uvSaid, shoreSaid; the place
// page's Conditions in preview/model.js and app.js; the outing's tiles in outing.js). docs/DESIGN.md, "Thunder, UV and
// the sheltered shore" (7 December 2026) and "No shore is called sheltered" (21 December 2026). Each is a forecast for the whole day and none is a verdict on the swim.
//   node --test tests/site_weather_lines.test.cjs
process.env.TZ = 'Europe/London';
const NB = '\u00a0';   // the figure and its unit are joined by a no-break space
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
const L = require(path.join(SITE, 'levels.js')), EA = require(path.join(SITE, 'eatoday.js'));
Object.assign(globalThis, L, EA);
const M = require(path.join(SITE, 'preview/model.js'));
const O = require(path.join(SITE, 'outing.js'));
const DAY = '2026-07-02';
L.setToday(DAY);

// Windermere, Fellfoot, as the build gave it on 7 Dec 2026: 5.3 km of water to the north, the land close on the others.
const FELLFOOT = {fetch_m: [5260, 60, 10, 10, 10, 260, 60, 160]};
const wx = o => ({date: DAY, tmax: 24, sunrise: '04:40', sunset: '21:40', wind_kmh: 30, gust_kmh: 52, ...o});

test('thunder: only on a day whose weather code was a thunderstorm', () => {
  assert.deepEqual(L.thunderSaid(wx({thunder: true})), {k: 'Thunder', v: 'Possible', note: 'forecast, some time in the day'});
  assert.equal(L.thunderSaid(wx({})), null);
  assert.equal(L.thunderSaid(null), null);
});

test('UV: WHO bands from high up; low and moderate are not shown', () => {
  const v = uv => (L.uvSaid(wx({uv})) || {}).v || '';
  assert.deepEqual([0, 2, 3, 5, 6, 7, 8, 10, 11, 13].map(v), ['', '', '', '', 'High', 'High', 'Very high', 'Very high', 'Extreme', 'Extreme']);
  assert.equal(L.uvSaid(wx({uv: 7})).note, 'forecast peak 7');
  assert.equal(L.uvSaid(wx({})), null);
});

test('shore: how much water the wind crosses to the spot, or that it comes off the land', () => {
  assert.equal(L.shoreSaid(wx({wind_from: 5}), FELLFOOT), `Forecast wind from the north, across 5.3${NB}km of water to here.`);
  assert.equal(L.shoreSaid(wx({wind_from: 180}), FELLFOOT), 'Forecast wind from the south, off the land here.');
  assert.equal(L.shoreSaid(wx({wind_from: 225}), FELLFOOT), `Forecast wind from the south west, across 250${NB}m of water to here.`);
  // Eight sectors of 45°: 22° is still north, 23° north east, 337° north west, 338° north.
  const from = d => L.shoreSaid(wx({wind_from: d}), FELLFOOT).match(/from the ([a-z ]+?),/)[1];
  assert.deepEqual([22, 23, 337, 338].map(from), ['north', 'north east', 'north west', 'north']);
  assert.equal(L.shoreSaid(wx({wind_from: 0}), FELLFOOT, true), `5.3${NB}km of water upwind`);
  assert.equal(L.shoreSaid(wx({wind_from: 180}), FELLFOOT, true), 'Wind off the land here');
});

test('shore: no wind and no lake makes a shore sheltered, calm or safe', () => {
  for (const fetch_m of [FELLFOOT.fetch_m, Array(8).fill(0), Array(8).fill(9000)]) for (let d = 0; d < 360; d += 15) for (const short of [true, false]) {
    const s = L.shoreSaid(wx({wind_from: d}), {fetch_m}, short);
    assert.ok(s); assert.doesNotMatch(s, /shelter|calm|safe|exposed|takes it/i);
  }
});

test('shore: not said in a light wind, without a direction, or without the lake\'s outline', () => {
  assert.equal(L.shoreSaid(wx({wind_from: 0, wind_kmh: 19}), FELLFOOT), '');
  assert.equal(L.shoreSaid(wx({wind_from: 0, wind_kmh: 20}), FELLFOOT).length > 0, true);
  assert.equal(L.shoreSaid(wx({}), FELLFOOT), '');
  assert.equal(L.shoreSaid(wx({wind_from: 0}), null), '');
  assert.equal(L.shoreSaid(wx({wind_from: 0}), {fetch_m: [1, 2]}), '');
});

const lake = extra => ({id: 'fellfoot', name: 'Windermere, Fellfoot', kind: 'lake', river: '', area: 'Lakes', lat: 54.27, lon: -2.95,
  upstream_summary: {overflows: 0}, days: [], lake_shore: FELLFOOT, weather: {days: [wx({thunder: true, uv: 8, wind_from: 0})]}, ...extra});
const DATA = {generated_at: '2026-07-02T06:00:00+01:00', spots: []};

test('the place page: thunder and UV as conditions, the shore as one line, at a lake only', () => {
  const a = M.answer(lake(), DAY, DATA, Date.parse('2026-07-02T08:00:00+01:00'));
  const c = Object.fromEntries(a.conditions.map(x => [x.k, x.v]));
  assert.equal(c.Thunder, 'Possible');
  assert.equal(c.UV, 'Very high');
  assert.match(a.shore, /^Forecast wind from the north, across 5\.3\u00a0km/);
  const r = M.answer(lake({kind: 'river'}), DAY, DATA, Date.parse('2026-07-02T08:00:00+01:00'));
  assert.equal(r.shore, '');
  const calm = M.answer(lake({weather: {days: [wx({wind_kmh: 8, wind_from: 0})]}}), DAY, DATA, Date.parse('2026-07-02T08:00:00+01:00'));
  assert.equal(calm.shore, '');
  assert.ok(!calm.conditions.some(x => x.k === 'Thunder' || x.k === 'UV'));
});

test('the outing: thunder and UV under the high, the short shore under the wind', () => {
  const h = O.outingConditions([{role: 'Your spot', s: lake(), water: null, level: null}], {day: DAY, when: '', nowMs: Date.parse('2026-07-02T08:00:00+01:00')});
  const t = h.replace(/<[^>]+>/g, ' ').replace(/&nbsp;|\u00a0/g, ' ').replace(/\s+/g, ' ');
  assert.match(t, /Air 24° Forecast high today Thunder possible UV very high \(8\)/);
  assert.match(t, /Gusts to 32 mph 5\.3 km of water upwind/);
});

test('no line says safe, and the page draws the shore line', () => {
  const said = [L.thunderSaid(wx({thunder: true})), L.uvSaid(wx({uv: 11})), ...[0, 45, 90, 135, 180, 225, 270, 315].flatMap(d =>
    [L.shoreSaid(wx({wind_from: d}), FELLFOOT), L.shoreSaid(wx({wind_from: d}), FELLFOOT, true)])];
  assert.doesNotMatch(JSON.stringify(said), /\bsafe|\bunsafe|\bdanger|\bcalm\b|wave/i);
  const app = fs.readFileSync(path.join(SITE, 'preview/app.js'), 'utf8');
  assert.match(app, /<p class="shore"><b>Lake shore\.<\/b> \$\{esc\(a\.shore\)\}<\/p>/);
});
