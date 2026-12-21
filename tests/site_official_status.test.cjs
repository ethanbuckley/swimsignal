// The prototype official-advice block (prototypes/official-advice-2026-12/status.js).
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { officialStatus, officialStatusHtml } = require('../prototypes/official-advice-2026-12/status.js');

const PROFILE = 'https://environment.data.gov.uk/bwq/profiles/profile.html?site=ukj2310-11945';
const bw = { id: 'bw-ukj2310-11945', classification: { class: 'excellent', url: PROFILE } };
const item = (extra) => ({ line: 'Environment Agency: advice against bathing', publisher: 'Environment Agency', link: PROFILE,
  since: '2026-06-19', checked: '2026-10-26', state: 'checked', restricts: true, ...extra });

test('a reviewed restriction and a reviewed notice are different states', () => {
  assert.equal(officialStatus({ ...bw, official: [item()] }).state, 'restriction');
  assert.equal(officialStatus({ ...bw, official: [item({ restricts: false })] }).state, 'notice');
});

test('anything but a confirmed check says it may have changed', () => {
  for (const state of ['stale', 'unverified', 'gone', 'changed']) assert.match(officialStatusHtml({ ...bw, official: [item({ state })] }), /may have changed or ended/);
  assert.doesNotMatch(officialStatusHtml({ ...bw, official: [item()] }), /may have changed/);
});

test('no state ever says there is no restriction', () => {
  const cases = [bw, { sepa: { page: null } }, { nation: 'wales' }, { nation: 'northern-ireland' }, { nation: 'ireland' }, { id: 'x' }, {}, null];
  for (const s of cases) {
    const v = officialStatus(s);
    assert.ok(['unavailable', 'no-programme'].includes(v.state), v.state);
    assert.doesNotMatch(officialStatusHtml(s), /no (current )?(restriction|warning|advice)|safe|all clear/i);
  }
});

test('words and links are escaped, and only https links are used', () => {
  const html = officialStatusHtml({ ...bw, official: [item({ line: '<img src=x>', link: 'javascript:alert(1)' })] });
  assert.doesNotMatch(html, /<img|javascript:/);
});
