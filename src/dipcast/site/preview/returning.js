// SwimSignal, coming back: what a swimmer who saves a place gets for it (docs/RETURNING-2026-12.md). window.PVReturn.
//
// Four parts, each drawn into one slot that app.js leaves for it (home, place, saved):
//   - a first save: why to save a place, said where a place can be saved, and what happens next once it is;
//   - what changed at the saved places since this browser last showed them, on Home;
//   - the swimming days ahead at the saved places, side by side, against what the swimmer said suits them;
//   - "Watch this swim": one place on one day, and what has changed in its forecast since the watch began.
//
// Nothing here makes a forecast or a level. The levels, the notes of a past look and their comparison are model.js's
// (dayTabs, briefNote, briefSince); a watched day is compared by outingwatch.js; a notification for a day is the alert
// service's own "alerts for a date" (spotdate.js), sent only when its button is pressed. What is kept is kept in this
// browser: WATCH_KEY, PREFS_KEY, and the notes app.js already keeps (NOTES_KEY).
//
// Rules the words follow: a day with something missing is said to be missing and never matches; official advice against
// swimming comes first and never matches; "matches what you chose" is never "safe" or "clean"; no line says why a
// level moved.
(function () {
'use strict';
const WATCH_KEY = 'dipcast.watch', PREFS_KEY = 'dipcast.prefs', NOTES_KEY = 'dipcast.morning';
const MAX_WATCH = 10, PLACES_SHOWN = 6, CHANGED_SHOWN = 3, DAYS_SHOWN = 3;
// Counting a watch, a set of preferences and a return to a saved place (docs/RETURNING-2026-12.md, "Counting it"). The
// action counter's Worker must be deployed first: it refuses a name it does not know. A save is counted already.
const COUNT_RETURNING = true;
const ISO = /^\d{4}-\d{2}-\d{2}$/;
const esc = v => String(v === null || v === undefined ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const read = key => { try { return localStorage.getItem(key); } catch (e) { return null; } };
const write = (key, v) => { try { if (v === null) localStorage.removeItem(key); else localStorage.setItem(key, JSON.stringify(v)); return true; } catch (e) { return false; } };
const parsed = text => { try { return JSON.parse(text || 'null'); } catch (e) { return null; } };
const names = a => a.length < 2 ? a.join('') : `${a.slice(0, -1).join(', ')} and ${a[a.length - 1]}`;
const noon = iso => new Date(iso + 'T12:00:00');
const dow = iso => noon(iso).getDay();   // 0 Sunday to 6 Saturday
const dayName = iso => noon(iso).toLocaleDateString('en-GB', { weekday: 'long' });
const clock = ms => new Date(ms).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
const localDay = ms => { const d = new Date(ms); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
const RANK = { low: 0, moderate: 1, high: 2, 'very high': 3 };

// ------------------------------------------------------------------------------------------------ what suits you
// days: the days of the week someone swims (0 Sunday to 6 Saturday). max: the highest pollution risk they would look at.
// water, air: the least temperature, °C. wind: the most, km/h. 0 is "no preference" for the last three.
const PREFS = { days: [6, 0], max: 'low', water: 0, air: 0, wind: 0 };
const CHOICES = {
  max: [['low', 'Low risk only'], ['moderate', 'Low or moderate risk']],
  water: [[0, 'Any'], [6, 'At least 6 °C'], [8, 'At least 8 °C'], [10, 'At least 10 °C'], [12, 'At least 12 °C'], [14, 'At least 14 °C'], [16, 'At least 16 °C']],
  air: [[0, 'Any'], [5, 'At least 5 °C'], [10, 'At least 10 °C'], [15, 'At least 15 °C'], [20, 'At least 20 °C']],
  wind: [[0, 'Any'], [15, 'Up to 15 km/h'], [25, 'Up to 25 km/h'], [40, 'Up to 40 km/h']],
};
// As stored; null when nothing (or nothing readable) is kept, which is "not set", not the defaults.
function readPrefs(text) {
  const v = parsed(text); if (!v || typeof v !== 'object' || !Array.isArray(v.days)) return null;
  const days = [...new Set(v.days.filter(d => Number.isInteger(d) && d >= 0 && d <= 6))];
  const pick = k => (CHOICES[k].some(c => c[0] === v[k]) ? v[k] : PREFS[k]);
  return { days: days.length ? days : PREFS.days.slice(), max: pick('max'), water: pick('water'), air: pick('air'), wind: pick('wind') };
}
// A place on a day against the choices: 'match', 'no' (with why) or 'unknown' (with what is missing). Anything the
// forecast does not give is unknown, never a match; so is a place with no daily level, and one under official advice
// against swimming is never compared.
function suits(P, s, iso, p, data, nowMs) {
  const o = P.official(s); if (o && o.restricts) return { state: 'advice', why: [] };
  const no = [], gap = [], tab = P.dayTabs(s, data).find(t => t.date === iso), lv = tab ? tab.level : null;
  if (RANK[lv] === undefined) gap.push('pollution forecast');
  else if (RANK[lv] > RANK[p.max]) no.push(`${lv} pollution risk`);
  if (p.water) { const w = P.waterTemp(s, iso, nowMs), c = w && !w.dated ? parseFloat(String(w.value).replace(/^About /, '')) : NaN;
    if (!Number.isFinite(c)) gap.push('water temperature'); else if (c < p.water) no.push(`water under ${p.water} °C`); }
  const x = (((s.weather || {}).days) || []).find(d => d.date === iso) || {};
  if (p.air) { if (!Number.isFinite(x.tmax)) gap.push('air temperature'); else if (x.tmax < p.air) no.push(`air under ${p.air} °C`); }
  if (p.wind) { if (!Number.isFinite(x.wind_kmh)) gap.push('wind forecast'); else if (x.wind_kmh > p.wind) no.push(`wind over ${p.wind} km/h`); }
  return no.length ? { state: 'no', why: no } : gap.length ? { state: 'unknown', why: gap } : { state: 'match', why: [] };
}
const suitsSaid = r => r.state === 'match' ? 'Matches what you chose' : r.state === 'no' ? `Not a match: ${names(r.why)}` : r.state === 'unknown' ? `Cannot say: no ${names(r.why)}` : '';

// ------------------------------------------------------------------------------------------------ what changed
// A place's note from a past look (model.js, briefNote) beside today's: briefSince's lines (today's level, the overflows,
// the river, the water, the rating, the notice) and the later days whose level moved, which briefSince leaves out.
// null when there is no older forecast to compare with.
// skip: days said elsewhere (a watched swim's), left out here and counted in `apart`, so the place is not called unchanged.
function changesOf(P, was, cur, nowMs, skip = []) {
  if (!was || !cur || !(Date.parse(was.forecast) < Date.parse(cur.forecast))) return null;
  const base = P.briefSince(was, cur, nowMs), said = base.state === 'changed' ? base.items : [];
  const notice = said.filter(t => /official notice/i.test(t)), rest = said.filter(t => !/official notice/i.test(t));
  const word = l => (l ? `${l} risk` : 'no forecast');
  const moved = cur.days.slice(1).map(d => ({ d, w: was.days.find(x => x.date === d.date) })).filter(x => x.w && x.w.level !== x.d.level);
  const later = moved.filter(x => !skip.includes(x.d.date)).map(({ d, w }) => `${dayName(d.date)}: ${word(d.level)} now, ${word(w.level)} then.`);
  return { when: localDay(was.at) === localDay(nowMs) ? `today at ${clock(was.at)}` : base.when, items: [...notice, ...rest.slice(0, 1), ...later, ...rest.slice(1)], apart: moved.length - later.length };
}
// The last look first; where nothing has moved since then, the last look on an earlier day. Each says its own time.
function sinceFor(P, kept, cur, nowMs, skip = []) {
  if (!kept) return null;
  const a = changesOf(P, kept.cur, cur, nowMs, skip); if (a && (a.items.length || a.apart)) return a;
  const anchor = P.briefAnchor(kept, localDay(nowMs)), b = anchor && anchor !== kept.cur ? changesOf(P, anchor, cur, nowMs, skip) : null;
  return b && (b.items.length || b.apart) ? b : a || b;
}

// ------------------------------------------------------------------------------------------------ the days ahead
// The forecast days that fall on the swimmer's days, at most DAYS_SHOWN.
const swimDays = (dates, p) => dates.filter(d => (p || PREFS).days.includes(dow(d))).slice(0, DAYS_SHOWN);
const isWeekend = p => { const d = [...(p || PREFS).days].sort(); return d.length === 2 && d[0] === 0 && d[1] === 6; };

// Whether this is a return, for the count: a saved place shown on an earlier day is on the page now, and this browser had
// shown none of its saved places today when the page loaded. So a browser is counted at most once a day.
function cameBack(opened, saved, shown, day) {
  const seen = id => (opened[id] && opened[id].cur ? opened[id].cur.day : '');
  return shown.some(id => seen(id) && seen(id) < day) && !saved.some(id => seen(id) >= day);
}

// ------------------------------------------------------------------------------------------------ watched swims
// [{ id, day, was, hour, wx }], was being what the place showed when the watch began (outingwatch.js, outingWatchRecord).
// hour ("09") and wx, the weather then forecast at that hour (journey.js, wxNote), are there only where a time was picked.
// A day gone by is dropped when read. ok checks a record as outingwatch.js does.
function readWatches(text, today, ok) {
  const v = parsed(text), seen = new Set();
  return (Array.isArray(v) ? v : []).filter(w => w && typeof w.id === 'string' && ISO.test(w.day || '') && w.day >= today && w.was && w.was.id === w.id && ok(w.was, w.day)
    && !seen.has(`${w.id} ${w.day}`) && seen.add(`${w.id} ${w.day}`)).slice(0, MAX_WATCH).sort((a, b) => (a.day < b.day ? -1 : a.day > b.day ? 1 : 0));
}

// ------------------------------------------------------------------------------------------------ in the page
let A = null, OPENED = {}, prefsOpen = false, justSaved = '', keptOK = true, known = null, lastOpened = '', asking = '', watchSaid = '', counted = false;
const P = () => A.P, data = () => A.data(), nowMs = () => A.now();
const today = () => localDay(nowMs());
const mine = () => A.saved().map(A.spot).filter(Boolean);
const prefs = () => readPrefs(read(PREFS_KEY));
let memWatch = null;   // where this browser keeps nothing: for this visit
const recordOK = (r, day) => typeof outingWatchOK === 'function' && outingWatchOK(r, day);
const watches = () => memWatch || readWatches(read(WATCH_KEY), today(), recordOK);
const setWatches = list => { memWatch = write(WATCH_KEY, list.length ? list : null) ? null : list; };
const count = (e, id) => { if (COUNT_RETURNING) A.count(e, id); };
const act = (name, words, cls = 'btn', more = '') => `<button type="button" class="${cls}" data-ret="${name}"${more}>${words}</button>`;
const placeLink = (s, day) => `<a href="${A.link({ id: s.id, day })}">${esc(s.name)}</a>`;

// A place that was not saved when the page was last drawn and is now: saved by any of the page's Save buttons.
function noticeSaves() {
  const now = A.saved();
  if (known) { const added = now.filter(id => !known.includes(id)); if (added.length === 1) justSaved = added[0]; else if (added.length) justSaved = ''; if (justSaved && !now.includes(justSaved)) justSaved = ''; }
  known = now.slice();
}
// The one way to save a place: { ok: this browser kept it, added: it was not saved before }.
function save(id) {
  if (!A || !A.spot(id)) return { ok: false, added: false };
  if (A.saved().includes(id)) return { ok: true, added: false };
  keptOK = A.add(id); A.count('save', id); A.draw();
  return { ok: keptOK, added: true };
}

// -------------------------------------------------- Home
function firstHtml() {
  const s = lastOpened && A.spot(lastOpened);
  return `<section class="ret ret-first" aria-labelledby="ret-first-h"><h2 id="ret-first-h">Swim somewhere often? Save it</h2>
    <p>Home then says what has changed there since you last looked, and what your weekend looks like. No account: your places stay in this browser.</p>
    <p class="ret-do">${s ? act('save', `Save ${esc(s.name)}`, 'btn', ` data-id="${esc(s.id)}"`) : act('find', 'Find a place to save')}</p></section>`;
}
function changedHtml(places) {
  const seen = watches(), got = places.map(s => ({ s, r: sinceFor(P(), OPENED[s.id], P().briefNote(s, data(), nowMs()), nowMs(), seen.filter(w => w.id === s.id).map(w => w.day)) }));
  const moved = got.filter(x => x.r && x.r.items.length), still = got.filter(x => x.r && !x.r.items.length && !x.r.apart), fresh = got.filter(x => !x.r);
  if (!moved.length && !still.length && got.some(x => x.r)) return '';   // all of it is under the watched swims
  // First looks only, or the same forecast as last time: said once, in a line.
  const older = fresh.filter(x => OPENED[x.s.id]);
  const line = moved.length || still.length ? '' : older.length ? 'No newer forecast since you last looked.' : `Next time you open SwimSignal, this says what has changed at ${places.length === 1 ? esc(places[0].name) : 'your places'} since now.`;
  const row = ({ s, r }) => `<li><b>${placeLink(s)}</b><span class="ret-when">Since you looked ${esc(r.when)}</span><ul>${r.items.slice(0, 2).map(t => `<li>${esc(t)}</li>`).join('')}${r.items.length > 2 ? `<li>And ${r.items.length - 2} more ${r.items.length === 3 ? 'change' : 'changes'}.</li>` : ''}</ul></li>`;
  const whens = [...new Set(still.map(x => x.r.when))];
  const quiet = still.length ? `<p class="meta">No change at ${esc(names(still.map(x => x.s.name)))} since you looked${whens.length === 1 ? ` ${esc(whens[0])}` : ''}.</p>` : '';
  const more = moved.length - CHANGED_SHOWN;
  return `<section class="ret ret-changed" aria-labelledby="ret-changed-h"><h2 id="ret-changed-h">What has changed</h2>
    ${moved.length ? `<ul class="ret-list">${moved.slice(0, CHANGED_SHOWN).map(row).join('')}</ul>` : ''}${more > 0 ? `<p class="meta">And at ${esc(names(moved.slice(CHANGED_SHOWN).map(x => x.s.name)))}.</p>` : ''}${quiet}${line ? `<p class="meta">${line}</p>` : ''}</section>`;
}
function daysHtml(places) {
  const p = prefs(), all = P().dates(data()).filter(d => d >= today()), days = swimDays(all, p), title = isWeekend(p) ? 'Your weekend' : 'Your swimming days';
  const last = all[all.length - 1], next = isWeekend(p) && last && dow(last) === 6 ? '<p class="meta">Sunday enters the forecast tomorrow.</p>' : '';
  const head = `<div class="ret-head"><h2 id="ret-days-h">${title}</h2>${prefsOpen ? '' : act('prefs', p ? 'Change what suits you' : 'Set what suits you', 'textbtn')}</div>`;
  if (!days.length) return `<section class="ret ret-days" aria-labelledby="ret-days-h">${head}${prefsOpen ? prefsHtml() : ''}<p class="meta">None of your days is in the five-day forecast yet.</p></section>`;
  const sky = (s, d) => { const x = (((s.weather || {}).days) || []).find(w => w.date === d) || {};
    return [Number.isFinite(x.tmax) ? `Air ${x.tmax} °C` : '', Number.isFinite(x.wind_kmh) ? `wind ${x.wind_kmh} km/h` : ''].filter(Boolean).join(', '); };
  // A place whose level is the same every day has one cell across the days, in its own words, as on Saved (nxCells).
  const flat = s => { const t = P().dayTabs(s, data())[0], lv = t ? t.level : null; return lv && RANK[lv] === undefined && !daily(s) ? lv : ''; };
  const flatCell = (s, lv) => `<td colspan="${days.length}"><a class="ret-lv ${P().cls(lv)}" href="${A.link({ id: s.id })}">${esc(P().levelWords(lv))}</a>${days.map(d => sky(s, d) ? `<span class="meta">${esc(dayName(d))}: ${esc(sky(s, d).toLowerCase().replace('°c', '°C'))}</span>` : '').join('')}${p ? '<span class="ret-fit">Cannot say: no daily pollution forecast</span>' : ''}</td>`;
  const cell = (s, d) => { const t = P().dayTabs(s, data()).find(x => x.date === d), lv = t ? t.level : null, words = RANK[lv] !== undefined ? `${P().shortLevel(lv)} risk` : 'No forecast';
    const r = p ? suits(P(), s, d, p, data(), nowMs()) : null, fit = r ? suitsSaid(r) : '';
    return `<td><a class="ret-lv ${t ? P().cls(lv) : 'lv-none'}" href="${A.link({ id: s.id, day: d })}">${esc(words)}</a>${sky(s, d) ? `<span class="meta">${esc(sky(s, d))}</span>` : ''}${fit ? `<span class="ret-fit${r.state === 'match' ? ' is-match' : ''}">${esc(fit)}</span>` : ''}</td>`; };
  const shown = places.slice(0, PLACES_SHOWN);
  return `<section class="ret ret-days" aria-labelledby="ret-days-h">${head}${prefsOpen ? prefsHtml() : ''}
    <table><thead><tr><th scope="col"><span class="sr">Place</span></th>${days.map(d => `<th scope="col">${d === today() ? 'Today' : esc(dayName(d))}</th>`).join('')}</tr></thead>
    <tbody>${shown.map(s => { const o = P().official(s);
      return `<tr><th scope="row" class="ret-place">${placeLink(s)}</th>${flat(s) ? flatCell(s, flat(s)) : days.map(d => cell(s, d)).join('')}</tr>${o ? `<tr class="ret-official"><td colspan="${days.length + 1}"><b>${o.restricts ? 'Official advice' : 'Official notice'}:</b> ${esc(o.brief)}. ${o.restricts ? 'Follow it first.' : 'Read it first.'}</td></tr>` : ''}`; }).join('')}</tbody></table>
    ${places.length > shown.length ? `<p class="meta">Your first ${shown.length} places. The rest are on <a href="${A.link({ view: 'saved' })}">Saved</a>.</p>` : ''}${next}
    <p class="meta">Forecast sewage pollution risk, not a water test. Check the signs at the water.</p></section>`;
}
const radio = (k, label, p) => `<label class="ret-sel">${label}<select name="${k}">${CHOICES[k].map(([v, w]) => `<option value="${v}"${v === p[k] ? ' selected' : ''}>${esc(w)}</option>`).join('')}</select></label>`;
// inSheet: on Plan, under Filters, where the sheet's own Close button is the way out.
function prefsHtml(inSheet = false) {
  const kept = prefs(), p = kept || PREFS, week = [[1, 'Mon'], [2, 'Tue'], [3, 'Wed'], [4, 'Thu'], [5, 'Fri'], [6, 'Sat'], [0, 'Sun']];
  return `<form class="ret-prefs" id="ret-prefs" aria-label="What suits you"><fieldset><legend>Days you swim</legend>${week.map(([d, w]) => `<label><input type="checkbox" name="day" value="${d}"${p.days.includes(d) ? ' checked' : ''}>${w}</label>`).join('')}</fieldset>
    ${radio('max', 'Pollution risk', p)}${radio('water', 'Water', p)}${radio('air', 'Air, warmest that day', p)}${radio('wind', 'Wind', p)}
    <p class="meta">Kept in this browser and sent nowhere. Many places have no water temperature for the days ahead; those days say so and never match.</p>
    <p class="ret-do"><button type="submit" class="btn">Keep these</button>${kept ? act('prefs-clear', 'Clear', 'textbtn') : ''}${inSheet ? '' : act('prefs-close', 'Cancel', 'textbtn')}</p></form>`;
}

// -------------------------------------------------- a watched swim
const watchOf = (id, day) => watches().find(w => w.id === id && w.day === day) || null;
const nowRecord = (s, day) => outingWatchRecord(s, day, data().generated_at, nowMs());
function watchState(w) {
  const s = A.spot(w.id); if (!s) return null;
  const r = outingWatchLines(w.was, nowRecord(s, w.day)), began = `${localDay(w.was.at) === today() ? 'today' : `on ${dayName(localDay(w.was.at))}`} at ${clock(w.was.at)}`;
  // On the day itself, whether the overflow monitors upstream are reporting (model.js, overflowFact, through briefing).
  const f = w.day === today() ? P().briefing(s, data(), nowMs()).facts.find(x => x.k === 'Overflows upstream') : null;
  return { s, began, ...r, live: f ? `Overflows upstream: ${f.v}. ${f.note}` : '' };
}
const watchLead = r => !r.compared ? `Watching since ${r.began}. When a newer forecast is issued, this says what has changed.` : r.changed ? `${r.changed === 1 ? 'One thing has' : `${r.changed} things have`} changed since you began watching ${r.began}.` : `No change in the forecast level or the official notice since you began watching ${r.began}.`;
function watchedHtml() {
  const rows = watches().map(w => ({ w, r: watchState(w) })).filter(x => x.r); if (!rows.length) return '';
  return `<section class="ret ret-watched" aria-labelledby="ret-watched-h"><h2 id="ret-watched-h">Swims you are watching</h2><ul class="ret-list">${rows.map(({ w, r }) => {
    const show = r.changed ? r.lines.filter(t => /Changed: /.test(t)) : r.lines.filter(t => /^(Official|Level)/.test(t) && !/^Official notice: none shown/.test(t));
    return `<li><b>${placeLink(r.s, w.day)}</b><span class="ret-when">${esc(P().longDate(w.day))}</span><p>${esc(watchLead(r))}</p><ul>${[...show, r.live].filter(Boolean).map(t => `<li>${esc(t)}</li>`).join('')}</ul></li>`; }).join('')}</ul></section>`;
}
// One watched swim: what has changed, then what to do with it. The same on the place's page and on Plan. now: the hour the
// page shows, where it can differ from the one watched.
const J = () => window.PVJourney || null;
const atTime = hour => (hour && J() ? ` at ${J().clock(hour)}` : '');
function swimHtml(s, w, now = w.hour, ask = true) {
  const r = watchState(w), ids = ` data-id="${esc(s.id)}" data-day="${w.day}"`; if (!r) return '';
  return `<div class="ret-on"><h3>Watching ${esc(P().longDate(w.day))}${atTime(w.hour)}</h3><p>${esc(watchLead(r))}</p><ul>${[...r.lines, r.live].filter(Boolean).map(t => `<li>${esc(t)}</li>`).join('')}${w.hour ? `<li data-jwatch${ids}></li>` : ''}</ul>
    <p class="meta">The pollution level is for the whole day${w.hour ? ', the weather for the hour' : ''}.</p>
    <div class="ret-notify"${ids}></div>
    <p class="ret-do">${now && now !== w.hour ? act('watch', `Change to ${J().clock(now)}`, 'btn', `${ids} data-hour="${now}"`) : ''}${act('share-swim', 'Share this swim', 'btn', `${ids} data-hour="${w.hour || ''}"`)}${!ask || A.saved().includes(s.id) ? '' : act('save', 'Save this place', 'textbtn', ` data-id="${esc(s.id)}"`)}${act('unwatch', 'Stop watching', 'textbtn', ids)}</p></div>`;
}
// "Planning a swim here?": the day and the hour of it, which are the page's own (a change to either changes the page and
// its address), the weather at that hour, and Watch this swim.
function watchHtml(s, day, hour = null) {
  if (typeof outingWatchRecord !== 'function') return '';
  const dates = P().dates(data()).filter(d => d >= today()), on = watches().filter(w => w.id === s.id), cur = on.find(w => w.day === day), rest = on.filter(w => w !== cur);
  const when = `<div class="ret-add"><label class="ret-sel">Going on<select id="ret-day">${dates.map(d => `<option value="${d}"${d === day ? ' selected' : ''}>${d === today() ? 'Today' : esc(P().longDate(d))}</option>`).join('')}</select></label>
    ${J() ? `<label class="ret-sel">At<select id="ret-hour">${J().options(hour)}</select></label>` : ''}${cur || !dates.includes(day) || watches().length >= MAX_WATCH ? '' : act('watch', 'Watch this swim', 'btn', ` data-id="${esc(s.id)}" data-day="${day}" data-hour="${hour || ''}"`)}</div>
    ${hour && J() ? `<p class="jw-wx" data-jwx="line" data-id="${esc(s.id)}" data-day="${day}" data-hour="${hour}"><b>${J().clock(hour)}</b> Reading the weather…</p>` : ''}`;
  const more = cur ? '' : watches().length >= MAX_WATCH ? `<p class="meta">You are watching ${MAX_WATCH} swims, the most there can be.</p>`
    : '<p class="meta">Watching it keeps the day and time in this browser. Home, this page and Plan then say what has changed, up to the day.</p>';
  const others = rest.length ? `<p class="meta">Also watching here: ${rest.map(w => `<a href="${A.link({ id: s.id, day: w.day, hour: w.hour || null })}">${esc(P().longDate(w.day))}${atTime(w.hour)}</a>`).join(', ')}.</p>` : '';
  return `<div class="ret-watch"><h2>Planning a swim here?</h2>${when}${more}${cur ? swimHtml(s, cur, hour, false) : ''}${others}<p class="meta" id="ret-said" role="status">${esc(watchSaid)}</p></div>`;
}
// Begins a watch, or moves one already on to another hour: what the place showed when it began stays, and the weather is
// noted afresh for the new hour, once its file is read. { ok: it is watched, kept: this browser kept it }.
function watch(id, day, hour = null) {
  const s = A && A.spot(id), old = s && watchOf(id, day); if (!s || !ISO.test(day || '')) return { ok: false, kept: false };
  if (!old && watches().length >= MAX_WATCH) { watchSaid = `You are watching ${MAX_WATCH} swims, the most there can be. Stop one first.`; return { ok: false, kept: false }; }
  const keep = w => setWatches([...watches().filter(x => !(x.id === id && x.day === day)), w].sort((a, b) => (a.day < b.day ? -1 : a.day > b.day ? 1 : 0)));
  if (!old || (hour && old.hour !== hour)) {
    keep({ id, day, was: old ? old.was : nowRecord(s, day), ...(hour ? { hour } : {}) }); if (!old) count('watch');
    if (hour && J()) J().noteFor(id, day, hour).then(wx => { const w = watchOf(id, day); if (wx && w && w.hour === hour && !w.wx) { keep({ ...w, wx }); J().mount(document); } });
  }
  watchSaid = memWatch ? 'Watching for this visit only: this browser is not keeping site data.' : '';   // the panel drawn next says the rest, and takes the focus
  return { ok: true, kept: !memWatch };
}

// -------------------------------------------------- the slots
const wrap = (html, one) => (html ? `<div class="ret-slot${one ? ' is-one' : ''}">${html}</div>` : '');
function homeSlot() {
  if (!A || !data()) return ''; noticeSaves();
  const places = mine(), w = watchedHtml(), c = places.length ? changedHtml(places) : '';
  return wrap(places.length ? c + w + daysHtml(places) : w + firstHtml(), !c || !w);   // one card, or two side by side
}
function savedNote(s) {
  if (!keptOK) return '<p><b>Saved for this visit only.</b> This browser is not keeping site data, so it will be gone when you close the page.</p>';
  const app = window.PVAlerts && window.PVAlerts.where.inApp;
  return `<p><b>Saved.</b> Next time you open SwimSignal, Home says what has changed at ${esc(s.name)} since today. <a href="${A.link({})}">See it on Home</a></p>
    ${app ? `<p class="meta">This is the ${esc(app)} app's own browser, which keeps its places apart. Open this page in ${esc(window.PVAlerts.where.own)} to save it there too.</p>` : ''}`;
}
function placeSlot(s, day, hour = null) {
  if (!A || !data() || !s || s.unlisted) return ''; noticeSaves(); lastOpened = s.id;
  const kept = A.saved().includes(s.id);
  const first = kept ? (justSaved === s.id ? `<div class="ret-saved">${savedNote(s)}</div>` : '')
    : `<div class="ret-ask"><p><b>Swim here often?</b> Save it, and Home says what has changed here since you last looked. No account.</p><p class="ret-do">${act('save', 'Save this place', 'btn', ` data-id="${esc(s.id)}"`)}</p></div>`;
  return wrap(`<section class="ret ret-placebox" aria-label="Plan, watch or save this place">${watchHtml(s, day, hour)}${first}</section>`);
}
function savedSlot() { if (!A || !data()) return ''; noticeSaves(); const places = mine(); return wrap(watchedHtml() + (places.length ? daysHtml(places) : ''), true); }

// Once drawn: note what was shown, so the next look has something to compare with, and ask the browser about alerts.
function drawn(route, s) {
  if (!A || !data()) return;
  const at = route.day && route.day !== today(), looking = at ? [] : s ? [s].filter(x => A.saved().includes(x.id)) : !route.view && !route.area && !route.q || route.view === 'saved' ? mine() : [];
  if (!counted && cameBack(OPENED, A.saved(), looking.map(x => x.id), today())) { counted = true; count('savedback'); }
  if (looking.length) A.note(looking);
  notify(s);
}

// ------------------------------------------------------------------------------------------------ notifications
// For a watched day, through the alert service's alerts for a date. Nothing is asked of the browser and nothing is sent
// until a button here is pressed; where alerts are off, what would be sent is said first.
const sends = advice => 'This sends SwimSignal\'s alert service your browser\'s push address, your saved places, and this place and day. Nothing else about you. '
  + 'You get a notification when this day\'s forecast level or the official notice here changes. Your saved places\' alerts come on too: one when a saved place reaches high or very high risk, at most once a day for each' + (advice ? ', and one when official advice is newly shown at one' : '') + '. '
  + 'Turn it all off under Saved, Alerts. An alert can be late or not come at all, so no alert does not mean the water is clean. ';
function notifyHtml(st, on, day, where) {
  const d = esc(dayName(day));
  if (st === 'on') return on ? `<p class="meta">A notification is on for ${d}. ${act('notify-stop', 'Stop it', 'textbtn', ` data-day="${day}"`)}</p>` : act('notify', `Notify me if ${d}'s forecast changes`, 'btn', ` data-day="${day}"`);
  if (st === 'off') return asking === day ? `<div class="ret-consent"><p>${sends(where.advice === true)}<a href="privacy.html">Privacy notice</a>.</p><p class="ret-do">${act('notify-on', 'Allow notifications', 'btn', ` data-day="${day}"`)}${act('notify-no', 'Not now', 'textbtn')}</p></div>`
    : act('notify-ask', `Notify me if ${d}'s forecast changes`, 'btn', ` data-day="${day}"`);
  if (st === 'none') return '';
  const why = st === 'ios' ? 'On iPhone and iPad, notifications work only from the Home Screen app.' : st === 'inapp' ? `Notifications do not work in the ${esc(where.inApp)} app's browser.`
    : st === 'blocked' ? 'Notifications are blocked for this site in your browser settings.' : 'This browser cannot show notifications from websites.';
  return `<p class="meta">${why} Open SwimSignal to see what has changed.</p>`;
}
const keptFor = sub => { const D = SpotDate; return D.keptDates(read(D.DATES_KEY), sub.endpoint, today()); };
async function notify(s) {
  const slots = [...document.querySelectorAll('.ret-notify')]; if (!s || !slots.length || typeof outingPushState !== 'function' || typeof SpotDate !== 'object') return;
  const st = await outingPushState(), list = st.sub ? keptFor(st.sub) : [];
  for (const el of slots) if (el.isConnected) el.innerHTML = notifyHtml(st.state, SpotDate.hasDate(list, s.id, el.dataset.day), el.dataset.day, { ...((window.PVAlerts || {}).where || {}), advice: !!(data().push && data().push.advice) });
}
async function setNotify(id, day, want) {
  const st = await outingPushState(); if (!st.sub) throw new Error('alerts are off in this browser');
  const D = SpotDate, next = D.withDate(keptFor(st.sub), id, day, want);
  if (want && next.length > D.MAX_DATES) throw new Error(`there are already notifications for ${D.MAX_DATES} days, the most there can be`);
  await D.sendDates(data().push.url, st.sub, next); D.storeDates(st.sub, next);
}

// ------------------------------------------------------------------------------------------------ presses
const said = t => { watchSaid = t; const el = document.getElementById('ret-said'); if (el) el.textContent = t; };
const focusOn = q => { const el = document.querySelector(q); if (el) { if (!el.matches('a, button, select, input')) el.tabIndex = -1; el.focus({ preventScroll: true }); } };
async function press(b) {
  const what = b.dataset.ret, id = b.dataset.id, day = b.dataset.day, route = A.route();
  if (what === 'save') { save(id); focusOn('.ret-saved') ; return; }
  if (what === 'find') { const q = document.getElementById('q'); if (q) q.focus(); return; }
  if (what === 'prefs') { prefsOpen = true; A.draw(); focusOn('#ret-prefs input'); return; }
  if (what === 'prefs-close' || what === 'prefs-clear') { if (what === 'prefs-clear') write(PREFS_KEY, null); prefsOpen = false; A.draw(); focusOn('[data-ret="prefs"]'); return; }
  if (what === 'watch') { const r = watch(id, day, b.dataset.hour || null); A.draw(); if (r.ok) focusOn('.ret-on h3'); return; }
  if (what === 'share-swim') { A.share(id, day, b.dataset.hour || null, said); return; }
  if (what === 'notify-ask') { asking = day; await notify(A.spot(route.id)); focusOn('[data-ret="notify-on"]'); return; }
  if (what === 'notify-no') { asking = ''; await notify(A.spot(route.id)); focusOn('[data-ret="notify-ask"]'); return; }
  b.disabled = true; said('');
  try {
    if (what === 'unwatch') {
      // The day's notification goes with the watch. If the service cannot be told, the watch stays, so nothing is on unseen.
      const st = typeof outingPushState === 'function' ? await outingPushState() : {};
      if (st.sub && SpotDate.hasDate(keptFor(st.sub), id, day)) await setNotify(id, day, false);
      setWatches(watches().filter(w => !(w.id === id && w.day === day))); watchSaid = `No longer watching ${P().longDate(day)}.`; A.draw(); focusOn('[data-ret="watch"]'); return;
    }
    if (what === 'notify-on') { await window.PVAlerts.turnOn(data().push, A.saved()); A.alertsChanged(); A.count('alerts'); }
    if (what === 'notify-on' || what === 'notify') { await setNotify(route.id, day, true); A.count('dayalert'); asking = ''; said(`You will be told if ${dayName(day)}'s forecast here changes.`); }
    if (what === 'notify-stop') { await setNotify(route.id, day, false); said(`The notification for ${dayName(day)} is off.`); }
    await notify(A.spot(route.id));
  } catch (e) {
    b.disabled = false; await notify(A.spot(route.id));
    said(e.answer ? 'Notifications were not allowed, so nothing is sent. The watch still works here.' : `Could not change it: ${e.message}. The watch still works here.`);
  }
}
if (typeof document !== 'undefined' && document.addEventListener) {
  // Before the forecast is read, app.js keeps a press of Save (pressEarly) and only "Find a place" can be done.
  document.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-ret]'); if (!b) return;
    if (A && data()) press(b); else if (b.dataset.ret === 'find') { const q = document.getElementById('q'); if (q) q.focus(); }
  });
  document.addEventListener('change', e => { const t = e.target; if (!A || !data() || !t || (t.id !== 'ret-day' && t.id !== 'ret-hour')) return;
    watchSaid = ''; const v = q => (document.getElementById(q) || {}).value || null; A.when({ day: v('ret-day'), hour: v('ret-hour') }); });
  document.addEventListener('submit', e => { if (!e.target || e.target.id !== 'ret-prefs') return; e.preventDefault();
    const f = new FormData(e.target), num = k => Number(f.get(k)) || 0;
    const next = readPrefs(JSON.stringify({ days: f.getAll('day').map(Number), max: f.get('max'), water: num('water'), air: num('air'), wind: num('wind') }));
    write(PREFS_KEY, next); prefsOpen = false; count('prefs'); A.draw(); focusOn('[data-ret="prefs"], #ret-prefs [type="submit"]'); });
}
// api: { P, data(), now(), spot(id), saved(), add(id), note(spots), link(route), route(), draw(), count(event, id), alertsChanged(),
//        when({ day, hour }): the page moves to them, share(id, day, hour, said): the share sheet, or the link copied }
function init(api) { A = api; OPENED = A.P.readBriefNotes(read(NOTES_KEY)); }

// watch, watchOf, swimHtml, prefsHtml: Plan's own use of the same watch and the same choices (app.js, nxPlan).
window.PVReturn = { init, homeSlot, placeSlot, savedSlot, drawn, save, watch, prefs, prefsHtml, watchOf: (id, day) => (A ? watchOf(id, day) : null), swimHtml: (id, day) => { const s = A && A.spot(id), w = s && watchOf(id, day); return w ? swimHtml(s, w) : ''; }, said: () => watchSaid, watches: () => (A ? watches().map(w => ({ id: w.id, day: w.day })) : []),
  rules: { WATCH_KEY, PREFS_KEY, MAX_WATCH, PREFS, readPrefs, suits, suitsSaid, changesOf, sinceFor, swimDays, cameBack, readWatches, notifyHtml } };
})();
