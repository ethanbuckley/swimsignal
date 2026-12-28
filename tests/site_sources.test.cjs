// "Where the risk comes from" on a spot's page (index.html, whereFrom and the functions before it):
// one sentence naming the overflow a risk comes from, or how many it is spread over, when water still
// on its way arrives, and after a spill when right now's risk should be back to low. The fields come from forecast.py
// (tests/test_clears_and_sources.py checks those); here, the words the page makes of them.
// On its own: node --test tests/site_sources.test.cjs
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const NOW = Date.parse('2026-10-04T01:16:00Z');   // Sunday 02:16 in the UK, two hours after the build
class FixedDate extends Date { static now() { return NOW; } }

// Top-level definitions taken from index.html's script, as site_planner.test.cjs does: a definition
// runs from its first line to the next line at the margin that does not close it.
const html = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/index.html'), 'utf8');
const pageSrc = html.slice(html.indexOf('<script>\n') + 9, html.lastIndexOf('</script>')).split('\n');
const pageDefs = names => names.map(n => { const i = pageSrc.findIndex(l => l.startsWith(`const ${n} =`) || l.startsWith(`function ${n}(`));
  assert.ok(i >= 0, `no ${n} in index.html`);
  let j = i + 1; while (j < pageSrc.length && /^[\s})\]+]/.test(pageSrc[j])) j++;
  return pageSrc.slice(i, j).join('\n'); }).join('\n');
const ctx = vm.createContext({Date: FixedDate});
vm.runInContext(fs.readFileSync(path.join(__dirname, '../src/dipcast/site/levels.js'), 'utf8') + '\nsetToday("2026-10-04"); let DAY = null;', ctx);
vm.runInContext(pageDefs(['esc', 'fmt', 'glyph', 'ICON', 'onWater', 'sinceTime', 'overflowSaid', 'sourcePlace', 'sourceSentence', 'DAY_PARTS',
  'partOfDay', 'arriveSentence', 'clearSentence', 'whereFrom']), ctx);
const run = (expr, ...args) => vm.runInContext(expr, ctx)(...args);
const plain = h => h.replace(/<[^>]+>/g, '').replace(/&nbsp;|\u00a0/g, ' ');

const ILKLEY = {site_id: 'YW1', site_name: 'ILKLEY WwTW', receiving_watercourse: 'River Wharfe', status: 0,
  distance_km: 6.0, lake_distance_km: 0.0, travel_h: 5.2, share: 0.62, spread_over: 3};
const days = (extra = {}) => ['2026-10-04', '2026-10-05', '2026-10-06', '2026-10-07', '2026-10-08'].map((date, k) =>
  ({date, risk: 0.05, label: 'low', risk_from_later_spills: k ? 0.02 : 0, ...(extra[date] || {})}));
const spot = (now, extra) => ({upstream_summary: {overflows: 12}, location: {mode: 'river'}, assumptions: {recent_spill_hours: 48},
  now: {risk: 0.05, label: 'low', discharging_upstream: 0, ...now}, days: days(extra), contributors: []});
const tile = (d, day = null) => { vm.runInContext(`DAY = ${JSON.stringify(day)}`, ctx); return plain(run('whereFrom', d)); };

test('one overflow is named alone only when it holds at least half the risk', () => {
  assert.equal(plain(run('sourceSentence', ILKLEY, '2026-10-04')),
    "Most of today's risk from sewage spills comes from Ilkley sewage works overflow on the River Wharfe, 6.0 km upstream, about 5 hours away.");
  assert.match(plain(run('sourceSentence', {...ILKLEY, share: 0.5}, '2026-10-05')), /^Half of tomorrow's risk/);
  assert.match(plain(run('sourceSentence', {...ILKLEY, share: 0.93}, '2026-10-06')), /^Nearly all of Tuesday's risk/);
  // Under half: spread over the overflows that make up nine tenths, the largest named, its share rounded down.
  assert.equal(plain(run('sourceSentence', {...ILKLEY, share: 0.497, spread_over: 6}, '2026-10-06')),
    "Tuesday's risk from sewage spills is spread over 6 overflows. The largest part, 49%, comes from Ilkley sewage works overflow on the River Wharfe, "
    + '6.0 km upstream, about 5 hours away.');
  // Right now, with a spill running, close by, across a lake, an hour away.
  const kirk = {...ILKLEY, site_name: 'KIRKOSWALD WwTW', receiving_watercourse: 'River Eden', status: 1, distance_km: 0.4, travel_h: 0.4, share: 0.74};
  assert.equal(plain(run('sourceSentence', kirk, 'now')),
    'Most of the risk from sewage spills right now comes from Kirkoswald sewage works overflow on the River Eden, discharging now, 0.4 km upstream, under half an hour away.');
  assert.match(plain(run('sourceSentence', {...ILKLEY, distance_km: 1.2, lake_distance_km: 0.8, travel_h: 1.4}, 'now')), /2\.0 km upstream by river and lake, about 1 hour away\.$/);
  // A spill running when its company's feed last answered (11 Oct 2026): the feed is down now.
  assert.match(plain(run('sourceSentence', {...kirk, status: -3, last_status: 1}, 'now')),
    /Kirkoswald sewage works overflow on the River Eden, discharging when its company’s feed last answered, 0\.4 km upstream/);
  assert.doesNotMatch(plain(run('sourceSentence', {...kirk, status: -3, last_status: 0}, 'now')), /discharging/);
  // A feed's id where it has no name, with its company's; a name that could break the page is escaped.
  assert.match(plain(run('sourceSentence', {...ILKLEY, site_name: null, company: 'Yorkshire Water'}, 'now')), /comes from Yorkshire Water overflow YW1 \(no name in its feed\) on the River Wharfe/);
  assert.match(run('sourceSentence', {...ILKLEY, site_name: '<img src=x>'}, 'now'), /&lt;img src=x&gt;/);
});

test("the feed's watercourse is given only where it reads as a name", () => {
  const on = w => run('onWater', w);
  assert.equal(on('River Wharfe'), 'on the River Wharfe');
  assert.equal(on('RIVER SEVERN'), 'on the River Severn');
  assert.equal(on('OUSE'), 'on the Ouse');
  assert.equal(on('The River Eden'), 'on the River Eden');
  assert.equal(on('Glenridding Beck'), 'on Glenridding Beck');
  assert.equal(on('Lake Windermere'), 'on Lake Windermere');
  // The River Uck at Uckfield and Buxted (overflows.geojson, 11 Oct 2026); and the Exe, once "River EXE".
  assert.equal(on('UCK'), 'on the Uck');
  assert.equal(on('RIVER EXE'), 'on the River Exe');
  for (const w of ['RIVER FROME(S)', 'TRIB OF THE RIVER TEIGN', 'Tributary of Torver Beck', 'Groundwater',
    'Starston Beck River Waveney  N', 'RUTLAND WATER/BARLEYTHORPE BRO', 'RIVER AVON (VIA SWS)', '', null]) assert.equal(on(w), '', String(w));
});

test('the clearing time is the part of the day it falls in, in UK time', () => {
  assert.equal(run('partOfDay', '2026-10-05T07:30:00+01:00'), 'by about Monday morning');
  assert.equal(run('partOfDay', '2026-10-04T12:00:00+01:00'), 'by about Sunday afternoon');
  assert.equal(run('partOfDay', '2026-10-04T23:26:00+01:00'), 'by about Sunday evening');
  assert.equal(run('partOfDay', '2026-10-04T23:30:00Z'), 'overnight into Monday');     // 00:30 on Monday in the UK
  assert.equal(run('partOfDay', '2026-12-01T17:59:00Z'), 'by about Tuesday afternoon');   // GMT in winter
});

test('after a spill the page says when the model expects low risk, and why then', () => {
  const run1 = spot({risk: 0.62, label: 'high', discharging_upstream: 1, clears_at: '2026-10-05T09:10:00+01:00', clears_by: 'die-off'});
  assert.equal(plain(run('clearSentence', run1)), 'If the overflow discharging upstream stops now, the model expects low risk from spills by about Monday morning.');
  assert.match(plain(run('clearSentence', {...run1, now: {...run1.now, discharging_upstream: 3}})), /^If the 3 overflows discharging upstream stop now, /);
  // All finished: the assumption is that no new one starts. The 48 h window, from when each spill's
  // water passed, brought it under low.
  const done = spot({risk: 0.2, label: 'moderate', clears_at: '2026-10-05T19:00:00+01:00', clears_by: 'window'});
  assert.equal(plain(run('clearSentence', done)), 'If no new spill starts, the model expects low risk from spills by about Monday evening, '
    + 'as it stops counting each spill 48 hours after its water has passed.');
  // Travel time held it up (a big spill far upstream, its water still on its way): the overflow and its travel time.
  const far = spot({risk: 0.49, label: 'high', discharging_upstream: 1, clears_at: '2026-10-05T17:00:00+01:00', clears_by: 'travel',
    clears_after: {site_id: 'UU9', site_name: 'APPLEBY WwTW', travel_h: 30.2}});
  assert.equal(plain(run('clearSentence', far)), 'If the overflow discharging upstream stops now, the model expects low risk from spills '
    + 'by about Monday afternoon, allowing for travel time: water from Appleby sewage works overflow takes about 30 hours to get here.');
  assert.match(run('clearSentence', {...far, now: {...far.now, clears_after: {site_id: 'X<1>', site_name: null, travel_h: 12}}}),
    /water from X&lt;1&gt; takes about 12 hours to get here\.$/);
  // The overflow the source sentence already names and times is not named and timed again.
  assert.match(plain(run('clearSentence', {...far, now: {...far.now, source: {site_id: 'UU9', travel_h: 30.2}}})), /by about Monday afternoon, allowing for its travel time\.$/);
  assert.match(plain(run('clearSentence', {...far, now: {...far.now, clears_after: undefined}})), /by about Monday afternoon\.$/);   // no name: no clause
  // A later day raised by spills after today alone is named; one raised only by today's is not.
  const wet = spot({risk: 0.62, label: 'high', discharging_upstream: 1, clears_at: '2026-10-05T09:10:00+01:00', clears_by: 'die-off'},
    {'2026-10-05': {risk: 0.3, label: 'moderate', risk_from_later_spills: 0.05}, '2026-10-06': {risk: 0.45, label: 'high', risk_from_later_spills: 0.41}});
  assert.match(plain(run('clearSentence', wet)), /by about Monday morning\. Rain may bring new spills and high risk on Tuesday\.$/);
  // Nothing to say: right now low, no time (a forecast built before the field, a clicked point), a time already past.
  assert.equal(run('clearSentence', spot({clears_at: '2026-10-05T09:10:00+01:00'})), '');
  assert.equal(run('clearSentence', spot({risk: 0.62, label: 'high'})), '');
  assert.equal(run('clearSentence', spot({risk: 0.62, label: 'high', clears_at: '2026-10-04T01:00:00Z', clears_by: 'die-off'})), '');
});

test('water still on its way: when it reaches here, counted when the page is read', () => {
  // Linton Falls at 19:30 on 2 Oct 2026, replayed: moderate right now, the spill's water 20 minutes off.
  const at = min => new Date(NOW + min * 6e4).toISOString();
  const coming = (min, extra = {}) => spot({risk: 0.2, label: 'moderate', discharging_upstream: 1,
    arriving: {site_id: 'YW2', site_name: 'GRASSINGTON WwTW', status: 1, distance_km: 3.1, lake_distance_km: 0, travel_h: 1.7, arrives_at: at(min), share: 1}, ...extra});
  assert.equal(plain(run('arriveSentence', coming(20))), 'Water from a spill 3.1 km upstream reaches here in about 20 minutes.');
  assert.equal(plain(run('arriveSentence', coming(4))), 'Water from a spill 3.1 km upstream reaches here in a few minutes.');
  assert.equal(plain(run('arriveSentence', coming(70))), 'Water from a spill 3.1 km upstream reaches here in about an hour.');
  assert.equal(plain(run('arriveSentence', coming(5 * 60 + 10))), 'Water from a spill 3.1 km upstream reaches here in about 5 hours.');
  // Twelve hours or more: the part of the day, as the clearing time says it.
  assert.equal(plain(run('arriveSentence', coming(20 * 60))), 'Water from a spill 3.1 km upstream reaches here by about Sunday evening.');
  // Through a lake: the river and the crossing together, as the sources say it; in the same lake, across it.
  assert.match(plain(run('arriveSentence', coming(30, {arriving: {distance_km: 1.2, lake_distance_km: 0.8, arrives_at: at(30)}}))), /a spill 2\.0 km upstream by river and lake reaches here in about 30 minutes\.$/);
  assert.match(plain(run('arriveSentence', coming(30, {arriving: {distance_km: 0, lake_distance_km: 2.6, arrives_at: at(30)}}))), /a spill 2\.6 km across the lake reaches here/);
  // Nothing to say: arrived already (an old page), right now low, or no field.
  assert.equal(run('arriveSentence', coming(-5)), '');
  assert.equal(run('arriveSentence', coming(20, {risk: 0.1, label: 'low'})), '');
  assert.equal(run('arriveSentence', spot({risk: 0.2, label: 'moderate'})), '');
  // In the tile, after right now's sources and before the clearing time; today only.
  const d = coming(20, {source: {...ILKLEY, status: 1, share: 1}, clears_at: '2026-10-05T07:30:00+01:00', clears_by: 'die-off'});
  assert.equal(tile(d), 'Where the risk comes fromNearly all of the risk from sewage spills right now comes from Ilkley sewage works overflow on the River Wharfe, '
    + 'discharging now, 6.0 km upstream, about 5 hours away.Water from a spill 3.1 km upstream reaches here in about 20 minutes.'
    + 'If the overflow discharging upstream stops now, the model expects low risk from spills by about Monday morning.');
  assert.equal(tile(d, '2026-10-05'), '');
  // The overflow the sentence before names: its latest spill, not a second distance and time for it (Swale, 5 Nov 2026).
  const same = coming(10, {source: {...ILKLEY, site_id: 'YW2', status: 0, share: 1}});
  assert.match(tile(same), /about 5 hours away\.Water from its latest spill, which started earlier, reaches here in about 10 minutes\./);
  assert.equal(plain(run('arriveSentence', same)), 'Water from a spill 3.1 km upstream reaches here in about 10 minutes.');   // nothing named before it
  vm.runInContext('DAY = null', ctx);
});

test('the tile follows the day shown, and is left out where there is nothing to say', () => {
  const kirk = {...ILKLEY, site_name: 'KIRKOSWALD WwTW', receiving_watercourse: 'River Eden', status: 1, share: 0.74, spread_over: 4};
  const d = spot({risk: 0.79, label: 'very high', discharging_upstream: 1, source: kirk, clears_at: '2026-10-04T23:26:00+01:00', clears_by: 'die-off'},
    {'2026-10-04': {risk: 0.28, label: 'moderate', source: {...ILKLEY, share: 0.48, spread_over: 6}},
     '2026-10-06': {risk: 0.42, label: 'high', risk_from_later_spills: 0.4, source: {...ILKLEY, share: 0.27, spread_over: 6}}});
  // Today: right now is the higher risk, so its sources; then when it clears, and the later day.
  assert.equal(tile(d), 'Where the risk comes from'
    + 'Most of the risk from sewage spills right now comes from Kirkoswald sewage works overflow on the River Eden, discharging now, 6.0 km upstream, about 5 hours away.'
    + 'If the overflow discharging upstream stops now, the model expects low risk from spills by about Sunday evening. Rain may bring new spills and high risk on Tuesday.');
  assert.equal(tile(d, '2026-10-04'), tile(d));   // today picked is today
  // A later day: its own sources, and no clearing time.
  assert.equal(tile(d, '2026-10-06'), "Where the risk comes fromTuesday's risk from sewage spills is spread over 6 overflows. "
    + 'The largest part, 27%, comes from Ilkley sewage works overflow on the River Wharfe, 6.0 km upstream, about 5 hours away.');
  assert.equal(tile(d, '2026-10-05'), '');   // a low day
  // Today higher than right now: today's sources.
  const calm = spot({risk: 0.16, label: 'moderate', source: kirk}, {'2026-10-04': {risk: 0.28, label: 'moderate', source: ILKLEY}});
  assert.match(tile(calm), /^Where the risk comes fromMost of today's risk/);
  // A spill running far upstream, with today low: right now's sources still, as it is spilling.
  const far = spot({risk: 0.04, label: 'low', discharging_upstream: 1, source: {...kirk, distance_km: 40, travel_h: 22.2, share: 1}});
  assert.equal(tile(far), 'Where the risk comes fromNearly all of the risk from sewage spills right now comes from Kirkoswald sewage works overflow on the River Eden, '
    + 'discharging now, 40.0 km upstream, about 22 hours away.');
  // No fields (a forecast built before them, or a clicked point), nothing upstream, or a failed forecast: no tile.
  assert.equal(tile(spot({risk: 0.62, label: 'high'}, {'2026-10-04': {risk: 0.5, label: 'high'}})), '');
  assert.equal(tile({...d, upstream_summary: {overflows: 0}}), '');
  assert.equal(tile({...d, error: 'forecast failed: x'}), '');
  vm.runInContext('DAY = null', ctx);
});

// 11 Oct 2026: Glebe Road PS, in Bowness, read "2.6 km upstream" of Millerground though Windermere drains
// south; Greenholme's YWS02298 read "discharging now" with no start, after five days; Culham STW read "0.0 km
// upstream" at Clifton Hampden with nothing to say its stream's join was checked.
test('an overflow in the same lake is across it, a spill under way says since when, and a checked join says so', () => {
  const glebe = {...ILKLEY, site_name: 'Glebe Road PS', receiving_watercourse: 'Lake Windermere', distance_km: 0, lake_distance_km: 2.6, travel_h: 14.3, share: 0.9};
  assert.equal(plain(run('sourceSentence', glebe, 'now')),
    'Nearly all of the risk from sewage spills right now comes from Glebe Road pumping station overflow on Lake Windermere, 2.6 km across the lake, about 14 hours away.');
  const yws = {site_id: 'YWS02298', site_name: null, company: 'Yorkshire Water', receiving_watercourse: '#N/A', status: 1, distance_km: 4.4,
    lake_distance_km: 0, travel_h: 2.4, share: 0.865, spread_over: 2, latest_event_start: '2026-10-06T10:46:39+00:00', latest_event_end: null};
  assert.equal(plain(run('sourceSentence', yws, 'now')),
    'Most of the risk from sewage spills right now comes from Yorkshire Water overflow YWS02298 (no name in its feed), discharging since Tue 6 Oct, 11:46, 4.4 km upstream, about 2 hours away.');
  // The source in spots.json has no start: whereFrom takes it from the spot's own list of overflows.
  const { latest_event_start, latest_event_end, company, ...source } = yws;
  const d = spot({risk: 0.8, label: 'very high', discharging_upstream: 1, source});
  d.contributors = [{...yws, position_source: 'live'}];
  assert.match(tile(d), /Yorkshire Water overflow YWS02298 \(no name in its feed\), discharging since Tue 6 Oct, 11:46/);
  const culham = {...ILKLEY, site_name: 'Culham STW', receiving_watercourse: 'Clifton Hampden Ditch', distance_km: 0, travel_h: 0, share: 0.99, position_source: 'join'};
  assert.match(plain(run('sourceSentence', culham, '2026-10-05')), /Culham sewage works overflow on Clifton Hampden Ditch, at the spot: its stream joins the river here, to within the map's precision \(checked on a map\)\.$/);
  assert.match(plain(run('sourceSentence', {...culham, distance_km: 0.4, travel_h: 0.2}, '2026-10-05')), /0\.4 km upstream, where its stream joins the river \(checked on a map\), under half an hour away\.$/);
  assert.match(plain(run('sourceSentence', {...culham, distance_km: 0.4, travel_h: 0.7}, '2026-10-05')), /\(checked on a map\), under an hour away\.$/);
  vm.runInContext('DAY = null', ctx);
});

test('the page draws the tile before the overflows and fills it again for a picked day', () => {
  const at = s => { const i = html.indexOf(s); assert.ok(i >= 0, s); return i; };
  // the phone's stack writes the host before the overflows; a desktop's forecast section holds it, the evidence the list
  assert.ok(at('h += `<div id="sources-host">${whereFrom(d)}</div>`;') < at('h += ovs + replay + plume;'));
  assert.ok(at("sources: `<div id=\"sources-host\">${whereFrom(d)}</div>`") > 0);
  assert.ok(at("h += two('r-forecast', o.lead, (o.map || '') + (o.sources || ''));") < at("ev = (o.more || '') + (o.ovs || '')"));
  assert.ok(at("if (src) src.innerHTML = whereFrom(d);") > at('function showDay(d, iso) {'));
  assert.ok(at('#sources-host:empty { display:none; }') > 0);
  assert.ok(at('function whereFrom(d) {') < at('function overflowTile(d, total) {'));
});

// 16 Oct 2026 (docs/REVIEW-2026-10-16.md, 8.5, G5): the spot's list of overflows, with Culham STW's row as
// spots.json had it at Clifton Hampden, joined at the spot (0.0 km, 0.0 h). It read "0.0 km" nowhere, but
// "at the spot ..., under an hour away"; now the place alone. Friday Street SPS at Henley (0.0 km on
// its live position) is at the spot too, and Rivadale View CSO above Ilkley, 0.3 h away, under half an hour.
test('the overflow list says "at the spot" under 0.1 km and "under half an hour" under 0.5 h', () => {
  const c = vm.createContext({Date: FixedDate});
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../src/dipcast/site/levels.js'), 'utf8') + '\nsetToday("2026-10-16");', c);
  vm.runInContext(`const L = {circleMarker: () => ({bindTooltip: () => ({addTo() {}})})}, contribLayer = null, PAGE_ID = /^$/;
    const colourFor = () => '#000', drawnStatus = x => x.status, statusSaid = () => 'not discharging', endedOn = () => '16 Feb';\n`
    + pageDefs(['esc', 'fmt', 'feedTime', 'glyph', 'ICON', 'upgradeDay', 'upgradeNote', 'EA_EVENTS', 'dryWeatherNote', 'overflowTile']), c);
  const culham = {site_id: 'TWL00147', company: 'Thames Water', site_name: 'Culham STW', receiving_watercourse: 'Clifton Hampton Ditch',
    lat: 51.65378, lon: -1.21059, status: 0, has_live: true, data_state: 'live', latest_event_start: '2026-02-23T00:30:00+00:00',
    latest_event_end: '2026-02-23T01:00:00+00:00', lta_spills: 25.29, spill_hours: 378.0, snap_confidence: 'high', position_source: 'join',
    on_named: false, snap_m: 0, distance_km: 0.0, lake_distance_km: 0.0, travel_h: 0.0, weight: 0.999, p_spill_today: 0.01, p_spill_tomorrow: 0.002,
    p_spill_days: [0.01, 0.002, 0.016, 0.049, 0.079], now_contribution: 0.0};
  const henley = {...culham, site_id: 'TWL00191', site_name: 'Friday Street (Henley) SPS', position_source: 'live', snap_m: 66};
  const rivadale = {...culham, site_id: 'YWS00674', site_name: 'RIVADALE VIEW/CSO', position_source: 'live', distance_km: 0.5, travel_h: 0.3};
  const far = {...culham, site_id: 'YWS1', site_name: 'ILKLEY WwTW', position_source: 'live', distance_km: 6.0, travel_h: 5.2};
  const rows = plain(vm.runInContext('overflowTile', c)({id: 'x', contributors: [culham, henley, rivadale, far]}, 4)).split('weight');
  assert.match(rows[0], /Culham sewage works overflow.* · at the spot: its stream joins the river here, to within the map's precision \(checked on a map\)\d/);
  assert.match(rows[1], /Friday Street \(Henley\) pumping station overflow.* · at the spot\d/);
  assert.match(rows[2], /Rivadale View storm overflow.* · 0\.5 km upstream, under half an hour away\d/);
  assert.match(rows[3], / · 6\.0 km upstream, about 5 h away\d/);
  for (const r of rows.slice(0, 2)) assert.doesNotMatch(r, /0\.0 km|0 h|hour/);
});
