// The home page's area photos (preview/app.js, homeHtml): the first row is on the first screen and its photo is the
// largest thing painted there, Lighthouse's LCP element on a phone. Lazy loading held it back until layout (15 Dec
// 2026: 2.4 s of a 5.1 s LCP). The first four load at once, the first two with high priority; the rest stay lazy.
'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { join } = require('node:path');

const JS = fs.readFileSync(join(__dirname, '../src/dipcast/site/preview/app.js'), 'utf8');

test("an area card's photo: the first two first, the first four at once, the rest lazy", () => {
  const m = /P\.areas\(DATA\.spots, day\)\.map\(\(a, i\) => \{[\s\S]*?<img src="guides\/photos\/\$\{encodeURIComponent\(p\.file\)\}" width="\$\{p\.w\}" height="\$\{p\.h\}" alt=""(\$\{[^}]*\})/.exec(JS);
  assert.ok(m, "the area card's <img> and its loading attributes");
  const attrs = new Function('i', 'return `' + m[1] + '`;');
  assert.deepEqual([0, 1, 2, 3, 4, 12].map(attrs),
    [' fetchpriority="high"', ' fetchpriority="high"', '', '', ' loading="lazy"', ' loading="lazy"']);
});
