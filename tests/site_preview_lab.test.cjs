// The redesign's "Explore the evidence" (docs/RESEARCH-ON-THE-SITE-2026-11.md, item 1; docs/DESIGN.md, "The Research
// Lab, and its manner on the rest of the site", Places): the exhibits that hold a place's own record, each opened on it,
// from the keys in its own file; told so where none does; nothing for a place whose file has not been read.
//   node --test tests/site_preview_lab.test.cjs
process.env.TZ = 'Europe/London';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {prerender} = require(path.join(__dirname, '../scripts/prerender_preview.js'));

const GEN = '2026-11-24T13:21:00+00:00', DAYS = ['2026-11-24', '2026-11-25', '2026-11-26', '2026-11-27', '2026-11-28'];
const place = (id, extra = {}) => ({id, name: `Place ${id}`, kind: 'river', river: 'River Aire', area: 'Yorkshire', source: 'curated', lat: 53.9, lon: -1.8,
  detail_file: `spot/${id}.json`, upstream_summary: {overflows: 3}, location: {mode: 'river'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
  now: {label: 'low', risk: 0.02, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 3},
  days: DAYS.map(d => ({date: d, label: 'low', risk: 0.05, rain_48h_mm: 2, expected_spilling_overflows: 0.1, in_validated_season: false})), ...extra});

function built(spots, files) {
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-lab-'));
  try {
    fs.mkdirSync(path.join(site, 'data', 'spot'), {recursive: true}); fs.mkdirSync(path.join(site, 'data', 'upstream')); fs.mkdirSync(path.join(site, 'preview'));
    fs.writeFileSync(path.join(site, 'data', 'spots-lite.json'), JSON.stringify({generated_at: GEN, spots}));
    for (const [id, detail] of Object.entries(files)) fs.writeFileSync(path.join(site, 'data', 'spot', `${id}.json`), JSON.stringify(detail));
    return prerender(site, '');
  } finally { fs.rmSync(site, {recursive: true, force: true}); }
}

test('a place lists the exhibits that hold its record, each opened on it', () => {
  const out = built([place('bw-ukd1203-45625', {kind: 'lake', location: {mode: 'lake'}})],
    {'bw-ukd1203-45625': {id: 'bw-ukd1203-45625', contributors: [], lab: {lake: 'bw-ukd1203-45625', bw: 'ukd1203-45625', ws: 'windermere', lt: true, aw: 'ukd1203-45625'}}});
  const page = out.spots['bw-ukd1203-45625'], sec = page.slice(page.indexOf('id="lab-exhibits"'));
  // In the record's sheet since 8 December 2026, under its own h3: no tile of its own.
  assert.match(page, /<h3 id="labx-h">Explore the evidence<\/h3>/);
  assert.deepEqual([...sec.matchAll(/<small>Exhibit (\d)<\/small>/g)].map(m => m[1]), ['1', '2', '3', '4', '8', '9']);
  assert.match(sec, /href="lab\/lakes\/"/);
  assert.match(sec, /href="lab\/algae-weather\/#lake=ukd1203-45625"/);
  assert.match(sec, /href="lab\/lake-from-space\/#lake=bw-ukd1203-45625"/);
  assert.match(sec, /href="lab\/pollution\/#spot=bw-ukd1203-45625"/);
  assert.match(sec, /href="lab\/forecasts\/#bw=ukd1203-45625"/);
  assert.match(sec, /href="lab\/workspace\/#c=windermere&amp;spot=bw-ukd1203-45625"/);
  assert.match(sec, /The rivers joining its 3 overflows to it/);
  assert.match(sec, /Not a toxin measurement\./);
  assert.match(sec, /It changes nothing in this forecast\. <a href="lab\/">All eleven exhibits<\/a> · <a href="research\.html">Research and data<\/a><\/p>/);
  const rec = page.indexOf('id="record"');
  assert.ok(rec > page.indexOf('id="answer-h"') && page.indexOf('id="lab-exhibits"') > rec && page.indexOf('id="lab-exhibits"') < page.indexOf('id="place"'),
    'inside the record\'s sheet, never above the answer');
  // Its id is its own: "evidence" is the record's "What the level rests on" (evidence.js), and a link to one must not land on the other.
  assert.doesNotMatch(fs.readFileSync(path.join(__dirname, '../src/dipcast/site/evidence.js'), 'utf8'), /id="lab-exhibits"/);
  assert.equal(page.split('id="lab-exhibits"').length, 2);
});

test('a lake with algae checks gets a Research Lab tile that leads with them, the satellite pass under, and the exhibits move into its sheet', () => {
  const lab = {lake: 'bw-ukd1203-45625', bw: 'ukd1203-45625', ws: 'windermere', lt: true, aw: 'ukd1203-45625',
    sat: {date: '2026-09-30', ndci: -0.04, exp: false}, checks: [23, 125, '2020', '2026'], samples: [57, 3]};
  const out = built([place('bw-ukd1203-45625', {kind: 'lake', location: {mode: 'lake'}})],
    {'bw-ukd1203-45625': {id: 'bw-ukd1203-45625', contributors: [], lab}});
  const page = out.spots['bw-ukd1203-45625'];
  const tile = page.slice(page.indexOf('data-sec="lab"'), page.indexOf('id="place"'));
  assert.match(tile, /<h2 id="labx-h"><button type="button" class="sec-h"[^>]*>Research Lab<\/button><\/h2>/);
  assert.match(tile, /<span class="fig-k">Algae checks<\/span><span class="fig">23<small>of 125<\/small><\/span><span class="say">Visits when the Environment Agency's sampler saw algae, 2020 to 2026\.<\/span>/);
  assert.match(tile, /<span class="say sub">Last clear satellite pass: 30 Sept? \(how green the water looked, not a toxin test\)\.<\/span>/);
  assert.match(tile, /Last clear pass 30 Sept?: index −0\.04, on a scale from −1 to 1\./);
  assert.match(tile, /The Environment Agency&#39;s sampler saw algae on 23 of 125 visits, 2020 to 2026\./);
  assert.match(tile, /57 E\. coli samples here, 3 over 900/);
  assert.equal(page.split('id="lab-exhibits"').length, 2, 'once: in the tile, not also in the record');
  assert.ok(page.indexOf('data-sec="record"') < page.indexOf('data-sec="lab"') && page.indexOf('data-sec="lab"') < page.indexOf('id="place"'));
});

test('checks and no pass: no satellite line; a pass and no checks leads with its date; a river keeps the exhibits in the record', () => {
  const out = built([place('l', {kind: 'lake'}), place('p', {kind: 'lake'}), place('r')],
    {l: {id: 'l', lab: {aw: 'x', checks: [0, 65, '2024', '2026']}}, p: {id: 'p', lab: {lake: 'p', sat: {date: '2026-11-22', ndci: 0.1, exp: true}}},
     r: {id: 'r', lab: {bw: 'x', samples: [10, 2]}}});
  assert.match(out.spots.l, /<span class="fig-k">Algae checks<\/span><span class="fig">0<small>of 65<\/small><\/span>/);
  assert.doesNotMatch(out.spots.l, /say sub/);
  assert.match(out.spots.p, /<span class="fig-k">Satellite, last clear pass<\/span><span class="fig words">22 Nov<\/span><span class="say">How green the water looked from space, outside May to September, so experimental\. Not a test for algae toxins\.<\/span>/);
  assert.doesNotMatch(out.spots.r, /data-sec="lab"/);
  assert.match(out.spots.r, /<h3 id="labx-h">Explore the evidence<\/h3>/);
  assert.match(out.spots.r, /10 E\. coli samples here, 2 over 900/);
});

test('a place whose overflows exhibit 2 never traced (the Scotland trial) is not sent to it', () => {
  const out = built([place('scot')], {scot: {id: 'scot', lab: {op: false}}});
  assert.doesNotMatch(out.spots.scot, /lab\/pollution\//);
  assert.match(out.spots.scot, /No Research Lab exhibit holds a record for this spot yet\./);
});

test('a place no exhibit holds is told so, and one with no overflow upstream has no exhibit 2', () => {
  const out = built([place('quiet', {upstream_summary: {overflows: 0}, days: []})], {quiet: {id: 'quiet'}});
  assert.match(out.spots.quiet, /No Research Lab exhibit holds a record for this spot yet\./);
  assert.doesNotMatch(out.spots.quiet, /<small>Exhibit/);
});

test('every page carries the site\'s one list of foot links', () => {
  const out = built([place('a')], {a: {id: 'a'}});
  for (const page of [out.home, out.spots.a]) {
    const line = page.match(/<p class="foot-links">(.*?)<\/p>/s)[1];
    assert.deepEqual([...line.matchAll(/<a [^>]*>([^<]*)<\/a>/g)].map(m => m[1]), ['About SwimSignal', 'How accurate is it?', 'For organisations',
      'Feedback', 'Terms of use', 'Privacy', 'Source code']);   // cut from 12 on 8 December 2026
  }
});

test('the opening no longer says where the places listed stop: the search and the map find every bathing water', () => {
  const out = built([place('a')], {a: {id: 'a'}});
  assert.doesNotMatch(out.home, /coverage-line/);   // 8 December 2026; a search that finds nothing still links the official sources
});

test('exhibits 5 and 6 lead with the place\'s samples and the spread of its overflows\' weight', () => {
  const out = built([place('a'), place('b'), place('c')], {
    a: {id: 'a', lab: {sg: [80, 0, '2023', '2026'], lg: [16, 0.15]}},
    b: {id: 'b', lab: {sg: [0, 59, '2023', '2026'], lg: [1, 1]}},
    c: {id: 'c', lab: {sg: [0, 0, '2023', '2026']}}});
  assert.deepEqual([...out.spots.a.matchAll(/<small>Exhibit (\d)<\/small>/g)].map(m => m[1]), ['2', '5', '6']);
  assert.match(out.spots.a, /href="lab\/sampling\/#spot=a"[^]*?80 Environment Agency samples here, 2023 to 2026\./);
  assert.match(out.spots.a, /href="lab\/overflow-ledger\/#spot=a"[^]*?The forecast counts 16 overflows here; the largest carries 15% of their summed weight\./);
  assert.match(out.spots.b, /59 samples here from a local group, 2023 to 2026, none from the Environment Agency\./);
  assert.match(out.spots.b, /The forecast counts one overflow here, so all of its weight rests on it\./);
  assert.match(out.spots.c, /No lab samples held here, 2023 to 2026: one of the gaps\./);
});

test('a river place with its own Lab result gets the tile: the test on its past samples first, else the samples held, else the overflows counted', () => {
  const out = built([place('t'), place('h'), place('z'), place('c'), place('q'), place('k', {kind: 'lake'})], {
    t: {id: 't', lab: {bw: 'x', samples: [57, 17, 9, 8, 11], sg: [80, 0, '2023', '2026'], lg: [16, 0.15]}},
    h: {id: 'h', lab: {bw: 'y', samples: [16, 0, 0, 0, 0], sg: [80, 12, '2023', '2026']}},
    z: {id: 'z', lab: {sg: [0, 0, '2023', '2026']}},
    c: {id: 'c', lab: {lg: [1, 1]}},
    q: {id: 'q', lab: {ws: 'w'}},
    k: {id: 'k', lab: {sg: [80, 0, '2023', '2026'], lg: [4, 0.5]}}});
  const tile = id => { const p = out.spots[id]; return p.slice(p.indexOf('data-sec="lab"'), p.indexOf('id="place"')); };
  // Exhibit 3: how the estimate did on this place's own samples, in hindsight, and never called today's water.
  assert.match(tile('t'), /<span class="fig-k">Forecast checked here<\/span><span class="fig">9<small>of 17 flagged<\/small><\/span><span class="say">Of 17 past samples over 900 E\. coli here, the estimate rebuilt afterwards would have flagged 9 and missed 8\.<\/span><span class="say sub">11 false alarms in 40 samples under 900\. A test of the estimate on past days, not of today's water\.<\/span>/);
  assert.equal(out.spots.t.split('id="lab-exhibits"').length, 2, 'the exhibits move into the tile\'s sheet');
  assert.doesNotMatch(out.spots.t, /<h3 id="labx-h">/);
  // No sample over 900 here: nothing to flag or miss, so the samples held lead instead.
  assert.match(tile('h'), /<span class="fig-k">Lab samples here<\/span><span class="fig">80<\/span><span class="say">Environment Agency samples taken here, 2023 to 2026, and 12 from a local group\.<\/span>/);
  assert.match(tile('z'), /<span class="fig words">None<\/span><span class="say">No lab samples held here, 2023 to 2026\. This place is one of the gaps the Research Lab maps\.<\/span>/);
  assert.match(tile('c'), /<span class="fig-k">Overflows the forecast counts<\/span><span class="fig">1<\/span><span class="say">All of the weight rests on one overflow\. The model's own accounting, not a measurement\.<\/span>/);
  // No per-place result: no tile, and the exhibits stay in the record. A lake keeps its own rule (a pass or checks).
  assert.doesNotMatch(out.spots.q, /data-sec="lab"/);
  assert.doesNotMatch(out.spots.k, /data-sec="lab"/);
  for (const id of ['t', 'h', 'z', 'c']) assert.doesNotMatch(tile(id), /\b(safe|clean|clear to swim)\b/i);
});
