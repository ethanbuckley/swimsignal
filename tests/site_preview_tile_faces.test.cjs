// A place's tiles lead with a figure (docs/DESIGN.md, "Every tile leads with a figure", 9 December 2026): the record
// with this month's spill days upstream, the place with its rating or who can swim, and, where neither is held, the
// sheet's own words rather than a fixed sentence about what the tile holds. And the two faults found beside them: the
// tile rules reached the journal's form and headings, which share the class "sec", so "Log a swim" opened an empty
// heading and a heading's click layer covered the top of the Saved page.
'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {prerender} = require('../scripts/prerender_preview.js');

const SITE = path.join(__dirname, '../src/dipcast/site');
const CSS = fs.readFileSync(path.join(SITE, 'preview/preview.css'), 'utf8');
const JS = fs.readFileSync(path.join(SITE, 'preview/app.js'), 'utf8');
const BUILT = '2026-11-29T22:45:00+00:00';
const DAYS = ['2026-11-29', '2026-11-30', '2026-12-01', '2026-12-02', '2026-12-03'];
const MONTH = new Date(Date.parse(BUILT)).toLocaleDateString('en-GB', {month: 'long'});   // the page's own clock: the build's

const spot = (extra = {}) => ({id: 'wharfe-test', name: 'River Wharfe, a test reach', kind: 'river', river: 'River Wharfe', source: 'curated',
  lat: 53.93, lon: -1.82, upstream_summary: {overflows: 12}, location: {mode: 'river'}, now: {label: 'low', discharging_upstream: 0, monitored_upstream: 12},
  contributors: [], assumptions: {max_upstream_km: 60, recent_spill_hours: 48}, flood_alerts: [], flow_state: null,
  weather: {days: DAYS.map(date => ({date, tmax: 8, sunrise: '07:40', sunset: '16:00'}))},
  days: DAYS.map(date => ({date, risk: 0.03, label: 'low', rain_48h_mm: 3})), ...extra});
const SEASONAL = {years: [2024, 2025], overflows: 12, covered_min: 12, days: [62, 57, 62, 60, 62, 60, 62, 62, 60, 62, 60, 62],
  spill: [57, 54, 46, 23, 22, 12, 17, 12, 33, 33, 36, 51]};

function place(s, detail = {}) {
  const site = fs.mkdtempSync(path.join(os.tmpdir(), 'pv-faces-'));
  try {
    for (const d of ['data/upstream', 'data/spot', 'preview']) fs.mkdirSync(path.join(site, d), {recursive: true});
    fs.writeFileSync(path.join(site, 'data', 'spots-lite.json'), JSON.stringify({generated_at: BUILT, build: {live_feeds: {polled_at: '2026-11-29 22:40:00+00:00'}}, spots: [{...s, detail_file: `spot/${s.id}.json`}]}));
    fs.writeFileSync(path.join(site, 'data', 'spot', `${s.id}.json`), JSON.stringify({id: s.id, contributors: [], ...detail}));
    fs.writeFileSync(path.join(site, 'data', 'upstream', `${s.id}.json`), JSON.stringify({id: s.id, overflows: []}));
    fs.writeFileSync(path.join(site, 'preview', 'hero-photos.json'), '{}');
    return prerender(site, '').spots[s.id];
  } finally { fs.rmSync(site, {recursive: true, force: true}); }
}
// A tile's face: what is under its heading while it is shut.
const face = (html, k) => { const m = html.match(new RegExp(`data-sec="${k}"[^>]*>[\\s\\S]*?<p class="sec-said">([\\s\\S]*?)</p><div class="sec-body">`)); return m ? m[1] : null; };
const words = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

test('the record leads with this month\'s spill days upstream, the twelve months drawn, in the built page too', () => {
  const f = face(place(spot(), {seasonal: SEASONAL}), 'record');
  const m = new Date(Date.parse(BUILT)).getMonth();
  assert.ok(f, 'the record has a face');
  assert.match(words(f), new RegExp(`^Spill days upstream in ${MONTH} ${SEASONAL.spill[m]} of ${SEASONAL.days[m]} days`));
  assert.equal((f.match(/<i[ >]/g) || []).length, 12, 'twelve columns');
  assert.equal((f.match(/<i class="on"/g) || []).length, 1, 'this month marked once');
  assert.match(words(f), /2024 to 2025\. Fewest in (June|August): 12 of 6[02]\./);
  assert.ok(!/What the level rests on, what has happened here before/.test(f), 'not the fixed sentence');
});

test('the record falls back to the last sample, then to what the sheet says is not held', () => {
  const sampled = face(place(spot({lab_sample: {taken_at: '2026-09-20T10:00:00Z', ecoli: 120}, ecoli_typical: {samples: 80, first_year: 2012, last_year: 2025, over_line: 3}})), 'record');
  assert.match(words(sampled), /^E\. coli at the last sample, .*20 Sept?\b.* 120 per 100 ml 3 of 80 samples from 2012 to 2025 were over 900\.$/);
  const none = face(place(spot({upstream_summary: {overflows: 0}}), {seasonal: {none: true}}), 'record');
  assert.equal(words(none), 'On record here No samples, algae checks or spill history');
  const scot = face(place(spot({sepa: {rating: {value: 'Good', year: 2026}, page: 'https://www2.sepa.org.uk/'}})), 'record');
  assert.equal(words(scot), "Spill history upstream Not held for this place SEPA's own lab samples are on its page.", 'never "no samples" where SEPA holds them');
});

test('the place leads with its rating on the four grades, else who can swim, else that nobody has checked', () => {
  const rated = face(place(spot({classification: {class: 'Good', year: 2026}}), {guide: {checked: '2026-10-03', how: 'desk', facts: [
    {topic: 'rules', status: 'confirmed', text: 'Swim only in the lifeguarded area. The lake is closed in winter.'}]}}), 'place');
  assert.match(words(rated), /^Bathing water rating, 2026, by the Environment Agency Good Poor Sufficient Good Excellent Swim only in the lifeguarded area\.$/);
  assert.equal((rated.match(/class="seg on"/g) || []).length, 1, 'one grade marked');
  const ruled = face(place(spot(), {guide: {facts: [{topic: 'parking', status: 'confirmed', text: 'Pay and display.'},
    {topic: 'rules', status: 'confirmed', text: 'Swimming is allowed on the lake, except near the weir. Boats too.'}]}}), 'place');
  assert.equal(words(ruled), 'Who can swim Swimming is allowed on the lake, except near the weir. 2 notes on parking, who can swim.', 'a whole sentence, never a clause');
  const long = face(place(spot(), {guide: {facts: [{topic: 'rules', status: 'confirmed', text: `${'A very long sentence about the council and the land it owns '.repeat(2)}here.`}]}}), 'place');
  assert.match(words(long), /^Getting there and getting in 1 note Who can swim\.$/, 'a sentence too long for a tile is left to the sheet');
  const suggested = face(place(spot(), {guide: {facts: [{topic: 'rules', status: 'suggested', text: 'Swimming is allowed.'}]}}), 'place');
  assert.ok(!/Swimming is allowed\./.test(words(suggested).split(' 1 note')[0].replace('Getting there and getting in', '')), 'a swimmer\'s unchecked suggestion is never the headline');
  const bare = face(place(spot()), 'place');
  assert.equal(words(bare), 'Who can swim Not checked here A listing is not a right to swim or a check that it is allowed.');
});

test('no lookbehind in the page script: Safari before 16.4 refuses one and stops the whole script', () => {
  assert.ok(!/\(\?<[=!]/.test(JS));
});

test('the tile rules reach only the tiles: the journal\'s form and headings share the class "sec"', () => {
  // Every rule for a shut or open tile names the tile by data-sec, which only foldSec gives (app.js).
  for (const rule of CSS.match(/[^{}]*section(?:\.[a-z-]+)*\.sec(?![\w-])[^{}]*\{/g) || []) {
    for (const sel of rule.replace(/\{$/, '').split(',')) if (/section(?:\.[a-z-]+)*\.sec(?![\w-])/.test(sel)) assert.match(sel, /\.sec\[data-sec\]/, sel.trim());
  }
  // The layer that makes a whole tile its button, and the chevron, belong to the tile's button alone: on the journal's
  // or Water-wise's heading the layer covered the top of the Saved page ("Find a place", "What turning alerts on sends").
  assert.ok(!/(^|[\s,{}])\.sec-h::(before|after)/m.test(CSS), 'a bare .sec-h::before or ::after');
  assert.match(CSS, /button\.sec-h::before \{ content: ""; position: absolute; inset: 0;/);
  for (const q of JS.match(/'section\.sec[^']*'/g) || []) assert.match(q, /^'section\.sec\[data-sec\]/, q);
});

test('the journal\'s form is not a tile: shut tiles hide their contents, the form must not', () => {
  // A section the journal draws (journal.js: class "sec tile jn-box") inside Your swims has no data-sec.
  const jn = fs.readFileSync(path.join(SITE, 'journal.js'), 'utf8');
  assert.match(jn, /<section class="sec tile jn-box" id="jn-box"/);
  assert.match(CSS, /@media screen \{ \.place section\.sec\[data-sec\]:not\(\.open\) > :not\(h2\):not\(\.sec-said\) \{ display: none; \} \}/);
});
