// Five days here: one grid for a place's next five days (docs/DESIGN.md, "Five days here and what each reading is
// worth", 21 December 2026). Each column is a day; each row is one thing a swimmer plans round, drawn from the figures the
// page already holds and nothing more: the pollution level (the day strip's own words), the rain in the 2 days to
// midday, the river's level at its gauge, the water's temperature, and the air and wind. A tap on a column reads that day
// in full sentences under the grid; the day shown above stays as it is, and a link changes it.
//
// Rules this keeps (docs/DESIGN.md, 20 October and 15 December 2026):
// - a day with no figure says "no figure" or "not forecast", never 0, never a blank that reads as fine;
// - a forecast or an estimate is never drawn as a reading: each row says which it is;
// - the river's level and the water's temperature are never part of the pollution level, and the grid says so once;
// - official advice stays above in full (app.js draws it first); the grid says it applies when there is one;
// - no percentage is shown (20 October 2026).
// Under the grid, "How current is each input" gives every source its own time and age, with "older than usual" only
// where the page already says so (the forecast's issue, the gauge's reading). A rain or temperature forecast's age is
// stated and not judged: no rule for it has been decided.
//
// window.FiveDays.model(s, data, nowMs, P) is pure and tested in node; .html(m) draws it; .mount(root) binds the taps.
(function () {
'use strict';
const esc = v => String(v === null || v === undefined ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const isNum = v => typeof v === 'number' && Number.isFinite(v);
const mph = k => Math.round(k * 0.621371);   // the wind is stored in km/h and said in mph, as on a beach's page
const UK = 'Europe/London';
const hm = t => new Date(t).toLocaleTimeString('en-GB', { timeZone: UK, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
const dayWord = t => new Date(t).toLocaleDateString('en-GB', { timeZone: UK, weekday: 'short', day: 'numeric', month: 'short' });
const ukDay = t => new Date(t).toLocaleDateString('en-CA', { timeZone: UK });
const noon = d => new Date(`${d}T12:00:00Z`);
const longDay = d => noon(d).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' });
const ago = (t, nowMs) => { const m = Math.max(0, Math.round((nowMs - t) / 6e4));
  return m < 60 ? `${m} min` : m < 36 * 60 ? `${Math.round(m / 60)} h` : `${Math.round(m / 1440)} days`; };
// "14:08 today", "07:37 yesterday", else "07:37 on Sat 19 Dec": a time with the day it belongs to.
const at = (t, nowMs) => `${hm(t)} on ${dayWord(t)}`;
const mm = v => v === 0 ? '0' : v < 0.1 ? '0.1' : v < 1 ? v.toFixed(1) : String(Math.round(v));

// The rain row: the figure is the forecast rain in the 2 days to midday that day (days[].rain_48h_mm). It is a figure only
// when the build had all of the rain forecast for it (rain_missing_share 0); a part-missing day says so.
function rainOf(d) {
  if (!d) return { v: null, said: 'no figure', why: 'No rain forecast for this day.' };
  if (!isNum(d.rain_48h_mm)) return { v: null, said: 'no figure', why: 'The rain forecast has no figure for this day.' };
  if (isNum(d.rain_missing_share) && d.rain_missing_share > 0) return { v: null, said: 'part missing',
    why: 'Part of the rain forecast is missing for this day, so there is no total. That is not a forecast of no rain.' };
  return { v: d.rain_48h_mm, said: `${mm(d.rain_48h_mm)} mm`, why: `${mm(d.rain_48h_mm)} mm of rain forecast in the 2 days to midday.` };
}

// The river row. Today is the gauge's last reading (or "no current reading" when it is stale, never the old figure as
// today's); the next days are the level forecast outing.js keeps (aheadCurrent drops an expired or superseded row), for
// three days at most; after that, "not forecast". Rivers only: a lake has no such row here.
function levelOf(s, iso, today, nowMs, lead) {
  const rs = s.river_state;
  if (!rs || s.kind === 'lake') return null;
  const BAND = typeof OUT_AHEAD_BAND !== 'undefined' ? OUT_AHEAD_BAND : { low: 'low', normal: 'usual', high: 'high', 'very high': 'very high' };
  const where = rs.station ? `at ${rs.station}` : 'at the nearest gauge';
  if (iso === today) {
    if (rs.stale || !isNum(rs.level_m) || !BAND[rs.label]) return { kind: 'none', said: 'no reading', why: `No current reading ${where}. That is not a level of usual.` };
    const t = Date.parse(rs.observed_at);
    return { kind: 'reading', said: BAND[rs.label], tag: 'reading', why: `${rs.level_m.toFixed(2)} m ${where}, read ${Number.isFinite(t) ? at(t, nowMs) : 'at a time not given'}: ${BAND[rs.label]} for this gauge.` };
  }
  const rows = typeof aheadCurrent === 'function' ? aheadCurrent(rs, nowMs) : [];
  const a = rows.find(x => x.day === iso);
  if (a && BAND[a.band]) return { kind: 'forecast', said: BAND[a.band], tag: 'forecast', why: `Forecast ${where}: ${BAND[a.band]} for this gauge. An estimate from a recent reading and the rain forecast, not a reading.` };
  return { kind: 'none', said: lead > 3 ? 'not forecast' : 'no forecast', why: lead > 3 ? 'The river level is forecast three days ahead and no further.' : `No river level forecast ${where} for this day.` };
}

// Windermere's reading (lake_outflow.py) can differ from the estimate by a degree or two, so the estimate points to it.
const outflowOf = s => { const w = s.water_temp; return w && w.close && isNum(w.temp_c) && Date.now() - Date.parse(w.observed_at) < 24 * 3600e3 ? ` The sensor ${w.where}, read ${w.temp_c.toFixed(1)}\u00a0°C: go by that first.` : ''; };
// The water row: an estimate for every day it has (today's, then four more), with its give or take. It is never a reading
// here: a measured temperature is a separate tile on the page.
function waterOf(s, iso, today) {
  if (iso === today) { const e = s.water_temp_est; if (e && isNum(e.temp_c)) return { v: e.temp_c, said: `${Math.round(e.temp_c)}°`, tag: 'estimate',
    why: `Water about ${Math.round(e.temp_c)} °C${isNum(e.within_c) ? `, typically within ${e.within_c}\u00a0°C` : ''}${isNum(e.low_c) && isNum(e.high_c) ? `, likely ${e.low_c} to ${e.high_c}\u00a0°C` : ''}. An estimate from the weather, not a reading.${outflowOf(s)}` }; }
  const w = s.water_temp_days, d = w && (w.days || []).find(x => x.date === iso);
  if (d && isNum(d.temp_c)) return { v: d.temp_c, said: `${Math.round(d.temp_c)}°`, tag: 'estimate',
    why: `Water about ${Math.round(d.temp_c)} °C${isNum(w.give_or_take_c) ? `, give or take ${w.give_or_take_c}\u00a0°C` : ''}. An estimate from the weather, not a reading.` };
  return { v: null, said: 'no figure', why: 'No water temperature estimate for this day.' };
}

function airOf(s, iso) {
  const w = s.weather && (s.weather.days || []).find(x => x.date === iso);
  if (!w || !isNum(w.tmax)) return { said: 'no figure', wind: null, why: 'No weather forecast for this day.' };
  const wind = isNum(w.wind_kmh) ? mph(w.wind_kmh) : null, gust = isNum(w.gust_kmh) ? mph(w.gust_kmh) : null;
  return { said: `${Math.round(w.tmax)}°`, wind: wind === null ? null : `${Math.round(wind)}`,
    why: `Air up to ${Math.round(w.tmax)} °C${wind === null ? '' : `, wind ${wind} mph${gust === null ? '' : ` with gusts to ${gust}`}`}, all forecast.${w.sunrise ? ` Light from ${w.sunrise} to ${w.sunset}.` : ''}` };
}

// Where each input is from and how old it is. Every line is a fact with a time; "older than usual" only where the page's
// own rule says it (the issue, the gauge). An input with no time says so.
function sources(s, data, nowMs, P) {
  const out = [];
  const iss = P.issuedWords(data, nowMs), t0 = Date.parse(data.generated_at);
  out.push({ k: 'Pollution forecast', t: t0, text: Number.isFinite(t0) ? at(t0, nowMs) : 'time not given', old: iss.stale, note: iss.stale ? 'older than usual' : '' });
  const n = s.now || {}, feeds = (typeof P.feedTimes === 'function' ? P.feedTimes(s, nowMs) : []);
  if (feeds.length) { const lo = feeds[0], hi = feeds[feeds.length - 1];
    out.push({ k: 'Overflow monitors', t: lo, text: hi - lo > 15 * 6e4 ? `${hm(lo)} to ${hm(hi)} on ${dayWord(lo)}` : at(lo, nowMs), old: false, note: '' }); }
  else if (n.monitored_upstream) out.push({ k: 'Overflow monitors', t: null, text: 'no feed time within the last 6 hours', old: true, note: 'no current time' });
  const rs = s.river_state;
  if (rs && s.kind !== 'lake') { const t = Date.parse(rs.observed_at);
    out.push({ k: `River gauge${rs.station ? `, ${rs.station}` : ''}`, t, text: Number.isFinite(t) ? at(t, nowMs) : 'no reading time', old: !!rs.stale, note: rs.stale ? 'older than usual' : '' }); }
  const re = s.assumptions && s.assumptions.rain_ensemble, rt = re && Date.parse(re.issued_at);
  if (Number.isFinite(rt)) out.push({ k: 'Rain forecast', t: rt, text: `issued ${at(rt, nowMs)}`, old: false, note: '' });
  const wt = s.water_temp_days && Date.parse(s.water_temp_days.forecast_at);
  if (Number.isFinite(wt)) out.push({ k: 'Water temperature estimate', t: wt, text: `worked out ${at(wt, nowMs)}`, old: false, note: '' });
  return out;
}

function model(s, data, nowMs, P) {
  if (!s || !data || !P || !(s.days || []).length || !P.dayTabs) return null;
  const tabs = P.dayTabs(s, data), today = ukDay(nowMs), by = new Map((s.days || []).map(d => [d.date, d]));
  const cols = tabs.map((t, i) => { const d = by.get(t.date), lead = Math.max(0, Math.round((noon(t.date) - noon(today)) / 864e5));
    return { date: t.date, name: t.name, dom: t.dom, long: longDay(t.date), level: t.level, cls: t.cls, short: t.short, said: t.said, isToday: t.date === today,
      rain: rainOf(d), river: levelOf(s, t.date, today, nowMs, lead), water: waterOf(s, t.date, today), air: airOf(s, t.date), lead, i }; });
  if (!cols.length) return null;
  const o = P.official(s);
  return { id: s.id, name: s.name, cols, hasRiver: cols.some(c => c.river), official: o ? { restricts: !!o.restricts, notice: o.notice !== false, title: o.title } : null,
    daily: tabs.some(t => t.cls), sources: sources(s, data, nowMs, P), issued: P.issuedWords(data, nowMs) };
}

// The same day as rows with a name each, for a page whose heading already gives the day and its level.
const factsOf = c => [['Rain', c.rain.why], c.river ? ['River', c.river.why] : null, ['Water', c.water.why], ['Air', c.air.why]].filter(x => x && x[1]);

// One column's reading, in words, for the line under the grid and for a screen reader.
function readOf(c, m) {
  const level = c.cls ? `${c.said.replace(/^[^:]*: /, '').replace(/^./, x => x.toUpperCase())}.` : `${c.said.replace(/^[^:]*: /, '')}.`;
  return [`${c.long}.`, level, c.rain.why, c.river ? c.river.why : '', c.water.why, c.air.why].filter(Boolean).join(' ');
}

const ROWS = [
  ['Pollution', 'level'], ['Rain', 'rain'], ['River', 'river'], ['Water', 'water'], ['Air', 'air']];
function cell(c, key, m) {
  if (key === 'level') return `<span class="fd-lvl ${esc(c.cls || '')}">${c.short ? '<i class="fd-mark" aria-hidden="true"></i>' : ''}${esc(c.short || (m.daily ? 'No forecast' : 'No daily level'))}</span>`;
  if (key === 'rain') return `<span class="fd-v${c.rain.v === null ? ' none' : ''}">${esc(c.rain.v === null ? c.rain.said : mm(c.rain.v))}</span>`;
  if (key === 'river') return c.river ? `<span class="fd-v ${c.river.kind}">${esc(c.river.said)}</span>` : '';
  if (key === 'water') return `<span class="fd-v ${c.water.v === null ? 'none' : 'est'}">${esc(c.water.said)}</span>`;
  return `<span class="fd-v${c.air.wind === null ? ' none' : ''}">${esc(c.air.said)}${c.air.wind !== null ? `<small>${esc(c.air.wind)}</small>` : ''}</span>`;
}
const rowNote = { level: 'the day strip\'s level', rain: 'mm, forecast', river: 'gauge level', water: 'estimate', air: 'high, wind mph' };

function html(m, pick, linkFor) {
  if (!m) return '';
  const rows = ROWS.filter(([, k]) => k !== 'river' || m.hasRiver);
  const sel = m.cols.find(c => c.date === pick) || m.cols.find(c => c.isToday) || m.cols[0];
  const head = m.cols.map(c => `<th scope="col" class="fd-h${c.isToday ? ' on' : ''}"><button type="button" class="fd-col" data-fd="${esc(c.date)}" aria-pressed="${c.date === sel.date}" aria-label="${esc(`${c.name} ${c.dom}, ${c.short ? `${c.short.toLowerCase()} risk` : 'no forecast'}`)}">${esc(c.name)}<span>${esc(c.dom)}</span></button></th>`).join('');
  const body = rows.map(([label, key]) => `<tr><th scope="row" class="fd-r">${esc(label)}<small>${esc(rowNote[key])}</small></th>${m.cols.map(c => `<td class="fd-c${c.date === sel.date ? ' sel' : ''}" data-fd-cell="${esc(c.date)}">${cell(c, key, m)}</td>`).join('')}</tr>`).join('');
  const reads = m.cols.map(c => `<p class="fd-read" data-fd-read="${esc(c.date)}"${c.date === sel.date ? '' : ' hidden'}>${esc(readOf(c, m))}${linkFor ? ` <a href="${esc(linkFor(c))}">Show ${esc(c.isToday ? 'today' : c.name)} above</a>` : ''}</p>`).join('');
  const adv = m.official ? `<p class="fd-adv" role="note"><b>${m.official.notice ? m.official.restricts ? 'Official advice applies here.' : 'An official notice applies here.' : `${esc(m.official.title)}.`}</b> It comes before every row below and is not changed by any of them.</p>` : '';
  const src = m.sources.map(x => `<li><span>${esc(x.k)}</span> ${esc(x.text)}${Number.isFinite(x.t) ? `<span class="fd-age" data-fd-t="${x.t}"></span>` : ''}${x.note ? ` <b class="fd-old">${esc(x.note)}</b>` : ''}</li>`).join('');
  return `<section class="fivedays" id="fivedays" aria-labelledby="fivedays-h"><h2 id="fivedays-h">The next five days</h2>
    <p class="sec-lede">One row for each thing worth checking, one column for each day. Tap a day to read it in words.</p>${adv}
    <div class="fd-scroll"><table class="fd" aria-describedby="fd-foot"><caption class="sr">${esc(m.name)}: the next five days</caption><thead><tr><td></td>${head}</tr></thead><tbody>${body}</tbody></table></div>
    <div class="fd-reads" role="status" aria-live="polite">${reads}</div>
    <p class="meta" id="fd-foot">The pollution row is the day strip's own level. It is the sewage-spill forecast joined with the water's standing record where there is one (the Environment Agency's rating, algae, recent samples), so a poor rating can show High on a day with few spills. ${m.hasRiver ? "The river's level, the water's temperature and the rain are separate: a usual river can still carry sewage, and a warm day says nothing about bacteria." : "The water's temperature and the rain are separate: a warm day says nothing about bacteria."} A forecast, not a water test.</p>
    <details class="fd-fresh"><summary>How current is each input</summary><ul class="fd-src">${src}</ul>
    <p class="meta">A time is when the input was made or read, in UK time. Where one is missing, its row says so and is never read as fine.</p></details></section>`;
}

function mount(root, nowMs) {
  const box = (root || document).querySelector('#fivedays'); if (!box || box.dataset.bound) return; box.dataset.bound = '1';
  const pick = d => { for (const b of box.querySelectorAll('button[data-fd]')) b.setAttribute('aria-pressed', String(b.dataset.fd === d));
    for (const c of box.querySelectorAll('[data-fd-cell]')) c.classList.toggle('sel', c.dataset.fdCell === d);
    for (const r of box.querySelectorAll('[data-fd-read]')) r.hidden = r.dataset.fdRead !== d; };
  // The ages are filled here and not in the page's own HTML, which is built once and read later.
  for (const a of box.querySelectorAll('[data-fd-t]')) { const t = +a.dataset.fdT, n = Number.isFinite(nowMs) ? nowMs : Date.now(); if (Number.isFinite(t)) a.textContent = `, ${ago(t, n)} ago`; }
  box.addEventListener('click', e => { const b = e.target.closest && e.target.closest('button[data-fd]'); if (b) pick(b.dataset.fd); });
  box.addEventListener('keydown', e => { const b = e.target.closest && e.target.closest('button[data-fd]');
    if (!b || !/^Arrow(Left|Right)$/.test(e.key)) return;
    const all = [...box.querySelectorAll('button[data-fd]')], i = all.indexOf(b) + (e.key === 'ArrowRight' ? 1 : -1), n = all[i];
    if (n) { e.preventDefault(); n.focus(); pick(n.dataset.fd); } });
}

const api = { model, html, mount, readOf, factsOf, rainOf, levelOf, waterOf, airOf, sources };
if (typeof module === 'object' && module.exports) module.exports = api; else window.FiveDays = api;
})();
