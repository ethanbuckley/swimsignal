// Days that suit you on a saved place's page (lists.js suitAlert and its helpers; preview/app.js mountSuits; the Worker's
// push/src/suits.js). Off until the build sets DATA.push.suits (DIPCAST_PUSH_SUITS).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const L = require('../src/dipcast/site/lists.js');
const JS = fs.readFileSync(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview', 'app.js'), 'utf8');
const LIVE = fs.readFileSync(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'index.html'), 'utf8');

test('the page offers exactly the choices the Worker takes, so it can never send one it refuses', async () => {
  const W = await import('../push/src/suits.js');
  assert.deepEqual(L.SUIT_CHOICES.max.map(c => c[0]), W.LEVELS);
  assert.deepEqual(L.SUIT_CHOICES.min_c.map(c => c[0]), W.WATER_C);
  assert.deepEqual(L.SUIT_CHOICES.days.map(c => c[0]), W.DAYS);
  assert.deepEqual(L.SUIT_CHOICES.time.map(c => c[0]), W.TIMES);
  assert.equal(L.SUITS_MAX, W.MAX_SUITS);
  // The daylight rules are said on the page as the Worker applies them.
  assert.equal(W.MORNING_BY, '07:30'); assert.match(L.SUIT_CHOICES.time[1][1], /sunrise by 7:30/);
  assert.equal(W.EVENING_FROM, '18:00'); assert.match(L.SUIT_CHOICES.time[2][1], /sunset 6 pm or later/);
  assert.deepEqual([W.SEND_FROM_H, W.SEND_UNTIL_H], [7, 21]);
  assert.match(L.suitAlert({ state: 'on', editing: true, water: true }), /messages come between 7 am and 9 pm/);
  assert.deepEqual(W.cleanSuits([{ spot: 'a', ...L.SUIT_DEFAULT }]), [{ spot: 'a', ...L.SUIT_DEFAULT }]);
});

test('the choices as words: the level with "risk", the water, the days and the time of day', () => {
  assert.equal(L.suitWords({ max: 'low', min_c: 10, days: 'weekend', time: 'morning' }), 'Low risk, water at least 10 °C, weekend mornings');
  assert.equal(L.suitWords({ max: 'moderate', min_c: 0, days: 'any', time: 'any' }), 'Low or moderate risk, any day');
  assert.equal(L.suitWords({ max: 'low', min_c: 0, days: 'weekday', time: 'any' }), 'Low risk, weekdays');
  assert.equal(L.suitWords({ max: 'low', min_c: 0, days: 'any', time: 'evening' }), 'Low risk, evenings');
});

test('the part of the page in each state; nothing is turned on from a place', () => {
  assert.equal(L.suitAlert({ state: 'none' }), '');
  assert.equal(L.suitAlert({ state: 'ios' }), '');
  const off = L.suitAlert({ state: 'off', saved: '?view=saved#alerts' });
  assert.match(off, /first turn on alerts in this browser, from the Saved page\. <a href="\?view=saved#alerts" id="suit-to-alerts">Go to alerts<\/a>/);
  assert.doesNotMatch(off, /<button/);
  const ask = L.suitAlert({ state: 'on', pick: null });
  assert.match(ask, /data-suit="edit">.*Tell me when a day here suits me<\/button>/);
  assert.match(ask, /at most one a day/);
  const form = L.suitAlert({ state: 'on', pick: null, editing: true, water: false });
  assert.doesNotMatch(form, /suit-min_c/, 'no water choice where the page shows no water figure for the days ahead');
  assert.match(form, /<option value="weekend" selected>Weekends/);
  assert.match(form, /Turn on this alert/);
  const on = L.suitAlert({ state: 'on', pick: { spot: 'a', max: 'low', min_c: 10, days: 'weekend', time: 'morning' } });
  assert.match(on, /Alert on: Low risk, water at least 10 °C, weekend mornings\. One message when a coming day here matches, at most one a day\./);
  assert.match(on, /data-suit="edit">Change<\/button><button type="button" class="btn quiet" data-suit="stop">Stop this alert/);
  // A choice already set keeps its water menu where the place no longer has a figure, so it can be seen and changed.
  assert.match(L.suitAlert({ state: 'on', pick: { spot: 'a', max: 'low', min_c: 12, days: 'any', time: 'any' }, editing: true, water: false }), /<option value="12" selected>/);
  assert.match(L.suitAlert({ state: 'on', pick: null, full: true }), /set at 10 places, the most there can be/);
  for (const h of [ask, form, on]) assert.doesNotMatch(h, /\bsafe\b|\bclean\b|go (for a )?swim/i);
});

test('what is kept in this browser and what is sent', async () => {
  const p = { max: 'low', min_c: 10, days: 'weekend', time: 'morning' };
  const raw = JSON.stringify({ endpoint: 'E', suits: [{ spot: 'a', ...p, extra: 1 }, { spot: 'b', ...p, max: 'high' }] });
  assert.deepEqual(L.keptSuits(raw, 'E'), [{ spot: 'a', ...p }], 'only valid choices, only the fields the Worker takes');
  assert.deepEqual(L.keptSuits(raw, 'other'), [], 'another subscription');
  assert.deepEqual(L.keptSuits('not json', 'E'), []);
  assert.deepEqual(L.withSuit([{ spot: 'a', ...p }], 'b', p), [{ spot: 'a', ...p }, { spot: 'b', ...p }]);
  assert.deepEqual(L.withSuit([{ spot: 'a', ...p }], 'a', null), []);
  assert.deepEqual(L.withSuit([{ spot: 'a', ...p }], 'a', { ...p, days: 'any' }), [{ spot: 'a', ...p, days: 'any' }]);
  let sent;
  await L.sendSuits('https://w.example/', { toJSON: () => ({ endpoint: 'E' }) }, [{ spot: 'a', ...p }], async (url, init) => { sent = [url, JSON.parse(init.body)]; return { ok: true }; });
  assert.deepEqual(sent, ['https://w.example/subscribe', { subscription: { endpoint: 'E' }, suits: [{ spot: 'a', ...p }] }]);
  await assert.rejects(L.sendSuits('https://w.example/', { toJSON: () => ({}) }, [], async () => ({ ok: false, status: 400, text: async () => 'max must be low risk or moderate risk' })), /max must be low risk or moderate risk/);
  const root = { querySelector: sel => ({ '[data-suit-pick="max"]': { value: 'moderate' }, '[data-suit-pick="days"]': { value: 'weekday' }, '[data-suit-pick="time"]': { value: 'evening' } })[sel] || null };
  assert.deepEqual(L.suitPicked(root), { max: 'moderate', min_c: 0, days: 'weekday', time: 'evening' });
});

test('the redesign shows it only with the switch on, at a saved place with a daily level, and says it where consent is given', () => {
  assert.match(JS, /if \(!el \|\| !s \|\| s\.unlisted \|\| !DATA\.push \|\| DATA\.push\.suits !== true\) return;/);
  assert.match(JS, /if \(!savedIds\(\)\.includes\(s\.id\) \|\| !daily\(s\)/);
  assert.match(JS, /mountClear\(s\); mountSuits\(s\);/);
  const sentence = "(push.suits === true ? 'Setting, on a saved place\\'s page, the days that suit you adds only those choices. ' : '')";
  assert.ok(JS.includes(sentence), 'the redesign\'s consent words');
  assert.ok(LIVE.includes(sentence.replace('push.suits', 'DATA.push.suits')), 'the earlier app\'s, word for word');
});

test('the form says the level alone where it has no water choice, and both where it has one (15 Dec 2026)', () => {
  const words = h => h.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
  const lake = words(L.suitAlert({ state: 'on', editing: true, water: false }));
  assert.match(lake, /The level is the forecast's, not a test of the water\. Today never counts/);
  assert.ok(!/The level and +are/.test(lake) && !lake.includes('does not count for the water'));
  const river = words(L.suitAlert({ state: 'on', editing: true, water: true }));
  assert.match(river, /The level and the water are the forecast's, not a test of the water\..* A day with no water figure does not count for the water\./);
  // A water choice already set keeps its menu where the page has no figure now, so the sentence names the water too.
  const kept = words(L.suitAlert({ state: 'on', editing: true, water: false, pick: { spot: 'x', max: 'low', min_c: 10, days: 'any', time: 'any' } }));
  assert.match(kept, /The level and the water are the forecast's/);
});

test("the form's buttons are the note size: a p inside .clear-line is the meta size, which Turn on this alert took", () => {
  const css = fs.readFileSync(path.join(__dirname, '..', 'src', 'dipcast', 'site', 'preview', 'preview.css'), 'utf8');
  assert.match(css, /\.suit-line \.suit-do \{[^}]*font-size: var\(--fs-note\)/);
});
