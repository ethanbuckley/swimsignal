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

const sheet = (out, id) => { const p = out.spots[id], a = p.indexOf('data-sec="lab"'); return a < 0 ? '' : p.slice(a, p.indexOf('</section>', a)); };
const asked = h => [...h.matchAll(/<div class="q" data-q="(\w+)">/g)].map(m => m[1]);

test('a lake is given the questions its record answers, each opened on it, with what each cannot say', () => {
  const lab = {lake: 'bw-ukd1203-45625', bw: 'ukd1203-45625', ws: 'windermere', lt: true, aw: 'ukd1203-45625', lg: [3, 0.6, 1], sg: [57, 0, '2023', '2026'],
    sat: {date: '2026-11-22', ndci: 0.1, exp: true}, checks: [23, 125, '2020', '2026'], samples: [57, 3, 0, 3, 0]};
  const out = built([place('bw-ukd1203-45625', {kind: 'lake', location: {mode: 'lake'}})], {'bw-ukd1203-45625': {id: 'bw-ukd1203-45625', contributors: [], lab}});
  const page = out.spots['bw-ukd1203-45625'], h = sheet(out, 'bw-ukd1203-45625');
  assert.deepEqual(asked(h), ['test', 'algae', 'space', 'weights', 'held', 'spills', 'unseen']);   // no travel question at a lake
  for (const href of ['lab/lakes/', 'lab/algae-weather/#lake=ukd1203-45625', 'lab/lake-from-space/#lake=bw-ukd1203-45625', 'lab/pollution/#spot=bw-ukd1203-45625',
    'lab/forecasts/#bw=ukd1203-45625', 'lab/workspace/#c=windermere&amp;spot=bw-ukd1203-45625', 'lab/sampling/#spot=bw-ukd1203-45625']) assert.ok(h.includes(`href="${href}"`), href);
  assert.match(h, /saw algae on 23 of 125 visits, 2020 to 2026\.<\/p><p class="q-limit">What the sampler saw on the day, not a test for toxins\./);
  assert.match(h, /taken on 22 Nov, outside May to September, so it is experimental\./);
  assert.match(h, /It cannot tell harmful algae from harmless, or show the water today\./);
  assert.match(h, /It does not change the forecast for this spot\. <a href="lab\/">All our research<\/a>/);
  assert.match(h, /answered for this spot\./);
  assert.doesNotMatch(page, /Exhibit \d/);
  assert.equal(page.split('id="lab-exhibits"').length, 2);
  assert.ok(page.indexOf('id="answer-h"') < page.indexOf('data-sec="lab"') && page.indexOf('data-sec="record"') < page.indexOf('data-sec="lab"'), 'after the record, never above the answer');
});

test('a river leads with the test of the E. coli model, never told as a test of the spill forecast', () => {
  const out = built([place('t'), place('h')], {
    t: {id: 't', lab: {bw: 'x', samples: [57, 17, 9, 8, 11], sg: [80, 0, '2023', '2026'], lg: [16, 0.15, 4]}},
    h: {id: 'h', lab: {bw: 'y', samples: [16, 0, 0, 0, 0], sg: [80, 12, '2023', '2026']}}});
  const h = sheet(out, 't');
  assert.deepEqual(asked(h), ['test', 'weights', 'held', 'travel']);
  assert.equal(h.split('<span class="q-dots"')[1].split('</span>')[0].match(/<i/g).length, 17, 'a dot for each high reading');
  assert.match(h, /17 of 57 lab samples here were over 900 E\. coli per 100 ml\. Worked out again afterwards, the model would have identified 9 and missed 8\. It would also have raised 11 false alarms\./);
  assert.match(h, /It is not a test of the sewage spill forecast, and it says nothing about today&#39;s water\./);
  assert.deepEqual(asked(sheet(out, 'h')), ['held'], 'no high reading here: nothing to identify');
  assert.match(sheet(out, 'h'), /80 from the Environment Agency, 2023 to 2026, and 12 from a local group\./);
});

test('Upstream carries the one finding about its overflows: the model\'s weighting, never their pollution, and no arrival time', () => {
  const out = built([place('a', {upstream_summary: {overflows: 59}}), place('b'), place('scot'), place('old')], {
    a: {id: 'a', lab: {sg: [0, 0, '2023', '2026'], lg: [59, 0.1, 7]}}, b: {id: 'b', lab: {lg: [1, 1, 1]}},
    scot: {id: 'scot', lab: {op: false}}, old: {id: 'old', lab: {lg: [16, 0.15]}}});
  const h = sheet(out, 'a');
  assert.match(h, /Seven of the 59 overflows upstream that the model counts carry at least half of the weight in this forecast\./);
  assert.match(h, /What each one actually adds to pollution here is unknown\./);
  assert.match(h, /None that we hold, 2023 to 2026\./);
  assert.match(h, /do not use it to time a swim/);
  assert.doesNotMatch(h, /\d+ hours|matter most/);
  assert.match(sheet(out, 'b'), /One upstream overflow carries all of our model&#39;s weighting here\./);
  assert.equal(sheet(out, 'scot'), '', 'a place whose overflows were never traced has no research to show');
  assert.equal(sheet(out, 'old'), '', 'a file written before the half was worked out says nothing of it');
  for (const id of ['a', 'b']) assert.doesNotMatch(sheet(out, id), /\bsafe\b|clear to swim/i);
  // The line itself is on the tile, whose river is not read in this test.
  const JS = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/app.js'), 'utf8');
  assert.match(JS, /actual effect on the water here is not known\.<\/span><a href="\$\{esc\(labPath\(s\)\)\}">Explore the river network<\/a>/);
  assert.match(JS, /\$\{dots\}\$\{labUpstream\(s\)\}`;/);
});

test('a place the research holds nothing about has no research row', () => {
  const out = built([place('quiet', {upstream_summary: {overflows: 0}, days: []})], {quiet: {id: 'quiet'}});
  assert.doesNotMatch(out.spots.quiet, /lab-exhibits/);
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

test('Back from a research page finds the link that was followed, and its sheet', () => {
  // 22 December 2026: it opened the place at its top with the sheet shut, at three places on a phone and a laptop.
  const JS = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/app.js'), 'utf8');
  assert.match(JS, /if \(a && a\.closest\('\.labx, \.found'\)\) keepLeft\(a\);/);
  assert.match(JS, /nav\.type !== 'back_forward'\) return;/);
  assert.match(JS, /syncSoon\(\); returnToLeft\(\);/);
});
