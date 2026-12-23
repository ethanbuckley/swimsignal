// Wind is stored in km/h and said in mph on every page: no script writes km/h as a figure's unit.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const DIR = path.join(__dirname, '..', 'src', 'dipcast', 'site');

test('no page says a wind in km/h', () => {
  const files = [path.join(DIR, 'event.js'), ...fs.readdirSync(path.join(DIR, 'preview')).filter(f => f.endsWith('.js')).map(f => path.join(DIR, 'preview', f))];
  assert.ok(files.length > 10);
  for (const f of files) {
    const code = fs.readFileSync(f, 'utf8').split('\n').map(l => l.replace(/\/\/ .*$/, ''));
    code.forEach((l, i) => assert.ok(!l.includes('km/h'), `${path.basename(f)}:${i + 1}`));
  }
});
