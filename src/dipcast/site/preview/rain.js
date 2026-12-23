// Rain day by day on a place's page (docs/DESIGN.md, "Rain day by day on a place's page", 19 December 2026): the
// last 7 days and the forecast days, from the place's own file (`rain_timeline`, written by rain_timeline.py from the
// build's Open-Meteo cache). The past is a weather model's estimate, never a gauge's measurement, and is drawn solid;
// the forecast lighter, and a line marks the hour the rain was fetched, where one turns into the other.
// No norm is said: none exists for these windows (rain_timeline.py). It sets no level, colour or alert.
// window.RainDays.said(t) gives the tile's face and .html(t) its section; app.js puts them on the page (placeHtml).
(function () {
'use strict';
const esc = v => String(v === null || v === undefined ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const noon = d => new Date(`${d}T12:00:00Z`);
const wd = d => noon(d).toLocaleDateString('en-GB', { weekday: 'short', timeZone: 'UTC' });
const wdLong = d => noon(d).toLocaleDateString('en-GB', { weekday: 'long', timeZone: 'UTC' });
const dom = d => noon(d).getUTCDate();
const dm = d => noon(d).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', timeZone: 'UTC' });
const isNum = v => typeof v === 'number' && Number.isFinite(v);
// A total as the page says it: under 1 mm to one place, else whole millimetres; "under 0.1 mm" never reads as 0.
const mm = v => !isNum(v) ? '–' : v === 0 ? '0' : v < 0.1 ? '0.1' : v < 1 ? v.toFixed(1) : String(Math.round(v));
// The hour the rain was fetched, in UK time, as "14:05 on Sat 19 Dec".
const atSaid = iso => { const t = new Date(iso); if (!Number.isFinite(t.getTime())) return '';
  const o = { timeZone: 'Europe/London' };
  return `${t.toLocaleTimeString('en-GB', { ...o, hour: '2-digit', minute: '2-digit' })} on ${t.toLocaleDateString('en-GB', { ...o, weekday: 'short', day: 'numeric', month: 'short' })}`; };

// The days in two parts: those with past rain (every day before the fetch, and today up to it), and the forecast.
// A part's total is null when any of its days has no figure: a gap is never added up as no rain.
function parts(t) {
  const days = (t && t.days) || [];
  const sum = k => { const xs = days.filter(d => k in d); if (!xs.length) return null;
    return xs.every(d => isNum(d[k])) ? Math.round(xs.reduce((a, d) => a + d[k], 0) * 10) / 10 : null; };
  const ahead = days.filter(d => 'ahead' in d);
  const wettest = ahead.filter(d => isNum(d.ahead)).reduce((a, d) => (!a || d.ahead > a.ahead ? d : a), null);
  // The past 7 days are the 7 whole days before today; today's fallen part is drawn but kept out of that figure.
  const past7 = days.filter(d => 'fallen' in d && !('ahead' in d));
  const p7 = past7.length && past7.every(d => isNum(d.fallen)) ? Math.round(past7.reduce((a, d) => a + d.fallen, 0) * 10) / 10 : null;
  return { days, past7: p7, nPast: past7.length, ahead: sum('ahead'), last: ahead.length ? ahead[ahead.length - 1].date : null, wettest };
}

// One day's figures in words, for the sheet's inspection: to one place, with what each part is. A part with no figure
// is "no figure", never 0. Today's estimate runs to the hour the rain was fetched.
const one = v => !isNum(v) ? 'no figure' : `${v === 0 ? '0' : v < 0.1 ? 'under 0.1' : v.toFixed(1)} mm`;
const hhmm = iso => { const t = new Date(iso); return Number.isFinite(t.getTime()) ? t.toLocaleTimeString('en-GB', { timeZone: 'Europe/London', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }) : ''; };
function dayRead(d, t) {
  const day = `${wdLong(d.date)} ${dom(d.date)} ${noon(d.date).toLocaleDateString('en-GB', { month: 'long', timeZone: 'UTC' })}`;
  if ('fallen' in d && 'ahead' in d) return `${day}: ${one(d.fallen)} estimated to ${hhmm(t.fetched_at)}, then ${one(d.ahead)} forecast.`;
  return 'fallen' in d ? `${day}: ${one(d.fallen)}, estimated.` : `${day}: ${one(d.ahead)}, forecast.`;
}

// The columns: each day one column, its past part dark, its forecast part lighter on top; the fetch line sits in the
// column the fetch fell in, at the share of that day it had reached. The scale is at least 10 mm, so a damp week
// does not fill the box as a wet one would.
function strip(t, opts) {
  const o = { labels: false, letters: false, values: false, cap: false, inspect: false, cls: '', ...opts };
  const days = (t && t.days) || []; if (!days.length) return '';
  const tot = d => (isNum(d.fallen) ? d.fallen : 0) + (isNum(d.ahead) ? d.ahead : 0);
  const top = Math.max(10, ...days.map(tot));
  const at = new Date(t.fetched_at), split = days.findIndex(d => 'fallen' in d && 'ahead' in d);
  // How far through its UK day the fetch was: its hour and minute in UK time, over 24 hours.
  const hm = Number.isFinite(at.getTime()) ? at.toLocaleTimeString('en-GB', { timeZone: 'Europe/London', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).split(':').map(Number) : null;
  const share = split < 0 || !hm ? 0 : Math.min(1, Math.max(0, (hm[0] * 60 + hm[1]) / 1440));
  const col = (d, i) => { const none = ('fallen' in d && !isNum(d.fallen)) || ('ahead' in d && !isNum(d.ahead));
    const h = v => `${Math.max(isNum(v) && v > 0 ? 2 : 0, Math.round(100 * (isNum(v) ? v : 0) / top))}%`;
    const kind = 'ahead' in d && !('fallen' in d) ? ' ahead' : 'fallen' in d && !('ahead' in d) ? ' past' : ' today';
    // In the sheet a column is a button (inspect): a tap or Enter gives its day's figures under the columns.
    const tag = o.inspect ? 'button' : 'span', today = 'fallen' in d && 'ahead' in d;
    const attrs = o.inspect ? ` type="button" data-rd="${esc(dayRead(d, t))}" aria-pressed="false" aria-label="${esc(dayRead(d, t))}"` : '';
    return `<${tag} class="rd-col${kind}${none ? ' none' : ''}"${attrs}${o.inspect ? '' : ` data-say="${esc(dayRead(d, t))}"`}>`
      + (o.values ? `<b class="rd-v">${none ? '–' : mm(tot(d))}</b>` : '')
      + `<span class="rd-bar">${'ahead' in d ? `<i class="rd-ahead" style="height:${h(d.ahead)}"></i>` : ''}${'fallen' in d ? `<i class="rd-fallen" style="height:${h(d.fallen)}"></i>` : ''}`
      + (i === split ? `<i class="rd-now" style="left:${Math.round(share * 100)}%"></i>` : '') + '</span>'
      + (o.labels ? `<span class="rd-d" aria-hidden="true">${esc(wd(d.date))}<span>${dom(d.date)}</span></span>` : '')
      + (o.letters ? `<span class="rd-l${today ? ' on' : ''}" aria-hidden="true">${esc(wd(d.date).slice(0, 1))}</span>` : '') + `</${tag}>`; };
  const said = days.map(d => `${wdLong(d.date)} ${dom(d.date)}: ${'fallen' in d ? (isNum(d.fallen) ? `${mm(d.fallen)} mm estimated` : 'no estimate') : ''}${'fallen' in d && 'ahead' in d ? ', then ' : ''}${'ahead' in d ? (isNum(d.ahead) ? `${mm(d.ahead)} mm forecast` : 'no forecast') : ''}`).join('; ');
  // Under the face's columns, which side of the line is which: the line's place across the strip, gaps included.
  const cut = split < 0 ? null : Math.round(100 * (split + share) / days.length);
  const cap = o.cap && cut !== null ? `<span class="rd-cap" aria-hidden="true"><span style="width:${cut}%">Estimated</span><span>Forecast</span></span>` : '';
  if (o.inspect) return `<div class="rd-inspect"><div class="rd-strip${o.cls ? ' ' + o.cls : ''}" role="group" aria-label="Rain each day: pick a day for its figures">${days.map(col).join('')}</div>`
    + `<p class="rd-read" aria-live="polite">Tap a day for its figures.</p></div>`;
  return `<span class="rd-strip${o.cls ? ' ' + o.cls : ''}" role="img" data-marks="x" aria-label="${esc(`Rain each day. ${said}.`)}">${days.map(col).join('')}</span>${cap}`;
}

// The last 7 days against the same weeks in 2023 to 2025 (rain_week.py), one word, at places whose square has all
// three years. Never "usual": the line names the years. Only when the week is the tile's own figure.
function weekWord(t) {
  const w = t && t.week, P = parts(t);
  if (!w || !isNum(w.mm) || !isNum(P.past7) || Math.abs(w.mm - P.past7) > 0.05) return '';
  const yrs = `${w.years[0]} to ${w.years[1]}`;
  return w.word === 'wetter' ? `Wetter than this week in ${yrs}` : w.word === 'drier' ? `Drier than this week in ${yrs}`
    : w.word === 'same' ? `About the same as this week in ${yrs}` : '';
}
function weekHtml(t) {
  const line = weekWord(t); if (!line) return '';
  const w = t.week, r = Math.round, m = r(w.mm), lo = r(w.low), hi = r(w.high);
  // Whole mm only where rounding keeps the word true; otherwise the word alone.
  const fits = w.word === 'wetter' ? m > hi : w.word === 'drier' ? m < lo : lo <= m && m <= hi;
  const to = `${wdLong(w.to)} ${dm(w.to)}`;
  const nums = fits ? ` ${m} mm in the 7 days to ${esc(to)}, against ${lo} to ${hi} mm in the middle half of those weeks.` : '';
  return `<p class="sec-lede rd-wkl"><b>${esc(line)}.</b>${nums}</p>`
    + `<p class="meta">Compared with the 25th to 75th percentile of the 7-day totals ending within 15 days of ${esc(dm(w.to))} in ${w.years[0]}, ${w.years[0] + 1} and ${w.years[1]}, from Open-Meteo's archive for this square. Three years is a short record.</p>`;
}

// The tile's face: the last 7 days as the figure, the columns, and one sentence on the forecast.
function said(t) {
  const P = parts(t); if (!P.days.length) return '';
  const fig = isNum(P.past7) ? `<span class="fig">${mm(P.past7)}<small>mm</small></span>` : '<span class="fig words">No figure</span>';
  const next = P.ahead === null ? 'No forecast total: part of the forecast is missing.'
    : P.ahead < 1 ? `Forecast: under 1 mm from now to ${wdLong(P.last)}.`
      : `Forecast: ${mm(P.ahead)} mm from now to ${wdLong(P.last)}${P.wettest && P.wettest.ahead >= 1 ? `, most on ${P.wettest.date === (P.days.find(d => 'fallen' in d && 'ahead' in d) || {}).date ? 'the rest of today' : wdLong(P.wettest.date)}` : ''}.`;
  const wk = weekWord(t);
  return `<span class="fig-k">Rain here, last ${P.nPast} days</span>${fig}${wk ? `<span class="rd-wk">${esc(wk)}</span>` : ''}${strip(t, { cap: true, letters: true })}`
    + `<span class="say">${isNum(P.past7) ? 'Estimated by a weather model, not measured. ' : 'A day in the last week has no figure. '}${esc(next)}</span>`;
}

// Rain measured at the EA gauge nearest the place (place_gauges.py): its own lines under the estimated columns and
// never in them. Only the hours the build's gauge cache held; a day is listed only when its readings cover it.
const OGL = 'https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/';
function measuredHtml(m) {
  if (!m) return '';
  const g = m.gauge ? `the ${esc(m.gauge)} gauge` : 'an Environment Agency gauge';
  const head = `<h3 class="rd-mh">Measured at ${g}, ${esc(m.away || '')}</h3>`;
  const note = `<p class="meta">A rain gauge's reading at one point${m.away ? `, ${esc(m.away)} of this place` : ''}: a shower can miss the gauge or the water. It is not part of the columns above. Environment Agency rainfall data from the real-time data API (Beta), <a href="${OGL}">Open Government Licence v3.0</a>.</p>`;
  if (m.state !== 'ok') return `<div class="rd-m">${head}<p class="sec-lede">No reading since ${esc(atSaid(m.latest))}. That is not a reading of no rain.</p>${note}</div>`;
  const by = (m.days || []).map(d => `${wd(d.date)} ${dom(d.date)}${d.to ? ` to ${esc(hhmm(d.to))}` : ''}: ${esc(one(d.mm))}`);
  return `<div class="rd-m">${head}<p class="sec-lede">${isNum(m.mm_24h) ? `${esc(one(m.mm_24h))} in the 24 hours to ${esc(atSaid(m.latest))}.` : `Readings missing in the 24 hours to ${esc(atSaid(m.latest))}, so no total.`}</p>`
    + (by.length ? `<p class="rd-mdays">${by.join(' · ')}</p>` : '') + note + '</div>';
}

// The section: the columns with their days and totals, the catchment's where there is one, what the figures are and
// the credit.
function html(t) {
  const P = parts(t); if (!P.days.length) return '';
  const c = t.catchment, C = c ? parts(c) : null;
  const cLine = c && C ? `<p class="sec-lede">Across the catchment above the ${esc(c.gauge)} gauge${c.river ? ` on the ${esc(c.river)}` : ''}: ${isNum(C.past7) ? `${mm(C.past7)} mm in the last ${C.nPast} days` : 'no figure for the last week'}, and ${C.ahead === null ? 'no forecast total' : `${mm(C.ahead)} mm forecast to ${wdLong(C.last)}`}. The mean of ${c.used === c.squares ? `its ${c.squares}` : `${c.used} of its ${c.squares}`} forecast squares, the rain the river level forecast reads.</p>${strip(c, { cls: 'rd-small' })}` : '';
  return `<section class="raindays" id="raindays" aria-labelledby="raindays-h"><h2 id="raindays-h">Rain day by day</h2>
    <p class="sec-lede">Rain at this place each day: the last ${P.nPast} days as a weather model estimates it fell, then the forecast. Dark blue is estimated past rain, lighter blue is forecast. The line marks when the rain was fetched${atSaid(t.fetched_at) ? `, ${esc(atSaid(t.fetched_at))}` : ''}.</p>
    ${weekHtml(t)}
    ${strip(t, { labels: true, values: true, inspect: true, cls: 'rd-big' })}
    <p class="rd-key" aria-hidden="true"><span><i class="rd-fallen"></i>Estimated, fell</span><span><i class="rd-ahead"></i>Forecast</span></p>
    ${cLine}
    <p class="meta">The columns are not a rain gauge's reading: both parts are model figures for a square about 7 by 11 km, so a shower can miss the water or fall only on it. The Conditions tile's rain is a different window: the 2 days to midday, the one the forecast uses.</p>
    <p class="meta">Weather data by <a href="https://open-meteo.com/">Open-Meteo.com</a>, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Met Office data © Crown copyright, <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>. <a href="terms.html#data">Sources and licences</a></p>
    ${measuredHtml(t.measured)}
    </section>`;
}

// A column picked in the sheet: its words under the columns, and it alone marked as picked. One listener for every
// page draw, on the document, so a redrawn sheet needs nothing new.
if (typeof document !== 'undefined' && document.addEventListener) document.addEventListener('click', e => {
  const b = e.target && e.target.closest ? e.target.closest('button[data-rd]') : null; if (!b) return;
  const box = b.closest('.rd-inspect'), out = box && box.querySelector('.rd-read'); if (!out) return;
  for (const x of box.querySelectorAll('button[data-rd]')) x.setAttribute('aria-pressed', String(x === b));
  out.textContent = b.dataset.rd;
});

window.RainDays = { said, html, parts, dayRead, weekWord };
})();
