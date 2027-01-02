// SwimSignal, the redesign preview: the page. model.js (window.PV) works everything out; this file draws it and
// answers taps and keys. The opening ("Where do you swim?") has three other views, Map, Plan and Saved; a place has
// its own page, which keeps one date for everything on it: the tabs, the answer, what is behind the level, the water
// upstream (as a line or on a map) and the places elsewhere.
// Saved places, the plan and the alerts are the live site's own (lists.js, plan.js, the alert service), kept under
// the live site's keys in this browser, so a place saved on either page is saved on both.
(function () {
'use strict';
const P = window.PV, app = document.getElementById('app'), saidEl = document.getElementById('said');
const { esc, capFirst, num } = P;
let DATA = null, HERO = {}, FIGS = null, PLACES = null, TOWNS = null, POSTCODES = null, WATERS = null, BEACHES = null, RIVERS = null, RIVER_LIST = null, here = null, hereNote = '', route = null;
let miles = 20, upView = 'line', mapPick = null, PLAN = null, planPreview = false, planOff = null, planNew = false, planFresh = false, planSeen = null, planTyped = null, listForm = null, alertsOn = null, alertsSaid = '', alertsRefused = 0, weeklyWanted = false;
const expanded = new Set(), LINE_FIRST = 6;   // the places whose line upstream is shown whole
// A phone's shorter page (4 December 2026): at 390 px a place's page had a median height of 6,808 px over the 141
// places, and "Elsewhere" alone ran to 2,854 px. Below 620 px the line upstream is cut after the nearest three, and
// each list under "Elsewhere" shows its nearest three with a button for the rest. Nothing is left off the page.
const PHONE_FIRST = 3, nearAll = new Set();   // nearAll: the lists under "Elsewhere" opened whole, as place|list
const phone = () => typeof window !== 'undefined' && window.innerWidth < 620;
const lineFirst = () => (phone() ? PHONE_FIRST : LINE_FIRST);
// A phone's place page as headings (5 December 2026): cutting the lists left the median page at 6,448 px, because the
// sections themselves are long. Below 620 px each section under the answer is drawn shut: its heading, which opens
// it, and one line that says what is inside, so what matters (an overflow discharging upstream, how many places are
// at low risk nearby) is read without opening anything. What a reader opens stays open from place to place and day
// to day. From 620 px, and in the page the build writes, a section is as it was: this adds nothing to it.
const secOpen = new Set();
// A section as a tile (8 December 2026): at every width now, not only below 620 px. The tile is the heading and what
// "said" gives (a figure, a mark, one line); the section's own contents are in "sec-body", which preview.css draws as a
// sheet over the page when the tile is opened (from the right on a wide screen, from the foot on a phone) and prints
// whole. The sheet's own heading and its Close button are the first things in it.
function foldSec(html, k, said) {
  if (!html) return html;
  const on = secOpen.has(k); let had = false;
  const out = html.replace(/<section class="([^"]*)"/, (m, c) => `<section class="${c} sec${on ? ' open' : ''}" data-sec="${k}"`)
    .replace(/<h2([^>]*)>([\s\S]*?)<\/h2>/, (m, a, t) => { had = true;
      return `<h2${a}><button type="button" class="sec-h" data-do="sec" aria-expanded="${on}">${t}</button></h2>${said ? `<p class="sec-said">${said}</p>` : ''}`
        + `<div class="sec-body"><p class="sheet-top"><b class="sheet-h" aria-hidden="true">${t}</b><button type="button" class="sheet-x" data-do="sec" aria-label="Close">${IC.x}</button></p>`; });
  const end = out.lastIndexOf('</section>');
  return !had || end < 0 ? out : out.slice(0, end) + '</div>' + out.slice(end);
}
// A section with no tile of its own (sheet-only: Elsewhere, 8 December 2026) is opened by a button in the answer, so
// focus goes back to that button when it shuts.
function shutSec(sec) { secOpen.delete(sec.dataset.sec); sec.classList.remove('open'); const b = sec.querySelector('.sec-h'); if (b) b.setAttribute('aria-expanded', 'false');
  if (sec.dataset.sec === 'plan-cmp') planCompareShut();
  return sec.classList.contains('sheet-only') ? document.querySelector(sec.dataset.sec === 'plan-cmp' ? '[data-do="plan-compare"]' : `[data-to="${sec.id}"]`) || b : b; }
// No fold inside a sheet (8 December 2026, Ethan: "drop down clutter"). Opening a tile is the reader asking for what
// is in it, so the sheet shows all of it: every fold inside is opened, and its summary is drawn as a heading that is not
// a control (preview.css, .sec-body summary). A fold that reads its file when opened (the evidence timeline) reads it
// then. Printed, every section is whole already.
function unfold(sec) {
  if (!sec || !sec.classList.contains('open')) return;
  for (const d of sec.querySelectorAll('.sec-body details:not(.consent)')) { if (!d.open) d.open = true; const sm = d.querySelector(':scope > summary'); if (sm) sm.tabIndex = -1; }
}
// An area's waters as drawn (11 December 2026): the places alone on their water share one list after the named groups,
// so they fill the card rows. Each had a list of its own, one card to a row: at 375 px a column of cards with the
// right half empty, in Cumbria from Elter Water down.
function areaWaters(ws) {
  // Under the groups they are headed "Other places", so they do not read as more of the river above them.
  const ones = ws.filter(w => w.rows.length === 1), many = ws.filter(w => w.rows.length > 1);
  return ones.length < 2 ? ws : [...many, { name: many.length ? 'Other places' : '', ordered: false, rows: ones.flatMap(w => w.rows) }];
}
// Open the folded section an element is in, as a link or a button that goes there needs.
function openSec(el) {
  const sec = el && el.closest && el.closest('section.sec[data-sec]'); if (!sec || sec.classList.contains('open')) return;
  for (const o of document.querySelectorAll('section.sec[data-sec].open')) shutSec(o);   // one sheet at a time
  secOpen.add(sec.dataset.sec); sec.classList.add('open'); const b = sec.querySelector('.sec-h'); if (b) b.setAttribute('aria-expanded', 'true');
  if (sec.dataset.sec === 'upstream' && upView === 'map') mountPlaceMap();
  if (sec.dataset.sec === 'lab') mountLabMap();
  unfold(sec);
}
const traces = new Map();                     // id -> the traced water's lines, null if there is none; undefined while reading
const details = new Map();                    // id -> { detail, up } once fetched; undefined while reading
const now = () => Date.now();
// A point tapped on the map that is no listed place (anypoint.js): its forecast, worked out here, by its id
// ("point-<lat>,<lon>"). undefined while it is being worked out; { failed } if it could not be.
const POINTS = new Map();
const spotOf = id => DATA.spots.find(p => p.id === id) || (POINTS.get(id) && !POINTS.get(id).failed ? POINTS.get(id) : undefined);
const say = t => { saidEl.textContent = ''; setTimeout(() => { saidEl.textContent = t; }, 60); };
// Action counts (actions/, the Worker, and its README): the earlier page's countAction (index.html). The redesign did
// not carry it when it became the site on 24 November 2026, so from then until 8 December only page views were
// counted. On only when the build put the Worker's address in <meta name="swimsignal-actions"> (DIPCAST_ACTIONS_URL).
// Ten of the actions the privacy notice names happen here, and three in returning.js: a listed place's page opened, a day picked on it, a
// place saved, a plan made (once for each place it starts from), alerts turned on (in the browser or by email), an
// alert for a date or for back to low risk taken by the alert service, "Log a swim" pressed, search opened on a phone,
// a day picked on a phone's map. Another, a row of the earlier home page's spill feed, has no place here. The
// request holds the action's name and, for the first three, the place's id. Not sent where the browser has objected
// ("Don't count my visits", Global Privacy Control, Do Not Track). It never throws and never waits.
const ACTIONS_URL = ((document.querySelector && document.querySelector('meta[name="swimsignal-actions"]')) || {}).content || '';
function countAction(event, spotId) {
  if (!ACTIONS_URL) return;
  try { if (localStorage.getItem('dipcast.count') === 'off') return; } catch (e) { /* no storage: no choice kept to honour */ }
  if (navigator.globalPrivacyControl === true || navigator.doNotTrack === '1') return;
  if (navigator.webdriver === true || /HeadlessChrome/.test(navigator.userAgent || '')) return;   // a browser a test or a script is driving
  const body = JSON.stringify(spotId ? { event, spot_id: spotId } : { event });
  try { if (navigator.sendBeacon && navigator.sendBeacon(ACTIONS_URL, body)) return; } catch (e) { /* try fetch */ }
  try { fetch(ACTIONS_URL, { method: 'POST', body, keepalive: true, mode: 'no-cors', credentials: 'omit' }).catch(() => {}); } catch (e) { /* not counted */ }
}
// A swim kept in the journal (keptswim): off until the action counter's Worker takes the name. The Worker answers 400
// to a name it does not know, so the switch and the privacy notice's list change together, after the Worker is deployed
// (actions/README.md, "A swim kept: switched off"; actions/patches/count-kept-swims.patch). The count is the name alone:
// no place, no day, no level, no note (tests/site_preview_action_counts.test.cjs).
const COUNT_KEPT_SWIMS = false;
// A listed place, not a point tapped on the map: only these were counted as a spot's page on the earlier page.
const listed = id => !!(DATA && id && DATA.spots.some(p => p.id === id));
let planCounted = '';   // where the last plan counted started from: a new day or distance is the same plan

// Saved places, kept on this device only, as the live site keeps them: named lists under 'dipcast.lists', and every
// saved place under the older 'dipcast.saved' too, which the live page and its alerts still read (lists.js).
// Until 24 November 2026 this preview kept a list of its own; what it held is moved across once.
const stored = key => { try { return localStorage.getItem(key); } catch (e) { return null; } };
const SAVED_KEY = 'dipcast.saved', PLAN_KEY = 'dipcast.plan', OLD_KEY = 'swimsignal.preview.places';
let LISTS = readLists(stored(LISTS_KEY), stored(SAVED_KEY));
const storeLists = () => { try { localStorage.setItem(LISTS_KEY, listsText(LISTS)); localStorage.setItem(SAVED_KEY, JSON.stringify(allSaved(LISTS))); return true; } catch (e) { return false; } };
(function carryOver() { let old = []; try { old = JSON.parse(stored(OLD_KEY) || '[]'); } catch (e) { old = []; }
  if (!Array.isArray(old) || !old.length) return;
  for (const id of old) if (typeof id === 'string') LISTS = addToList(LISTS, LISTS.current, id);
  if (storeLists()) try { localStorage.removeItem(OLD_KEY); } catch (e) { /* tried again next visit */ } })();
const savedIds = () => allSaved(LISTS), knownSaved = () => savedIds().filter(id => DATA && spotOf(id));
// The number on the Saved tab: the saved places and the saved beaches, as the Saved page shows both.
const savedCount = () => knownSaved().length + savedWaters().length;
// Change the lists. Returns false when the browser would not keep them. The alert service is told a second later.
let syncTimer = null;
const syncSoon = () => { clearTimeout(syncTimer); syncTimer = setTimeout(() => { if (DATA && DATA.push) window.PVAlerts.sync(DATA.push, knownSaved()).catch(() => {}); }, 1000); };
function setLists(next) { LISTS = next; const ok = storeLists(); syncSoon();
  if (typeof writeSeen === 'function') writeSeen(new Set(allSaved(LISTS)));   // since.js: a place unsaved loses its note
  dropMorning(allSaved(LISTS));   // and its morning note (briefHtml)
  return ok; }
// Another tab changed them (the live site, say): follow it, or this tab's next change would undo that one.
window.addEventListener('storage', e => {
  if (e.key === LISTS_KEY) { if (!listsReadable(e.newValue)) return; LISTS = readLists(e.newValue, null); }
  else if (e.key === SAVED_KEY) LISTS = readLists(stored(LISTS_KEY) || listsText(LISTS), e.newValue);
  else return;
  if (DATA) draw();
});

// ------------------------------------------------------------------------------------------------ icons and small parts
// The live site's stroke set: 1.75 px, round caps, inheriting the text colour.
const glyph = d => `<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const IC = {
  search: glyph('<circle cx="11" cy="11" r="7"/><path d="m20 20-3.6-3.6"/>'),
  pin: glyph('<path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11Z"/><circle cx="12" cy="10" r="2.3"/>'),
  back: glyph('<path d="m14.5 5-7 7 7 7"/>'),
  go: glyph('<path d="m9.5 5 7 7-7 7"/>'),
  down: glyph('<path d="m5 9.5 7 7 7-7"/>'),
  save: glyph('<path d="M6 3h12v18l-6-4-6 4Z"/>'),
  share: glyph('<path d="M12 15V3.5M8 7l4-3.5L16 7"/><path d="M6 11.5H5a1 1 0 0 0-1 1V20a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-7.5a1 1 0 0 0-1-1h-1"/>'),
  today: glyph('<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.6 4.6 6 6M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4"/>'),
  map: glyph('<path d="m3 5 6-2 6 2 6-2v16l-6 2-6-2-6 2Zm6-2v16m6-14v16"/>'),
  plan: glyph('<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4m6-4v4"/>'),
  heart: glyph('<path d="M12 20s-7.5-4.6-7.5-10A4.3 4.3 0 0 1 12 7.6 4.3 4.3 0 0 1 19.5 10c0 5.4-7.5 10-7.5 10Z"/>'),
  x: glyph('<path d="m6 6 12 12M18 6 6 18"/>'),
  water: glyph('<path d="M3 9c1.5-1.2 3-1.2 4.5 0s3 1.2 4.5 0 3-1.2 4.5 0 3 1.2 4.5 0M3 14c1.5-1.2 3-1.2 4.5 0s3 1.2 4.5 0 3-1.2 4.5 0 3 1.2 4.5 0M3 19c1.5-1.2 3-1.2 4.5 0s3 1.2 4.5 0 3-1.2 4.5 0 3 1.2 4.5 0"/>'),
};
const MARK = '<svg aria-hidden="true" viewBox="0 0 512 512"><rect width="512" height="512" fill="#0f5a61"/><g transform="translate(36 150.562) scale(0.6875)"><path fill="#ffffff" d="M84,150 C79,147 78,141 84,137 C150,92 240,12 310,12 C348,14 382,85 422,130 C462,174 522,192 590,195 C525,214 382,199 300,172 L330,150 C345,125 322,86 285,86 C232,86 158,118 84,150 Z"/><path fill="#ffffff" d="M8,283 C3,281 3,276 8,272 C82,212 182,180 290,195 C380,207 440,232 502,230 C562,228 602,214 632,200 C604,256 532,318 420,318 C330,318 262,276 182,266 C112,257 52,272 8,283 Z"/><circle fill="#fe782e" cx="494" cy="70" r="55"/></g></svg>';
// Every address this script writes is read against the site's root, where each page's <base> points: the live
// site's own scripts (the saved lists, the plan) ask for the site's files that way, so they run here unchanged.
// HOME is where these pages are under that root: "preview/" while this is a preview beside the site, and nothing
// once these are the site's own pages (build_site.write_redesign; the build writes it on <html data-home>).
const SITE = new URL('./', document.baseURI).pathname, HOME = document.documentElement.dataset.home || '', BASE = SITE + HOME;
const PREVIEW = HOME !== '';
// The next look (docs/DESIGN.md, "The next look"): Home, Plan, Map and Saved redrawn from the ground up, the site's
// look since 20 December 2026. The page's <html> carries class "nx" and its head links preview/next.css; a script in
// the head takes the class off where this browser asked for the earlier look ("?ui=current", kept until "?ui=next").
// The build's prerender has no classList: it draws the next look, as a first visit sees it.
const NEXT = (() => { const c = document.documentElement.classList; return c ? c.contains('nx') : true; })();
// The app these pages were made to replace, while they are a preview beside it at the root. Once these pages are the
// site it is no longer published (8 December 2026): classic/ addresses go to these pages, and nothing here links it.
const classic = (path = '') => ((PREVIEW ? '' : 'classic/') + path) || './';
const OLD = PREVIEW ? 'the current site' : 'the earlier version';
// The hour of the swim (journey.js) goes along with a link to a place or to the map, as the day does, unless the link says
// its own. It is the address's on those two, and the plan's time on Plan.
const J = window.PVJourney || null;
const hourNow = () => !route ? null : route.view === 'plan' ? (PLAN && J ? J.hourOf(PLAN.when) : null) : route.hour || null;
const link = r => { const h = r.hour === undefined && (r.id || r.view === 'map') ? hourNow() : null, a = P.queryFor(h ? { ...r, hour: h } : r); return a === './' ? HOME || './' : HOME + a; };
const dates = () => P.dates(DATA);
// The plan kept in this browser, as the live site keeps it (plan.js, planKept): never your own position.
const keptPlan = () => planKept(stored(PLAN_KEY), dates());
// A plan's address: "?view=plan" and its choices after the #, as the live site writes them (plan.js, planHash).
const planLink = (day, over = {}) => { const k = PLAN || keptPlan(); return HOME + '?view=plan' + planHash({ ...k, compare: undefined, day: dates().includes(day) ? day : k.day || dates()[0], ...over }); };
// One header and one phone bar for every page (docs/DESIGN.md, "One header and one bar", 1 December 2026): the prose
// pages' come from build_site.SITE_LINKS and ABOUT_PAGES, and tests/test_site_nav.py holds these to them. The phone's
// bar holds the four places (Today, Map, Plan, Saved) and About; from 960 px the header holds Map, Plan a swim, Saved
// places and About. Accuracy, For organisations and Feedback are links on About and in the foot (8 December 2026).
const NAV = [['', 'Today', 'today', 'Today'], ['map', 'Map', 'map', 'Map'], ['plan', 'Plan', 'plan', 'Plan a swim'], ['saved', 'Saved', 'save', 'Saved places']];
const SITE_ABOUT = [['about.html', 'About']];
const ABOUT_IC = glyph('<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>');
const navHref = v => v === 'plan' ? planLink(route.day) : link({ view: v, day: route.day });
const navOn = v => route.screen === 'find' && (route.view || '') === v;
const bar = (onPlace = false) => NEXT ? nxBar() : `<header class="bar"><a class="brand" href="${link({ day: route.day })}">${MARK}SwimSignal</a>${PREVIEW ? '<span class="tag">Preview</span>' : ''}
  <nav aria-label="Site">${onPlace ? `<a class="hbtn" href="${link({ day: route.day })}#find" aria-label="Find another place">${IC.search}<span class="wide-only">Find a place</span></a>` : ''}
  ${NAV.slice(1).map(([v, , , long]) => `<a class="hlink wide-only" href="${navHref(v)}"${navOn(v) ? ' aria-current="page"' : ''}>${esc(long)}</a>`).join('')}
  ${SITE_ABOUT.map(([h, t]) => `<a class="hlink wide-only" href="${h}">${esc(t)}</a>`).join('')}${PREVIEW ? `<a class="hlink wide-only" href="${classic()}">Current site</a>` : ''}</nav></header>`;
const tabbar = () => { if (NEXT) return nxTabbar(); const n = savedCount();
  return `<nav class="tabbar" aria-label="Main">${NAV.map(([v, name, ic, long]) => `<a href="${navHref(v)}"${navOn(v) ? ' aria-current="page"' : ''} aria-label="${esc(v === 'saved' && n ? `Saved places: ${n}` : long)}">${IC[ic]}<span>${esc(name)}</span>${v === 'saved' && n ? `<span class="n" aria-hidden="true">${n}</span>` : ''}</a>`).join('')}`
    + `<a href="about.html">${ABOUT_IC}<span>About</span></a></nav>`; };
const photoOf = id => HERO[id] || null;
const thumb = id => { const p = photoOf(id);
  return p ? `<img class="thumb" src="guides/photos/${encodeURIComponent(p.file)}" width="${p.w}" height="${p.h}" alt="" loading="lazy" decoding="async">` : `<span class="thumb none">${IC.water}</span>`; };
// A place's five days as five marks, the day shown ringed. The words beside it carry the shown day's level. The marks
// are hidden from a screen reader, which reads the other days in words instead, so no level is read twice
// (docs/DESIGN.md, "An area's five days in words for a screen reader", 12 December 2026).
const weekSaid = r => r.week.filter(d => !d.on).map(d => `${d.said}.`).join(' ');
const week = r => r.week.length ? `<span class="week" aria-hidden="true">${r.week.map(d => `<i class="${d.cls}${d.on ? ' on' : ''}"></i>`).join('')}</span>`
  + (weekSaid(r) ? `<span class="sr">${esc(weekSaid(r))}</span>` : '') : '';
const rowLink = (r, day) => `<a class="row" href="${link({ id: r.id, day })}">${thumb(r.id)}<span class="row-main"><b>${esc(r.name)}</b>`
  + (r.restricts ? '' : `<span class="row-level ${r.cls}">${esc(r.words)}</span>`)
  + (r.notice ? `<span class="row-notice">${esc(r.noticeLabel)}: ${esc(r.notice)}</span>` : '')
  + (r.restricts ? `<span class="row-level lv-none">${esc(r.words)}</span>` : '')   // the notice first, then what the risk is of
  + `<span class="row-sub">${esc([r.said, r.water || (r.said ? '' : r.area)].filter(Boolean).join(' · '))}</span></span>${r.restricts ? '' : week(r)}</a>`;
const rowHtml = (r, day) => `<li>${rowLink(r, day)}</li>`;
const rows = (list, day) => `<ul class="rows">${list.map(r => rowHtml(r, day)).join('')}</ul>`;
// A day link's spoken name, starting with the words on it ("Thu 24 December", "Today 23 December"), so that someone who
// controls the page by voice can say what they see.
const daySaid = d => `${P.headDay(d) === 'today' ? 'Today' : P.tabName(d)} ${P.longDate(d).replace(/^\S+ /, '')}`;
// The day control: every date the forecast covers. On the opening it sets the day the lists show; on a place, the page.
function dayTabsHtml(tabs, day, label, hrefFor) {
  return `<nav class="daytabs" aria-label="${esc(label)}"><ol>${tabs.map(t => { const on = t.date === day;
    return `<li><a class="daytab ${t.cls || ''}${on ? ' on' : ''}" href="${hrefFor(t.date)}" data-day="${t.date}"${on ? ' aria-current="true"' : ''} aria-label="${esc(t.said || P.longDate(t.date))}">`
      + `<span class="dt-top"><span class="dt-name">${esc(t.name)}</span> <span class="dt-dom">${t.dom}</span></span>${t.short ? `<span class="dt-mark" aria-hidden="true"></span><span class="dt-level">${esc(t.short)}</span>` : ''}</a></li>`; }).join('')}</ol></nav>`;
}
const stale = () => { const i = P.issuedWords(DATA, now()); return i.stale ? `<p class="notice" role="note"><b>Older forecast.</b> ${esc(i.note)}</p>` : ''; };
// "Saved spots, offline use and your data": what is kept in this browser, and the two things a visitor can turn off,
// the offline copy and the page-view counter. The privacy notice sends people here by this name, "at the bottom of
// the home page", for both, and the law asks for a free, simple way to object to each (PECR, Schedule A1). So where
// these pages are the site's own they carry it, on every page's foot, in the live page's words and with the live
// page's keys ('dipcast.offline', 'dipcast.count'), which the worker's start (below) and the counter (counter.js)
// already read. From 19:53 to the evening of 24 November 2026 the redesign was the home page without it.
let dataOpen = false, offlineSaid = '', countSaid = '';
const stayOff = key => { try { return localStorage.getItem(key) === 'off'; } catch (e) { return false; } };
// Registered once the page has loaded: the worker's first act is to fetch the pages' files to store, which on a slow
// connection would take the line from the forecast and the photos the reader is waiting for.
const startWorker = () => { const go = () => navigator.serviceWorker.register(new URL('sw.js', document.baseURI)).catch(() => {});
  if (document.readyState === 'complete') go(); else window.addEventListener('load', go, { once: true }); };
const noTrack = () => navigator.globalPrivacyControl === true || navigator.doNotTrack === '1';
function yourDataHtml() {
  if (PREVIEW) return '';   // beside a preview the home page is the app's, which has it
  // The counter's row only where the build put the counter in. Its script is asked for by name: the build's stand-in
  // for a browser (prerender_preview.js) answers every id, and the built page must not say visits are counted there.
  const c = document.getElementById('page-counter'), counted = !!c && c.tagName === 'SCRIPT';
  return `<details class="yourdata" id="your-data"${dataOpen ? ' open' : ''}><summary>Saved spots, offline use and your data</summary>
    <p>Saved spots, the names of your lists and your swim journal are kept in this browser, and sent nowhere unless you turn on alerts on the Saved page (alerts send which spots are saved, not the lists' names or the journal). After a first visit the page and the latest forecast are stored on your device, so the site opens without signal at the water's edge; it then says how old the forecast is. <a href="privacy.html">Privacy notice</a>.</p>
    ${'serviceWorker' in navigator ? `<p><button type="button" class="textbtn" data-do="offline">${stayOff('dipcast.offline') ? 'Turn the offline copy back on' : 'Turn off the offline copy'}</button> <span id="offline-msg" role="status">${esc(offlineSaid)}</span></p>` : ''}
    ${counted ? `<p>Page views are counted, without cookies. ${noTrack() ? '' : `<button type="button" class="textbtn" data-do="count">${stayOff('dipcast.count') ? 'Count my visits again' : "Don't count my visits"}</button> `}<span id="count-msg" role="status">${esc(noTrack() ? 'Your browser asks sites not to track it, so your visits are not counted.' : countSaid)}</span></p>` : ''}
  </details>`;
}
// Turn the offline copy off or on (index.html, setOffline). Off removes the worker and everything it stored, an
// outing kept for offline use with it, and turns alerts off first, since they arrive through the worker: the alert
// service then deletes its record now. Returns false when the browser would not keep the choice.
async function setOffline(on) {
  let kept = true;
  try { if (on) localStorage.removeItem('dipcast.offline'); else localStorage.setItem('dipcast.offline', 'off'); } catch (e) { kept = false; }
  if (on) { startWorker(); return kept; }
  for (const r of await navigator.serviceWorker.getRegistrations()) await r.unregister();
  if ('caches' in window) for (const k of await caches.keys()) if (k.startsWith('dipcast-') || k === 'swimsignal-outing') await caches.delete(k);
  try { localStorage.removeItem('dipcast.outingpack'); } catch (e) { /* nothing kept */ }
  return kept;
}
async function offlineToggle() {
  const on = stayOff('dipcast.offline');
  const alerts = !on && DATA && DATA.push && window.PVAlerts.can() === 'yes' ? await window.PVAlerts.turnOff(DATA.push).catch(() => false) : false;
  const kept = await setOffline(on).catch(() => false);
  if (alerts) { alertsOn = false; alertsSaid = ''; }
  offlineSaid = !kept ? 'This browser is not keeping site data, so this lasts only until you close the page.'
    : on ? 'The offline copy is on again.' : `The offline copy is off, and deleted from this device.${alerts ? ' Alerts are off too: they need it.' : ''}`;
  dataOpen = true; draw(); const b = app.querySelector('[data-do="offline"]'); if (b) b.focus({ preventScroll: true });
}
function countToggle() {
  const was = stayOff('dipcast.count'); let kept = true;
  try { if (was) localStorage.removeItem('dipcast.count'); else localStorage.setItem('dipcast.count', 'off'); } catch (e) { kept = false; }
  countSaid = !kept ? 'This browser is not keeping site data, so it cannot keep this choice.'
    : was ? 'Your visits will be counted again from the next page you open.' : 'Your visits from this browser are not counted from the next page you open.';
  dataOpen = true; draw(); const b = app.querySelector('[data-do="count"]'); if (b) b.focus({ preventScroll: true });
}
// The foot's links: the site's one list, in its order and words (build_site.FOOT_LINKS; docs/DESIGN.md, "The foot,
// the menus and the pages, cut", 8 December 2026). Method is a link from Accuracy, Research and data from About and
// Accuracy, every spot from About. Data credits is left out: the fold under the links gives the credits and links them.
// tests/test_preview_research_links.py holds the two lists together.
const FOOT_LINKS = [['about.html', 'About SwimSignal'], ['verification.html', 'How accurate is it?'], ['clubs.html', 'For organisations'],
  ['feedback.html', 'Feedback'], ['terms.html', 'Terms of use'], ['privacy.html', 'Privacy']];
// With tips on (DATA.support, build_site: DIPCAST_KOFI_URL set) Support SwimSignal follows Feedback, as the build's
// add_support_links puts it in every static page's foot. Without it the app's foot dropped the link the prerender had.
const footLinks = () => FOOT_LINKS.flatMap(x => x[0] === 'feedback.html' && DATA && DATA.support ? [x, [DATA.support, 'Support SwimSignal']] : [x])
  .map(([h, t]) => `<a href="${esc(h)}">${esc(t)}</a>`).join(' · ') + ' · <a href="https://github.com/ethanbuckley/swimsignal">Source code</a> (MIT)';
// Home's short support section, last before the foot, with tips on. Its words keep to what the support page says tips
// pay for (pages/support.html, "What tips pay for"); the tip itself is on that page, which says what Ko-fi passes on.
const supportHtml = () => !(DATA && DATA.support) ? '' : `<section class="nx-sec nx-support" aria-labelledby="support-h"><h2 id="support-h">Support SwimSignal</h2>
    <p>SwimSignal is free, with no adverts and no accounts, and it stays free whether or not you tip. A one-off tip goes towards its running costs.</p>
    <a class="nx-tip" href="${esc(DATA.support)}">${IC.heart}<span><b>Leave a tip</b><span class="meta">How tipping works, and other ways to help</span></span>${NX_IC.chev}</a></section>`;
const foot = () => { const c = (DATA && DATA.credits) || {};
  return `<footer class="foot"><p class="foot-links">${footLinks()}</p>
    ${yourDataHtml()}
    <details><summary>Data sources and licences</summary><p>${esc(c.attribution || '')}</p><p>${esc(c.modified || '')} ${esc(c.endorsement || '')} <a href="terms.html#data">Full credits</a></p></details></footer>`; };
// A Creative Commons licence's short name from its deed's link; the build allows only the ones in guides.py, LICENCES.
const ccName = u => { const m = /creativecommons\.org\/licenses\/(by(?:-sa)?)\/(\d\.\d)\/$/.exec(u || ''); return m ? `CC ${m[1].toUpperCase()} ${m[2]}` : ''; };
// One quiet line under a photo, the day first since the photo is of that day. Each part keeps to one line with its
// dot after it, so a narrow phone's second line never starts with a dot (the live page's rule).
const credit = p => [`Photo from ${esc(P.shortDate(p.taken))}`, esc(p.credit), p.licence_name ? `<a href="${esc(p.licence)}">${esc(p.licence_name)}</a>` : '',
  P.httpsLink(p.source) ? `<a href="${esc(p.source)}">${String(p.source).includes('commons.wikimedia.org') ? 'Wikimedia Commons' : 'Geograph'}</a>` : ''].filter(Boolean).map((t, i, a) => `<span class="cr">${t}${i < a.length - 1 ? ' ·' : ''}</span>`).join(' ');

// ------------------------------------------------------------------------------------------------ the next look
// Home, Plan, Map and Saved drawn again from the ground up (docs/DESIGN.md, "The next look", 19 December 2026), behind a
// switch while Ethan reviews it (NEXT, above). Every rule under the pages is the same code as before: the plan's best
// bet and plan B, the lists, alerts, the journal, the comparison, the map's layers, official advice and the levels'
// words. What changes is what each screen shows first, and what waits in a sheet until it is asked for.
const NX_IC = {
  home: glyph('<path d="M4 10.5 12 4l8 6.5V20a1 1 0 0 1-1 1h-4.5v-6h-5v6H5a1 1 0 0 1-1-1Z"/>'),
  layers: glyph('<path d="m12 3.5 8.5 4.5-8.5 4.5L3.5 8Z"/><path d="m3.5 12.5 8.5 4.5 8.5-4.5"/>'),
  filter: glyph('<path d="M4 7h9M17 7h3M4 12h3M11 12h9M4 17h11M19 17h1"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="17" r="2"/>'),
  more: glyph('<circle cx="5.5" cy="12" r="1.4"/><circle cx="12" cy="12" r="1.4"/><circle cx="18.5" cy="12" r="1.4"/>'),
  near: glyph('<path d="M20 4 4 10.8l7.2 2 2 7.2Z"/>'),
  chev: glyph('<path d="m9.5 6 6 6-6 6"/>'),
  bell: glyph('<path d="M6.5 16v-5a5.5 5.5 0 0 1 11 0v5l1.5 2h-14Z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>'),
  book: glyph('<path d="M6 4h9.5A2.5 2.5 0 0 1 18 6.5V20H8.5A2.5 2.5 0 0 1 6 17.5Z"/><path d="M6 17.5A2.5 2.5 0 0 1 8.5 15H18"/>'),
  window: glyph('<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M8 14h3"/>'),
  discover: glyph('<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5Z"/>'),
  key: glyph('<circle cx="7" cy="8" r="2.2"/><circle cx="7" cy="16" r="2.2"/><path d="M12 8h8M12 16h8"/>'),
  list: glyph('<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r=".8"/><circle cx="4.5" cy="12" r=".8"/><circle cx="4.5" cy="18" r=".8"/>'),
};
// Discover (discover/, a page of its own) only while its switch is on (build_site.py, redesign_shell: data-discover).
const DISCOVER = !!document.documentElement.dataset.discover;
const NX_NAV = [['', 'Home', 'home'], ...(DISCOVER ? [['discover', 'Discover', 'discover']] : []), ['plan', 'Plan', 'plan'], ['map', 'Map', 'map'], ['saved', 'Saved', 'save']];
const nxOn = v => route.screen === 'find' && !route.area && (route.view || '') === v;
// The day being looked at goes with you between Plan, Map and a place's page: Plan's day is in its hash, the others'
// in ?day=. Home and Saved show all five days, so they take none.
const nxDay = () => { const d = route.view === 'plan' && PLAN ? PLAN.day : route.day; return dates().includes(d) ? d : null; };
const nxHref = v => v === 'discover' ? 'discover/' : v === 'plan' ? planTab() : v === 'map' ? link({ view: 'map', day: nxDay() }) : link({ view: v || undefined });
// One header on every page: the mark, the four places from 960 px, and About, which lists the rest (decided 8 December
// 2026: no menu of links behind a button).
const nxBar = () => `<header class="bar nx-bar"><a class="brand" href="${link({})}">${MARK}SwimSignal</a>
  <nav class="nx-top" aria-label="Main">${NX_NAV.map(([v, name]) => `<a href="${nxHref(v)}"${nxOn(v) ? ' aria-current="page"' : ''}>${name}</a>`).join('')}</nav>
  <a class="nx-about" href="about.html">About</a></header>`;
const nxTabbar = () => { const n = savedCount();
  return `<nav class="tabbar nx-tabs" aria-label="Main">${NX_NAV.map(([v, name, ic]) => `<a href="${nxHref(v)}"${nxOn(v) ? ' aria-current="page"' : ''}${v === 'saved' && n ? ` aria-label="Saved: ${n} place${n === 1 ? '' : 's'}"` : ''}>`
    + `<span class="nx-ic">${NX_IC[ic] || IC[ic]}</span><span>${name}</span>${v === 'saved' && n ? ` <span class="n" aria-hidden="true">${n}</span>` : ''}</a>`).join('')}</nav>`; };
// A photo's address at each size held of it (scripts/photo_sizes.py): a row's small picture takes the small one, a wide one
// says how wide it is drawn and the browser picks. Where only the guide's own 640 px copy is held, that is all it asks for.
const photoAt = (p, k) => `guides/photos/sizes/${encodeURIComponent(p.file.replace(/\.jpe?g$/, ''))}-${k}.webp`;
const photoSrc = (p, sizes) => !sizes && p.sm ? `src="${photoAt(p, 'sm')}"` : `src="guides/photos/${encodeURIComponent(p.file)}"${sizes && p.lg ? ` srcset="guides/photos/${encodeURIComponent(p.file)} ${p.w}w, ${photoAt(p, 'lg')} ${p.lg[0]}w" sizes="${sizes}"` : ''}`;
// How wide each is drawn: a photo fills its box, so a tall box asks for the width its height needs.
const PHOTO_SIZES = { 'w-ph': '(max-width: 767px) 72vw, max(20vw, 60vh)', 'w-aph': '100vw', 'nx-photo': '(max-width: 767px) 100vw, 560px', 'w-fig': '(max-width: 899px) 100vw, max(38vw, 90vh)' };
// The opening's first photo (w-ph) is lazy as well as first: the build's head asks for it early on Home alone
// (build_site.with_first_picture), and on ?view=plan, map or saved, which hide the built opening, a lazy picture in a
// hidden page is never fetched. Until 31 December 2026 those views fetched two opening photos, 333 kB, before their own.
const nxPhoto = (id, cls = 'nx-photo', first = false) => { const p = id && photoOf(id);
  return p ? `<img class="${cls}" ${photoSrc(p, PHOTO_SIZES[cls])} width="${p.w}" height="${p.h}" alt=""${first ? ` fetchpriority="high"${cls === 'w-ph' ? ' loading="lazy"' : ''}` : ' loading="lazy"'} decoding="async">`
    : `<span class="${cls} nx-nophoto" aria-hidden="true">${IC.water}</span>`; };
// A level as a chip: the short word with "risk", or the place's own words where it has no daily level. Never colour alone.
const nxWords = l => { const w = P.shortLevel(l); return ['Low', 'Moderate', 'High', 'Very high'].includes(w) ? `${w} risk` : w; };
const nxChip = l => `<span class="nx-chip ${P.cls(l)} r${WL_RANK[l] || 0}">${esc(nxWords(l))}</span>`;
// The same for a place on a day. Where swimming is advised against or not permitted, never a level's chip: the words say
// what the risk is of, in no level's colour (model.js, apartWords).
const isAdvised = s => { const o = P.official(s); return !!(o && o.restricts); };
const nxPlaceChip = (s, day) => isAdvised(s) ? `<span class="nx-chip nx-apart">${esc(P.apartWords(s, day))}</span>` : nxChip(dayLevel(s, day));
const nxNotice = (s, short = false) => { const o = P.official(s); if (!o) return '';
  return `<p class="nx-notice${o.restricts ? ' restricts' : ''}"><b>${esc(o.label)}:</b> ${esc(o.brief)}.${short ? '' : ` ${o.ask}`}</p>`; };
// A place's days as cells, one per date the forecast covers, in the same columns on every card. A day with no forecast
// is its own cell, hatched and "No data", never blank and never a level's colour. A place with no daily level has one
// cell across the five in its own words: five cells would read as five days of a level.
const NX_CELL = { low: 'Low', moderate: 'Moderate', high: 'High', 'very high': 'Very high' };
function nxCells(s) {
  const t = P.dayTabs(s, DATA);
  if (!daily(s)) { const l = t.length ? t[0].level : null;
    return `<p class="nx-cells nx-flat ${P.cls(l)}"><span>${esc(P.levelWords(l))}</span><span class="sr">, the same every day</span></p>`; }
  return `<ol class="nx-cells${isAdvised(s) ? ' is-apart' : ''}" aria-label="Sewage pollution risk, next ${t.length} days">${t.map(d => { const miss = !NX_CELL[d.level];
    return `<li><a class="nx-cell ${miss ? 'nx-miss' : d.cls} r${WL_RANK[d.level] || 0}" href="${link({ id: s.id, day: d.date })}" aria-label="${esc(d.said)}"><span aria-hidden="true">${miss ? 'No data' : NX_CELL[d.level]}</span><i aria-hidden="true"></i></a></li>`; }).join('')}</ol>`;
}
const nxDayHead = () => `<ol class="nx-dayhead" aria-hidden="true">${dates().map(d => `<li><span>${esc(P.headDay(d) === 'today' ? 'Today' : P.tabName(d))}</span><b>${new Date(d + 'T12:00:00').getDate()}</b></li>`).join('')}</ol>`;
// A search's places in the next look are the same rows as everywhere else in it; the current look keeps its cards.
const foundRows = (list, day) => NEXT ? `<ul class="nx-list">${list.map(r => nxRow(r, day)).join('')}</ul>` : rows(list, day);
const nxRowNotice = r => r.notice ? `<span class="nx-rnotice">${esc(r.noticeLabel)}: ${esc(r.notice)}</span>` : '';
const nxRow = (r, day, extra = '', num = 0) => `<li${num ? ` data-pin="${esc(r.id)}"` : ''}><a class="nx-row" href="${link({ id: r.id, day })}">${num ? `<span class="nx-tw">${nxPhoto(r.id, 'nx-thumb')}<span class="nx-num" aria-hidden="true">${num}</span></span>` : nxPhoto(r.id, 'nx-thumb')}<span class="nx-rmain"><b>${esc(r.name)}</b>`
  + `<span class="meta">${esc([r.said, r.water || r.area].filter(Boolean).join(' · '))}</span>${r.restricts ? `${nxRowNotice(r)}<span class="nx-chip nx-apart">${esc(r.words)}</span>` : nxChip(r.level) + nxRowNotice(r)}${r.more || ''}</span>`
  + `${spotOf(r.id) && !extra && !r.restricts ? wlMarks(spotOf(r.id)) : ''}${extra ? '' : NX_IC.chev}</a>${extra}</li>`;
// A sheet: what a section holds, opened from a button elsewhere (data-do="jump", data-to its id), from the foot on a
// phone and the right on a wide screen. It is foldSec's own markup, so Escape, Close, a click beside it and focus
// leaving it shut it as they shut a place's sheets, and focus goes back to the button that opened it.
const nxSheetOf = (html, key) => { if (!html) return '';
  let out = foldSec(html, key, '').replace(/<section class="([^"]*)"/, (m, c) => `<section class="${c} sheet-only nx-sheet"`);
  if (!/^\s*<section[^>]*\sid="/.test(out)) out = out.replace('<section ', `<section id="${key}" `);
  return out; };
const nxSheet = (key, title, body) => nxSheetOf(`<section class="nx-sheetbox"><h2>${esc(title)}</h2>${body}</section>`, key);
// A place's first reason on a day. Where an overflow upstream is expected to spill and the level is still low, say why:
// the model's sewage spill risk (0 to 100, after travel time, die-off and dilution: model.js dayRows) stayed under the
// low cut. Without it "Low risk" beside "expected to spill" reads as a contradiction (Ethan, 19 December 2026).
function nxWhy(s, day) {
  const a = P.answer(s, day, DATA, now()), w = (a.why || [])[0] || '';
  if (a.level === 'low' && /expected to spill/.test(w) && a.score !== null)
    return `${w.replace(/\.$/, '')}. ${a.score < 5 ? 'The model expects very little of it to reach here' : 'Some of it may reach here, but not enough in the model to raise the level'}.`;
  return w;
}
const nxIssued = () => esc(P.issuedWords(DATA, now()).text);

// ---------------------------------------------------------------- Waterline: what every page draws from
// The site's look since December 2026 (docs/DESIGN.md, "Waterline"; preview/waterline.css). One waterline carries it:
// what you see from the bank (photos, air, rain, daylight) sits above the line; what is in the water (pollution, its
// temperature, the level at the gauge) sits below. Each figure here is the page's own (model.js, fivedays.js, levels.js):
// nothing in this part works out a level, a figure or a line of advice.
const isNum = v => typeof v === 'number' && Number.isFinite(v);
const WL_RANK = { low: 1, moderate: 2, high: 3, 'very high': 4 };
const estOf = s => { const e = s.water_temp_est; return e && isNum(e.temp_c) ? e : null; };
const skyOf = (s, day) => (s.weather && (s.weather.days || []).find(x => x.date === day)) || null;
const subOf = s => [s.river && !s.name.includes(s.river) ? s.river : '', s.area].filter(Boolean).join(' · ');
const mineOf = () => knownSaved().map(spotOf).filter(Boolean);
const wlWave = (cls = '') => `<svg class="w-wave ${cls}" viewBox="0 0 2880 40" preserveAspectRatio="none" aria-hidden="true" focusable="false"><path d="M0 20C120 6 240 6 360 18S600 34 720 20 960 6 1080 18 1320 34 1440 20 1680 6 1800 18 2040 34 2160 20 2400 6 2520 18 2760 34 2880 20V40H0Z"/></svg>`;
// A place's photo; where there is none, the site's own drawn fells, never another place's photo.
const wlPhoto = (id, cls, first = false) => photoOf(id) ? nxPhoto(id, cls, first) : `<img class="${cls} w-drawn" src="icons/fells.webp" width="1500" height="1000" alt="" loading="lazy" decoding="async">`;
const wlWord = (s, day) => { if (isAdvised(s)) return `<span class="wl-lv wl-apart">${esc(P.apartWords(s, day))}</span>`; const l = dayLevel(s, day); return `<span class="wl-lv ${P.cls(l)} r${WL_RANK[l] || 0}">${esc(nxWords(l))}</span>`; };
// What a card's level is a risk of: "Low risk" alone, on the first page a visitor sees, could be read as a go-ahead to swim (25 December 2026).
const wlOf = (s, day) => !isAdvised(s) && WL_RANK[dayLevel(s, day)] ? ' <span class="wl-of">of sewage pollution</span>' : '';
// A day's name, cut to its first letter by the stylesheet where the column is too narrow for three.
const wlShort = d => { const w = P.headDay(d) === 'today' ? 'Today' : P.tabName(d).slice(0, 3); return `${esc(w[0])}<s>${esc(w.slice(1))}</s>`; };
// Five days as five marks hanging from the line. A mark is longer for each level as well as its colour, so it is never
// colour alone, and a screen reader gets the days in words.
function wlMarks(s) {
  if (!daily(s)) return '';   // its own words, beside this, are the same every day
  const t = P.dayTabs(s, DATA);
  return `<span class="wl-marks${isAdvised(s) ? ' is-apart' : ''}" aria-hidden="true">${t.map(d => `<span class="wl-m r${WL_RANK[d.level] || 0} ${WL_RANK[d.level] ? d.cls : 'none'}"><b>${wlShort(d.date)}</b><i></i></span>`).join('')}</span><span class="sr">${esc(t.map(d => d.said).join('. '))}.</span>`;
}
// The day's weather at a place, over its photo: the air, the wind and the rain. Forecasts, as the place's page says.
function wlSky(s, day) {
  const w = skyOf(s, day), d = (s.days || []).find(x => x.date === day), bits = [];
  if (w && isNum(w.tmax)) bits.push(`<b>${Math.round(w.tmax)}°</b> air`);
  if (w && isNum(w.wind_kmh)) bits.push(`${P.mph(w.wind_kmh)} mph wind`);
  if (d && isNum(d.rain_48h_mm) && !(d.rain_missing_share > 0)) bits.push(`${d.rain_48h_mm > 0 && d.rain_48h_mm < 1 ? 'under 1' : Math.round(d.rain_48h_mm)} mm rain in 2 days`);
  return bits.length ? `<span class="w-sky">${bits.map(b => `<span>${b}</span>`).join('')}</span>` : '';
}
// A gauge's reading first, as on the place's own page, so Home and the place never give two figures for one water.
const wlWater = (s, day) => { const e = estOf(s), w = day === today() ? P.waterTemp(s, day, now()) : null, m = w && /^Measured/.test(w.note);
  return m ? `<span class="w-wtemp">Water ${esc(w.value.replace(/ °C$/, '°'))} measured</span>` : e && day === today() ? `<span class="w-wtemp">Water about ${Math.round(e.temp_c)}°</span>` : ''; };
const wlOff = s => { const o = P.official(s); return o ? `<span class="w-off${o.restricts ? ' restricts' : ''}"><b>${esc(o.label)}</b> ${esc(o.brief)}</span>` : ''; };

// ---------------------------------------------------------------- home: find somewhere to swim
// The search and the three ways in come first on every screen. Then, with places saved, those places on the day; with
// none, places at low risk, in photographs standing in the water.
function nxHome() {
  const day = homeDay(), q = (route.q || '').trim(), mine = mineOf(), own = mine.length > 0;
  // With places saved the page is theirs: its own greeting and briefing (returning.js), and only their places. With a
  // swim watched and nothing saved, the greeting names that swim.
  const hi = window.PVReturn ? window.PVReturn.hello(day) : null, list = own ? mine.slice(0, 5) : wlCovers(day, 5);
  // One place saved: on a wide screen the three nearest others stand beside it, with how far they are. A phone shows only theirs.
  const by = own && list.length === 1 ? wlBeside(mine[0], day) : [];
  // Back with something changed: what changed is said first, over the places.
  const top = own && !q && day === today() && window.PVReturn ? window.PVReturn.changedTop() : '';
  return `${nxBar()}<main id="main" class="home nx-main nx-home${q ? ' has-q' : ''}${own ? ' is-mine' : ''}">
    <section class="w-hero"><div class="w-words${hi ? ' ret-hello' : ''}"><h1 id="title" tabindex="-1">${hi ? esc(hi.title) : 'Where do you swim?'}</h1>
      <p class="nx-lede">${hi ? hi.html : `${P.coverageSaid(DATA.spots, DATA.waters_outside)} Not a water test.`}</p></div>
      <form class="nx-search" role="search" onsubmit="return false" id="find"><label class="sr" for="q">A beach, river, lake, town or postcode</label>
        <div class="field">${IC.search}<input id="q" type="search" placeholder="Beach, river, lake or town" autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false" enterkeyhint="search" value="${esc(route.q || '')}"></div></form>
      ${nxQuick()}
      ${top ? `<div class="w-top-changed">${top}</div>` : ''}
      ${stale() ? `<div class="w-stale">${stale()}</div>` : ''}
      ${own ? `<div class="w-minehead"><h2>Your places</h2><span>${esc(P.longDate(day))}</span><a href="${link({ view: 'saved' })}">${mine.length > 5 ? `All ${mine.length}` : 'Saved'}</a></div>` : ''}
      <ul class="w-lanes"${own ? ` data-n="${list.length}"` : ''} aria-label="${own ? 'Your places' : `Low risk ${esc(dayWord(day))}`}">${list.map((s, i) => wlLane(s, i, day, mine.includes(s), !q)).join('')}${by.map((r, i) => wlLane(spotOf(r.id), i + 1, day, false, false, `${P.milesSaid(r.km)} from ${mine[0].name}`)).join('')}</ul>${wlWave('w-top')}</section>
    ${nxDiscover()}<div id="results" class="w-body">${nxResults(day)}</div>
    ${foot()}
  </main>${nxTabbar()}`;
}
// The way into Discover from Home's own page, under the first photographs: the two region guides and the Field Guide,
// by name. Only with the switch on; the pictures are the guides' own.
const nxDiscover = () => !DISCOVER ? '' : `<section class="w-disc w-deep" aria-labelledby="disc-h"><h2 id="disc-h">Guides</h2><ul>
  <li><a href="guide/lake-district/"><img src="guide/lake-district/crummock-sm.webp" alt="" loading="lazy" decoding="async"><b>The Lake District</b></a></li>
  <li><a href="guide/scotland/"><img src="guide/scotland/morlich-sm.webp" alt="" loading="lazy" decoding="async"><b>Scottish lochs and rivers</b></a></li></ul>
  <p><a href="discover/">All guides, and how rivers, sewers and lakes work</a></p>
  <p class="w-disc-credit">Photos: Antiquary, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>; Charlie Marshall, <a href="https://creativecommons.org/licenses/by/2.0/">CC BY 2.0</a>. Cropped.</p></section>`;
// The lanes are always in the page and a search hides them (.has-q), since typing redraws only the results.
const wlBeside = (s, day) => P.nearest(DATA.spots.filter(x => x !== s), s, day, 3);
const wlLane = (s, i, day, kept, soon = true, sub = '') => `<li class="w-lane${kept ? ' kept' : ''}"><a href="${link({ id: s.id, day })}">${wlPhoto(s.id, 'w-ph', soon && i === 0)}${wlSky(s, day)}<span class="w-under"><span class="w-nm"><b>${esc(s.name)}</b><span>${esc(sub || (kept ? subOf(s) : s.area || ''))}</span></span>
  ${wlOff(s)}<span class="w-now">${wlWord(s, day)}${wlOf(s, day)}${wlWater(s, day)}</span>${wlMarks(s)}</span></a></li>`;
// How many official bathing waters the search, "near you" and the map hold beside the forecast's own (Ethan's choice,
// 21 December 2026: say so on Home). Counted from water/index.json with the forecast's own places left out, to the
// nearest hundred; until that file is read, or if it cannot be, the line is empty and no number is claimed.
function nxOutside() {
  const n = WATERS && WATERS.waters ? WATERS.waters.filter(w => !P.isExtra(w)).length : 0;
  if (!WATERS) wantWaters(() => { const el = document.getElementById('outside-n'); if (el) el.innerHTML = nxOutside(); });
  const seas = n && WATERS.waves && WATERS.waves.waters ? WATERS.waters.filter(w => WATERS.waves.waters[w[1]]).length : 0;
  return n < 100 ? '' : `About ${num(Math.round(n / 100) * 100)} more bathing waters have a page with their official records, and no SwimSignal pollution forecast. Search by name or town.${seas ? ` Of those, ${num(seas)} are by the sea, with waves and wind by the hour.` : ''}`;
}
// Under the search: the ways in that the header and the bar do not have (29 December 2026: Plan and Map stood here too,
// so a phone showed each twice). "Near me" asks for the location only when pressed (the map never moves to where you
// are on its own: 17 November 2026).
// The way to "Choose where to swim" (choose/), only while its switch is on (build_site.py, redesign_shell: data-choose).
const nxChoose = () => document.documentElement.dataset.choose ? '<p class="meta nx-choose"><a href="choose/">Choose a place by wind, waves and rain</a></p>' : '';
const nxQuick = () => `<div class="w-quick"><nav class="nx-quick" aria-label="Ways to start">${here ? '' : `<button type="button" class="nx-pill" data-do="locate">${NX_IC.near}Near me</button>`}
  <a class="nx-pill" href="beaches/">${IC.water}Beaches</a>${document.documentElement.dataset.choose ? `<a class="nx-pill" href="choose/" aria-label="By conditions: choose a place by wind, waves and rain">${NX_IC.filter}By conditions</a>` : ''}</nav>
  ${here ? '' : `<p class="meta nx-herenote" id="here-note" role="status">${esc(hereNote)}</p>`}</div>`;
// Places to show a first visitor, with nothing saved and no location: real photographs of places at low risk on the day,
// with no official notice, one from each area first. Where too few are low, places with no monitored overflow upstream
// fill in, each with its own words. Never a place under official advice: a photo beside it would read as an invitation.
function nxPicks(day) {
  const photo = s => { const p = photoOf(s.id); return p && p.w >= 600 && p.w / p.h >= 1.25; };
  const ok = (s, lv) => photo(s) && !P.official(s) && dayLevel(s, day) === lv;
  // The areas' photos were picked by eye for open water in good light (AREA_PHOTO); then the larger photos.
  const eye = new Set(Object.values(AREA_PHOTO)), score = s => (eye.has(s.id) ? 2 : 0) + (photoOf(s.id).w >= 900 ? 1 : 0);
  const order = lv => { const seen = new Set(), all = DATA.spots.filter(s => ok(s, lv)).sort((a, b) => score(b) - score(a)), first = all.filter(s => !seen.has(s.area) && seen.add(s.area));
    return [...first, ...all.filter(s => !first.includes(s))]; };
  return [...order('low'), ...order('clear')].slice(0, 8);
}
// Places whose photo was picked by eye for the opening (21 December 2026: open water, good light, a level horizon, sharp
// at 1,024 px). Only the order of the photos is chosen here: a place is shown only at low risk that day with no official
// notice, as nxPicks has it, and each area once. The rest of nxPicks follows.
const COVER_EYE = ['crummock-water', 'rydal-water', 'osm-itchen-compton-lock', 'scot-lomond-milarrochy', 'scot-lomond-rowardennan', 'windrush-minster-lovell', 'osm-dane-three-shires-head', 'barle-landacre', 'tees-low-force', 'wastwater', 'bw-ukj2310-11945', 'scot-spey-carron', 'brothers-water', 'osm-blackaton-shilley-pool', 'stour-dedham', 'osm-lathkill-dale', 'elter-water', 'blea-tarn'];
function wlCovers(day, n) {
  // Without the list of photos (it did not load) the places still show, over the drawn fells.
  const none = !Object.keys(HERO).length, ok = id => { const s = spotOf(id); return s && (none || photoOf(id)) && !P.official(s) && dayLevel(s, day) === 'low' ? s : null; };
  const eye = COVER_EYE.map(ok).filter(Boolean), seen = new Set(), first = eye.filter(s => !seen.has(s.area) && seen.add(s.area));
  const all = [...first, ...eye.filter(s => !first.includes(s))];
  for (const s of nxPicks(day)) if (!all.includes(s)) all.push(s);
  return all.slice(0, n);
}
// Under the search: what was typed (the search's own results, as before), or the first look.
const homeResults = () => NEXT && !route.area ? nxResults(homeDay()) : resultsHtml(homeDay());
function nxResults(day) {
  if ((route.q || '').trim().length >= 2) return `<div class="nx-found">${resultsHtml(day)}</div>`;
  const mine = mineOf(), shown = (mine.length ? [...mine.slice(0, 5), ...(mine.length === 1 ? wlBeside(mine[0], day) : [])] : wlCovers(day, 9)).map(s => s.id), t = P.tally(DATA.spots, day), ret = window.PVReturn ? window.PVReturn.homeSlot() : '';
  // With nothing saved, today's count by area comes before the offer to save a place: it answers, the offer asks.
  return `<div class="w-deep"><div class="w-in">${here ? nxNearby(day) : ''}${mine.length ? ret + nxSince(mine) : ''}
      <section class="w-areas" aria-labelledby="areas-h"><div class="w-atext"><h2 id="areas-h">${t.low} of ${t.n} spots with a daily forecast are at low risk ${esc(dayWord(day))}</h2>
        <ul>${P.areas(DATA.spots, day).map(a => `<li><a href="${link({ area: a.name, day })}" data-area="${esc(a.name)}"><b>${esc(a.name)}</b><span class="w-share" aria-hidden="true"><i style="width:${a.forecast ? Math.round(a.low / a.forecast * 100) : 0}%"></i></span><span>${a.forecast ? `${a.low} of ${a.forecast} low` : 'No daily level'}</span></a></li>`).join('')}</ul></div>
        <div class="w-map"><div id="w-dots">${wlDots(day)}</div><div class="w-quickview" id="w-quickview" hidden></div>
          ${wlKey(day)}</div></section>${mine.length ? '' : `<p class="w-note">Check the signs at the water before you swim.</p>${ret}`}</div></div>
    ${wlWave('w-foot')}<div class="w-bank">${savedWatersHtml(day, false)}${mine.length ? nxBrief() : ''}
      <p class="meta nx-issued">${nxIssued()}. <a href="${link({ view: 'map', day })}">See every place on the map</a>.</p>
      <p class="meta nx-outside" id="outside-n">${nxOutside()}</p>${nxCredits(shown)}${supportHtml()}</div>`;
}
// The dot map's key: each colour's word and how many places have it on the day.
function wlKey(day) {
  const n = {};
  for (const s of DATA.spots) { const l = dayLevel(s, day), o = P.official(s), k = o && o.restricts ? 'advice' : WL_RANK[l] ? l : 'other'; n[k] = (n[k] || 0) + 1; }
  const key = [['low', 'Low'], ['moderate', 'Moderate'], ['high', 'High'], ['very high', 'Very high'], ['advice', 'Advised against or not permitted'], ['other', 'No daily level']].filter(([k]) => n[k]);
  return `<p class="w-key">${key.map(([k, w]) => `<span><i class="dot ${k === 'other' ? 'lv-clear' : k === 'advice' ? 'adv' : P.cls(k)}"></i>${w} <b>${n[k]}</b></span>`).join('')}<span><i class="coast"></i>Bathing water or venue, no SwimSignal forecast</span></p>`;
}
// Every place on the forecast, and round them the official bathing waters, which draw the coast. Positions are the data's
// own; no coastline is drawn that the data does not hold. A colour is never alone: the list beside it says each count.
function wlDots(day) {
  const X = lon => (lon + 8.4) * Math.cos(54.5 * Math.PI / 180) * 62, Y = lat => (59.2 - lat) * 62, W = Math.ceil(X(2.2)), H = Math.ceil(Y(49.9));
  const coast = ((WATERS && WATERS.waters) || []).filter(w => !P.isExtra(w) && /England|Wales|Scotland/.test(w[2]) && isNum(w[3]) && isNum(w[4])).map(w => `M${X(w[4]).toFixed(1)} ${Y(w[3]).toFixed(1)}h0`).join('');
  const dots = DATA.spots.filter(s => isNum(s.lat) && s.lon > -8.4).map(s => { const l = dayLevel(s, day), o = P.official(s), adv = o && o.restricts, at = `cx="${X(s.lon).toFixed(1)}" cy="${Y(s.lat).toFixed(1)}"`;
    return `<a href="${link({ id: s.id, day })}" tabindex="-1" data-id="${esc(s.id)}" data-area="${esc(s.area || '')}"><circle class="hit" ${at} r="9"/><circle class="dot ${adv ? 'adv' : P.cls(l)}" ${at} r="4.2"/></a>`; }).join('');
  return `<svg class="w-dots" viewBox="0 0 ${W} ${H}" aria-hidden="true" focusable="false"><path class="coast" d="${coast}"/>${dots}<circle class="pick" r="6"/></svg>`;
}
// A place on the dot map at a glance: any official advice, its level on the day shown, its five days, and the day's water,
// air, wind and rain. Every figure is one the place's own page gives; one it does not have is left out.
function wlQuick(s, day) {
  const w = skyOf(s, day), d = (s.days || []).find(x => x.date === day), figs = [], when = capFirst(dayWord(day));
  const m = day === today() ? P.waterTemp(s, day, now()) : null, e = estOf(s);
  if (m && /^Measured/.test(m.note)) figs.push(['Water, measured', m.value.replace(/ °C$/, '°')]); else if (e && day === today()) figs.push(['Water, estimate', `${Math.round(e.temp_c)}°`]);
  if (w && isNum(w.tmax)) figs.push(['Air', `${Math.round(w.tmax)}°`]);
  if (w && isNum(w.wind_kmh)) figs.push(['Wind', `${P.mph(w.wind_kmh)} mph`]);
  if (d && isNum(d.rain_48h_mm) && !(d.rain_missing_share > 0)) figs.push(['Rain in 2 days', `${d.rain_48h_mm > 0 && d.rain_48h_mm < 1 ? 'Under 1' : Math.round(d.rain_48h_mm)} mm`]);
  return `<div class="w-qhead"><div><b class="w-qname">${esc(s.name)}</b>${subOf(s) ? `<span class="meta">${esc(subOf(s))}</span>` : ''}</div><button type="button" class="x" data-quick="close" aria-label="Close ${esc(s.name)}">${IC.x}</button></div>
    ${nxNotice(s, true)}<p class="w-qlevel"><span class="meta">${daily(s) ? `Sewage pollution, ${esc(dayWord(day))}` : 'Sewage pollution'}</span>${wlWord(s, day)}</p>${wlMarks(s)}
    ${figs.length ? `<dl class="w-qfigs" aria-label="${esc(when)}">${figs.map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>` : ''}
    <a class="w-qgo" href="${link({ id: s.id, day })}">Full forecast</a>`;
}
// The same for a beach or other official water (water/quick.json, src/dipcast/beach_quick.py, and the waves of
// water/index.json). It leads with what is known there on the day shown: any official advice, the waves, wind, high
// water and sea. Then the official rating or last test, and the overflows near it. Every figure is one its own page
// gives; one it does not have is left out, and no colour or word here says a beach is good or bad to swim at.
const beachRow = id => (BEACHES && BEACHES.waters && BEACHES.waters[id]) || {};
function beachFigs(id, day) {
  const b = beachRow(id), m = WATERS ? P.seaWaves(WATERS.waves, id, day) : null, high = b.g ? P.nextHigh(BEACHES.tides[b.g], day, now()) : null, figs = [];
  if (m !== null) figs.push(['Waves, up to', m < 0.05 ? 'Hardly any' : `${m.toFixed(1)} m`]);
  if (b.w && isNum(b.w[day])) figs.push(['Wind, up to', `${b.w[day]} mph`]);
  if (high) figs.push([`High water, ${b.g}`, high]);
  if (b.t && isNum(b.t[day])) figs.push(['Sea, modelled', `${b.t[day]}°`]); else if (b.e && isNum(b.e[day])) figs.push(['Water, estimate', `${b.e[day]}°`]);
  return figs.length ? `<dl class="w-qfigs" aria-label="${esc(capFirst(dayWord(day)))}">${figs.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>` : '';
}
function beachFacts(id, day) {
  const b = beachRow(id), said = day === today() ? P.spillsNear(b.s, now()) : null;
  const rows = [b.r ? [`Official rating${b.r[1] ? `, ${b.r[1]}` : ''}`, b.r[0]] : b.i ? [`Last official test, ${P.shortDate(b.i[1])}`, b.i[0]] : null, said].filter(Boolean);
  return rows.length ? `<dl class="w-qrows">${rows.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>` : '';
}
// Saved beaches side by side on one day (Saved page), only while the build's DIPCAST_BEACH_COMPARE switch is on. The
// figures are water/quick.json's and water/index.json's, so each is one the beach's own page gives: nothing new is
// fetched or kept. A figure a beach does not have for the day says so. No beach is ranked or called better.
const COMPARE = !!document.documentElement.dataset.beachCompare;
let beachesAsked = false;
const beachesThen = new Set();
function wantBeaches(then) {
  if (BEACHES) return; beachesThen.add(then); if (beachesAsked) return; beachesAsked = true;
  loadJson('water/quick.json').then(d => { BEACHES = d; for (const f of beachesThen) f(); beachesThen.clear(); }).catch(() => { beachesAsked = false; beachesThen.clear(); });
}
const WIND_NOTE = 'Wind: contains Met Office data © Crown copyright, from <a href="https://open-meteo.com/">Open-Meteo</a>.';
function beachCompareHtml(day) {
  if (!COMPARE) return '';
  const mine = savedWaters(); if (!mine.length) return '';
  const again = () => { const el = document.getElementById('beach-compare'); if (el) el.outerHTML = beachCompareHtml(day); };
  wantWaters(again); wantBeaches(again);
  if (!WATERS || !BEACHES) return '<section class="nx-sec beach-compare" id="beach-compare"></section>';
  const ws = mine.map(([id]) => WATERS.waters.find(x => x[1] === id)).filter(w => w && w[5] === 'sea');
  if (!ws.length) return '<section class="nx-sec beach-compare" id="beach-compare"></section>';
  const isToday = day === today(), none = '<span class="bc-none">No forecast</span>';
  const cells = ws.map(w => { const id = w[1], b = beachRow(id), m = P.seaWaves(WATERS.waves, id, day), highs = b.g ? P.highsOn(BEACHES.tides[b.g], day) : '';
    const spills = isToday ? P.spillsNear(b.s, now()) : null;
    return {
      waves: m === null ? (dates().indexOf(day) > 1 ? '<span class="bc-none">Not this far ahead</span>' : none) : m < 0.05 ? 'Hardly any' : `${m.toFixed(1)} m`,
      wind: b.w && isNum(b.w[day]) ? `${b.w[day]} mph` : none,
      sea: b.t && isNum(b.t[day]) ? `${b.t[day]}°<small>modelled</small>` : b.e && isNum(b.e[day]) ? `${b.e[day]}°<small>estimate</small>` : none,
      high: highs ? `${esc(highs)}<small>at ${esc(b.g)}</small>` : '<span class="bc-none">No times</span>',
      rating: b.r ? `${esc(b.r[0])}${b.r[1] ? `<small>${esc(b.r[1])}</small>` : ''}` : b.i ? `${esc(b.i[0])}<small>tested ${esc(P.shortDate(b.i[1]))}</small>` : '<span class="bc-none">None here</span>',
      spills: spills ? `${esc(spills[1])}<small>to ${esc(spills[0].replace(/^.* to /, ''))}</small>` : '<span class="bc-none">No count</span>' }; });
  const rows = [['Waves', 'waves'], ['Wind', 'wind'], ['Sea', 'sea'], ['High water', 'high'], ['Official rating', 'rating'], ...(isToday ? [['Sewage overflows, 48 hours', 'spills']] : [])];
  const advice = ws.filter(w => beachRow(w[1]).a).map(w => `<p class="w-qadvice"><b>${esc(w[0])}, official advice now.</b> ${esc(beachRow(w[1]).a)}</p>`).join('');
  return `<section class="nx-sec beach-compare" id="beach-compare" aria-labelledby="bc-h"><h2 id="bc-h">Compare your beaches</h2>
    ${dayTabsHtml(plainTabs(), day, 'Day to compare', d => link({ view: 'saved', day: d }))}
    ${advice}
    <div class="bc-scroll" tabindex="0" role="region" aria-label="Your saved beaches, ${esc(dayWord(day))}"><table>
    <thead><tr><td></td>${ws.map(w => `<th scope="col"><a href="water/${encodeURIComponent(w[1])}/">${esc(w[0])}</a></th>`).join('')}</tr></thead>
    <tbody>${rows.map(([name, k]) => `<tr><th scope="row">${name}</th>${cells.map(c => `<td>${c[k]}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
    ${ws.length < 2 ? '<p class="meta">Save another beach to see the two side by side.</p>' : ''}
    <p class="meta">Waves and wind are the highest forecast from 07:00 to 19:00, for open water off the beach. Waves are given for today and tomorrow only: further ahead did not pass our check. High water is at the gauge named, not at the beach. It is not advice on whether to swim: check the signs at the water.</p>
    <p class="meta">Waves and sea temperature: generated using E.U. Copernicus Marine Service Information. ${WIND_NOTE} A beach's own page gives each source in full.</p></section>`;
}
const waterWord = w => w[5] === 'sea' ? 'Beach' : w[5] === 'venue' ? 'Paid swimming venue' : w[5] === 'place' ? 'Swimming place' : 'Bathing water';
const beachAdvice = id => { const a = beachRow(id).a; return a ? `<p class="w-qadvice">${esc(a)}</p>` : ''; };
function beachQuick(w, day) {
  return `<div class="w-qhead"><div><b class="w-qname">${esc(w[0])}</b><span class="meta">${waterWord(w)} in ${w[2].startsWith('Republic') ? 'the ' : ''}${esc(w[2])}, ${esc(dayWord(day))}</span></div></div>
    ${beachAdvice(w[1])}${beachFigs(w[1], day)}${beachFacts(w[1], day)}<a class="w-qgo" href="water/${encodeURIComponent(w[1])}/">Open its page</a>`;
}
// The map's preview under the mouse, beside its dot on the side with room. It stays while the mouse is on it, and Escape
// shuts it. Not drawn for a finger, whose tap opens the place's card.
let mapQuickOff = 0;
function mapQuickShut() { clearTimeout(mapQuickOff); mapQuickOff = 0; const box = document.getElementById('map-quick'); if (box) { box.hidden = true; box.innerHTML = ''; } }
function mapQuick(id, at, now_) {
  const box = document.getElementById('map-quick'); if (!box) return;
  if (!id) { if (now_) mapQuickShut(); else if (!mapQuickOff) mapQuickOff = setTimeout(() => { mapQuickOff = 0; if (!box.matches(':hover')) mapQuickShut(); }, 250); return; }
  if (quickBy !== 'mouse' || (id === mapPick && route.view === 'map')) return;
  const w = id.startsWith('water:') ? WATERS && WATERS.waters.find(x => 'water:' + x[1] === id) : null, s = w ? null : spotOf(id); if (!w && !s) return;
  clearTimeout(mapQuickOff); mapQuickOff = 0;
  const day = route.view === 'plan' ? PLAN.day : homeDay(); box.innerHTML = (w ? beachQuick(w, day) : wlQuick(s, day)) + (route.view === 'plan' && !PLAN.from ? '<p class="nx-qplan">Click the dot to plan from here</p>' : ''); box.hidden = false;
  const map = box.parentNode.getBoundingClientRect(), wide = box.offsetWidth, tall = box.offsetHeight, right = at.x + at.r + 12, left = at.x - at.r - 12 - wide;
  const beside = right + wide <= map.right - 12 ? right : left >= map.left + 12 ? left : null, over = at.y - at.r - 12 - tall, under = at.y + at.r + 12;
  // In a narrow window it goes over or under the dot, never on it: the dot has to stay free to press.
  const y = beside !== null ? Math.max(map.top + 12, Math.min(map.bottom - tall - 12, at.y - tall / 2)) : over >= map.top + 12 ? over : under + tall <= map.bottom - 12 ? under : null;
  if (y === null) { mapQuickShut(); return; }
  box.style.left = `${(beside !== null ? beside : Math.max(map.left + 12, Math.min(map.right - wide - 12, at.x - wide / 2))) - map.left}px`; box.style.top = `${y - map.top}px`;
}
document.addEventListener('pointerout', e => { const box = e.target.closest && e.target.closest('#map-quick'); if (box && !(e.relatedTarget && box.contains(e.relatedTarget))) mapQuick(null); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') mapQuickShut(); });
// The places' photos are Geograph's and others', under licences that ask for the photographer's name: every photo on
// the page is credited in one fold, as the earlier home page did.
const nxCredits = ids => { const used = [...new Set(ids)].map(id => [id, photoOf(id)]).filter(([id, p]) => p && spotOf(id));
  return used.length ? `<details class="credits nx-credits"><summary>Photo credits</summary><ul>${used.map(([id, p]) => `<li>${esc(spotOf(id).name)}: ${credit(p)}</li>`).join('')}</ul><p>Older photos, each of one day, resized and cropped to fit. The place may have changed.</p></details>` : ''; };
// What changed at the first saved place since this browser last looked on an earlier day (the morning briefing's own
// comparison, model.js briefSince), and the way to today's readings, a sheet away.
function nxSince(mine) {
  const s = mine[0], since = P.briefSince(morningNotes().anchors.get(s.id) || null, P.briefNote(s, DATA, now()), now());
  const changed = !window.PVReturn && since && since.state === 'changed' && since.items.length ? `<p class="nx-since"><b>${esc(s.name)}, since you looked ${esc(since.when)}:</b> ${esc(since.items[0])}${since.items.length > 1 ? ` (and ${since.items.length - 1} more)` : ''}</p>` : '';
  return `<div class="w-sinceline">${changed}<p>${homeDay() === today() ? `<button type="button" class="nx-pill" data-do="jump" data-to="nx-brief">Today's readings for your places</button>` : ''}<span class="w-note">Check the signs at the water before you swim.</span></p></div>`;
}
function nxBrief() {
  const brief = briefSpots(), cold = brief.some(x => P.coldSaid(P.waterTemp(x, today(), now())));
  return homeDay() === today() && brief.length ? nxSheet('nx-brief', "Today's readings", `<p class="meta">${esc(P.longDate(today()))}. SwimSignal updated ${esc(P.issuedWords(DATA, now()).text.replace(/^Issued /, ''))}. Each reading has its own time.</p>
      <ul class="brief">${brief.map(briefCardHtml).join('')}</ul>${cold ? `<p class="meta"><b>Cold water.</b> ${esc(P.COLD_LINE)} <a href="${esc(P.COLD_URL)}">RNLI: cold water shock</a></p>` : ''}
      <p class="meta">A forecast, not a water test: check the signs at the water before you swim.</p>`) : '';
}
function nxNearby(day) {
  const near = P.nearest(DATA.spots, here, day, 6);
  wantWaters(() => { const box = document.getElementById('results'); if (box && here && !(route.q || '').trim() && route.view !== 'map') box.innerHTML = homeResults(); });
  // The beaches and the other official waters near you, before the forecast places when one of them is the nearer.
  const sea = WATERS ? P.watersNear(WATERS.waters, here, 15, 5) : [], first = sea.length && !(near[0] && near[0].km <= sea[0].km);
  const seaOut = sea.length ? `<h3 class="nx-sub">${P.hasVenue(sea) ? `Beaches, bathing waters and ${P.extraWord(sea)}` : 'Beaches and bathing waters'} near you</h3>${outsideList(sea, '', day)}` : '';
  return `<section class="nx-sec nx-nearby" aria-labelledby="near-h"><div class="nx-h"><h2 id="near-h" tabindex="-1">Near you</h2><button type="button" class="textbtn" data-do="unlocate">Stop using my location</button></div>
    ${first ? seaOut : ''}${sea.length ? '<h3 class="nx-sub">Rivers and lakes with a pollution forecast</h3>' : ''}<ul class="nx-list nx-cols">${near.map(r => nxRow(r, day)).join('')}</ul>${first ? '' : seaOut}<p class="meta">Miles in a straight line. Your location stays in this browser.</p></section>`;
}
// ---------------------------------------------------------------- an area: its days, then every place in it
// The area's photo, its count, then the day and how many of its places are at low risk each day (daysNearHtml), in the
// water; the places themselves are a plain list on the bank, river by river, each with its five days.
function nxArea(area, day) {
  const id = wlAreaPhoto(area), ps = DATA.spots.filter(p => p.area === area.name);
  const mid = ps.length ? { lat: ps.reduce((a, p) => a + p.lat, 0) / ps.length, lon: ps.reduce((a, p) => a + p.lon, 0) / ps.length } : null;
  return `${nxBar()}<main id="main" class="home nx-main nx-areapage">
    <section class="w-ahero"><div class="w-aphoto">${wlPhoto(id, 'w-aph', true)}</div>${wlWave('w-atop')}<div class="w-atitle"><p class="backline"><a href="${link({ day })}#areas-h">${IC.back}All areas</a></p>
      <h1 id="title" tabindex="-1"${area.name.length > 18 ? ' class="long"' : ''}>${esc(area.name)}</h1><p class="lede">${areaCount(area, day)}</p></div></section>
    <div class="w-deep"><div class="w-in">${stale()}
      ${daysNearHtml(mid, area.name, day, { spots: ps, miles: Infinity, title: `Low risk in ${area.name}, day by day`, distances: false, dayHref: d => link({ area: area.name, day: d }) })}</div></div>
    ${wlWave('w-foot')}
    <div class="w-bank" id="results"><section class="area-page" aria-labelledby="ap-h"><h2 id="ap-h">Every place, ${esc(dayWord(day))}</h2>
      ${areaWaters(P.waters(ps, day)).map(w => `<div class="water${w.ordered ? ' ordered' : ''}">${w.rows.length > 1 && w.name ? `<h3>${esc(w.name)}${w.ordered ? ' <span class="meta">from the top of the river down</span>' : ''}</h3>` : ''}<ul class="nx-list">${w.rows.map(r => nxRow({ ...r, area: '' }, day)).join('')}</ul></div>`).join('')}</section>${areaOfficialHtml(ps)}
      <p class="meta nx-issued">${nxIssued()}. Levels are for ${esc(P.headDay(day) === 'today' ? 'today' : P.longDate(day))}. A forecast, not a water test.</p>${nxCredits([id, ...ps.map(p => p.id)].filter(Boolean))}</div>
    ${foot()}
  </main>${nxTabbar()}`;
}
const wlAreaPhoto = a => (AREA_PHOTO[a.name] && a.ids.includes(AREA_PHOTO[a.name]) && photoOf(AREA_PHOTO[a.name]) ? AREA_PHOTO[a.name] : '') || a.ids.find(i => photoOf(i) && photoOf(i).w / photoOf(i).h >= 1.3) || a.ids.find(photoOf);
// ---------------------------------------------------------------- plan: decide where and when
// Three decisions on the first screen: where (one search), when (five days, each with how much within reach is at low
// risk), how far (one menu). What you are doing is under Filters. Then the best bet with its photo, a plan B, and the
// rest within reach; every place within reach, the beaches and the outing's tools wait below.
function nxPlan() {
  const day = PLAN.day, f = PLAN.from, typed = planTyped !== null ? planTyped : f && !f.here ? f.name : '';
  const start = f && !(f.here && !here) ? planPoint() : null, acts = [['', 'Swimming'], ['paddle', 'Kayak or canoe'], ['sup', 'Paddleboard']];
  const act = PLAN.act && PLAN.act !== 'swim' ? PLAN.act : '', D = start ? P.daysNear(DATA.spots.filter(s => kindMatch(s, PLAN.kind)), start, dates(), PLAN.within || Infinity) : null;
  // daysNear looks further out where nothing is within reach; the days' bars count only what is.
  const near = D && (!PLAN.within || D.miles <= PLAN.within) ? D : null;
  const dayBox = d => { const on = d === day, x = near && near.days.find(y => y.date === d), share = x && x.n ? x.low / x.n : 0;
    const said = `${daySaid(d)}${x && x.n ? `: ${x.low} of ${x.n} forecast places within reach at low risk` : ''}`;
    return `<li><a class="daytab nx-day${on ? ' on' : ''}" href="${planLink(d)}" data-day="${d}"${on ? ' aria-current="true"' : ''} aria-label="${esc(said)}"><span>${esc(P.headDay(d) === 'today' ? 'Today' : P.tabName(d))}</span> <b>${new Date(d + 'T12:00:00').getDate()}</b>`
      + `${x && x.n ? `<i class="nx-share" aria-hidden="true"><i style="width:${Math.round(share * 100)}%"></i></i>` : ''}</a></li>`; };
  return `${nxBar()}<main id="main" class="home nx-main nx-plan view-plan">
    <div class="nx-planl">
    <section class="nx-hello slim"><h1 id="title" tabindex="-1">Plan a swim</h1>
      <form class="nx-search ask" role="search" onsubmit="return false"><label class="sr" for="from">Where: a town, a postcode, a river, a place or a beach</label>
        <div class="field">${IC.pin}<input id="from" type="search" placeholder="Town, postcode or river" autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false" enterkeyhint="search" value="${esc(typed)}"></div>
        <div id="offers">${offersHtml(typed)}</div></form>
      ${f ? `<p class="nx-nearline"><button type="button" class="textbtn" data-do="plan-nostart">Clear this start</button></p>` : `<p class="nx-nearline"><button type="button" class="textbtn" data-do="plan-here">${NX_IC.near}Start from where I am</button><span class="meta" id="here-note">${esc(hereNote)}</span></p>`}${nxChoose()}</section>
    ${stale()}
    <div class="nx-body">
      <div class="nx-kinds" role="group" aria-label="Kind of water">${[['all', 'All'], ['river', 'Rivers'], ['lake', 'Lakes'], ['sea', 'Beaches']].map(([k, w]) => `<button type="button" data-do="plan-kind" data-kind="${k}" aria-pressed="${k === PLAN.kind}">${w}</button>`).join('')}</div>
      <nav class="daytabs nx-days" aria-label="Day of the swim"><ol>${dates().map(dayBox).join('')}</ol></nav>
      <div class="nx-controls">${J ? `<label class="nx-select jw-when" for="plan-when"><span class="sr">What time</span><select id="plan-when">${J.options(PLAN.when, PLAN.day)}</select>${IC.down}</label>` : ''}<label class="nx-select" for="plan-within"><span class="sr">How far</span><select id="plan-within">${[...RADII, 0].map(m => `<option value="${m}"${PLAN.within === m ? ' selected' : ''}>${m ? `${m} miles` : 'Any distance'}</option>`).join('')}</select>${IC.down}</label>
        <button type="button" class="nx-ctl" data-do="jump" data-to="nx-filters" aria-label="Filters${act ? ': 1 on' : ''}">${NX_IC.filter}Filters${act ? '<span class="nx-badge" aria-hidden="true">1</span>' : ''}</button></div>
      ${PLAN.kind === 'designated' ? '<p class="kind-on"><span>Only designated bathing waters</span><button type="button" class="textbtn" data-do="plan-all">Show all waters</button></p>' : ''}
      <div id="answer">${nxPlanAnswer()}</div>
      <div id="outing-box" class="outing-box"></div>
      ${start && PLAN.kind !== 'sea' ? `<details class="nx-all"${nxAllOpen ? ' open' : ''} id="nx-all"><summary>Every place within reach, and which day</summary><div id="results">${planResultsHtml()}</div></details>`
        : `<div id="results">${planResultsHtml()}</div>`}
      <p class="meta nx-issued">${nxIssued()}. A forecast of sewage pollution, not a safety check.</p>
    </div>
    </div>
    <aside class="nx-planmap" aria-label="${start ? 'Map of the places within reach' : 'Map of every place and beach to plan from'}"><div class="map-slot" id="plan-map"></div>
      <p class="nx-pmkey meta" aria-hidden="true">${start ? `<span><i class="nx-pmstart"></i>Your start</span>${PLAN.kind === 'sea' ? '<span><i class="nx-pmnum sea">1</i>Beaches, as in the list</span>' : '<span><i class="nx-pmnum">1</i>Numbered as in the list</span>'}` : `<b>Pick ${PLAN.kind === 'sea' ? 'a beach' : 'a place'} on the map to plan from it</b>${PLAN.kind === 'sea' ? '' : [['low', 'Low'], ['moderate', 'Moderate'], ['high', 'High'], ['veryhigh', 'Very high'], ['clear', 'No monitored overflow found upstream'], ['adv', 'Advised against or not permitted']].map(([k, w]) => `<span><i class="nx-pmdot ${k}"></i>${w}</span>`).join('')}`}${PLAN.kind === 'all' || (PLAN.kind === 'sea' && !start) ? '<span><i class="nx-pmdot ring"></i>Beach, no pollution forecast</span>' : ''}</p>
      <div id="map-quick" class="w-quickview" hidden></div></aside>
    ${nxSheet('nx-filters', 'Filters', `<fieldset class="nx-seg"><legend>What are you doing?</legend>${acts.map(([k, w]) => `<button type="button" class="nx-segbtn" data-do="nx-act" data-act="${k}" aria-pressed="${k === act}">${w}</button>`).join('')}</fieldset>
      <p class="meta">With a kayak, canoe or paddleboard the best bet also names a finish downstream where SwimSignal can trace the river.</p>
      <p class="meta">Beaches and sea bathing waters near your start are listed after the rivers and lakes, under "Every place within reach".</p>
      ${window.PVReturn ? `<div class="jw-suits"><h3>What suits you</h3><p class="meta">No place is hidden by these. Each one offered says whether it matches.</p>${window.PVReturn.prefsHtml(true)}</div>` : ''}`)}
    ${start ? planCompareHtml(start) : ''}
    ${foot()}
  </main>${nxTabbar()}`;
}
let nxAllOpen = false, nxPlanPins = null;
// The map beside Plan's answer, from 1,100 px: the start, the reach, and each place offered by its number. Hovering a
// card lifts its pin, and a pin picked scrolls to its card. A phone has the Map button instead.
const WIDE = typeof matchMedia === 'function' ? matchMedia('(min-width: 1100px)') : { matches: false, addEventListener() {} };
function nxMountPlanMap() {
  const slot = document.getElementById('plan-map'); if (!slot || !WIDE.matches || !window.PVMap.plan) return;
  if (!WATERS) wantWaters(() => { if (route.view === 'plan') nxMountPlanMap(); });
  const pick = id => { const el = app.querySelector(`[data-pin="${CSS.escape(id)}"]`); if (!el) return; el.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    el.classList.add('nx-flash'); setTimeout(() => el.classList.remove('nx-flash'), 1200); };
  const start = planPoint(), sea = PLAN.kind === 'sea', beaches = !WATERS || !['all', 'sea'].includes(PLAN.kind) ? [] : WATERS.waters.filter(w => w[5] === 'sea' && isNum(w[3]) && isNum(w[4]));
  // With a start: the places offered, or the beaches listed, by number, and round them the beaches that are not in the list.
  // With none: every place and beach, and picking one plans from it.
  const pins = !start ? [] : sea ? (WATERS ? P.seaNear(WATERS.waters, start, PLAN.within, 12).rows : []).map((w, i) => { const at = beaches.find(x => x[1] === w.id); return { id: `water:${w.id}`, n: i + 1, name: w.name, words: 'beach', cls: 'sea', lat: at[3], lon: at[4] }; }) : (nxPlanPins || { pins: [] }).pins;
  const had = new Set(pins.map(p => p.id)), open = id => {
    if (had.has(id)) { pick(id); return; }
    const w = id.startsWith('water:') ? id.slice(6) : '';
    if (start) { if (w) location.href = `water/${encodeURIComponent(w)}/`; return; }
    if (w) planBeach(w); else { const s = spotOf(id); if (s) { planFreshFrom({ name: s.name.slice(0, 80), lat: s.lat, lon: s.lon }, { spot: s.id }); planFocus(); } } };
  window.PVMap.hover(mapQuick);
  window.PVMap.plan(slot, start, pins, PLAN.within * MILE_KM, open, { places: start || sea ? [] : P.mapPoints(DATA.spots.filter(s => kindMatch(s, PLAN.kind)), PLAN.day),
    waters: beaches.filter(w => !had.has(`water:${w[1]}`)).map(w => ({ id: w[1], name: w[0], lat: w[3], lon: w[4] })) }).catch(() => { slot.innerHTML = '<p class="meta map-wait">The map could not be read just now.</p>'; });
  for (const el of app.querySelectorAll('[data-pin]')) { if (el.pinned) continue; el.pinned = true; el.addEventListener('mouseenter', () => window.PVMap.planHi(el.dataset.pin)); el.addEventListener('mouseleave', () => window.PVMap.planHi(null));
    el.addEventListener('focusin', () => window.PVMap.planHi(el.dataset.pin)); el.addEventListener('focusout', () => window.PVMap.planHi(null)); }
}
if (WIDE.addEventListener) WIDE.addEventListener('change', () => { if (route && route.view === 'plan') draw(); });
function nxPlanAnswer() {
  if (PLAN.kind === 'sea') return '';   // beaches have no level to rank: their list, nearest first, is the answer
  nxPlanPins = null;
  const f = PLAN.from; if (!f || (f.here && !here)) return '';
  const start = planPoint(); if (!start) return '';
  const byId = new Map(DATA.spots.map(s => [s.id, s])), milesOf = s => P.kmBetween(start, s) / MILE_KM;
  const river = PLAN.river && DATA.spots.some(s => s.river === PLAN.river) ? PLAN.river : null, p = { ...PLAN, river };
  // Places under official advice restricting swimming are never picked for you: not as the first suggestion, not as
  // plan B and not in "Also within reach" (Ethan, 19 December 2026). One you chose yourself (the plan's spot or its
  // kept plan B) stays, with the advice on its card. The rest are listed apart, each with its advice.
  const found = planSpots(DATA.spots, p, milesOf), advised = found.groups.flat().filter(o => planAdvised(o.s) && o.s.id !== PLAN.spot && o.s.id !== PLAN.backup);
  // Nor, for a paddle or a board, a place where they are not allowed or not encouraged (plan.js, planNoBoats): those are
  // listed apart with the rule. One you chose yourself stays, with the rule on its card.
  const shore = found.groups.flat().filter(o => planNoBoats(o.s, PLAN.act) && !advised.includes(o) && o.s.id !== PLAN.spot && o.s.id !== PLAN.backup);
  // Nor a place closed to swimmers on that day, by its guide's season (plan.js, planClosed).
  const shutNow = found.groups.flat().filter(o => planClosed(o.s, PLAN.day) && !advised.includes(o) && !shore.includes(o) && o.s.id !== PLAN.spot && o.s.id !== PLAN.backup);
  const off = new Set([...advised, ...shore, ...shutNow].map(o => o.s.id)), clear = { ...found, groups: found.groups.map(g => g.filter(o => !off.has(o.s.id))) };
  const A = planAnswer(clear, p, byId, milesOf, 5);
  const official = nxOfficialNear(start, A.best ? A.best.miles : Infinity);
  if (!A.best && !advised.length && !shore.length && !shutNow.length) return nxNoneNear(found, f, official);
  if (!A.best) return `<section class="nx-sec nx-answer" aria-labelledby="ans-h"><h2 id="ans-h" class="nx-k" tabindex="-1">No place to suggest</h2>
    <p>${shutNow.length ? 'No listed place within reach is both open and clear of advice against going' : `At every listed place within reach, ${!shore.length ? 'swimming is advised against or not permitted' : advised.length ? 'swimming is advised against, or boats and boards are not allowed or not encouraged' : 'boats and boards are not allowed or not encouraged'}`}. Try a longer distance.</p>${nxClosedList(shutNow, PLAN.day, milesOf)}${nxNoBoatsList(shore, PLAN.day, milesOf)}${nxAdvisedList(advised, PLAN.day, milesOf)}${official}</section>`;
  const day = PLAN.day, best = A.best.s, b = A.backup && A.backup.s, name = f.here ? 'where you are' : f.name;
  const why = s => esc(nxWhy(s, day));
  const fins = OUTING_FINISH_ACTS.includes(PLAN.act) && typeof outingFinishes === 'function' ? outingFinishes(best, byId).filter(x => !planNoBoats(byId.get(x.id) || {}, PLAN.act)) : null;
  const fin = fins && (fins.find(x => x.id === PLAN.finish) || fins[0]);
  const finHtml = !fins ? '' : fin ? `<p class="nx-fin"><span class="meta">Finish downstream</span> <a href="${link({ id: fin.id, day })}">${esc(fin.name)}</a>, ${esc(outingKm(fin.km))} down ${nxPlaceChip(byId.get(fin.id), day)}</p>`
    : '<p class="meta nx-fin">No listed place downstream that SwimSignal can trace the river to, so no finish is suggested.</p>';
  const apart = b && planApart(best, b), same = b && best.catchment && best.catchment === b.catchment;
  const bWhy = !b ? '' : apart ? `Another catchment: a spill that reaches ${shortName(best)} does not reach it.` : same ? 'Same catchment: one spill can reach both.' : '';
  planShown = [best, b, ...A.others.map(o => o.s)].filter(Boolean).map(x => x.id);
  const hour = hourNow(), swim = PLAN.spot === best.id && window.PVReturn && !planPreview ? window.PVReturn.swimHtml(best.id, day) : '';
  const head = `${river || (PLAN.spot === best.id && f.name === best.name ? shortName(best) : `Near ${name}`)}, ${day ? dayWord(day).replace(/^on /, '') : 'today'}${PLAN.when ? (J && J.hourOf(PLAN.when) === PLAN.when ? ` at ${PLAN.when}:00` : `, ${PLAN.when}`) : ''}${actWord(PLAN.act) ? `, ${actWord(PLAN.act)}` : ''}`;
  const sub = s => [capFirst(milesAway(milesOf(s))), s.river && !s.name.includes(s.river) ? s.river : ''].filter(Boolean).join(' · ');
  // The places offered, numbered in the order they are listed, so the list and the map beside it on a wide screen name
  // the same place by the same number. Places under advice are drawn too, ringed, and never numbered.
  const ranked = [best, ...(b ? [b] : []), ...A.others.map(o => o.s)], num = new Map(ranked.map((x, i) => [x.id, i + 1]));
  nxPlanPins = { start, within: PLAN.within || 0, pins: [...ranked.map(x => ({ id: x.id, lat: x.lat, lon: x.lon, cls: P.cls(dayLevel(x, day)), name: x.name, words: nxWords(dayLevel(x, day)), n: num.get(x.id) })),
    ...advised.map(o => ({ id: o.s.id, lat: o.s.lat, lon: o.s.lon, cls: P.cls(dayLevel(o.s, day)), name: o.s.name, words: 'swimming advised against or not permitted', advised: true })),
    ...shore.map(o => ({ id: o.s.id, lat: o.s.lat, lon: o.s.lon, cls: P.cls(dayLevel(o.s, day)), name: o.s.name, words: 'not for boats or boards', advised: true })),
    ...shutNow.map(o => ({ id: o.s.id, lat: o.s.lat, lon: o.s.lon, cls: P.cls(dayLevel(o.s, day)), name: o.s.name, words: 'closed to swimmers on this day', advised: true }))] };
  const n = x => `<span class="nx-num" aria-hidden="true">${num.get(x.id)}</span>`;
  return `<section class="nx-sec nx-answer" aria-labelledby="ans-h"><h2 id="ans-h" class="nx-k" tabindex="-1">${esc(head)}</h2>
    ${river || PLAN.spot === best.id || planGroup(A.best.level) !== 2 || !PLAN.within ? '' : nxNoLow(p, day, milesOf)}
    ${hour ? `<p class="meta jw-kinds">${planGone() ? `${hour}:00 has passed today. Pick a later time, or another day.` : `The pollution level is for the whole day. The weather is for ${hour}:00.`}</p>` : ''}
    <article class="nx-best" data-pin="${esc(best.id)}"><a class="nx-bphoto" href="${link({ id: best.id, day })}" tabindex="-1" aria-hidden="true">${nxPhoto(best.id, 'nx-photo', true)}${n(best)}</a>
      <div class="nx-btext"><p class="nx-tag">${esc(nxPickedFor(A.best, river))}</p>
        <div class="nx-bhead"><h3><a href="${link({ id: best.id, day })}">${esc(best.name)}</a></h3>${nxPlaceChip(best, day)}</div>
        <p class="meta">${esc([sub(best), capFirst(P.longDate(day))].filter(Boolean).join(' · '))}</p>${wlMarks(best)}${nxNotice(best)}${nxSeason(best, day)}${nxBoats(best)}${planWx(best, day, 'line')}${why(best) ? `<p class="nx-why">${why(best)}</p>` : ''}${finHtml}
        <a class="nx-cta" href="${link({ id: best.id, day })}">View conditions</a>
        <p class="nx-acts">${swim || !window.PVReturn ? '' : `<button type="button" class="nx-ghost" data-do="plan-watch" data-id="${esc(best.id)}"${b ? ` data-backup="${esc(b.id)}"` : ''}${fin ? ` data-finish="${esc(fin.id)}"` : ''}>${NX_IC.bell}Watch this swim</button>`}
          <a class="nx-ghost" href="${link({ view: 'map', day })}#at=${best.lat},${best.lon}" data-do="plan-map" data-id="${esc(best.id)}">${IC.map}Map</a></p></div></article>
    ${swim ? `<section class="ret ret-placebox jw-swim" aria-label="Your swim">${swim}</section>` : ''}<p class="meta jw-said" id="ret-said" role="status">${esc(window.PVReturn ? window.PVReturn.said() : '')}</p>
    ${planShown.length > 1 ? `<button type="button" class="nx-ctl jw-compare-go" data-do="plan-compare">Compare ${planPicked().length} places side by side</button>` : ''}
    ${b ? `<h3 class="nx-sub">Plan B</h3><ul class="nx-list"><li data-pin="${esc(b.id)}"><a class="nx-row" href="${link({ id: b.id, day })}"><span class="nx-tw">${nxPhoto(b.id, 'nx-thumb')}${n(b)}</span><span class="nx-rmain"><b>${esc(b.name)}</b><span class="meta">${esc(sub(b))}</span>${nxPlaceChip(b, day)}${nxNotice(b, true)}${nxSeason(b, day)}${nxBoats(b)}${bWhy ? `<span class="nx-rwhy">${esc(bWhy)}</span>` : ''}${planWx(b, day)}</span></a>${planPickBtn(b)}</li></ul>`
      : '<p class="meta">No other listed place within reach for a plan B. Try a longer distance.</p>'}
    ${A.others.length ? `<h3 class="nx-sub">Also within reach</h3><ul class="nx-list">${A.others.map(o => nxRow({ ...P.placeRow(o.s, day), said: milesAway(o.miles), more: nxSeason(o.s, day) + planWx(o.s, day) }, day, planPickBtn(o.s), num.get(o.s.id))).join('')}</ul>` : ''}
    ${nxClosedList(shutNow, day, milesOf)}${nxNoBoatsList(shore, day, milesOf)}${nxAdvisedList(advised, day, milesOf)}${official}</section>`;
}
// Where the first place offered is at moderate risk or higher, that is said above it, with where and when there is low
// risk (31 December 2026): from Leeds the answer led with a "High risk" place, and a newcomer could take it as advised.
// A place under advice, closed that day or not for the craft is never named or counted, as in the answer itself.
function nxNoLow(p, day, milesOf) {
  const lowOn = (d, within) => planSpots(DATA.spots, { ...p, day: d, within }, milesOf).groups[0]
    .filter(o => !planAdvised(o.s) && !planClosed(o.s, d) && !planNoBoats(o.s, PLAN.act));
  const near = lowOn(day, 0)[0], reach = near ? reachFor(near.miles) : 0;
  const later = dates().filter(d => d !== day).map(d => ({ d, n: lowOn(d, PLAN.within).length })).find(x => x.n);
  return `<div class="nx-nolow"><p><b>No place SwimSignal can suggest within ${PLAN.within} miles is at low risk ${esc(dayWord(day))}.</b></p>
    ${later ? `<p><a href="${planLink(later.d)}" data-day="${later.d}">${esc(P.longDate(later.d))}</a>: ${later.n === 1 ? 'one place' : `${later.n} places`} within ${PLAN.within} miles at low risk.</p>` : ''}
    ${near ? `<p>Nearest at low risk ${esc(dayWord(day))}: <a href="${link({ id: near.s.id, day })}">${esc(near.s.name)}</a>, ${esc(milesAway(near.miles))}.</p>
    <p><button type="button" class="nx-ctl" data-do="plan-within" data-within="${reach}">${reach ? `Look within ${reach} miles` : 'Look at any distance'}</button></p>` : ''}</div>`;
}
// The weather at the plan's hour beside a place (journey.js fills it once the place's hourly file is read), and whether the
// place matches what the swimmer chose. With no time picked there is no hour to give, so only the match is said.
function planWx(s, day, form = 'short') {
  const h = planGone() ? null : hourNow(); if (!J) return '';
  if (h) return `<span class="jw-wx" data-jwx="${form}" data-id="${esc(s.id)}" data-day="${day}" data-hour="${h}"><b>${h}:00</b> Reading the weather…</span>`;
  const fit = fitSaid(s, day); return fit ? `<span class="jw-wx"><span class="jw-fit">${esc(fit)}</span></span>` : '';
}
// The plan's time today, once it has gone by: said once under the heading, and no place is given weather for it.
const planGone = () => { const h = hourNow(); return !!h && PLAN.day === today() && Number(h) < new Date(now()).getHours(); };
// returning.js's own rule and words. w: the weather at the plan's hour (journey.js), or none for the whole day's.
function fitSaid(s, day, w = null) {
  const R = window.PVReturn, p = R && R.prefs(); if (!p) return '';
  if (w && w.state !== 'ok' && (p.wind || p.air)) return 'Cannot say: no weather for this hour';
  return R.rules.suitsSaid(J.suitsAt(R.rules.suits, P, s, day, p, DATA, now(), w));
}
// Which places Compare puts side by side: the first suggestion, and two more, the next two until others are picked.
let planShown = [], planPick = null;
const planPicked = () => { const rest = planShown.slice(1), own = (planPick || []).filter(id => rest.includes(id)); return [planShown[0], ...(own.length ? own : rest.slice(0, 2))].filter(Boolean); };
const planPickBtn = s => { const on = planPicked().includes(s.id);
  return `<button type="button" class="nx-mini jw-pick" data-do="plan-pick" data-id="${esc(s.id)}" aria-pressed="${on}" aria-label="${on ? 'Comparing' : 'Compare'} ${esc(s.name)}">${on ? 'Comparing' : 'Compare'}</button>`; };
// Up to three places side by side, in a sheet (journey.js, compareHtml). It is open while the address says so ("compare="),
// so Back shuts it and the link opens on it; the plan kept in this browser leaves it out.
let planCmpPushed = false;
function planCompareHtml(start) {
  if (!J || !Array.isArray(PLAN.compare)) return '';
  const asked = PLAN.compare.map(spotOf).filter(Boolean), spots = asked.length >= 2 ? asked : planPicked().map(spotOf).filter(Boolean), day = PLAN.day;
  if (spots.length < 2) return '';
  const tag = (kind, words) => `<span class="vt vt-${kind}">${words}</span>`;
  return nxSheetOf(J.compareHtml({ P, day, hour: hourNow(), spots, dayName: dayWord(day).replace(/^on /, ''), level: s => dayLevel(s, day), tag, prefs: window.PVReturn && window.PVReturn.prefs(),
    away: s => capFirst(milesAway(P.kmBetween(start, s) / MILE_KM)), link: s => link({ id: s.id, day }), water: compareWater, fit: s => fitSaid(s, day),
    main: PLAN.spot || planShown[0], backup: PLAN.backup, watched: id => !!(window.PVReturn && window.PVReturn.watchOf(id, day)) }), 'plan-cmp');
}
// Shutting the sheet takes it out of the address: Back where opening it was the last step here, else in place.
function planCompareShut() {
  if (!PLAN || !Array.isArray(PLAN.compare)) return;
  delete PLAN.compare;
  if (planCmpPushed) { planCmpPushed = false; history.back(); } else planAddress();
}
// Official bathing waters SwimSignal does not forecast: said in the answer itself where one is nearer than the first
// suggestion, or where there is nothing to suggest. They have no level and no weather by the hour here, so they are
// never compared or watched: each links to its own page of official records.
function nxOfficialNear(start, than) {
  if (!WATERS) { wantWaters(() => { if (route.view === 'plan' && WATERS) draw(); }); return ''; }
  const rows = P.watersNear(WATERS.waters, start, PLAN.within || 1000, than === Infinity ? 6 : 3).filter(w => w.km / MILE_KM < than);
  return !rows.length ? '' : `<h3 class="nx-sub">Official bathing waters ${than === Infinity ? 'within reach' : 'nearer to you'}</h3>
    <p class="meta">SwimSignal makes no pollution forecast for these, so they have no level and cannot be compared or watched here. ${P.hasVenue(rows) ? `A bathing water's page shows what the official source publishes, with dates, and any pollution warning it gives. ${P.extraPage(rows)}` : 'Each page shows what the official source publishes, with dates, and any pollution warning it gives.'}</p>
    <ul class="nx-list jw-outside">${rows.map(w => `<li><a class="nx-row" href="water/${encodeURIComponent(w.id)}/"><span class="nx-rmain"><b>${esc(w.name)}</b><span class="meta">${esc(w.where)} · ${esc(P.milesSaid(w.km, w.dir))}</span>${poorLine(w.id)}${waveLine(w.id, PLAN.day) || '<span class="jw-none">No SwimSignal forecast</span>'}</span>${NX_IC.chev}</a></li>`).join('')}</ul>${seaNote(rows.map(w => w.id), PLAN.day)}`;
}
// Nothing with a forecast within reach: said, with the nearest one, how to reach it, and what is close by.
function nxNoneNear(found, f, official) {
  const o = found.nearest, reach = o ? reachFor(o.miles) : 0;
  return `<section class="nx-sec nx-answer" aria-labelledby="ans-h"><h2 id="ans-h" tabindex="-1">No forecast place within ${PLAN.within} miles of ${esc(f.here ? 'where you are' : f.name)}</h2>
    ${o ? `<p>The nearest is <a href="${link({ id: o.s.id, day: PLAN.day })}">${esc(o.s.name)}</a>, ${esc(milesAway(o.miles))}.</p>
    <p><button type="button" class="nx-ctl jw-further" data-do="plan-within" data-within="${reach}">${reach ? `Look within ${reach} miles` : 'Look at any distance'}</button></p>` : ''}${official}</section>`;
}
// What the first suggestion is, in words: what it was ranked on (plan.js, planSpots: the lowest level first, then the
// nearest), so the label never claims more than that.
function nxPickedFor(o, river) {
  if (PLAN.spot === o.s.id) return 'Your choice';
  const g = planGroup(o.level), on = river ? ` on the ${river}` : '';
  return g === 0 ? `Nearest at low risk${on}` : g === 1 ? `Nearest with no monitored overflow upstream${on}` : `Lowest forecast risk within reach${on}`;
}
// Places within reach under official advice: listed so they are not missing, never offered, each with its advice.
const nxAdvisedList = (list, day, milesOf) => !list.length ? '' : `<h3 class="nx-sub">Swimming advised against or not permitted</h3><ul class="nx-list">${list.map(o =>
  `<li><a class="nx-row" href="${link({ id: o.s.id, day })}">${nxPhoto(o.s.id, 'nx-thumb')}<span class="nx-rmain"><b>${esc(o.s.name)}</b><span class="meta">${esc(capFirst(milesAway(milesOf(o.s))))}</span>${nxNotice(o.s, true)}</span>${NX_IC.chev}</a></li>`).join('')}</ul>`;

// When a place is open and who may swim, in its guide's words, wherever Plan names one whose guide marks it. The guide is the
// only source, so a suggestion in season carries the words too.
const nxSeason = (s, day) => !s.season ? '' : `<p class="${planClosed(s, day) ? 'nx-notice restricts' : 'meta nx-boats'}">${s.season.says.map(nxBoatSaid).join(' ')}</p>`;
const nxClosedList = (list, day, milesOf) => !list.length ? '' : `<h3 class="nx-sub">Closed to swimmers on this day</h3><ul class="nx-list">${list.map(o =>
  `<li><a class="nx-row" href="${link({ id: o.s.id, day })}">${nxPhoto(o.s.id, 'nx-thumb')}<span class="nx-rmain"><b>${esc(o.s.name)}</b><span class="meta">${esc(capFirst(milesAway(milesOf(o.s))))}</span>${nxSeason(o.s, day)}</span>${NX_IC.chev}</a></li>`).join('')}</ul>`;
// The rule on canoes, kayaks and paddleboards, in its guide's words with whose they are. On a place suggested for one, a
// guide that has none is said too: a place not on the list below is not thereby allowed.
const nxBoatSaid = n => esc(n.text) + (n.source && !n.text.includes(n.source) ? ` (${esc(n.source)})` : '');
const nxBoats = s => !OUTING_FINISH_ACTS.includes(PLAN.act) ? '' : planNoBoats(s, PLAN.act) ? `<p class="nx-notice restricts">${nxBoatSaid(s.boat_note)}</p>`
  : `<p class="meta nx-boats">${s.boat_note ? nxBoatSaid(s.boat_note) : 'SwimSignal has not found the rules for boats and boards here. Check before you go.'}</p>`;
const nxNoBoatsList = (list, day, milesOf) => !list.length ? '' : `<h3 class="nx-sub">Boats and boards not allowed or not encouraged</h3><ul class="nx-list">${list.map(o =>
  `<li><a class="nx-row" href="${link({ id: o.s.id, day })}">${nxPhoto(o.s.id, 'nx-thumb')}<span class="nx-rmain"><b>${esc(o.s.name)}</b><span class="meta">${esc(capFirst(milesAway(milesOf(o.s))))}</span>${nxBoats(o.s)}</span>${NX_IC.chev}</a></li>`).join('')}</ul>`;

// ---------------------------------------------------------------- map: explore
// The map fills the screen between the header and the bar. Over it: a search for a place by name, Layers (what is drawn,
// the key, where the data comes from and what it leaves out) and Filter (which levels). Under it, a sheet for the place
// picked, which opens further without moving the map.
let nxMapOpen = false, nxShow = null, nxMapQ = '';
// Swimming places by default, grouped when zoomed out, and beaches as small rings (Ethan, 23 December 2026: "they should
// show on the map too"). Overflows are there to turn on (Ethan, 19 December 2026: "Default to swimming places. Make
// secondary monitoring layers optional"). recent: the spills discharging and those that stopped in the last 48 hours, at
// any zoom, also off until turned on.
const NX_LAYERS = { waters: true, overflows: false, recent: false, cluster: true }, NX_HIDE = new Set();
const NX_LEVELS = [['lv-low', 'Low risk'], ['lv-moderate', 'Moderate risk'], ['lv-high', 'High risk'], ['lv-veryhigh', 'Very high risk'], ['lv-clear', 'No monitored overflow upstream'], ['lv-none', 'No forecast']];
function nxMap() {
  const day = homeDay(), t = P.tally(DATA.spots, day), hidden = NX_HIDE.size;
  return `${nxBar()}<main id="main" class="home nx-main nx-mapview view-map">
    <h1 id="title" class="sr" tabindex="-1">Map</h1>
    <div class="nx-mapwrap"><div class="map-slot" id="home-map"><p class="meta map-wait">Reading the map…</p></div>
      <div class="nx-float">
        <div class="nx-mtop"><form class="nx-mfind" role="search" onsubmit="return false"><label class="sr" for="mq">Find a place on the map</label>
          <div class="field">${IC.search}<input id="mq" type="search" placeholder="Search the map" autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false" enterkeyhint="search" value="${esc(nxMapQ)}"></div>
          <ul class="nx-moffers" id="mq-offers">${nxMapOffers(nxMapQ)}</ul></form>
          <button type="button" class="nx-fab" data-do="jump" data-to="nx-layers" aria-label="Layers and key">${NX_IC.layers}</button>
          <button type="button" class="nx-fab" data-do="jump" data-to="nx-filter" aria-label="Filter places${hidden ? `: ${hidden} hidden` : ''}">${NX_IC.filter}${hidden ? '<span class="nx-badge" aria-hidden="true"></span>' : ''}</button></div>
        <nav class="nx-mdays daytabs" aria-label="Day shown"><ol>${dates().map(d => `<li><a class="daytab${d === day ? ' on' : ''}" href="${link({ view: 'map', day: d })}" data-day="${d}"${d === day ? ' aria-current="true"' : ''} aria-label="${esc(daySaid(d))}">${P.headDay(d) === 'today' ? 'Today' : `${esc(P.tabName(d))} ${new Date(d + 'T12:00:00').getDate()}`}</a></li>`).join('')}</ol></nav>
        ${stale()}</div>
      <div id="map-card" class="nx-msheet" aria-live="polite">${nxMapCard(day, t)}</div>
      <div id="map-quick" class="w-quickview" hidden></div></div>
    ${nxSheet('nx-layers', 'Layers', nxLayersBody(day))}
    ${nxSheet('nx-filter', 'Filter', `<fieldset class="nx-checks"><legend>Show places at</legend>${NX_LEVELS.map(([c, w]) => `<label><input type="checkbox" id="nxf-${c}" data-nxf="${c}"${NX_HIDE.has(c) ? '' : ' checked'}><i class="nx-dot ${c}" aria-hidden="true"></i>${esc(w)}</label>`).join('')}</fieldset>
      <p class="meta">Hidden places are only off the map. Each level is the forecast for sewage pollution ${esc(dayWord(day))}, not a safety check.</p>`)}
  </main>${nxTabbar()}`;
}
function nxLayersBody(day) {
  const chk = (k, w, note) => `<label class="nx-layer"><input type="checkbox" id="nxl-${k}" data-nxl="${k}"${NX_LAYERS[k] ? ' checked' : ''}><span><b>${w}</b><span class="meta">${note}</span></span></label>`;
  return `<div class="nx-checks"><p class="nx-layer on"><span><b>Swimming places</b><span class="meta">${DATA.spots.length} listed river and lake spots, ${P.forecastPlaces(DATA.spots).length} of them with a daily spill forecast. Coloured by level ${esc(dayWord(day))}. Always shown.</span></span></p>
    ${chk('waters', 'Beaches, bathing waters and venues', `${WATERS && WATERS.waters.length ? WATERS.waters.length : 'Those'} in the UK and Ireland with no SwimSignal pollution forecast, as small rings with no level. <a href="beaches/">Beaches as a list</a>.`)}
    ${chk('recent', `Spills in the last ${P.RECENT_H} hours`, `Overflows discharging at the last reading, and a ring for each that stopped in the ${P.RECENT_H} hours before. A ring is not discharging. At any zoom.`)}
    ${chk('overflows', 'Sewage overflows', 'Each monitored overflow and whether it is discharging. Zoom in to see them.')}
</div>
    <h3>Key</h3><p class="mapkey nx-key">${KEYS.map(([c, w]) => `<span><i class="${c}"></i>${w}</span>`).join('')}<span><i class="adv"></i>Ringed: an official notice</span><span><i class="outside"></i>Small ring: a beach or bathing water with no pollution forecast</span></p>
    <p class="mapkey ovkey" id="ovkey" hidden><b>Sewage overflows</b><span><i class="ov-spill"></i>Discharging</span>${NX_LAYERS.overflows ? '<span><i class="ov-quiet"></i>Not discharging</span><span><i class="ov-unknown"></i>No current reading</span>' : ''}${NX_LAYERS.recent ? `<span><i class="ov-recent"></i>Ring: stopped in the last ${P.RECENT_H} hours, not discharging</span>` : ''}<span class="ov-n"></span></p>
    <h3>What the map leaves out</h3><p class="meta">Only monitored storm overflows are drawn: not unmonitored outfalls, farm or road runoff, or Dŵr Cymru Welsh Water's overflows in Wales, which SwimSignal has no licence to use yet. A river or lake that is not listed has a forecast too: zoom in and ${TOUCH ? 'tap' : 'click'} the water. The map never moves to where you are. ${nxIssued()}. <a href="${link({ day })}">The same places as a list</a>.</p>
    <p class="meta">${esc(((DATA && DATA.credits) || {}).attribution || '')} <a href="terms.html#data">Data credits</a></p>`;
}
const nxMapOffers = v => { v = String(v || '').trim(); if (v.length < 2) return '';
  let hits = P.findSpots(DATA.spots, v, false).slice(0, 6);
  const beaches = NX_LAYERS.waters && WATERS ? P.findWaters(WATERS.waters, v).filter(x => WATERS.waters.some(w => w[1] === x.id && isNum(w[3]) && isNum(w[4]))) : [];
  if (!hits.length && !beaches.length) {   // as Home's: misspellings and the rest (widerHtml)
    if (FINDER === null) { wantFinder(() => { const o = document.getElementById('mq-offers'), box = document.getElementById('mq'); if (o && box && box.value.trim() === v) o.innerHTML = nxMapOffers(v); });
      return '<li class="meta nx-moffer-none">Looking…</li>'; }
    if (FINDER) hits = FINDER.search(v, { limit: 20 }).results.filter(x => x.type === 'forecast').map(x => spotOf(x.id)).filter(Boolean).slice(0, 6);
  }
  // River pages: by name, or through the town typed. The towns are read the first time the map's search needs them.
  if (!RIVER_LIST || !PLACES) loadNear(v).then(() => { const o = document.getElementById('mq-offers'), box = document.getElementById('mq'); if (o && box && box.value.trim() === v && RIVER_LIST && PLACES) o.innerHTML = nxMapOffers(v); });
  const byName = P.riversNamed(RIVER_LIST, v, PLACES && PLACES.places);
  const town = byName.length || !PLACES ? null : P.findTowns(PLACES.places, v, 1, TOWNS)[0];
  const rivers = (byName.length ? byName : P.riversNear(RIVER_LIST, town)).slice(0, hits.length ? 3 : 5).map(r =>
    `<li><a href="river/${encodeURIComponent(r.slug)}/"><span><b>${esc(r.title)}</b><span class="meta">The whole river · ${riverLine(r)}</span></span></a></li>`).join('');
  const coast = beaches.slice(0, Math.max(2, 6 - hits.length)).map(w => `<li><button type="button" data-do="nx-mfind" data-water="${esc(w.id)}"><span><b>${esc(w.name)}</b><span class="meta">${P.hasVenue([w]) ? esc(w.where) : `Beach or bathing water, ${esc(w.where)}`}</span></span></button></li>`).join('');
  return hits.length || coast || rivers ? hits.slice(0, coast || rivers ? 3 : 6).map(s => `<li><button type="button" data-do="nx-mfind" data-id="${esc(s.id)}"><span><b>${esc(s.name)}</b><span class="meta">${esc(s.area || '')}</span></span>${isAdvised(s) ? `<span class="nx-chip nx-apart">${esc(P.official(s).mark)}</span>` : nxChip(dayLevel(s, homeDay()))}</button></li>`).join('') + rivers + coast
    : `<li class="meta nx-moffer-none">No listed place matches “${esc(v)}”. Tap any river or lake on the map for its forecast.</li>`; };
function nxMapCard(day, t = P.tally(DATA.spots, day)) {
  const w = typeof mapPick === 'string' && mapPick.startsWith('water:') && WATERS ? WATERS.waters.find(x => 'water:' + x[1] === mapPick) : null;
  if (w) { const url = `water/${encodeURIComponent(w[1])}/`, pic = beachRow(w[1]).p, kept = savedWaters().some(x => x[0] === w[1]);
    return `<div class="nx-card nx-beach${nxMapOpen ? ' open' : ''}">${pic ? `<a class="nx-cphoto" href="${url}" tabindex="-1" aria-hidden="true"><img class="nx-photo" src="water/pictures/${encodeURIComponent(w[1])}.webp" width="900" height="640" alt="" decoding="async"></a>` : ''}
    <div class="nx-chead"><div class="nx-ctext"><h2><a href="${url}">${esc(w[0])}</a></h2><p class="meta">${waterWord(w)} in ${w[2].startsWith('Republic') ? 'the ' : ''}${esc(w[2])}${P.isExtra(w) ? ' · not forecast by SwimSignal' : `, ${esc(dayWord(day))}`}</p></div><button type="button" class="x" data-do="map-close" aria-label="Close ${esc(w[0])}">${IC.x}</button></div>
    ${beachAdvice(w[1])}${beachFigs(w[1], day)}${beachFacts(w[1], day)}
    <div class="nx-cacts"><a class="nx-cta" href="${url}">Open its page</a><button type="button" class="nx-ghost" data-do="water-save" data-id="${esc(w[1])}" data-name="${esc(w[0])}" aria-pressed="${kept}">${IC.save}${kept ? 'Saved' : 'Save'}</button></div>
    ${P.isExtra(w) ? '' : `<details class="w-qabout"><summary>About these figures</summary><p class="meta">Not advice on whether to swim. SwimSignal makes no pollution forecast here. Waves and wind are forecasts for open water off the beach, at their highest between 07:00 and 19:00. High water is the time at the gauge named, not at the beach.</p>${seaNote([w[1]], day)}${pic ? `<p class="meta">The picture is from ${esc(P.longDate(pic))} ${pic.slice(0, 4)}: it shows the place, not today's sea. Contains modified Copernicus Sentinel data ${pic.slice(0, 4)}.</p>` : ''}</details>`}</div>`; }
  const s = mapPick && spotOf(mapPick);
  if (!s) return `<div class="nx-card nx-peek"><p><b>${t.low} of ${t.n}</b> forecast places at low risk ${esc(dayWord(day))}</p><p class="meta" id="map-tip" role="status">${esc(mapSaid || `${TOUCH ? 'Tap' : 'Click'} a place, or any river or lake. A number is how many places are there.`)}</p>${nxChoose()}
    <button type="button" class="nx-mini" data-do="jump" data-to="nx-layers">${NX_IC.key}Key</button></div>`;
  const sub = [s.river && !s.name.includes(s.river) ? s.river : s.area, here ? milesAway(P.kmBetween(here, s) / MILE_KM) : ''].filter(Boolean).join(' · ');
  const saved = shownList(LISTS).spots.includes(s.id), why = nxWhy(s, day);
  // Picked: its photo, the level on the day shown, any official advice in full, and its five days. Opened further: the
  // reason, and a taller photo. The map does not move either way.
  return `<div class="nx-card${nxMapOpen ? ' open' : ''}"><a class="nx-cphoto" href="${link({ id: s.id, day })}" tabindex="-1" aria-hidden="true">${nxPhoto(s.id)}</a>
    <button type="button" class="nx-grab" data-do="nx-expand" aria-expanded="${nxMapOpen}" aria-label="${nxMapOpen ? 'Show less' : 'Show more'} about ${esc(s.name)}"><i></i></button>
    <div class="nx-chead"><div class="nx-ctext"><h2><a href="${link({ id: s.id, day })}">${esc(s.name)}</a></h2>${sub ? `<p class="meta">${esc(sub)}</p>` : ''}</div>${isAdvised(s) ? '' : nxChip(dayLevel(s, day))}
      <button type="button" class="x" data-do="map-close" aria-label="Close ${esc(s.name)}">${IC.x}</button></div>
    ${nxNotice(s)}${isAdvised(s) ? `<p class="nx-apartline">${nxPlaceChip(s, day)}</p>` : ''}
    ${(nxMapOpen || matchMedia('(min-width: 960px)').matches) && why ? `<p class="nx-why">${esc(why)}</p>` : ''}${nxDayHead()}${nxCells(s)}
    <div class="nx-cacts"><a class="nx-cta" href="${link({ id: s.id, day })}">View conditions</a><button type="button" class="nx-ghost" data-do="nx-save" data-id="${esc(s.id)}" aria-pressed="${saved}">${IC.save}${saved ? 'Saved' : 'Save'}</button></div></div>`;
}
function nxMountMap() {
  const slot = document.getElementById('home-map'); if (!slot) return;
  const day = homeDay(), waters = () => WATERS ? WATERS.waters.filter(w => Number.isFinite(w[3]) && Number.isFinite(w[4])).map(w => ({ id: w[1], name: w[0], lat: w[3], lon: w[4] })) : [];
  const ov = { mark: p => P.markOf(p, now()), said: p => [overflowNames(p).plain, P.statusLine(p, now()), companyName(p.company)],
    links: p => P.overflowLinks(p, DATA.spots, s => link({ id: s.id, day })),
    recent: (p, stops) => P.recentStop(p, stops), stops: idx => P.recentStops(idx, now()),
    markNow: p => P.mapMark(p, now()), saidNow: p => [overflowNames(p).plain, P.mapLine(p, now()), companyName(p.company)],
    shown: (n, all, r) => { const el = document.getElementById('ovkey'); if (!el) return; const total = n ? n.spilling + n.quiet + n.unknown + (n.recent || 0) : 0;
      el.hidden = !total && !all;
      const stops = n && NX_LAYERS.recent ? P.recentInView(r, n.recent) : '';
      // Zoomed in with the recent layer on, the reading's time leads, as it does zoomed out (model.js readingSaid).
      const lead = n && NX_LAYERS.recent ? `${P.readingSaid(r, now())}: ` : '';
      if (total) el.querySelector('.ov-n').textContent = `${lead}${total} ${NX_LAYERS.overflows ? 'monitored ' : ''}overflow${total === 1 ? '' : 's'} in view, ${n.spilling} discharging${stops}.`;
      else if (all && all.recent !== undefined) el.querySelector('.ov-n').textContent = `${P.recentSaid(all.recent, all.now, now())} Zoom in for each one.`;
      else if (all) el.querySelector('.ov-n').textContent = `${all.now ? P.num(all.now) : 'No'} overflow${all.now === 1 ? '' : 's'} discharging${Number.isFinite(all.live) ? `, of ${P.num(all.live)} with a live reading` : ''}. Zoom in for each one.`; } };
  const points = () => P.mapPoints(DATA.spots, day).filter(p => !NX_HIDE.has(p.cls) || p.id === mapPick);
  const card = () => { const c = document.getElementById('map-card'); if (c) c.innerHTML = nxMapCard(day); };
  const show = () => window.PVMap.home(slot, points(), mapPick, pick, here, tapWater, NX_LAYERS.waters ? waters() : [], ov);
  const pick = id => { mapPick = id; mapSaid = ''; nxMapOpen = false; mapQuickShut(); card(); show().catch(() => {}); if (id) { const g = document.querySelector('#map-card .nx-grab, #map-card h2 a'); if (g && !TOUCH) g.focus({ preventScroll: true }); } };
  nxShow = { show, card, pick };
  window.PVMap.layers(NX_LAYERS); window.PVMap.hover(mapQuick);
  if (!BEACHES) loadJson('water/quick.json').then(d => { BEACHES = d; if (mapPick) card(); }).catch(() => {});   // without it a beach says its name and waves
  show().then(() => { const w = slot.querySelector('.map-wait'); if (w) w.remove(); if (route.at && mapAt !== route.at.join()) { mapAt = route.at.join(); window.PVMap.homeTo({ lat: route.at[0], lon: route.at[1] }, 12); }
    window.PVMap.size();
    wantWaters(() => { if (route.view === 'map' && slot.isConnected) draw(); }); })
    .catch(() => { slot.innerHTML = `<p class="none">The map could not be read just now. <a href="${link({ day })}">The same places as a list</a></p>`; });
}

// ---------------------------------------------------------------- saved: your places, five days side by side
function nxSaved() {
  const sh = readShared(location.hash, dates()); if (sh) return sharedHtml(sh);
  const day = homeDay(), cur = shownList(LISTS), many = LISTS.lists.length > 1, isToday = day === today();
  const mine = cur.spots.map(spotOf).filter(Boolean), S = P.savedRows(DATA.spots, cur.spots, day);
  const since = id => isToday && typeof sinceSaid === 'function' ? sinceSaid(spotOf(id), DATA.generated_at) : '';
  const sum = isToday && mine.length && typeof sinceSummaryFor === 'function' ? sinceSummaryFor(mine, DATA.generated_at) : null;
  if (listForm && !secOpen.has('nx-manage')) { for (const k of [...secOpen]) secOpen.delete(k); secOpen.add('nx-manage'); }
  const card = s => `<li class="nx-scard"><div class="nx-shead"><a class="nx-sname" href="${link({ id: s.id })}">${nxPhoto(s.id, 'nx-thumb')}<span><b>${esc(s.name)}</b><span class="meta">${esc(s.river && !s.name.includes(s.river) ? s.river : s.area || '')}</span></span></a>
      <button type="button" class="nx-keep" data-do="unsave" data-id="${esc(s.id)}" aria-label="Remove ${esc(s.name)} from ${many ? esc(cur.name) : 'your saved places'}">${IC.save}</button></div>
    ${isAdvised(s) ? nxNotice(s, true) + nxCells(s) : nxCells(s) + nxNotice(s, true)}${since(s.id)}${window.SinceYesterday ? window.SinceYesterday.briefSlot(s.id, isToday) : ''}</li>`;
  const tool = (to, ic, k, fig) => `<li><button type="button" class="nx-setting" data-do="jump" data-to="${to}">${ic}<span>${k}</span><b>${fig}</b>${NX_IC.chev}</button></li>`;
  const alertFig = !DATA.push && !DATA.email ? '' : alertsOn === true ? 'On' : DATA.push && window.PVAlerts.can() !== 'yes' ? (window.PVAlerts.can() === 'ios' ? 'Needs the Home Screen app' : 'Not in this browser') : 'Off';
  const swims = typeof journalNow === 'function' ? journalNow().length : 0, fw = mine.length > 1 && typeof fwSection === 'function';
  const fwN = fw ? mine.filter(s => typeof fwFind === 'function' && !fwRestricts()(s) && fwFind(s, dates()).ranges.length).length : 0;
  return `${nxBar()}<main id="main" class="home nx-main nx-saved view-saved">
    <section class="nx-hello slim"><div class="nx-titlerow"><h1 id="title" tabindex="-1">Saved places</h1>
      <button type="button" class="nx-icbtn" data-do="jump" data-to="nx-manage" aria-label="Manage lists">${NX_IC.more}</button></div>
      ${many ? `<label class="nx-listpick" for="nx-list"><span class="sr">Which list</span>${NX_IC.list}<select id="nx-list">${LISTS.lists.map(l => `<option value="${esc(l.id)}"${l.id === cur.id ? ' selected' : ''}>${esc(l.name)} (${l.spots.filter(spotOf).length})</option>`).join('')}</select>${IC.down}</label>` : ''}</section>
    ${stale()}
    <div class="nx-body">
      ${mine.length ? `${sum && sum.state !== 'none' ? `<p class="nx-since nx-sum ${sum.state}">${esc(sum.text)}</p>` : ''}
        <div class="nx-board"><div class="nx-boardhead"><span class="meta">Sewage pollution risk</span>${nxDayHead()}</div>
        <ul class="nx-scards">${mine.map(card).join('')}</ul></div>
        <p class="meta nx-issued">${S.n === 1 ? `Your one forecast place is ${S.low ? '' : 'not '}at low risk ${esc(dayWord(day))}` : S.n ? `${S.low} of ${S.n} forecast places at low risk ${esc(dayWord(day))}` : 'No daily level at these places'}. ${nxIssued()}. A forecast, not a water test.${S.gone ? ` ${S.gone === 1 ? 'One saved place is' : `${S.gone} saved places are`} no longer in the forecast.` : ''}</p>
        <p id="list-said" class="meta" role="status"></p>`
      : savedWaters().length ? '' : nxEmpty(day, many, cur)}
      ${savedWatersHtml(day)}
      ${beachCompareHtml(day)}
      ${window.PVReturn ? window.PVReturn.savedSlot() : ''}
      <div class="nx-rail">${mine.length > 1 ? `<button type="button" class="nx-wide" data-do="jump" data-to="compare">Compare places</button>` : ''}
      <section class="nx-sec" aria-labelledby="tools-h"><h2 id="tools-h" class="nx-k">For these places</h2><ul class="nx-settings">
        ${alertFig ? tool('alerts', NX_IC.bell, 'Alerts', alertFig) : ''}
        ${tool('nx-journal', NX_IC.book, 'Swim journal', swims ? `${swims} swim${swims === 1 ? '' : 's'}` : 'None yet')}
        ${DATA.swim_map ? `<li><a class="nx-setting" href="swims/">${IC.map}<span>Swim map</span><b>${swims ? 'See your places' : 'Mark a place'}</b>${NX_IC.chev}</a></li>` : ''}
        ${fw ? tool('nx-fw', NX_IC.window, 'Low-risk windows', `${fwN} of ${P.forecastPlaces(mine).length}`) : ''}
</ul></section></div>
    </div>
    ${nxSheetOf(compareHtml(mine, day), 'compare')}
    ${nxSheetOf(alertsHtml(), 'alerts')}
    ${nxSheet('nx-journal', 'Swim journal', journalHtml() || '<p class="meta">The journal could not be read here.</p>')}
    ${fw ? nxSheet('nx-fw', 'Low-risk windows', fwSection(mine, dates(), s => link({ id: s.id })).replace(/^<section[^>]*><h2[^>]*>.*?<\/h2>/, '').replace(/<\/section>$/, '')) : ''}
    ${mine.length ? nxSheet('nx-share', 'Share this list', `<p>A link that opens this list on another phone or browser, or for a friend, who can then add it to their own lists. It holds the list's name, ${esc(cur.name)}, and which places are in it, nothing else.</p>
      <p><button type="button" class="btn" data-do="share-list">${TOUCH && navigator.share ? 'Share this list' : 'Copy link to this list'}</button></p><p class="meta" id="share-list-msg" role="status"></p>
      <p class="meta">For a club or a centre: these places on one page to print, each with its five days. <a href="sites.html${esc(sitesHash(cur.name, mine.map(s => s.id)))}">Open the sites view</a>.</p>`) : ''}
    ${nxSheet('nx-manage', many ? 'Lists' : 'Your list', nxManage(cur, many))}
    ${foot()}
  </main>${nxTabbar()}`;
}
function nxManage(cur, many) {
  const movable = LISTS.lists.map(l => ({ l, spots: l.spots.map(spotOf).filter(Boolean) })).filter(x => x.spots.length);
  if (listForm === 'new' || listForm === 'rename') return `<form class="listform" onsubmit="return false"><label for="list-name">${listForm === 'new' ? 'Name the new list' : 'A new name for this list'}</label>
      <div class="field"><input id="list-name" type="text" maxlength="40" autocomplete="off" enterkeyhint="done" value="${listForm === 'rename' ? esc(cur.name) : ''}"></div>
      <p class="chips"><button type="button" class="btn" data-do="list-save">${listForm === 'new' ? 'Make the list' : 'Rename'}</button><button type="button" class="textbtn" data-do="list-cancel">Cancel</button></p></form>`;
  if (listForm === 'delete') return `<p class="confirm" role="group" aria-label="Delete this list">Delete “${esc(cur.name)}”${cur.spots.length ? ' and what is saved in it? A place saved in another list stays there.' : '?'}
      <span class="chips"><button type="button" class="btn" data-do="list-delete">Delete the list</button><button type="button" class="textbtn" data-do="list-cancel">Keep it</button></span></p>`;
  if (listForm === 'move' && movable.length) return moveFormHtml(cur, movable);
  if (listForm === 'open') return openFormHtml();
  const item = (act, w) => `<li><button type="button" class="nx-setting" data-do="${act}"><span>${w}</span>${NX_IC.chev}</button></li>`;
  // Sharing and the lists, off the main screen (Ethan, 19 December 2026: "simplify the secondary actions").
  return `<ul class="nx-settings">${cur.spots.length ? `<li><button type="button" class="nx-setting" data-do="jump" data-to="nx-share"><span>Share this list</span>${NX_IC.chev}</button></li>` : ''}${item('list-new', 'New list')}${item('list-rename', `Rename “${esc(cur.name)}”`)}${many ? item('list-del', `Delete “${esc(cur.name)}”`) : ''}
    ${many && movable.length ? item('list-mv', 'Move or copy a place') : ''}${item('list-open', 'Open a list from a link')}</ul>
    <p class="meta">Saved places, list names and your journal stay in this browser and are sent nowhere unless you turn on alerts.</p>`;
}
// Nothing saved: what Saved will do, the way to find a place, and three places at low risk today with photos, each
// with Save, from three different areas, so a first save is one tap.
function nxEmpty(day, many, cur) {
  const seen = new Set(), picks = DATA.spots.filter(s => photoOf(s.id) && dayLevel(s, day) === 'low' && !P.official(s)).filter(s => !seen.has(s.area) && seen.add(s.area)).slice(0, 3);
  return `<section class="nx-empty" aria-labelledby="empty-h"><div class="nx-eboard" aria-hidden="true">${nxDayHead()}<div class="nx-cells nx-ghostcells">${'<i></i>'.repeat(dates().length)}</div><div class="nx-cells nx-ghostcells">${'<i></i>'.repeat(dates().length)}</div></div>
    <h2 id="empty-h">${many ? `Nothing in “${esc(cur.name)}” yet` : 'Nothing saved yet'}</h2>
    <p>Save the places you swim. Their next five days line up here, so you can see which day looks best at a glance.</p>
    <p><a class="nx-cta" href="${link({})}#find">${IC.search}Find a place</a></p>
    ${picks.length ? `<h3 class="nx-sub">Low risk ${esc(dayWord(day))}</h3><ul class="nx-list">${picks.map(s => `<li class="nx-pick"><a class="nx-row" href="${link({ id: s.id, day })}">${nxPhoto(s.id, 'nx-thumb')}<span class="nx-rmain"><b>${esc(s.name)}</b><span class="meta">${esc(s.area || '')}</span></span></a>
      <button type="button" class="nx-mini" data-do="nx-save" data-id="${esc(s.id)}" aria-label="Save ${esc(s.name)}">${IC.save}Save</button></li>`).join('')}</ul>` : ''}
    <p><button type="button" class="textbtn" data-do="list-open">Open a list from a link</button></p></section>`;
}

// ------------------------------------------------------------------------------------------------ the opening
const homeDay = () => { const ds = P.dates(DATA); return ds.includes(route.day) ? route.day : ds[0] || today(); };
const plainTabs = () => dates().map(d => ({ date: d, name: P.tabName(d), dom: new Date(d + 'T12:00:00').getDate() }));
// One line under the opening's days: how many of all the places are at low risk on the day shown, so the days say
// something before a place is found. All that is kept of the earlier home page's count (decided 25 November 2026).
// Not while a search or an area is shown, whose own rows say it.
function tallyHtml(day) {
  if (route.area && !route.q) return '';
  const t = P.tally(DATA.spots, day), on = esc(dayWord(day));
  return `<p class="tally"${route.q ? ' hidden' : ''}>${t.low ? `${t.low} of the ${t.n} places with a daily forecast ${t.low === 1 ? 'is' : 'are'} at low risk ${on}.` : `None of the ${t.n} places with a daily forecast is at low risk ${on}.`}</p>`;
}
// An area's count, on its card and under its name on its own page: one sentence, so the two cannot differ.
const areaCount = (a, day) => `${a.n} places · ${a.low} at low risk ${esc(dayWord(day))}${a.plain ? ` · ${a.plain} with no monitored overflow upstream` : ''}`;
// ------------------------------------------------------------------------------------------------ your places first
// The home page with places saved opens on them (docs/DESIGN.md, "Your places first: a morning briefing", 15 December
// 2026): a card for each, up to BRIEF_MAX, in the order saved, with today's level, the next days, the overflows, the
// river, the water and the rain, each reading with its own time, and what changed since this browser last showed the
// place on an earlier day (model.js, briefing and briefSince). Only on today's view with no search or area, since the
// card is about today. The notes it compares with are kept in this browser under MORNING_KEY and sent nowhere.
const BRIEF_MAX = 6, MORNING_KEY = 'dipcast.morning';
let MORNING = null;   // { kept, anchors }: the notes as they were when the page opened, so the lines stay for the visit
function morningNotes() {
  if (MORNING) return MORNING;
  const kept = P.readBriefNotes(stored(MORNING_KEY)), anchors = new Map();
  for (const [id, k] of Object.entries(kept)) { const a = P.briefAnchor(k, today()); if (a) anchors.set(id, a); }
  return (MORNING = { kept, anchors });
}
// Keep what the cards showed today, once they are on screen. A place unsaved loses its note (setLists).
function noteMorning(spots) {
  const m = morningNotes(), notes = spots.map(s => P.briefNote(s, DATA, now()));
  m.kept = P.keepBriefNotes(m.kept, notes, savedIds());
  try { localStorage.setItem(MORNING_KEY, JSON.stringify(m.kept)); } catch (e) { /* a browser that keeps nothing compares nothing */ }
}
function dropMorning(saved) {
  const m = morningNotes(), keep = new Set(saved);
  for (const id of Object.keys(m.kept)) if (!keep.has(id)) delete m.kept[id];
  try { localStorage.setItem(MORNING_KEY, JSON.stringify(m.kept)); } catch (e) { /* nothing kept */ }
}
const briefShown = () => route.screen === 'find' && !route.view && !route.area && !route.q && homeDay() === today() && knownSaved().length > 0;
const briefSpots = () => knownSaved().slice(0, BRIEF_MAX).map(spotOf).filter(Boolean);
function briefCardHtml(s) {
  const b = P.briefing(s, DATA, now()), since = P.briefSince(morningNotes().anchors.get(s.id) || null, P.briefNote(s, DATA, now()), now());
  const sub = [b.water, b.area].filter(Boolean).join(' · ');
  const sinceHtml = !since ? '' : since.state === 'changed'
    ? `<div class="brief-since"><h4>Since you looked ${esc(since.when)}</h4><ul>${since.items.map(t => `<li>${esc(t)}</li>`).join('')}</ul></div>`
    : `<div class="brief-since ${since.state}"><h4>${since.state === 'none' ? 'Since yesterday' : `Since you looked ${esc(since.when)}`}</h4><p>${esc(since.text)}</p></div>`;
  return `<li class="brief-card"><article aria-labelledby="brief-${esc(b.id)}">
    <h3 id="brief-${esc(b.id)}"><a href="${link({ id: b.id })}">${esc(b.name)}</a></h3>${sub ? `<p class="meta">${esc(sub)}</p>` : ''}
    ${b.official ? `<p class="brief-official"><b>${esc(b.official.label)}:</b> ${esc(b.official.brief)}. ${b.official.ask}</p>` : ''}
    ${b.lead ? `<p class="brief-lead">${esc(b.lead)}</p>` : ''}
    <p class="level brief-level ${b.cls}">${esc(b.head)}</p>${b.why ? `<p class="brief-why">${esc(b.why)}</p>` : ''}
    ${b.days.length ? `<ol class="brief-days" aria-label="Pollution risk, next ${b.days.length} days">${b.days.map(d => `<li class="${d.cls}"><span class="bd-name">${esc(d.name)}</span><span class="bd-level">${esc(d.short)}</span></li>`).join('')}</ol>` : ''}
    ${b.facts.length ? `<dl class="brief-facts">${b.facts.map(f => `<div><dt>${esc(f.k)}</dt><dd><b>${esc(f.v)}</b><span>${esc(f.note)}</span>${f.at ? `<span class="brief-at">${esc(f.at)}</span>` : ''}</dd></div>`).join('')}</dl>` : ''}
    ${sinceHtml}
    ${b.limits.length ? `<div class="brief-limits">${b.limits.map(t => `<p>${esc(t)}</p>`).join('')}</div>` : ''}
  </article></li>`;
}
function briefHtml() {
  const spots = briefSpots(), more = knownSaved().length - spots.length, issued = P.issuedWords(DATA, now());
  const cold = spots.some(s => P.coldSaid(P.waterTemp(s, today(), now())));
  return `<section class="opening brief-open" aria-labelledby="title">
      <h1 id="title" tabindex="-1">Your places today</h1>
      <p class="lede">${esc(P.longDate(today()))}. SwimSignal updated ${esc(issued.text.replace(/^Issued /, ''))}. Each reading below has its own time.</p>
    </section>
    <div class="home-body brief-body"><ul class="brief">${spots.map(briefCardHtml).join('')}</ul>
      <p class="meta brief-foot">${more > 0 ? `${more === 1 ? 'One more saved place is' : `${more} more saved places are`} on <a href="${link({ view: 'saved' })}">Saved</a>. ` : `<a href="${link({ view: 'saved' })}">Your saved places</a>, with alerts and lists. `}A forecast, not a water test: check the signs at the water before you swim.</p>
      ${cold ? `<p class="meta brief-foot"><b>Cold water.</b> ${esc(P.COLD_LINE)} <a href="${esc(P.COLD_URL)}">RNLI: cold water shock</a></p>` : ''}
    </div>`;
}
const pickedArea = day => (!route.q && route.area && P.areas(DATA.spots, day).find(a => a.name === route.area)) || null;
function homeHtml() {
  if (NEXT && !route.view) { const a = pickedArea(homeDay()); return a ? nxArea(a, homeDay()) : nxHome(); }
  if (NEXT && !route.area) return route.view === 'map' ? nxMap() : route.view === 'saved' ? nxSaved() : nxPlan();
  if (route.view === 'map') return mapViewHtml();
  if (route.view === 'saved') return savedHtml();
  if (route.view === 'plan') return planHtml();
  const day = homeDay(), tabs = P.dates(DATA).map(d => ({ date: d, name: P.tabName(d), dom: new Date(d + 'T12:00:00').getDate() }));
  const n = P.forecastPlaces(DATA.spots).length, issued = P.issuedWords(DATA, now());
  // A picked area opens on the area: its name as the page's title, its count, and the way back. Under the home page's
  // own opening the area's name began two thirds of the way down a phone (560 px of 844). The search is in the header.
  const area = pickedArea(day), brief = !area && briefShown();
  return `${bar(!!area)}<main id="main" class="home${route.q && !area ? ' searching has-q' : ''}${brief ? ' has-brief' : ''}">
    ${brief ? briefHtml() : ''}
    ${area ? `<section class="opening slim area-open"><p class="backline"><a href="${link({ day })}">${IC.back}All areas</a></p>
      <h1 id="title" tabindex="-1">${esc(area.name)}</h1><p class="lede">${areaCount(area, day)}</p></section>` : `<section class="opening">
      ${brief ? '<h2 class="find-h">Find another place</h2>' : '<h1 id="title" tabindex="-1">Where do you swim?</h1>'}
      <p class="lede">Sewage pollution risk for the next five days at ${n} river and lake spots. A forecast, not a water test.</p>
      <form class="ask" role="search" onsubmit="return false" id="find">
        <label class="sr" for="q">A beach, river, lake, town or postcode</label>
        <div class="field">${IC.search}<input id="q" type="search" placeholder="Beach, river, lake or town" autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false" enterkeyhint="search" value="${esc(route.q || '')}">
          </div>
        <p class="near"><button type="button" class="textbtn" data-do="locate">${IC.pin}Places near me</button><span class="meta" id="here-note">${esc(hereNote)}</span></p>
      </form>
    </section>`}
    ${stale()}
    <div class="home-body">
      ${dayTabsHtml(tabs, day, 'Day shown', d => link({ q: route.q, area: route.area, day: d }))}
      ${tallyHtml(day)}
      <div id="results">${resultsHtml(day)}</div>
      <p class="issued">${esc(issued.text)}. Levels are for ${esc(P.headDay(day) === 'today' ? 'today' : P.longDate(day))}.</p>
    </div>
    ${foot()}
  </main>${tabbar()}`;
}
// The place whose photo stands for each area, picked by eye on 24 November 2026 from the photos the guides hold: open
// water in good light, level horizon, no boat or sign filling the frame. An area not named here, or whose place has
// gone, takes its first landscape photo.
const AREA_PHOTO = { 'Cumbria and the Lake District': 'wastwater', Yorkshire: 'bw-uke4100-08901', Scotland: 'scot-lomond-rowardennan', 'Thames Valley': 'thames-lechlade',
  'South West': 'teign-fingle-bridge', 'Severn and the Welsh borders': 'bw-ukg2200-36060', 'East of England': 'cam-grantchester', 'South and South East': 'bw-ukj3308-19001',
  'Peak District and Sheffield': 'derwent-slippery-stones', London: 'bw-uki1101-11920', Midlands: 'bw-ukf2208-09701', 'North East': 'tees-low-force', Lancashire: 'lune-crook-o-lune' };
// Where the places listed stop: the official sources for England's beaches and the waters of Wales, Scotland and
// Ireland are on the coverage page (coverage.html). Under a search that found nothing, where a beach is missed; no
// longer under the areas (8 December 2026), since the search and the map now find every bathing water.
const COVERAGE_LINE = '<p class="meta coverage-line">Beaches, and waters in Wales, Scotland and Ireland that are not listed here: <a href="coverage.html">their official sources</a>.</p>';
// When can I swim near here? (11 December 2026; docs/DESIGN.md, "The days near a town"): one tile over the places near
// a town, a postcode or where you are. It leads with the day that has the most places at low risk within reach, then a
// row a day: the places within reach as a strip of their levels that day, how many are at low risk, and the nearest of
// them with that day's weather there. A day's name shows the list for that day; a place's name opens it on that day.
// The strip is a glance: the words beside it carry the count, and each place's own level is in the list under it. It
// draws the places counted and no others: on 23 December 2026 "9 of 14 at low risk" stood by a strip of 23 places.
// The same tile on Plan and on an area's page (11 December 2026; DESIGN.md, "The days near a town, on Plan and an
// area"), from the same P.daysNear: `o.spots` the places counted (Plan's kind of water, an area's places), `o.miles` the
// reach (Infinity for Plan's "Any distance" and an area), `o.title` the tile's name, `o.dayHref` a day's link, and
// `o.distances` false where a distance from the middle of an area would mean nothing.
const runs = marks => marks.reduce((out, c) => { const last = out[out.length - 1]; if (last && last[0] === c) last[1]++; else out.push([c, 1]); return out; }, []);
function daysNearHtml(from, name, day, o = {}) {
  const D = P.daysNear(o.spots || DATA.spots, from, dates(), o.miles || miles);
  if (!D) return '';
  const dayHref = o.dayHref || (d => link({ q: route.q, day: d })), away = p => o.distances === false ? '' : `, ${esc(p.said)}`;
  // It says what the day is, "Best on Sunday": a bare "Sunday" told a newcomer nothing (Ethan, 1 January 2027).
  // The figure (11 December 2026, review of #888): the day with the most places at low risk, and "more than any other
  // day" only when that is true; days that tie are named after "also". With none at low risk within reach on any day the
  // figure names no day: it says so, then the nearest place at low risk out to FAR_MILES with its day, or that there is none.
  const most = D.days.find(d => d.date === D.most), dayNm = d => P.headDay(d) === 'today' ? 'Today' : P.weekday(d);
  const places = n => `${n} place${n === 1 ? '' : 's'}`, f = D.farther, none = !D.days.some(d => d.n);
  const fig = most ? `${esc(P.headDay(most.date) === 'today' ? 'Best today' : `Best on ${dayNm(most.date)}`)}<small>${most.low} of ${places(most.n)} at low risk, ${D.also.length ? `also ${esc(P.list(D.also.map(dayNm)))}` : 'more than any other day'}</small>`
    : none ? `No daily level<small>at any listed place in reach</small>` : `None at low risk<small>on any of the next ${D.days.length} days</small>`;   // the tile's name above says within how many miles
  const farther = most || D.miles >= D.far ? '' : f ? `<p class="dn-far">Nearest at low risk: <a href="${link({ id: f.place.id, day: f.date })}">${esc(f.place.name)}</a>${away(f.place)}, ${esc(dayWord(f.date))}.</p>`
    : `<p class="dn-far">No listed place within ${D.far} miles is at low risk on any of these days either.</p>`;
  const row = d => { const on = d.date === day, p = d.place, isToday = P.headDay(d.date) === 'today';
    return `<li class="dn-day${on ? ' on' : ''}${d.date === D.most ? ' most' : ''}"><a class="dn-when" href="${dayHref(d.date)}" data-day="${d.date}"${on ? ' aria-current="true"' : ''} aria-label="${esc(daySaid(d.date))}: show the list">`
      + `<b>${esc(P.tabName(d.date))}</b>${isToday ? '' : ` ${new Date(d.date + 'T12:00:00').getDate()}`}</a>`
      + `<span class="dn-bar" aria-hidden="true">${runs(d.marks).map(([c, k]) => `<i class="${c}" style="flex-grow:${k}"></i>`).join('')}</span>`
      + `<span class="dn-n">${d.low ? `<b>${d.low}</b> of ${d.n} at low risk` : d.n ? `None of ${d.n} at low risk` : 'No daily level'}</span>`
      + (p ? `<span class="dn-first">${d.beyond ? 'Nearest at low risk: ' : ''}<a href="${link({ id: p.id, day: d.date })}">${esc(p.name)}</a>${away(p)}${d.weather ? `<span class="dn-wx">${esc(d.weather)}</span>` : ''}</span>` : '')
      + '</li>'; };
  return `<section class="block daysnear" aria-labelledby="dn-h"><h2 id="dn-h" class="fig-k">${o.title ? esc(o.title) : `Within ${D.miles} miles of ${esc(name)}`}</h2>
    <p class="fig">${fig}</p>${farther}<ol class="dn-days">${D.days.map(row).join('')}</ol>
    <p class="meta">${o.distances === false ? '' : 'Miles in a straight line. '}Low risk is the forecast for sewage pollution, not a safety check.${D.plain ? ` ${D.plain === 1 ? 'One place in reach has' : `${D.plain} places in reach have`} no daily forecast and ${D.plain === 1 ? 'is' : 'are'} not counted.` : ''}</p></section>`;
}
// The official waters by an area's places, under them: each said with the place it is nearest, and no level.
function areaOfficialHtml(places) {
  // water/index.json is read the first time it is wanted, and this part alone is filled when it arrives.
  if (!WATERS) wantWaters(() => { const el = document.getElementById('area-official'); if (el) el.innerHTML = areaOfficialRows(places); });
  return `<div id="area-official">${WATERS ? areaOfficialRows(places) : ''}</div>`;
}
function areaOfficialRows(places) {
  const { rows, count } = P.watersByPlaces(WATERS.waters, places);
  return !count ? '' : `<section class="block outside"><h2>Bathing waters nearby with no pollution forecast</h2>
    <p class="sec-lede">${count === 1 ? 'One' : count} within 10 miles of a place above${count > rows.length ? `, the nearest ${rows.length} here` : ''}. Miles in a straight line.</p>
    <ul class="outside-list">${rows.map(w => `<li><a href="water/${encodeURIComponent(w.id)}/">${esc(w.name)}</a> <span class="meta">${esc(w.where)} · ${esc(P.milesSaid(w.km, w.dir))} of ${esc(w.by)}</span></li>`).join('')}</ul>
    <p class="meta">No level for these. Each page shows what the official source publishes, with dates.</p></section>`;
}
// River pages the search found (model.js, riversNamed and riversNear), as plain rows. No level: the page has them.
const riverLine = r => `${Math.round(r.km) || 1} km of river · ${r.overflows} storm overflow${r.overflows === 1 ? '' : 's'}`;
const riverSection = (head, list, cls = '') => !list.length ? '' : `<section class="block outside river-found${cls}"><h2>${esc(head)}</h2><ul class="outside-list">${list.map(r =>
  `<li><a href="river/${encodeURIComponent(r.slug)}/">${esc(r.title)}</a> <span class="meta">${riverLine(r)}</span></li>`).join('')}</ul><p class="meta">A river's page shows the whole river: recent sewage spills and the five-day risk along it.</p></section>`;
// The list of river pages, read with the first search. Without it the search is as it was.
let riversAsked = null;
function wantRivers() {
  return riversAsked = riversAsked || loadJson('river/find.json').catch(() => ({ rivers: [] })).then(d => (RIVER_LIST = d));
}
// Where a search can go when nothing matched.
const searchOn = () => `<p class="meta search-on"><a href="river/">Every river</a> · <a href="${link({ view: 'map' })}">Tap any river or lake on the map</a> · <a href="feedback.html?type=spot">Ask for a place to be added</a></p>`;
// Everything under the day control: what was searched for, or a picked area, or the first look.
function resultsHtml(day) {
  const q = (route.q || '').trim(); let out = '';
  if (here && q.length < 2) out += daysNearHtml(here, 'where you are', day);
  if (here) { out += `<section class="block"><h2>Nearest to you</h2>${foundRows(P.nearest(DATA.spots, here, day, 6), day)}<p class="meta">Miles in a straight line.</p></section>`;
    // And the bathing waters outside the forecast near you, as a search for a town lists them: above the forecast
    // places when one is the nearer. Read the first time a position is used.
    wantWaters(() => { const box = document.getElementById('results'); if (box && route.view !== 'map') box.innerHTML = homeResults(); });
    const near = WATERS ? P.watersNear(WATERS.waters, here, 15, 5) : [];
    if (near.length) { const sec = `<section class="block outside"><h2>Bathing waters${P.hasVenue(near) ? ` and ${P.extraWord(near)}` : ''} near you with no pollution forecast</h2>${outsideList(near, 'you')}</section>`;
      const first = P.nearest(DATA.spots, here, day, 1)[0]; out = first && near[0].km < first.km ? sec + out : out + sec; } }
  if (q.length >= 2) {
    // Text that names a town whole matches place names by whole words (model.js, findSpots): "York" is the town, not
    // the Yorkshire places. Until the towns file is read, word starts.
    const found = P.rankSpots(P.findSpots(DATA.spots, q, PLACES ? P.townNamed(PLACES.places, q) : null), q), hits = found.slice(0, 8).map(p => P.placeRow(p, day));
    const placesHead = hits.length === 1 ? 'One place matches' : found.length > hits.length ? `${hits.length} of ${found.length} places that match` : `${hits.length} places match`;
    const placesOut = () => !hits.length ? '' : `<section class="block"><h2>${placesHead}</h2>${riverJump}${foundRows(hits, day)}${NEXT && hits.some(h => !h.restricts && WL_RANK[h.level]) ? '<p class="meta">Each risk is the forecast for sewage pollution, not a safety check.</p>' : ''}</section>`;
    const pc = P.postcodeKeys(q); let points = [];
    if (pc && POSTCODES) { const at = (pc.sector && POSTCODES.sectors[pc.sector]) || POSTCODES.districts[pc.district];
      if (at) points.push({ name: pc.sector && POSTCODES.sectors[pc.sector] ? pc.sector : pc.district, lat: at[0], lon: at[1] }); }
    // A county or a country is answered with its beaches, never as the village whose name starts the same: `county` is
    // one that is no town's name, an inland one ("Wiltshire" found Wilpshire) included.
    const coast = pc ? null : P.coastNamed(q), county = coast ? !coast.town : /[a-z]shire$/i.test(q) && !(PLACES && P.townNamed(PLACES.places, q));
    if (!points.length && PLACES && !county) points = P.findTowns(PLACES.places, q, 2, TOWNS);
    if (coast) out += `<section class="block outside"><h2>Beaches in ${esc(coast.name)}</h2><p><a class="btn primary" href="beaches/#${coast.id}">See them all</a></p><p class="meta">By name, with today's waves. SwimSignal makes no pollution forecast for beaches.</p></section>`;
    // River pages by name, and those through a town or a postcode found. They come after the places, whatever is typed:
    // an order that turned on the name being typed whole swapped the two lists on the last letter of "river ouse".
    const named = pc ? [] : P.riversNamed(RIVER_LIST, q, PLACES && PLACES.places).slice(0, 8);
    const namedOut = riverSection(named.length === 1 ? 'The river' : 'Rivers', named);
    // More than two places put the rivers below the screen on a phone: their pages are linked over the places too.
    const riverJump = !named.length || hits.length < 3 ? '' : `<p class="meta river-jump">Whole ${named.length === 1 ? 'river' : 'rivers'}: ${named.slice(0, 3).map(r => `<a href="river/${encodeURIComponent(r.slug)}/">${esc(r.title)}</a>`).join(', ')}${named.length > 3 ? ` and ${named.length - 3} more below` : ''}</p>`;
    const seenRivers = new Set(named.map(r => r.slug));
    let riversOut = '';
    // A town only guessed from the start of what was typed ("Foss" as Fosse Park) adds no rivers beside a river's name.
    for (const t of named.length && !P.townNamed(PLACES && PLACES.places, q) && !pc ? [] : points) { const list = P.riversNear(RIVER_LIST, t).filter(r => !seenRivers.has(r.slug)); for (const r of list) seenRivers.add(r.slug);
      riversOut += riverSection(`Rivers at ${t.name}`, list, ' near-rivers'); }
    out += placesOut() + namedOut;
    out += riversOut;
    const shown = new Set(hits.map(p => p.id));
    let nearOut = points.length ? daysNearHtml(points[0], points[0].name, day) : '';
    // "Near" stops at the reach the days near a town use: Tenby listed a river 58 miles off as near it (1 January 2027).
    // Past it the nearest place is named with its distance, and no more.
    const reach = P.FAR_MILES * 1.609344;
    for (const t of points) {
      const [first] = P.nearest(DATA.spots, t, day, 1);
      if (first && first.km > reach) { nearOut += `<section class="block"><h2>Near ${esc(t.name)}</h2><p class="meta">No listed river or lake spot is within ${P.FAR_MILES} miles. The nearest is <a href="${link({ id: first.id, day })}">${esc(first.name)}</a>, ${esc(first.said)}.</p></section>`; continue; }
      const list = P.nearest(DATA.spots.filter(p => !shown.has(p.id)), t, day, 5).filter(p => p.km <= reach);
      if (list.length) nearOut += `<section class="block"><h2>Near ${esc(t.name)}</h2>${foundRows(list, day)}<p class="meta">Miles in a straight line from ${esc(t.name)}.</p></section>`;
    }
    // Bathing waters outside the forecast (water/<id>/, water_pages.py): the ones whose name matches, then the nearest
    // to each town or postcode found, within 15 miles. A beach typed here used to find nothing, and a seaside town
    // found only river places miles inland. Plain links under their own heading, with no level and no level's
    // colour, since SwimSignal gives these waters none.
    const outside = pc || !WATERS || (coast && county) ? [] : P.findWaters(WATERS.waters, q);   // a postcode is no water's name
    for (const t of WATERS ? points : []) for (const w of P.watersNear(WATERS.waters, t)) if (outside.length < 8 && !outside.some(o => o.id === w.id)) outside.push({ ...w, from: t.name });
    // The waters go above the forecast places near a town when one of them is the nearer: Bude's beaches are under a
    // mile from Bude and the nearest forecast place is 24 miles inland.
    const km = l => Math.min(Infinity, ...l.map(x => x.km).filter(Number.isFinite));
    // A water found by its name has no distance yet. Where all the nearest ones carry the town's name, as Margate's four
    // do, none had one, and the river places went above them.
    const away = w => { if (w.from) return w; const at = WATERS.waters.find(x => x[1] === w.id); return at && isNum(at[3]) && isNum(at[4]) ? { km: P.kmBetween(points[0], { lat: at[3], lon: at[4] }) } : w; };
    // Only the waters by the first town, or whose name matched, are measured against it: another town's beaches are
    // not nearer to this one.
    const first = points.length && km(outside.filter(w => !w.from || w.from === points[0].name).map(away)) < km(P.nearest(DATA.spots, points[0], day, 1));
    const outsideOut = !outside.length ? '' : `<section class="block outside"><h2>${P.hasVenue(outside) ? `Bathing waters and ${P.extraWord(outside)} with no pollution forecast` : 'Bathing waters with no pollution forecast'}</h2><ul class="outside-list">${outside.map(w =>
      `<li><a href="water/${encodeURIComponent(w.id)}/">${esc(w.name)}</a> <span class="meta">${esc(w.where)}${w.from ? ` · ${esc(P.milesSaid(w.km, w.dir))} of ${esc(w.from)}` : ''}</span>${seaLine(w.id, day)}</li>`).join('')}</ul>
      <p class="meta">No pollution level for these. ${P.hasVenue(outside) ? `A bathing water's page shows what the official source publishes, with dates. ${P.extraPage(outside)}` : 'Each page shows what the official source publishes, with dates.'}</p>${seaNote(outside.map(w => w.id), day)}</section>`;
    out += first ? outsideOut + nearOut : nearOut + outsideOut;
    // A postcode that is not in the file (Northern Ireland's are not) is said as that, in the live page's words.
    if (!hits.length && !points.length && !outside.length && !named.length && !(coast && county)) {
      // Nothing above: the wider search (placesearch.js) reads misspellings and "lakes near Kendal". It is read the
      // first time it is needed. What the search above finds is left as it is.
      const loaded = !!(pc ? POSTCODES : PLACES), wider = county ? '' : loaded ? widerHtml(q, day) : null;
      out += wider ? wider : `<p class="none">${wider === null ? 'Looking…' : pc ? `No postcode found for “${esc(q)}”: type a town, a village or a river.`
        : `Nothing found for “${esc(q)}”. Try a river, a lake, a town or the first half of a postcode.`}</p>${wider === null ? '' : searchOn() + COVERAGE_LINE}`;
    }
    return out;
  }
  if (route.area) {
    const ps = DATA.spots.filter(p => p.area === route.area);
    // Its days (11 December 2026): the days-near tile over the area's own places, from its middle, with no distances.
    const mid = ps.length ? { lat: ps.reduce((a, p) => a + p.lat, 0) / ps.length, lon: ps.reduce((a, p) => a + p.lon, 0) / ps.length } : null;
    if (ps.length) return `${daysNearHtml(mid, route.area, day, { spots: ps, miles: Infinity, title: `In ${route.area}`, distances: false, dayHref: d => link({ area: route.area, day: d }) })}<section class="area-page">
      ${areaWaters(P.waters(ps, day)).map(w => `<div class="water${w.ordered ? ' ordered' : ''}">${w.rows.length > 1 && w.name ? `<h3>${esc(w.name)}${w.ordered ? ' <span class="meta">from the top of the river down</span>' : ''}</h3>` : ''}${rows(w.rows.map(r => ({ ...r, area: '' })), day)}</div>`).join('')}</section>${areaOfficialHtml(ps)}`;
  }
  const mine = knownSaved().map(spotOf);
  // With the briefing over the page the same places are its cards, so the rows are for another day picked only.
  if (mine.length && !briefShown()) out += `<section class="block"><h2>Your places</h2>${rows(mine.slice(0, 6).map(p => P.placeRow(p, day)), day)}<p class="meta"><a href="${link({ view: 'saved', day })}">${mine.length > 6 ? `All ${mine.length} saved places` : 'Saved places'} and alerts</a></p></section>`;
  const used = [];
  out += `<section class="block"><h2>${mine.length || here ? 'Every area' : 'Or pick an area'}</h2><ul class="areas">${P.areas(DATA.spots, day).map((a, i) => {
    const id = (AREA_PHOTO[a.name] && a.ids.includes(AREA_PHOTO[a.name]) && photoOf(AREA_PHOTO[a.name]) ? AREA_PHOTO[a.name] : '')
      || a.ids.find(i => photoOf(i) && photoOf(i).w / photoOf(i).h >= 1.3) || a.ids.find(photoOf), p = id && photoOf(id);
    if (p) used.push([id, p]);
    // The first row's photos are on the first screen and the largest thing painted there (Lighthouse's LCP element on a
    // phone): loading="lazy" held them back until layout, 2.4 s of a 5.1 s LCP on 15 Dec 2026. A row is two on a phone
    // and four from 1,120 px, so the first four load at once and the first two ask to come first; the rest stay lazy.
    return `<li><a class="area" href="${link({ area: a.name, day })}">${p ? `<img src="guides/photos/${encodeURIComponent(p.file)}" width="${p.w}" height="${p.h}" alt=""${i < 2 ? ' fetchpriority="high"' : i < 4 ? '' : ' loading="lazy"'} decoding="async">` : `<span class="noimg">${IC.water}</span>`}
      <span class="area-name">${esc(a.name)}</span><span class="area-n">${areaCount(a, day)}</span></a></li>`; }).join('')}</ul>
    <details class="credits"><summary>Photo credits</summary><ul>${used.map(([id, p]) => `<li>${esc(spotOf(id).name)}: ${credit(p)}</li>`).join('')}</ul><p>Older photos, each of one day. The place may have changed.</p></details></section>`;
  return out;
}
const loadJson = async path => { const r = await fetch(path); if (!r.ok) throw new Error(`${path}: ${r.status}`); return r.json(); };
// The wider search, asked for only when the search finds nothing (docs/LOCATION-SEARCH-2026-12.md): its script and the
// files it reads, once. FINDER is false where they could not be read, and the page says it found nothing.
let FINDER = null, finderAsked = null;
function wantFinder(then) {
  if (FINDER !== null) return;
  finderAsked = finderAsked || (async () => {
    await new Promise((ok, no) => { const sc = document.createElement('script'); sc.src = 'placesearch.js'; sc.onload = ok; sc.onerror = no; document.head.appendChild(sc); });
    const read = path => loadJson(path).catch(() => ({}));   // a file not read leaves the rest working
    const [places, scotland, postcodes, features, waters] = await Promise.all(['data/places.json', 'data/places_scotland.json', 'data/postcodes.json', 'data/waters.json', 'water/index.json'].map(read));
    FINDER = window.PlaceSearch.createSearch({ spots: DATA.spots, waters: waters.waters, places: [...(places.places || []), ...(scotland.places || [])],
      features: features.waters, postcodes: postcodes.districts ? postcodes : null });
  })().catch(() => { FINDER = false; });
  finderAsked.then(then);
}
// What the wider search finds, as the rows and lists the page already draws: null while it is being read, '' for
// nothing. Its order is by name and distance; a level or a notice never moves a result.
function widerHtml(q, day) {
  if (FINDER === null) { wantFinder(() => { const box = document.getElementById('results'); if (box && (route.q || '').trim() === q) box.innerHTML = homeResults(); }); return null; }
  if (!FINDER) return '';
  const r = FINDER.search(q, { limit: 8, here });
  if (r.intent === 'need-location') return '<p class="none">To search around you, press “Near me”.</p>';
  if (!r.results.length) return '';
  const at = r.place && Number.isFinite(r.place.lat) ? r.place : null;
  const name = at ? String(at.name).split(',')[0] : '';
  const of = type => r.results.filter(x => x.type === type);
  // The wider search goes out as far as it must to find three places, so its "Near" needs the same check.
  const far = !!at && of('forecast').length > 0 && of('forecast').every(x => { const s = spotOf(x.id); return s && P.kmBetween(at, s) > P.FAR_MILES * 1.609344; });
  const head = !at ? (r.area ? `In ${r.area}` : 'No exact match. Closest:') : far ? `Nearest to ${name}, all over ${P.FAR_MILES} miles away` : r.intent === 'named-near' ? `Nearest to ${name}` : `Near ${name}`;
  const spots = of('forecast').map(x => spotOf(x.id)).filter(Boolean).map(s => P.placeRow(s, day, at));
  const official = of('official').map(x => `<li><a href="water/${encodeURIComponent(x.id)}/">${esc(x.name)}</a> <span class="meta">${esc(x.area)}${at ? ` · ${esc(P.milesSaid(P.kmBetween(at, x), P.compass(at, x)))}` : ''}</span></li>`).join('');
  const paged = x => { const c = P.riversNamed(RIVER_LIST, x.name).filter(r => r.name.toLowerCase() === x.name.toLowerCase());
    return isNum(x.lat) ? c.map(r => [P.riverKm(r, x), r]).sort((a, b) => a[0] - b[0]).filter(y => y[0] < 15).map(y => y[1])[0] : c[0]; };
  const water = of('map').map(x => { const r = paged(x); return r ? `<li><a href="river/${encodeURIComponent(r.slug)}/">${esc(r.title)}</a> <span class="meta">${riverLine(r)}</span></li>`
    : `<li><a href="${link({ view: 'map', day })}">${esc(x.name)}</a> <span class="meta">${x.from ? `near ${esc(x.from)} · ` : ''}no listed place: on the map, tap the water for its forecast</span></li>`; }).join('');
  const part = { forecast: spots.length ? `<section class="block"><h2>${esc(head)}</h2>${foundRows(spots, day)}${at ? `<p class="meta">Miles in a straight line from ${esc(name)}.</p>` : ''}</section>` : '',
    official: official ? `<section class="block outside"><h2>Bathing waters with no pollution forecast</h2><ul class="outside-list">${official}</ul><p class="meta">No level for these. Each page shows what the official source publishes, with dates.</p></section>` : '',
    map: water ? `<section class="block outside"><h2>Rivers and lakes</h2><ul class="outside-list">${water}</ul></section>` : '' };
  return [...new Set(r.results.map(x => x.type))].map(t => part[t] || '').join('');   // the nearer or closer kind first
}
// The towns or the postcodes, read the first time one is searched for, then the results drawn again with them. A
// search that arrives in the address (a link, or Back from a place) needs them as much as one being typed.
// One read of each kind at a time: every letter typed while the towns file was arriving asked for it again.
const nearAsked = {};
async function loadNear(v) {
  const pc = !!P.postcodeKeys(v) || (typeof looksLikePostcode === 'function' && looksLikePostcode(v));
  if (String(v).trim().length < 2) return;
  const rivers = wantRivers();
  if (pc ? POSTCODES : PLACES) return rivers;
  const kind = pc ? 'postcode' : 'town';
  nearAsked[kind] = nearAsked[kind] || (async () => {
    try {
      // With either, the bathing waters outside the forecast, read once. That file failing leaves the rest working.
      const waters = WATERS ? Promise.resolve(WATERS) : loadJson('water/index.json').then(outsideDoc).catch(() => ({ waters: [] }));
      if (pc) [POSTCODES, WATERS] = await Promise.all([loadJson('data/postcodes.json'), waters]);
      else [PLACES, WATERS, TOWNS] = await Promise.all([loadJson('data/places.json'), waters, TOWNS || loadJson('preview/towns.json').catch(() => null)]);
    } catch (e) { PLACES = PLACES || { places: [] }; POSTCODES = POSTCODES || { sectors: {}, districts: {} }; }
  })();
  await nearAsked[kind];
  await rivers;
}
async function nearWords(v) {
  if (v.trim().length < 2 || ((P.postcodeKeys(v) ? POSTCODES : PLACES) && RIVER_LIST)) return;
  await loadNear(v);
  const again = document.getElementById('results'); if (again && route.screen === 'find' && !route.view && (route.q || '') === v) again.innerHTML = homeResults();
  hearFound(v);
}
function typed(v) {
  if (!DATA) return;   // typed on a built page before the forecast is read: start() searches for it then
  route.q = v; route.area = '';
  history.replaceState(null, '', link(route));
  const box = document.getElementById('results'); if (box) box.innerHTML = homeResults();
  const tally = app.querySelector('.tally'); if (tally) tally.hidden = !!v;   // the count of every place is not about a search
  const main = document.getElementById('main'); if (main) main.classList.toggle('has-q', !!v);
  hearFound(v); nearWords(v);
}
// What a search found, for a screen reader: the results change under the box with nothing else to say so. Said once the
// typing has stopped, from the headings drawn, so it cannot differ from what is on the page.
let hearTimer = 0;
const foundSaid = box => {
  const none = box.querySelector('.none'); if (none) return none.textContent.trim();
  const heads = [...box.querySelectorAll('h2')].map(h => h.textContent.trim()), first = box.querySelector(FOUND[0][1].replace(/#results /g, ''));
  const name = first && (first.querySelector('b') || first).textContent.trim();
  return heads.length ? `${heads.join('. ')}.${name ? ` First: ${name}.` : ''}` : '';
};
function hearFound(v) {
  if ((route.q || '') !== v) return;   // the towns arriving for an earlier letter must not cancel the word now in the box
  clearTimeout(hearTimer); if (v.trim().length < 2) return;
  hearTimer = setTimeout(() => { const box = document.getElementById('results');
    if (!box || route.screen !== 'find' || route.view || (route.q || '') !== v) return;
    const t = foundSaid(box); if (t && t !== 'Looking…') say(t); }, 900);
}
function locate(after) {
  const note = t => { hereNote = t; const n = document.getElementById('here-note'); if (n) n.textContent = t; };
  if (!navigator.geolocation) { note('This browser cannot give a location. Type a town or postcode instead.'); return; }
  note('Asking this browser where you are…');
  navigator.geolocation.getCurrentPosition(p => { here = { lat: p.coords.latitude, lon: p.coords.longitude }; hereNote = 'Using where you are. It stays in this browser.'; after(); },
    () => note('No location was given. Type a town or postcode instead.'), { maximumAge: 600000, timeout: 15000 });
}

// The bathing waters outside the forecast (water/index.json), asked for once when a position or a place needs them.
// A water that is a forecast place (the Scotland trial's three SEPA waters) is left out: it is shown as that place.
const outsideDoc = d => ({ waters: P.outsideWaters(d && Array.isArray(d.waters) ? d.waters : [], DATA && DATA.spots), waves: (d && d.waves) || null, poor: (d && d.poor) || {} });
// A beach's waves on the day shown, beside its name wherever it is listed (docs/DESIGN.md, "Beaches through the site"),
// and the one line that says what the figure is. No order, colour or word here says which beach is better.
// Before it, a rating of Poor with its year (water_pages.index, "poor"): official advice against bathing goes with it.
const poorLine = id => { const y = WATERS && WATERS.poor && WATERS.poor[id]; return y ? `<span class="sea-w">Rated Poor in ${esc(y)}</span>` : ''; };
const seaLine = (id, day, next) => poorLine(id) + waveLine(id, day, next);
const waveLine = (id, day, next) => { const at = d => WATERS && d ? P.seaWaves(WATERS.waves, id, d) : null, m = at(day), n = at(next);
  return m === null ? '' : `<span class="sea-w">${esc(P.seaSaid(m))} ${esc(dayWord(day))}${n === null ? '' : `, ${n < 0.05 ? 'hardly any' : `${n.toFixed(1)} m`} ${esc(dayWord(next))}`}</span>`; };
const seaNote = (ids, day) => WATERS && ids.some(id => P.seaWaves(WATERS.waves, id, day) !== null) ? `<p class="meta">Wave height is a forecast for open water off the beach, at its highest between 07:00 and 19:00. It is not advice on whether to swim. Generated using E.U. Copernicus Marine Service Information; <a href="https://doi.org/10.48670/moi-00055">doi.org/10.48670/moi-00055</a>.</p>` : '';
// Saved bathing waters (their own pages' Save button, water_pages.SAVE_SCRIPT): [[id, name], ...], apart from the saved
// spots, which the alert service is told of. These have no forecast, so no alert and no level.
const WATERS_KEY = 'swimsignal.waters';
const savedWaters = () => { try { const v = JSON.parse(stored(WATERS_KEY) || '[]'); return Array.isArray(v) ? v.filter(x => Array.isArray(x) && typeof x[0] === 'string' && /^[A-Za-z0-9_-]+$/.test(x[0])).map(x => [x[0], String(x[1] || 'Bathing water')]) : []; } catch (e) { return []; } };
const keepWater = (id, name) => { const all = savedWaters(), on = all.some(x => x[0] === id);
  try { localStorage.setItem(WATERS_KEY, JSON.stringify(on ? all.filter(x => x[0] !== id) : [...all, [id, name]])); return on ? 'removed' : 'saved'; } catch (e) { return 'not kept'; } };
function savedWatersHtml(day, remove = true) {
  const mine = savedWaters(); if (!mine.length) return '';
  wantWaters(() => { const el = document.getElementById('your-waters'); if (el) el.outerHTML = savedWatersHtml(day, remove); });
  const next = dates()[dates().indexOf(day) + 1], row = ([id, name]) => { const w = WATERS && WATERS.waters.find(x => x[1] === id);
    return `<li><span class="sea-n"><a href="water/${encodeURIComponent(id)}/">${esc(w ? w[0] : name)}</a>${w ? ` <span class="meta">${esc(w[2])}</span>` : ''}${seaLine(id, day, next)}</span>${remove ? `<button type="button" class="nx-keep" data-do="water-save" data-id="${esc(id)}" data-name="${esc(name)}" aria-label="Remove ${esc(name)} from your saved places">${IC.save}</button>` : ''}</li>`; };
  const extra = WATERS ? WATERS.waters.filter(w => P.isExtra(w) && mine.some(([id]) => id === w[1])) : [], venue = extra.length > 0, paid = extra.every(w => w[5] === 'venue');
  return `<section class="nx-sec your-waters" id="your-waters" aria-labelledby="yw-h"><h2 id="yw-h" tabindex="-1">${venue ? `Your beaches, bathing waters and ${paid ? 'venues' : 'other places'}` : 'Your beaches and bathing waters'}</h2>
    <ul class="outside-list">${mine.map(row).join('')}</ul>${seaNote(mine.map(x => x[0]), day)}
    ${COMPARE && !remove ? `<p><a href="${link({ view: 'saved' })}">Compare them day by day</a></p>` : ''}
    <p class="meta">SwimSignal makes no pollution forecast for these, so they have no level and no alerts. ${venue ? `A bathing water's page has the official record. ${paid ? "A paid venue's page says" : 'The other pages say'} what to know before you go.` : 'Each page has the official record.'}</p></section>`;
}
let watersAsked = false;
const watersThen = new Set();   // Home and the map can both be waiting for the one read
function wantWaters(then) {
  if (WATERS) return; watersThen.add(then); if (watersAsked) return; watersAsked = true;
  loadJson('water/index.json').then(d => { WATERS = outsideDoc(d); for (const f of watersThen) f(); watersThen.clear(); }).catch(() => { watersAsked = false; watersThen.clear(); });
}
// Them as a list: plain links, the country and how far, with no level and no level's colour (docs/DESIGN.md, 4 Dec 2026).
const outsideList = (ws, from, day = homeDay()) => `<ul class="outside-list">${ws.map(w => `<li><a href="water/${encodeURIComponent(w.id)}/">${esc(w.name)}</a> <span class="meta">${esc(w.where)} · ${esc(P.milesSaid(w.km, w.dir))}${from ? ` of ${esc(from)}` : ''}</span>${seaLine(w.id, day)}</li>`).join('')}</ul>
  ${seaNote(ws.map(w => w.id), day)}<p class="meta">No pollution level for these. ${P.hasVenue(ws) ? `A bathing water's page shows what the official source publishes, with dates. ${P.extraPage(ws)}` : 'Each page shows what the official source publishes, with dates.'}</p>`;

// ------------------------------------------------------------------------------------------------ the map
const TOUCH = matchMedia('(pointer: coarse)').matches;
// Focus given back to a control the page has just redrawn. On an iPhone, focusing a list opens it, so the day and hour
// lists opened again by themselves after each choice and covered the answer (Safari, iOS 27.3, 22 December 2026). On a
// touch screen a list's label takes the focus instead, which keeps a screen reader's place and opens nothing.
function refocus(el) {
  const label = TOUCH && el.matches('select') && el.closest('label');
  if (label) { label.tabIndex = -1; label.style.outline = 'none'; }
  (label || el).focus({ preventScroll: true });
}
const KEYS = [['lv-low', 'Low'], ['lv-moderate', 'Moderate'], ['lv-high', 'High'], ['lv-veryhigh', 'Very high'], ['lv-clear', 'No monitored overflow found upstream'], ['lv-none', 'No level']];
function mapCardHtml(day) {
  // A bathing water outside the forecast ('water:<id>', map.js): its name, where it is and the link to its page.
  // No row, no level and no level's colour.
  const w = typeof mapPick === 'string' && mapPick.startsWith('water:') && WATERS ? WATERS.waters.find(x => 'water:' + x[1] === mapPick) : null;
  if (w) return `<div class="picked outside-pick"><p class="has-x"><span><a href="water/${encodeURIComponent(w[1])}/">${esc(w[0])}</a><br><span class="meta">${waterWord(w)} in ${esc(w[2])} · not forecast by SwimSignal. ${P.isExtra(w) ? 'Its page says what to know before you go.' : 'Its page shows what the official source publishes, with dates.'}</span></span><button type="button" class="x" data-do="map-close" aria-label="Close ${esc(w[0])}">${IC.x}</button></p></div>`;
  const s = mapPick && spotOf(mapPick);
  return s ? `<div class="picked"><ul class="rows"><li class="has-x">${rowLink(P.placeRow(s, day, here), day)}<button type="button" class="x" data-do="map-close" aria-label="Close ${esc(s.name)}">${IC.x}</button></li></ul></div>`
    : `<p class="meta map-tip" id="map-tip" role="status">${esc(mapSaid || `${TOUCH ? 'Tap' : 'Click'} a place for its forecast ${dayWord(day)}${typeof AnyPoint === 'object' ? ', or any river or lake' : ''}.`)}</p>`;
}
function mapViewHtml() {
  const day = homeDay();
  return `${bar()}<main id="main" class="home view-map">
    <h1 id="title" class="sr" tabindex="-1">Map</h1>
    ${stale()}
    <div class="home-body">
      ${dayTabsHtml(plainTabs(), day, 'Day shown', d => link({ view: 'map', day: d }))}
      <div class="mapbox"><div class="map-slot" id="home-map"><p class="meta map-wait">Reading the map…</p></div></div>
      <div class="map-side"><div id="map-card" aria-live="polite">${mapCardHtml(day)}</div>
      <p class="mapkey"><b>Pollution risk ${esc(dayWord(day))}</b>${KEYS.map(([c, w]) => `<span><i class="${c}"></i>${w}</span>`).join('')}<span><i class="adv"></i>Ringed: an official notice</span><span><i class="outside"></i>Small ring: a bathing water SwimSignal does not forecast</span></p>
      <p class="mapkey ovkey" id="ovkey" hidden><b>Sewage overflows</b><span><i class="ov-spill"></i>Discharging</span><span><i class="ov-quiet"></i>Not discharging</span><span><i class="ov-unknown"></i>No current reading</span><span class="ov-n"></span></p>
      <p class="meta" id="here-note">${esc(hereNote)}</p>
      <p class="meta">The map shows the ${DATA.spots.length} listed places${WATERS && WATERS.waters.length ? ` and ${WATERS.waters.length} bathing waters outside the forecast` : ''}. <a href="${link({ day })}">The same places as a list</a>. A river or lake that is not listed has a forecast too: zoom in and ${TOUCH ? 'tap' : 'click'} the water. Zoomed in, the map also shows each monitored sewage overflow and whether it is discharging.</p></div>
    </div>
    ${foot()}
  </main>${tabbar()}`;
}
// The map never moves to where you are (docs/DESIGN.md, 17 Nov 2026): its images would tell the tile provider. It has no
// "Near me"; the list's Near me and Plan a swim answer that, and the privacy page says neither moves the map.
let mapSaid = '', mapAt = '';
// A tap on the map that is on no listed place: a river or lake to forecast. Further out than this a pixel is half a
// kilometre or more and only the big rivers are drawn, so the map zooms in on the tap and asks again (anypoint.js,
// POINT_ZOOM and CLOSER, the live map's own rule).
function tapWater(lat, lon, zoom) {
  if (typeof AnyPoint !== 'object') return;
  const need = AnyPoint.POINT_ZOOM || 9;
  // A tap on the open sea zoomed in on nothing but blue, with no way back but the buttons (25 December 2026). Nowhere in
  // England or Wales is 60 km from a place or a bathing water, so past that the map stays and says so.
  if (zoom < need && WATERS && WATERS.waters.length && ![...DATA.spots.map(s => [s.lat, s.lon]), ...WATERS.waters.map(w => [w[3], w[4]])].some(([a, b]) => isNum(a) && P.kmBetween({ lat, lon }, { lat: a, lon: b }) < 60)) {
    mapSaid = `Nothing is listed near there. ${TOUCH ? 'Tap' : 'Click'} nearer a place, a beach or a river.`;
    const said = document.getElementById('map-tip'); if (said) said.textContent = mapSaid; return; }
  if (zoom < need) { window.PVMap.homeTo({ lat, lon }, need + 2); mapSaid = `Zoomed in. Now ${TOUCH ? 'tap' : 'click'} a river or lake for its forecast.`;
    const said = document.getElementById('map-tip'); if (said) said.textContent = mapSaid; return; }
  const pt = P.pointOf(`${lat.toFixed(5)},${lon.toFixed(5)}`), tip = document.getElementById('map-tip');
  if (!pt) { mapSaid = 'That point is outside Britain and Ireland, so there is no forecast to work out for it.'; if (tip) tip.textContent = mapSaid; return; }
  mapSaid = '';
  leftAt.set(location.pathname + location.search, { y: window.scrollY, href: '' });
  history.pushState(null, '', link({ id: pt.id, day: route.day })); draw({ focus: true });
}
function mountHomeMap() {
  const slot = document.getElementById('home-map'); if (!slot) return;
  const day = homeDay(), points = P.mapPoints(DATA.spots, day);
  // The bathing waters outside the forecast (water/index.json, 60 kB), read once the map is up, then drawn under
  // the places. Without the file the map is as it was.
  const waters = () => WATERS ? WATERS.waters.filter(w => Number.isFinite(w[3]) && Number.isFinite(w[4])).map(w => ({ id: w[1], name: w[0], lat: w[3], lon: w[4] })) : [];
  // The overflows in view once zoomed in (map.js, homeOverflows), in the words Upstream uses for one. Their key and
  // their count are written under the map only while any are drawn.
  const ov = { mark: p => P.markOf(p, now()), said: p => [overflowNames(p).plain, P.statusLine(p, now()), companyName(p.company)],
    // An overflow with a record page: the places it is counted at and the record (model.js, overflowLinks).
    links: p => P.overflowLinks(p, DATA.spots, s => link({ id: s.id, day })),
    markNow: p => P.mapMark(p, now()), saidNow: p => [overflowNames(p).plain, P.mapLine(p, now()), companyName(p.company)],
    // Zoomed in (n): the overflows in view, by their marks. Further out (all): the country's count at the build's poll.
    shown: (n, all) => { const el = document.getElementById('ovkey'); if (!el) return; const total = n ? n.spilling + n.quiet + n.unknown : 0;
      el.hidden = !total && !all; el.classList.toggle('far', !total);
      if (total) el.querySelector('.ov-n').textContent = `${total} monitored overflow${total === 1 ? '' : 's'} in view, ${n.spilling} discharging.`;
      else if (all) { const at = DATA.build && DATA.build.live_feeds && Date.parse(String(DATA.build.live_feeds.polled_at).replace(' ', 'T'));
        el.querySelector('.ov-n').textContent = `${all.now ? P.num(all.now) : 'No'} overflow${all.now === 1 ? '' : 's'} discharging${Number.isFinite(all.live) ? `, of ${P.num(all.live)} with a live reading` : ''}${Number.isFinite(at) ? `, when the companies' feeds were read at ${new Date(at).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/London' })}` : ''}. Zoom in for each one's name and status.`; } } };
  const show = () => window.PVMap.home(slot, points, mapPick, pick, here, tapWater, waters(), ov);
  const pick = id => { mapPick = id; mapSaid = ''; const card = document.getElementById('map-card'); if (card) card.innerHTML = mapCardHtml(day); show().catch(() => {}); };
  // A link that names a water ("#at=", model.js parseAddress) opens the map on it, once, close enough to see what is around it.
  show().then(() => { const w = slot.querySelector('.map-wait'); if (w) w.remove(); if (route.at && mapAt !== route.at.join()) { mapAt = route.at.join(); window.PVMap.homeTo({ lat: route.at[0], lon: route.at[1] }, 12); }
    if (!WATERS) loadJson('water/index.json').then(d => { WATERS = outsideDoc(d); if (route.view === 'map' && slot.isConnected) draw(); }).catch(() => {}); })
    .catch(() => { slot.innerHTML = `<p class="none">The map could not be read just now. <a href="${link({ day })}">The same places as a list</a></p>`; });
}

// ------------------------------------------------------------------------------------------------ saved places and alerts
// The alerts' words are the live page's, word for word (index.html, alertsCard): what is sent, to whom and how to
// take it back is what makes the consent informed, and it was reviewed there. tests/site_preview.test.cjs holds
// the two together.
function alertsHtml() {
  const push = DATA.push, email = DATA.email; if (!push && !email) return '';
  // Email (DATA.email, DIPCAST_EMAIL_URL) is offered beside push, for browsers that cannot take push, as on the earlier
  // app (index.html, alertsCard), word for word; ported 1 Dec 2026. Email sends no alert for official advice.
  const what = `${push && email ? 'A notification or an email' : push ? 'A notification' : 'An email'} when one of your saved spots reaches high or very high risk, at most once a day for each, and once more if it goes from high to very high risk.`
    + (push && push.advice ? ` ${email ? 'A notification also' : 'Another'} when official advice is newly shown at one of them, also at most once a day for each.` : '')
    // Days that suit you (lists.js, suitAlert), once the build turns it on.
    + (push && push.suits === true ? ' And, where you set it on a saved place\'s page, one when a coming day there matches what suits you.' : '');
  return `<section class="alerts" id="alerts" aria-labelledby="alerts-h"><h2 id="alerts-h">Alerts</h2><p class="face">${alertsFig(push)}<span class="say">${what}</span></p>${push ? pushAlertsHtml(push, !!email) : ''}${email ? emailAlertsHtml(!!push) : ''}</section>`;
}
// Whether alerts are on in this browser, as the section's figure (docs/DESIGN.md, "Every tile leads with a figure",
// 9 December 2026); the line under it says why where they cannot be turned on.
function alertsFig(push) {
  const can = push ? window.PVAlerts.can() : null, w = push ? window.PVAlerts.where : {};
  const [fig, words] = !push ? ['By email', 1] : can === 'yes' ? [alertsOn === null ? 'Checking' : alertsOn ? 'On' : 'Off', 0]
    : can === 'blocked' ? ['Blocked in this browser', 1] : can === 'ios' ? ['In the Home Screen app only', 1]
    : can === 'inapp' ? [`Not in the ${w.inApp} app`, 1] : can === 'offline' ? ['Need the offline copy', 1] : ['Not in this browser', 1];
  const n = alertsOn ? knownSaved().length : 0;
  return `<span class="fig${words ? ' words' : ''}">${esc(fig)}${n ? `<small>for ${n === 1 ? 'one place' : `${n} places`}</small>` : ''}</span>`;
}
function pushAlertsHtml(push, email) {
  const A = window.PVAlerts, w = A.where, can = A.can(), orEmail = email ? ' Or have them by email.' : '';
  const sends = 'Turning alerts on sends your browser\'s push address and the list of your saved spots, and nothing else about you, to SwimSignal\'s alert service. Ticking the weekly note adds only that you want it. ' + (push.clears === true ? 'Asking, on a spot\'s page, to hear when it is back to low risk adds only that spot. ' : '') + (push.suits === true ? 'Setting, on a saved place\'s page, the days that suit you adds only those choices. ' : '') + (push.watch === true ? 'Turning on Watch my swims adds only what you choose there and, if you pick a wave height, the list of your saved beaches. ' : '') + 'Alerts reach you through your browser maker\'s push service (Google, Apple, Mozilla or Microsoft), encrypted so it cannot read them. '
    + 'You can turn them off here at any time, which deletes what the alert service holds. An alert can be late or not come at all, so no alert does not mean the water is clean. <a href="privacy.html">Privacy notice</a>.';
  const body = can === 'offline' ? '<p class="meta">Alerts need the offline copy, which is turned off in this browser. <a href="' + (PREVIEW ? classic('#your-data') : '#your-data') + '" data-do="to-data">Turn it back on</a> to use them.</p>'
    : can === 'blocked' ? `<p class="meta" id="alerts-blocked" tabindex="-1">Notifications are blocked for this site in your browser settings, so alerts cannot be turned on. ${esc(unblockHow(w))}${orEmail}</p>`
    : can === 'yes' ? `<p class="alerts-go"><button type="button" class="btn" data-do="alerts"${alertsOn === null ? ' disabled' : ''}>${alertsOn ? 'Turn off alerts' : 'Turn on alerts'}</button></p>`
      + `<label class="tick"><input type="checkbox" id="alerts-week"${(alertsOn ? A.weeklyOn() : weeklyWanted) ? ' checked' : ''}><span>Also a weekly note on Thursday evenings: the days with the lowest pollution risk, Friday to Monday, at each saved spot.</span></label>`
      + (alertsOn && push.watch === true ? myWatchHtml({ pick: A.watching(), beaches: A.waters().length, rivers: push.watch_rivers === true }) : '')
    : can === 'inapp' ? `<p class="meta">Alerts cannot be turned on in the ${esc(w.inApp)} app's browser. Open this page in ${esc(w.own)} (the ${esc(w.inApp)} app's menu has an option for it) and save your places there.${orEmail}</p>`
    // An iPhone's Home Screen app opens the site's own first page. Beside a preview that is the current site; once
    // these pages are the site it is this page, and the words are the live tile's.
    : can === 'ios' ? (PREVIEW ? '<p class="meta">On iPhone and iPad, alerts work only in the Home Screen app, which opens the current site and keeps its own saved places. <a href="' + classic('saved/') + '">Set them up there</a>.</p>'
      : `<p class="alerts-how">On iPhone and iPad, ${email ? 'notifications' : 'alerts'} work only in the Home Screen app: tap <b>Share</b> (it may be in the menu by the web address), then <b>Add to Home Screen</b> (it may be under View More), open SwimSignal from there and save your spots in it.${orEmail}</p>`)
    : `<p class="meta">This browser cannot show notifications from websites.${email ? ' You can have alerts by email.' : ''}</p>`;
  // The controls, or what to do where there are none, come first, then what is sent, closed. Before alerts are on, one
  // line above the button says what pressing it sends. Until 31 December 2026 the whole text stood open above the button.
  const said = `<details class="consent"><summary>What turning alerts on sends</summary><p>${sends}</p></details>`;
  const short = can === 'yes' && !alertsOn ? '<p class="meta alerts-short">Turning this on sends your browser\'s push address and your saved spots to SwimSignal\'s alert service.</p>' : '';
  return `${short}${body}${said}<p class="meta" id="alerts-msg" role="status">${esc(alertsSaid)}</p>`;
}
// The email sign-up (push/src/email.js, POST email/subscribe): the address and the saved places' ids, nothing kept in
// this browser. The words are the earlier app's (index.html, alertsCard and bindEmailAlerts). The field's name
// "website" is a trap for bots, hidden from people and from screen readers.
function emailAlertsHtml(push) {
  const sends = 'Signing up sends your email address and the list of your saved spots, and nothing else about you, to SwimSignal\'s alert service. It emails you a link to confirm, and sends nothing else until you do. '
    + 'The emails go out through an email delivery service that acts only for SwimSignal, and carry no tracking. Every email has a link to unsubscribe, which deletes your address at once. '
    + 'The alerts cover the spots saved now; to change them, sign up again. An alert can be late or not come at all, so no alert does not mean the water is clean. <a href="privacy.html#email-alerts">Privacy notice</a>.';
  return `<form class="alert-mail${push ? ' split' : ''}" id="alert-mail" novalidate><label for="alert-email">${push ? 'Or by email' : 'Your email address'}</label>`
    + '<input type="email" id="alert-email" name="email" autocomplete="email" autocapitalize="off" spellcheck="false" enterkeyhint="send" required>'
    + '<input class="hp" type="text" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">'
    + `<details class="consent"><summary>What signing up by email sends</summary><p>${sends}</p></details>`
    + `<p class="alerts-go"><button type="submit" class="btn">Email me alerts</button></p></form><p class="meta" id="alerts-mail-msg" role="status">${esc(mailSaid)}</p>`;
}
let mailSaid = '';
async function emailSignUp(f) {
  const input = f.elements.email, button = f.querySelector('button[type=submit]'), m = document.getElementById('alerts-mail-msg'), say = x => { mailSaid = x; if (m) m.textContent = x; };
  const email = input.value.trim();
  if (!email || !input.checkValidity()) { say('Enter your email address.'); input.focus(); return; }
  button.disabled = true; say('');
  try {
    const res = await fetch(DATA.email.url + 'email/subscribe', { method: 'POST', signal: AbortSignal.timeout(15000), headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, spots: knownSaved(), website: f.elements.website.value }) });
    if (res.ok) { say(`Check your inbox at ${email}: open the link in the email and press Confirm. Nothing more is sent until you do.`); input.value = ''; countAction('alerts'); }
    else if (res.status === 429) say('Too many sign-ups from this connection. Try again in an hour.');
    else { const why = (await res.text().catch(() => '')).slice(0, 120); say(why && res.status !== 404 ? `Could not sign up: ${why}.` : `Could not sign up: the alert service answered ${res.status}.`); }
  } catch (err) { say('Could not reach the alert service. Check your connection and try again.'); }
  button.disabled = false;
}
// Alerts offered where a place is saved (31 December 2026). Nothing where they are on already or cannot be had.
async function offerAlerts(into) {
  const A = window.PVAlerts, can = DATA.push && into ? A.can() : '';
  if (can !== 'yes' && !(can === 'ios' && !PREVIEW)) return;
  if (can === 'yes' && await A.isOn().catch(() => false)) return;
  if (!into.isConnected || into.querySelector('.alerts-offer')) return;
  into.insertAdjacentHTML('beforeend', ` <button type="button" class="textbtn alerts-offer" data-do="alerts-offer">${can === 'yes' ? 'Get alerts for your saved places' : 'How to get alerts on iPhone'}</button>`);
}
const redrawAlerts = () => { const sec = document.getElementById('alerts'); if (!sec) return; const open = [...sec.querySelectorAll('details')].map(d => d.open);
  const typed = (document.getElementById('alert-email') || {}).value || ''; sec.outerHTML = NEXT ? nxSheetOf(alertsHtml(), 'alerts') : alertsHtml();
  document.querySelectorAll('#alerts details').forEach((d, i) => { d.open = !!open[i]; });
  const box = document.getElementById('alert-email'); if (box) box.value = typed; };
// Watch my swims (lists.js, myWatchHtml): a tick or the wave height changed. Sent at once, as the weekly note's tick is.
async function watchChanged(el) {
  const A = window.PVAlerts, key = el.dataset.watch, was = A.watching() || WATCH_START, value = key === 'waves' ? Number(el.value) : el.checked;
  const pick = key === 'on' ? (value ? { ...WATCH_START } : null) : { river: was.river, ease: was.ease, waves: was.waves, [key]: value };
  document.querySelectorAll('[data-watch]').forEach(x => { x.disabled = true; });
  try { await A.setWatch(DATA.push, pick); alertsSaid = key !== 'on' ? 'Saved.' : value ? 'Watch my swims is on.' : 'Watch my swims is off. The alerts are as they were before it.'; }
  catch (err) { alertsSaid = `Could not change Watch my swims: ${err.message}.`; }
  redrawAlerts(); const again = document.querySelector(`[data-watch="${key}"]`); if (again) again.focus({ preventScroll: true });
}
async function alertsToggle() {
  const A = window.PVAlerts, on = !alertsOn; alertsOn = null; alertsSaid = ''; redrawAlerts();
  try { if (on) await A.turnOn(DATA.push, knownSaved(), weeklyWanted); else await A.turnOff(DATA.push);
    alertsOn = on; alertsSaid = on ? 'Alerts are on for your saved spots.' : 'Alerts are off.'; if (on) countAction('alerts'); }
  catch (e) { alertsOn = !on;
    alertsSaid = e.answer && A.can() === 'blocked' ? '' : e.answer ? notAllowedSaid({ answer: e.answer, again: alertsRefused++ > 0, ...A.where })
      : A.serviceDown(e) ? 'Could not reach the alert service, so alerts are as they were. Try again later.' : `Could not change alerts: ${e.message}.`; }
  redrawAlerts();
  const to = document.getElementById('alerts-blocked') || document.querySelector('[data-do="alerts"]'); if (to) to.focus({ preventScroll: true });
}
// A list someone shared (saved/#list=...&spots=..., lists.js, readShared): shown, not kept, with one thing to do,
// add it to my lists. It stays in the address while it is shown, so a reload or Back shows it again. The words are
// the live page's (index.html, renderShared).
function sharedHtml(sh) {
  const day = dates().includes(sh.day) ? sh.day : homeDay(), spots = sh.spots.map(spotOf).filter(Boolean), gone = sh.spots.length - spots.length;
  const have = spots.length ? sameList(LISTS, sh.name, spots.map(s => s.id)) : null, inApp = window.PVAlerts.where.inApp, own = window.PVAlerts.where.ios ? 'Safari' : 'your own browser';
  return `${bar()}<main id="main" class="home view-saved">
    <section class="opening slim"><p class="backline"><a href="${link({ view: 'saved' })}">${IC.back}Saved</a></p><h1 id="title" tabindex="-1">${esc(sh.name)}</h1>
      <p class="lede">This link holds a list${spots.length ? ` of ${spots.length === 1 ? 'one spot' : `${spots.length} spots`}` : ''}.${spots.length ? ' It is not kept on this device unless you add it.' : ''}${spots.length && !have && DATA.push ? ' Once added, it stays under Saved, where you can set up alerts for its spots.' : ''}</p></section>
    ${stale()}
    <div class="home-body">
      ${inApp && spots.length && !have ? `<p class="notice" role="note">You are in the ${esc(inApp)} app's browser. A list added here stays in the ${esc(inApp)} app, not in ${own}, and alerts cannot be turned on here. To keep it in ${own}, open this page there: the ${esc(inApp)} app's menu has an option for it.</p>` : ''}
      ${have ? `<p class="shared-act" role="status">It is in your lists already, as ${esc(have.name)}. <button type="button" class="textbtn" data-do="shared-show" data-list="${esc(have.id)}">Show it</button></p>`
        : spots.length ? '<p class="shared-act"><button type="button" class="btn primary" data-do="shared-add">Add to my lists</button></p>' : ''}
      <section class="block">
        ${spots.length ? `<h2>${spots.length === 1 ? 'The place' : `The ${spots.length} places`} <span class="meta">${esc(dayWord(day))}</span></h2>${rows(spots.map(p => P.placeRow(p, day)), day)}`
          : `<h2>No spots to show</h2><p class="sec-lede">None of the spots in this link is in the forecast now, or the link was cut short.</p><p><a class="btn primary" href="${link({ day })}">Find a place</a></p>`}
        ${gone && spots.length ? `<p class="meta">${gone === 1 ? 'One spot in the link is' : `${gone} spots in the link are`} not in the forecast now, so ${gone === 1 ? 'it is' : 'they are'} left out.</p>` : ''}
      </section>
      <p class="issued">${esc(P.issuedWords(DATA, now()).text)}. Forecasts, not water tests: check the signs at the water before you swim.</p>
    </div>
    ${foot()}
  </main>${tabbar()}`;
}
// Share the list shown: a link that opens it on another phone or for a friend (lists.js, shareHash). The phone's own
// share sheet where there is one, else the link is copied; if neither can be done the link is written out.
async function shareList() {
  const cur = shownList(LISTS), ids = cur.spots.filter(spotOf), msg = document.getElementById('share-list-msg');
  const url = new URL(link({ view: 'saved' }), document.baseURI).href + shareHash(cur.name, ids), say = t => { if (msg) msg.textContent = t; };
  try { if (TOUCH && navigator.share) await navigator.share({ title: `${cur.name} · SwimSignal`, url }); else { await navigator.clipboard.writeText(url); say('Link copied.'); } }
  catch (e) { if (e.name !== 'AbortError') say(url); }
}
// Move or copy a place between lists (the live page's "Your lists": lists.js moveToList, copyToList). Offered with
// two lists or more. It opens from the list shown to the next one, or into the list shown when that is empty, as a
// list just made is. The form stays up after a move, since sorting a list is several moves.
let moveSaid = '';
function moveFormHtml(cur, movable) {
  const here = cur.spots.some(spotOf), to = here ? LISTS.lists.find(l => l.id !== cur.id) : cur;
  return `<form class="listform moveform" onsubmit="return false"><h3 id="mv-h">Move or copy a place</h3>
      <p class="picks"><label for="mv-spot">Place<select id="mv-spot">${movable.map(x => `<optgroup label="${esc(x.l.name)}">${x.spots.map((s, i) => `<option value="${esc(x.l.id)} ${esc(s.id)}"${here && x.l.id === cur.id && !i ? ' selected' : ''}>${esc(s.name)}</option>`).join('')}</optgroup>`).join('')}</select></label>
        <label for="mv-to">To<select id="mv-to">${LISTS.lists.map(l => `<option value="${esc(l.id)}"${l.id === to.id ? ' selected' : ''}>${esc(l.name)}</option>`).join('')}</select></label></p>
      <p class="chips"><button type="button" class="btn" data-do="list-move">Move</button><button type="button" class="btn" data-do="list-copy">Copy</button><button type="button" class="textbtn" data-do="list-cancel">Done</button></p>
      <p class="meta" id="mv-said" role="status">${esc(moveSaid)}</p></form>`;
}
function listMove(copy) {
  const pick = document.getElementById('mv-spot'), dest = document.getElementById('mv-to'); if (!pick || !dest) return;
  const v = pick.value, at = v.indexOf(' '), fromId = v.slice(0, at), id = v.slice(at + 1), s = spotOf(id), to = listById(LISTS, dest.value), from = listById(LISTS, fromId);
  if (!s || !to || !from) return;
  const say = t => { moveSaid = t; draw(); const b = app.querySelector(`[data-do="${copy ? 'list-copy' : 'list-move'}"]`) || app.querySelector('[data-do="list-open"]'); if (b) b.focus({ preventScroll: true }); };
  if (to.spots.includes(id)) { say(`${s.name} is in ${to.name} already.`); return; }
  const kept = setLists(copy ? copyToList(LISTS, id, to.id) : moveToList(LISTS, id, fromId, to.id));
  say(!kept ? 'This browser is not keeping site data, so this change lasts only for this visit.' : `${copy ? 'Copied' : 'Moved'} ${s.name} ${copy ? 'to' : `from ${from.name} to`} ${to.name}.`);
}
// Open a list from its link (lists.js pastedList): the Home Screen app on an iPhone has no address bar, so a list
// sent to someone, or copied in Safari, is pasted here and opens as a shared list with its own "Add to my lists".
// Nothing is read from the clipboard: the reader pastes. Only a link to a Saved page of this site is taken.
const OPEN_WHY = { empty: 'Paste a link to a SwimSignal list first.', long: 'That is too long to be a link to a list.',
  notlink: 'That is not a link. Paste the whole link, starting https://.', site: 'That is a link to another website, not SwimSignal.',
  notlist: "That link has no list of spots in it. A list's link has saved/#list= in it." };
const openFormHtml = () => `<form class="listform" onsubmit="return false"><label for="list-link">Open a list from a link</label>
      <p class="meta">Paste a link to a list, sent to you or copied with Share this list${navigator.standalone ? ' in Safari' : ''}, to see it and add it here.</p>
      <div class="field"><input id="list-link" type="text" inputmode="url" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" maxlength="${PASTE_MAX}" enterkeyhint="go" placeholder="https://swimsignal.co.uk/saved/#list=…"></div>
      <p class="chips"><button type="button" class="btn" data-do="list-opened">Open</button><button type="button" class="textbtn" data-do="list-cancel">Cancel</button></p>
      <p class="meta" id="list-link-said" role="status"></p></form>`;
function listOpen() {
  const box = document.getElementById('list-link'), said = document.getElementById('list-link-said'); if (!box) return;
  const got = pastedList(box.value, location.origin);
  if (got.why) { said.textContent = OPEN_WHY[got.why]; box.focus(); return; }
  box.blur();   // puts an iPhone's keyboard away first, so the page is not scrolled back under it
  listForm = null; history.pushState(null, '', link({ view: 'saved', day: route.day }) + got.hash); draw({ focus: true });
  window.scrollTo(0, 0);   // the form is low on Saved; the list opens at its top, where Add to my lists is
}
// Compare your places: up to three saved places side by side, a column each. The five days first, the day shown
// shaded; then the water today, and what each level rests on and leaves out. The rules and the words are the live
// site's own (experience.js, compareDays and compareRows; plan.js, planCompareIds), so every cell says something:
// where the data is missing it says it is not known. No column is called the best: the reader decides which to look
// into further. Opens on the first three places of the list shown, until others are chosen; the choice is kept
// while the page is open, not stored.
let cmpIds = null, cmpOpen = false;
const vt = (kind, words) => `<span class="vt vt-${kind}">${words}</span>`;
window.valueTag = vt;   // compareRows marks each value's kind with the page's own tag
// The water today, as two cells: the temperature (model.js, waterTemp: measured, or an estimate said as one) and the
// level at the place's gauge, which is named, since places on one river often share one.
function compareWater(s) {
  const w = P.waterTemp(s, today(), now()), rs = s.river_state, at = rs && rs.station ? ` at ${esc(rs.station)}` : '';
  const word = rs && ({ low: 'low', normal: 'normal', high: 'high', 'very high': 'very high' })[rs.label];
  return [w ? `${esc(w.value)} ${vt(/^Measured/.test(w.note) ? 'measured' : 'estimate', esc(w.note.replace(/\.$/, '')))}` : vt('none', 'No reading'),
    !rs || P.isNil(rs.level_m) ? vt('none', 'No gauge') : rs.stale ? `${vt('none', 'No current reading')} ${vt('stale', `Last reading${at}: too old to use`)}`
      : `${num(rs.level_m, 2)}&nbsp;m${word ? `, ${word}` : ''} ${vt('measured', `Measured${at}`)}`];
}
function compareHtml(mine, day) {
  if (mine.length < 2 || typeof compareRows !== 'function' || typeof evidenceRows !== 'function') return '';
  const ids = cmpIds = planCompareIds(cmpIds, mine), ds = dates();
  // A place as its own file fills it out (its guide, for Access); until the file comes the cell says so.
  const full = s => { const got = details.get(s.id); return got ? { ...s, ...(got.detail || {}), detail_loaded: true, detail_missing: !got.detail && !!s.detail_file } : s; };
  const spots = ids.map(spotOf).filter(Boolean).map(full), n = spots.length;
  const opts = i => mine.map(s => `<option value="${esc(s.id)}"${s.id === ids[i] ? ' selected' : ''}>${esc(s.name)}</option>`).join('');
  // On a phone the three selects fold under "Choose the places" once two are chosen: open, they put the first day's
  // levels off the first screen (the live page's finding, 6 November 2026). The table's heads name the places chosen.
  const fold = !matchMedia('(min-width: 700px)').matches && ids.length >= 2 && !cmpOpen;
  const picks = `<details class="cmp-choose"${fold ? '' : ' open'}><summary>Choose the places</summary><p class="picks cmp-picks">${[0, 1, 2].map(i => `<label for="cmp-${i}">Place ${i + 1}${i === 2 ? ' (optional)' : ''}<select id="cmp-${i}" data-cmp="${i}"><option value="">Choose a place</option>${opts(i)}</select></label>`).join('')}</p></details>`;
  const head = `<section class="compare" id="compare" aria-labelledby="compare-h"><h2 id="compare-h">Compare your places</h2>
    <p class="sec-lede">Up to three saved places side by side: the next ${ds.length === 4 ? 'four' : 'five'} days, and what each level rests on.</p>${picks}`;
  if (n < 2) return `${head}<p class="meta" role="status">Choose at least two different places.</p></section>`;
  const days = spots.map(s => compareDays(s, ds)), facts = spots.map(s => compareRows(s, day, DATA.generated_at)), water = spots.map(compareWater);
  const cell = x => `<span class="lvl ${P.cls(x.level)}">${esc(x.words)}</span>`, hd = (r, j) => ` headers="${r} cmp-s${j}"`;
  // A row's label is a band across the columns, with what every column shares said once under it.
  const lab = (id, t, note = '') => `<tr class="lab"><th colspan="${n}" id="${id}"><span>${t}${note ? `<span class="lab-note">${note}</span>` : ''}</span></th></tr>`;
  // A row whose cells all say the same is one cell across the columns.
  const across = (id, cells) => cells.every(c => c === cells[0]) ? `<tr><td colspan="${n}" headers="${id} ${spots.map((s, j) => `cmp-s${j}`).join(' ')}">${cells[0]}</td></tr>`
    : `<tr>${cells.map((c, j) => `<td${hd(id, j)}>${c}</td>`).join('')}</tr>`;
  return `${head}<p class="meta">${esc(P.issuedWords(DATA, now()).text)}. A lower level is the forecast for sewage pollution, not a safety check: check the signs at the water.</p>
    <div class="cmp-scroll" tabindex="0" role="region" aria-label="Place comparison"><table class="cmp" style="--cols:${n}">
    <thead><tr>${spots.map((s, j) => `<th scope="col" id="cmp-s${j}"><a href="${link({ id: s.id, day: daily(s) ? day : null })}">${esc(s.name)}</a>${canPlanHere(s) ? `<a class="cmp-plan" href="${esc(planHereLink(s, day))}" data-plan-new aria-label="Plan an outing at ${esc(s.name)}">Plan here</a>` : ''}</th>`).join('')}</tr></thead><tbody>
    ${lab('cmp-days', `Pollution risk, next ${ds.length === 4 ? 'four' : 'five'} days`)}
    ${ds.map((iso, i) => `<tr${iso === day ? ' class="on" aria-current="true"' : ''}>${days.map((d, j) => !d.same
        ? `<td${hd('cmp-days', j)}><span class="day">${shortDay(iso)}</span>${cell(d.days[i])}</td>`
        : i ? '' : `<td class="same" rowspan="${ds.length}"${hd('cmp-days', j)}>${cell(d.days[0])}. The same on every day.</td>`).join('')}</tr>`).join('')}
    ${lab('cmp-temp', 'Water temperature', 'Today')}${across('cmp-temp', water.map(w => w[0]))}
    ${lab('cmp-level', 'Water level', 'Now. Not part of the level')}${across('cmp-level', water.map(w => w[1]))}
    ${facts[0].map(([label, , note], k) => lab(`cmp-r${k}`, label, note) + across(`cmp-r${k}`, facts.map(f => f[k][1]))).join('')}
    </tbody></table></div></section>`;
}
// The comparison drawn again where it is, the table kept where it was scrolled to: a place chosen, or a place's own
// file arrived. The files of the places compared are asked for once each.
function redrawCompare() {
  const el = document.getElementById('compare'); if (!el || route.view !== 'saved') return;
  const sc = el.querySelector('.cmp-scroll'), left = sc ? sc.scrollLeft : 0, focus = document.activeElement && document.activeElement.id;
  const t = document.createElement('template'); const cmp = compareHtml(shownList(LISTS).spots.map(spotOf).filter(Boolean), homeDay());
  t.innerHTML = NEXT ? nxSheetOf(cmp, 'compare') : cmp;
  el.replaceWith(t.content); mountCompare();
  const sc2 = document.querySelector('#compare .cmp-scroll'); if (sc2) sc2.scrollLeft = left;
  if (focus && /^cmp-\d$/.test(focus)) { const f = document.getElementById(focus); if (f) refocus(f); }
}
function mountCompare() {
  if (!document.getElementById('compare')) return;
  for (const id of cmpIds || []) if (!details.has(id)) loadDetail(id).then(redrawCompare);
}
function savedHtml() {
  const sh = readShared(location.hash, dates()); if (sh) return sharedHtml(sh);
  const day = homeDay(), cur = shownList(LISTS), many = LISTS.lists.length > 1, S = P.savedRows(DATA.spots, cur.spots, day);
  const mine = cur.spots.map(spotOf).filter(Boolean), isToday = day === today();
  // What changed since this browser last showed each place (since.js): a line under a place's row and one over them
  // all, only while today is shown, since the note kept is of today's level. Nothing over them on a first look.
  const sum = isToday && mine.length && typeof sinceSummaryFor === 'function' ? sinceSummaryFor(mine, DATA.generated_at) : null;
  const since = id => isToday && typeof sinceSaid === 'function' ? sinceSaid(spotOf(id), DATA.generated_at) : '';
  const row = r => `<li class="has-x">${rowLink(r, day)}<button type="button" class="x" data-do="unsave" data-id="${esc(r.id)}" aria-label="Remove ${esc(r.name)} from ${many ? esc(cur.name) : 'your saved places'}">${IC.x}</button>${since(r.id)}${window.SinceYesterday ? window.SinceYesterday.briefSlot(r.id, isToday) : ''}</li>`;
  const movable = LISTS.lists.map(l => ({ l, spots: l.spots.map(spotOf).filter(Boolean) })).filter(x => x.spots.length);
  const tools = listForm === 'new' || listForm === 'rename' ? `<form class="listform" onsubmit="return false"><label for="list-name">${listForm === 'new' ? 'Name the new list' : 'A new name for this list'}</label>
      <div class="field"><input id="list-name" type="text" maxlength="40" autocomplete="off" enterkeyhint="done" value="${listForm === 'rename' ? esc(cur.name) : ''}"></div>
      <p class="chips"><button type="button" class="btn" data-do="list-save">${listForm === 'new' ? 'Make the list' : 'Rename'}</button><button type="button" class="textbtn" data-do="list-cancel">Cancel</button></p></form>`
    : listForm === 'delete' ? `<p class="confirm" role="group" aria-label="Delete this list">Delete “${esc(cur.name)}”${cur.spots.length ? ` and what is saved in it? A place saved in another list stays there.` : '?'}
      <span class="chips"><button type="button" class="btn" data-do="list-delete">Delete the list</button><button type="button" class="textbtn" data-do="list-cancel">Keep it</button></span></p>`
    : listForm === 'move' && movable.length ? moveFormHtml(cur, movable)
    : listForm === 'open' ? openFormHtml()
    : `<p class="chips listtools">${S.rows.length || many ? `<button type="button" class="textbtn" data-do="list-new">New list</button><button type="button" class="textbtn" data-do="list-rename">Rename this list</button>${many ? '<button type="button" class="textbtn" data-do="list-del">Delete this list</button>' : ''}` : ''}${
        many && movable.length ? '<button type="button" class="textbtn" data-do="list-mv">Move or copy a place</button>' : ''}<button type="button" class="textbtn" data-do="list-open">Open a list from a link</button></p>`;
  return `${bar()}<main id="main" class="home view-saved">
    <section class="opening slim"><h1 id="title" tabindex="-1">Saved</h1><p class="lede">Your places, kept in this browser and nowhere else.</p></section>
    ${stale()}
    <div class="home-body">
      ${S.rows.length || many ? dayTabsHtml(plainTabs(), day, 'Day shown', d => link({ view: 'saved', day: d })) : ''}
      ${many ? `<p class="chips" role="group" aria-label="Which list">${LISTS.lists.map(l => `<button type="button" class="chip${l.id === cur.id ? ' on' : ''}" data-do="list" data-list="${esc(l.id)}" aria-pressed="${l.id === cur.id}">${esc(l.name)} <span class="chip-n">${l.spots.filter(spotOf).length}</span></button>`).join('')}</p>` : ''}
      ${sum && sum.state !== 'none' ? `<section class="since-sum ${sum.state}" aria-labelledby="since-h"><h2 id="since-h">Since you last looked</h2><p>${esc(sum.text)}</p></section>` : ''}
      <section class="block">
        <h2>${many ? esc(cur.name) : 'Your places'}</h2>${S.n ? `<p class="face"><span class="fig">${S.low} of ${S.n}<small>forecast places at low risk ${esc(dayWord(day))}</small></span></p>` : ''}
        ${S.rows.length ? `<ul class="rows">${S.rows.map(row).join('')}</ul>` : `<p class="face none"><span class="fig words">None saved ${many ? 'in this list ' : ''}yet</span><span class="say">Press Save on a place's page and its five days show here, with alerts for it if you want them.</span></p><p class="none-go"><a class="btn" href="${link({ day })}">Find a place</a></p>`}
        ${S.gone ? `<p class="meta">${S.gone === 1 ? 'One saved place is' : `${S.gone} saved places are`} no longer in the forecast, so ${S.gone === 1 ? 'it is' : 'they are'} not shown.</p>` : ''}
        ${tools}<p class="meta" id="list-said" role="status"></p>
      </section>
      ${mine.length > 1 && typeof fwSection === 'function' ? fwSection(mine, dates(), s => link({ id: s.id }), { face: true }) : ''}
      ${compareHtml(mine, day)}
      ${alertsHtml()}
      ${mine.length ? `<section class="sharelist" aria-labelledby="share-list-h"><h2 id="share-list-h">Share this list</h2>
        <p class="face"><span class="fig">${mine.length}<small>${mine.length === 1 ? 'place' : 'places'} in it</small></span><span class="say">A link that opens this list on another phone or browser, or for a friend, who can then add it to their own lists. It holds the list's name, ${esc(cur.name)}, and which spots are in it, nothing else.</span></p>
        <p><button type="button" class="btn" data-do="share-list">${TOUCH && navigator.share ? 'Share this list' : 'Copy link to this list'}</button></p><p class="meta" id="share-list-msg" role="status"></p>
        <p class="meta">For a club or a centre: these spots on one page to print, each with its five days. <a href="sites.html${esc(sitesHash(cur.name, mine.map(s => s.id)))}">Open the sites view</a>.</p></section>` : ''}
      ${journalHtml()}
      ${PREVIEW ? `<p class="meta">A place saved here is saved on <a href="${classic('saved/')}">${OLD}</a> too, in this browser, and so is the journal.</p>` : ''}
    </div>
    ${foot()}
  </main>${tabbar()}`;
}

// ------------------------------------------------------------------------------------------------ plan a swim
// The live site's plan (plan.js): the places within a distance of where you start, on one day, in its groups. Its
// choices are in the address after the #, in the live site's own form, so a plan's link opens on either.
// Scotland's towns are a file of their own (data/places_scotland.json), read the first time a start is typed here. Not read,
// the rest still work, and it is asked for again at the next letter.
let PLACE_INDEX = null, SCOTLAND = null;
async function loadScotland(v) {
  if (SCOTLAND || String(v).trim().length < 2 || looksLikePostcode(v)) return;
  SCOTLAND = await loadJson('data/places_scotland.json').catch(() => null); PLACE_INDEX = null;
}
const planPoint = () => { const f = PLAN.from; return !f ? null : f.here ? here : { lat: f.lat, lon: f.lon }; };
function planOffers(v) {
  v = String(v || '').trim(); if (v.length < 2) return [];
  if (looksLikePostcode(v)) { const p = POSTCODES ? postcodePlace(postcodeIndex(POSTCODES), v) : null; return p ? [p] : []; }
  if (!PLACE_INDEX && PLACES) PLACE_INDEX = placeIndex(placesJoined(PLACES, SCOTLAND));
  return PLACE_INDEX ? placeMatches(PLACE_INDEX, v, 6) : [];
}
function offersHtml(v) {
  v = String(v || '').trim(); if (planTyped === null || v.length < 2) return '';
  // One search for everything a plan can start from (17 Dec 2026): a river, a listed place, a town or a postcode.
  const rivers = looksLikePostcode(v) ? [] : planRivers(DATA.spots, v, 3), places = looksLikePostcode(v) ? [] : planPlaces(DATA.spots, v, 4);
  const sea = looksLikePostcode(v) || !WATERS ? [] : P.findWaters(WATERS.waters.filter(w => w[5] === 'sea' && isNum(w[3]) && isNum(w[4])), v, 4);
  const offers = planOffers(v), ready = looksLikePostcode(v) ? POSTCODES : PLACES && planRead;
  const group = (head, items) => items.length ? `<li class="offer-head" aria-hidden="true">${esc(head)}</li>${items.join('')}` : '';
  const html = group('Rivers', rivers.map(r => `<li><button type="button" data-do="plan-river" data-name="${esc(r.name)}" data-lat="${r.lat}" data-lon="${r.lon}">${IC.pin}<span><b>${esc(r.name)}</b> <span class="meta">${r.n === 1 ? 'one place' : `${r.n} places`} SwimSignal forecasts</span></span></button></li>`))
    + group('Places to swim', places.map(s => `<li><button type="button" data-do="plan-place" data-id="${esc(s.id)}">${IC.pin}<span>${esc(s.name)}</span><span class="${isAdvised(s) ? '' : P.cls(dayLevel(s, PLAN.day))}">${esc(isAdvised(s) ? P.official(s).mark : P.shortLevel(dayLevel(s, PLAN.day)))}</span></button></li>`))
    + group('Beaches', sea.map(w => `<li><button type="button" data-do="plan-beach" data-id="${esc(w.id)}">${IC.pin}<span>${esc(w.name)}</span> <span class="meta">${esc(w.where)}</span></button></li>`))
    + group(looksLikePostcode(v) ? 'Postcode' : 'Towns and villages', offers.map(o => `<li><button type="button" data-do="plan-from" data-name="${esc(o.name)}" data-lat="${o.lat}" data-lon="${o.lon}">${IC.pin}<span>${esc(o.name)}</span></button></li>`));
  if (html) return `<ul class="offers" aria-label="Rivers, places, beaches and towns that match">${html}</ul>`;
  if (!RIVER_LIST) wantRivers().then(() => { const o = document.getElementById('offers'); if (o && RIVER_LIST.rivers.length) o.innerHTML = offersHtml(v); });
  const pages = riverSection('River pages', P.riversNamed(RIVER_LIST, v, PLACES && PLACES.places).slice(0, 5));
  return pages || `<p class="none">${!ready ? 'Looking…' : `Nothing found for “${esc(v)}”. Try a town, a postcode, a river or a place.`}</p>`;
}
// ------------------------------------------------------------------------------------------------ the answer
// Plan a swim's answer (docs/DESIGN.md, "Plan a swim: one search, a best bet and a plan B", 17 December 2026): from the
// plan's start, the best bet (the place picked, or the first the plan lists), a plan B (plan.js, planAnswer: in another
// catchment where one is as good), a paddle's finish downstream inside the best bet, and the others within reach, each
// with a button to make it plan B. "Keep this plan" puts the two in the plan as its outing (spot, backup, finish), and
// the outing's own tile, with its calendar, link and alerts, opens under it.
// "River Lune, Devil's Bridge, Kirkby Lonsdale" is Devil's Bridge in a sentence.
const shortName = s => { const x = s.name.split(', '); return x.length > 1 && s.river && x[0] === s.river ? x[1] : x[0]; };
const actWord = a => ({ paddle: 'by kayak or canoe', sup: 'by paddleboard' })[a] || '';
// Official advice on a suggestion, in the plan's brief words (P.official): only on a place the plan names itself,
// since planAnswer never suggests one under advice. A notice that does not restrict swimming is read first, too.
const betAdvice = s => { const o = P.official(s); return !o ? '' : `<p class="brief-official"><b>${esc(o.label)}:</b> ${esc(o.brief)}. ${o.ask}</p>`; };
function betHtml(o, k, head, why, extra = '') {
  const s = o.s, l = dayLevel(s, PLAN.day);
  return `<div class="bet${k === 1 ? ' best' : ''}"><p class="bet-k">${k} · ${esc(head)}</p>
    <p class="bet-h"><a href="${link({ id: s.id, day: PLAN.day })}">${esc(s.name)}</a><span class="bet-lv ${P.cls(l)}">${esc(P.shortLevel(l))}</span></p>
    <p class="meta">${esc(P.capFirst(milesAway(o.miles)))}${s.river && !s.name.includes(s.river) ? ` · ${esc(s.river)}` : ''}</p>${betAdvice(s)}${why ? `<p class="bet-why">${why}</p>` : ''}${extra}</div>`;
}
function planAnswerHtml() {
  const f = PLAN.from; if (!f || (f.here && !here)) return '';
  const start = planPoint(); if (!start) return '';
  const byId = new Map(DATA.spots.map(s => [s.id, s])), milesOf = s => P.kmBetween(start, s) / MILE_KM;
  const river = PLAN.river && DATA.spots.some(s => s.river === PLAN.river) ? PLAN.river : null, p = { ...PLAN, river };
  const A = planAnswer(planSpots(DATA.spots, p, milesOf), p, byId, milesOf, 5);
  // The places under official advice within reach, apart and with their advice: never a suggestion (plan.js, planAnswer).
  const advisedHtml = !A.advised.length ? '' : `<h3>Swimming advised against or not permitted</h3><ul class="also advised">${A.advised.map(o => `<li><a href="${link({ id: o.s.id, day: PLAN.day })}">${esc(o.s.name)}</a> <span class="meta">${esc(milesAway(o.miles))}</span>${betAdvice(o.s)}</li>`).join('')}</ul>`;
  if (!A.best) return !A.advised.length ? '' : `<section class="block answer" aria-labelledby="ans-h"><h2 id="ans-h" tabindex="-1">No place to suggest</h2>
    <p class="sec-lede">At every listed place within reach, swimming is advised against or not permitted. Try a longer distance.</p>${advisedHtml}</section>`;
  const day = PLAN.day, best = A.best.s, b = A.backup && A.backup.s, name = f.here ? 'where you are' : f.name;
  const why = s => esc(((P.answer(s, day, DATA, now()).why || [])[0]) || '');
  // A paddle's finish: the first listed spot downstream (stretches.py), inside the best bet so the trip reads as one.
  const fins = OUTING_FINISH_ACTS.includes(PLAN.act) && typeof outingFinishes === 'function' ? outingFinishes(best, byId) : null;
  const fin = fins && (fins.find(x => x.id === PLAN.finish) || fins[0]);
  const finHtml = !fins ? '' : fin ? `<div class="bet-fin"><p class="meta">Finish downstream</p><p><a href="${link({ id: fin.id, day })}">${esc(fin.name)}</a>, ${esc(outingKm(fin.km))} down · <span class="${P.cls(dayLevel(byId.get(fin.id), day))}">${esc(P.shortLevel(dayLevel(byId.get(fin.id), day)))}</span></p></div>`
    : '<div class="bet-fin"><p class="meta">No listed place downstream that SwimSignal can trace the river to, so no finish is suggested.</p></div>';
  const apart = b && planApart(best, b), same = b && best.catchment && best.catchment === b.catchment;
  const bWhy = !b ? '' : apart ? `${esc(b.river || 'Another water')}, in another catchment: a spill that reaches ${esc(shortName(best))} does not reach it.`
    : same ? 'In the same catchment as your best bet, so one spill can reach both. Nothing better is listed within reach.' : '';
  const kept = PLAN.spot === best.id && (!b || PLAN.backup === b.id);
  const head = `${esc(river || (PLAN.spot === best.id && f.name === best.name ? shortName(best) : `Near ${name}`))}, ${esc(day ? dayWord(day).replace(/^on /, '') : 'today')}${actWord(PLAN.act) ? `, ${actWord(PLAN.act)}` : ''}`;
  return `<section class="block answer" aria-labelledby="ans-h"><h2 id="ans-h" tabindex="-1">${head}</h2>
    ${betHtml(A.best, 1, PLAN.spot === best.id ? 'Your spot' : 'Best bet', why(best), fin ? finHtml : fins ? finHtml : '')}
    ${b ? betHtml(A.backup, 2, `Plan B, if ${shortName(best)} turns bad`, bWhy) : '<p class="meta">No other listed place within reach for a plan B. Try a longer distance.</p>'}
    <p class="ans-acts">${kept ? '<span class="meta" role="status">Kept in this browser. The calendar, the link to send and alerts are under “Your outing” below.</span>'
      : `<button type="button" class="btn primary" data-do="plan-keep" data-spot="${esc(best.id)}"${b ? ` data-backup="${esc(b.id)}"` : ''}${fin ? ` data-finish="${esc(fin.id)}"` : ''}>Keep this plan</button>`}
      <a class="btn" href="${HOME}?view=map#at=${best.lat},${best.lon}" data-do="plan-map" data-id="${esc(best.id)}">${IC.map}See on the map</a></p>
    ${A.others.length ? `<h3>Also within reach</h3><ul class="also">${A.others.map(o => `<li><a href="${link({ id: o.s.id, day })}">${esc(o.s.name)}</a> <span class="meta">${esc(milesAway(o.miles))}</span> <span class="${P.cls(o.level)}">${esc(P.shortLevel(o.level))}</span> <button type="button" class="textbtn" data-do="plan-b" data-id="${esc(o.s.id)}">Make plan B</button></li>`).join('')}</ul>` : ''}
    ${advisedHtml}
    <p class="meta">Low risk is the forecast for sewage pollution, not a safety check. Miles in a straight line.</p></section>`;
}
// Six towns round the coast to begin a beach plan from, placed as data/places.json has them.
const SEA_TOWNS = [['Bournemouth', 50.72, -1.88], ['Brighton', 50.82, -.14], ['Cromer', 52.93, 1.3], ['Newquay', 50.41, -5.08], ['Tenby', 51.67, -4.7], ['Whitby', 54.49, -.62]];
function planResultsHtml() {
  const day = PLAN.day, f = PLAN.from, when = dayWord(day);
  if (!f && PLAN.kind === 'sea') {
    if (!WATERS) { wantWaters(() => { const box = document.getElementById('results'); if (box && route.view === 'plan') box.innerHTML = planResultsHtml(); }); return ''; }
    const towns = SEA_TOWNS.map(([name, lat, lon]) => ({ name, lat, lon, n: P.seaNear(WATERS.waters, { lat, lon }, 20, 1).count })).filter(t => t.n);
    return !towns.length ? '' : `<section class="block"><h2>Or start from a seaside town</h2><p class="meta">Beaches and sea bathing waters within 20 miles.</p><ul class="starts nx-towns">${towns.map(t => `<li><a href="${HOME}?view=plan${planHash({ day: PLAN.day, kind: 'sea', within: 20, from: { name: t.name, lat: t.lat, lon: t.lon } })}"><span class="fig-k">${esc(t.name)}</span><span class="fig">${t.n} <small>beaches</small></span></a></li>`).join('')}</ul></section>`; }
  if (!f) { const as = planAreas(DATA.spots, PLAN, (a, b) => P.kmBetween({ lat: a[0], lon: a[1] }, { lat: b[0], lon: b[1] }) / MILE_KM, 3);
    // No start yet: the areas with places at low risk, each with its count (docs/DESIGN.md, "Every tile leads with a
    // figure", 9 December 2026). The search box above says what to type; a sentence here repeated it.
    // The count is of every place within the distance, not of the area's own as Home's is, so it says so: on 22 December
    // 2026 Home had Scotland at 11 of 17 and this list at 7 of 10, under the same words.
    return as.length ? `<section class="block"><h2>Or start from an area</h2><p class="meta">Places at low risk ${esc(when)}, counted from the middle of each area.</p><ul class="starts">${as.map(a => `<li><a href="${HOME}?view=plan${planFromArea(a, PLAN)}">`
      + `<span class="fig-k">${esc(a.area)}</span><span class="fig">${a.low} of ${a.total} <small>within ${a.within} miles</small></span></a></li>`).join('')}</ul></section>`
      : `<section class="block"><p class="meta">No area has a place at low risk ${esc(when)}. Start from a town or a postcode above.</p></section>`; }
  if (f.here && !here) return `<section class="block"><h2>This plan starts from where you are</h2><p class="sec-lede">Your position is never kept or put in a link, so this browser is asked for it again.</p>
    <p><button type="button" class="btn primary" data-do="plan-here">${IC.pin}Use my location</button></p></section>`;
  const start = planPoint(), name = f.here ? 'where you are' : f.name;
  if (PLAN.kind === 'sea') return planSeaHtml(start, name, 12);
  const found = planSpots(DATA.spots, PLAN, s => P.kmBetween(start, s) / MILE_KM);
  // With every kind of water, the beaches and sea near the start follow the places SwimSignal forecasts: a plan from
  // a seaside town found nothing before them (17 December 2026).
  // Official lakes and rivers with no forecast come first of the two (22 December 2026): Plan listed only the sea's.
  const sea = planInlandHtml(start, name) + (PLAN.kind === 'all' ? planSeaHtml(start, name, 6) : '');
  // What is counted, by the waters chosen: several listed places can be on one lake, so it is places that are counted.
  const [one, some] = ({ river: ['place on a river', 'places on rivers'], lake: ['place on a lake', 'places on lakes'], designated: ['designated bathing water', 'designated bathing waters'] })[PLAN.kind] || ['place', 'places'];
  const within = PLAN.within ? `within ${PLAN.within} miles of` : 'at any distance from';
  if (!found.count) { const n = found.nearest, reach = n ? reachFor(n.miles) : 0;
    // With every water chosen the beaches follow, so this says what is missing: a river or a lake SwimSignal forecasts.
    return `<section class="block"><h2>No ${PLAN.kind === 'all' ? 'river or lake SwimSignal forecasts' : `listed ${one}`} ${esc(within)} ${esc(name)}</h2>${n ? `<p class="sec-lede">The nearest is <a href="${link({ id: n.s.id, day })}">${esc(n.s.name)}</a>, ${esc(milesAway(n.miles))}.</p>
      <p><button type="button" class="btn" data-do="plan-within" data-within="${reach}">${reach ? `Look within ${reach} miles` : 'Look at any distance'}</button></p>` : '<p class="sec-lede">No place of that kind is listed.</p>'}</section>${sea}`; }
  const G = P.planRows(found, day, start), g = k => G.find(x => x.key === k), kinds = DATA.spots.filter(s => kindMatch(s, PLAN.kind));
  // A place not for boats or boards keeps its level here, with that said above it (planNoBoats).
  const shut = new Set(found.groups.flat().filter(o => planNoBoats(o.s, PLAN.act)).map(o => o.s.id));
  for (const x of G) for (const r of x.rows) if (shut.has(r.id) && !r.notice) { r.noticeLabel = 'Boats and boards'; r.notice = 'not allowed or not encouraged'; }
  const closedNow = new Set(found.groups.flat().filter(o => planClosed(o.s, day)).map(o => o.s.id));
  for (const x of G) for (const r of x.rows) if (closedNow.has(r.id) && !r.notice) { r.noticeLabel = 'Season'; r.notice = 'closed to swimmers on this day'; }
  const low = g('low'), plain = g('plain'), raised = g('raised'), none = g('none');
  // Which day (11 December 2026): the days-near tile over the same places, in place of the one line naming a better
  // day (betterDay). DESIGN.md, "The days near a town, on Plan and an area".
  const kindWord = ({ river: 'Rivers', lake: 'Lakes', designated: 'Designated bathing waters' })[PLAN.kind];
  const daysTile = daysNearHtml(start, name, day, { spots: kinds, miles: PLAN.within || Infinity, dayHref: planLink,
    title: `${kindWord ? `${kindWord} ` : ''}${PLAN.within ? `${kindWord ? 'within' : 'Within'} ${PLAN.within} miles of` : `${kindWord ? 'at' : 'At'} any distance from`} ${name}` });
  return `${daysTile}<section class="block"><h2>${found.count === 1 ? `One ${one}` : `${found.count} ${some}`} ${esc(within)} ${esc(name)}</h2>
    <p class="sec-lede">${esc(P.headDay(day) === 'today' ? 'Today' : P.longDate(day))}. Miles in a straight line.</p>
    ${low ? `<h3>Low risk ${esc(when)}, nearest first</h3>${rows(low.rows, day)}` : `<p class="none">No place here is forecast at low risk ${esc(when)}.</p>`}
    ${plain ? `<h3>No daily level</h3><p class="meta">No monitored overflow was found upstream of these. That is not the same as low risk.</p>${rows(plain.rows, day)}` : ''}
    ${raised ? `<details class="raised"${low ? '' : ' open'}><summary>${raised.rows.length === 1 ? 'One place' : `${raised.rows.length} places`} at moderate risk or higher ${esc(when)}</summary>${rows(raised.rows, day)}</details>` : ''}
    ${none ? `<h3>No level</h3>${rows(none.rows, day)}` : ''}
    <p class="meta">Low risk is the forecast for sewage pollution, not a safety check.</p></section>${sea}`;
}
// Plan a swim's beaches and sea (docs/DESIGN.md, "Beaches and sea on Plan a swim", 17 December 2026): the official
// bathing waters on the coast within the plan's distance of its start (water/index.json, P.seaNear), nearest first,
// at most `n`. SwimSignal makes no forecast for the sea, so they have no level and no level's colour, as everywhere
// else they are listed; each links its own page. "RNLI lifeguards in season" where the RNLI lists a unit at the
// beach (water_pages.index; lifeguards.py), with the RNLI's licence words. The file is read once, when first needed.
const RNLI_LICENCE = 'https://data-rnli.opendata.arcgis.com/datasets/5575e661eb8d40e9aff0f93f4e8d4c79';
function planInlandHtml(start, name) {
  if (!WATERS) { wantWaters(() => { const box = document.getElementById('results'); if (box && route.view === 'plan') { box.innerHTML = planResultsHtml(); if (NEXT) nxMountPlanMap(); } }); return ''; }
  const { rows, count } = P.inlandNear(WATERS.waters, start, PLAN.within, 6, PLAN.kind);
  if (!count) return '';
  const within = PLAN.within ? `within ${PLAN.within} miles of` : 'at any distance from';
  return `<section class="block outside"><h2>${P.hasVenue(rows) ? 'Bathing lakes, rivers and paid venues' : 'Official bathing lakes and rivers'} ${esc(within)} ${esc(name)}, not forecast</h2>
    <p class="sec-lede">${count === 1 ? 'One' : count}${count > rows.length ? `, the nearest ${rows.length} here` : ''}, nearest first. Miles in a straight line.</p>
    ${outsideList(rows)}</section>`;
}
function planSeaHtml(start, name, n) {
  const within = PLAN.within ? `within ${PLAN.within} miles of` : 'at any distance from', only = PLAN.kind === 'sea';
  const head = `<h2>Beaches and sea ${esc(within)} ${esc(name)}</h2>`;
  if (!WATERS) { wantWaters(() => { const box = document.getElementById('results'); if (box && route.view === 'plan') { box.innerHTML = planResultsHtml(); if (NEXT) nxMountPlanMap(); } });
    return `<section class="block sea">${head}<p class="meta">Looking for beaches…</p></section>`; }
  const { rows, count } = P.seaNear(WATERS.waters, start, PLAN.within, n);
  if (!count) { if (!only) return '';
    const far = P.seaNear(WATERS.waters, start, 0, 1).rows[0], reach = far ? reachFor(far.km / MILE_KM) : 0;
    return `<section class="block sea"><h2>No beach or sea bathing water ${esc(within)} ${esc(name)}</h2>${far && PLAN.within ? `<p class="sec-lede">The nearest is <a href="water/${encodeURIComponent(far.id)}/">${esc(far.name)}</a>, ${esc(P.milesSaid(far.km, far.dir))}.</p>
      <p><button type="button" class="btn" data-do="plan-within" data-within="${reach}">${reach ? `Look within ${reach} miles` : 'Look at any distance'}</button></p>` : ''}</section>`; }
  if (COMPARE) wantBeaches(() => { const box = document.getElementById('results'); if (box && route.view === 'plan') { box.innerHTML = planResultsHtml(); if (NEXT) nxMountPlanMap(); } });
  const guards = rows.some(w => w.lifeguards), windy = COMPARE ? rows.filter(w => { const b = beachRow(w.id); return b.w && isNum(b.w[PLAN.day]); }) : [];
  const windLine = id => windy.some(w => w.id === id) ? `<span class="sea-w">Wind up to ${beachRow(id).w[PLAN.day]} mph ${esc(dayWord(PLAN.day))}</span>` : '';
  return `<section class="block sea">${head}<p class="sec-lede">${count === 1 ? 'One official bathing water' : `${count} official bathing waters`}${count > rows.length ? `, the nearest ${rows.length} here` : ''}, nearest first. Miles in a straight line.</p>
    <ul class="outside-list${PLAN.kind === 'sea' ? ' nx-seapins' : ''}">${rows.map((w, i) => `<li${PLAN.kind === 'sea' ? ` data-pin="water:${esc(w.id)}"` : ''}>${PLAN.kind === 'sea' ? `<i class="nx-seanum" aria-hidden="true">${i + 1}</i>` : ''}<a href="water/${encodeURIComponent(w.id)}/">${esc(w.name)}</a> <span class="meta">${esc(w.where)} · ${w.km < .1 ? 'your start' : esc(P.milesSaid(w.km, w.dir))}</span>${seaLine(w.id, PLAN.day)}${windLine(w.id)}${w.lifeguards ? '<span class="guards">RNLI lifeguards in season</span>' : ''}</li>`).join('')}</ul>
    ${seaNote(rows.map(w => w.id), PLAN.day) || (WATERS.waves ? '<p class="meta">Wave heights are given for today and tomorrow only: forecasts further ahead did not pass our check.</p>' : '')}
    ${windy.length ? `<p class="meta">${WIND_NOTE} It is the highest from 07:00 to 19:00 and is not advice on whether to swim.</p>` : ''}
    <p class="meta">SwimSignal makes no pollution forecast for the sea, so these have no level. Each page shows what the official source publishes, with dates, and any pollution warning it gives.${guards ? ` Lifeguards are not on duty all year: a beach's page links the RNLI's dates. From the RNLI's list of its lifeguard units; a council's or a club's are not on it. Contains Open Data licensed under the <a href="${RNLI_LICENCE}">GIS Open Data Licence</a>.` : ''}</p></section>`;
}
function planHtml() {
  const day = PLAN.day, f = PLAN.from, typed = planTyped !== null ? planTyped : f && !f.here ? f.name : '';
    return `${bar()}<main id="main" class="home view-plan">
    <section class="opening slim"><h1 id="title" tabindex="-1">Plan a swim</h1>
      ${f ? '' : '<p class="lede">Search a town, a postcode, a river or a place. You get a best bet, a plan B and the rest within reach.</p>'}
      <form class="ask" role="search" onsubmit="return false">
        <label class="sr" for="from">Where: a town, a postcode, a river or a place</label>
        <div class="field">${IC.pin}<input id="from" type="search" placeholder="Town, postcode, river or place" autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false" enterkeyhint="search" value="${esc(typed)}"></div>
        <div id="offers">${offersHtml(typed)}</div>
        <p class="near"><button type="button" class="textbtn" data-do="plan-here">${IC.pin}Start from where I am</button><span class="meta" id="here-note">${esc(hereNote)}</span></p>
      </form>
    </section>
    ${stale()}
    <div class="home-body">
      ${dayTabsHtml(plainTabs(), day, 'Day of the swim', d => planLink(d))}
      <p class="picks"><label for="plan-act">Doing<select id="plan-act">${[['', 'Swimming'], ['paddle', 'Kayak or canoe'], ['sup', 'Paddleboard']].map(([k, w]) => `<option value="${k}"${(k ? PLAN.act === k : !PLAN.act || PLAN.act === 'swim') ? ' selected' : ''}>${w}</option>`).join('')}</select></label>
        <label for="plan-within">How far<select id="plan-within">${[...RADII, 0].map(m => `<option value="${m}"${PLAN.within === m ? ' selected' : ''}>${m ? `${m} miles` : 'Any distance'}</option>`).join('')}</select></label></p>
      ${PLAN.kind !== 'all' ? `<p class="kind-on"><span>Only ${esc(({ river: 'rivers', lake: 'lakes', sea: 'beaches and sea', designated: 'designated bathing waters' })[PLAN.kind] || PLAN.kind)}</span><button type="button" class="textbtn" data-do="plan-all">Show all waters</button></p>` : ''}
      <div id="answer">${planAnswerHtml()}</div>
      <div id="outing-box" class="outing-box"></div>
      <div id="results">${planResultsHtml()}</div>
      <p class="issued">${esc(P.issuedWords(DATA, now()).text)}.</p>
    </div>
    ${foot()}
  </main>${tabbar()}`;
}
// ------------------------------------------------------------------------------------------------ your outing
// A plan's outing (outing.js, the live site's own, with outingwatch.js and spotdate.js): when on the plan's day, the
// spot, a backup beside it, what for and where to meet; what would change the plan; the calendar file, the link to
// send, and alerts for its date. The script draws its own tile and answers its own controls, as on the live page:
// drawOuting(box, shown) is called after each draw of Plan, and the names it expects of its page are given below.
// It is kept as the plan is, in the plan's address and in this browser (PLAN_KEY), so an outing made on either design
// opens on the other.
//
// An outing opened from a link is shown, not kept (plan.js, planInvited): the plan kept here stays as it was until
// "Keep this outing". planArrived settles that once for each address that arrives (a link opened, Back, a link
// pasted over this one), never for this page's own changes, which planAddress writes and notes in planSeen.
function planAddress() {
  const h = planHash(PLAN);
  history.replaceState(null, '', HOME + '?view=plan' + h); planSeen = location.hash;
  if (!planPreview) try { localStorage.setItem(PLAN_KEY, planHash({ ...PLAN, compare: undefined })); } catch (e) { /* kept for this visit only */ }
}
function planArrived() {
  const hash = location.hash; if (planSeen === hash) { planOwn = false; return; }
  const kept = keptPlan(), had = hash.length > 1, started = planNew || planOwn;
  planPreview = !planOwn && planInvited(PLAN, kept, had, planPreview) && !(planNew && !planHasOuting(kept, dates()));
  planFresh = planPreview && (planNew || planFresh); planNew = false;
  planOff = planPreview && had ? planDayOff(hash, dates()) : null;
  // "Plan a swim here" with no outing still to come in this browser: kept at once, as on the live page.
  if (started && !planPreview) try { localStorage.setItem(PLAN_KEY, planHash({ ...PLAN, compare: undefined })); } catch (e) { /* kept for this visit only */ }
  planOwn = false;
  if (typeof OUTING_DAY !== 'undefined') OUTING_DAY = null;   // an address's day is not a change of day (outing.js, outingForDay)
  planSeen = hash;
}
// "Plan a swim here", on a place's page and in a comparison's column (plan.js, planFromSpot): the plan with that place
// as the outing's, starting from the place, on the day shown. Not for a point tapped on the map.
function canPlanHere(s) { return typeof planFromSpot === 'function' && !!s && Number.isFinite(s.lat) && Number.isFinite(s.lon) && !s.unlisted; }
// The plan a new outing starts from: the one kept here, as what this browser last chose to do on the water (plan.js,
// readActs: a kayak or a board chosen on the live page's Plan a swim), so the link and its words follow it.
function planBase() { const b = keptPlan(), a = actDefault(readActs(stored(ACTS_KEY))); return a ? { ...b, act: a } : b; }
// Where the plan kept here already starts within reach of the place, its start and distance stay (22 December 2026): until
// then "Plan" on a place moved the start to the place itself, and the town first typed was lost.
function planHereLink(s, day) {
  const base = planBase(), d = dates().includes(day) ? day : null, when = hourNow() || undefined, f = base.from;
  if (NEXT && f && !f.here && P.kmBetween(f, s) / MILE_KM <= (base.within || Infinity))
    return HOME + '?view=plan' + planHash({ ...PLAN_DEFAULT, day: d || base.day || dates()[0], within: base.within, from: f, spot: s.id, when, ...(OUTING_ACTS.includes(base.act) ? { act: base.act } : {}) });
  return HOME + '?view=plan' + planFromSpot(s, base, d) + (when ? `&when=${when}` : '');
}
// The way back to a plan from a place opened on it: the same start, distance and choices, on the day and at the time the
// place's page now shows. It is this browser's own plan, changed by its own swimmer, so it is kept, not shown as one from a
// link (planOwn). planBack: { hash, own }, noted while Plan is on screen and let go on any page but a place's.
let planBack = null, planOwn = false;
function planReturn() {
  const p = readPlan(planBack.hash, dates(), keptPlan()), s = spotOf(route.id), h = hourNow();
  const when = J && p.when && J.hourOf(p.when) === h ? p.when : h || undefined;
  return HOME + '?view=plan' + planHash({ ...p, compare: undefined, day: s ? placeDay(s) : p.day, when });
}
// Plan in the header and the phone's bar: back to the plan a place was opened from; else the swim kept here, unchanged,
// while its day is still to come; else a plan on the day and at the time shown.
function planTab() {
  if (route.view === 'plan') return planLink(nxDay());
  if (planBack && route.screen === 'place') return planReturn();
  const k = keptPlan(); if (planHasOuting(k, dates())) return planLink(k.day);
  return planLink(nxDay(), { spot: undefined, backup: undefined, finish: undefined, meet: undefined, sent: undefined, ...(hourNow() ? { when: hourNow() } : {}) });
}
function planHereWords() { const a = planBase().act; return OUTING_FINISH_ACTS.includes(a) && typeof OUTING_ACT_WORDS === 'object' ? `Plan ${OUTING_ACT_WORDS[a][1]} here` : 'Plan a swim here'; }
// A place's own file, into the place itself, as the live page does (index.html, spotDetail): the outing reads the
// guide, the link between two places and a paddle's stretches from the place it was given.
async function spotDetail(s) {
  if (!s || s.detail_loaded || s.detail_missing) return s;
  if (!details.get(s.id)) await loadDetail(s.id);
  const got = details.get(s.id), d = got && got.detail;
  if (d) { for (const k of ['guide', 'linked', 'stretches']) if (k in d) s[k] = d[k]; s.detail_loaded = true; } else s.detail_missing = true;
  return s;
}
// The two readings the outing's conditions give beside the weather, in the shape the live page's tiles have
// (index.html, waterTile and riverTile): the figure, whether it is measured, and the level's own word.
function outWater(w, e, kind) {
  const t = P.waterTemp({ water_temp: w, water_temp_est: e, kind }, today(), now()); if (!t) return null;
  return /^Measured/.test(t.note) ? { live: true, fig: `${Math.round(w.temp_c)}°`, unit: 'C', say: esc(t.note) }
    : { fig: `${e.temp_c}°`, unit: /provisional/i.test(t.note) ? 'C, provisional estimate' : 'C, estimated',
      // After midnight the last build's figure is yesterday's (model.js, waterTemp: dated), and says so first.
      say: esc(t.dated ? `Estimated for ${P.weekday(t.dated)}, the last update's day. ${t.note}` : t.note), ...(t.dated ? { forDay: P.weekday(t.dated) } : {}) };
}
function outLevel(rs) {
  if (!rs || (!rs.stale && P.isNil(rs.level_m))) return null;
  const lake = rs.water === 'lake', label = lake ? 'Lake level' : 'River level'; if (rs.stale) return { label, fig: '–' };
  const lo = rs.typical_low_m, hi = rs.typical_high_m, ranged = !P.isNil(lo) && !P.isNil(hi) && hi > lo;
  const word = lake ? (!ranged ? '' : rs.level_m < lo ? 'Below its usual range' : rs.level_m > hi ? 'Above its usual range' : 'In its usual range')
    : (({ low: 'Low water', normal: 'Usual level', high: 'High water', 'very high': 'Very high water' })[rs.label] || '') + (rs.label === 'very high' ? ', above its usual range' : '');
  return { label, fig: num(rs.level_m, 2), word, vis: '' };
}
// How much evidence sits behind a column's level (evidence.js; index.html, planEvidence): on a plan for today, a low
// level whose right now is not known; and whose overflows these are, with how the live warnings have done there,
// once the Accuracy page's figures are in.
let planWarn = null, planWarnAsked = false;
function planEvidence(s) {
  if (typeof evidenceNowGap !== 'function') return '';
  const line = [evidenceNowGap(s, PLAN.day === today() && dayLevel(s, PLAN.day) === 'low'), evidenceCompanyLine(s, planWarn)].filter(Boolean).join(' ');
  return line ? `<p class="ev-line">${line}</p>` : '';
}
function bindShareLink(b, m, url, title, copyLabel) {
  const touch = TOUCH && navigator.share; if (!touch) b.textContent = copyLabel;
  b.addEventListener('click', async () => {
    try { if (touch) await navigator.share({ title, url }); else { await navigator.clipboard.writeText(url); m.textContent = 'Link copied.'; } }
    catch (e) { if (e.name !== 'AbortError') m.textContent = url; } });
}
// What outing.js expects of its page, by the names it uses there. PLAN and the three flags are read where they are.
Object.defineProperties(window, { PLAN: { get: () => PLAN, configurable: true }, PLAN_PREVIEW: { get: () => planPreview, configurable: true },
  PLAN_OFF: { get: () => planOff, configurable: true }, PLAN_FRESH: { get: () => planFresh, configurable: true }, SAVED: { get: () => knownSaved(), configurable: true } });
Object.assign(window, { planAddress, keptPlan, keepPlan: () => { planPreview = false; planAddress(); }, spotDetail, planEvidence, bindShareLink,
  planFrom: () => { const p = PLAN && PLAN.from ? planPoint() : null; return p ? [p.lat, p.lon] : null; },
  km: (a, b) => P.kmBetween({ lat: a[0], lon: a[1] }, { lat: b[0], lon: b[1] }),
  tone: level => P.cls(level),
  // Why a place has its level on the plan's day: this page's own sentences for that day (model.js, answer).
  planWhy: (s, day) => esc((P.answer(s, day, DATA, now()).why || []).join(' ')),
  waterTile: outWater, riverTile: outLevel,
  // "13:21, 14 min ago", from this page's own issue line, in the three parts outing.js joins.
  issued: () => P.issuedWords(DATA, now()).text.replace(/^Issued /, '').replace(/, [^,]* ago$/, ''),
  ageMin: () => (P.issuedWords(DATA, now()).text.match(/, ([^,]*) ago$/) || [])[1] || '', ago: t => t,
  plainClick: e => !(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button),
  // A place's name in the tile, and its link to Saved, are plain links to these pages' own addresses: the page's own
  // click handler follows them, once, so the two names the script calls for that do nothing here.
  select: () => {}, openSaved: () => {},
  // The plan's own address from the site's root, where a link to send must point: plan/ on the site, as both designs read.
  planPath: () => { const u = new URL(PREVIEW ? HOME + '?view=plan' : 'plan/', document.baseURI); return u.pathname + u.search; },
  SITE_ROOT: new URL('./', document.baseURI), BRAND: 'SwimSignal', TOUCH,
  canPush: () => window.PVAlerts.capable(), pushSub: () => window.PVAlerts.subscription() });
if (window.PVAlerts) { const w = window.PVAlerts.where; Object.assign(window, { IOS: w.ios, IN_APP: w.inApp, STANDALONE: w.app, SAFARI_MAC: w.safari }); }
// The outing's tile, at the top of the plan's results, as on the live page: under a plan that has a start, or one
// that already has a spot. shown: the plan's places, nearest first in their groups, which the tile offers first.
function mountOuting() {
  const box = document.getElementById('outing-box'); if (!box || typeof drawOuting !== 'function') return;
  const start = PLAN.from ? planPoint() : null;
  // Only once the plan has a spot (kept with "Keep this plan", or from a link): the answer above offers the choices.
  if (!PLAN.spot) { const old = document.getElementById('outing'); if (old) old.remove(); return; }
  // Shut until asked for: time, watching and sharing are above it now. One from a link opens, for "Keep this outing".
  if (NEXT && !planPreview && OUTING_OPEN === null) OUTING_OPEN = false;
  drawOuting(box, start ? planSpots(DATA.spots, PLAN, s => P.kmBetween(start, s) / MILE_KM).groups.flat() : []);
  if (!planWarnAsked && typeof evidenceWarnings === 'function') { planWarnAsked = true;
    evidenceWarnings().then(W => { if (!W) return; planWarn = W;
      if (route && route.view === 'plan' && !(document.activeElement && box.contains(document.activeElement))) mountOuting(); }); }
}
// A change to the plan: kept in this browser as the live site keeps it, written to the address, and drawn.
function planSet(over) {
  // An outing made on the live site keeps its place here, but its time and the levels it was sent with were for its
  // own day: on another day they go, as the live plan drops them (plan.js, planKept).
  // In the next look the time is a choice beside the day, so it stays when the day changes (22 December 2026).
  if (over.day && over.day !== PLAN.day) { for (const k of [...(NEXT ? [] : ['when']), 'sent', 'lv', 'blv', 'flv']) delete PLAN[k]; if (NEXT && typeof OUTING_DAY !== 'undefined') OUTING_DAY = null; }
  PLAN = { ...PLAN, ...over }; planTyped = null;
  planAddress(); draw();
}
// A new start from the search: the outing's spots, its time, finish, meeting point and any shared stamp go, and so
// does designated waters alone. The day, distance, activity and kind of water stay: until 23 Dec 2026 the kind went too, as it
// had no control on the page ("Beaches" hid every river, 17 Dec 2026); its buttons now stand over the days.
const PLAN_FRESH = ['spot', 'backup', 'finish', 'when', 'meet', 'sent', 'lv', 'blv', 'flv', 'river', 'compare'];
function planFreshFrom(from, over = {}) { planPick = null; for (const k of PLAN_FRESH) if (!(NEXT && k === 'when')) delete PLAN[k]; planSet({ from, kind: PLAN.kind === 'designated' ? 'all' : PLAN.kind, ...over }); }
// A beach as the start: the beaches round it, itself first.
function planBeach(id) { const w = WATERS && WATERS.waters.find(x => x[1] === id); if (!w) return; planFreshFrom({ name: w[0].slice(0, 80), lat: w[3], lon: w[4] }, { kind: 'sea' }); planFocus(); }
function planFocus() { const h = document.getElementById('ans-h') || app.querySelector('#results h2'); if (h) { h.tabIndex = -1; h.focus({ preventScroll: false }); } }
function planTyping(v) {
  planTyped = v; const box = document.getElementById('offers'); if (box) box.innerHTML = offersHtml(v);
  planEnter = false;
  Promise.all([loadNear(v), loadScotland(v)]).then(() => { planRead = true; const again = document.getElementById('offers'); if (!again || planTyped !== v) return;
    again.innerHTML = offersHtml(v);
    // Enter pressed before the list of towns had been read: the first offer is taken now, as it would have been then.
    const first = again.querySelector('button'); if (planEnter && first) { planEnter = false; first.click(); return; }
    clearTimeout(hearTimer); if (v.trim().length < 2) return;
    hearTimer = setTimeout(() => { const n = again.isConnected && planTyped === v ? again.querySelectorAll('button').length : 0;
      if (n) say(`${n === 1 ? 'One suggestion' : `${n} suggestions`}. First: ${[...again.querySelector('button').childNodes].map(x => x.textContent.trim()).filter(Boolean).join(', ')}.`); }, 900); });
}
let planEnter = false, planRead = false;   // planRead: the towns have been looked for, so "Nothing found" is true

// ------------------------------------------------------------------------------------------------ a picture to share
// A place's forecast for the day shown, drawn into a picture on the device for a swim group's chat, in the earlier
// version's layout and type sizes (index.html, shareImage) with this page's colours and fonts. What it says is
// model.js's (pictureOf). Nothing leaves the device until the share sheet; without one (a desktop browser) the picture
// is saved instead. Drawn only when asked for: the build runs this file where there is no canvas.
function wrapText(g, text, x, y, maxW, lh) {
  let line = '';
  for (const w of String(text).split(' ')) { const t = line ? `${line} ${w}` : w;
    if (line && g.measureText(t).width > maxW) { g.fillText(line, x, y); y += lh; line = w; } else line = t; }
  if (line) { g.fillText(line, x, y); y += lh; }
  return y;
}
function saveFile(blob, name) { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000); }
// Said in the line under the place's name, looked up when said: the page may have been drawn again meanwhile.
const toolSaid = msg => { const t = document.getElementById('tool-said'); if (t) t.textContent = msg; };
async function sharePicture(s, day) {
  if (window.PVShare) return window.PVShare.card(s, day, 'post', HERO[s.id], DATA);
  const p = P.pictureOf(s, day, DATA, now()), W = 1080, H = 1350, c = document.createElement('canvas'); c.width = W; c.height = H;
  const v = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const g = c.getContext('2d'), F = v('--font-text'), FD = v('--font-display');
  if (document.fonts && document.fonts.load) await Promise.all([document.fonts.load(`600 66px ${FD}`), document.fonts.load(`600 30px ${F}`)]).catch(() => {});
  g.fillStyle = v('--bg'); g.fillRect(0, 0, W, H);
  // The site's header: the wordmark in teal on the paper, the host, and a hairline under them.
  g.fillStyle = v('--brand'); g.font = `600 56px ${FD}`; g.fillText(p.brand, 60, 96);
  g.fillStyle = v('--muted'); g.font = `600 30px ${F}`; g.textAlign = 'right'; g.fillText(location.host, W - 60, 96); g.textAlign = 'left';
  g.fillStyle = v('--line'); g.fillRect(0, 148, W, 2);
  g.fillStyle = v('--ink'); g.font = `600 66px ${FD}`; let y = wrapText(g, p.name, 60, 270, W - 120, 78);
  // An official notice first, with its rule beside it as on the page: a picture in a chat is read as the answer.
  if (p.notice) { const top = y + 44; g.fillStyle = v('--ink'); g.font = `600 34px ${F}`; y = wrapText(g, p.notice, 84, top, W - 144, 44);
    g.fillStyle = v('--notice-line'); g.fillRect(60, top - 32, 6, y - top - 2); }
  // The day it is for, then the answer as the page gives it that day: the live status first where it leads.
  g.fillStyle = v('--muted'); g.font = `600 32px ${F}`; y = wrapText(g, p.when, 60, y + 24, W - 120, 42);
  if (p.lead) { g.fillStyle = v('--ink'); g.font = `700 40px ${F}`; y = wrapText(g, p.lead, 60, y + 28, W - 120, 50) - 30; }
  g.fillStyle = v(`--k-${p.tone}`) || v('--ink'); g.font = `700 60px ${F}`; y = wrapText(g, p.head, 60, y + 40, W - 120, 70);
  if (p.why.length) { g.fillStyle = v('--muted'); g.font = `600 36px ${F}`; y = wrapText(g, p.why.join(' '), 60, y + 6, W - 120, 46); }
  if (p.notes.length) { g.fillStyle = v('--ink'); g.font = `500 30px ${F}`; y = wrapText(g, p.notes.join('. ') + '.', 60, y + 10, W - 120, 40); }
  // The five days: a bar in the level's colour, the day, the level with "risk" under it, and the rain.
  // As many columns as there are days: after midnight, before the next forecast, there are four.
  const cw = (W - 120) / Math.max(1, p.days.length); y += 30;
  p.days.forEach((d, i) => { const lx = 60 + i * cw;
    if (i) { g.fillStyle = v('--line'); g.fillRect(lx, y, 2, 230); }
    g.fillStyle = d.level ? v(`--${d.tone}`) : v('--unknown'); g.fillRect(lx, y, cw, 12);
    g.textAlign = 'center'; g.fillStyle = v('--muted'); g.font = `600 30px ${F}`; g.fillText(d.name, lx + cw / 2, y + 62);
    g.fillStyle = d.level ? v(`--k-${d.tone}`) : v('--muted'); g.font = `700 32px ${F}`; g.fillText(d.word, lx + cw / 2, y + 112);
    if (d.risk) g.fillText(d.risk, lx + cw / 2, y + 150);
    g.fillStyle = v('--muted'); g.font = `600 28px ${F}`; g.fillText(d.rain, lx + cw / 2, y + 200); g.textAlign = 'left'; });
  if (p.days.length) y += 230 + 40;
  g.fillStyle = v('--muted'); g.font = `500 28px ${F}`;
  if (p.caption) y = wrapText(g, p.caption, 60, y, W - 120, 38);
  y = wrapText(g, p.issued, 60, y + 16, W - 120, 38);
  // Cut the canvas to its content, then the place's own page for the day shown along the bottom.
  const out = document.createElement('canvas'); out.width = W; out.height = Math.min(H, Math.max(900, Math.round(y + 120)));
  const o = out.getContext('2d'); o.drawImage(c, 0, 0);
  o.fillStyle = v('--link'); o.font = `700 30px ${F}`; o.fillText(new URL(link({ id: s.id, day }), document.baseURI).href.replace(/^https?:\/\//, ''), 60, out.height - 50);
  const blob = await new Promise(res => out.toBlob(res, 'image/png'));
  if (!blob) throw new Error('the browser would not make the image');
  const file = new File([blob], `swimsignal-${s.id}.png`, { type: 'image/png' });
  if (navigator.canShare && navigator.canShare({ files: [file] })) {
    try { await navigator.share({ files: [file], title: `${s.name} · ${p.brand}` }); }
    catch (e) { if (e.name !== 'AbortError') { saveFile(blob, file.name); toolSaid('The share sheet would not open, so the picture was saved instead.'); } }
  } else { saveFile(blob, file.name); toolSaid('The picture has been saved to your downloads.'); }
}

// ------------------------------------------------------------------------------------------------ a text for a group chat
// The day shown as one short message (model.js, chatTextOf), for a swim group's WhatsApp or Messenger chat: a phone's
// share sheet with the text alone (the place's page for that day is its last words, so no second link is added),
// else the clipboard, with what happened said under the buttons where the reader is looking. Nothing is read back.
const chatShares = () => TOUCH && typeof navigator !== 'undefined' && !!navigator.share;
const chatSaid = msg => { const t = document.getElementById('chat-said'); if (t) t.textContent = msg; };
async function shareChatText(s, day, b) {
  const text = P.chatTextOf(s, day, DATA, now(), window.PVShare.placeUrl(s, day, route.hour), route.hour);
  if (chatShares()) { try { await navigator.share({ text }); } catch (e) { if (e.name !== 'AbortError') chatSaid('The share sheet would not open.'); } return; }
  try { await navigator.clipboard.writeText(text); }
  catch (e) { chatSaid(`Could not copy. The text is: ${text}`); return; }
  chatSaid(`Copied. Paste it into the group chat: ${text}`);
  if (b) { b.textContent = 'Copied'; setTimeout(() => { if (b.isConnected) b.textContent = 'Copy as text'; }, 2500); }
}

// ------------------------------------------------------------------------------------------------ a calendar file
// "Add to calendar" for the day shown (docs/USEFUL-IDEAS-2026-12.md, idea 12): the outing's own file (outing.js,
// outingIcs, with spotdate.js's lines), made in this browser and sent nowhere. A whole-day event, "Swim: <place>",
// with the outing's line to check before going, the place's page for that day, and its guide's confirmed parking and
// getting-in facts where the place's own file has come. No level, as the outing's file (docs/DESIGN.md, "Ported: the
// outing"): it would be out of date by the time the calendar shows it.
function placeIcs(s, day) {
  const got = details.get(s.id), full = got ? { ...s, ...(got.detail || {}) } : s;
  const text = outingIcs({ day, when: route.hour || null, act: null, meet: null, finish: null, backup: null, plan: null, host: location.hostname,
    main: { id: s.id, name: s.name, url: new URL(link({ id: s.id, day, hour: route.hour || null }), document.baseURI).href, practical: typeof outingPractical === 'function' ? outingPractical(full) : [] } });
  saveFile(new Blob([text], { type: 'text/calendar;charset=utf-8' }), `swimsignal-${s.id}-${day}.ics`);
  chatSaid(`Calendar file saved for ${P.longDate(day)}. Open it to add the day. It has no level, which would go out of date: check here before you go.`);
}

// ------------------------------------------------------------------------------------------------ hearing when it changes
// At a place at moderate risk or higher, under the answer and over "Plan a swim here", the earlier app's way to hear
// about it (index.html, mountClear; docs/DESIGN.md, "The day it is forecast low" and "Back to low risk, asked for"):
// alerts for the first day ahead forecast low, or, once the build turns it on (DATA.push.clears), one message when the
// place is back to low risk. The rules and words are lists.js's (clearDay, clearAlert), shared with the earlier app.
// Whether alerts are on is outing.js's outingPushState, which asks the browser nothing. Ported 1 Dec 2026: until then
// it was only at classic/.
const clearMem = new Map();   // kind -> the list as last sent, where this browser cannot keep it
async function mountClear(s) {
  const el = document.getElementById('clear-line'); if (!el || !s || s.unlisted || !DATA.push) return;
  const kind = DATA.push.clears === true ? 'low' : 'date', raised = rank(level(s)) >= 1;
  if (kind === 'low' && level(s) === 'low') forgetClear(s.id);   // seen at low risk: the Worker has answered it, or will at once
  const date = raised ? clearDay(s) : null;
  if (!raised || (kind === 'date' && !date) || typeof outingPushState !== 'function' || typeof SpotDate !== 'object') return;
  const st = await outingPushState();
  if (!el.isConnected || !route || route.id !== s.id) return;   // the page moved on meanwhile
  const D = SpotDate, endpoint = st.sub && st.sub.endpoint, msg = document.getElementById('clear-msg');
  const stored = () => { try { return localStorage.getItem(kind === 'low' ? CLEARS_KEY : D.DATES_KEY); } catch (e) { return null; } };
  const read = () => clearMem.get(kind) || (kind === 'low' ? keptClears(stored(), endpoint, today()) : D.keptDates(stored(), endpoint, today()));
  const isOn = () => kind === 'low' ? read().some(c => c.spot === s.id) : D.hasDate(read(), s.id, date);
  const day = date ? P.weekday(date) : '';
  const paint = () => {
    el.innerHTML = clearAlert({ state: st.state, kind, date, on: isOn(), saved: link({ view: 'saved' }) + '#alerts' });
    el.querySelectorAll('[data-clear]').forEach(b => b.addEventListener('click', async () => {
      const turnOn = b.dataset.clear === 'add', next = kind === 'low' ? withClear(read(), s.id, turnOn, today()) : D.withDate(read(), s.id, date, turnOn);
      b.disabled = true; msg.textContent = '';
      try {
        if (kind === 'low') { await sendClears(DATA.push.url, st.sub, next); clearMem.set(kind, next);
          try { localStorage.setItem(CLEARS_KEY, JSON.stringify({ endpoint, clears: next })); } catch (e) { /* kept in memory for the page */ } }
        else { await D.sendDates(DATA.push.url, st.sub, next); clearMem.set(kind, next); D.storeDates(st.sub, next); }
        paint(); if (turnOn) countAction(kind === 'low' ? 'lowalert' : 'dayalert');   // once the alert service took it
        msg.textContent = kind === 'low' ? (turnOn ? 'You will be told when this spot is back to low risk.' : 'This alert is off.') : turnOn ? `Alerts are on for ${day}.` : `Alerts are off for ${day}.`;
        const again = el.querySelector('[data-clear]'); if (again) again.focus({ preventScroll: true });
      } catch (e) { b.disabled = false; msg.textContent = `Could not change ${kind === 'low' ? 'this alert' : 'alerts for this date'}: ${e.message}.`; }
    }));
  };
  // "Watch this swim" (returning.js, PVReturn), where it is loaded, is the way to ask about one day: this offers no second
  // one. An alert already on for the day still shows, with the way to stop it.
  if (kind === 'date' && window.PVReturn && !isOn()) return;
  paint();
}
// At a saved place with a daily forecast, once the build turns it on (DATA.push.suits, DIPCAST_PUSH_SUITS): the days that
// suit you (docs/DESIGN.md, "Days that suit you"; the Worker's suits.js). Under the place's other alert, over "Plan a
// swim here". The words, the form and what is kept are lists.js's (suitAlert, keptSuits, withSuit, sendSuits).
const suitMem = { list: null, editing: null };   // the list as last sent, where this browser cannot keep it; the place being edited
async function mountSuits(s) {
  const el = document.getElementById('suit-line'); if (!el || !s || s.unlisted || !DATA.push || DATA.push.suits !== true) return;
  if (!savedIds().includes(s.id) || !daily(s) || typeof outingPushState !== 'function' || typeof suitAlert !== 'function') return;
  const st = await outingPushState();
  if (!el.isConnected || !route || route.id !== s.id) return;   // the page moved on meanwhile
  const endpoint = st.sub && st.sub.endpoint, msg = document.getElementById('suit-msg');
  const read = () => suitMem.list || (() => { try { return keptSuits(localStorage.getItem(SUITS_KEY), endpoint); } catch (e) { return []; } })();
  const water = s.kind === 'river' && !!s.water_temp_days && Array.isArray(s.water_temp_days.days) && s.water_temp_days.days.length > 0;
  const paint = () => {
    const list = read(), pick = list.find(p => p.spot === s.id) || null, editing = suitMem.editing === s.id;
    el.innerHTML = suitAlert({ state: st.state, pick, editing, water, full: !pick && list.length >= SUITS_MAX, saved: link({ view: 'saved' }) + '#alerts' });
    el.querySelectorAll('[data-suit]').forEach(b => b.addEventListener('click', async () => {
      const act = b.dataset.suit; msg.textContent = '';
      if (act === 'edit' || act === 'cancel') { suitMem.editing = act === 'edit' ? s.id : null; paint();
        const f = el.querySelector(act === 'edit' ? 'select' : '[data-suit]'); if (f) f.focus({ preventScroll: true }); return; }
      const next = withSuit(read(), s.id, act === 'save' ? suitPicked(el) : null);
      b.disabled = true;
      try {
        await sendSuits(DATA.push.url, st.sub, next); suitMem.list = next; suitMem.editing = null;
        try { localStorage.setItem(SUITS_KEY, JSON.stringify({ endpoint, suits: next })); } catch (e) { /* kept in memory for the page */ }
        paint();   // not counted: the action counter (actions/) takes a fixed list of events, and this is not on it yet
        msg.textContent = act === 'save' ? 'Alert on. You will get a message when a coming day here matches.' : 'This alert is off.';
        const again = el.querySelector('[data-suit]'); if (again) again.focus({ preventScroll: true });
      } catch (e) { b.disabled = false; msg.textContent = `Could not change this alert: ${e.message}.`; }
    }));
  };
  paint();
}
// ------------------------------------------------------------------------------------------------ one place
const placeDay = s => { const ds = P.dates(DATA); return ds.includes(route.day) ? route.day : ds[0] || today(); };
function kindLine(s) {
  if (s.unlisted) return ['Unlisted point: not hand-checked', s.kind === 'lake' ? 'Lake' : s.kind === 'river' ? 'River' : ''].filter(Boolean).join(' · ');
  const lake = s.kind === 'lake' && !/\b(water|mere|tarn|lake|loch|pond|reservoir|llyn)\b/i.test(s.name + ' ' + (s.river || ''));
  return [s.river, lake ? 'Lake' : '', s.area, s.source === 'designated' ? 'Designated bathing water' : ''].filter(Boolean).join(' · ');
}
// Under it, or alone, the dangers in the water the place's guide gives (guides.py, danger_note), so that a phone shows them
// without a tap. They are no advice or rule, so they change no level, suggestion or count.
function officialHtml(o, danger) {
  const d = Array.isArray(danger) ? danger : [];
  if (!o && !d.length) return '';
  return `<section class="official" aria-labelledby="official-h"><h2 id="official-h">${esc(o ? o.title : 'Danger in the water')}</h2>`
    + (o ? o.items.map(i => `<p class="o-line">${esc(i.line)}</p><p class="o-src">${i.link ? `<a href="${esc(i.link)}">Open the ${esc(i.publisher)} page</a>. ` : ''}${esc(i.checked)}</p>`).join('') + `<p class="o-first">${esc(o.first)}</p>` : '')
    + d.map(x => `<p class="o-line">${esc(x.text)}</p><p class="o-src"><a href="${esc(x.link)}">Source: ${esc(x.source)}</a></p>`).join('') + '</section>';
}
// The level is the short part ("Low risk"). What it is a risk of goes on its own smaller line under it. The words and
// their order are the model's, unchanged, so a screen reader hears the same sentence as before.
// What set a level that is not the spill forecast's, said beside it (31 December 2026): a bare "High risk" did not say
// of what until the line below the five days. DESIGN.md, "A level set by the Environment Agency's rating".
const SET_BY = { record: 'rated poor', water: 'from the E. coli estimate', sample: 'from a recent water sample', algae: 'algae at the last check' };
const setBy = a => SET_BY[a.by] && a.head === `${capFirst(a.level)} risk` ? ` <span class="lv-of">${SET_BY[a.by]}</span>` : '';
function headHtml(head) {
  const m = /^(.+ risk) (from .+)$/.exec(String(head || ''));
  return m ? `<span class="lv-word">${esc(m[1])}</span> <span class="lv-of">${esc(m[2])}</span>` : esc(head);
}
// Where the level sits among the four. It steps by level, not by score: a poor rating can set the level whatever the
// score. A place with no monitored overflow has no level, so it gets no scale. Hidden from screen readers because the
// heading above already says the level in words.
const SCALE = [['low', 'Low'], ['moderate', 'Moderate'], ['high', 'High'], ['very high', 'Very high']];
function scaleHtml(a) {
  const at = rank(a.level);
  if (at < 0 || !/\brisk\b/.test(String(a.head || ''))) return '';
  return `<div class="scale ${a.cls}" aria-hidden="true">${SCALE.map(([, word], i) =>
    `<span class="step${i <= at ? ' on' : ''}${i === at ? ' cur' : ''}"><i></i>${word}</span>`).join('')}</div>`;
}
function answerHtml(s, day) {
  const a = P.answer(s, day, DATA, now()), o = P.official(s), issued = P.issuedWords(DATA, now()), steps = P.nextSteps(s, day, DATA.spots, miles);
  // The action's first sentence, up to its first full stop or colon, is the bold one. Split without a lookbehind:
  // Safari before 16.4 refuses that pattern, and one refused pattern stops the whole script.
  const act = String(a.act || ''), cut = act.search(/[.:]\s/), first = cut < 0 ? act : act.slice(0, cut + 1), rest = cut < 0 ? '' : act.slice(cut + 2);
  const raised = rank(a.level) >= 1 || !!o;
  const btn = (st, primary) => st.kind === 'nearby' ? `<a class="btn${primary ? ' primary' : ''}" href="#nearby" data-do="jump" data-to="nearby">${esc(st.label)}${IC.down}</a>`
    : st.kind === 'day' ? `<a class="btn${primary ? ' primary' : ''}" href="${link({ id: s.id, day: st.date })}" data-day="${st.date}">${esc(st.label)}</a>`
    : st.nearest ? `<p class="act-none">${esc(st.label)}. The nearest at lower risk is <a href="${link({ id: st.nearest.id, day })}">${esc(st.nearest.name)}</a>, ${esc(st.nearest.said)}, at ${esc(st.nearest.words.toLowerCase())}.</p>`
    : `<p class="act-none">${esc(st.label)}. <a href="#nearby" data-do="jump" data-to="nearby">See what is nearby</a></p>`;
  const unchecked = a.unchecked ? `<p class="unchecked">${esc(a.unchecked.text)} ${a.unchecked.link ? `<a href="${esc(a.unchecked.link)}">${esc(a.unchecked.words)}</a>.` : ''}</p>` : '';
  // One reason sits between the level and what to do. On a phone the others (class "after") are drawn under the action
  // (preview.css), so the action is on the first screen; the page's own order is unchanged.
  return `<section class="answer" aria-labelledby="answer-h">
    <p class="when" id="when">${esc(a.dateLabel)}${a.everyDay ? ' <span class="when-note">The level here is the same every day.</span>' : ''}</p>
    ${a.lead ? `<p class="lead">${esc(a.lead)}</p>` : ''}
    <h2 class="level ${a.cls}" id="answer-h">${headHtml(a.head)}</h2>
    ${scaleHtml(a)}
    ${a.modelled ? `<p class="why${a.why.length ? ' after' : ''}">${esc(a.modelled)}</p>` : ''}
    ${a.why.length ? `<p class="why">${(NEXT ? [nxWhy(s, day), ...a.why.slice(1)] : a.why).map(esc).join(' ')}</p>` : ''}
    ${a.clears ? `<p class="why${a.why.length || a.modelled ? ' after' : ''}">${esc(a.clears)}</p>` : ''}
    ${a.apart ? `<p class="apart after">${esc(a.apart)}</p>` : ''}
    ${raised ? `<div class="act"><p class="act-line"><b>${esc(first)}</b>${rest ? ' ' + esc(rest) : ''}</p>${steps.length ? `<div class="act-go">${steps.map((st, i) => btn(st, i === 0)).join('')}</div>` : ''}${unchecked}</div>`
      : `<p class="act-plain">${esc(a.act)} <a href="#nearby" data-do="jump" data-to="nearby">Compare places nearby</a></p>${unchecked}`}
    ${a.notes.map(t => `<p class="scope">${esc(t)}</p>`).join('')}
    ${flowHtml(s)}
    <p class="issued">${esc(issued.text)} · A forecast, not a water test: check the signs at the water.</p>
  </section>`;
}
// A different hazard, in the answer on every day's view (docs/DESIGN.md, "River high and flood alerts", 3 October
// 2026): the river high or rising fast at a gauge on the place's own river, any Environment Agency flood alert or
// warning in force here, and a Thames stream warning in force for its reach. In ink, never a level's colour, and not
// part of the level. The facts and words are experience.js's (flowFacts, flowSentence, thamesStreamLine), as the
// earlier app's flowLine says them. Until 1 Dec 2026 the redesign showed them only in "The place", thousands of
// pixels down the page.
function flowHtml(s) {
  const f = typeof flowFacts === 'function' ? flowFacts(s, now(), DATA.generated_at) : [];
  const th = typeof thamesStream === 'function' && (thamesStream(s, now()) || {}).state === 'warning' ? thamesStreamLine(s, now(), true, { bold: true, tail: false }) : '';
  if (!f.length && !th) return '';
  return `<p class="flow">${[...f.map(x => flowSentence(x, true)), th].filter(Boolean).join(' ')} A separate hazard, not part of the pollution level.</p>`;
}
// Flood warnings the build could not check, or could not match to this place, and every place in Scotland, which the
// Environment Agency's service does not cover: a quiet line with the conditions, never the answer's bold one, so that no
// line is never taken for no warning (docs/DESIGN.md, "A flood check that failed says so", 25 December 2026). The words
// for the first two are experience.js's.
const SEPA_FLOODS = 'https://flood.sepa.org.uk/updates';
function floodNotSaid(s) {
  const at = [s, now(), DATA.generated_at];
  const t = s.area === 'Scotland' ? `Flood warnings are not checked for places in Scotland. <a href="${SEPA_FLOODS}">See SEPA</a>.`
    : typeof floodUnchecked !== 'function' ? '' : floodUnchecked(...at) ? floodUncheckedLine(true) : floodUnmatched(...at) ? floodUnmatchedLine(true) : '';
  return t ? `<p class="meta flood-not">${t}</p>` : '';
}
// The day's conditions at the place: rain, air, daylight, thunder and a high UV, and the water's temperature for today
// (and at a river from October to December, for the next four days: model.js, waterTemp).
// At a lake, one line under them on which shore the day's wind falls (model.js, answer: shore). Under the answer on a
// phone; under the photo on a wide screen, where they describe the place as the photo does.
// The lake's picture from space (condsHtml) asks for its file only when it comes within 300 px of the screen. Chrome's
// own lazy loading fetches an image up to 1,250 px away, so on a phone, where the picture sits 1,100 px below the first
// screen, it was fetched with the page and a phone Lighthouse run gave 150 ms more LCP (docs/LAKE-SATVIEW-2026-12.md).
function mountSatview() {
  const imgs = [...app.querySelectorAll('.satview img[data-src]')];
  const go = i => { i.src = i.dataset.src; i.removeAttribute('data-src'); };
  if (!imgs.length) return;
  if (!('IntersectionObserver' in window)) return imgs.forEach(go);
  const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { io.unobserve(e.target); go(e.target); } }), { rootMargin: '300px 0px' });
  imgs.forEach(i => io.observe(i));
}
function conditionValue(c, s) {
  const gauge = c.k === 'River level' || c.k === 'Lake level';
  const t = gauge ? Date.parse(s.river_state.observed_at) : NaN;
  const mins = Math.floor((now() - t) / 60000);
  const elapsed = gauge && window.DATA && c.v !== 'No current reading' && mins >= 0
    ? ` (${mins < 60 ? mins + ' min' : Math.floor(mins / 60) + ' h'} ago)` : '';
  return `<dd${gauge ? ` data-gauge-spot="${esc(s.id)}"` : ''}>${esc(c.v)}${elapsed}${c.note ? `<span>${esc(c.note)}</span>` : ''}</dd>`;
}
function refreshGauge() {
  if (!DATA || document.hidden) return;
  for (const el of document.querySelectorAll('[data-gauge-spot]')) {
    const s = spotOf(el.dataset.gaugeSpot), c = s && P.gaugeCondition(s, now());
    if (c) el.outerHTML = conditionValue(c, s);
  }
}
function condsHtml(s, day) {
  const a = P.answer(s, day, DATA, now());
  const flood = floodNotSaid(s);
  if (!a.conditions.length && !a.shore && !a.lakeSat && !a.satview && !flood) return '';
  return `<section class="condbox" aria-label="Conditions ${esc(dayWord(day))}"><h2 class="conds-h">Conditions ${esc(dayWord(day))}</h2>`
    + (a.conditions.length ? `<dl class="conds">${a.conditions.map(c => `<div><dt>${esc(c.k)}</dt>${conditionValue(c, s)}</div>`).join('')}</dl>` : '')
    // A dated Landsat reading of the lake's surface, behind DIPCAST_LAKE_SAT (model.js, lakeSatSaid): its own line, as
    // the shore's is, and never part of the water figure.
    + (a.lakeSat ? `<p class="shore sat"><b>Satellite reading.</b> ${esc(a.lakeSat)}</p>` : '')
    // The lake from space, behind DIPCAST_LAKE_SATVIEW (model.js, lakeSatviewSaid), beside the Landsat line: the
    // newest clear picture, lazy, with its size so nothing moves; at an often-green lake its line and latest clear date;
    // how we know, folded.
    + (a.satview && !(s.lake_space && !a.satview.green) ? `<figure class="satview">${a.satview.img && !s.lake_space ? `<img data-src="${esc(a.satview.img)}" width="${a.satview.w}" height="${a.satview.h}" alt="${esc(a.satview.alt)}" loading="lazy" decoding="async">` : ''}`
      + (a.satview.green ? `<p class="sat-green"><b>${esc(a.satview.green)}</b> ${esc(a.satview.greenMeans)}${a.satview.latest ? ` ${esc(a.satview.latest)}` : ''}</p>` : '')
      + (s.lake_space ? '</figure>' : `<figcaption>${esc(a.satview.caption)}</figcaption>`
      + `<details class="satview-how"><summary>How we know</summary><p>${esc(a.satview.how)}</p></details></figure>`) : '')
    + (a.shore ? `<p class="shore"><b>Lake shore.</b> ${esc(a.shore)}</p>` : '')
    // Under the water figure when it is below 15 °C: the RNLI's advice, cited (model.js, coldSaid).
    + (a.cold ? `<p class="shore cold"><b>Cold water.</b> ${esc(a.cold)} <a href="${esc(P.COLD_URL)}">RNLI: cold water shock</a></p>` : '') + flood + '</section>';
}
// The score on its four bands (levels.js, SPILL_CUTS), for the section and for its tile: the band it falls in takes
// its colour, a mark sits at the score, and on days 3 to 5 a line under the bands gives the range from the other rain runs.
const meter = (m, c) => { const edges = [0, ...m.cuts, 100], names = ['low', 'moderate', 'high', 'very high'];
  const at = names.findIndex((_, i) => m.score >= edges[i] && (m.score < edges[i + 1] || i === 3));
  return `<span class="meter" aria-hidden="true">${names.map((n, i) => `<i class="seg${i === at ? ' on ' + c : ''}" style="width:${edges[i + 1] - edges[i]}%"></i>`).join('')}<i class="at" style="left:${Math.min(99, Math.max(1, m.score))}%"></i>${m.band ? `<i class="band" style="left:${m.band[0]}%;width:${Math.max(2, m.band[1] - m.band[0])}%"></i>` : ''}</span>
    <span class="meter-key" aria-hidden="true">${names.map((n, i) => `<span style="width:${edges[i + 1] - edges[i]}%">${capFirst(n)}</span>`).join('')}</span>`; };
function behindHtml(s, day) {
  const L = P.ledger(s, day, DATA, now());
  // The score on each of the five days, the day shown marked: at a water rated poor every tab reads "High", and this
  // is where the days differ.
  const spark = w => `<span class="spark" role="img" aria-label="${esc('Sewage spill risk by day: ' + w.map(d => `${d.name} ${d.score === null ? 'none' : d.score}`).join(', '))}">${w.map(d =>
    `<span class="sp${d.on ? ' on' : ''}"><i class="${d.cls}" style="height:${d.score === null ? 2 : Math.max(3, Math.round(d.score * 0.56))}px"></i><b>${d.score === null ? '–' : d.score}</b><span>${esc(d.name)}</span></span>`).join('')}</span>`;
  return `<section class="behind" aria-labelledby="behind-h"><h2 id="behind-h">Behind the level</h2>
    <dl class="ledger">${L.map(r => `<div class="lg lg-${r.key}"><dt>${esc(r.label)}</dt>
      <dd>${r.value ? `<span class="lg-value ${r.cls}">${esc(r.value)}${r.word ? `<span class="lg-word"> · ${esc(r.word)} on its own</span>` : ''}</span>` : ''}${r.meter ? meter(r.meter, r.cls) : ''}${r.lines.slice(0, 1).map(t => `<span class="lg-line">${esc(t)}</span>`).join('')}${r.week ? spark(r.week) : ''}${r.lines.slice(1).map(t => `<span class="lg-line dim">${esc(t)}</span>`).join('')}</dd></div>`).join('')}</dl>
    <p class="meta"><a href="methods.html">How the forecast is made</a> · <a href="verification.html">How accurate it has been</a></p></section>`;
}
// The space before a stop on the line, in px, from the water between it and the one before: the square root keeps a
// 30 km gap readable beside a 300 m one.
const gapPx = km => Math.round(Math.min(72, 6 + 16 * Math.sqrt(Math.max(0, km))));
// The spill map (plume.js, the live site's own; docs/PLUME-MAP-2026-10.md): where water from the spills reported
// upstream in the last 48 hours may be, moved at the forecast's travel time, with a slider from 48 hours before the
// update to 48 after. A model estimate, said so on every line. After "Upstream" on a listed place with a daily
// forecast. The script, the map's library and the place's three files (its routes, the replay and the trace) are
// asked for when its place on the page comes within a screen of view, not before. A lake has no routes file (the
// replay gives no travel times there; plume.py, write_plumes), so its files are not asked for: each was a 404 in the
// console on every lake's page. A river place the build could not place loses the section quietly. What is drawn is kept and put back when the
// page is drawn again, so the slider stays where it was left.
let plume = null, plumeLib = null;   // plume: { id, el, map }
const plumeWanted = s => !s.unlisted && s.kind !== 'lake' && !!s.detail_file && daily(s);
const plumeGone = () => { if (plume && plume.map) plume.map.remove(); plume = null; };
function mountPlume(s) {
  const slot = document.getElementById('plume-slot'); if (!slot) { plumeGone(); return; }
  if (plume && plume.id === s.id) { slot.replaceWith(plume.el); return; }
  plumeGone();
  // Empty, it takes no room and draws no rule, but is still on the page for the browser to say when it is near.
  const el = document.createElement('div'); el.id = 'plume-host'; el.className = 'spill'; slot.replaceWith(el);
  const mine = plume = { id: s.id, el, map: null };
  const go = () => {
    plumeLib = plumeLib || new Promise((ok, no) => { const sc = document.createElement('script'); sc.src = 'plume.js'; sc.onload = ok; sc.onerror = no; document.head.appendChild(sc); });
    plumeLib.catch(() => { plumeLib = null; });
    const get = p => loadJson(`data/${s.detail_file.replace(/\.json$/, p)}`).catch(() => null);
    Promise.all([plumeLib, window.PVMap.load(), get('-plume.json'), get('-replay.json'), get('-trace.json')]).then(([, , doc, replay, trace]) => {
      if (plume !== mine) return;
      if (!doc || !replay) return;
      const gen = Date.parse((replay.window && replay.window.to) || doc.generated_at);
      window.tiles = window.PVMap.tiles;   // plume.js draws on the page's own tiles where the page has them, by this name
      plumeStyle(document); el.classList.add('on'); el.innerHTML = plumeTile(s, doc, replay, gen, now()); mine.map = plumeBind(el, s, doc, replay, trace, gen);
    }).catch(() => { if (plume === mine) { el.classList.add('on'); el.innerHTML = '<p class="meta">The map of where spill water may be could not be loaded.</p>'; } });
  };
  if (!('IntersectionObserver' in window)) { go(); return; }
  const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); go(); } }, { rootMargin: '100% 0px' });
  io.observe(el);
}
// The place's river page, when the build wrote one (river/index.json; docs/DESIGN.md, "River pages"): the whole river,
// where the line above is only what is upstream of here.
// On the Wharfe, one line more: the Research Lab's replay of the storm of 12 to 19 December 2026 (lab/storm/), which is
// a record of past readings, not a forecast for this place (20 December 2026).
const STORM_RIVER = 'River Wharfe';
function riverLink(s) {
  const r = s.kind === 'river' && RIVERS && RIVERS[s.id];
  const storm = s.river === STORM_RIVER ? '<p class="meta river-page"><a href="lab/storm/">A storm on the Wharfe</a>: how the river rose from 12 to 19 December 2026, replayed from records in the Research Lab.</p>' : '';
  return (r ? `<p class="meta river-page"><a href="river/${encodeURIComponent(r[0])}/">The whole ${esc(r[1])}</a>: every storm overflow on it and the streams that feed it, which spilled in the last 48 hours, and where that water may be now.</p>` : '') + storm;
}
// The page on where this place's water comes from, at the places that have one (spots.json `water_from`).
const waterFromLink = s => s.water_from ? `<p class="meta river-page"><a href="water-from/?place=${encodeURIComponent(s.id)}">Where your water comes from</a>: the land that drains to this spot on one map, with a past storm to play.</p>` : '';
function upstreamHtml(s, day) {
  const got = details.get(s.id), head = '<h2 id="upstream-h">Upstream</h2>';
  if (!daily(s)) return `<section class="upstream" id="upstream" aria-labelledby="upstream-h">${head}<p class="sec-lede">${isolated(s) ? 'No river or beck is drawn into this lake, so no monitored overflow can be traced to it.' : 'The trace found no monitored storm overflow on the river network upstream of here.'}</p>
    <ol class="line"><li class="stop is-here"><span class="km"></span><span class="node" aria-hidden="true"></span><span class="stop-body"><b>${esc(s.name)}</b><span class="st">This place.</span></span></li>
    <li class="stop is-end" style="margin-top:28px"><span class="km"></span><span class="node" aria-hidden="true"></span><span class="stop-body"><span class="st">Nothing monitored upstream within ${(s.assumptions || {}).max_upstream_km ?? 60} km. Unmonitored outfalls and runoff are not traced.</span></span></li></ol>${riverLink(s)}</section>`;
  if (got === undefined) return `<section class="upstream loading" id="upstream" aria-labelledby="upstream-h">${head}<p class="meta">Reading the overflows upstream…</p></section>`;
  const L = P.riverLine(s, got && got.up, got && got.detail, DATA.spots, now(), day);
  // Neither file read (offline, or a failed request): the line would hold only other listed places and say "0 monitored
  // storm overflows", which reads as none upstream. Said as not read instead.
  if (!L.items.length || (!got.up && !got.detail)) return `<section class="upstream" id="upstream" aria-labelledby="upstream-h">${head}<p class="sec-lede">The list of overflows upstream could not be read just now. Try again in a minute.</p></section>`;
  // A long line is cut after the nearest few: the Avon at Warleigh Weir has 185 overflows upstream. What is left out
  // is counted by its status, and any overflow discharging further up is still drawn, so nothing spilling is hidden.
  const first = lineFirst(), whole = expanded.has(s.id) || L.items.length <= first + 2;
  const shown = whole ? L.items : L.items.slice(0, first), rest = whole ? [] : L.items.slice(first);
  const restO = rest.filter(i => i.kind === 'overflow'), count = m => restO.filter(i => i.mark === m).length;
  let prev = 0;
  const item = (it, tail = false) => { const gap = it.km - prev; prev = it.km; const mt = tail ? 16 : gapPx(gap);
    if (it.kind === 'place') return `<li class="stop is-place" style="margin-top:${mt}px"><span class="km">${esc(it.kmSaid)}</span><span class="node" aria-hidden="true"></span><span class="stop-body"><a href="${link({ id: it.id, day })}"><b>${esc(it.name)}</b></a><span class="st">Another listed place. <span class="${it.cls}">${esc(it.level)}</span> ${esc(dayWord(day))}.</span></span></li>`;
    const more = [it.company + (it.own ? `, as “${it.own}”` : ''), it.into ? `Into ${it.into}` : '', capFirst(it.where),
      it.spills === null ? '' : `${num(it.spills, 1)} spills a year, long-term average`, it.hours === null ? '' : `${num(it.hours, 1)} hours spilling in its latest annual return`,
      it.weight === null ? '' : `Model weight here: ${Math.round(it.weight * 100)}%`, it.upgrade && it.upgrade.stage ? `Upgrade: ${it.upgrade.stage}, by the company's own page` : ''].filter(Boolean);
    return `<li class="stop is-${it.mark}" style="margin-top:${mt}px"><span class="km">${esc(it.kmSaid)}</span><span class="node" aria-hidden="true"></span><span class="stop-body">
      <b>${esc(it.name)}</b><span class="st">${esc(capFirst(it.status))}${it.ended ? `. Last spill ended ${esc(it.ended)}` : ''}.${it.long ? ' ' + esc(it.long) : ''}</span>
      <span class="st st-row">${it.chance === null || (it.mark === 'spilling' && day === today()) ? '' : `<span>Chance of a spill ${esc(dayWord(day))}: ${it.chance < 0.01 ? 'under 1' : Math.round(it.chance * 100)}%</span>`}<button type="button" class="textbtn" data-do="more" aria-expanded="false" aria-label="Details of ${esc(it.name)}">Details</button></span><span class="more-box" hidden>${more.map(esc).join('<br>')}${P.recordHref(it.id) ? `<br><a href="${P.recordHref(it.id)}">This overflow's record</a>` : ''}</span></span></li>`; };
  const below = L.below.length ? `<p class="below">Downstream of here: ${L.below.map(b => `<a href="${link({ id: b.id, day })}">${esc(b.name)}</a> <span class="meta">${num(b.km, 1)} km, ${esc(b.level.toLowerCase())} ${esc(dayWord(day))}</span>`).join('; ')}.</p>` : '';
  // "None discharging now" only where every overflow has a current reading; old "discharging" readings are counted apart
  // (riverLine). Under partial coverage a quiet count is never said as "none" (Ethan's review of PR 1009, overflowFact).
  const allNow = !L.unknown && !L.spillingOld && L.quiet > 0;
  const counts = [L.spilling ? `<b class="lv-veryhigh">${L.spilling} discharging now</b>` : allNow ? 'none discharging now' : 'none known to be discharging now',
    L.spillingOld ? `<b class="lv-veryhigh">${L.spillingOld} discharging at a reading over six hours old</b>, so may have stopped` : '', `${L.quiet} not discharging at the last poll`, L.unknown ? `${L.unknown} with no current reading` : ''].filter(Boolean).join(', ');
  const lede = `<p class="sec-lede">${L.total === 1 ? 'One monitored storm overflow' : `${L.total} monitored storm overflows`} within ${L.reach} km upstream: ${counts}.${L.more ? ' ' + esc(L.more) : ''}</p>
    <p class="chips" role="group" aria-label="How the water upstream is shown">${[['line', 'As a line'], ['map', 'On a map']].map(([k, w]) => `<button type="button" class="chip${upView === k ? ' on' : ''}" data-do="up" data-up="${k}" aria-pressed="${upView === k}">${w}</button>`).join('')}</p>`;
  const key = `<p class="key"><span class="k is-spilling"><i></i>discharging</span><span class="k is-quiet"><i></i>not discharging at the last poll</span><span class="k is-unknown"><i></i>no current reading</span>${upView === 'map' ? '<span class="k is-water"><i></i>the water that reaches this place</span>' : ''}</p>`;
  const note = `<p class="meta">A monitor reports when an overflow spills, not how much or what is in it. Live readings are from the last poll${P.pollAt(DATA) ? ` (${esc(P.pollAt(DATA))})` : ''}, whichever day is shown.</p>`;
  if (upView === 'map') return `<section class="upstream" id="upstream" aria-labelledby="upstream-h">${head}${lede}${waterFromLink(s)}
    <div class="map-slot place-map" id="up-map"><p class="meta map-wait">Reading the map…</p></div>
    ${key}<p class="meta">${TOUCH ? 'Tap' : 'Click'} an overflow for its name and what it is doing. Each one is listed under As a line, with its distance upstream.</p>${below}${riverLink(s)}${note}</section>`;
  return `<section class="upstream" id="upstream" aria-labelledby="upstream-h">${head}${lede}${waterFromLink(s)}
    <ol class="line" aria-label="The water upstream of here, nearest first">
      <li class="stop is-here"><span class="km"></span><span class="node" aria-hidden="true"></span><span class="stop-body"><b>${esc(s.name)}</b><span class="st">This place. Each step down the line is further upstream.</span></span></li>
      ${shown.map(it => item(it)).join('')}
      ${rest.length ? `<li class="stop is-rest" style="margin-top:20px"><span class="km"></span><span class="node" aria-hidden="true"></span><span class="stop-body"><b>${restO.length} more further upstream</b><span class="st">${[count('spilling') ? `${count('spilling')} discharging, drawn below` : '', count('quiet') ? `${count('quiet')} not discharging at the last poll` : '', count('unknown') ? `${count('unknown')} with no current reading` : ''].filter(Boolean).join('; ')}.</span><button type="button" class="textbtn" data-do="all">Show all ${L.total}</button></span></li>` : ''}
      ${rest.filter(i => i.mark === 'spilling').map(it => item(it, true)).join('')}
      <li class="stop is-end" style="margin-top:20px"><span class="km">${L.reach} km</span><span class="node" aria-hidden="true"></span><span class="stop-body"><span class="st">The trace stops here. Overflows further up are not counted.</span></span></li>
    </ol>
    ${key}
    ${below}
    ${riverLink(s)}
    ${note}</section>`;
}
// The place's map: the water the forecast traced upstream (data/spot/<id>-trace.json, asked for when the map is first
// opened) and the overflows on it, with the line's own marks. It is drawn again when the trace arrives.
function mountPlaceMap() {
  const s = spotOf(route.id), slot = document.getElementById('up-map'), got = s && details.get(s.id); if (!slot || !got) return;
  if (!traces.has(s.id)) { traces.set(s.id, undefined);
    (s.detail_file && !isolated(s) ? loadJson(`data/${s.detail_file.replace(/\.json$/, '-trace.json')}`) : Promise.resolve(null))
      .then(j => j && j.id === s.id && Array.isArray(j.lines) ? j.lines.map(P.decodeLine) : null).catch(() => null)
      .then(lines => { traces.set(s.id, lines); if (route.id === s.id && upView === 'map') mountPlaceMap(); }); }
  const day = placeDay(s), L = P.riverLine(s, got.up, got.detail, DATA.spots, now(), day);
  window.PVMap.place(slot, { id: s.id, name: s.name, lat: s.lat, lon: s.lon, cls: P.cls(dayLevel(s, day)), advised: !!P.official(s) }, P.overflowPoints(L.items, got.up), traces.get(s.id) || null)
    .then(() => { const w = slot.querySelector('.map-wait'); if (w) w.remove(); })
    .catch(() => { slot.innerHTML = '<p class="none">The map could not be read just now. The overflows are listed under As a line.</p>'; });
}
// On a place's page, under the listed places: the bathing waters outside the forecast within the miles chosen, five at
// most. The reader of a river page by the coast is told the beaches exist. Read once, after the page is up.
function outsideNear(s, day, from, name, cut, all) {
  // Only this section is drawn again when the file arrives: the rest of the page may be part read.
  wantWaters(() => { const sec = document.getElementById('nearby'); if (sec && route.id === s.id) sec.outerHTML = nearbyHtml(s, day); });
  const near = WATERS ? P.watersNear(WATERS.waters, from, miles, 5) : [];
  return near.length ? `<h3>Bathing waters${P.hasVenue(near) ? ` and ${P.extraWord(near)}` : ''} with no pollution forecast</h3>${outsideList(near, name).replace('<ul class="outside-list"', `<ul class="outside-list${cut('outside', near.length) ? ' cut' : ''}" data-near="outside"`)}${all('outside', near.length, 'bathing waters')}` : '';
}
// The river from the top down (11 December 2026; docs/DESIGN.md, "A river from the top down"), for a paddler choosing a
// stretch: the places on this river that the build's route data links, a row each from the top of the river down, a
// column a day. P.riverStretch with outing.js's outingSameRiver; nothing under three places or where the order is not
// known. The face leads with the day that has the most of them at low risk, as the days-near tile does.
const riverOf = s => typeof outingSameRiver === 'function' && !s.unlisted ? P.riverStretch(DATA.spots, s, DATA, outingSameRiver) : null;
const riverShort = r => String(r || '').replace(/^River /, '');
function riverSaid(s) {
  const R = riverOf(s); if (!R) return '';
  const most = R.days.find(d => d.date === R.most), dayNm = d => P.headDay(d) === 'today' ? 'Today' : P.weekday(d), on = `on the ${esc(riverShort(R.river))}`;
  return most ? `<span class="fig-k">Best day along the river</span><span class="fig words">${esc(dayNm(most.date))}<small>${most.low} of ${most.n} places ${on} at low risk, ${R.also.length ? `also ${esc(P.list(R.also.map(dayNm)))}` : 'more than any other day'}</small></span>`
    : `<span class="fig-k">Down the river</span><span class="fig words">None at low risk<small>of ${R.days[0].n} places ${on}, on any of the next ${R.days.length} days</small></span>`;
}
function riverHtml(s, day) {
  const R = riverOf(s); if (!R) return '';
  const head = R.days.map(d => { const on = d.date === day;
    return `<th scope="col"${on ? ' class="on"' : ''}><a href="${link({ id: s.id, day: d.date })}" data-day="${d.date}" aria-label="Show ${esc(P.headDay(d.date) === 'today' ? 'today' : P.longDate(d.date))}"${on ? ' aria-current="true"' : ''}>${esc(P.tabName(d.date))}<span class="rs-dom">${new Date(d.date + 'T12:00:00').getDate()}</span></a></th>`; }).join('');
  const cell = c => `<td class="${c.cls}${c.date === day ? ' on' : ''}"><i class="rs-mark" aria-hidden="true"></i><span aria-hidden="true">${esc(c.group === 'plain' ? 'No level' : P.shortLevel(c.level))}</span><span class="sr">${esc(P.longDate(c.date))}: ${esc(c.group === 'plain' ? 'no daily level, no monitored overflow upstream' : P.levelWords(c.level).toLowerCase())}</span></td>`;
  const row = r => `<tr${r.here ? ' class="here"' : ''}><th scope="row">${r.here ? `<b>${esc(r.name)}</b> <span class="rs-here">this place</span>` : `<a href="${link({ id: r.id, day })}">${esc(r.name)}</a>`}</th>${r.cells.map(cell).join('')}</tr>`;
  return `<section class="riverdays" id="riverdays" aria-labelledby="riverdays-h"><h2 id="riverdays-h">${esc(R.river)} from the top down</h2>
    <p class="sec-lede">The risk from sewage spills at the ${R.rows.length} places on the ${esc(riverShort(R.river))} that the river's route links, from the top down, on each of the next ${R.days.length} days. A day's name shows that day on this page.</p>
    <div class="rs-wrap"><table class="rs-table" aria-labelledby="riverdays-h"><thead><tr><th scope="col"><span class="sr">Place</span></th>${head}</tr></thead><tbody>${R.rows.map(row).join('')}</tbody></table></div>
    <p class="meta">Each row is the forecast at that place, not along the water between them. Just below an overflow that is spilling, the water between two places can be worse than at either one.${R.left.length ? ` Not in this order, because the route data does not link ${R.left.length === 1 ? 'it' : 'them'} to these: ${R.left.map(esc).join('; ')}.` : ''} Low risk is the forecast for sewage pollution, not a safety check.</p></section>`;
}
function nearbyHtml(s, day) {
  const from = here || s, E = P.elsewhere(DATA.spots, from, day, miles, here ? null : s.id, dayLevel(s, day)), when = dayWord(day);
  // On a phone a list past four shows its nearest three (preview.css hides the rest of a list marked "cut") and a
  // button that opens it whole. A wider screen shows every row and no button.
  const cut = (k, n) => n > PHONE_FIRST + 1 && !nearAll.has(`${s.id}|${k}`);
  const all = (k, n, what) => cut(k, n) ? `<p class="cut-more"><button type="button" class="textbtn" data-do="near-all" data-k="${k}">Show all ${n} ${esc(what)}</button></p>` : '';
  const group = (k, what, title, list, note = '') => list.length ? `<h3>${esc(title)}</h3>${note ? `<p class="meta">${esc(note)}</p>` : ''}${rows(list, day).replace('<ul class="rows"', `<ul class="rows${cut(k, list.length) ? ' cut' : ''}" data-near="${k}"`)}${all(k, list.length, what)}` : '';
  const chip = m => `<button type="button" class="chip${miles === m ? ' on' : ''}" data-do="miles" data-miles="${m}" aria-pressed="${miles === m}">${m} miles</button>`;
  // A point with no forecast has little but this list, so there it is never folded.
  const said = `${E.low.length ? `${E.low.length} at low risk` : 'None at low risk'} ${esc(when)} ${E.widened ? 'nearby' : `within ${E.miles} miles`}.`;
  // Elsewhere has no tile (8 December 2026): it said what the answer's own button says ("One lower-risk place nearby",
  // "Compare places nearby"), which opens it as a sheet. A point with no forecast has little but this list, so there
  // it is the page's own section, never folded.
  const sec = h => (s.unlisted && s.error ? h : foldSec(h.replace('<section class="nearby"', '<section class="nearby sheet-only"'), 'nearby', said));
  return sec(`<section class="nearby" id="nearby" aria-labelledby="nearby-h"><h2 id="nearby-h" tabindex="-1">Elsewhere ${esc(when)}</h2>
    <p class="sec-lede">${E.widened ? 'The nearest listed places to' : `Listed places within ${E.miles} miles of`} ${here ? 'where you are' : esc(s.name)}, ${esc(day === today() ? 'today' : P.longDate(day))}.</p>
    <p class="chips" role="group" aria-label="How far">${[10, 20, 40].map(chip).join('')}
      ${here ? '<button type="button" class="textbtn" data-do="unlocate">Measure from this place</button>' : `<button type="button" class="textbtn" data-do="locate">${IC.pin}From where I am</button>`}</p>
    ${group('low', 'at low risk', `Low risk ${when}, nearest first`, E.low) || `<p class="none">No listed place ${E.widened ? 'nearby' : `within ${E.miles} miles`} is forecast at low risk ${esc(when)}.</p>`}
    ${E.lowerThan ? group('moderate', 'at moderate risk', `Moderate risk ${when}: lower than here`, E.moderate) : ''}
    ${group('plain', 'with no daily level', 'No daily level', E.plain, 'No monitored overflow was found upstream of these. That is not the same as low risk.')}
    ${group('advice', 'where swimming is advised against or not permitted', 'Swimming advised against or not permitted', E.advice, 'Follow the advice or rule first, whatever the level beside it.')}
    ${E.folded.length ? `<details class="raised"><summary>${E.folded.length === 1 ? 'One place' : `${E.folded.length} places`} ${E.lowerThan ? 'at high or very high risk' : 'at moderate risk or higher'} ${esc(when)}</summary>${rows(E.folded, day)}</details>` : ''}
    ${outsideNear(s, day, from, here ? 'you' : '', cut, all)}
    <p class="meta">Miles in a straight line. Low risk is the forecast for sewage pollution, not a safety check. <a href="${planLink(day, { from: { name: s.name.slice(0, 80), lat: Math.round(s.lat * 1e4) / 1e4, lon: Math.round(s.lon * 1e4) / 1e4 } })}">Plan a swim from here</a></p></section>`);
}
const TOPICS = { parking: 'Parking', transport: 'Bus and train', path: 'Path to the water', entry: 'Getting in', exit: 'Getting out', toilets: 'Toilets', changing: 'Changing',
  fees: 'Fees and booking', hours: 'Opening times', rules: 'Who can swim', launch: 'Launching a boat or board', carry: 'Carrying to the water', paddle: 'Paddling here' };
// For someone taking a group in, and for telling Ethan: the live page's two lines under a place's buttons, in its
// words. The event page, the clubs' tools and the decision record are pages of their own (organisers.html, clubs.html,
// record.html), and each reads its place, and the record its day, from after the #. The record is for the day shown,
// where the live page has a link under each day. Not for a point tapped on the map, which those pages cannot open.
const groupLinks = s => { if (s.unlisted) return ''; const id = encodeURIComponent(s.id), day = placeDay(s);
  return `<p class="meta">Taking a group in the water here, or running an event? <a href="organisers.html#spot=${id}">The event page</a>, with the overflows upstream, a checklist and signs; <a href="clubs.html">tools for clubs and centres</a>; and <a href="record.html#spot=${id}&amp;day=${esc(day)}">a decision record for ${esc(dayName(day))}</a> to print.</p>
    <p class="meta">Did the forecast change where or when you swam? <a href="feedback.html?type=feedback&amp;spot=${encodeURIComponent(s.name)}">Tell&nbsp;Ethan</a>.</p>`; };
function placeFactsHtml(s) {
  const got = details.get(s.id), g = got && got.detail ? got.detail.guide : null, hero = photoOf(s.id), facts = [], guide = [];
  const c = s.classification;
  if (c && c.class) { const poor = String(c.class).toLowerCase() === 'poor';
    facts.push(['Rating', `Rated <b>${esc(String(c.class).toLowerCase())}</b> for ${esc(c.year)} by the Environment Agency. ${poor ? esc(poorAdvice(today())) + ' ' : ''}${P.httpsLink(c.url) ? `<a href="${esc(c.url)}">Its Environment Agency page</a>` : ''}`]); }
  else if (s.sepa && s.sepa.rating) facts.push(['Rating', `Rated <b>${esc(String(s.sepa.rating.value).toLowerCase())}</b> for ${esc(s.sepa.rating.year)} by SEPA. ${P.httpsLink(s.sepa.page) ? `<a href="${esc(s.sepa.page)}">Its SEPA page</a>` : ''}`]);
  const ls = s.lab_sample;
  if (ls && ls.taken_at && !P.isNil(ls.ecoli)) facts.push(['Last sample', `${esc(ls.qualifier || '')}${num(ls.ecoli)} E. coli per 100 ml on ${esc(P.shortDate(String(ls.taken_at).slice(0, 10)))}, by the Environment Agency. The line for a rating of sufficient is 900.`
    + (s.ecoli_typical ? ` Of ${s.ecoli_typical.samples} samples from ${s.ecoli_typical.first_year} to ${s.ecoli_typical.last_year}, ${s.ecoli_typical.over_line} were over it.` : '')]);
  const wet = afterRainLine(s, (s.days || []).find(d => d.date === today()));   // levels.js; in season, no overflow upstream
  if (wet) facts.push(['After rain', esc(wet)]);
  if (!isLake(s) && s.algae && s.algae.date && s.algae.phrase) facts.push(['Algae', `At the Environment Agency's last check, ${esc(P.shortDate(s.algae.date))}: ${esc(s.algae.phrase)}. The check cannot tell blue-green algae from harmless kinds.`]);
  const rs = s.river_state;
  if (rs && !P.isNil(rs.level_m) && !rs.stale) { const word = ({ low: 'low water', normal: 'its usual level', high: 'high water', 'very high': 'very high water, above its usual range' })[rs.label];
    facts.push([rs.water === 'lake' ? 'Lake level' : 'River level', `${num(rs.level_m, 2)} m${word ? `, ${word}` : ''}. Gauge at ${esc(rs.station)}, ${esc(rs.distance_km)} km away${rs.same_river === false ? ', on a different watercourse' : ''}. Not part of the level.`]); }
  for (const f of s.flood_alerts || []) facts.push([esc(f.severity || 'Flood alert'), `${esc(f.area || '')}, from the Environment Agency. ${P.httpsLink(f.url) ? `<a href="${esc(f.url)}">Read it</a>` : ''}`]);
  // At a Thames spot, the Environment Agency's stream board for its reach, dated, beside the river level (experience.js,
  // thamesStreamLine): a warning, none, or the reading unavailable, never left out to read as none. Not part of the level.
  const thames = typeof thamesStreamLine === 'function' ? thamesStreamLine(s, now(), true) : '';
  if (thames) facts.push([thamesStream(s, now()).state === 'warning' ? 'Stream warning' : 'Stream warnings', thames]);
  if (s.access && s.access.text) facts.push(['Access', `${esc(s.access.text)} ${P.httpsLink(s.access.url) ? `<a href="${esc(s.access.url)}">Source</a>` : ''}`]);
  for (const f of (g && g.facts) || []) guide.push([TOPICS[f.topic] || esc(capFirst(f.topic)), `${esc(f.text)} ${f.status === 'confirmed' ? (P.httpsLink(f.source) ? `<a href="${esc(f.source)}">${esc(f.source_name || 'Source')}</a>` : esc(f.source_name || '')) : 'A swimmer’s suggestion, not checked.'}`]);
  const notesCount = guide.length;
  if (guideHasAmenity(s)) for (const [kind, key] of [['parking', 'Parking'], ['toilets', 'Toilets']]) {
    const near = amenitiesOf(s) && amenitiesOf(s)[kind === 'parking' ? 'parking' : 'toilets'] || [];
    if (!near.length) continue;
    const line = `Also mapped nearby: ${near.map(x => `${x.name ? esc(x.name) + ', ' : ''}${awaySaid(x.m)} (${mapLink(x)})`).join('; ')}. ${AMEN_CREDIT}`;
    const at = guide.map(x => x[0]).lastIndexOf(key);
    if (at < 0) guide.push([key, line]); else guide.splice(at + 1, 0, [key, line]);
  }
  const merge = list => { const out = []; for (const [k, v] of list) { const last = out[out.length - 1]; if (last && last[0] === k) last[1].push(v); else out.push([k, [v]]); } return out; };
  const dl = list => `<dl class="facts">${merge(list).map(([k, vs]) => `<div><dt>${k}</dt>${vs.map(v => `<dd>${v}</dd>`).join('')}</div>`).join('')}</dl>`;
  const photos = (g && Array.isArray(g.photos) ? g.photos : []).filter(p => !hero || p.file !== hero.file);
  return `<section class="theplace" id="place" aria-labelledby="place-h"><h2 id="place-h">The place</h2>
    ${got === undefined ? '<p class="meta">Reading what is known about this place…</p>' : ''}
    ${facts.length ? dl(facts) : got === undefined ? '' : '<p class="sec-lede">No rating, sample or gauge is recorded for this place.</p>'}
    ${guide.length ? `<details class="guide"><summary>Getting there and getting in: ${notesCount} checked notes</summary>${dl(guide)}${g.checked ? `<p class="meta">Checked on ${esc(P.shortDate(g.checked))}${g.how === 'desk' ? ', from published sources, not on a visit' : ''}.</p>` : ''}</details>` : ''}
    ${photos.length ? `<div class="photos">${photos.map(p => `<figure><img src="guides/photos/${encodeURIComponent(p.file)}" width="${Number(p.w) || 640}" height="${Number(p.h) || 480}" alt="${esc(p.caption || s.name)}" loading="lazy" decoding="async"><figcaption>${esc(p.caption || '')} ${credit({ ...p, licence_name: ccName(p.licence) })}</figcaption></figure>`).join('')}</div>` : ''}
    <p class="meta">${esc(s.source === 'openstreetmap' ? 'This place is from OpenStreetMap, © OpenStreetMap contributors.' : String(s.notes || '').replace(/([^.])$/, '$1.'))} A listing is not a right to swim or a check that it is allowed.</p>
    ${groupLinks(s)}</section>`;
}
// A point's request to be listed, as the live page's (anypoint.js, request): a GitHub form with its position filled in.
function requestHtml(s) {
  const q = new URLSearchParams({ template: 'spot-request.yml', title: `Spot request: ${s.name}`, name: s.name, location: `${s.lat.toFixed(5)}, ${s.lon.toFixed(5)}`, kind: s.kind === 'lake' ? 'lake' : 'river' });
  return `<p><a class="btn" href="https://github.com/ethanbuckley/swimsignal/issues/new?${esc(q.toString())}" rel="noopener">Request this as a spot</a></p>
    <p class="meta">Opens a request on GitHub with this point's position filled in. A listed spot is checked by hand and gets its own rain forecast and E.&nbsp;coli estimate.</p>`;
}
// A point with no forecast: outside England, off the river network, or an isolated lake. Its reason in the live
// script's own words, the official source for where it is, and the listed places near it.
function pointNoneHtml(s, day) {
  const see = s.outside && typeof AnyPoint === 'object' && (AnyPoint.OUTSIDE[s.outside] || {}).see;
  return `${bar(true)}<main id="main" class="place">
    <div class="top"><div class="tools"><a class="tool" href="${link({ view: 'map', day })}">${IC.back}<span>Map</span></a></div>
      <div class="head"><h1 id="title" tabindex="-1">${esc(s.name || 'This point')}</h1><p class="kind">${esc(kindLine(s))}</p></div>
      <div class="first"><section class="answer"><h2 class="level lv-none" id="answer-h">No forecast here</h2><p class="why">${esc(s.error)}</p>
        ${see ? `<p class="why">${see}</p>` : ''}<p class="issued">A forecast, not a water test: check the signs at the water before you swim.</p></section></div></div>
    <div class="more">${nearbyHtml(s, day)}</div>
    ${s.location && s.location.mode === 'isolated' ? `<section class="theplace">${requestHtml(s)}</section>` : ''}
    ${foot()}
  </main>${tabbar()}`;
}
// What a folded section says under its heading. Behind the level: the modelled score and how many overflows report.
// Upstream: how many overflows, and how many are discharging, in the lede's own words. The place: the facts it holds.
// A tile's face (8 December 2026): what the figure is ("fig-k"), the figure ("fig"), a mark where one says it faster,
// and at most one line ("say"). Behind the level: the modelled score on its four bands, and under it what set the day's
// level where that is not the score's own band, else how many overflows report.
function behindSaid(s, day) {
  const L = P.ledger(s, day, DATA, now()).filter(r => r.value), sp = L.find(r => r.key === 'spill'), cover = L.find(r => r.key === 'cover');
  const fig = sp || L.find(r => r.key !== 'level'); if (!fig) return '';
  const why = P.setApart(L);
  return `<span class="fig-k">${esc(fig.label)}</span><span class="fig">${esc(fig.value)}</span>${fig.meter ? meter(fig.meter, fig.cls) : ''}`
    + (why ? `<span class="say">${esc(why)}</span>` : cover && cover !== fig ? `<span class="say">${esc(cover.label)}: ${esc(cover.value.charAt(0).toLowerCase() + cover.value.slice(1))}</span>` : ''); }
function upstreamSaid(s, day) {
  if (!daily(s)) return 'No monitored overflow is traced upstream of here.';
  const got = details.get(s.id); if (got === undefined) return 'Reading the overflows upstream…';
  const L = P.riverLine(s, got && got.up, got && got.detail, DATA.spots, now(), day);
  if (!L.items.length || (!got.up && !got.detail)) return 'The overflows upstream could not be read just now.';
  // The river as one line: this place at its right-hand end, each overflow a ring at its distance, a discharging one filled.
  // A discharging one is drawn last, so it is on top (11 December 2026): at Luss Bay three Strathblane overflows sit at
  // one distance, and the two not discharging, drawn after it, hid the filled ring under "1 discharging now".
  const ring = L.items.filter(i => i.kind === 'overflow'), ov = [...ring.filter(o => o.mark !== 'spilling'), ...ring.filter(o => o.mark === 'spilling')];
  const far = Math.max(1, ...ov.map(o => o.km || 0));
  // Past 30, the quiet rings run into one grey bar (156 above York): only the discharging ones are drawn then.
  const dots = `<span class="mini-river" aria-hidden="true">${ov.filter(o => ov.length <= 30 || o.mark === 'spilling').map(o => `<i class="mr-${o.mark}" style="left:${(92 - (o.km || 0) / far * 90).toFixed(1)}%"></i>`).join('')}<i class="mr-here"></i></span>`;
  return `<span class="fig-k">${L.total === 1 ? 'One monitored storm overflow' : `${L.total} monitored storm overflows`} within ${L.reach} km</span>`
    + `<span class="fig${L.spilling || L.spillingOld ? ' lv-veryhigh' : ''}">${L.spilling ? `${L.spilling} discharging now`
      : L.spillingOld ? `${L.spillingOld} discharging at an old reading` : !L.quiet ? 'No current readings'
      : L.unknown ? 'None known to be discharging now' : 'None discharging now'}</span>${dots}${labUpstream(s)}`;
}
// The other four tiles lead with a figure too (9 December 2026). Ethan on their fixed sentences ("What people who have
// been here say."): "literally nothingness". Each shows the most useful thing its sheet holds, in the sheet's words.
// The record: the days a spill was reported upstream in this month of the years held (seasonal.js), the twelve months as
// columns with this one in ink; else the Environment Agency's last E. coli sample; else its last algae check; else
// that none of these is held. The sheet's figures and notes are unchanged.
// Each column is its share against the highest month's, so the year's shape shows even where every share is small.
const monthCols = (rows, m) => { const top = Math.max(...rows.map(r => r[1] || 0)) || 1;
  return `<span class="mini-months" aria-hidden="true" data-marks="x">${rows.map(([name, x, k, n], i) =>
    `<i${i === m ? ' class="on"' : ''} data-say="${esc(`${name}: ${x === null ? 'no record' : `a spill on ${num(k)} of ${num(n)} days`}`)}" style="height:${x === null ? 0 : Math.max(6, Math.round(100 * x / top))}%"><b>${name[0]}</b></i>`).join('')}</span>`; };
function recordSaid(s) {
  const got = details.get(s.id); if (got === undefined) return 'Reading the record…';
  const se = got && got.detail && got.detail.seasonal, m = new Date(now()).getMonth();
  const w = se && typeof seasonalWords === 'function' ? seasonalWords(se, (s.upstream_summary || {}).overflows) : null;
  if (w && w.rows.length && w.rows[m][1] !== null) {
    const r = w.rows[m], least = w.rows.filter(x => x[1] !== null).reduce((a, b) => b[1] < a[1] ? b : a);
    return `<span class="fig-k">Spill days upstream in ${r[0]}</span><span class="fig">${num(r[2])}<small>of ${num(r[3])} days</small></span>${monthCols(w.rows, m)}`
      + `<span class="say">${esc(seasonalYears(se.years))}. ${least === r ? 'The fewest of any month.' : `Fewest in ${least[0]}: ${num(least[2])} of ${num(least[3])}.`}</span>`;
  }
  const ls = s.lab_sample;
  if (ls && ls.taken_at && !P.isNil(ls.ecoli)) { const t = s.ecoli_typical;
    return `<span class="fig-k">E. coli at the last sample, ${esc(P.shortDate(String(ls.taken_at).slice(0, 10)))}</span><span class="fig">${esc(ls.qualifier || '')}${num(ls.ecoli)}<small>per 100 ml</small></span>`
      + `<span class="say">${t ? `${num(t.over_line)} of ${num(t.samples)} samples from ${esc(t.first_year)} to ${esc(t.last_year)} were over 900.` : 'The line for a rating of sufficient is 900.'}</span>`; }
  if (s.algae && s.algae.date && s.algae.phrase) return `<span class="fig-k">Algae at ${algaeAge(s.algae) > 14 ? 'an old' : 'the last'} check, ${esc(P.shortDate(s.algae.date))}</span><span class="fig words">${esc(capFirst(s.algae.phrase))}</span>`;
  // Nothing of those: with no monitored overflow upstream there is no spill history to hold, and the record says there
  // are no samples or checks. Elsewhere (Scotland, a reach with too few working monitors) the history is not held.
  if (!daily(s)) return `<span class="fig-k">On record here</span><span class="fig words">No samples, algae checks or spill history</span>`;
  return `<span class="fig-k">Spill history upstream</span><span class="fig words">Not held for this place</span>`
    + (se && se.too_few ? '<span class="say">Too few of the monitors upstream kept a full record.</span>' : s.sepa ? '<span class="say">SEPA\'s own lab samples are on its page.</span>' : '');
}
// The place: its bathing water rating on the four grades; else who may swim, the first sentence of the guide's first
// checked note on it (or of the access note) when it is short and about swimming; else how many notes the guide holds.
// Never a sentence cut short: a clause on its own can say the opposite of the whole.
const RATINGS = ['poor', 'sufficient', 'good', 'excellent'];
const firstLine = t => { const f = (String(t || '').trim().match(/^(.+?\.)(?:\s|$)/) || ['', ''])[1];   // no lookbehind: Safari before 16.4 refuses one
  return f.length <= 90 && /\.$/.test(f) && /\b(swim\w*|bath\w*|lifeguard\w*|members|open to|permi\w+|allowed)\b/i.test(f) ? f : ''; };
function placeSaid(s) {
  const got = details.get(s.id), g = got && got.detail ? got.detail.guide : null, notes = (g && g.facts) || [];
  const ruleNote = notes.filter(f => f.topic === 'rules' && f.status === 'confirmed').map(f => firstLine(f.text)).find(Boolean);
  const rule = ruleNote ? ['Who can swim', ruleNote] : s.access && firstLine(s.access.text) ? ['Access', firstLine(s.access.text)] : null;
  const had = [...new Set(notes.map(f => TOPICS[f.topic] || capFirst(f.topic)))];
  const count = notes.length ? `${notes.length} ${notes.length === 1 ? 'note' : 'notes'} on ${had.slice(0, 3).join(', ').toLowerCase()}${had.length > 3 ? ' and more' : ''}.` : '';
  const c = s.classification, rated = c && c.class ? [String(c.class).toLowerCase(), c.year, 'the Environment Agency']
    : s.sepa && s.sepa.rating ? [String(s.sepa.rating.value).toLowerCase(), s.sepa.rating.year, 'SEPA'] : null;
  if (rated && RATINGS.includes(rated[0])) return `<span class="fig-k">Bathing water rating, ${esc(rated[1])}, by ${rated[2]}</span><span class="fig">${esc(capFirst(rated[0]))}</span>`
    + `<span class="meter rate" aria-hidden="true">${RATINGS.map(x => `<i class="seg${x === rated[0] ? ' on' : ''}"></i>`).join('')}</span><span class="meter-key rate" aria-hidden="true">${RATINGS.map(x => `<span>${capFirst(x)}</span>`).join('')}</span>`
    + (rule || count ? `<span class="say">${esc(rule ? rule[1] : count)}</span>` : '');
  if (rule) return `<span class="fig-k">${rule[0]}</span><span class="fig words">${esc(rule[1])}</span>${count ? `<span class="say">${esc(count)}</span>` : ''}`;
  if (count) return `<span class="fig-k">Getting there and getting in</span><span class="fig">${notes.length}<small>${notes.length === 1 ? 'note' : 'notes'}</small></span><span class="say">${esc(capFirst(had.join(', ').toLowerCase()))}.</span>`;
  if (got === undefined) return 'Reading what is known about this place…';
  // No rating, guide or access note: nobody has checked who may swim here, in the sheet's own sentence.
  return '<span class="fig-k">Who can swim</span><span class="fig words">Not checked here</span><span class="say">A listing is not a right to swim or a check that it is allowed.</span>';
}
// Blue-green algae at a lake (docs/LAKE-ALGAE-OUTLOOK-2026-12.md): the EA sampler's last check; at 18 lakes, May to
// September, the chance a check today would see any algae; what to look for and where to report it. Never says a lake
// is clear: a check is one visit, and the chance is of any algae a sampler can see, harmless kinds included.
const isLake = s => s.kind === 'lake' && !s.unlisted;
const tenths = p => p < 0.05 ? 'fewer than 1 in 10' : p >= 0.95 ? 'more than 9 in 10' : `about ${Math.max(1, Math.round(p * 10))} in 10`;
const algaeChance = s => { const o = s.algae_outlook; return o && o.date === today() && !P.isNil(o.chance) && !(P.official(s) || {}).restricts ? o.chance : null; };
function algaeOutlookHtml(s) {
  const o = s.algae_outlook, p = algaeChance(s);
  if (!o) return '';
  if ((P.official(s) || {}).restricts) return '<p>Follow the official advice at the top of this page. We show no algae outlook beside it.</p>';
  if (p === null) return `<p class="meta">From May to September this page also gives the chance that a check would see algae.${o.date ? ' Today’s figure is out of date.' : ' There is no figure today.'}</p>`;
  return `<h3>Outlook for today</h3><p>If the Environment Agency checked today, the chance its sampler would see some algae is <b>${tenths(p)}</b>.</p>
    <p class="meta">Some can mean one or two traces, and harmless kinds count. A low figure does not mean there is no blue-green algae. It is worked out from the month, this lake’s past checks and the past week’s weather, and it does not change the sewage forecast. <a href="lab/algae-weather/">How it was tested</a></p>`;
}
function algaeHtml(s) {
  if (!isLake(s)) return '';
  const a = s.algae, scot = s.area === 'Scotland';
  const last = a && a.date && a.phrase
    ? `<p>At the Environment Agency’s last check, ${esc(P.shortDate(a.date))}: <b>${esc(a.phrase)}</b>.${a.n_checks ? ` Its sampler saw algae on ${num(a.n_seen)} of ${num(a.n_checks)} visits in ${esc(a.season)}.` : ''} The check cannot tell blue-green algae from harmless kinds.</p>`
    : '<p>We hold no algae check for this water. That does not mean there is none: look before you go in.</p>';
  return `<section class="lake-algae" id="algae" aria-labelledby="algae-h"><h2 id="algae-h">Blue-green algae</h2>
    ${last}${algaeOutlookHtml(s)}
    <h3>Look before you go in</h3>
    <p>A bloom can turn the water cloudy and green, blue-green or greenish-brown. Scum can look like paint, mousse or small clumps. It can cause rashes and illness, and can kill dogs.</p>
    <p>If you see it, stay out, keep children and dogs away, and do not touch the scum.</p>
    <p>Report it with the free <a href="https://www.ceh.ac.uk/our-science/projects/bloomin-algae">Bloomin’ Algae app</a>${scot ? ', which tells SEPA.' : ', or ring the Environment Agency’s incident line, <a href="tel:0800807060">0800 80 70 60</a>.'}</p>
    <p class="meta">Advice from <a href="https://www.gov.uk/government/publications/algal-blooms-advice-for-the-public-and-landowners">GOV.UK</a>, Open Government Licence v3.0.</p></section>`;
}
// The Environment Agency sampler's last look, as a closed tile says it. After two weeks the level stops counting it
// (levels.js, algaeLevel), so the line says it is old, or "none seen" in September reads as news about today.
const algaeLast = a => algaeAge(a) > 14 ? `Old check, ${esc(P.shortDate(a.date))}: ${esc(a.phrase)}. It says nothing about today.`
  : `Last check, ${esc(P.shortDate(a.date))}: ${esc(a.phrase)}.`;
const algaeSaid = s => { const p = algaeChance(s), a = s.algae;
  return `<span class="say">${p !== null ? `Some algae at a check today: ${tenths(p)}.` : a && a.date && a.phrase ? algaeLast(a) : 'What to look for, and where to report it.'}</span>`; };
const placeSec = (s, html) => foldSec(html, 'place', placeSaid(s));
// Bus and train (11 December 2026): the nearest bus stops and railway stations, from NaPTAN (the place's own file,
// getting_there; src/dipcast/getting_there.py). Distances are in a straight line from where the place is marked. A stop
// in NaPTAN is a stop that exists, not a bus that runs, and a straight line is not a way across land or water: the
// sheet says both. The practical guide's own notes on buses and trains stay in The place; this tile points to them.
const MILE_M = 1609.344;
const awayM = m => m < MILE_M ? [num(Math.round(m / 10) * 10), 'm'] : [m < 10 * MILE_M ? (m / MILE_M).toFixed(1) : num(Math.round(m / MILE_M)), 'miles'];
const awaySaid = m => awayM(m).join(' ');
// NaPTAN's indicator, where it says which way the buses go; "opp", "o/s" and "adj" need the landmark they refer to.
const STOP_SIDE = { 'N-bound': 'northbound', 'S-bound': 'southbound', 'E-bound': 'eastbound', 'W-bound': 'westbound', 'NE-bound': 'north-eastbound', 'NW-bound': 'north-westbound', 'SE-bound': 'south-eastbound', 'SW-bound': 'south-westbound' };
const stopName = b => { const loc = String(b.locality || ''), n = String(b.name || '');
  return loc && !n.toLowerCase().includes(loc.toLowerCase()) ? `${n}, ${loc}` : n; };
const gtOf = s => { const got = details.get(s.id); return got === undefined ? undefined : (got && got.detail && got.detail.getting_there) || null; };
const transportNotes = s => { const got = details.get(s.id), g = got && got.detail ? got.detail.guide : null;
  return ((g && g.facts) || []).filter(f => f.topic === 'transport').length; };
function getThereSaid(s) {
  const gt = gtOf(s); if (gt === undefined) return 'Reading the nearest stops…'; if (!gt) return '';
  const b = gt && gt.bus && gt.bus[0], r = gt && gt.rail && gt.rail[0];
  const station = r ? `Station ${awaySaid(r.m)}: ${esc(r.name)}.` : `No station within ${esc(gt.rail_km)} km.`;
  if (b) { const [v, u] = awayM(b.m);
    return `<span class="fig-k">Nearest bus stop</span><span class="fig">${v}<small>${u}</small></span><span class="say">${esc(stopName(b))}. ${station}</span>`; }
  if (r) { const [v, u] = awayM(r.m);
    return `<span class="fig-k">Nearest railway station</span><span class="fig">${v}<small>${u}</small></span><span class="say">${esc(r.name)}. No bus stop within ${esc(gt.bus_km)} km.</span>`; }
  return `<span class="fig-k">Nearest bus stop or station</span><span class="fig words">None near</span><span class="say">No bus stop within ${esc((gt && gt.bus_km) || 3)} km and no station within ${esc((gt && gt.rail_km) || 25)} km.</span>`;
}
function getThereHtml(s) {
  const gt = gtOf(s); if (gt === null || s.unlisted) return '';
  const onMap = x => `<a href="https://www.openstreetmap.org/?mlat=${esc(x.lat)}&amp;mlon=${esc(x.lon)}#map=17/${esc(x.lat)}/${esc(x.lon)}">On a map</a>`;
  const rows = (gt && gt.bus || []).map(b => ['Bus stop', `${esc(stopName(b))}${STOP_SIDE[b.indicator] ? ` (${STOP_SIDE[b.indicator]})` : ''}, ${awaySaid(b.m)}. ${onMap(b)}`])
    .concat((gt && gt.rail || []).map(r => ['Railway station', `${esc(r.name)}, ${awaySaid(r.m)}. ${onMap(r)}`]));
  const notes = transportNotes(s), scot = !!s.sepa || /^sepa-/.test(s.id);
  const times = scot ? '<a href="https://www.travelinescotland.com/">Traveline Scotland</a>' : '<a href="https://www.traveline.info/">Traveline</a>';
  return `<section class="theplace getthere" id="getthere" aria-labelledby="getthere-h"><h2 id="getthere-h">Bus and train</h2>
    ${gt === undefined ? '<p class="meta">Reading the nearest stops…</p>' : `<p class="sec-lede">The nearest bus stops within ${esc(gt.bus_km)} km and railway stations within ${esc(gt.rail_km)} km, in a straight line from where this place is marked.</p>
    ${rows.length ? `<dl class="facts">${[...new Set(rows.map(x => x[0]))].map(k => `<div><dt>${k === 'Bus stop' ? 'Bus stops' : 'Railway stations'}</dt>${rows.filter(x => x[0] === k).map(x => `<dd>${x[1]}</dd>`).join('')}</div>`).join('')}</dl>` : '<p class="sec-lede">None that close.</p>'}
    <p class="meta">A stop here is one that exists, not a bus or train that runs: check the times with ${times} or the operator before you go. A straight line is not a route: the way may cross private land, a river or a road with no path.${notes ? ` The practical guide has ${notes === 1 ? 'one note' : `${notes} notes`} on buses and trains, from the operators' own pages, in The place.` : ''}</p>
    <p class="meta">Stops from NaPTAN, the Department for Transport's list of every bus stop and station, © Crown copyright. Contains public sector information licensed under the <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">Open Government Licence v3.0</a>.</p>`}</section>`;
}
// Toilets and parking (11 December 2026): public toilets and car parks within 1 km, from OpenStreetMap (the place's own
// file, amenities; src/dipcast/amenities.py). A tile only where the practical guide has no verified parking or toilet
// note; where it has one, the guide's note stays first and these follow it in The place as "Also mapped nearby".
// A mapped toilet may be closed in winter or gone: the sheet says so, with the credit the ODbL asks for.
const AMEN_CREDIT = '<a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>.';
const amenitiesOf = s => { const got = details.get(s.id); return got === undefined ? undefined : (got && got.detail && got.detail.amenities) || null; };
const guideHasAmenity = s => { const got = details.get(s.id), g = got && got.detail ? got.detail.guide : null;
  return ((g && g.facts) || []).some(f => (f.topic === 'parking' || f.topic === 'toilets') && f.status === 'confirmed'); };
const mapLink = x => `<a href="https://www.openstreetmap.org/?mlat=${esc(x.lat)}&amp;mlon=${esc(x.lon)}#map=18/${esc(x.lat)}/${esc(x.lon)}">On a map</a>`;
const amenityWhat = (kind, x) => [x.fee === 'no' ? 'free' : x.fee === 'yes' ? (kind === 'parking' ? 'pay' : 'a charge') : '',
  kind === 'toilets' && x.wheelchair === 'yes' ? 'wheelchair accessible' : '', x.seasonal && x.seasonal !== 'no' ? 'seasonal' : ''].filter(Boolean).join(', ');
function amenitiesSaid(s) {
  const a = amenitiesOf(s); if (!a) return '';
  const t = (a.toilets || [])[0], p = (a.parking || [])[0];
  const park = p ? `Car park ${awaySaid(p.m)}${p.name ? `: ${esc(p.name)}` : ''}.` : 'No car park mapped within 1 km.';
  const [v, u] = awayM((t || p).m);
  return `<span class="fig-k">${t ? 'Toilets' : 'Car park'}</span><span class="fig">${v}<small>${u}</small></span><span class="say">${t ? park : `${p.name ? esc(p.name) + '. ' : ''}No toilets mapped within 1 km.`} As mapped, not checked.</span>`;
}
function amenitiesHtml(s) {
  const a = amenitiesOf(s); if (!a || s.unlisted || guideHasAmenity(s) || !((a.toilets || []).length || (a.parking || []).length)) return '';
  const rows = [['toilets', 'Toilets'], ['parking', 'Car parks']].filter(([k]) => (a[k] || []).length)
    .map(([k, head]) => `<div><dt>${head}</dt>${a[k].map(x => { const what = amenityWhat(k, x);
      return `<dd>${x.name ? esc(x.name) : k === 'parking' ? 'Car park' : 'Toilets'}, ${awaySaid(x.m)}${what ? `, ${what}` : ''}. ${mapLink(x)}</dd>`; }).join('')}</div>`).join('');
  return `<section class="theplace amenities" id="toilets" aria-labelledby="toilets-h"><h2 id="toilets-h">Toilets and parking</h2>
    <p class="sec-lede">Public toilets and car parks within 1 km, nearest first, in a straight line from where this place is marked.</p>
    <dl class="facts">${rows}</dl>
    <p class="meta">A mapped toilet may be closed in winter, or gone, and a car park may charge or close: check before you rely on one. A straight line is not a route.</p>
    <p class="meta">Mapped by OpenStreetMap: ${AMEN_CREDIT.replace(/\.$/, '')}, <a href="https://opendatacommons.org/licenses/odbl/1-0/">ODbL</a>.</p></section>`;
}
// Rain day by day (preview/rain.js; docs/DESIGN.md, "Rain day by day on a place's page", 19 December 2026): the last
// 7 days, estimated, and the forecast days, from the place's own file. A listed place only; none until its file comes.
const rainDaysTile = s => { const got = details.get(s.id), t = got && got.detail ? got.detail.rain_timeline : null;
  return s.unlisted || !t || !window.RainDays ? '' : foldSec(RainDays.html(t), 'raindays', RainDays.said(t)); };
// After a swim (docs/DESIGN.md, "Pubs, ice cream, baths, parks and nature near a place", 17 December 2026): pubs, ice
// cream and baths or saunas within 1 km, from OpenStreetMap (amenities.pub, .icecream, .bath; scripts/make_amenities.py).
// Only named places, up to three of each, nearest first. As mapped, not checked: a gap is no tile, never "none here".
const AFTER = [['pub', 'Pub', 'Pubs'], ['icecream', 'Ice cream', 'Ice cream'], ['bath', 'Bath or sauna', 'Baths and saunas']];
const AFTER_CAVEAT = 'As mapped by volunteers, not checked: a place may have closed, or open only in summer or at weekends. Check before you go. A straight line is not a route.';
function afterSaid(s) {
  const a = amenitiesOf(s); if (!a) return '';
  const have = AFTER.filter(([k]) => (a[k] || []).length).map(([k, one]) => [a[k][0], k, one]); if (!have.length) return '';
  const [x, k, one] = have.reduce((p, q) => q[0].m < p[0].m ? q : p), [v, u] = awayM(x.m);
  const also = have.filter(h => h[1] !== k).map(h => `${h[2].toLowerCase()} ${awaySaid(h[0].m)}`);
  return `<span class="fig-k">${esc(one)}</span><span class="fig">${v}<small>${u}</small></span><span class="say">${esc(x.name)}.${also.length ? ` Also ${also.join(', ')}.` : ''} As mapped, not checked.</span>`;
}
function afterHtml(s) {
  const a = amenitiesOf(s); if (!a || s.unlisted || !AFTER.some(([k]) => (a[k] || []).length)) return '';
  const rows = AFTER.filter(([k]) => (a[k] || []).length).map(([k, , many]) => `<div><dt>${many}</dt>${a[k].map(x =>
    `<dd>${esc(x.name)}, ${awaySaid(x.m)}${x.seasonal && x.seasonal !== 'no' ? ', seasonal' : ''}. ${mapLink(x)}</dd>`).join('')}</div>`).join('');
  return `<section class="theplace amenities" id="after" aria-labelledby="after-h"><h2 id="after-h">After a swim</h2>
    <p class="sec-lede">Pubs, ice cream and baths or saunas within 1 km, nearest first, in a straight line from where this place is marked.</p>
    <dl class="facts">${rows}</dl>
    <p class="meta">${AFTER_CAVEAT}</p>
    <p class="meta">Mapped by OpenStreetMap: ${AMEN_CREDIT.replace(/\.$/, '')}, <a href="https://opendatacommons.org/licenses/odbl/1-0/">ODbL</a>.</p></section>`;
}
// Parks, access and nature (the same section of DESIGN.md): the national park or National Landscape this place is in,
// open access land within 500 m and protected nature sites within 1 km, from Natural England's maps (the place's own
// file, outdoors; src/dipcast/designations.py). England only, and only what is found: no entry, no tile, and nothing
// ever says a place is not in a park.
const NATURE_KINDS = { sssi: 'Site of Special Scientific Interest', nnr: 'National Nature Reserve', lnr: 'Local Nature Reserve' };
const outdoorsOf = s => { const got = details.get(s.id); return got === undefined ? undefined : (got && got.detail && got.detail.outdoors) || null; };
const parkSaid = n => /^The /.test(n) ? n : `the ${n} National Park`;
const nearSaid = m => m < 10 ? 'here' : `${awaySaid(m)} away`;
function outdoorsSaid(s) {
  const o = outdoorsOf(s); if (!o) return '';
  const n = (o.nature || [])[0], acc = Number.isFinite(o.access_m) ? `Open access land ${o.access_m < 10 ? 'here' : `${awaySaid(o.access_m)} away`}.` : '';
  const [k, fig, line] = o.park ? ['National park', o.park, [n ? `${esc(n.name)} ${nearSaid(n.m)}.` : '', acc]]
    : o.landscape ? ['National Landscape', o.landscape, [n ? `${esc(n.name)} ${nearSaid(n.m)}.` : '', acc]]
      : n ? [NATURE_KINDS[n.kind], n.name, [n.m < 10 ? 'This place is inside it.' : `${awaySaid(n.m)} away.`, acc]]
        : ['Open access land', o.access_m < 10 ? 'Here' : awaySaid(o.access_m), ['Land you may walk on, as Natural England maps it.']];
  return `<span class="fig-k">${esc(k)}</span><span class="fig">${esc(fig)}</span><span class="say">${line.filter(Boolean).join(' ') || 'As Natural England maps it.'}</span>`;
}
function outdoorsHtml(s) {
  const o = outdoorsOf(s); if (!o || s.unlisted) return '';
  const rows = [o.park ? `<div><dt>National park</dt><dd>In ${esc(parkSaid(o.park))}.</dd></div>` : '',
    o.landscape ? `<div><dt>National Landscape</dt><dd>In the ${esc(o.landscape)} National Landscape, an Area of Outstanding Natural Beauty.</dd></div>` : '',
    Number.isFinite(o.access_m) ? `<div><dt>Open access land</dt><dd>${o.access_m < 10 ? 'Here' : `${awaySaid(o.access_m)} away, in a straight line`}.</dd></div>` : '',
    (o.nature || []).length ? `<div><dt>Protected for nature</dt>${o.nature.map(x => `<dd>${P.httpsLink(x.link) ? `<a href="${esc(x.link)}">${esc(x.name)}</a>` : esc(x.name)}, ${esc(NATURE_KINDS[x.kind] || '')}: ${nearSaid(x.m)}.</dd>`).join('')}</div>` : ''].join('');
  return `<section class="theplace amenities" id="outdoors" aria-labelledby="outdoors-h"><h2 id="outdoors-h">Parks, access and nature</h2>
    <p class="sec-lede">The national park or National Landscape this place is in, open access land within 500 m and sites protected for wildlife within 1 km, in a straight line from where this place is marked.</p>
    <dl class="facts">${rows}</dl>
    <p class="meta">Protected sites can have their own rules on access, dogs, fires and boats: follow the signs there. Open access land is land you may walk on; it does not give a right to swim, launch a boat or park, and parts can close for a time. From Natural England's maps of England, not checked on the ground.</p>
    <p class="meta">© Natural England copyright. Contains Ordnance Survey data © Crown copyright and database right. <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">Open Government Licence v3.0</a>.</p></section>`;
}
// Wildlife recorded nearby (docs/DESIGN.md, "Wildlife recorded nearby", 20 December 2026): the face and the section are
// written by the build (src/dipcast/wildlife.py, from data/raw/wildlife.json) into the place's own file, escaped there, so
// a place page and a water's page say the same; preview/wildlife.js shades the sheet's map. A listed place only; no file
// entry, no tile.
const wildlifeOf = s => { const got = details.get(s.id), w = got && got.detail && got.detail.wildlife;
  return w && typeof w.html === 'string' && typeof w.face === 'string' && /^<section class="theplace wildlife"/.test(w.html) ? w : null; };
// The water temperature for the time of year (docs/DESIGN.md, "The water temperature against the same weeks in past
// years", 20 December 2026): built by src/dipcast/water_season.py into the place's file, escaped there. Shown only while
// its reading is under 24 hours old, as the Water figure's own rule (model.js, waterTemp), and only today.
// The lake level for the time of year (docs/DESIGN.md, "The lake level against the same weeks in past years"), from
// water_season.lake_block: the same rules, its own tile.
const seasonOne = (s, key, cls, sec) => { const got = details.get(s.id), w = got && got.detail && got.detail[key];
  const ok = w && typeof w.html === 'string' && typeof w.face === 'string' && w.html.startsWith(`<section class="${cls}"`)
    && now() - Date.parse(w.observed_at) < 24 * 3600e3;
  // Left out where How today compares (howtoday.js) already says it.
  return s.unlisted || !ok || (window.HowToday && window.HowToday.covers(got.detail, now(), key)) ? '' : foldSec(w.html, sec, w.face); };
const seasonTile = s => seasonOne(s, 'water_season', 'theplace wseason', 'wseason') + seasonOne(s, 'lake_season', 'theplace wseason lseason', 'lseason');
const wildlifeTile = s => { const w = wildlifeOf(s); return s.unlisted || !w ? '' : foldSec(w.html, 'wildlife', w.face); };
// Around here at a glance: what is within a kilometre, where it lies from the place and how far, drawn to scale from the
// positions the place's own file holds (amenities, getting_there), north at the top. The nearest of each kind only. A
// row opens the sheet that has the rest, its sources and its cautions. Fewer than two such places: no drawing.
const AR_KINDS = [['pub', 'Pub', 'after', '<path d="M6 4h9v16H6zM15 8h2.5a1.5 1.5 0 0 1 1.5 1.5v4a1.5 1.5 0 0 1-1.5 1.5H15M9 8v8M12 8v8"/>'], ['icecream', 'Ice cream', 'after', '<path d="M7 10a5 5 0 0 1 10 0ZM7.5 10 12 21l4.5-11"/>'],
  ['bath', 'Bath or sauna', 'after', '<path d="M4 12h16v3a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4ZM7 12V6a2 2 0 0 1 4 0"/>'], ['toilets', 'Toilets', 'toilets', '<circle cx="8" cy="5" r="1.8"/><circle cx="16" cy="5" r="1.8"/><path d="M6 9h4v6H9v5H7v-5H6ZM16 9l2.5 6H17v5h-2v-5h-1.5Z"/>'],
  ['parking', 'Car park', 'toilets', '<path d="M4 16v-3l2-5h12l2 5v3ZM4 13h16"/><circle cx="7.5" cy="17" r="1.6"/><circle cx="16.5" cy="17" r="1.6"/>'], ['bus', 'Bus stop', 'getthere', '<rect x="5" y="4" width="14" height="14" rx="2"/><path d="M5 12h14M8 18v2M16 18v2M8 15h.01M16 15h.01"/>'],
  ['rail', 'Railway station', 'getthere', '<rect x="6" y="3" width="12" height="14" rx="3"/><path d="M6 11h12M8 21l2-4M16 21l-2-4M9 14h.01M15 14h.01"/>']];
function aroundNear(s) {
  const a = amenitiesOf(s) || {}, gt = gtOf(s) || {}, own = !guideHasAmenity(s);
  return AR_KINDS.map(([k, kind, to, ic]) => { const x = ((k === 'bus' || k === 'rail' ? gt : a)[k] || [])[0];
    return !x || x.m > 1000 || !isNum(x.lat) || !isNum(x.lon) || (to === 'toilets' && !own) ? null
      : { k, kind, to, ic: glyph(ic), m: x.m, lat: x.lat, lon: x.lon, name: k === 'bus' ? stopName(x) : x.name || '', e: (x.lon - s.lon) * Math.cos(s.lat * Math.PI / 180), n: x.lat - s.lat }; }).filter(Boolean).sort((p, q) => p.m - q.m);
}
// The drawn map under it (the place's own file, around_map; scripts/make_around_maps.py): water, woods, buildings, roads and
// paths from OpenStreetMap, quiet, with the signs on top. The file gives the middle of the drawing, metres to a unit and
// the shapes, in half units; the signs are placed here from the same positions the list is made from.
const AR_W = 440, AR_H = 336;
const arSign = (x, p) => `<g data-do="jump" data-to="${x.to}" data-say="${esc(`${x.name || x.kind}, ${awaySaid(x.m)}`)}" transform="translate(${p.x.toFixed(1)} ${p.y.toFixed(1)})"><circle class="ar-sign" r="15"/><g transform="translate(-10 -10)">${x.ic.replace('<svg', '<svg width="20" height="20"')}</g></g>`;
function aroundMap(near, map) {
  const at = p => ({ x: AR_W / 2 + (p.lon - map.at[0]) * 111320 * Math.cos(map.here.lat * Math.PI / 180) / map.s, y: AR_H / 2 - (p.lat - map.at[1]) * 111320 / map.s });
  const here = at(map.here), dots = near.map(at), signs = dots.map(p => ({ ...p }));
  // A sign stands on its true position, moved only until it is clear of the others and of the place, with a line back.
  for (let turn = 0; turn < 200; turn++) { let moved = false;
    signs.forEach((p, i) => { for (let j = -1; j < i; j++) { const q = j < 0 ? here : signs[j], gap = j < 0 ? 29 : 34, dx = p.x - q.x, dy = p.y - q.y, d = Math.hypot(dx, dy);
      if (d >= gap) continue; moved = true; const ux = d ? dx / d : Math.cos(i), uy = d ? dy / d : Math.sin(i), step = j < 0 ? gap - d + .5 : (gap - d) / 2 + .5; p.x += ux * step; p.y += uy * step; if (j >= 0) { q.x -= ux * step; q.y -= uy * step; } }
      p.x = Math.min(AR_W - 20, Math.max(20, p.x)); p.y = Math.min(AR_H - 20, Math.max(20, p.y)); });
    if (!moved) break; }
  const [m, w] = [500, 200, 100].map(v => [v, v / map.s]).find(v => v[1] <= 110) || [100, 100 / map.s];
  // The place's own label goes on the side with the most room.
  const lab = [[0, 26], [0, -18], [map.off ? 54 : 46, 4], [map.off ? -54 : -46, 4]].map(([x, y]) => ({ x: here.x + x, y: here.y + y })).map(p => ({ ...p, room: Math.min(...signs.map(q => Math.hypot(Math.max(0, Math.abs(q.x - p.x) - 28), q.y - p.y + 4)), p.x - 30, AR_W - 30 - p.x, p.y - 12, AR_H - 6 - p.y) })).reduce((a, b) => b.room > a.room && a.room < 20 ? b : a);
  const names = (list, cls) => (list || []).map(([x, y, turn, t]) => `<text class="${cls}" transform="translate(${x} ${y}) rotate(${turn})" dy=".35em">${esc(t)}</text>`).join('');
  return `<svg class="ar-map" viewBox="0 0 ${AR_W} ${AR_H}" aria-hidden="true" focusable="false" data-marks="xy"><rect class="ar-land" width="${AR_W}" height="${AR_H}"/>
    <g transform="scale(.5)">${['g', 'f', 'w', 'u', 'v', 'h', 'p', 't0', 't', 'c0', 'b0', 'a0', 'c', 'b', 'a'].map(k => map[k[0]] ? `<path class="ar-l ar-${k}" d="${map[k[0]]}"/>` : '').join('')}</g>
    ${names(map.n.w, 'ar-nw')}${names(map.n.r, 'ar-nr')}
    <g class="ar-scale" transform="translate(12 ${AR_H - 12})"><path d="M0-4V0H${w.toFixed(1)}V-4"/><text x="${(w + 6).toFixed(1)}" y="1">${m} m</text></g>
    ${dots.map((p, i) => Math.hypot(p.x - signs[i].x, p.y - signs[i].y) < 4 ? '' : `<path class="ar-tie" d="M${p.x.toFixed(1)} ${p.y.toFixed(1)}L${signs[i].x.toFixed(1)} ${signs[i].y.toFixed(1)}"/><circle class="ar-dot" cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="3"/>`).join('')}
    <circle class="ar-here" cx="${here.x.toFixed(1)}" cy="${here.y.toFixed(1)}" r="9"/><text class="ar-nh" x="${lab.x.toFixed(1)}" y="${lab.y.toFixed(1)}">${map.off ? 'Marked point' : 'Swim spot'}</text>${near.map((x, i) => arSign(x, signs[i])).join('')}</svg>`;
}
// Without a drawn map: the same signs on plain distance rings.
function aroundRings(near) {
  const R = 140, far = near[near.length - 1].m, reach = far <= 250 ? 250 : far <= 500 ? 500 : 1000, rings = [reach / 2, reach];
  const at = near.map(x => { const len = Math.hypot(x.e, x.n) || 1, r = x.m / reach * R; return { x: x.e / len * r, y: -x.n / len * r }; });
  // The dot is at the true place. Its sign is moved along until it is clear of the others and of the middle, with a line back to the dot.
  const signs = at.map(p => { const a = Math.atan2(p.y, p.x), r = Math.max(Math.hypot(p.x, p.y), 34); return { x: Math.cos(a) * r, y: Math.sin(a) * r }; });
  for (let turn = 0; turn < 200; turn++) { let moved = false;
    for (let i = 0; i < signs.length; i++) for (let j = -1; j < i; j++) { const q = j < 0 ? { x: 0, y: 0 } : signs[j], p = signs[i], gap = j < 0 ? 32 : 36, dx = p.x - q.x, dy = p.y - q.y, d = Math.hypot(dx, dy);
      if (d < gap) { moved = true; const ux = d ? dx / d : Math.cos(i), uy = d ? dy / d : Math.sin(i), step = (gap - d) / 2 + .5; p.x += ux * step; p.y += uy * step; if (j >= 0) { q.x -= ux * step; q.y -= uy * step; } } }
    if (!moved) break; }
  // A ring's distance is written on the part of it with no sign over it: straight down if that is clear, else round to a side.
  const ringName = m => { const r = m / reach * R, spots = [90, 60, 120, 30, 150, -30, -150, -60, -120].map(d => { const a = d * Math.PI / 180, x = Math.cos(a) * (r + 22), y = Math.sin(a) * (r + 9) + 4;
      return { x, y, clear: Math.min(...signs.map(p => Math.hypot((p.x - x) * .75, p.y - y))) }; });
    const p = spots.find(q => q.clear >= 26) || spots.reduce((q, z) => z.clear > q.clear ? z : q); return `<text class="ar-m" x="${p.x.toFixed(1)}" y="${p.y.toFixed(1)}">${num(m)} m</text>`; };
  return `<svg class="ar-map" viewBox="-170 -170 340 340" aria-hidden="true" focusable="false" data-marks="xy">${[...rings].reverse().map(m => `<circle class="ar-ring" r="${m / reach * R}"/>`).join('')}${rings.map(ringName).join('')}<text class="ar-m" y="${-R - 8}">N</text>
    ${near.map((x, i) => `<path class="ar-tie" d="M${at[i].x.toFixed(1)} ${at[i].y.toFixed(1)}L${signs[i].x.toFixed(1)} ${signs[i].y.toFixed(1)}"/><circle class="ar-dot" cx="${at[i].x.toFixed(1)}" cy="${at[i].y.toFixed(1)}" r="3"/>`).join('')}
    <circle class="ar-here" r="9"/>${near.map((x, i) => arSign(x, signs[i])).join('')}</svg>`;
}
function aroundHtml(s) {
  const near = s.unlisted ? [] : aroundNear(s); if (near.length < 2) return '';
  const am = amenitiesOf(s), none = am && !guideHasAmenity(s) && !(am.toilets || []).length && !near.some(x => x.k === 'toilets') ? 'No toilets mapped within 1 km. ' : '';
  const got = details.get(s.id), map = got && got.detail && got.detail.around_map;
  return `<div class="ar"><figure class="ar-fig${map ? ' is-map' : ''}">${map ? aroundMap(near, map) : aroundRings(near)}</figure><div class="ar-side"><ul class="ar-list">${near.map(x => `<li><button type="button" class="ar-row" data-do="jump" data-to="${x.to}"><span class="ar-ic">${x.ic}</span><span class="ar-name"><b>${esc(x.name || x.kind)}</b>${x.name ? `<span class="meta">${esc(x.kind)}</span>` : ''}</span><span class="ar-far">${awaySaid(x.m)}</span>${NX_IC.chev}</button></li>`).join('')}</ul>
    <p class="meta">${none}${map && map.off ? `The point SwimSignal has marked is about ${num(map.off)} m from the water, so distances from the water differ. ` : ''}The nearest of each within 1 km, in a straight line, not a route. As mapped, not checked. <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>${map ? ', by way of <a href="https://overturemaps.org/">Overture Maps</a>' : ''}; stops from NaPTAN.</p></div></div>`;
}
// Samples here by river groups (docs/DESIGN.md, "Samples here by river groups", 14 December 2026): results that
// river-testing groups have published for the water at this place, from the place's own file (group_samples,
// src/dipcast/group_samples.py): one entry per group's sampling point on the same river within 1 km, nearest first. An
// observation, never part of the level, so no level colour (a colour on this page means a risk level, and a count is not
// one, as measured.js says). Past samples with their dates, not today's water; the group credited and linked, the
// method said, and an E. coli count set against 900 in measured.js's words. No entry: no tile, as for lab results sent.
const groupsOf = s => { const got = details.get(s.id); return got === undefined ? undefined : ((got && got.detail && got.detail.group_samples) || []).filter(g => g && Array.isArray(g.recent) && g.recent.length); };
const gsDay = t => new Date(String(t).slice(0, 10) + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
const gsCount = c => { const k = num(c[0], c[0] % 1 ? 1 : 0); return c[1] === '<' ? `under ${k}` : c[1] === '>' ? `over ${k}` : k; };
// Against 900 only where the count settles it, as measured.js's measuredVs: "under 10" is under, "over 500" is not known.
const gsOver = c => !c ? '' : c[1] === '<' ? (c[0] <= 900 ? 'No' : 'Not known') : c[1] === '>' ? (c[0] >= 900 ? 'Yes' : 'Not known') : c[0] > 900 ? 'Yes' : 'No';
const gsYears = g => { const a = String(g.first).slice(0, 4), b = String(g.last).slice(0, 4); return a === b ? `in ${a}` : `${a} to ${b}`; };
const gsHow = g => { const lab = (g.method_kind || []).includes('lab'), kit = (g.method_kind || []).includes('kit'), m = (g.method || []).map(esc).join('; ');
  const labs = (g.lab || []).map(esc).join(', ');
  return (lab && !kit ? `Tested by a laboratory${labs ? `, ${labs}` : ''}.`
    : kit && !lab ? 'Counted by the group with a field test kit, not by a laboratory.'
      : `Some tested by a laboratory${labs ? ` (${labs})` : ''}, some counted by the group with a field test kit.`) + (m ? ` Method: ${m}.` : ''); };
function groupsSaid(s) {
  const gs = groupsOf(s); if (gs === undefined) return 'Reading the samples…'; if (!gs.length) return '';
  const latest = gs.map(g => [g, g.recent[0]]).reduce((a, b) => String(b[1].t) > String(a[1].t) ? b : a), [g, o] = latest;
  const [k, c] = o.ecoli ? ['E. coli', o.ecoli] : ['Intestinal enterococci', o.enterococci];
  const n = gs.reduce((t, x) => t + (x.samples || 0), 0), e = gs.reduce((t, x) => t + ((x.ecoli || {}).over || 0), 0), en = gs.reduce((t, x) => t + ((x.ecoli || {}).n || 0), 0);
  return `<span class="fig-k">${k} at the latest sample, ${esc(gsDay(o.t))}</span><span class="fig">${esc(gsCount(c))}<small>per 100 ml</small></span>`
    + `<span class="say">By ${esc(g.group)}${gs.length > 1 ? ' and others' : ''}. ${num(n)} ${n === 1 ? 'sample' : 'samples'} here${en ? `, ${num(e)} of ${num(en)} over 900 E.&nbsp;coli` : ''}. Past samples, not today's water.</span>`;
}
function groupsHtml(s) {
  const gs = groupsOf(s); if (!gs || !gs.length || s.unlisted) return '';
  const one = g => { const ie = g.recent.some(o => o.enterococci), ec = g.recent.some(o => o.ecoli);
    // Along the river where the network check placed it (scripts/group_samples/place_points.py), in the Wessex page's
    // words; else the straight line.
    const along = Number.isFinite(g.along_m) && /^(up|down)stream$/.test(g.direction || '')
      ? (g.along_m < 20 ? 'where this place is marked' : `about ${g.along_m < 1000 ? `${num(g.along_m)} m` : `${num(g.along_m / 1000, 1)} km`} ${g.direction} of this place along the river`) : '';
    const away = along || (Number.isFinite(g.m) ? (g.m < 20 ? 'where this place is marked' : `${num(g.m)} m in a straight line from where this place is marked`) : '');
    const zero = g.recent.some(o => [o.ecoli, o.enterococci].some(c => c && c[0] === 0 && !c[1]));
    const src = P.httpsLink(g.link) ? g.link : P.httpsLink(g.url) ? g.url : '';
    return `<h3>${P.httpsLink(g.url) ? `<a href="${esc(g.url)}">${esc(g.group)}</a>` : esc(g.group)}</h3>
      <p>Taken at ${esc(g.site)}${away ? `, ${away}` : ''}${g.river ? `, on the ${esc(g.river.replace(/^river /i, 'River '))}` : ''}. ${num(g.samples)} ${g.samples === 1 ? 'sample' : 'samples'}, ${esc(gsYears(g))}${g.ecoli && g.ecoli.n ? `; ${num(g.ecoli.over)} of ${num(g.ecoli.n)} E.&nbsp;coli counts were over 900${g.ecoli.unknown ? `, and ${num(g.ecoli.unknown)} ${g.ecoli.unknown === 1 ? 'is' : 'are'} given only as a limit` : ''}` : ''}.</p>
      <p>${along ? 'The same monitored storm overflows are upstream of both, and none discharges between them. ' : ''}${gsHow(g)}${zero ? ' A count of 0 is as published: the lowest count the test can detect is not given, so 0 does not mean no bacteria.' : ''}</p>
      <div class="gs-wrap"><table class="seasonal gs-table"><caption class="meta">${g.recent.length < g.samples ? `The latest ${num(g.recent.length)}` : g.samples === 1 ? 'The sample' : `All ${num(g.samples)}`}, newest first, per 100 ml.</caption>
      <thead><tr><th scope="col">Taken</th>${ec ? '<th scope="col" class="num">E. coli</th><th scope="col" class="num">Over 900</th>' : ''}${ie ? '<th scope="col" class="num">Enterococci</th>' : ''}</tr></thead><tbody>
      ${g.recent.map(o => `<tr><th scope="row">${esc(gsDay(o.t))}</th>${ec ? `<td class="num">${o.ecoli ? esc(gsCount(o.ecoli)) : '<span class="sr">Not tested</span>'}</td><td class="num o9">${o.ecoli ? gsOver(o.ecoli) : ''}</td>` : ''}${ie ? `<td class="num">${o.enterococci ? esc(gsCount(o.enterococci)) : '<span class="sr">Not tested</span>'}</td>` : ''}</tr>`).join('')}</tbody></table></div>
      <p class="meta">Results: ${esc(String(g.credit).replace(/\.$/, ''))}${String(g.credit).includes(g.licence_name) ? '' : `, ${esc(g.licence_name)}`}.${src ? ` <a href="${esc(src)}">The group's own results</a>.` : ''}</p>`; };
  return `<section class="theplace gsamples" id="groupsamples" aria-labelledby="groupsamples-h"><h2 id="groupsamples-h">Samples here by river groups</h2>
    <p class="sec-lede">Results that river-testing groups have published for the water here, with the dates they were taken. Past samples, not today's water: after rain a count can change within hours. SwimSignal did not take or check the samples, and they do not change the forecast.</p>
    ${gs.map(one).join('')}
    ${gs.some(g => g.ecoli && g.ecoli.n) ? '<p class="meta">900 per 100&nbsp;ml is the line the E.&nbsp;coli estimate uses: the threshold in the inland "sufficient" rating, which is worked out over four seasons, not a pass or fail for one sample.</p>' : ''}</section>`;
}
// Accessible toilet and parking (docs/DESIGN.md, "Accessible toilets and disabled parking from OpenStreetMap",
// 11 December 2026): the nearest toilet mapped as wheelchair accessible and the nearest disabled parking within 1 km
// (amenities.wc, .badge), and any beach or slipway's wheelchair tag (.edge). As mapped, not checked; a gap is never
// "not accessible". Shown whether or not the guide has a parking note: the guide holds nothing on access yet.
const ACCESS_CAVEAT = 'As mapped by volunteers, not checked. Most toilets and car parks have no access mapped at all, so one missing here may still be there. Nothing here says whether the way from the road to the water’s edge is step-free.';
const EDGE_SAID = { yes: 'mapped as wheelchair accessible', designated: 'mapped as wheelchair accessible', limited: 'mapped as partly wheelchair accessible', no: 'mapped as not wheelchair accessible' };
const spacesSaid = x => { if (x.bay) return 'a disabled bay'; const v = String(x['capacity:disabled'] || '').trim();
  return /^\d+$/.test(v) ? (v === '1' ? '1 disabled space' : `${Number(v)} disabled spaces`) : 'disabled spaces'; };
function accessSaid(s) {
  const a = amenitiesOf(s); const w = a && (a.wc || [])[0], b = a && (a.badge || [])[0]; if (!w && !b) return '';
  const [v, u] = awayM((w || b).m);
  const line = w ? (b ? `Disabled parking ${awaySaid(b.m)}: ${spacesSaid(b)}.` : 'No disabled parking mapped within 1 km.')
    : `${capFirst(spacesSaid(b))}. No accessible toilet mapped within 1 km.`;
  return `<span class="fig-k">${w ? 'Accessible toilet' : 'Disabled parking'}</span><span class="fig">${v}<small>${u}</small></span><span class="say">${line} As mapped, not checked.</span>`;
}
function accessHtml(s) {
  const a = amenitiesOf(s); if (!a || s.unlisted || !((a.wc || []).length || (a.badge || []).length)) return '';
  const named = x => x.name ? `${esc(x.name)}, ` : '';
  const rows = [
    ['Accessible toilet', (a.wc || []).map(x => `${named(x)}${awaySaid(x.m)}, mapped wheelchair ${x.wheelchair === 'designated' ? 'designated' : 'accessible'}. ${mapLink(x)}`)],
    ['Disabled parking', (a.badge || []).map(x => `${named(x)}${awaySaid(x.m)}, ${spacesSaid(x)}. ${mapLink(x)}`)],
    ['At the water', (a.edge || []).map(x => `${x.name ? `${esc(x.name)} (${esc(x.what)})` : esc(capFirst(x.what))}, ${awaySaid(x.m)}, ${EDGE_SAID[x.wheelchair] || `wheelchair: ${esc(x.wheelchair)}`}. ${mapLink(x)}`)],
  ].filter(([, v]) => v.length);
  return `<section class="theplace amenities" id="access" aria-labelledby="access-h"><h2 id="access-h">Accessible toilet and parking</h2>
    <p class="sec-lede">The nearest public toilet mapped as wheelchair accessible and the nearest disabled parking within 1 km, in a straight line from where this place is marked.</p>
    <dl class="facts">${rows.map(([k, v]) => `<div><dt>${k}</dt>${v.map(x => `<dd>${x}</dd>`).join('')}</div>`).join('')}</dl>
    <p class="meta">${ACCESS_CAVEAT}</p>
    <p class="meta">Mapped by OpenStreetMap: ${AMEN_CREDIT.replace(/\.$/, '')}, <a href="https://opendatacommons.org/licenses/odbl/1-0/">ODbL</a>.</p></section>`;
}
// Your swims: how many this device has logged here, and the last. Read from the journal each time it is drawn. With
// any logged, a link to the whole journal on Saved (14 December 2026), so a swimmer finds the log from where they log.
function swimsSaid(s) {
  const mine = (typeof journalNow === 'function' ? journalNow() : []).filter(e => e.id === s.id).sort((a, b) => b.date.localeCompare(a.date));
  return `<span class="fig${mine.length ? '' : ' words'}">${mine.length ? `${mine.length}<small>${mine.length === 1 ? 'swim' : 'swims'} logged</small>` : ''}</span>`
    + `<span class="say">${mine.length ? `The last on ${esc(P.shortDate(mine[0].date))}. <a href="${esc(link({ view: 'saved' }))}#journal">Your swim journal</a> is on Saved, kept on this device only.` : 'None logged here yet. Kept on this device only.'}</span>`;
}
// The water temperature this page shows today, for the journal to keep with a swim (journal.js, journalSeen): the
// figure, and whether it was measured or estimated, as the Water temperature tile says it (model.js, waterTemp). Not a
// later day's, nor the last build's figure for yesterday shown after midnight: those are not the water of the swim.
function journalWaterShown(s, iso) {
  const t = P.waterTemp(s, iso, now()); if (!t || t.ahead || t.dated) return null;
  const measured = /^Measured/.test(t.note); if (measured && (s.water_temp || {}).close) return null;   // Windermere's outflow (lake_outflow.py): not the water of the swim
  const c = measured ? (s.water_temp || {}).temp_c : (s.water_temp_est || {}).temp_c;
  return typeof c === 'number' ? { c, est: !measured } : null;
}
window.journalWaterShown = journalWaterShown;   // journal.js asks for it by this name, outside this file's closure
// The day's strongest forecast wind, km/h, for the journal to keep: only with DIPCAST_SWIM_COMPARE on.
function journalWindShown(s, iso) { const w = DATA.swim_compare ? skyOf(s, iso) : null; return w && isNum(w.wind_kmh) ? w.wind_kmh : null; }
window.journalWindShown = journalWindShown;
// Compared with your last swim (model.js, swimCompare; DIPCAST_SWIM_COMPARE): today's figures against those the
// journal kept, read and drawn on this device. Only on today's page: the journal's figures are a swim's own day.
function swimCompareHtml(s, day) {
  if (!DATA.swim_compare || s.unlisted || day !== today() || typeof journalNow !== 'function') return '';
  const t = journalWaterShown(s, day), e = estOf(s), w = skyOf(s, day), x = (s.days || []).find(q => q.date === day), rs = s.river_state || {};
  const c = P.swimCompare(journalNow(), s, {
    water: t ? { c: t.c, est: !!t.est, within: t.est && e ? e.within_c ?? e.typical_c : undefined } : null,
    wind: w ? w.wind_kmh : null, rain: x && !(x.rain_missing_share > 0) ? x.rain_48h_mm : null,
    river: !rs.stale && rs.water !== 'lake' ? rs.level_m : null }, day);
  if (!c) return '';
  const name = (spotOf(c.id) || {}).name || c.name, none = '<span class="no">No figure</span>';
  const label = k => k === 'Wind' ? 'Wind, up to' : k === 'Rain' ? 'Rain, 2 days' : k;
  return `<section class="lastswim" id="lastswim" aria-labelledby="lastswim-h"><h2 id="lastswim-h">Compared with your last swim</h2>
    <p class="swc-when">${c.same ? 'Here' : esc(name)}, ${esc(P.shortDate(c.date))}, ${esc(c.ago)}.${c.same ? '' : ' A different place, so part of each gap is the place.'}${c.newer ? ' A later swim kept no figures.' : ''}</p>
    <table><thead><tr><th scope="col"><span class="sr">Figure</span></th><th scope="col">Today</th><th scope="col">That swim</th></tr></thead>
    <tbody>${c.rows.map(r => `<tr><th scope="row">${esc(label(r.k))}</th><td><b>${r.now === null ? none : esc(r.now)}</b></td><td>${r.then === null ? none : esc(r.then)}</td></tr>${r.change ? `<tr class="swc-gap"><td></td><td colspan="2">${esc(r.change)}${r.note ? `<small>${esc(r.note)}</small>` : ''}</td></tr>` : ''}`).join('')}</tbody></table>
    <p class="meta">Water, wind${c.rows.some(r => r.k === 'River level') ? ', rain and river level' : ' and rain'} only. Wind and rain are forecasts. This is not a safety check, and does not compare pollution or warnings: see today's level and any notices above. Your journal stays on this device.</p></section>`;
}
// From swimmers: the share who would swim here again once three have reviewed it, as the reviews tile has it
// (reviews.js), else how many reviews; and the notes on a visit still current. Until the list is read, it says so.
let swimRead = false;
function swimmersSaid(s) {
  if (!swimRead) return 'Reading what swimmers have sent…';
  const data = typeof REVIEWS === 'undefined' ? null : REVIEWS;
  if (!data || !data.on) return 'Reviews and notes are not being taken just now.';
  const sc = reviewScore(reviewRows((data.spots || {})[s.id], reviewsNow(), s.id).filter(r => !r.waiting));
  const live = typeof visitRows === 'function' ? visitRows((data.visits || {})[s.id], [], s.id, rvToday()).length : 0;
  const notes = live ? ` ${live === 1 ? 'One note' : `${live} notes`} from a recent visit.` : '';
  if (sc.pct !== null) return `<span class="fig-k">Would swim here again</span><span class="fig">${sc.pct}%</span>`
    + `<span class="meter share" aria-hidden="true"><i class="seg on" style="width:${sc.pct}%"></i><i class="seg" style="width:${100 - sc.pct}%"></i></span><span class="say">${sc.yes} of ${sc.n} reviews.${notes}</span>`;
  if (sc.n) return `<span class="fig-k">Reviews</span><span class="fig">${sc.n}<small>${sc.n === 1 ? 'review' : 'reviews'}</small></span><span class="say">${esc(reviewSentence(sc))}${notes}</span>`;
  return `<span class="fig-k">Reviews</span><span class="fig words">None yet</span><span class="say">${notes ? notes.trim() : 'Been here? Say whether you would swim here again.'}</span>`;
}
// Five days here (preview/fivedays.js; docs/DESIGN.md, "Five days here"): the next days as one grid under the day's conditions.
// Not for a point picked on the map, which has no daily forecast of its own.
function fiveDaysHtml(s, day) {
  if (!window.FiveDays || s.unlisted) return '';
  return window.FiveDays.html(window.FiveDays.model(s, DATA, now(), P), day, c => link({ id: s.id, day: c.date }));
}
function placeHtml() {
  const s = spotOf(route.id), pt = route.point ? POINTS.get(route.id) : null;
  if (NEXT && s && !(s.unlisted && s.error)) return pnPlaceHtml(s);
  if (!s && route.point) return `${bar(true)}<main id="main" class="home"><section class="opening"><p class="backline"><a href="${link({ view: 'map', day: route.day })}">${IC.back}Map</a></p>
    <h1 id="title" tabindex="-1">${pt && pt.failed ? 'No forecast could be made' : 'Working out the forecast'}</h1>
    <p class="lede" role="status">${pt && pt.failed ? `Could not make a forecast for this point: ${esc(pt.failed)}.` : 'For the point you picked on the map…'}</p></section>${foot()}</main>${tabbar()}`;
  if (s && s.unlisted && s.error) return pointNoneHtml(s, placeDay(s));
  if (!s) return `${bar(true)}<main id="main" class="home"><section class="opening"><h1 id="title" tabindex="-1">That place is not listed</h1><p class="lede">The link names a place this forecast does not cover, or one that has been removed.</p><p><a class="btn primary" href="${HOME || './'}">Find a place</a></p></section>${foot()}</main>${tabbar()}`;
  const day = placeDay(s), hero = photoOf(s.id), isKept = shownList(LISTS).spots.includes(s.id), o = P.official(s);
  const missed = route.day && route.day !== day ? `<p class="notice" role="note"><b>This link was for ${esc(P.longDate(route.day))}.</b> That day is no longer in the forecast, so this shows today.</p>` : '';
  const tools = `<div class="tools"><a class="tool" href="${s.unlisted ? link({ view: 'map', day }) : link({ day })}">${IC.back}<span>${s.unlisted ? 'Map' : 'All places'}</span></a><span class="tools-r">${s.unlisted ? '' : `<button type="button" class="tool" data-do="keep" aria-pressed="${isKept}">${IC.save}<span>${isKept ? 'Saved' : 'Save'}</span></button>`}<button type="button" class="tool" data-do="share" aria-label="Share this forecast">${IC.share}</button></span></div>`;
  return `${bar(true)}<main id="main" class="place${hero ? ' has-photo' : ''}">
    <div class="top">
      ${hero ? `<figure class="hero"><img src="guides/photos/${encodeURIComponent(hero.file)}" width="${hero.w}" height="${hero.h}" alt="${esc(String(hero.caption || s.name).replace(/[.\s]+$/, ''))}." decoding="async" fetchpriority="high">${tools}<figcaption>${credit(hero)}</figcaption></figure>` : tools}
      <div class="head"><h1 id="title" tabindex="-1">${esc(s.name)}</h1><p class="kind">${esc(kindLine(s))}</p><p class="meta" id="tool-said" role="status"></p></div>
      <div class="first">${stale()}${missed}${officialHtml(o, s.danger_note)}
        <i class="tabs-top" aria-hidden="true"></i>${dayTabsHtml(P.dayTabs(s, DATA), day, 'Day', d => link({ id: s.id, day: d }))}
        ${answerHtml(s, day)}${s.unlisted ? '' : '<div class="clear-line" id="clear-line"></div><p class="meta clear-msg" id="clear-msg" role="status"></p><div class="clear-line suit-line" id="suit-line"></div><p class="meta clear-msg" id="suit-msg" role="status"></p>'}${canPlanHere(s) || !s.unlisted ? `<p class="planhere">${canPlanHere(s) ? `<a class="btn" href="${esc(planHereLink(s, day))}" data-plan-new>${esc(planHereWords())}</a>` : ''}${
          s.unlisted ? '' : `<button type="button" class="btn" data-do="share-picture">Share as a picture</button><button type="button" class="btn" data-do="chat-text">${chatShares() ? 'Share as text' : 'Copy as text'}</button>${typeof outingIcs === 'function' ? '<button type="button" class="btn" data-do="place-ics">Add to calendar</button>' : ''}`}</p>${
          s.unlisted ? '' : '<p class="meta chat-said" id="chat-said" role="status"></p>'}` : ''}</div>
      ${condsHtml(s, day)}
      ${fiveDaysHtml(s, day)}
    </div>
    ${window.RiverChart && !s.unlisted ? window.RiverChart.slot(s, day === today(), now()) : ''}${window.SinceYesterday ? window.SinceYesterday.slot(s, day === today()) : ''}
    <div class="more">${foldSec(behindHtml(s, day), 'behind', behindSaid(s, day))}${foldSec(upstreamHtml(s, day), 'upstream', upstreamSaid(s, day))}${plumeWanted(s) ? '<div id="plume-slot"></div>' : ''}${nearbyHtml(s, day)}${foldSec(riverHtml(s, day), 'riverdays', riverSaid(s))}</div>
    ${rainDaysTile(s)}
    ${isLake(s) ? foldSec(algaeHtml(s), 'algae', algaeSaid(s)) : ''}
    ${s.unlisted ? testedHtml(s, day) : foldSec(recordHtml(s, testedHtml(s, day)), 'record', recordSaid(s))}
    ${reliabilityFold(s)}
    ${labHas(s) ? foldSec(labHtml(s), 'lab', labSaid(s)) : ''}
    ${s.unlisted ? '' : foldSec(groupsHtml(s), 'groupsamples', groupsSaid(s))}
    ${s.unlisted ? `<section class="theplace" aria-labelledby="place-h"><h2 id="place-h">This point</h2><p class="sec-lede">Not one of the listed places: nobody has checked it by hand, and it has no rain forecast of its own and no E.&nbsp;coli estimate.${s.rain_km ? ` Rain is from the forecast for the area next to this point's, about ${esc(s.rain_km)} km away.` : ''}</p>${requestHtml(s)}</section>` : placeSec(s, placeFactsHtml(s))}
    ${s.unlisted ? '' : foldSec(getThereHtml(s), 'getthere', getThereSaid(s))}
    ${s.unlisted || !amenitiesHtml(s) ? '' : foldSec(amenitiesHtml(s), 'toilets', amenitiesSaid(s))}
    ${s.unlisted || !accessHtml(s) ? '' : foldSec(accessHtml(s), 'access', accessSaid(s))}
    ${s.unlisted || !afterHtml(s) ? '' : foldSec(afterHtml(s), 'after', afterSaid(s))}
    ${s.unlisted || !outdoorsHtml(s) ? '' : foldSec(outdoorsHtml(s), 'outdoors', outdoorsSaid(s))}
    ${seasonTile(s)}${wildlifeTile(s)}
    ${logHtml(s)}
    ${foldSec(swimmersHtml(s), 'swimmers', swimmersSaid(s))}
    ${foot()}
  </main>${tabbar()}`;
}
// ---------------------------------------------------------------- a place's page
// The order (docs/DESIGN.md, "Waterline"): the photo, the name, official advice in full, the dated forecast, then the
// five days, which cross the waterline: the air and the rain above it, the pollution risk and the water below. Under
// them what is predicted and what was measured, side by side and never in one box; then what is in the water, why this
// level, and everything else in the page's groups. A place with no forecast has the same page: its days show the
// weather, and where the risk would hang it says in words that there is none.
// A condition is a reading when an instrument measured it (a gauge, a turbidity sensor, a water thermometer), a forecast
// or estimate when a model made it. Daylight is neither.
function pnTag(c) {
  if (/^(River|Lake) level$/.test(c.k)) return c.v === 'No current reading' ? '' : 'Reading';
  if (c.k === 'River cloudiness') return /Not a bacteria test/.test(c.note || '') ? 'Reading' : '';
  if (c.k === 'Water') return /^Measured/.test(c.note || '') ? 'Reading' : 'Estimate';
  if (c.k === 'Rain') return 'Fallen and forecast';
  return c.k === 'Daylight' ? '' : 'Forecast';
}
// ---- the graphics: each is one real figure, drawn
// Water: where the estimate sits from 0 to 25 °C, its give or take, and the RNLI's 15 °C cold water line.
// range: a weather estimate's likely low and high at a lake (lake_weather.py), drawn in place of give or take `within`.
function gTemp(t, within, range) {
  const x = v => Math.max(0, Math.min(100, v / 25 * 100)), w = isNum(within) ? within : 0;
  const [lo, hi] = range && range.every(isNum) ? range : [t - w, t + w];
  return `<span class="g g-temp" aria-hidden="true"><span class="g-track">${hi > lo ? `<i class="g-range" style="left:${x(lo)}%;width:${x(hi) - x(lo)}%"></i>` : ''}<i class="g-line" style="left:${x(P.COLD_C || 15)}%"></i><i class="g-at" style="left:${x(t)}%"></i></span>
    <span class="g-ends"><span>0°</span><span class="g-mid" style="left:${x(P.COLD_C || 15)}%">${P.COLD_C || 15}° cold below</span><span>25°</span></span></span>`;
}
// A gauge: the reading against its usual range, on a scale that holds both.
function gLevel(rs) {
  const lo = rs.typical_low_m, hi = rs.typical_high_m, v = rs.level_m; if (![lo, hi, v].every(isNum) || hi <= lo) return '';
  const pad = (hi - lo) * .25, a = Math.min(lo - pad, v - pad / 2), b = Math.max(hi + pad, v + pad / 2), y = q => (q - a) / (b - a) * 100;
  return `<span class="g g-level" aria-hidden="true"><span class="g-track"><i class="g-range" style="left:${y(lo)}%;width:${y(hi) - y(lo)}%"></i><i class="g-at" style="left:${y(v)}%"></i></span>
    <span class="g-ends"><span style="left:${y(lo)}%" class="g-mid">${num(lo, 2)} m</span><span style="left:${y(hi)}%" class="g-mid">${num(hi, 2)} m</span></span></span>`;
}
// Daylight: the sun's hours on the day's 24, and now where the day shown is today.
function gDay(rise, set, isToday) {
  const h = t => { const m = /^(\d+):(\d+)$/.exec(t || ''); return m ? +m[1] + m[2] / 60 : null; }, a = h(rise), b = h(set); if (a === null || b === null) return '';
  const X = t => t / 24 * 240, mid = (a + b) / 2, half = (b - a) / 2, Y = t => 44 - 34 * Math.cos((t - mid) / half * Math.PI / 2);
  const pts = Array.from({ length: 25 }, (_, i) => a + (b - a) * i / 24).map(t => `${X(t).toFixed(1)},${Y(t).toFixed(1)}`).join(' ');
  const n = isToday ? h(new Date(now()).toLocaleTimeString('en-GB', { timeZone: 'Europe/London', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })) : null, up = n !== null && n > a && n < b;
  return `<svg class="g g-day" viewBox="0 0 240 56" aria-hidden="true" focusable="false"><line x1="0" x2="240" y1="44" y2="44" class="g-base"/><polygon points="${X(a)},44 ${pts} ${X(b)},44" class="g-fill"/><polyline points="${pts}" class="g-arc"/>${n === null ? '' : `<line x1="${X(n)}" x2="${X(n)}" y1="8" y2="44" class="g-now"/><circle cx="${X(n)}" cy="${up ? Y(n) : 44}" r="4.5" class="g-sun${up ? ' up' : ''}"/>`}</svg>`;
}
const WIND_DIRS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
const gWind = deg => !isNum(deg) ? '' : `<svg class="g g-wind" viewBox="0 0 56 56" aria-hidden="true" focusable="false"><circle cx="28" cy="28" r="25" class="g-ring"/><path d="M28 6v4M28 46v4M6 28h4M46 28h4" class="g-base"/><g transform="rotate(${Math.round(deg)} 28 28)"><path d="M28 12v29M21 34l7 8 7-8" class="g-arrow"/></g></svg>`;
function gRain(s, day) {
  const rows = dates().map(d => ({ d, x: (s.days || []).find(q => q.date === d) })), top = Math.max(20, ...rows.map(r => r.x && isNum(r.x.rain_48h_mm) ? r.x.rain_48h_mm : 0));
  return `<span class="g g-rain" aria-hidden="true">${rows.map(r => { const v = r.x && isNum(r.x.rain_48h_mm) && !(r.x.rain_missing_share > 0) ? r.x.rain_48h_mm : null;
    return `<span class="${r.d === day ? 'on' : ''}${v === null ? ' none' : ''}"><i style="height:${v === null ? 0 : Math.max(2, v / top * 40)}px"></i><b>${wlShort(r.d)}</b></span>`; }).join('')}</span>`;
}
// The day's conditions, each with its own graphic where the figure has one, marked as a reading or a forecast.
function pnConds(s, day, keep = () => true) {
  const a = P.answer(s, day, DATA, now()), w = skyOf(s, day), isToday = day === today(), list = a.conditions.filter(keep);
  const one = c => { const tag = pnTag(c); let g = '', more = '';
    if (c.k === 'Water') { const e = estOf(s); if (e && isToday && !/^Measured/.test(c.note || '')) g = gTemp(e.temp_c, e.within_c, [e.low_c, e.high_c]);
      const got = details.get(s.id); more = P.waterDates(got && got.detail && got.detail.water_dates, day, now(), /^Measured/.test(c.note || '') ? null : estOf(s)).map(esc).join('<br>'); }
    else if (/^(River|Lake) level$/.test(c.k) && c.v !== 'No current reading') g = gLevel(s.river_state || {});
    else if (c.k === 'Daylight' && w) g = gDay(w.sunrise, w.sunset, isToday);
    else if (c.k === 'Rain') g = gRain(s, day);
    else if (c.k === 'Air' && w) { g = gWind(w.wind_from); if (isNum(w.wind_from)) more = `Wind from the ${WIND_DIRS[Math.round(w.wind_from / 45) % 8]}${isNum(w.gust_kmh) ? `, gusts to ${P.mph(w.gust_kmh)} mph` : ''}`; }
    return `<div class="wl-cond k-${c.k.toLowerCase().replace(/[^a-z]+/g, '-')}${tag === 'Reading' ? ' pn-read' : ''}"><dt>${esc(c.k)}${tag ? `<span class="pn-tag">${esc(tag)}</span>` : ''}</dt>${conditionValue(c, s)}${more ? `<dd class="wl-x"><span>${more}</span></dd>` : ''}${g ? `<dd class="wl-g">${g}</dd>` : ''}</div>`; };
  const got = isToday && keep({ k: 'Water' }) && (details.get(s.id) || {}).detail, cam = got ? pnWebcam(got.webcam) : '', n = list.length + (cam ? 1 : 0);
  return n ? `<dl class="wl-conds n${n}">${cam}${list.map(one).join('')}</dl>` : '';
}
// A link to a live webcam, first in the water on today's page (src/dipcast/webcams.py, DIPCAST_WEBCAMS). Its words are
// the build's. A link only: nothing here asks the camera's site for anything.
function pnWebcam(w) {
  if (!w || !/^https:\/\//.test(w.page || '')) return '';
  return `<div class="wl-cond k-webcam"><dt>Live webcam</dt><dd>${esc(w.value)}<span>${esc(w.line)}</span></dd><dd class="wl-x"><a class="btn" href="${esc(w.page)}" target="_blank" rel="noopener noreferrer">${esc(w.button)}</a>`
    + `<span>Opens ${esc(w.site)} in a new tab. Run by others, not by SwimSignal. It cannot show pollution.</span></dd></div>`;
}
// What follows the figures in the water: the satellite lines as condsHtml draws them (DIPCAST_LAKE_SAT,
// DIPCAST_LAKE_SATVIEW), dated, never part of the water figure and never a toxin measurement; cold water; the shore.
function pnCondTail(s, day) {
  const a = P.answer(s, day, DATA, now());
  const out = (a.lakeSat ? `<p class="shore sat"><b>Satellite reading.</b> ${esc(a.lakeSat)}</p>` : '')
    + (a.satview && !(s.lake_space && !a.satview.green) ? `<figure class="satview">${a.satview.img && !s.lake_space ? `<img data-src="${esc(a.satview.img)}" width="${a.satview.w}" height="${a.satview.h}" alt="${esc(a.satview.alt)}" loading="lazy" decoding="async">` : ''}`
      + (a.satview.green ? `<p class="sat-green"><b>${esc(a.satview.green)}</b> ${esc(a.satview.greenMeans)}${a.satview.latest ? ` ${esc(a.satview.latest)}` : ''}</p>` : '')
      + (s.lake_space ? '</figure>' : `<figcaption>${esc(a.satview.caption)}</figcaption>`
      + `<details class="satview-how"><summary>How we know</summary><p>${esc(a.satview.how)}</p></details></figure>`) : '')
    + (a.cold ? `<p class="meta"><b>Cold water.</b> ${esc(a.cold)} <a href="${esc(P.COLD_URL)}">RNLI: cold water shock</a></p>` : '')
    + (a.shore ? `<p class="meta"><b>Lake shore.</b> ${esc(a.shore)}</p>` : '') + floodNotSaid(s);
  return out ? `<div class="wl-condtail">${out}</div>` : '';
}
// The ten-second check (29 December 2026): the figures a swimmer looks for, under the level and above everything else.
// Each is the page's own figure (model.js, answer; the day's weather), with its kind or the time it was read. A figure
// that is missing says so; a water with no gauge has no third box.
function pnGlance(s, day, a) {
  if (s.unlisted) return '';
  const w = skyOf(s, day), isToday = day === today(), wt = a.conditions.find(c => c.k === 'Water'), rs = s.river_state || null;
  const box = (k, v, note) => `<div><dt>${esc(k)}</dt><dd>${v}${note ? `<small>${note}</small>` : ''}</dd></div>`;
  const none = v => `<span class="no">${v}</span>`;
  // The water is estimated or measured for today only, so a later day says that, not that a figure is missing.
  const water = !wt ? box('Water', none(!isToday && (estOf(s) || s.water_temp) ? 'Today only' : 'No figure'), '') : box('Water', esc(String(wt.v).replace(/, estimated for .*$/, '').replace(' °C', '\u00a0°C')),
    (/^Measured/.test(wt.note || '') ? 'Measured' : 'Estimate') + (a.cold ? ' · <a href="#inwater" data-do="jump" data-to="inwater">cold</a>' : ''));
  const wind = w && isNum(w.wind_kmh) ? box('Wind, up to', `${P.mph(w.wind_kmh)} mph`, isNum(w.gust_kmh) ? `Gusts ${P.mph(w.gust_kmh)}` : 'Forecast') : box('Wind', none('No figure'), '');
  let level = '';
  const g = a.conditions.find(c => c.k === 'River level' || c.k === 'Lake level');
  if (g) {
    const t = rs ? Date.parse(rs.observed_at) : NaN, read = g.v !== 'No current reading' && Number.isFinite(t) && isNum(rs.level_m);
    const [word, moving] = String(g.v).replace(/^Usual level/, 'Usual').split(', ');
    level = box(g.k, g.v === 'No current reading' ? none('No reading') : esc(word),
      read ? `${moving ? `${esc(capFirst(moving))} · ` : 'Read '}${esc(new Date(t).toLocaleTimeString('en-GB', { timeZone: 'Europe/London', hour: '2-digit', minute: '2-digit' }))}` : '');
  } else {
    // A later day: the same column's river figure as the five days below (fivedays.js), so the two cannot differ.
    const m = window.FiveDays && window.FiveDays.model(s, DATA, now(), P), col = m && m.hasRiver && m.cols.find(c => c.date === day), r = col && col.river;
    if (r) level = box(s.kind === 'lake' ? 'Lake level' : 'River level', r.kind === 'none' ? none(esc(capFirst(r.said))) : esc(capFirst(r.said)), r.kind === 'none' ? '' : 'Forecast');
  }
  return `<dl class="pn-glance">${water}${wind}${level}</dl>`;
}
// The answer in two parts, so the five days can stand between them on a phone: the level and its date, then the reason
// and what to do.
// One layout for every level (1 January 2027): a line naming what the level comes from, then the level alone, at one
// size on every page. Only the words and the colour change. A level set by a rating or a sample is never called a
// forecast. Places with no level use the same two lines.
const CAT_SEWAGE = 'Sewage pollution forecast';
const CAT_BY = { record: 'Environment Agency rating: poor', sample: 'From a recent water sample', algae: 'From the last algae check', water: 'E. coli estimate' };
const NOT_BY = { record: 'Set by past samples, not a test of today\u2019s water.', sample: 'One earlier sample, not a test of today\u2019s water.', algae: 'From an earlier check, not a test of today\u2019s water.' };
function pnHead(s, a) {
  const two = (cat, word) => `<span class="lv-cat">${esc(cat)}</span> <span class="lv-word">${esc(word)}</span>`;
  if (rank(a.level) >= 0) {
    if (CAT_BY[a.by]) return two(CAT_BY[a.by], `${capFirst(a.level)} risk`);
    if (a.by === 'spill' || rank(a.level) === 0) return two(CAT_SEWAGE, `${capFirst(a.level)} risk`);
    // A place with no daily forecast: the model's own words give the source.
    return headHtml(a.head);
  }
  return two(CAT_SEWAGE, a.head);
}
// Beside the five days, where the day is picked: a warning at the top of the page is off a phone's screen by then.
function pnStill(s) {
  const o = P.official(s), d = Array.isArray(s.danger_note) && s.danger_note.length;
  if (!o && !d) return '';
  const said = `<b>${esc(o ? o.title : 'Danger in the water')}.</b>`;
  return `<p class="pn-still">${said} Picking another day does not change this. <a href="#official-h" data-do="jump" data-to="official-h">Read the warning</a></p>`;
}
function pnLevel(s, day) {
  const a = P.answer(s, day, DATA, now());
  return `<section class="answer w-level${WL_RANK[a.level] ? '' : ' words'}" aria-labelledby="answer-h">
    <p class="pn-when" id="when">${NOT_BY[a.by] ? `<b>${esc(a.dateLabel)}</b>` : `<b>Forecast for ${esc(a.dateLabel.replace(/^Today/, 'today'))}</b><span class="sep"> · </span>${esc(P.issuedWords(DATA, now()).text)}`}${a.everyDay && !s.error && WL_RANK[a.level] ? ' · The level here is the same every day.' : ''}</p>
    ${a.lead ? `<p class="lead">${esc(a.lead)}</p>` : ''}
    <h2 class="level ${a.cls}" id="answer-h">${pnHead(s, a)}</h2>
    ${s.error ? '' : `<p class="pn-limit">${NOT_BY[a.by] || (rank(a.level) < 0 ? 'Not a water test.' : 'A forecast, not a water test.')}${a.level === 'low' ? ' Low does not mean no risk: other pollution and hazards can still be there.' : ''}</p>`}${pnGlance(s, day, a)}</section>`;
}
function pnAnswer(s, day) {
  const a = P.answer(s, day, DATA, now()), steps = P.nextSteps(s, day, DATA.spots, miles), raised = rank(a.level) >= 1 || !!P.official(s);
  const act = String(a.act || ''), cut = act.search(/[.:]\s/), first = cut < 0 ? act : act.slice(0, cut + 1), rest = cut < 0 ? '' : act.slice(cut + 2);
  const btn = (st, primary) => st.kind === 'nearby' ? `<a class="btn${primary ? ' primary' : ''}" href="#nearby" data-do="jump" data-to="nearby">${esc(st.label)}</a>`
    : st.kind === 'day' ? `<a class="btn${primary ? ' primary' : ''}" href="${link({ id: s.id, day: st.date })}" data-day="${st.date}">${esc(st.label)}</a>`
    : st.nearest ? `<p class="act-none">${esc(st.label)}. Nearest at lower risk: <a href="${link({ id: st.nearest.id, day })}">${esc(st.nearest.name)}</a>, ${esc(st.nearest.said)}.</p>`
    : `<p class="act-none">${esc(st.label)}.</p>`;
  // The reason as a whole sentence: "Recent sewage spills." alone under the level read as a heading that had lost its page.
  const why = a.why.length ? nxWhy(s, day).replace(/^Recent sewage spills\./, 'Sewage has spilled upstream recently.') : '';
  // Folded: only the other reasons and when it clears. What the review of 20 December 2026 found material stays in
  // view: the lead (live status not known, in pnLevel), "modelled, not from live readings", the whole action at every
  // level, that official advice is separate, and the notes (other risks, Wales, trials).
  const more = [...a.why.slice(1), a.clears].filter(Boolean);
  // The fold is named for what is in it.
  const moreLabel = !a.clears ? 'Other reasons for this level' : more.length > 1 ? 'Other reasons, and the spill water' : 'About the spill water';
  const unchecked = a.unchecked ? `<p class="unchecked">${esc(a.unchecked.text)} ${a.unchecked.link ? `<a href="${esc(a.unchecked.link)}">${esc(a.unchecked.words)}</a>.` : ''}</p>` : '';
  return `<div class="answer w-say">
    ${a.modelled ? `<p class="why">${esc(a.modelled)}</p>` : ''}
    ${why ? `<p class="why">${esc(why)}</p>` : ''}
    ${flowHtml(s)}
    ${a.apart ? `<p class="apart">${esc(a.apart)}</p>` : ''}
    ${raised ? `<div class="act"><p class="act-line"><b>${esc(first)}</b>${rest ? ' ' + esc(rest) : ''}</p>${steps.length ? `<div class="act-go">${steps.map((st, i) => btn(st, i === 0)).join('')}</div>` : ''}</div>`
      : a.act ? `<p class="act-plain">${esc(a.act)}</p>` : ''}
    ${unchecked}
    ${a.notes.map(t => `<p class="scope">${esc(t)}</p>`).join('')}
    ${more.length ? `<details class="pn-more"><summary>${moreLabel}</summary>${more.map(t => `<p>${esc(t)}</p>`).join('')}</details>` : ''}
    <p class="meta pn-not">Check the signs at the water. <a href="about.html#levels">What the levels mean</a></p>
    ${s.unlisted ? '' : keepLine(shownList(LISTS).spots.includes(s.id))}
    ${s.unlisted ? '' : `<nav class="pn-layers" aria-label="Further down this page"><a href="#hourly" data-do="jump" data-to="hourly">Hour by hour</a>${reviewsPart(s, day) ? '<a href="#swimmers" data-do="jump" data-to="swimmers">Reviews</a>' : ''}<a href="#pn-detail" data-do="jump" data-to="pn-detail">The detail</a></nav>`}</div>`;
}
// The five days across the waterline. Each column is a day and changes the page to it (data-day, setDay); the day shown
// is lit from the surface down and marked by a white buoy, which is no level's colour. The figures are fivedays.js's.
function pnDays(s, day) {
  const F = window.FiveDays, m = F && F.model(s, DATA, now(), P), none = !m;
  // No forecast here (s.error), or a point picked on the map, which has no rain or weather of its own (fivedays.js).
  const cols = m ? m.cols : dates().map(d => ({ date: d, name: P.headDay(d) === 'today' ? 'Today' : P.tabName(d), dom: new Date(d + 'T12:00:00').getDate(), air: F ? F.airOf(s, d) : { said: 'no figure', wind: null }, rain: null, water: null, river: null, level: null, cls: '', short: '', said: `${capFirst(P.longDate(d))}: no forecast` }));
  if (!cols.length || (none && !F)) return { html: '', read: '' };
  const bare = !!s.unlisted, river = !!m && m.hasRiver && !bare, water = !none && !bare, at = Math.max(0, cols.findIndex(c => c.date === day)), top = Math.max(20, ...cols.map(c => (c.rain && c.rain.v) || 0));
  // A row that would be "no figure" for every day after today is left out: today's figure is in the boxes above.
  const later = cols.filter(c => c.date !== today()), wet = water && later.some(c => c.water.v !== null), flows = river && later.some(c => c.river && c.river.kind !== 'none');
  // What set each day's level, so that a level from a rating is not labelled as a forecast.
  const bys = none || bare ? [] : cols.map(c => P.answer(s, c.date, DATA, now()).by), rated = bys.length > 0 && bys.every(b => b === 'record');
  const col = c => `<a class="w-col" href="${link({ id: s.id, day: c.date })}" data-day="${c.date}"${c.date === day ? ' aria-current="date"' : ''} aria-label="${esc((none ? `${c.said}. ${c.air.why || ''}` : bare ? c.said : F.readOf(c, m)).replace(/^\S+ \d+ \S+(?=[.:])/, daySaid(c.date)))}">${bare ? '' : `<span class="w-air"><span class="w-tmp${c.air.said === 'no figure' ? ' no' : ''}">${esc(c.air.said)}</span>${c.air.wind !== null ? `<small>${esc(c.air.wind)} mph</small>` : ''}</span>`}
      ${water ? `<span class="w-rain${c.rain.v === null ? ' no' : ''}"><small>${esc(c.rain.said)}</small><i style="--r:${c.rain.v === null ? 0 : (c.rain.v / top).toFixed(2)}"></i></span>` : ''}
      <span class="w-date">${esc(c.name)} <b>${esc(c.dom)}</b></span>
      ${none ? '<span class="w-depth none"></span>' : `<span class="w-depth wl-lv ${c.cls || 'none'} r${WL_RANK[c.level] || 0}"><i><b>${esc(c.short || (m.daily ? 'No forecast' : 'No daily level'))}</b></i></span>`}
      ${wet ? `<span class="w-wt${c.water.v === null ? ' no' : ''}">${c.water.v === null ? 'no figure' : esc(c.water.said)}</span>` : ''}${flows ? `<span class="w-rv${c.river && c.river.kind !== 'none' ? '' : ' no'}">${esc(c.river ? capFirst(c.river.said) : 'no figure')}</span>` : ''}</a>`;
  const html = `<section class="fivedays w-days${flows ? ' has-river' : ''}${wet || !water ? '' : ' no-wt'}${none ? ' no-cast' : ''}${bare ? ' bare' : ''}${isAdvised(s) ? ' is-apart' : ''}" id="fivedays" aria-labelledby="fivedays-h" style="--n:${cols.length};--at:${at}"><h2 id="fivedays-h" class="sr">The next five days</h2>${pnStill(s)}${rated ? '<p class="pn-rated">These days show the Environment Agency\u2019s rating, not a daily forecast.</p>' : ''}
    <div class="w-rows" aria-hidden="true">${bare ? '' : '<span>Air, wind</span>'}${water ? '<span>Rain, 2 days to midday</span>' : ''}<span></span><span>${bys.some(b => CAT_BY[b]) ? 'Pollution risk' : 'Sewage pollution risk, predicted'}</span>${wet ? '<span>Water, <i>estimate</i><s>est.</s></span>' : ''}${flows ? '<span>River level</span>' : ''}</div>
    <div class="w-cols"><span class="w-shaft" aria-hidden="true"></span>${cols.map(col).join('')}${none ? '<p class="w-nocast"><b>No pollution forecast here</b><span>The weather above is forecast. The water is not.</span></p>' : ''}</div></section>`;
  if (!m || bare) return { html, read: '' };
  // The section's own parts (fivedays.js): the day's figures as sentences, one to a row, what each row is, and how current each input is.
  const whole = F.html(m, day), cutOut = re => (re.exec(whole) || [''])[0];
  const read = `<dl class="w-facts">${F.factsOf(m.cols[at]).map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>`, adv = cutOut(/<p class="fd-adv"[\s\S]*?<\/p>/), footN = cutOut(/<p class="meta" id="fd-foot">[\s\S]*?<\/p>/), fresh = cutOut(/<details class="fd-fresh">[\s\S]*?<\/details>/);
  return { html, read: `${adv}<details class="wl-fold"><summary>The day's figures in words, and how current</summary>${read}${footN}${fresh}</details>` };
}
// What was measured here: the last count from a laboratory, with its date, on a label of its own. Never beside the
// forecast's level as if it were the same thing, and where none is held it says so.
// Samples this site publishes on a page of their own (local_samples, build_site.attach_local_samples): a local group's at
// the place, or a water company's from a point along the river. How many, whose and to when; the counts are on the page.
function localSaid(s) {
  const got = details.get(s.id), l = got && got.detail && got.detail.local_samples;
  if (!l || !l.samples || !l.last || !/^[a-z0-9-]+\.html(#[a-z0-9-]+)?$/.test(l.href || '')) return '';
  const along = Number.isFinite(l.along_m) && /^(up|down)stream$/.test(l.direction || '') ? `about ${l.along_m < 1000 ? `${num(Math.max(10, Math.round(l.along_m / 10) * 10))} m` : `${num(l.along_m / 1000, 1)} km`} ${l.direction}` : '';
  return `<p class="w-count none"><b>${num(l.samples)} past samples${along ? ' nearby' : ' here'}</b></p>
    <p>Taken by ${esc(l.by)} ${along ? `${along}, on ${esc(l.place)}` : `at ${esc(l.place)}`}, ${esc(gsDay(l.first))} to ${esc(gsDay(l.last))}. They are past readings, not today's water, and they do not change the forecast. <a href="${esc(l.href)}">See every count</a></p>`;
}
// Where the latest test held is a river group's, "The last water test" gives it, so History does not say it again: its
// table opens from there.
const samplesOnTop = s => { const ls = s.lab_sample, g = groupsSaid(s); return !(ls && ls.taken_at && !P.isNil(ls.ecoli)) && !!g && !/^Reading/.test(g); };
function pnMeasured(s) {
  const ls = s.lab_sample, t = s.ecoli_typical, c = s.classification, days = ls && ls.taken_at ? Math.floor((now() - Date.parse(ls.taken_at)) / 864e5) : null;
  const rate = c && c.class ? `<p class="w-rate"><b>Rated ${esc(String(c.class).toLowerCase())}</b>${c.year ? ` for ${esc(c.year)}` : ''} by the Environment Agency, from its samples over up to four seasons.</p>` : '';
  const go = samplesOnTop(s) ? '<a href="#groupsamples" data-do="jump" data-to="groupsamples">Every sample held here</a>' : '<a href="#record" data-do="jump" data-to="record">The record here</a>';
  let body;
  if (ls && ls.taken_at && !P.isNil(ls.ecoli)) body = `<p class="w-stamp">Taken ${esc(P.longDate(String(ls.taken_at).slice(0, 10)))}${days !== null && days >= 0 ? `, ${days === 0 ? 'today' : days === 1 ? 'yesterday' : `${num(days)} days ago`}` : ''}</p>
      <p class="w-count"><b>${esc(ls.qualifier || '')}${num(ls.ecoli)}</b> E.&nbsp;coli per 100 ml</p>
      <p>A laboratory count of one sample. It is a past reading, not today's water: after rain a count can change within hours.${t ? ` ${num(t.over_line)} of ${num(t.samples)} samples here from ${esc(t.first_year)} to ${esc(t.last_year)} were over 900.` : ''}</p>${rate}`;
  else { const g = groupsSaid(s), read = g && !/^Reading/.test(g);
    body = read ? `<div class="w-group">${g}</div>${rate}` : localSaid(s) ? localSaid(s) + rate : `<p class="w-count none"><b>No water test held here</b></p><p>${s.sepa ? "SEPA's own lab samples are on its page. SwimSignal does not hold them." : 'SwimSignal holds no laboratory sample for this place.'} ${s.error ? 'So there is neither a forecast nor a measurement to go on here.' : 'The level above is a prediction, and no count here can confirm it.'}</p>${rate}`; }
  return `<section class="w-label" aria-labelledby="meas-h"><h2 id="meas-h"><span class="w-kind">Measured</span>The last water test</h2>${body}<p class="meta">${go}</p></section>`;
}
// One row of a place's page that opens in place (1 January 2027): what is wanted before a swim stays open, the rest is
// one tap down. Nothing is taken off the page. `foldOpen` keeps a row open when the page is drawn again.
const foldOpen = new Set();
document.addEventListener('toggle', e => { const d = e.target; if (!d.matches || !d.matches('details.pn-fold')) return;
  if (d.open) { foldOpen.add(d.dataset.fold); window.dispatchEvent(new Event('resize')); } else foldOpen.delete(d.dataset.fold); }, true);
function pnFold(key, title, said, body, cls = '') {
  return body ? `<details class="pn-fold" data-fold="${key}"${foldOpen.has(key) ? ' open' : ''}><summary><h3>${title}</h3><span>${said}</span></summary><div class="pn-fb${cls ? ` ${cls}` : ''}">${body}</div></details>` : '';
}
function pnPlaceHtml(s) {
  const day = placeDay(s), hero = photoOf(s.id), isKept = shownList(LISTS).spots.includes(s.id), o = P.official(s), pt = !!s.unlisted, d = pnDays(s, day);
  const missed = route.day && route.day !== day ? `<p class="notice" role="note"><b>This link was for ${esc(P.longDate(route.day))}.</b> That day is no longer in the forecast, so this shows today.</p>` : '';
  const tools = `<div class="tools"><a class="tool" href="${pt ? link({ view: 'map', day }) : planBack ? esc(planReturn()) : link({ day })}">${IC.back}<span>${pt ? 'Map' : planBack ? 'Your plan' : 'All places'}</span></a><span class="tools-r">${pt ? '' : `<button type="button" class="tool" data-do="keep" aria-pressed="${isKept}">${IC.save}<span>${isKept ? 'Saved' : 'Save'}</span></button>`}</span></div>`;
  const log = pt ? '' : logHtml(s);
  const actions = `<div class="pn-actions">
      ${pt ? `<button type="button" class="pn-act" data-do="share">${IC.share}<span>Share</span></button>` : `<button type="button" class="pn-act" data-do="jump" data-to="pn-share">${IC.share}<span>Share</span></button>`}
      ${log ? `<a class="pn-act" href="#yourswims" data-do="jump" data-to="yourswims">${NX_IC.book}<span>Log a swim</span></a>` : ''}
      ${canPlanHere(s) ? `<a class="pn-act" href="${esc(planHereLink(s, day))}" data-plan-new>${IC.plan}<span>Plan</span></a>` : ''}</div>`;
  // Alerts stay under the answer (mountClear: moderate risk or higher), not in the action row, so the row's buttons are
  // the same at every level (Ethan, 20 December 2026).
  const alerts = pt ? '' : '<div class="clear-line" id="clear-line"></div><p class="meta clear-msg" id="clear-msg" role="status"></p><div class="clear-line suit-line" id="suit-line"></div><p class="meta clear-msg" id="suit-msg" role="status"></p>';
  const share = pt ? '' : nxSheet('pn-share', 'Share this forecast', `<p class="meta">${esc(s.name)}, ${esc(dayWord(day))}${route.hour ? ` at ${route.hour}:00` : ''}.</p><p class="pn-sharebtns">`
    + `<button type="button" class="btn" data-do="share-picture">As a picture</button><button type="button" class="btn" data-do="chat-text">${chatShares() ? 'As text' : 'Copy as text'}</button>`
    + `<button type="button" class="btn" data-do="share">Link</button>${typeof outingIcs === 'function' ? '<button type="button" class="btn" data-do="place-ics">Add to calendar</button>' : ''}</p>`
    + '<p class="meta chat-said" id="chat-said" role="status"></p>');
  const group = (title, parts) => { const body = parts.filter(Boolean).join(''); return body ? `<section class="pn-group"><h2 class="pn-gh">${esc(title)}</h2>${body}</section>` : ''; };
  // Reviews stand open after the conditions, with your own swims under them (22 December 2026): folded at the foot of the
  // page, they were 8.5 phone screens down and nobody had found them.
  const reviews = pt ? '' : reviewsPart(s, day);
  const inWater = c => /Water|level|cloudiness/i.test(c.k), under = pnConds(s, day, inWater), above = pnConds(s, day, c => !inWater(c));
  const chart = window.RiverChart && !pt ? window.RiverChart.slot(s, day === today(), now()) : '';
  // No photo of the place: one line saying so, and no picture. The drawn fells stood here until 31 December 2026, as
  // large as a photo: they read as a view of the place (Ethan, on Clifton Ings in York, which is flat). A point picked
  // on the map, or a list of photos that did not load, gets no line: nobody knows that there is no photo.
  const fig = hero ? `<img ${photoSrc(hero, PHOTO_SIZES['w-fig'])} width="${hero.w}" height="${hero.h}" alt="${esc(String(hero.caption || s.name).replace(/[.\s]+$/, ''))}." decoding="async" fetchpriority="high">` : '';
  const mark = s.error ? 'No forecast' : NOT_BY[P.answer(s, day, DATA, now()).by] ? 'Level' : 'Predicted';
  // The nearest things drawn, where there are two or more: a tile the list has a row for is then a sheet that row opens.
  const around = pt ? '' : aroundHtml(s), arTile = (html, k, said) => around.includes(`data-to="${k}"`) ? nxSheetOf(html, k) : foldSec(html, k, said);
  return `${nxBar()}<main id="main" class="place pn-place${hero ? ' has-photo' : ' has-illus'}${s.error ? ' no-cast' : ''}">
    <div class="w-stage${o || s.danger_note ? ' has-off' : ''}">
      ${hero ? `<figure class="w-fig">${fig}<button type="button" class="w-more" data-do="photo" aria-label="See the whole photo"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M12 4h4v4M16 4l-5 5M8 16H4v-4M4 16l5-5"/></svg></button><figcaption>${credit(hero)}</figcaption></figure>` : pt || !Object.keys(HERO).length ? '' : '<p class="w-fig w-nofig">No photo of this place yet.</p>'}
      <div class="w-bar">${tools}${actions}</div>
      <div class="w-head"><h1 id="title" tabindex="-1"${s.name.length > 22 ? ` class="long${s.name.length > 34 ? ' longer' : ''}"` : ''}>${esc(s.name)}</h1><p class="kind">${esc(kindLine(s))}</p><p class="meta" id="tool-said" role="status"></p></div>
      ${officialHtml(o, s.danger_note)}
      <div class="w-sum">${stale()}${missed}${pnLevel(s, day)}</div>
      ${pnAnswer(s, day)}
      ${d.html}
      ${reviews ? '<div class="td-line" id="today-line"></div>' : ''}
      ${reviews ? `<p class="w-rate" id="rate-line">${rateLine(s)}</p>` : ''}
    </div>
    <div class="w-bank w-plan" id="pn-plan"><h2 class="pn-layer" tabindex="-1">Plan your swim</h2>
      ${swimCompareHtml(s, day)}
      ${window.SinceYesterday ? window.SinceYesterday.slot(s, day === today()) : ''}
      ${alerts}
      <div class="pn-folds">
      ${above ? pnFold('hours', 'Weather hour by hour', 'Wind, rain, air, daylight and the last week\u2019s rain', `<section class="w-above" id="hourly" aria-labelledby="abv-h"><h2 id="abv-h" class="sr" tabindex="-1">Weather</h2>${pt ? above : `<div id="hours-slot" hidden></div><div id="hours-daily">${above}</div>${window.LakeWind ? window.LakeWind.slot(s) : ''}`}<div class="pn-col">${rainDaysTile(s)}</div></section>`) : ''}
      ${reviews ? pnFold('talk', 'Swimmers\u2019 notes and reviews', 'What others saw here', `<div class="pn-talk"><div class="td-slot" id="today-slot"></div>${reviews}</div>`) : ''}
      ${pnFold('there', pt ? 'This point' : 'Getting there and around', pt ? 'What is known here' : 'Map, getting in, parking, toilets, bus and food', [around, pt ? `<section class="theplace"><p class="sec-lede">Not one of the listed places: nobody has checked it by hand, and it has no rain forecast of its own and no E.&nbsp;coli estimate.${s.rain_km ? ` Rain is from the forecast for the area next to this point's, about ${esc(s.rain_km)} km away.` : ''}</p>${requestHtml(s)}</section>` : placeSec(s, placeFactsHtml(s)), nearbyHtml(s, day),
        ...(pt ? [] : [arTile(getThereHtml(s), 'getthere', getThereSaid(s)), amenitiesHtml(s) ? arTile(amenitiesHtml(s), 'toilets', amenitiesSaid(s)) : '', accessHtml(s) ? foldSec(accessHtml(s), 'access', accessSaid(s)) : '', afterHtml(s) ? arTile(afterHtml(s), 'after', afterSaid(s)) : ''])].filter(Boolean).join(''), 'pn-group')}
      ${pnFold('mine', 'Your swims', 'Watch a day, save or log a swim', `${window.PVReturn && !pt ? window.PVReturn.placeSlot(s, day, route.hour) : ''}${log ? `<div class="pn-group pn-mine">${log}</div>` : ''}`)}
      </div></div>
    ${wlWave('w-edge')}
    <div class="w-deep" id="pn-detail"><div class="w-in"><h2 class="pn-layer" tabindex="-1">The detail</h2>
      ${pnCondTail(s, day)}
      <div class="pn-folds">
      ${under || chart ? pnFold('water', s.kind === 'lake' ? 'Water and lake level' : 'Water and river level', 'Temperature and gauge readings', `<section class="w-inwater" id="inwater" aria-labelledby="inw-h"><h2 id="inw-h" class="sr" tabindex="-1">In the water</h2><div class="w-two">${under ? `<div>${under}</div>` : ''}${chart ? `<div class="pn-col">${chart}</div>` : ''}</div></section>`) : ''}
      ${pnFold('words', 'Lab test and the day in words', 'What was measured, and what is predicted', `<div class="w-pair"><section class="w-pred" aria-labelledby="pred-h"><h2 id="pred-h"><span class="w-kind">${mark}</span>${esc(capFirst(P.longDate(day)))}</h2>${d.read || (s.error ? `<p>${esc(s.error)}</p>` : '')}
          ${s.error ? '' : `<p class="w-how">${esc([P.setFrom(s, day), 'Not a safety check.'].filter(Boolean).join(' '))}</p>`}</section>
        ${pt ? '' : pnMeasured(s)}</div>`)}
      </div>
      ${share}
      ${isLake(s) ? `<div class="w-why w-algae">${group('Algae', [foldSec(algaeHtml(s), 'algae', algaeSaid(s))])}</div>` : ''}
      <div class="w-why">${group(s.error ? 'Why there is no forecast' : 'Why this level', [foldSec(behindHtml(s, day), 'behind', behindSaid(s, day)), foldSec(upstreamHtml(s, day), 'upstream', upstreamSaid(s, day)), plumeWanted(s) ? '<div id="plume-slot"></div>' : ''])}</div>
      <div class="w-gr2">${pt ? group('How it was tested', [testedHtml(s, day)]) : group('History', [seasonTile(s), reliabilityFold(s), foldSec(recordHtml(s, testedHtml(s, day)), 'record', recordSaid(s)), samplesOnTop(s) ? nxSheetOf(groupsHtml(s), 'groupsamples') : foldSec(groupsHtml(s), 'groupsamples', groupsSaid(s))])}</div>
      ${pt ? '' : `<div class="pn-explore w-why" id="pn-explore">${group('Explore', [
        pnFold('compare', 'How today compares', 'Rain, level and temperature against past years', `${window.HowToday ? window.HowToday.slot((details.get(s.id) || {}).detail, now()) : ''}`),
        window.LakeSpace && window.LakeSpace.slot(s) ? pnFold('space', 'From space', 'A year of satellite pictures', window.LakeSpace.slot(s)) : '',
        foldSec(riverHtml(s, day), 'riverdays', riverSaid(s)), outdoorsHtml(s) ? foldSec(outdoorsHtml(s), 'outdoors', outdoorsSaid(s)) : '', wildlifeTile(s), labHas(s) ? foldSec(labHtml(s), 'lab', labSaid(s)) : ''])}</div>`}</div></div>
    ${wlWave('w-foot')}
    ${foot()}
  </main>${nxTabbar()}`;
}
// What each figure was tested on (docs/RESEARCH-ON-THE-SITE-2026-11.md, item 2): for each figure this page shows for
// this place and day (model.js, figuresShown), the research catalogue's row (data/research/figures.json, written by the
// build from the catalogue): its basis in the catalogue's fixed words, what it was tested on, the result in one line,
// what is not known, and its links. Follows the day picked, as the figures do. No file, or no figure: no section.
// Folded under its heading (1 December 2026): open, it made a place's page as long as the one the redesign replaced.
// It stays as the visitor left it when the page is drawn again, and an address ending #tested opens it.
let testedOpen = false;
function testedHtml(s, day) {
  const rows = P.testedRows(FIGS, s, P.figuresShown(s, day, now()));
  if (!rows.length) return '';
  if (/^#tested/.test(location.hash)) { testedOpen = true; secOpen.add('record'); }
  return `<section class="tested" id="tested" aria-labelledby="tested-h"><details class="fold" id="tested-fold"${testedOpen ? ' open' : ''}><summary><h3 id="tested-h">What each figure was tested on</h3></summary>
    <p class="sec-lede">For the figures above, ${esc(dayWord(day))}. Readings, such as the overflows' monitors and the Environment Agency's samples, are measurements and say where they are from.</p>
    <dl class="tested-rows">${rows.map(f => `<div class="tr" id="tested-${esc(f.id)}"><dt>${esc(f.label)}<span class="tr-basis">${esc(f.said)}</span></dt>
      ${f.tested_on ? `<dd>Tested on: ${esc(f.tested_on)}</dd>` : ''}<dd>${esc(f.result)}</dd><dd class="tr-gap">Not known: ${esc(f.not_known)}</dd>
      ${(f.links || []).length ? `<dd class="tr-links">${f.links.map(x => `<a href="${esc(x.href)}">${esc(x.label)}</a>`).join(' · ')}</dd>` : ''}</div>`).join('')}</dl>
    <p class="meta"><a href="methods.html#tested">Every figure, on the method page</a> · <a href="research.html">Research and data</a></p></details></section>`;
}
// The record here: what the level rests on (evidence.js: each item's age and source, and the gaps), on how many days of each month a spill
// was reported upstream (seasonal.js), lab results an organisation sent (measured.js), and everything dated the site
// holds about the water here (timeline.js, read when its fold is opened). Sources and history, not a forecast, and
// none of it changes with the day picked. Each is the live site's own script giving its part as markup, from the
// place's own file. What is drawn is kept and put back when the page is drawn again, so a
// fold opened stays open. For a listed place; a point tapped on the map has no record.
let rec = null;   // { key, el }
// What each figure was tested on and the Research Lab's exhibits for this place (`more`) close its sheet (8 December
// 2026); the Lab's findings have had a row of their own since 22 December 2026.
const recordHtml = (s, more = '') => s.unlisted || (typeof evidenceTile !== 'function' && !more && !details.get(s.id)) ? ''
  : `<section class="record" id="record" aria-labelledby="record-h"><h2 id="record-h">The record here</h2>
    <p class="sec-lede">What the level rests on, and what has happened here before. Sources and history, not a forecast: it does not change with the day picked.</p>${typeof evidenceTile === 'function' ? '<div id="record-slot"></div>' : ''}${more}</section>`;
// How the forecast made the day before has done at this spot (reliability.js, data/spot_record.json).
const reliabilityFold = s => typeof reliabilityHtml !== 'function' ? '' : foldSec(reliabilityHtml(s), 'reliability', reliabilitySaid(s));
function mountRecord(s) {
  const slot = document.getElementById('record-slot') || document.getElementById('record-body'); if (!slot) return;
  const got = details.get(s.id), key = `${s.id}|${got ? 1 : 0}`;
  if (rec && rec.key === key) { if (slot !== rec.el) slot.replaceWith(rec.el); return; }
  const open = rec && rec.el.isConnected ? [...rec.el.querySelectorAll('details[open]')].map(d => d.id || d.className) : [];
  const el = document.createElement('div'); el.id = 'record-body';
  // The place as its own file fills it out: the overflows that count most, its samples and its monthly history.
  const full = got ? { ...s, ...(got.detail || {}) } : null, at = now();
  const parts = !full ? ['<p class="meta">Reading the record…</p>'] : [evidenceTile(full, at, DATA.generated_at),
    typeof measuredTile === 'function' ? measuredTile(full, at) : '',
    typeof seasonalTile === 'function' ? seasonalTile(full) : '', typeof timelineTile === 'function' ? timelineTile(full) : ''];
  el.innerHTML = parts.join('') || '<p class="meta">Nothing is recorded for this place yet.</p>';
  el.querySelectorAll('details').forEach(d => { if (open.includes(d.id || d.className)) d.open = true; });
  slot.replaceWith(el); rec = { key, el };
  unfold(el.closest('section.sec[data-sec]'));
}

// Your swims: the swim journal (journal.js), a swimmer's own record, kept on this device and sent nowhere. On a
// place's page it is one button, "Log a swim", whose form opens under it and keeps what the forecast showed. The
// live script binds the button and draws the form; it looks for them by the live page's names (#swam, .actions,
// #swam-msg). Kept and put back when the page is drawn again, as the reviews are, so a form half written stays.
let jlog = null;   // { id, el }
const logHtml = s => typeof journalLogBind !== 'function' || !reviewable(s) ? ''
  : `<section class="yourswims" id="yourswims" aria-labelledby="yourswims-h"><h2 id="yourswims-h">Your swims</h2>
    <p class="sec-said" id="swims-said">${swimsSaid(s)}</p><div id="log-slot"></div></section>`;
function mountLog(s) {
  const slot = document.getElementById('log-slot'); if (!slot) return;
  if (jlog && jlog.id === s.id) { slot.replaceWith(jlog.el); return; }
  const el = document.createElement('div'); el.id = 'log-body';
  el.innerHTML = `<div class="actions"><button type="button" class="btn" id="swam" aria-expanded="false">Log a swim</button></div><p class="meta" id="swam-msg" role="status" aria-live="polite"></p>`;
  slot.replaceWith(el); jlog = { id: s.id, el };
  journalLogBind(s, DATA.generated_at);
  el.querySelector('#swam').addEventListener('click', () => countAction('logswim'));
  // A swim kept (journal.js says so with a bare event): counted only while the switch is on (COUNT_KEPT_SWIMS).
  el.querySelector('#swam').addEventListener('jn-kept', () => { if (COUNT_KEPT_SWIMS) countAction('keptswim'); });
  // A swim kept: the journal says so under the button, and the count above it is drawn again.
  new MutationObserver(() => { const f = document.getElementById('swims-said'); if (f) f.innerHTML = swimsSaid(s); })
    .observe(el.querySelector('#swam-msg'), { childList: true });
}
// On Saved: the journal itself and the passport made from it (passport.js), each drawn and redrawn by its own
// script. One element holds both and is put back when the page is drawn again.
let jsaved = null;
const journalHtml = () => typeof journalCard !== 'function' ? '' : '<div id="journal-slot"></div>';
function mountJournal() {
  const slot = document.getElementById('journal-slot'); if (!slot) return;
  if (jsaved) { slot.replaceWith(jsaved); return; }
  const el = document.createElement('div'); el.id = 'journal-body';
  if (typeof JN_FACE !== 'undefined') JN_FACE = true; if (typeof PP_FACE !== 'undefined') PP_FACE = true;   // each section's figure first
  el.innerHTML = journalCard() + (typeof passportSection === 'function' ? passportSection(DATA.spots) : '');
  slot.replaceWith(el); jsaved = el;
  journalBindSection(); if (typeof passportBind === 'function') passportBind();
}

// What our research found here (22 December 2026, docs/DESIGN.md "Research where it helps"): the Research Lab's pages that
// hold this place's own record, as plain questions answered for it, each opened on it. The keys are the place's own
// file's (build_site.attach_lab_links). One finding sits with its subject instead, in Upstream (labUpstream). An answer
// describes the model, or past days: never today's water, and never how much an overflow adds to pollution. The E. coli
// estimate's test is never told as a test of the sewage spill forecast.
const labOf = s => { const got = details.get(s.id); return (got && got.detail && got.detail.lab) || {}; };
const COUNT_WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'];
const inWords = n => COUNT_WORDS[n] || num(n);
const labPath = s => `lab/pollution/#spot=${encodeURIComponent(s.id)}`;
// How the forecast's weighting is spread here (`lg`: overflows counted, the largest one's share, how few make up half).
function labWeights(s) {
  const l = labOf(s); if (!l.lg || l.op === false || !((s.upstream_summary || {}).overflows > 0)) return '';
  const [n, , half] = l.lg;
  return n === 1 ? 'One upstream overflow carries all of our model\'s weighting here.'
    : half ? `${capFirst(inWords(half))} of the ${num(n)} overflows upstream that the model counts ${half === 1 ? 'carries' : 'carry'} at least half of the weight in this forecast.` : '';
}
// On Upstream's tile, over the tile's own button so the link can be pressed.
const labUpstream = s => { const w = labWeights(s); return !w ? '' : `<span class="found"><b>How this forecast works</b><span>${esc(w)} ${labOf(s).lg[0] === 1 ? 'Its' : 'Their'} actual effect on the water here is not known.</span><a href="${esc(labPath(s))}">Explore the river network</a></span>`; };
function labQuestions(s) {
  const l = labOf(s), enc = encodeURIComponent, out = [], w = labWeights(s);
  const add = (key, q, html, limit, href, link) => out.push({ key, q, html, limit, href, link });
  if (l.samples && l.samples.length >= 4 && l.samples[1] > 0) { const [n, over, hit, miss, fa] = l.samples;
    add('test', 'How often did our experimental E. coli model identify high readings here?',
      `<span class="q-dots" aria-hidden="true">${'<i class="hit"></i>'.repeat(hit)}${'<i></i>'.repeat(miss)}</span><span class="q-key" aria-hidden="true"><span><i class="hit"></i>Identified, ${num(hit)}</span><span><i></i>Missed, ${num(miss)}</span></span>`
        + `<p>${num(over)} of ${num(n)} lab samples here were over 900 E. coli per 100 ml. Worked out again afterwards, the model would have ${hit === 0 ? 'missed all of them' : miss === 0 ? 'identified all of them' : `identified ${num(hit)} and missed ${num(miss)}`}. It would ${fa ? `also have raised ${num(fa)} false alarm${fa === 1 ? '' : 's'}` : 'have raised no false alarms'}.</p>`,
      "This checks the E. coli model on past days. It is not a test of the sewage spill forecast, and it says nothing about today's water.", `lab/forecasts/#bw=${enc(l.bw)}`, 'See every sample'); }
  if (l.checks) { const c = l.checks;
    add('algae', 'How often has algae been seen here?', `<p>The Environment Agency's sampler ${c[0] ? `saw algae on ${num(c[0])} of ${num(c[1])} visits` : `saw no algae on any of ${num(c[1])} visits`}, ${c[2] === c[3] ? esc(c[2]) : `${esc(c[2])} to ${esc(c[3])}`}.</p>`,
      'What the sampler saw on the day, not a test for toxins.', l.aw ? `lab/algae-weather/#lake=${enc(l.aw)}` : '', 'See each visit beside the weather'); }
  if (l.lake) add('space', 'What can satellite images tell us about this lake?', l.sat
    ? `<p>How green the open water looked on clear days. The last clear reading was taken on ${esc(P.shortDate(l.sat.date))}${l.sat.exp ? ', outside May to September, so it is experimental' : ''}.</p>` : '<p>How green the open water looked on clear days. We have no clear reading yet.</p>',
    'It cannot tell harmful algae from harmless, or show the water today.', `lab/lake-from-space/#lake=${enc(l.lake)}`, 'See the pictures');
  if (w) add('weights', 'Which overflows influence this forecast most?', `<div class="q-map" id="lab-map" hidden></div><p>${esc(w)} It gives more weight to overflows that are nearer and less diluted on the way.</p>`,
    'What each one actually adds to pollution here is unknown.', labPath(s), 'Explore the river network');
  if (l.sg) { const [ea, local, y0, y1] = l.sg, yrs = y0 === y1 ? esc(y0) : `${esc(y0)} to ${esc(y1)}`;
    add('held', 'What water samples do we have here?', ea ? `<p>${num(ea)} from the Environment Agency, ${yrs}${local ? `, and ${num(local)} from a local group` : ''}.</p>`
      : local ? `<p>${num(local)} from a local group, ${yrs}, and none from the Environment Agency.</p>` : `<p>None that we hold, ${yrs}.</p>`,
    ea || local ? '' : 'So we cannot check the forecast against the water here. That says nothing about the water either way.', `lab/sampling/#spot=${enc(s.id)}`, 'See where samples are missing'); }
  if (w && s.kind === 'river') add('travel', 'How does our model estimate spill travel?', '<p>It assumes the river moves at one steady speed, and that bacteria die off on the way. A river in flood moves much faster, so do not use it to time a swim.</p>',
    'Nobody has followed a real spill here.', 'methods.html', 'How the forecast is made');
  if (l.ws) add('spills', 'Do high readings follow spills here?', '<p>Rain, spills and lab samples around here are on one timeline, January 2024 to September 2026.</p>', '', `lab/workspace/#c=${enc(l.ws)}&spot=${enc(s.id)}`, 'See the timeline');
  if (l.lt) add('unseen', 'Does our model work at a lake it has never seen?', "<p>This lake was used to find out. The model put the days in order, but got the level wrong until it was given each lake's own samples.</p>", '', 'lab/lakes/', 'See the tests');
  return out;
}
const labHas = s => !s.unlisted && !!details.get(s.id) && labQuestions(s).length > 0;
const labSaid = s => { const n = labQuestions(s).length; return `<span class="say">${n === 1 ? 'One question' : `${capFirst(inWords(n))} questions`}, answered for this spot.</span>`; };
const labHtml = s => !labHas(s) ? '' : `<section class="labx" id="lab-exhibits" aria-labelledby="labx-h"><h2 id="labx-h">What our research found here</h2>
    ${labQuestions(s).map(x => `<div class="q" data-q="${x.key}"><h3>${esc(x.q)}</h3>${x.html}${x.limit ? `<p class="q-limit">${esc(x.limit)}</p>` : ''}${x.href ? `<a href="${esc(x.href)}">${esc(x.link)}</a>` : ''}</div>`).join('')}
    <p class="meta">This is research. It does not change the forecast for this spot. <a href="lab/">All our research</a></p></section>`;
// The river to this place, with the overflows that make up half of the weighting filled: drawn from the Lab's own file of
// this place when the sheet is first opened. No file, or no room: the words stand without it.
const labPaths = new Map();   // id -> the file, null where there is none; undefined while reading
function mountLabMap() {
  const s = spotOf(route.id), el = document.getElementById('lab-map'); if (!s || !el) return;
  if (!labPaths.has(s.id)) { labPaths.set(s.id, undefined);
    loadJson(`lab/assets/paths/${encodeURIComponent(s.id)}.json`).catch(() => null).then(d => { labPaths.set(s.id, d); if (route.id === s.id) mountLabMap(); }); return; }
  const d = labPaths.get(s.id), half = (labOf(s).lg || [])[2]; if (!d || !(d.overflows || []).length || !half) return;
  const top = [...d.overflows].sort((a, b) => (b.weight || 0) - (a.weight || 0)).slice(0, half), ids = new Set(top.map(o => o.id));
  const pts = [[d.lon, d.lat], ...top.map(o => [o.lon, o.lat])], W = 460, H = 240, pad = 34, k = Math.cos(d.lat * Math.PI / 180);
  const xs = pts.map(p => p[0] * k), ys = pts.map(p => p[1]), mid = a => (Math.min(...a) + Math.max(...a)) / 2, span = a => Math.max(0.05, Math.max(...a) - Math.min(...a));
  const z = Math.min((W - 2 * pad) / span(xs), (H - 2 * pad) / span(ys)), cx = mid(xs), cy = mid(ys);
  const X = lon => (W / 2 + (lon * k - cx) * z).toFixed(1), Y = lat => (H / 2 - (lat - cy) * z).toFixed(1);
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`The river upstream of ${s.name}, with the overflows the model weighs most`)}"><rect width="${W}" height="${H}" class="m-land"/>`
    + d.lines.map(l => `<polyline class="m-river" points="${l.coords.map(c => `${X(c[0])},${Y(c[1])}`).join(' ')}"/>`).join('')
    + d.overflows.filter(o => !ids.has(o.id)).map(o => `<circle class="m-rest" cx="${X(o.lon)}" cy="${Y(o.lat)}" r="3.5"/>`).join('')
    + top.map(o => `<circle class="m-top" cx="${X(o.lon)}" cy="${Y(o.lat)}" r="7"/>`).join('') + `<circle class="m-here" cx="${X(d.lon)}" cy="${Y(d.lat)}" r="10"/></svg>`
    + '<p class="q-key"><span><i class="here"></i>This spot</span><span><i class="hit"></i>Half of the weighting</span><span><i class="rest"></i>The others</span></p>';
  el.hidden = false;
}
// From swimmers: notes on a visit, reviews and reports of illness, each the live site's own script (visits.js,
// reviews.js, illness.js), which draws its own part and takes what a swimmer sends. They look for the place they
// draw into by the live page's names (#result .stack .tiles), so the slot here is given those. What they have drawn
// is kept and put back each time the page is drawn again (a day picked, the place's file arriving), so a form half
// written is not lost. Nothing is here until their list has been read; nothing at all if reviews are off.
let swim = null;   // { id, el }: what the three have drawn for the place open
const swimmersHtml = s => typeof mountReviews !== 'function' || !reviewable(s) ? ''
  : `<section class="swimmers" id="swimmers" aria-labelledby="swimmers-h"><h2 id="swimmers-h">From swimmers</h2>
    <p class="sec-lede">What people who have been here say. One person's day, not a water test: it does not change the forecast.</p><div id="swimmers-slot"></div></section>`;
// The reviews, on the place's own page: not folded, under a heading of their own, with what a review cannot say first.
// On a day at moderate risk or higher, or under official advice, that comes with the level, so no score reads as an answer to it.
function reviewsPart(s, day) {
  if (typeof mountReviews !== 'function' || !reviewable(s)) return '';
  const a = P.answer(s, day, DATA, now()), raised = rank(a.level) >= 1, off = P.official(s);
  const first = off ? `Read the ${esc(off.noun)} at the top of this page first. Good reviews do not change it.` : raised ? `${esc(P.levelWords(a.level))} is forecast for ${esc(dayWord(day))}. Good reviews do not change that.` : '';
  return `<section class="swimmers w-rev" id="swimmers" aria-labelledby="swimmers-h"><h2 id="swimmers-h">Reviews</h2>
    <p class="rv-limit${first ? ' raised' : ''}">${first ? `<b>${first}</b> ` : ''}Reviews say what a place is like. They are not a test of the water, and they do not change the forecast.</p><div id="swimmers-slot"></div></section>`;
}
// After the advice, the level and the five days, never beside the name: the stars and how many reviews, a link to them. Empty until the list is read, its room kept.
function rateLine(s) {
  const data = typeof REVIEWS === 'undefined' ? null : REVIEWS; if (!swimRead || !data || !data.on) return '';
  const said = reviewHeadline(reviewRows((data.spots || {})[s.id], reviewsNow(), s.id).filter(r => !r.waiting));   // where swimming is advised against, nobody is asked to be the first
  return said ? `<a href="#swimmers" data-do="jump" data-to="swimmers">${said}</a>` : '';
}
function mountSwimmers(s) {
  const slot = document.getElementById('swimmers-slot'); if (!slot) return;
  // "Today at the water" (visits.js) draws into two places of its own, kept and put back in the same way.
  const own = ['today-line', 'today-slot'].map(id => document.getElementById(id));
  if (swim && swim.id === s.id) { slot.replaceWith(swim.el); own.forEach((el, i) => { if (el && swim.own[i]) el.replaceWith(swim.own[i]); }); return; }
  const el = document.createElement('div'); el.id = 'result';
  el.innerHTML = '<div class="stack"><div class="tiles" data-reviews="own" hidden></div><p class="meta swim-wait">Reading what swimmers have sent…</p></div>';
  slot.replaceWith(el); swim = { id: s.id, el, own };
  // Each draws only if another place has not been opened since (their own check), and removes nothing of ours.
  // The refusal only where none of them drew anything: a place with no review yet gets the "Know this spot?" tile
  // (guide.js, class "know"), which asks for one, so the refusal beside it contradicted it (OPPORTUNITIES-2026-12, item 5).
  const done = () => { const w = el.querySelector('.swim-wait'); if (w) w.remove(); if (!el.querySelector('.rv-tile, .know')) el.insertAdjacentHTML('beforeend', '<p class="meta">Reviews and notes are not being taken just now.</p>'); };
  Promise.resolve(typeof reviewsLoad === 'function' ? reviewsLoad() : null).then(() => {
    swimRead = true; const face = typeof document.querySelector === 'function' && document.querySelector('section[data-sec="swimmers"] > .sec-said');
    if (face) face.innerHTML = swimmersSaid(s);
    const line = document.getElementById('rate-line'); if (line) line.innerHTML = rateLine(s);
    mountReviews(s); if (typeof mountVisits === 'function') mountVisits(s); if (typeof mountIllness === 'function') mountIllness(s);
    setTimeout(done, 400); });
}

// ------------------------------------------------------------------------------------------------ drawing and events
// ---------------------------------------------------------------- Waterline: what moves, and what a finger does
// Every movement here is off under prefers-reduced-motion, and none of it is needed to read or use the page.
const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
let wlWas = { id: '', at: 0, img: null };
function wlMount(fresh, s) {
  const main = document.getElementById('main'), days = app.querySelector('.w-days');
  // The first look at a page lets its levels sink from the surface once; a day picked does not play it again.
  if (fresh && main && !calm()) { main.classList.add('w-first'); setTimeout(() => main.classList.remove('w-first'), 1400); }
  // The buoy and its light swim from the day it was on to the day picked.
  const at = days ? Number(days.style.getPropertyValue('--at')) : 0, id = s ? s.id : '';
  if (days && !fresh && wlWas.id === id && wlWas.at !== at && !calm()) { days.style.setProperty('--at', wlWas.at); void days.offsetWidth; requestAnimationFrame(() => days.style.setProperty('--at', at)); }
  // The same place drawn again keeps the photo already on screen, so picking a day never blinks it.
  const img = app.querySelector('.w-fig img');
  if (img && wlWas.id === id && wlWas.img && wlWas.img.src === img.src) img.replaceWith(wlWas.img);
  wlWas = { id, at, img: app.querySelector('.w-fig img') };
  if (!s && !route.view && !route.area && !WATERS) wantWaters(() => { const el = document.getElementById('w-dots'); if (el) el.innerHTML = wlDots(homeDay()); });
}
// A photo that does not arrive leaves the drawn water in its place, not a broken picture.
document.addEventListener('error', e => { const i = e.target; if (!i || i.tagName !== 'IMG' || !i.matches('#app img') || i.dataset.gone) return;
  i.dataset.gone = '1'; if (i.matches('.w-ph, .w-aph, .w-fig img, .nx-photo')) { i.classList.add('w-drawn'); i.removeAttribute('srcset'); i.src = 'icons/fells.webp';
    const cap = i.closest('.w-fig') && i.closest('.w-fig').querySelector('figcaption'); if (cap) cap.textContent = 'The photo could not be loaded. A drawing, not this place.'; }
  else i.classList.add('w-gone'); }, true);
// Slide along the five days: the buoy follows the finger or the pointer, and the page changes to the day it is left on.
// A tap or a click is the link's own, as before; up and down still scrolls (touch-action in the stylesheet).
let slide = null, slid = 0;
app.addEventListener('pointerdown', e => { const box = e.target.closest && e.target.closest('.w-cols'); if (!box || !NEXT || e.button) return;
  const cols = [...box.querySelectorAll('.w-col')]; slide = { box, cols, x: e.clientX, id: e.pointerId, on: false, to: -1 }; });
app.addEventListener('pointermove', e => { if (!slide || e.pointerId !== slide.id) return;
  if (!slide.on && Math.abs(e.clientX - slide.x) < 10) return;
  if (!slide.on) { slide.on = true; slide.box.classList.add('sliding'); try { slide.box.setPointerCapture(e.pointerId); } catch (err) { /* the pointer has gone */ } }
  const r = slide.box.getBoundingClientRect(), n = slide.cols.length, f = Math.max(0, Math.min(n - 1, (e.clientX - r.left) / r.width * n - .5));
  slide.to = Math.round(f); slide.box.closest('.w-days').style.setProperty('--at', calm() ? slide.to : f.toFixed(3));
  slide.cols.forEach((c, i) => c.classList.toggle('w-near', i === slide.to)); });
const slideEnd = e => { if (!slide || e.pointerId !== slide.id) return; const was = slide; slide = null; if (!was.on) return;
  was.box.classList.remove('sliding'); slid = Date.now(); const d = e.type === 'pointerup' && was.cols[was.to] && was.cols[was.to].dataset.day;
  if (d) { wlWas.at = Number(was.box.closest('.w-days').style.getPropertyValue('--at')); setDay(d); } else draw(); };
app.addEventListener('pointerup', slideEnd); app.addEventListener('pointercancel', slideEnd);
app.addEventListener('dragstart', e => { if (e.target.closest && e.target.closest('.w-cols')) e.preventDefault(); });
app.addEventListener('click', e => { if (Date.now() - slid < 350 && e.target.closest('.w-cols')) { e.preventDefault(); e.stopImmediatePropagation(); } }, true);
// The list of areas lights its places on the dot map as each is pointed at or focused.
const showArea = e => { const t = e.target, m = document.querySelector('.w-dots'); if (!m || !t.closest || t.closest('.w-dots')) return;
  const a = t.closest('.w-atext [data-area]'); m.classList.toggle('some', !!a); if (a || m.querySelector('.in')) m.querySelectorAll('a').forEach(x => x.classList.toggle('in', !!a && x.dataset.area === a.dataset.area)); };
document.addEventListener('pointerover', showArea); document.addEventListener('focusin', showArea);
// The dot map's quick view (wlQuick). A mouse shows it by pointing and opens the place with a click, as before. A finger has
// no hover: a tap shows it, and its "Full forecast" opens the place. The dots stand closer together than a finger or a
// steady hand can part, so the place meant is the nearest dot within reach, not the last one drawn on top.
const QUICK_NEAR = { mouse: 14, touch: 24 };
let quick = null, quickOff = 0, quickBy = 'mouse';   // the dot shown; the wait before it goes; what last pressed or moved
function quickNear(e) {
  const m = e.target.closest && e.target.closest('svg.w-dots'); if (!m) return null;
  let best = null, far = QUICK_NEAR[quickBy === 'mouse' ? 'mouse' : 'touch'];
  for (const c of m.querySelectorAll('a .dot')) { const b = c.getBoundingClientRect(), away = Math.hypot(b.left + b.width / 2 - e.clientX, b.top + b.height / 2 - e.clientY);
    if (away < far) { far = away; best = c.parentNode; } }
  return best;
}
function quickShut() {
  clearTimeout(quickOff); quickOff = 0; quick = null; const ring = document.querySelector('.w-dots .pick'); if (ring) ring.setAttribute('class', 'pick');
  const box = document.getElementById('w-quickview'); if (box) { box.hidden = true; box.innerHTML = ''; }
}
function quickShow(a) {
  clearTimeout(quickOff); quickOff = 0;
  if (a === quick && a.isConnected) return;
  const s = spotOf(a.dataset.id), box = document.getElementById('w-quickview'); if (!s || !box) return;
  quick = a; const dot = a.querySelector('.dot'), ring = document.querySelector('.w-dots .pick');   // drawn last, so never under its neighbours
  if (ring) { ring.setAttribute('cx', dot.getAttribute('cx')); ring.setAttribute('cy', dot.getAttribute('cy')); ring.setAttribute('class', `${dot.getAttribute('class')} pick on`); }
  box.innerHTML = wlQuick(s, homeDay()); box.classList.toggle('by-touch', quickBy !== 'mouse'); box.hidden = false;
  // With a mouse it stands beside the dot, on the side with room: Britain is taller than it is wide, so moving up or down
  // to the next dot does not run into it. With no room beside, or for a finger, it goes over the dot, or under it where the
  // top of the window is too near.
  const map = box.parentNode.getBoundingClientRect(), b = a.querySelector('.dot').getBoundingClientRect(), x = b.left + b.width / 2, w = box.offsetWidth, h = box.offsetHeight, wide = document.documentElement.clientWidth, top = barPx() + 8;
  const right = b.right + 14, left = b.left - 14 - w, side = quickBy !== 'mouse' ? null : right + w <= wide - 12 ? right : left >= 12 ? left : null;
  const tabs = document.querySelector('.nx-tabs'), foot = tabs && getComputedStyle(tabs).position === 'fixed' && tabs.offsetHeight ? tabs.getBoundingClientRect().top : window.innerHeight;
  const over = b.top - h - 12, under = b.bottom + 12;
  box.style.left = `${(side !== null ? side : Math.max(map.left, Math.min(map.right - w, x - w / 2))) - map.left}px`;
  box.style.top = `${(side !== null ? Math.max(top, Math.min(foot - h - 12, b.top + b.height / 2 - h / 2)) : over >= top ? over : under + h + 8 <= foot ? under : Math.max(top, foot - h - 8)) - map.top}px`;
}
document.addEventListener('pointerdown', e => { quickBy = e.pointerType || 'mouse';
  if (quick && !(e.target.closest && e.target.closest('svg.w-dots, .w-quickview'))) quickShut(); }, true);
document.addEventListener('pointermove', e => { if (e.pointerType !== 'mouse') return; quickBy = 'mouse';
  if (quick && e.target.closest && e.target.closest('.w-quickview')) { clearTimeout(quickOff); quickOff = 0; return; }
  const a = quickNear(e); if (a) quickShow(a); else if (quick && !quickOff) quickOff = setTimeout(quickShut, 250); });
document.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') quickShut(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape' && quick) quickShut(); });
app.addEventListener('click', e => {
  if (e.target.closest('[data-quick="close"]')) { quickShut(); return; }
  if (!e.target.closest('svg.w-dots') || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button) return;
  const a = quickNear(e);
  if (quickBy !== 'mouse') { e.preventDefault(); e.stopImmediatePropagation(); if (a) quickShow(a); else quickShut(); return; }
  // With a mouse the place opened is the one the quick view names, though another dot's edge may lie over it.
  if (a && a !== e.target.closest('a')) { e.preventDefault(); e.stopImmediatePropagation(); a.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, clientX: e.clientX, clientY: e.clientY })); }
}, true);
// The photos round the search go when something is typed: keep the field in view as they do.
document.addEventListener('input', e => { if (e.target.id !== 'q' || !NEXT) return; requestAnimationFrame(() => { const y = e.target.getBoundingClientRect().top - barPx(); if (y < 4) window.scrollTo(0, Math.max(0, window.scrollY + y - 16)); }); });
// Opening a place from its photo carries the photo across, where the browser can (View Transitions).
function drawFrom(a) {
  const ph = a.querySelector('img'), to = NEXT && /\/spot\/|^spot\/|[?&]spot=/.test(a.getAttribute('href') || '');
  if (!to || !ph || calm() || typeof document.startViewTransition !== 'function') { draw({ focus: true }); return; }
  ph.style.viewTransitionName = 'place-photo';
  document.startViewTransition(() => { draw({ focus: true }); const i = app.querySelector('.w-fig img'); if (i) i.style.viewTransitionName = 'place-photo'; })
    .finished.catch(() => {}).then(() => { const i = app.querySelector('.w-fig img'); if (i) i.style.viewTransitionName = ''; });
}

let lastKey = '';
// Draw the screen for the address. Focus is kept on the control that was used (a day's tab, a distance), found
// again by what it does, so a keyboard stays where it was; a new screen puts focus on its heading.
function draw(opts = {}) {
  const was = route && route.id;
  route = P.parseAddress(location.pathname, location.search, BASE, location.hash);
  if (route.id !== was) secOpen.clear();   // a sheet left open does not follow the reader to another place
  // A link from before places had addresses ("?spot=<id>"): the same place, at its address.
  if (route.screen === 'place' && !route.point && !location.pathname.startsWith(BASE + 'spot/')) history.replaceState(null, '', link(route) + location.hash);
  // An hour was for its own day: where the link's day has gone, or is not in the forecast yet, it goes too.
  if (route.hour && route.day && !dates().includes(route.day)) delete route.hour;
  // A day that came after the # (the live page's form) is put where these pages keep it, so a day picked next is not undone by it.
  if (route.screen === 'place' && /^#day=/.test(location.hash)) history.replaceState(null, '', link(route));
  // A point on the map: worked out once, by the live site's own arithmetic, then drawn as a place is.
  if (route.point && !POINTS.has(route.id) && typeof AnyPoint === 'object') { const id = route.id; POINTS.set(id, undefined);
    AnyPoint.point(route.point[0], route.point[1]).then(d => { P.prepareOne(d, DATA, now()); d.id = id; POINTS.set(id, d);
      details.set(id, { detail: { contributors: d.contributors || [] }, up: null }); })
      .catch(e => { POINTS.set(id, { failed: (e && e.message) || 'the files could not be read' }); })
      .then(() => { if (route && route.id === id) draw({ focus: true }); }); }
  if (route.screen === 'place' && spotOf(route.id) && !details.has(route.id)) loadDetail(route.id);
  if (route.screen === 'find' && route.q) nearWords(route.q);
  // A plan's day is the plan's own, from its address or the plan kept in this browser.
  if (route.view === 'plan') { PLAN = readPlan(location.hash, dates(), keptPlan()); route.day = PLAN.day; planArrived();
    planBack = PLAN.from ? { hash: planHash({ ...PLAN, compare: undefined }), own: !planPreview } : null; if (Array.isArray(PLAN.compare)) secOpen.add('plan-cmp'); else { secOpen.delete('plan-cmp'); planCmpPushed = false; } }
  else { PLAN = null; planTyped = null; planPreview = planFresh = planNew = false; planOff = planSeen = null; if (route.screen !== 'place') planBack = null; }
  if (route.view !== 'saved') listForm = null;
  const y = window.scrollY, key = route.screen === 'place' ? `place/${route.id}` : `find/${route.view || ''}/${route.area || ''}`;
  const active = document.activeElement, ds = active && active !== document.body && app.contains(active) ? active.dataset : null;
  const pick = ds && ['up', 'list', 'within', 'kind', 'miles', 'id'].find(k => ds[k] !== undefined);
  const sel = !ds ? '' : ds.day ? `.daytabs [data-day="${ds.day}"], .nx-cells [data-day="${ds.day}"], .w-days [data-day="${ds.day}"]` : pick ? `[data-do="${ds.do}"][data-${pick}="${ds[pick]}"]` : ds.do ? `[data-do="${ds.do}"]` : active.id ? `#${active.id}` : '';
  const caret = active && (active.id === 'q' || active.id === 'from') ? active.selectionStart : null;
  homeKept = !!opts.typing; if (!homeKept) app.innerHTML = route.screen === 'find' ? homeHtml() : placeHtml();
  const s = route.screen === 'place' ? spotOf(route.id) : null;
  // A place keeps the title its built page has (build_site.spot_title), in the words people search with.
  document.title = `${s ? P.placeTitle(s) : `${({ map: 'Map', plan: 'Plan a swim', saved: 'Saved' })[route.view] || (route.screen === 'find' && pickedArea(homeDay()) ? route.area : 'Where do you swim?')} · SwimSignal`}${PREVIEW ? ' preview' : ''}`;
  if (route.view === 'map') (NEXT && !route.area ? nxMountMap : mountHomeMap)();
  if (s && upView === 'map') mountPlaceMap();
  if (s && secOpen.has('lab')) mountLabMap();
  // since.js: these places' levels are on screen, with no other day picked, so the note of what they showed is kept.
  if (typeof lookedAt === 'function') { const saved = new Set(savedIds());
    if (s && placeDay(s) === today()) lookedAt([s], DATA.generated_at, saved);
    else if (route.view === 'saved' && homeDay() === today() && !readShared(location.hash, dates())) lookedAt(shownList(LISTS).spots.map(spotOf).filter(Boolean), DATA.generated_at, saved); }
  if (!s && route.screen === 'find' && app.querySelector('.brief')) noteMorning(briefSpots());
  if (s) { const typing = swim && swim.id === s.id && active && swim.el.contains(active) ? active : null;
    const writing = jlog && jlog.id === s.id && active && jlog.el.contains(active) ? active : null;
    mountSatview(); if (window.LakeSpace) window.LakeSpace.mount(app, s, today()); if (window.RiverChart) window.RiverChart.mount(app, s, now); if (window.SinceYesterday) window.SinceYesterday.mount(app, s, P.answer(s, today(), DATA, now()).by); if (window.HowToday) window.HowToday.mount(app); if (window.FiveDays) window.FiveDays.mount(app, now()); if (window.LakeWind) window.LakeWind.mount(app, s); if (window.SwimHours) window.SwimHours.mount(app, s, { onWind: w => { if (window.LakeWind) window.LakeWind.setWind(s.id, w); }, day: placeDay(s), hour: route.hour, onPick: setWhen, now: now(), dates: dates(), answer: d => P.answer(s, d, DATA, now()) }); mountPlume(s); mountRecord(s); if (typeof reliabilityMount === 'function') reliabilityMount(s); mountLog(s); mountSwimmers(s); mountClear(s); mountSuits(s); if (typeof visitTopButton === 'function') visitTopButton(); if (typing || writing) (typing || writing).focus({ preventScroll: true }); } else { swim = null; rec = null; jlog = null; plumeGone(); }
  unfold(app.querySelector('section.sec[data-sec].open'));
  if (route.view === 'saved' && !readShared(location.hash, dates())) { mountJournal(); mountCompare(); if (window.SinceYesterday) window.SinceYesterday.mountBriefs(app, id => { const s = spotOf(id); return s && P.answer(s, today(), DATA, now()).by; }); } else jsaved = null;
  if (route.view === 'plan') { mountOuting(); if (NEXT) nxMountPlanMap(); }
  if (key !== lastKey && s && listed(s.id)) countAction('spot', s.id);   // opened, not drawn again
  if (route.view === 'plan' && PLAN && PLAN.from) { const f = PLAN.from, at = f.here ? 'here' : `${f.lat},${f.lon}`;
    if (at !== planCounted) { planCounted = at; countAction('plan'); } }
  // Whether alerts are on is the browser's to say, and it answers a moment after the page is drawn.
  if (route.view === 'saved' && DATA.push && alertsOn === null && window.PVAlerts.can() === 'yes') window.PVAlerts.isOn().catch(() => false).then(on => { alertsOn = on; redrawAlerts(); });
  if (key !== lastKey) {
    window.scrollTo(0, opts.y || 0);
    if (location.hash === '#find') { const q = document.getElementById('q'); if (q) q.focus(); }
    else if (opts.focus) { const h = app.querySelector('h1'); if (h) h.focus({ preventScroll: true }); }
  } else {
    window.scrollTo(0, y);
    const again = sel && app.querySelector(sel);
    if (again) { refocus(again); if (caret !== null && again.setSelectionRange) again.setSelectionRange(caret, caret); }
  }
  // "Your journal", from a swim just logged or from a link (saved/#journal): the journal, not the top of Saved.
  if (key !== lastKey && route.view === 'saved' && location.hash === '#journal' && typeof journalFocus === 'function') journalFocus();
  // "Go to alerts", from a place's page: the Alerts section, not the top of Saved.
  if (key !== lastKey && route.view === 'saved' && location.hash === '#alerts') { const h = document.getElementById('alerts-h');
    if (h) { h.tabIndex = -1; h.scrollIntoView({ block: 'start' }); h.focus({ preventScroll: true }); } }
  if (NEXT) wlMount(key !== lastKey, s);
  if (NEXT && window.PVReturn) window.PVReturn.drawn(route, s);
  if (NEXT && window.PVBack) watersShown(s);
  if (J) J.mount(app);
  extras(s);
  lastKey = key;
  watchTabs();
}
// The saved beaches Home and Saved have just listed, for the count of returns (savedback.js).
function watersShown(s) {
  if (s || !DATA || (route.day && route.day !== dates()[0]) || !(route.view === 'saved' || (!route.view && !route.area && !route.q))) return;
  const ids = savedWaters().map(x => x[0]); if (ids.length) window.PVBack.looked(ids, ids);
}
// share.js and keep.js add their own parts to the page just drawn: sharing, the Home Screen, offline.
function extras(s) {
  const x = { route, data: DATA, spot: s, day: s ? placeDay(s) : null, photo: s ? HERO[s.id] : null, list: shownList(LISTS).spots, saved: allSaved(LISTS) };
  if (window.PVShare) window.PVShare.mount(x);
  if (window.PVKeep) window.PVKeep.mount(x);
}
// On a phone the day tabs stay at the top of the screen for the whole page, so the date shown is always in view.
// Once they have left their own place they drop the level word and keep the day and its mark.
let tabsSeen = null;
function watchTabs() {
  if (tabsSeen) tabsSeen.disconnect();
  const mark = app.querySelector('.tabs-top'), tabs = app.querySelector('.place .daytabs');
  if (!mark || !tabs || !('IntersectionObserver' in window)) return;
  tabsSeen = new IntersectionObserver(([e]) => tabs.classList.toggle('stuck', !e.isIntersecting && e.boundingClientRect.top < 0));
  tabsSeen.observe(mark);
}
async function loadDetail(id) {
  const s = spotOf(id); if (!s) return;
  details.set(id, undefined);
  const get = p => loadJson(p).catch(() => null);
  // The river pages' index (river/index.json, build_site.write_river_pages), once, for a river place's link to its river.
  const rivers = s.kind === 'river' && !RIVERS ? get('river/index.json').then(d => { if (d && d.places) RIVERS = d.places; }) : null;
  const [detail, up] = await Promise.all([s.detail_file ? get(`data/${s.detail_file}`) : null, daily(s) ? get(`data/upstream/${encodeURIComponent(id)}.json`) : null, rivers]);
  details.set(id, { detail, up: up && Array.isArray(up.overflows) ? up.overflows : null });
  if (route && route.id === id) draw();
}
function setDay(d) {
  if (route.view === 'plan') { planSet({ day: d }); say(`The plan now shows ${P.headDay(d) === 'today' ? 'today' : P.longDate(d)}.`); return; }
  const r = { ...route, day: d }; history.replaceState(null, '', link(r) + (!route.point && location.hash && location.hash !== '#find' ? location.hash : '')); draw();
  if (route.screen === 'place') { if (listed(route.id)) countAction('day', route.id); }
  else if (route.view === 'map' && phone()) countAction('mapday');
  const s = route.id && spotOf(route.id);
  say(s ? `${P.dayTabs(s, DATA).find(t => t.date === d).said}. The page now shows ${P.headDay(d) === 'today' ? 'today' : P.longDate(d)}.` : `Levels shown for ${P.headDay(d) === 'today' ? 'today' : P.longDate(d)}.`);
}
// The day and the hour of a swim, picked on a place's page: in its own selects (returning.js) or on the hourly weather
// (hours.js). The address and the whole page follow. What was in use stays under the finger: the page keeps its place on
// the screen, the strip of hours its own, and the control its focus.
function setWhen({ day, hour }) {
  const a = document.activeElement, box = a && a.closest && a.closest('#hours-slot'), y = box && box.getBoundingClientRect().top, strip = box && box.querySelector('.sw-strip'), x = strip && strip.scrollLeft;
  const same = day === placeDay(spotOf(route.id)), q = !box ? '' : a.dataset.hd ? `[data-hd="${day}"]` : a.dataset.step ? `[data-step="${a.dataset.step}"]` : a.matches('input') ? 'input' : '';
  history.replaceState(null, '', link({ ...route, day, hour: hour || null })); draw();
  if (!same && listed(route.id)) countAction('day', route.id);
  const field = box && document.getElementById('hours-slot');
  if (field) { window.scrollBy(0, field.getBoundingClientRect().top - y); const s2 = field.querySelector('.sw-strip'); if (s2) s2.scrollLeft = x; const f = q && field.querySelector(q); if (f) f.focus({ preventScroll: true }); }
  if (!box || !same) say(`The page now shows ${P.headDay(day) === 'today' ? 'today' : P.longDate(day)}${hour ? `, with the weather at ${hour}:00` : ''}.`);
}
// A swim as a link: the place, its day and its hour, always written out, so it opens the same tomorrow.
function shareSwim(s, day, hour, said) {
  const url = window.PVShare ? window.PVShare.placeUrl(s, day, hour) : new URL(link({ id: s.id, day, hour }), document.baseURI).href;
  const at = `${P.headDay(day) === 'today' ? 'today' : P.longDate(day)}${hour ? ` at ${hour}:00` : ''}`, o = P.official(s),
    title = `${s.name}, ${at}: ${o && o.restricts ? `${o.brief}. ${P.apartWords(s, day)}` : P.levelWords(dayLevel(s, day)).toLowerCase()} for the day (SwimSignal forecast)`;
  if (navigator.share) navigator.share({ title, url }).catch(() => {});
  else if (navigator.clipboard) navigator.clipboard.writeText(url).then(() => said(`Link copied. It opens this place on ${at}.`.replace('on today', 'today')), () => said(`Could not copy. The link is: ${url}`));
  else said(`Could not copy. The link is: ${url}`);
}
function jump(id) { const el = document.getElementById(id); if (!el) return; openSec(el); for (let f = el.closest('details.pn-fold'); f; f = f.parentElement.closest('details.pn-fold')) f.open = true;
  const x = el.matches('section.sec[data-sec].open') && el.querySelector('.sheet-x'); if (x) { x.focus({ preventScroll: true }); return; }   // opened as a sheet
  const h = el.querySelector('h2') || el; el.scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); h.focus({ preventScroll: true }); }

// On a phone the keyboard covers the lower half of the screen, and under the opening the first result began at about
// 500 px of 844: behind it. When a search field takes focus on a narrow screen the page moves so the field is at the top.
// iPhone Safari moves the page itself as its keyboard opens and undoes that (seen in the simulator, 5 December 2026:
// the field stayed 255 points down and the one result for "ilkley" was behind the keyboard). So the home page also
// steps aside while it is searched (preview.css, .home.searching): the heading and the sentence under it are kept for
// a screen reader and take no room, and once something is typed "Places near me" goes too. The move is made again
// once the keyboard has settled.
// Clear of the new design's bar, which stays at the top of the window: at 12 px the field sat behind it (21 December 2026).
const barPx = () => { const b = document.querySelector('.nx-bar'); return b && getComputedStyle(b).position === 'sticky' ? b.offsetHeight : 0; };
const fieldToTop = el => { const top = (el.closest('.field') || el).getBoundingClientRect().top - barPx(); if (top > 16) window.scrollTo(0, window.scrollY + top - 12); };
app.addEventListener('focusin', e => { if ((e.target.id !== 'q' && e.target.id !== 'from') || window.innerWidth >= 620) return;
  const main = document.getElementById('main');
  if (e.target.id === 'q' && main) { if (!main.classList.contains('searching')) countAction('search'); main.classList.add('searching'); }   // opened, not each focus
  // By its own position: scrollIntoView would stop 84 px short, the room the page keeps for a place's pinned day tabs.
  fieldToTop(e.target); setTimeout(() => { if (document.activeElement === e.target) fieldToTop(e.target); }, 400); });
// Left empty, the opening comes back. A moment later, so a press on "Places near me" lands on it first.
app.addEventListener('focusout', e => { if (e.target.id !== 'q') return;
  setTimeout(() => { const q = document.getElementById('q'), main = document.getElementById('main'); if (main && q && !q.value && document.activeElement !== q) { main.classList.remove('searching'); if (homeKept) draw(); } }, 250); });
// The files a search needs are asked for as the box is tapped, so they are usually here before the second letter and
// the list is drawn once.
app.addEventListener('focusin', e => { if (e.target.id === 'q' && DATA) loadNear('town'); });
app.addEventListener('input', e => { if (e.target.id === 'mq') { nxMapQ = e.target.value; const o = document.getElementById('mq-offers'); if (o) o.innerHTML = nxMapOffers(nxMapQ); return; }
  if (e.target.id === 'q') typed(e.target.value); else if (e.target.id === 'from') planTyping(e.target.value); });
document.addEventListener('toggle', e => { if (e.target && e.target.classList && e.target.classList.contains('cmp-choose')) cmpOpen = e.target.open; }, true);
app.addEventListener('submit', e => { if (e.target.id === 'alert-mail') { e.preventDefault(); emailSignUp(e.target); } });
app.addEventListener('change', async e => {
  if (e.target.id === 'plan-within') { planSet({ within: Number(e.target.value) || 0 }); return; }
  if (e.target.id === 'plan-when') { if (e.target.value) planSet({ when: e.target.value }); else { delete PLAN.when; planSet({}); } return; }
  if (e.target.id === 'nx-list') { setLists(pickList(LISTS, e.target.value)); draw(); return; }
  if (e.target.dataset.nxl) { NX_LAYERS[e.target.dataset.nxl] = e.target.checked; window.PVMap.layers(NX_LAYERS); draw(); return; }
  if (e.target.dataset.nxf) { if (e.target.checked) NX_HIDE.delete(e.target.dataset.nxf); else NX_HIDE.add(e.target.dataset.nxf); draw(); return; }
  if (e.target.id === 'plan-act') { const a = e.target.value; if (a) planSet({ act: a }); else { delete PLAN.act; planSet({}); } return; }
  if (e.target.dataset.cmp) { cmpIds = comparisonIds([...app.querySelectorAll('[data-cmp]')].map(x => x.value), shownList(LISTS).spots.map(spotOf).filter(Boolean)); redrawCompare();
    const n = cmpIds.length; say(n < 2 ? 'Choose at least two different places.' : `${n} places side by side.`); return; }
  if (e.target.dataset.watch) { watchChanged(e.target); return; }
  if (e.target.id !== 'alerts-week') return;
  const box = e.target, want = box.checked;
  // Before alerts are on the tick is only a choice, sent when the button is pressed. It asks the browser for nothing.
  if (!alertsOn) { weeklyWanted = want; return; }
  box.disabled = true;
  try { await window.PVAlerts.setWeekly(DATA.push, knownSaved(), want); alertsSaid = want ? 'The weekly note is on: Thursday evenings.' : 'The weekly note is off.'; }
  catch (err) { alertsSaid = `Could not change the weekly note: ${err.message}.`; }
  redrawAlerts(); const again = document.getElementById('alerts-week'); if (again) again.focus({ preventScroll: true });
});
// The list's name, as typed: made or renamed, and said.
function listSave() {
  const box = document.getElementById('list-name'), name = box ? box.value : '', cur = shownList(LISTS);
  if (!listName(name)) { if (box) box.focus(); return; }
  const ok = setLists(listForm === 'new' ? makeList(LISTS, name) : renameList(LISTS, cur.id, name)), made = listForm === 'new';
  listForm = null; draw();
  const t = document.getElementById('list-said'); if (t) t.textContent = !ok ? 'This browser is not keeping site data, so this lasts only until you close the page.' : made ? `“${shownList(LISTS).name}” is ready. Save on a place's page adds to it.` : `Renamed to “${shownList(LISTS).name}”.`;
}
// What was last used, a pointer or the keyboard, for the focus ring (waterline.css, .by-pointer). A key held with Ctrl, Alt
// or Cmd is a shortcut, not a way round the page.
document.addEventListener('pointerdown', () => document.documentElement.classList.add('by-pointer'), true);
document.addEventListener('keydown', e => { if (!e.metaKey && !e.ctrlKey && !e.altKey && e.key !== 'Shift') document.documentElement.classList.remove('by-pointer'); }, true);
// Each search box and the results under it.
const FOUND = [['q', '#results a.nx-row, #results .outside-list a'], ['mq', '#mq-offers button, #mq-offers a'], ['from', '#offers button']];
// The whole of a place's photo, which its page crops to a strip on a phone (docs/DESIGN.md, "The whole photo").
function wholePhoto(fig) {
  const img = fig && fig.querySelector('img:not(.w-drawn)'); if (!img || !window.HTMLDialogElement) return;
  const d = document.createElement('dialog'), cap = fig.querySelector('figcaption'); d.className = 'w-whole'; d.setAttribute('aria-label', 'The whole photo');
  const big = img.cloneNode(); big.sizes = '100vw'; big.removeAttribute('loading'); big.removeAttribute('class');
  d.innerHTML = `<button type="button" class="w-whole-x" aria-label="Close"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 5l10 10M15 5L5 15"/></svg></button><figure></figure>`;
  d.lastChild.append(big); if (cap) { const c = document.createElement('figcaption'); c.innerHTML = `<b>${esc(img.alt)}</b> ${cap.innerHTML}`; d.lastChild.append(c); }
  d.addEventListener('click', e => { if (!e.target.closest('figcaption, img')) d.close(); });
  d.addEventListener('close', () => d.remove());
  document.body.append(d); d.showModal();
}
app.addEventListener('keydown', e => {
  if (e.key === 'Escape') { const sec = app.querySelector('section.sec[data-sec].open'); if (sec && !e.target.closest('input, textarea, select')) { const h = shutSec(sec); if (h) h.focus(); return; } }
  // Down and up walk from a search box through what it found and back. Enter opens the first result whose name holds the
  // words typed; a town's name alone ("Leeds") is no place's, so it goes to the first result and opens nothing.
  const box = FOUND.find(([id, list]) => e.target.id === id || (e.target.closest && e.target.matches(list)));
  if (box && (e.key === 'ArrowDown' || e.key === 'ArrowUp') && !e.altKey) { const all = [...app.querySelectorAll(box[1])], i = all.indexOf(e.target), to = i + (e.key === 'ArrowDown' ? 1 : -1);
    if (to === -1 && i === 0) { e.preventDefault(); document.getElementById(box[0]).focus(); } else if (all[to]) { e.preventDefault(); all[to].focus(); } return; }
  if (e.target.id === 'q' && e.key === 'Enter') { const all = [...app.querySelectorAll(FOUND[0][1])], q = e.target.value.trim().toLowerCase(), hit = q.length >= 2 && all.find(a => !a.closest('.near-rivers') && a.textContent.toLowerCase().includes(q));
    if (hit) { e.preventDefault(); hit.click(); } else if (all.length) { e.preventDefault(); all[0].focus(); } }
  if (e.target.id === 'mq' && e.key === 'Enter') { const first = app.querySelector('#mq-offers button, #mq-offers a'); if (first) { e.preventDefault(); first.click(); } }
  if (e.target.id === 'from' && e.key === 'Enter') { const first = app.querySelector('#offers button'); if (first) { e.preventDefault(); first.click(); } else planEnter = e.target.value.trim().length > 1; }
  if (e.target.id === 'list-name' && e.key === 'Enter') { e.preventDefault(); listSave(); }
  if (e.target.id === 'list-link' && e.key === 'Enter') { e.preventDefault(); listOpen(); }
  if (e.target.id === 'list-link' && e.key === 'Escape') { listForm = null; draw(); const b = app.querySelector('[data-do="list-open"]'); if (b) b.focus(); }
  if (e.target.id === 'list-name' && e.key === 'Escape') { listForm = null; draw(); const b = app.querySelector('[data-do="list-new"]'); if (b) b.focus(); }
  // Left and right move along the days, as tabs do.
  const tab = e.target.closest && e.target.closest('.daytab, .w-col');
  if (tab && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) { const all = [...app.querySelectorAll(tab.matches('.w-col') ? '.w-col' : '.daytab')], i = all.indexOf(tab), to = all[i + (e.key === 'ArrowRight' ? 1 : -1)];
    if (to) { e.preventDefault(); to.focus(); } }
});
// Save pressed on a built page before the forecast is read. No press was answered until then, so the place was not saved
// and nothing said so (21 December 2026). The press is kept, the button says so, and start() saves the place once the
// forecast is in, or gives the button back when it cannot be read.
let early = null;   // { id: '' for the page's own place, back: puts the button's words back }
// Facebook's and Instagram's own browsers keep what a page stores to themselves (alerts.js, IN_APP). "Saved on this device"
// was true there and no help: the place is not in Safari or Chrome. Returns the app's name and that browser's, or null.
const appOnly = () => { const w = typeof window !== 'undefined' && window.PVAlerts && window.PVAlerts.where; return w && w.inApp ? { app: w.inApp, own: w.ios ? 'Safari' : 'your browser' } : null; };
const savedInApp = (a, name = '') => `${name ? `${name} saved` : 'Saved'} inside the ${a.app} app only. To keep it in ${a.own}, open this page there from the app’s menu and save it again.`;
// The line under a place's answer that asks for a Save. In an app's own browser it says where the save will stay, and
// goes on saying so once saved, where this line would otherwise go.
function keepLine(kept) {
  const a = appOnly();
  if (!a) return kept ? '' : '<p class="pn-keep"><span>Save your swim and see what\'s changed next time. No account needed.</span> <button type="button" class="btn" data-do="keep">Save</button></p>';
  return kept ? `<p class="pn-keep"><span>${esc(savedInApp(a))}</span></p>`
    : `<p class="pn-keep"><span>A save here stays inside the ${esc(a.app)} app. To keep it in ${a.own}, open this page there first, from the app’s menu.</span> <button type="button" class="btn" data-do="keep">Save</button></p>`;
}
function pressEarly(b) {
  if (early) return;
  const words = b.querySelector('span') || [...b.childNodes].filter(n => n.nodeType === 3).pop(), was = words ? words.textContent : '';
  if (words) words.textContent = 'Saving…';
  early = { id: b.dataset.id || '', back: () => { if (words) words.textContent = was; } };
  say('Saving, once the forecast has loaded.');
}
function saveEarly(read) {
  const e = early; early = null; if (!e) return;
  if (!read) { e.back(); say('Not saved: the forecast could not be read.'); return; }
  const id = e.id || (route && route.id), s = id && spotOf(id); if (!s) { say('Not saved.'); return; }
  // A built page cannot know what this browser has saved, so its button says Save at a saved place too: never a removal.
  if (savedIds().includes(id)) { say(`${s.name} is already saved.`); return; }
  const ok = setLists(addToList(LISTS, shownList(LISTS).id, id)); countAction('save', listed(id) ? id : undefined); draw();
  const a = appOnly();
  say(!ok ? 'Saved for this visit only: this browser is not keeping site data.' : a ? savedInApp(a, s.name) : `${s.name} saved.`);
}
// Any other button pressed on a built page before the page works (index.html keeps the last one, from before this script is
// in): pressed again on the page as drawn, found by what it does. Until 25 December 2026 "Near me" did nothing for the
// first seconds on a slow phone. Save has its own way above, since pressed twice it would take a place off.
const pressOf = b => { const id = v => CSS.escape(v), d = [...b.attributes].filter(a => /^data-/.test(a.name)).map(a => `[${a.name}="${id(a.value)}"]`).join('');
  return b.tagName === 'A' ? `a[href="${id(b.getAttribute('href'))}"]${d}` : d ? `button${d}` : b.id ? `#${id(b.id)}` : ''; };
const SAVES = '[data-do="keep"], [data-do="nx-save"], [data-ret="save"]';
function takePress() { const E = window.PVEarly, b = E && E.press && E.press.el; if (!E) return ''; E.press = null; if (!b) return '';
  b.removeAttribute('aria-busy'); if (b.matches(SAVES)) { pressEarly(b); return ''; } return pressOf(b); }
function pressAgain(sel) { const E = window.PVEarly; if (E) E.on = false; const b = sel && app.querySelector(sel); if (b) b.click(); }
// Typing in Home's search before the page works. Home drawn afresh took the words and shut the keyboard, so while the field
// is in use the built Home stays, and only its results are filled in; the rest is drawn once the field is left empty.
let homeKept = false;
const opened = () => { const c = document.documentElement.classList; if (c) c.remove('pv-opening'); };   // the build's prerender has no classList
const typingEarly = () => { const q = document.getElementById('q'); return !!q && document.activeElement === q && app.hasAttribute('data-built') && !/[?&](view|area|q|spot)=/.test(location.search) && !!app.querySelector('.nx-home #results'); };
app.addEventListener('click', e => {
  if (!DATA && !e.metaKey && !e.ctrlKey && !e.shiftKey && !e.altKey && !e.button) { const b = e.target.closest(SAVES); if (b) { takePress(); pressEarly(b); return; } }
  // Before the forecast is read a built page's links are plain links, and each has a page of its own to open.
  if (!DATA || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button) return;
  // A click on the dimmed page beside an open sheet (the open section itself, not its tile or its sheet) shuts it.
  if (e.target.matches && e.target.matches('section.sec[data-sec].open')) { const h = shutSec(e.target); if (h) h.focus(); return; }
  const a = e.target.closest('a[href]'), b = e.target.closest('[data-do]');
  if (e.target.matches && e.target.matches('.w-fig img:not(.w-drawn), .photos img')) { wholePhoto(e.target.closest('figure')); return; }
  if (b) { const act = b.dataset.do;
    if (act === 'photo') { wholePhoto(b.closest('figure')); return; }
    if (act === 'jump') { e.preventDefault(); jump(b.dataset.to); return; }
    // The next look's own controls (above, "the next look").
    if (act === 'nx-save') { const id = b.dataset.id, cur = shownList(LISTS), on = cur.spots.includes(id), s = spotOf(id);
      const ok = setLists(on ? removeFromList(LISTS, cur.id, id) : addToList(LISTS, cur.id, id)); if (!on) countAction('save', listed(id) ? id : undefined); draw();
      say(on ? `${s ? s.name : 'That place'} removed from Saved.` : !ok ? 'Saved for this visit only: this browser is not keeping site data.' : appOnly() ? savedInApp(appOnly(), s ? s.name : 'That place') : `${s ? s.name : 'That place'} saved.`);
      if (!on && ok) offerAlerts(document.querySelector('#map-card .nx-cacts'));
      return; }
    if (act === 'water-save') { const { id, name } = b.dataset, did = keepWater(id, name);
      if (did === 'saved') { countAction('save', id); if (window.PVBack) window.PVBack.saved(id); }
      draw();
      say(did === 'removed' ? `${name} removed from Saved.` : did === 'saved' ? (appOnly() ? savedInApp(appOnly(), name) : `${name} saved in this browser.`) : 'This browser is not keeping site data.');
      const to = document.getElementById('yw-h') || document.querySelector('#map-card [data-do="water-save"]'); if (to) to.focus({ preventScroll: true }); return; }
    if (act === 'nx-expand') { nxMapOpen = !nxMapOpen; if (nxShow) nxShow.card(); const g = document.querySelector('#map-card .nx-grab'); if (g) g.focus({ preventScroll: true }); return; }
    if (act === 'nx-mfind') { const w = b.dataset.water && WATERS && WATERS.waters.find(x => x[1] === b.dataset.water), s = w ? { id: 'water:' + w[1], lat: w[3], lon: w[4] } : spotOf(b.dataset.id); if (!s) return; nxMapQ = ''; const box = document.getElementById('mq'); if (box) { box.value = ''; box.blur(); }
      const o = document.getElementById('mq-offers'); if (o) o.innerHTML = ''; window.PVMap.homeTo(s, 12); if (nxShow) nxShow.pick(s.id); return; }
    if (act === 'nx-act') { const k = b.dataset.act; if (k) planSet({ act: k }); else { delete PLAN.act; planSet({}); } return; }
    // Near me on Home goes to the list it brings, which starts below the photos: the press had looked as if nothing happened.
    if (act === 'locate') { locate(() => { draw(); const near = document.querySelector('.nx-nearby'); if (near) { near.id = 'near-you'; jump('near-you'); } }); return; }
    if (act === 'unlocate') { here = null; hereNote = ''; draw(); return; }
    if (act === 'miles') { miles = Number(b.dataset.miles) || 20; draw(); return; }
    if (act === 'sec') { const sec = b.closest('section.sec[data-sec]'); if (!sec) return;
      if (sec.classList.contains('open')) { const h = shutSec(sec); if (h) h.focus(); } else { openSec(sec); const x = sec.querySelector('.sheet-x'); if (x) x.focus(); }
      return; }
    if (act === 'near-all' && route.id) { const s = spotOf(route.id), sec = document.getElementById('nearby'), k = b.dataset.k; if (!s || !sec) return;
      // The list opened whole, and focus on the first row that was hidden, as the button that had it is gone.
      nearAll.add(`${s.id}|${k}`); sec.outerHTML = nearbyHtml(s, placeDay(s));
      const row = document.querySelector(`#nearby [data-near="${k}"] li:nth-child(${PHONE_FIRST + 1}) a`); if (row) row.focus({ preventScroll: true }); return; }
    if (act === 'all' && route.id) { expanded.add(route.id); draw();
      // The button has gone: focus moves to the first overflow it brought, so a keyboard carries on down the line.
      const next = app.querySelectorAll('.line .stop .textbtn')[lineFirst()]; if (next) next.focus({ preventScroll: true }); return; }
    if (act === 'more') { const box = b.nextElementSibling, open = b.getAttribute('aria-expanded') === 'true'; b.setAttribute('aria-expanded', String(!open)); b.textContent = open ? 'Details' : 'Hide details'; const box2 = b.closest('.st-row') ? b.closest('.st-row').nextElementSibling : box; if (box2) box2.hidden = open; return; }
    if (act === 'keep' && route.id) { const cur = shownList(LISTS), on = cur.spots.includes(route.id), many = LISTS.lists.length > 1;
      const ok = setLists(on ? removeFromList(LISTS, cur.id, route.id) : addToList(LISTS, cur.id, route.id)); draw();
      if (!on) countAction('save', listed(route.id) ? route.id : undefined);
      const t = document.getElementById('tool-said'); if (t) t.textContent = on ? `Removed from ${many ? `“${cur.name}”` : 'your saved places'}.`
        : !ok ? 'Saved for this visit only: this browser is not keeping site data.'
        : appOnly() ? savedInApp(appOnly()) : `Saved ${many ? `to “${cur.name}”` : 'on this device'}. It is under Saved.`;
      if (!on && ok) offerAlerts(t);
      return; }
    if (act === 'alerts-offer') { history.pushState(null, '', link({ view: 'saved', day: route.day })); draw({ focus: true }); jump('alerts'); return; }
    if (act === 'up') { upView = b.dataset.up === 'map' ? 'map' : 'line'; draw(); return; }
    if (act === 'map-close') { mapPick = null; draw(); const m = document.querySelector('#home-map .pv-map'); if (m) m.focus({ preventScroll: true }); return; }
    if (act === 'unsave') { const cur = shownList(LISTS), s = spotOf(b.dataset.id); setLists(removeFromList(LISTS, cur.id, b.dataset.id)); draw();
      const t = document.getElementById('list-said'); if (t) t.textContent = `${s ? s.name : 'That place'} was removed.`;
      const h = app.querySelector('.view-saved .block h2'); if (h) { h.tabIndex = -1; h.focus({ preventScroll: true }); } return; }
    if (act === 'list') { setLists(pickList(LISTS, b.dataset.list)); draw(); return; }
    if (act === 'list-new' || act === 'list-rename' || act === 'list-del') { listForm = act === 'list-new' ? 'new' : act === 'list-rename' ? 'rename' : 'delete'; draw();
      const to = document.getElementById('list-name') || app.querySelector('[data-do="list-delete"]'); if (to) { to.focus(); if (to.select) to.select(); } return; }
    if (act === 'list-mv' || act === 'list-open') { listForm = act === 'list-mv' ? 'move' : 'open'; moveSaid = ''; draw();
      const to = document.getElementById(act === 'list-mv' ? 'mv-spot' : 'list-link'); if (to) to.focus(); return; }
    if (act === 'list-move' || act === 'list-copy') { listMove(act === 'list-copy'); return; }
    if (act === 'list-opened') { listOpen(); return; }
    if (act === 'list-cancel') { const was = listForm; listForm = null; moveSaid = ''; draw();
      const to = app.querySelector(`[data-do="${was === 'move' ? 'list-mv' : was === 'open' ? 'list-open' : 'list-new'}"]`) || app.querySelector('[data-do="list-open"]'); if (to) to.focus(); return; }
    if (act === 'list-save') { listSave(); return; }
    if (act === 'list-delete') { const gone = shownList(LISTS).name; setLists(deleteList(LISTS, shownList(LISTS).id)); listForm = null; draw();
      const t = document.getElementById('list-said'); if (t) t.textContent = `“${gone}” was deleted.`; const h = document.getElementById('title'); if (h) h.focus({ preventScroll: true }); return; }
    if (act === 'alerts') { alertsToggle(); return; }
    if (act === 'offline') { offlineToggle(); return; }
    if (act === 'to-data' && !PREVIEW) { e.preventDefault(); dataOpen = true; draw(); const d = document.getElementById('your-data'); if (d) { d.scrollIntoView(); const b = d.querySelector('button'); if (b) b.focus({ preventScroll: true }); } return; }
    if (act === 'count') { countToggle(); return; }
    if (act === 'share-list') { shareList(); return; }
    if (act === 'shared-add' || act === 'shared-show') { const sh = readShared(location.hash, dates()); if (!sh) return;
      const ids = sh.spots.filter(spotOf), kept = setLists(act === 'shared-add' ? addSharedList(LISTS, sh.name, ids) : pickList(LISTS, b.dataset.list));
      history.replaceState(null, '', link({ view: 'saved', day: route.day })); draw({ focus: true });
      const t = document.getElementById('list-said'); if (t && act === 'shared-add') t.textContent = kept ? `Added to your lists as ${shownList(LISTS).name}.` : 'This browser is not keeping site data, so this list is kept only for this visit.';
      const h = document.getElementById('title'); if (h) h.focus({ preventScroll: true }); return; }
    if (act === 'plan-here') { const go = () => planSet({ from: { here: true } }); if (here) go(); else locate(go); return; }
    // Every pick in the search starts a fresh plan there (17 Dec 2026): nothing of an earlier outing is carried over.
    if (act === 'plan-from' || act === 'plan-river') { const lat = Number(b.dataset.lat), lon = Number(b.dataset.lon);
      if (Number.isFinite(lat) && Number.isFinite(lon)) planFreshFrom({ name: String(b.dataset.name).slice(0, 80), lat, lon }, act === 'plan-river' ? { river: String(b.dataset.name).slice(0, 80), ...(PLAN.kind === 'river' ? {} : { kind: 'all' }) } : {});
      planFocus(); return; }
    if (act === 'plan-place') { const s = spotOf(b.dataset.id); if (s) planFreshFrom({ name: s.name.slice(0, 80), lat: s.lat, lon: s.lon }, { spot: s.id, ...(kindMatch(s, PLAN.kind) ? {} : { kind: 'all' }) }); planFocus(); return; }
    if (act === 'plan-b') { planSet({ backup: b.dataset.id }); planFocus(); return; }
    if (act === 'plan-kind') { const k = b.dataset.kind; for (const x of ['spot', 'backup', 'finish', 'river']) delete PLAN[x]; planSet({ kind: k }); const on = app.querySelector(`[data-do="plan-kind"][data-kind="${k}"]`); if (on) on.focus({ preventScroll: true }); return; }
    if (act === 'plan-nostart') { planFreshFrom(null); const at = document.getElementById('from'); if (at) at.focus({ preventScroll: true }); return; }
    if (act === 'plan-beach') { planBeach(b.dataset.id); return; }
    if (act === 'plan-all') { planSet({ kind: 'all' }); return; }
    if (act === 'plan-pick') { const id = b.dataset.id, rest = planPicked().slice(1), on = rest.includes(id), s = spotOf(id);
      if (on && rest.length === 1) { say('A comparison needs two places. Pick another first.'); return; }
      const out = !on && rest.length > 1 ? spotOf(rest[0]) : null; planPick = on ? rest.filter(x => x !== id) : [...(out ? rest.slice(1) : rest), id]; draw();
      say(on ? `${s.name} is out of the comparison.` : `${s.name} will be compared${out ? `, in place of ${out.name}` : ''}.`); return; }
    if (act === 'plan-compare') { PLAN.compare = planPicked(); history.pushState(null, '', HOME + '?view=plan' + planHash(PLAN)); planSeen = location.hash;
      b.blur(); draw(); planCmpPushed = true;   // let go first: focus put back on the button, beside the open sheet, would shut it
      const x = document.querySelector('#plan-cmp .sheet-x'); if (x) x.focus({ preventScroll: true }); return; }
    // "Watch this swim" on Plan: the plan's choice, kept as its outing, and a watch on that day and time, in one press.
    if (act === 'plan-watch') { const id = b.dataset.id, over = { spot: id }, got = window.PVReturn.watch(id, PLAN.day, hourNow());
      if (!got.ok) { say(window.PVReturn.said()); planSet({}); return; }
      if (b.dataset.backup) over.backup = b.dataset.backup; if (PLAN.backup === id) delete PLAN.backup; if (b.dataset.finish) over.finish = b.dataset.finish; else if (PLAN.spot !== id) { delete PLAN.finish; delete PLAN.meet; }
      delete PLAN.compare; planCmpPushed = false; if (OUTING_OPEN === null) OUTING_OPEN = false; planPreview = false; planSet(over);
      const h = app.querySelector('.jw-swim h3'); if (h) { h.tabIndex = -1; h.scrollIntoView({ block: 'center' }); h.focus({ preventScroll: true }); } return; }
    if (act === 'plan-map') { e.preventDefault(); mapPick = b.dataset.id; history.pushState(null, '', b.getAttribute('href')); draw({ focus: true }); return; }
    if (act === 'plan-within') { planSet({ within: Number(b.dataset.within) || 0 }); return; }

    if (act === 'share') { const s = spotOf(route.id), t = document.getElementById('chat-said') || document.getElementById('tool-said');   // chat-said is in the share sheet; tool-said would be behind it
      shareSwim(s, placeDay(s), route.hour || null, m => { if (t) t.textContent = m; }); return; }
    if (act === 'place-ics') { const s = spotOf(route.id); if (!s || s.unlisted) return; placeIcs(s, placeDay(s)); return; }
    if (act === 'chat-text') { const s = spotOf(route.id); if (!s || s.unlisted) return; shareChatText(s, placeDay(s), b); return; }
    if (act === 'share-picture') { const s = spotOf(route.id); if (!s || s.unlisted) return;
      sharePicture(s, placeDay(s)).catch(e => toolSaid(`Could not make the picture: ${e.message}.`)); return; }
  }
  // Only these pages' own addresses are drawn here (the opening and its views, and a place); a link to the live
  // site, or out, is left to the browser.
  const rel = a && !a.target && a.origin === location.origin && a.pathname.startsWith(BASE) ? a.pathname.slice(BASE.length) : null;
  // plan/ and saved/ are these pages' own too, where they are the site's: the live scripts link to Saved by that
  // address (host.js, savedPath), and two of them (journal.js, outing.js) stop the browser following their link
  // because their own page opens Saved itself. Here this handler is what opens it, so it must take the address.
  if (a && a.closest('.labx, .found')) keepLeft(a);   // to a research page, which is another document
  if (rel === null || !(rel === '' || /^(spot\/[A-Za-z0-9_-]+|plan|saved)\/$/.test(rel))) return;
  if (a.getAttribute('href').startsWith('#')) return;
  if (a.dataset.day) { e.preventDefault(); setDay(a.dataset.day); return; }
  if (planBack && planBack.own && route.screen === 'place' && a.getAttribute('href') === planReturn()) planOwn = true;
  if (a.dataset.planNew !== undefined) planNew = true;   // "Plan a swim here": started here, not opened from a link
  e.preventDefault(); leftAt.set(location.pathname + location.search, { y: window.scrollY, href: a.getAttribute('href') }); history.pushState(null, '', a.getAttribute('href')); drawFrom(a);
});
// Focus that leaves an open sheet shuts it, as a click on the dimmed page beside it does (11 December 2026). Without
// this, Tab past the sheet's last control went on through the page under the sheet and its dimmed page, out of sight.
// The section itself, focused by a link to it, keeps it open; so does a click on its own tile (not :focus-visible),
// which the click handler then shuts.
document.addEventListener('focusin', e => {
  const sec = document.querySelector('section.sec[data-sec].open'), t = e.target; if (!sec || !t || t === sec) return;
  const own = sec.querySelector('.sec-h');
  if (t === own ? t.matches(':focus-visible') : !sec.contains(t)) shutSec(sec);
});
// A link to a part of this page ("#main", the skip link): with a <base> the browser would read it as a link to the
// opening, so it is followed here.
document.addEventListener('click', e => {
  const a = e.target.closest && e.target.closest('a[href^="#"]'); if (!a || a.dataset.do || e.defaultPrevented) return;
  const el = document.getElementById(a.getAttribute('href').slice(1)); e.preventDefault(); if (!el) return; openSec(el);
  el.scrollIntoView(); if (!el.hasAttribute('tabindex')) el.tabIndex = -1; el.focus({ preventScroll: true });
});
// Back returns to where the page was left: the list of places elsewhere, not the top of the page.
const leftAt = new Map();
if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
// A research page is another document (22 December 2026): Back from one loaded this page afresh, at its top with the sheet
// shut. The link followed and its sheet are kept with this entry in the browser's history, and found again on the way back,
// for the few seconds the page is still filling in, or until the reader does something.
function keepLeft(a) { const sec = a.closest('.sec.open'); try { history.replaceState({ ...history.state, left: { href: a.getAttribute('href'), sec: sec ? sec.dataset.sec : '' } }, ''); } catch (e) { /* Back then opens at the top */ } }
function returnToLeft() {
  const left = (history.state || {}).left, nav = typeof performance !== 'undefined' && performance.getEntriesByType ? performance.getEntriesByType('navigation')[0] : null;
  if (!left || !nav || nav.type !== 'back_forward') return;
  let tries = 0, timer = 0; const stop = () => { clearInterval(timer); for (const ev of ['wheel', 'touchstart', 'keydown', 'pointerdown']) window.removeEventListener(ev, stop); };
  for (const ev of ['wheel', 'touchstart', 'keydown', 'pointerdown']) window.addEventListener(ev, stop, { passive: true });
  timer = setInterval(() => { if (++tries > 12) { stop(); return; }
    const sec = left.sec && app.querySelector(`section.sec[data-sec="${CSS.escape(left.sec)}"]`); if (sec && !sec.classList.contains('open')) openSec(sec);
    const a = [...app.querySelectorAll('.labx a[href], .found a[href]')].find(x => x.getAttribute('href') === left.href); if (!a) return;
    if (tries === 1 || document.activeElement !== a) a.focus({ preventScroll: true }); a.scrollIntoView({ block: 'center' }); }, 250);
}
// The fold over a visitor's data, and the tested section's, stay as they were left when the page is drawn again (a
// details' toggle does not bubble).
document.addEventListener('toggle', e => { if (e.target && e.target.id === 'your-data') dataOpen = e.target.open;
  if (e.target && e.target.id === 'tested-fold') testedOpen = e.target.open;
  if (e.target && e.target.id === 'nx-all') nxAllOpen = e.target.open; }, true);
// A plan's choices, and a shared list, are after the #: an address typed or pasted over this one is drawn.
window.addEventListener('hashchange', () => { if (route && (route.view === 'plan' || route.view === 'saved' || route.point || /^#point=/.test(location.hash))) draw({ focus: true }); });
window.addEventListener('popstate', () => { const at = leftAt.get(location.pathname + location.search) || { y: 0 };
  draw({ focus: true, y: at.y });
  // A keyboard comes back to the link it followed, so the next Tab goes on from there.
  const from = at.href && [...app.querySelectorAll('a[href]')].find(x => x.getAttribute('href') === at.href);
  if (from) from.focus({ preventScroll: true }); });

// For the build (scripts/prerender_preview.js runs this file in Node): the opening and each place's page as this
// script draws them, at the moment the forecast was issued. The build writes them into the pages, so a page has its
// answer before this script runs, and for a reader or a crawler without scripts. files: the place's own file and
// its overflows upstream, which the page would otherwise fetch.
window.PVBuilt = {
  load(data, hero, figs, rivers) { DATA = P.prepare(data, now()); HERO = hero || {}; FIGS = figs || null; RIVERS = rivers || null; },
  home(over) { route = { screen: 'find', view: '', day: null, q: '', area: '', ...over }; return homeHtml(); },
  // Plan's results for a plan (the tests': tests/site_preview_days_near_plan_area.test.cjs); the build does not call it.
  // waters: water/index.json as read (the tests': tests/site_preview_plan_sea.test.cjs), else the beaches wait for it.
  plan(p, waters) { PLAN = { ...PLAN_DEFAULT, ...p }; route = { screen: 'find', view: 'plan', day: PLAN.day, q: '', area: '' };
    if (waters) WATERS = outsideDoc(waters); return planResultsHtml(); },
  // Saved's beaches side by side (the tests': tests/site_preview_beach_compare.test.cjs); the build does not call it.
  compare(day, waters, beaches) { WATERS = waters; BEACHES = beaches; route = { screen: 'find', view: 'saved', day, q: '', area: '' }; return beachCompareHtml(day); },
  answer: () => nxPlanAnswer(),   // the same plan's suggestion, for the tests (tests/site_preview_plan_no_boats.test.cjs)
  // Home's search results for some words, with the towns and waters as read (tests/site_preview_seaside_and_scotland.test.cjs).
  search(q, places, waters, rivers) { if (rivers) RIVER_LIST = rivers; PLACES = places; WATERS = outsideDoc(waters); route = { screen: 'find', view: '', day: null, q, area: '' }; return homeResults(); },
  place(id, files) { route = { screen: 'place', id, day: null }; details.set(id, files || { detail: null, up: null }); return placeHtml(); },
};

// Coming back (returning.js): what it may read and do here.
if (window.PVReturn) window.PVReturn.init({ P, data: () => DATA, now, spot: spotOf, saved: savedIds, add: id => setLists(addToList(LISTS, shownList(LISTS).id, id)), note: noteMorning,
  link, route: () => route, draw, when: setWhen, share: (id, day, hour, said) => { const s = spotOf(id); if (s) shareSwim(s, day, hour, said); }, count: (e, id) => countAction(e, id), alertsChanged: () => { alertsOn = null; } });

if (J) J.init({ now, spot: spotOf, fit: fitSaid, watch: (id, day) => (window.PVReturn ? window.PVReturn.watchOf(id, day) : null) });

// As the site's own pages they are kept for the water's edge as the app's are, by the site's worker (sw.js), unless
// the offline copy has been turned off in this browser (the app's "Your data"). A preview starts no worker: it is
// kept only where the worker is already running.
if (!PREVIEW && 'serviceWorker' in navigator) { let off = false; try { off = localStorage.getItem('dipcast.offline') === 'off'; } catch (e) { off = false; }
  if (!off) startWorker(); }

(async function start() {
  try { const [data, hero, figs] = await Promise.all([loadJson('data/spots-lite.json'), loadJson('preview/hero-photos.json').catch(() => ({})),
      loadJson('data/research/figures.json').catch(() => null)]);   // what each figure was tested on: small, and in the built page, so read with the forecast
    DATA = P.prepare(data, now()); HERO = hero || {}; FIGS = figs;
    window.DATA = DATA; }   // journal.js names a swim's place from the forecast the page holds, by this name, as on the live page
  catch (e) {
    opened(); takePress(); if (window.PVEarly) window.PVEarly.on = false;
    saveEarly(false);
    // A page the build wrote keeps what it says, with a line on what it is: the forecast as at the build.
    if (app.hasAttribute && app.hasAttribute('data-built')) { const m = app.querySelector('main');
      if (m) m.insertAdjacentHTML('afterbegin', '<p class="notice" role="note"><b>The latest forecast could not be read.</b> This page shows the forecast as it was when the page was made. Check the connection and load it again.</p>');
      return; }
    app.innerHTML = `<header class="bar"><a class="brand" href="${HOME || './'}">SwimSignal</a></header><main id="main" class="home"><section class="opening"><h1>The forecast could not be read</h1><p class="lede">Check the connection and load the page again.${PREVIEW ? ` <a href="${classic()}">The current site</a> keeps a copy for offline use.` : ''}</p></section></main>`; return; }
  const again = takePress(), typing = !again && typingEarly(), q = document.getElementById('q'), words = q ? q.value : '';
  opened();
  draw({ first: true, typing }); saveEarly(true); syncSoon(); returnToLeft();
  const field = document.getElementById('q'); if (field && words && !route.view) { field.value = words; typed(words); }
  if (typing && window.innerWidth < 620) { const m = document.getElementById('main'); if (!m.classList.contains('searching')) countAction('search'); m.classList.add('searching'); fieldToTop(field); }   // as the focusin above
  pressAgain(again);
  window.setInterval(refreshGauge, 60000);
  document.addEventListener('visibilitychange', refreshGauge);
})();
})();
