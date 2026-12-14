// The Environment Agency's River Thames stream warnings at a Thames spot (thames_stream.py; experience.js, thamesStream and
// thamesStreamLine; docs/THAMES-STREAM-WARNINGS-2026-11.md): the Agency's words for the spot's reach, with its time,
// beside the river state on the classic page and the redesign, never part of the level. A failed, missing or stale
// reading says it is unavailable, never "no warning". The fields are build_site.attach_thames_stream's
// (tests/test_thames_stream.py checks those).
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
const UPDATED = '2026-11-29T10:32:50+00:00', BUILT = '2026-11-29T22:45:00+00:00', NOW = Date.parse(BUILT);
const PAGE = 'https://www.gov.uk/guidance/river-thames-current-river-conditions';
const reach = (name, status = 'No stream warnings') => ({reach: name, status, warning: status === null ? null : !/^no stream warnings$/i.test(status)});
const board = (reaches, extra = {}) => ({reaches, lock: null, state: 'ok', updated_at: UPDATED, fetched_at: BUILT, ...extra});
const BUSCOT = 'Buscot Lock to Grafton Lock';
const line = (t, now = NOW, html = false) => X.thamesStreamLine({thames_stream: t}, now, html);

test('no warning: the Agency\'s own words, its time, apart from the level, with its page', () => {
  assert.equal(line(board([reach(BUSCOT)])),
    `Thames stream warnings (Environment Agency), ${BUSCOT}: “No stream warnings”. Updated Sun 29 Nov, 10:32. Not part of the pollution level. `
    + `Every reach is on the Environment Agency's River Thames conditions (${PAGE}).`);
  assert.equal(line(board([reach(BUSCOT)]), NOW, true),
    `Thames stream warnings (Environment Agency), ${BUSCOT}: “No stream warnings”. Updated Sun 29 Nov, 10:32. Not part of the pollution level. `
    + `Every reach is on <a href="${PAGE}">the Environment Agency's River Thames conditions</a>.`);
  assert.equal(X.thamesStream({thames_stream: board([reach(BUSCOT)])}, NOW).state, 'none');
});

test('a warning: the Agency\'s words, said as a separate hazard', () => {
  const t = board([reach(BUSCOT, 'Yellow caution: stream increasing')]);
  assert.equal(X.thamesStream({thames_stream: t}, NOW).state, 'warning');
  assert.equal(line(t), `Thames stream warning (Environment Agency), ${BUSCOT}: “Yellow caution: stream increasing”. Updated Sun 29 Nov, 10:32. `
    + `A separate hazard, not part of the pollution level. Every reach is on the Environment Agency's River Thames conditions (${PAGE}).`);
  // Words the code has never seen are a warning too, as the Agency wrote them: only "No stream warnings" is none.
  assert.equal(X.thamesStream({thames_stream: board([reach(BUSCOT, 'Red caution: strong stream')])}, NOW).state, 'warning');
  assert.equal(X.thamesStream({thames_stream: board([{reach: BUSCOT, status: 'Stream decreasing', warning: false}])}, NOW).state, 'warning');
});

test('beside a lock: both reaches, each with its words', () => {
  const t = board([reach('Hambleden Lock to Hurley Lock'), reach('Hurley Lock to Temple Lock', 'Yellow caution: stream decreasing')], {lock: 'Hurley Lock'});
  assert.equal(line(t), 'Thames stream warning (Environment Agency), either side of Hurley Lock: Hambleden Lock to Hurley Lock, “No stream warnings”; '
    + 'Hurley Lock to Temple Lock, “Yellow caution: stream decreasing”. Updated Sun 29 Nov, 10:32. A separate hazard, not part of the pollution level. '
    + `Every reach is on the Environment Agency's River Thames conditions (${PAGE}).`);
});

test('a failed, stale or missing reading is unavailable, never no warning', () => {
  const tail = ` This does not mean there is no warning: check the Environment Agency's River Thames conditions (${PAGE}) or the boards at the lock.`;
  const failed = board([reach(BUSCOT, null)], {state: 'failed', updated_at: null});
  assert.equal(line(failed), `Thames stream warnings (Environment Agency), ${BUSCOT}: reading unavailable. The Agency's page could not be read for this forecast.` + tail);
  assert.equal(X.thamesStream({thames_stream: failed}, NOW).state, 'unavailable');
  // Stale when built (the build's own rule) or by the time it is read: over 30 hours after the Agency's time.
  const stale = `Thames stream warnings (Environment Agency), ${BUSCOT}: reading unavailable. The last update, Sun 29 Nov, 10:32, is too old to use.` + tail;
  assert.equal(line(board([reach(BUSCOT)], {state: 'stale'})), stale);
  const at = Date.parse(UPDATED);
  assert.equal(X.thamesStream({thames_stream: board([reach(BUSCOT)])}, at + 29.9 * 36e5).state, 'none');
  assert.equal(line(board([reach(BUSCOT)]), at + 30.1 * 36e5), stale);
  assert.equal(line(board([reach(BUSCOT, 'Yellow caution: stream increasing')]), at + 31 * 36e5), stale, 'an old warning is not repeated as current');
  // A reach the page did not list, and a time that is not one.
  assert.equal(line(board([reach(BUSCOT, null)])), `Thames stream warnings (Environment Agency), ${BUSCOT}: reading unavailable. The Agency's page did not list this reach in this update.` + tail);
  assert.match(line(board([reach(BUSCOT)], {updated_at: 'yesterday'})), /reading unavailable\. The Agency's page could not be read/);
  // A spot with no reach, or no field, says nothing.
  assert.equal(X.thamesStreamLine({}, NOW), ''); assert.equal(line(board([])), ''); assert.equal(X.thamesStream({thames_stream: null}, NOW), null);
});

test('the Agency\'s words are escaped in the page', () => {
  const html = line(board([reach('Buscot <b>Lock</b> to Grafton Lock', 'Caution: "strong" & <i>rising</i>')]), NOW, true);
  assert.ok(html.includes('Buscot &lt;b&gt;Lock&lt;/b&gt; to Grafton Lock') && html.includes('“Caution: &quot;strong&quot; &amp; &lt;i&gt;rising&lt;/i&gt;”'), html);
  assert.ok(!/<b>|<i>/.test(html));
});

test('no em dash and no colour in the words', () => {
  const src = fs.readFileSync(path.join(SITE, 'experience.js'), 'utf8');
  const part = src.slice(src.indexOf('// The Environment Agency\'s River Thames stream warnings'), src.indexOf('// A list kept in localStorage'));
  assert.ok(part.length > 500);
  assert.doesNotMatch(part, /\u2014|lv-|level-colour|colourFor|class="(?:low|moderate|high)/);
});

// ------------------------------------------------------------------------------------------------ the classic page
const DAYS = ['2026-11-29', '2026-11-30', '2026-12-01', '2026-12-02', '2026-12-03'];
const thames = (extra = {}) => ({id: 'thames-henley', name: 'River Thames, Henley-on-Thames', kind: 'river', river: 'River Thames', source: 'curated',
  lat: 51.5383, lon: -0.9005, upstream_summary: {overflows: 12}, location: {mode: 'river'}, now: {label: 'low', discharging_upstream: 0, monitored_upstream: 12},
  contributors: [], assumptions: {max_upstream_km: 60, recent_spill_hours: 48}, flood_alerts: [], flow_state: null,
  river_state: {station: 'Henley', river: 'River Thames', level_m: 1.2, typical_low_m: 0.8, typical_high_m: 1.9, label: 'normal',
    observed_at: '2026-11-29T22:15:00Z', age_hours: 0.5, stale: false, same_river: true, distance_km: 0.4},
  weather: {days: DAYS.map(date => ({date, tmax: 8, sunrise: '07:40', sunset: '16:00'}))},
  days: DAYS.map((date, i) => ({date, risk: [0.03, 0.2, 0.5, 0.03, 0.03][i], label: ['low', 'moderate', 'high', 'low', 'low'][i], rain_48h_mm: 3})), ...extra});
const HENLEY = 'Marsh Lock to Hambleden Lock';

function classic(spot, now = NOW, roots = ['conditionsSummary']) {
  const store = {getItem: () => null, setItem() {}, removeItem() {}}, root = 'https://example.org/swim/';
  const ctx = vm.createContext({console, URL, URLSearchParams, Intl, history: {state: null}, location: new URL(root),
    navigator: {onLine: true}, localStorage: store, sessionStorage: store, addEventListener() {}, setTimeout, clearTimeout,
    ROOT: new URL(root), SITE_ROOT: new URL(root), map: null, TOUCH: false, STILL: false});
  ctx.window = ctx;
  vm.runInContext(`Date.now = () => ${now};`, ctx);
  for (const f of ['eatoday.js', 'experience.js', 'levels.js', 'lists.js']) vm.runInContext(fs.readFileSync(path.join(SITE, f), 'utf8'), ctx);
  vm.runInContext(prerender.reached(fs.readFileSync(path.join(SITE, 'index.html'), 'utf8'), roots, ['ROOT', 'SITE_ROOT', 'map', 'TOUCH', 'STILL']), ctx);
  vm.runInContext('setToday("2026-11-29");', ctx);
  ctx.S = spot; ctx.DATA_IN = {generated_at: BUILT, spots: [spot]};
  vm.runInContext('DATA = DATA_IN;', ctx);
  return ctx;
}
const conditions = (spot, now) => vm.runInContext('conditionsSummary(S)', classic(spot, now));
const top = spot => prerender.prerender({generated_at: BUILT, spots: [spot]}, 'https://example.org/swim/')[spot.id];

test('classic page: the reading sits under the River level cell in every state, and the cell is otherwise unchanged', () => {
  const plain = conditions(thames());
  for (const t of [board([reach(HENLEY)]), board([reach(HENLEY, 'Yellow caution: stream increasing')]), board([reach(HENLEY, null)], {state: 'failed', updated_at: null})]) {
    const html = conditions(thames({thames_stream: t}));
    const said = X.thamesStreamLine({thames_stream: t}, NOW, true);
    assert.ok(html.includes(`<p class="csub thames">${said}</p>`), html);
    assert.equal(html.replace(`<p class="csub thames">${said}</p>`, ''), plain);
  }
  // A spot with no gauge keeps its "No gauge here" cell and still says the reading.
  const ungauged = conditions(thames({river_state: null, thames_stream: board([reach(HENLEY)])}));
  assert.match(ungauged, /No gauge here<\/p><p class="csub thames">Thames stream warnings \(Environment Agency\), Marsh Lock to Hambleden Lock: “No stream warnings”/);
});

test('classic page: a warning joins the answer\'s hazard line in ink; no warning, or none read, adds nothing to the answer', () => {
  const plain = top(thames());
  const none = top(thames({thames_stream: board([reach(HENLEY)])}));
  const failed = top(thames({thames_stream: board([reach(HENLEY, null)], {state: 'failed', updated_at: null})}));
  assert.equal(none, plain); assert.equal(failed, plain);
  const warn = top(thames({thames_stream: board([reach(HENLEY, 'Red caution: strong stream')])}));
  const want = '<p class="flow"><b>Thames stream warning</b> (Environment Agency), Marsh Lock to Hambleden Lock: “Red caution: strong stream”. Updated Sun 29 Nov, 10:32. '
    + `Every reach is on <a href="${PAGE}">the Environment Agency's River Thames conditions</a>. A separate hazard, not part of the pollution level.</p>`;
  assert.ok(warn.includes(want), warn);
  assert.equal(warn.replace(want, ''), plain, 'the level, the days and every other word are the same');
  assert.doesNotMatch(want, /lv-|class="big/);
});

test('the level and the five days are byte-identical with and without the reading', () => {
  const L = require('../src/dipcast/site/levels.js');
  for (const t of [board([reach(HENLEY)]), board([reach(HENLEY, 'Red caution: strong stream')]), board([reach(HENLEY, null)], {state: 'failed', updated_at: null}), board([reach(HENLEY)], {state: 'stale'})]) {
    const a = thames(), b = thames({thames_stream: t});
    assert.deepEqual(DAYS.map(d => [L.dayLevel(b, d), L.dayHeadline(b, d)]), DAYS.map(d => [L.dayLevel(a, d), L.dayHeadline(a, d)]));
    assert.equal(L.level(b), L.level(a));
  }
});

// ------------------------------------------------------------------------------------------------ the redesign
function preview(spot) {
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-thames-'));
  try {
    fs.mkdirSync(path.join(site, 'data', 'upstream'), {recursive: true}); fs.mkdirSync(path.join(site, 'data', 'spot')); fs.mkdirSync(path.join(site, 'preview'));
    fs.writeFileSync(path.join(site, 'data', 'spots-lite.json'), JSON.stringify({generated_at: BUILT, build: {live_feeds: {polled_at: '2026-11-29 22:40:00+00:00'}}, spots: [{...spot, detail_file: `spot/${spot.id}.json`}]}));
    fs.writeFileSync(path.join(site, 'data', 'spot', `${spot.id}.json`), JSON.stringify({id: spot.id, contributors: []}));
    fs.writeFileSync(path.join(site, 'data', 'upstream', `${spot.id}.json`), JSON.stringify({id: spot.id, overflows: []}));
    fs.writeFileSync(path.join(site, 'preview', 'hero-photos.json'), '{}');
    return prerenderPreview(site, '').spots[spot.id];
  } finally { fs.rmSync(site, {recursive: true, force: true}); }
}

test('redesign: a row beside the river level in The place, in every state; the rest of the page unchanged', () => {
  const plain = preview(thames());
  assert.match(plain, /<dt>River level<\/dt>/);
  for (const [t, label] of [[board([reach(HENLEY)]), 'Stream warnings'], [board([reach(HENLEY, 'Yellow caution: stream increasing')]), 'Stream warning'],
    [board([reach(HENLEY, null)], {state: 'failed', updated_at: null}), 'Stream warnings']]) {
    const page = preview(thames({thames_stream: t}));
    const row = `<div><dt>${label}</dt><dd>${X.thamesStreamLine({thames_stream: t}, NOW, true)}</dd></div>`;
    assert.ok(page.includes(row), page.slice(page.indexOf('<dl class="facts">'), page.indexOf('</dl>', page.indexOf('<dl class="facts">'))));
    assert.ok(page.indexOf(row) > page.indexOf('<dt>River level</dt>'), 'after the river level');
    // A warning in force also joins the answer's hazard line, as on the classic page (1 Dec 2026, "Three rules the
    // redesign dropped"); no warning, or none read, adds nothing to the answer.
    const flow = `<p class="flow">${X.thamesStreamLine({thames_stream: t}, NOW, true, {bold: true, tail: false})} A separate hazard, not part of the pollution level.</p>`;
    // The place's tile leads with who can swim (9 December 2026, "Every tile leads with a figure"), so the row is in its
    // sheet and, in force, in the answer; the tile's face is the same in every state.
    const face = h => h.replace(/(data-sec="place"[^>]*>[\s\S]*?<p class="sec-said">)[\s\S]*?<\/p>/, '$1</p>');
    assert.match(page, /data-sec="place"[^>]*>[\s\S]*?<p class="sec-said">[\s\S]*?Not checked here[\s\S]*?<\/p>/);
    if (label === 'Stream warning') { assert.ok(page.includes(flow), 'a warning in force is in the answer'); assert.equal(face(page.replace(row, '').replace(flow, '')), face(plain)); }
    else { assert.ok(!page.includes('<p class="flow">')); assert.equal(face(page.replace(row, '')), face(plain), 'the answer, the level and every other word are the same'); }
  }
});
