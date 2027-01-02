// SwimSignal: keeping it to hand (docs/DESIGN.md, "Sharing and keeping").
//   - Home Screen guidance, only once a place is saved, never over the first visit, and gone for good when put away.
//     On Home it is one folded line, and only for a browser that has come back to a saved place.
//   - A plain warning when the device is offline, with the forecast's issue time.
//   - A fresh load on coming back to a page left open for half an hour, as the earlier pages did.
//   - The saved places' own files fetched, so the offline copy has them before they are needed.
//   - Counts of sharing and installing, sent since the counting Worker took the names (COUNT). Nothing is stored
//     for them: 'share' is a press of a share button, not a message sent; 'sharedopen' is each load of a shared link;
//     'install' is the browser's own appinstalled, which an iPhone never sends, so iPhone installs are not counted.
(function () {
'use strict';
const esc = v => String(v == null ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const DISMISSED = 'dipcast.install';
const get = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
const set = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* asked again next time */ } };
const where = () => (window.PVAlerts && window.PVAlerts.where) || {};
const LOADED = Date.now(), STALE_MS = 30 * 60 * 1000;

// ------------------------------------------------------------------------------------------------ counts
// app.js countAction's rules, for three names of its own: 'share', 'sharedopen' and 'install', none with a place. The
// counting Worker takes them (actions/src/index.js, deployed 21 Dec 2026) and the privacy notice lists them
// (build_site.ACTIONS_PRIVACY). To stop sending them, set COUNT to false and take them out of the notice.
const COUNT = true;
function count(event) {
  const url = (document.querySelector('meta[name="swimsignal-actions"]') || {}).content || '';
  if (!COUNT || !url || get('dipcast.count') === 'off' || navigator.globalPrivacyControl === true || navigator.doNotTrack === '1') return;
  if (navigator.webdriver === true || /HeadlessChrome/.test(navigator.userAgent || '')) return;   // as countAction
  const body = JSON.stringify({ event });
  try { if (navigator.sendBeacon && navigator.sendBeacon(url, body)) return; } catch (e) { /* try fetch */ }
  try { fetch(url, { method: 'POST', body, keepalive: true, mode: 'no-cors', credentials: 'omit' }).catch(() => {}); } catch (e) { /* not counted */ }
}

// ------------------------------------------------------------------------------------------------ the Home Screen
let offer = null, ctx = null;
const mobile = () => /Android|iPhone|iPad|iPod|Mobile/.test(navigator.userAgent);
// Which advice fits this browser: '' means none.
function installKind(w = where(), ua = navigator.userAgent) {
  if (w.app) return '';
  if (w.inApp) return 'inapp';
  if (offer) return 'prompt';
  if (w.ios) return 'ios';
  if (/Android/.test(ua)) return 'menu';
  return '';   // a desktop browser with no prompt of its own
}
// The saved places as a link, which is how they cross to a browser or a Home Screen app that keeps its own storage.
function savedLink(ids) {
  const u = new URL(document.documentElement.dataset.home ? `${document.documentElement.dataset.home}?view=saved` : 'saved/', document.baseURI);
  return u.href + shareHash('My spots', ids);
}
function installCard(kind, ids) {
  const w = where(), el = document.createElement('section'); el.className = 'sx-install'; el.setAttribute('aria-labelledby', 'sx-install-h');
  const head = kind === 'inapp' ? `Saved places stay inside the ${esc(w.inApp)} app` : 'Open SwimSignal from your Home Screen';
  const body = {
    inapp: `<p>You are in the ${esc(w.inApp)} app's browser. To keep your places in ${w.ios ? 'Safari' : 'your own browser'}, copy their link, open it there and add the list.</p>`,
    prompt: '<p>One tap to your places, with the latest forecast kept for when there is no signal.</p>',
    ios: '<ol><li>Copy the link to your places.</li><li>Tap <b>Share</b> (it may be in the menu by the web address), then <b>Add to Home Screen</b> (it may be under View More).</li><li>Open SwimSignal there, go to Saved and paste the link: the Home Screen app starts empty.</li></ol>',
    menu: '<p>Open your browser\'s menu and choose <b>Add to Home screen</b> or <b>Install</b>.</p>',
  }[kind];
  el.innerHTML = `<h2 id="sx-install-h">${head}</h2>${body}<p class="sx-row">`
    + (kind === 'prompt' ? '<button type="button" class="btn primary" data-sx="install">Add to Home Screen</button>' : '')
    + (kind === 'ios' || kind === 'inapp' ? '<button type="button" class="btn" data-sx="copy">Copy the link to my places</button>' : '')
    + '<button type="button" class="textbtn" data-sx="no">Not now</button></p><p class="meta" data-sx="said" role="status"></p>';
  const say = t => { el.querySelector('[data-sx="said"]').textContent = t; };
  el.addEventListener('click', async e => {
    const b = e.target.closest('button[data-sx]'); if (!b) return;
    if (b.dataset.sx === 'no') { set(DISMISSED, String(Date.now())); el.remove(); return; }
    if (b.dataset.sx === 'copy') { const url = savedLink(ids); try { await navigator.clipboard.writeText(url); say('Link copied.'); } catch (err) { say(url); } return; }
    const p = offer; offer = null; if (!p) return;
    try { await p.prompt(); el.remove(); } catch (err) { say('Use your browser\'s menu instead: Add to Home screen.'); }
  });
  return el;
}
function mountInstall(x, main) {
  const old = main.querySelector('.sx-install'); if (old) old.remove();
  if (get(DISMISSED)) return;
  const saved = x.saved.filter(id => x.data.spots.some(s => s.id === id));
  const onSaved = x.route.view === 'saved' && !x.spot, onKept = x.spot && saved.includes(x.spot.id);
  const kind = installKind(), home = main.querySelector('.ret-keep');
  // On Home, only for a browser that has come back to a saved place (returning.js draws .ret-keep then), and folded.
  if (home) { home.innerHTML = ''; if (kind && saved.length) { const d = document.createElement('details'), c = installCard(kind, saved), h = c.querySelector('h2');
    d.innerHTML = `<summary>${h.innerHTML}</summary>`; h.className = 'sr'; d.append(c); home.append(d); c.addEventListener('click', () => { if (!c.isConnected) d.remove(); }); } return; }
  if (!kind || !saved.length || !(onSaved || onKept) || (onSaved && location.hash.startsWith('#list='))) return;
  // In the page's flow, above the foot: nothing is fixed to the screen, where the phone's tab bar is.
  const at = main.querySelector('footer'); main.insertBefore(installCard(kind, saved), at && at.parentElement === main ? at : null);
}

// ------------------------------------------------------------------------------------------------ offline and stale
function mountOffline() {
  const main = document.querySelector('#app main'); if (!main) return;
  const old = main.querySelector('.sx-offline'); if (old) old.remove();
  if (navigator.onLine !== false || !ctx) return;
  const when = window.PV.issuedWords(ctx.data, Date.now()).text;
  main.insertAdjacentHTML('afterbegin', `<p class="notice sx-offline" role="status"><b>You are offline.</b> This is the forecast kept on this device. ${esc(when)}. Conditions may have changed: check the signs at the water.</p>`);
}
// Words typed and not sent, or a field in use: a reload would lose them.
const busy = () => { const a = document.activeElement;
  if (a && a.matches && a.matches('input:not([type=checkbox]):not([type=radio]), textarea, select')) return true;
  return typeof DRAFTS !== 'undefined' && [...DRAFTS.values()].some(d => d.photos || d.fields.some(f => f.value || f.checked)); };
const due = (nowMs, loaded = LOADED) => nowMs - loaded > STALE_MS && navigator.onLine !== false && !busy();

// ------------------------------------------------------------------------------------------------ the offline copy
const fetched = new Set();
function keepSaved(x) {
  if (!('serviceWorker' in navigator) || !navigator.serviceWorker.controller || navigator.onLine === false) return;
  for (const id of x.saved) {
    const s = x.data.spots.find(p => p.id === id); if (!s || fetched.has(id)) continue; fetched.add(id);
    for (const f of [s.detail_file ? `data/${s.detail_file}` : '', `data/upstream/${encodeURIComponent(id)}.json`, `spot/${encodeURIComponent(id)}/`].filter(Boolean)) fetch(f).catch(() => fetched.delete(id));
  }
}

// x: what app.js has just drawn (its one call, at the end of draw()).
function mount(x) {
  ctx = x;
  const main = document.querySelector('#app main'); if (!main || !x.data) return;
  mountInstall(x, main); mountOffline(); keepSaved(x);
}

if (typeof window !== 'undefined' && window.addEventListener) {
  window.addEventListener('beforeinstallprompt', e => { e.preventDefault(); offer = e; if (ctx) mount(ctx); });
  window.addEventListener('appinstalled', () => { offer = null; count('install'); const c = document.querySelector('.sx-install'); if (c) c.remove(); });
  window.addEventListener('online', () => { if (due(Date.now())) location.reload(); else mountOffline(); });
  window.addEventListener('offline', mountOffline);
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible' && due(Date.now())) location.reload(); });
  // The offline copy takes over a moment after a first visit: the saved places' files are asked for once it has.
  if ('serviceWorker' in navigator && navigator.serviceWorker.addEventListener) navigator.serviceWorker.addEventListener('controllerchange', () => { if (ctx) keepSaved(ctx); });
  // The page's own share buttons (app.js), counted as this file's are.
  document.addEventListener('click', e => { if (e.target.closest && e.target.closest('[data-do="share"], [data-do="chat-text"], [data-do="share-picture"], [data-do="share-list"]')) count('share'); }, true);
  // A link that arrived by a share is counted once, and the mark taken off the address so it is not passed on.
  const u = new URL(location.href);
  const marked = u.searchParams.get('via') === 'share';
  if (marked || u.hash.startsWith('#list=')) count('sharedopen');
  if (marked) { u.searchParams.delete('via'); history.replaceState(history.state, '', u); }
}
window.PVKeep = { mount, count, installKind, savedLink, due, setOffer: o => { offer = o; } };
})();
