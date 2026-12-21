// The hard cases in tests/qa/scenarios.cjs, drawn by the pages' own code (preview/app.js, PVBuilt), with no browser.
// These hold what a swimmer must never be told wrongly. The browser checks are tests/qa/run.mjs.
//   node --test tests/site_qa_scenarios.test.cjs
process.env.TZ = 'Europe/London';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { prerender } = require('../scripts/prerender_preview.js');
const { withScenarios } = require('./qa/scenarios.cjs');

const ROOT = path.join(__dirname, '..');
const DOC = withScenarios();

// The pages as the build draws them: scripts/prerender_preview.js runs preview/app.js in Node on a data folder.
const dir = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'qa-'));
fs.mkdirSync(path.join(dir, 'data'));
fs.writeFileSync(path.join(dir, 'data/spots-lite.json'), JSON.stringify(DOC));
const built = prerender(dir, '');
fs.rmSync(dir, { recursive: true, force: true });
const page = id => { const h = built.spots[id]; assert.ok(h, `${id} was not drawn`); return h; };
const text = html => html.replace(/<svg[\s\S]*?<\/svg>/g, ' ').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');

test('every scenario draws a page with its own name', () => {
  for (const s of DOC.spots.filter(s => s.id.startsWith('qa-'))) assert.ok(text(page(s.id)).includes(s.name), s.id);
});

test('an official restriction comes before a low forecast, and the two are kept apart', () => {
  const t = text(page('qa-restricted'));
  const advice = t.indexOf('Advice against bathing: pollution incident'), level = t.indexOf('Low risk');
  assert.ok(advice > -1, 'the notice is shown');
  assert.ok(level === -1 || advice < level, 'the notice is above the level');
});

test('no page says the water is safe to swim in', () => {
  for (const [id, html] of Object.entries(built.spots)) assert.doesNotMatch(text(html), /\b(is|are|looks?) safe\b|\bsafe to swim\b(?!\?)|\bwater is clean\b/i, id);
});

test('silent monitors are never reported as no spills', () => {
  assert.doesNotMatch(text(page('qa-blind')), /None spilling|Not spilling at the last poll/);
});

test('a stale gauge reading is not given as the current level', () => {
  assert.doesNotMatch(text(page('qa-stale-gauge')), /River level (Low|Usual level|High|Very high)\b/);
});

test('days with no forecast stay without one, and later high days are still shown', () => {
  const t = text(page('qa-late-high'));
  assert.match(t, /[Nn]o forecast/);
  assert.match(page('qa-late-high'), /lv-veryhigh/);
});
