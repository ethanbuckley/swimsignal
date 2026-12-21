// The hours ahead at one place, for a swimmer (docs/SWIM-WEATHER-2026-12.md). Isolated: it reads one place's record and
// draws in the element it is given. Forecasts, readings and estimates are named as what they are. No score, no verdict.
// Three kinds of figure are kept apart: the hour picked, the whole of that day, and the latest reports, which are not a
// forecast at all. A figure nobody has is said as not known.
//   SwimHours.mount(element, record, place, { hour, onHour, nameOf }) -> { setHour, hour, destroy }
//   nameOf(name) writes an overflow's name as the site does (levels.js, overflowNames).
const SwimHours = (() => {
  const FROM = ['north', 'north east', 'east', 'south east', 'south', 'south west', 'west', 'north west'];
  const nil = v => v === null || v === undefined || Number.isNaN(v);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const mph = kmh => Math.round(kmh / 1.609344);
  const fromSaid = deg => FROM[Math.round((((deg % 360) + 360) % 360) / 45) % 8];
  const LONDON = o => new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hourCycle: 'h23', ...o });
  const HHMM = LONDON({ hour: '2-digit', minute: '2-digit' }), DAY = LONDON({ weekday: 'short', day: 'numeric' }), LONG = LONDON({ weekday: 'long', day: 'numeric', month: 'long' }), ISO = LONDON({ year: 'numeric', month: '2-digit', day: '2-digit' });
  const isoDay = ms => { const p = Object.fromEntries(ISO.formatToParts(ms).map(x => [x.type, x.value])); return `${p.year}-${p.month}-${p.day}`; };
  const HOUR = 36e5, STAMP = LONDON({ weekday: 'short', day: 'numeric', month: 'short' });
  const whenSaid = iso => `${HHMM.format(Date.parse(iso))} ${STAMP.format(Date.parse(iso)).replace(',', '')}`;

  // Each hour of the forecast with its local day, in order.
  function hours(doc) { const t0 = Date.parse(doc.start); return Array.from({ length: doc.hours }, (_, i) => ({ i, t: t0 + i * HOUR, day: isoDay(t0 + i * HOUR), clock: HHMM.format(t0 + i * HOUR) })); }
  function days(doc) { const out = []; for (const h of hours(doc)) { const d = out.at(-1); if (d && d.day === h.day) d.hours.push(h); else out.push({ day: h.day, label: DAY.format(h.t), long: LONG.format(h.t), hours: [h] }); } return out; }
  // Is the hour that starts at this clock time light, dark or partly light? From sunrise and sunset, "HH:MM" local.
  function light(clock, sun) {
    if (!sun) return null;
    const m = s => +s.slice(0, 2) * 60 + +s.slice(3), a = m(clock), up = m(sun.sunrise), down = m(sun.sunset);
    return a + 60 <= up || a >= down ? 'dark' : a >= up && a + 60 <= down ? 'light' : 'part';
  }
  // Three runs of one model are too few for a percentage, so they are counted.
  const RUNS = { 0: 'none of 3', 33: '1 of 3', 67: '2 of 3', 100: 'all 3' };
  const runsSaid = c => (nil(c) || !(c in RUNS) ? null : RUNS[c]);
  const rainSaid = mm => (nil(mm) ? 'Not known' : mm < 0.05 ? 'None' : `${mm.toFixed(1)} mm`);
  function tideSaid(place, t) {
    if (!place.tide) return null;
    const next = place.tide.times.map(([iso, k]) => [Date.parse(iso), k]).find(([x]) => x >= t);
    return next ? `${next[1] === 'high' ? 'High' : 'Low'} water about ${HHMM.format(next[0])}` : null;
  }
  function waveAt(place, t) {
    const w = place.waves; if (!w) return null;
    const i = Math.round((t - Date.parse(w.start)) / (w.step_h * HOUR)), h = w.height[i];
    return nil(h) ? null : { height: h, period: w.period[i], from: w.from[i], at: Date.parse(w.start) + i * w.step_h * HOUR };
  }
  // What a gauge measured, in plain numbers, with no verdict.
  function levelSaid(l) {
    if (!l) return null;
    const a = l.mm[0], b = l.mm.at(-1), cm = Math.round((b - a) / 10);
    return { now: `${(b / 1000).toFixed(2)} m`, change: nil(a) || nil(b) ? 'Change not known' : cm === 0 ? 'The same as 48 hours before' : `${cm > 0 ? 'Up' : 'Down'} ${Math.abs(cm)} cm in 48 hours`,
      range: nil(l.low_mm) || nil(l.high_mm) || nil(b) ? '' : b > l.high_mm ? 'Above its usual range' : b < l.low_mm ? 'Below its usual range' : 'Within its usual range' };
  }
  // The water on the day picked. A figure for one day is never carried to another.
  function waterSaid(p, date) {
    const w = p.water, today = w && w.date === date; if (!w) return { v: 'Not known', tag: '', note: 'No sensor or estimate here' };
    if (w.kind === 'model') { const d = w.days.find(x => x[0] === date); return !d ? { v: 'Not known', tag: 'Forecast', note: 'The sea model does not reach this day' } : { v: `About ${d[1]}°`, tag: 'Forecast', note: `Sea model’s average for the day, ${w.km < 1.5 ? 'about 1 km' : `${Math.round(w.km)} km`} off the beach` }; }
    if (w.kind === 'measured') return { v: `${w.temp_c}°`, tag: 'Measured', note: `Read ${whenSaid(w.observed_at)}. Not a forecast` };
    if (today) return { v: `About ${w.temp_c}°`, tag: 'Estimate', note: `Worked out from air temperature, typically within ${w.within_c}°` };
    const d = w.ahead && w.ahead.days.find(x => x[0] === date);
    return d ? { v: `About ${d[1]}°`, tag: 'Estimate', note: `Worked out from the forecast air temperature, give or take ${w.ahead.within_c}°` } : { v: 'Not known', tag: 'Estimate', note: `The latest estimate, for ${STAMP.format(Date.parse(w.date)).replace(',', '')}, is about ${w.temp_c}°` };
  }
  // The site's own spill forecast. It is one figure for a whole day, so it is never given an hour.
  function spillSaid(p, date, nameOf = x => x) {
    if (!p.spill_days) return { v: 'None made here', tag: '', note: p.kind === 'beach' ? 'SwimSignal has no daily spill forecast for beaches' : 'No daily spill forecast for this place' };
    const d = p.spill_days.find(x => x.date === date); if (!d) return { v: 'Not made yet', tag: 'Forecast', note: 'The spill forecast covers five days' };
    const t = d.likeliest, pc = t && Math.round(t.p * 100);
    return { v: `${d.label[0].toUpperCase()}${d.label.slice(1)} risk`, tag: 'Forecast', note: `${t ? `Most likely to spill: ${esc(nameOf(t.name))}, ${pc < 1 ? 'under 1' : pc > 99 ? 'over 99' : pc}% chance. ` : ''}The level also counts how much would reach here` };
  }
  // What the companies' monitors reported. A monitor with no reading is not known, never quiet.
  function reportsSaid(p, nameOf = x => x) {
    const r = p.spills; if (!r) return { v: 'Not known', note: 'No spill reports are read for this place' };
    if (!r.overflows) return { v: 'No monitors', note: 'No monitored overflow found upstream' };
    if (!r.reading) return { v: 'Not known', note: `None of the ${r.overflows} monitors ${r.where} had a current reading` };
    const on = r.list.filter(x => !x.end), off = r.list.filter(x => x.end), all = r.reading === r.overflows, x = on[0] || off[0];
    const seen = `${all ? (r.overflows === 1 ? 'The one monitor' : `${r.overflows === 2 ? "Both" : `All ${r.overflows}`} monitors`) : `${r.reading} of ${r.overflows} monitors`} ${r.where} had a reading${all ? '' : `; ${r.overflows - r.reading} not known`}. `;
    return { v: on.length ? `${on.length} discharging` : all ? 'None discharging' : 'None known to be discharging',
      note: `${seen}${on.length ? `${esc(nameOf(x.name))}${x.start ? `, since ${whenSaid(x.start)}` : ''}` : x ? `${off.length > 1 ? `${off.length} stopped in the ${r.window_h} hours before. Last: ` : ''}${esc(nameOf(x.name))}, stopped ${whenSaid(x.end)}` : `No spill reported in the ${r.window_h} hours before`}` };
  }
  const linked = (href, t) => (/^https:\/\//.test(href || '') ? `<a href="${esc(href)}">${t}</a>` : t);
  function floodSaid(p) {
    const f = (p.warnings || {}).flood; if (!f) return { v: 'Not known', note: 'Flood alerts are not read for this place' };
    return f.length ? { v: esc(f[0].severity), note: `${linked(f[0].url, esc(f[0].area))}, since ${whenSaid(f[0].raised)}${f.length > 1 ? `. ${f.length - 1} more` : ''}` } : { v: 'None matched', note: 'No Environment Agency flood alert matched to this place' };
  }
  // Official bathing advice: a notice, or that nobody has read it. Never that there is none.
  function adviceSaid(p) {
    const b = (p.warnings || {}).bathing; if (!b) return null;
    return b.state === 'notice' ? { v: 'Notice in place', note: `${linked(b.link, esc(b.line))}. Last checked ${STAMP.format(Date.parse(b.checked)).replace(',', '')}` } : { v: 'Not read', note: `SwimSignal cannot read today’s advice. ${linked(b.link, 'See the official page')}` };
  }

  // ------------------------------------------------------------------ drawing
  const PX = 26, NS = 'http://www.w3.org/2000/svg';
  const nice = (max, steps) => steps.find(s => s >= max) || Math.ceil(max / 10) * 10;
  const line = pts => { let d = '', pen = false; for (const [x, y] of pts) { if (y === null) { pen = false; continue; } d += `${pen ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`; pen = true; } return d; };
  const sunOf = (place, day) => (place.light || []).find(x => x.date === day);

  // Every hour in one long strip, and its scales apart so that they stay put while it moves.
  function chart(doc, place) {
    const hs = hours(doc), n = hs.length, w = n * PX, H = place.hourly, X = i => i * PX, mid = i => X(i) + PX / 2, at = k => hs.map((_, i) => (nil(H[k][i]) ? null : H[k][i])), top = a => Math.max(0, ...a.map(v => v ?? 0)), coarse = doc.coarse_from ?? n;
    let y = 10; const out = [], side = [];
    const lane = (name, unit, h) => { const l = { top: y, bot: y + h, h }; side.push(`<text class="sw-lane" x="0" y="${y + 11}">${name}</text><text class="sw-unit" x="0" y="${y + 26}">${unit}</text>`); y += h + 20; return l; };
    const rule = (l, v, yy) => { out.push(`<line class="sw-grid" x1="0" x2="${w}" y1="${yy}" y2="${yy}"/>`); side.push(`<text class="sw-tick" x="66" y="${yy + 4}" text-anchor="end">${v}</text>`); };
    const gaps = (l, a) => a.forEach((v, i) => { if (v === null) out.push(`<text class="sw-gap" x="${mid(i)}" y="${l.bot - 5}" text-anchor="middle">?</text>`); });
    // Rain. After the join the model gives one figure for three hours, so those bars touch.
    const rain = at('rain'), rm = nice(top(rain), [1, 2, 4, 8, 16]), rl = lane('Rain', 'mm', 48); rule(rl, 0, rl.bot); rule(rl, rm, rl.top);
    rain.forEach((v, i) => { if (v === null || v < 0.05) return; const h = Math.max(2, v / rm * rl.h), b = i >= coarse ? PX : 18; out.push(`<rect class="sw-rain${i >= coarse ? ' is-coarse' : ''}" x="${mid(i) - b / 2}" y="${rl.bot - h}" width="${b}" height="${h}"/>`); }); gaps(rl, rain);
    // Wind and gusts on one scale. The arrows point the way the wind blows.
    const wind = at('wind').map(v => (v === null ? null : v / 1.609344)), gust = at('gust').map(v => (v === null ? null : v / 1.609344)), from = at('from'), wm = nice(Math.max(top(wind), top(gust)), [20, 30, 40, 60, 80, 100]), wl = lane('Wind', 'mph', 88), Y = v => (v === null ? null : wl.bot - v / wm * wl.h), pts = a => a.map((v, i) => [mid(i), Y(v)]);
    [0, wm / 2, wm].forEach(v => rule(wl, v, Y(v))); gaps(wl, wind);
    if (![...wind, ...gust].includes(null)) out.push(`<path class="sw-band" d="${line(pts(gust))}${line(pts(wind).reverse()).replace('M', 'L')}Z"/>`);
    out.push(`<path class="sw-gust" d="${line(pts(gust))}"/><path class="sw-wind" d="${line(pts(wind))}"/>`);
    from.forEach((d, i) => { if (d !== null) out.push(`<g class="sw-arrow" transform="translate(${mid(i)} ${y - 4}) rotate(${d})"><path d="M0 -7V6M-4 1.5L0 7L4 1.5"/></g>`); }); y += 22;
    // Air
    const air = at('air'), av = air.filter(v => v !== null), al = lane('Air', '°C', 46);
    if (av.length) { const lo = Math.floor(Math.min(...av) - 1), hi = Math.ceil(Math.max(...av) + 1), YA = v => (v === null ? null : al.bot - (v - lo) / (hi - lo) * al.h); rule(al, lo, al.bot); rule(al, hi, al.top); out.push(`<path class="sw-air" d="${line(air.map((v, i) => [mid(i), YA(v)]))}"/>`); } gaps(al, air);
    // Cloud, as a strip of tones
    const cloud = at('cloud'), cl = lane('Cloud', '', 14); cloud.forEach((v, i) => { if (v !== null) out.push(`<rect class="sw-cloud" x="${X(i) + 1}" y="${cl.top}" width="${PX - 2}" height="${cl.h}" rx="3" style="opacity:${(0.1 + v / 100 * 0.8).toFixed(2)}"/>`); }); gaps(cl, cloud);
    if (place.waves) {
      const ws = hs.map(h => { const v = waveAt(place, h.t); return v ? v.height : null; }), m = nice(top(ws), [1, 2, 3, 4, 6, 8, 12]), l = lane('Waves', 'm', 46);
      rule(l, 0, l.bot); rule(l, m, l.top); out.push(`<path class="sw-wave" d="${line(ws.map((v, i) => [mid(i), v === null ? null : l.bot - v / m * l.h]))}"/>`); gaps(l, ws);
    }
    if (place.tide) {
      const l = lane('Tide', 'times', 26), a = hs[0].t, b = hs.at(-1).t + HOUR;
      place.tide.times.forEach(([iso, k]) => { const t = Date.parse(iso); if (t < a || t >= b) return; const x = (t - a) / HOUR * PX, up = k === 'high'; out.push(`<path class="sw-tide" d="M${x} ${up ? l.top : l.top + 9}l5 ${up ? 9 : -9}h-10z"/><text class="sw-tick" x="${Math.min(Math.max(x, 32), w - 32)}" y="${l.bot - 1}" text-anchor="middle">${up ? 'High' : 'Low'} ${HHMM.format(t)}</text>`); });
    }
    const foot = y - 6;
    hs.forEach((h, i) => { if (+h.clock.slice(0, 2) % 3 === 0) out.push(`<text class="sw-tick" x="${mid(i)}" y="${foot + 14}" text-anchor="middle">${h.clock}</text>`); if (h.clock === '00:00' && i) out.push(`<line class="sw-midnight" x1="${X(i)}" x2="${X(i)}" y1="0" y2="${foot}"/>`); });
    const dark = hs.map((h, i) => { const sun = sunOf(place, h.day), v = light(h.clock, sun); if (!sun || v === 'light') return ''; const m = c => +c.slice(0, 2) + +c.slice(3) / 60, c = m(h.clock), up = m(sun.sunrise), dn = m(sun.sunset), [a, b] = v === 'dark' ? [0, 1] : c < up ? [0, up - c] : [dn - c, 1]; return `<rect class="sw-dark" x="${X(i) + a * PX}" y="0" width="${(b - a) * PX}" height="${foot}"/>`; }).join('');
    const box = (vw, inner, more) => `<svg viewBox="0 0 ${vw} ${foot + 20}" width="${vw}" height="${foot + 20}" xmlns="${NS}" aria-hidden="true"${more}>${inner}</svg>`;
    return { side: box(72, side.join(''), ''), svg: box(w, `${dark}${out.join('')}<rect class="sw-at" y="0" height="${foot}" width="${PX}" x="0"/>`, ''), width: w };
  }

  function spark(l) {
    const v = l.mm.filter(x => !nil(x)), lo = Math.min(...v), hi = Math.max(...v), r = Math.max(hi - lo, 40), pts = l.mm.map((x, i) => [i / (l.mm.length - 1) * 236 + 2, nil(x) ? null : 46 - (x - lo) / r * 40]);
    return `<svg viewBox="0 0 240 50" class="sw-spark" aria-hidden="true"><path d="${line(pts)}"/><circle cx="238" cy="${pts.at(-1)[1] ?? 46}" r="4"/></svg>`;
  }

  const card = (k, v, tag, note) => `<div class="sw-card"><p class="sw-k">${k}${tag ? `<span class="sw-tag" data-t="${tag}">${tag}</span>` : ''}</p><p class="sw-v">${v}</p>${note ? `<p class="sw-note">${note}</p>` : ''}</div>`;
  // The figures at one hour.
  function atHour(doc, place, h) {
    const H = place.hourly, i = h.i, coarse = i >= (doc.coarse_from ?? Infinity), c = [], runs = runsSaid(H.chance[i]), uv = (place.uv_days || []).find(x => x[0] === h.day);
    c.push(card('Wind', nil(H.wind[i]) ? 'Not known' : `${mph(H.wind[i])} mph`, 'Forecast', nil(H.from[i]) ? '' : `From the ${fromSaid(H.from[i])}${nil(H.gust[i]) ? '' : `, gusts to ${mph(H.gust[i])}`}`));
    c.push(card('Rain', nil(H.rain[i]) ? 'Not known' : H.rain[i] < 0.05 ? 'None' : `${H.rain[i].toFixed(1)} mm`, 'Forecast', `${coarse ? 'An hour, averaged over three hours' : 'In the hour'}. ${runs ? `${runs[0].toUpperCase()}${runs.slice(1)} other forecast runs have rain` : 'No other forecast runs reach this hour'}`));
    c.push(card('Air', nil(H.air[i]) ? 'Not known' : `${Math.round(H.air[i])}°`, 'Forecast', nil(H.cloud[i]) ? '' : `Cloud ${H.cloud[i]}%`));
    c.push(card('UV index', nil(H.uv[i]) ? (uv ? `Up to ${uv[1]}` : 'Not known') : `${Math.round(H.uv[i])}`, 'Forecast', nil(H.uv[i]) ? (uv ? 'The day’s highest. Not known by the hour' : 'The later forecast has no UV') : 'At this hour'));
    if (place.waves) { const v = waveAt(place, h.t); c.push(card('Waves', v ? `${v.height.toFixed(1)} m` : 'Not known', 'Forecast', v ? `Every ${Math.round(v.period)} s from the ${fromSaid(v.from)}, in open water ${Math.round(place.waves.km)} km away` : '')); }
    if (place.tide) { const t = tideSaid(place, h.t); c.push(card('Tide', t || 'Not known', 'Estimate', t ? `At ${esc(place.tide.gauge)}, ${Math.round(place.tide.km)} km away. 9 times in 10 within ${place.tide.within_min} minutes` : 'Tide times stop before this hour')); }
    return c.join('');
  }
  // The figures for the whole of its day.
  function allDay(place, h, nameOf) {
    const w = waterSaid(place, h.day), s = spillSaid(place, h.day, nameOf), sun = sunOf(place, h.day);
    return card('Sewage spills', s.v, s.tag, s.note) + card('Water', w.v, w.tag, w.note) + (sun ? card('Daylight', `${sun.sunrise} to ${sun.sunset}`, 'Worked out', { dark: `Dark at ${h.clock}`, light: `Light at ${h.clock}`, part: `The sun rises or sets in the hour from ${h.clock}` }[light(h.clock, sun)]) : '');
  }
  // What was last reported or read. The same whatever hour is picked.
  function latest(place, nameOf) {
    const r = reportsSaid(place, nameOf), f = floodSaid(place), a = adviceSaid(place), lv = levelSaid(place.level), l = place.level;
    return card('Reported spills', r.v, 'Reported', r.note) + card('Flood alerts', f.v, 'Official', f.note) + (a ? card('Bathing advice', a.v, 'Official', a.note) : '')
      + (lv ? card(place.kind === 'river' ? 'River level' : 'Lake level', lv.now, 'Measured', `${lv.change}. ${lv.range ? `${lv.range}. ` : ''}${esc(l.station)} gauge${nil(l.km) ? '' : `, ${l.km} km away`}, read ${whenSaid(l.end)}${spark(l)}`) : '');
  }

  function table(doc, place, ds) {
    const H = place.hourly, c = (v, f = x => x) => (nil(v) ? 'not known' : f(v)), cols = ['Hour', 'Rain, mm', 'Runs with rain', 'Wind, mph', 'Gust, mph', 'From', 'Air, °C', 'Cloud, %', 'UV index', ...(place.waves ? ['Waves, m'] : [])];
    const row = h => { const i = h.i, w = place.waves && waveAt(place, h.t); return `<tr><th scope="row">${h.clock}</th>${[c(H.rain[i]), runsSaid(H.chance[i]) || 'not known', c(H.wind[i], mph), c(H.gust[i], mph), c(H.from[i], fromSaid), c(H.air[i]), c(H.cloud[i]), c(H.uv[i], Math.round), ...(place.waves ? [w ? w.height.toFixed(1) : 'not known'] : [])].map(v => `<td>${v}</td>`).join('')}</tr>`; };
    return `<details class="sw-table"><summary>Every hour as a table</summary><div class="sw-scroll" tabindex="0" role="region" aria-label="Hourly forecast table"><table><thead><tr>${cols.map(t => `<th scope="col">${t}</th>`).join('')}</tr></thead>${ds.map(d => `<tbody><tr><th scope="rowgroup" colspan="${cols.length}">${d.long}</th></tr>${d.hours.map(row).join('')}</tbody>`).join('')}</table></div></details>`;
  }

  // opt.within: the element sits under a heading of the page, so its own heading is one level down.
  function mount(el, doc, place, opt = {}) {
    const H1 = opt.within ? 'h3' : 'h2', H2 = opt.within ? 'h4' : 'h3';
    const all = hours(doc), ds = days(doc), nameOf = opt.nameOf || (x => x), n = all.length, st = { i: Math.min(Math.max(opt.hour ?? 0, 0), n - 1) }, c = chart(doc, place), dayOf = i => ds.find(d => d.hours[0].i <= i && d.hours.at(-1).i >= i), coarse = doc.coarse_from ?? n, note = ((place.warnings || {}).bathing || {}).state === 'notice' ? adviceSaid(place) : null;
    el.classList.add('sw', 'sw-hours');
    el.innerHTML = `${note ? `<p class="sw-notice"><b>Official notice.</b> ${note.note}.</p>` : ''}
      <div class="sw-head"><${H1}>Pick a day and an hour</${H1}><div class="sw-days" role="group" aria-label="Day">${ds.map(d => `<button type="button" data-day="${d.day}">${esc(d.label)}</button>`).join('')}</div></div>
      <div class="sw-pick"><button type="button" data-step="-1" aria-label="An hour earlier">‹</button><p class="sw-when" aria-live="polite"></p><button type="button" data-step="1" aria-label="An hour later">›</button></div>
      <div class="sw-cards" data-g="hour"></div>
      <${H2} class="sw-g" data-h="day"></${H2}><div class="sw-cards" data-g="day"></div>
      <div class="sw-plot"><div class="sw-side"><div class="sw-dayhead"></div>${c.side}</div><div class="sw-strip" tabindex="0" role="group" aria-label="Six days of hourly forecast. It scrolls sideways."><div class="sw-long" style="width:${c.width}px">
        <div class="sw-bands">${ds.map(d => { const s = spillSaid(place, d.day); return `<div class="sw-dayhead" style="width:${d.hours.length * PX}px"><p><b>${d.hours.length > 5 ? d.long : ''}</b>${d.hours.length > 9 ? `<span>Sewage spills, whole day: ${s.v.toLowerCase()}</span>` : ''}</p></div>`; }).join('')}</div>${c.svg}
        ${coarse < n ? `<div class="sw-bands sw-source"><div style="width:${coarse * PX}px"><p>Met Office 2 km forecast</p></div><div style="width:${(n - coarse) * PX}px"><p>Met Office 10 km forecast: less certain by the hour</p></div></div>` : ''}</div></div></div>
      <input type="range" min="0" max="${n - 1}" step="1" aria-label="Hour">
      <p class="sw-key"><span class="k-wind"></span>Wind <span class="k-gust"></span>Gusts <span class="k-dark"></span>Dark. Arrows point the way the wind blows.</p>
      <${H2} class="sw-g">Latest reports <span>${place.spills ? `Read ${whenSaid(place.spills.read)}. ` : ''}Not a forecast for the hour picked</span></${H2}><div class="sw-cards" data-g="latest">${latest(place, nameOf)}</div>
      ${table(doc, place, ds)}`;
    const q = s => el.querySelector(s), range = q('input'), strip = q('.sw-strip'), svg = q('.sw-long svg');
    // Move the strip only when the picked hour is out of sight or near its edge.
    function follow(jump) { const x = st.i * PX, a = strip.scrollLeft, w = strip.clientWidth; if (jump || x < a + PX || x > a + w - 2 * PX) strip.scrollLeft = Math.max(0, x - w * 0.35); }
    function draw(jump) {
      const h = all[st.i], d = dayOf(st.i);
      range.value = st.i; range.setAttribute('aria-valuetext', `${d.long}, ${h.clock}`); q('.sw-at').setAttribute('x', st.i * PX); q('.sw-when').innerHTML = `${d.long}<span>, </span><b>${h.clock}</b>`;
      q('[data-g="hour"]').innerHTML = atHour(doc, place, h); q('[data-g="day"]').innerHTML = allDay(place, h, nameOf); q('[data-h="day"]').textContent = `All of ${d.long.split(',')[0].split(' ')[0]}`;
      el.querySelectorAll('[data-day]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.day === d.day))); const tab = q(`[data-day="${d.day}"]`), row = q('.sw-days'); row.scrollLeft = tab.offsetLeft - row.offsetLeft - (row.clientWidth - tab.offsetWidth) / 2; q('[data-step="-1"]').disabled = st.i === 0; q('[data-step="1"]').disabled = st.i === n - 1; follow(jump);
    }
    const set = (i, quiet, jump) => { i = Math.min(Math.max(i, 0), n - 1); if (i === st.i) return; st.i = i; draw(jump); if (!quiet && opt.onHour) opt.onHour(i); };
    // A day button keeps the time of day, so "08:00" stays 08:00.
    el.querySelectorAll('[data-day]').forEach(b => b.addEventListener('click', () => { const d = ds.find(x => x.day === b.dataset.day), k = all[st.i].clock, h = d.hours.find(x => x.clock === k) || (k < d.hours[0].clock ? d.hours[0] : d.hours.at(-1)); set(h.i, false, true); }));
    el.querySelectorAll('[data-step]').forEach(b => b.addEventListener('click', () => set(st.i + +b.dataset.step)));
    range.addEventListener('input', () => set(+range.value));
    svg.addEventListener('click', e => { const r = svg.getBoundingClientRect(); set(Math.floor((e.clientX - r.left) / PX)); });
    draw(true);
    return { setHour: i => set(i, true), get hour() { return st.i; }, destroy() { el.innerHTML = ''; } };
  }
  return { mount, hours, days, light, runsSaid, rainSaid, fromSaid, mph, levelSaid, waterSaid, spillSaid, reportsSaid, floodSaid, adviceSaid, waveAt, tideSaid, atHour, allDay, latest, chart, table };
})();
if (typeof module === 'object' && module.exports) module.exports = SwimHours;
