// Plan a swim (src/dipcast/site/plan.js): the plan in the address, the places it starts from, and
// which spots it lists, in which order. The sentences each row gives are the page's (site_planner).
const {test} = require('node:test');
const assert = require('node:assert/strict');
const L = require('../src/dipcast/site/levels.js');
const P = require('../src/dipcast/site/plan.js');
L.setToday('2026-09-30');
const DATES = ['2026-09-30', '2026-10-01', '2026-10-02', '2026-10-03', '2026-10-04'];

test('a plan survives the address it is written to, and your own position is never in it', () => {
  const plan = {day: '2026-10-03', from: {name: 'Newport, Isle of Wight', lat: 50.7, lon: -1.29}, within: 30, kind: 'lake'};
  assert.deepEqual(P.readPlan(P.planHash(plan), DATES), plan);
  const here = P.planHash({...plan, from: {here: true}});
  assert.match(here, /from=here/);
  assert.doesNotMatch(here, /at=/);
  assert.deepEqual(P.readPlan(here, DATES).from, {here: true});
  assert.equal(P.planHash({...plan, kind: 'all'}).includes('kind'), false);
});
test('an address with a plan is read on its own; one without keeps the plan last shown', () => {
  const was = {day: '2026-10-02', from: {name: 'Kendal', lat: 54.33, lon: -2.75}, within: 10, kind: 'lake'};
  assert.deepEqual(P.readPlan('', DATES, was), was);   // the header's link to plan/
  // A link to Ilkley's rivers and lakes is not Ilkley's lakes because lakes were picked a moment ago.
  assert.deepEqual(P.readPlan('#from=Ilkley&at=53.92,-1.82&within=30', DATES, was),
    {day: '2026-10-02', from: {name: 'Ilkley', lat: 53.92, lon: -1.82}, within: 30, kind: 'all'});
});
// Compare these spots (20 Oct 2026): an open comparison is in the address, so a shared link opens on it.
test('a comparison survives the address, and is there only while it is open', () => {
  const plan = {day: '2026-10-03', from: {name: 'Oxford', lat: 51.752, lon: -1.2577}, within: 30, kind: 'all',
    compare: ['osm-thames-long-bridges', 'bw-ukj1403-11947', 'thames-port-meadow']};
  const hash = P.planHash(plan);
  assert.equal(hash, '#day=2026-10-03&from=Oxford&at=51.752%2C-1.2577&within=30&compare=osm-thames-long-bridges%2Cbw-ukj1403-11947%2Cthames-port-meadow');
  assert.deepEqual(P.readPlan(hash, DATES), plan);
  // Closed: no compare in the address, and none read from it.
  const {compare, ...closed} = plan;
  assert.doesNotMatch(P.planHash(closed), /compare/);
  assert.deepEqual(P.readPlan(P.planHash(closed), DATES), closed);
  // Open with nothing chosen yet: open, on the first spots shown (planCompareIds).
  assert.deepEqual(P.readPlan('#from=Oxford&at=51.752,-1.2577&compare=', DATES).compare, []);
  // At most three, each once, none empty or absurdly long.
  assert.deepEqual(P.readPlan('#compare=a,,a,b,' + 'x'.repeat(101) + ',c,d', DATES).compare, ['a', 'b', 'c']);
  // The header's link (no plan in the address) keeps the comparison last shown, as it keeps the rest.
  assert.deepEqual(P.readPlan('', DATES, plan).compare, plan.compare);
  // A plan's link without one is read on its own: the comparison open a moment ago is not carried over.
  assert.equal('compare' in P.readPlan('#from=Ilkley&at=53.92,-1.82&within=30', DATES, plan), false);
});
test('a comparison shows the spots asked for that are still in the plan, else the first three shown', () => {
  const shown = ['a', 'b', 'c', 'd', 'e'].map(id => ({id}));
  assert.deepEqual(P.planCompareIds(undefined, shown), ['a', 'b', 'c']);           // the default: the first three shown
  assert.deepEqual(P.planCompareIds([], shown), ['a', 'b', 'c']);
  assert.deepEqual(P.planCompareIds(['e', 'b'], shown), ['e', 'b']);               // two chosen, in the order chosen
  assert.deepEqual(P.planCompareIds(['d', 'gone', 'd', 'a', 'c'], shown), ['d', 'a', 'c']);   // out of reach, or twice: dropped
  assert.deepEqual(P.planCompareIds(['e', 'gone'], shown), ['e', 'a', 'b']);       // one left: filled from the top to three
  assert.deepEqual(P.planCompareIds(['gone'], shown.slice(0, 2)), ['a', 'b']);     // a plan of two
  assert.deepEqual(P.planCompareIds(['a'], shown.slice(0, 1)), ['a']);              // one spot: the page offers no comparison
});
// The day strip (index.html, planStrip; 20 Oct 2026) writes the day it marks to the address as day= did
// with the select, and a link opens on that day.
test('each of the five days the strip offers survives the address', () => {
  const plan = {from: {name: 'Oxford', lat: 51.752, lon: -1.2577}, within: 30, kind: 'all'};
  for (const day of DATES) {
    assert.match(P.planHash({...plan, day}), new RegExp(`^#day=${day}&`));
    assert.equal(P.readPlan(P.planHash({...plan, day}), DATES).day, day);
  }
  assert.equal(P.readPlan('#day=2026-10-09&from=Oxford&at=51.752,-1.2577', DATES).day, DATES[0]);   // a day the strip does not offer: the first
  assert.equal(P.readPlan('#from=Oxford&at=51.752,-1.2577', DATES, {day: DATES[3]}).day, DATES[3]);   // none in the link: the day last marked
});
test('what an address cannot mean is left at the default', () => {
  const p = P.readPlan('#day=2026-12-25&within=7&kind=ocean&from=Paris&at=48.86,2.35', DATES);
  assert.deepEqual(p, {day: DATES[0], from: null, within: 20, kind: 'all'});   // a day out of the forecast, a distance not offered, a place outside Britain
  assert.equal(P.readPlan('#from=Kendal', DATES).from, null);   // a name without a position
  assert.equal(P.readPlan('#within=0', DATES).within, 0);   // any distance
  assert.equal(P.readPlan('#from=' + 'x'.repeat(200) + '&at=54,-2', DATES).from.name.length, 80);
});
// The plan last shown, kept in this browser (index.html, PLAN_KEY), opens again after a reload or on a later
// visit: until 20 Oct 2026 the header's link then opened an empty plan (post-deploy QA).
test('the plan kept in this browser opens again: a day gone by is left for today, and a day picked on the list comes first', () => {
  const plan = {day: DATES[2], from: {name: 'Kendal', lat: 54.33, lon: -2.75}, within: 10, kind: 'lake', compare: ['a', 'b']};
  const kept = P.planHash(plan);
  assert.deepEqual(P.planKept(kept, DATES), plan);
  assert.equal(P.planKept(kept, DATES, DATES[4]).day, DATES[4]);   // the day picked on the list in this visit
  assert.equal(P.planKept(kept, DATES, null).day, DATES[2]);       // "Today and tomorrow" on the list: the plan's own day
  const later = DATES.slice(3);                                    // a later visit, the plan's day gone by
  assert.equal(P.planKept(kept, later).day, null);
  assert.equal(P.readPlan('', later, P.planKept(kept, later)).day, later[0]);   // the header's link: the first day, the rest kept
  assert.deepEqual(P.readPlan('', later, P.planKept(kept, later)).from, plan.from);
  // Your own location is never kept: "here" asks again (index.html, planLocate).
  assert.deepEqual(P.planKept(P.planHash({...P.PLAN_DEFAULT, from: {here: true}}), DATES).from, {here: true});
  // Nothing kept, storage refused, or something no address could mean: the empty plan.
  assert.deepEqual(P.planKept(null, DATES), P.PLAN_DEFAULT);
  assert.deepEqual(P.planKept('#from=Paris&at=48.86,2.35&day=x', DATES), P.PLAN_DEFAULT);
  // The page starts its first plan from the kept one, and writes each plan shown back, with the address.
  const app = require('node:fs').readFileSync(require('node:path').join(__dirname, '..', 'src', 'dipcast', 'site', 'index.html'), 'utf8');
  assert.ok(app.includes("if (!PLAN_READ) { PLAN = planKept(stored(PLAN_KEY), planDates(), VIEW.day); PLAN_READ = true; }"));
  assert.ok(app.includes('try { localStorage.setItem(PLAN_KEY, h); }') && app.includes("const PLAN_KEY = 'dipcast.plan';"));
  assert.ok(!app.includes("history.replaceState(history.state, '', planPath() + planHash(PLAN))"));   // every write goes through planAddress
});
// A town typed in the list's search offers a plan from it (index.html, offerOnMap): until 20 Oct 2026 "Ilkley"
// listed the one spot named for it, and Plan a swim then wanted the town typed again (post-deploy QA).
test('a town from the list\'s search opens a plan from it, with the reach and day of the plan last shown', () => {
  const ilkley = {name: 'Ilkley', lat: 53.92, lon: -1.82};
  const last = {day: DATES[3], from: {name: 'Kendal', lat: 54.33, lon: -2.75}, within: 10, kind: 'lake', compare: ['a', 'b']};
  const h = P.planFromPlace(ilkley, last, 'river');
  assert.equal(h, `#day=${DATES[3]}&from=Ilkley&at=53.92%2C-1.82&within=10&kind=river`);
  assert.deepEqual(P.readPlan(h, DATES), {day: DATES[3], from: ilkley, within: 10, kind: 'river'});   // the list's kind; no comparison of other spots
  // Nothing shown before: the first day, 20 miles, every kind; a chip that is not a kind is every kind.
  assert.deepEqual(P.readPlan(P.planFromPlace(ilkley, P.PLAN_DEFAULT, 'ocean'), DATES), {day: DATES[0], from: ilkley, within: 20, kind: 'all'});
  // The page: a plan from each place offered, before the map's offers, and a link that opens the plan it names.
  const app = require('node:fs').readFileSync(require('node:path').join(__dirname, '..', 'src', 'dipcast', 'site', 'index.html'), 'utf8');
  assert.ok(app.includes('href="${esc(planPath() + planFromPlace(p, base, VIEW.filter))}" data-plan-place>') && app.includes('box.innerHTML = nearRows + plans + `<li class="area-head"><h3>On the map'));
  assert.ok(app.includes('openPlan(new URL(a.href).hash)') && app.includes("history.pushState({ view: 'plan', from: shown }, '', planPath() + hash)"));
});

const index = P.placeIndex({places: [['Newport', 51.59, -3.0], ['Kendal', 54.33, -2.75], ['Ambleside', 54.43, -2.96],
  ['Pooley Bridge', 54.61, -2.82], ['Ynys Môn', 53.27, -4.33], ['Newport, Isle of Wight', 50.7, -1.29], ['Nowhere', 10, 10], 'junk']});
test('places are matched as typed, beginning first, without case, accents or punctuation counting', () => {
  assert.equal(index.length, 6);   // a position outside Britain, and an entry that is not a place, are dropped
  assert.deepEqual(P.placeMatches(index, 'new').map(p => p.name), ['Newport', 'Newport, Isle of Wight']);
  assert.deepEqual(P.placeMatches(index, 'BRIDGE').map(p => p.name), ['Pooley Bridge']);   // a later word
  assert.deepEqual(P.placeMatches(index, 'ynys mon').map(p => p.name), ['Ynys Môn']);
  assert.deepEqual(P.placeMatches(index, '  '), []);
  assert.equal(P.placeMatches(index, 'n', 1).length, 1);
});
test('a name on its own is the biggest place of that name; a name as offered is that place', () => {
  assert.equal(P.placeNamed(index, 'newport').lat, 51.59);
  assert.equal(P.placeNamed(index, 'Newport, Isle of Wight').lat, 50.7);
  assert.equal(P.placeNamed(index, 'Kendle'), null);
  assert.equal(P.placeNamed(index, ''), null);
});
// A place typed in full, the only one offered, starts the plan as a pick does (index.html, planType): on an
// iPhone, tapping the one offer after typing it whole changed nothing, so nothing started (QA, 20 Oct 2026).
test('a place typed in full that is the only one offered is the place; while another begins with it, none yet', () => {
  const only = t => (P.placeOnly(P.placeMatches(index, t), t) || {}).name || null;
  assert.equal(only('Kendal'), 'Kendal');
  assert.equal(only('kendal '), 'Kendal');                                 // case and spaces do not count
  assert.equal(only('Ynys Mon'), 'Ynys Môn');                              // nor accents
  assert.equal(only('Newport, Isle of Wight'), 'Newport, Isle of Wight');
  assert.equal(only('Kend'), null);                                        // not in full
  assert.equal(only('Newport'), null);                                     // two Newports: still a choice
  assert.equal(only('Bridge'), null);                                      // "Pooley Bridge" only has it as a later word
  const app = require('node:fs').readFileSync(require('node:path').join(__dirname, '..', 'src', 'dipcast', 'site', 'index.html'), 'utf8');
  const at = app.indexOf('async function planType('), body = app.slice(at, app.indexOf('\n}\n', at));
  assert.ok(body.includes('if (!commit && !placeOnly(offers, t)) return;'));
  assert.ok(body.indexOf('placeOnly(offers, t)') < body.indexOf('input.blur()'));   // and leaves the field, so the keyboard closes
});
test('postcodes are recognised, so the page can say they do not work yet', () => {
  for (const pc of ['LA22 9', 'la22', 'SW1A 1AA', 'M1', 'B33 8TH']) assert.equal(P.looksLikePostcode(pc), true, pc);
  for (const name of ['Bath', 'Ely', 'Kendal', 'A1 road']) assert.equal(P.looksLikePostcode(name), false, name);
});
// The page's own handling of the field (index.html, planType). On an iPhone a place picked from the offers
// started the plan but left the keyboard up over it (QA, 20 Oct 2026): a place found now leaves the field,
// after the plan is drawn, as Enter does; one not found keeps it, to type again.
test('a place found leaves the field, so a phone keyboard closes over the plan; one not found keeps it', () => {
  const app = require('node:fs').readFileSync(require('node:path').join(__dirname, '..', 'src', 'dipcast', 'site', 'index.html'), 'utf8');
  const at = app.indexOf('async function planType('), body = app.slice(at, app.indexOf('\n}\n', at));
  const blur = body.indexOf('if (input && document.activeElement === input) input.blur();');
  assert.ok(at > 0 && blur > body.indexOf('drawPlan(moved);') && blur > body.indexOf('No town, village or district called'));
  assert.ok(app.includes("input.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); input.blur(); } });"));
});

// Spots on a line north of the start, a mile apart, with the levels given for 1 October.
const spot = (id, miles, l, extra = {}) => ({id, name: id, kind: 'river', source: 'curated', miles, upstream_summary: {overflows: 3},
  location: {mode: 'river'}, now: {label: 'low'}, ...extra,
  days: DATES.map(date => ({date, label: date === '2026-10-01' ? l : 'low', risk: {low: 0.05, moderate: 0.2, high: 0.5, 'very high': 0.8}[date === '2026-10-01' ? l : 'low']}))});
const milesOf = s => s.miles;
test('low risk first, then no monitored overflow found upstream, nearest first, then the rest by level and distance', () => {
  const spots = [spot('far-low', 15, 'low'), spot('high', 3, 'high'), spot('near-low', 4, 'low'), spot('moderate', 9, 'moderate'),
    spot('clear', 6, 'low', {upstream_summary: {overflows: 0}}), spot('away', 40, 'low'), spot('failed', 2, 'low', {error: 'forecast failed: no rain'}),
    spot('poor', 1, 'low', {classification: {class: 'poor'}})];
  const r = P.planSpots(spots, {day: '2026-10-01', within: 20, kind: 'all'}, milesOf);
  assert.deepEqual(r.groups.map(g => g.map(o => o.s.id)), [['near-low', 'far-low'], ['clear'], ['moderate', 'poor', 'high'], ['failed']]);
  assert.equal(r.count, 7);
  assert.equal(r.nearest, null);
  assert.deepEqual(r.groups[0].map(o => o.level), ['low', 'low']);
  assert.deepEqual(r.groups[1].map(o => o.level), [L.NO_OVERFLOWS]);   // never under a "low" heading (20 Oct 2026)
  assert.equal(P.planSpots(spots, {day: '2026-10-01', within: 0, kind: 'all'}, milesOf).count, 8);   // any distance
});
test('the kind narrows the plan; with nothing in reach, the nearest of that kind is named', () => {
  const spots = [spot('river', 2, 'low'), spot('lake', 25, 'low', {kind: 'lake'}), spot('bw', 31, 'low', {kind: 'lake', source: 'designated'})];
  const lakes = P.planSpots(spots, {day: '2026-10-01', within: 20, kind: 'lake'}, milesOf);
  assert.equal(lakes.count, 0);
  assert.equal(lakes.nearest.s.id, 'lake');
  assert.equal(P.reachFor(lakes.nearest.miles), 30);
  assert.deepEqual(P.planSpots(spots, {day: '2026-10-01', within: 50, kind: 'designated'}, milesOf).groups[0].map(o => o.s.id), ['bw']);
  assert.equal(P.planSpots([], {day: '2026-10-01', within: 5, kind: 'all'}, milesOf).nearest, null);
});
test('another day is suggested only when clearly more of the spots are low then', () => {
  // On 1 October: a spots high, the rest low; every other day all low.
  const mk = (n, high) => Array.from({length: n}, (_, i) => spot('s' + i, i, i < high ? 'high' : 'low'));
  assert.deepEqual(P.betterDay(mk(4, 3), '2026-10-01', DATES), {date: '2026-09-30', low: 4, was: 1});
  assert.equal(P.betterDay(mk(19, 1), '2026-10-01', DATES), null);   // 19 against 18
  assert.equal(P.betterDay(mk(4, 3), '2026-09-30', DATES), null);   // the day picked is the best
  // Spots whose forecast does not change from day to day do not count.
  assert.equal(P.betterDay([spot('clear', 1, 'low', {upstream_summary: {overflows: 0}})], '2026-10-01', DATES), null);
});
test('distances read as a person says them', () => {
  assert.deepEqual([0.4, 1, 1.04, 7.66, 12.4].map(P.milesAway), ['under a mile away', '1 mile away', '1 mile away', '7.7 miles away', '12 miles away']);
  assert.deepEqual([3, 5, 21, 50, 51].map(P.reachFor), [5, 5, 30, 50, 0]);
});

test('the search finds a river or lake by its name, its other name or the town it is near, never by a generic word', () => {
  const doc = {waters: [
    ['River Derwent', '', 'river', 'Malton', 54.0, -0.89, 54.17, -0.73, 54.0954, -0.8326, 119],
    ['River Derwent', '', 'river', 'Wirksworth', 52.87, -1.7, 53.36, -1.32, 53.0987, -1.5289, 92],
    ['River Wye', 'Afon Gwy', 'river', 'Monmouth', 51.62, -3.04, 52.12, -2.56, 51.8362, -2.6701, 125],
    ['River Kennet', '', 'river', 'Hungerford', 51.39, -1.85, 51.47, -1.03, 51.42, -1.5, 107],
    ['Rydal Water', '', 'lake', 'Ambleside', 54.44, -3.0, 54.45, -2.99, 54.4455, -2.9916, 1],
    ['Nowhere Beck', '', 'river', 'Paris', 48.8, 2.3, 48.9, 2.4, 48.85, 2.35, 3],   // outside GB: dropped
  ]};
  const ix = P.waterIndex(doc), names = q => P.waterMatches(ix, q).map(w => `${w.name} / ${w.near}`);
  assert.equal(ix.length, 5);
  assert.deepEqual(ix[3].box, [[51.39, -1.85], [51.47, -1.03]]);
  assert.equal(ix[4].kind, 'lake');
  assert.deepEqual(names('kennet'), ['River Kennet / Hungerford']);
  assert.deepEqual(names('River  KENNET'), ['River Kennet / Hungerford']);
  assert.deepEqual(names('derwent'), ['River Derwent / Malton', 'River Derwent / Wirksworth']);   // the longest first
  assert.deepEqual(names('derwent wirks'), ['River Derwent / Wirksworth']);   // the town tells them apart
  assert.deepEqual(names('gwy'), ['River Wye / Monmouth']);   // the other name
  assert.deepEqual(names('rydal'), ['Rydal Water / Ambleside']);
  assert.deepEqual(names('river'), []);   // a generic word alone
  assert.deepEqual(names('water'), []);
  assert.deepEqual(names('malton'), []);   // a town alone is offered as a place, not as its rivers
  assert.deepEqual(names('ke'), []);   // under three letters
  assert.equal(P.waterMatches(ix, 'derwent', 1).length, 1);
  assert.deepEqual(P.waterIndex(null), []);
});
// The line under each row that every Oxford row repeated (outside review, 22 Oct 2026): said once under the
// count where two or more rows share it (index.html, planBasis), and kept under a row whose line differs.
test('a line most rows share is said once, and who it is said of', () => {
  const tw = "Thames Water's overflows.", uu = "United Utilities' overflows.";
  assert.deepEqual(P.planShared([tw, tw, tw, tw, tw, tw, tw, tw]), {line: tw, n: 8, m: 8});
  assert.deepEqual(P.planShared([uu, tw, tw, '', tw]), {line: tw, n: 3, m: 4});
  assert.deepEqual(P.planShared([uu, tw, uu, tw]), {line: uu, n: 2, m: 4});   // a tie: the earlier row's
  assert.deepEqual(P.planShared([uu, tw, '']), {line: '', n: 0, m: 2});         // none shared: each row keeps its own
  assert.deepEqual(P.planShared([]), {line: '', n: 0, m: 0});
  // Oxford, Skipton, Bath, Kendal and Exeter's plans for Saturday 24 Oct 2026, as the live data had them on 22 Oct.
  assert.equal(P.planSharedWho(8, 8, 8), 'All 8 spots');
  assert.equal(P.planSharedWho(9, 12, 14), '9 of the 12 spots with a forecast');
  assert.equal(P.planSharedWho(2, 2, 5), 'Both spots with a forecast');
  assert.equal(P.planSharedWho(20, 20, 27), 'All 20 spots with a forecast');
  assert.equal(P.planSharedWho(2, 2, 2), 'Both spots');
  assert.equal(P.planSharedWho(3, 5, 5), '3 of these 5 spots');
  // The page asks for it in the order the rows are drawn, and says it in the line under the count.
  const app = require('node:fs').readFileSync(require('node:path').join(__dirname, '..', 'src', 'dipcast', 'site', 'index.html'), 'utf8');
  assert.match(app, /getElementById\('plan-basis'\)\.innerHTML = r\.count \? planBasis\(r\.groups\.flat\(\)\)/);
  assert.match(app, /own === PLAN_SHARED \? '' : own/);
});

// Where a plan starts (review C6). With a position "Near me" took on this page, the plan lists the nearest spots
// at once; without one it suggests the areas with the most spots at low risk. The page never asks for a position
// itself, and the position is kept in no storage: the privacy notice says it "is not stored, and it is gone when
// you close the page".
test('a plan starts from your position only if this page already has it, else from nowhere', () => {
  const kendal = {name: 'Kendal', lat: 54.33, lon: -2.75};
  assert.deepEqual(P.planStart(null, [54.4, -2.9]), {here: true});   // "Near me" on the list has asked
  assert.equal(P.planStart(null, null), null);                       // no position: the areas are suggested
  assert.equal(P.planStart(null, undefined), null);
  assert.deepEqual(P.planStart(kendal, [54.4, -2.9]), kendal);         // a place in the address or kept plan wins
  assert.deepEqual(P.planStart({here: true}, null), {here: true});     // "from=here": asked only if already allowed
});
const at = (id, area, lat, l, extra = {}) => ({...spot(id, 0, l, extra), area, lat, lon: -2});
const flatMiles = (a, b) => Math.hypot(a[0] - b[0], (a[1] - b[1]) * 0.6) * 69;
test('the areas suggested are those with the most spots at low risk on the day, each from its middle', () => {
  const spots = [at('l1', 'Lakes', 54.4, 'low'), at('l2', 'Lakes', 54.5, 'low'), at('l3', 'Lakes', 54.6, 'high'),
    at('d1', 'Dales', 54.0, 'low'), at('d2', 'Dales', 54.1, 'low'),
    at('c1', 'Coast', 50.0, 'low'), at('c2', 'Coast', 52.0, 'moderate'),
    at('f1', 'Fens', 52.5, 'low', {kind: 'lake'}), at('m1', 'Moors', 54.3, 'high')];
  const a = P.planAreas(spots, {day: '2026-10-01', kind: 'all'}, flatMiles);
  // Most at low risk first; equal counts by name; three at most; none with nothing at low risk. The counts are the
  // plan's that each opens: Coast's two spots are 69 miles from its middle, past the 50 offered, so its plan would
  // show none and it is not suggested (it was, as "1 of 2", until 17 Dec 2026).
  assert.deepEqual(a.map(x => [x.area, x.low, x.total]), [['Dales', 2, 2], ['Lakes', 2, 3], ['Fens', 1, 1]]);
  assert.deepEqual([a[1].lat, a[1].lon], [54.5, -2]);   // the middle of the Lakes spots
  assert.equal(a[1].within, 10);                          // 6.9 miles to the farthest
  assert.equal(P.planAreas(spots, {day: '2026-10-01', kind: 'all'}, flatMiles, 9).find(x => x.area === 'Coast'), undefined);
  // A spot of another area inside the ring is counted, as the plan shows it: from the Fells' middle (54.35, 10 miles)
  // the Lakes' l1 (54.4) and Moors' m1 (54.3) are in, beside its own two; l2 (54.5, 10.4 miles) is not.
  const near = P.planAreas([...spots, at('y1', 'Fells', 54.25, 'low'), at('y2', 'Fells', 54.45, 'low')], {day: '2026-10-01', kind: 'all'}, flatMiles, 9);
  assert.deepEqual(near.filter(x => x.area === 'Fells').map(x => [x.within, x.total, x.low]), [[10, 4, 3]]);
  // Another day counts that day's levels: on 30 September every spot is low.
  assert.deepEqual(P.planAreas(spots, {day: '2026-09-30', kind: 'all'}, flatMiles).map(x => x.area), ['Lakes', 'Dales', 'Fens']);
  // The kind chosen narrows the count, as it narrows the plan.
  assert.deepEqual(P.planAreas(spots, {day: '2026-10-01', kind: 'lake'}, flatMiles).map(x => x.area), ['Fens']);
  // A forecast built before spots had areas: nothing suggested, rather than a group with no name.
  assert.deepEqual(P.planAreas([...spots, at('x', undefined, 53, 'low')], {day: '2026-10-01', kind: 'all'}, flatMiles), []);
  assert.deepEqual(P.planAreas([], {day: '2026-10-01', kind: 'all'}, flatMiles), []);
  // Each is a plan's address: the area's middle and distance, the day and kind as they stand, no comparison.
  const hash = P.planFromArea(a[0], {day: '2026-10-01', kind: 'all', within: 5, compare: ['l1']});
  assert.deepEqual(P.readPlan(hash, DATES), {day: '2026-10-01', from: {name: 'Dales', lat: 54.05, lon: -2}, within: 5, kind: 'all'});
});
test('the page starts the plan from a position it has, suggests areas without one, and never asks or stores', () => {
  const app = require('node:fs').readFileSync(require('node:path').join(__dirname, '..', 'src', 'dipcast', 'site', 'index.html'), 'utf8');
  const body = name => { const i = app.indexOf(`function ${name}(`); return app.slice(i, app.indexOf('\n}\n', i)); };
  const render = body('renderPlan'), draw = body('drawPlan'), suggest = body('planSuggest');
  assert.ok(render.includes('PLAN.from = planStart(PLAN.from, VIEW.here);'));
  // The one call that may reach for a position on opening is the quiet one, for a plan that says "from=here".
  assert.ok(!/geolocation/.test(render) && render.includes('if (PLAN.from && PLAN.from.here && !VIEW.here) planLocate(true);'));
  assert.match(body('planLocate'), /if \(!quiet\) return go\(\);\n {2}if \(navigator\.permissions\) navigator\.permissions\.query\(\{ name: 'geolocation' \}\)\.then\(s => \{ if \(s\.state === 'granted'\) go\(\); \}\)/);
  // Without a place: the tile that asks for one, then the areas.
  assert.match(draw, /if \(!from\) \{[^}]*Where are you starting from\?[\s\S]*?\+ planSuggest\(\);\n {4}return; \}/);
  assert.ok(suggest.includes('planAreas(DATA.spots, PLAN,') && !/geolocation|Storage/.test(suggest));
  assert.match(suggest, /Most \$\{planNoun\(2\)\} at low risk \$\{on\}/);
  // A reload keeps the list's view in session storage, never your position.
  assert.ok(app.includes('const { here, geoMsg, ...rest } = VIEW;'));
  assert.equal((app.match(/sessionStorage\.setItem\(/g) || []).length, 1);
});

// 17 December 2026: one search for a river, a place, a town or a postcode, and an answer of a best bet and a plan B.
test('the search finds a river by its name, and a place by every word typed', () => {
  const spots = [spot('lune-a', 1, 'low', {name: "Devil's Bridge, Kirkby Lonsdale", river: 'River Lune', lat: 54.2, lon: -2.6}),
    spot('lune-b', 2, 'low', {name: "Crook o' Lune", river: 'River Lune', lat: 54.1, lon: -2.7}),
    spot('wharfe', 3, 'low', {name: 'Burnsall', river: 'River Wharfe', lat: 54.05, lon: -1.95}),
    spot('lunes', 4, 'low', {name: 'Lunesdale', river: 'Lunes Beck', lat: 54.3, lon: -2.5})];
  const r = P.planRivers(spots, 'lune');
  assert.deepEqual(r.map(x => [x.name, x.n]), [['River Lune', 2], ['Lunes Beck', 1]], 'the river with the name first, then by how many places');
  assert.deepEqual([r[0].lat, r[0].lon], [54.15, -2.65], 'a river is placed at the middle of its listed places');
  assert.deepEqual(P.planRivers(spots, 'river lune').map(x => x.name), ['River Lune']);
  assert.deepEqual(P.planRivers(spots, 'x'), [], 'one letter finds nothing');
  assert.deepEqual(P.planPlaces(spots, 'devils bridge').map(s => s.id), ['lune-a'], "an apostrophe is not needed");
  assert.deepEqual(P.planPlaces(spots, 'crook lune').map(s => s.id), ['lune-b'], 'every word, in any order');
  assert.equal(P.searchKey("Crook o\u2019 Lune"), 'crook o lune');
});
test('a place under official advice is never suggested, and comes back apart (19 Dec 2026, Ullswater as plan B)', () => {
  const ADVICE = [{line: 'Advice against bathing due to sewage', publisher: 'Environment Agency', link: 'https://environment.data.gov.uk/bwq/x',
    since: '2026-12-17', checked: '2026-12-18', state: 'checked', restricts: true}];
  const spots = [spot('advised-near', 1, 'low', {catchment: 'a', official: ADVICE}),
    spot('clear', 2, 'low', {catchment: 'a'}),
    spot('advised-apart', 3, 'low', {catchment: 'b', official: ADVICE}),
    spot('apart', 9, 'moderate', {catchment: 'b'}),
    spot('notice-only', 4, 'low', {catchment: 'a', official: [{...ADVICE[0], restricts: false}]})];
  const byId = new Map(spots.map(s => [s.id, s])), p = {day: '2026-10-01', within: 20, kind: 'all'};
  const A = P.planAnswer(P.planSpots(spots, p, milesOf), p, byId, milesOf);
  assert.equal(A.best.s.id, 'clear', 'the nearest low place under advice is passed over');
  assert.equal(A.backup.s.id, 'notice-only', 'not the low place in another catchment that is under advice');
  assert.deepEqual(A.others.map(o => o.s.id), ['apart']);
  assert.deepEqual(A.advised.map(o => o.s.id), ['advised-near', 'advised-apart'], 'listed apart, nearest first');
  // Picked or kept by the visitor: kept, and not listed apart again.
  const mine = P.planAnswer(P.planSpots(spots, p, milesOf), {...p, spot: 'advised-near', backup: 'advised-apart'}, byId, milesOf);
  assert.deepEqual([mine.best.s.id, mine.backup.s.id, mine.advised.length], ['advised-near', 'advised-apart', 0]);
  // Everything within reach under advice: nothing suggested, all of it apart.
  const only = spots.filter(s => s.official && s.official[0].restricts), byOnly = new Map(only.map(s => [s.id, s]));
  const none = P.planAnswer(P.planSpots(only, p, milesOf), p, byOnly, milesOf);
  assert.deepEqual([none.best, none.backup, none.advised.length], [null, null, 2]);
});
test('a river picked in the search is kept in the address, and an earlier river is not', () => {
  const plan = {day: '2026-10-03', from: {name: 'River Lune', lat: 54.15, lon: -2.65}, within: 20, kind: 'all', river: 'River Lune'};
  assert.equal(P.readPlan(P.planHash(plan), DATES).river, 'River Lune');
  assert.equal(P.readPlan(P.planHash({...plan, river: undefined}), DATES).river, undefined);
});
test('the best bet is on the river searched, and plan B is in another catchment when one is as good', () => {
  const spots = [spot('other-lune', 1, 'moderate', {river: 'River Lune', catchment: 'lune'}),
    spot('lune', 2, 'low', {river: 'River Lune', catchment: 'lune'}),
    spot('lune-2', 3, 'low', {river: 'River Lune', catchment: 'lune'}),
    spot('ribble', 9, 'low', {river: 'River Ribble', catchment: 'ribble'}),
    spot('kent-high', 4, 'high', {river: 'River Kent', catchment: 'kent'})];
  const byId = new Map(spots.map(s => [s.id, s])), p = {day: '2026-10-01', within: 20, kind: 'all', river: 'River Lune'};
  const A = P.planAnswer(P.planSpots(spots, p, milesOf), p, byId, milesOf);
  assert.equal(A.best.s.id, 'lune', 'the first the plan lists on the Lune: low before moderate');
  assert.equal(A.backup.s.id, 'ribble', 'low and on another river beats low on the same one, though farther');
  assert.deepEqual(A.others.map(o => o.s.id), ['lune-2', 'other-lune', 'kent-high']);
  // A place picked is the best bet whatever its level, and a plan B kept is kept.
  const kept = P.planAnswer(P.planSpots(spots, p, milesOf), {...p, spot: 'kent-high', backup: 'lune-2'}, byId, milesOf);
  assert.deepEqual([kept.best.s.id, kept.backup.s.id], ['kent-high', 'lune-2']);
  // Nothing in reach: no answer.
  assert.equal(P.planAnswer(P.planSpots(spots, {...p, within: 5}, s => s.miles + 50), {...p, within: 5}, byId, s => s.miles + 50).best, null);
  assert.equal(P.planApart(spots[0], spots[3]), true);
  assert.equal(P.planApart(spots[0], spots[1]), false);
  assert.equal(P.planApart(spots[0], {id: 'x'}), false, 'no catchment known: not said to be apart');
});
