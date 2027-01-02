// Finding the alert settings (31 December 2026): the weekly tick shows before alerts are on, what is sent is closed and
// below the controls, a sheet does not open it by itself, and saving a place offers alerts.
'use strict';
const test = require('node:test'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const read = f => fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview', f), 'utf8');
const APP = read('app.js'), ALERTS = read('alerts.js');

test('the weekly tick shows before alerts are on and is sent with the button', () => {
  assert.match(APP, /<label class="tick"><input type="checkbox" id="alerts-week"/);
  assert.match(APP, /A\.turnOn\(DATA\.push, knownSaved\(\), weeklyWanted\)/);
  assert.match(APP, /if \(!alertsOn\) \{ weeklyWanted = want; return; \}/);   // no permission prompt from the tick
  assert.match(ALERTS, /await send\(push, sub, ids, weekly\)/);
});
test('what is sent comes after the controls and stays closed in a sheet', () => {
  assert.match(APP, /return `\$\{short\}\$\{body\}\$\{said\}/);
  assert.match(APP, /\.sec-body details:not\(\.consent\)/);
});
test('saving a place offers alerts', () => {
  assert.match(APP, /offerAlerts\(t\)/);
  assert.match(APP, /offerAlerts\(document\.querySelector\('#map-card \.nx-cacts'\)\)/);
});
