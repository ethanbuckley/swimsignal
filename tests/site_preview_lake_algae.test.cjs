// The blue-green algae section of a lake's page (docs/LAKE-ALGAE-OUTLOOK-2026-12.md): the words that must hold.
const test = require('node:test'), assert = require('node:assert'), fs = require('node:fs'), path = require('node:path');
const src = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/app.js'), 'utf8');
const block = src.slice(src.indexOf('const isLake = s =>'), src.indexOf('const placeSec = (s, html) =>'));
const make = (advised) => new Function('P', 'esc', 'num', 'today', 'algaeAge', `${block}; return { algaeHtml, algaeSaid, tenths };`)(
  { isNil: v => v === null || v === undefined, shortDate: d => d, official: () => advised ? { restricts: true } : null },
  String, String, () => '2027-07-01', a => (Date.parse('2027-07-01') - Date.parse(a.date)) / 864e5);
const spot = { kind: 'lake', area: 'Midlands', algae: { date: '2027-06-24', phrase: 'none seen', n_seen: 0, n_checks: 8, season: 2027 },
  algae_outlook: { date: '2027-07-01', chance: 0.02 } };

test('a low chance is never zero and never says the lake is clear', () => {
  const html = make(false).algaeHtml(spot);
  assert.match(html, /fewer than 1 in 10/);
  assert.match(html, /does not mean there is no blue-green algae/);
  assert.doesNotMatch(html, /algae-free|clear of algae|safe to swim|low risk/i);
});

test('no chance beside official advice, on another day, or at a river', () => {
  assert.doesNotMatch(make(true).algaeHtml(spot), /in 10/);
  assert.doesNotMatch(make(false).algaeHtml({ ...spot, algae_outlook: { date: '2027-06-30', chance: 0.4 } }), /in 10/);
  assert.equal(make(false).algaeHtml({ ...spot, kind: 'river' }), '');
});

test('Scotland is sent to the app and not to the Environment Agency', () => {
  const html = make(false).algaeHtml({ kind: 'lake', area: 'Scotland' });
  assert.match(html, /SEPA/);
  assert.doesNotMatch(html, /0800/);
  assert.match(html, /That does not mean there is none/);
});

test('a closed tile says when the last check is too old to speak for today', () => {
  const said = date => make(false).algaeSaid({ kind: 'lake', algae: { date, phrase: 'none seen' } });
  assert.match(said('2027-06-17'), /Last check, 2027-06-17: none seen\./, 'two weeks old: still counted in the level');
  assert.match(said('2027-06-16'), /Old check, 2027-06-16: none seen\. It says nothing about today\./);
});
