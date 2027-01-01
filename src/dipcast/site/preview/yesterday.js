// What changed since yesterday, for one place (docs/DESIGN.md, "Since yesterday", 20 December 2026). The build writes
// data/since-yesterday.json (src/dipcast/since_yesterday.py): this issue's record of each place beside the record kept
// from the issue nearest 24 hours before it (20 to 28 hours), the place gauge's reading now and 24 hours before, and
// the estimated rain on the two whole days before today. This file only words those facts.
//
// Rules: every line names the times it compares; issued forecast is compared with issued forecast and reading with
// reading, never one with the other; missing is said, not shown as zero or no change; no line says why anything
// changed, and the foot says that changes at the same time are not evidence that one caused the other.
(function () {
'use strict';
const esc = v => String(v == null ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const UK = 'Europe/London';
const fmt = (iso, o) => new Intl.DateTimeFormat('en-GB', { timeZone: UK, ...o }).format(new Date(iso));
const ukDate = iso => { const p = new Intl.DateTimeFormat('en-CA', { timeZone: UK, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(iso)); return p; };
const dayName = (date, today) => {
  if (date === today) return 'today';
  const y = new Date(Date.parse(today + 'T12:00:00Z') - 864e5).toISOString().slice(0, 10);
  if (date === y) return `yesterday (${fmt(date + 'T12:00:00Z', { weekday: 'long', day: 'numeric', month: 'long' })})`;
  return fmt(date + 'T12:00:00Z', { weekday: 'long', day: 'numeric', month: 'long' });
};
// "13:08 yesterday (Saturday 19 December)", "11:30 today".
const when = (iso, today) => `${fmt(iso, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })} ${dayName(ukDate(iso), today)}`;
const metres = mm => `${(mm / 1000).toFixed(2)} m`;
const mmRain = v => `${Number(v).toFixed(1)} mm`;
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
const LEVEL = { low: 'low', moderate: 'moderate', high: 'high', 'very high': 'very high', 'no overflows': 'no overflows upstream' };
const levelWord = l => LEVEL[l] || null;

// The head: which two issues are compared, or why there is no issued comparison.
function head(doc) {
  const now = when(doc.issued_at, doc.today);
  if (doc.previous) {
    return `The forecast issued ${now}, beside the one issued ${when(doc.previous.issued_at, doc.today).replace(/ \(.*\)$/, '')}.`;
  }
  const near = doc.nearest_before ? ` The nearest kept before then was issued ${when(doc.nearest_before, doc.today)}.` : '';
  return `No forecast was kept from 20 to 28 hours before this one (issued ${now}), so there is no issued forecast to compare it with.${near}`;
}

// A level set by the rating, a sample or an algae check (the model's `by`) is not a forecast, so the words for it
// do not call either side one (1 January 2027). What set the earlier level is not kept, so it is not said.
const SET_BY = { record: 'set by past samples', sample: 'set by an earlier sample', algae: 'set by the last algae check' };

// The lines for one place: [{k, t}], k naming what the line is about (for tests and styling), t its words.
function lines(e, doc, by) {
  // `c`: the line reports a change, which is when the foot is worth saying (Ethan, 1 January 2027).
  const out = [], add = (k, t, c) => out.push({ k, t, c: !!c });
  if (!e) return out;
  if (doc.previous && e.in_previous === false) add('missing', 'This place was not in that forecast, so its forecast is not compared.');
  if (e.today) {
    const was = levelWord(e.today.was), now = levelWord(e.today.now);
    // Neither issue had a level to give (no monitored overflow upstream): there is nothing to compare, so no line. It
    // read "Today's risk is not forecast. The earlier forecast said nothing for today." at 33 places (1 January 2027).
    if (e.today.was_in && !now && !was) { /* no line */ }
    else if (!e.today.was_in) add('today', `Today's risk is ${now || 'not forecast'}. The earlier forecast did not cover today.`);
    else if (!now || !was) add('today', `Today's risk is ${now || 'not forecast'}. The earlier forecast said ${was || 'nothing for today'}.`);
    else if (SET_BY[by]) { const h = gap(doc), before = h === null ? 'at the issue before' : `${h} hours before`; add('today', `Today's risk level is ${now}, ${SET_BY[by]}. ${now === was ? `It was the same ${before}.` : `It was ${was} ${before}.`}`, now !== was); }
    else if (now === was) add('today', `Today's risk is ${now}, as the earlier forecast said.`);
    else add('today', `Today's risk is ${now}. The earlier forecast said ${was}.`, true);
  }
  const o = e.overflows;
  if (o) {
    // Counts only where every feed upstream was current (since.js, seenRecord): a feed down or late is said, not zero.
    const n = (v, gap) => gap || v == null ? null : v === 0 ? 'none' : String(v);
    const a = n(o.was, o.was_gap), b = n(o.now, o.now_gap), up = Number.isInteger(o.upstream) ? o.upstream : null;
    const rep = (r, gap) => gap || !Number.isInteger(r) ? null : `${r}${up !== null ? ` of ${up}` : ''}`;
    const ra = rep(o.was_reporting, o.was_gap), rb = rep(o.now_reporting, o.now_gap);
    const cover = rb && ra ? (ra === rb ? ` (${rb} monitors reporting)` : ` (${rb} overflows reporting now, ${ra} before)`) : rb ? ` (${rb} overflows reporting now)` : ra ? ` (${ra} overflows reporting before)` : '';
    if (a !== null || b !== null || o.was_gap || o.now_gap)
      add('overflows', a === null && b === null ? 'Overflows upstream reporting a spill: not known at either issue, a feed was down or late.' : a === b ? (b === 'none' ? `No overflow upstream was reporting a spill at either time${cover}.` : `Overflows upstream reporting a spill: ${b} at both times${cover}.`) : `Overflows upstream reporting a spill: ${b === null ? 'not known now' : `${b} now`}, ${a === null ? 'not known' : a} at the forecast before${cover}.${a === null || b === null ? ' Not known means a feed was down or late.' : ''}`, a !== null && b !== null && a !== b);
  }
  if (e.official) add('official', `Official advice changed. Before: ${e.official.was || 'none shown'}. Now: ${e.official.now || 'none shown'}.`, true);
  if (e.rating) add('rating', `The bathing water rating changed from ${e.rating.was || 'none'} to ${e.rating.now || 'none'}.`, true);
  if (e.sample) add('sample', e.sample.now ? `A newer lab sample is shown: taken ${when(e.sample.now, doc.today)}.` : 'The lab sample shown before is no longer shown.', true);
  if (e.algae) add('algae', e.algae.now ? `A newer algae check is shown, dated ${dayName(e.algae.now, doc.today)}.` : 'The algae check shown before is no longer shown.', true);
  const g = e.gauge;
  if (g) {
    const at = `${g.station} (${g.source}${g.same_river ? '' : ', on another river'})`;
    if (g.why === 'stale') add('gauge', `River level at ${at}: the latest reading${g.latest_at ? ` (${when(g.latest_at, doc.today)})` : ''} is more than 6 hours older than this forecast, so it is not compared.`);
    else if (g.why === 'missing then') add('gauge', `River level at ${at}: ${metres(g.now_mm)} at ${when(g.now_at, doc.today)}. The reading 24 hours before is missing, so there is no comparison.`);
    else if (g.why) add('gauge', `River level at ${at}: the readings could not be read, so there is no comparison.`);
    else {
      const cm = v => Math.round(v / 10), d = (cm(g.now_mm) - cm(g.then_mm)) * 10, by = d === 0 ? 'the same as' : `${metres(Math.abs(d))} ${d < 0 ? 'lower than' : 'higher than'}`;
      add('gauge', `River level at ${at}: ${by} 24 hours before.`, d !== 0);
    }
  }
  const r = e.rain;
  if (r) {
    const v = x => x == null ? 'no estimate' : mmRain(x);
    add('rain', `Estimated rain here: ${v(r.yesterday_mm)} ${dayName(r.yesterday, doc.today)}, ${v(r.before_mm)} on ${dayName(r.before, doc.today)}. A weather model's estimate, not a rain gauge.`);
  }
  return out;
}

const FOOT = 'Two changes at the same time do not show that one caused the other.';

// `rainAbove`: the page shows "Rain day by day" just above, so the rain is not said a second time.
const shown = (e, doc, rainAbove, by) => lines(e, doc, by).filter(l => !(rainAbove && l.k === 'rain'));
function html(e, doc, rainAbove, by) {
  const ls = shown(e, doc, rainAbove, by);
  return `<h2 id="yd-h">Since yesterday</h2><p class="meta">${esc(head(doc))}</p>`
    + (ls.length ? `<ul class="yd-list">${ls.map(l => `<li data-yd="${l.k}">${esc(l.t)}</li>`).join('')}</ul>` : '<p>Nothing to compare for this place.</p>')
    + (ls.some(l => l.c) ? `<p class="meta yd-foot">${esc(FOOT)}</p>` : '');
}

// The words "today" and "yesterday" are the forecast's. From midnight until the first forecast of the new day they name
// the wrong dates (23 December 2026, 00:03: "Today's risk level" was Tuesday's, on Wednesday's page), so nothing is shown.
const current = (d, ms = Date.now()) => d.today === ukDate(ms);

const gap = d => d && d.previous ? Math.round((Date.parse(d.issued_at) - Date.parse(d.previous.issued_at)) / 36e5) : null;
// A short line for a saved place's card: only what moved, or null.
function brief(e, doc, by) {
  if (!e || !doc) return null;
  const bits = [], h = gap(doc);
  if (h !== null && e.today && e.today.was_in && e.today.was && e.today.now && e.today.was !== e.today.now) bits.push(SET_BY[by] ? `today's risk level ${levelWord(e.today.now)}, ${SET_BY[by]}; ${levelWord(e.today.was)} ${h} hours before` : `today's risk ${levelWord(e.today.now)}, ${levelWord(e.today.was)} in the forecast ${h} hours before`);
  if (h !== null && e.official) bits.push(`official advice changed since the forecast ${h} hours before`);
  if (e.sample && e.sample.now) bits.push('a newer lab sample');
  const g = e.gauge;
  const dm = g && !g.why ? (Math.round(g.now_mm / 10) - Math.round(g.then_mm / 10)) * 10 : 0;   // as lines() words it
  if (Math.abs(dm) >= 50) bits.push(`river ${metres(Math.abs(dm))} ${dm < 0 ? 'lower' : 'higher'} than 24 hours before`);
  return bits.length ? bits.join('; ') : null;
}

let doc = null, docP = null;
function load() {
  if (doc) return Promise.resolve(doc);
  if (!docP) docP = fetch('data/since-yesterday.json').then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(d => { if (!d || d.schema !== 'swimsignal.since-yesterday' || !d.spots) throw new Error('shape'); doc = d; return d; })
    .catch(err => { docP = null; throw err; });
  return docP;
}
// Today's tab of a listed place only: the comparison is of today. Hidden until filled; nothing shown if the file
// cannot be read (the page has the forecast itself without it).
function slot(s, isToday) { return s && !s.unlisted && isToday ? '<div class="more yd-more" id="yd-wrap" hidden><section class="yd" id="yd-slot" aria-labelledby="yd-h"></section></div>' : ''; }
// With no line to give, the box stays hidden rather than show two issue times and nothing between them.
function mount(root, s, by) {
  const sec = root && root.querySelector && root.querySelector('#yd-slot');
  if (!sec || !s) return;
  load().then(d => { if (!document.contains(sec) || !current(d)) return; const e = d.spots[s.id], rainAbove = !!root.querySelector('#raindays'); if (!shown(e, d, rainAbove, by).length) return; sec.innerHTML = html(e, d, rainAbove, by); const w = sec.closest('#yd-wrap'); if (w) w.hidden = false; }).catch(() => {});
}

// Saved places: an empty line under each row, filled with brief() once the file is read; left hidden where nothing
// moved or the file cannot be read. Today only, as the place box.
function briefSlot(id, isToday) { return isToday ? `<p class="meta yd-brief" data-yd-id="${esc(id)}" hidden></p>` : ''; }
function mountBriefs(root, byOf) {
  const els = root && root.querySelectorAll ? [...root.querySelectorAll('[data-yd-id]')] : [];
  if (!els.length) return;
  load().then(d => {
    if (!current(d)) return;
    for (const el of els) {
      const b = document.contains(el) ? brief(d.spots[el.dataset.ydId], d, byOf && byOf(el.dataset.ydId)) : null;
      if (b) { el.textContent = `Since yesterday: ${b}.`; el.hidden = false; }
    }
  }).catch(() => {});
}

const api = { head, current, lines, shown, html, brief, briefSlot, mountBriefs, slot, mount, load, FOOT };
if (typeof window !== 'undefined') window.SinceYesterday = api;
if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
