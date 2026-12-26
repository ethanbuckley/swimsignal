// The event-day pack (event.html, src/dipcast/site/event.js): one venue on one event day for an organiser, official
// advice first, the record's level, the spills of the last 48 hours with the spill map's words at the start time,
// past samples, the conditions, and a plain-text summary for an email. Missing data is never said as a negative.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const L = require('../src/dipcast/site/levels.js');
const EA = require('../src/dipcast/site/eatoday.js');
// In the page these files' names are globals; preview/model.js and since.js look for them there.
Object.assign(globalThis, L, EA, require('../src/dipcast/site/experience.js'));
const EP = require('../src/dipcast/site/event.js');

const ROOT = path.join(__dirname, '..');
const BASE = 'https://swimsignal.co.uk/';
const GEN = '2026-12-14T11:46:45+00:00', NOW = Date.parse(GEN) + 30 * 60e3;
const DAYS = ['2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18'];
const VER = {live: {warning_table: {warn_at: 0.4, n: 9000, hits: 1200, misses: 2000, hit_rate: 0.375, warnings_true: 0.5, n_days: 60, first_day: '2026-09-29', last_day: '2026-12-13'}}};
const day = (date, label, risk, extra = {}) => ({date, label, risk, expected_spilling_overflows: 0.3, in_validated_season: false, rain_48h_mm: 4.2, data_status: 'ok', ...extra});
const ov = (id, weight, km) => ({site_id: id, company: 'Thames Water', site_name: `${id} SPS`, status: 0, has_live: true, data_state: 'live',
  feed_updated_at: '2026-12-14T11:38:53+00:00', distance_km: km, lake_distance_km: 0, travel_h: km / 0.72, weight, p_spill_days: [0.002, 0.002, 0.02, 0.01, 0.01]});
const river = () => ({id: 'thames-x', name: 'River Thames, Example', kind: 'river', source: 'curated', location: {mode: 'river', watercourse: 'River Thames'},
  assumptions: {version: 'spill=808da63d'},
  now: {risk: 0.01, label: 'low', discharging_upstream: 0, recent_upstream: 1, monitored_upstream: 3, feed_down_upstream: 0, feed_down: [], stale_upstream: 0, feed_stale: [], no_feed_upstream: 0},
  upstream_summary: {overflows: 3, with_live_feed: 3, without_live_feed: 0, companies: ['Thames Water']},
  days: DAYS.map((d, i) => day(d, i === 2 ? 'moderate' : 'low', i === 2 ? 0.2 : 0.02)),
  contributors: [ov('TWL1', 0.9, 2), ov('TWL2', 0.4, 12), ov('TWL3', 0.1, 30)],
  river_state: {station: 'Example Lock', level_m: 0.107, typical_low_m: 0.063, typical_high_m: 0.363, observed_at: '2026-12-14T11:15:00Z', distance_km: 3.1},
  weather: {days: DAYS.map(d => ({date: d, tmax: 12, wind_kmh: 17, gust_kmh: 32, sunrise: '08:01', sunset: '15:54'}))},
  water_temp_est: {temp_c: 9, date: '2026-12-14', route: 'river_off_season', tested: false, typical_c: 1.63, within_c: 2, test: 'winter'},
  flood_alerts: []});
const data = spots => ({generated_at: GEN, commit: '0e27af2', lead_skill: {spill: [1, 0.84, 0.79, 0.7, 0.59], water: [1, 0.75, 0.69, 0.55, 0.55]},
  build: {live_feeds: {polled_at: '2026-12-14 11:40:00+00:00'}}, credits: {sources: [], companies: {}}, spots});
const REPLAY = {generated_at: GEN, recent_spill_hours: 48, quiet: {}, overflows: [
  {site_id: 'TWL2', name: 'TWL2 SPS', company: 'Thames Water', km: 12, travel_h: 16, lake_route: false, weight: 0.4, state: 'live',
    spills: [{start: '2026-12-14T08:00Z', end: '2026-12-14T09:30Z', running: false, end_known: true, arrival: {from: '2026-12-15T00:00Z', to: '2026-12-15T01:30Z'}}]},
  {site_id: 'TWL1', name: 'TWL1 SPS', company: 'Thames Water', km: 2, travel_h: 3, lake_route: false, weight: 0.9, state: 'live', spills: []}]};
const LAKE_REPLAY = {generated_at: GEN, quiet: {}, overflows: [{site_id: 'AW1', name: 'BRAUNSTON STW', company: 'Anglian Water', km: 13.4, travel_h: null, lake_route: true,
  weight: 0.03, state: 'live', spills: [{start: '2026-12-12T22:15Z', end: '2026-12-12T22:16Z', running: false, end_known: true, arrival: null}]}]};
const ECOLI = {summary: {samples: 80, over_900: 1, first: '2023-05-05', last: '2026-09-17'},
  samples: [{t: '2026-09-08T10:33+01:00', ecoli: 10, q: '<', over: false}, {t: '2026-09-13T10:10+01:00', ecoli: 1200, q: null, over: true}, {t: '2026-09-17T11:40+01:00', ecoli: 18, q: null, over: false}]};
const text = h => h.replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&nbsp;/g, ' ').replace(/\s+/g, ' ');
const pack = (st, spot = river(), extra = {}) => {
  const g = EP.gather({spot: spot.id, ...st}, data([spot]), extra.replay === undefined ? REPLAY : extra.replay, extra.ecoli || null, extra.local || null, extra.since || null, extra.now || NOW);
  return {g, html: EP.view(g, VER, BASE), mail: g.s ? EP.emailText(g, BASE) : ''};
};

test('the address keeps the venue, day, start and organisation, and drops what does not parse', () => {
  assert.deepEqual(EP.fromHash('#spot=thames-x&day=2026-12-16&start=09:30&org=%20Example%20Swims%20'), {spot: 'thames-x', day: '2026-12-16', start: '09:30', org: 'Example Swims'});
  assert.deepEqual(EP.fromHash('#spot=a&day=16-12-2026&start=25:00'), {spot: 'a', day: null, start: null});
  const st = {spot: 'thames-x', day: '2026-12-16', start: '09:30', org: 'Example Swims'};
  assert.deepEqual(EP.fromHash(EP.toHash(st)), st);
  assert.equal(EP.fromHash('#org=' + 'x'.repeat(200)).org.length, 80);
});

test('a start time is UK time, in winter and in summer', () => {
  assert.equal(new Date(EP.londonMs('2026-12-16', '09:30')).toISOString(), '2026-12-16T09:30:00.000Z');
  assert.equal(new Date(EP.londonMs('2026-07-04', '09:30')).toISOString(), '2026-07-04T08:30:00.000Z');
  assert.equal(new Date(EP.londonMs('2026-03-29', '00:30')).toISOString(), '2026-03-29T00:30:00.000Z');   // before the clocks go forward at 01:00
});

test('the pack: official advice first, then the level, the five days, the spills, samples, conditions and limits', () => {
  const spot = river();
  spot.official = [{line: 'Advice against bathing: pollution risk since 13 Dec 2026', publisher: 'Environment Agency', state: 'checked', checked: '2026-12-14',
    since: '2026-12-13', restricts: true, link: 'https://environment.data.gov.uk/bwq/x'}];
  const {html, mail, g} = pack({day: '2026-12-16', start: '09:00', org: 'Example Swims'}, spot, {ecoli: ECOLI});
  const t = text(html);
  const heads = ['The level for the day, and why', 'The five days', 'Storm overflows upstream, the last 48 hours', 'Past lab samples', 'Conditions on the day', 'What it is and is not', 'What the forecast cannot see', 'For an email'];
  heads.forEach((h, i) => { assert.ok(t.includes(h), h); if (i) assert.ok(t.indexOf(heads[i - 1]) < t.indexOf(h), h); });
  assert.ok(t.indexOf(EP.ONE_LINE) < t.indexOf('The five days'));   // the answer first, then one line
  assert.ok(t.indexOf('The level for the day') < t.indexOf('The five days') && t.indexOf('The five days') < t.indexOf('Storm overflows upstream'));
  assert.match(t, /Wed 16 Dec \(event\) Moderate risk/);
  assert.match(t, /Prepared for Example Swims ·/);
  assert.match(t, /SwimSignal's pollution risk forecast for one venue on one day, prepared for Example Swims ?\./);
  assert.match(t, /issue id 0e27af2-20261214T1146Z/);
  assert.match(t, /3 storm overflows upstream counted by the forecast; 0 discharging when it was issued; 1 overflow with a spill reported in the last 48 hours\./);
  assert.match(t, /Spilled Mon 14 Dec 08:00 to Mon 14 Dec 09:30/);
  assert.match(t, /below 10 E\. coli per 100 ml/);   // a limit in words, as the sample page says it
  assert.match(t, /1200 E\. coli per 100 ml, over the 900 line/);
  assert.match(t, /80 Environment Agency samples .* 1 of them over 900/);
  assert.match(t, /Past samples, not the water on the day\./);
  assert.match(t, /0\.11 m at Example Lock/);
  assert.match(t, /Today's reading, not a forecast for the day/);
  assert.ok(g.official, 'the notice is read');   // the official notice leads both outputs
  assert.ok(t.indexOf(g.official.label + ':') > 0 && t.indexOf(g.official.label + ':') < t.indexOf('The level for the day'));
  assert.ok(mail.indexOf('Official:') > 0 && mail.indexOf('Official:') < mail.indexOf('Pollution level'));
  assert.match(html, /record\.html#spot=thames-x&amp;day=2026-12-16&amp;org=Example%20Swims/);
});

test('the spill map speaks at the start time, and says when the start is beyond its reach', () => {
  const near = text(pack({day: '2026-12-15', start: '00:30'}).html);
  assert.match(near, /At the start time\. Tue 00:30 \(13 h after the update\): Water from one overflow is modelled to be reaching the spot\. Model estimate\./);
  const far = text(pack({day: '2026-12-17', start: '09:00'}).html);
  assert.match(far, /The start is more than 48 hours after this update, so the spill map cannot place any water there yet\./);
  assert.doesNotMatch(far, /no reported spill's water is modelled/);
  const none = pack({day: '2026-12-15'});   // no start time: no line about one
  assert.doesNotMatch(text(none.html), /At the start time/);
});

test('missing data is never a negative', () => {
  const lost = text(pack({day: '2026-12-15', start: '09:00'}, river(), {replay: null}).html);
  assert.match(lost, /The list of recent spills could not be loaded, so they are not known here/);
  assert.doesNotMatch(lost, /no spill reported/);
  const noLab = pack({day: '2026-12-15'});
  assert.match(text(noLab.html), /SwimSignal has no lab samples for this venue\. That is not a sign the water is clean/);
  assert.match(noLab.mail, /Lab samples: none in SwimSignal's data\. That is not a sign the water is clean\./);
  const unk = river(); unk.flood_alerts = null;
  assert.match(text(pack({day: '2026-12-15'}, unk).html), /Not checked: the Environment Agency did not answer/);
  // Alerts in force for other water, or that could not be matched to the venue, are never "none in force".
  for (const k of ['flood_alerts_other', 'flood_alerts_unmatched']) { const near = {...river(), [k]: 2};
    for (const said of [text(pack({day: '2026-12-15'}, near).html), pack({day: '2026-12-15'}, near).mail]) {
      assert.match(said, /2 other alerts or warnings are in force for other water or could not be matched to this spot/);
      assert.doesNotMatch(said, /None in force|no flood alerts or warnings/); } }
  // A lake's spills whose water crosses the lake: the map's own sentence that it cannot draw them goes in the email too.
  const lake = river(); lake.location = {mode: 'lake'}; lake.kind = 'lake';
  const m = pack({day: '2026-12-15', start: '09:00'}, lake, {replay: LAKE_REPLAY}).mail;
  assert.match(m, /water crosses a lake on the way, where the model's travel time is too coarse to draw/);
  assert.match(m, /its water crosses a lake, so its arrival is not drawn/);
});

test('the email is plain text, the page\'s words, the level with "risk", the limits and the live address', () => {
  const {mail} = pack({day: '2026-12-16', start: '09:00', org: 'Example Swims'}, river(), {ecoli: ECOLI});
  assert.doesNotMatch(mail, /<[a-z\/][^>]*>|&nbsp;|&amp;|&#39;/);
  assert.ok(!mail.includes('\u2014'), 'no em-dash');
  assert.match(mail, /^River Thames, Example: Wednesday,? 16 December 2026, start 09:00\n/);
  assert.match(mail, /Pollution level for the day: Moderate risk/);
  assert.match(mail, /Five days: Mon 14 Dec low risk; Tue 15 Dec low risk; Wed 16 Dec moderate risk \(event\);/);
  assert.match(mail, /Latest lab sample: 18 E\. coli per 100 ml/);
  assert.ok(mail.includes(EP.LIMITS));
  assert.match(mail, /Live page: https:\/\/swimsignal\.co\.uk\/event\.html#spot=thames-x&day=2026-12-16&start=09%3A00&org=Example\+Swims$/);
  assert.ok(mail.split('\n').length <= 30);
});

test('"safe" and "clean" appear only where a sentence says the forecast does not mean them', () => {
  const spot = river(); spot.days[2] = day(DAYS[2], 'high', 0.5);
  const {html, mail} = pack({day: '2026-12-16', start: '09:00'}, spot, {ecoli: ECOLI});
  for (const s of [...text(html).split(/(?<=[.!?])\s+/), ...mail.split(/(?<=[.!?])\s+/)])
    if (/\b(safe|clean)\b/i.test(s)) assert.match(s, /\b(not|never|no)\b/i, s);
});

test('outside the five days: when the forecast first appears, and no pack', () => {
  const t = text(pack({day: '2026-12-28', start: '09:00'}).html);
  assert.match(t, /The forecast for Monday,? 28 December 2026 first appears on/);
  assert.doesNotMatch(t, /For an email/);
  assert.match(text(pack({day: '2026-12-10'}).html), /That day has passed/);
  assert.match(text(EP.view(EP.gather({spot: 'nope'}, data([river()]), null, null, null, null, NOW), VER, BASE)), /No spot with the id nope is in this forecast/);
});

test('a stale forecast says so at the top', () => {
  assert.match(text(pack({day: '2026-12-15'}, river(), {now: Date.parse(GEN) + 9 * 3600e3}).html), /Stale\./);
});

test('the page is unlisted, versioned by the build, and its words carry no selling', () => {
  const page = fs.readFileSync(path.join(ROOT, 'src/dipcast/site/event.html'), 'utf8');
  assert.match(page, /<meta name="robots" content="noindex">/);
  assert.match(page, /id="pack"/);
  assert.doesNotMatch(page, /id="event"/);   // organisers.js starts itself on an element with that id
  const js = fs.readFileSync(path.join(ROOT, 'src/dipcast/site/event.js'), 'utf8');
  for (const w of ['customer', 'client', 'subscribe', 'trusted by', 'price', '£']) assert.ok(!js.toLowerCase().includes(w), w);
  for (const f of ['index.html', 'organisers.html', 'record.html', 'sites.html']) assert.ok(!fs.readFileSync(path.join(ROOT, 'src/dipcast/site', f), 'utf8').includes('event.html'), f);
});
