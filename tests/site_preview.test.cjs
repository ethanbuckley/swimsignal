// The redesign preview (src/dipcast/site/preview/; docs/DESIGN.md, "A redesign kept as a preview"). Its composition is
// its own; what it says is not. These hold the rules that are about truth: the level is levels.js's own, the modelled
// score and the missing coverage are kept apart from it, an official notice comes first, "No monitored overflow found
// upstream" is never low, one date runs through the whole page, and nothing is called safe or clean.
//   node --test tests/site_preview.test.cjs
process.env.TZ = 'Europe/London';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
const L = require(path.join(SITE, 'levels.js')), EA = require(path.join(SITE, 'eatoday.js'));
Object.assign(globalThis, L, EA);   // in the page the two files' names are globals; model.js uses only what they export
const M = require(path.join(SITE, 'preview/model.js'));
const PLAN = require(path.join(SITE, 'plan.js')), LISTS = require(path.join(SITE, 'lists.js'));   // the live site's own rules, which the page calls
const read = f => fs.readFileSync(path.join(SITE, 'preview', f), 'utf8');
const PAGE = read('index.html'), JS = read('app.js'), MODEL = read('model.js'), CSS = read('preview.css'), MAP = read('map.js'), ALERTS = read('alerts.js'), HOST = read('host.js'), RIVER = read('river.js');
const LIVE = fs.readFileSync(path.join(SITE, 'index.html'), 'utf8');

const GEN = '2026-11-24T13:21:00+00:00', NOW = Date.parse('2026-11-24T14:00:00Z');
const DAYS = ['2026-11-24', '2026-11-25', '2026-11-26', '2026-11-27', '2026-11-28'], SAT = DAYS[4];
const RISK = {low: 0.05, moderate: 0.2, high: 0.5, 'very high': 0.8};
const spot = (labels, extra = {}) => ({id: 'a', name: 'River Aire, Somewhere', kind: 'river', river: 'River Aire', area: 'Yorkshire', source: 'curated',
  lat: 53.9, lon: -1.8, upstream_summary: {overflows: 10}, location: {mode: 'river'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.02, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 8},
  days: labels.map((l, i) => ({date: DAYS[i], label: l, risk: l ? RISK[l] : null, rain_48h_mm: l ? 4 : null, expected_spilling_overflows: l ? 0.2 : null, in_validated_season: false})),
  weather: {days: DAYS.map(d => ({date: d, tmax: 7, sunrise: '07:43', sunset: '16:01', wind_kmh: 15, gust_kmh: 33}))}, ...extra});
const tarn = extra => spot([], {id: 'tarn', name: 'A Tarn', kind: 'lake', river: '', upstream_summary: {overflows: 0}, days: [],
  error: 'An isolated lake: the river network links no monitored storm overflow to it, so the forecast has nothing to say about it.', ...extra});
const NOTICE = [{line: 'Environment Agency: advice against bathing (harmful algae) since 19 Jun 2026', publisher: 'Environment Agency',
  link: 'https://environment.data.gov.uk/bwq/profiles/profile.html?site=ukj2310-11945', since: '2026-06-19', checked: '2026-10-26', state: 'stale', restricts: true}];
const data = (spots, now = NOW) => M.prepare({generated_at: GEN, build: {live_feeds: {polled_at: '2026-11-24 13:15:08.440499+00:00'}}, spots}, now);
const ALL = ['moderate', 'moderate', 'low', 'high', 'moderate'];

test('the page is out of search engines, shares only the rules, and keeps the live look', () => {
  assert.match(PAGE, /<meta name="robots" content="noindex, nofollow">/);
  assert.deepEqual([...PAGE.matchAll(/<script src="([^"]+)"/g)].map(m => m[1]),
    ['levels.js', 'eatoday.js', 'experience.js', 'lists.js', 'plan.js', 'preview/host.js', 'reviews.js', 'visits.js', 'illness.js',
      'reliability.js', 'seasonal.js', 'evidence.js', 'measured.js', 'timeline.js', 'since.js', 'findwindow.js', 'journal.js', 'passport.js', 'anypoint.js', 'guide.js', 'spotdate.js', 'outing.js', 'outingwatch.js', 'preview/model.js', 'preview/marks.js', 'preview/river.js', 'preview/yesterday.js', 'preview/howtoday.js', 'preview/alerts.js', 'preview/map.js', 'preview/rain.js', 'preview/fivedays.js', 'preview/wildlife.js', 'preview/hours.js', 'preview/lakewind.js', 'preview/space.js', 'preview/journey.js', 'preview/savedback.js', 'preview/swimwindow.js', 'preview/returning.js', 'preview/share.js', 'preview/keep.js', 'preview/app.js']);
  // Every address is read against the site's root, as the live pages' are: the page says where that is, and where it is under it.
  assert.match(PAGE, /<html lang="en-GB" data-home="preview\/" class="nx pn wl">/); assert.match(PAGE, /<base href="\.\.\/">\n<title>/);
  assert.ok(PAGE.indexOf('<base href="../">') < PAGE.indexOf('href="fonts/'), 'the <base> comes before the first relative address');
  for (const [name, text] of [['index.html', PAGE], ['app.js', JS], ['map.js', MAP], ['alerts.js', ALERTS], ['river.js', RIVER]]) assert.doesNotMatch(text.replace('<base href="../">', ''), /["'`(]\.\.\//, `${name}: nothing is asked for from "../"`);
  assert.doesNotMatch(CSS, /text-transform:\s*uppercase|linear-gradient|border-radius:\s*(?:999|[1-9]\d)px|letter-spacing:\s*0?\.\d+em/);   // the looks Ethan named as machine-made
  // The app look (8 December 2026): one typeface, a light bar, and every corner one of three tokens.
  assert.match(CSS, /--font-text: "Figtree", system-ui/); assert.match(CSS, /--font-display: var\(--font-text\);/); assert.doesNotMatch(CSS, /Source S/);
  assert.match(CSS, /--bar: rgba\(255, 255, 255, \.78\)/); assert.match(CSS, /--radius: 12px; --radius-tile: 18px; --radius-big: 24px;/);
  const sizes = new Set([...CSS.matchAll(/font(?:-size)?:[^;]*?(\d+)px/g)].map(m => m[1]));
  assert.deepEqual([...sizes], [], 'every font size is a token');
});

test('nothing in the scripts stops an older iPhone', () => {
  for (const [name, text] of [['app.js', JS], ['model.js', MODEL], ['map.js', MAP], ['alerts.js', ALERTS], ['host.js', HOST], ['river.js', RIVER]]) {
    assert.doesNotMatch(text, /\(\?<[=!]/, `${name}: a lookbehind is refused by Safari before 16.4, and stops the whole script`);
    assert.doesNotMatch(text, /behavior:\s*'instant'/, `${name}: refused by Safari before 15.4`);
    assert.doesNotMatch(text, /\.at\(|structuredClone|\?\?=|\|\|=|&&=/, name);
  }
  assert.match(PAGE, /<link rel="preload" href="data\/spots-lite\.json" as="fetch" crossorigin>/);
});

test('nothing is called safe or clean, and no em-dash is written', () => {
  // One sentence may use the word: the alerts' own, the live page's, which says what no alert does not mean.
  const NOT_CLEAN = 'so no alert does not mean the water is clean';
  assert.ok(LIVE.includes(NOT_CLEAN) && JS.includes(NOT_CLEAN));
  for (const [name, text] of [['index.html', PAGE], ['app.js', JS], ['model.js', MODEL], ['preview.css', CSS], ['map.js', MAP], ['alerts.js', ALERTS], ['host.js', HOST], ['river.js', RIVER]]) {
    assert.doesNotMatch(text.replace(/env\(safe-area-inset-(top|bottom|left|right)\)/g, '').split(NOT_CLEAN).join(''), /\b(safe|clean|safely|cleaner)\b/i, name);   // in push's consent and email's
    assert.doesNotMatch(text, /—/, name);
  }
  assert.match(JS, /not a safety check/);
});

test('one date runs through the answer, the ledger, the line upstream and the places elsewhere', () => {
  const s = spot(ALL), other = spot(['low', 'low', 'low', 'low', 'low'], {id: 'b', name: 'River Aire, Upstream', lat: 53.95}), d = data([s, other]);
  const a = M.answer(s, SAT, d, NOW);
  assert.equal(a.dateLabel, 'Saturday 28 November');
  assert.equal(a.head, 'Moderate risk from sewage spills');
  assert.equal(a.conditions[0].k, 'Rain');
  assert.equal(M.answer(s, DAYS[0], d, NOW).dateLabel, 'Today, Tuesday 24 November');
  const led = M.ledger(s, SAT, d, NOW);
  assert.equal(led[0].label, 'Level on Saturday');
  assert.ok(led.find(r => r.key === 'spill').week.find(w => w.on).date === SAT);
  assert.match(led.find(r => r.key === 'cover').lines.join(' '), /readings from now\. Saturday's level comes from the rain forecast/);
  const line = M.riverLine(s, [{site_id: 'X1', site_name: 'SOMEWHERE/CSO', company: 'Yorkshire Water', distance_km: 2, status: 0, data_state: 'live', feed_updated_at: '2026-11-24T12:48:37+00:00', p_spill_days: [0.5, 0.4, 0.3, 0.2, 0.1]}], null, [s, other], NOW, SAT);
  assert.equal(line.items[0].chance, 0.1, "the overflow's chance is Saturday's, not today's");
  assert.equal(M.elsewhere([s, other], s, SAT, 20, s.id, 'moderate').low[0].week.find(w => w.on).date, SAT);
  assert.equal(M.dayTabs(s, d).map(t => t.short).join(' '), 'Moderate Moderate Low High Moderate');
});

test('the level, the modelled score and the missing coverage are three things', () => {
  const poor = spot(ALL, {classification: {class: 'poor', year: 2025}}), d = data([poor]);
  const a = M.answer(poor, SAT, d, NOW), led = M.ledger(poor, SAT, d, NOW), by = k => led.find(r => r.key === k);
  assert.equal(a.head, 'High risk');
  assert.deepEqual(a.why, ['Rated poor, so every day here is at least high risk.']);
  assert.equal(a.act, L.POOR_ACTION);
  assert.equal(by('level').value, 'High risk');
  assert.equal(M.setApart(led), "The level shown is high, set by the Environment Agency's rating: poor for 2025.", 'the tile says why its score and the level differ');
  const plain = spot(ALL);
  assert.equal(M.setApart(M.ledger(plain, SAT, data([plain]), NOW)), '', 'nothing to say where the score sets the level');
  assert.match(by('level').lines[0], /^Set by the Environment Agency's rating: poor for 2025/);
  assert.equal(by('spill').value, '20 of 100'); assert.equal(by('spill').word, 'moderate');
  assert.match(by('spill').lines[0], /^On its own: moderate risk\. The poor rating raises the level to high risk\./);
  assert.match(by('spill').lines.join(' '), /Not a probability\./);
  assert.equal(by('cover').value, '8 of 10 report');
  assert.match(by('cover').lines[0], /None spilling at the last poll \(Tue 13:15\)\. 2 do not report, so could be spilling unseen\./);
  assert.equal(M.dayTabs(poor, d).map(t => t.short).join(' '), 'High High High High High');
  assert.deepEqual(by('spill').week.map(w => w.score), [20, 20, 5, 50, 20], 'the days still differ in the score');
});

test('a place with no daily forecast is its own answer, never low, and still follows the day', () => {
  const t = tarn(), s = spot(ALL), d = data([s, t]), a = M.answer(t, SAT, d, NOW);
  assert.equal(a.head, L.COVER[L.NO_RIVER]); assert.equal(a.cls, 'lv-clear'); assert.ok(a.everyDay);
  assert.equal(a.dateLabel, 'Saturday 28 November');
  assert.ok(a.notes.includes(L.OTHER_RISKS));
  assert.deepEqual(M.dayTabs(t, d).map(x => x.short), ['', '', '', '', ''], 'its tabs carry the days, not a level');
  assert.match(M.ledger(t, SAT, d, NOW)[0].lines[0], /^Not a low level/);
  const E = M.elsewhere([s, t], s, SAT, 20, s.id, 'moderate');
  assert.deepEqual(E.low, []); assert.equal(E.plain[0].id, 'tarn');
  assert.deepEqual(M.nextSteps(t, SAT, [s, t]), [], 'nothing to steer away from');
});

// 31 Dec 2026: Loweswater has no overflow upstream, so no levelScope line; its note sits under "Not covered".
test('a lake with no daily forecast still says what is known about private sewage there', () => {
  const t = {...tarn(), location: {mode: 'lake', watercourse: 'Loweswater'}}, d = data([t]);
  assert.match(M.ledger(t, SAT, d, NOW).find(r => r.key === 'cover').lines.join(' '), /private sewage as a reason Loweswater is not in good condition/);
});

test('official advice comes first, is kept apart from the level and is never listed as low', () => {
  const adv = spot(['low', 'low', 'low', 'low', 'low'], {id: 'adv', official: NOTICE}), ok = spot(['low', 'low', 'low', 'low', 'low'], {id: 'ok', lat: 53.95}), d = data([adv, ok]);
  const o = M.official(adv), a = M.answer(adv, SAT, d, NOW);
  assert.equal(o.title, 'Official advice'); assert.ok(o.restricts);
  assert.equal(a.act, 'Follow the official advice above first.');
  assert.equal(a.apart, "This level is SwimSignal's forecast. The official advice above is separate.");
  assert.equal(M.lowerDay(adv, SAT), null);
  const E = M.elsewhere([adv, ok], ok, SAT, 20, 'ok', 'low');
  assert.deepEqual(E.low, []); assert.equal(E.advice[0].id, 'adv');
  assert.deepEqual(M.nextSteps(adv, SAT, [adv, ok]).map(x => x.label), ['One place at low risk nearby']);
  assert.ok(JS.indexOf('officialHtml(o)') < JS.indexOf("dayTabsHtml(P.dayTabs(s, DATA)"), 'drawn before the days and the level');
});

test('a lower place is low, or moderate seen from high; a place at high risk is never offered', () => {
  const here = spot(['high', 'high', 'high', 'high', 'high'], {id: 'here'}), low = spot(['low', 'low', 'low', 'low', 'low'], {id: 'low', lat: 53.92}),
    mod = spot(ALL, {id: 'mod', lat: 53.94}), high = spot(['high', 'high', 'high', 'high', 'high'], {id: 'high', lat: 53.96}), all = [here, low, mod, high];
  data(all);
  const E = M.elsewhere(all, here, SAT, 20, 'here', 'high');
  assert.deepEqual([E.low.map(r => r.id), E.moderate.map(r => r.id), E.folded.map(r => r.id), E.lowerThan], [['low'], ['mod'], ['high'], true]);
  assert.equal(M.nextSteps(here, SAT, all)[0].label, '2 lower-risk places nearby');
  const fromMod = M.elsewhere(all, mod, SAT, 20, 'mod', 'moderate');
  assert.equal(fromMod.lowerThan, false); assert.deepEqual(fromMod.folded.map(r => r.id).sort(), ['here', 'high']);
  assert.deepEqual(M.nextSteps(mod, SAT, all).map(x => x.kind), ['nearby', 'day']);
  assert.deepEqual(M.lowerDay(mod, SAT), {date: DAYS[2], level: 'low'});
  assert.deepEqual(M.nextSteps(low, SAT, all), [], 'a low day has nothing to steer away from');
  assert.equal(M.nextSteps(here, SAT, [here, high]).at(-1).kind, 'nearby-none');
  assert.equal(M.nextSteps(here, SAT, [here, high]).at(-1).nearest, null, 'nothing lower within 40 miles: nothing named');
  // Nothing lower within 20 miles, one within 40: named, with its distance and level, as the nearest at lower risk
  // (docs/ALTERNATIVES-NEARBY-2026-12.md). Never a place at high risk, and never past 40 miles.
  // Three places within 20 miles, all high, so the reach does not widen to the nearest eight.
  const far = spot(['low', 'low', 'low', 'low', 'low'], {id: 'far', name: 'River Far, Pool', lat: 53.90 + 0.45}), tooFar = spot(['low', 'low', 'low', 'low', 'low'], {id: 'toofar', lat: 53.90 + 0.65});
  const highs = [high, spot(['high', 'high', 'high', 'high', 'high'], {id: 'h2', lat: 53.98}), spot(['very high', 'very high', 'very high', 'very high', 'very high'], {id: 'h3', lat: 53.85})];
  const none = M.nextSteps(here, SAT, [here, ...highs, far, tooFar]).at(-1);
  assert.equal(none.kind, 'nearby-none'); assert.equal(none.label, 'No listed place within 20 miles is at lower risk on Saturday');
  assert.equal(none.nearest.id, 'far'); assert.match(none.nearest.said, /^3\d miles north$/); assert.equal(none.nearest.words, 'Low risk');
  assert.equal(M.nextSteps(here, SAT, [here, ...highs, tooFar]).at(-1).nearest, null, 'past 40 miles: nothing named');
  assert.equal(M.nearestLower([here, far], here, SAT, 40, 'high'), null, 'the reach is already the widest');
  assert.match(JS, /The nearest at lower risk is <a href="\$\{link\(\{ id: st\.nearest\.id, day \}\)\}">/);
});

test('a place whose files could not be read says so, never "0 monitored storm overflows"', () => {
  assert.match(JS, /if \(!L\.items\.length \|\| \(!got\.up && !got\.detail\)\) return `<section class="upstream" id="upstream" aria-labelledby="upstream-h">\$\{head\}<p class="sec-lede">The list of overflows upstream could not be read just now\./);
});

test('an old forecast is said to be old, and old feeds stop counting as live', () => {
  const late = Date.parse('2026-11-24T22:40:00Z');
  const s = spot(ALL, {now: {label: 'low', risk: 0.02, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 10,
    quiet_by_feed: [{company: 'Yorkshire Water', overflows: 10, updated_at: '2026-11-24T12:48:37+00:00'}]}}), d = data([s], late);
  const i = M.issuedWords(d, late);
  assert.ok(i.stale); assert.match(i.note, /^This forecast is 9 h old, older than usual\./);
  assert.equal(M.issuedWords(d, NOW).stale, false); assert.equal(M.issuedWords(d, NOW).text, 'Issued 13:21, 39 min ago');
  assert.equal(M.answer(s, DAYS[0], d, late).lead, L.LIVE_NONE);
  assert.equal(M.ledger(s, DAYS[0], d, late).find(r => r.key === 'cover').value, 'No live reading');
});

test('a shared link keeps its day, and a day that has passed falls back to today', () => {
  assert.deepEqual(M.parseQuery('?spot=bw-uke4100-08901&day=2026-11-28'), {screen: 'place', id: 'bw-uke4100-08901', day: SAT});
  assert.deepEqual(M.parseQuery('?spot=<script>'), {screen: 'find', view: '', day: null, q: '', area: ''});
  data([spot(ALL)]);
  assert.equal(M.queryFor({id: 'a', day: SAT}), 'spot/a/?day=2026-11-28');
  assert.equal(M.queryFor({id: 'a', day: DAYS[0]}), 'spot/a/', "today's link carries no date, so it never goes out of date");
  assert.equal(M.queryFor({day: DAYS[0]}), './');
  assert.match(JS, /This link was for \$\{esc\(P\.longDate\(route\.day\)\)\}/);
});

test("a river's places run from the top down only where each leads to the next", () => {
  const mk = (id, down) => spot(ALL, {id, name: 'River Aire, ' + id, downstream: down});
  const ws = M.waters([mk('c', []), mk('a', [['b', 5], ['c', 12]]), mk('b', [['c', 7]])], SAT);
  assert.deepEqual(ws[0].rows.map(r => r.id), ['a', 'b', 'c']); assert.ok(ws[0].ordered);
  assert.equal(M.waters([mk('a', [['b', 5]]), mk('b', []), mk('z', [])], SAT)[0].ordered, false);
});

test("a place traced from a main channel takes its place in the river's order, though it is no paddle's end", () => {
  // Burnsall, 11 Dec 2026: its pin sits on a side channel, so the build offers no paddle to or from it (`downstream`,
  // Ethan's 29 Oct rule), but the river's order (`river_below`) has it, and the Wharfe runs top down with it in.
  const mk = (id, down, below) => spot(ALL, {id, name: 'River Wharfe, ' + id, downstream: down, ...(below ? {river_below: below} : {})});
  const ps = [mk('bolton', []), mk('linton', [], [['burnsall', 2.4], ['bolton', 13.3]]), mk('burnsall', undefined, [['bolton', 10.9]])];
  const ws = M.waters(ps, SAT);
  assert.deepEqual(ws[0].rows.map(r => r.id), ['linton', 'burnsall', 'bolton']); assert.ok(ws[0].ordered);
  assert.equal(M.waters(ps.map(p => ({...p, river_below: undefined})), SAT)[0].ordered, false, 'by the paddles alone it is not');
  assert.deepEqual(M.riverBelow({downstream: [['x', 1]]}), [['x', 1]], 'a file from before river_below still orders by its paddles');
  const line = M.riverLine(ps[1], [], null, ps, NOW, SAT);
  assert.deepEqual(line.below.map(b => b.id), ['burnsall', 'bolton']);
  assert.deepEqual(M.riverLine(ps[2], [], null, ps, NOW, SAT).items.filter(i => i.kind === 'place').map(i => [i.id, i.km]), [['linton', 2.4]]);
});

test('search finds bathing waters outside the forecast by name, and shows them with no level', () => {
  const ws = [['Bude Summerleaze', 'ukk3105-34500', 'England'], ['Bude Crooklets', 'ukk3105-34600', 'England'], ['Trá Mór', 'IEX', 'Republic of Ireland'], ['Summerleaze Bude North', 'x1', 'England']];
  assert.deepEqual(M.findWaters(ws, 'bude').map(w => w.id), ['ukk3105-34600', 'ukk3105-34500', 'x1']);   // a name that starts with it first, then A to Z
  assert.deepEqual(M.findWaters(ws, 'tra mor'), [{name: 'Trá Mór', id: 'IEX', where: 'Republic of Ireland'}]);   // accents do not count
  assert.deepEqual(M.findWaters(ws, 'bu'), []);   // two letters would list half a coast
  assert.deepEqual(M.findWaters(null, 'bude'), []);
  assert.equal(M.findWaters(Array.from({length: 20}, (_, i) => ['Bude ' + i, 'b' + i, 'England']), 'bude').length, 6);
  // The nearest to a town: within 15 miles, nearest first, and a water with no position in the file left out.
  const at = {lat: 50.83, lon: -4.54};
  const near = M.watersNear([['Far', 'f', 'England', 52.5, -1.9], ['Summerleaze', 's', 'England', 50.8305, -4.5537], ['Widemouth', 'w', 'England', 50.79, -4.56], ['Nowhere', 'n', 'England']], at);
  assert.deepEqual(near.map(w => w.id), ['s', 'w']);
  assert.ok(near[0].km < 2 && near[1].km > near[0].km && near[0].where === 'England');
  assert.deepEqual(M.watersNear(null, at), []);
  assert.deepEqual(M.watersNear([['A', 'a', 'England', 50.83, -4.54]], null), []);
  assert.equal(M.watersNear(Array.from({length: 9}, (_, i) => ['B' + i, 'b' + i, 'England', 50.83 + i / 1000, -4.54]), at).length, 4);
  // The page lists them as plain links under their own heading: no level word, no level class.
  const src = fs.readFileSync(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview', 'app.js'), 'utf8');
  const block = src.slice(src.indexOf('const outside ='), src.indexOf('// A postcode that is not in the file'));
  assert.match(block, /Bathing waters with no pollution forecast/);
  assert.match(block, /href="water\/\$\{encodeURIComponent\(w\.id\)\}\/"/);
  assert.doesNotMatch(block, /placeRow|rows\(|cls\(|low risk|high risk/i);
});

test('a bathing water that is a forecast place is not drawn or listed as outside the forecast', () => {
  // Dores, Loch Morlich and Luss Bay are Scotland trial places under SEPA's own ids (water_pages.forecast_place).
  const ws = [['Dores', 'sepa-200305', 'Scotland', 57.38, -4.336], ['Aberdeen', 'sepa-233616', 'Scotland', 57.155, -2.078],
    ['Steamer Quay', 'ukk4305-24640', 'England', 50.43, -3.68]];
  const spots = [{ id: 'sepa-200305', name: 'Dores, Loch Ness' }, { id: 'bw-ukk4305-24640', name: 'Steamer Quay' }, { id: 'scot-near', name: 'Elsewhere' }];
  assert.deepEqual(M.outsideWaters(ws, spots).map(w => w[1]), ['sepa-233616']);
  assert.deepEqual(M.outsideWaters(ws, null).map(w => w[1]), ws.map(w => w[1]));   // no forecast read yet: the file as it is
  assert.deepEqual(M.outsideWaters(null, spots), []);
  assert.deepEqual(M.findWaters(M.outsideWaters(ws, spots), 'dores'), []);
  assert.deepEqual(M.watersNear(M.outsideWaters(ws, spots), { lat: 57.38, lon: -4.33 }), []);
  // The search finds the place itself, which links its forecast.
  assert.deepEqual(M.findSpots([{ id: 'sepa-200305', name: 'Dores, Loch Ness' }], 'dores').map(p => p.id), ['sepa-200305']);
  // Every load of the file in the app goes through the filter: the map's rings, the search and the lists near a place.
  const src = fs.readFileSync(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview', 'app.js'), 'utf8');
  assert.equal((src.match(/loadJson\('water\/index\.json'\)/g) || []).length, 3);
  assert.equal((src.match(/loadJson\('water\/index\.json'\)\.then\((outsideDoc|d => \{ WATERS = outsideDoc\(d\))/g) || []).length, 3);
  assert.doesNotMatch(src, /WATERS = d &&/);
});

test('search finds a place by name, river or area, and reads a postcode as its sector', () => {
  const s = spot(ALL), all = [s, tarn()];
  assert.deepEqual(M.findSpots(all, 'aire some').map(p => p.id), ['a']);
  assert.deepEqual(M.findSpots(all, 'yorkshire').length, 2);
  // Each word typed starts a word of the name, river or area; a word inside another does not count (11 December 2026).
  const p = (id, name, river, area) => ({id, name, river, area});
  const live = [p('cr', 'Wharfe at Cromwheel, Ilkley', 'River Wharfe', 'Yorkshire'), p('gm', 'River Cam, Grantchester Meadows', 'River Cam', 'East of England'),
    p('sl', 'Sandy Lane, Chester', 'River Dee', 'Severn and the Welsh borders'), p('db', "River Lune, Devil's Bridge, Kirkby Lonsdale", 'River Lune', 'Lancashire'),
    p('yk', 'River Ouse, York', 'River Ouse', 'Yorkshire')];
  const ids = (q, whole) => M.findSpots(live, q, whole).map(x => x.id);
  assert.deepEqual(ids('Chester'), ['sl']);                // not Grantchester Meadows
  assert.deepEqual(ids('Wharf'), ['cr']);                  // the start of a word still finds it
  assert.deepEqual(ids('devils'), ['db']);                 // an apostrophe does not count
  assert.deepEqual(ids('York'), ['cr', 'yk']);             // word starts: Yorkshire too, until York is known as a town
  const places = [['York', 53.96, -1.08], ['Yorkley', 51.75, -2.53], ['Leeds', 53.8, -1.55]];
  assert.equal(M.townNamed(places, 'york'), true);
  assert.equal(M.townNamed(places, 'Yor'), false);
  assert.equal(M.townNamed(places, 'Yorkshire'), false);
  assert.deepEqual(ids('York', M.townNamed(places, 'York')), ['yk']);   // a town named whole: whole words only
  assert.deepEqual(ids('Yorkshire', M.townNamed(places, 'Yorkshire')), ['cr', 'yk']);
  assert.deepEqual(M.findWaters([['Chichester Harbour', 'c', 'England'], ['Chester Beach', 'b', 'England']], 'chester').map(w => w.id), ['b']);
  assert.match(fs.readFileSync(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview', 'app.js'), 'utf8'),
    /P\.findSpots\(DATA\.spots, q, PLACES \? P\.townNamed\(PLACES\.places, q\) : null\)/);
  // Before the towns file is read (null): the same list as after it, where word starts would add only an area's places.
  assert.deepEqual(ids('York', null), ['yk']);
  assert.deepEqual(ids('Wharf', null), ['cr']);            // no whole word anywhere: word starts
  assert.deepEqual(ids('Yorkshire', null), ['cr', 'yk']);
  assert.deepEqual(M.findSpots([...live, p('ym', 'Yorkmill Pool', '', 'Midlands')], 'York', null).map(x => x.id), ['cr', 'yk', 'ym']);   // a name also starts with it: word starts
  assert.deepEqual(M.postcodeKeys('ls29 9bz'), {district: 'LS29', sector: 'LS29 9'});
  assert.equal(M.postcodeKeys('Ilkley'), null);
});

test('the map, the plan and the saved places each have an address, and a place still comes first', () => {
  assert.deepEqual(M.parseQuery('?view=map&day=2026-11-28'), {screen: 'find', view: 'map', day: SAT, q: '', area: ''});
  assert.equal(M.parseQuery('?view=elsewhere').view, '');
  assert.equal(M.parseQuery('?view=saved&spot=a').screen, 'place');   // a place's link wins
  assert.equal(M.queryFor({view: 'saved', day: SAT}), '?view=saved&day=2026-11-28');
  assert.equal(M.queryFor({view: 'plan'}), '?view=plan');
  assert.equal(M.queryFor({view: 'other'}), './');
  // A plan's choices go after the #, in the live site's own form, so they never reach a server and open there too.
  assert.match(JS, /'\?view=plan' \+ planHash\(/);
  assert.doesNotMatch(JS, /q\.set\('(from|at|within)'/);
});

test('saved places are the live site\'s own lists, in this browser only', () => {
  // The same keys as the live page, so a place saved on one is saved on the other.
  assert.equal(LISTS.LISTS_KEY, 'dipcast.lists');
  assert.match(JS, /readLists\(stored\(LISTS_KEY\), stored\(SAVED_KEY\)\)/); assert.match(JS, /SAVED_KEY = 'dipcast\.saved'/);
  assert.match(LIVE, /const SAVED_KEY = 'dipcast\.saved'/);
  const spots = [spot(ALL, {id: 'a'}), spot(['low', 'low', 'low', 'low', 'low'], {id: 'b', name: 'B'}), spot(['low', 'low', 'low', 'low', 'low'], {id: 'c', name: 'C', official: NOTICE})];
  const S = M.savedRows(spots, ['b', 'gone', 'a', 'c'], DAYS[0]);
  assert.deepEqual(S.rows.map(r => r.id), ['b', 'a', 'c']);   // in the order they were saved
  assert.equal(S.gone, 1);
  assert.equal(S.low, 1, 'a place under official advice is not counted as low');
  assert.equal(M.savedRows(spots, ['a'], SAT).rows[0].level, 'moderate');   // the day shown, not today
});

test('the alerts say what the live page says, and nothing is asked of the browser until they are turned on', () => {
  // Each sentence of what is sent, to whom and how to take it back is the live page's, word for word.
  for (const said of ["Turning alerts on sends your browser\\'s push address and the list of your saved spots, and nothing else about you, to SwimSignal\\'s alert service.",
    "Alerts reach you through your browser maker\\'s push service (Google, Apple, Mozilla or Microsoft), encrypted so it cannot read them.",
    'You can turn them off here at any time, which deletes what the alert service holds. An alert can be late or not come at all, so no alert does not mean the water is clean.',
    'Also a weekly note on Thursday evenings: the days with the lowest pollution risk, Friday to Monday, at each saved spot.']) {
    assert.ok(JS.includes(said), `the preview lost: ${said}`); assert.ok(LIVE.includes(said), `the live page no longer says: ${said}`);
  }
  // The two opening sentences are put together on the live page (a notification, or an email): their ends are its own.
  for (const [mine, end] of [["push ? 'A notification' : 'An email'} when one of your saved spots reaches", ' when one of your saved spots reaches high or very high risk, at most once a day for each, and once more if it goes from high to very high risk.'],
    ["email ? 'A notification also' : 'Another'} when official advice is newly shown", ' when official advice is newly shown at one of them, also at most once a day for each.']]) {
    assert.ok(JS.includes(mine) && JS.includes(end), mine); assert.ok(LIVE.includes(end), `the live page no longer says: ${end}`);
  }
  // One setting for both pages: the same record, the same service, the same body.
  assert.match(ALERTS, /PUSH_KEY = 'dipcast\.push'/); assert.match(LIVE, /const PUSH_KEY = 'dipcast\.push'/);
  assert.match(ALERTS, /body: JSON\.stringify\(\{ subscription: sub\.toJSON\(\), spots, weekly \}\)/);
  assert.match(LIVE, /body: JSON\.stringify\(\{ subscription: sub\.toJSON\(\), spots, weekly \}\)/);
  // The worker is started and permission asked only inside turnOn, which only the button calls.
  assert.equal((ALERTS.match(/serviceWorker\.register\(/g) || []).length, 1); assert.match(ALERTS, /if \(start\) \{ await navigator\.serviceWorker\.register/);
  assert.equal((ALERTS.match(/requestPermission\(/g) || []).length, 1); assert.doesNotMatch(JS + MAP, /requestPermission/);
  // The page itself starts the worker only as one of the site's own pages, and never over the "offline copy off" choice.
  assert.doesNotMatch(MAP, /serviceWorker\.register/); assert.equal((JS.match(/serviceWorker\.register\(/g) || []).length, 1);
  assert.match(JS, /if \(!PREVIEW && 'serviceWorker' in navigator\) \{ let off = false; try \{ off = localStorage\.getItem\('dipcast\.offline'\) === 'off'/);
  assert.equal((JS.match(/A\.turnOn\(/g) || []).length, 1);
});

test('a plan keeps the live site\'s groups: low risk is never mixed with no daily level or a higher level', () => {
  const at = (id, lat, extra, labels = ['low', 'low', 'low', 'low', 'low']) => spot(labels, {id, name: id, lat, lon: -1.8, ...extra});
  const spots = [at('low-near', 53.92), at('low-far', 54.05), at('raised', 53.91, {}, ['high', 'high', 'low', 'high', 'high']), tarn({id: 'tarn', lat: 53.93, lon: -1.8}),
    at('advised', 53.905, {official: NOTICE}), at('beyond', 55.5)];
  const from = {lat: 53.9, lon: -1.8}, plan = {...PLAN.PLAN_DEFAULT, day: DAYS[0], within: 20, from: {name: 'Ilkley', ...from}};
  const found = PLAN.planSpots(spots, plan, s => M.kmBetween(from, s) / PLAN.MILE_KM), G = M.planRows(found, DAYS[0], from);
  const g = k => (G.find(x => x.key === k) || {rows: []}).rows.map(r => r.id);
  assert.deepEqual(g('low'), ['low-near', 'low-far', 'advised']);   // nearest first; official advice last, with its notice on the row
  assert.equal(G.find(x => x.key === 'low').rows[2].notice.length > 0, true);
  assert.deepEqual(g('plain'), ['tarn']); assert.deepEqual(g('raised'), ['raised']);
  assert.equal(found.count, 5, 'a place beyond the distance is left out');
  assert.match(G[0].rows[0].said, /^(under a mile|[\d.]+ miles?) north$/);
  // On the day the raised place is low it moves up, with the same date everywhere.
  const thu = PLAN.planSpots(spots, {...plan, day: DAYS[2]}, s => M.kmBetween(from, s) / PLAN.MILE_KM);
  assert.ok(M.planRows(thu, DAYS[2], from).find(x => x.key === 'low').rows.some(r => r.id === 'raised'));
  // The page calls the live site's rules, not copies of them.
  // betterDay is no longer drawn: the days-near tile replaced its line (11 December 2026).
  for (const name of ['planSpots', 'planHash', 'readPlan', 'planKept', 'planAreas']) { assert.equal(typeof PLAN[name], 'function'); assert.match(JS, new RegExp(`\\b${name}\\(`)); }
});

test('the map shows each place at its level for the day, and an overflow as the line shows it', () => {
  const spots = [spot(ALL, {id: 'a'}), tarn({id: 'tarn', lat: 54.4, lon: -3}), spot(ALL, {id: 'adv', official: NOTICE}), spot(ALL, {id: 'nowhere', lat: null})];
  const pts = M.mapPoints(spots, DAYS[3]);
  assert.deepEqual(pts.map(p => [p.id, p.cls, p.advised]), [['a', 'lv-high', false], ['tarn', 'lv-clear', false], ['adv', 'lv-high', true]]);
  assert.equal(M.mapPoints(spots, DAYS[2])[0].cls, 'lv-low');
  for (const c of ['lv-low', 'lv-moderate', 'lv-high', 'lv-veryhigh', 'lv-clear', 'lv-none']) assert.ok(MAP.includes(`'${c}'`), c);   // every class has a colour
  // The overflows: the line's own items at the upstream file's positions.
  const up = [{site_id: 'X1', site_name: 'NEAR CSO', company: 'Yorkshire Water', distance_km: 2, lat: 53.95, lon: -1.9, status: 1, data_state: 'live', feed_updated_at: '2026-11-24T13:10:00+00:00'},
    {site_id: 'X2', site_name: 'FAR CSO', company: 'Yorkshire Water', distance_km: 9, lat: 54.0, lon: -2.0, status: 0, data_state: 'live', feed_updated_at: '2026-11-24T13:10:00+00:00'},
    {site_id: 'X3', site_name: 'UNPLACED CSO', company: 'Yorkshire Water', distance_km: 12, status: 0, data_state: 'live', feed_updated_at: '2026-11-24T13:10:00+00:00'}];
  const s = spots[0], line = M.riverLine(s, up, null, spots, NOW, DAYS[0]), o = M.overflowPoints(line.items, up);
  assert.deepEqual(o.map(p => [p.id, p.mark]), [['X1', 'spilling'], ['X2', 'quiet']]);   // one with no position is on the line only
  assert.equal(o[0].mark, line.items.find(i => i.id === 'X1').mark);
  assert.match(o[1].said, /9\.0 km upstream\.$/);
  assert.deepEqual(o.map(p => p.record), ['', '']);   // X1 and X2 cannot be folder names, so have no record page
  const rec = M.overflowPoints([{ ...line.items.find(i => i.id === 'X1'), id: 'YWS00123' }], [{ ...up[0], site_id: 'YWS00123' }]);
  assert.equal(rec[0].record, 'overflow/YWS00123/');
  // On the home map, an overflow with a record names the places it is counted at, nearest first, and links its record.
  const named = [{ id: 'a', name: 'Wharfe, Cromwheel' }, { id: 'b', name: 'Burnsall' }, { id: 'c', name: 'Bolton Abbey' }, { id: 'd', name: 'Otley' }];
  const href = s => `spot/${s.id}/`, text = line => line.map(x => typeof x === 'string' ? x : `[${x.text}](${x.href})`).join('');
  assert.deepEqual(M.overflowLinks({ site_id: 'YWS00123', spots: ['b', 'a'] }, named, href).map(text),
    ['Counted in the forecast at [Burnsall](spot/b/); [Wharfe, Cromwheel](spot/a/).', "[This overflow's record](overflow/YWS00123/)"]);
  assert.equal(text(M.overflowLinks({ site_id: 'YWS00123', spots: ['d'] }, named, href)[0]), 'Counted in the forecast at [Otley](spot/d/).');
  assert.equal(text(M.overflowLinks({ site_id: 'YWS00123', spots: ['a', 'b', 'c', 'd', 'gone'] }, named, href)[0]),
    'Counted in the forecast at [Wharfe, Cromwheel](spot/a/); [Burnsall](spot/b/); [Bolton Abbey](spot/c/) and 2 more.');   // three named; the rest counted
  assert.deepEqual(M.overflowLinks({ site_id: 'YWS00123', spots: ['gone'] }, named, href).map(text), ["[This overflow's record](overflow/YWS00123/)"]);
  assert.deepEqual(M.overflowLinks({ site_id: 'YWS00123' }, named, href), []);   // no spots on its tile: no record page either
  assert.deepEqual(M.overflowLinks({ site_id: 'X1', spots: ['a'] }, named, href), []);
  assert.match(MAP, /ov\.links \? ov\.links\(f\.properties\)/); assert.match(MAP, /if \(p\.record\) box\.append\(popLinks/);
  assert.match(JS, /links: p => P\.overflowLinks\(p, DATA\.spots/);
  // The traced water is read as the live map reads it.
  assert.deepEqual(M.decodeLine('_p~iF~ps|U_ulLnnqC_mqNvxq`@'), [[38.5, -120.2], [40.7, -120.95], [43.252, -126.453]]);
  assert.deepEqual(M.decodeLine(''), []);
});

test('the maps use the live map\'s own library and credit, and open only when asked for', () => {
  for (const hash of ['sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=', 'sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=']) { assert.ok(MAP.includes(hash)); assert.ok(LIVE.includes(hash)); }
  assert.doesNotMatch(PAGE, /leaflet/);   // not in the page: asked for by map.js when a map is first opened
  assert.match(MAP, /fetch\('preview\/map\.json'\)/); assert.match(MAP, /attribution: CONF\.credit/);
  assert.match(MAP, /The same places are in the list/); assert.match(JS, /The same places as a list/);   // the list is the map's other way in
});

test('a place has an address of its own, and the links made before it had one still open it', () => {
  const at = (path, search = '') => M.parseAddress(path, search, '/preview/');
  assert.deepEqual(at('/preview/spot/bw-uke4100-08901/', '?day=2026-11-28'), {screen: 'place', id: 'bw-uke4100-08901', day: SAT});
  assert.deepEqual(at('/preview/spot/a/index.html'), {screen: 'place', id: 'a', day: null});
  assert.deepEqual(at('/preview/', '?spot=a&day=2026-11-28'), {screen: 'place', id: 'a', day: SAT});   // an old link
  assert.equal(at('/preview/', '?view=map').view, 'map');
  assert.equal(at('/preview/spot/<script>/').screen, 'find');
  assert.equal(at('/elsewhere/spot/a/').screen, 'find', 'only under where the pages are published');
  assert.equal(M.parseAddress('/spot/a/', '', '/').id, 'a', 'and at the root of a site, were they published there');
  // Every address the page writes is relative to where the pages are published, and every page has a <base> there.
  assert.match(JS, /const SITE = new URL\('\.\/', document\.baseURI\)\.pathname, HOME = document\.documentElement\.dataset\.home \|\| '', BASE = SITE \+ HOME;/);
  // The live site's own addresses for Plan a swim, Saved and its map open those views, where these pages are the site's.
  assert.equal(M.parseAddress('/plan/', '', '/').view, 'plan'); assert.equal(M.parseAddress('/saved/', '', '/').view, 'saved');
  assert.equal(M.parseAddress('/', '?map=1', '/').view, 'map'); assert.equal(M.parseAddress('/', '?map=1&spot=a', '/').screen, 'place');
  assert.doesNotMatch(JS, /'\?spot='|q\.set\('spot'/);
});

test('the build draws each page with the page\'s own script, as at the moment the forecast was issued', () => {
  const os = require('node:os');
  const {prerender, ageless} = require(path.join(__dirname, '../scripts/prerender_preview.js'));
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-built-'));
  fs.mkdirSync(path.join(site, 'data', 'upstream'), {recursive: true}); fs.mkdirSync(path.join(site, 'data', 'spot')); fs.mkdirSync(path.join(site, 'preview'));
  const a = spot(ALL, {id: 'a', detail_file: 'spot/a.json'}), lake = tarn({id: 'tarn'});
  fs.writeFileSync(path.join(site, 'data', 'spots-lite.json'), JSON.stringify({generated_at: GEN, build: {live_feeds: {polled_at: '2026-11-24 13:15:08+00:00'}}, spots: [a, lake, spot(ALL, {id: 'not an id'})]}));
  fs.writeFileSync(path.join(site, 'data', 'spot', 'a.json'), JSON.stringify({id: 'a', contributors: []}));
  fs.writeFileSync(path.join(site, 'data', 'upstream', 'a.json'), JSON.stringify({id: 'a', overflows: [
    {site_id: 'X1', site_name: 'NEAR CSO', company: 'Yorkshire Water', distance_km: 2, lat: 53.95, lon: -1.9, status: 0, data_state: 'live', feed_updated_at: '2026-11-24T13:10:00+00:00'}]}));
  fs.writeFileSync(path.join(site, 'preview', 'hero-photos.json'), JSON.stringify({a: {file: 'geograph-1.jpg', w: 640, h: 427, taken: '2021-06-14', credit: 'A Walker', caption: 'The river.'}}));
  const tz = process.env.TZ; let built;
  let own;
  try { built = prerender(site); own = prerender(site, ''); } finally { process.env.TZ = tz; fs.rmSync(site, {recursive: true, force: true}); }
  assert.deepEqual(Object.keys(built.spots), ['a', 'tarn'], 'a place whose id cannot be a folder has no page');
  const page = built.spots.a;
  assert.match(page, /<h1 id="title" tabindex="-1">River Aire, Somewhere<\/h1>/);
  assert.match(page, /<h2 class="level lv-moderate" id="answer-h"><span class="lv-cat">Sewage pollution forecast<\/span> <span class="lv-word">Moderate risk<\/span><\/h2>/);   // today, as issued
  assert.match(page, /guides\/photos\/geograph-1\.jpg/);
  assert.match(page, /One monitored storm overflow within 60 km upstream/); assert.doesNotMatch(page, /Reading the overflows upstream|Reading what is known/);
  assert.match(page, /Issued 13:21(?: ·|<\/p>)/);   // the place's own page since PR #1069 says it after the date assert.doesNotMatch(page, / ago\b/, 'an age would be wrong by the time the page is read');
  assert.equal(ageless('Issued 13:21, 0 min ago · A forecast'), 'Issued 13:21 · A forecast'); assert.equal(ageless('Issued Tue 13:21, 3 days ago.'), 'Issued Tue 13:21.');
  // Its links are the places' own addresses and the opening's, each a page the build writes.
  assert.match(page, /href="preview\/spot\/a\/\?day=2026-11-28" data-day="2026-11-28"/); assert.match(page, /<a class="brand" href="preview\/">/);
  // The next look is the site's look since 20 December 2026: its header and its four tabs, drawn as a first visit sees them.
  assert.match(page, /<header class="bar nx-bar">/); assert.match(page, /<nav class="tabbar nx-tabs" aria-label="Main">/);
  assert.match(page, /src="guides\/photos\/geograph-1\.jpg"/); assert.match(page, /href="methods\.html"/);
  // As the site's own pages: the same page at the site's addresses, with no word of a preview, and since 8 December
  // 2026 no link to the earlier version either (classic/ addresses open these pages).
  const mine = own.spots.a;
  assert.match(mine, /href="spot\/a\/\?day=2026-11-28" data-day="2026-11-28"/); assert.match(mine, /<a class="brand" href="\.\/">/);
  assert.doesNotMatch(mine, /[Pp]review|current site|current SwimSignal/);
  assert.doesNotMatch(mine, /href="classic\//);
  assert.match(own.home, /href="\?view=map"/); assert.match(built.home, /href="preview\/\?view=map"/);
  assert.match(built.spots.tarn, /No monitored overflow found upstream/);
  assert.match(built.home, /<h1 id="title" tabindex="-1">Where do you swim\?<\/h1>/); assert.match(built.home, /Yorkshire/);
  // Until the forecast is read, a built page's links are plain links: the script leaves them to the browser.
  assert.match(JS, /if \(!DATA \|\| e\.metaKey/);
});

test('a river place links to its river page when the build wrote one, and in the built page too', () => {
  const os = require('node:os');
  const {prerender} = require(path.join(__dirname, '../scripts/prerender_preview.js'));
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-river-'));
  fs.mkdirSync(path.join(site, 'data', 'upstream'), {recursive: true}); fs.mkdirSync(path.join(site, 'river'));
  const a = spot(ALL, {id: 'a'}), b = spot(ALL, {id: 'b', name: 'River Aire, Elsewhere'}), lake = tarn({id: 'tarn'});
  fs.writeFileSync(path.join(site, 'data', 'spots-lite.json'), JSON.stringify({generated_at: GEN, build: {live_feeds: {polled_at: '2026-11-24 13:15:08+00:00'}}, spots: [a, b, lake]}));
  for (const id of ['a', 'b']) fs.writeFileSync(path.join(site, 'data', 'upstream', `${id}.json`), JSON.stringify({id, overflows: [
    {site_id: 'X1', site_name: 'NEAR CSO', company: 'Yorkshire Water', distance_km: 2, lat: 53.95, lon: -1.9, status: 0, data_state: 'live', feed_updated_at: '2026-11-24T13:10:00+00:00'}]}));
  fs.writeFileSync(path.join(site, 'river', 'index.json'), JSON.stringify({places: {a: ['river-aire', 'River Aire'], tarn: ['nope', 'Nope']}}));
  const tz = process.env.TZ; let built;
  try { built = prerender(site, ''); } finally { process.env.TZ = tz; fs.rmSync(site, {recursive: true, force: true}); }
  assert.match(built.spots.a, /<p class="meta river-page"><a href="river\/river-aire\/">The whole River Aire<\/a>: every storm overflow on it/);
  assert.doesNotMatch(built.spots.b, /river-page/, 'a place with no river page has no link');
  assert.doesNotMatch(built.spots.tarn, /river-page/, 'a lake is not a river place');
  // In the browser the index is asked for once, with the place's own files, and only for a river place.
  assert.match(JS, /const rivers = s\.kind === 'river' && !RIVERS \? get\('river\/index\.json'\)/);
});

test('as the site\'s own pages: the app is "the earlier version" at classic/, and nothing sent to these pages is passed on to it', () => {
  assert.match(JS, /const classic = \(path = ''\) => \(\(PREVIEW \? '' : 'classic\/'\) \+ path\) \|\| '\.\/';/);
  assert.match(JS, /const link = r => \{ .*a = P\.queryFor\(h \? \{ \.\.\.r, hour: h \} : r\); return a === '\.\/' \? HOME \|\| '\.\/' : HOME \+ a; \};/);
  // A shared list and a sent outing (plan/#...&spot=) are both shown here: until 25 November 2026 a sent outing was
  // passed on to the earlier version, which alone could show it.
  assert.doesNotMatch(JS, /passOn|location\.replace\(classic/);
  assert.match(JS, /const sh = readShared\(location\.hash, dates\(\)\); if \(sh\) return sharedHtml\(sh\);/);
  assert.equal(M.parseAddress('/plan/', '', '/', '#day=2026-11-28&spot=a').view, 'plan', 'plan/ is these pages\' Plan where they are the site\'s own');
  assert.equal(typeof LISTS.readShared, 'function');
  assert.ok(LISTS.readShared('#list=Weekend&spots=a,b', DAYS), 'a shared list is read from the address');
  assert.equal(LISTS.readShared('', DAYS), null);
});

test('the opening keeps one line of the earlier count: how many places are at low risk on the day shown', () => {
  // Low is a row's own group: official advice, no monitored overflow and no forecast for the day are never counted.
  const spots = [spot(ALL, {id: 'a'}), spot(['low', 'low', 'low', 'low', 'low'], {id: 'b'}), tarn(), spot(['low', 'low', 'low', 'low', 'low'], {id: 'c', official: NOTICE})];
  const d = data(spots);
  assert.deepEqual(M.tally(d.spots, DAYS[0]), {n: 3, low: 1}, 'the tarn has no daily level, so it is not one of the N');
  assert.deepEqual(M.tally(d.spots, DAYS[2]), {n: 3, low: 2}, 'a place low on Thursday is counted on Thursday');
  assert.equal(M.tally(d.spots, DAYS[0]).low, d.spots.filter(p => M.placeRow(p, DAYS[0]).group === 'low').length);
  assert.match(JS, /\$\{t\.low\} of the \$\{t\.n\} places with a daily forecast \$\{t\.low === 1 \? 'is' : 'are'\} at low risk \$\{on\}\./);
  assert.match(JS, /`None of the \$\{t\.n\} places with a daily forecast is at low risk \$\{on\}\.`/);
  assert.match(JS, /if \(route\.area && !route\.q\) return '';/, 'not over an area');
  // A search only redraws the results under it, so the line is written hidden over a search and typing hides or shows it.
  assert.match(JS, /<p class="tally"\$\{route\.q \? ' hidden' : ''\}>/, 'not over a search the page opened on');
  assert.match(JS, /const tally = app\.querySelector\('\.tally'\); if \(tally\) tally\.hidden = !!v;/, 'nor over one typed since');
  assert.match(JS, /\$\{dayTabsHtml\(tabs, day, 'Day shown', d => link\(\{ q: route\.q, area: route\.area, day: d \}\)\)\}\n      \$\{tallyHtml\(day\)\}/, 'under the days');
});

test('a live script\'s link to Saved or to a place still opens it, though the script stops the browser following it', () => {
  // journal.js and outing.js call preventDefault on their own links once the page gives them openSaved and select,
  // because on the live page those open the view. Here the two names do nothing and the page's own click handler
  // opens the address, so it has to take every address those links have: a place, and saved/ where these pages are
  // the site's (host.js, savedPath). Before 25 November 2026 it took only a place, and "Your journal" did nothing.
  const J = fs.readFileSync(path.join(SITE, 'journal.js'), 'utf8'), O = fs.readFileSync(path.join(SITE, 'outing.js'), 'utf8');
  assert.match(J, /typeof openSaved !== 'function' \|\| \(typeof plainClick === 'function' && !plainClick\(e\)\)\) return;\n    e\.preventDefault\(\); openSaved\(\);/);
  assert.match(O, /e\.preventDefault\(\); openSaved\(\);/);
  assert.match(JS, /select: \(\) => \{\}, openSaved: \(\) => \{\},/);
  assert.match(HOST, /const savedPath = /);
  const m = JS.match(/if \(rel === null \|\| !\(rel === '' \|\| (\/.+?\/)\.test\(rel\)\)\) return;/);
  assert.ok(m, 'the handler names the addresses it opens');
  const takes = new RegExp(m[1].slice(1, -1));
  for (const rel of ['saved/', 'plan/', 'spot/wharfe-linton-falls/']) assert.ok(takes.test(rel), rel);
  for (const rel of ['classic/', 'methods.html', 'saved/x/', 'spot/', 'data/spots.json']) assert.ok(!takes.test(rel), `${rel} is left to the browser`);
  assert.doesNotMatch(JS.slice(JS.indexOf("app.addEventListener('click'"), JS.indexOf("app.addEventListener('click'") + 400), /defaultPrevented/, 'a prevented click is still opened by the page');
});

test('an outing on Plan is the live site\'s own script, kept as the plan is, and one from a link is shown before it is kept', () => {
  const OUT = require(path.join(SITE, 'outing.js')), WATCH = require(path.join(SITE, 'outingwatch.js')), DATESJS = require(path.join(SITE, 'spotdate.js'));
  // The script draws and binds its own tile; the page gives it a place at the top of the plan's results, and the plan's places.
  assert.equal(typeof OUT.drawOuting, 'undefined', 'drawOuting is the page\'s, not an export: the script calls the page by name');
  assert.match(fs.readFileSync(path.join(SITE, 'outing.js'), 'utf8'), /^function drawOuting\(box, shown\) \{/m);
  assert.match(JS, /<div id="outing-box" class="outing-box"><\/div>\n      <div id="results">/);
  assert.match(JS, /drawOuting\(box, start \? planSpots\(DATA\.spots, PLAN, s => P\.kmBetween\(start, s\) \/ MILE_KM\)\.groups\.flat\(\) : \[\]\);/);
  assert.match(JS, /if \(!PLAN\.spot\) \{ const old = document\.getElementById\('outing'\); if \(old\) old\.remove\(\); return; \}/, 'only once the plan has a spot: kept from the answer, or from a link');
  // Every name the script asks of its page is given: read where it is, never copied, so the plan the script changes is the page's.
  assert.match(JS, /PLAN: \{ get: \(\) => PLAN, configurable: true \}, PLAN_PREVIEW: \{ get: \(\) => planPreview, configurable: true \}/);
  const src = ['outing.js', 'outingwatch.js'].map(f => fs.readFileSync(path.join(SITE, f), 'utf8')).join('\n');
  for (const name of ['planAddress', 'keptPlan', 'keepPlan', 'spotDetail', 'planEvidence', 'bindShareLink', 'planFrom', 'km', 'tone', 'planWhy', 'waterTile', 'riverTile', 'issued', 'ageMin', 'ago',
    'plainClick', 'select', 'openSaved', 'planPath', 'SITE_ROOT', 'BRAND', 'TOUCH', 'canPush', 'pushSub', 'IOS', 'IN_APP', 'STANDALONE', 'SAFARI_MAC']) {
    assert.match(src, new RegExp(`(?<![\\w.$])${name}(?![\\w$])`), `outing.js uses ${name}`);
    assert.match(JS.slice(JS.indexOf('// What outing.js expects of its page'), JS.indexOf('function mountOuting')), new RegExp(`(?<![\\w.$])${name}(?![\\w$])`), `the page gives ${name}`);
  }
  // The live page's names its own page also has, from the scripts both load.
  for (const f of ['guideRuns', 'guideChecked']) assert.equal(typeof require(path.join(SITE, 'guide.js'))[f], 'function', f);
  for (const f of ['dateAlertsOn', 'sendDates', 'storeDates', 'keptDates', 'icsCalendar']) assert.equal(typeof DATESJS[f], 'function', f);
  assert.equal(typeof WATCH.outingWatchDraw, 'function');
  // Kept as the plan is: in the address, in the live site's own form, and in this browser, but not while it is one
  // from a link. A sent outing is the address's alone until "Keep this outing".
  assert.match(JS, /history\.replaceState\(null, '', HOME \+ '\?view=plan' \+ h\); planSeen = location\.hash;\n  if \(!planPreview\) try \{ localStorage\.setItem\(PLAN_KEY, planHash\(\{ \.\.\.PLAN, compare: undefined \}\)\); \}/);
  assert.match(JS, /planPreview = !planOwn && planInvited\(PLAN, kept, had, planPreview\) && !\(planNew && !planHasOuting\(kept, dates\(\)\)\);/);
  assert.match(JS, /const hash = location\.hash; if \(planSeen === hash\) \{ planOwn = false; return; \}/, 'settled once for an address that arrives, not for this page\'s own changes');
  const mine = PLAN.readPlan('#day=' + SAT + '&from=X&at=54,-2&within=20&spot=a', DAYS), sent = PLAN.readPlan('#day=' + SAT + '&from=X&at=54,-2&within=20&spot=b&backup=a&sent=20261124T1321Z&lv=low&blv=high', DAYS);
  assert.equal(PLAN.planInvited(sent, mine, true), true, 'another outing, from an address: shown, not kept');
  assert.equal(PLAN.planInvited(mine, mine, true), false, 'my own outing opened again is mine');
  assert.equal(PLAN.planHash(sent).includes('sent=20261124T1321Z'), true);
  // The link to send is the plan's address from the top of the site, plan/ where these pages are the site's own, which both designs read.
  assert.match(JS, /planPath: \(\) => \{ const u = new URL\(PREVIEW \? HOME \+ '\?view=plan' : 'plan\/', document\.baseURI\); return u\.pathname \+ u\.search; \},/);
  // "Plan a swim here" on a place and "Plan here" in a comparison start one, by plan.js's own rule; never for a tapped point.
  assert.match(JS, /function planBase\(\) \{ const b = keptPlan\(\), a = actDefault\(readActs\(stored\(ACTS_KEY\)\)\); return a \? \{ \.\.\.b, act: a \} : b; \}/);
  assert.match(JS, /function planHereLink\(s, day\) \{\n  const base = planBase\(\), d = dates\(\)\.includes\(day\) \? day : null,[\s\S]{0,500}planFromSpot\(s, base, d\)/);
  assert.match(JS, /function canPlanHere\(s\) \{ return typeof planFromSpot === 'function' && !!s && Number\.isFinite\(s\.lat\) && Number\.isFinite\(s\.lon\) && !s\.unlisted; \}/);
  assert.match(JS, /data-plan-new aria-label="Plan an outing at \$\{esc\(s\.name\)\}">Plan here<\/a>/);
  assert.match(JS, /if \(a\.dataset\.planNew !== undefined\) planNew = true;/);
  assert.match(PLAN.planFromSpot({id: 'a', name: 'A', lat: 54, lon: -2}, PLAN.PLAN_DEFAULT, SAT), /spot=a/);
  // Alerts for the outing's date: nothing is asked of the browser or sent to the alert service until a button in the
  // tile is pressed. The page only says what this browser can do, from what it already holds.
  assert.match(ALERTS, /window\.PVAlerts = \{ can, capable: canPush, subscription, isOn,/);
  assert.match(JS, /canPush: \(\) => window\.PVAlerts\.capable\(\), pushSub: \(\) => window\.PVAlerts\.subscription\(\)/);
  assert.doesNotMatch(JS, /requestPermission/);
  // The page sends a date only from a press of the place page's own button (mountClear), as the earlier app does.
  assert.equal((JS.match(/sendDates\(/g) || []).length, 1);
  assert.match(JS, /el\.querySelectorAll\('\[data-clear\]'\)\.forEach\(b => b\.addEventListener\('click', async \(\) => \{[\s\S]{0,600}await D\.sendDates\(/);
  assert.match(src, /el\.querySelectorAll\('\[data-outing-alert\]'\)\.forEach\(b => b\.addEventListener\('click', async \(\) => \{[\s\S]{0,400}await D\.sendDates\(/, 'sent only from a press');
  assert.doesNotMatch(src.slice(src.indexOf('async function outingPushState')), /requestPermission/);
  // The calendar file is made in the browser: a place's address in it is from the top of the site, and a day after
  // the # (the live page's form, which the file carries) is read on a place's page here.
  assert.equal(M.parseAddress('/spot/a/', '', '/', '#day=' + SAT).day, SAT);
  assert.equal(M.parseAddress('/spot/a/', '?day=' + DAYS[1], '/', '#day=' + SAT).day, DAYS[1], 'these pages\' own form comes first');
  assert.equal(M.parseAddress('/spot/a/', '', '/', '#day=tomorrow').day, null);
  const ics = OUT.outingIcs({day: SAT, when: 'morning', act: null, meet: 'parking', main: {id: 'a', name: 'A', url: 'https://x/spot/a/#day=' + SAT, practical: []}, backup: null, plan: 'https://x/plan/#day=' + SAT, host: 'x'}, NOW);
  assert.match(ics, /SUMMARY:Swim: A/); assert.doesNotMatch(ics, /risk/i, 'no level in a calendar: it would be out of date');
  // Not here, and no longer anywhere (8 December 2026): keeping an outing for offline use, and a plan as a picture to
  // send, went with the earlier version, and the foot no longer says so on every page.
  assert.doesNotMatch(PAGE, /outingpack\.js|dayplan\.js/);
  assert.doesNotMatch(JS, /Keeping an outing for offline use/);
});

test('as the site\'s own pages they carry the two things the privacy notice says a visitor can turn off, under its name for them', () => {
  // The notice names the place: 'under "Saved spots, offline use and your data" at the bottom of the home page'.
  const NOTICE = fs.readFileSync(path.join(SITE, '../pages/privacy.html'), 'utf8');
  assert.match(NOTICE, /Saved spots, offline use and your data/);
  assert.match(JS, /<details class="yourdata" id="your-data"\$\{dataOpen \? ' open' : ''\}><summary>Saved spots, offline use and your data<\/summary>/);
  assert.match(JS, /\$\{yourDataHtml\(\)\}\n    <details><summary>Data sources and licences<\/summary>/, 'on every page\'s foot');
  assert.match(JS, /if \(PREVIEW\) return '';   \/\/ beside a preview the home page is the app's, which has it/);
  // The live page's words, each of them: the labels and what is said after a press.
  for (const said of ['Turn the offline copy back on', 'Turn off the offline copy', 'Count my visits again', "Don't count my visits",
    'Page views are counted, without cookies.', 'Your browser asks sites not to track it, so your visits are not counted.',
    'This browser is not keeping site data, so this lasts only until you close the page.', 'The offline copy is on again.',
    'The offline copy is off, and deleted from this device.', ' Alerts are off too: they need it.',
    'This browser is not keeping site data, so it cannot keep this choice.', 'Your visits will be counted again from the next page you open.',
    'Your visits from this browser are not counted from the next page you open.']) {
    assert.ok(LIVE.includes(said), `the live page says: ${said}`); assert.ok(JS.includes(said), `and so does this one: ${said}`);
  }
  // The same keys the worker's start and the counter read, so a choice made on either design holds on both.
  const COUNTER = fs.readFileSync(path.join(SITE, 'counter.js'), 'utf8');
  assert.match(COUNTER, /var COUNT_KEY = 'dipcast\.count';/); assert.match(LIVE, /const OFFLINE_KEY = 'dipcast\.offline';/);
  assert.match(JS, /localStorage\.setItem\('dipcast\.count', 'off'\)/); assert.match(JS, /localStorage\.setItem\('dipcast\.offline', 'off'\)/);
  assert.match(JS, /if \(!off\) startWorker\(\); \}/, 'the worker is not started again once turned off');
  assert.match(JS, /if \(on\) \{ startWorker\(\); return kept; \}/);
  // Off means gone: the worker, what it stored, a kept outing, and alerts first, since they arrive through the worker.
  assert.match(JS, /for \(const r of await navigator\.serviceWorker\.getRegistrations\(\)\) await r\.unregister\(\);/);
  assert.match(JS, /if \(k\.startsWith\('dipcast-'\) \|\| k === 'swimsignal-outing'\) await caches\.delete\(k\);/);
  assert.match(fs.readFileSync(path.join(SITE, 'outingpack.js'), 'utf8'), /const CACHE = 'swimsignal-outing', KEY = 'dipcast\.outingpack'/);
  assert.match(JS, /localStorage\.removeItem\('dipcast\.outingpack'\)/);
  assert.ok(JS.indexOf('await window.PVAlerts.turnOff(DATA.push)') < JS.indexOf('const kept = await setOffline(on)'), 'alerts are turned off before the worker goes');
  // The counter's row only where the build put the counter in, and no button where the browser has objected already.
  assert.match(JS, /const c = document\.getElementById\('page-counter'\), counted = !!c && c\.tagName === 'SCRIPT';/);
  assert.match(JS, /const noTrack = \(\) => navigator\.globalPrivacyControl === true \|\| navigator\.doNotTrack === '1';/);
  // Alerts' own line, when the copy is off, points at this page's fold and not at the earlier version's.
  assert.match(JS, /\(PREVIEW \? classic\('#your-data'\) : '#your-data'\) \+ '" data-do="to-data">Turn it back on<\/a>/);
  assert.match(CSS, /\.foot summary \{ cursor: pointer; padding: 12px 0; \}/); assert.match(CSS, /\.yourdata \.textbtn \{ min-height: 44px; \}/);
});

test('out of season, the E. coli row reads the winter word on the day that carries it, its value the word, and nothing else changes', () => {
  // The build puts ecoli_usual_winter on today's day only (#736, switch off). The row reads the day shown, not the first day.
  const make = word => { const s = spot(ALL); s.days.forEach(x => { x.p_ecoli_gt900 = 0.3; }); if (word) s.days[0].ecoli_usual_winter = word; return s; };
  const withWord = make('higher'), without = make(null);
  const row = (s, iso) => M.ledger(s, iso, data([s]), NOW).find(r => r.key === 'ecoli');
  const OLD = 'Tested only for May to September, so it is not counted in the level now.';
  const r = row(withWord, DAYS[0]);
  // The value is the word, in ink (1 December 2026): "Out of season" over "higher than usual" read as a contradiction.
  assert.deepEqual([r.value, r.cls], ['Higher than usual', 'lv-ink']);
  assert.deepEqual(['lower', 'about'].map(w => row(make(w), DAYS[0]).value), ['Lower than usual', 'About usual']);
  assert.equal(row(make('sideways'), DAYS[0]).value, 'Out of season', 'a word the page does not know is not shown');
  assert.deepEqual(r.lines, [`${L.RIVER_USUAL_WINTER.higher} ${L.RIVER_USUAL_WINTER_SAID}`]);
  assert.equal(r.lines[0], L.ecoliOffSaid(withWord, null, withWord.days[0]), 'the live page\'s own sentence');
  assert.doesNotMatch(r.lines.join(' '), /\d\s*%/);
  assert.deepEqual(row(withWord, DAYS[1]).lines, [OLD], 'another day does not borrow today\'s word');
  assert.equal(row(withWord, DAYS[1]).value, 'Out of season');
  assert.deepEqual(row(without, DAYS[0]), {...r, value: 'Out of season', cls: 'lv-none', lines: [OLD]});
  const lv = (s, iso) => [M.answer(s, iso, data([s]), NOW).level, M.ledger(s, iso, data([s]), NOW)[0].value];
  for (const iso of [DAYS[0], DAYS[1]]) assert.deepEqual(lv(withWord, iso), lv(without, iso));
  // Behind the second switch (DIPCAST_RIVER_WINTER_DAYS, off) a later day can carry its own word, marked with its lead.
  const ahead = make('higher'); Object.assign(ahead.days[1], { ecoli_usual_winter: 'lower', ecoli_usual_winter_lead: 1 });
  const a = row(ahead, DAYS[1]);
  assert.deepEqual([a.value, a.cls], ['Lower than usual', 'lv-ink']);
  assert.deepEqual(a.lines, [`${L.RIVER_USUAL_WINTER_AHEAD.lower} ${L.RIVER_USUAL_WINTER_AHEAD_SAID}`]);
  assert.doesNotMatch(a.lines[0], /Today/);
  assert.deepEqual(row(ahead, DAYS[0]).lines, r.lines, 'today keeps today\'s sentence');
  assert.deepEqual(lv(ahead, DAYS[1]), lv(without, DAYS[1]));
});

test('a river place with no overflow upstream reads the rain word today, under its plain level, and nothing else changes', () => {
  // The build puts rain_usual on today's day only, at a river spot with no monitored overflow upstream (rain_usual.py).
  const beck = word => { const s = spot([], {id: 'beck', name: 'Gordale Beck, Janet\'s Foss', river: 'Gordale Beck', upstream_summary: {overflows: 0},
    days: DAYS.map(d => ({date: d, label: 'low', risk: 0, rain_48h_mm: 12, in_validated_season: false}))});
    if (word) s.days[0].rain_usual = word; return s; };
  const a = (s, iso) => M.answer(s, iso, data([s]), NOW);
  const withWord = a(beck('more'), DAYS[0]), without = a(beck(null), DAYS[0]);
  assert.equal(withWord.head, L.FOUND_NONE);
  assert.deepEqual(withWord.why, [...without.why, 'More rain than usual here in the last two days.']);
  assert.deepEqual(withWord.notes, [L.OTHER_RISKS, L.RAIN_USUAL_SAID], 'the other risks first, then what the word rests on');
  assert.deepEqual(without.notes, [L.OTHER_RISKS]);
  for (const k of ['head', 'cls', 'level', 'act', 'conditions']) assert.deepEqual(withWord[k], without[k], k);
  assert.deepEqual(a(beck('more'), DAYS[1]), a(beck(null), DAYS[1]), 'another day does not borrow today\'s word');
  assert.equal(a(beck('less'), DAYS[0]).why.slice(-1)[0], 'Less rain than usual here in the last two days.');
  assert.equal(a(beck('about'), DAYS[0]).why.slice(-1)[0], 'About the usual rain here in the last two days.');
  assert.deepEqual(a(beck('wet'), DAYS[0]), without, 'an unknown word says nothing');
  for (const t of [...Object.values(L.RAIN_USUAL), L.RAIN_USUAL_SAID]) assert.doesNotMatch(t, /\d|%|safe|clean|chance|risk|—/i, t);
});

test('a lake bathing water with no overflow upstream reads the lake word today, under its plain level, and nothing else changes', () => {
  // The build puts lake_order on today's day only, in season, at the five lakes bench read 1 scored (lake_order.py).
  const pond = word => { const s = spot([], {id: 'bw-uki1106-11940', name: 'The Serpentine - Hyde Park', kind: 'lake', river: '', upstream_summary: {overflows: 0},
    location: {mode: 'lake'}, days: DAYS.map(d => ({date: d, label: 'low', risk: 0, rain_48h_mm: 12, in_validated_season: false}))});
    if (word) s.days[0].lake_order = word; return s; };
  const a = (s, iso) => M.answer(s, iso, data([s]), NOW);
  const withWord = a(pond('higher'), DAYS[0]), without = a(pond(null), DAYS[0]);
  assert.deepEqual(withWord.why, [...without.why, 'Today E. coli is estimated higher than usual for this lake.']);
  assert.deepEqual(withWord.notes, [...without.notes, L.LAKE_ORDER_SAID], 'what the word rests on, after the other notes');
  for (const k of ['head', 'cls', 'level', 'act', 'conditions']) assert.deepEqual(withWord[k], without[k], k);
  assert.deepEqual(a(pond('higher'), DAYS[1]), a(pond(null), DAYS[1]), 'another day does not borrow today\'s word');
  assert.equal(a(pond('lower'), DAYS[0]).why.slice(-1)[0], 'Today E. coli is estimated lower than usual for this lake.');
  assert.equal(a(pond('about'), DAYS[0]).why.slice(-1)[0], 'Today E. coli is estimated about usual for this lake.');
  assert.deepEqual(a(pond('wet'), DAYS[0]), without, 'an unknown word says nothing');
  for (const t of [...Object.values(L.LAKE_ORDER), L.LAKE_ORDER_SAID]) assert.doesNotMatch(t, /\d|%|safe|clean|chance|risk|exceed|breach|—/i, t);
});

test('a lake with a range shows its likely reading and 8-in-10 range as a row behind the level, never as a level', () => {
  // lake_range.py puts ecoli_range on each day; at a no-overflow lake bathing water with its own level the basis is
  // "own level, tested here" (docs/LAKE-RANGE-OWN-LEVELS-2026-11.md). Out of season the row says only that.
  const pond = (range, season) => spot([], {id: 'bw-uki1106-11940', name: 'The Serpentine - Hyde Park', kind: 'lake', river: '', upstream_summary: {overflows: 0},
    location: {mode: 'lake'}, ecoli_range_scope: range ? {rule: 'lake-range-v1', basis: 'own level, tested here', bw_id: 'uki1106-11940'} : undefined,
    days: DAYS.map(d => ({date: d, label: 'low', risk: 0, rain_48h_mm: 12, in_validated_season: season, ...(range ? {ecoli_range: range} : {})}))});
  const row = s => M.ledger(s, DAYS[0], data([s]), NOW).find(r => r.key === 'ecoli');
  const r = row(pond({low: 12, median: 41, high: 290}, true));
  assert.equal(r.value, 'About 41');
  assert.equal(r.cls, 'lv-none', 'no colour');
  assert.equal(r.lines[0], 'A sample today would most likely read about 41 E.\u00a0coli per 100\u00a0ml; 8 in 10 would read between 12 and 290.');
  assert.equal(r.lines[1], L.LAKE_RANGE_BASIS['own level, tested here']);
  assert.equal(r.lines.slice(-1)[0], 'It does not set the level.');
  assert.equal(row(pond({low: 1, median: 4, high: 30}, true)).value, 'Under 10');
  assert.deepEqual(row(pond({low: 12, median: 41, high: 290}, false)).value, 'Out of season');
  assert.equal(row(pond(null, true)), undefined, 'no range, no row');
  const withRange = pond({low: 12, median: 41, high: 290}, true), plain = pond(null, true);
  for (const k of ['head', 'cls', 'level', 'act']) assert.deepEqual(M.answer(withRange, DAYS[0], data([withRange]), NOW)[k], M.answer(plain, DAYS[0], data([plain]), NOW)[k], k);
  const river = {...withRange, kind: 'river', location: {mode: 'river'}};
  assert.equal(row(river), undefined, 'a river never gets the lake row');
  // An average-lake spot whose range is withheld (docs/LAKE-AVERAGE-BASIS-CHECK-2026-11.md) says so, with no figure.
  const held = {...plain, ecoli_range_withheld: {rule: 'lake-range-v1', basis: 'average lake'}};
  assert.deepEqual(row(held), {key: 'ecoli', label: 'E.\u00a0coli estimate at a lake, experimental', value: 'Not given', cls: 'lv-none', lines: [L.LAKE_RANGE_WITHHELD]});
  for (const t of [...Object.values(L.LAKE_RANGE_BASIS), L.LAKE_RANGE_OFF, L.LAKE_RANGE_WITHHELD]) assert.doesNotMatch(t, /safe|clean|chance|exceed|breach|—/i, t);
});

test('a lake spot whose range is withheld reads the lake word today, with what it rests on, and its level is unchanged', () => {
  const lake = word => { const s = spot(['low', 'low', 'low', 'low', 'low'], {id: 'grasmere', name: 'Grasmere (lake)', kind: 'lake', river: '', location: {mode: 'lake'},
    ecoli_range_withheld: {rule: 'lake-range-v1', basis: 'average lake'}});
    s.days.forEach(d => { d.in_validated_season = true; }); if (word) s.days[0].lake_order = word; return s; };
  const a = (s, iso) => M.answer(s, iso, data([s]), NOW);
  const withWord = a(lake('higher'), DAYS[0]), without = a(lake(null), DAYS[0]);
  assert.deepEqual(withWord.why, [...without.why, 'Today E. coli is estimated higher than usual for this lake.']);
  assert.deepEqual(withWord.notes, [...without.notes, L.LAKE_ORDER_UP_SAID]);
  for (const k of ['head', 'cls', 'level', 'act']) assert.deepEqual(withWord[k], without[k], k);
  assert.deepEqual(a(lake('higher'), DAYS[1]), a(lake(null), DAYS[1]), 'another day does not borrow today\'s word');
  const shownRange = {...lake('higher'), ecoli_range_withheld: undefined};
  assert.deepEqual(a(shownRange, DAYS[0]).why, without.why, 'a lake with a range shown does not get the word');
  assert.doesNotMatch(L.LAKE_ORDER_UP_SAID, /\d|%|safe|clean|chance|risk|exceed|breach|—/i);
});

test('a lake with past samples split by rain says them in season, with today\'s rain, and nothing else', () => {
  // build_site.attach_after_rain (#703's export), shown as a place fact (docs/AFTER-RAIN-LAKES-2026-11.md).
  const s = {ecoli_after_rain: {line_mm: 10, after_rain: {samples: 12, median: 190}, after_less: {samples: 67, median: '<10'}, first_year: 2023, last_year: 2026}};
  const day = (season, mm) => ({date: DAYS[0], in_validated_season: season, rain_48h_mm: mm});
  assert.equal(L.afterRainLine(s, day(true, 14.2)), 'Past samples here, May to September 2023–2026: after more than 10 mm of rain in the 2 days before, the middle of 12 read 190; after less, the middle of 67 read under 10. E.\u00a0coli per 100\u00a0ml. Rain here in the 2 days to midday today: about 14 mm. Past samples, not a forecast.');
  assert.match(L.afterRainLine(s, day(true, 0.3)), /today: under 1 mm\./);
  assert.doesNotMatch(L.afterRainLine(s, day(true, null)), /Rain here/);
  assert.equal(L.afterRainLine(s, day(false, 14)), '', 'out of season, nothing');
  assert.equal(L.afterRainLine({}, day(true, 14)), '');
  assert.match(JS, /const wet = afterRainLine\(s, \(s\.days \|\| \[\]\)\.find\(d => d\.date === today\(\)\)\);/);
  assert.doesNotMatch(L.afterRainLine(s, day(true, 14)), /safe|clean|chance|risk|exceed|breach|—/i);
});

test('the spill map is the live site\'s own script, asked for only when its place on the page is near', () => {
  const PL = require(path.join(SITE, 'plume.js'));
  // The script draws the tile and the map; the page gives it a place, the map's library and the page's own tiles.
  assert.match(JS, /plumeStyle\(document\); el\.classList\.add\('on'\); el\.innerHTML = plumeTile\(s, doc, replay, gen, now\(\)\); mine\.map = plumeBind\(el, s, doc, replay, trace, gen\);/);
  for (const f of ['plumeStyle', 'plumeTile', 'plumeBind']) assert.equal(typeof PL[f], 'function', f);
  assert.match(MAP, /window\.PVMap = \{ hover, home, homeTo, place, plan, planHi, load, tiles, layers, satAt, size: /);
  assert.match(JS, /window\.tiles = window\.PVMap\.tiles;/);
  assert.match(fs.readFileSync(path.join(SITE, 'plume.js'), 'utf8'), /\(typeof tiles === 'function' \? tiles\(\) : L\.tileLayer\(/);
  // Not in the page's own scripts: plume.js, the map's library and the place's three files come when the slot is
  // within a screen of view, as on the live page.
  assert.doesNotMatch(PAGE, /plume\.js/);
  assert.match(JS, /const io = new IntersectionObserver\(es => \{ if \(es\.some\(e => e\.isIntersecting\)\) \{ io\.disconnect\(\); go\(\); \} \}, \{ rootMargin: '100% 0px' \}\);/);
  assert.match(JS, /Promise\.all\(\[plumeLib, window\.PVMap\.load\(\), get\('-plume\.json'\), get\('-replay\.json'\), get\('-trace\.json'\)\]\)/);
  // For a listed place with a daily forecast; a place with no routes file keeps an empty slot that takes no room.
  // A lake has no routes file (plume.py), so its page asks for none: each was a 404 in the console.
  assert.match(JS, /const plumeWanted = s => !s\.unlisted && s\.kind !== 'lake' && !!s\.detail_file && daily\(s\);/);
  assert.match(JS, /if \(!doc \|\| !replay\) return;/);
  assert.match(CSS, /\.spill\.on \{ margin: 12px 0 0; padding: 18px 20px 20px; border: 1px solid var\(--line\); border-radius: var\(--radius-tile\); background: var\(--card\); \}/);
  assert.doesNotMatch(CSS, /\.spill \{/, 'the empty slot has no room or rule of its own');
  // Kept through a redraw, so the slider stays where it was left; the map is let go when the place is left.
  assert.match(JS, /if \(plume && plume\.id === s\.id\) \{ slot\.replaceWith\(plume\.el\); return; \}/);
  assert.match(JS, /const plumeGone = \(\) => \{ if \(plume && plume\.map\) plume\.map\.remove\(\); plume = null; \};/);
  // What it is: a model estimate, said in the script's own first line under the heading.
  assert.match(PL.PLUME_ESTIMATE, /model estimate/i); assert.match(PL.PLUME_ESTIMATE, /not a measurement/i);
});

test('reviews, notes on a visit and reports of illness are the live site\'s own scripts, drawn into the place\'s page', () => {
  // Loaded as they are, after the few names they expect of their page; the page gives them the place they look for.
  const order = [...PAGE.matchAll(/<script src="([^"]+)"/g)].map(m => m[1]);
  assert.ok(order.indexOf('preview/host.js') < order.indexOf('reviews.js') && order.indexOf('reviews.js') < order.indexOf('visits.js') && order.indexOf('visits.js') < order.indexOf('preview/app.js'));
  const RV = fs.readFileSync(path.join(SITE, 'reviews.js'), 'utf8'), VN = fs.readFileSync(path.join(SITE, 'visits.js'), 'utf8');
  for (const s of [RV, VN]) assert.match(s, /document\.querySelector\('#result \.stack \.tiles'\)/, 'the live scripts still look for this place');
  assert.match(JS, /el\.id = 'result';\n  el\.innerHTML = '<div class="stack"><div class="tiles" data-reviews="own" hidden><\/div>/);
  assert.match(JS, /mountReviews\(s\); if \(typeof mountVisits === 'function'\) mountVisits\(s\); if \(typeof mountIllness === 'function'\) mountIllness\(s\);/);
  // What they have drawn is kept and put back when the page is drawn again, so a form half written is not lost.
  assert.match(JS, /if \(swim && swim\.id === s\.id\) \{ slot\.replaceWith\(swim\.el\); own\.forEach\(.*swim\.own\[i\]\); \}\); return; \}/);
  // What they expect of the page: each is there, and each sentence a swimmer reads is the live page's.
  for (const name of ['function showRest(rows, button)', 'function draftTrack(form, spot)', 'const draftForget = (form, spot)']) assert.ok(HOST.includes(name), name);
  for (const said of ["Unsent answers stay in this tab's memory until it is closed or reloaded. Photos must be added again after leaving the page.",
    'Leave this page? What you have written here will be lost.']) { assert.ok(HOST.includes(said), said); assert.ok(LIVE.includes(said), `the live page no longer says: ${said}`); }
  for (const used of ['showRest(', 'draftTrack(', 'draftForget(']) assert.ok(RV.includes(used), `reviews.js no longer calls ${used}`);
  // Nothing of theirs is in a page the build draws: the list of reviews is read in the browser, as on the live page.
  assert.match(JS, /const swimmersHtml = s => typeof mountReviews !== 'function' \|\| !reviewable\(s\) \? ''/);
  // Every class they write has a rule here, so nothing of theirs is left undressed.
  for (const c of ['rv-tile', 't-lab', 't-fig', 't-say', 't-key', 't-more', 'rv-bar', 'rv-list', 'rv-v', 'rv-meta', 'rv-text', 'rv-pics', 'rv-pic', 'rv-acts', 'linkbtn', 'rv-write', 'rv-said',
    'rv-form', 'rv-q', 'rv-opt', 'rv-choice', 'vn-kinds', 'rv-add', 'rv-file', 'rv-consent', 'rv-hp', 'rv-hint', 'rv-send', 'rv-msg', 'rv-report', 'rv-view', 'rv-close', 'rv-previews', 'rv-sure', 'vn-flag', 'vn-caveat'])
    assert.match(CSS, new RegExp(`\\.${c}\\b`), c);
});

test('a text for a group chat says the day, the level with "risk", the caveat once, and only the figures the page shows', () => {
  const s = spot(['low', 'moderate', 'high', 'very high', null]), adv = spot(ALL, {id: 'adv', official: NOTICE}),
    dry = spot(ALL, {id: 'dry', weather: {days: []}}), t = tarn(), poor = tarn({id: 'poor', name: 'A Poor Tarn', error: undefined, classification: {class: 'poor', year: 2025}}),
    d = data([s, adv, dry, t, poor]), U = 'https://swimsignal.co.uk/spot/a/?day=';
  const words = ['Low', 'Moderate', 'High', 'Very high'];
  DAYS.slice(0, 4).forEach((day, i) => {
    const x = M.chatTextOf(s, day, d, NOW, U + day);
    assert.equal(x, `River Aire, Somewhere, ${['Tue 24 Nov', 'Wed 25 Nov', 'Thu 26 Nov', 'Fri 27 Nov'][i]}: ${words[i]} risk from sewage spills (SwimSignal forecast, not a water test). Air up to 7°, wind 9 mph, light 07:43 to 16:01. ${U + day}`);
    assert.equal(x.match(/not a water test/g).length, 1);
    assert.ok(x.includes(M.answer(s, day, d, NOW).head), "the page's own headline");
  });
  // A day with no forecast says so, never a level.
  assert.match(M.chatTextOf(s, SAT, d, NOW, U), /, Sat 28 Nov: No forecast for this day \(SwimSignal forecast, not a water test\)\./);
  // A day with no weather: no weather line, and nothing made up in its place.
  assert.equal(M.chatTextOf(dry, DAYS[1], d, NOW, 'U'), 'River Aire, Somewhere, Wed 25 Nov: Moderate risk from sewage spills (SwimSignal forecast, not a water test). U');
  // No monitored overflow upstream: never low, and no level made up.
  const xt = M.chatTextOf(t, SAT, d, NOW, 'U');
  assert.match(xt, /^A Tarn, Sat 28 Nov: No monitored overflow found upstream, so no sewage spill level here \(SwimSignal forecast, not a water test\)\./);
  assert.doesNotMatch(xt, /\blow\b/i);
  // A standing level keeps its reason, as the page puts it under the level.
  assert.match(M.chatTextOf(poor, SAT, d, NOW, 'U'), /^A Poor Tarn, Sat 28 Nov: High risk, rated poor/);
  // Official advice against swimming first, in the compact form every list uses, then SwimSignal's level, the caveat once.
  const xa = M.chatTextOf(adv, DAYS[0], d, NOW, 'U');
  assert.equal(xa.indexOf('Official: '), 'River Aire, Somewhere, Tue 24 Nov: '.length);
  assert.ok(xa.includes(`Official: ${EA.eaTodayBrief(adv)}. Follow it first. SwimSignal's sewage spill risk: moderate (a forecast, not a water test).`), xa);
  assert.equal(xa.match(/not a water test/g).length, 1);
  // Water temperature only where the page shows it: today's estimate, and not on a later day.
  const warm = spot(ALL, {id: 'w', water_temp_est: {temp_c: 6, date: DAYS[0], within_c: 2}}), dw = data([warm]);
  assert.match(M.chatTextOf(warm, DAYS[0], dw, NOW, 'U'), /light 07:43 to 16:01\. Water about 6 °C\. U$/);
  assert.doesNotMatch(M.chatTextOf(warm, DAYS[1], dw, NOW, 'U'), /Water/);
  // The button beside "Share as a picture": the share sheet with the text on a phone, else the clipboard and "Copied".
  assert.ok(JS.includes(`data-do="share-picture">Share as a picture</button><button type="button" class="btn" data-do="chat-text">\${chatShares() ? 'Share as text' : 'Copy as text'}</button>`));
  assert.ok(JS.includes('await navigator.share({ text })'));
  assert.ok(JS.includes('await navigator.clipboard.writeText(text)'));
  assert.ok(JS.includes('chatSaid(`Copied. Paste it into the group chat: ${text}`)'));
  assert.ok(JS.includes('<p class="meta chat-said" id="chat-said" role="status"></p>'));
});

test('"Add to calendar" on a place\'s page is the outing\'s file for the day shown: the place, the link back, no level, no plan', () => {
  const OUT = require(path.join(SITE, 'outing.js'));
  const guide = {checked: '2026-10-01', facts: [{topic: 'parking', status: 'confirmed', text: 'Car park by the bridge.'}, {topic: 'entry', status: 'suggested', text: 'Steps.'}]};
  const ics = OUT.outingIcs({day: SAT, when: null, act: null, meet: null, finish: null, backup: null, plan: null, host: 'swimsignal.co.uk',
    main: {id: 'a', name: 'River Aire, Somewhere', url: 'https://swimsignal.co.uk/spot/a/?day=' + SAT, practical: OUT.outingPractical({guide})}}, NOW);
  const flat = ics.replace(/\r\n /g, '');
  assert.match(flat, /SUMMARY:Swim: River Aire\\, Somewhere/);
  assert.match(flat, /DTSTART;VALUE=DATE:20261128\r\nDTEND;VALUE=DATE:20261129/, 'the whole of the day shown');
  assert.match(flat, /DESCRIPTION:Check SwimSignal and any official notice before you go\.\\nYour spot: River Aire\\, Somewhere\\, https:\/\/swimsignal\.co\.uk\/spot\/a\/\?day=2026-11-28\\nParking\\, from its guide \(checked 2026-10-01\): Car park by the bridge\./);
  assert.doesNotMatch(flat, /Steps\./, 'only what the guide confirmed');
  assert.doesNotMatch(flat, /Your plan/, 'no plan from a place\'s page');
  assert.doesNotMatch(flat, /risk/i, 'no level in a calendar: it would be out of date');
  // The button sits after the two share actions, only where outing.js is on the page, and says what it saved.
  assert.ok(JS.includes(`\${typeof outingIcs === 'function' ? '<button type="button" class="btn" data-do="place-ics">Add to calendar</button>' : ''}`));
  assert.ok(JS.indexOf('data-do="chat-text"') < JS.indexOf('data-do="place-ics">'));
  assert.ok(JS.includes('plan: null, host: location.hostname'));
  assert.ok(JS.includes('chatSaid(`Calendar file saved for ${P.longDate(day)}.'));
});

test('a place as a picture says what its page says that day, the official notice first, and nothing leaves the device before the share sheet', () => {
  const adv = spot(ALL, {id: 'adv', official: NOTICE}), s = spot(ALL), t = tarn(), d = data([adv, s, t]);
  // An official notice first, in the earlier picture's words (index.html, shareNotice), from the live rules.
  const pa = M.pictureOf(adv, DAYS[0], d, NOW);
  assert.equal(pa.notice, `Official: ${EA.eaTodayBrief(adv)}. ${EA.eaTodayFirst(adv)}; the level is SwimSignal's sewage forecast only.`);
  assert.match(pa.notice, /^Official: EA advice against bathing \(harmful algae\) · since 19 Jun · not re-checked since 26 Oct\. Follow it first;/);
  assert.equal(M.pictureOf(s, DAYS[0], d, NOW).notice, '');
  const JS_DRAW = JS.slice(JS.indexOf('async function sharePicture'), JS.indexOf('// ----', JS.indexOf('async function sharePicture')));
  assert.ok(JS_DRAW.indexOf('p.notice') < JS_DRAW.indexOf('p.head') && JS_DRAW.indexOf('p.name') < JS_DRAW.indexOf('p.notice'), 'drawn after the name and before the level');
  // The headline, its level and why are the page's own answer for the day shown, today or later.
  for (const day of [DAYS[0], SAT]) { const p = M.pictureOf(s, day, d, NOW), a = M.answer(s, day, d, NOW);
    assert.equal(p.head, a.head); assert.equal(p.level, a.level); assert.equal(p.when, a.dateLabel);
    for (const w of a.why) assert.ok(p.why.includes(w), w); }
  const sat = M.pictureOf(s, SAT, d, NOW);
  assert.equal(sat.head, 'Moderate risk from sewage spills'); assert.equal(sat.when, 'Saturday 28 November'); assert.equal(sat.tone, 'moderate');
  assert.equal(M.pictureOf(s, DAYS[2], d, NOW).head, M.answer(s, DAYS[2], d, NOW).head);
  // Five days: the day's name as its tab, the level with "risk" under it, and the rain.
  assert.deepEqual(sat.days.map(x => x.name), M.dayTabs(s, d).map(x => x.name));
  assert.deepEqual(sat.days.map(x => x.word), ['Moderate', 'Moderate', 'Low', 'High', 'Moderate']);
  assert.ok(sat.days.every(x => x.risk === 'risk' && x.rain === '4 mm'));
  assert.equal(sat.caption, 'Pollution risk each day, and rain in the 2 days to midday.');
  assert.equal(sat.issued, 'Forecast issued Tuesday 24 November, 13:21. A pollution risk forecast, not a water test: check the signs at the water.');
  const gap = M.pictureOf(spot(['moderate', null, 'low', 'low', 'low']), DAYS[0], d, NOW);
  assert.deepEqual([gap.days[1].word, gap.days[1].risk, gap.days[1].rain], ['No data', '', '–']);
  // A place with no daily forecast has no level on any day, and is never low.
  const pt = M.pictureOf(t, SAT, d, NOW);
  assert.equal(pt.on, false); assert.equal(pt.days.length, 5);
  assert.ok(pt.days.every(x => x.level === null && x.word === '–' && x.risk === ''));
  assert.equal(pt.caption, 'Rain in the 2 days to midday.');
  assert.equal(pt.head, M.answer(t, SAT, d, NOW).head);
  // Never the word low where there is no level, and no percentage anywhere: the E. coli estimate is not carried.
  for (const p of [pa, sat, pt, gap]) assert.doesNotMatch(JSON.stringify(p), /%/);
  assert.doesNotMatch(JSON.stringify({...pt, issued: ''}), /\blow\b/i);
  // The earlier picture's three messages and its fixed sentences, word for word on both.
  for (const said of ['The share sheet would not open, so the picture was saved instead.', 'The picture has been saved to your downloads.', 'Could not make the picture: ']) {
    assert.ok(LIVE.includes(said), `the live page says: ${said}`); assert.ok(JS.includes(said), `and so does this one: ${said}`); }
  for (const said of ['Pollution risk each day, and rain in the 2 days to midday', 'A pollution risk forecast, not a water test: check the signs at the water.', 'Forecast issued ']) {
    assert.ok(LIVE.includes(said), `the live page says: ${said}`); assert.ok(MODEL.includes(said), `and so does this one: ${said}`); }
  assert.match(JS, /`swimsignal-\$\{s\.id\}\.png`/);
  // Nothing is sent anywhere: drawn on the device, then the share sheet or a saved file.
  assert.doesNotMatch(JS_DRAW, /fetch\(|XMLHttpRequest|sendBeacon/);
  assert.match(JS_DRAW, /navigator\.share\(\{ files: \[file\]/);
  // The button sits beside "Plan a swim here", not on a point tapped on the map, and is drawn on the page alone.
  assert.match(JS, /s\.unlisted \? '' : `<button type="button" class="btn" data-do="share-picture">Share as a picture<\/button>/);   // with "Copy as text" after it (11 December 2026)
  assert.match(JS, /if \(act === 'share-picture'\) \{ const s = spotOf\(route\.id\); if \(!s \|\| s\.unlisted\) return;/);
  assert.ok(['--bg', '--brand', '--muted', '--line', '--ink', '--notice-line', '--link', '--unknown', '--font-text', '--font-display',
    '--k-low', '--k-moderate', '--k-high', '--k-veryhigh', '--k-na', '--k-clear', '--low', '--moderate', '--high', '--veryhigh'].every(n => CSS.includes(`${n}:`)), 'every colour it reads is the page\'s');
});

test('a place links to the pages for a group and to telling Ethan, and a list to its page to print, in the live page\'s words', () => {
  // The live page's two lines under a place's buttons. Each page reads its place, and the record its day, from after the #.
  for (const said of ['Taking a group in the water here, or running an event? <a href="organisers.html#spot=', '">The event page</a>, with the overflows upstream, a checklist and signs; ',
    '<a href="clubs.html">tools for clubs and centres</a>; and ', 'Did the forecast change where or when you swam? <a href="', '">Tell&nbsp;Ethan</a>.',
    'For a club or a centre: these spots on one page to print, each with its five days. <a href="', '">Open the sites view</a>.']) {
    assert.ok(LIVE.includes(said), `the live page says: ${said}`); assert.ok(JS.includes(said), `and so does this one: ${said}`);
  }
  assert.match(LIVE, /const FEEDBACK = 'feedback\.html\?type=feedback';/);
  assert.match(JS, /<a href="feedback\.html\?type=feedback&amp;spot=\$\{encodeURIComponent\(s\.name\)\}">/);
  // The record is for the day shown, at the address record.js reads: record.html#spot=<id>&day=YYYY-MM-DD.
  assert.match(fs.readFileSync(path.join(SITE, 'record.js'), 'utf8'), /record\.html#spot=<id>&day=YYYY-MM-DD/);
  assert.match(JS, /<a href="record\.html#spot=\$\{id\}&amp;day=\$\{esc\(day\)\}">a decision record for \$\{esc\(dayName\(day\)\)\}<\/a> to print\./);
  assert.match(JS, /const groupLinks = s => \{ if \(s\.unlisted\) return ''; const id = encodeURIComponent\(s\.id\), day = placeDay\(s\);/, 'not for a point tapped on the map');
  // The pages exist beside the app's, where the links point: the site's root.
  for (const f of ['organisers.html', 'record.html', 'sites.html']) assert.ok(fs.existsSync(path.join(SITE, f)), f);
  for (const f of ['clubs.html', 'feedback.html']) assert.ok(fs.existsSync(path.join(SITE, '../pages', f)), f);
  // A list's page to print holds its name and its places after the #, as lists.js writes them.
  assert.match(JS, /<a href="sites\.html\$\{esc\(sitesHash\(cur\.name, mine\.map\(s => s\.id\)\)\)\}">Open the sites view<\/a>/);
  assert.equal(LISTS.sitesHash('Club launches', ['a', 'b']), '#spots=a,b&name=Club%20launches');
});

test('the record at a place is the live site\'s own: past spills by month, and how the forecast has done there', () => {
  const R = require(path.join(SITE, 'reliability.js')), SE = require(path.join(SITE, 'seasonal.js'));
  // The page calls the live scripts for the markup, from the live site's own files.
  assert.match(JS, /const full = got \? \{ \.\.\.s, \.\.\.\(got\.detail \|\| \{\}\) \} : null/); assert.match(JS, /seasonalTile\(full\)/);
  // How reliable is this forecast: a fold of its own in History, only where an overflow upstream is counted.
  assert.match(JS, /group\('History', \[seasonTile\(s\), reliabilityFold\(s\), /);
  assert.equal(R.reliabilityWanted(spot(ALL)), true); assert.equal(R.reliabilityWanted(tarn()), false);
  assert.match(R.reliabilityHtml(spot(ALL)), /^<section class="reliability" id="reliability"[^>]*><h2 id="reliability-h">How reliable is this forecast\?<\/h2>/);
  // What they give is what the page shows: the counts in words, and twelve months.
  const months = SE.seasonalTile({...spot(ALL), seasonal: {years: [2024, 2025], overflows: 10, covered_min: 10, days: [62, 57, 62, 60, 62, 60, 62, 62, 60, 62, 60, 62],
    spill: [33, 21, 24, 25, 21, 30, 33, 32, 27, 22, 29, 23], short: {}, made: '2026-10-27'}});
  assert.match(months, /<details class="tile fold" id="seasonal">/); assert.equal((months.match(/<span[^>]*><em>/g) || []).length, 12);
  assert.match(months, /History, not a forecast\./);
  // Kept when the page is drawn again, so a fold opened stays open; and every class they write has a rule here.
  assert.match(JS, /if \(rec && rec\.key === key\) \{ if \(slot !== rec\.el\) slot\.replaceWith\(rec\.el\); return; \}/);
  for (const c of ['record', 'reliability', 'mchart', 's-now', 's-more', 's-bar', 'seasonal', 'fold']) assert.match(CSS, new RegExp(`\\.${c}\\b`), c);
});

test('Saved has the live site\'s own: what changed since you last looked, each place\'s low-risk days, and a list to share', () => {
  const SI = require(path.join(SITE, 'since.js')), FW = require(path.join(SITE, 'findwindow.js'));
  // Since you last looked: the page asks the live rules for the words, only while today is shown, and notes what it showed.
  assert.match(JS, /const sum = isToday && mine\.length && typeof sinceSummaryFor === 'function' \? sinceSummaryFor\(mine, DATA\.generated_at\) : null;/);
  assert.match(JS, /const since = id => isToday && typeof sinceSaid === 'function' \? sinceSaid\(spotOf\(id\), DATA\.generated_at\) : '';/);
  assert.match(JS, /if \(s && placeDay\(s\) === today\(\)\) lookedAt\(\[s\], DATA\.generated_at, saved\);/);
  assert.match(JS, /writeSeen\(new Set\(allSaved\(LISTS\)\)\)/, 'a place unsaved loses its note');
  assert.equal(SI.SEEN_KEY, 'dipcast.seen');   // the live site's own note, so the two pages share one
  // Nothing over the places on a first look, as on the live page.
  assert.equal(SI.sinceSummary([{name: 'A', was: undefined, now: null}]).state, 'none'); assert.match(JS, /sum && sum\.state !== 'none'/);
  // Find a window: the live section, for two places or more, its links to this page's own addresses.
  assert.match(JS, /mine\.length > 1 && typeof fwSection === 'function' \? fwSection\(mine, dates\(\), s => link\(\{ id: s\.id \}\), \{ face: true \}\) : ''/);
  data([spot(ALL), spot(['low', 'low', 'low', 'low', 'low'], {id: 'b', name: 'B'})]);
  const sec = FW.fwSection([spot(ALL), spot(['low', 'low', 'low', 'low', 'low'], {id: 'b', name: 'B'})], DAYS, s => M.queryFor({id: s.id}));
  assert.match(sec, /<a href="spot\/a\/" data-id="a" class="fw-nm">/); assert.match(sec, /Low risk: Tue 24 Nov to Sat 28 Nov\./); assert.match(sec, /Low risk is not a safety check/);
  // Sharing: the live link's own form, and its words for what the link holds.
  assert.equal(LISTS.shareHash('Weekend', ['a', 'b']), '#list=Weekend&spots=a,b');
  assert.match(JS, /new URL\(link\(\{ view: 'saved' \}\), document\.baseURI\)\.href \+ shareHash\(cur\.name, ids\)/);
  for (const said of ['A link that opens this list on another phone or browser, or for a friend, who can then add it to their own lists.', "It is not kept on this device unless you add it.",
    'Once added, it stays under Saved, where you can set up alerts for its spots.', 'None of the spots in this link is in the forecast now, or the link was cut short.']) {
    assert.ok(JS.includes(said), said); assert.ok(LIVE.includes(said), `the live page no longer says: ${said}`); }
  assert.match(JS, /addSharedList\(LISTS, sh\.name, ids\)/); assert.match(JS, /sameList\(LISTS, sh\.name, spots\.map\(s => s\.id\)\)/);
  assert.match(HOST, /const spotPath = id => new URL\(`\$\{document\.documentElement\.dataset\.home \|\| ''\}spot\/\$\{encodeURIComponent\(id\)\}\/`, document\.baseURI\)\.pathname;/);
  for (const c of ['place-since', 'since-ev', 'since-sum', 'fw-list', 'fw-nm', 'fw-note', 'fw-apart', 'o-tag', 'sharelist']) assert.match(CSS, new RegExp(`\\.${c}\\b`), c);
});

test('Saved moves or copies a place between lists and opens a list from a pasted link, by the live site\'s own rules', () => {
  // The rules are lists.js's, which the page calls: nothing about a list is worked out twice.
  assert.match(JS, /const kept = setLists\(copy \? copyToList\(LISTS, id, to\.id\) : moveToList\(LISTS, id, fromId, to\.id\)\);/);
  assert.match(JS, /const got = pastedList\(box\.value, location\.origin\);/);
  const two = {current: 'l1', lists: [{id: 'l1', name: 'Weekend', spots: ['a', 'b']}, {id: 'l2', name: 'Club', spots: ['c']}]};
  assert.deepEqual(LISTS.moveToList(two, 'a', 'l1', 'l2').lists.map(l => l.spots), [['b'], ['c', 'a']]);
  assert.deepEqual(LISTS.copyToList(two, 'a', 'l2').lists.map(l => l.spots), [['a', 'b'], ['c', 'a']]);
  // Offered with two lists or more and a place to move; opening a link is offered always, an empty Saved included,
  // since the Home Screen app on an iPhone has no address bar to paste into.
  assert.match(JS, /many && movable\.length \? '<button type="button" class="textbtn" data-do="list-mv">Move or copy a place<\/button>' : ''\}<button type="button" class="textbtn" data-do="list-open">Open a list from a link<\/button>/);
  // What is said is what the live page says.
  for (const said of ['Paste a link to a SwimSignal list first.', 'That is too long to be a link to a list.', 'That is not a link. Paste the whole link, starting https://.',
    'That is a link to another website, not SwimSignal.', "That link has no list of spots in it. A list's link has saved/#list= in it.",
    'Open a list from a link', 'Paste a link to a list, sent to you or copied with Share this list', ' is in ${to.name} already.',
    'This browser is not keeping site data, so this change lasts only for this visit.']) {
    assert.ok(LIVE.includes(said), `the live page says: ${said}`); assert.ok(JS.includes(said), `and so does this one: ${said}`);
  }
  assert.match(JS, /`\$\{copy \? 'Copied' : 'Moved'\} \$\{s\.name\} \$\{copy \? 'to' : `from \$\{from\.name\} to`\} \$\{to\.name\}\.`/);
  // Only a link to a Saved page of this site that holds a list is taken, and it opens as a shared list: read only.
  assert.equal(LISTS.pastedList('https://example.com/saved/#list=A&spots=a', 'https://swimsignal.co.uk').why, 'site');
  assert.equal(LISTS.pastedList('https://swimsignal.co.uk/plan/', 'https://swimsignal.co.uk').why, 'notlist');
  assert.equal(LISTS.pastedList('https://swimsignal.co.uk/saved/#list=A&spots=a,b', 'https://swimsignal.co.uk').hash, '#list=A&spots=a,b');
  assert.match(JS, /listForm = null; history\.pushState\(null, '', link\(\{ view: 'saved', day: route\.day \}\) \+ got\.hash\); draw\(\{ focus: true \}\);/);
  assert.doesNotMatch(JS, /clipboard\.read/, 'nothing is read from the clipboard: the reader pastes');
});

test('Saved compares up to three places by the live site\'s own rules, and every cell says something', () => {
  const X = require(path.join(SITE, 'experience.js'));
  // The rules are experience.js's and plan.js's, which the page calls; the table is this page's own markup.
  assert.match(JS, /const days = spots\.map\(s => compareDays\(s, ds\)\), facts = spots\.map\(s => compareRows\(s, day, DATA\.generated_at\)\), water = spots\.map\(compareWater\);/);
  assert.match(JS, /const ids = cmpIds = planCompareIds\(cmpIds, mine\), ds = dates\(\);/);
  assert.match(JS, /cmpIds = comparisonIds\(\[\.\.\.app\.querySelectorAll\('\[data-cmp\]'\)\]\.map\(x => x\.value\), /);
  assert.match(JS, /if \(mine\.length < 2 \|\| typeof compareRows !== 'function' \|\| typeof evidenceRows !== 'function'\) return '';/, 'nothing to compare until two places are saved');
  // Up to three, the first three until others are chosen, and a choice of one filled up again.
  const three = ['a', 'b', 'c', 'd'].map(id => ({id}));
  assert.deepEqual(PLAN.planCompareIds(null, three), ['a', 'b', 'c']);
  assert.deepEqual(PLAN.planCompareIds(['d', 'b'], three), ['d', 'b']);
  assert.deepEqual(X.comparisonIds(['a', 'a', 'zz', 'b'], three), ['a', 'b']);
  // A place with a daily forecast has a cell a day; one without has one cell for the five, in its headline's words.
  const d = X.compareDays(spot(ALL), DAYS);
  assert.equal(d.same, false); assert.deepEqual(d.days.map(x => x.level), ALL);
  const t = X.compareDays(tarn(), DAYS);
  assert.equal(t.same, true); assert.doesNotMatch(t.days[0].words, /\blow\b/i);
  assert.match(JS, /: i \? '' : `<td class="same" rowspan="\$\{ds\.length\}"\$\{hd\('cmp-days', j\)\}>\$\{cell\(d\.days\[0\]\)\}\. The same on every day\.<\/td>`/);
  // Every row of facts has words in every column: missing data says it is not known.
  for (const s of [spot(ALL), tarn()]) for (const [label, html] of X.compareRows(s, DAYS[0], GEN, NOW)) assert.ok(String(html).trim().length > 3, `${s.id}: ${label}`);
  // The water today: a missing reading or gauge is said, never left blank.
  assert.match(JS, /: vt\('none', 'No reading'\),/); assert.match(JS, /\? vt\('none', 'No gauge'\) : rs\.stale \?/);
  // A level's words carry its colour; the day shown is the row shaded; no column is called the best.
  assert.match(JS, /const cell = x => `<span class="lvl \$\{P\.cls\(x\.level\)\}">\$\{esc\(x\.words\)\}<\/span>`/);
  assert.match(JS, /<tr\$\{iso === day \? ' class="on" aria-current="true"' : ''\}>/);
  assert.doesNotMatch(JS.slice(JS.indexOf('function compareHtml'), JS.indexOf('function redrawCompare')), /\b(best|winner|recommended)\b/i);
  // What a lower level is not, in this page's own words (the live table's sentence uses a word this page never does).
  assert.match(JS, /A lower level is the forecast for sewage pollution, not a safety check: check the signs at the water\./);
  // A place's own file is asked for once, for its guide; the table is drawn again where it was scrolled to.
  assert.match(JS, /for \(const id of cmpIds \|\| \[\]\) if \(!details\.has\(id\)\) loadDetail\(id\)\.then\(redrawCompare\);/);
  assert.match(CSS, /table\.cmp \{ width: 100%; min-width: calc\(var\(--cols, 2\) \* 150px\); table-layout: fixed;/);
});

test('the swim journal and the passport are the live site\'s own, on this device only', () => {
  const JN = require(path.join(SITE, 'journal.js')), JS_JN = fs.readFileSync(path.join(SITE, 'journal.js'), 'utf8');
  assert.equal(JN.JOURNAL_KEY, 'dipcast.swims');   // the live site's own, so a swim logged on either page is in both journals
  // The live script binds "Log a swim" and draws the form; the page gives it the names it looks for.
  assert.match(JS_JN, /const b = document\.getElementById\('swam'\); if \(!b\) return;/); assert.match(JS_JN, /const acts = b\.closest\('\.actions'\); if \(!acts\) return;/);
  assert.match(JS, /<div class="actions"><button type="button" class="btn" id="swam" aria-expanded="false">Log a swim<\/button><\/div><p class="meta" id="swam-msg" role="status" aria-live="polite"><\/p>/);
  assert.match(JS, /journalLogBind\(s, DATA\.generated_at\);/);
  // The journal names a swim's place from the forecast the page holds, by the live page's name for it.
  assert.match(JS_JN, /typeof DATA !== 'undefined' && DATA \? new Map\(DATA\.spots\.map/); assert.match(JS, /window\.DATA = DATA;/);
  // On Saved: the journal and the passport, each drawn by its own script; a logged swim's link goes to the journal there.
  assert.match(JS, /el\.innerHTML = journalCard\(\) \+ \(typeof passportSection === 'function' \? passportSection\(DATA\.spots\) : ''\);/);
  assert.match(JS, /journalBindSection\(\); if \(typeof passportBind === 'function'\) passportBind\(\);/);
  assert.match(HOST, /const savedPath = \(\) => \{ const home = document\.documentElement\.dataset\.home \|\| ''; return home \? `\$\{home\}\?view=saved` : 'saved\/'; \};/);
  assert.match(JS, /location\.hash === '#journal' && typeof journalFocus === 'function'\) journalFocus\(\);/);
  // It makes no request: nothing in the journal leaves the browser.
  assert.doesNotMatch(JS_JN, /\bfetch\(/);
  for (const c of ['yourswims', 'jn-where', 'jn-seen', 'jn-file', 'jn-when', 'jn-kept', 'pp-sum', 'pp-badge']) assert.match(CSS, new RegExp(`\\.${c}\\b`), c);
});

test('any river or lake tapped on the map has a forecast: the live site\'s own arithmetic, at an address that reaches no server', () => {
  const AP = fs.readFileSync(path.join(SITE, 'anypoint.js'), 'utf8');
  // The live script's page wiring is for the live page's own map and does not run here; its arithmetic is what is called.
  assert.match(AP, /if \(typeof window !== 'undefined' && typeof map !== 'undefined'\) \{\n  map\.on\('click', AnyPoint\.onMapClick\);/);
  assert.doesNotMatch(PAGE + JS + MAP, /id="map"/, 'no element named map here, or the live wiring would wake');
  assert.match(JS, /AnyPoint\.point\(route\.point\[0\], route\.point\[1\]\)\.then\(d => \{ P\.prepareOne\(d, DATA, now\(\)\); d\.id = id; POINTS\.set\(id, d\);/);
  assert.match(AP, /squares, point, open, onMapClick, POINT_ZOOM \};/);
  // Where someone tapped is after the #, which a browser never sends; a link to it still opens the same point.
  const at = M.parseAddress('/', '?day=2026-11-28', '/', '#point=53.94820,-1.87950');
  assert.deepEqual(at, {screen: 'place', id: 'point-53.94820,-1.87950', point: [53.9482, -1.8795], day: SAT});
  data([spot(ALL)]);
  assert.equal(M.queryFor({id: at.id, day: SAT}), '?day=2026-11-28#point=53.94820,-1.87950'); assert.equal(M.queryFor({id: at.id}), './#point=53.94820,-1.87950');
  assert.doesNotMatch(M.queryFor({id: at.id, day: SAT}).split('#')[0], /5[0-9]\.\d|point/, 'nothing of the place before the #');
  assert.equal(M.parseAddress('/', '?point=53.9,-1.8', '/', '').screen, 'find', 'a point in the query is not read: it would reach the server');
  for (const far of ['#point=10,20', '#point=53.9,4.2', '#point=x,y', '#point=53.9', '#point=53.9,-1.8&x=1']) assert.equal(M.parseAddress('/', '', '/', far).screen, 'find', far);
  assert.equal(M.parseAddress('/spot/a/', '', '/', '#point=53.9,-1.8').id, 'a', 'a place\'s own page stays that place');
  assert.equal(M.pointOf('54.36,-2.935').id, 'point-54.36000,-2.93500');
  // A point is made ready as a listed place is, and is never offered what only a listed place has.
  const d = M.prepareOne({id: 'point-53.94820,-1.87950', unlisted: true, name: 'River Wharfe', kind: 'river', lat: 53.9482, lon: -1.8795, upstream_summary: {overflows: 10},
    now: {label: 'low', risk: 0.02}, days: DAYS.map(x => ({date: x, label: 'low', risk: 0.05})), contributors: []}, {generated_at: GEN}, NOW);
  assert.equal(d.days.length, 5); assert.equal(M.answer(d, SAT, data([spot(ALL)]), NOW).level, 'low');
  assert.match(JS, /if \(s\.unlisted\) return \['Unlisted point: not hand-checked'/); assert.match(JS, /\$\{s\.unlisted \? '' : `<button type="button" class="tool" data-do="keep"/);
  assert.match(JS, /Not one of the listed places: nobody has checked it by hand, and it has no rain forecast of its own and no E\.&nbsp;coli estimate\./);
  // Further out than the live map's own zoom a tap zooms in and asks again; outside the area it says so.
  assert.match(JS, /const need = AnyPoint\.POINT_ZOOM \|\| 9;/); assert.match(JS, /That point is outside Britain and Ireland/);
  assert.match(MAP, /if \(best \|\| !HOME\.onWater\) HOME\.onPick\(best \? best\.id : null\); else HOME\.onWater\(e\.latlng\.lat, e\.latlng\.lng, HOME\.map\.getZoom\(\)\);/);
  for (const said of ["A listed spot is checked by hand and gets its own rain forecast and E.&nbsp;coli estimate.", 'Request this as a spot']) { assert.ok(JS.includes(said), said); assert.ok(AP.includes(said), `anypoint.js no longer says: ${said}`); }
});

test('what the level rests on, lab results and the evidence timeline are the live site\'s own, for a listed place', () => {
  const EV = require(path.join(SITE, 'evidence.js')), TL = fs.readFileSync(path.join(SITE, 'timeline.js'), 'utf8');
  assert.match(JS, /evidenceTile\(full, at, DATA\.generated_at\)/); assert.match(JS, /measuredTile\(full, at\)/); assert.match(JS, /timelineTile\(full\)/);
  assert.match(JS, /const recordHtml = \(s, more = ''\) => s\.unlisted \|\| \(typeof evidenceTile !== 'function' && !more && !details\.get\(s\.id\)\) \? ''/, 'a point tapped on the map has no record');
  // The timeline reads its files when its fold is opened, by its own listener, and names the forecast's time from the page's.
  assert.match(TL, /document\.addEventListener\('toggle', timelineOpen, true\);/); assert.match(TL, /typeof DATA === 'object' && DATA \? DATA\.generated_at : null/);
  // What the live script gives for a place: its items as rows, each with its age and whose it is.
  const tile = EV.evidenceTile({...spot(ALL), contributors: []}, NOW, GEN);
  assert.match(tile, /<details class="tile fold" id="evidence">/); assert.match(tile, /<div class="factor"><div class="f-l">/); assert.match(tile, /<div class="f-src">/);
  assert.equal(EV.evidenceTile({...spot(ALL), unlisted: true}, NOW, GEN), '');
  for (const c of ['factors', 'factor', 'f-l', 'f-v', 'f-d', 'f-src', 'ev-gap']) assert.match(CSS, new RegExp(`\\.${c}\\b`), c);
});

// Rules the earlier app had and the redesign dropped, put back on 1 Dec 2026 (a review of the live pages).
test('a lower day is never offered before right now\'s spills have passed (levels.js, backToLow)', () => {
  const s = spot(['high', 'low', 'low', 'low', 'low']);
  data([s]);
  assert.equal(M.lowerDay(s, DAYS[0], NOW).date, DAYS[1], 'no spill under way: tomorrow');
  // Water from a spill under way passes on Thursday (DAYS[2]) in UK time: Wednesday is not offered.
  const passing = spot(['high', 'low', 'low', 'low', 'low'], { now: { ...s.now, clears_at: '2026-11-26T00:39:00+00:00' } });
  assert.equal(M.clearsDay(passing, NOW), DAYS[2]);
  assert.equal(M.lowerDay(passing, DAYS[0], NOW).date, DAYS[2]);
  // Passed already: no effect.
  const passed = spot(['high', 'low', 'low', 'low', 'low'], { now: { ...s.now, clears_at: '2026-11-24T10:00:00+00:00' } });
  assert.equal(M.clearsDay(passed, NOW), null); assert.equal(M.lowerDay(passed, DAYS[0], NOW).date, DAYS[1]);
});

test('a high river, a flood warning or a Thames stream warning is said in the answer, as on the earlier app', () => {
  assert.match(JS, /\$\{a\.notes\.map\(t => `<p class="scope">\$\{esc\(t\)\}<\/p>`\)\.join\(''\)\}\n    \$\{flowHtml\(s\)\}\n    <p class="issued">/);
  assert.match(JS, /function flowHtml\(s\) \{\n  const f = typeof flowFacts === 'function' \? flowFacts\(s, now\(\), DATA\.generated_at\) : \[\];/);
  assert.match(JS, / A separate hazard, not part of the pollution level\.<\/p>`;/);
  assert.match(LIVE, / A separate hazard, not part of the pollution level\.<\/p>`; \};/, 'the same sentence as the earlier app');
  assert.match(CSS, /\.answer \.flow \{[^}]*color: var\(--ink\)/, 'in ink, never a level\'s colour');
});

test('"Know this spot?" has its own rules, so its lines do not run together', () => {
  for (const rule of ['.know-list { list-style: none;', '.know-list li > span { display: block;', '.know-list a { display: inline-flex;']) assert.ok(CSS.includes(rule), rule);
});

// Counts that agree (a review of the live pages, 1 Dec 2026): Windermere at Lakeside YMCA said "All 2 overflows upstream
// are expected to spill today" and then "6 monitored storm overflows ... 4 more overflows are upstream".
test('where some overflows upstream weigh too little to count, both the answer and Upstream say which are counted', () => {
  assert.equal(M.spillingSaid({expected_spilling_overflows: 2, label: 'low'}, 2, 'today'), 'both overflows upstream are expected to spill today');
  assert.equal(M.spillingSaid({expected_spilling_overflows: 2, label: 'low'}, 2, 'today', true), 'both overflows the forecast counts here are expected to spill today');
  assert.equal(M.spillingSaid({expected_spilling_overflows: 1, label: 'low'}, 1, 'today', true), 'the one overflow the forecast counts here is expected to spill today');
  assert.equal(M.spillingSaid({expected_spilling_overflows: 1, label: 'low'}, 3, 'today', true), 'about 1 of the 3 overflows the forecast counts here is expected to spill today');
  assert.equal(M.spillingSaid({expected_spilling_overflows: 0.2, label: 'low'}, 3, 'today', true), 'a spill today is possible but not expected from any of the 3 overflows the forecast counts here');
  const s = spot(ALL, {upstream_summary: {overflows: 2, too_far: 4}});
  assert.equal(M.countedSaid(s, 6), 'The forecast counts 2 of them. The other 4 are far enough upstream that their model weight here is too small to count.');
  assert.equal(M.countedSaid(spot(ALL, {upstream_summary: {overflows: 1, too_far: 1}}), 2), 'The forecast counts one of them. The other is far enough upstream that its model weight here is too small to count.');
  assert.equal(M.countedSaid(s, 9), L.tooFarSaid(s), 'a list that does not add up keeps the old sentence');
  assert.equal(M.countedSaid(spot(ALL), 10), '');
  // Armathwaite, 22 December 2026: 60 upstream, 59 counted, 58 of those reporting live.
  assert.equal(M.countedSaid(spot(ALL, {upstream_summary: {overflows: 59, too_far: 1, with_live_feed: 58}}), 60),
    'The forecast counts 59 of them. The other is far enough upstream that its model weight here is too small to count. Of those 59, 58 report live.');
  assert.doesNotMatch(M.countedSaid(spot(ALL, {upstream_summary: {overflows: 5, too_far: 1, with_live_feed: 5}}), 6), /report/, 'all of them report: nothing to add');
});

test('an overflow discharging now shows no chance of a spill today, and an area counts its places with no overflow upstream', () => {
  assert.match(JS, /\$\{it\.chance === null \|\| \(it\.mark === 'spilling' && day === today\(\)\) \? '' :/);
  const plain = spot(['low', 'low', 'low', 'low', 'low'], {id: 'p', upstream_summary: {overflows: 0}}), raised = spot(ALL, {id: 'r'});
  data([plain, raised]);
  const a = M.areas([plain, raised], SAT)[0];
  assert.deepEqual([a.n, a.low, a.plain], [2, 0, 1]);
  assert.match(JS, /\$\{a\.plain \? ` · \$\{a\.plain\} with no monitored overflow upstream` : ''\}/);
});

test('the map never moves to where you are, as the privacy page says (docs/DESIGN.md, 17 Nov 2026)', () => {
  assert.doesNotMatch(JS, /map-near|homeTo\(here\)/, 'no "Near me" on the map, and nothing centres it on the visitor');
  assert.match(fs.readFileSync(path.join(__dirname, '../src/dipcast/pages/privacy.html'), 'utf8'), /Neither choice moves the map/);
});

test('the map draws the bathing waters outside the forecast as plain rings, with no level and no level colour', () => {
  const MAP = read('map.js'), APP = read('app.js');
  // The rings are ink on paper: nothing from FILL, the level colours.
  const ring = MAP.match(/for \(const w of HOME\.waters\) \{[^\n]*\n[^\n]*\n[^\n]*/)[0];
  assert.match(ring, /color: on \? RING : INK/); assert.match(ring, /fillColor: PAPER/); assert.doesNotMatch(ring, /FILL|\.cls/);
  // A listed place within reach of the tap wins: the waters are tried only when no place was found.
  assert.match(MAP, /if \(!best\) \{ let dw = 20; for \(const w of HOME\.waters/);
  // The card is a link and a sentence, not a place's row.
  const card = APP.match(/if \(w\) return `<div class="picked outside-pick">[^\n]*/)[0];
  assert.match(card, /href="water\/\$\{encodeURIComponent\(w\[1\]\)\}\/"/); assert.match(card, /not forecast by SwimSignal/);
  assert.doesNotMatch(card, /placeRow|rowLink|lv-/);
  // The names file is read after the map is up, never at page load.
  assert.match(APP, /show\(\)\.then\(\(\) => \{[^\n]*\n\s*if \(!WATERS\) loadJson\('water\/index\.json'\)/);
});

test('Conditions gives the river level for today while the gauge reading is fresh, and for no other day', () => {
  const day = DAYS[0], next = DAYS[1];
  const s = spot(ALL, { river_state: { station: 'Ilkley', level_m: 0.292, label: 'low', stale: false, same_river: true, rise_6h_m: 0.12,
    observed_at: '2026-11-24T13:45:00Z', rise_from: '2026-11-24T08:00:00Z', rise_to: '2026-11-24T13:45:00Z' } });
  const row = (sp, d) => M.answer(sp, d, data([sp]), NOW).conditions.find(c => /level/.test(c.k));
  assert.deepEqual(row(s, day), { k: 'River level', v: 'Low, rising', note: '0.29 m at Ilkley. Measured 24 Nov 2026, 13:45. Rose 0.12 m, 08:00 to 13:45.' });
  assert.equal(row(s, next), undefined);
  assert.equal(row({ ...s, river_state: { ...s.river_state, stale: true } }, day).v, 'No current reading');
  for (const patch of [{same_river: false}, {rise_from: null}, {rise_to: '2026-11-24T15:00:00Z'}, {rise_6h_m: Infinity}]) {
    const c = row({...s, river_state: {...s.river_state, ...patch}}, day);
    assert.equal(c.v, 'Low');
    assert.doesNotMatch(c.note, /Rose|Fell/);
  }
  assert.match(row({...s, river_state: {...s.river_state, same_river: false}}, day).note, /different watercourse/);
  assert.equal(M.gaugeCondition(s, NOW + 6 * 36e5).v, 'Low');
  assert.equal(M.gaugeCondition(s, NOW + 24 * 36e5).v, 'No current reading');
  assert.equal(M.gaugeCondition(s, NOW - 36e5).v, 'No current reading');
  assert.equal(row({ ...s, river_state: { ...s.river_state, rise_6h_m: null, label: 'very high', water: 'lake', same_river: false } }, day).v, 'Very high');
});

test('Places near me and a place page list the bathing waters outside the forecast nearby, as links with no level', () => {
  const APP = read('app.js');
  const list = APP.match(/const outsideList = [\s\S]*?<\/p>`;/)[0];
  assert.match(list, /href="water\/\$\{encodeURIComponent\(w\.id\)\}\/"/); assert.match(list, /No pollution level for these/);
  assert.doesNotMatch(list, /placeRow|rowLink|lv-/);
  // Near me: within 15 miles, above the forecast places only when one is the nearer.
  assert.match(APP, /P\.watersNear\(WATERS\.waters, here, 15, 5\)/); assert.match(APP, /near\[0\]\.km < first\.km \? sec \+ out : out \+ sec/);
  // A place page: within the miles chosen, and only that section is drawn again when the file arrives.
  assert.match(APP, /P\.watersNear\(WATERS\.waters, from, miles, 5\)/); assert.match(APP, /sec\.outerHTML = nearbyHtml\(s, day\)/);
  // The file is asked for once.
  assert.match(APP, /if \(WATERS\) return; watersThen\.add\(then\); if \(watersAsked\) return; watersAsked = true;/, 'every part waiting for it is told');
});

test('the home page says how many official waters have no forecast here, counted from the file, and says nothing until it is read', () => {
  assert.match(JS, /<p class="meta nx-outside" id="outside-n">\$\{nxOutside\(\)\}<\/p>/);
  const fn = JS.slice(JS.indexOf('function nxOutside'), JS.indexOf('\n}', JS.indexOf('function nxOutside')));
  assert.match(fn, /const n = WATERS && WATERS\.waters \? WATERS\.waters\.filter\(w => !P\.isExtra\(w\)\)\.length : 0;/); assert.match(fn, /return n < 100 \? '' : `About \$\{num\(Math\.round\(n \/ 100\) \* 100\)\} more bathing waters have a page with their official records, and no SwimSignal pollution forecast\. Search by name or town\./);
});

test('a picked area opens on its own name and count, and a phone moves a focused search field to the top', () => {
  assert.match(JS, /<section class="opening slim area-open"><p class="backline"><a href="\$\{link\(\{ day \}\)\}">\$\{IC\.back\}All areas<\/a><\/p>\n      <h1 id="title" tabindex="-1">\$\{esc\(area\.name\)\}<\/h1><p class="lede">\$\{areaCount\(area, day\)\}<\/p><\/section>/);
  assert.match(JS, /<span class="area-n">\$\{areaCount\(a, day\)\}<\/span>/, 'the card and the page say the same count');
  assert.match(JS, /return `\$\{bar\(!!area\)\}<main id="main" class="home\$\{route\.q && !area \? ' searching has-q' : ''\}\$\{brief \? ' has-brief' : ''\}">/, 'the search is in the header there');
  assert.match(JS, /const pickedArea = day => \(!route\.q && route\.area && P\.areas\(DATA\.spots, day\)\.find\(a => a\.name === route\.area\)\) \|\| null;/, 'an area no place is in opens the home page');
  assert.match(JS, /window\.innerWidth >= 620\) return;/);
  assert.match(JS, /const fieldToTop = el => \{ const top = \(el\.closest\('\.field'\) \|\| el\)\.getBoundingClientRect\(\)\.top - barPx\(\); if \(top > 16\) window\.scrollTo\(0, window\.scrollY \+ top - 12\); \};/, 'clear of the bar where it stays at the top');
  assert.match(JS, /\$\{S\.rows\.length \|\| many \? dayTabsHtml\(plainTabs\(\), day, 'Day shown', d => link\(\{ view: 'saved', day: d \}\)\) : ''\}/, 'no day to pick on Saved with nothing saved');
});

test('zoomed in, the map shows the monitored overflows by tile, never drawing an unknown one as quiet', () => {
  const MAP = read('map.js'), APP = read('app.js');
  // By tile and only when zoomed in: the whole file is 6 MB.
  assert.match(MAP, /const OV_ZOOM = 10/);
  // Further out, no tile is read: only the discharging ones the index lists, as dots with no words, and the count.
  const far = MAP.match(/if \(HOME\.map\.getZoom\(\) < OV_ZOOM\) \{[\s\S]*?return; \}/)[0];
  assert.match(far, /for \(const p of now \|\| \[\]\)/); assert.match(far, /interactive: false/); assert.match(far, /return; \}/);
  assert.doesNotMatch(far, /ovFetch/);
  assert.match(APP, /with a live reading/); assert.match(APP, /Zoom in for each one's name and status\./);
  assert.match(MAP, /fetch\(`data\/overflows\/\$\{k\}\.json`\)/); assert.doesNotMatch(MAP + APP, /overflows\.geojson/);
  // The mark and the words are Upstream's own (model.js markOf, statusSaid), so a stale "not discharging" is 'unknown'.
  assert.match(APP, /mark: p => P\.markOf\(p, now\(\)\)/); assert.match(APP, /P\.statusLine\(p, now\(\)\)/);
  // Its last spill, in Upstream's words, unless it is discharging: an overflow on no river page and above no place
  // (Queenborough, 18 Dec 2026) otherwise read only "Not discharging." (docs/RIVER-MOUTH-AUDIT-2026-12.md).
  const NOW3 = Date.parse('2026-12-20T12:10:00Z'), fresh = '2026-12-20T11:37:00Z';
  assert.match(M.statusLine({ status: 0, data_state: 'live', feed_updated_at: fresh, latest_event_end: '2026-12-18T15:20:00Z' }, NOW3),
    /^Not discharging\. Last spill ended 15:20 GMT on 18 Dec\.$/);
  assert.equal(M.statusLine({ status: 0, data_state: 'live', feed_updated_at: fresh }, NOW3), 'Not discharging.');
  assert.equal(M.statusLine({ status: 1, latest_event_end: '2026-12-18T15:20:00Z' }, NOW3), 'Discharging now.');
  // The end to the minute in UK time with its zone where the feed gives a full time, else the source's date only.
  assert.equal(M.endSaid('2026-07-18T15:20:00Z', NOW3), '16:20 BST on 18 Jul');
  assert.equal(M.endSaid('2025-12-31T23:30:00-01:00', NOW3), '00:30 GMT on 1 Jan');
  for (const v of ['2099-01-01T00:00:00Z', '2099-01-01']) assert.equal(M.endSaid(v, NOW3), '', `${v}: an end after now is not given`);
  assert.equal(M.statusLine({ status: -3, last_status: 1, latest_event_end: '2026-12-18T15:20:00Z' }, NOW3), 'Discharging when the feed last answered.');
  assert.equal(M.endSaid('2025-12-18', NOW3), '18 Dec 2025');
  assert.equal(M.endSaid('2026-12-18T15:20', NOW3), '18 Dec', 'no zone: the date only, no invented time');
  for (const v of [null, '', 'yesterday', '2026-13-45']) assert.equal(M.endSaid(v, NOW3), '', String(v));
  assert.equal(M.statusLine({ status: 0, data_state: 'live', feed_updated_at: fresh, latest_event_end: 'soon' }, NOW3), 'Not discharging.');
  const NOW2 = Date.parse('2026-12-04T12:00:00Z');
  assert.equal(M.markOf({ status: 1 }, NOW2), 'spilling');
  assert.equal(M.markOf({ status: 0, data_state: 'live', feed_updated_at: '2026-12-04T11:00:00Z' }, NOW2), 'quiet');
  assert.equal(M.markOf({ status: 0, data_state: 'live', feed_updated_at: '2026-12-03T11:00:00Z' }, NOW2), 'unknown');
  assert.equal(M.markOf({ status: -1 }, NOW2), 'unknown');
  // The key and the count show only while overflows are drawn, and a tap on one is not read as a tap on the water.
  assert.match(APP, /<p class="mapkey ovkey" id="ovkey" hidden>/); assert.match(APP, /el\.hidden = !total && !all/);
  assert.match(MAP, /if \(hit\) \{ hit\.openPopup\(\); return; \}/);
});

test('the spills in the last 48 hours on the map: off by default, first of the overflow layers, failing closed', () => {
  const MAP = read('map.js'), APP = read('app.js');
  // Off until turned on (Ethan, 19 Dec 2026: "Make secondary monitoring layers optional"), with beaches on (Ethan, 23 Dec
  // 2026: "they should show on the map too"), and the first of the two
  // overflow layers in the sheet (review of #1075, 20 Dec 2026).
  assert.match(APP, /const NX_LAYERS = \{ waters: true, overflows: false, recent: false, cluster: true \}/);
  assert.ok(APP.indexOf("chk('recent'") > 0 && APP.indexOf("chk('recent'") < APP.indexOf("chk('overflows'"));
  assert.match(MAP, /const SHOW = \{ waters: true, overflows: true, cluster: false, recent: false \}/);
  // A stop is a ring around paper, never filled with the spill's colour.
  assert.match(MAP, /recent: \{ radius: 5, color: SPILL, weight: 2, fillColor: PAPER, fillOpacity: 1 \}/);
  // Alone it draws only what is discharging and what stopped. Every zoom takes its stops from the checked index:
  // zoomed in, a ring needs the checked index to list it (recentStop, status 0); the tile alone never makes one.
  assert.match(MAP, /\.filter\(o => SHOW\.overflows \|\| o\.mark === 'spilling' \|\| o\.mark === 'recent'\)/);
  assert.match(MAP, /const recent = SHOW\.recent && ov\.stops \? ov\.stops\(idx\) : null;/);
  assert.match(MAP, /const markOf = p => recent && ov\.recent && ov\.recent\(p, recent\) \?/);
  assert.match(APP, /recent: \(p, stops\) => P\.recentStop\(p, stops\), stops: idx => P\.recentStops\(idx, now\(\)\)/);
  const far = MAP.match(/if \(HOME\.map\.getZoom\(\) < OV_ZOOM\) \{[\s\S]*?return; \}/)[0];
  assert.ok(far.indexOf('recent.stops') < far.indexOf('of now || []'), 'rings first, so the discharging dots sit on top');

  const H = 3600e3, MIN = 60e3, POLL = '2026-12-20T12:01:45Z', P0 = Date.parse(POLL), NOW = P0 + 30 * MIN;
  assert.equal(M.RECENT_H, 48); assert.equal(M.RECENT_FEED_H, 6);
  const idx = (rows, extra = {}) => ({ polled_at: POLL, recent_h: 48, feed_h: 6, recent: rows, recent_unread: 3, ...extra });
  const ids = r => r.stops.map(x => x.id);
  // [site_id, lat, lon, minutes from the stop to the poll, minutes from its feed's last update to the poll]
  const rows = [['A', 51, -1, 60, 20], ['B', 52, -1, 2880 - 30, 20], ['C', 53, -1, 120, 330], ['D', 54, -1, 120, 331]];
  const r = M.recentStops(idx(rows), NOW);
  // 30 minutes after the poll: B ended 48 h before now exactly (in); C's feed is 6 h old now exactly (in), D's a minute more (out).
  assert.deepEqual(ids(r), ['A', 'B', 'C']); assert.equal(r.unread, 3);
  assert.equal(r.stops[0].end, P0 - 60 * MIN); assert.equal(r.stops[0].fed, P0 - 20 * MIN);
  assert.deepEqual(ids(M.recentStops(idx(rows), NOW + MIN)), ['A'], 'a minute on, B is past 48 h and C past 6 h');
  // A stop or a feed after this device's clock is no stop.
  assert.deepEqual(ids(M.recentStops(idx([['E', 51, -1, 0, 0]]), P0 - MIN)), [], 'the poll itself is after the clock');
  // Malformed rows are dropped: no id, an id that is not text, a missing or negative minute, a number as text.
  const bad = [[null, 51, -1, 60, 20], [7, 51, -1, 60, 20], ['F', 51, -1, 60], ['G', 51, -1, -5, 20], ['H', 51, -1, 60, -1], ['I', '51', -1, 60, 20], ['J', 51, -1, NaN, 20]];
  assert.deepEqual(ids(M.recentStops(idx([...bad, ['A', 51, -1, 60, 20]]), NOW)), ['A']);
  // The poll's own time: missing, unreadable, without a zone, after the clock, or over 6 hours before it: no stops.
  for (const [pa, why] of [[undefined, 'invalid'], ['noon', 'invalid'], ['2026-12-20T12:01:45', 'invalid'], [12345, 'invalid']]) {
    const x = M.recentStops(idx(rows, { polled_at: pa }), NOW); assert.equal(x[why], true, String(pa)); assert.equal(x.stops.length, 0); }
  const fut = M.recentStops(idx(rows), P0 - 1); assert.equal(fut.future, true); assert.equal(fut.stops.length, 0);
  assert.equal(M.recentStops(idx(rows), P0 + 6 * H).old, undefined, 'exactly 6 hours after the poll is still current');
  const old = M.recentStops(idx(rows), P0 + 6 * H + 1); assert.equal(old.old, true); assert.equal(old.stops.length, 0);
  // An index from before the layer, and one whose build withheld the list.
  assert.equal(M.recentStops({ z: 10, tiles: [], discharging: [] }, NOW), null);
  assert.equal(M.recentStops({ z: 10, recent_withheld: 'poll older than the feed limit' }, NOW).withheld, 'poll older than the feed limit');
  assert.equal(M.recentStops(null, NOW), null);

  // Zoomed in: a ring only for an overflow the checked index lists, not discharging on its tile.
  assert.equal(M.recentStop({ site_id: 'A', status: 0 }, r), true);
  assert.equal(M.recentStop({ site_id: 'D', status: 0 }, r), false, 'its feed is too old now');
  assert.equal(M.recentStop({ site_id: 'A', status: 1 }, r), false);
  assert.equal(M.recentStop({ site_id: 'A', status: 0 }, old), false, 'an old index lists none');
  assert.equal(M.recentStop({ site_id: 'A', status: 0 }, null), false);
  // A tile overflow with no feed time and no index entry is never a ring, however it reads.
  assert.equal(M.recentStop({ site_id: 'Z', status: 0, has_live: true, data_state: 'live', latest_event_end: POLL }, r), false);

  // The words, zoomed out, give the reading's UK time with its zone, and why no ring is drawn when none is.
  assert.equal(M.recentSaid(r, 604, NOW), 'At the reading of 12:01 GMT on 20 Dec, 604 overflows were discharging. 3 had stopped in the last 48 hours, on a reading under 6 hours old (rings, not discharging). 3 more had stopped but have no current reading, so are not shown.');
  assert.equal(M.recentSaid(old, 1, P0 + 9 * H), 'At the reading of 12:01 GMT on 20 Dec, 9 h ago, 1 overflow was discharging. Spills that have stopped are not shown: the reading is over 6 hours old, and one may have started again.');
  assert.match(M.recentSaid(fut, 0, P0 - 1), /no overflows were discharging\. Spills that have stopped are not shown: the reading's time is later than this device's clock\.$/);
  assert.match(M.recentSaid(M.recentStops(idx(rows, { polled_at: 'noon' }), NOW), 2, NOW), /^At the last reading, 2 overflows were discharging\. Spills that have stopped are not shown: this data has no reading time that can be checked\.$/);
  assert.equal(M.recentSaid(null, 3, NOW), 'At the last reading, 3 overflows were discharging. Spills that have stopped are not in this data, so none is shown.');
  assert.equal(M.recentSaid({ ...r, stops: [], unread: 0 }, 0, NOW), 'At the reading of 12:01 GMT on 20 Dec, no overflows were discharging. None had stopped in the last 48 hours, on a reading under 6 hours old (rings, not discharging).');

  // When a spill ended: the feed's minute in UK time with its zone, the source's date where there is no full time.
  const Dec = Date.parse('2026-12-20T15:40:00Z');
  assert.equal(M.endSaid('2026-12-18T15:20:01+00:00', Dec), '15:20 GMT on 18 Dec');
  assert.equal(M.endSaid('2026-07-18T15:20:00Z', Dec), '16:20 BST on 18 Jul');
  assert.equal(M.endSaid('2025-12-31T23:30:00-01:00', Dec), '00:30 GMT on 1 Jan', 'the UK date, not the offset\'s');
  assert.equal(M.endSaid('2025-12-18', Dec), '18 Dec 2025');
  assert.equal(M.endSaid('2026-12-18T15:20', Dec), '18 Dec', 'no zone: the date only, no invented time');
  for (const v of [null, undefined, '', 'yesterday', '2026-13-45', '2026-12-18 15:20+00:00']) assert.equal(M.endSaid(v, Dec), '', String(v));
  assert.equal(M.statusLine({ status: 0, data_state: 'live', latest_event_end: '2026-12-18T15:20:00Z' }, Dec), 'Not discharging. Last spill ended 15:20 GMT on 18 Dec.');
  assert.equal(M.statusLine({ status: 0, data_state: 'live', latest_event_end: 'soon' }, Dec), 'Not discharging.');

  // The map's own mark and words fail closed on the feed's time (the tiles carry it): markOf and statusSaid, which the
  // place pages' lists also use, read a missing time as current, so the map does not use them alone.
  const q = (f, extra = {}) => ({ status: 0, has_live: true, data_state: 'live', feed_updated_at: f, latest_event_end: '2026-12-19T10:00:00Z', ...extra });
  const at6 = new Date(Dec - 6 * H).toISOString();
  for (const [f, mark, words] of [
    [undefined, 'unknown', 'No current reading: the feed gives no update time that can be checked. Last spill ended 10:00 GMT on 19 Dec.'],
    [null, 'unknown', 'No current reading: the feed gives no update time that can be checked. Last spill ended 10:00 GMT on 19 Dec.'],
    ['soon', 'unknown', 'No current reading: the feed gives no update time that can be checked. Last spill ended 10:00 GMT on 19 Dec.'],
    ['2026-12-20T15:00', 'unknown', 'No current reading: the feed gives no update time that can be checked. Last spill ended 10:00 GMT on 19 Dec.'],
    [Dec, 'unknown', 'No current reading: the feed gives no update time that can be checked. Last spill ended 10:00 GMT on 19 Dec.'],
    [new Date(Dec + 60e3).toISOString(), 'unknown', "No current reading: the feed's update time is later than this device's clock. Last spill ended 10:00 GMT on 19 Dec."],
    [new Date(Dec).toISOString(), 'quiet', 'Not discharging. Last spill ended 10:00 GMT on 19 Dec.'],
    [at6, 'quiet', 'Not discharging. Last spill ended 10:00 GMT on 19 Dec.'],
  ]) {
    assert.equal(M.feedNow(q(f), Dec), mark === 'quiet', String(f));
    assert.equal(M.mapMark(q(f), Dec), mark, String(f));
    assert.equal(M.mapLine(q(f), Dec), words, String(f));
  }
  const past6 = new Date(Dec - 6 * H - 60e3).toISOString();
  assert.equal(M.mapMark(q(past6), Dec), 'unknown', 'six hours and a minute: not current');
  assert.match(M.mapLine(q(past6), Dec), /^Not discharging at .*, over six hours ago, so not current\. Last spill ended 10:00 GMT on 19 Dec\.$/);
  assert.equal(M.feedNow(q(new Date(Dec - 6 * H - 1).toISOString()), Dec), false, 'six hours and a millisecond');
  assert.equal(M.mapMark(q(undefined, { data_state: undefined }), Dec), 'unknown', 'no data state and no time');
  // A discharge stays red; without a current time its words give the reading's time, or say it has none.
  assert.equal(M.mapMark({ status: 1, data_state: 'live' }, Dec), 'spilling');
  assert.equal(M.mapLine({ status: 1, data_state: 'live' }, Dec), "Discharging at the last reading, which has no time that can be checked against this device's clock.");
  assert.equal(M.mapLine({ status: 1, data_state: 'live', feed_updated_at: '2026-12-20T01:00:00Z' }, Dec), 'Discharging at the reading of 01:00 GMT on 20 Dec, over six hours ago, so it may have stopped.');
  assert.equal(M.mapLine({ status: 1, data_state: 'live', feed_updated_at: '2026-12-20T15:00:00Z' }, Dec), 'Discharging now.');
  // Stale, offline and feed-down overflows keep their own words, which already give their time.
  assert.equal(M.mapLine({ status: 0, data_state: 'stale' }, Dec), 'No update time from the company.');
  assert.equal(M.mapLine({ status: -3, last_status: 1, latest_event_end: '2026-12-18T15:20:00Z' }, Dec), 'Discharging when the feed last answered.');
  // The map uses them at the zoomed-in path, and the reading's time leads the words there too.
  assert.match(MAP, /const markOf = p => recent && ov\.recent && ov\.recent\(p, recent\) \? 'recent' : \(ov\.markNow \|\| ov\.mark\)\(p\);/);
  assert.match(MAP, /t = \(ov\.saidNow \|\| ov\.said\)\(f\.properties\)/);
  assert.match(MAP, /ov\.shown\(n, null, recent\);/);
  assert.equal((APP.match(/markNow: p => P\.mapMark\(p, now\(\)\), saidNow: p => \[overflowNames\(p\)\.plain, P\.mapLine\(p, now\(\)\), companyName\(p\.company\)\]/g) || []).length, 2, 'both maps');
  assert.equal(M.readingSaid({ at: Date.parse('2026-12-20T12:01:00Z') }, Dec), 'At the reading of 12:01 GMT on 20 Dec');
  assert.equal(M.readingSaid({ at: Date.parse('2026-12-20T05:01:00Z') }, Dec), 'At the reading of 05:01 GMT on 20 Dec, 11 h ago', '10 h 39 min, to the nearest hour');
  assert.equal(M.readingSaid(null, Dec), 'At the last reading');
  assert.equal(M.readingSaid({ at: Date.parse('2026-12-20T09:00:00Z'), old: true }, Dec), 'At the reading of 09:00 GMT on 20 Dec, 7 h ago', 'too old for stops: its age');
  assert.equal(M.mapLine(q('2026-12-20T09:00Z'), Dec), 'Not discharging at 09:00 GMT on 20 Dec, over six hours ago, so not current. Last spill ended 10:00 GMT on 19 Dec.');
  // Zoomed in, the count says how many stops are drawn, or that none can be: never "0 stopped" for a reading too old.
  assert.equal(M.recentInView({ h: 48, stops: [] }, 2), ', 2 stopped in the last 48 hours');
  for (const r of [null, { h: 48, old: true }, { h: 48, future: true }, { h: 48, invalid: true }, { withheld: 'no poll time' }])
    assert.equal(M.recentInView(r, 0), '; spills that have stopped are not shown, with no current reading', JSON.stringify(r));
  assert.match(APP, /const stops = n && NX_LAYERS\.recent \? P\.recentInView\(r, n\.recent\) : '';/);
});

test('a link can open the map on a named water, and only on the map view', () => {
  const at = M.parseAddress('/', '?view=map', '/', '#at=50.8305,-4.5537');
  assert.equal(at.view, 'map'); assert.deepEqual(at.at, [50.8305, -4.5537]);
  assert.equal(M.parseAddress('/', '?view=map', '/', '#at=10,10').at, undefined);        // outside Britain and Ireland
  assert.equal(M.parseAddress('/', '', '/', '#at=50.8305,-4.5537').at, undefined);        // not the map
  assert.equal(M.parseAddress('/', '?view=map', '/', '#at=<script>').at, undefined);
  assert.match(read('app.js'), /if \(route\.at && mapAt !== route\.at\.join\(\)\) \{ mapAt = route\.at\.join\(\); window\.PVMap\.homeTo\(\{ lat: route\.at\[0\], lon: route\.at\[1\] \}, 12\); \}/);
});

// 4 December 2026: a place's page at 390 px had a median height of 6,808 px over the 141 places. On a phone the line
// upstream and each list under "Elsewhere" show the nearest three, with a button that opens the rest in place.
test('on a phone the line upstream and the lists under Elsewhere show the nearest three, the rest behind a button', () => {
  assert.match(JS, /const PHONE_FIRST = 3, nearAll = new Set\(\);/);
  assert.match(JS, /const phone = \(\) => typeof window !== 'undefined' && window\.innerWidth < 620;\nconst lineFirst = \(\) => \(phone\(\) \? PHONE_FIRST : LINE_FIRST\);/);
  assert.match(JS, /const first = lineFirst\(\), whole = expanded\.has\(s\.id\) \|\| L\.items\.length <= first \+ 2;/, 'never a button for one or two more');
  assert.match(JS, /rest\.filter\(i => i\.mark === 'spilling'\)\.map\(it => item\(it, true\)\)/, 'an overflow discharging further up is still drawn');
  // A list of four is shown whole: a button never hides a single place.
  assert.match(JS, /const cut = \(k, n\) => n > PHONE_FIRST \+ 1 && !nearAll\.has\(`\$\{s\.id\}\|\$\{k\}`\);/);
  assert.match(JS, /data-do="near-all" data-k="\$\{k\}">Show all \$\{n\} \$\{esc\(what\)\}<\/button>/, 'the button counts the list and names it');
  for (const k of ['low', 'moderate', 'plain', 'advice']) assert.match(JS, new RegExp(`group\\('${k}', '`), `${k} can be cut`);
  assert.match(JS, /all\('outside', near\.length, 'bathing waters'\)/);
  // The rows are all in the page: the phone's stylesheet hides those past the third, so a wider screen shows every one.
  assert.match(CSS, /\.cut-more \{ display: none;/);
  assert.match(CSS, /@media \(max-width: 619px\) \{\s*\.rows\.cut > li:nth-child\(n\+4\), \.outside-list\.cut > li:nth-child\(n\+4\) \{ display: none; \}\s*\.cut-more \{ display: block; \}/);
  // Opened, the list stays open through a day change, and focus goes to the first row that was hidden.
  assert.match(JS, /nearAll\.add\(`\$\{s\.id\}\|\$\{k\}`\); sec\.outerHTML = nearbyHtml\(s, placeDay\(s\)\);/);
  assert.match(JS, /\[data-near="\$\{k\}"\] li:nth-child\(\$\{PHONE_FIRST \+ 1\}\) a/);
});

// 5 December 2026: cutting the lists left the median place page at 6,448 px at 390 px. On a phone each section under
// the answer is drawn shut, with its heading and one line that says what is inside.
test('on a phone a place\'s sections are headings that open, each with a line that says what is inside', () => {
  // Since 8 December 2026 at every width, and in the page the build writes: a section is a tile, and its contents are a sheet.
  assert.match(JS, /function foldSec\(html, k, said\) \{\s*if \(!html\) return html;/);
  assert.match(JS, /<div class="sec-body"><p class="sheet-top"><b class="sheet-h" aria-hidden="true">\$\{t\}<\/b><button type="button" class="sheet-x" data-do="sec" aria-label="Close">/);
  assert.match(JS, /for \(const o of document\.querySelectorAll\('section\.sec\[data-sec\]\.open'\)\) shutSec\(o\);/, 'one sheet at a time');
  // 11 December 2026: focus that leaves an open sheet shuts it, so Tab never goes on under the sheet's dimmed page.
  assert.match(JS, /document\.addEventListener\('focusin', e => \{\s*const sec = document\.querySelector\('section\.sec\[data-sec\]\.open'\), t = e\.target; if \(!sec \|\| !t \|\| t === sec\) return;\s*const own = sec\.querySelector\('\.sec-h'\);\s*if \(t === own \? t\.matches\(':focus-visible'\) : !sec\.contains\(t\)\) shutSec\(sec\);/);
  assert.match(CSS, /\.place section\.sec\[data-sec\]\.open > \.sec-body \{ position: fixed;/);
  assert.match(CSS, /html:has\(section\.sec\[data-sec\]\.open\) \{ overflow: hidden; \}/, 'the page behind a sheet does not scroll');
  assert.match(CSS, /@media print \{ \.sheet-top \{ display: none; \} \}/);
  assert.match(JS, /<button type="button" class="sec-h" data-do="sec" aria-expanded="\$\{on\}">\$\{t\}<\/button><\/h2>\$\{said \? `<p class="sec-said">\$\{said\}<\/p>` : ''\}/, 'the heading stays a heading and holds the button');
  for (const k of ['behind', 'upstream', 'record', 'swimmers', 'nearby', 'place']) assert.match(JS, new RegExp(`foldSec\\([^\\n]*'${k}'`), `${k} folds`);
  // What each figure was tested on closes the record's sheet; what the research found is a row of its own (22 December 2026).
  assert.match(JS, /s\.unlisted \? testedHtml\(s, day\) : foldSec\(recordHtml\(s, testedHtml\(s, day\)\), 'record',/);
  assert.match(JS, /labHas\(s\) \? foldSec\(labHtml\(s\), 'lab', labSaid\(s\)\) : ''/);
  // The answer, the conditions and "Your swims" are never folded.
  assert.doesNotMatch(JS, /foldSec\((answerHtml|condsHtml|logHtml)/);
  // Shut, Upstream still says how many overflows are discharging, in the lede's colour, and never reads as none while reading.
  assert.match(JS, /<span class="fig\$\{L\.spilling \|\| L\.spillingOld \? ' lv-veryhigh' : ''\}">\$\{L\.spilling \? `\$\{L\.spilling\} discharging now`\s*: L\.spillingOld \? `\$\{L\.spillingOld\} discharging at an old reading` : !L\.quiet \? 'No current readings'\s*: L\.unknown \? 'None known to be discharging now' : 'None discharging now'\}<\/span>/);
  assert.match(JS, /if \(got === undefined\) return 'Reading the overflows upstream…';/);
  assert.match(JS, /return 'The overflows upstream could not be read just now\.';/);
  // A point with no forecast has little but the list of places elsewhere, so there it is open.
  // Elsewhere has no tile (8 December 2026): the answer's buttons open it as a sheet.
  assert.match(JS, /const sec = h => \(s\.unlisted && s\.error \? h : foldSec\(h\.replace\('<section class="nearby"', '<section class="nearby sheet-only"'\), 'nearby', said\)\);/);
  assert.match(CSS, /\.place section\.sec\[data-sec\]\.sheet-only:not\(\.open\) \{ display: none; \}/);
  // What goes to a section opens it first: the answer's "Compare places nearby" and any link to a part of the page.
  assert.match(JS, /function jump\(id\) \{ const el = document\.getElementById\(id\); if \(!el\) return; openSec\(el\);/);
  assert.match(JS, /e\.preventDefault\(\); if \(!el\) return; openSec\(el\);\n  el\.scrollIntoView\(\);/);
  // What is opened stays open when the page is drawn again, and the map upstream is drawn when its section opens.
  assert.match(JS, /const on = secOpen\.has\(k\);/);
  assert.match(JS, /if \(sec\.dataset\.sec === 'upstream' && upView === 'map'\) mountPlaceMap\(\);/);
  assert.match(CSS, /@media screen \{ \.place section\.sec\[data-sec\]:not\(\.open\) > :not\(h2\):not\(\.sec-said\) \{ display: none; \} \}/, 'printed, every section is whole');
  assert.match(CSS, /@media screen \{ \.place section\.upstream\.sec\[data-sec\]:not\(\.open\) \+ #plume-host, \.place section\.upstream\.sec\[data-sec\]:not\(\.open\) \+ #plume-slot \{ display: none; \}/);
  assert.match(CSS, /\.sec-h \{[^}]*min-height: 52px;/);
});


// 5 December 2026, seen in the iPhone simulator's Safari: the keyboard opened, the page did not stay moved, and the one
// result for "ilkley" was behind the keyboard. The home page steps aside while it is searched on a phone.
test('searched on a phone, the home page gives its room to the field and the results', () => {
  assert.match(JS, /if \(e\.target\.id === 'q' && main\) \{ if \(!main\.classList\.contains\('searching'\)\) countAction\('search'\); main\.classList\.add\('searching'\); \}/);
  assert.match(JS, /fieldToTop\(e\.target\); setTimeout\(\(\) => \{ if \(document\.activeElement === e\.target\) fieldToTop\(e\.target\); \}, 400\);/, 'moved again once the keyboard has settled');
  assert.match(JS, /if \(main && q && !q\.value && document\.activeElement !== q\) \{ main\.classList\.remove\('searching'\); if \(homeKept\) draw\(\); \}/, 'left empty, the opening comes back');
  assert.match(JS, /if \(main\) main\.classList\.toggle\('has-q', !!v\);/);
  const at = CSS.indexOf('.home.searching .opening > h1'), phone = CSS.lastIndexOf('@media (max-width: 619px) {', at);
  assert.ok(at > 0 && phone > 0 && !CSS.slice(phone, at).includes('}\n}'), 'only below 620 px');
  assert.match(CSS, /\.home\.searching \.opening > h1, \.home\.searching \.opening > \.lede \{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset\(50%\); white-space: nowrap; \}/, 'kept for a screen reader, not removed');
  assert.match(CSS, /\.home\.searching\.has-q \.near \{ display: none; \}/);
});

// 5 December 2026, measured on all 141 places with the stale notice taken out. In iPhone Safari with its bars showing
// (402 x 715, the site's bar taking 57 px) the whole action sentence was on the first screen at 59 places; with one
// reason before the action and the photo at 17% of the small viewport it is at 111. At 390 x 844: 123, now 140.
test('a phone\'s first screen of a place: the level, one reason, what to do', () => {
  assert.match(JS, /\$\{a\.modelled \? `<p class="why\$\{a\.why\.length \? ' after' : ''\}">/, 'how the level was made waits where there is a reason');
  // In the next look the first reason is nxWhy's: the same words, with why a low level sits beside an expected spill.
  assert.match(JS, /\$\{a\.why\.length \? `<p class="why">\$\{\(NEXT \? \[nxWhy\(s, day\), \.\.\.a\.why\.slice\(1\)\] : a\.why\)\.map\(esc\)\.join\(' '\)\}<\/p>` : ''\}/, 'the reason is never moved');
  assert.match(JS, /\$\{a\.clears \? `<p class="why\$\{a\.why\.length \|\| a\.modelled \? ' after' : ''\}">/);
  assert.match(JS, /<p class="apart after">/);
  const order = ['a.modelled ? `<p class="why', 'a.why.length ? `<p class="why">', 'a.clears ? `<p class="why', '<p class="apart after">', '<div class="act">'].map(s => JS.indexOf(s));
  assert.ok(order.every((v, i) => v > 0 && (!i || v > order[i - 1])), 'the page\'s own order, which a screen reader follows, is unchanged');
  const at = CSS.indexOf('.answer > .after, .answer > :is(.act, .act-plain) ~ * { order: 2; }'), phone = CSS.lastIndexOf('@media (max-width: 619px) {', at);
  assert.ok(at > 0 && phone > 0 && !CSS.slice(phone, at).includes('}\n}'), 'only below 620 px');
  assert.match(CSS.slice(phone, at), /\.answer \{ display: flex; flex-direction: column; \}/);
  assert.match(CSS, /\.hero img \{ width: 100%; height: 140px; object-fit: cover;/, '140 px where svh is not known');
  assert.match(CSS, /@supports \(height: 1svh\) \{ @media \(max-width: 619px\) \{ \.hero img \{ height: min\(140px, 17svh\); \} \} \}/, 'the small viewport, so the photo does not move as Safari\'s bars fold away');
});

// 5 December 2026, Windermere, Fellfoot at 1,440 px: the lower part was three columns, and the spill map's slot, empty at
// a lake, took the third, so Elsewhere fell under Behind the level as a 347 px column beside two empty ones, and the
// overflows upstream wrapped at about 250 px. Five conditions beside the photo left Lake level alone on a row.
test('a place on a wide screen: the opening\'s two columns all the way down, and no cell beside an empty one', () => {
  const inside = (rule, media) => { const at = CSS.indexOf(rule), open = CSS.lastIndexOf(media, at);
    return at > 0 && open > 0 && !CSS.slice(open, at).includes('}\n}'); };
  const wide = '@media (min-width: 960px) {';
  for (const rule of ['.more { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 6fr); gap: 0 40px; align-items: start;',
    '.more > .spill, .more > .nearby { grid-column: 1 / -1; }',
    '.nearby .rows, .nearby .outside-list { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 40px; border-bottom: 0; }',
    '.nearby .rows > li:nth-last-child(-n+2) { border-bottom: 1px solid var(--line); }',
    '.place { display: grid; grid-template-columns: var(--gutter) minmax(0, 5fr) 40px minmax(0, 6fr) var(--gutter);',
    '.place > .record:has(+ .theplace), .place > .yourswims:has(+ .swimmers) { grid-column: 2;',
    '.place > .record + .theplace, .place > .yourswims + .swimmers { grid-column: 4;',
    '.place > .record + .theplace .photos { grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); }',
    '.has-photo .conds > * { grid-column: span 6; }']) assert.ok(inside(rule, wide), `from 960 px only: ${rule}`);
  assert.doesNotMatch(CSS, /\.more \{ display: grid; grid-template-columns: repeat\(3/, 'not three columns, which an empty slot could hold');
  // The conditions from 620 px: four in a row; three, five or six in rows of three and two. A phone keeps its two.
  for (const rule of ['.conds { grid-template-columns: repeat(12, minmax(0, 1fr)); }', '.conds > * { grid-column: span 3; }',
    '.conds:has(> :last-child:nth-child(3)) > *, .conds:has(> :nth-child(5)) > :nth-child(-n+3), .conds:has(> :nth-child(6)) > * { grid-column: span 4; }',
    '.conds:has(> :last-child:nth-child(2)) > *, .conds:has(> :last-child:nth-child(5)) > :nth-child(n+4) { grid-column: span 6; }',
    '.conds > :only-child { grid-column: 1 / -1; }']) assert.ok(inside(rule, '@media (min-width: 620px) {'), `from 620 px only: ${rule}`);
  assert.match(CSS, /\.conds \{ margin-top: 16px; display: grid; grid-template-columns: repeat\(2, minmax\(0, 1fr\)\);/, 'a phone\'s two to a row');
  // Reading order is the page's order: each pair is left then right, and nothing in the markup moved.
  const order = ['foldSec(behindHtml(s, day)', 'foldSec(upstreamHtml(s, day)', '<div id="plume-slot"></div>', '${nearbyHtml(s, day)}', 'foldSec(riverHtml(s, day)',
    'foldSec(recordHtml(s', 'placeSec(s, placeFactsHtml(s))', '${logHtml(s)}', 'foldSec(swimmersHtml(s)'].map(s => JS.indexOf(s, JS.indexOf('function placeHtml()')));
  assert.ok(order.every((v, i) => v > 0 && (!i || v > order[i - 1])), 'the page\'s own order, which a screen reader and the Tab key follow');
});

test('the day control has as many columns as days, so four after midnight leave no empty fifth', () => {
  const rule = CSS.split('\n.daytabs ol {')[1].split('}')[0];
  assert.match(rule, /grid-auto-flow: column; grid-auto-columns: minmax\(0, 1fr\)/);
  assert.doesNotMatch(rule, /repeat\(5/);
});

test('the plan box hint fits a phone, and the score scale is capitalised as the answer card is', () => {
  assert.match(JS, /<input id="from" type="search" placeholder="Town, postcode, river or place"/);
  assert.match(JS, /\$\{capFirst\(n\)\}<\/span>`\)\.join\(''\)\}<\/span>`; \};/);
});

test('a place with no photo puts its conditions beside the answer on a wide screen, not under it in one column', () => {
  const wide = CSS.slice(CSS.indexOf('.place > * { flex: 0 0 100%; min-width: 0; }'));
  assert.match(wide, /\.place:not\(\.has-photo\) \.top \{ grid-template-columns: minmax\(0, 1fr\) minmax\(0, 480px\); grid-template-areas: "tools tools" "head head" "first conds";/);
});

// 11 December 2026: an area's places alone on their water each had a list of their own, one card to a row.
test('an area\'s single places share one list under "Other places"', () => {
  const src = JS.match(/function areaWaters\(ws\) \{[\s\S]*?\n\}/)[0];
  const areaWaters = new Function(`${src}; return areaWaters;`)();
  const w = (name, n) => ({ name, ordered: false, rows: Array.from({ length: n }, (_, i) => ({ id: `${name}${i}` })) });
  const out = areaWaters([w('Windermere', 3), w('Eden', 2), w('Elter Water', 1), w('Grasmere', 1), w('Loweswater', 1)]);
  assert.deepEqual(out.map(x => [x.name, x.rows.length]), [['Windermere', 3], ['Eden', 2], ['Other places', 3]]);
  assert.deepEqual(areaWaters([w('A', 1), w('B', 1)]).map(x => [x.name, x.rows.length]), [['', 2]], 'no groups: no heading');
  assert.equal(areaWaters([w('A', 2), w('B', 1)]).length, 2, 'one single stays as it was');
  assert.match(JS, /\$\{areaWaters\(P\.waters\(ps, day\)\)\.map\(w => `<div class="water\$\{w\.ordered \? ' ordered' : ''\}">\$\{w\.rows\.length > 1 && w\.name \? `<h3>/);
});

test('a place with no photo sits level with its row', () => {
  assert.match(CSS, /\.none \{ margin-top: 16px; \}/);
  assert.match(CSS, /\.thumb\.none \{ display: grid; place-items: center; margin-top: 0;/);
});

// 11 December 2026: under 960 px the tiles inside .more (Behind the level, Upstream, a river from the top down) touched,
// and from 620 to 959 px every place tile did; each now has the phone's 12 px.
test('a place\'s tiles keep a gap under 960 px', () => {
  assert.match(CSS, /@media \(max-width: 959px\) \{\s*\.place \.more > section\.sec\[data-sec\] ~ section\.sec\[data-sec\]:not\(\.sheet-only\),\s*\.place > section\.sec\[data-sec\]:not\(\.sheet-only\) \{ margin-top: 12px; \}\s*\}/);
});

// 11 December 2026: the home, Plan, area and Saved day picker's unselected days were muted on the track, 4.27:1.
test('the day picker\'s unselected days meet AA on the track', () => {
  const tok = n => CSS.match(new RegExp(`${n}: (#[0-9a-f]{6}|rgba\\([^)]*\\))`))[1];
  const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const [r, g, b, a] = tok('--track').match(/[\d.]+/g).map(Number), page = hex(tok('--bg'));
  const track = page.map((v, i) => [r, g, b][i] * a + v * (1 - a));
  assert.match(CSS, /\.home-body \.dt-name, \.home-body \.dt-dom \{ color: var\(--k-na\); \}/);
  assert.ok(ratio(hex(tok('--k-na')), track) >= 4.5, 'unselected day on the track');
  assert.ok(ratio(hex(tok('--muted')), track) < 4.5, 'muted was the failing shade');
});

// The live-status switch (docs/LIVE-FORECAST-2026-12.md): the build writes `live_status` only while DIPCAST_LIVE_STATUS
// is on. Off, a later day's live readings say the level comes from the rain and past spills, as before; on, that these
// readings count too where they are current, and for which companies' overflows when only some upstream are covered.
test('a later day says the live readings count only while the switch covers the companies upstream', () => {
  const s = spot(ALL, {upstream_summary: {overflows: 10, companies: ['Yorkshire Water', 'United Utilities']}});
  const cover = (d, iso = SAT) => M.ledger(s, iso, d, NOW).find(r => r.key === 'cover').lines.join(' ');
  const off = cover(data([s]));
  assert.match(off, /Saturday's level comes from the rain forecast and each overflow's past spills\.$/);
  const withSwitch = cos => { const d = data([s]); d.live_status = {model: 'live-status-v1', companies: cos}; return d; };
  assert.equal(cover(withSwitch(['Northumbrian Water', 'Wessex Water'])), off, 'no company upstream is covered: as before');
  const all = cover(withSwitch(['Yorkshire Water', 'United Utilities', 'Thames Water']));
  assert.match(all, /each overflow's past spills and, where an overflow's readings have been current all week, these readings too\. A spill running now can raise Saturday as well as today\.$/);
  const some = cover(withSwitch(['Yorkshire Water']));
  assert.match(some, /and, for Yorkshire Water's overflows whose readings have been current all week, these readings too\./);
  assert.doesNotMatch(cover(withSwitch(['Yorkshire Water']), DAYS[0]), /these readings too/, "today's readings are today's: no line about later days");
  assert.doesNotMatch(all + some, /\bsafe\b|\bclean\b|—/);
});

test("a place's Upstream list says not discharging only on a current feed time, and its counts follow", t => {
  // Cross-PR review, 20 Dec 2026: markOf and statusSaid read a missing or bad feed time as current. The list now
  // uses the map's rule (model.js mapMark, statusNow): a full time with its zone, not after now, at most 6 h old.
  const N = Date.parse('2026-12-20T15:40:00Z'), H6 = 6 * 3600e3;
  t.mock.timers.enable({ apis: ['Date'], now: N });   // a day is given its year once the year has turned, so the clock is held in the test's own
  const s = { id: 'here', name: 'Here', river: 'River Test', days: [] };
  const row = (id, f, extra = {}) => ({ site_id: id, site_name: `${id}/CSO`, company: 'Yorkshire Water', distance_km: 1, status: 0, data_state: 'live',
    feed_updated_at: f, latest_event_end: '2026-12-19T10:00:00Z', ...extra });
  const rows = [
    row('NOW', new Date(N).toISOString()), row('EXACT6', new Date(N - H6).toISOString()),
    row('MISSING', undefined), row('NULL', null), row('GARBAGE', 'soon'), row('NOZONE', '2026-12-20T15:00'), row('NUMBER', N - 60e3),
    row('FUTURE', new Date(N + 60e3).toISOString()), row('OLD', new Date(N - H6 - 60e3).toISOString()),
    row('RUNNING', new Date(N).toISOString(), { status: 1 }), row('RUNNINGOLD', '2026-12-20T01:00:00Z', { status: 1 }),
    row('FEEDDOWN', null, { status: -3, last_status: 1, latest_event_end: '2026-12-18T15:20:00Z' }),
    row('ENDFUTURE', new Date(N).toISOString(), { latest_event_end: '2099-01-01T00:00:00Z' }),
  ];
  const L = M.riverLine(s, rows, null, [s], N), by = id => L.items.find(i => i.id === id);
  const got = Object.fromEntries(L.items.map(i => [i.id, [i.mark, i.status, i.ended]]));
  assert.deepEqual(got.NOW, ['quiet', 'not discharging', '19 Dec']);
  assert.deepEqual(got.EXACT6, ['quiet', 'not discharging', '19 Dec'], 'exactly six hours is current');
  for (const id of ['MISSING', 'NULL', 'GARBAGE', 'NOZONE', 'NUMBER'])
    assert.deepEqual(got[id], ['unknown', 'no current reading: the feed gives no update time that can be checked', '19 Dec'], id);
  assert.deepEqual(got.FUTURE, ['unknown', "no current reading: the feed's update time is later than this device's clock", '19 Dec']);
  assert.deepEqual(got.OLD, ['unknown', 'not discharging at 09:39 GMT on 20 Dec, over six hours ago, so not current', '19 Dec'], 'six hours and a minute');
  assert.equal(by('RUNNING').mark, 'spilling');
  assert.deepEqual(got.RUNNINGOLD, ['spilling', 'discharging at the reading of 01:00 GMT on 20 Dec, over six hours ago, so it may have stopped', '']);
  assert.deepEqual(got.FEEDDOWN, ['spilling', 'discharging when the feed last answered', ''], 'no end beside a spill still given as running');
  assert.equal(by('ENDFUTURE').ended, '', 'no end after now');
  // The counts under the heading are the marks': none of the unreadable or old ones is "not discharging".
  // A filled ring whose reading is old (RUNNINGOLD, and FEEDDOWN whose feed stopped answering) is not "discharging now".
  assert.deepEqual([L.spilling, L.spillingOld, L.quiet, L.unknown], [1, 2, 3, 7]);
  // On the live build of 20 Dec 2026 every live "not discharging" row carried a full zoned time (1,992 in
  // data/upstream, 612 in data/spot contributors), so a current one is unchanged.
  const today = M.riverLine(s, [row('LIVE', '2026-12-20T15:31:00+00:00')], null, [s], N);
  assert.deepEqual([today.quiet, today.items[0].status], [1, 'not discharging']);
  // The place page draws them as these marks and words (app.js), so it uses no other rule.
  assert.match(read('app.js'), /`\$\{L\.quiet\} not discharging at the last poll`/);
  assert.match(read('app.js'), /L\.spillingOld \? `<b class="lv-veryhigh">\$\{L\.spillingOld\} discharging at a reading over six hours old<\/b>, so may have stopped`/);
  assert.match(read('app.js'), /const allNow = !L\.unknown && !L\.spillingOld && L\.quiet > 0;/, '"none discharging now" only where every overflow is current');
  assert.match(read('app.js'), /: allNow \? 'none discharging now' : 'none known to be discharging now'/);
  assert.match(read('app.js'), /\$\{esc\(capFirst\(it\.status\)\)\}\$\{it\.ended \? `\. Last spill ended \$\{esc\(it\.ended\)\}` : ''\}/);
});

test("a company's quiet feed counts as reporting only on a current time, and the Overflows upstream fact follows", () => {
  // Cross-PR review of #1087: ageSpot aged a feed only on a readable time over six hours old, so a missing, unreadable,
  // zoneless or future time read as full coverage ("None spilling", "5 of 5 monitors reporting").
  const N = Date.parse('2026-12-20T18:00:00Z'), H6 = 6 * 3600e3, data = { build: { live_feeds: { polled_at: '2026-12-20T17:55:00Z' } } };
  const spot = v => ({ upstream_summary: { overflows: 5 }, days: [{ date: '2026-12-20' }],
    now: { monitored_upstream: 5, stale_upstream: 0, discharging_upstream: 0, quiet_by_feed: [{ company: 'Yorkshire Water', overflows: 5,
      ...(v === undefined ? {} : { updated_at: v }) }] } });
  const cases = [['missing', undefined, false], ['null', null, false], ['garbage', 'xx', false], ['no zone', '2026-12-20T17:00:00', false],
    ['a number', N - 60e3, false], ['future +1 min', '2026-12-20T18:01:00Z', false], ['exactly 6 h', new Date(N - H6).toISOString(), true],
    ['6 h + 1 min', new Date(N - H6 - 60e3).toISOString(), false], ['now, with an offset', '2026-12-20T17:30:00+00:00', true]];
  for (const [name, v, current] of cases) {
    const s = M.ageSpot(spot(v), N), f = M.overflowFact(s, data, N);
    assert.deepEqual([s.now.monitored_upstream, s.now.stale_upstream], current ? [5, 0] : [0, 5], name);
    if (current) { assert.equal(f.v, 'None spilling', name); assert.match(f.note, /^5 of 5 monitors reporting\./, name); assert.match(f.at, /^Feeds updated /, name); }
    else { assert.equal(f.v, 'Live status unavailable', name); assert.equal(f.note, '0 of 5 monitors reporting.', name); assert.equal(f.at, '', name); }
    assert.equal(M.ageSpot(s, N).now.stale_upstream, current ? 0 : 5, `${name}: a second pass adds nothing`);
  }
  // "Feeds updated" gives only current times: never one after now, never an aged one.
  const two = spot('2026-12-20T17:30:00Z'); two.now.quiet_by_feed.push({ company: 'Thames Water', overflows: 0, updated_at: '2026-12-20T18:30:00Z' });
  assert.deepEqual(M.feedTimes(two, N), [Date.parse('2026-12-20T17:30:00Z')]);
});

test('where swimming is advised against, the five days have no level\'s colour on any page', () => {
  assert.equal(JS.match(/\$\{isAdvised\(s\) \? ' is-apart' : ''\}/g).length, 3, 'the marks, the cells and the place page');
  const css = fs.readFileSync(path.join(SITE, 'preview/waterline.css'), 'utf8');
  assert.match(css, /\.is-apart :is\(\.wl-m, \.wl-lv, \.nx-cell\) \{ --c: var\(--unknown\)/);
});

test('a phone held sideways: the gutter clears the camera cut-out at every width, and so do the map\'s controls', () => {
  const css = f => fs.readFileSync(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview', f), 'utf8');
  const all = ['preview.css', 'next.css', 'waterline.css'].map(css).join('\n'), set = all.match(/--gutter:\s*[^;]+/g);
  assert.ok(set.length >= 6);
  for (const g of set) assert.match(g, /^--gutter: max\(\d+px, env\(safe-area-inset-left\), env\(safe-area-inset-right\)\)$/);
  assert.match(all, /\.nx-float, html\.nx \.nx-msheet[^{]*\{ margin-left: env\(safe-area-inset-left\); margin-right: env\(safe-area-inset-right\); \}/);
});

test('a free swimming place with no official test says so in every list, and is never counted as a bathing water', () => {
  const venue = ['A Quarry', 'venue-a', 'England', 51, -1, 'venue', 0], place = ['A Tidal Pool', 'swim-a', 'England', 51.01, -1, 'place', 0], beach = ['A Bay', 'b', 'England', 51.02, -1, 'sea', 0];
  const near = rows => M.watersNear(rows, {lat: 51, lon: -1});
  assert.deepEqual(near([venue, place, beach]).map(w => w.where), ['Paid venue, England', 'Not checked, England', 'England']);
  assert.equal(M.hasVenue(near([beach])), false); assert.equal(M.hasVenue(near([place, beach])), true);
  assert.equal(M.extraWord(near([venue, beach])), 'venues'); assert.equal(M.extraWord(near([venue, place])), 'other places');
  assert.match(M.extraPage(near([venue])), /^A paid venue's page/); assert.match(M.extraPage(near([place])), /^The other pages/);
  assert.deepEqual([venue, place, beach].filter(M.isExtra).length, 2);
  assert.match(JS, /w\[5\] === 'place' \? 'Swimming place'/); assert.doesNotMatch(JS, /w\[5\] === 'venue' \? ' · not forecast/);
});
