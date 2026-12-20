// Notes on a community notebook page (src/dipcast/site/notebook.js): kept in this browser only, checked, exported
// and imported as a file, never mixed between groups. On its own: node --test tests/site_notebook.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
const N = require('../src/dipcast/site/notebook.js');

const store = () => { const m = new Map(); return { getItem: k => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: k => m.delete(k), m }; };

test('a note needs a real day and some text, and is cut to 2,000 characters', () => {
  assert.equal(N.clean({ day: '2021-02-30x', text: 'a' }), null);
  assert.equal(N.clean({ day: '2021-01-20', text: '   ' }), null);
  assert.equal(N.clean(null), null);
  const n = N.clean({ day: '2021-01-20', text: 'x'.repeat(3000) });
  assert.equal(n.text.length, 2000);
  assert.match(n.id, /^2021-01-20-/);
});

test('notes are kept per group, and a broken store reads as none', () => {
  const s = store();
  N.write(s, 'a', [N.clean({ day: '2021-01-20', text: 'one' })]);
  assert.equal(N.read(s, 'a').length, 1);
  assert.equal(N.read(s, 'b').length, 0);
  assert.ok(s.m.has('swimsignal.notebook.v1.a'));
  s.setItem('swimsignal.notebook.v1.c', '{not json');
  assert.deepEqual(N.read(s, 'c'), []);
});

test('export then import round-trips; a second import adds nothing; bad rows are counted', () => {
  const notes = [N.clean({ id: 'n1', day: '2021-01-20', text: 'one' })];
  const file = JSON.parse(JSON.stringify(N.exported('a', notes)));
  assert.equal(file.schema, N.SCHEMA);
  let m = N.merged('a', [], file);
  assert.deepEqual([m.added, m.skipped, m.bad], [1, 0, 0]);
  m = N.merged('a', m.notes, file);
  assert.deepEqual([m.added, m.skipped], [0, 1]);
  m = N.merged('a', [], { ...file, notes: [...file.notes, { day: 'x', text: '' }] });
  assert.equal(m.bad, 1);
});

test('a file for another group, or not an export, is refused', () => {
  assert.throws(() => N.merged('a', [], N.exported('b', [])), /another group/);
  assert.throws(() => N.merged('a', [], { notes: [] }), /not a SwimSignal notebook export/);
});
