// "How today compares": a place now against its own past (docs/UPSTREAM-HISTORY-2026-12.md).
// Data: <place>.history.json, written by scripts/upstream_history/build.py.
//
// - Every comparison names its years and how many readings it rests on. "Usual" and "normal" are not said.
// - A month with too few readings is hatched and is never a low figure. What a place has no record of is listed, with
//   the reason, and is never put down as good.
// - One colour, pale to dark, for every measure. It means less to more, not better to worse, so no risk colour is used.
//
// ThenAndNow.mount(element, doc) draws it. Styles: upstream-history.css. In Node the pure functions are on the same object.
(function () {
const TN_MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const TN_YEARS = 6, TN_LEAST = 5;
const tnEsc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const tnN = (n, one, many) => `${n.toLocaleString('en-GB')} ${n === 1 ? one : many || one + 's'}`;
const tnDay = d => new Date(`${d.slice(0, 10)}T12:00:00Z`).toLocaleDateString('en-GB', { timeZone: 'Europe/London', day: 'numeric', month: 'long', year: 'numeric' });
const tnMid = v => { const s = [...v].sort((a, b) => a - b), m = s.length >> 1; return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const tnSpan = ys => (ys.length === 1 ? String(ys[0]) : `${ys[0]} to ${ys[ys.length - 1]}`);

// What the calendar can show here, in one shape: cells[year][month] = { v, n, note } or null.
function tnMeasures(doc) {
  const out = [], lake = doc.place.kind === 'lake';
  const table = (months, f) => Object.fromEntries(Object.entries(months).map(([y, r]) => [y, r.map(c => (c ? f(c) : null))]));
  if (doc.temp) {
    const visits = doc.temp.kind === 'visits';
    out.push({ key: 'temp', chip: 'Water temperature', unit: '°C', dp: 1, where: visits ? `from ${doc.temp.readings.toLocaleString('en-GB')} readings taken on sampling visits to ${doc.temp.where}` : `at the ${doc.temp.where} sensor`,
      cell: 'the middle reading', most: 'warmest', least: 'coldest', n: visits ? 'reading' : 'day', cells: table(doc.temp.months, c => ({ v: c[0], n: c[1] })) });
  }
  if (doc.level) out.push({ key: 'level', chip: lake ? 'Lake level' : 'River level', unit: 'm', dp: 2, where: `at the ${doc.level.gauge} gauge`, cell: 'the middle day', most: 'highest', least: 'lowest', n: 'day', cells: table(doc.level.months, c => ({ v: c[0], n: c[1] })) });
  if (doc.rain) out.push({ key: 'rain', chip: 'Rain', unit: 'mm', dp: 0, zero: true, where: `at the ${doc.rain.gauge} gauge, ${doc.rain.km} km away`, cell: 'the month’s total', most: 'wettest', least: 'driest', n: 'day', cells: table(doc.rain.months, c => ({ v: c[0], n: c[1] })) });
  if (doc.spills) {
    const s = doc.spills;
    out.push({ key: 'spills', chip: 'Reported spills', unit: 'days', dp: 0, zero: true, where: `from the ${tnN(s.overflows, 'overflow')} ${lake ? 'that can reach the lake' : 'upstream'}`, cell: 'days with a spill reported from at least one of them', most: 'most spill days', least: 'fewest spill days', n: 'overflow',
      cells: Object.fromEntries(Object.entries(s.years).map(([y, r]) => [y, r.days.map(v => ({ v, n: r.covered }))])) });
  }
  if (doc.samples) out.push({ key: 'samples', chip: 'Lab samples', unit: 'E. coli', dp: 0, log: true, where: 'of E. coli per 100 ml, taken by the Environment Agency in the bathing season', cell: 'the middle sample', most: 'highest results', least: 'lowest results', n: 'sample', line: doc.samples.line,
    cells: table(doc.samples.months, c => ({ v: c[0], q: c[1], n: c[2], hi: c[3], hq: c[4], over: c[4] !== '<' && c[3] > doc.samples.line })) });
  return out;
}
const tnFig = (m, c) => `${c.q || ''}${c.v.toLocaleString('en-GB', { minimumFractionDigits: m.dp, maximumFractionDigits: m.dp })}`;
const tnUnit = (m, c) => (m.key === 'samples' ? ` ${m.unit} per 100 ml` : m.key === 'spills' && c.v === 1 ? ' day' : ` ${m.unit}`);

// Five steps, from the lowest cell to the highest, evenly spaced (on a log scale for lab counts).
function tnStep(m) {
  const all = Object.values(m.cells).flat().filter(Boolean).map(c => c.v), f = m.log ? v => Math.log(Math.max(v, 1)) : v => v;
  const lo = m.zero ? 0 : f(Math.min(...all)), hi = f(Math.max(...all));
  return v => (hi > lo ? Math.min(4, Math.floor((f(v) - lo) / (hi - lo) * 5)) : 2);
}
// Each month across the years: the years that have it, lowest, middle, highest.
function tnSeason(m, thisYear) {
  return TN_MONTHS.map((_, i) => {
    const got = Object.entries(m.cells).filter(([, r]) => r[i]).map(([y, r]) => [+y, r[i].v]), v = got.map(g => g[1]);
    const now = got.find(g => g[0] === thisYear);
    return v.length ? { years: got.map(g => g[0]), lo: Math.min(...v), hi: Math.max(...v), mid: tnMid(v), now: now ? now[1] : null } : null;
  });
}
// The sentence over the season chart. With fewer than five years in any month it ranks nothing: it says how thin it is.
function tnSeasonSaid(m, season) {
  const got = season.map((s, i) => ({ ...s, i })).filter(s => s.mid !== undefined), least = Math.min(...got.map(s => s.years.length));
  const years = [...new Set(got.flatMap(s => s.years))].sort((a, b) => a - b);
  const fig = v => tnFig(m, { v }), unit = m.key === 'samples' ? '' : ` ${m.unit}`;
  if (got.length < 2) return 'Too few months of records to show a season.';
  const ok = got.filter(s => s.years.length >= TN_LEAST);
  if (ok.length < 2) return `Only ${tnN(years.length, 'year')} of records (${years.join(', ')}), so the months are not ranked.`;
  const top = ok.reduce((a, b) => (b.mid > a.mid ? b : a)), low = ok.reduce((a, b) => (b.mid < a.mid ? b : a));
  const cap = m.most[0].toUpperCase() + m.most.slice(1), short = got.length - ok.length;
  return `${cap}: ${TN_MONTHS[top.i]}, ${fig(top.mid)}${unit} in the middle year. ${m.least[0].toUpperCase() + m.least.slice(1)}: ${TN_MONTHS[low.i]}, ${fig(low.mid)}${unit}. From ${least >= TN_LEAST ? least : TN_LEAST} or more years for each month${short ? `; ${tnN(short, 'month has', 'months have')} fewer and ${short === 1 ? 'is' : 'are'} not ranked` : ''}, ${tnSpan(years)}.`;
}

// ------------------------------------------------------------------ today against the same weeks

const TN_BAND = { level: { low: 'Lower than most', middle: 'Middle range', high: 'Higher than most' }, temp: { low: 'Colder than most', middle: 'Middle range', high: 'Warmer than most' } };
function tnToday(doc) {
  const out = [], L = doc.level, R = doc.rain && doc.rain.thirty, T = doc.temp;
  if (L && L.now) {
    const pc = Math.round(L.now.below * 100);
    out.push({ key: 'level', k: doc.place.kind === 'lake' ? 'Lake level' : 'River level', v: `${L.now.v.toFixed(2)} m`, b: TN_BAND.level[L.now.band],
      s: `Higher than ${pc}% of days in the same weeks of ${tnSpan(L.weeks.years)}. ${L.gauge} gauge, ${tnN(L.weeks.days, 'day')}.`,
      dots: L.weeks.by_year, now: L.now.v, band: [L.weeks.p10, L.weeks.p90], unit: 'm', dp: 2, each: 'middle day of the same weeks' });
  }
  if (R) {
    const n = R.by_year.length;
    out.push({ key: 'rain', k: 'Rain in 30 days', v: `${Math.round(R.v)} mm`, b: `Wetter than ${R.wetter_than} of ${n} past years`,
      s: `The 30 days to ${tnDay(R.to)}, against the same 30 days in each year with a full record. ${doc.rain.gauge} gauge.`,
      dots: R.by_year, now: R.v, band: null, unit: 'mm', dp: 0, each: 'same 30 days' });
  }
  if (T && T.weeks && T.now) out.push({ key: 'temp', k: 'Water temperature', v: `${T.now.v.toFixed(1)} °C`, b: TN_BAND.temp[T.now.band],
    s: `On ${tnDay(T.now.day)}, against the same weeks of ${tnSpan(T.weeks.years)}. ${tnN(T.weeks.days, 'day')} of sensor readings.`, dots: null, now: T.now.v, band: [T.weeks.p10, T.weeks.p90], unit: '°C', dp: 1 });
  return out;
}
function tnRule(q) {
  const vals = [...(q.dots || []).map(d => d[1]), ...(q.band || []), q.now], lo = Math.min(...vals), hi = Math.max(...vals), pad = (hi - lo || 1) * 0.06;
  const at = v => ((v - lo + pad) / (hi - lo + 2 * pad) * 100).toFixed(1);
  const top = q.dots && q.dots.reduce((a, b) => (b[1] > a[1] ? b : a)), low = q.dots && q.dots.reduce((a, b) => (b[1] < a[1] ? b : a));
  const f = v => `${v.toFixed(q.dp)} ${q.unit}`;
  return `<div class="uh-rule" role="img" aria-label="${tnEsc(`Today ${f(q.now)}.${q.band ? ` Eight days in ten in past years were between ${f(q.band[0])} and ${f(q.band[1])}.` : ''}${q.dots ? ` By year, the ${q.each}: lowest ${low[0]}, ${f(low[1])}; highest ${top[0]}, ${f(top[1])}.` : ''}`)}">
    ${q.band ? `<i class="uh-band" style="left:${at(q.band[0])}%;right:${(100 - at(q.band[1])).toFixed(1)}%"></i>` : ''}${(q.dots || []).map(d => `<i class="uh-yr" style="left:${at(d[1])}%"></i>`).join('')}<i class="uh-now" style="left:${at(q.now)}%"></i>
    ${q.dots ? `<span style="left:${at(low[1])}%" class="lo">${low[0]}</span><span style="left:${at(top[1])}%" class="hi">${top[0]}</span>` : ''}</div>`;
}

// ------------------------------------------------------------------ after rain, the ratings and the forecasts' record

function tnAfter(doc) {
  const out = [], A = doc.after_rain_samples, B = doc.after_rain_level;
  if (A) {
    const f = v => (typeof v === 'number' ? v.toLocaleString('en-GB', { maximumFractionDigits: 0 }) : String(v)), num = v => (typeof v === 'number' ? v : parseFloat(String(v).replace(/[<>]/, '')));
    const top = Math.max(num(A.wet_mid), num(A.dry_mid));
    out.push({ h: 'Lab samples after rain', bars: [[`After ${A.line.replace(/ in the 48 hours before$/, '')} in 48 hours`, f(A.wet_mid), num(A.wet_mid) / top, tnN(A.wet, 'sample')], [`After ${A.other}`, f(A.dry_mid), num(A.dry_mid) / top, tnN(A.dry, 'sample')]],
      s: `Middle E. coli result per 100 ml, ${A.first} to ${A.last}. The rain is ${A.rain_kind}. Samples are taken in the bathing season only, and other things change with rain, so this is a pattern in past samples and not a forecast.` });
  }
  if (B) out.push({ h: `${doc.place.kind === 'lake' ? 'Lake' : 'River'} level after a wet day`, days: B.change_m,
    s: `The change at ${B.gauge} from the day before, after ${B.wet_mm} mm or more fell in a day at ${B.rain_gauge} following two drier days: ${tnN(B.n, 'such day')} on record. The bar is the middle half of them and the mark is the middle one. Rain that fell later in the week is in it too.` });
  return out;
}
function tnRecord(r) {
  const spill = r.hits + r.misses, warn = Math.round(r.warn_at * 100), warned = r.hits + r.false_alarms;
  return { rows: [['Forecasts made for days that had a spill', spill, `${r.hits.toLocaleString('en-GB')} gave a ${warn}% chance or more. ${r.misses.toLocaleString('en-GB')} did not.`],
    [`Forecasts that gave ${warn}% or more`, warned, `${r.hits.toLocaleString('en-GB')} were followed by a reported spill. ${r.false_alarms.toLocaleString('en-GB')} were not.`]],
  s: `${tnN(r.forecasts, 'forecast')} for ${tnN(r.scored_overflows, 'overflow')}, ${tnDay(r.first_day)} to ${tnDay(r.last_day)}. Each is for one overflow on one day, and a day is counted once for each time it was forecast. They are scored against the water companies’ own reports.${r.overflows > r.scored_overflows ? ` ${tnN(r.overflows - r.scored_overflows, 'overflow has', 'overflows have')} no scored forecast.` : ''}` };
}
const TN_LACK = { level: 'River or lake level', rain: 'Rain', temp: 'Water temperature', spills: 'Reported spills', samples: 'Lab samples', ratings: 'Yearly rating', record: 'Our forecasts’ record' };

// ------------------------------------------------------------------ the drawing

let tnCount = 0;
function mount(el, doc) {
  const id = `tn${++tnCount}`, ms = tnMeasures(doc), today = tnToday(doc), after = tnAfter(doc), thisYear = +doc.today.slice(0, 4), thisMonth = +doc.today.slice(5, 7) - 1;
  const $ = s => el.querySelector(s), $$ = s => [...el.querySelectorAll(s)];
  let m = ms[0], open = false, at = null;

  const chips = () => ms.map(x => `<button type="button" class="uh-chip" data-m="${x.key}" aria-pressed="${x === m}">${x.chip}</button>`).join('');
  function season() {
    const s = tnSeason(m, thisYear), f = m.log ? v => Math.log(Math.max(v, 1)) : v => v, got = s.filter(Boolean);
    const lo = m.zero ? 0 : f(Math.min(...got.map(x => x.lo))), hi = f(Math.max(...got.map(x => x.hi))), y = v => (6 + (f(v) - lo) / (hi - lo || 1) * 88).toFixed(1);
    return `<p class="uh-said">${tnEsc(tnSeasonSaid(m, s))}</p>
      <div class="uh-season" role="img" aria-label="${tnEsc(`${m.chip} by month. ${s.map((x, i) => (x ? `${TN_MONTHS[i]}: ${tnFig(m, { v: x.lo })} to ${tnFig(m, { v: x.hi })}` : `${TN_MONTHS[i]}: no record`)).join('. ')}.`)}">
      ${s.map((x, i) => `<div class="${i === thisMonth ? 'is-now' : ''}">${x ? `${x.years.length > 1 ? `<i class="uh-band" style="bottom:${y(x.lo)}%;top:${(100 - y(x.hi)).toFixed(1)}%"></i>` : ''}<i class="uh-mid" style="bottom:${y(x.mid)}%"></i>${x.now !== null ? `<i class="uh-now" style="bottom:${y(x.now)}%"></i>` : ''}` : '<i class="uh-gapbox"></i>'}<b>${TN_MONTHS[i][0]}</b></div>`).join('')}</div>
      <p class="uh-keyline"><span><i class="uh-k-band"></i>lowest to highest year</span><span><i class="uh-k-mid"></i>middle year</span><span><i class="uh-k-now"></i>${thisYear}</span></p>`;
  }
  function calendar() {
    const step = tnStep(m), years = Object.keys(m.cells).map(Number).sort((a, b) => b - a).filter(y => m.cells[y].some(Boolean) || y === thisYear);
    const shown = open ? years : years.slice(0, TN_YEARS);
    return `<table class="uh-cal" tabindex="0" aria-label="${tnEsc(`${m.chip} by month and year. Arrow keys read a month.`)}"><thead><tr><th scope="col"><span class="uh-sr">Year</span></th>${TN_MONTHS.map(n => `<th scope="col" abbr="${n}">${n[0]}</th>`).join('')}</tr></thead>
      <tbody>${shown.map(y => `<tr><th scope="row">${y}</th>${m.cells[y].map((c, i) => { const ahead = y === thisYear && i > thisMonth; return `<td data-y="${y}" data-m="${i}" class="${c ? `s${step(c.v)}${c.over ? ' over' : ''}` : ahead ? 'ahead' : 'gap'}"><span class="uh-sr">${c ? tnEsc(tnFig(m, c)) : 'no record'}</span></td>`; }).join('')}</tr>`).join('')}</tbody></table>
      <p class="uh-keyline"><span>Less<i class="s0"></i><i class="s1"></i><i class="s2"></i><i class="s3"></i><i class="s4"></i>More</span><span><i class="gap"></i>no record, or too few readings</span>${m.key === 'samples' ? `<span><i class="s2 over"></i>a sample above ${m.line}</span>` : ''}</p>
      ${years.length > TN_YEARS ? `<button type="button" class="uh-textbtn" data-open>${open ? 'Show fewer years' : `Show all ${years.length} years, from ${years[years.length - 1]}`}</button>` : ''}`;
  }
  function said(y, i) {
    const c = m.cells[y] && m.cells[y][i], when = `${TN_MONTHS[i]} ${y}`;
    if (!c) return `<b>${when}</b> ${m.key === 'rain' && y === thisYear && i === thisMonth ? 'The month is not over, so it has no total yet.' : m.key === 'samples' && (i < 4 || i > 8) ? 'No sample: outside the bathing season.' : 'No record, or too few readings to give a figure.'}`;
    const n = m.key === 'spills' ? `${c.n} of ${doc.spills.overflows} overflows had a full record that year.` : `${tnN(c.n, m.n)}.`;
    return `<b>${when}</b> ${tnEsc(tnFig(m, c))}${tnUnit(m, c)}. ${n}${c.hi !== undefined && c.n > 1 ? ` Highest ${c.hq}${c.hi.toLocaleString('en-GB')}.` : ''}`;
  }
  function read(td) {
    $$('.uh-cal .at').forEach(x => x.classList.remove('at'));
    if (!td) { at = null; $('.uh-readout').textContent = 'Touch a month to read it.'; return; }
    td.classList.add('at'); at = td; $('.uh-readout').innerHTML = said(+td.dataset.y, +td.dataset.m);
  }
  function measure() {
    $('.uh-panel').innerHTML = `<p class="uh-where">${tnEsc(`${m.chip} ${m.where}. Each square is ${m.cell}.`)}</p><div class="uh-duo"><div><h4>Through the year</h4>${season()}</div><div><h4>Month by month</h4><p class="uh-readout" aria-live="polite"></p>${calendar()}</div></div>${m.key === 'spills' ? shortYears() : ''}`;
    read(null);
    const t = $('.uh-cal');
    t.addEventListener('pointermove', e => { const td = e.target.closest('td'); if (td && td !== at) read(td); });
    t.addEventListener('click', e => { const td = e.target.closest('td'); if (td) read(td); });
    t.addEventListener('keydown', e => {
      const d = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [-1, 0], ArrowDown: [1, 0] }[e.key]; if (!d) return;
      e.preventDefault();
      const rows = [...t.tBodies[0].rows], r = at ? at.parentNode.rowIndex - 1 : 0, c = at ? +at.dataset.m : thisMonth;
      const nr = Math.max(0, Math.min(rows.length - 1, at ? r + d[0] : r)), nc = Math.max(0, Math.min(11, at ? c + d[1] : c));
      read(rows[nr].cells[nc + 1]);
    });
    const more = $('[data-open]'); if (more) more.addEventListener('click', () => { open = !open; measure(); $('[data-open]').focus(); });
    $$('[data-m].uh-chip').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.m === m.key)));
  }
  function shortYears() {
    const s = Object.entries(doc.spills.short);
    return s.length ? `<p class="uh-note">Not shown: ${s.map(([y, n]) => `${y} (${n} of ${doc.spills.overflows} overflows had a full record)`).join(', ')}. A year is left out when too few overflows reported for its count to be fair.</p>` : '';
  }
  const days = c => {
    const hi = Math.max(...c.flat(), 0.01), lo = Math.min(...c.flat(), 0), y = v => ((v - lo) / (hi - lo) * 100).toFixed(1);
    return `<div class="uh-days" role="img" aria-label="${tnEsc(c.map((q, i) => `${i ? `${tnN(i, 'day')} after` : 'The wet day'}: ${q[1] >= 0 ? 'up' : 'down'} ${Math.abs(q[1]).toFixed(2)} m`).join('. '))}">${c.map((q, i) => `<div><span class="uh-col"><u style="bottom:${y(0)}%"></u><i class="uh-band" style="bottom:${y(q[0])}%;top:${(100 - y(q[2])).toFixed(1)}%"></i><i class="uh-mid" style="bottom:${y(q[1])}%"></i></span><b>${q[1] >= 0 ? '+' : '−'}${Math.abs(q[1]).toFixed(2)} m</b><small>${i ? `day ${i}` : 'wet day'}</small></div>`).join('')}</div>`;
  };
  const rec = doc.record && tnRecord(doc.record), lack = Object.entries(doc.missing);
  el.innerHTML = `<section class="uh uh-past" aria-labelledby="${id}-h"><h2 id="${id}-h">How today compares</h2>
    <p class="uh-lede">${tnDay(doc.today)}, against this place’s own records. Each figure says which years it uses.</p>
    ${today.length ? `<ul class="uh-today">${today.map(q => `<li><h3>${q.k}</h3><p class="uh-fig"><b>${tnEsc(q.v)}</b> <span>${tnEsc(q.b)}</span></p>${tnRule(q)}<p class="uh-note">${tnEsc(q.s)}${q.band ? ' The band holds eight days in ten.' : ''}</p></li>`).join('')}</ul>` : '<p class="uh-none">No reading from today can be set against past years here.</p>'}
    ${ms.length ? `<h3>Past months and years</h3><div class="uh-chips" role="group" aria-label="What to show">${chips()}</div><div class="uh-panel"></div>` : ''}
    ${after.length ? `<h3>After heavy rain</h3><div class="uh-duo">${after.map(a => `<div><h4>${tnEsc(a.h)}</h4>${a.bars ? `<ul class="uh-bars">${a.bars.map(b => `<li><span>${tnEsc(b[0])}</span><i style="width:${Math.max(1, b[2] * 100).toFixed(1)}%"></i><b>${tnEsc(b[1])}</b> <small>${tnEsc(b[3])}</small></li>`).join('')}</ul>` : days(a.days)}<p class="uh-note">${tnEsc(a.s)}</p></div>`).join('')}</div>` : ''}
    ${doc.ratings ? `<h3>Official rating, year by year</h3><ol class="uh-ratings">${doc.ratings.map(([y, c]) => `<li class="r-${tnEsc(c)}"><b>${tnEsc(c[0].toUpperCase() + c.slice(1))}</b><span>${y}</span></li>`).join('')}</ol><p class="uh-note">Set by the Environment Agency once a year, mostly from up to four seasons of samples. It is not a reading of today’s water.${doc.ratings.some(([y], i) => i && y - doc.ratings[i - 1][0] > 1) ? ' A year missing from the row had no rating.' : ''}</p>` : ''}
    ${rec ? `<h3>How our spill forecasts did here</h3><dl class="uh-rec">${rec.rows.map(r => `<div><dt>${tnEsc(r[0])}</dt><dd><b>${r[1].toLocaleString('en-GB')}</b> <span>${tnEsc(r[2])}</span></dd></div>`).join('')}</dl><p class="uh-note">${tnEsc(rec.s)}</p>` : ''}
    ${lack.length ? `<h3>What we cannot compare here</h3><dl class="uh-lack">${lack.map(([k, v]) => `<div><dt>${TN_LACK[k]}</dt><dd>${tnEsc(v)}</dd></div>`).join('')}</dl><p class="uh-note">A missing record is not a good sign or a bad one. It is only missing.</p>` : ''}
    <details class="uh-fold"><summary>Where this comes from</summary><ul>${doc.sources.map(s => `<li><a href="${tnEsc(s.url)}">${tnEsc(s.what)}</a>: ${tnEsc(s.who)}.${s.credit ? ` ${tnEsc(s.credit)}` : ''}${s.licence ? ` ${tnEsc(s.licence)}.` : ''}</li>`).join('')}</ul></details></section>`;
  if (ms.length) {
    $$('[data-m].uh-chip').forEach(b => b.addEventListener('click', () => { m = ms.find(x => x.key === b.dataset.m); open = false; measure(); }));
    measure();
  }
  return { destroy() { el.innerHTML = ''; } };
}
const api = { mount, tnMeasures, tnStep, tnSeason, tnSeasonSaid, tnToday, tnAfter, tnRecord };
if (typeof window !== 'undefined') window.ThenAndNow = api;
if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
