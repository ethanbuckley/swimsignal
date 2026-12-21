// The organiser board (src/dipcast/site/sites.js, board and boardCsv; docs/DESIGN.md, "The organiser board"): venues by day.
// Each cell is the venue's own level for the day (levels.js), so it never disagrees with the venue's page; "no forecast"
// is unknown and never low; a venue with no level has one cell across; official advice stays on the row; the CSV carries
// its credits and the issue.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const S = require('../src/dipcast/site/sites.js');
const L = require('../src/dipcast/site/levels.js');

const GEN = '2026-10-04T00:16:57+01:00', NOW = Date.parse(GEN) + 2 * 3600e3;
const DAYS = ['2026-10-04', '2026-10-05', '2026-10-06', '2026-10-07', '2026-10-08'];
const day = (date, label, risk, e) => ({date, label, risk, expected_spilling_overflows: e, p_ecoli_gt900: 0.05, in_validated_season: false, rain_48h_mm: 6.2, data_status: 'ok'});
const henley = {id: 'thames-henley', name: 'River Thames, Henley-on-Thames', kind: 'river', source: 'curated', location: {mode: 'river', watercourse: 'River Thames'},
  now: {label: 'low', discharging_upstream: 0}, upstream_summary: {overflows: 51},
  days: [day(DAYS[0], 'low', 0.002, 0.1), day(DAYS[1], 'low', 0.002, 0.1), day(DAYS[2], 'moderate', 0.2, 2.2), day(DAYS[3], 'low', 0.03, 0.4), day(DAYS[4], 'low', 0.02, 0.3)]};
const lazonby = {...henley, id: 'eden-lazonby', name: 'River Eden, Lazonby', location: {mode: 'river', watercourse: 'River Eden'},
  days: [day(DAYS[0], 'low', 0.05, 0.5), day(DAYS[1], 'high', 0.5, 6), day(DAYS[2], 'moderate', 0.3, 3), day(DAYS[3], 'moderate', 0.2, 2), day(DAYS[4], 'very high', 0.8, 9)]};
const lake = {id: 'buttermere', name: 'Buttermere', kind: 'lake', source: 'curated', location: {mode: 'lake'}, now: {label: null}, upstream_summary: {overflows: 0},
  days: DAYS.map((d, i) => ({date: d, risk: null, label: null, rain_48h_mm: i * 4}))};
const DATA = {generated_at: GEN, spots: [henley, lazonby, lake], credits: {attribution: 'Test credits.', licences: {'CC BY 4.0': 'x'}}};
const text = h => h.replace(/<[^>]+>/g, ' ').replace(/&amp;/g, '&').replace(/&#39;/g, "'").replace(/\s+/g, ' ');
const draw = (ids, day) => S.view(DATA, {ids, ...(day ? {day} : {})}, NOW, '');

test('two venues or more draw a board; one venue does not', () => {
  assert.match(draw(['thames-henley', 'eden-lazonby']), /class="bd"/);
  assert.doesNotMatch(draw(['thames-henley']), /class="bd"/);
});

test('a row has a cell for each of the five days, with the venue\'s own level in words', () => {
  const h = draw(['thames-henley', 'eden-lazonby']);
  const rows = h.match(/<tr><th scope="row" class="bd-v"><a href="spot\/eden-lazonby\/">[\s\S]*?<\/tr>/)[0];
  assert.deepEqual([...rows.matchAll(/class="bd-w [a-z]*">([^<]*)</g)].map(m => m[1]), ['Low risk', 'High risk', 'Moderate risk', 'Moderate risk', 'Very high risk']);
  assert.match(rows, /aria-label="River Eden, Lazonby, Mon 5 Oct: high risk"/);
});

test('the foot row is the highest level at any venue each day', () => {
  const h = draw(['thames-henley', 'eden-lazonby']), foot = h.match(/<tfoot>[\s\S]*<\/tfoot>/)[0];
  assert.deepEqual([...foot.matchAll(/class="bd-w [a-z]*">([^<]*)</g)].map(m => m[1]), ['Low risk', 'High risk', 'Moderate risk', 'Moderate risk', 'Very high risk']);
});

test('a venue with no pollution level has one cell across the days and is not counted as low', () => {
  const h = draw(['thames-henley', lake.id]);
  assert.match(h, /<td colspan="5" class="bd-all/);
  assert.match(text(h), /Not a level for these days/);
  const foot = h.match(/<tfoot>[\s\S]*<\/tfoot>/)[0];
  assert.match(text(foot), /1 without a level/);
});

test('a day with no level is "No forecast", unknown, and has no low tone', () => {
  const gap = {...lazonby, id: 'gap', name: 'Gap', days: lazonby.days.map((d, i) => i === 2 ? {...d, risk: null, label: null, data_status: 'missing'} : d)};
  const h = S.view({...DATA, spots: [henley, gap]}, {ids: ['thames-henley', 'gap']}, NOW, '');
  const row = h.match(/<tr><th scope="row" class="bd-v"><a href="spot\/gap\/">[\s\S]*?<\/tr>/)[0];
  const cells = [...row.matchAll(/<td class="bd-c[^"]*" data-lv="([^"]*)"[^>]*><i class="bd-m ([a-z]*)"[^>]*><\/i><span class="bd-w [a-z]*">([^<]*)</g)].map(m => m.slice(1));
  assert.deepEqual(cells[2], ['', 'na', 'No forecast']);
  assert.match(row, /Tue 6 Oct: no forecast/);
  // and the foot row counts it as a venue with none, not as a low
  assert.match(text(h.match(/<tfoot>[\s\S]*<\/tfoot>/)[0]), /1 no forecast/);
});

test('official advice stays on the venue\'s row, and is the list row\'s own words', () => {
  const item = {line: 'Environment Agency: advice against bathing (harmful algae) since 19 Jun 2026', publisher: 'Environment Agency', since: '2026-06-19', checked: '2026-10-02', state: 'checked'};
  const adv = {...lazonby, official: [item]};
  const h = S.view({...DATA, spots: [henley, adv]}, {ids: ['thames-henley', 'eden-lazonby']}, NOW, '');
  const brief = 'EA advice against bathing (harmful algae) · since 19 Jun · checked 2 Oct';
  const board = h.match(/<table class="bd">[\s\S]*<\/table>/)[0];
  assert.ok(board.includes(`<span class="o-tag">Official: ${brief}.`));
  // the venue without a notice has none
  assert.equal((board.match(/o-tag/g) || []).length, 1);
  assert.ok(h.includes(`<p class="o-tag">Official: ${brief}.`), 'the list row says it too');
});

test('the board says what a cell is, and that "no forecast" is not low', () => {
  assert.match(text(draw(['thames-henley', 'eden-lazonby'])), /"No forecast" is unknown, not "low risk"/);
});

test('a day asked for is marked in the header and the cells', () => {
  assert.match(draw(['thames-henley', 'eden-lazonby'], DAYS[2]), /bd-d on/);
});

test('the CSV: credits and issue in notes, one row a venue and day, a venue with no level has one row', () => {
  const csv = S.boardCsv(DATA, [henley, lazonby, lake], 'https://example.org/');
  assert.match(csv, /^# SwimSignal: the venues by day, from the forecast issued 2026-10-04T00:16:57\+01:00 \(issue id /);
  assert.match(csv, /# Credits: Test credits\./);
  const lines = csv.split('\n').filter(l => l && !l.startsWith('#'));
  assert.equal(lines[0], 'venue,spot_id,date,level,official_notice,forecast_issued_at,issue_id');
  assert.equal(lines.length - 1, 5 + 5 + 1);
  assert.ok(lines.some(l => /^Buttermere,buttermere,,none for these days,/.test(l)));
  assert.ok(lines.some(l => /^River Eden, Lazonby|^"River Eden, Lazonby",eden-lazonby,2026-10-08,very high,/.test(l)));
});

test('a field a spreadsheet could read as a formula is quoted off', () => {
  const evil = {...lazonby, id: 'x', name: '=HYPERLINK("http://example.org")'};
  const csv = S.boardCsv(DATA, [evil], '');
  assert.match(csv, /"'=HYPERLINK\(""http:\/\/example\.org""\)",x,/);
});

const foot = h => [...h.match(/<tfoot>[\s\S]*<\/tfoot>/)[0].matchAll(/<td class="bd-c"><i class="bd-m ([a-z]*)"[^>]*><\/i><span class="bd-w [a-z]*">([^<]*)<\/span>((?:<small[^>]*>[^<]*<\/small>)*)/g)].map(m => ({tone: m[1], word: m[2], small: [...m[3].matchAll(/<small[^>]*>([^<]*)<\/small>/g)].map(x => x[1]).join(' | ')}));

test('the foot is never a green "Low risk" alone while a venue has no level that day', () => {
  // one low venue, one with no forecast from the third day, and a lake with no pollution level
  const gap = {...henley, id: 'gap', name: 'Gap', days: henley.days.map((d, i) => i >= 2 ? {...d, risk: null, label: null, data_status: 'missing'} : d)};
  const calm = {...henley, id: 'calm', name: 'Calm', days: DAYS.map(d => day(d, 'low', 0.002, 0.1))};
  const h = S.view({...DATA, spots: [calm, gap, lake]}, {ids: ['calm', 'gap', 'buttermere']}, NOW, '');
  const f = foot(h);
  assert.equal(f.length, 5);
  for (const c of f) { assert.notEqual(c.tone, 'low', c.word); assert.match(c.word, /^Low risk$|^No forecast$/); assert.match(c.small, /\d of 3 venues included/); assert.match(c.small, /Missing: .*without a level/); }
  assert.equal(f[0].word, 'Low risk'); assert.equal(f[0].small, '2 of 3 venues included | Missing: 1 without a level');
  assert.equal(f[3].small, '1 of 3 venues included | Missing: 1 no forecast, 1 without a level');
});

test('a higher level among the venues that have one keeps its colour and still says whose it is', () => {
  const gap = {...henley, id: 'gap', name: 'Gap', days: henley.days.map((d, i) => i === 1 ? {...d, risk: null, label: null, data_status: 'missing'} : d)};
  const f = foot(S.view({...DATA, spots: [lazonby, gap]}, {ids: ['eden-lazonby', 'gap']}, NOW, ''));
  assert.deepEqual([f[1].tone, f[1].word, f[1].small], ['high', 'High risk', '1 of 2 venues included | Missing: 1 no forecast']);
  assert.equal(f[0].word, 'Low risk');   // both venues have a level on day one: said plainly, and it is the highest
  assert.equal(f[0].small, '2 of 2 venues included');
  assert.equal(f[0].tone, 'low');
});

test('a venue under a restricting notice is not a green Low: its cells are neutral and say read the notice first, and it is not counted in the foot', () => {
  const item = {line: 'Environment Agency: advice against bathing (sewage) since 17 Dec 2026', publisher: 'Environment Agency', since: '2026-12-17', checked: '2026-10-02', state: 'checked', restricts: true};
  const calm = {...henley, id: 'calm', name: 'Calm', days: DAYS.map(d => day(d, 'low', 0.002, 0.1)), official: [item]};
  const h = S.view({...DATA, spots: [calm, lazonby]}, {ids: ['calm', 'eden-lazonby']}, NOW, '');
  const row = h.match(/<a href="spot\/calm\/">[\s\S]*?<\/tr>/)[0];
  assert.equal((row.match(/bd-m na/g) || []).length, 5, 'no green bar under a restricting notice');
  assert.equal((row.match(/Official notice: read it first/g) || []).length, 5);
  assert.match(row, /Calm, Sun 4 Oct: low risk, under an official notice: read it first/);
  const f = foot(h);
  assert.match(f[0].small, /1 of 2 venues included/);
  assert.match(f[0].small, /1 under an official notice: read it first/);
  assert.match(h.match(/<tfoot>[\s\S]*<\/tfoot>/)[0], /<small class="bd-held">1 under an official notice: read it first<\/small>/, 'the restriction has its own line');
  assert.equal(f[0].tone, 'na', 'a low level with a held venue is neutral');
});

test('a notice that does not restrict still marks the row but keeps the level colour', () => {
  const item = {line: 'Council: notice about blue-green algae since 1 Dec 2026', publisher: 'A council', since: '2026-12-01', checked: '2026-10-02', state: 'checked'};
  const calm = {...henley, id: 'calm', name: 'Calm', days: DAYS.map(d => day(d, 'low', 0.002, 0.1)), official: [item]};
  const h = S.view({...DATA, spots: [calm, lazonby]}, {ids: ['calm', 'eden-lazonby']}, NOW, '');
  const row = h.match(/<a href="spot\/calm\/">[\s\S]*?<\/tr>/)[0];
  assert.match(row, /bd-m low/);
  assert.match(row, /Official notice: read it first/);
});

test('a phone is told the table scrolls', () => {
  assert.match(draw(['thames-henley', 'eden-lazonby']), /Scroll the table sideways to see every day\./);
});

// Review of 21 December (second): a venue's headline is the near term's, so "no forecast" for now, today and tomorrow hid a
// very high day five. Each forecast day is judged on its own.
const mk = (id, name, levels, extra = {}) => ({...henley, id, name, now: {label: null}, ...extra,
  days: DAYS.map((d, i) => levels[i] ? day(d, levels[i][0], levels[i][1], 1) : {...day(d, null, null, null), data_status: 'missing'})});
const LATE = mk('late', 'Late', [null, null, null, ['moderate', 0.3], ['very high', 0.9]]);
const EARLY = mk('early', 'Early', [['low', 0.01], ['moderate', 0.3], null, null, null], {now: {label: 'low'}});
const cells = (h, id) => [...h.match(new RegExp(`<a href="spot\\/${id}\\/">[\\s\\S]*?<\\/tr>`))[0].matchAll(/data-lv="([^"]*)"[\s\S]*?class="bd-w ([a-z]*)">([^<]*)</g)].map(m => [m[1], m[3]]);

test('late coverage: no forecast now, today and tomorrow but very high on day five is drawn day by day', () => {
  L.setToday(DAYS[0]);
  assert.equal(L.level(LATE), L.NO_FORECAST, 'the headline is the near term\'s and has no forecast');
  assert.equal(L.risk(LATE, LATE.days[4]).level, 'very high', 'the engine has a level for day five');
  const h = S.view({...DATA, spots: [LATE, henley]}, {ids: ['late', 'thames-henley']}, NOW, '');
  assert.doesNotMatch(h, /class="bd-all/);
  assert.deepEqual(cells(h, 'late'), [['', 'No forecast'], ['', 'No forecast'], ['', 'No forecast'], ['moderate', 'Moderate risk'], ['very high', 'Very high risk']]);
});

test('late coverage in the foot: day five is very high, and the early days are qualified, neutral and counted', () => {
  const f = foot(S.view({...DATA, spots: [LATE, henley]}, {ids: ['late', 'thames-henley']}, NOW, ''));
  assert.deepEqual([f[4].tone, f[4].word, f[4].small], ['veryhigh', 'Very high risk', '2 of 2 venues included']);   // both venues have a level on day five: nothing to qualify
  assert.deepEqual([f[0].tone, f[0].word], ['na', 'Low risk']);
  assert.equal(f[0].small, '1 of 2 venues included | Missing: 1 no forecast');
});

test('late coverage in the CSV: every day is a row with its own level, "no forecast" where there is none', () => {
  const rows = S.boardCsv(DATA, [LATE], '').split('\n').filter(l => l && !l.startsWith('#')).slice(1).map(l => l.split(','));
  assert.deepEqual(rows.map(r => [r[2], r[3]]), [[DAYS[0], 'no forecast'], [DAYS[1], 'no forecast'], [DAYS[2], 'no forecast'], [DAYS[3], 'moderate'], [DAYS[4], 'very high']]);
});

test('early coverage: levels now and tomorrow, then no forecast, is drawn day by day and the later days are unknown, not low', () => {
  const h = S.view({...DATA, spots: [EARLY, lazonby]}, {ids: ['early', 'eden-lazonby']}, NOW, '');
  assert.deepEqual(cells(h, 'early'), [['low', 'Low risk'], ['moderate', 'Moderate risk'], ['', 'No forecast'], ['', 'No forecast'], ['', 'No forecast']]);
  const f = foot(h);
  assert.equal(f[2].small, '1 of 2 venues included | Missing: 1 no forecast'); assert.equal(f[2].word, 'Moderate risk');
});

test('a venue with a daily forecast but no level on any day is one "no forecast" cell and is counted as no forecast, not as without a level', () => {
  const dead = mk('dead', 'Dead', [null, null, null, null, null]);
  const h = S.view({...DATA, spots: [dead, henley]}, {ids: ['dead', 'thames-henley']}, NOW, '');
  assert.match(h, /<td colspan="5" class="bd-all/);
  assert.match(foot(h)[0].small, /Missing: 1 no forecast/); assert.doesNotMatch(foot(h)[0].small, /without a level/);
  const rows = S.boardCsv(DATA, [dead], '').split('\n').filter(l => l && !l.startsWith('#')).slice(1);
  assert.equal(rows.length, 1); assert.match(rows[0], /none for these days/);
});

test('a restricting notice still holds a late-coverage venue out of the foot and its bars neutral', () => {
  const item = {line: 'Environment Agency: advice against bathing (sewage) since 17 Dec 2026', publisher: 'Environment Agency', since: '2026-12-17', checked: '2026-10-02', state: 'checked', restricts: true};
  const held = {...LATE, official: [item]};
  const h = S.view({...DATA, spots: [held, lazonby]}, {ids: ['late', 'eden-lazonby']}, NOW, '');
  const row = h.match(/<a href="spot\/late\/">[\s\S]*?<\/tr>/)[0];
  assert.equal((row.match(/bd-m na/g) || []).length, 5);
  assert.equal((row.match(/Official notice: read it first/g) || []).length, 5);
  const f = foot(h);
  assert.match(f[4].small, /1 under an official notice: read it first/);
  assert.equal(f[4].word, 'Very high risk'); assert.match(f[4].small, /1 of 2 venues included/);   // lazonby's own day five, not the held venue's
});

test('the last row is named the highest forecast or pollution level, and the note says what it counts', () => {
  const h = draw(['thames-henley', 'eden-lazonby']);
  assert.match(text(h), /Highest forecast or pollution level/);
  assert.match(text(h), /how many venues it includes, how many are missing, and how many are under an official notice/);
  assert.doesNotMatch(text(h), /with a forecast"?\s*<|Highest at any venue/);
});

test('a venue under a restricting notice with no forecast that day is in both counts, and the line says so', () => {
  L.setToday(DAYS[0]);
  const item = {line: 'Environment Agency: advice against bathing (sewage) since 17 Dec 2026', publisher: 'Environment Agency', since: '2026-12-17', checked: '2026-10-02', state: 'checked', restricts: true};
  const held = {...LATE, id: 'held', name: 'Held', official: [item]};            // no forecast days 1 to 3, levels on days 4 and 5
  const none = mk('none', 'None', [null, null, null, null, null], {official: [{...item}]});   // no level on any day, also restricted
  const h = S.view({...DATA, spots: [held, none, henley]}, {ids: ['held', 'none', 'thames-henley']}, NOW, '');
  const f = foot(h);
  // day one: henley has a level; held and none are restricted and missing
  assert.match(f[0].small, /1 of 3 venues included/);
  assert.match(f[0].small, /Missing: 2 no forecast/);
  assert.match(f[0].small, /2 under an official notice: read it first \(all also counted as missing\)/);
  // day four: held has a level but is restricted, so it is held, not counted as a level, and not missing
  assert.match(f[3].small, /2 under an official notice: read it first \(1 also counted as missing\)/);
  assert.doesNotMatch(f[3].small, /Missing: [^|]*2/);
  // the venue's own notice is still on its own row
  assert.equal((h.match(/<a href="spot\/held\/">[\s\S]*?<\/tr>/)[0].match(/Official notice: read it first/g) || []).length, 5);
  assert.match(h.match(/<a href="spot\/none\/">[\s\S]*?<\/tr>/)[0], /bd-all/);
});
