// Your places first: the home page's morning briefing (docs/DESIGN.md, "Your places first: a morning briefing",
// 15 December 2026). Each reading carries its own time, apart from SwimSignal's update time; what is missing or untested
// in winter is said in view; and "since" compares only with a note this browser kept on an earlier day.
//   node --test tests/site_morning_brief.test.cjs
process.env.TZ = 'Europe/London';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
Object.assign(globalThis, require(path.join(SITE, 'levels.js')), require(path.join(SITE, 'eatoday.js')));
const M = require(path.join(SITE, 'preview/model.js'));
const JS = fs.readFileSync(path.join(SITE, 'preview/app.js'), 'utf8');

const GEN = '2026-12-15T07:30:00+00:00', NOW = Date.parse('2026-12-15T08:00:00Z');
const DAYS = ['2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19'];
const RISK = { low: 0.05, moderate: 0.2, high: 0.5, 'very high': 0.8 };
const river = (labels, extra = {}) => ({ id: 'a', name: 'River Aire, Somewhere', kind: 'river', river: 'River Aire', area: 'Yorkshire', lat: 53.9, lon: -1.8,
  upstream_summary: { overflows: 6 }, location: { mode: 'river' }, assumptions: { max_upstream_km: 60, rain_issued_at: '2026-12-15T06:24:00+00:00' },
  now: { label: 'low', risk: 0.02, discharging_upstream: 0, recent_upstream: 2, monitored_upstream: 6,
    quiet_by_feed: [{ company: 'Yorkshire Water', overflows: 6, updated_at: '2026-12-15T07:17:00+00:00', weight: 1 }] },
  river_state: { station: 'Ilkley', label: 'normal', level_m: 0.42, rise_6h_m: 0.11, observed_at: '2026-12-15T07:15:00Z', stale: false, same_river: true },
  water_temp_est: { temp_c: 6, date: DAYS[0], route: 'river_off_season' },
  days: labels.map((l, i) => ({ date: DAYS[i], label: l, risk: RISK[l], rain_48h_mm: 12, expected_spilling_overflows: 0.3, in_validated_season: false, p_ecoli_gt900: 0.4 })),
  ...extra });
const data = spots => M.prepare({ generated_at: GEN, build: { live_feeds: { polled_at: '2026-12-15 07:20:00+00:00' } }, spots }, NOW);

test('each reading has its own time, apart from the update time, and the next three days are named', () => {
  const s = river(['moderate', 'low', 'low', 'low', 'low']), d = data([s]), b = M.briefing(s, d, NOW);
  assert.equal(b.head, 'Moderate risk from sewage spills');
  assert.deepEqual(b.days.map(x => `${x.name} ${x.short}`), ['Today Moderate', 'Tomorrow Low', 'Thursday Low']);
  const f = Object.fromEntries(b.facts.map(x => [x.k, x]));
  assert.equal(f['Overflows upstream'].v, 'None spilling');
  assert.match(f['Overflows upstream'].note, /6 of 6 monitors reporting\. 2 spills upstream ended in the last 48 hours\./);
  assert.equal(f['Overflows upstream'].at, 'Feeds updated 07:17');
  assert.equal(f['River level'].v, 'Usual level, rising');
  assert.equal(f['River level'].at, 'Reading 07:15');
  assert.equal(f.Water.v, 'About 6 °C');
  assert.equal(f.Water.at, 'Estimate, not a reading');
  assert.equal(f.Rain.at, 'Rain forecast issued 06:24');
  assert.match(JS, /SwimSignal updated \$\{esc\(issued\.text\.replace\(\/\^Issued \/, ''\)\)\}/, 'the update time is said once, over the cards');
});

test('winter: the E. coli estimate is said to be untested and not part of the level; no figure is given', () => {
  const s = river(['low', 'low', 'low', 'low', 'low']), b = M.briefing(s, data([s]), NOW);
  assert.deepEqual(b.limits, ['No E. coli estimate in December: it is tested only for May to September, when the Environment Agency takes samples, so it does not set this level.']);
  assert.ok(!JSON.stringify(b).includes('40%') && !/%/.test(JSON.stringify(b)), 'no percentage anywhere on the card');
});

test('a place with no daily forecast, or none in this update, says so in view and is never low', () => {
  const plain = river([], { id: 'p', upstream_summary: { overflows: 0 }, days: [] }), b = M.briefing(plain, data([plain]), NOW);
  assert.equal(b.head, 'No monitored overflow found upstream');
  assert.equal(b.days.length, 0);
  assert.match(b.limits[0], /^No daily sewage spill forecast here: no monitored overflow was found upstream\. Other risks still apply\.$/);
  const none = river(['low'], { id: 'n', error: 'forecast failed: rain feed' }), c = M.briefing(none, data([none]), NOW);
  assert.ok(c.limits.includes('Forecast unavailable here in this update.'));
});

test('no live status: said as unavailable, with no feed time', () => {
  const s = river(['low', 'low', 'low', 'low', 'low']); s.now.monitored_upstream = 0; s.now.quiet_by_feed = [];
  const f = M.briefing(s, data([s]), NOW).facts.find(x => x.k === 'Overflows upstream');
  assert.equal(f.v, 'Live status unavailable'); assert.equal(f.at, ''); assert.match(f.note, /^0 of 6 monitors reporting\./);
});

test('partial coverage: never "None spilling"; the headline names the reporting monitors and the count follows', () => {
  const s = river(['low', 'low', 'low', 'low', 'low']); s.now.monitored_upstream = 4;
  const f = M.briefing(s, data([s]), NOW).facts.find(x => x.k === 'Overflows upstream');
  assert.equal(f.v, 'No spills indicated by reporting monitors');
  assert.match(f.note, /^4 of 6 monitors reporting; 2 could be spilling unseen\./);
  s.now.discharging_upstream = 1;
  assert.equal(M.briefing(s, data([s]), NOW).facts.find(x => x.k === 'Overflows upstream').v, '1 spilling');
});

test('since: nothing on a first look; changes against the last note from an earlier day; quiet names what was compared', () => {
  const s = river(['high', 'low', 'low', 'low', 'low']), d = data([s]), cur = M.briefNote(s, d, NOW);
  assert.equal(M.briefSince(null, cur, NOW).state, 'none');
  const prev = { ...cur, day: '2026-12-14', at: NOW - 864e5, days: cur.days.map(x => ({ ...x, level: 'low' })), discharging: 2, river: { ...cur.river, m: 0.2 }, water: 8 };
  const ch = M.briefSince(prev, cur, NOW);
  assert.equal(ch.state, 'changed'); assert.equal(ch.when, 'yesterday at 08:00');
  assert.deepEqual(ch.items, ["Today's level: low risk in the forecast you saw then, high risk now.", 'Overflows reported spilling upstream: 2 then, none now.',
    'River level up 0.22 m at Ilkley.', 'Water temperature: about 8 °C then, about 6 °C now.']);
  const q = M.briefSince({ ...cur, day: '2026-12-12', at: NOW - 3 * 864e5 }, cur, NOW);
  assert.equal(q.state, 'quiet'); assert.equal(q.when, 'on Saturday at 08:00');
  assert.equal(q.text, "No change in today's level, the overflows reported spilling upstream, the river level and the water temperature.");
  const gone = M.briefSince({ ...cur, day: '2026-12-14', official: 'EA advice against bathing' }, cur, NOW);
  assert.ok(gone.items.includes('The official notice shown then is no longer shown. That is not an all-clear.'));
});

test('the notes: today replaces today, an earlier day becomes the one compared with, unsaved places are dropped', () => {
  const s = river(['low', 'low', 'low', 'low', 'low']), d = data([s]), n = M.briefNote(s, d, NOW);
  assert.ok(M.briefNoteOK(n));
  const old = { ...n, day: '2026-12-13' }, mid = { ...n, day: '2026-12-14' };
  let kept = M.keepBriefNotes({ a: { prev: old, cur: mid } }, [n], ['a']);
  assert.equal(kept.a.prev.day, '2026-12-14'); assert.equal(kept.a.cur.day, '2026-12-15');
  kept = M.keepBriefNotes(kept, [{ ...n, at: NOW + 1000 }], ['a']);
  assert.equal(kept.a.prev.day, '2026-12-14', 'a second look today keeps yesterday as the one compared with');
  assert.equal(M.briefAnchor(kept.a, '2026-12-15').day, '2026-12-14');
  assert.deepEqual(M.keepBriefNotes(kept, [], []), {});
  assert.deepEqual(M.readBriefNotes('not json'), {});
  assert.deepEqual(M.readBriefNotes(JSON.stringify({ a: { cur: { id: 'b' } } })), {}, 'a note under another id is not read');
});

test('the page: the briefing only on today with places saved and no search or area; the rows step aside for it', () => {
  assert.match(JS, /const briefShown = \(\) => route\.screen === 'find' && !route\.view && !route\.area && !route\.q && homeDay\(\) === today\(\) && knownSaved\(\)\.length > 0;/);
  assert.match(JS, /if \(mine\.length && !briefShown\(\)\) out \+= `<section class="block"><h2>Your places<\/h2>/);
  assert.match(JS, /dropMorning\(allSaved\(LISTS\)\);/, 'an unsaved place loses its note');
  assert.match(JS, /MORNING_KEY = 'dipcast\.morning'/);
});
