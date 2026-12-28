// Named lists of saved spots (the Saved page, saved/), and the links that share a list or a plan.
// The page draws them (index.html, renderSaved and renderShared); the rules are here, where Node can
// test them.
//
// A plain script, as plan.js: globals in the page, exports in Node. Every name here is a global in the
// page, so each is one the page's other scripts do not use.
//
// Kept in this browser's local storage, under 'dipcast.lists':
//   {"v": 1, "current": "l2", "lists": [{"id": "l1", "name": "My spots", "spots": ["wharfe-burnsall"]}, ...]}
// "current" is the list the Saved page shows, and the one Save on a spot's page adds to. Before
// lists (October 2026) the saved spots were one list of ids under 'dipcast.saved'. The page still
// writes that key, as every spot in every list, so that a page from an older build (a tab left open,
// or the offline copy before it updates) and a rolled-back build still see every saved spot.
const listsRules = () => typeof storedList === 'function' ? { storedList } : require('./experience.js');

const LISTS_KEY = 'dipcast.lists';
const FIRST_LIST = 'My spots';       // the name the one list from before lists takes
const SHARED_LIST = 'Shared list';   // a link without a name: the saved/#spots= links made before lists
const LIST_NAME_MAX = 40;            // characters in a list's name
const LINK_SPOTS_MAX = 200;          // spots read from a link (there are about 100 spots in all)
const SPOT_ID_MAX = 100;             // characters in a spot's id, from storage or a link

// ------------------------------------------------------------------------------ reading them safely
// A name as typed, or as a link or storage gives it: text only, control and direction characters
// taken out, spaces collapsed, at most LIST_NAME_MAX characters (counted as a reader sees them, so an
// emoji is not cut in half). Anything but text is no name.
const listName = t => typeof t !== 'string' ? ''
  : Array.from(t.replace(/[\u0000-\u001f\u007f-\u009f\u00ad\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]/g, ' ').replace(/\s+/g, ' ').trim())
    .slice(0, LIST_NAME_MAX).join('').trim();
// Spot ids: text of a sane length, each once, in order.
const listIds = ids => [...new Set((Array.isArray(ids) ? ids : []).filter(id => typeof id === 'string' && id.length > 0 && id.length <= SPOT_ID_MAX))];
const sameListName = (a, b) => a.toLocaleLowerCase('en-GB') === b.toLocaleLowerCase('en-GB');
// A name no other list has: "Weekend", then "Weekend 2", "Weekend 3". except: the list being renamed.
function freeListName(lists, name, except = null) {
  const taken = n => lists.some(l => l.id !== except && sameListName(l.name, n));
  if (!taken(name)) return name;
  for (let k = 2; ; k++) {
    const tail = ` ${k}`, n = Array.from(name).slice(0, LIST_NAME_MAX - tail.length).join('').trim() + tail;
    if (!taken(n)) return n;
  }
}
const freeListId = lists => { let k = 1; while (lists.some(l => l.id === `l${k}`)) k++; return `l${k}`; };

// The lists, from what storage holds: the lists' text (LISTS_KEY) and the old single list's
// ('dipcast.saved'). Nothing saved is lost and nothing stored can stop the page:
// - no lists yet (the first visit since lists came), or lists that cannot be read: the old list
//   becomes the first list, "My spots";
// - a list that is not an object is skipped; a name that is not text reads "My spots"; spots that are
//   not ids are dropped; a list without a usable id gets a new one;
// - a spot in the old list that no list holds is added to the first list. A page from before lists
//   can only have added it, and dropping it would lose a saved spot. A spot missing from the old list
//   is never taken out of a list: the old list may be empty or broken for other reasons.
function readLists(text, savedText) {
  let v = null; try { v = JSON.parse(text || 'null'); } catch (e) { v = null; }
  const lists = [];
  for (const l of v && typeof v === 'object' && Array.isArray(v.lists) ? v.lists : []) {
    if (!l || typeof l !== 'object' || Array.isArray(l)) continue;
    const id = typeof l.id === 'string' && /^[A-Za-z0-9_-]{1,16}$/.test(l.id) && !lists.some(x => x.id === l.id) ? l.id : freeListId(lists);
    lists.push({ id, name: freeListName(lists, listName(l.name) || FIRST_LIST), spots: listIds(l.spots) });
  }
  if (!lists.length) lists.push({ id: 'l1', name: FIRST_LIST, spots: [] });
  const have = new Set(lists.flatMap(l => l.spots));
  for (const id of listIds(listsRules().storedList(savedText))) if (!have.has(id)) { lists[0].spots.push(id); have.add(id); }
  const current = v && typeof v === 'object' && lists.some(l => l.id === v.current) ? v.current : lists[0].id;
  return { current, lists };
}
// What a change to storage holds, if it is lists at all: another tab's write is followed only then.
const listsReadable = text => { try { const v = JSON.parse(text); return !!v && typeof v === 'object' && Array.isArray(v.lists); } catch (e) { return false; } };
const listsText = state => JSON.stringify({ v: 1, current: state.current, lists: state.lists });
// Every saved spot, each once, in the lists' order: the old key, the alerts and the list's Saved group.
const allSaved = state => [...new Set(state.lists.flatMap(l => l.spots))];
const listById = (state, id) => state.lists.find(l => l.id === id) || state.lists[0];
const shownList = state => listById(state, state.current);

// ------------------------------------------------------------------------------ changing them
// Each returns new lists and leaves the old ones as they were.
const withSpots = (state, id, f) => ({ ...state, lists: state.lists.map(l => l.id === id ? { ...l, spots: f(l.spots) } : l) });
// A spot into a list, at a place (Undo puts it back where it was) or at the end; once only.
const addToList = (state, id, spot, at = Infinity) => withSpots(state, id, s => s.includes(spot) ? s : [...s.slice(0, at), spot, ...s.slice(at)]);
const removeFromList = (state, id, spot) => withSpots(state, id, s => s.filter(x => x !== spot));
const moveToList = (state, spot, from, to) => from === to ? state : addToList(removeFromList(state, from, spot), to, spot);
const copyToList = (state, spot, to) => addToList(state, to, spot);
// A new list, shown from now on. A name in use gets a number.
function makeList(state, name, spots = []) {
  const id = freeListId(state.lists);
  return { current: id, lists: [...state.lists, { id, name: freeListName(state.lists, listName(name) || 'New list'), spots: listIds(spots) }] };
}
// A shared list added to my lists (the shared view's Add to my lists). Someone with nothing saved has
// only the empty "My spots" that readLists makes on a first visit; the shared list takes its place, so a
// newcomer from a link has one list, not an empty "My spots" chip beside it (phone audit, 25 Oct 2026).
// Anything saved, another list, or "My spots" renamed: added beside them, as makeList.
function addSharedList(state, name, spots) {
  const only = state.lists.length === 1 ? state.lists[0] : null;
  if (only && !only.spots.length && only.name === FIRST_LIST) return makeList({ current: only.id, lists: [] }, name, spots);
  return makeList(state, name, spots);
}
function renameList(state, id, name) {
  const n = listName(name); if (!n) return state;
  return { ...state, lists: state.lists.map(l => l.id === id ? { ...l, name: freeListName(state.lists, n, id) } : l) };
}
// The last list deleted leaves an empty "My spots", so there is always a list to save to.
function deleteList(state, id) {
  const lists = state.lists.filter(l => l.id !== id);
  if (!lists.length) return { current: 'l1', lists: [{ id: 'l1', name: FIRST_LIST, spots: [] }] };
  return { current: lists.some(l => l.id === state.current) ? state.current : lists[0].id, lists };
}
const pickList = (state, id) => state.lists.some(l => l.id === id) ? { ...state, current: id } : state;
// Spots gone from the forecast, out of every list.
const keepSpots = (state, keep) => ({ ...state, lists: state.lists.map(l => ({ ...l, spots: l.spots.filter(keep) })) });
// A list with this name and these spots, in any order: a shared list already added.
function sameList(state, name, spots) {
  const want = [...new Set(spots)].sort().join('\n');
  return state.lists.find(l => sameListName(l.name, name) && [...l.spots].sort().join('\n') === want) || null;
}

// ------------------------------------------------------------------------------ in a link
// A list in a link: saved/#list=Weekend&spots=wharfe-burnsall,grasmere. A plan's adds its day:
// saved/#list=Plan%20for%20Saturday%2010%20Oct&day=2026-10-10&spots=... The link holds that and
// nothing else: not where a plan starts from, not the other lists. After the #, so it never reaches a
// server. The spots come last, so a link an app cuts short loses spots rather than the name.
function shareHash(name, spots, day = null) {
  return `#list=${encodeURIComponent(listName(name))}${day ? `&day=${day}` : ''}&spots=${listIds(spots).map(encodeURIComponent).join(',')}`;
}
// What a link holds, or null when it is not a list. A link from before lists (#spots=a,b) has no
// name and reads "Shared list". Valid dates outside the forecast window remain as requestedDay;
// malformed dates are ignored. Unreadable names or ids are dropped, and at most LINK_SPOTS_MAX spots are read.
function readShared(hash, dates = []) {
  const parts = String(hash || '').replace(/^#/, '').split('&').map(p => { const i = p.indexOf('='); return i < 0 ? [p, ''] : [p.slice(0, i), p.slice(i + 1)]; });
  const raw = k => { const p = parts.find(([key]) => key === k); return p ? p[1] : null; };
  const dec = s => { try { return decodeURIComponent(s); } catch (e) { return ''; } };
  if (raw('spots') === null) return null;
  const spots = listIds(raw('spots').split(',').map(dec)).slice(0, LINK_SPOTS_MAX);
  const name = listName(dec((raw('list') || '').replace(/\+/g, ' ')));
  const day = raw('day');
  const validDay = /^\d{4}-\d{2}-\d{2}$/.test(day || '') && !Number.isNaN(Date.parse(day)) && new Date(day).toISOString().slice(0, 10) === day;
  return { name: name || SHARED_LIST, spots, day: dates.includes(day) ? day : null,
    ...(validDay && dates.length && !dates.includes(day) ? { requestedDay: day } : {}) };
}
// A list's link, pasted on the Saved page. The Home Screen app on an iPhone has no address bar to open
// a link in, and keeps its lists apart from Safari's (phone audit, 25 Oct 2026), so a link someone sent,
// or one copied with Share this list in Safari, is pasted there and opens as a shared list. Only a
// link to a Saved page of this site that holds a list is taken: { hash } (the part after the #, read
// again by readShared when it is shown), or { why } for anything else. origin: the page's own; a link
// to swimsignal.co.uk is this site's too, wherever the page is served from. The path may be under a
// folder (the site works at any address) and may lack its last slash, as a link typed by hand can.
const PASTE_MAX = 8000;   // characters in a pasted link: a list of every spot (about 100 ids) is under this
const SITE_HOSTS = ['swimsignal.co.uk', 'www.swimsignal.co.uk'];
function pastedList(text, origin) {
  const t = typeof text === 'string' ? text.trim() : '';
  if (!t) return { why: 'empty' };
  if (t.length > PASTE_MAX) return { why: 'long' };
  let u = null, here = null;
  try { u = new URL(t); } catch (e) { return { why: 'notlink' }; }
  try { here = new URL(origin); } catch (e) { here = null; }
  if (!/^https?:$/.test(u.protocol) || !(SITE_HOSTS.includes(u.host) || (here && u.host === here.host))) return { why: 'site' };
  const sh = /\/saved(\/(index\.html)?)?$/.test(u.pathname) ? readShared(u.hash) : null;
  return sh && sh.spots.length ? { hash: u.hash } : { why: 'notlist' };
}
// A list as a sites view (sites.html, sites.js): one printable page with each spot's five days, for a
// centre, a club or a council. sites.html#spots=wharfe-burnsall,grasmere&name=Club%20launches: the spots
// and the name, nothing else, after the # as a shared list's link. Without a name, no name part.
function sitesHash(name, spots) {
  const n = listName(name);
  return `#spots=${listIds(spots).map(encodeURIComponent).join(',')}${n ? `&name=${encodeURIComponent(n)}` : ''}`;
}
// A plan, shared as a list, is named for its day: "Plan for Saturday 10 Oct".
const planListName = iso => 'Plan for ' + new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'short' });

// ------------------------------------------------------------------------------ the Saved page as a starting page
// The places on it, grouped (2 Nov 2026): with more than one list, the list shown is the group, under its
// name, since its chips already choose it and Share, Compare and Save act on it; with one list, its spots by
// area, in the order saved inside each area and the areas in the order their first spot was saved.
// spots: [{id, area}], in the list's order. Returns [[heading, spots]]; a spot without an area goes under "Other".
function savedGroups(spots, listNameShown = null) {
  if (listNameShown) return spots.length ? [[listNameShown, spots]] : [];
  const out = new Map();
  for (const s of spots) { const a = s.area || 'Other'; if (!out.has(a)) out.set(a, []); out.get(a).push(s); }
  return [...out];
}
// The spots alerts cover: every saved spot the forecast has, less those turned off one by one (off). The
// browser's record of what it sent (index.html, PUSH_KEY) keeps `off`; the saved lists are untouched.
const alertSpots = (saved, known, off = []) => [...saved].filter(id => known.has(id) && !off.includes(id));
// What a saved spot's card says about alerts, from what the page knows:
//   push, email   the build set up notifications (DATA.push) or email alerts (DATA.email)
//   can           'yes', or why this browser cannot have notifications: 'blocked' (refused in its settings),
//                 'ios' (iPhone or iPad outside the Home Screen app), 'inapp' (Facebook's or Instagram's browser),
//                 'offline' (the offline copy is turned off) or 'none' (no web push)
//   on            notifications on in this browser, off, or null while that is being checked
//   off           this spot turned off on its own
//   down          the alert service did not answer the last change asked of it
//   advice        the build turned on alerts for official advice newly shown at a saved spot (DATA.push.advice)
// Returns { kind, text, toggle, checked, link }: toggle, a tick for this spot; link, "Set up alerts" to the
// Alerts tile, which holds the consent wording, so nothing is turned on from a card.
function spotAlert({ push = false, email = false, can = 'none', on = null, off = false, down = false, advice = false } = {}) {
  const r = (kind, text, extra = {}) => ({ kind, text, toggle: false, checked: false, link: false, ...extra });
  if (!push && !email) return r('none', '');
  if (push && can === 'yes' && on === true) {
    const t = { toggle: true, checked: !off };
    if (down) return r('down', 'The alert service did not answer, so alerts for this spot are as they were. Try again later.', t);
    return off ? r('muted', 'No alerts for this spot. Your other saved spots still have them.', t)
      : r('on', advice ? 'A notification if it reaches high or very high risk, or if official advice is newly shown there.'
        : 'A notification if it reaches high or very high risk.', t);
  }
  if (down) return r('down', 'The alert service did not answer, so alerts could not be checked. Try again later.', { link: true });
  if (push && can === 'yes') return on === null ? r('checking', '') : r('off', 'Alerts are off.', { link: true });
  // No notifications here, for whatever reason: the Alerts tile says why, and what to do, once (index.html, alertsCard).
  // Blocked in the browser's settings until 6 Nov 2026, and the rest (an iPhone outside the Home Screen app, an in-app
  // browser, the offline copy off, no web push) until 8 Nov 2026, every saved card said it too: "Notifications cannot
  // be had in this browser." under each, then the tile below them. Where email alerts exist, the tile holds their form.
  if (push && can === 'blocked') return r('blocked', '');
  return r('unavailable', '');
}
// The line under Save on a spot's page (index.html, bindSave): where alerts for this spot are set up. The Alerts
// tile on the Saved page holds what they cover and what turning them on sends, and says what to do when this
// browser has notifications blocked or the offline copy off; it is drawn only once a spot is saved, so an
// unsaved spot is told to save first. push, email and can as for spotAlert; saved, the spot is in the shown list.
// Returns { text, go }: go, "Go to alerts", which opens the Saved page at the tile.
//   iPhone or iPad outside the Home Screen app, no email: saving here gives no alerts, so what to do instead.
//   No web push at all (or Facebook's or Instagram's browser), no email: nothing, rather than a way that ends nowhere.
function saveAlertHint({ push = false, email = false, can = 'none', saved = false } = {}) {
  const r = (text, go = false) => ({ text, go });
  if (!push && !email) return r('');
  if (!email && can === 'ios') return r('Alerts on iPhone and iPad need the Home Screen app: tap Share, then Add to Home Screen, open SwimSignal from there and save this spot in it.');
  if (!email && (can === 'none' || can === 'inapp')) return r('');
  return saved ? r('Alerts for this spot are set up on the Saved page.', true) : r('Save this spot to have alerts for it.');
}
// Notifications blocked for the site (the Alerts tile, index.html alertsCard): where to allow them again, for the
// device in hand. Until 7 Nov 2026 the tile said only that they were blocked, beside a "Turn on alerts" button that
// could not work: the browser refuses without asking once a site is blocked.
//   ios     an iPhone or iPad: web push there runs only in the Home Screen app, which has its own entry in Settings
//   app     opened from the Home Screen or as an installed app elsewhere: no web address to tap
//   safari  Safari on a Mac, which keeps a site's notifications in its own settings, not by the address
//   touch   a phone or tablet: tap, not click
function unblockHow({ ios = false, app = false, safari = false, touch = false } = {}) {
  const back = ' Then come back to this page.';
  if (ios) return 'To allow them, open Settings, then Notifications, then SwimSignal, and turn on Allow Notifications.' + back;
  if (app) return 'To allow them, turn on notifications for SwimSignal in your device\'s settings for apps.' + back;
  if (safari) return 'To allow them, open Safari\'s Settings, then Websites, then Notifications, and set this site to Allow.' + back;
  return `To allow them, ${touch ? 'tap' : 'click'} the icon to the left of the web address, then turn on Notifications${touch ? ' (it may be under Permissions)' : ''}.` + back;
}

// The Alerts tile's message when the browser's question about notifications got no "Allow" and the site is not blocked
// (index.html, bindAlerts). A blocked site is drawn as blocked instead, with unblockHow. Until 8 Nov 2026 this read "Could
// not change alerts: notifications are not allowed for this site.", which said neither what happened nor what to do.
//   answer  what Notification.requestPermission() gave: 'default' when the question was closed without a choice
//           (Chrome, Firefox), 'denied' when the browser refused without blocking the site for good
//   again   this already happened once on this visit
// Closed once: asking again works. Chrome stops asking a site for 7 days after the third close, and Firefox can refuse
// for a while after "Block" without remembering it; neither may then read as blocked, so a second refusal, or a
// refusal that is not a block, says where to allow them instead. how: unblockHow's device flags.
function notAllowedSaid({ answer = 'default', again = false, ...how } = {}) {
  const said = 'You did not allow notifications, so alerts are still off.';
  if (answer === 'default' && !again) return `${said} ${how.touch ? 'Tap' : 'Click'} Turn on alerts to be asked again.`;
  return `${said} Your browser may not ask again for a while. ${unblockHow(how)}`;
}

// ------------------------------------------------------------------------------ a raised spot: back to low risk, or a date
// Moved here from index.html (1 Dec 2026) so the redesign's place page (preview/app.js, mountClear) draws the same
// button, the same words and keeps the same requests as the earlier app. They need levels.js's day rules in the page
// (daily, hasData, risk, rank, today, dayWord, dayName, addDays), which both pages load first.
const alertEsc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
// The day a raised spot is forecast low (11 Nov 2026; docs/DESIGN.md, "The day it is forecast low"): the first of the
// five days at low risk after a raised one, as the five days' sentence finds it (levels.js, backToLow), and never today.
function clearDay(d) {
  if (!daily(d)) return null;
  const ls = d.days.slice(0, 5).filter(x => x.date >= today()).map(x => ({ x, l: hasData(x) ? risk(d, x).level : null }));
  const up = ls.findIndex(o => rank(o.l) >= 1), back = up < 0 ? null : ls.slice(up + 1).find(o => o.l === 'low');
  return back && back.x.date > today() ? back.x.date : null;
}
// The way to hear about it, under the five days. Two forms, by what the build has turned on:
// - "Tell me when it is back to low risk" (DATA.push.clears, DIPCAST_PUSH_CLEARS; the Worker's clears.js): one message
//   the first time a build gives this spot the level low, then the request is gone; it lapses after 14 days. Until 11
//   Nov 2026 the alert service sent warnings only, because a message that a spot had fallen back "would read as an
//   all-clear"; Ethan chose to offer this one, asked for spot by spot. So the line under the button says it is the
//   forecast's level, not a test of the water, and the message ends with the page's own caveat.
// - Otherwise, where a low day is ahead (clearDay), alerts for that date (spotdate.js; the Worker's dates.js), which
//   the organisers' page and a plan's outing already ask for: a message each time that day's level here changes.
// With alerts not yet on in this browser it points to the Saved page, where what turning them on sends is said; where
// this browser cannot have notifications it says nothing, as a saved card does (the Alerts tile says why, once).
const ALERT_BELL = '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 16v-5a6 6 0 0 1 12 0v5l1.5 2h-15Z"/><path d="M10 20.5h4"/></svg>';
function clearAlert({ state, kind = 'date', date, on, saved }) {
  if ((kind === 'date' && !date) || (state !== 'on' && state !== 'off')) return '';
  const at = date ? new Date(date + 'T12:00:00') : null, day = at ? at.toLocaleDateString('en-GB', { weekday: 'long' }) : '';
  const go = `<a href="${alertEsc(saved)}" id="clear-to-alerts">Go to alerts</a>`;
  if (kind === 'low') {
    if (state === 'off') return `<p class="small muted">To hear when this spot is back to low risk, first turn on alerts in this browser, from the Saved page. ${go}</p>`;
    return on ? `<p class="clear-on">You will get one message when this spot's forecast level is low risk again. The request lapses after ${CLEAR_DAYS} days.</p><button type="button" class="btn quiet" data-clear="stop">Stop this alert</button>`
      : `<button type="button" class="btn primary" data-clear="add">${ALERT_BELL}Tell me when it is back to low risk</button>`
        + `<p class="small muted">One message, the first time this spot's forecast level is low risk again${date ? `: the forecast says ${dayName(date)}` : ''}. The forecast's level, not a test of the water.</p>`;
  }
  const full = at.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
  if (state === 'off') return `<p class="small muted">To hear if ${day}'s forecast here changes, first turn on alerts in this browser, from the Saved page. ${go}</p>`;
  return on ? `<p class="clear-on">Alerts are on for ${full} here: a message each time that day's level changes.</p><button type="button" class="btn quiet" data-clear="stop">Stop alerts for ${day}</button>`
    : `<button type="button" class="btn" data-clear="add">${ALERT_BELL}Alert me if ${day}'s forecast changes</button>`
      + `<p class="small muted">Forecast low risk ${dayWord(date)}. A message each time that day's level here changes, up or down.</p>`;
}
// The spots this browser asked to hear about, kept to show which are on (dipcast.pushclears): {endpoint, clears: [{spot,
// until}]}, each with the day it lapses, as the Worker keeps it. The Worker deletes a request when it answers it and
// cannot tell the page, so the page forgets one when it sees its spot at low risk (forgetClear), or when it lapses.
const CLEARS_KEY = 'dipcast.pushclears', CLEAR_DAYS = 14;
const keptClears = (raw, endpoint, t) => { let v = null; try { v = JSON.parse(raw || 'null'); } catch (e) { /* none */ }
  return v && v.endpoint === endpoint && Array.isArray(v.clears) ? v.clears.filter(c => c && typeof c.spot === 'string' && typeof c.until === 'string' && c.until >= t) : []; };
const withClear = (list, spot, on, t) => on ? (list.some(c => c.spot === spot) ? list : [...list, { spot, until: addDays(t, CLEAR_DAYS) }]) : list.filter(c => c.spot !== spot);
// What POST /subscribe gets: the push subscription and the spots asked about, nothing else (the saved spots, the
// weekly note and the dates, left out, stay as the Worker has them). Throws with the words the page shows.
async function sendClears(url, sub, list, fetcher = fetch) {
  const res = await fetcher(url + 'subscribe', { method: 'POST', signal: AbortSignal.timeout(15000), headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ subscription: sub.toJSON(), clears: list.map(c => c.spot) }) }).catch(() => { throw new Error('the alert service could not be reached. Check your connection and try again'); });
  if (!res.ok) { const why = (await res.text().catch(() => '')).slice(0, 120); throw new Error(res.status === 400 && why ? why : `the alert service answered ${res.status}`); }
}
function forgetClear(id) {
  try { const v = JSON.parse(localStorage.getItem(CLEARS_KEY) || 'null');
    if (v && Array.isArray(v.clears) && v.clears.some(c => c && c.spot === id)) localStorage.setItem(CLEARS_KEY, JSON.stringify({ ...v, clears: v.clears.filter(c => c && c.spot !== id) })); } catch (e) { /* nothing kept */ }
}

if (typeof module === 'object' && module.exports) {
  module.exports = { LISTS_KEY, FIRST_LIST, SHARED_LIST, LIST_NAME_MAX, LINK_SPOTS_MAX, listName, listIds, freeListName, readLists, listsReadable,
    listsText, allSaved, listById, shownList, addToList, removeFromList, moveToList, copyToList, makeList, renameList, deleteList, pickList,
    keepSpots, sameList, shareHash, readShared, PASTE_MAX, pastedList, planListName, sitesHash, addSharedList, savedGroups, alertSpots, spotAlert, saveAlertHint, unblockHow, notAllowedSaid,
    clearDay, clearAlert, CLEARS_KEY, CLEAR_DAYS, keptClears, withClear, sendClears, forgetClear };
}

// ------------------------------------------------------------------------------ a saved place: days that suit you
// (14 Dec 2026; docs/DESIGN.md, "Days that suit you"; the Worker's suits.js.) On a saved place's page, once the build
// turns it on (DATA.push.suits, DIPCAST_PUSH_SUITS): the swimmer picks a level of risk, the water, which days and the
// time of day, and the alert service sends one message when a coming day in the forecast matches, at most one a day
// for the place. The choices are the Worker's fixed lists, so the page cannot send one it refuses. Here are the words,
// the form and what is kept in this browser (dipcast.pushsuits) to show which are on; preview/app.js (mountSuits) binds
// them. Nothing is turned on from a place: with alerts off it points to the Saved page, as the date alert does.
const SUITS_KEY = 'dipcast.pushsuits', SUITS_MAX = 10;
const SUIT_CHOICES = {
  max: [['low', 'Low risk'], ['moderate', 'Low or moderate risk']],
  min_c: [[0, 'Any temperature'], [8, 'At least 8 °C'], [10, 'At least 10 °C'], [12, 'At least 12 °C'], [14, 'At least 14 °C'], [16, 'At least 16 °C']],
  days: [['any', 'Any day'], ['weekend', 'Weekends'], ['weekday', 'Weekdays']],
  time: [['any', 'Any time'], ['morning', 'Mornings, sunrise by 7:30'], ['evening', 'Evenings, sunset 6 pm or later']],
};
const SUIT_DEFAULT = { max: 'low', min_c: 0, days: 'weekend', time: 'any' };
// The choices as a phrase: "Low risk, water at least 10 °C, weekend mornings".
function suitWords(p) {
  const risk = p.max === 'moderate' ? 'Low or moderate risk' : 'Low risk', water = p.min_c > 0 ? `, water at least ${p.min_c} °C` : '';
  const day = { any: '', weekend: 'weekend', weekday: 'weekday' }[p.days] || '', time = { any: '', morning: 'mornings', evening: 'evenings' }[p.time] || '';
  const when = time ? (day ? `${day} ${time}` : time) : day ? `${day}s` : 'any day';
  return `${risk}${water}, ${when}`;
}
// What this browser asked for, kept to show it (dipcast.pushsuits): {endpoint, suits: [{spot, max, min_c, days, time}]}.
const keptSuits = (raw, endpoint) => { let v = null; try { v = JSON.parse(raw || 'null'); } catch (e) { /* none */ }
  const ok = p => p && typeof p.spot === 'string' && SUIT_CHOICES.max.some(c => c[0] === p.max) && SUIT_CHOICES.min_c.some(c => c[0] === p.min_c)
    && SUIT_CHOICES.days.some(c => c[0] === p.days) && SUIT_CHOICES.time.some(c => c[0] === p.time);
  return v && v.endpoint === endpoint && Array.isArray(v.suits) ? v.suits.filter(ok).map(({ spot, max, min_c, days, time }) => ({ spot, max, min_c, days, time })) : []; };
// The list with this place's choices set (pick) or taken off (null).
const withSuit = (list, spot, pick) => [...list.filter(p => p.spot !== spot), ...(pick ? [{ spot, max: pick.max, min_c: pick.min_c, days: pick.days, time: pick.time }] : [])];
// What POST /subscribe gets: the push subscription and the whole list of choices, nothing else (the saved spots, the
// weekly note, dates and back to low risk, left out, stay as the Worker has them). Throws with the words the page shows.
async function sendSuits(url, sub, list, fetcher = fetch) {
  const res = await fetcher(url + 'subscribe', { method: 'POST', signal: AbortSignal.timeout(15000), headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ subscription: sub.toJSON(), suits: list }) }).catch(() => { throw new Error('the alert service could not be reached. Check your connection and try again'); });
  if (!res.ok) { const why = (await res.text().catch(() => '')).slice(0, 120); throw new Error(res.status === 400 && why ? why : `the alert service answered ${res.status}`); }
}
// The part of a saved place's page. state: outing.js outingPushState's ('on', 'off'; anything else draws nothing, as a
// saved card does where notifications cannot be had). pick: this place's choices, or null. editing: the form is open.
// water: the place has a water figure for the days ahead, so the water choice is offered. full: ten places are set.
function suitAlert({ state, pick, editing, water, full, saved }) {
  if (state !== 'on' && state !== 'off') return '';
  if (state === 'off') return `<p class="small muted">To be told when a coming day here matches what suits you, first turn on alerts in this browser, from the Saved page. <a href="${alertEsc(saved)}" id="suit-to-alerts">Go to alerts</a></p>`;
  if (!editing && pick) return `<p class="clear-on">Alert on: ${alertEsc(suitWords(pick))}. One message when a coming day here matches, at most one a day.</p>`
    + '<p class="suit-do"><button type="button" class="btn quiet" data-suit="edit">Change</button><button type="button" class="btn quiet" data-suit="stop">Stop this alert</button></p>';
  if (!editing) return full ? `<p class="small muted">Alerts for days that suit you are set at ${SUITS_MAX} places, the most there can be. Stop one to set one here.</p>`
    : `<button type="button" class="btn" data-suit="edit">${ALERT_BELL}Tell me when a day here suits me</button>`
      + '<p class="small muted">Pick a level of risk, the water and the time of day. One message when a coming day in the forecast matches, at most one a day.</p>';
  const p = { ...SUIT_DEFAULT, ...(pick || {}) }, asks = water || p.min_c > 0, sel = (k, label, opts) => `<label for="suit-${k}">${label}<select id="suit-${k}" data-suit-pick="${k}">`
    + opts.map(([v, w]) => `<option value="${v}"${v === p[k] ? ' selected' : ''}>${alertEsc(w)}</option>`).join('') + '</select></label>';
  return '<p class="suit-h">Tell me when a coming day here has</p><div class="picks suit-picks">' + sel('max', 'Spill risk', SUIT_CHOICES.max)
    + (asks ? sel('min_c', 'Water', SUIT_CHOICES.min_c) : '') + sel('days', 'Days', SUIT_CHOICES.days) + sel('time', 'Time of day', SUIT_CHOICES.time) + '</div>'
    // Without the water menu the sentence read "The level and are the forecast's" (15 Dec 2026): it says the level alone.
    + `<p class="small muted">${asks ? 'The level and the water are' : 'The level is'} the forecast's, not a test of the water. Today never counts, and messages come between 7 am and 9 pm.${asks ? ' A day with no water figure does not count for the water.' : ''}</p>`
    + `<p class="suit-do"><button type="button" class="btn primary" data-suit="save">${pick ? 'Save the changes' : 'Turn on this alert'}</button><button type="button" class="btn quiet" data-suit="cancel">Cancel</button></p>`;
}
// The choices as the form has them now.
const suitPicked = root => { const v = k => { const el = root.querySelector(`[data-suit-pick="${k}"]`); return el ? el.value : null; };
  return { max: v('max') || 'low', min_c: Number(v('min_c') || 0), days: v('days') || 'any', time: v('time') || 'any' }; };

if (typeof module === 'object' && module.exports) {
  Object.assign(module.exports, { SUITS_KEY, SUITS_MAX, SUIT_CHOICES, SUIT_DEFAULT, suitWords, keptSuits, withSuit, sendSuits, suitAlert, suitPicked });
}

// Watch my swims (push/README.md, "Watch my swims"; push/src/watch.js): under Alerts on the Saved page, once the build
// turns it on (DATA.push.watch, DIPCAST_PUSH_WATCH) and alerts are on in this browser. One tick turns it on, and then the
// choices show: flood alerts, when things ease, and a wave height for the saved beaches. The heights are the Worker's
// fixed list. swimsignal.watch keeps the choices and the beaches last sent, so the page can show them and see a change;
// swimsignal.waters is the beaches' own list, [[id, name], ...], which the beach pages write. This only reads it.
const MY_WATCH_KEY = 'swimsignal.watch', WATERS_KEY = 'swimsignal.waters', WATCH_LIMITS = [0.5, 1], WATCH_BEACHES = 50;
const WATCH_START = { river: true, ease: false, waves: 0 };
const watchJson = raw => { try { return JSON.parse(raw || 'null'); } catch (e) { return null; } };
const savedWaters = raw => { const v = watchJson(raw), seen = new Set();
  return (Array.isArray(v) ? v : []).map(w => Array.isArray(w) ? w[0] : null)
    .filter(id => typeof id === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(id) && !seen.has(id) && seen.add(id)).slice(0, WATCH_BEACHES); };
// The choices kept for this push address, or null: {river, ease, waves, beaches}.
const keptWatch = (raw, endpoint) => { const v = watchJson(raw);
  return v && v.endpoint === endpoint && typeof v.river === 'boolean' && typeof v.ease === 'boolean' && (v.waves === 0 || WATCH_LIMITS.includes(v.waves))
    ? { river: v.river, ease: v.ease, waves: v.waves, beaches: Array.isArray(v.beaches) ? v.beaches : [] } : null; };
// What is sent for a set of choices: the beaches only with a wave height picked. null turns it off.
const watchBody = (pick, waters) => pick && { river: pick.river, ease: pick.ease, waves: waters.length ? pick.waves : 0, beaches: waters.length && pick.waves ? waters : [] };
// spots, weekly: what the service was last sent, so the request is whole and cannot undo a list sent a moment before.
async function sendWatch(url, sub, { spots, weekly, watch }, fetcher = fetch) {
  const res = await fetcher(url + 'subscribe', { method: 'POST', signal: AbortSignal.timeout(15000), headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ subscription: sub.toJSON(), spots, weekly, watch }) }).catch(() => { throw new Error('the alert service could not be reached. Check your connection and try again'); });
  if (!res.ok) throw new Error(`the alert service answered ${res.status}`);
}
// pick: the choices, or null while it is off. beaches: how many are saved. rivers: the build sends the river's level words.
function myWatchHtml({ pick, beaches = 0, rivers = false }) {
  const tick = (id, on, words) => `<label class="tick"><input type="checkbox" data-watch="${id}"${on ? ' checked' : ''}><span>${words}</span></label>`;
  return '<div class="watch" id="watch">' + tick('on', !!pick, 'Watch my swims: these alerts between 7 am and 9 pm only, and one more when a place goes from high to very high risk. '
    + 'A change in the night waits until 7 am, and is sent if it still holds.')
    + (pick ? '<div class="watch-more" role="group" aria-label="Also tell me about">'
      + tick('river', pick.river, `Flood alerts and warnings for a saved place's water${rivers ? ', and its river above the usual range or rising fast where we have checked the gauge' : ''}.`)
      + tick('ease', pick.ease, `When it eases: back to low risk${beaches ? ', or waves back under your height' : ''}. This brings more messages.`)
      + (beaches ? `<div class="picks watch-waves"><label for="watch-waves">Waves at ${beaches === 1 ? 'my saved beach' : `my ${beaches} saved beaches`}<select id="watch-waves" data-watch="waves">`
        + [[0, 'No messages'], ...WATCH_LIMITS.map(m => [m, `${m} m or more`])].map(([v, w]) => `<option value="${v}"${v === pick.waves ? ' selected' : ''}>${w}</option>`).join('') + '</select></label></div>'
        + '<p class="meta">The highest forecast from 7 am to 7 pm, today or tomorrow, at UK sea beaches. It is for open water off the beach, not breaking waves or rip currents.</p>' : '')
      + '</div>' : '') + '</div>';
}

if (typeof module === 'object' && module.exports) {
  Object.assign(module.exports, { MY_WATCH_KEY, WATERS_KEY, WATCH_LIMITS, WATCH_BEACHES, WATCH_START, savedWaters, keptWatch, watchBody, sendWatch, myWatchHtml });
}

// Your weekend on the water (push/README.md, "Your weekend on the water"; push/src/weekend.js): one tick under Alerts on the
// Saved page, once the build turns it on (DATA.push.weekend, DIPCAST_PUSH_WEEKEND) and alerts are on in this browser. The
// limits are the ones set on "Where should I swim this weekend?" (swimsignal.weekend), so the message and the pages go by
// the same ones. swimsignal.weekendmsg keeps the limits last sent, so a change to them is sent when the site is next opened.
const WEEKEND_MSG_KEY = 'swimsignal.weekendmsg', WEEKEND_KEY = 'swimsignal.weekend', WEEKEND_KEYS = ['level', 'wind', 'gust', 'rain', 'air'];
// What is sent, from the limits kept (raw) and swimwindow.js's defaults. With no limit on the risk level it is moderate:
// the message never names a day at high risk.
const weekendLimits = (raw, defaults) => { const v = watchJson(raw), L = { ...defaults, ...(v && typeof v === 'object' ? v : {}) };
  const none = k => L[k] === null || L[k] === '' || L[k] === undefined;
  return { level: L.level === 'low' ? 'low' : 'moderate', wind: none('wind') ? 0 : L.wind, gust: none('gust') ? 0 : L.gust, rain: none('rain') ? null : L.rain, air: none('air') ? null : L.air }; };
// The limits last sent for this push address, or null while it is off.
const keptWeekend = (raw, endpoint) => { const v = watchJson(raw);
  return v && v.endpoint === endpoint && v.limits && typeof v.limits === 'object' ? v.limits : null; };
const sameLimits = (a, b) => WEEKEND_KEYS.every(k => a[k] === b[k]);
// spots, weekly: as sendWatch. weekend: the limits, or null to turn it off.
async function sendWeekend(url, sub, { spots, weekly, weekend }, fetcher = fetch) {
  const res = await fetcher(url + 'subscribe', { method: 'POST', signal: AbortSignal.timeout(15000), headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ subscription: sub.toJSON(), spots, weekly, weekend }) }).catch(() => { throw new Error('the alert service could not be reached. Check your connection and try again'); });
  if (!res.ok) throw new Error(`the alert service answered ${res.status}`);
}
// on: whether it is on. said: the limits in words. never: saved places it cannot name. saved: how many places are saved.
function weekendMsgHtml({ on, said = '', href = '', never = [], saved = 0 }) {
  const names = never.length > 3 ? `${never.slice(0, 3).join(', ')} and ${never.length - 3} more` : never.join(', ');
  return '<div class="watch" id="weekend-msg"><label class="tick"><input type="checkbox" data-weekend-msg' + (on ? ' checked' : '') + '>'
    + '<span>Your weekend on the water: one message on a Friday with the hours on Saturday and Sunday that fit your limits at your saved rivers and lakes, or at places nearby if none does.</span></label>'
    + (on ? `<div class="watch-more"><p class="meta">Your limits: ${alertEsc(said)}. <a href="${alertEsc(href)}">Change them</a></p>`
      + '<p class="meta">You get one more message if the hours it named stop fitting. That can fail to reach you, so look at the place\'s page on the day.</p>'
      + (never.length ? `<p class="meta">${never.length === saved ? 'It has nothing to say yet: ' : ''}It cannot name ${alertEsc(names)}: there the risk level does not change by day, or a poor rating holds it above your limits, or the official advice cannot be read.</p>` : '')
      + '<p class="meta">Saved beaches are not in it. SwimSignal has no pollution forecast for the sea.</p></div>' : '') + '</div>';
}

if (typeof module === 'object' && module.exports) {
  Object.assign(module.exports, { WEEKEND_MSG_KEY, WEEKEND_KEY, WEEKEND_KEYS, weekendLimits, keptWeekend, sameLimits, sendWeekend, weekendMsgHtml });
}
