// Quick notes on a visit, on a spot's page: what it was like today or yesterday. Ticks from a short
// list ("entry steps damaged", "car park closed", "very busy", "new warning sign"), a few words and one
// photo. Reviews describe the place; these describe a day, so every tick ends: how busy it was after a
// day, algae after a week, closures after two weeks, damage and signs after a month unless another swimmer
// says they are still so. Suspected pollution and algae are labelled as what one swimmer saw until the
// operator has verified them from a named source. Notes are ordered worst first, and a good one never sits above,
// or reads as cancelling, a warning: theirs or the forecast's.
//
// The service is the reviews Worker (reviews/, its notes at the end of src/index.js), and the build
// writes the notes still showing into reviews/index.json, under "visits". This script uses reviews.js's
// loader, photo shrinking and photo viewer, so it loads after it. Its names begin vn, visit or VISIT.
//
// "Today at the water" (docs/DESIGN.md): once the service says so (reviews/index.json, today_reports), the notes are
// read from it as they come (GET visits/now, which is never told which place), a line under the five days says what
// swimmers have warned of, and the form asks the part of the day and takes a thermometer's reading. The page gives them
// places of their own (#today-line, #today-slot): preview/app.js on a river or lake, water_tiles.py on a beach.
// In Node the last lines export the parts that need no page (tests/site_visits.test.cjs).

// The ticks. days, tone, confirm and waits must match reviews/src/rules.js (VISIT_KINDS); a test checks. A tick with
// `waits` is offered only once the Worker lists it (reviews/index.json, visit_kinds), so the page never offers one the
// deployed Worker would refuse.
// `today`: offered only with "Today at the water" on. `sea`: only at the sea. `seaSay`: its words there.
// ask: the form's words; say: the list's; sure: the list's once the operator has verified it.
const VISIT_KINDS = {
  pollution: { days: 3, tone: 'observation', ask: 'Water looked or smelled polluted', short: 'Looked or smelled polluted', say: 'Suspected pollution', sure: 'Pollution' },
  algae: { days: 7, tone: 'observation', ask: 'Scum or algae on the water', short: 'Scum or algae', say: 'Suspected algae', sure: 'Algae' },
  steps: { days: 30, tone: 'warning', confirm: true, ask: 'Entry steps or path damaged', say: 'Entry steps or path damaged' },
  access: { days: 14, tone: 'warning', confirm: true, ask: 'Way in closed or blocked', say: 'Way in closed or blocked' },
  rough: { days: 2, tone: 'warning', ask: 'Rough or fast water', say: 'Rough or fast water', seaSay: 'Big waves or strong current' },
  sign: { days: 30, tone: 'warning', confirm: true, ask: 'New warning sign', say: 'New warning sign' },
  'parking-closed': { days: 14, tone: 'info', confirm: true, ask: 'Car park closed', say: 'Car park closed' },
  'parking-full': { days: 1, tone: 'info', ask: 'Car park full', say: 'Car park full' },
  jellyfish: { days: 2, tone: 'warning', today: true, sea: true, ask: 'Jellyfish', say: 'Jellyfish' },
  shallow: { days: 2, tone: 'info', today: true, ask: 'Too shallow to swim', say: 'Too shallow to swim' },
  temp: { days: 1, tone: 'info', today: true, ask: 'Water temperature, \u00b0C', say: 'Temperature measured' },
  busy: { days: 1, tone: 'info', ask: 'Very busy', say: 'Very busy' },
  quiet: { days: 1, tone: 'info', ask: 'Quiet', say: 'Quiet' },
  clear: { days: 1, tone: 'good', ask: 'Water looked clear', short: 'Clear', say: 'Water looked clear' },
  good: { days: 1, tone: 'good', ask: 'Good swim, no problems', say: 'Good swim, no problems' },
  // The quick report (docs/DESIGN.md, "I swam here today"). `swam` is good news: it goes under the caveat, never in the
  // line under the five days, and is neither asked for nor shown where swimming is advised against. `top: false`: not
  // in that line either.
  swam: { days: 1, tone: 'good', today: true, ask: 'Swam', say: 'Swam' },
  paddled: { days: 1, tone: 'good', today: true, ask: 'Paddled', say: 'Paddled' },
  looked: { days: 1, tone: 'info', today: true, top: false, ask: 'Visited', say: 'Visited, did not get in' },
  murky: { days: 1, tone: 'info', today: true, ask: 'Water looked brown or murky', short: 'Brown or murky', say: 'Water looked brown or murky' },
  // Wildlife a swimmer saw (docs/DESIGN.md, "Wildlife notes from swimmers"): always read first, and it must say what.
  wildlife: { days: 7, tone: 'nature', waits: true, ask: 'Wildlife (say what in the words below)', say: 'Wildlife seen' },
};
const VISIT_TONES = { observation: 4, warning: 3, info: 2, good: 1, nature: 1 };
const VISIT_KEY = 'dipcast.visits', VISIT_CONFIRMED = 'dipcast.visits.confirmed';
const VISIT_LIMITS = { kinds: 6, text: 280 };
const VISIT_SHOW = 4;
// The form's questions with "Today at the water" on.
// First what most reports need (what you did, how it looked, the temperature); the rest folded.
const VISIT_GOT_IN = ['looked', 'paddled', 'swam'];
const VISIT_LOOK = ['clear', 'murky', 'algae', 'pollution', 'rough'];
const VISIT_GROUPS = [['Getting in', ['access', 'steps', 'sign', 'parking-closed', 'parking-full']],
  ['Also', ['jellyfish', 'shallow', 'busy', 'quiet', 'good', 'wildlife']]];
const VISIT_PARTS = [['morning', 0], ['afternoon', 12], ['evening', 17]];   // and the hour each starts (rules.js, DAY_PARTS)
const VISIT_REASONS = [['not-now', 'It is not like this any more'], ['not-about-spot', 'It is not about this spot'], ['rude', 'It is rude or hateful'],
  ['person', 'It shows or names someone'], ['spam', 'It is spam or advertising'], ['other', 'Something else']];
const VISIT_WEB = /https?:\/\/|www\.|\b[a-z0-9-]+\.(com|co\.uk|org|net|uk|io|ly)\b/i;
const VISIT_ICON = '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 21V4"/><path d="M5 4.5h12l-2.5 4 2.5 4H5"/></svg>';

const vnEsc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const vnAdd = (iso, n) => new Date(Date.parse(iso + 'T12:00:00Z') + n * 86400000).toISOString().slice(0, 10);
const vnLocal = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const vnDay = iso => new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
const vnWhen = (iso, today, part = '') => (iso === today ? (part ? `this ${part}` : 'today') : iso === vnAdd(today, -1) ? `yesterday${part ? ` ${part}` : ''}` : `on ${vnDay(iso)}`);
const vnPart = v => VISIT_PARTS.findIndex(([p]) => p === v.part);

// ------------------------------------------------------------------------------ no page needed

// The day a tick's days count from: the visit, or for one others can confirm, the last confirmation.
const visitFrom = (v, k) => (VISIT_KINDS[k].confirm && v.confirmed_on && v.confirmed_on > v.seen_on ? v.confirmed_on : v.seen_on);
// A note's ticks still showing on `today`, worst first; unknown ones (a newer list) left out.
function visitLive(v, today) {
  const kinds = Array.isArray(v.kinds) ? v.kinds.filter(k => Object.hasOwn(VISIT_KINDS, k)) : [];
  return kinds.filter(k => vnAdd(visitFrom(v, k), VISIT_KINDS[k].days) >= today)
    .sort((a, b) => VISIT_TONES[VISIT_KINDS[b].tone] - VISIT_TONES[VISIT_KINDS[a].tone]);
}
const visitTone = kinds => kinds.reduce((t, k) => (VISIT_TONES[VISIT_KINDS[k].tone] > VISIT_TONES[t] ? VISIT_KINDS[k].tone : t), kinds.length ? VISIT_KINDS[kinds[0]].tone : 'good');
// The last day a tick another swimmer can confirm is shown, or null when the note has none.
function visitLasts(v, live) {
  const ends = live.filter(k => VISIT_KINDS[k].confirm).map(k => vnAdd(visitFrom(v, k), VISIT_KINDS[k].days));
  return ends.length ? ends.reduce((a, b) => (b > a ? b : a)) : null;
}

// This browser's own notes, read back safely, as reviewsMine does for reviews.
function visitsMine(text) {
  let v; try { v = JSON.parse(text || '[]'); } catch (e) { return []; }
  return Array.isArray(v) ? v.filter(r => r && typeof r === 'object' && typeof r.id === 'string' && /^[0-9a-f]{20}$/.test(r.id)
    && typeof r.spot === 'string' && (r.gone === true || (typeof r.token === 'string' && typeof r.seen_on === 'string' && Array.isArray(r.kinds)))) : [];
}

// A spot's notes as the tile lists them: every one with a tick still showing, this browser's own that
// the site does not have yet among them, its deleted ones left out. Worst first: suspected pollution
// or algae, then hazards, then the rest, then good news; the same tone, the newest first. `confirmed`
// is what this browser has confirmed (id: the service's answer), shown before the site catches up.
function visitRows(entry, mine, spot, today, confirmed = {}) {
  const published = Array.isArray(entry) ? entry : [], ids = new Set(published.map(v => v.id));
  const own = mine.filter(v => v.spot === spot), gone = new Set(own.filter(v => v.gone).map(v => v.id));
  const keys = new Set(own.filter(v => !v.gone).map(v => v.id));
  const waiting = own.filter(v => !v.gone && !ids.has(v.id)).map(v => ({ ...v, waiting: true, mine: true }));
  return [...waiting, ...published.filter(v => !gone.has(v.id)).map(v => ({ ...v, ...(confirmed[v.id] || {}), mine: keys.has(v.id) }))]
    .map(v => ({ ...v, live: visitLive(v, today) })).filter(v => v.live.length)
    .sort((a, b) => VISIT_TONES[visitTone(b.live)] - VISIT_TONES[visitTone(a.live)]
      || String(b.confirmed_on || b.seen_on).localeCompare(String(a.confirmed_on || a.seen_on)) || vnPart(b) - vnPart(a) || String(b.id).localeCompare(String(a.id)));
}

// Where a good note needs a line above it, and the line: when the forecast or a note warns. A good
// visit is one swimmer's luck on one day; it never cancels a warning. [index into rows, words], or [-1, ''].
// The rows are worst first, so every note that warns is above the first good one, or is that one.
function visitCaveat(rows, spotWarns) {
  const at = rows.findIndex(v => v.live.some(k => VISIT_KINDS[k].tone === 'good'));
  const notesWarn = rows.some(v => v.live.some(k => VISIT_TONES[VISIT_KINDS[k].tone] >= VISIT_TONES.warning));
  if (at < 0 || !(notesWarn || spotWarns)) return [-1, ''];
  return [at, notesWarn && spotWarns ? 'A good visit does not cancel a warning: the forecast and the notes above still apply.'
    : notesWarn ? 'A good visit does not cancel the warnings above.' : 'A good visit does not change the forecast above.'];
}

// The first thing wrong with a draft, in the form's words, or ''.
function visitProblem(d) {
  if (!Array.isArray(d.kinds) || !d.kinds.length) return 'Tick at least one thing you found.';
  if (d.kinds.length > VISIT_LIMITS.kinds) return `Tick at most ${VISIT_LIMITS.kinds}.`;
  if (d.when !== 'today' && d.when !== 'yesterday') return 'Say whether you were here today or yesterday.';
  if ((d.text || '').length > VISIT_LIMITS.text) return `Keep it to ${VISIT_LIMITS.text} characters.`;
  if (VISIT_WEB.test(d.text || '')) return 'Leave out web addresses.';
  if (d.kinds.includes('wildlife') && !(d.text || '').trim()) return 'Say what wildlife you saw.';
  if (d.kinds.includes('wildlife') && d.kinds.length > 1) return 'Send wildlife as a note of its own: untick the others, or send them first.';
  if (d.kinds.includes('busy') && d.kinds.includes('quiet')) return 'Tick busy or quiet, not both.';
  if (d.kinds.filter(k => VISIT_GOT_IN.includes(k)).length > 1) return 'Tick one of visited, paddled or swam.';
  if (d.kinds.includes('clear') && d.kinds.includes('murky')) return 'Tick clear or murky, not both.';
  if (d.kinds.includes('pollution') && d.kinds.some(k => k === 'clear' || k === 'good')) return 'You ticked polluted water and good water. Keep the one that fits.';
  if (d.kinds.includes('temp') && !/^\d{1,2}([.,]\d)?$/.test((d.temp || '').trim())) return 'Give the temperature in °C, such as 6.5.';
  if (d.photo && !d.consent) return 'Tick the box to say the photo is yours to share.';
  return '';
}

// The ticks as the list words them: the operator's verification turns "Suspected algae" into "Algae".
const visitSay = (v, k, sea = false) => (k === 'temp' && typeof v.temp === 'number' ? `${v.temp} °C measured`
  : (v.verified && VISIT_KINDS[k].sure) || (sea && VISIT_KINDS[k].seaSay) || VISIT_KINDS[k].say);
const visitWords = (v, sea = false) => v.live.map(k => visitSay(v, k, sea)).join(' · ');

// Where swimming is advised against, no note may read as an invitation: its good ticks are left out, and a note of
// nothing else with them.
const visitAdvised = rows => rows.map(v => ({ ...v, live: v.live.filter(k => VISIT_KINDS[k].tone !== 'good') })).filter(v => v.live.length);

// What the line under the five days says: at most two things, a warning before anything else, each from the newest note
// that has it and how many notes agree. Never good news, which stays in the list under its caveat, and never this
// browser's own note while it waits. '' when there is nothing to say.
function visitTop(rows, today, sea = false) {
  const by = new Map(), newer = (a, b) => a.day > b.day || (a.day === b.day && vnPart(a.v) > vnPart(b.v));
  for (const v of rows) for (const k of v.waiting ? [] : v.live) {
    if (['good', 'nature'].includes(VISIT_KINDS[k].tone) || VISIT_KINDS[k].top === false) continue;
    const x = { v, k, day: visitFrom(v, k), n: 1 }, was = by.get(k);
    if (!was) by.set(k, x); else by.set(k, { ...(newer(x, was) ? x : was), n: was.n + 1 });
  }
  if (by.has('busy') && by.has('quiet')) by.delete(newer(by.get('quiet'), by.get('busy')) ? 'busy' : 'quiet');
  const tone = x => VISIT_TONES[VISIT_KINDS[x.k].tone], said = [...by.values()].sort((a, b) => tone(b) - tone(a) || b.day.localeCompare(a.day));
  const more = said.slice(2).filter(x => tone(x) >= VISIT_TONES.warning).length;
  return said.slice(0, 2).map(x => `<span class="td-one${tone(x) >= VISIT_TONES.warning ? ' td-warn' : ''}"><b>${visitSay(x.v, x.k, sea)}</b> `
    + `${vnWhen(x.day, today, x.day === x.v.seen_on ? x.v.part : '')}${x.n > 1 ? `, ${x.n} notes` : ''}.${x.v.gone ? ' A later note says not any more.' : ''}</span>`).join(' ')
    + (more ? ` <span class="td-one">And ${more} more warning${more === 1 ? '' : 's'}.</span>` : '');
}

// One note in the list. `today` for the dates; `iConfirmed` when this browser has confirmed it today.
function visitItem(v, today, { hidden = false, iConfirmed = false, iDenied = false, now = false, sea = false } = {}) {
  const lasts = visitLasts(v, v.live), seen = vnWhen(v.seen_on, today, v.part);
  const flag = !v.live.some(k => VISIT_KINDS[k].tone === 'observation') ? ''
    : v.verified ? `<p class="vn-flag">Verified: ${vnEsc(v.verified.replace(/\.+$/, ''))}.</p>`
    : '<p class="vn-flag">Not verified: what one swimmer saw, not a water test.</p>';
  const wild = v.live.includes('wildlife') ? '<p class="vn-flag">What one swimmer saw, not checked by a wildlife recorder.</p>' : '';
  const clear = v.live.includes('clear') ? '<p class="vn-flag">Clear water can still carry bacteria.</p>' : '';
  const gone = v.gone ? `<p class="vn-flag">${v.gone.n === 1 ? 'One swimmer says' : `${Number(v.gone.n)} swimmers say`} it is not like this any more${v.gone.n === 1 ? ',' : ', the last'} ${vnWhen(v.gone.on, today)}. The note stays until it is checked.</p>` : '';
  // Own notes the site does not have yet: published at once, or by the operator since (state from the
  // service), reach the page at the next update; the rest wait to be checked.
  const state = !v.waiting ? '' : v.state === 'published' || (v.published && v.state !== 'pending') ? (now ? 'published' : 'on this page at its next update') : 'waiting to be checked';
  const conf = v.confirmations ? `confirmed by ${v.confirmations} more swimmer${v.confirmations === 1 ? '' : 's'}, the last ${vnWhen(v.confirmed_on, today)}` : '';
  const meta = [v.mine ? 'Your note' : '', `Seen ${seen}`, conf, lasts && !v.waiting ? `shown until ${vnDay(lasts)} unless confirmed again` : '', state]
    .filter(Boolean).join(' · ');
  const p = !v.waiting && Array.isArray(v.photos) && v.photos[0];
  const pic = p ? `<ul class="rv-pics"><li><button type="button" class="rv-pic" data-photo="${vnEsc(v.id)}-0" data-w="${Number(p.w)}" data-h="${Number(p.h)}"`
    + ` aria-label="Photo with the note seen ${seen}"><img src="reviews/photos/${vnEsc(v.id)}-0-t.jpg" width="${Number(p.tw)}" height="${Number(p.th)}"`
    + ' alt="" loading="lazy" decoding="async"></button></li></ul>' : '';
  const canConfirm = !v.mine && !v.waiting && !iConfirmed && lasts && v.seen_on < today && v.confirmed_on !== today;
  const acts = v.mine ? `<button type="button" class="linkbtn small" data-vdelete="${vnEsc(v.id)}">Delete</button>`
    : v.waiting ? '' : (canConfirm ? `<button type="button" class="linkbtn small" data-confirm="${vnEsc(v.id)}">Still like this</button> · ` : '')
      + (now && lasts && !iDenied && !iConfirmed ? `<button type="button" class="linkbtn small" data-over="${vnEsc(v.id)}">Not any more</button> · ` : '')
      + (iConfirmed ? '<span>You said it is still like this.</span> · ' : '')
      + `<button type="button" class="linkbtn small" data-vreport="${vnEsc(v.id)}">Report</button>`;
  return `<li class="rv vn vn-${visitTone(v.live)}"${hidden ? ' hidden' : ''} data-id="${vnEsc(v.id)}"><p class="rv-v">${visitWords(v, sea)}</p>${flag}${clear}${gone}${wild}`
    + `<p class="rv-meta">${meta}</p>${v.text ? `<p class="rv-text">${vnEsc(v.text)}</p>` : ''}${pic}`
    + (acts ? `<div class="rv-acts">${acts}</div>` : '') + '</li>';
}

// Forget own notes that have ended, and deleted ones once the site has dropped them too.
function visitsTidy(mine, index, today) {
  const live = new Set(Object.values((index && index.visits) || {}).flat().map(v => v.id));
  return mine.filter(v => (v.gone ? live.has(v.id) : visitLive(v, today).length > 0));
}

// Nothing for the tile to list: no note showing, this browser's own waiting ones counted, and the
// notes up to date (a file that could not be updated says so in a tile of its own).
const visitsEmpty = (index, spot, mine, today) => Boolean(index) && index.complete !== false
  && !visitRows((index.visits || {})[spot], mine, spot, today).length;

// ------------------------------------------------------------------------------ the page

let visitTurn = 0, visitLinked = false, visitHere = null;   // the place drawn: { sec, d, data }
const visitSent = new Map();   // places a report has gone from since the page was opened: { swam, seenOn, time, logged }
const visitAsked = new Map();
const visitsNow = () => { try { return visitsMine(localStorage.getItem(VISIT_KEY)); } catch (e) { return []; } };
const visitsKeep = list => { try { localStorage.setItem(VISIT_KEY, JSON.stringify(list.slice(-100))); return true; } catch (e) { return false; } };
function visitsConfirmed() {
  try { const v = JSON.parse(localStorage.getItem(VISIT_CONFIRMED) || '{}'); return v && typeof v === 'object' && !Array.isArray(v) ? v : {}; } catch (e) { return {}; }
}
// "Today at the water": on, whether swimming is advised against here, and what this browser has said is over.
const visitToday = data => Boolean(data && data.today_reports === true && data.submit);
const visitRestricted = d => d.restricted === true || (typeof eaTodayRestricts === 'function' && eaTodayRestricts(d));
const visitDenied = new Set();
let visitFresh = null;   // { at, notes }: the service's own list, by place, and when it was read; notes null if it did not answer
// The notes as the service has them now, in place of those of the site's last build. If it does not answer, the
// build's stand, and the page says when they are from.
async function visitsRead(data, again = false) {
  if (!visitToday(data)) return data;
  if (again || !visitFresh || Date.now() - visitFresh.at > 60000) {
    let list = null;
    try { const res = await fetch(data.submit + 'visits/now', { cache: again ? 'reload' : 'default', credentials: 'omit', signal: AbortSignal.timeout(6000) });
      if (res.ok) list = (await res.json()).visits; } catch (e) { /* the build's notes stand */ }
    visitFresh = { at: Date.now(), notes: Array.isArray(list) ? visitsBySpot(list, data) : null };
  }
  return visitFresh.notes ? { ...data, visits: visitFresh.notes, complete: true, late: false } : { ...data, late: true };
}
// The service's list by place. A photo is shown only once the build has brought it to the site.
function visitsBySpot(list, data) {
  const pics = new Map(Object.values(data.visits || {}).flat().map(v => [v.id, v.photos])), out = Object.create(null);
  for (const v of list) {
    if (!v || !/^[0-9a-f]{20}$/.test(v.id) || !/^[A-Za-z0-9_-]{1,80}$/.test(v.spot) || !Array.isArray(v.kinds) || !/^\d{4}-\d{2}-\d{2}$/.test(v.seen_on)) continue;
    (out[v.spot] || (out[v.spot] = [])).push({ ...v, verified: String(v.verified || ''), photos: pics.get(v.id) || [] });
  }
  return out;
}
// The line under the five days: what swimmers have warned of or noted today. With no note there is no line: the section
// below asks for one, once (29 December 2026). Nobody is asked where swimming is advised against.
function drawTodayLine(d, data, rows) {
  const line = document.getElementById('today-line'); if (!line) return;
  const said = visitTop(rows, vnLocal(), d.sea), n = rows.filter(v => !v.waiting).length;
  const read = n ? `<button type="button" class="linkbtn" data-today="read">${n === 1 ? 'Read the note' : `Read ${n} notes`}</button>` : '';
  const write = !n || visitRestricted(d) || visitSent.has(d.id) ? '' : `<button type="button" class="linkbtn" data-today="write">Add yours</button>`;
  line.innerHTML = (said ? `<p><span class="td-k">People say</span> ${said} <span class="td-not">Not checked.</span></p>` : '') + (read || write ? `<p class="td-acts">${read}${write}</p>` : '');
  line.onclick = e => { const b = e.target.closest('[data-today]'), sec = document.getElementById('visits'); if (!b || !sec) return;
    if (b.dataset.today === 'write') { if (!sec.querySelector('#vn-form')) visitOpenForm(sec, d, data); sec.querySelector('#vn-form').scrollIntoView({ block: 'start' }); }
    else { sec.scrollIntoView({ block: 'start' }); sec.focus({ preventScroll: true }); } };
}

const vnPost = (data, path, body) => fetch(data.submit + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

// Does the spot's own forecast warn? Then a good note says it changes nothing (levels.js).
const visitSpotWarns = d => typeof level === 'function' && typeof rank === 'function'
  && (rank(level(d)) >= 1 || (typeof advisedAgainst === 'function' && advisedAgainst(d)));

// Called with mountReviews each time the page draws a spot (index.html, render): a tile before the
// reviews. Nothing while the file loads, nothing if reviews are off, nothing if another spot opened.
async function mountVisits(d) {
  const turn = ++visitTurn;
  if (typeof reviewable !== 'function' || !reviewable(d)) return;
  const data = await visitsRead(await reviewsLoad());
  if (turn !== visitTurn || !data || !data.on || !data.submit) return;
  const slot = visitToday(data) && document.getElementById('today-slot');
  const after = slot || document.querySelector('#result .stack #guide')
    || document.querySelector('#result .stack .tiles');   // after the practical guide (guide.js), or at the end of a phone's "At the water" (index.html, phoneFolds)
  if (!after || document.getElementById('visits')) return;
  const today = vnLocal(), mine = visitsNow(), tidy = visitsTidy(mine, data, today);
  if (tidy.length < mine.length) visitsKeep(tidy);
  // No notes: a line in the shared "Know this spot?" tile (guide.js), whose button opens this tile's form.
  if (!slot && visitsEmpty(data, d.id, visitsNow(), today) && typeof knowAdd === 'function' && knowAdd('visits', d, () => {
    const s = visitSection(); if (!document.getElementById('visits') && knowOpen('visits', s)) { drawVisits(s, d, data); visitOpenForm(s, d, data); } })) return;
  const sec = visitSection();
  const reviews = document.getElementById('reviews');
  if (slot) slot.replaceChildren(sec);
  else if (reviews && !reviewsOwn()) reviews.before(sec); else (reviews || after).after(sec);   // after the reviews where they have a part of their own (reviews.js)
  drawVisits(sec, d, data);
  // A link ending #report (sent to a swimming group) opens the form, once.
  if (!visitLinked && location.hash === '#report') {
    visitLinked = true;
    visitOpenForm(sec, d, data);
    const show = () => sec.isConnected && sec.querySelector('#vn-write').scrollIntoView({ block: 'start' });
    show(); setTimeout(show, 600);   // again once the parts above it have drawn
  }
  // Own notes the site does not have yet: still waiting, published since, or turned down.
  const want = visitRows((data.visits || {})[d.id], visitsNow(), d.id, today).filter(v => v.waiting && !visitAsked.has(v.id)).map(v => v.id).slice(0, 20);
  if (!want.length) return;
  let out = {};
  try { const res = await vnPost(data, 'visits/status', { ids: want }); if (res.ok) out = await res.json(); } catch (e) { /* asked again next visit */ }
  for (const id of want) if (['pending', 'published', 'gone'].includes(out[id])) visitAsked.set(id, out[id]);
  if (turn !== visitTurn || !sec.isConnected) return;
  const gone = new Set(want.filter(id => visitAsked.get(id) === 'gone'));
  if (gone.size) visitsKeep(visitsNow().map(v => (gone.has(v.id) ? { id: v.id, spot: v.spot, gone: true } : v)));
  drawVisits(sec, d, data, gone.size ? 'A note you sent was not published, or has since been removed.' : '');
}

// ---- one way in: "I was here" (31 December 2026, docs/DESIGN.md)
// The button near the top of a place's page was "Log a swim", for a swimmer alone, and the report others can read was
// far below. Where a report can be sent, that button asks which. Nothing is shared unless the swimmer chooses it.
// Run again whenever the redesign draws the page afresh with this part kept (preview/app.js, mountSwimmers).
function visitTopButton() {
  if (!visitHere || !visitToday(visitHere.data)) return;
  const { d, data } = visitHere, advised = visitRestricted(d);
  const a = document.querySelector('.pn-actions [data-to="yourswims"], .pn-actions [data-do="swamhere"]');
  if (!a || !visitHere.sec.isConnected || advised || !visitOffered(data).some(([k]) => k === 'swam')) return;
  a.dataset.do = 'swamhere'; delete a.dataset.to;
  const words = a.querySelector('span'); if (words) words.textContent = 'I was here';
  a.onclick = e => { e.preventDefault(); e.stopPropagation(); visitChoose(a); };
}
function visitChoose(from) {
  const at = visitHere; if (!at) return;
  document.getElementById('vn-choose')?.remove();
  const box = document.createElement('dialog');
  box.id = 'vn-choose'; box.className = 'vn-choose'; box.setAttribute('aria-labelledby', 'vn-choose-h');
  const again = visitSent.has(at.d.id);
  box.innerHTML = '<h2 id="vn-choose-h">You were here</h2>'
    + (again ? '' : '<button type="button" class="btn primary" data-pick="tell">Tell others what you saw</button>')
    + '<button type="button" class="btn" data-pick="log">Just log my swim</button>'
    + '<p class="t-key">Your log stays on this device. A report is shown to everyone, with no name.</p>'
    + '<button type="button" class="linkbtn" data-pick="">Cancel</button>';
  if (visitSpotWarns(at.d)) box.querySelector('.btn.primary')?.classList.remove('primary');
  box.addEventListener('click', e => {
    const b = e.target.closest('[data-pick]'); if (!b && e.target !== box) return;
    const pick = b ? b.dataset.pick : '';
    box.close(); box.remove();
    if (pick === 'log') document.getElementById('swam')?.click();
    else if (pick) visitReportHere('');   // the form asks what they did: nothing is filled in for them
    else from.focus();
  });
  box.addEventListener('cancel', () => box.remove());
  document.body.append(box); box.showModal();
}
// The report form, opened from elsewhere on the page. when: 'yesterday' for a swim logged as yesterday's.
function visitReportHere(got, when = '') {
  const at = visitHere; if (!at || !at.sec.isConnected) return;
  if (!at.sec.querySelector('#vn-form')) visitOpenForm(at.sec, at.d, at.data, got);
  const radio = when && at.sec.querySelector(`input[name=when][value="${when}"]`); if (radio) radio.checked = true;
  at.sec.querySelector('#vn-form').scrollIntoView({ block: 'start' });
}
const visitSwimLogged = (spot, day) => typeof journalNow === 'function' && journalNow().some(e => e.id === spot && e.date === day);
function visitKeepSwim(sec, d, data) {
  const sent = visitSent.get(d.id); if (!sent) return;
  const today = vnLocal(), issued = typeof DATA !== 'undefined' && DATA ? DATA.generated_at : '';
  const entry = journalNew(d, { date: sent.seenOn, time: '', minutes: '', note: '' },
    typeof journalSeen === 'function' ? journalSeen(d, sent.seenOn, today, issued, '') : null);
  const ok = !journalProblem({ date: sent.seenOn }, today, journalNow().length) && journalKeep([...journalNow(), entry]);
  sent.logged = ok;
  drawVisits(sec, d, data, ok ? '' : 'Your swim log could not take it: this browser is not keeping site data, or the log is full.');
  sec.querySelector('#vn-write').scrollIntoView({ block: 'center' });
}
// A swim just kept in the log, today's or yesterday's: offer to tell others. A new report: nothing of the log goes with it.
if (typeof document !== 'undefined' && document.addEventListener) document.addEventListener('jn-kept', () => setTimeout(() => {
  const at = visitHere, msg = document.getElementById('swam-msg');
  if (!at || !msg || visitSent.has(at.d.id) || !visitToday(at.data) || visitRestricted(at.d) || !visitOffered(at.data).some(([k]) => k === 'swam')) return;
  const e = journalNow().filter(x => x.id === at.d.id).sort((a, b) => String(b.at).localeCompare(String(a.at)))[0];
  const today = vnLocal(); if (!e || (e.date !== today && e.date !== vnAdd(today, -1))) return;
  const b = document.createElement('button'); b.type = 'button'; b.className = 'btn'; b.textContent = 'Tell other swimmers';
  b.onclick = () => visitReportHere('swam', e.date === today ? '' : 'yesterday');
  msg.append(document.createElement('br'), b);
}), true);

function visitSection() {
  const sec = document.createElement('section');
  sec.className = 'tile rv-tile'; sec.id = 'visits'; sec.tabIndex = -1; sec.setAttribute('aria-labelledby', 'vn-h');
  return sec;
}

function drawVisits(sec, d, data, say = '') {
  if (!sec.isConnected) return;
  const today = vnLocal(), confirmed = visitsConfirmed();
  const mineConfirmed = Object.fromEntries(Object.entries(confirmed).filter(([, c]) => c && c.on === today)
    .map(([id, c]) => [id, { confirmed_on: c.on, confirmations: Number(c.confirmations) || 0 }]));
  const now = visitToday(data), advised = now && visitRestricted(d);
  let rows = visitRows((data.visits || {})[d.id], visitsNow(), d.id, today, mineConfirmed)
    .map(v => (v.waiting ? { ...v, state: visitAsked.get(v.id) } : v));
  if (advised) rows = visitAdvised(rows);
  if (now) drawTodayLine(d, data, rows);
  const [caveatAt, caveat] = visitCaveat(rows, visitSpotWarns(d));
  let h = now ? '<h2 id="vn-h">Today at the water</h2>' : `<h2 class="t-lab" id="vn-h">${VISIT_ICON}<span>Recent visits</span></h2>`;
  h += `<p class="t-say">${advised ? 'Swimming is advised against here. Read the official advice first. ' : ''}${rows.length ? 'What people found here in the last few days, the warnings first.' : `No notes from the last few days.${now ? ' That does not mean there is nothing to look out for.' : ''}`}`
    + `${data.late ? ` Newer notes could not be read just now. These are from ${new Date(data.generated_at).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}.` : ''}${data.complete === false ? ' The notes could not be updated this time, so the newest may be missing.' : ''}</p>`;
  if (rows.length) {
    h += '<ol class="rv-list">' + rows.map((v, i) => (i === caveatAt ? `<li class="vn-caveat"${i >= VISIT_SHOW ? ' hidden' : ''}>${caveat}</li>` : '')
      + visitItem(v, today, { hidden: i >= VISIT_SHOW, iConfirmed: Boolean(mineConfirmed[v.id]), iDenied: visitDenied.has(v.id), now, sea: d.sea })).join('') + '</ol>'
      + (rows.length > VISIT_SHOW ? `<button type="button" class="btn quiet" id="vn-all" aria-expanded="false">Show all ${rows.length}</button>` : '');
  }
  const sent = now && visitSent.get(d.id);
  h += `<div class="rv-write" id="vn-write">${say ? `<p class="rv-said" id="vn-said" tabindex="-1">${say}</p>` : ''}`
    // A report has just gone: the buttons stay away until the page is opened again, or it reads as if nothing was sent.
    + (sent ? (sent.swam && !sent.logged && typeof journalNew === 'function' ? '<button type="button" class="btn" id="vn-keep">Also keep this swim in my log</button><p class="t-key">Your log stays on this device.</p>' : sent.logged ? '<p class="t-key">Kept in your swim log, only on this device.</p>' : '')
    : (now && !advised && visitOffered(data).some(([k]) => k === 'swam')
      // Where the forecast warns, the button is not filled: nothing here may urge a swim.
      ? `<div class="rv-send"><button type="button" class="btn${visitSpotWarns(d) ? '' : ' primary'}" id="vn-open">I was here today</button></div>`
      : `<button type="button" class="btn${advised ? '' : ' primary'}" id="vn-open">Say what it's like today</button>`)
    + '<p class="t-key">Most notes end after a few days; closures after two weeks, damage and signs after a month.</p>') + '</div>'
    + '<details class="t-more"><summary><span class="sr">Recent visits: what this means</span></summary><p>People say what they found on the day: '
    + 'getting in, parking, how busy it was, what the water looked like. Each thing ends by itself: how busy it was after a day, algae after a week, '
    + 'closures after two weeks, damage and signs after a month, unless another swimmer confirms it is still so. A note of pollution or algae is what one swimmer '
    + 'saw, not a test, until the site verifies it from an official source, which it names. Notes do not change the forecast, and a good one does not cancel a warning. '
    + 'Notes of ticks alone appear without being read first; words, photos and wildlife are checked. A wildlife note is what one swimmer saw, not a recorder\'s check.</p></details>';
  sec.innerHTML = h;
  visitHere = { sec, d, data };
  if (now) visitTopButton();
  sec.onclick = e => visitClick(e, sec, d, data);
}

function visitClick(e, sec, d, data) {
  const t = e.target.closest('button'); if (!t || !sec.contains(t)) return;
  if (t.id === 'vn-all') { reviewRest(sec.querySelectorAll('.rv-list > [hidden]'), t); return; }
  if (t.id === 'vn-keep') return visitKeepSwim(sec, d, data);
  if (t.id === 'vn-open' || t.dataset.got) return visitOpenForm(sec, d, data, t.dataset.got || '');
  if (t.classList.contains('rv-pic') && typeof reviewShow === 'function') return reviewShow(t);
  if (t.dataset.confirm) return visitConfirm(t, sec, d, data);
  if (t.dataset.over) return visitOver(t, sec, d, data);
  if (t.dataset.vreport) return visitReportForm(t, data);
  if (t.dataset.vdelete) {
    const p = t.parentElement;
    p.innerHTML = `<span class="rv-sure">Delete your note?</span> <button type="button" class="linkbtn small" data-vsure="${vnEsc(t.dataset.vdelete)}">Delete it</button> <button type="button" class="linkbtn small" data-vkeep="1">Keep it</button>`;
    p.querySelector('[data-vsure]').focus();
    return;
  }
  if (t.dataset.vkeep) return drawVisits(sec, d, data);
  if (t.dataset.vsure) return visitDelete(t, sec, d, data);
}

async function visitConfirm(t, sec, d, data) {
  t.disabled = true;
  const id = t.dataset.confirm, say = msg => { const p = t.closest('.rv-acts'); if (p) p.textContent = msg; };
  let res;
  try { res = await vnPost(data, 'visits/confirm', { id }); } catch (e) { return say('It could not be sent: check your connection and try again.'); }
  if (!res.ok) return say(res.status === 404 ? 'That note has ended.' : 'It could not be sent just now. Try again later.');
  const out = await res.json(), all = visitsConfirmed();
  all[id] = { on: vnLocal(), confirmations: out.confirmations };
  // Kept for today only: the site has the confirmation itself at its next update.
  try { localStorage.setItem(VISIT_CONFIRMED, JSON.stringify(Object.fromEntries(Object.entries(all).filter(([, c]) => c && c.on === vnLocal())))); } catch (e) { /* shown for this visit */ }
  drawVisits(sec, d, data, 'Thanks. That note now shows for longer.');
}

// "Not any more": counted beside the note and put in the operator's queue. The note stays until the operator takes it down.
async function visitOver(t, sec, d, data) {
  t.disabled = true;
  let ok = false;
  try { ok = (await vnPost(data, 'visits/report', { id: t.dataset.over, reason: 'not-now' })).ok; } catch (e) { ok = false; }
  if (!ok) { const p = t.closest('.rv-acts'); if (p) p.textContent = 'It could not be sent just now. Try again later.'; return; }
  visitDenied.add(t.dataset.over);
  drawVisits(sec, d, await visitsRead(data, true), 'Thanks. The note now says so, and stays until it is checked.');
  document.getElementById('vn-said')?.focus();
}

async function visitDelete(t, sec, d, data) {
  const mine = visitsNow(), v = mine.find(x => x.id === t.dataset.vsure); if (!v) return;
  t.disabled = true;
  const say = msg => { const p = t.closest('.rv-acts'); if (p) p.textContent = msg; };
  try {
    const res = await vnPost(data, 'visits/delete', { id: v.id, token: v.token });
    if (!res.ok) return say(res.status === 403 ? 'The service did not accept this browser\'s key. Email hello@swimsignal.co.uk to have it deleted.' : 'It could not be deleted just now. Try again later.');
  } catch (e) { return say('It could not be deleted: check your connection and try again.'); }
  visitsKeep(mine.map(x => (x.id === v.id ? { id: v.id, spot: v.spot, gone: true } : x)));
  const now = visitToday(data);
  drawVisits(sec, d, now ? await visitsRead(data, true) : data, now ? 'Your note is deleted.' : 'Your note is deleted. It leaves the site at its next update, within a few hours.');
  document.getElementById('vn-said')?.focus();
}

function visitReportForm(t, data) {
  const p = t.parentElement, id = t.dataset.vreport, sel = `vn-why-${id}`;
  p.innerHTML = `<form class="rv-report"><label class="rv-q" for="${sel}">What is wrong with it?</label><select id="${sel}">`
    + VISIT_REASONS.map(([v, l]) => `<option value="${v}">${l}</option>`).join('') + '</select>'
    + '<span class="rv-send"><button type="submit" class="btn">Send report</button><button type="button" class="btn" data-vkeep="1">Cancel</button></span></form>';
  const f = p.querySelector('form'); f.querySelector('select').focus();
  f.onsubmit = async e => {
    e.preventDefault(); f.querySelector('[type=submit]').disabled = true;
    let ok = false;
    try { ok = (await vnPost(data, 'visits/report', { id, reason: f.querySelector('select').value })).ok; } catch (err) { ok = false; }
    p.textContent = ok ? 'Thanks. The note will be checked. It stays up until then.' : 'The report could not be sent. Email hello@swimsignal.co.uk instead.';
  };
}

// ------------------------------------------------------------------------------ writing one

// The ticks this page may offer: those the deployed Worker takes (visit_kinds; a file from before the list offers
// none that waits).
const visitOffered = data => Object.entries(VISIT_KINDS).filter(([id, k]) => !(k.waits || k.today) || (Array.isArray(data && data.visit_kinds) && data.visit_kinds.includes(id)));

// The parts of today that have begun, the one now on first.
const visitWhens = hour => VISIT_PARTS.filter(([, from]) => hour >= from).reverse().map(([p]) => [p, `This ${p}`]);
function visitFormHtml(data, { sea = false, advised = false, got = '', hour = new Date().getHours() } = {}) {
  const now = visitToday(data), offered = visitOffered(data).filter(([, k]) => !now || ((sea || !k.sea) && !(advised && k.tone === 'good')));
  const box = ([id, k], words) => `<label><input type="checkbox" name="kind" value="${id}"><span>${words || (sea && k.seaSay) || k.ask}</span></label>`;
  const pick = ids => ids.map(id => offered.find(([o]) => o === id)).filter(Boolean);
  const set = (q, inside, cls = '') => `<fieldset${cls}><legend class="rv-q">${q}</legend>${inside}</fieldset>`;
  const chips = list => `<div class="rv-choice vn-kinds">${list}</div>`;
  const whens = now ? visitWhens(hour) : [['today', 'Today']];
  const when = set('When were you here?', '<div class="rv-choice">'
    + whens.map(([w, l], i) => `<label><input type="radio" name="when" value="${w}"${i ? '' : ' checked'}><span>${l}</span></label>`).join('') + '<label><input type="radio" name="when" value="yesterday"><span>Yesterday</span></label></div>');
  const pollution = '<p class="rv-hint vn-pol" id="vn-pol" hidden>If you think the water is polluted, tell the Environment Agency on <a href="tel:0800807060">0800 80 70 60</a>, '
    + 'or in Wales Natural Resources Wales on <a href="tel:03000653000">0300 065 3000</a>. Both answer at any hour. Here your note shows as what you saw, not as a test.</p>';
  const wild = '<p class="rv-hint vn-pol" id="vn-wild" hidden>Say what you saw below, not where exactly. Leave out nests, dens, holts, setts and roosts, '
    + 'and keep your distance: disturbing a protected bird at its nest, or an otter or a bat where it rests, can be an offence. Wildlife notes are read before they appear. '
    + 'To add your sighting to the public record, send it to <a href="https://irecord.org.uk/">iRecord</a> too.</p>';
  const words = '<label class="rv-q" for="vn-text"><span id="vn-q">Anything to add?</span> <span class="rv-opt" id="vn-opt">Optional</span></label>'
    + `<textarea id="vn-text" name="text" rows="3" maxlength="${VISIT_LIMITS.text}" placeholder="Which steps, what the sign says"></textarea>`;
  const photo = '<p class="rv-q" id="vn-ph">Photo <span class="rv-opt">One, optional</span></p><ul class="rv-previews" id="vn-preview" aria-labelledby="vn-ph"></ul>'
    + '<label class="btn rv-add" id="vn-add"><input type="file" class="rv-file" id="vn-file" accept="image/*">Add a photo</label>'
    + '<label class="rv-consent" id="vn-consent" hidden><input type="checkbox" name="consent" value="yes"><span>I took this photo. Anyone who can be recognised in it is happy for it to be online, and no child can be.</span></label>';
  let body;
  if (!now) body = when + set('What did you find? <span class="rv-opt">Tick any that apply</span>', chips(offered.map(o => box(o)).join(''))) + pollution + wild + words + photo;
  else {
    const gotIn = pick(VISIT_GOT_IN).map(([id, k]) => `<label><input type="radio" name="kind" value="${id}"${id === got ? ' checked' : ''}><span>${k.ask}</span></label>`).join('');
    const degrees = pick(['temp']).length ? '<div id="vn-temp"><label class="rv-q" for="vn-degrees">Water temperature, °C <span class="rv-opt">If you measured it</span></label>'
      + '<input type="text" inputmode="decimal" id="vn-degrees" name="temp" maxlength="4" autocomplete="off">'
      + '<p class="rv-hint">From a thermometer in the water, not a watch on your wrist.</p></div>' : '';
    body = (gotIn && !advised ? set('What did you do?', chips(gotIn)) : '')
      + set('How did it look?', chips(pick(VISIT_LOOK).map(([id, k]) => box([id, k], (sea && k.seaSay) || k.short)).join('')
        // "Not sure" is an honest answer, so nobody has to guess. It is not sent: it says nothing about the water.
        + '<label><input type="checkbox" name="unsure" value="yes"><span>Not sure</span></label>')) + pollution
      + degrees + photo + when
      + '<details class="vn-more" id="vn-more"><summary>Add words or anything else</summary>'
      + VISIT_GROUPS.map(([q, ids]) => set(q, chips(pick(ids).map(o => box(o)).join('')))).join('') + wild + words + '</details>';
  }
  return '<form class="rv-form" id="vn-form" novalidate data-keep-page>' + body
    + '<div class="rv-hp" aria-hidden="true"><label>Leave this empty <input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>'
    + `<p class="rv-hint">Ticks${now ? ' and a temperature' : ''} appear ${now ? 'within a minute or two' : "at the site's next update, within a few hours"}. Words or a photo are read first. Leave out other people's names: `
    + '<a href="terms.html#visit-notes">the rules</a> · <a href="privacy.html#visit-notes">what happens to it</a>.</p>'
    + `<div data-draft-note></div><div class="rv-send"><button type="submit" class="btn primary">${now ? 'Send report' : 'Send note'}</button><button type="button" class="btn" id="vn-cancel">Cancel</button></div>`
    + '<p class="rv-msg" id="vn-msg" role="status"></p></form>';
}

function visitOpenForm(sec, d, data, got = '') {
  const box = sec.querySelector('#vn-write'); const now = visitToday(data);
  box.innerHTML = visitFormHtml(data, { sea: Boolean(d.sea), advised: now && visitRestricted(d), got });
  const f = box.querySelector('form'), msg = f.querySelector('#vn-msg'), file = f.querySelector('#vn-file'), list = f.querySelector('#vn-preview');
  const send = f.querySelector('[type=submit]');
  let photo = null, busy = false;
  const say = (text, bad = false) => { msg.textContent = text; msg.classList.toggle('bad', bad); };
  const degrees = () => (f.querySelector('#vn-degrees') ? f.querySelector('#vn-degrees').value.trim().replace(',', '.') : '');
  // A reading in the box is its own tick: nothing else to press.
  const ticked = () => [...f.querySelectorAll('input[name=kind]:checked')].map(x => x.value).concat(now && degrees() ? ['temp'] : []);
  const drawPreview = () => {
    list.innerHTML = photo ? `<li><img src="${photo.url}" alt="Your photo"><button type="button" class="linkbtn small" data-drop="1">Remove</button></li>` : '';
    f.querySelector('#vn-consent').hidden = !photo;
    f.querySelector('#vn-add').hidden = Boolean(photo);
  };
  f.addEventListener('input', () => { if (msg.classList.contains('bad')) say(''); });   // it was about what has just been changed
  f.addEventListener('change', e => {
    // "Not sure" and a description of the water clear each other.
    if (e.target.name === 'unsure' && e.target.checked) for (const x of f.querySelectorAll('input[name=kind]:checked')) { if (VISIT_LOOK.includes(x.value)) x.checked = false; }
    if (e.target.name === 'kind' && e.target.checked && VISIT_LOOK.includes(e.target.value) && f.querySelector('[name=unsure]')) f.querySelector('[name=unsure]').checked = false;
    if (e.target.name === 'kind' || e.target.name === 'unsure') {
      f.querySelector('#vn-pol').hidden = !ticked().some(k => VISIT_KINDS[k].tone === 'observation');
      // A wildlife note needs words (visitProblem): the box says so, and asks what, not where (review, 20 December 2026).
      const wild = ticked().includes('wildlife');
      f.querySelector('#vn-wild').hidden = !wild;
      if (wild && now) f.querySelector('#vn-more').open = true;
      f.querySelector('#vn-q').textContent = wild ? 'What did you see?' : 'Anything to add?';
      f.querySelector('#vn-opt').textContent = wild ? 'Needed' : 'Optional';
      f.querySelector('#vn-text').placeholder = wild ? 'What you saw, not where exactly' : 'Which steps, what the sign says'; }
  });
  list.addEventListener('click', e => { if (!e.target.closest('[data-drop]')) return;
    URL.revokeObjectURL(photo.url); photo = null; drawPreview(); f.querySelector('#vn-file').focus(); });
  file.addEventListener('change', async () => {
    const x = file.files[0]; file.value = ''; if (!x) return;
    if (x.size > REVIEW_LIMITS.file) { say('That photo is too large to use.', true); return; }
    busy = true; send.disabled = true; say('Getting the photo ready…');
    try { photo = await reviewShrink(x); drawPreview(); say(''); } catch (err) { say('The photo could not be read here. A JPEG or a PNG works anywhere.', true); }
    busy = false; send.disabled = false;
  });
  f.querySelector('#vn-cancel').addEventListener('click', () => { if (photo) URL.revokeObjectURL(photo.url); drawVisits(sec, d, data); sec.querySelector('#vn-open')?.focus(); });
  f.addEventListener('submit', async e => {
    e.preventDefault(); if (busy) return;
    const draft = { kinds: ticked(), when: (f.querySelector('input[name=when]:checked') || {}).value,
      temp: degrees(), text: f.querySelector('#vn-text').value.trim(),
      photo: Boolean(photo), consent: f.querySelector('input[name=consent]').checked };
    const part = VISIT_PARTS.some(([p]) => p === draft.when) ? draft.when : '';
    if (part) draft.when = 'today';
    const problem = visitProblem(draft);
    // Where the form asks what they did, an empty send says so first.
    if (problem) { say(!draft.kinds.length && f.querySelector('input[type=radio][name=kind]') ? 'Choose what you did, or tick something you found.' : problem, true); return; }
    const today = vnLocal(), seenOn = draft.when === 'today' ? today : vnAdd(today, -1);
    send.disabled = true; say('Sending…');
    const body = new FormData();
    body.append('spot', d.id); body.append('seen_on', seenOn); body.append('text', draft.text);
    draft.kinds.forEach(k => body.append('kind', k));
    const temp = draft.kinds.includes('temp') ? draft.temp : '';
    if (part) body.append('part', part);
    if (temp) body.append('temp', temp);
    body.append('website', f.querySelector('input[name=website]').value);
    if (photo) { body.append('consent', 'yes'); body.append('photo0', photo.full, 'photo0.jpg'); body.append('thumb0', photo.thumb, 'thumb0.jpg'); }
    let res;
    try { res = await fetch(data.submit + 'visits', { method: 'POST', body }); } catch (err) { res = null; }
    if (!res || !res.ok) {
      const why = !res ? 'Your note could not be sent. Check your connection and try again.'
        : res.status === 429 ? `${(await res.text()).trim() || 'Too many notes from this connection today'}. Try again tomorrow.`
        : res.status === 413 ? 'The photo is too large. Try another.'
        : res.status === 400 || res.status === 503 ? (t => `${t.charAt(0).toUpperCase()}${t.slice(1)}.`)((await res.text()).trim())
        : 'The service did not answer. Try again later.';
      send.disabled = false; say(why, true); return;
    }
    const { id, token, published } = await res.json();
    const kept = visitsKeep([...visitsNow(), { id, token, spot: d.id, kinds: draft.kinds, seen_on: seenOn, text: draft.text, ...(part ? { part } : {}), ...(temp ? { temp: Number(temp) } : {}),
      photos: photo ? 1 : 0, published: Boolean(published), sent_at: new Date().toISOString() }]);
    if (photo) URL.revokeObjectURL(photo.url);
    if (typeof draftForget === 'function') draftForget(f, d.id);
    if (now) visitSent.set(d.id, { swam: draft.kinds.includes('swam'), seenOn, logged: visitSwimLogged(d.id, seenOn) });
    if (now && published) data = await visitsRead(data, true);
    drawVisits(sec, d, data, (published && now ? 'Thanks. Your note is up. Other swimmers can see it within a minute or two.' : published ? 'Thanks. Your note is on this page for everyone at the site\'s next update, within a few hours.'
      : 'Thanks. Your note appears here once it has been checked, usually within a day.')
      + (kept ? '' : ' This browser is not keeping site data, so it cannot show you the note before then.'));
    document.getElementById('vn-said')?.focus();
  });
  if (typeof draftTrack === 'function') draftTrack(f, d.id);
  if (now && f.querySelector('#vn-text').value) f.querySelector('#vn-more').open = true;   // words kept from before
  if (typeof keepFieldsSeen === 'function') keepFieldsSeen(f);
  f.querySelector('input[name=kind]').focus({ preventScroll: true });
}

if (typeof module === 'object' && module.exports) {
  module.exports = { VISIT_KINDS, VISIT_TONES, VISIT_LIMITS, visitOffered, visitFormHtml, visitLive, visitTone, visitLasts, visitsMine, visitRows, visitCaveat, visitProblem,
    visitWords, visitSay, visitTop, visitAdvised, visitWhens, visitsBySpot, VISIT_GROUPS, VISIT_PARTS, visitItem, visitsTidy, VISIT_LOOK, VISIT_GOT_IN, visitsEmpty, vnAdd };
}
