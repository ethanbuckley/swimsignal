// A lake's year from space on its place's page (src/dipcast/site/preview/space.js; docs/LAKE-SPACE-2026-12.md).
const { test } = require('node:test'); const assert = require('node:assert'); const fs = require('node:fs'); const path = require('node:path');
const FILE = path.join(__dirname, '../src/dipcast/site/preview/space.js'), L = require(FILE);
const f = date => ({ date, img: `${date}.webp`, thumb: `${date}-s.webp`, w: 300, h: 200 });

test('only a lake the build gave a file has the section', () => {
  assert.strictEqual(L.slot({ kind: 'lake' }), '');
  assert.strictEqual(L.slot({ kind: 'river', lake_space: 'satyear/A.json' }), '');
  assert.strictEqual(L.slot({ kind: 'lake', lake_space: 'https://elsewhere/x.json' }), '');
  assert.match(L.slot({ kind: 'lake', lake_space: 'satyear/A.json' }), /From space/);
});

test('the file is read oldest first, and bad entries are left out', () => {
  const d = L.read({ frames: [f('2026-11-12'), f('2026-01-03'), { ...f('2026-02-01'), img: '../x.webp' }], spots: { p: [0.5, 2] } }, 'p');
  assert.deepStrictEqual(d.frames.map(x => x.date), ['2026-01-03', '2026-11-12']);
  assert.strictEqual(d.mark, null); assert.strictEqual(d.since, null);
  assert.strictEqual(L.read({ frames: [] }, 'p'), null);
});

test('the line says how long the lake has been hidden, and that an older picture is older', () => {
  const data = { frames: [f('2026-11-12'), f('2026-12-19')], since: 2 };
  assert.strictEqual(L.status(data, 1), 'The newest clear picture. The satellite has passed on 2 days since, with no clear view of the lake.');
  assert.strictEqual(L.status(data, 0), 'An older picture. The newest clear one is from 19 December.');
  assert.strictEqual(L.status({ ...data, since: null }, 1), 'The newest clear picture we hold.');
});

test('the clearest recent picture comes first, the newest among near equals', () => {
  const g = (date, clear) => ({ ...f(date), clear });
  const frames = [g('2026-06-25', 1), g('2026-11-12', 0.91), g('2026-12-19', 0.78)];
  assert.strictEqual(L.lead(frames, '2026-12-26'), 1);
  assert.strictEqual(L.lead([g('2026-11-12', 0.91), g('2026-12-19', 0.9)], '2026-12-26'), 1);
  assert.strictEqual(L.lead(frames, '2027-06-01'), 2);
  const data = L.read({ frames }, 'p', '2026-12-26');
  assert.strictEqual(L.status(data, 1), 'The clearest recent picture. The newest clear view of the lake is from 19 December.');
});

test('the words claim nothing about the water', () => {
  const words = fs.readFileSync(FILE, 'utf8').split('\n').filter(l => !/^\s*\/\//.test(l)).join('\n');
  assert.doesNotMatch(words, /algae (is )?(likely|unlikely)|\bno algae\b|looks (clean|safe)/i);
  assert.match(words, /None shows whether the water is clean, free of algae or safe to swim in\./);
  assert.match(words, /it cannot show sewage, bacteria or algae, or say whether it is safe to swim\./);
});
