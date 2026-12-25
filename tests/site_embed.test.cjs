// The embed (embed.html?spot=<id>, src/dipcast/site/embed.js): one spot's card for another site's
// page. Its words come from levels.js, so it says what the spot's page and the alerts say.
process.env.TZ = 'Europe/London';   // as the build runs them: the reader's day after midnight is a local date
const {test} = require('node:test');
const assert = require('node:assert/strict');
const L = require('../src/dipcast/site/levels.js');
// In the page levels.js's and eatoday.js's names are globals, which preview/model.js (the water temperature's words,
// loaded by the card) reads; Node needs them put there before embed.js requires it.
Object.assign(globalThis, L, require('../src/dipcast/site/eatoday.js'));
const Embed = require('../src/dipcast/site/embed.js');

const GEN = '2026-10-03T09:00:00+01:00', NOW = Date.parse(GEN) + 2 * 3600e3;   // two hours after the forecast
const DATA = {generated_at: GEN};
const day = (date, label, risk) => ({date, label, risk, p_ecoli_gt900: 0.02, in_validated_season: false});
const river = {id: 'wharfe-burnsall', name: 'River Wharfe, Burnsall', kind: 'river', source: 'curated',
  upstream_summary: {overflows: 5}, location: {mode: 'river'}, now: {label: 'low'},
  days: [day('2026-10-03', 'high', 0.5), day('2026-10-04', 'moderate', 0.2), day('2026-10-05', 'low', 0.01),
         day('2026-10-06', 'low', 0.01), {date: '2026-10-07', label: 'unknown', risk: null}]};

test('the card gives the headline, the five days and where they go, by the page rules', () => {
  const h = Embed.card(river, DATA, NOW);
  L.setToday('2026-10-03');
  assert.match(h, /<h1 class="name"><a href="spot\/wharfe-burnsall\/" target="_blank" rel="noopener">River Wharfe, Burnsall<\/a><\/h1>/);
  assert.ok(h.includes(`<p class="hl high">${L.headline(river)}</p>`) && L.headline(river) === 'High risk today: sewage spills');
  assert.ok(h.includes(`<p class="next">${L.weekNext(river)}</p>`));
  assert.ok(h.includes('Pollution risk, next five days'));   // the bare level words need the heading that names them
  const rows = [...h.matchAll(/<li class="drow (\w+)"><span class="d">([^<]+)<\/span><span class="l">([^<]+)<\/span>.*?width:(\d+)%/g)].map(m => m.slice(1));
  assert.deepEqual(rows, [['high', 'Today', 'High risk', '75'], ['moderate', 'Sun', 'Moderate risk', '50'], ['low', 'Mon', 'Low risk', '25'],
                          ['low', 'Tue', 'Low risk', '25'], ['na', 'Wed', 'No data', '0']]);
});

test('where the week goes is left out when the headline already says it', () => {
  // "Low risk now · Very high risk on Thursday" was followed by "Very high risk on Thursday" (11 Oct 2026).
  L.setToday('2026-10-03');
  const later = {...river, days: [day('2026-10-03', 'low', 0.01), day('2026-10-04', 'low', 0.01), day('2026-10-05', 'very high', 0.8),
    day('2026-10-06', 'low', 0.01), day('2026-10-07', 'low', 0.01)]};
  const h = Embed.card(later, DATA, NOW);
  assert.ok(L.headline(later).includes(L.weekNext(later)) && L.weekNext(later), L.headline(later));
  assert.ok(h.includes(`<p class="hl low">${L.headline(later)}</p>`) && !h.includes('<p class="next">'), h);
});

test('the caveat, the issue time, the link back and the credits are always on the card', () => {
  const h = Embed.card(river, DATA, NOW);
  assert.ok(h.includes('A forecast, not a water test: check the signs at the water before you swim.'));
  assert.match(h, /Issued [^<]+, 2 h ago · <a class="back" href="spot\/wharfe-burnsall\/" target="_blank" rel="noopener">Full forecast on SwimSignal<\/a>/);
  assert.ok(h.includes('National Storm Overflow Hub (CC BY 4.0)') && h.includes('None of these bodies endorses SwimSignal.'));
  // The full credits, as the data files carry them: the Stream ID lookup, and the OS and Copernicus
  // notices word for word (test_site_pages.py checks these against build_site.data_credits).
  assert.ok(h.includes('the Stream ID lookup, via Stream (CC BY 4.0)'));
  assert.ok(h.includes('Contains OS data © Crown copyright and database right 2026.'));
  assert.ok(h.includes('contains modified Copernicus Climate Change Service information 2026; neither the European Commission '
    + 'nor ECMWF is responsible for any use that may be made of the Copernicus information or data it contains.'));
  assert.ok(h.includes(`<p class="credit">${Embed.CREDIT}</p>`));
  assert.ok(h.includes('<a href="terms.html#data" target="_blank" rel="noopener">All credits and licences</a>'));
  // Every link leaves the frame: one that opened inside it would squeeze the site into someone else's page.
  for (const a of h.match(/<a [^>]*>/g)) assert.match(a, /target="_blank" rel="noopener"/, a);
  assert.ok(!h.includes('Stale'));
});

test('a spot from OpenStreetMap carries its location notice, and only such a spot', () => {
  const osm = {...river, id: 'osm-x', source: 'openstreetmap', notes: 'Location © OpenStreetMap contributors'};
  const h = Embed.card(osm, DATA, NOW);
  assert.ok(h.includes(`<p class="credit">${Embed.OSM}${Embed.CREDIT}</p>`));
  assert.ok(h.includes('Location © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a> (ODbL 1.0).'));
  assert.ok(!Embed.card(river, DATA, NOW).includes('OpenStreetMap'));
});

test('a forecast over eight hours old says so', () => {
  assert.ok(!Embed.card(river, DATA, Date.parse(GEN) + Embed.STALE_MIN * 60e3).includes('Stale'));
  const h = Embed.card(river, DATA, Date.parse(GEN) + 10 * 3600e3);
  assert.ok(h.includes('<b>Stale.</b> This forecast is 10 h old'));
});

test('a bathing water links the Environment Agency page, and a poor one says so on every day', () => {
  const bw = {...river, id: 'bw-x', source: 'designated', classification: {class: 'poor', year: 2025, url: 'https://environment.data.gov.uk/bwq/profiles/x'}};
  const h = Embed.card(bw, DATA, NOW);
  // Under what to do, as on the spot's page: the EA's advice for today could not be checked (11 Oct 2026).
  assert.ok(h.includes('<p class="act">The Environment Agency&#39;s advice for today could not be checked. <a href="https://environment.data.gov.uk/bwq/profiles/x" target="_blank" rel="noopener">The Environment Agency’s page</a> says when bathing is not advised.</p>'));
  assert.ok(h.indexOf('could not be checked') < h.indexOf('class="check"'));
  assert.ok(h.includes('High risk: rated poor') && !h.includes('from 15 May') && h.includes('At least high risk every day'));
  assert.equal((h.match(/<span class="l">High risk<\/span>/g) || []).length, 5);   // the rating holds every day at high, even one without rain data
  assert.ok(!Embed.card(river, DATA, NOW).includes('Environment Agency’s page'));   // not a bathing water
});

test('a spot without a daily forecast gets its words and no strip', () => {
  const none = {...river, id: 'semerwater', upstream_summary: {overflows: 0}, days: []};
  const h = Embed.card(none, DATA, NOW);
  assert.ok(h.includes('<p class="hl clear">No monitored overflow found upstream</p>') && !h.includes('drow'));
  const isolated = {id: 'tarn', name: 'A Tarn', kind: 'lake', source: 'curated', days: [], error: 'An isolated lake with no river connection.'};
  const t = Embed.card(isolated, DATA, NOW);
  // The same words and the same colour as no overflow within reach (11 Oct 2026).
  assert.ok(t.includes('<p class="hl clear">No monitored overflow found upstream</p>') && !t.includes('drow') && t.includes('All credits and licences'));
});

test('names are escaped, and an id the site gives no page keeps ?spot=', () => {
  const odd = {...river, id: 'Bad Id', name: '<img src=x onerror=alert(1)>'};
  const h = Embed.card(odd, DATA, NOW);
  assert.ok(!h.includes('<img') && h.includes('&lt;img src=x onerror=alert(1)&gt;'));
  assert.ok(h.includes('href="./?spot=Bad%20Id"'));
});

test('an unknown or missing id says how to find one', () => {
  const h = Embed.missing('<b>nowhere</b>');
  assert.ok(h.includes('No spot with this id') && h.includes('&lt;b&gt;nowhere&lt;/b&gt;') && !h.includes('<b>nowhere'));
  assert.ok(Embed.missing(null).includes('No spot chosen') && Embed.missing(null).includes('wharfe-burnsall'));
  assert.ok(Embed.failed().includes('could not be loaded'));
});

test('overflows upstream that give no live reading are said on the card, as on the spot page (5 Nov 2026)', () => {
  L.setToday('2026-10-03');
  const part = {...river, now: {label: 'low', monitored_upstream: 4, discharging_upstream: 0}};
  assert.match(Embed.card(part, DATA, NOW), /Live status from 4 of 5 overflows upstream: none spilling at the last poll; 1 does not report, so could be spilling unseen\./);
  const all = {...river, now: {label: 'low', monitored_upstream: 5, discharging_upstream: 0}};
  assert.doesNotMatch(Embed.card(all, DATA, NOW), /Live status from|spilling unseen/);   // all report: the card stays short
});

test("after midnight the card takes the reader's day, as the spot page does, and counts the days left", () => {
  // 00:30 the night after a build at 09:00: Saturday has passed (levels.js, readerDay). On 11 December 2026 the card
  // and a venue's screen called the day before "Today" and gave its level.
  const late = Date.parse('2026-10-04T00:30:00+01:00'), s = structuredClone(river);
  const h = Embed.card(s, DATA, late);
  assert.equal(L.today(), '2026-10-04');
  assert.ok(h.includes('Pollution risk, next four days'));
  const rows = [...h.matchAll(/<span class="d">([^<]+)<\/span><span class="l">([^<]+)<\/span>/g)].map(m => m.slice(1));
  assert.deepEqual(rows[0], ['Today', 'Moderate risk']);
  assert.equal(rows.length, 4);
  L.setToday('2026-10-03');
});

test('every day says what its level is of: "High risk", never a bare "High"; a day with no level says so', () => {
  L.setToday('2026-10-03');
  const h = Embed.card(river, DATA, NOW);
  const words = [...h.matchAll(/<span class="l">([^<]+)<\/span>/g)].map(m => m[1]);
  assert.equal(words.length, 5);
  for (const w of words) assert.ok(/ risk$/.test(w) || w === 'No data', w);
  assert.ok(!/\b(safe|clean)\b/i.test(h.replace(/<[^>]+>/g, ' ')), 'never "safe" or "clean"');
});

test('the water temperature is the place page\'s figure and words, or says there is none', () => {
  L.setToday('2026-10-03');
  const est = {temp_c: 12, date: '2026-10-03', route: 'river_model', within_c: 2};
  const h = Embed.card({...river, water_temp_est: est}, DATA, NOW);
  assert.match(h, /<p class="wt">Water temperature: <b>About 12 °C<\/b>\. An estimate, typically within 2 °C\.<\/p>/);
  // The cold-water line is the place page's, one link away: the card stays short (docs/DESIGN.md, "The widget and its page").
  assert.ok(!h.includes('RNLI'));
  const none = Embed.card(river, DATA, NOW);
  assert.ok(none.includes('<p class="wt">Water temperature: no figure for this place today.</p>'));
  // Yesterday's estimate is never shown as today's figure without its day.
  const old = Embed.card({...river, water_temp_est: {...est, date: '2026-09-30'}}, DATA, NOW);
  assert.ok(old.includes('no figure for this place today'));
  // The live sign has no place for the line in its two columns.
  assert.ok(!Embed.card({...river, water_temp_est: est}, DATA, NOW, {temp: false}).includes('class="wt"'));
});

test('the card counts itself only on another site, never in a preview, on a screen or where the reader objected', () => {
  const loc = {origin: 'https://swimsignal.co.uk'}, nav = {};
  const q = s => new URLSearchParams(s);
  assert.equal(Embed.countable(q('spot=a'), loc, 'https://club.example/', nav, null), true);
  assert.equal(Embed.countable(q('spot=a'), loc, '', nav, null), true);   // a referrer withheld: still another site
  assert.equal(Embed.countable(q('spot=a&preview'), loc, 'https://club.example/', nav, null), false);
  assert.equal(Embed.countable(q('spot=a&screen'), loc, 'https://club.example/', nav, null), false);
  assert.equal(Embed.countable(q('spot=a'), loc, 'https://swimsignal.co.uk/widget.html', nav, null), false);
  assert.equal(Embed.countable(q('spot=a'), loc, 'https://club.example/', {globalPrivacyControl: true}, null), false);
  assert.equal(Embed.countable(q('spot=a'), loc, 'https://club.example/', {doNotTrack: '1'}, null), false);
  assert.equal(Embed.countable(q('spot=a'), loc, 'https://club.example/', nav, 'off'), false);
});

// A beach's card, embed.html?beach=<id> (embed-beach.js; its file is beach_card.py's).
const BeachCard = require('../src/dipcast/site/embed-beach.js');
const AT = Date.parse('2026-12-25T10:30:00Z'), START = Date.parse('2026-12-25T00:00:00Z') / 1000;
const hourly = v => Array(48).fill(v);
const beach = {id: 'ukj2100-15000', name: 'Hove <b>', nation: 'England', designated: true, made_at: '2026-12-25T09:00:00+00:00',
  official: {agency: 'the Environment Agency', what: "the Environment Agency's bathing water profile", href: 'https://example.org/p'},
  advice_read: '2026-12-25T09:00:00+00:00', temp: {kind: 'model', days: {'2026-12-25': 11}},
  hours: {start: START, hours: 48, km: 1.8, h: hourly(0.8), w: hourly(13), f: hourly(225), g: hourly(20),
          tide: {gauge: 'Newhaven', miles: 10, times: [[START + 11 * 3600, 'high']]}},
  rating: {words: 'Excellent', year: 2026}, credits: ['Data: <a href="https://example.org/c">a source</a>.']};

test('a beach card puts official advice first, says there is no pollution forecast, and never calls the water safe', () => {
  const h = BeachCard.card(beach, AT);
  assert.ok(h.includes('Hove &lt;b&gt;') && !h.includes('Hove <b>'));
  const at = s => { const i = h.indexOf(s); assert.ok(i >= 0, s); return i; };
  assert.ok(at('Official advice first.') < at('No pollution forecast') && at('No pollution forecast') < at('<dl class="figs">'));
  at('SwimSignal cannot say the water here is safe.');
  at('Sea figures do not say it is safe to swim.');
  assert.ok(!/class="hl (low|moderate|high|veryhigh|clear)"/.test(h));   // no level and no level's colour
  at('Waves to 0.8 m · wind to 13 mph'); at('High 11:00'); at('about, at 10:00'); at('From past samples, not today’s water.');
  for (const a of h.match(/<a [^>]*>/g)) assert.match(a, /target="_blank"/, a);
});

test('a warning in force leads the beach card, and says when it has passed its end time', () => {
  const warned = {...beach, warning: {text: 'Advice against bathing.', expires: '2026-12-25T12:00:00+00:00'}};
  assert.match(BeachCard.card(warned, AT), /o-tag strong"><p><b>Official advice<\/b> from the Environment Agency\. Advice against bathing\./);
  assert.ok(BeachCard.card(warned, AT + 3 * 3600e3).includes('This advice has passed its end time.'));
});

test('a beach card kept too long says so and shows no figure from a passed hour', () => {
  const h = BeachCard.card(beach, AT + 3 * 86400e3);
  assert.ok(h.includes('<b>Stale.</b>') && h.includes('The wave and wind figures have passed.'));
  assert.ok(!h.includes('0.8 m') && h.includes('No figure'));
});
