// Three visual treatments of Home and a place's page, for Ethan to choose from (21 December 2026). A prototype: only the
// local preview server loads it (scripts/preview_redesign.py --treatments), and no build publishes it.
//
//   ?look=1  Field journal   editorial outdoor photography
//   ?look=2  Lake house      a native weather app, dark
//   ?look=3  Waterline       SwimSignal's own: one waterline through every page
//   ?look=a  the design chosen as the starting point (Home A, Place A), for comparison
//
// Every fact, word and number comes from the page's own model (window.PV, FiveDays, levels.js), through the same functions
// the current page calls. Nothing here works out a level, a figure or an advice line of its own. app.js calls home(),
// homeBody(), place() and mount() in place of its own drawing when window.TREATMENT is set.
(function () {
'use strict';
const root = document.documentElement;
let look = 'a', bare = false;
try { if (new URLSearchParams(location.search).has('bare')) sessionStorage.setItem('dipcast.bare', '1'); bare = !!sessionStorage.getItem('dipcast.bare'); } catch (e) { /* no storage */ }
try { const q = new URLSearchParams(location.search).get('look');
  if (/^[abc123]$/.test(q || '')) sessionStorage.setItem('dipcast.treat', q);
  look = sessionStorage.getItem('dipcast.treat') || '3'; } catch (e) { look = '3'; }
const NAMES = { 1: 'Field journal', 2: 'Lake house', 3: 'Waterline' };
const css = f => { const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = 'treatments/' + f; document.head.append(l); };
css('switch.css');
if (NAMES[look]) { root.classList.add('tx', 'tx' + look); css('shared.css'); css(['', 'journal.css', 'lakehouse.css', 'waterline.css'][look]); }

// The strip at the foot that moves between the treatments, for the review only. ?bare leaves it out, for screenshots.
function switcher() {
  if (bare) return;
  const old = document.getElementById('tx-switch'); if (old) old.remove();
  const n = document.createElement('nav'); n.id = 'tx-switch'; n.setAttribute('aria-label', 'Design treatments under review');
  const at = l => { const u = new URL(location.href); u.searchParams.set('look', l); return u.pathname + u.search + u.hash; };
  n.innerHTML = [['a', 'A, as chosen'], ['1', '1 Field journal'], ['2', '2 Lake house'], ['3', '3 Waterline']].map(([l, t]) => `<a href="${at(l)}"${look === l ? ' aria-current="true"' : ''}>${t}</a>`).join('');
  document.body.append(n);
}
if (!NAMES[look]) { addEventListener('DOMContentLoaded', () => setTimeout(switcher, 600)); return; }

// ------------------------------------------------------------------------------------------------ shared parts
const isNum = v => typeof v === 'number' && Number.isFinite(v);
const RANK = { low: 1, moderate: 2, high: 3, 'very high': 4 };
const WORD = { low: 'Low', moderate: 'Moderate', high: 'High', 'very high': 'Very high' };
const tempOf = s => { const e = s.water_temp_est; return e && isNum(e.temp_c) ? e : null; };
const airOn = (s, day) => (s.weather && (s.weather.days || []).find(x => x.date === day)) || null;
const sub = s => [s.river && !s.name.includes(s.river) ? s.river : '', s.area].filter(Boolean).join(' · ');
const pic = (id, cls, first) => nxPhoto(id, cls, first);

// Places whose photo was picked by eye for the opening (open water, good light, a level horizon, sharp at 1,024 px or
// more). Only the order of the photos is chosen here: a place is shown only at low risk that day, with no official
// notice, exactly as nxPicks has it, and each area once. The rest of nxPicks follows.
const EYE = ['crummock-water', 'rydal-water', 'osm-itchen-compton-lock', 'scot-lomond-milarrochy', 'scot-lomond-rowardennan', 'windrush-minster-lovell', 'osm-dane-three-shires-head', 'barle-landacre', 'tees-low-force', 'wastwater', 'bw-ukj2310-11945', 'scot-spey-carron', 'brothers-water', 'osm-blackaton-shilley-pool', 'stour-dedham', 'osm-lathkill-dale', 'elter-water', 'blea-tarn'];
function covers(day, n) {
  const ok = id => { const s = spotOf(id); return s && photoOf(id) && !P.official(s) && dayLevel(s, day) === 'low' ? s : null; };
  const eye = EYE.map(ok).filter(Boolean), seen = new Set(), first = eye.filter(s => !seen.has(s.area) && seen.add(s.area));
  const all = [...first, ...eye.filter(s => !first.includes(s))];
  for (const s of nxPicks(day)) if (!all.includes(s)) all.push(s);
  return all.slice(0, n);
}
const mineOf = () => knownSaved().map(spotOf).filter(Boolean);

// A day's name, cut to its first letter by the stylesheet where the column is too narrow for three.
const short = d => { const w = P.headDay(d) === 'today' ? 'Today' : P.tabName(d).slice(0, 3); return `${esc(w[0])}<s>${esc(w.slice(1))}</s>`; };
// A place's five days as five marks. The mark's height steps with the level as well as its colour, so it is not colour
// alone, and a screen reader gets the days in words.
function marks(s) {
  if (!daily(s)) return `<span class="tx-marks tx-flat">${esc(P.levelWords(dayLevel(s, homeDay())))}</span>`;
  const t = P.dayTabs(s, DATA);
  return `<span class="tx-marks" aria-hidden="true">${t.map(d => `<span class="tx-m r${RANK[d.level] || 0} ${RANK[d.level] ? d.cls : 'none'}"><i></i><b>${short(d.date)}</b><em>${RANK[d.level] ? WORD[d.level] : 'No data'}</em></span>`).join('')}</span><span class="sr">${esc(t.map(d => d.said).join('. '))}.</span>`;
}
const wordNow = (s, day) => { const l = dayLevel(s, day); return `<span class="tx-lv ${P.cls(l)}">${esc(nxWords(l))}</span>`; };
const airWater = (s, day) => { const w = tempOf(s), a = airOn(s, day), bits = [];
  if (w && day === today()) bits.push(`<span><b>${Math.round(w.temp_c)}°</b> water, estimate</span>`);
  if (a && isNum(a.tmax)) bits.push(`<span><b>${Math.round(a.tmax)}°</b> air</span>`);
  return bits.length ? `<span class="tx-aw">${bits.join('')}</span>` : ''; };

const search = (ph = 'River, lake, town or postcode') => `<form class="nx-search tx-search" role="search" onsubmit="return false" id="find"><label class="sr" for="q">A river, lake, town or postcode</label>
  <div class="field">${IC.search}<input id="q" type="search" placeholder="${ph}" autocomplete="off" autocapitalize="none" spellcheck="false" enterkeyhint="search" value="${esc(route.q || '')}"></div></form>`;
const ledes = () => `<p class="nx-lede">Sewage pollution forecast for ${DATA.spots.length} rivers and lakes, five days ahead. Not a water test.</p>
  <p class="nx-lede nx-outside" id="outside-n">${nxOutside()}</p>`;
const NOTE = '<p class="meta tx-picknote">The forecast for sewage pollution, not a water test. Check the signs at the water.</p>';

// Your places as one table: a place a row, a day a column, one header. What has changed since the last look and today's
// readings are nxYours's own lines, taken from it whole.
function yours(mine, day, shown) {
  const own = nxYours(mine, day, shown), list = mine.slice(0, 6), cut = own.indexOf('<p class="nx-more-line">');
  const since = (/<p class="nx-since">.*?<\/p>/.exec(own) || [''])[0];
  const row = x => { const t = P.dayTabs(x, DATA), href = link({ id: x.id, day });
    const cells = !daily(x) ? `<td class="tx-c tx-one" colspan="${dates().length}"><span class="tx-lv ${P.cls(dayLevel(x, day))}">${esc(P.levelWords(dayLevel(x, day)))}</span></td>`
      : t.map(d => `<td class="tx-c"><a class="tx-lv ${NX_CELL[d.level] ? d.cls : 'none'} r${RANK[d.level] || 0}" href="${link({ id: x.id, day: d.date })}" aria-label="${esc(d.said)}"><i aria-hidden="true"></i><span aria-hidden="true">${NX_CELL[d.level] || 'No data'}</span></a></td>`).join('');
    const o = P.official(x);
    return `<tr><th scope="row"><a class="tx-name" href="${href}">${pic(x.id, 'tx-tph')}<span><b>${esc(x.name)}</b><small>${esc(sub(x))}</small></span></a>${o ? nxNotice(x, true) : ''}</th>${cells}</tr>`; };
  return `<section class="nx-sec tx-yours${mine.length <= 5 ? ' few' : ''}" aria-labelledby="yours-h"><div class="nx-h"><h2 id="yours-h">Your places</h2><a href="${link({ view: 'saved' })}">${mine.length > list.length ? `All ${mine.length}` : 'Saved'}</a></div>
    <table class="tx-table"><caption class="sr">Sewage pollution risk at your places, the next five days</caption><thead><tr><td><span aria-hidden="true">Sewage pollution risk</span></td>${dates().map(d => `<th scope="col">${esc(P.headDay(d) === 'today' ? 'Today' : P.tabName(d))} <b>${new Date(d + 'T12:00:00').getDate()}</b></th>`).join('')}</tr></thead>
    <tbody>${list.map(row).join('')}</tbody></table>${since}${own.slice(cut)}`;
}
const areaId = a => (AREA_PHOTO[a.name] && a.ids.includes(AREA_PHOTO[a.name]) && photoOf(AREA_PHOTO[a.name]) ? AREA_PHOTO[a.name] : '') || a.ids.find(photoOf);
const tail = (day, shown, counted) => { const t = P.tally(DATA.spots, day);
  return `<p class="meta nx-issued">${counted ? '' : `${t.low} of the ${t.n} places at low risk ${esc(dayWord(day))}. `}${nxIssued()}. <a href="${link({ view: 'map', day })}">${counted ? 'See every place' : 'See them'} on the map</a>.</p>${nxCredits(shown)}${supportHtml()}`; };

// ---------------------------------------------------------------- graphics: each is one real figure, drawn
// Water: where the estimate sits from 0 to 25 °C, its give or take, and the RNLI's 15 °C cold water line.
function gTemp(t, within) {
  const x = v => Math.max(0, Math.min(100, v / 25 * 100)), w = isNum(within) ? within : 0;
  return `<span class="g g-temp" aria-hidden="true"><span class="g-track">${w ? `<i class="g-range" style="left:${x(t - w)}%;width:${x(t + w) - x(t - w)}%"></i>` : ''}<i class="g-line" style="left:${x(P.COLD_C || 15)}%"></i><i class="g-at" style="left:${x(t)}%"></i></span>
    <span class="g-ends"><span>0°</span><span class="g-mid" style="left:${x(P.COLD_C || 15)}%">${P.COLD_C || 15}° cold below</span><span>25°</span></span></span>`;
}
// A gauge: the reading against its usual range, on a scale that holds both.
function gLevel(rs) {
  const lo = rs.typical_low_m, hi = rs.typical_high_m, v = rs.level_m; if (![lo, hi, v].every(isNum) || hi <= lo) return '';
  const pad = (hi - lo) * .25, a = Math.min(lo - pad, v - pad / 2), b = Math.max(hi + pad, v + pad / 2), y = q => (q - a) / (b - a) * 100;
  return `<span class="g g-level" aria-hidden="true"><span class="g-track"><i class="g-range" style="left:${y(lo)}%;width:${y(hi) - y(lo)}%"></i><i class="g-at" style="left:${y(v)}%"></i></span>
    <span class="g-ends"><span style="left:${y(lo)}%" class="g-mid">${num(lo, 2)} m</span><span style="left:${y(hi)}%" class="g-mid">${num(hi, 2)} m</span></span></span>`;
}
// Daylight: the sun's hours on the day's 24, and now where the day shown is today.
function gDay(rise, set, isToday) {
  const h = t => { const m = /^(\d+):(\d+)$/.exec(t || ''); return m ? +m[1] + m[2] / 60 : null; }, a = h(rise), b = h(set); if (a === null || b === null) return '';
  const X = t => t / 24 * 240, mid = (a + b) / 2, half = (b - a) / 2, Y = t => 44 - 34 * Math.cos((t - mid) / half * Math.PI / 2);
  const pts = Array.from({ length: 25 }, (_, i) => a + (b - a) * i / 24).map(t => `${X(t).toFixed(1)},${Y(t).toFixed(1)}`).join(' ');
  const d = new Date(now()), n = isToday ? h(d.toLocaleTimeString('en-GB', { timeZone: 'Europe/London', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })) : null;
  return `<svg class="g g-day" viewBox="0 0 240 56" aria-hidden="true"><line x1="0" x2="240" y1="44" y2="44" class="g-base"/><polygon points="${X(a)},44 ${pts} ${X(b)},44" class="g-fill"/><polyline points="${pts}" class="g-arc"/>${n === null ? '' : `<line x1="${X(n)}" x2="${X(n)}" y1="8" y2="44" class="g-now"/><circle cx="${X(n)}" cy="${n > a && n < b ? Y(n) : 44}" r="4.5" class="g-sun${n > a && n < b ? ' up' : ''}"/>`}</svg>`;
}
const DIRS = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
const from = deg => isNum(deg) ? DIRS[Math.round(deg / 45) % 8] : '';
const gWind = deg => !isNum(deg) ? '' : `<svg class="g g-wind" viewBox="0 0 56 56" aria-hidden="true"><circle cx="28" cy="28" r="25" class="g-ring"/><path d="M28 6v4M28 46v4M6 28h4M46 28h4" class="g-base"/><g transform="rotate(${Math.round(deg)} 28 28)"><path d="M28 12v29M21 34l7 8 7-8" class="g-arrow"/></g></svg>`;
function gRain(s, day) {
  const rows = dates().map(d => ({ d, x: (s.days || []).find(q => q.date === d) })), top = Math.max(20, ...rows.map(r => r.x && isNum(r.x.rain_48h_mm) ? r.x.rain_48h_mm : 0));
  return `<span class="g g-rain" aria-hidden="true">${rows.map(r => { const v = r.x && isNum(r.x.rain_48h_mm) && !(r.x.rain_missing_share > 0) ? r.x.rain_48h_mm : null;
    return `<span class="${r.d === day ? 'on' : ''}${v === null ? ' none' : ''}"><i style="height:${v === null ? 0 : Math.max(2, v / top * 40)}px"></i><b>${short(r.d)}</b></span>`; }).join('')}</span>`;
}

// The day's conditions, each with its own graphic. The value, the note and whether it is a reading are the page's own
// (P.answer, pnTag, conditionValue): a figure this does not know is drawn as words alone.
function conditions(s, day, keep) {
  const a = P.answer(s, day, DATA, now()), w = airOn(s, day), isToday = day === today();
  const one = c => { const tag = pnTag(c); let g = '', k = c.k, big = '';
    if (c.k === 'Water') { const e = tempOf(s); if (e && isToday && !/^Measured/.test(c.note || '')) g = gTemp(e.temp_c, e.within_c); }
    else if (/^(River|Lake) level$/.test(c.k) && c.v !== 'No current reading') g = gLevel(s.river_state);
    else if (c.k === 'Daylight' && w) g = gDay(w.sunrise, w.sunset, isToday);
    else if (c.k === 'Rain') g = gRain(s, day);
    else if (c.k === 'Air' && w) { g = gWind(w.wind_from); big = from(w.wind_from) ? `<span class="tx-extra">Wind from the ${from(w.wind_from)}${isNum(w.gust_kmh) ? `, gusts to ${Math.round(w.gust_kmh)} km/h` : ''}</span>` : ''; }
    return `<div class="tx-cond k-${c.k.toLowerCase().replace(/[^a-z]+/g, '-')}${tag === 'Reading' ? ' is-read' : ''}"><dt>${esc(k)}${tag ? `<span class="tx-tag">${esc(tag)}</span>` : ''}</dt>${conditionValue(c, s)}${big ? `<dd class="tx-x">${big}</dd>` : ''}${g ? `<dd class="tx-g">${g}</dd>` : ''}</div>`; };
  const list = a.conditions.filter(c => !keep || keep(c));
  return list.length ? `<dl class="tx-conds n${list.length}">${list.map(one).join('')}</dl>` : '';
}
// What follows the figures: the satellite picture, cold water and the lake's shore, the page's own lines.
function condTail(s, day) {
  const h = pnConds(s, day); if (!h) return '';
  const i = h.indexOf('</dl>'), rest = (i < 0 ? h.replace(/^.*?<\/h2>/s, '') : h.slice(i + 5)).replace(/<\/section>\s*$/, '');
  return rest.trim() ? `<div class="tx-condtail">${rest}</div>` : '';
}
// The answer as the page has it, without its row of day cells: each treatment draws the days once, as its own timeline.
const answer = (s, day) => pnAnswer(s, day).replace(nxDayHead() + pnCells(s, day), '');
// The five-day section's own parts (fivedays.js): the reading in words, what each row is, and how current each input is.
function days5(s, day) {
  const m = window.FiveDays && window.FiveDays.model(s, DATA, now(), P); if (!m) return null;
  const t = document.createElement('template'); t.innerHTML = window.FiveDays.html(m, day);
  const g = q => { const e = t.content.querySelector(q); return e ? e.outerHTML : ''; };
  return { m, whole: window.FiveDays.html(m, day, c => link({ id: s.id, day: c.date })), reads: g(`[data-fd-read="${day}"]`), adv: g('.fd-adv'), foot: g('#fd-foot'), fresh: g('.fd-fresh') };
}
const dayHref = (s, c, day) => `href="${link({ id: s.id, day: c.date })}" data-day="${c.date}"${c.date === day ? ' aria-current="date"' : ''} aria-label="${esc(window.FiveDays.readOf(c, {}))}"`;
// Everything under the top, in the page's own groups and folds.
function groups(s, day, group, log) {
  return { why: group('Why this level', [foldSec(behindHtml(s, day), 'behind', behindSaid(s, day)), foldSec(upstreamHtml(s, day), 'upstream', upstreamSaid(s, day)), plumeWanted(s) ? '<div id="plume-slot"></div>' : '', foldSec(riverHtml(s, day), 'riverdays', riverSaid(s))]),
    history: group('History', [seasonTile(s), foldSec(recordHtml(s, testedHtml(s, day) + (labTile(s) ? '' : labHtml(s))), 'record', recordSaid(s)), labTile(s) ? foldSec(labHtml(s, true), 'lab', labSaid(s)) : '', foldSec(groupsHtml(s), 'groupsamples', groupsSaid(s))]),
    around: group('Around here', [placeSec(s, placeFactsHtml(s)), nearbyHtml(s, day), foldSec(getThereHtml(s), 'getthere', getThereSaid(s)), amenitiesHtml(s) ? foldSec(amenitiesHtml(s), 'toilets', amenitiesSaid(s)) : '', accessHtml(s) ? foldSec(accessHtml(s), 'access', accessSaid(s)) : '', afterHtml(s) ? foldSec(afterHtml(s), 'after', afterSaid(s)) : '', outdoorsHtml(s) ? foldSec(outdoorsHtml(s), 'outdoors', outdoorsSaid(s)) : '', wildlifeTile(s)]),
    swimmers: group('Swimmers', [log, foldSec(swimmersHtml(s), 'swimmers', swimmersSaid(s))]) };
}
const chart = (s, day) => window.RiverChart ? window.RiverChart.slot(s, day === today(), now()) : '';
const since = (s, day) => window.SinceYesterday ? window.SinceYesterday.slot(s, day === today()) : '';
const photoFig = (s, hero) => hero ? { img: `<img src="guides/photos/${encodeURIComponent(hero.file)}" width="${hero.w}" height="${hero.h}" alt="${esc(String(hero.caption || s.name).replace(/[.\s]+$/, ''))}." decoding="async" fetchpriority="high">`, cap: credit(hero) }
  : { img: '<img class="tx-drawn" src="icons/fells-wide.webp" width="3000" height="1200" alt="" decoding="async">', cap: 'No photo of this place yet. A drawing, not this place.' };
const head = s => `<div class="tx-head"><h1 id="title" tabindex="-1"${s.name.length > 26 ? ' class="long"' : ''}>${esc(s.name)}</h1><p class="kind">${esc(kindLine(s))}</p><p class="meta" id="tool-said" role="status"></p></div>`;
const shell = (cls, inner) => `${nxBar()}<main id="main" class="${cls}">${inner}</main>${nxTabbar()}`;

const T = { n: Number(look), name: NAMES[look], switcher };

// ================================================================ 1. Field journal
const journal = {
  home(day, q) {
    const mine = mineOf().filter(s => photoOf(s.id)), own = mine.length >= 3, list = own ? mine.slice(0, 3) : covers(day, 3);
    return `<section class="j-hero"><div class="j-words nx-hello"><h1 id="title" tabindex="-1">Where do you swim?</h1>${search()}${ledes()}${nxQuick(day)}</div>
      ${q ? '' : `<div class="j-plates" role="group" aria-label="${own ? 'Your places' : 'Low risk ' + esc(dayWord(day))}">${list.map((s, i) => `<a class="j-plate p${i}" href="${link({ id: s.id, day })}">${pic(s.id, 'j-ph', i === 0)}<span class="j-cap"><b>${esc(s.name)}</b><span>${wordNow(s, day)} ${esc(dayWord(day))} · ${esc(s.area || '')}</span></span></a>`).join('')}</div>`}</section>`; },
  body(day) {
    const mine = mineOf(), shown = [...covers(day, 3).map(s => s.id)], as = P.areas(DATA.spots, day);
    for (const a of as) { const id = areaId(a); if (id) shown.push(id); }
    return `${mine.length ? yours(mine, day, shown) : NOTE}${here ? nxNearby(day) : ''}
      <section class="nx-sec j-areas" aria-labelledby="areas-h"><h2 id="areas-h">Around Britain</h2><div class="j-index"><ul>${as.map((a, i) => `<li><a href="${link({ area: a.name, day })}" data-shot="${i}">${pic(areaId(a), 'j-th')}<b>${esc(a.name)}</b><span>${a.low} of ${a.n} at low risk ${esc(dayWord(day))}</span></a></li>`).join('')}</ul>
      <div class="j-shot" aria-hidden="true">${as.map((a, i) => pic(areaId(a), 'j-sh' + (i ? '' : ' on'))).join('')}</div></div></section>${tail(day, shown)}`; },
  place(s, day, x) {
    const f = photoFig(s, x.hero), g = groups(s, day, x.group, x.log), d = days5(s, day);
    return `<div class="j-top">${x.tools}${head(s)}${officialHtml(x.o)}<figure class="j-fig">${f.img}<figcaption>${f.cap}</figcaption></figure>
      <div class="j-sum">${stale()}${x.missed}${answer(s, day)}${x.alerts}${x.actions}${x.share}</div></div>
      ${d ? `<section class="fivedays j-days tx-days" id="fivedays" aria-labelledby="fivedays-h"><h2 id="fivedays-h">The next five days</h2>${d.adv}
        <div class="j-grid" role="group" aria-label="Pick a day">${`<div class="j-rk" aria-hidden="true"><span></span><span>Pollution</span><span>Rain, 2 days to midday</span>${d.m.hasRiver ? '<span>River level</span>' : ''}<span>Water, estimate</span><span>Air and wind</span></div>`}${d.m.cols.map(c => `<a class="j-col" ${dayHref(s, c, day)}><span class="j-d">${esc(c.name)}<b>${esc(c.dom)}</b></span>
          <span class="j-l tx-lv ${c.cls || 'none'} r${RANK[c.level] || 0}"><i></i>${esc(c.short || (d.m.daily ? 'No forecast' : 'No daily level'))}</span><span class="${c.rain.v === null ? 'no' : ''}">${esc(c.rain.said)}</span>${d.m.hasRiver ? `<span class="${c.river && c.river.kind !== 'none' ? '' : 'no'}">${esc(c.river ? capFirst(c.river.said) : 'no figure')}</span>` : ''}<span class="${c.water.v === null ? 'no' : ''}">${esc(c.water.said)}</span><span>${esc(c.air.said)}${c.air.wind !== null ? ` <small>${esc(c.air.wind)} km/h</small>` : ''}</span></a>`).join('')}</div>
        <div class="tx-dayread">${d.reads}</div><details class="tx-fold"><summary>What each row is, and how current</summary>${d.foot}${d.fresh}</details></section>` : ''}
      <section class="j-now" aria-labelledby="now-h"><h2 id="now-h">Conditions ${esc(dayWord(day))}</h2>${conditions(s, day)}${condTail(s, day)}</section>
      <div class="j-two pn-col">${chart(s, day)}${since(s, day)}${rainDaysTile(s)}</div>
      <div class="j-groups">${g.why}${g.around}${g.history}${g.swimmers}</div>`; },
};

// ================================================================ 2. Lake house
const station = (s, day, i, cls = '') => `<a class="l-st ${cls}" href="${link({ id: s.id, day })}">${pic(s.id, 'l-ph', i === 0)}<span class="l-in"><span class="l-nm"><b>${esc(s.name)}</b><span>${esc(sub(s))}</span></span>${wordNow(s, day)}${airWater(s, day)}${marks(s)}</span></a>`;
const lakehouse = {
  home(day, q) {
    const mine = mineOf(), own = mine.length >= 3, list = own ? mine.slice(0, 3) : covers(day, 3);
    return `<section class="l-hero"><div class="l-words nx-hello"><h1 id="title" tabindex="-1">Where do you swim?</h1>${search()}${nxQuick(day)}${ledes()}</div>
      ${q ? '' : `<div class="l-sts" role="group" aria-label="${own ? 'Your places' : 'Low risk ' + esc(dayWord(day))}">${list.map((s, i) => station(s, day, i, i ? '' : 'big')).join('')}</div>`}</section>`; },
  body(day) {
    const mine = mineOf(), shown = covers(day, 3).map(s => s.id), as = P.areas(DATA.spots, day);
    for (const a of as) { const id = areaId(a); if (id) shown.push(id); }
    return `${mine.length ? yours(mine, day, shown) : NOTE}${here ? nxNearby(day) : ''}
      <section class="nx-sec l-areas" aria-labelledby="areas-h"><h2 id="areas-h">Areas</h2><ul>${as.map(a => `<li><a href="${link({ area: a.name, day })}">${pic(areaId(a), 'l-ath')}<span><b>${esc(a.name)}</b><small>${a.low} of ${a.n} at low risk ${esc(dayWord(day))}</small><i class="l-share" aria-hidden="true"><i style="width:${a.n ? a.low / a.n * 100 : 0}%"></i></i></span></a></li>`).join('')}</ul></section>${tail(day, shown)}`; },
  place(s, day, x) {
    const f = photoFig(s, x.hero), g = groups(s, day, x.group, x.log), d = days5(s, day);
    const top = d ? Math.max(20, ...d.m.cols.map(c => c.rain.v || 0)) : 20;
    return `<div class="l-top"><figure class="l-fig">${f.img}<figcaption>${f.cap}</figcaption></figure>${x.tools}
      <div class="l-lead">${head(s)}${officialHtml(x.o)}${stale()}${x.missed}${answer(s, day)}${x.alerts}${x.actions}${x.share}</div></div>
      <div class="l-bento">
      ${d ? `<section class="fivedays l-tile l-days tx-days" id="fivedays" aria-labelledby="fivedays-h"><h2 id="fivedays-h">The next five days</h2>${d.adv}
        <ol>${d.m.cols.map(c => `<li><a class="l-row" ${dayHref(s, c, day)}><b>${esc(c.name)}</b><span class="l-g tx-lv ${c.cls || 'none'}"><span class="l-steps">${[1, 2, 3, 4].map(k => `<i class="${k <= (RANK[c.level] || 0) ? 'on' : ''}"></i>`).join('')}</span>${esc(c.short || (d.m.daily ? 'No forecast' : 'No daily level'))}</span>
          <span class="l-r${c.rain.v === null ? ' no' : ''}"><i style="width:${c.rain.v === null ? 0 : c.rain.v / top * 100}%"></i><em>${esc(c.rain.said)}</em></span><span class="l-t">${esc(c.air.said)}</span></a></li>`).join('')}</ol>
        <p class="l-key" aria-hidden="true"><span></span><span>Sewage pollution risk</span><span>Rain, 2 days to midday</span><span>Air</span></p>
        <div class="tx-dayread">${d.reads}</div><details class="tx-fold"><summary>What each row is, and how current</summary>${d.foot}${d.fresh}</details></section>` : ''}
      <section class="l-conds" aria-labelledby="now-h"><h2 id="now-h" class="sr">Conditions ${esc(dayWord(day))}</h2>${conditions(s, day)}</section></div>
      <div class="l-more pn-col">${condTail(s, day) ? `<section class="l-tile">${condTail(s, day)}</section>` : ''}${chart(s, day)}${since(s, day)}${rainDaysTile(s)}</div>
      <div class="l-groups">${g.why}${g.around}${g.history}${g.swimmers}</div>`; },
};

// ================================================================ 3. Waterline
// One idea carries every page: a waterline. What you can see from the bank (photos, air, rain, daylight) sits above it;
// what is in the water (pollution, temperature, the level at the gauge) sits below. The swimmer's orange from the mark is
// kept for one thing, the float: it marks the day shown and starts the search, and is never a level's colour.
const wave = (cls = '') => `<svg class="w-wave ${cls}" viewBox="0 0 2880 40" preserveAspectRatio="none" aria-hidden="true"><path d="M0 20C120 6 240 6 360 18S600 34 720 20 960 6 1080 18 1320 34 1440 20 1680 6 1800 18 2040 34 2160 20 2400 6 2520 18 2760 34 2880 20V40H0Z"/></svg>`;
const float = '<span class="w-float" aria-hidden="true"></span>';
let lastDay = 0;
// Every place on the forecast, and round them the official bathing waters, which draw the coast. Positions are the data's
// own; no coastline is drawn that the data does not hold. A colour is never alone: the list beside it says each count.
function dotMap(day) {
  const X = lon => (lon + 8.4) * Math.cos(54.5 * Math.PI / 180) * 62, Y = lat => (59.2 - lat) * 62, W = Math.ceil(X(2.2)), H = Math.ceil(Y(49.9));
  const coast = ((WATERS && WATERS.waters) || []).filter(w => /England|Wales|Scotland/.test(w[2]) && isNum(w[3]) && isNum(w[4])).map(w => `<circle cx="${X(w[4]).toFixed(1)}" cy="${Y(w[3]).toFixed(1)}" r="1.5"/>`).join('');
  const dots = DATA.spots.filter(s => isNum(s.lat) && s.lon > -8.4).map(s => { const l = dayLevel(s, day), o = P.official(s), adv = o && o.restricts; return `<a href="${link({ id: s.id, day })}" tabindex="-1" data-area="${esc(s.area || '')}"><circle class="hit" cx="${X(s.lon).toFixed(1)}" cy="${Y(s.lat).toFixed(1)}" r="9"/><circle class="dot ${adv ? 'adv' : P.cls(l)}" cx="${X(s.lon).toFixed(1)}" cy="${Y(s.lat).toFixed(1)}" r="4.2"/><title>${esc(s.name)}: ${esc(adv ? 'Official advice' : nxWords(l))}</title></a>`; }).join('');
  return `<svg class="w-dots" viewBox="0 0 ${W} ${H}" aria-hidden="true" focusable="false"><g class="coast">${coast}</g>${dots}</svg>`;
}
const waterline = {
  home(day, q) {
    const mine = mineOf(), own = mine.length > 0, rest = covers(day, 9).filter(s => !mine.includes(s)), list = [...mine.slice(0, 5), ...rest].slice(0, 5);
    const lane = (s, i) => { const kept = mine.includes(s), o = P.official(s);
      return `<li class="w-lane"><a href="${link({ id: s.id, day })}">${pic(s.id, 'w-ph', i < 2)}<span class="w-under"><span class="w-nm"><b>${esc(s.name)}</b><span>${esc(kept ? 'Saved' : s.area || '')}</span></span>${wordNow(s, day)}${o ? `<span class="w-off">${o.restricts ? 'Official advice' : 'Official notice'}: ${esc(o.brief)}</span>` : ''}${marks(s)}</span></a></li>`; };
    return `<section class="w-hero"><div class="w-words"><h1 id="title" tabindex="-1">Where do you swim?</h1><div class="w-ledes">${ledes()}</div></div>
      ${search()}
      ${q ? '' : `<ul class="w-lanes" aria-label="${own ? 'Your places' : 'Low risk ' + esc(dayWord(day))}">${list.map(lane).join('')}</ul>${wave('w-top')}`}</section>`; },
  body(day) {
    const mine = mineOf(), shown = covers(day, 9).map(s => s.id), as = P.areas(DATA.spots, day), t = P.tally(DATA.spots, day), n = {};
    for (const s of DATA.spots) { const l = dayLevel(s, day), o = P.official(s), k = o && o.restricts ? 'advice' : RANK[l] ? l : 'other'; n[k] = (n[k] || 0) + 1; }
    const own = mine.length ? yours(mine, day, shown) : '', cut = own.indexOf('</section>') + 10;
    return `<div class="w-deep"><div class="w-in">${nxQuick(day)}${own ? own.slice(0, cut) : NOTE}${here ? nxNearby(day) : ''}
      <section class="w-areas" aria-labelledby="areas-h"><div class="w-atext"><h2 id="areas-h">${t.low} of ${t.n} waters at low risk ${esc(dayWord(day))}</h2>
        <ul>${as.map(a => `<li><a href="${link({ area: a.name, day })}" data-area="${esc(a.name)}"><b>${esc(a.name)}</b><span>${a.low} of ${a.n} low</span></a></li>`).join('')}</ul><p class="w-key">${[['low', 'Low'], ['moderate', 'Moderate'], ['high', 'High'], ['very high', 'Very high'], ['advice', 'Official advice'], ['other', 'No daily level']].filter(([k]) => n[k]).map(([k, w]) => `<span><i class="dot ${k === 'other' ? 'lv-clear' : k === 'advice' ? 'adv' : P.cls(k)}"></i>${w} <b>${n[k]}</b></span>`).join('')}<span><i class="coast"></i>Official bathing water, no SwimSignal forecast</span></p></div>
        <div class="w-map">${`<div id="w-dots">${dotMap(day)}</div>`}</div></section></div></div>
      ${wave('w-foot')}<div class="w-bank">${own ? own.slice(cut) : ''}${tail(day, shown, true)}</div>`; },
  place(s, day, x) {
    const f = photoFig(s, x.hero), g = groups(s, day, x.group, x.log), d = days5(s, day), inWater = c => /Water|level|cloudiness/i.test(c.k), top = d ? Math.max(20, ...d.m.cols.map(c => c.rain.v || 0)) : 20;
    const at = d ? Math.max(0, d.m.cols.findIndex(c => c.date === day)) : 0;
    const col = c => `<a class="w-col" ${dayHref(s, c, day)}><span class="w-air"><span class="w-tmp">${esc(c.air.said)}</span>${c.air.wind !== null ? `<small>${esc(c.air.wind)} km/h</small>` : ''}</span>
        <span class="w-rain${c.rain.v === null ? ' no' : ''}"><small>${esc(c.rain.said)}</small><i style="height:${c.rain.v === null ? 0 : Math.max(2, c.rain.v / top * 34)}px"></i></span>
        <span class="w-date">${esc(c.name)} <b>${esc(c.dom)}</b></span>
        <span class="w-depth tx-lv ${c.cls || 'none'} r${RANK[c.level] || 0}"><i><b>${esc(c.short || (d.m.daily ? 'No forecast' : 'No daily level'))}</b></i></span>
        <span class="w-wt${c.water.v === null ? ' no' : ''}">${c.water.v === null ? 'no figure' : esc(c.water.said)}</span>${d.m.hasRiver ? `<span class="w-rv${c.river && c.river.kind !== 'none' ? '' : ' no'}">${esc(c.river ? capFirst(c.river.said) : 'no figure')}</span>` : ''}</a>`;
    return `<div class="w-stage${x.o ? ' has-off' : ''}">${head(s)}<div class="w-bar">${x.tools}${x.actions}</div>${officialHtml(x.o)}
        <figure class="w-fig">${f.img}<figcaption>${f.cap}</figcaption></figure>
        <div class="w-sum">${stale()}${x.missed}${answer(s, day)}${x.share}</div>
        <div class="w-water" aria-hidden="true">${wave()}<i></i></div><div class="w-tint" aria-hidden="true">${wave()}<i></i></div>
        ${d ? `<section class="fivedays w-days tx-days${d.m.hasRiver ? ' has-river' : ''}" id="fivedays" aria-labelledby="fivedays-h" style="--n:${d.m.cols.length};--at:${at};--was:${lastDay}"><h2 id="fivedays-h" class="sr">The next five days</h2>
          <div class="w-rows" aria-hidden="true"><span>Air, wind</span><span>Rain, 2 days to midday</span><span></span><span>Sewage pollution risk</span><span>Water, estimate</span>${d.m.hasRiver ? '<span>River level</span>' : ''}</div>
          <div class="w-cols">${float}${d.m.cols.map(col).join('')}</div></section>` : ''}</div>
      <div class="w-deep"><div class="w-in">${d ? `<div class="tx-dayread">${d.adv}${d.reads}${x.alerts}<details class="tx-fold"><summary>What each row is, and how current</summary>${d.foot}${d.fresh}</details></div>` : x.alerts}
        <section class="w-inwater" aria-labelledby="inw-h"><h2 id="inw-h">In the water</h2><div class="w-two"><div>${conditions(s, day, inWater)}${condTail(s, day)}</div><div class="pn-col">${chart(s, day) || ''}</div></div></section>
        <div class="w-why">${g.why}</div></div></div>
      ${wave('w-foot')}
      <div class="w-bank"><section class="w-above" aria-labelledby="abv-h"><h2 id="abv-h">Above the water</h2>${conditions(s, day, c => !inWater(c))}<div class="w-three pn-col">${rainDaysTile(s)}${since(s, day)}</div></section>
        <section class="w-onbank"><div class="w-gr">${g.around}<div>${g.history}${g.swimmers}</div></div></section></div>`; },
};

const D = [null, journal, lakehouse, waterline][T.n];
T.home = () => { const day = homeDay(), q = (route.q || '').trim();
  return shell(`home nx-main nx-home tx-home${q ? ' has-q' : ''}`, `${D.home(day, q)}${stale()}<div id="results" class="tx-body">${nxResults(day)}</div>${foot()}`); };
T.homeBody = day => D.body(day);
T.place = (s, day, x) => shell(`place pn-place tx-place${x.hero ? ' has-photo' : ' has-illus'}`, `${D.place(s, day, x)}${foot()}`);
T.mount = (fresh, s) => {
  switcher();
  // The waterline's float swims to the day picked (a transition in the stylesheet, none under reduced motion).
  const days = document.querySelector('.w-days'); if (days) { const at = days.style.getPropertyValue('--at'); if (!fresh && String(lastDay) !== at) { days.style.setProperty('--at', lastDay); void days.offsetWidth; requestAnimationFrame(() => days.style.setProperty('--at', at)); } lastDay = Number(at); }
  if (T.n === 3 && !s && !WATERS) wantWaters(() => { const el = document.getElementById('w-dots'); if (el) el.innerHTML = dotMap(homeDay()); });
};
// The index of areas shows the area pointed at or focused: its photo (1), its places on the dot map (3).
const showArea = e => { const a = e.target.closest && e.target.closest('[data-shot], .w-atext [data-area]');
  if (T.n === 1 && a) document.querySelectorAll('.j-sh').forEach((x, i) => x.classList.toggle('on', i === Number(a.dataset.shot)));
  if (T.n === 3) { const m = document.querySelector('.w-dots'); if (m && !(e.target.closest && e.target.closest('.w-dots'))) { m.classList.toggle('some', !!a); m.querySelectorAll('a').forEach(x => x.classList.toggle('in', !!a && x.dataset.area === a.dataset.area)); } } };
document.addEventListener('pointerover', showArea); document.addEventListener('focusin', showArea);
// The photos over or under the search go when something is typed: keep the field in view as they do.
document.addEventListener('input', e => { if (e.target.id !== 'q') return; requestAnimationFrame(() => { const y = e.target.getBoundingClientRect().top - barPx(); if (y < 4) window.scrollTo(0, Math.max(0, window.scrollY + y - 16)); }); });
window.TREATMENT = T;
})();
