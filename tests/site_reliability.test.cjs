// "How reliable is this forecast?" (site/reliability.js): the words for one spot's own past days.
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');

const SITE = path.join(__dirname, '../src/dipcast/site');
const { reliabilityWords, reliabilityWanted, reliabilityHtml, reliabilityBody } = require(path.join(SITE, 'reliability.js'));

const spot = {id: 'a', upstream_summary: {overflows: 3}};
const base = {days_forecast: 70, days_checked: 40, first_day: '2026-10-13', last_day: '2026-12-20', summer_days: 0, high_days: 3, other_days: 37};
const file = (r, more = {}) => ({held_back: false, spots: {a: r}, ...more});
const said = w => [w.head, ...w.say].join(' ');

test('too few High risk days: the sample sizes, and no count of misses or false alarms', () => {
  const w = reliabilityWords(spot, file(base));
  assert.equal(w.head, 'Not enough past days to judge the forecast at this spot.');
  assert.equal(w.say[0], 'We could check 40 of 70 forecasts made the day before, 13 Oct 2026 to 20 Dec 2026.');
  assert.match(said(w), /3 of those days turned out High risk\. That is too few/);
  assert.match(said(w), /may not be typical.*no days from May to September.*not against water samples/);
  assert.doesNotMatch(said(w), /Warned:|Missed:|false alarms\./);
  assert.match(said(reliabilityWords(spot, file({...base, high_days: 0, other_days: 40}))), /None of those days turned out High risk\./);
});

test('enough days: warned, missed and false alarms, as counts of days', () => {
  const r = {...base, days_checked: 70, summer_days: 12, high_days: 12, other_days: 58, hits: 8, misses: 4, false_alarms: 1};
  const w = reliabilityWords(spot, file(r, {held_back: true}));
  assert.equal(w.head, 'At this spot the forecast warned of 8 of 12 High risk days.');
  assert.match(said(w), /Warned: 8\. Missed: 4\. It forecast High risk on 9 days, and 1 of those was a false alarm\./);
  assert.match(said(w), /leaves out May to September 2027/);
  assert.doesNotMatch(said(w), /may not be typical|no days from May/);
  assert.match(said(reliabilityWords(spot, file({...r, false_alarms: 0}))), /and none of those was a false alarm\./);
  assert.match(said(reliabilityWords(spot, file({...r, hits: 0, misses: 12, false_alarms: 0}))), /never forecast High risk, so there were no false alarms/);
});

test('no record, and no file', () => {
  assert.equal(reliabilityWords(spot, file(undefined)).head, 'No past forecast at this spot can be checked yet.');
  assert.equal(reliabilityWords(spot, file({...base, days_checked: 0})).head, 'No past forecast at this spot can be checked yet.');
  assert.equal(reliabilityWords(spot, null).head, 'Past forecasts could not be loaded.');
  assert.match(reliabilityBody(spot, undefined), /Reading past forecasts/);
});

test('only a listed spot with a monitored overflow upstream has the section', () => {
  assert.equal(reliabilityWanted(spot), true);
  for (const d of [null, {...spot, unlisted: true}, {...spot, error: 'x'}, {id: 'b', upstream_summary: {overflows: 0}}]) assert.equal(reliabilityHtml(d), '');
});

test('its names are its own among the page\'s scripts', () => {
  const names = [...fs.readFileSync(path.join(SITE, 'reliability.js'), 'utf8').matchAll(/^(?:const|let|function) (\w+)/gm)].map(m => m[1]);
  assert.ok(names.length && names.every(n => /^(reliability|RELIABILITY)/.test(n)), names.join());
});
