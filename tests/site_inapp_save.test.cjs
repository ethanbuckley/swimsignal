// A place saved in Facebook's or Instagram's browser stays in that app (preview/app.js, appOnly): the page says so,
// where until 1 January 2027 it said "Saved on this device".
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const js = fs.readFileSync(path.join(__dirname, '../src/dipcast/site/preview/app.js'), 'utf8');
const cut = (from, to) => js.slice(js.indexOf(from), js.indexOf(to));
const part = cut('const appOnly =', 'function pressEarly');

function run(where) {
  const ctx = vm.createContext({ window: { PVAlerts: { where } }, esc: s => s });
  vm.runInContext(`${part}\nthis.said = () => { const a = appOnly(); return a ? savedInApp(a) : ''; }; this.line = keepLine;`, ctx);
  return ctx;
}

test('in the Facebook app the save message and the line say where the place is kept', () => {
  const p = run({ inApp: 'Facebook', ios: true });
  assert.match(p.said(), /^Saved inside the Facebook app only\. To keep it in Safari, /);
  assert.match(p.line(false), /stays inside the Facebook app\..*data-do="keep"/);
  assert.match(p.line(true), /Saved inside the Facebook app only/);
  assert.doesNotMatch(p.line(true), /<button/);
  assert.match(run({ inApp: 'Instagram', ios: false }).said(), /Instagram app only\. To keep it in your browser, /);
});

test('in a browser of its own the line is as it was, and goes once saved', () => {
  const p = run({ inApp: '', ios: true });
  assert.equal(p.said(), '');
  assert.match(p.line(false), /Save your swim and see what's changed next time\. No account needed\./);
  assert.equal(p.line(true), '');
});
