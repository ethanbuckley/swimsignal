// SwimSignal: counting a return to a saved beach, and what the beach pages need to count at all
// (docs/RETURNING-2026-12.md, "Counting it"). window.PVBack, read by app.js, returning.js and a beach page's Save
// button (water_pages.SAVE_SCRIPT). Saved forecast places are told apart by returning.js's notes of a past look; a
// saved beach has none, so this browser keeps the day each was last shown (SEEN), and the day a return was last
// counted (LAST), which saved places and saved beaches share: at most one 'savedback' a day for a browser. Neither is
// sent. Nothing is kept or sent where the counter is off or the browser has objected, by countAction's rules.
(function () {
'use strict';
const SEEN = 'swimsignal.waters.seen', LAST = 'dipcast.savedback';
const get = k => { try { return localStorage.getItem(k); } catch (e) { return null; } };
const put = (k, v) => { try { localStorage.setItem(k, v); return true; } catch (e) { return false; } };
const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
const url = () => (document.querySelector('meta[name="swimsignal-actions"]') || {}).content || '';
const countable = () => !!url() && get('dipcast.count') !== 'off' && navigator.globalPrivacyControl !== true && navigator.doNotTrack !== '1'
  && navigator.webdriver !== true && !/HeadlessChrome/.test(navigator.userAgent || '');
function forget() { try { localStorage.removeItem(SEEN); localStorage.removeItem(LAST); } catch (e) { /* nothing kept */ } }
const read = () => { try { const v = JSON.parse(get(SEEN) || '{}'); return v && typeof v === 'object' && !Array.isArray(v) ? v : {}; } catch (e) { return {}; } };

// For the beach pages, which do not load app.js; app.js counts with its own countAction.
function send(event, id) {
  if (!countable()) return;
  const body = JSON.stringify(id ? { event, spot_id: id } : { event });
  try { if (navigator.sendBeacon && navigator.sendBeacon(url(), body)) return; } catch (e) { /* try fetch */ }
  try { fetch(url(), { method: 'POST', body, keepalive: true, mode: 'no-cors', credentials: 'omit' }).catch(() => {}); } catch (e) { /* not counted */ }
}
// True the first time it is asked on a day; false after, and where nothing is counted or the day cannot be kept.
function once() {
  const day = today(); if (!countable() || get(LAST) === day) return false;
  return put(LAST, day);
}
// A beach just saved: shown today, so it is not a return until another day.
function saved(id) { if (countable()) put(SEEN, JSON.stringify({ ...read(), [id]: today() })); }
// The saved beaches now on the page (shown), of all the saved ones (all). A return is one shown on an earlier day, where
// none has been shown today already.
function looked(shown, all) {
  if (!countable()) { forget(); return false; }
  if (!shown.length) return false;
  const was = read(), day = today(), now = {};
  const back = shown.some(id => was[id] && was[id] < day) && !all.some(id => was[id] >= day);
  for (const id of all) if (shown.includes(id)) now[id] = day; else if (was[id]) now[id] = was[id];
  if (!put(SEEN, JSON.stringify(now)) || !back || !once()) return false;
  send('savedback'); return true;
}
window.PVBack = { send, once, saved, looked, countable };
})();
