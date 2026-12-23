// SwimSignal, "Where should I swim this weekend?" (docs/WEEKEND-2026-12.md). window.PVWeekend.
//
// A start, a distance and the swimmer's own limits; then each place near enough, on Saturday and Sunday, against those
// limits. What is kept apart, everywhere here:
//   - a place under official advice restricting swimming is listed on its own and never offered;
//   - a figure nobody has, an official notice nobody could read and a forecast over eight hours old are "cannot say",
//     never "within your limits";
//   - places are in order of distance. No score, no winner, and nothing says a place is safe;
//   - beaches have no pollution forecast and their warnings are not in any file this page reads, so they are listed
//     apart, each to be checked on its own page.
(function () {
'use strict';
const RANK = { low: 0, moderate: 1, high: 2, 'very high': 3 };
const WHEN = { morning: { label: 'Morning', span: '09:00 to 12:00', hours: ['09', '10', '11'] }, afternoon: { label: 'Afternoon', span: '12:00 to 16:00', hours: ['12', '13', '14', '15'] } };
const DEFAULTS = { from: null, within: 20, when: 'morning', level: 'moderate', wind: 15, gust: 0, rain: 1, air: null, waves: 0.5 };
const KEY = 'swimsignal.weekend', MILE = 1.609344, SHOWN = 6, LOOKED = 30, BEACHES = 6;
const milesSaid = m => { const n = Math.round(m); return n < 1 ? 'Under 1 mile' : `${n} mile${n === 1 ? '' : 's'}`; };
const nil = v => v === null || v === undefined || Number.isNaN(v);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const mph = k => Math.round(k * 0.621371);
const noon = d => new Date(`${d}T12:00:00Z`);
const addDays = (d, n) => new Date(noon(d).getTime() + n * 864e5).toISOString().slice(0, 10);
const dayName = d => noon(d).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' });
const shortName = d => noon(d).toLocaleDateString('en-GB', { weekday: 'long', timeZone: 'UTC' });

// The coming Saturday and Sunday; on a Sunday, that day alone.
function weekendDays(today) {
  const w = noon(today).getUTCDay();
  if (w === 0) return [today];
  const sat = addDays(today, (6 - w + 7) % 7);
  return [sat, addDays(sat, 1)];
}

// The unix time of a clock hour in the UK on a day.
function ukTime(day, hh) {
  const guess = Date.parse(`${day}T${hh}:00:00Z`);
  const shown = +new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hour: '2-digit', hourCycle: 'h23' }).format(guess);
  return (guess - ((shown - +hh + 24) % 24) * 36e5) / 1000;
}

// The figures across the hours asked for: the highest wind and gust, the rain added up, the lowest air. A figure is
// `whole` only when every hour has it.
function across(rows, asked) {
  const known = k => rows.map(r => r[k]).filter(v => !nil(v));
  const col = (k, f) => { const a = known(k); return { v: a.length ? f(a) : null, whole: a.length === asked }; };
  return { wind: col('wind', a => Math.max(...a)), gust: col('gust', a => Math.max(...a)), rain: col('rain', a => Math.round(a.reduce((x, y) => x + y, 0) * 10) / 10),
    air: col('air', a => Math.min(...a)), waves: col('waves', a => Math.max(...a)) };
}

// One limit. A known figure that breaks it is enough to be outside; being within needs every hour.
function limit(out, figure, ok, say, name) {
  if (!nil(figure.v) && !ok(figure.v)) out.outside.push(say(figure.v));
  else if (nil(figure.v) || !figure.whole) out.unknown.push(name);
  else out.within.push(say(figure.v));
}
function weatherChecks(out, f, L) {
  if (L.wind) limit(out, f.wind, v => v <= L.wind, v => `wind to ${v} mph`, 'wind');
  if (L.gust) limit(out, f.gust, v => v <= L.gust, v => `gusts to ${v} mph`, 'gusts');
  if (!nil(L.rain)) limit(out, f.rain, v => (L.rain === 0 ? v < 0.05 : v <= L.rain), v => (v < 0.05 ? 'no rain' : `${v.toFixed(1)} mm of rain`), 'rain');
  if (!nil(L.air)) limit(out, f.air, v => v >= L.air, v => `air down to ${Math.round(v)} °C`, 'air temperature');
}

// One place with a forecast, on one day. x: { restricts, notice (non-restricting notice held), unread (today's official
// advice is not read), level (the risk level shown for the day, or null), rows (the hours' figures), asked, why, stale }.
// state: 'advised' | 'outside' | 'unknown' | 'within'.
function judge(x, L) {
  const out = { within: [], outside: [], unknown: [], said: '' };
  if (x.restricts) return { ...out, state: 'advised', said: 'Official advice restricts swimming here.' };
  if (L.level) {
    if (!(x.level in RANK)) out.unknown.push('risk level');
    else (RANK[x.level] <= RANK[L.level] ? out.within : out.outside).push(`${x.level} risk level`);
  }
  weatherChecks(out, across(x.rows.map(r => ({ ...r, wind: nil(r.wind) ? null : mph(r.wind), gust: nil(r.gust) ? null : mph(r.gust) })), x.asked), L);
  const advice = x.unread ? 'SwimSignal has not read the official advice here.' : x.notice ? 'An official notice is held. Read it.' : 'No routine official advice is read for this place.';
  if (x.stale) return { ...out, state: 'unknown', said: 'Cannot say: this forecast is over eight hours old.', advice };
  const state = out.outside.length ? 'outside' : out.unknown.length || x.unread ? 'unknown' : 'within';
  const said = out.outside.length ? `Outside your limits: ${out.outside.join(', ')}.`
    : out.unknown.length ? `Cannot say: no ${out.unknown.join(', ')}${x.why ? ` (${x.why})` : ''}.`
    : out.within.length ? `Forecast within your limits: ${out.within.join(', ')}.` : 'You set no limits.';
  return { ...out, state, said, advice };
}
const ORDER = ['within', 'unknown', 'outside', 'advised'];
// A place sits with its best day.
const placeState = days => (days.some(d => d.state === 'advised') ? 'advised' : ORDER.find(s => days.some(d => d.state === s)) || 'unknown');

// A beach, on one day, from the hours on its own page (coast_hours.py's figures: waves h, wind w and gusts g in mph,
// from `start`). They reach today and tomorrow. No rain is published for a beach, and no pollution forecast is made.
function judgeBeach(co, day, L, hours, stale) {
  const out = { within: [], outside: [], unknown: [] };
  const LATER = 'No wave or wind forecast for this day yet. Beach forecasts reach today and tomorrow.';
  if (co === undefined) return { ...out, state: 'unknown', said: LATER };   // not asked for: the day is past their reach
  const rows = !co ? [] : hours.map(hh => Math.round((ukTime(day, hh) - co.start) / 3600)).filter(k => k >= 0 && k < co.hours)
    .map(k => ({ waves: co.h ? co.h[k] : null, wind: co.w ? co.w[k] : null, gust: co.g ? co.g[k] : null, rain: null, air: null }));
  if (!rows.length) return { ...out, state: 'unknown', said: co ? LATER : 'No wave or wind forecast could be read.' };
  const f = across(rows, hours.length);
  if (L.waves) limit(out, f.waves, v => v <= L.waves, v => (v < 0.05 ? 'hardly any waves' : `waves to ${v.toFixed(1)} m`), 'waves');
  weatherChecks(out, f, { ...L, rain: null, air: null });
  if (stale) return { ...out, state: 'unknown', said: 'Cannot say: this forecast is over eight hours old.' };
  const gaps = [...out.unknown, !nil(L.rain) ? 'rain' : '', !nil(L.air) ? 'air temperature' : ''].filter(Boolean);
  const said = out.outside.length ? `Outside your limits: ${out.outside.join(', ')}.`
    : `${out.within.length ? `${out.within.join(', ')}.` : ''}${gaps.length ? ` No ${gaps.join(' or ')} figure for beaches.` : ''}`.trim();
  return { ...out, state: out.outside.length ? 'outside' : gaps.length ? 'unknown' : 'within', said: said.charAt(0).toUpperCase() + said.slice(1) };
}
// The figures a beach page carries in data-co. null where there are none or they cannot be read.
function coastFigures(html) {
  const m = String(html).match(/\bdata-co="([^"]*)"/); if (!m) return null;
  try { const d = JSON.parse(m[1].replace(/&quot;/g, '"').replace(/&#x27;|&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&'));
    return Number.isFinite(d.start) && Array.isArray(d.h) ? d : null; } catch (e) { return null; }
}

// ------------------------------------------------------------------------------------------------ the page
const read = () => { try { return JSON.parse(localStorage.getItem(KEY) || 'null') || {}; } catch (e) { return {}; } };
const keep = v => { try { localStorage.setItem(KEY, JSON.stringify(v)); } catch (e) { /* this visit only */ } };
let chosen = null, more = {}, typed = null, run = 0;
const beachPages = new Map();
const beachPage = id => { if (!beachPages.has(id)) beachPages.set(id, fetch(`water/${encodeURIComponent(id)}/`).then(r => { if (!r.ok) throw new Error(r.status); return r.text(); }).then(coastFigures).catch(() => { beachPages.delete(id); return null; })); return beachPages.get(id); };
const settings = ctx => { if (!chosen) chosen = { ...DEFAULTS, from: ctx.from, within: ctx.within || DEFAULTS.within, ...read() }; return chosen; };
const set = (ctx, over) => { chosen = { ...settings(ctx), ...over }; keep(chosen); };

const opt = (v, label, cur) => `<option value="${v}"${String(v) === String(nil(cur) ? '' : cur) ? ' selected' : ''}>${label}</option>`;
const select = (k, label, options, cur) => `<label class="we-field" for="we-${k}"><span>${label}</span><select id="we-${k}" data-we="${k}">${options.map(([v, l]) => opt(v, l, cur)).join('')}</select></label>`;
function html(ctx) {
  const c = settings(ctx);
  return `<section class="nx-sec we" id="weekend">
    <h1 id="title" tabindex="-1">Where should I swim this weekend?</h1>
    <p class="meta">Places near you against your own limits. Nothing here says a swim is safe.</p>
    <form class="we-form" onsubmit="return false">
      <label class="we-field we-from" for="we-from"><span>Starting from</span><input id="we-from" type="search" placeholder="Town or postcode" autocomplete="off" autocorrect="off" spellcheck="false" value="${esc(typed !== null ? typed : c.from ? c.from.name : '')}"></label>
      <ul id="we-offers" class="we-offers"></ul>
      <div class="we-row">${select('within', 'How far', [[10, '10 miles'], [20, '20 miles'], [40, '40 miles'], [80, '80 miles']], c.within)}${select('when', 'When', Object.entries(WHEN).map(([k, v]) => [k, v.label]), c.when)}</div>
      <details class="we-limits"><summary>Your limits</summary><div class="we-row">
        ${select('level', 'Risk level no higher than', [['', 'No limit'], ['low', 'Low'], ['moderate', 'Moderate']], c.level)}
        ${select('wind', 'Wind up to', [[0, 'No limit'], [8, '8 mph'], [12, '12 mph'], [15, '15 mph'], [20, '20 mph'], [25, '25 mph']], c.wind)}
        ${select('gust', 'Gusts up to', [[0, 'No limit'], [20, '20 mph'], [25, '25 mph'], [35, '35 mph']], c.gust)}
        ${select('rain', 'Rain up to', [['', 'No limit'], [0, 'None'], [1, '1 mm'], [4, '4 mm']], c.rain)}
        ${select('air', 'Air at least', [['', 'No limit'], [0, '0 °C'], [5, '5 °C'], [10, '10 °C'], [15, '15 °C']], c.air)}
        ${select('waves', 'Waves up to (beaches)', [[0, 'No limit'], [0.3, '0.3 m'], [0.5, '0.5 m'], [1, '1 m'], [1.5, '1.5 m']], c.waves)}
      </div></details>
    </form>
    <div id="we-out" aria-live="polite"><p class="meta">${c.from ? 'Reading the forecasts…' : 'Type a town or a postcode to see places near it.'}</p></div>
  </section>`;
}

const HEAD = {
  within: ['Within your limits', 'On at least one day. The forecast can change.'],
  unknown: ['Cannot say', 'Something is missing, or the official advice was not read. That is not a warning and not an all clear.'],
  outside: ['Outside your limits', ''],
  advised: ['Swimming advised against or not permitted', 'Listed so you know they are not missing. Not offered.'],
};
const card = p => { const advice = p.state === 'advised' ? [] : [...new Set(p.days.map(d => d.advice).filter(Boolean))];
  return `<li class="we-card we-${p.state}"><a href="${esc(p.href)}"><b>${esc(p.name)}</b></a><p class="meta">${esc(p.sub)}</p>${p.notice || ''}
  ${p.days.map(d => `<p class="we-day"><b>${esc(shortName(d.day))}</b> <span>${esc(d.said)}</span></p>`).join('')}${advice.map(a => `<p class="meta">${esc(a)}</p>`).join('')}</li>`; };
function group(key, list) {
  if (!list.length) return '';
  const n = more[key] || (key === 'outside' || key === 'advised' ? 3 : SHOWN);
  return `<h2 class="we-h">${HEAD[key][0]} <span class="meta">${list.length}</span></h2>${HEAD[key][1] ? `<p class="meta">${HEAD[key][1]}</p>` : ''}
    <ul class="we-list">${list.slice(0, n).map(card).join('')}</ul>${list.length > n ? `<button type="button" class="nx-ctl" data-we-more="${key}">Show ${list.length - n} more</button>` : ''}`;
}

// ctx: { P, J, data, now, stale, dates, from, within, link(s, day), notice(s), unread(s), offers(text), loadPlaces(text), waters(), loadDoc(id) }
async function fill(root, ctx) {
  const c = settings(ctx), out = root.querySelector('#we-out'), mine = ++run;
  if (!out || !c.from) return;
  const P = ctx.P, today = ctx.today, all = weekendDays(today), days = all.filter(d => ctx.dates.includes(d));
  if (!days.length) { out.innerHTML = '<p>The forecast does not reach this weekend yet. It covers five days, so come back nearer the time.</p>'; return; }
  const miles = s => P.kmBetween(c.from, s) / MILE, hours = WHEN[c.when].hours;
  const near = ctx.data.spots.map(s => ({ s, mi: miles(s) })).filter(o => o.mi <= c.within).sort((a, b) => a.mi - b.mi);
  const looked = near.slice(0, LOOKED);
  const docs = await Promise.all(looked.map(o => ctx.loadDoc(o.s.id)));
  await ctx.loadPlaces(c.from.name);
  if (mine !== run || !out.isConnected) return;
  const places = looked.map(({ s, mi }, i) => {
    const o = P.official(s), tabs = P.dayTabs(s, ctx.data);
    const byDay = days.map(day => {
      const got = hours.map(hh => ctx.J.atHour(docs[i], day, hh, ctx.now)), rows = got.filter(w => w.state === 'ok');
      const why = got.find(w => w.state !== 'ok');
      const tab = tabs.find(t => t.date === day);
      return { day, ...judge({ restricts: !!(o && o.restricts), notice: !!o, unread: ctx.unread(s), level: tab ? tab.level : null, rows, asked: hours.length,
        why: why && ({ later: 'no hourly forecast that far ahead', old: 'the hourly forecast is over a day old', none: 'no hourly forecast', passed: 'those hours have passed' })[why.state], stale: ctx.stale }, c) };
    });
    return { id: s.id, name: s.name, href: ctx.link(s, byDay[0].day), sub: `${milesSaid(mi)} in a straight line · ${s.kind === 'lake' ? 'lake' : s.kind === 'river' ? 'river' : 'water'}`, notice: o ? ctx.notice(s) : '', days: byDay, state: placeState(byDay) };
  });
  const by = k => places.filter(p => p.state === k);
  const sea = (ctx.waters() || []).map(w => ({ name: w[0], id: w[1], where: w[2], lat: w[3], lon: w[4], kind: w[5] }))
    .filter(w => w.kind === 'sea' && Number.isFinite(w.lat)).map(w => ({ ...w, mi: miles(w) })).filter(w => w.mi <= c.within).sort((a, b) => a.mi - b.mi);
  const shown = sea.slice(0, more.beach || BEACHES);
  const later = days.length < all.length ? `<p class="meta">${esc(dayName(all[1]))} is beyond the five-day forecast. Come back tomorrow.</p>` : '';
  const reach = days.some(d => d <= addDays(today, 1));
  const beaches = figures => !sea.length ? '' : !reach ? `<h2 class="we-h">Beaches <span class="meta">${sea.length}</span></h2>
    <p class="meta">Beach wave and wind forecasts reach today and tomorrow only, so ${esc(shortName(days[0]))}'s appear on ${esc(shortName(addDays(days[0], -1)))}. <b>Warnings at beaches are not checked here.</b></p>
    <ul class="we-list">${shown.map(w => card({ state: 'unknown', name: w.name, href: `water/${encodeURIComponent(w.id)}/`, sub: `${milesSaid(w.mi)} in a straight line · ${w.where}`, days: [] })).join('')}</ul>
    ${sea.length > shown.length ? `<button type="button" class="nx-ctl" data-we-more="beach">Show ${Math.min(BEACHES, sea.length - shown.length)} more beaches</button>` : ''}` : `<h2 class="we-h">Beaches <span class="meta">${sea.length}</span></h2>
    <p class="meta"><b>Warnings at beaches are not checked here.</b> Open each beach's page before you go. SwimSignal makes no pollution forecast for the sea. Waves and wind reach today and tomorrow only.</p>
    <ul class="we-list">${shown.map((w, i) => card({ state: 'unknown', name: w.name, href: `water/${encodeURIComponent(w.id)}/`, sub: `${milesSaid(w.mi)} in a straight line · ${w.where}`, days: days.map(day => ({ day, ...judgeBeach(day <= addDays(today, 1) ? figures[i] : undefined, day, c, hours, ctx.stale) })) })).join('')}</ul>
    ${sea.length > shown.length ? `<button type="button" class="nx-ctl" data-we-more="beach">Show ${Math.min(BEACHES, sea.length - shown.length)} more beaches</button>` : ''}
    <p class="meta">Waves generated using E.U. Copernicus Marine Service Information, <a href="https://doi.org/10.48670/moi-00055">doi.org/10.48670/moi-00055</a>. Wind: Met Office © Crown copyright.</p>`;
  const forecast = !near.length ? `<p>No river or lake with a forecast within ${c.within} miles. Try a longer distance.</p>`
    : `${by('within').length ? '' : '<p><b>No river or lake here is within your limits with its advice accounted for.</b></p>'}${ORDER.map(k => group(k, by(k))).join('')}
      ${near.length > looked.length ? `<p class="meta">Only the nearest ${looked.length} of ${near.length} rivers and lakes are looked at.</p>` : ''}`;
  const draw = figures => { out.innerHTML = `${ctx.stale ? '<p class="we-warn">This forecast is over eight hours old, so nothing is called within your limits.</p>' : ''}
    <p class="meta">${days.map(dayName).join(' and ')}, ${WHEN[c.when].label.toLowerCase()}, ${WHEN[c.when].span}. Nearest first. The order is not a rating.</p>${later}
    ${forecast}${beaches(figures)}`; };
  draw(shown.map(() => null));
  // Only the days a beach forecast reaches are worth a page each.
  if (shown.length && reach) {
    const figures = await Promise.all(shown.map(w => beachPage(w.id)));
    if (mine === run && out.isConnected) draw(figures);
  }
}

function mount(app, ctx) {
  const root = app.querySelector('#weekend'); if (!root) return;
  const offers = root.querySelector('#we-offers'), from = root.querySelector('#we-from');
  const suggest = async () => {
    const v = from.value; typed = v; await ctx.loadPlaces(v);
    if (from.value !== v || !offers.isConnected) return;
    offers.innerHTML = ctx.offers(v).map((p, i) => `<li><button type="button" data-we-place="${i}">${esc(p.name)}</button></li>`).join('');
    offers.found = ctx.offers(v);
  };
  root.addEventListener('input', e => { if (e.target === from) { e.stopPropagation(); suggest(); } });
  root.addEventListener('keydown', e => { if (e.target === from && e.key === 'Enter') { const b = offers.querySelector('button'); if (b) { e.preventDefault(); b.click(); } } });
  root.addEventListener('change', e => { const k = e.target.dataset && e.target.dataset.we; if (!k) return;
    const v = e.target.value; set(ctx, { [k]: k === 'when' || k === 'level' ? v : v === '' ? null : +v }); more = {}; fill(root, ctx); });
  root.addEventListener('click', e => {
    const pick = e.target.closest('[data-we-place]'), m = e.target.closest('[data-we-more]');
    if (pick) { const p = offers.found[+pick.dataset.wePlace]; set(ctx, { from: { name: p.name, lat: p.lat, lon: p.lon } }); typed = null; from.value = p.name; offers.innerHTML = ''; more = {}; fill(root, ctx); }
    if (m) { const k = m.dataset.weMore; more[k] = (more[k] || (k === 'outside' || k === 'advised' ? 3 : k === 'beach' ? BEACHES : SHOWN)) + SHOWN; fill(root, ctx); }
  });
  fill(root, ctx);
}

const api = { DEFAULTS, WHEN, weekendDays, ukTime, judge, judgeBeach, placeState, coastFigures, html, mount };
if (typeof module === 'object' && module.exports) module.exports = api; else window.PVWeekend = api;
})();
