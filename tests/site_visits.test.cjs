// Quick notes on a visit, on a spot's page (src/dipcast/site/visits.js): the parts that need no page.
// node --test tests/site_visits.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const v = require('../src/dipcast/site/visits.js');

const TODAY = '2026-10-03';
const id = n => n.toString(16).padStart(20, '0');
const note = (n, kinds, extra = {}) => ({ id: id(n), kinds, seen_on: TODAY, confirmed_on: null, confirmations: 0, text: '', verified: '', photos: [], ...extra });
const rows = (list, mine = [], confirmed = {}) => v.visitRows(list, mine, 'wharfe-burnsall', TODAY, confirmed);

test('the page has the same ticks, days and tones as the service', async () => {
  const { VISIT_KINDS } = await import('../reviews/src/rules.js');
  const page = Object.fromEntries(Object.entries(v.VISIT_KINDS).map(([k, x]) => [k, { days: x.days, tone: x.tone, ...(x.confirm ? { confirm: true } : {}), ...(x.waits ? { waits: true } : {}) }]));
  assert.deepEqual(page, VISIT_KINDS);
  for (const x of Object.values(v.VISIT_KINDS)) assert.ok(x.ask && x.say);
  assert.ok(v.VISIT_KINDS.pollution.say.startsWith('Suspected') && v.VISIT_KINDS.algae.say.startsWith('Suspected'));
});

test('each tick ends on its own day; damage lasts from its last confirmation', () => {
  assert.deepEqual(v.visitLive(note(1, ['busy', 'steps']), TODAY), ['steps', 'busy'], 'worst first');
  assert.deepEqual(v.visitLive(note(1, ['busy', 'steps']), '2026-10-05'), ['steps'], 'how busy it was lasts the day and the next');
  assert.deepEqual(v.visitLive(note(1, ['steps']), '2026-11-03'), []);
  assert.deepEqual(v.visitLive(note(1, ['steps'], { confirmed_on: '2026-10-20' }), '2026-11-03'), ['steps']);
  assert.deepEqual(v.visitLive(note(1, ['algae'], { confirmed_on: '2026-10-20' }), '2026-10-11'), [], 'algae is seen again, not confirmed');
  assert.deepEqual(v.visitLive(note(1, ['busy', 'something-new']), TODAY), ['busy'], 'a tick from a newer list is skipped');
  assert.equal(v.visitLasts(note(1, ['steps', 'busy']), ['steps', 'busy']), '2026-11-02');
  assert.equal(v.visitLasts(note(1, ['busy']), ['busy']), null);
});

test('warnings come first, good news last, and ended notes are gone', () => {
  const list = [note(1, ['good', 'clear']), note(2, ['busy']), note(3, ['algae'], { seen_on: '2026-10-02' }), note(4, ['steps'], { seen_on: '2026-09-20' }),
    note(5, ['good'], { seen_on: '2026-09-25' })];
  assert.deepEqual(rows(list).map(r => r.id), [id(3), id(4), id(2), id(1)]);
});

test('a good note never reads as cancelling a warning', () => {
  const [at, line] = v.visitCaveat(rows([note(1, ['good']), note(2, ['steps'])]), false);
  assert.equal(at, 1);
  assert.equal(line, 'A good visit does not cancel the warnings above.');
  assert.match(v.visitCaveat(rows([note(1, ['good']), note(2, ['pollution'])]), true)[1], /forecast and the notes above still apply/);
  assert.deepEqual(v.visitCaveat(rows([note(1, ['good'])]), true), [0, 'A good visit does not change the forecast above.']);
  assert.deepEqual(v.visitCaveat(rows([note(1, ['good']), note(2, ['busy'])]), false), [-1, ''], 'nothing warns: no line');
  assert.deepEqual(v.visitCaveat(rows([note(2, ['steps'])]), true), [-1, ''], 'no good note: no line');
  // One note with both: the warning is named first and the line still comes before it.
  const both = rows([note(1, ['clear', 'algae'])]);
  assert.equal(v.visitWords(both[0]), 'Suspected algae · Water looked clear');
  assert.equal(v.visitCaveat(both, false)[0], 0);
});

test('pollution and algae stay what one swimmer saw until the site names its source', () => {
  const [r] = rows([note(1, ['pollution'])]);
  assert.match(v.visitItem(r, TODAY), /Suspected pollution<\/p><p class="vn-flag">Not verified: what one swimmer saw, not a water test./);
  const [ok] = rows([note(1, ['pollution'], { verified: 'Environment Agency notice, 3 Oct' })]);
  assert.match(v.visitItem(ok, TODAY), /<p class="rv-v">Pollution<\/p><p class="vn-flag">Verified: Environment Agency notice, 3 Oct.<\/p>/);
  assert.doesNotMatch(v.visitItem(rows([note(1, ['busy'])])[0], TODAY), /vn-flag/);
});

test('a lasting note offers "Still like this" once it is a day old, and says until when', () => {
  const [old] = rows([note(1, ['steps'], { seen_on: '2026-10-01' })]);
  const html = v.visitItem(old, TODAY);
  assert.match(html, /data-confirm=/);
  assert.match(html, /Seen on 1 Oct · shown until 31 Oct unless confirmed again/);
  assert.doesNotMatch(v.visitItem(rows([note(1, ['steps'])])[0], TODAY), /data-confirm/, 'not on the day it was seen');
  assert.doesNotMatch(v.visitItem(rows([note(1, ['busy'], { seen_on: '2026-10-02' })])[0], TODAY), /data-confirm/, 'a day\'s crowd is not confirmed');
  const confirmed = rows([note(1, ['steps'], { seen_on: '2026-10-01' })], [], { [id(1)]: { confirmed_on: TODAY, confirmations: 1 } });
  const after = v.visitItem(confirmed[0], TODAY, { iConfirmed: true });
  assert.match(after, /confirmed by 1 more swimmer, the last today/);
  assert.doesNotMatch(after, /data-confirm/);
});

test('this browser\'s own notes: shown while the site catches up, deletable, forgotten when they end', () => {
  const mine = v.visitsMine(JSON.stringify([
    { id: id(7), token: 't', spot: 'wharfe-burnsall', kinds: ['sign'], seen_on: TODAY, text: 'New sign by the gate', published: false },
    { id: id(8), token: 't', spot: 'wharfe-burnsall', kinds: ['busy'], seen_on: TODAY, published: true },
    { id: id(9), spot: 'wharfe-burnsall', gone: true }, { id: 'not-an-id', spot: 'x', gone: true }, 'junk']));
  assert.equal(mine.length, 3);
  const list = rows([note(9, ['busy'])], mine);
  assert.deepEqual(list.map(r => r.id), [id(7), id(8)], 'the deleted one is left out');
  assert.match(v.visitItem(list[0], TODAY), /Your note · Seen today · waiting to be checked/);
  assert.match(v.visitItem(list[1], TODAY), /on this page at its next update/);
  assert.match(v.visitItem(list[1], TODAY), /data-vdelete=/);
  assert.equal(v.visitsTidy(mine, { visits: {} }, '2026-10-05').length, 1, 'the ended crowd note and the dropped deletion are forgotten');
});

test('the form says what is wrong before the service does', () => {
  const ok = { kinds: ['busy'], when: 'today', text: '', photo: false, consent: false };
  assert.equal(v.visitProblem(ok), '');
  assert.equal(v.visitProblem({ ...ok, kinds: [] }), 'Tick at least one thing you found.');
  assert.equal(v.visitProblem({ ...ok, kinds: ['a', 'b', 'c', 'd', 'e', 'f', 'g'] }), 'Tick at most 6.');
  assert.equal(v.visitProblem({ ...ok, when: 'last week' }), 'Say whether you were here today or yesterday.');
  assert.equal(v.visitProblem({ ...ok, text: 'x'.repeat(281) }), 'Keep it to 280 characters.');
  assert.equal(v.visitProblem({ ...ok, text: 'see example.com' }), 'Leave out web addresses.');
  assert.equal(v.visitProblem({ ...ok, photo: true }), 'Tick the box to say the photo is yours to share.');
});

test('words from a note are escaped', () => {
  const [r] = rows([note(1, ['busy'], { text: '<img src=x onerror=alert(1)>' })]);
  assert.match(v.visitItem(r, TODAY), /&lt;img src=x onerror=alert\(1\)&gt;/);
});

// Wildlife notes from swimmers (docs/DESIGN.md, "Wildlife notes from swimmers", 20 December 2026).
test('the wildlife tick is offered only once the deployed Worker lists it', () => {
  const ids = data => v.visitOffered(data).map(([k]) => k);
  assert.ok(!ids({}).includes('wildlife') && !ids(null).includes('wildlife'), 'a file from an older Worker: no wildlife tick');
  assert.ok(ids({ visit_kinds: ['busy', 'wildlife'] }).includes('wildlife'));
  assert.ok(ids({}).includes('busy'), 'the ticks that need no operator are always offered');
  assert.ok(!v.visitFormHtml({}).includes('value="wildlife"'));
  const form = v.visitFormHtml({ visit_kinds: Object.keys(v.VISIT_KINDS) });
  assert.ok(form.includes('value="wildlife"') && /Leave out nests, dens, holts, setts and roosts/.test(form) && form.includes('https://irecord.org.uk/'));
  assert.ok(form.includes('id="vn-q"') && form.includes('id="vn-opt"'), 'the text box\'s question can say words are needed for wildlife');
});

test('a wildlife note must say what was seen, sits after warnings, and says it is unchecked', () => {
  assert.equal(v.visitProblem({ kinds: ['wildlife'], when: 'today', text: ' ' }), 'Say what wildlife you saw.');
  assert.equal(v.visitProblem({ kinds: ['wildlife'], when: 'today', text: 'A heron' }), '');
  assert.match(v.visitProblem({ kinds: ['wildlife', 'steps'], when: 'today', text: 'A heron' }), /^Send wildlife as a note of its own/);
  const list = rows([note(1, ['wildlife'], { text: 'A heron' }), note(2, ['steps'])]);
  assert.deepEqual(list.map(x => x.live), [['steps'], ['wildlife']], 'a sighting never sits above a warning');
  assert.equal(v.visitCaveat(list, false)[0], -1, 'a sighting is not good news about the water, so no caveat line');
  const html = v.visitItem(list[1], TODAY);
  assert.match(html, /Wildlife seen/);
  assert.match(html, /not checked by a wildlife recorder/);
  assert.match(html, /class="rv vn vn-nature"/);
});

// Reports of today's water and access (docs/DESIGN.md, "Today at the water").
const ON = { today_reports: true, submit: 'https://x/', visit_kinds: Object.keys(v.VISIT_KINDS) };
const values = html => [...html.matchAll(/name="kind" value="([a-z-]+)"/g)].map(m => m[1]);

test('off, the form is as it was: no part of the day, no temperature, none of the new ticks', () => {
  const html = v.visitFormHtml({ visit_kinds: ['busy', 'wildlife'] });
  assert.ok(html.includes('value="today" checked') && !html.includes('vn-temp') && !html.includes('<details'));
  assert.ok(!values(html).some(k => ['jellyfish', 'shallow', 'temp'].includes(k)));
  assert.match(html, /next update, within a few hours/);
});

test('on, the form asks every tick once, only the parts of today that have begun, and the sea its own', () => {
  const lake = v.visitFormHtml(ON, { hour: 13 }), sea = v.visitFormHtml(ON, { hour: 13, sea: true });
  const ticks = Object.keys(v.VISIT_KINDS).filter(k => k !== 'temp').sort();   // the temperature is a box, not a tick
  assert.deepEqual(values(sea).sort(), ticks);
  assert.ok(sea.includes('id="vn-degrees"'));
  assert.deepEqual([...v.VISIT_GOT_IN, ...v.VISIT_LOOK, ...v.VISIT_GROUPS.flatMap(([, ids]) => ids), 'temp'].sort(), Object.keys(v.VISIT_KINDS).sort());
  assert.ok(!values(lake).includes('jellyfish') && /Big waves or strong current/.test(sea) && !/Big waves/.test(lake));
  assert.deepEqual(v.visitWhens(13).map(([p]) => p), ['afternoon', 'morning']);
  assert.ok(!lake.includes('value="evening"') && lake.includes('value="yesterday"'));
});

test('where swimming is advised against, good news is neither asked for nor shown', () => {
  const asked = values(v.visitFormHtml(ON, { hour: 13, advised: true }));
  assert.ok(!asked.includes('good') && !asked.includes('clear') && asked.includes('pollution'));
  const list = v.visitAdvised(rows([note(1, ['good']), note(2, ['clear', 'busy'])]));
  assert.deepEqual(list.map(x => x.live), [['busy']]);
});

test('the line under the five days leads with warnings, counts agreement, and never carries good news', () => {
  assert.equal(v.visitTop(rows([note(1, ['good', 'clear'])]), TODAY), '');
  const said = v.visitTop(rows([note(1, ['busy'], { part: 'morning' }), note(2, ['access'], { seen_on: '2026-10-02', part: 'evening' }), note(3, ['access'], { part: 'morning' })]), TODAY);
  assert.match(said, /^<span class="td-one td-warn"><b>Way in closed or blocked<\/b> this morning, 2 notes\.<\/span> <span class="td-one"><b>Very busy<\/b> this morning\./);
  assert.doesNotMatch(v.visitTop(rows([note(1, ['quiet'], { part: 'afternoon' }), note(2, ['busy'], { part: 'morning' })]), TODAY), /busy/, 'the newer of busy and quiet');
  const four = v.visitTop(rows([note(1, ['steps']), note(2, ['rough']), note(3, ['pollution'])]), TODAY);
  assert.match(four, /^<span class="td-one td-warn"><b>Suspected pollution/);
  assert.match(four, /And 1 more warning\./);
  assert.match(v.visitTop(rows([note(1, ['access'], { gone: { n: 1, on: TODAY } })]), TODAY), /A later note says not any more/);
  const mine = [{ id: id(9), spot: 'wharfe-burnsall', token: 't', kinds: ['pollution'], seen_on: TODAY }];
  assert.equal(v.visitTop(rows([], mine), TODAY), '', 'a note still waiting is not told to its sender as news');
});

test('clear water is never left to mean clean, a reading is told as measured, and a denied warning stays', () => {
  assert.match(v.visitItem(rows([note(1, ['clear'])])[0], TODAY), /Clear water can still carry bacteria/);
  assert.match(v.visitItem(rows([note(1, ['temp'], { temp: 6.5 })])[0], TODAY), /6\.5 °C measured/);
  const html = v.visitItem(rows([note(1, ['access'], { gone: { n: 2, on: TODAY } })])[0], TODAY, { now: true });
  assert.match(html, /Way in closed or blocked/);
  assert.match(html, /2 swimmers say it is not like this any more, the last today\. The note stays until it is checked/);
  assert.match(html, /data-over=/);
  assert.doesNotMatch(v.visitItem(rows([note(1, ['access'])])[0], TODAY), /data-over/, 'only with the live list on');
});

test('ticks that contradict each other are asked about, and a temperature must be a number', () => {
  const p = (kinds, temp) => v.visitProblem({ kinds, when: 'today', text: '', temp });
  assert.match(p(['busy', 'quiet']), /not both/);
  assert.match(p(['pollution', 'clear']), /Keep the one that fits/);
  assert.match(p(['temp'], 'cold'), /such as 6\.5/);
  assert.equal(p(['temp'], '6,5'), '');
});

test('the service\'s list is taken by place, bad rows dropped, and photos only once the site has them', () => {
  const out = v.visitsBySpot([{ ...note(1, ['busy']), spot: 'a', photos: [{ w: 1 }] }, { ...note(2, ['busy']), spot: '../x' }, { ...note(3, ['busy']), spot: '__proto__' }, null, { id: 'x' }],
    { visits: { a: [{ id: id(4), photos: [{ w: 2 }] }] } });
  assert.deepEqual(Object.keys(out).filter(k => k === 'a'), ['a']);
  assert.equal(out.a.length, 1);
  assert.deepEqual(out.a[0].photos, []);
});

// The quick report (docs/DESIGN.md, "I swam here today").
test('the quick report asks what you did, how it looked and the temperature before anything folded', () => {
  const html = v.visitFormHtml(ON, { hour: 13, got: 'swam' }), fold = html.indexOf('<details');
  for (const x of ['value="swam" checked', 'value="looked"', 'value="paddled"', 'name="unsure"', 'value="murky"', 'id="vn-degrees"', 'id="vn-file"']) assert.ok(html.indexOf(x) > 0 && html.indexOf(x) < fold, x);
  assert.ok(html.indexOf('id="vn-text"') > fold && /no child can be/.test(html));
  const advised = v.visitFormHtml(ON, { hour: 13, advised: true });
  assert.ok(!advised.includes('What did you do?') && !values(advised).includes('swam') && !values(advised).includes('paddled'));
  const old = v.visitFormHtml({ ...ON, visit_kinds: ['busy', 'temp', 'clear'] }, { hour: 13 });
  assert.ok(!old.includes('What did you do?') && !values(old).includes('murky'), 'not offered before the Worker takes them');
});

test('"Swam" never reads as news or as an all-clear', () => {
  const list = rows([note(1, ['swam', 'temp'], { temp: 7 }), note(2, ['looked']), note(3, ['steps'])]);
  const said = v.visitTop(list, TODAY);
  assert.doesNotMatch(said, /Swam|Looked/);
  assert.match(said, /7 °C measured/);
  assert.match(v.visitCaveat(list, false)[1], /does not cancel/);
  assert.deepEqual(v.visitAdvised(rows([note(1, ['swam']), note(2, ['paddled'])])), []);
  assert.match(v.visitProblem({ kinds: ['paddled', 'swam'], when: 'today', text: '' }), /one of/);
  assert.equal(v.visitProblem({ kinds: ['swam', 'pollution'], when: 'today', text: '' }), '', 'someone can swim and then see pollution');
  assert.match(v.visitProblem({ kinds: ['clear', 'murky'], when: 'today', text: '' }), /not both/);
});
