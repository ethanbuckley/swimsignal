// Today's EA advice on a designated bathing water's page: a fold at the foot of the Environment Agency
// rating tile that loads the EA's own panel for the site, as the coverage page does for the coast.
//
// The EA's short-term advice against bathing, after a pollution incident or an algal bloom, never
// reaches spots.json: the EA's bathing-water service refuses the build's machines (since 28 Sep 2026),
// and its API sends no access-control-allow-origin, so this page cannot read it either (checked 4 Oct
// 2026). On 4 Oct 2026 two of the spots had an incident open: Frensham Great Pond (harmful algae, since
// 19 Jun) and Ham and Kingston (harmful algae, since 17 Aug). The EA offers a widget for other sites to
// embed (environment.data.gov.uk/bwq/widget): its own panel of today's advice, incidents included, in
// its own words. That is what opens here.
//
// The fold is closed when the page draws. Opening it loads the panel once per page view, from the
// reader's browser, in a sandboxed frame with scripts off (its links open a new tab) that sends no
// referrer. Nothing is kept. A page cannot read or style a frame from another site, so the panel keeps
// the EA's design and it cannot change the level. Nor can the page read the panel's height, so the frame's
// is fixed (index.html, details.ea-today): taller for a site with no rating yet, whose panel says so in
// two more lines, and on a narrow phone. It shows no issue time, and its cache-control lets a browser keep
// it for an hour: the line under it says so.
//
// A plain script, like evidence.js: in the page its names are globals (each begins eaToday or EA_TODAY,
// clear of the page's own and the other scripts'), and in Node the last lines export them
// (tests/site_eatoday.test.cjs).

const EA_TODAY_WIDGET = 'https://environment.data.gov.uk/bwq/widget/widget/widget1';
const EA_TODAY_SITE = /^uk[a-z0-9]+-\d{5}$/;   // an EA bathing-water id, as "ukj2310-11945"
const EA_TODAY_MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const eaTodayEsc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

// The EA's id for a spot: its own id without "bw-", or else the site= of its EA page's address. Null for
// a spot that is not a designated bathing water and for a point clicked on the map.
function eaTodayId(d) {
  if (!d || d.unlisted || !d.classification) return null;
  const own = typeof d.id === 'string' && d.id.startsWith('bw-') ? d.id.slice(3) : '';
  if (EA_TODAY_SITE.test(own)) return own;
  const m = /[?&]site=([^&#]*)/.exec(String(d.classification.url || ''));
  return m && EA_TODAY_SITE.test(m[1]) ? m[1] : null;
}
// The panel's address, without photo, map or rating history (the tile has the rating); null unless id is one.
function eaTodayUrl(id) {
  return typeof id === 'string' && EA_TODAY_SITE.test(id) ? `${EA_TODAY_WIDGET}?eu=${id}&history=false&m=false&p=false` : null;
}
// "4 Oct 2026, 16:45", in UK time whatever the reader's clock, as the coverage page writes it.
function eaTodayWhen(t) {
  const f = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' });
  const p = Object.fromEntries(f.formatToParts(new Date(t)).filter(x => x.type !== 'literal').map(x => [x.type, x.value]));
  return `${+p.day} ${EA_TODAY_MONTHS[p.month - 1]} ${p.year}, ${p.hour}:${p.minute}`;
}

// The EA's page for a site: its own address where the spot has one, or else the profile for the id.
const eaTodayPage = (url, id) => /^https:\/\//.test(url || '') ? url : `https://environment.data.gov.uk/bwq/profiles/profile.html?site=${id}`;
// The fold, closed, for the rating tile (facts in index.html); '' without an EA id. Until it is opened it
// holds a link to the EA's page; once opened, the line under the panel keeps that link, for a panel that
// does not load (offline, or a frame the browser blocks).
function eaTodayFold(d) {
  const id = eaTodayId(d);
  if (!id) return '';
  const page = eaTodayPage(d.classification.url, id);
  return `<details class="ea-today" id="ea-today" data-site="${id}" data-name="${eaTodayEsc(d.name)}" data-rated="${d.classification.class ? 'yes' : 'no'}"><summary>Today's EA advice</summary>`
    + `<p>Open <a href="${eaTodayEsc(page)}">the EA's page</a> for today's advice.</p></details>`;
}

// Official advice at a spot (spots.json `official`, newest first): lines a reviewer checked against the
// publisher's own record, written in by the build from data/advisories/ with no request
// (src/dipcast/official_advice.py). The block sits above the forecast's level, never changes it, and says
// so. Each line keeps its publisher, its start and a link, and says when the finder last checked it: a
// check that is old or could not read the source says "Not re-checked since", never nothing. No item, no
// block: the page then says what it said before ("Today's EA advice", above). The prerender runs this.
const EA_TODAY_STATES = new Set(['checked', 'stale', 'unverified', 'gone', 'changed']);
const eaTodayDay = iso => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || ''));
  return m && +m[2] >= 1 && +m[2] <= 12 ? `${+m[3]} ${EA_TODAY_MONTHS[m[2] - 1]} ${m[1]}` : null; };
// The items a page can show: a line, a publisher and a known state with a real day. Anything else is dropped.
const eaTodayNotices = d => (d && Array.isArray(d.official) ? d.official : [])
  .filter(o => o && typeof o.line === 'string' && o.line && typeof o.publisher === 'string' && o.publisher
    && EA_TODAY_STATES.has(o.state) && eaTodayDay(o.checked));
// Standing advice or a rule against swimming at a place, from its council, park authority or owner (spots.json
// `local_advice`, src/dipcast/local_advice.py), as one more item, after any official notice. It always counts as
// restricting swimming. What it is called keeps advice, a rule and an owner's request apart.
const EA_TODAY_LOCAL = { advice: ['local advice', 'Swimming is advised against here', 'Advised against'], restricted: ['local rule', 'Swimming is not permitted here without a sign that allows it', 'Not permitted'],
  request: ["owner's request", 'The owner has asked people not to swim here', 'Asked not to swim'],
  ask: ['local note', 'Ask before you swim here', 'Ask first'] };
function eaTodayLocal(d) {
  const a = d && d.local_advice;
  return a && EA_TODAY_LOCAL[a.kind] && [a.line, a.brief, a.by].every(x => typeof x === 'string' && x) && eaTodayDay(a.checked)
    ? { line: a.line, brief: a.brief, publisher: a.by, link: a.link, checked: a.checked, state: 'checked', restricts: true, local: a.kind, title: typeof a.title === 'string' ? a.title : '' } : null;
}
const eaTodayAdvice = d => { const a = eaTodayLocal(d); return a ? [...eaTodayNotices(d), a] : eaTodayNotices(d); };
function eaTodayChecked(o) {
  const day = eaTodayDay(o.checked);
  return o.state === 'checked' ? `Last checked ${day}.`
    : o.state === 'unverified' ? `Not re-checked since ${day}: the ${o.publisher} source could not be read.`
    : o.state === 'gone' ? `Not re-checked since ${day}: no longer in the ${o.publisher}'s open list; its end was not published.`
    : o.state === 'changed' ? `Not re-checked since ${day}: the ${o.publisher}'s record has changed since it was reviewed.`
    : `Not re-checked since ${day}.`;
}
// The sentence under the notices. An "ask first" note is SwimSignal's own wording, from what it did and did not find,
// so it is not called another's.
function eaTodaySep(d) {
  if (!eaTodayNotices(d).length && eaTodayLocal(d)?.local === 'ask') return 'The forecast below does not include this.';
  return `${eaTodayRestricts(d) ? `Follow this ${eaTodayWhat(d)} first` : 'Read this notice first'}. It is not SwimSignal's, and the forecast below does not include it.`;
}
function eaTodayOfficial(d) {
  const items = eaTodayAdvice(d);
  if (!items.length) return '';
  const r = eaTodayRestricts(d);   // "advice" and "follow" only for a notice its reviewer marked as restricting swimming
  return `<section class="notice official" id="official" aria-labelledby="official-h"><h2 id="official-h">${eaTodayEsc(eaTodayTitle(d))}</h2><ul>`
    + items.map(o => `<li><p class="o-line">${eaTodayEsc(o.line)}</p><p class="o-src">`
      + (/^https:\/\/[^\s"<>]+$/.test(o.link || '') ? `<a href="${eaTodayEsc(o.link)}">Open the ${eaTodayEsc(o.publisher)} page</a>. ` : '')
      + `${eaTodayEsc(eaTodayChecked(o))}</p></li>`).join('')
    + `</ul><p class="o-sep">${eaTodaySep(d)}</p></section>`;
}
// In the answer's coverage line, in place of "SwimSignal cannot see today's official advice here"
// when a reviewed notice shows above: what was checked and when, then where the latest is. '' without one.
const eaTodayShort = iso => (eaTodayDay(iso) || '').replace(/ \d{4}$/, '');
function eaTodayCover(d) {
  const items = eaTodayNotices(d);   // not local advice: it says nothing of today's official advice
  if (!items.length) return '';
  const o = items[0], what = items.length > 1 ? 'The notices above' : `The ${eaTodayEsc(o.publisher)}'s notice above`;
  const when = o.state === 'checked' ? `${items.length > 1 ? 'were' : 'was'} last checked ${eaTodayShort(o.checked)}`
    : `${items.length > 1 ? 'have' : 'has'} not been re-checked since ${eaTodayShort(o.checked)}`;
  const open = eaTodayLatest(d);
  return `${what} ${when}${open ? `. ${open}` : ''}`;
}
// Where the latest is, for a spot with a reviewed notice: the fold in its rating tile (eaTodayFold) at a
// bathing water, else the publisher's page. The Not known here tile says only this, as the answer has the rest.
function eaTodayLatest(d) {
  const o = eaTodayNotices(d)[0]; if (!o) return '';
  return eaTodayId(d) ? `Open <a href="#ea-today">today's EA advice</a> for the latest`
    : /^https:\/\/[^\s"<>]+$/.test(o.link || '') ? `Open <a href="${eaTodayEsc(o.link)}">the ${eaTodayEsc(o.publisher)} page</a> for the latest` : '';
}
// What to do, in place of the level's line ("Usual care: …", which read as leave to swim), while a reviewed
// notice shows: the notice comes first. "Follow" only for a notice its reviewer marked as restricting swimming
// (eaTodayRestricts); any other is to be read, in its own words above, not obeyed as a restriction it may not be.
// '' without one, and the level's own line stands.
const eaTodayAct = d => !eaTodayAdvice(d).length ? ''
  : eaTodayRestricts(d) ? `Follow the ${eaTodayNoun(d)} above first.` : 'Read the official notice above first.';
// Whether a spot's notices include one its reviewer marked as restricting swimming (`restricts: true`,
// src/dipcast/official_advice.py). What the pages leave out of counts, shared plans and suggestions, and put first,
// goes by this; what they show (the notice, its tag, the map's ring) goes by eaTodayAdvice, every notice. Only an
// explicit true counts: a notice without the field (a spots.json from before 28 Oct 2026) changes no selection.
const eaTodayRestricts = d => eaTodayAdvice(d).some(o => o.restricts === true);
// What the pages ask beside a notice's compact form, "Official: … . Follow it first": follow it only where it
// restricts swimming, else read it (the sites view, the organisers' page, the record, the comparison).
const eaTodayFirst = d => eaTodayRestricts(d) ? 'Follow it first' : 'Read the official notice first';
// The label a page puts before a notice's compact form: "Official advice" only where it restricts swimming.
// Local advice alone has its own name, since an estate is no authority and a rule is not advice.
const eaTodayNoun = d => { const a = !eaTodayNotices(d).length && eaTodayLocal(d);
  return a ? EA_TODAY_LOCAL[a.local][0] : eaTodayRestricts(d) ? 'official advice' : 'official notice'; };
const eaTodayLabel = d => { const n = eaTodayNoun(d); return n[0].toUpperCase() + n.slice(1); };
const eaTodayTitle = d => { const a = !eaTodayNotices(d).length && eaTodayLocal(d); return a ? a.title || EA_TODAY_LOCAL[a.local][1] : eaTodayLabel(d); };
// Two or three words for a narrow list, in place of a level.
const eaTodayMark = d => { const a = !eaTodayNotices(d).length && eaTodayLocal(d); return a ? EA_TODAY_LOCAL[a.local][2] : eaTodayLabel(d); };
const eaTodayWhat = d => eaTodayNoun(d).split(' ').pop();   // "advice", "rule", "request" or "notice"
// The word before the compact form in a line of text: "Official: …" or, for local advice alone, its own name.
const eaTodayLead = d => eaTodayNotices(d).length || !eaTodayLocal(d) ? 'Official' : eaTodayLabel(d);
// The compact form for the places a spot is one row among many: the list, Saved, Plan a swim's rows and
// the decision record. "EA advice against bathing (harmful algae) · since 19 Jun · checked 26 Oct", in a line of its own
// beside the level, never in it. One shared helper, so every surface says the same. '' without advice.
const eaTodayWho = p => p === 'Environment Agency' ? 'EA' : p;
function eaTodayBrief(d) {
  const items = eaTodayAdvice(d);
  if (!items.length) return '';
  const o = items[0];
  if (o.local) return `${o.brief} · checked ${eaTodayShort(o.checked)}`;
  const said = o.line.replace(/^[^:]*:\s*/, '').replace(/\s+since\s.*$/, '');   // the cause, "(harmful algae)", stays
  const since = eaTodayShort(o.since);
  return [`${eaTodayWho(o.publisher)} ${said}`, since ? `since ${since}` : '',
    o.state === 'checked' ? `checked ${eaTodayShort(o.checked)}` : `not re-checked since ${eaTodayShort(o.checked)}`,
    items.length > 1 ? `${items.length - 1} more` : ''].filter(Boolean).join(' · ');
}
const eaTodayTag = (d, el = 'span') => { const t = eaTodayBrief(d); return t ? `<${el} class="o-tag">${eaTodayEsc(t)}</${el}>` : ''; };
// The line under the level when there is official advice, so the two are not read as one.
const eaTodayApart = d => eaTodayAdvice(d).length ? `<p class="gaps o-apart">This level is SwimSignal's forecast. The ${eaTodayNoun(d)} above is separate.</p>` : '';

// Fills an opened fold with the EA's panel and the line under it; false if its site id is not one.
function eaTodayOpen(fold, nowMs) {
  const url = eaTodayUrl(fold.dataset.site);
  if (!url) return false;
  const frame = document.createElement('iframe');
  frame.src = url;
  frame.title = `Environment Agency: today's advice at ${fold.dataset.name}`;
  frame.setAttribute('sandbox', 'allow-popups allow-popups-to-escape-sandbox');   // its links open a new tab; no scripts
  frame.referrerPolicy = 'no-referrer';
  if (fold.dataset.rated === 'no') frame.className = 'unrated';   // "This newly-designated site does not have ...": a taller panel
  const note = document.createElement('p'), link = fold.querySelector('p a');
  const page = eaTodayPage(link && link.getAttribute('href'), fold.dataset.site);
  note.innerHTML = `The Environment Agency's own panel, loaded ${eaTodayWhen(nowMs)}. It shows no issue time, and browsers may keep it for up to an hour. No warning is not a water test. `
    + `If the panel does not show, open <a href="${eaTodayEsc(page)}">the EA's page</a>.`;
  fold.replaceChildren(fold.querySelector('summary'), frame, note);
  // Opened near the foot of a phone's screen, the panel would land below it: bring it into view.
  if (fold.scrollIntoView) fold.scrollIntoView({ block: 'nearest' });
  return true;
}

// One listener for the page, on the way down ('toggle' does not bubble), so it holds for every spot the
// page draws. A fold loads once: closed and opened again, it shows the same panel without a new request.
function eaTodayListen(root, now = () => Date.now()) {
  root.addEventListener('toggle', e => {
    const fold = e.target;
    if (fold && fold.classList && fold.classList.contains('ea-today') && fold.open && !fold.dataset.loaded) {
      fold.dataset.loaded = 'yes';
      eaTodayOpen(fold, now());
    }
  }, true);
}
if (typeof document === 'object' && document && typeof document.addEventListener === 'function') eaTodayListen(document);

if (typeof module === 'object' && module.exports) {
  module.exports = { EA_TODAY_WIDGET, EA_TODAY_SITE, eaTodayId, eaTodayUrl, eaTodayWhen, eaTodayPage, eaTodayFold, eaTodayOpen, eaTodayListen,
    eaTodayAdvice, eaTodayNotices, eaTodayLocal, eaTodayNoun, eaTodayTitle, eaTodayWhat, eaTodayMark, eaTodayLead, eaTodayRestricts, eaTodayFirst, eaTodayLabel, eaTodayChecked, eaTodayOfficial, eaTodaySep, eaTodayApart, eaTodayCover, eaTodayLatest, eaTodayAct, eaTodayBrief, eaTodayTag };
}
