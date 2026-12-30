// "Choose where to swim" (src/dipcast/site/choose/rules.js) and the file it reads (scripts/choose_map.cjs): which places
// are offered, which are left out and why, and that its levels are the place's own page's.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('fs'), os = require('os'), path = require('path');
const SITE = path.join(__dirname, '..', 'src', 'dipcast', 'site');
const R = require(path.join(SITE, 'choose', 'rules.js'));
const { chooseData, sums, poorAdvice } = require('../scripts/choose_map.cjs');
const L = require(path.join(SITE, 'levels.js')), P = require(path.join(SITE, 'plan.js'));

const DAYS = ['2026-12-27', '2026-12-28', '2026-12-29', '2026-12-30', '2026-12-31'], AT = { lat: 54, lon: -2 };
const place = (id, more = {}) => ({ id, name: id, kind: 'river', lat: 54, lon: -2, url: `spot/${id}/`, levels: { [DAYS[0]]: 'low' }, sums: DAYS.map(() => [0, 3, 8, 12, null]), ...more });
const data = places => ({ days: DAYS, from: 9, to: 16, places });
const ids = xs => xs.map(x => x.p.id);

test('a place where swimming is advised against or closed is never offered, however low its level and whatever the limits', () => {
  const d = data([place('open'), place('advised', { off: Object.fromEntries(DAYS.map(x => [x, 'advice'])) }), place('winter', { off: { [DAYS[0]]: 'closed' } })]);
  for (const limits of [R.NONE, { ...R.NONE, pollution: 'low', wind: 20 }]) {
    const r = R.choose(d, { from: AT, day: DAYS[0], limits });
    assert.deepEqual(ids(r.fit), ['open']); assert.deepEqual(ids(r.gap), []);
    assert.deepEqual(r.off.map(x => [x.p.id, x.why]).sort(), [['advised', 'advice'], ['winter', 'closed']]);
  }
  assert.ok(ids(R.choose(d, { from: AT, day: DAYS[1] }).fit).includes('winter'), 'closed is by the day');
});

test('a place with no figure for a limit is counted apart, never as a fit', () => {
  const d = data([place('dry'), place('none', { levels: undefined, sums: undefined })]);
  const r = R.choose(d, { from: AT, day: DAYS[0], limits: { ...R.NONE, pollution: 'low' } });
  assert.deepEqual([ids(r.fit), ids(r.gap)], [['dry'], ['none']]);
  assert.equal(R.fits(place('x'), R.daySum(d, d.places[0], DAYS[0]), { ...R.NONE, wind: 5 }), 'no');
});

test('the order is distance alone', () => {
  const d = data([place('far', { lat: 55 }), place('near high', { levels: { [DAYS[0]]: 'very high' } }), place('mid', { lat: 54.3 })]);
  assert.deepEqual(ids(R.choose(d, { from: AT, day: DAYS[0] }).fit), ['near high', 'mid', 'far']);
});

test('warnings come worst first, with the reason a place is left out at the top', () => {
  const p = place('x', { off: { [DAYS[0]]: 'closed' }, season: [{ text: 'Open April to October.', source: 'The council' }], flood: [['Flood alert', 'Upper Dale', null]],
    danger: { short: 'Cold, fast water', text: 'Long words', source: 'The council', link: null }, rating: ['Poor', 2026] });
  assert.deepEqual(R.warnings(p, DAYS[0]).map(w => w.kind), ['closed', 'danger', 'flood', 'rating']);
  assert.deepEqual(R.warnings(p, DAYS[1]).map(w => w.kind), ['danger', 'flood', 'rating', 'terms'], 'in season the same words are its terms');
});

test('today is on offer only while two hours of it are left, and a day that is over never is', () => {
  const d = data([]), at = iso => R.openDays(d, Date.parse(iso));
  assert.equal(at('2026-12-27T13:59:00Z')[0], DAYS[0]); assert.equal(at('2026-12-27T14:00:00Z')[0], DAYS[1]);
  assert.deepEqual(at('2026-12-31T12:00:00Z'), [DAYS[4]]); assert.deepEqual(at('2027-01-02T12:00:00Z'), []);
});

test('a day\'s weather needs every hour of 9am to 4pm, and on the day of issue the hours still to come', () => {
  const made = Date.parse('2026-12-27T11:30:00Z'), hourly = { start: '2026-12-27T00:00Z', hours: 48, hourly: { rain: Array(48).fill(1), wind: Array(48).fill(16.09344), gust: Array(48).fill(32.18688) } };
  const rows = sums(hourly, DAYS, () => null, made);
  assert.deepEqual(rows[0], [5, 10, 10, 20, null], '11am to 4pm');
  assert.deepEqual(rows[1], [7, 10, 10, 20, null]);
  assert.deepEqual(rows[2], [null, null, null, null, null], 'past the end of the forecast');
  hourly.hourly.wind[24 + 12] = null; assert.equal(sums(hourly, DAYS, () => null, made)[1][2], null, 'one missing hour is no figure');
});

test('a Poor water is not offered in the bathing season, when its rating carries advice against bathing', () => {
  assert.equal(poorAdvice(['Poor', 2026], '2027-07-01'), true); assert.equal(poorAdvice(['Poor', 2026], '2026-12-27'), false); assert.equal(poorAdvice(['Good', 2026], '2027-07-01'), false);
});

// a small site as a build leaves it, with one place of each sort
function site(spots, waters = [], quick = {}) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'choose-')), put = (f, d) => { fs.mkdirSync(path.dirname(path.join(root, f)), { recursive: true }); fs.writeFileSync(path.join(root, f), JSON.stringify(d)); };
  put('data/spots-lite.json', { generated_at: '2026-12-27T08:00:00Z', spots }); put('water/index.json', { waters, waves: { days: DAYS.slice(0, 2), waters: { sea1: [1.2, 0.4] } } }); put('water/quick.json', { waters: quick });
  return root;
}
const spot = (id, more = {}) => ({ id, name: id, kind: 'river', area: 'Yorkshire', lat: 54, lon: -2, days: DAYS.map(date => ({ date })), ...more });

test('the file leaves out what Plan a swim never suggests, by Plan\'s own functions', () => {
  const spots = [spot('fine'), spot('told', { local_advice: { kind: 'advice', by: 'The council', brief: 'The council advises against swimming here', line: 'In full.', link: 'https://example.org/', checked: '2026-12-25' } }),
    spot('shut', { season: { closed: ['10-01', '12-29'], says: [{ text: 'Open April to September.', source: 'The owner' }] } })];
  const d = chooseData(site(spots)), by = Object.fromEntries(d.places.map(p => [p.id, p]));
  assert.deepEqual(d.days, DAYS);
  for (const s of spots) for (const day of DAYS) assert.equal(!!R.leftOut(by[s.id], day), P.planAdvised(s) || P.planClosed(s, day), `${s.id} ${day}`);
  assert.equal(by.told.notice.short, 'The council advises against swimming here'); assert.equal(by.shut.off[DAYS[3]], undefined);
});

test('without Plan\'s rules there is no file at all', () => {
  const root = site([spot('fine')]);
  for (const f of ['planAdvised', 'planClosed']) assert.throws(() => chooseData(root, { plan: { ...P, [f]: undefined } }), new RegExp(f));
});

test('advice on a bathing water\'s own page keeps it out; the line that goes with a Poor rating only in its season', () => {
  const poor = 'Advice against bathing applies here while the rating is Poor, from 15 May to 30 September, and should be shown on signs at the water.';
  const d = chooseData(site([], [['One', 'sea1', 'England', 50, -1, 'sea', 0], ['Two', 'sea2', 'Northern Ireland', 54.6, -6, 'sea', 0]], { sea1: { r: ['Poor', 2026], a: poor }, sea2: { a: 'Temporary advice against bathing.' } }));
  const [one, two] = d.places; assert.equal(one.off, undefined); assert.equal(R.warnings(one, DAYS[0])[0].short, 'Rated Poor in 2026');
  assert.equal(two.off[DAYS[0]], 'advice'); assert.equal(R.daySum(d, one, DAYS[0]).waves, 1.2); assert.equal(R.daySum(d, one, DAYS[2]).waves, null);
});

test('the levels are levels.js\'s own', () => {
  const s = spot('level', { classification: { class: 'poor', year: 2026 }, upstream_summary: { overflows: 3, with_live_feed: 3 } }), d = chooseData(site([s]));
  L.setToday(DAYS[0]); if (L.daily(s)) for (const day of DAYS) assert.equal((d.places[0].levels || {})[day] || null, L.ORDER[L.dayLevel(s, day)] === undefined ? null : L.dayLevel(s, day));
});

test('after midnight, before the next build, the new day takes the level it has as today, which overflows running now can raise', () => {
  const levels = { ...L, daily: () => true, dayLevel: (s, day) => day === L.today() ? 'high' : 'low', dayHeadline: (s, day) => day === L.today() ? 'High risk today: running now' : 'Low risk: little rain' };
  const root = site([spot('river')]), d = () => JSON.parse(JSON.stringify(chooseData(root, { levels }))), at = iso => R.turnTo(d(), Date.parse(iso)).places[0];
  assert.deepEqual(at('2026-12-27T20:00:00Z').levels, { [DAYS[0]]: 'high', ...Object.fromEntries(DAYS.slice(1).map(x => [x, 'low'])) });
  const next = at('2026-12-28T00:30:00Z'); assert.equal(next.levels[DAYS[1]], 'high'); assert.equal(next.why[DAYS[1]], 'running now'); assert.equal(next.levels[DAYS[2]], 'low');
  assert.equal(L.today(), DAYS[0], 'the day is put back');
});

test('a danger the guide names goes on the card, and nothing else of a guide does', () => {
  const guide = { facts: [{ topic: 'entry', text: 'The council warns of strong currents.', danger: 'Strong currents near here.', source: 'https://example.org/', source_name: 'The council' }, { topic: 'water', text: 'Cold.' }] };
  const d = chooseData(site([spot('river', { guide })]));
  assert.equal(d.places[0].danger.short, 'Strong currents near here.'); assert.equal(d.places[0].danger.link, 'https://example.org/');
  assert.equal(chooseData(site([spot('river')])).places[0].danger, undefined);
});
