// The routes to the Research Lab's storm replay (lab/storm/, exhibit 11), 20 December 2026: a line on a Wharfe place's
// page and an item on the Research page. Discreet: one meta line, nowhere else.
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const ROOT = path.join(__dirname, '..');
const APP = fs.readFileSync(path.join(ROOT, 'src/dipcast/site/preview/app.js'), 'utf8');
const src = APP.match(/const STORM_RIVER = [^\n]+\nfunction riverLink\(s\) \{[\s\S]*?\n\}/)[0];
const riverLink = (RIVERS) => new Function('RIVERS', 'esc', `${src}; return riverLink;`)(RIVERS, x => String(x));

test('a place on the Wharfe links the storm replay, as a record and not a forecast', () => {
  const f = riverLink({ w: ['river-wharfe', 'River Wharfe'] });
  const out = f({ id: 'w', kind: 'river', river: 'River Wharfe' });
  assert.match(out, /The whole River Wharfe/);
  assert.match(out, /<a href="lab\/storm\/">A storm on the Wharfe<\/a>: how the river rose from 12 to 19 December 2026, replayed from records/);
  assert.equal(out.match(/lab\/storm\//g).length, 1);
});

test('no other river, and no lake, gets it', () => {
  const f = riverLink({ a: ['river-aire', 'River Aire'] });
  assert.doesNotMatch(f({ id: 'a', kind: 'river', river: 'River Aire' }), /lab\/storm/);
  assert.equal(f({ id: 't', kind: 'lake', river: 'Malham Tarn' }), '');
});

test('the Research page lists it with the other exhibits, with its own cover', () => {
  const page = fs.readFileSync(path.join(ROOT, 'src/dipcast/pages/research.html'), 'utf8');
  assert.match(page, /<li><a href="\/lab\/storm\/"><img src="lab\/assets\/covers\/storm\.jpg"[^>]*><span><small>Exhibit 11<\/small><b>A storm on the Wharfe<\/b>[^<]*Not a live forecast\.<\/span><\/a><\/li>/);
  assert.ok(fs.existsSync(path.join(ROOT, 'prototypes/research-lab/assets/covers/storm.jpg')));
});
