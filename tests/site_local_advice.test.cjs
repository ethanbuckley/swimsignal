// Standing advice, a rule or an owner's request not to swim (spots.json `local_advice`, src/dipcast/local_advice.py): it
// comes before the level, keeps its own name, and a place under it is never suggested or shown at a bare "Low risk".
const {test} = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const {execFileSync} = require('node:child_process'), os = require('node:os');
const SITE = path.join(__dirname, '..', 'src', 'dipcast', 'site');
const L = require(path.join(SITE, 'levels.js')), EA = require(path.join(SITE, 'eatoday.js'));
Object.assign(globalThis, L, EA);
const M = require(path.join(SITE, 'preview', 'model.js')), P = require(path.join(SITE, 'plan.js'));
const DAYS = ['2026-12-22', '2026-12-23', '2026-12-24', '2026-12-25', '2026-12-26'], NOW = Date.parse('2026-12-22T19:00:00Z');
L.setToday(DAYS[0]);
const local = kind => ({kind, by: 'Oxford City Council', brief: 'Oxford City Council advises against swimming here',
  line: 'Oxford City Council advises against swimming here. This is advice, not a ban.', link: 'https://www.oxford.gov.uk/portmeadow', checked: DAYS[0]});
const spot = (id, lat, extra = {}) => ({id, name: id, kind: 'river', area: 'Thames Valley', lat, lon: -1.27, catchment: id, upstream_summary: {overflows: 3, with_live_feed: 3},
  days: DAYS.map(date => ({date, risk: 0.05, label: 'low', expected_spilling_overflows: 0, rain_48h_mm: 1})), now: {discharging_upstream: 0}, ...extra});
const NO = spot('port-meadow', 51.77, {local_advice: local('advice')}), OK = spot('clifton', 51.66), FROM = {lat: 51.75, lon: -1.26};
const DATA = {generated_at: '2026-12-22T15:17:00Z', spots: [NO, OK]};

test('each kind keeps its own name, and none is called official', () => {
  const said = {advice: 'Local advice', restricted: 'Local rule', request: "Owner's request", ask: 'Local note'};
  for (const [kind, name] of Object.entries(said)) {
    const o = M.official({local_advice: local(kind)});
    assert.deepEqual([o.label, o.lead, o.restricts, o.notice, o.ask], [name, name, true, false, 'Follow it first.']);
    assert.doesNotMatch(JSON.stringify([o.title, o.first, o.act]), /official/i);
  }
  assert.match(M.official({local_advice: local('restricted')}).title, /not permitted/); assert.match(M.official(NO).title, /advised against/);
  assert.equal(M.official({local_advice: {...local('restricted'), title: 'Swimming is not allowed here'}}).title, 'Swimming is not allowed here', 'an entry may give its own heading');
  assert.equal(EA.eaTodayLocal({local_advice: {...local('advice'), kind: 'ban'}}), null, 'an unknown kind is dropped, not guessed at');
});

test('an ask-first note is not called someone else\'s', () => {
  const html = EA.eaTodayOfficial({local_advice: local('ask')});
  assert.match(html, /The forecast below does not include this\./); assert.doesNotMatch(html, /not SwimSignal/);
  assert.equal(M.official({local_advice: local('ask')}).first, 'The forecast below does not include this.');
  assert.match(EA.eaTodayOfficial({local_advice: local('advice')}), /not SwimSignal's/);
});

test('the level is said as what it is a risk of, never "Low risk" alone', () => {
  assert.equal(M.answer(OK, DAYS[0], DATA, NOW).head, 'Low risk from sewage spills');
  const a = M.answer(NO, DAYS[0], DATA, NOW), row = M.placeRow(NO, DAYS[0]);
  assert.deepEqual([a.head, a.cls, a.act], ['Sewage spill risk: low', 'lv-ink', 'Follow the local advice above first.']);
  assert.equal(row.words, 'Sewage spill risk: low'); assert.equal(row.noticeLabel, 'Local advice');
  const text = M.chatTextOf(NO, DAYS[0], DATA, NOW, 'U'), pic = M.pictureOf(NO, DAYS[0], DATA, NOW), pin = M.mapPoints([NO], DAYS[0])[0];
  for (const t of [text, pic.notice, pin.words]) assert.match(t, /Oxford City Council advises against swimming here/);
  for (const t of [text, pic.head, pin.words, row.words]) assert.doesNotMatch(t, /low risk/i);
  assert.equal(pin.advised, true);
  // The day strip's own words, the five days' sentence built from them, and the table behind the level.
  assert.deepEqual([NO, OK].map(s => M.dayTabs(s, DATA)[0].said), ['Tuesday 22 December: sewage spill risk: low', 'Tuesday 22 December: low risk']);
  const FD = require(path.join(SITE, 'preview', 'fivedays.js')), five = FD.html(FD.model(NO, DATA, NOW, M));
  assert.match(five, /Tuesday 22 December\. Sewage spill risk: low\./); assert.doesNotMatch(five.replace(/aria-label="[^"]*"/g, ''), /low risk/i);
  const lev = M.ledger(NO, DAYS[0], DATA, NOW).find(r => r.key === 'level'); assert.deepEqual([lev.value, lev.cls], ['Sewage spill risk: low', 'lv-ink']);
});

test('never counted as low, nearest at low risk, a lower day or a plan', () => {
  assert.deepEqual(M.tally(DATA.spots, DAYS[0]), {n: 2, low: 1});
  const E = M.elsewhere(DATA.spots, FROM, DAYS[0]);
  assert.deepEqual([E.low.map(r => r.id), E.advice.map(r => r.id)], [['clifton'], ['port-meadow']]);
  assert.equal(M.lowerDay({...NO, days: NO.days.map((d, i) => i ? d : {...d, risk: 0.7, label: 'high'})}, DAYS[0], NOW), null);
  const milesOf = s => Math.abs(s.lat - FROM.lat) * 69, p = {day: DAYS[0], from: FROM, within: 30, kind: 'all'}, byId = new Map(DATA.spots.map(s => [s.id, s]));
  const A = P.planAnswer(P.planSpots(DATA.spots, p, milesOf), p, byId, milesOf);
  assert.equal(A.best.s.id, 'clifton'); assert.deepEqual(A.advised.map(o => o.s.id), ['port-meadow']);
});

test('it stands all year, so its first showing is never news', () => {
  // On its own, since since.js takes the page's globals where it finds them.
  const said = execFileSync(process.execPath, ['-e', `process.stdout.write(JSON.stringify(require(${JSON.stringify(path.join(SITE, 'since.js'))}).seenOfficial(${JSON.stringify(NO)})))`], {encoding: 'utf8'});
  assert.equal(said, 'null');
  assert.equal(M.briefNote(NO, DATA, NOW).official, null);
});

test('alerts lead with it and never call the place back to low, but it starts no message', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'local-')), from = path.join(dir, 'spots.json'), to = path.join(dir, 'alerts.json');
  fs.writeFileSync(from, JSON.stringify({...DATA, site_url: 'https://swimsignal.co.uk/'}));
  execFileSync(process.execPath, [path.join(__dirname, '..', 'scripts', 'alerts.js'), from, to, 'https://swimsignal.co.uk/']);
  const a = JSON.parse(fs.readFileSync(to, 'utf8')).spots['port-meadow'];
  assert.match(a.action, /^Local advice: Oxford City Council advises against swimming here/);
  assert.equal(a.official, undefined); assert.equal(a.official_restricts, true); assert.match(a.local_advice, /^Local advice: /);
});
