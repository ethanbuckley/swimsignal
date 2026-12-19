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

// The columns: each day one column, its past part dark, its forecast part lighter on top; the fetch line sits in the
// column the fetch fell in, at the share of that day it had reached. The scale is at least 10 mm, so a damp week
// does not fill the box as a wet one would.
function strip(t, opts) {
  const o = { labels: false, values: false, cap: false, cls: '', ...opts };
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
    return `<span class="rd-col${kind}${none ? ' none' : ''}">`
      + (o.values ? `<b class="rd-v">${none ? '–' : mm(tot(d))}</b>` : '')
      + `<span class="rd-bar">${'ahead' in d ? `<i class="rd-ahead" style="height:${h(d.ahead)}"></i>` : ''}${'fallen' in d ? `<i class="rd-fallen" style="height:${h(d.fallen)}"></i>` : ''}`
      + (i === split ? `<i class="rd-now" style="left:${Math.round(share * 100)}%"></i>` : '') + '</span>'
      + (o.labels ? `<span class="rd-d">${esc(wd(d.date))}<span>${dom(d.date)}</span></span>` : '') + '</span>'; };
  const said = days.map(d => `${wdLong(d.date)} ${dom(d.date)}: ${'fallen' in d ? (isNum(d.fallen) ? `${mm(d.fallen)} mm estimated` : 'no estimate') : ''}${'fallen' in d && 'ahead' in d ? ', then ' : ''}${'ahead' in d ? (isNum(d.ahead) ? `${mm(d.ahead)} mm forecast` : 'no forecast') : ''}`).join('; ');
  // Under the face's columns, which side of the line is which: the line's place across the strip, gaps included.
  const cut = split < 0 ? null : Math.round(100 * (split + share) / days.length);
  const cap = o.cap && cut !== null ? `<span class="rd-cap" aria-hidden="true"><span style="width:${cut}%">Estimated</span><span>Forecast</span></span>` : '';
  return `<span class="rd-strip${o.cls ? ' ' + o.cls : ''}" role="img" aria-label="${esc(`Rain each day. ${said}.`)}">${days.map(col).join('')}</span>${cap}`;
}

// The tile's face: the last 7 days as the figure, the columns, and one sentence on the forecast.
function said(t) {
  const P = parts(t); if (!P.days.length) return '';
  const fig = isNum(P.past7) ? `<span class="fig">${mm(P.past7)}<small>mm</small></span>` : '<span class="fig words">No figure</span>';
  const next = P.ahead === null ? 'No forecast total: part of the forecast is missing.'
    : P.ahead < 1 ? `Forecast: under 1 mm from now to ${wdLong(P.last)}.`
      : `Forecast: ${mm(P.ahead)} mm from now to ${wdLong(P.last)}${P.wettest && P.wettest.ahead >= 1 ? `, most on ${P.wettest.date === (P.days.find(d => 'fallen' in d && 'ahead' in d) || {}).date ? 'the rest of today' : wdLong(P.wettest.date)}` : ''}.`;
  return `<span class="fig-k">Rain here, last ${P.nPast} days</span>${fig}${strip(t, { cap: true })}`
    + `<span class="say">${isNum(P.past7) ? 'Estimated by a weather model, not measured. ' : 'A day in the last week has no figure. '}${esc(next)}</span>`;
}

// The section: the columns with their days and totals, the catchment's where there is one, what the figures are and
// the credit.
function html(t) {
  const P = parts(t); if (!P.days.length) return '';
  const c = t.catchment, C = c ? parts(c) : null;
  const cLine = c && C ? `<p class="sec-lede">Across the catchment above the ${esc(c.gauge)} gauge${c.river ? ` on the ${esc(c.river)}` : ''}: ${isNum(C.past7) ? `${mm(C.past7)} mm in the last ${C.nPast} days` : 'no figure for the last week'}, and ${C.ahead === null ? 'no forecast total' : `${mm(C.ahead)} mm forecast to ${wdLong(C.last)}`}. The mean of ${c.used === c.squares ? `its ${c.squares}` : `${c.used} of its ${c.squares}`} forecast squares, the rain the river level forecast reads.</p>${strip(c, { cls: 'rd-small' })}` : '';
  return `<section class="raindays" id="raindays" aria-labelledby="raindays-h"><h2 id="raindays-h">Rain day by day</h2>
    <p class="sec-lede">Rain at this place each day: the last ${P.nPast} days as a weather model estimates it fell, then the forecast. Dark blue is estimated past rain, lighter blue is forecast. The line marks when the rain was fetched${atSaid(t.fetched_at) ? `, ${esc(atSaid(t.fetched_at))}` : ''}.</p>
    ${strip(t, { labels: true, values: true, cls: 'rd-big' })}
    <p class="rd-key" aria-hidden="true"><span><i class="rd-fallen"></i>Estimated, fell</span><span><i class="rd-ahead"></i>Forecast</span></p>
    ${cLine}
    <p class="meta">Neither part is a rain gauge's reading. Both are model figures for a square about 7 by 11 km, so a shower can miss the water or fall only on it. The Conditions tile's rain is a different window: the 2 days to midday, the one the forecast uses.</p>
    <p class="meta">Weather data by <a href="https://open-meteo.com/">Open-Meteo.com</a>, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Met Office data © Crown copyright, <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>. <a href="terms.html#data">Sources and licences</a></p></section>`;
}

window.RainDays = { said, html, parts };
})();
