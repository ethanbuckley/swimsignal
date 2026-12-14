// The rain at a place is said one way: "in the 2 days to midday" (docs/DESIGN.md, "The rain's window said one way",
// 12 December 2026). The beach pages said "In the 2 days to midday on 12 Dec." while the app said "in the 48 hours to
// midday" for the same figure. No line about rain in the site's scripts, the earlier app's page or the prose pages may
// say its window as 48 hours again. Comments are skipped: they describe the data (rain_48h_mm), not what a reader sees.
//   node --test tests/site_rain_words.test.cjs
process.env.TZ = 'Europe/London';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const SRC = path.join(__dirname, '../src/dipcast');
const SITE = path.join(SRC, 'site'), PAGES = path.join(SRC, 'pages');
const L = require(path.join(SITE, 'levels.js')), EA = require(path.join(SITE, 'eatoday.js'));
Object.assign(globalThis, L, EA);   // model.js uses the two files' names as globals, as in the page
const M = require(path.join(SITE, 'preview/model.js'));

// A window of 48 hours in words: "48 hours", "48 h", "48&nbsp;h", "48 h". Not the field name rain_48h_mm.
const HOURS48 = /\b48(?: |&nbsp;|\\u00a0| )(?:h\b|hours?\b)/;
// Lines about rain that keep "48 hours" on purpose, because they are not the figure a place shows: a window before a
// sample's own time, a test rule or a model input on the accuracy and methods pages, and another body's advice.
const OTHER_WINDOW = [
  /"After rain" means more than 10 mm in the 48 hours before the sample/,         // sampling-planner.html: to the sample's time
  /DAERA advises against bathing during heavy rain and for up to 48 hours after it/,   // coverage.html: DAERA's advice
  /Its other inputs are the rain at the spot in the 48 hours and the 24 hours before midday/,   // methods.html: model inputs
  /a rule of more than 10 mm of rain in 48 hours scored/, /A rule: more than 10 mm of rain in 48 hours/,   // methods.html: test rule
  /SwimSignal adds the rainfall up over 24 and 48 hours and uses it in its models/,   // terms.html: model inputs
  /the naive competitor: rain at the site in the previous 48 h\./,                  // verification.html: test rule
  /rain_48h:'Rain, previous 48 h'/, /'\(t − 48 h, t\], at least 90% finite'/,      // verification.html: model input, its window
  /on wet days \(48 h rain ≥ 10 mm\)/];                                            // verification.html: test rule

const files = () => [
  ...fs.readdirSync(SITE).filter(f => /\.(js|html)$/.test(f)).map(f => path.join(SITE, f)),
  ...fs.readdirSync(path.join(SITE, 'preview')).filter(f => /\.(js|html)$/.test(f)).map(f => path.join(SITE, 'preview', f)),
  ...fs.readdirSync(PAGES).filter(f => /\.html$/.test(f)).map(f => path.join(PAGES, f))];
// A file's lines as a reader could meet them: a "/* ... */" or "<!-- ... -->" comment over any number of lines is
// blanked, and so are a whole-line "//" comment and a trailing "// ..." after code. A URL's "://" is kept, since its
// slashes follow a colon.
const spokenLines = text => { let shut = null;
  return text.split('\n').map(line => { let out = '', rest = line;
    while (rest) {
      if (shut) { const k = rest.indexOf(shut); if (k < 0) { rest = ''; break; } rest = rest.slice(k + shut.length); shut = null; continue; }
      const m = rest.match(/\/\*|<!--/); if (!m) { out += rest; break; }
      out += rest.slice(0, m.index); rest = rest.slice(m.index + m[0].length); shut = m[0] === '/*' ? '*/' : '-->';
    }
    return /^\s*\/\//.test(out) ? '' : out.replace(/(^|[\s;,)}])\/\/ .*$/, '$1'); }); };

test('no line about rain says its window as 48 hours', () => {
  const found = [];
  for (const f of files()) {
    spokenLines(fs.readFileSync(f, 'utf8')).forEach((s, i) => {
      if (!/rain/i.test(s) || !HOURS48.test(s) || OTHER_WINDOW.some(r => r.test(s))) return;
      // A line can carry both rain and another window (a spill's 48 hours); only a 48 hours beside the rain counts.
      const near = s.match(/.{0,90}\b48(?: |&nbsp;|\\u00a0| )(?:h\b|hours?\b).{0,40}/g) || [];
      if (near.some(t => /rain|midday/i.test(t))) found.push(`${path.relative(SRC, f)}:${i + 1}`);
    });
  }
  assert.deepEqual(found, []);
});

test("the app's Rain tile says the 2 days to midday, as the beach pages do", () => {
  const day = '2026-12-12', gen = '2026-12-12T13:00:00+00:00', now = Date.parse('2026-12-12T14:00:00Z');
  const s = {id: 'neidpath', name: 'Neidpath, Peebles', kind: 'river', river: 'River Tweed', area: 'Scotland', source: 'curated',
    lat: 55.65, lon: -3.22, upstream_summary: {overflows: 3}, location: {mode: 'river'}, assumptions: {max_upstream_km: 60, recent_spill_hours: 48},
    now: {label: 'low', risk: 0.02, discharging_upstream: 0, recent_upstream: 0, monitored_upstream: 3},
    days: [{date: day, label: 'low', risk: 0.05, rain_48h_mm: 6, expected_spilling_overflows: 0.1, in_validated_season: false}]};
  const d = M.prepare({generated_at: gen, build: {}, spots: [s]}, now);
  const rain = M.answer(s, day, d, now).conditions.find(c => c.k === 'Rain');
  assert.deepEqual([rain.v, rain.note], ['6 mm', 'in the 2 days to midday']);
  const pic = M.pictureOf(s, day, d, now);
  assert.equal(pic.caption, 'Pollution risk each day, and rain in the 2 days to midday.');
});
