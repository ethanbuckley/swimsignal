// The next step after saving (25 October 2026, a phone-width walk through the Facebook post's link):
// what Save on a spot's page says, and where; the note after a shared list is added, which points to
// the alerts; and what Facebook's and Instagram's own browsers are told, since a link tapped in
// either app opens there, where push does not work and a saved list stays in that app.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const page = fs.readFileSync('src/dipcast/site/index.html', 'utf8');
const between = (a, b) => { const i = page.indexOf(a), j = page.indexOf(b, i); assert.ok(i >= 0 && j > i, `${a} .. ${b}`); return page.slice(i, j); };

// A small stand-in for the elements bindSave and bindToAlerts touch.
function el(id) {
  const on = {};
  return {id, innerHTML: '', textContent: '', attrs: {}, on, tabIndex: 0, focused: false, scrolled: null, removed: false,
    setAttribute(k, v) { this.attrs[k] = v; }, addEventListener(k, f) { on[k] = f; },
    focus() { this.focused = true; }, scrollIntoView(o) { this.scrolled = o; }, remove() { this.removed = true; }};
}

const {saveAlertHint} = require('../src/dipcast/site/lists.js');
const GO = '<button type="button" class="linkbtn small" id="save-alerts">Go to alerts</button>';
function saveSetup({push = true, email = false, many = false, kept = true, phone = true, withSaveMsg = true, can = 'yes', saved = false} = {}) {
  const els = {save: el('save'), 'share-msg': el('share-msg'), 'save-go': el('save-go'), 'save-alerts': el('save-alerts')};
  if (withSaveMsg) {
    els['save-msg'] = el('save-msg');
    // The hint's own line, put before the live one.
    els['save-msg'].insertAdjacentHTML = (where, html) => { assert.equal(where, 'beforebegin'); const h = el('save-hint'); assert.match(html, /^<p class="small muted save-msg" id="save-hint">.*<\/p>$/); h.innerHTML = html.replace(/^<p[^>]*>|<\/p>$/g, ''); h.remove = () => { delete els['save-hint']; }; els['save-hint'] = h; };
  }
  let opened = 0, toAlerts = 0;
  const ids = saved ? ['spot'] : [];
  const lists = {lists: many ? [{id: 'l1', name: 'My spots', spots: []}, {id: 'l2', name: 'Weekend & <Club>', spots: ids}] : [{id: 'l1', name: 'Saved spots', spots: ids}]};
  const ctx = vm.createContext({
    document: {getElementById: id => els[id] || null}, DATA: {...(push ? {push: {url: 'https://push.invalid/'}} : {}), ...(email ? {email: {url: 'https://push.invalid/'}} : {})},
    saveAlertHint, alertCan: () => can, toAlerts: () => { toAlerts++; }, countAction: () => {},
    LISTS: lists, listNow: () => lists.lists[many ? 1 : 0], manyLists: () => many, setLists: () => kept,
    addToList: x => x, removeFromList: x => x, saveLabel: on => (on ? 'Saved' : 'Save'), PHONE: {matches: phone},
    esc: s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'), savedPath: () => '/saved/',
    plainClick: () => true, openSaved: () => { opened++; }});
  vm.runInContext(between('function bindSave(', 'function actions(') + ';this.bindSave = bindSave;', ctx);
  ctx.bindSave({id: 'spot'});
  return {els, click: () => els.save.on.click(), opened: () => opened, toAlerts: () => toAlerts};
}

test("Save says what it did under the button, not at the foot of the page", () => {
  // The empty line sits straight under the row with the back link and Save, before the notices. With the place's
  // photo (11 Nov 2026) the row sits on the photo on a phone, so the line ends the answer, above the five days:
  // still on the first screen, never at the foot of the page.
  assert.match(page, /saveMsg = '<p class="small muted save-msg" id="save-msg" aria-live="polite"><\/p>';\n\s*if \(!hero\) h \+= saveMsg;\n\s*h \+= notices\(d\);/);
  assert.match(page, /<p class="kind">\$\{tags\.join\(' · '\)\}<\/p>\$\{hero \? saveMsg : ''\}<\/section>`;/);
  assert.match(page, /\.save-msg:empty \{ margin:0; \}/);   // empty, it takes no room on the built page
  const s = saveSetup();
  s.click();
  assert.equal(s.els['share-msg'].innerHTML, '');
  assert.equal(s.els['save-msg'].innerHTML,
    `Saved on this device. Your saved spots are under <a href="/saved/" id="save-go">Saved</a>, in the bar at the bottom. There you can also set up alerts for them: ${GO}`);
  s.els['save-go'].on.click({preventDefault() {}});
  assert.equal(s.opened(), 1);   // the link opens the Saved view in place
});

test('the alerts sentence is there only where the site has alerts, and list names are escaped', () => {
  const none = saveSetup({push: false, phone: false});
  none.click();
  assert.equal(none.els['save-msg'].innerHTML, 'Saved on this device. Your saved spots are under <a href="/saved/" id="save-go">Saved</a>, at the top of the page.');
  const many = saveSetup({many: true});
  many.click();
  assert.match(many.els['save-msg'].innerHTML, /^Saved to Weekend &amp; &lt;Club&gt; on this device\. Your lists are under <a [^>]+>Saved<\/a>, in the bar at the bottom\. There you can also set up alerts for them: <button [^>]+>Go to alerts<\/button>$/);
  const lost = saveSetup({kept: false});
  lost.click();
  assert.equal(lost.els['save-msg'].innerHTML, 'This browser is not keeping site data, so this spot stays saved only for this visit.');
  const old = saveSetup({withSaveMsg: false});   // a page without the line falls back to the one at the foot
  old.click();
  assert.match(old.els['share-msg'].innerHTML, /^Saved on this device\./);
});

test('a spot page says where its alerts are, before Save is pressed: save first, or go to the tile; the line goes on Save', () => {
  // Not saved: save first, in its own line before the live one (not read out on every page open).
  const fresh = saveSetup();
  assert.equal(fresh.els['save-hint'].innerHTML, 'Save this spot to have alerts for it.');
  assert.equal(fresh.els['save-msg'].innerHTML, '');
  fresh.click();
  assert.equal(fresh.els['save-hint'], undefined);   // Save's own words replace it
  fresh.els['save-alerts'].on.click();   // "Go to alerts" in what Save said: the Saved page, at the tile
  assert.deepEqual([fresh.opened(), fresh.toAlerts()], [1, 1]);
  // Saved already: the way to the tile, which says what to do if notifications are blocked or the offline copy is off.
  for (const can of ['yes', 'blocked', 'offline']) {
    const s = saveSetup({saved: true, can});
    assert.equal(s.els['save-hint'].innerHTML, `Alerts for this spot are set up on the Saved page. ${GO}`, can);
  }
  // iPhone Safari outside the Home Screen app: saving here gives no alerts, so it says what does, before and after Save.
  const ios = saveSetup({can: 'ios'});
  assert.match(ios.els['save-hint'].innerHTML, /^Alerts on iPhone and iPad need the Home Screen app: tap Share \(it may be in the menu by the web address\), then Add to Home Screen \(it may be under View More\)/);
  ios.click();
  assert.match(ios.els['save-msg'].innerHTML, /in the bar at the bottom\. Alerts on iPhone and iPad need the Home Screen app: .* save this spot in it\.$/);
  assert.doesNotMatch(ios.els['save-msg'].innerHTML, /Go to alerts/);
  // No web push here and no email: nothing promised, before or after.
  for (const can of ['none', 'inapp']) {
    const s = saveSetup({can});
    assert.equal(s.els['save-hint'], undefined, can);
    s.click();
    assert.equal(s.els['save-msg'].innerHTML, 'Saved on this device. Your saved spots are under <a href="/saved/" id="save-go">Saved</a>, in the bar at the bottom.', can);
  }
  // With email alerts on, a browser without push can still have them: the way to the tile.
  assert.equal(saveSetup({email: true, can: 'ios', saved: true}).els['save-hint'].innerHTML, `Alerts for this spot are set up on the Saved page. ${GO}`);
  // No alerts on this site at all: no line.
  assert.equal(saveSetup({push: false}).els['save-hint'], undefined);
});

test("Facebook's and Instagram's own browsers are told apart from the rest by their user agents", () => {
  const src = between('const IN_APP =', '\nconst b64');
  const read = (ua, ios = false) => [...vm.runInContext(src + ';[IN_APP, OWN_BROWSER]', vm.createContext({navigator: {userAgent: ua}, IOS: ios}))];
  assert.deepEqual(read('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 [FBAN/FBIOS;FBAV/480.0.0.0]', true), ['Facebook', 'Safari']);
  assert.deepEqual(read('Mozilla/5.0 (Linux; Android 14; Pixel 8; wv) AppleWebKit/537.36 Chrome/140.0 Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/480.0.0.0;]'), ['Facebook', 'your own browser, such as Chrome']);
  assert.deepEqual(read('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Instagram 350.0.0', true), ['Instagram', 'Safari']);
  assert.equal(read('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Version/18.0 Mobile/15E148 Safari/604.1', true)[0], '');
});

function card({inApp = '', ios = false, push = true} = {}) {
  const ctx = vm.createContext({DATA: {push: push ? {url: 'https://push.invalid/'} : null}, canPush: () => false, offlineOff: () => false,
    IN_APP: inApp, IOS: ios, OWN_BROWSER: ios ? 'Safari' : 'your own browser, such as Chrome', navigator: {standalone: false}});
  vm.runInContext(between('function alertsCard(', 'async function bindAlerts(') + ';this.alertsCard = alertsCard;', ctx);
  return ctx.alertsCard();
}

test("in Facebook's browser the alerts tile says to open the page in Safari first, not to tap Share", () => {
  const fb = card({inApp: 'Facebook', ios: true});
  assert.match(fb, /Alerts cannot be turned on in the Facebook app's browser\. Open this page in Safari \(the Facebook app's menu has an option for it\), then tap <b>Share<\/b> \(it may be in the menu by the web address\), then <b>Add to Home Screen<\/b> \(it may be under View More\), open SwimSignal from there and save your spots in it\./);
  assert.doesNotMatch(fb, /On iPhone and iPad, alerts work only/);
  assert.match(card({inApp: 'Instagram'}), /Open this page in your own browser, such as Chrome \(the Instagram app's menu has an option for it\) and save your spots there\./);
  // Safari on an iPhone keeps its own words, and the consent fold is unchanged before them.
  const safari = card({ios: true});
  assert.match(safari, /On iPhone and iPad, alerts work only in the Home Screen app: tap <b>Share<\/b> \(it may be in the menu by the web address\), then <b>Add to Home Screen<\/b> \(it may be under View More\)/);
  assert.match(safari, /<details class="more consent"><summary>What turning alerts on sends<\/summary>/);
});

test('a shared list says, before its button, that added it stays under Saved with alerts, and the note after points to them', () => {
  const shared = between('function renderShared(', 'function openSaved(');
  const lede = shared.indexOf('Once added, it stays under Saved, where you can set up alerts for its spots.'), note = shared.indexOf("You are in the ${IN_APP} app's browser."), add = shared.indexOf('id="sh-add"');
  assert.ok(lede > 0 && note > lede && add > note, 'the lede, then the in-app note, then Add to my lists');
  assert.match(shared, /alerts cannot be turned on here\. `/);
  assert.match(shared, /\(kept && \(DATA\.push \|\| DATA\.email\) \? ' To hear when one of its spots reaches high or very high risk: <button type="button" class="linkbtn small" id="to-alerts">Go to alerts<\/button>' : ''\)/);
  assert.match(between('function renderSaved(', 'function bindSavedPage('), /bindSwims\(\); bindToAlerts\(\);/);
});

test('"Go to alerts" brings the alerts heading into view and focuses it, and goes when there is no tile', () => {
  const src = between('function bindToAlerts(', 'function bindSavedPage(');
  const run = els => { const ctx = vm.createContext({document: {getElementById: id => els[id] || null}}); vm.runInContext(src + ';bindToAlerts();', ctx); };
  const els = {'to-alerts': el('to-alerts'), 'alerts-h': el('alerts-h')};
  run(els);
  els['to-alerts'].on.click();
  assert.equal(JSON.stringify(els['alerts-h'].scrolled), '{"block":"start"}');
  assert.equal(els['alerts-h'].tabIndex, -1);
  assert.ok(els['alerts-h'].focused);
  const lone = {'to-alerts': el('to-alerts')};
  run(lone);
  assert.ok(lone['to-alerts'].removed);
  assert.match(page, /#alerts-h \{ scroll-margin-top:calc\(var\(--header-h\) \+ 24px\); \}/);
});
