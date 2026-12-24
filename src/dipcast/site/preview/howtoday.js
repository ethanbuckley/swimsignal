// How today compares, on a place's page (docs/HOW-TODAY-COMPARES-2026-12.md): the level at the gauge, the rain of the
// last 30 days and the water temperature, each against the same gauge's own past, then a calendar of past months.
// The figures are src/dipcast/place_past.py's, in the place's own file (`how_today`); the calendar has a file of its
// own, asked for when it is opened.
//
// - Every comparison names its years. "Usual" and "normal" are not said, and no risk colour is used: more is not worse.
// - What cannot be compared is said, and is never put down as good. A month with too few readings is hatched.
// - It says nothing about clean or safe water, and sets no level.
//
// app.js calls HowToday.slot(detail, now) when it draws a place, and HowToday.mount(root) after.
(function () {
'use strict';
const HT_MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const HT_LEAST = 5, HT_ROWS = 6, HT_FRESH_H = 24, HT_RAIN_DAYS = 6;
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const isNum = v => typeof v === 'number' && Number.isFinite(v);
const count = (n, one, many) => `${n.toLocaleString('en-GB')} ${n === 1 ? one : many || `${one}s`}`;
const dayOf = (d, o) => new Date(`${d}T12:00:00Z`).toLocaleDateString('en-GB', { timeZone: 'UTC', day: 'numeric', month: 'long', ...o });
const clock = t => new Date(t).toLocaleTimeString('en-GB', { timeZone: 'Europe/London', hour: '2-digit', minute: '2-digit' });
const dayAt = t => new Date(t).toLocaleDateString('en-GB', { timeZone: 'Europe/London', day: 'numeric', month: 'long' });
const mid = v => { const s = [...v].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
// "2006 to 2025" when no year between is missing; a run with gaps says how many years it has.
const htYears = ys => (ys.length === 1 ? String(ys[0]) : ys[ys.length - 1] - ys[0] === ys.length - 1 ? `${ys[0]} to ${ys[ys.length - 1]}` : `${ys.length} years between ${ys[0]} and ${ys[ys.length - 1]}`);

const WORDS = { level: { low: 'Lower than most', middle: 'Middle range', high: 'Higher than most' }, temp: { low: 'Colder than most', middle: 'Middle range', high: 'Warmer than most' } };
const SAID = { level: { low: 'Lower than on 9 in 10 days', middle: 'Within the middle 8 in 10 days', high: 'Higher than on 9 in 10 days' },
  temp: { low: 'Colder than 9 in 10 readings', middle: 'Within the middle 8 in 10 readings', high: 'Warmer than 9 in 10 readings' } };

// The comparisons still fresh enough to show, each as one shape: its name, figure, headline, sentence and chart.
function htRows(h, nowMs) {
  const out = [], fresh = at => { const a = nowMs - Date.parse(at); return a >= -36e5 && a < HT_FRESH_H * 36e5; };
  if (!h) return out;
  const L = h.level, R = h.rain, T = h.temp;
  if (L && fresh(L.at)) out.push({ key: 'level', name: L.water === 'lake' ? 'Lake level' : 'River level', fig: `${L.v.toFixed(2)} m`, head: WORDS.level[L.band],
    said: `${SAID.level[L.band]} in the same weeks of ${htYears(L.years)}.`, v: L.v, lo: L.lo, hi: L.hi, years: L.by_year, unit: 'm', dp: 2, each: 'middle day of the same weeks' });
  if (R && nowMs - Date.parse(`${R.to}T12:00:00Z`) < HT_RAIN_DAYS * 864e5) {
    const n = R.by_year.length, wet = R.wetter >= R.drier, k = wet ? R.wetter : R.drier;
    out.push({ key: 'rain', name: 'Rain in 30 days', fig: `${R.v} mm`, head: R.wetter === R.drier ? 'Middle of past years' : `${wet ? 'Wetter' : 'Drier'} than ${k} of ${n} years`,
      said: `The 30 days to ${dayOf(R.to)}, against the same days of ${htYears(R.by_year.map(y => y[0]))}.`, v: R.v, years: R.by_year, unit: 'mm', dp: 0, zero: true, each: 'same 30 days' });
  }
  if (T && fresh(T.at)) out.push({ key: 'temp', name: 'Water temperature', fig: `${T.v.toFixed(1)} °C`, head: WORDS.temp[T.band],
    said: `${SAID.temp[T.band]} in the same weeks of ${htYears(T.years)}.`, v: T.v, lo: T.lo, hi: T.hi, years: T.by_year, unit: '°C', dp: 1, each: 'middle day of the same weeks' });
  return out;
}

// One mark a year, oldest on the left, and now at the right with a line back across them. Rain stands up from none;
// a level or a temperature is a dot, because its zero is the gauge's own mark, with the middle 8 in 10 shaded.
function htChart(q) {
  const ys = q.years.map(y => y[0]), vals = [...q.years.map(y => y[1]), q.v, ...(q.zero ? [0] : [q.lo, q.hi])], a = Math.min(...vals), b = Math.max(...vals), pad = q.zero ? 0 : (b - a || 1) * .08;
  const y = v => ((v - a + pad) / ((b - a || 1) + 2 * pad) * 100).toFixed(1), first = ys.length ? ys[0] : 0, n = ys.length ? ys[ys.length - 1] - first + 1 : 0;
  const x = yr => ((yr - first + .5) / n * 100).toFixed(2), f = v => `${v.toFixed(q.dp)} ${q.unit}`;
  const top = q.years.reduce((m, c) => (!m || c[1] > m[1] ? c : m), null), low = q.years.reduce((m, c) => (!m || c[1] < m[1] ? c : m), null);
  const said = `Now ${f(q.v)}.${q.zero ? '' : ` The middle 8 in 10 were between ${f(q.lo)} and ${f(q.hi)}.`}${top ? ` By year, the ${q.each}: lowest ${low[0]}, ${f(low[1])}; highest ${top[0]}, ${f(top[1])}.` : ''}`;
  return `<div class="ht-chart${q.zero ? ' bars' : ''}" role="img" tabindex="0" data-marks="x" aria-label="${esc(said)}"><div class="ht-plot">${q.zero ? '' : `<i class="ht-band" style="bottom:${y(q.lo)}%;height:${(y(q.hi) - y(q.lo)).toFixed(1)}%"></i>`}<span class="ht-yrs" style="--n:${n || 1}">${q.years.map(([yr, v]) => (q.zero ? `<i data-say="${yr}: ${f(v)}" style="left:${x(yr)}%;height:${y(v)}%"></i>` : `<i data-say="${yr}: ${f(v)}" style="left:${x(yr)}%;bottom:${y(v)}%"></i>`)).join('')}</span><i class="ht-line" style="bottom:${y(q.v)}%"></i><i class="ht-now" data-say="Now: ${f(q.v)}" style="bottom:${y(q.v)}%"></i></div>
    <div class="ht-x"><span>${n ? ys[0] : ''}</span><span>${n > 1 ? ys[ys.length - 1] : ''}</span><b>Now</b></div></div>`;
}

const list = xs => (xs.length < 2 ? xs.join('') : `${xs.slice(0, -1).join(', ')} or ${xs[xs.length - 1]}`);
const away = q => (isNum(q.km) && q.km >= .5 ? `${q.km} km ${q.way ? `${q.way} along the river` : 'from here'}` : 'beside this place');
// How each figure was made and what it cannot say. Everything the two season tiles said stays here.
function htHow(h, rows) {
  const has = k => rows.some(r => r.key === k), out = [];
  if (has('level')) out.push(`<p><b>${h.level.water === 'lake' ? 'Lake' : 'River'} level.</b> The gauge at ${esc(h.level.gauge)}, ${esc(away(h.level))}, read ${h.level.v.toFixed(2)} m at ${clock(h.level.at)} on ${dayAt(h.level.at)}. It is set against ${count(h.level.days, 'day')} within 15 days of the same date, each taken as the middle of its lowest and highest. 8 in 10 of them were between ${h.level.lo.toFixed(2)} m and ${h.level.hi.toFixed(2)} m, the shaded band. Metres are from the gauge's own mark, not the depth of the water.</p>`);
  if (has('rain')) out.push(`<p><b>Rain.</b> Daily totals at the ${esc(h.rain.gauge)} rain gauge, ${esc(away(h.rain))}. The newest totals come two or three days late, so the 30 days end on ${dayOf(h.rain.to)}. A year with more than 2 of the 30 days missing is left out. Rain higher up the valley can differ.</p>`);
  if (has('temp')) out.push(`<p><b>Water temperature.</b> The sensor ${esc(h.temp.gauge)}, ${esc(away(h.temp))}, read ${h.temp.v.toFixed(1)} °C at ${clock(h.temp.at)} on ${dayAt(h.temp.at)}, so the water where you swim may differ. It is set against every hourly reading there within 15 days of the same date: ${count(h.temp.days, 'day')} in ${count(h.temp.years.length, 'year')}. 8 in 10 were between ${h.temp.lo.toFixed(1)} °C and ${h.temp.hi.toFixed(1)} °C.${h.temp.years.length < 10 ? ' That is a short record, and one more year unlike the others would move the range.' : ''}</p>`);
  return `${out.join('')}<p>These are measurements against past measurements, not a forecast. They say nothing about whether the water is clean or safe to swim in. The newest readings have not been checked by the Environment Agency yet, and days it marks suspect or missing are left out.</p>
    <p class="small">Readings: Environment Agency <a href="https://environment.data.gov.uk/hydrology/doc/reference">Hydrology</a> and flood-monitoring data, © Environment Agency copyright and/or database right, <a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">Open Government Licence v3.0</a>.</p>`;
}

function slot(detail, nowMs) {
  const h = detail && detail.how_today, rows = htRows(h, nowMs); if (!rows.length) return '';
  const names = { level: 'the level', rain: 'rain', temp: 'water temperature' }, lack = Object.keys(names).filter(k => !rows.some(r => r.key === k)).map(k => names[k]);
  return `<section class="ht" id="howtoday" aria-labelledby="ht-h"><h2 id="ht-h">How today compares</h2>
    <ul class="ht-rows n${rows.length}">${rows.map(q => `<li class="ht-${q.key}"><div class="ht-t"><h3>${esc(q.name)} <span>${esc(q.fig)}</span></h3><p class="ht-head">${esc(q.head)}</p><p class="ht-said">${esc(q.said)}</p></div>${htChart(q)}</li>`).join('')}</ul>
    <p class="ht-key"><span><i class="k-yr"></i>one mark a year</span>${rows.some(q => !q.zero) ? '<span><i class="k-band"></i>middle 8 in 10</span>' : ''}<span><i class="k-now"></i>now</span></p>
    ${lack.length ? `<p class="ht-lack">No comparison here for ${esc(list(lack))}: there is no current reading with a long enough record. That is a gap, not a good sign.</p>` : ''}
    ${h.calendar ? `<details class="wl-fold ht-cal" data-ht-cal="${esc(h.calendar)}"><summary>Past months and years</summary><div class="ht-body"><p class="ht-wait" role="status">Reading the past months.</p></div></details>` : ''}
    <details class="wl-fold ht-how"><summary>How this is worked out, and its limits</summary>${htHow(h, rows)}</details></section>`;
}
// The two season tiles this section takes in: app.js leaves them out where it already says the same.
const covers = (detail, nowMs, key) => htRows(detail && detail.how_today, nowMs).some(r => r.key === (key === 'water_season' ? 'temp' : 'level'));

// ------------------------------------------------------------------ the calendar

// What the file holds, in one shape: cells[year][month] = [value, how many] or null.
function htMeasures(doc) {
  const T = doc.temp, L = doc.level, R = doc.rain, out = [];
  if (L) out.push({ key: 'level', chip: L.water === 'lake' ? 'Lake level' : 'River level', unit: 'm', dp: 2, cells: L.months, n: 'day', most: 'Highest', least: 'Lowest', where: `The middle day of each month, at the ${L.gauge} gauge.` });
  if (R) out.push({ key: 'rain', chip: 'Rain', unit: 'mm', dp: 0, zero: true, cells: R.months, n: 'day', most: 'Wettest', least: 'Driest', where: `Each month's total, at the ${R.gauge} gauge, ${R.km} km away.` });
  if (T) out.push({ key: 'temp', chip: 'Water temperature', unit: '°C', dp: 1, cells: T.months, n: T.visits ? 'reading' : 'day', most: 'Warmest', least: 'Coldest', visits: !!T.visits,
    where: T.visits ? `The middle of the readings taken on sampling visits to ${T.gauge}, May to September only.` : `The middle day of each month, from the sensor ${T.gauge}.` });
  return out.filter(m => Object.values(m.cells).some(r => r.some(Boolean)));
}
// Five steps, even from the lowest cell to the highest (from none for rain).
function htStep(m) {
  const all = Object.values(m.cells).flat().filter(Boolean).map(c => c[0]), lo = m.zero ? 0 : Math.min(...all), hi = Math.max(...all);
  return v => (hi > lo ? Math.min(4, Math.floor((v - lo) / (hi - lo) * 5)) : 2);
}
// The sentence over the calendar. A month with fewer than five years is not ranked.
function htSeason(m) {
  const got = HT_MONTHS.map((name, i) => { const v = Object.entries(m.cells).filter(([, r]) => r[i]).map(([y, r]) => [+y, r[i][0]]); return { name, v }; }).filter(x => x.v.length >= HT_LEAST).map(x => ({ ...x, mid: mid(x.v.map(q => q[1])) }));
  if (got.length < 2) return 'Too few years of records to rank the months.';
  const top = got.reduce((a, b) => (b.mid > a.mid ? b : a)), low = got.reduce((a, b) => (b.mid < a.mid ? b : a)), f = v => `${v.toFixed(m.dp)} ${m.unit}`;
  const least = Math.min(...got.map(x => x.v.length)), short = HT_MONTHS.length - got.length;
  return `${m.most} in the middle year: ${top.name}, ${f(top.mid)}. ${m.least}: ${low.name}, ${f(low.mid)}. From ${least} or more years for each month${short ? `; ${count(short, 'month has', 'months have')} too few to rank` : ''}.`;
}
function htRead(m, y, i, today) {
  const c = m.cells[y] && m.cells[y][i], when = `${HT_MONTHS[i]} ${y}`, ty = +today.slice(0, 4), tm = +today.slice(5, 7) - 1;
  if (c) return `<b>${when}</b> ${c[0].toFixed(m.dp)} ${m.unit}, from ${count(c[1], m.n)}.`;
  if (+y === ty && i > tm) return `<b>${when}</b> Not here yet.`;
  if (+y === ty && i === tm && !m.visits) return `<b>${when}</b> ${m.key === 'rain' ? 'The month is not over, so it has no total yet.' : 'Too few days so far.'}`;
  return `<b>${when}</b> ${m.visits && (i < 4 || i > 8) ? 'No figure: only May to September are held.' : 'No record, or too few readings to give a figure.'}`;
}
function htTable(m, today, open) {
  const step = htStep(m), ty = +today.slice(0, 4), tm = +today.slice(5, 7) - 1, years = Object.keys(m.cells).map(Number).filter(y => m.cells[y].some(Boolean)).sort((a, b) => b - a), shown = open ? years : years.slice(0, HT_ROWS);
  return `<table class="ht-table" tabindex="0" aria-label="${esc(`${m.chip} by month and year. The arrow keys read a month.`)}"><thead><tr><th scope="col"><span class="sr">Year</span></th>${HT_MONTHS.map((n, i) => `<th scope="col" abbr="${n}"${i === tm ? ' class="is-now"' : ''}>${n[0]}</th>`).join('')}</tr></thead>
    <tbody>${shown.map(y => `<tr><th scope="row">${y}</th>${m.cells[y].map((c, i) => `<td data-y="${y}" data-m="${i}" class="${c ? `s${step(c[0])}` : y === ty && i >= tm ? 'ahead' : 'gap'}"><span class="sr">${c ? `${c[0].toFixed(m.dp)} ${m.unit}` : 'no figure'}</span></td>`).join('')}</tr>`).join('')}</tbody></table>
    <p class="ht-key"><span>Less <i class="s0"></i><i class="s1"></i><i class="s2"></i><i class="s3"></i><i class="s4"></i> More</span><span><i class="gap"></i>no record, or too few readings</span></p>
    ${years.length > HT_ROWS ? `<button type="button" class="ht-more" data-ht-open aria-expanded="${open}">${open ? 'Show fewer years' : `Show all ${years.length} years, from ${years[years.length - 1]}`}</button>` : ''}`;
}
function calendar(el, doc) {
  const ms = htMeasures(doc); let m = ms[0], open = false, at = null;
  if (!m) { el.innerHTML = '<p>No past months are held for this place.</p>'; return; }
  const $ = s => el.querySelector(s);
  const read = td => { if (at) at.classList.remove('at'); at = td; if (td) td.classList.add('at'); $('.ht-read').innerHTML = td ? htRead(m, td.dataset.y, +td.dataset.m, doc.day) : 'Touch a month to read it.'; };
  function draw(focus) {
    at = null;
    el.innerHTML = `${ms.length > 1 ? `<div class="ht-chips" role="group" aria-label="What to show">${ms.map(x => `<button type="button" data-ht-m="${x.key}" aria-pressed="${x === m}">${esc(x.chip)}</button>`).join('')}</div>` : ''}
      <p class="ht-season">${esc(htSeason(m))}</p><p class="ht-where">${esc(m.where)}</p><p class="ht-read" aria-live="polite"></p>${htTable(m, doc.day, open)}`;
    read(null); if (focus) { const f = $(focus); if (f) f.focus(); }
  }
  draw();
  el.addEventListener('click', e => {
    const b = e.target.closest('[data-ht-m]'), td = e.target.closest('td');
    if (b) { m = ms.find(x => x.key === b.dataset.htM); open = false; draw(`[data-ht-m="${m.key}"]`); }
    else if (e.target.closest('[data-ht-open]')) { open = !open; draw('[data-ht-open]'); }
    else if (td) read(td);
  });
  el.addEventListener('pointerover', e => { const td = e.pointerType === 'mouse' && e.target.closest('td'); if (td && td !== at) read(td); });
  el.addEventListener('keydown', e => {
    const d = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [-1, 0], ArrowDown: [1, 0] }[e.key], t = e.target.closest('.ht-table'); if (!d || !t) return;
    e.preventDefault(); e.stopPropagation();
    const rows = [...t.tBodies[0].rows], tm = +doc.day.slice(5, 7) - 1, r = at ? rows.indexOf(at.parentNode) + d[0] : 0, c = at ? +at.dataset.m + d[1] : tm;
    read(rows[Math.max(0, Math.min(rows.length - 1, r))].cells[Math.max(0, Math.min(11, c)) + 1]);
  });
}
function mount(root) {
  const fold = root.querySelector('[data-ht-cal]'); if (!fold) return;
  const body = fold.querySelector('.ht-body'); let asked = false;
  fold.addEventListener('toggle', () => {
    if (!fold.open || asked) return;
    asked = true;
    fetch(`data/${fold.dataset.htCal}`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(doc => calendar(body, doc), () => { asked = false; body.innerHTML = '<p role="status">The past months could not be read. Close this and open it again to try once more.</p>'; });
  });
}

const api = { slot, mount, covers, htRows, htChart, htYears, htMeasures, htStep, htSeason, htRead, htTable };
if (typeof window !== 'undefined') window.HowToday = api;
if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
