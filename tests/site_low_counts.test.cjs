// One rule for every "at low risk" count that helps choose a place (index.html, lowOn and lowToChoose; plan.js,
// planAreas): low on the day shown, and no official advice restricting swimming. On 31 Oct 2026 the day strip said
// 54 and the area lines and the list summary 55, because Frensham Great Pond (low for sewage, EA advice against
// bathing for harmful algae) was counted in some and not others. The summary keeps the forecast's own tally and says
// how many of its low spots are under such advice. node --test tests/site_low_counts.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const { join } = require('node:path');

const SITE = join(__dirname, '../src/dipcast/site');
const DATES = ['2026-10-26', '2026-10-27', '2026-10-28', '2026-10-29', '2026-10-30'];
const RISK = { low: 0.01, moderate: 0.2, high: 0.5 };
const PROFILE = 'https://environment.data.gov.uk/bwq/profiles/profile.html?site=ukj2310-11945';
const notice = { line: 'Environment Agency: advice against bathing (harmful algae) since 19 Jun 2026', publisher: 'Environment Agency',
  link: PROFILE, since: '2026-06-19', checked: '2026-10-26', state: 'checked', restricts: true };
const spot = (id, name, area, label, extra = {}) => ({ id, name, area, kind: 'lake', source: 'curated', lat: 51 + id.length / 10, lon: -1,
  upstream_summary: { overflows: 2 }, assumptions: { max_upstream_km: 15 }, location: { mode: 'lake' }, now: { label, discharging_upstream: 0 },
  contributors: [], days: DATES.map(date => ({ date, risk: RISK[label], label, expected_spilling_overflows: 0, rain_48h_mm: 1 })), ...extra });
const SPOTS = [
  spot('a', 'Ashford', 'Surrey', 'low'), spot('bb', 'Bray', 'Surrey', 'moderate'),
  spot('ccc', 'Frensham Great Pond', 'Surrey', 'low', { source: 'designated', classification: { class: 'excellent', year: 2025, url: PROFILE }, official: [notice] }),
  spot('dddd', 'Dart', 'Devon', 'low'), spot('eeeee', 'Exe', 'Devon', 'high'),
];

const src = (() => { const html = fs.readFileSync(join(SITE, 'index.html'), 'utf8');
  return html.slice(html.indexOf('<script>\n') + 9, html.lastIndexOf('</script>')).split('\n'); })();
const defs = names => names.map(n => { const i = src.findIndex(l => l.startsWith(`const ${n} =`) || l.startsWith(`function ${n}(`));
  assert.ok(i >= 0, `no ${n} in index.html`);
  let j = i + 1; while (j < src.length && /^[\s})\]+]/.test(src[j])) j++;
  return src.slice(i, j).join('\n'); }).join('\n');
const ctx = vm.createContext({ DATA: { generated_at: '2026-10-26T20:00:00Z', spots: SPOTS } });
for (const f of ['experience.js', 'levels.js']) vm.runInContext(fs.readFileSync(join(SITE, f), 'utf8'), ctx);
vm.runInContext(`setToday("${DATES[0]}");`, ctx);
vm.runInContext(fs.readFileSync(join(SITE, 'eatoday.js'), 'utf8'), ctx);
vm.runInContext(defs(['esc', 'VIEW', 'issued', 'mapLevel', 'mapWhen', 'listHeadline', 'noticeVerb', 'overview',
  'tone', 'lowEligible', 'lowOn', 'stripCount', 'LEVEL_WORDS', 'stripCell', 'lowToChoose', 'areaHead', 'areaFold']), ctx);
vm.runInContext(`VIEW.day = "${DATES[0]}";`, ctx);
const run = (f, ...a) => vm.runInContext(f, ctx)(...a);

test('the day strip, the area lines and the plan\'s areas give one count, leaving out the spot under advice', () => {
  const strip = run('lowOn', DATES[0]);
  assert.equal(strip, 2);   // Ashford and Dart; Frensham is low for sewage but under advice against bathing
  assert.equal(run('lowToChoose', SPOTS), strip);
  const areaCount = a => Number(run('areaFold', a, SPOTS.filter(s => s.area === a), () => '').match(/<span>(\d+) of \d+ at low risk<\/span>/)[1]);
  assert.equal(areaCount('Surrey') + areaCount('Devon'), strip);
  assert.match(run('areaHead', 'Surrey', SPOTS.filter(s => s.area === 'Surrey')), /, 1 at low risk</);
  // The planner's area suggestions (plan.js) count the same way.
  const P = require(join(SITE, 'plan.js'));
  // Each suggestion counts the plan it opens (every spot within its ring): here the two areas' rings do not overlap.
  const areas = P.planAreas(SPOTS, { day: DATES[0], kind: 'all' }, (a, b) => Math.abs(a[0] - b[0]) < 0.12 ? 1 : 999, 5);
  assert.equal(areas.reduce((t, a) => t + a.low, 0), strip);
});

test('the summary keeps the forecast\'s tally and says how many of its low spots are under advice', () => {
  const said = run('overview', SPOTS);
  // The first figure is the strip's: 3 low in the forecast's tally, less the 1 under advice (5 Nov 2026).
  assert.match(said, /: 2 low, and 1 more at low under official advice restricting swimming · 1 moderate · 1 high or very high/);
  assert.equal(3 - 1, run('lowOn', DATES[0]));
  // With no such spot, the summary says nothing of it.
  const plain = SPOTS.filter(s => !s.official);
  assert.doesNotMatch(run('overview', plain), /under official advice/);
});

// 12 Nov 2026: with spots saved the list's day strip counts them, by the same rule; a first visit counts every spot.
test('the list\'s day strip counts the saved spots once any is saved, and never a spot under advice as low', () => {
  vm.runInContext('var SAVED = new Set();', ctx);
  assert.equal(run('stripCount', DATES[0]), String(run('lowOn', DATES[0])));
  vm.runInContext('SAVED = new Set(DATA.spots.map(s => s.id));', ctx);
  assert.equal(run('stripCount', DATES[0]), `${run('lowOn', DATES[0])} of ${SPOTS.length}`);
  vm.runInContext('SAVED = new Set([DATA.spots[0].id]);', ctx);
  assert.match(run('stripCount', DATES[0]), /^[01] of 1$/);
  vm.runInContext('SAVED = new Set();', ctx);
  assert.match(fs.readFileSync(join(SITE, 'index.html'), 'utf8'), /<b>\$\{stripCount\(iso\)\}<\/b> <span class="nw">low risk<\/span>/);
});

// 17 Nov 2026: with one spot saved the strip gives that spot's level for the day, not "0 of 1 low risk".
test('with one spot saved the strip says its level; a low spot under advice, or no level, keeps the count', () => {
  const html = fs.readFileSync(join(SITE, 'index.html'), 'utf8');
  assert.match(html, /<span class="dd">\$\{stripCell\(iso\)\}<\/span>/);
  const cell = () => run('stripCell', DATES[0]).replace(/<[^>]+>/g, '');
  vm.runInContext('SAVED = new Set();', ctx);
  assert.equal(cell(), `${run('lowOn', DATES[0])} low risk`);
  vm.runInContext('SAVED = new Set(DATA.spots.map(s => s.id));', ctx);
  assert.equal(cell(), `${run('lowOn', DATES[0])} of ${SPOTS.length} low risk`);
  for (const s of SPOTS) {
    ctx.one = s.id;
    vm.runInContext('SAVED = new Set([one]);', ctx);
    const l = run('dayLevel', s, DATES[0]), words = { low: 'Low', moderate: 'Moderate', high: 'High', 'very high': 'Very high' }[l];
    if (words && !(l === 'low' && !run('lowEligible', s))) {
      assert.equal(cell(), `${words} risk`, s.id);
      // A raised level in its own colour, never the low one.
      if (l !== 'low') assert.match(run('stripCell', DATES[0]), new RegExp(`^<b class="${l.replace(' ', '')}">`), s.id);
    } else assert.match(cell(), /^0 of 1 low risk$/, s.id);
  }
  vm.runInContext('SAVED = new Set();', ctx);
});

