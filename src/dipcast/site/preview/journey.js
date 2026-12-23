// SwimSignal, one swim from start to finish (docs/SWIM-JOURNEY-2026-12.md). window.PVJourney.
//
// The hour of a swim, said and used the same way on Plan, a place's page, the map, a watched swim and a shared link; the
// weather at that hour beside each place Plan offers; and up to three of those places side by side.
//
// What is kept apart, everywhere here:
//   - the pollution level is for the whole of a day (model.js). It is never given for an hour, and nothing here tries;
//   - the weather at an hour is a forecast, from data/hourly/<id>.json (hours.js reads it, and says how old is too old);
//   - an official notice is its publisher's, and comes first;
//   - a reading is what a gauge or a thermometer last said, now, whatever day the swim is.
// A figure nobody has is said as not known. No score, no winner, no order by weather, and no "safe".
(function () {
'use strict';
const esc = v => String(v === null || v === undefined ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const nil = v => v === null || v === undefined || Number.isNaN(v);
const mph = k => Math.round(k * 0.621371);   // the wind is stored in km/h and said in mph, as on a beach's page
const H = () => (typeof window !== 'undefined' && window.SwimHours) || null;

// ------------------------------------------------------------------------------------------------ the hour
// A plan's time is an hour ("09") or, from an older plan, a part of the day (plan.js, PLAN_WHEN). Weather needs an hour,
// so a part is shown at one hour of it, and that is said.
const PART_HOUR = { morning: '09', afternoon: '14', evening: '18' };
const HOURS = Array.from({ length: 17 }, (_, i) => String(i + 5).padStart(2, '0'));   // 05:00 to 21:00, as outing.js offers
const hourOf = when => (/^(?:[01]\d|2[0-3])$/.test(when || '') ? when : PART_HOUR[when] || null);
const clock = hour => `${hour}:00`;
// The choices for a select: any time, each hour, and the time already chosen where it is not one of them.
// iso: the day it is for. Today's hours that have passed are left out; one already chosen stays, as it is in the address.
function options(when, iso = null, nowMs = Date.now()) {
  const uk = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', hourCycle: 'h23' }).formatToParts(new Date(nowMs)).reduce((o, p) => ({ ...o, [p.type]: p.value }), {});
  const hours = iso === `${uk.year}-${uk.month}-${uk.day}` ? HOURS.filter(h => h >= uk.hour) : HOURS;
  const own = when && !hours.includes(when) ? `<option value="${esc(when)}" selected>${esc(PART_HOUR[when] ? when.replace(/^./, c => c.toUpperCase()) : clock(when))}</option>` : '';
  return `<option value="">Any time</option>${own}${hours.map(h => `<option value="${h}"${h === when ? ' selected' : ''}>${clock(h)}</option>`).join('')}`;
}

// ------------------------------------------------------------------------------------------------ the weather at an hour
// { state: 'ok', wind, gust, from, rain, air, light } with null for a figure the file does not hold; or a state that says
// why there is none: 'passed' (that hour has gone), 'later' (past the end of the file), 'old' (the file is over a day
// old) or 'none' (it could not be read).
function atHour(doc, day, hour, nowMs) {
  const S = H(); if (!S || !doc || !hour) return { state: 'none' };
  const all = S.hours(doc), h = all.find(x => x.day === day && x.clock === clock(hour));
  if (!all.length) return { state: 'none' };
  if (h ? h.t + 36e5 <= nowMs : `${day} ${hour}` < `${all[0].day} ${all[0].clock.slice(0, 2)}`) return { state: 'passed' };
  if (!S.fromNow(doc, nowMs)) return { state: 'old' };
  if (!h) return { state: 'later' };
  const at = k => (nil(doc.hourly[k] && doc.hourly[k][h.i]) ? null : doc.hourly[k][h.i]);
  return { state: 'ok', wind: at('wind'), gust: at('gust'), from: at('from'), rain: at('rain'), air: at('air'), light: S.light(h.clock, (doc.light || []).find(x => x.date === day)) };
}
const WHY_NOT = { passed: 'this hour has passed', later: 'no forecast this far ahead', old: 'no current forecast', none: 'not known just now' };
const LIGHT = { dark: 'dark', light: 'light', part: 'sunrise or sunset' };
const parts = w => ({
  wind: w.wind === null ? 'wind not known' : `wind ${mph(w.wind)} mph${w.gust === null ? '' : `, gusts ${mph(w.gust)}`}`,
  rain: w.rain === null ? 'rain not known' : w.rain < 0.05 ? 'no rain' : `${w.rain.toFixed(1)} mm of rain`,
  air: w.air === null ? 'air not known' : `air ${Math.round(w.air)} °C`, light: w.light ? LIGHT[w.light] : '' });
// "Wind 9 mph, gusts 16, no rain, air 9 °C, light", or why there is none.
function wxSaid(w) {
  if (w.state !== 'ok') return WHY_NOT[w.state].replace(/^./, c => c.toUpperCase());
  const p = parts(w); return [p.wind, p.rain, p.air, p.light].filter(Boolean).join(', ').replace(/^./, c => c.toUpperCase());
}
// The same in fewer words, for a row in a list: wind, rain and air.
function wxShort(w) {
  if (w.state !== 'ok') return wxSaid(w);
  return [w.wind === null ? 'Wind not known' : `Wind ${mph(w.wind)} mph`, w.rain === null ? 'rain not known' : w.rain < 0.05 ? 'no rain' : `rain ${w.rain.toFixed(1)} mm`, w.air === null ? 'air not known' : `${Math.round(w.air)} °C`].join(', ');
}
// What a watch keeps of the weather at its hour, and reads back; null where there was none to keep.
const wxNote = w => (w.state === 'ok' && [w.wind, w.gust, w.rain, w.air].some(v => v !== null) ? { wind: w.wind, gust: w.gust, rain: w.rain, air: w.air } : null);
// What has moved enough to matter to someone packing a bag. An hourly forecast shifts a little in every run, so small
// moves are not news. These cuts are SwimSignal's choice, not a finding.
const MOVED = { wind: 10, gust: 15, air: 3, rain: 1 };
function wxMoved(was, w) {
  if (!was || w.state !== 'ok') return [];
  const out = [], by = (k, d) => !nil(was[k]) && w[k] !== null && Math.abs(w[k] - was[k]) >= d, mm = v => (v < 0.05 ? 'none' : `${v.toFixed(1)} mm`);
  if (by('wind', MOVED.wind)) out.push(`wind ${mph(w.wind)} mph, was ${mph(was.wind)}`);
  if (by('gust', MOVED.gust)) out.push(`gusts ${mph(w.gust)} mph, were ${mph(was.gust)}`);
  const starts = !nil(was.rain) && w.rain !== null && (was.rain < 0.05) !== (w.rain < 0.05) && Math.max(was.rain, w.rain) >= 0.3;
  if (starts || by('rain', MOVED.rain)) out.push(`rain ${mm(w.rain)}, was ${mm(was.rain)}`);
  if (by('air', MOVED.air)) out.push(`air ${Math.round(w.air)} °C, was ${Math.round(was.air)}`);
  return out;
}
// A watched swim's weather in one line: { text, changed }.
function wxSince(was, w, hour) {
  const moved = wxMoved(was, w), lead = `Weather at ${clock(hour)}`;
  return moved.length ? { text: `${lead}: ${moved.join('; ')}.`, changed: true }
    : { text: `${lead}: ${wxSaid(w).replace(/^./, c => c.toLowerCase())}.${was && w.state === 'ok' && ['wind', 'gust', 'rain', 'air'].some(k => was[k] !== w[k]) ? ' No large change since you began watching.' : ''}`, changed: false };
}
// A place against what the swimmer said suits them, at the hour: returning.js's own rule, given the hour's wind and air
// in place of the day's. The pollution level stays the whole day's.
function suitsAt(suits, P, s, day, prefs, data, nowMs, w) {
  const days = (((s.weather || {}).days) || []).filter(d => d.date !== day), own = w && w.state === 'ok';
  return suits(P, own ? { ...s, weather: { ...(s.weather || {}), days: [...days, { date: day, tmax: w.air, wind_kmh: w.wind }] } } : s, day, prefs, data, nowMs);
}

// ------------------------------------------------------------------------------------------------ side by side
// Up to three places on one day. ctx: { P, day, hour, spots, dayName, level(s), away(s), link(s), water(s) → [temperature,
// level], prefs, fit(s), main and backup: the plan's first place and its plan B, watched(id) }. The rows are grouped by what kind of
// thing they are, each kind named beside its label.
function compareHtml(ctx) {
  const { P, day, hour, spots, dayName } = ctx, n = spots.length, hd = (r, j) => ` headers="${r} pc-s${j}"`;
  const row = (id, label, note, cells) => `<tr class="lab"><th colspan="${n}" id="${id}"><span>${esc(label)}<span class="lab-note">${esc(note)}</span></span></th></tr>`
    + `<tr>${cells.map((c, j) => `<td${hd(id, j)}>${c}</td>`).join('')}</tr>`;
  const notice = s => { const o = P.official(s); return o ? `<b>${esc(o.label)}:</b> ${esc(o.brief)}. ${o.ask}`
    : typeof eaUnchecked === 'function' && eaUnchecked(s) ? `Not read by SwimSignal${/^https:\/\//.test((s.classification || {}).url || '') ? `. <a href="${esc(s.classification.url)}">Check the Environment Agency's page</a>` : ''}` : 'None held by SwimSignal'; };
  const level = s => { const l = ctx.level(s); return `<span class="lvl ${P.cls(l)}">${esc(P.levelWords(l))}</span>`; };
  const sky = s => { const x = (((s.weather || {}).days) || []).find(d => d.date === day) || {};
    return `${nil(x.wind_kmh) ? 'Wind not known' : `Wind up to ${mph(x.wind_kmh)} mph`}<br>${nil(x.tmax) ? 'Air not known' : `Air up to ${esc(x.tmax)} °C`}`; };
  const slot = (s, form) => `<span data-jwx="${form}" data-id="${esc(s.id)}" data-day="${day}" data-hour="${hour}">Reading…</span>`;
  const water = spots.map(ctx.water);
  const acts = s => `<button type="button" class="btn" data-do="plan-watch" data-id="${esc(s.id)}">${ctx.watched(s.id) ? 'Watching' : 'Watch this swim'}</button>`
    + (ctx.main !== s.id ? (ctx.backup === s.id ? '<span class="meta">Your plan B</span>' : `<button type="button" class="textbtn" data-do="plan-b" data-id="${esc(s.id)}">Make plan B</button>`) : '');
  return `<section class="nx-sheetbox jw-compare"><h2>${n} places, ${esc(dayName)}${hour ? ` at ${clock(hour)}` : ''}</h2>
    <p class="meta">Not in order of merit. Nothing here is a safety check.</p>
    <div class="cmp-scroll" tabindex="0" role="region" aria-label="Places side by side"><table class="cmp" style="--cols:${n}">
    <thead><tr>${spots.map((s, j) => `<th scope="col" id="pc-s${j}"><a href="${ctx.link(s)}">${esc(s.name)}</a><span class="meta">${esc(ctx.away(s))}</span></th>`).join('')}</tr></thead><tbody>
    ${row('pc-off', 'Official notice', 'From its publisher. It comes first', spots.map(notice))}
    ${row('pc-lv', 'Sewage pollution risk', `Predicted for the whole of ${dayName}, never for one hour`, spots.map(level))}
    ${hour ? row('pc-wx', `Weather at ${clock(hour)}`, 'Forecast for that hour', spots.map(s => slot(s, 'cell'))) : row('pc-wx', 'Weather', `Forecast, the most on ${dayName}. Pick a time for one hour's`, spots.map(sky))}
    ${ctx.prefs ? row('pc-fit', 'What suits you', hour ? `Your choices, with the wind and air at ${clock(hour)}` : 'Your choices, for the whole day', spots.map(s => (hour ? slot(s, 'fit') : esc(ctx.fit(s) || 'The advice comes first')))) : ''}
    ${row('pc-wt', 'Water temperature', 'Today, not on the day of the swim', water.map(w => w[0]))}
    ${row('pc-rl', 'Water level', 'At the gauge now. Not part of the risk', water.map(w => w[1]))}
    <tr class="jw-acts">${spots.map((s, j) => `<td headers="pc-s${j}">${acts(s)}</td>`).join('')}</tr>
    </tbody></table></div></section>`;
}
// ------------------------------------------------------------------------------------------------ in the page
// A placeholder is filled when its place's hourly file is read:
//   data-jwx="line" | "short" | "cell" | "fit", data-id, data-day, data-hour   the weather at that hour, or the choices against it;
//   data-jwatch, data-id, data-day                                   what has changed in a watched swim's weather.
let A = null;
const init = api => { A = api; };
function withDoc(id, then) { const S = H(); if (!S) return then(null); const got = S.load(id); if (got && typeof got.then === 'function') got.then(then); else then(got); }
function mount(root) {
  if (!A || !root) return;
  for (const el of root.querySelectorAll('[data-jwx]')) { const { id, day, hour, jwx } = el.dataset, s = A.spot(id);
    withDoc(id, doc => { if (!el.isConnected || !s) return; const w = atHour(doc, day, hour, A.now());
      if (jwx === 'fit') { el.textContent = A.fit(s, day, w) || 'The advice comes first'; return; }
      if (jwx === 'cell') { const p = w.state === 'ok' ? parts(w) : null; el.innerHTML = p ? [p.wind, p.rain, p.air, p.light].filter(Boolean).map(t => esc(t.replace(/^./, c => c.toUpperCase()))).join('<br>') : esc(wxSaid(w)); return; }
      const fit = A.fit(s, day, w); el.innerHTML = `<b>${clock(hour)}</b> ${esc(jwx === 'short' ? wxShort(w) : wxSaid(w))}${fit ? `<span class="jw-fit">${esc(fit)}</span>` : ''}`; }); }
  for (const el of root.querySelectorAll('[data-jwatch]')) { const w = A.watch(el.dataset.id, el.dataset.day); if (!w || !w.hour) { el.hidden = true; continue; }
    withDoc(w.id, doc => { if (!el.isConnected) return; const r = wxSince(w.wx, atHour(doc, w.day, w.hour, A.now()), w.hour); el.textContent = r.text; el.classList.toggle('is-changed', r.changed); }); }
}
// The weather at an hour as a watch keeps it, once its file is read.
const noteFor = (id, day, hour) => new Promise(res => withDoc(id, doc => res(wxNote(atHour(doc, day, hour, A ? A.now() : Date.now())))));

const PVJourney = { HOURS, hourOf, clock, options, atHour, wxSaid, wxShort, wxNote, wxMoved, wxSince, suitsAt, compareHtml, init, mount, noteFor };
if (typeof window !== 'undefined') window.PVJourney = PVJourney;
if (typeof module === 'object' && module.exports) module.exports = PVJourney;
})();
