// The conditions by the hour at a listed place, six days ahead: "Above the water" on a place's page
// (docs/HOURLY-CONDITIONS-2026-12.md). From data/hourly/<id>.json (src/dipcast/hourly.py), read when the page is drawn.
// Weather beside the forecast, not part of the level. The hour picked and the whole of its day are kept apart, and the
// day's level, water, thunder and high UV are the page's own answer for that day (model.js), never worked out here. A
// figure nobody has is said as not known. No score and no verdict. Until the file is read, or where it cannot be or is
// over KEEP_H old, the page keeps its daily figures.
//   SwimHours.mount(root, spot, { day, hour, now, dates, answer, onWind, onPick })   day, hour: the page's, from its address
//   (hour "09", or none); answer(date): model.js's answer; onPick({ day, hour }): an hour picked here, on one of `dates`;
//   onWind({ from, kmh, gust, said } or null): the wind at the hour picked, for the lake map (lakewind.js)
const SwimHours = (() => {
  const mph = k => Math.round(k * 0.621371);   // the wind is stored in km/h and said in mph, as on a beach's page
  const FROM = ['north', 'north east', 'east', 'south east', 'south', 'south west', 'west', 'north west'];
  const KEEP_H = 24, MIN_HOURS = 24;
  const nil = v => v === null || v === undefined || Number.isNaN(v);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
    const fromSaid = deg => FROM[Math.round((((deg % 360) + 360) % 360) / 45) % 8];
  const LONDON = o => new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hourCycle: 'h23', ...o });
  const HHMM = LONDON({ hour: '2-digit', minute: '2-digit' }), DAY = LONDON({ weekday: 'short', day: 'numeric' }), LONG = LONDON({ weekday: 'long', day: 'numeric', month: 'long' }), ISO = LONDON({ year: 'numeric', month: '2-digit', day: '2-digit' });
  const isoDay = ms => { const p = Object.fromEntries(ISO.formatToParts(ms).map(x => [x.type, x.value])); return `${p.year}-${p.month}-${p.day}`; };
  const HOUR = 36e5, STAMP = LONDON({ weekday: 'short', day: 'numeric', month: 'short' });
  const whenSaid = iso => `${HHMM.format(Date.parse(iso))} ${STAMP.format(Date.parse(iso)).replace(',', '')}`;

  // Each hour of the forecast with its local day, in order.
  function hours(doc) { const t0 = Date.parse(doc.start); return Array.from({ length: doc.hours }, (_, i) => ({ i, t: t0 + i * HOUR, day: isoDay(t0 + i * HOUR), clock: HHMM.format(t0 + i * HOUR) })); }
  function days(doc) { const out = []; for (const h of hours(doc)) { const d = out[out.length - 1]; if (d && d.day === h.day) d.hours.push(h); else out.push({ day: h.day, label: DAY.format(h.t), long: LONG.format(h.t), hours: [h] }); } return out; }
  // Is the hour that starts at this clock time light, dark or partly light? From sunrise and sunset, "HH:MM" local.
  function light(clock, sun) {
    if (!sun) return null;
    const m = s => +s.slice(0, 2) * 60 + +s.slice(3), a = m(clock), up = m(sun.sunrise), down = m(sun.sunset);
    return a + 60 <= up || a >= down ? 'dark' : a >= up && a + 60 <= down ? 'light' : 'part';
  }
  // Three runs of one model are too few for a percentage, so they are counted.
  const RUNS = { 0: 'none of 3', 33: '1 of 3', 67: '2 of 3', 100: 'all 3' };
  const runsSaid = c => (nil(c) || !(c in RUNS) ? null : RUNS[c]);
  // ------------------------------------------------------------------ drawing
  const PX = 26, NS = 'http://www.w3.org/2000/svg';
  const nice = (max, steps) => steps.find(s => s >= max) || Math.ceil(max / 10) * 10;
  const line = pts => { let d = '', pen = false; for (const [x, y] of pts) { if (y === null) { pen = false; continue; } d += `${pen ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`; pen = true; } return d; };
  const sunOf = (place, day) => (place.light || []).find(x => x.date === day);

  // Every hour in one long strip, and its scales apart so that they stay put while it moves.
  function chart(doc, place) {
    const hs = hours(doc), n = hs.length, w = n * PX, H = place.hourly, X = i => i * PX, mid = i => X(i) + PX / 2, at = k => hs.map((_, i) => (nil(H[k][i]) ? null : H[k][i])), mphs = k => at(k).map(v => (v === null ? null : mph(v))), top = a => Math.max(0, ...a.map(v => v ?? 0)), coarse = doc.coarse_from ?? n;
    let y = 10; const out = [], side = [];
    const lane = (name, unit, h) => { const l = { top: y, bot: y + h, h }; side.push(`<text class="sw-lane" x="0" y="${y + 11}">${name}</text><text class="sw-unit" x="0" y="${y + 26}">${unit}</text>`); y += h + 20; return l; };
    const rule = (l, v, yy) => { out.push(`<line class="sw-grid" x1="0" x2="${w}" y1="${yy}" y2="${yy}"/>`); side.push(`<text class="sw-tick" x="66" y="${yy + 4}" text-anchor="end">${v}</text>`); };
    const gaps = (l, a) => a.forEach((v, i) => { if (v === null) out.push(`<text class="sw-gap" x="${mid(i)}" y="${l.bot - 5}" text-anchor="middle">?</text>`); });
    // Rain. After the join the model gives one figure for three hours, so those bars touch.
    const rain = at('rain'), rm = nice(top(rain), [1, 2, 4, 8, 16]), rl = lane('Rain', 'mm', 48); rule(rl, 0, rl.bot); rule(rl, rm, rl.top);
    rain.forEach((v, i) => { if (v === null || v < 0.05) return; const h = Math.max(2, v / rm * rl.h), b = i >= coarse ? PX : 18; out.push(`<rect class="sw-rain${i >= coarse ? ' is-coarse' : ''}" x="${mid(i) - b / 2}" y="${rl.bot - h}" width="${b}" height="${h}"/>`); }); gaps(rl, rain);
    // Wind and gusts on one scale. The arrows point the way the wind blows.
    const wind = mphs('wind'), gust = mphs('gust'), from = at('from'), wm = nice(Math.max(top(wind), top(gust)), [10, 20, 30, 40, 50, 60, 80, 100]), wl = lane('Wind', 'mph', 88), Y = v => (v === null ? null : wl.bot - v / wm * wl.h), pts = a => a.map((v, i) => [mid(i), Y(v)]);
    [0, wm / 2, wm].forEach(v => rule(wl, v, Y(v))); gaps(wl, wind);
    if (![...wind, ...gust].includes(null)) out.push(`<path class="sw-band" d="${line(pts(gust))}${line(pts(wind).reverse()).replace('M', 'L')}Z"/>`);
    out.push(`<path class="sw-gust" d="${line(pts(gust))}"/><path class="sw-wind" d="${line(pts(wind))}"/>`);
    from.forEach((d, i) => { if (d !== null) out.push(`<g class="sw-arrow" transform="translate(${mid(i)} ${y - 4}) rotate(${d})"><path d="M0 -7V6M-4 1.5L0 7L4 1.5"/></g>`); }); y += 22;
    // Air
    const air = at('air'), av = air.filter(v => v !== null), al = lane('Air', '°C', 46);
    if (av.length) { const lo = Math.floor(Math.min(...av) - 1), hi = Math.ceil(Math.max(...av) + 1), YA = v => (v === null ? null : al.bot - (v - lo) / (hi - lo) * al.h); rule(al, lo, al.bot); rule(al, hi, al.top); out.push(`<path class="sw-air" d="${line(air.map((v, i) => [mid(i), YA(v)]))}"/>`); } gaps(al, air);
    // Cloud, as a strip of tones
    const cloud = at('cloud'), cl = lane('Cloud', '', 14); cloud.forEach((v, i) => { if (v !== null) out.push(`<rect class="sw-cloud" x="${X(i) + 1}" y="${cl.top}" width="${PX - 2}" height="${cl.h}" rx="3" style="opacity:${(0.1 + v / 100 * 0.8).toFixed(2)}"/>`); }); gaps(cl, cloud);
    const foot = y - 6;
    hs.forEach((h, i) => { if (+h.clock.slice(0, 2) % 3 === 0) out.push(`<text class="sw-tick" x="${i ? mid(i) : 1}" y="${foot + 14}" text-anchor="${i ? 'middle' : 'start'}">${h.clock}</text>`); if (h.clock === '00:00' && i) out.push(`<line class="sw-midnight" x1="${X(i)}" x2="${X(i)}" y1="0" y2="${foot}"/>`); });
    const dark = hs.map((h, i) => { const sun = sunOf(place, h.day), v = light(h.clock, sun); if (!sun || v === 'light') return ''; const m = c => +c.slice(0, 2) + +c.slice(3) / 60, c = m(h.clock), up = m(sun.sunrise), dn = m(sun.sunset), [a, b] = v === 'dark' ? [0, 1] : c < up ? [0, up - c] : [dn - c, 1]; return `<rect class="sw-dark" x="${X(i) + a * PX}" y="0" width="${(b - a) * PX}" height="${foot}"/>`; }).join('');
    const box = (vw, inner, more) => `<svg viewBox="0 0 ${vw} ${foot + 20}" width="${vw}" height="${foot + 20}" xmlns="${NS}" aria-hidden="true"${more}>${inner}</svg>`;
    return { side: box(72, side.join(''), ''), svg: box(w, `${dark}${out.join('')}<rect class="sw-at" y="0" height="${foot}" width="${PX}" x="0"/><rect class="sw-over" y="0" height="${foot}" width="${PX}" x="${-PX}"/>`, ''), width: w };
  }

  const card = (k, v, tag, note) => `<div class="sw-card"><p class="sw-k">${k}${tag ? `<span class="sw-tag" data-t="${tag}">${tag}</span>` : ''}</p><p class="sw-v">${v}</p>${note ? `<p class="sw-note">${note}</p>` : ''}</div>`;
  // The figures at one hour.
  function atHour(doc, place, h, sea) {
    const H = place.hourly, i = h.i, coarse = i >= (doc.coarse_from ?? Infinity), c = [], runs = runsSaid(H.chance[i]);
    c.push(card('Wind', nil(H.wind[i]) ? 'Not known' : `${mph(H.wind[i])} mph`, 'Forecast', nil(H.from[i]) ? '' : `From the ${fromSaid(H.from[i])}${nil(H.gust[i]) ? '' : `, gusts to ${mph(H.gust[i])}`}`));
    c.push(card('Rain', nil(H.rain[i]) ? 'Not known' : H.rain[i] < 0.05 ? 'None' : `${H.rain[i].toFixed(1)} mm`, 'Forecast', `${coarse ? 'An hour, averaged over three hours' : 'In the hour'}${sea ? '' : `. ${runs ? `${runs[0].toUpperCase()}${runs.slice(1)} other forecast runs have rain` : 'No other forecast runs reach this hour'}`}`));
    c.push(card('Air', nil(H.air[i]) ? 'Not known' : `${Math.round(H.air[i])}°`, 'Forecast', nil(H.cloud[i]) ? '' : `Cloud ${H.cloud[i]}%`));
    c.push(card('UV index', nil(H.uv[i]) ? 'Not known' : `${Math.round(H.uv[i])}`, 'Forecast', nil(H.uv[i]) ? 'The later forecast has no UV by the hour' : 'At this hour'));
    return c.join('');
  }
  // One hour in short lines, for the label over the chart: the day and hour, then a line each for rain, wind and air.
  function hourSaid(doc, h) {
    const H = doc.hourly, i = h.i, out = [`${DAY.format(h.t)}, ${h.clock}`];
    if (!nil(H.rain[i])) out.push(H.rain[i] < 0.05 ? 'No rain' : `Rain ${H.rain[i].toFixed(1)} mm`);
    if (!nil(H.wind[i])) out.push(`Wind ${mph(H.wind[i])} mph${nil(H.from[i]) ? '' : ` from the ${fromSaid(H.from[i])}`}${nil(H.gust[i]) ? '' : `, gusts to ${mph(H.gust[i])}`}`);
    if (!nil(H.air[i])) out.push(`Air ${Math.round(H.air[i])}°`);
    return out.join('\n');
  }
  // The whole of its day, in the page's own words for that date.
  const plain = h => esc(String(h || '').replace(/<[^>]*>/g, '').replace(/&nbsp;/g, ' ').trim());
  function allDay(place, h, dates, answer, sea) {
    const a = dates.includes(h.day) ? answer(h.day) : null, of = re => a && a.conditions.find(c => re.test(c.k)), w = of(/^Water$/), sun = sunOf(place, h.day), more = a ? a.conditions.filter(c => /^(Thunder|UV)/.test(c.k)) : [];
    const every = a && a.everyDay;
    const known = sea ? place.hourly.uv.filter((v, i) => !nil(v) && hours(place)[i].day === h.day) : [];
    if (sea) return (sun ? card('Daylight', `${sun.sunrise} to ${sun.sunset}`, '', { dark: `Dark at ${h.clock}`, light: `Light at ${h.clock}`, part: `The sun rises or sets in the hour from ${h.clock}` }[light(h.clock, sun)]) : '') + (known.length ? card('Highest UV', `${Math.round(Math.max(...known))}`, 'Forecast', '') : '');
    return card('Sewage pollution risk', a ? plain(a.head) : 'Not made yet', a && !every ? 'Predicted' : '', !a ? 'The pollution forecast covers five days' : every ? 'The same for every day here' : 'For the whole day, never for one hour')
      + card('Water', w ? plain(w.v) : 'Not known', w ? (/^Measured/.test(w.note || '') ? 'Reading' : 'Estimate') : '', w ? plain(w.note) : 'No water temperature for this day')
      + (sun ? card('Daylight', `${sun.sunrise} to ${sun.sunset}`, '', { dark: `Dark at ${h.clock}`, light: `Light at ${h.clock}`, part: `The sun rises or sets in the hour from ${h.clock}` }[light(h.clock, sun)]) : '')
      + more.map(c => card(/^UV/.test(c.k) ? 'Highest UV' : esc(c.k), plain(c.v), 'Forecast', plain(c.note))).join('');
  }

  function table(doc, place, ds, sea) {
    const H = place.hourly, c = (v, f = x => x) => (nil(v) ? 'not known' : f(v)), cols = ['Hour', 'Rain, mm', ...(sea ? [] : ['Runs with rain']), 'Wind, mph', 'Gust, mph', 'From', 'Air, °C', 'Cloud, %', 'UV index'];
    const row = h => { const i = h.i; return `<tr><th scope="row">${h.clock}</th>${[c(H.rain[i]), ...(sea ? [] : [runsSaid(H.chance[i]) || 'not known']), c(H.wind[i], mph), c(H.gust[i], mph), c(H.from[i], fromSaid), c(H.air[i]), c(H.cloud[i]), c(H.uv[i], Math.round)].map(v => `<td>${v}</td>`).join('')}</tr>`; };
    return `<details class="sw-table"><summary>Every hour as a table</summary><div class="sw-scroll" tabindex="0" role="region" aria-label="Hourly forecast table"><table><thead><tr>${cols.map(t => `<th scope="col">${t}</th>`).join('')}</tr></thead>${ds.map(d => `<tbody><tr><th scope="rowgroup" colspan="${cols.length}">${d.long}</th></tr>${d.hours.map(row).join('')}</tbody>`).join('')}</table></div></details>`;
  }

  // The file from the hour it is now: the build may be some hours old. null where it is too old, or too little is left.
  function fromNow(d, ms) {
    if (!d || d.schema !== 'swimsignal.hourly-weather' || !d.hourly || !(ms - Date.parse(d.made_at) < KEEP_H * HOUR)) return null;
    const k = Math.max(0, Math.floor((ms - Date.parse(d.start)) / HOUR)), n = d.hours - k; if (!(n >= MIN_HOURS)) return null;
    return { ...d, start: new Date(Date.parse(d.start) + k * HOUR).toISOString(), hours: n, coarse_from: Math.max(0, d.coarse_from - k), hourly: Object.fromEntries(Object.entries(d.hourly).map(([q, a]) => [q, a.slice(k)])) };
  }

  // Draws in `el` and keeps the hour picked. opt: { sea (a beach's page: no pollution forecast, no water estimate and no
  // other forecast runs, so none is named), hour, onHour, onSettle, dates, answer }. onSettle: once a pick is made,
  // which for the slider is when it is let go, so that dragging it does not redraw the page.
  function draw(el, doc, opt) {
    const all = hours(doc), ds = days(doc), n = all.length, st = { i: Math.min(Math.max(opt.hour || 0, 0), n - 1) }, c = chart(doc, doc), coarse = Math.min(doc.coarse_from, n);
    const dayOf = i => ds.find(d => d.hours[0].i <= i && d.hours[d.hours.length - 1].i >= i), risk = d => { const a = opt.dates.includes(d) ? opt.answer(d) : null; return a && !a.everyDay ? plain(a.head) : ''; };
    el.classList.add('sw');
    el.innerHTML = `<div class="sw-head"><h3>Pick a day and an hour</h3><div class="sw-days" role="group" aria-label="Day of the hourly forecast">${ds.map(d => `<button type="button" data-hd="${d.day}">${d.day === isoDay(Date.now()) ? 'Today' : esc(d.label)}</button>`).join('')}</div></div>
      <div class="sw-pick"><button type="button" data-step="-1" aria-label="An hour earlier">‹</button><p class="sw-when" aria-live="polite"></p><button type="button" data-step="1" aria-label="An hour later">›</button></div>
      <div class="sw-cards" data-g="hour"></div>
      <h4 class="sw-g" data-h="day"></h4><div class="sw-cards" data-g="day"></div>
      <div class="sw-plot"><div class="sw-side"><div class="sw-dayhead"></div>${c.side}</div><div class="sw-strip" tabindex="0" role="group" aria-label="Hourly forecast, drawn. It scrolls sideways."><div class="sw-long" style="width:${c.width}px">
        <div class="sw-bands">${ds.map(d => { const r = risk(d.day); return `<div class="sw-dayhead" style="width:${d.hours.length * PX}px"><p><b>${d.hours.length > 5 ? d.long : ''}</b>${r && d.hours.length > 9 ? `<span>Whole day: ${r}</span>` : ''}</p></div>`; }).join('')}</div>${c.svg}
        ${coarse < n ? `<div class="sw-bands sw-source">${coarse ? `<div style="width:${coarse * PX}px"><p>Met Office 2 km forecast</p></div>` : ''}<div class="is-later" style="width:${(n - coarse) * PX}px"><p>Met Office 10 km forecast: less certain by the hour</p></div></div>` : ''}</div></div></div>
      <input type="range" min="0" max="${n - 1}" step="1" aria-label="Hour">
      <p class="sw-key"><span class="k-wind"></span>Wind <span class="k-gust"></span>Gusts <span class="k-dark"></span>Dark. Arrows point the way the wind blows.</p>
      ${table(doc, doc, ds, opt.sea)}
      <p class="sw-foot">${opt.sea ? 'Wind is over the open water off the beach, and the rest is at the beach. Not tested at beaches. SwimSignal makes no pollution forecast here.' : 'Weather only: it does not set the pollution level.'} Forecast of ${whenSaid(doc.runs.near)}. Contains Met Office data © Crown copyright, <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>, from <a href="https://open-meteo.com/">Open-Meteo</a>, joined and rounded by SwimSignal.</p>`;
    const q = s => el.querySelector(s), range = q('input'), strip = q('.sw-strip'), svg = q('.sw-long svg');
    // Move the strip only when the picked hour is out of sight or near its edge.
    function follow(jump) { const x = st.i * PX, a = strip.scrollLeft, w = strip.clientWidth; if (jump || x < a + PX || x > a + w - 2 * PX) strip.scrollLeft = Math.max(0, x - w * 0.35); }
    function show(jump) {
      const h = all[st.i], d = dayOf(st.i);
      range.value = st.i; range.setAttribute('aria-valuetext', `${d.long}, ${h.clock}`); q('.sw-at').setAttribute('x', st.i * PX); q('.sw-when').innerHTML = `${d.long}<span>, </span><b>${h.clock}</b>`;
      q('[data-g="hour"]').innerHTML = atHour(doc, doc, h, opt.sea); q('[data-g="day"]').innerHTML = allDay(doc, h, opt.dates, opt.answer, opt.sea); q('[data-h="day"]').textContent = `All of ${d.long.split(',')[0].split(' ')[0]}`;
      el.querySelectorAll('[data-hd]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.hd === d.day)));
      const tab = q(`[data-hd="${d.day}"]`), row = q('.sw-days'); row.scrollLeft = tab.offsetLeft - row.offsetLeft - (row.clientWidth - tab.offsetWidth) / 2;
      q('[data-step="-1"]').disabled = st.i === 0; q('[data-step="1"]').disabled = st.i === n - 1; follow(jump);
    }
    const settle = () => { if (opt.onSettle) opt.onSettle(all[st.i]); };
    const set = (i, jump, drag) => { i = Math.min(Math.max(i, 0), n - 1); if (i === st.i) return; st.i = i; show(jump); opt.onHour(all[i]); if (!drag) settle(); };
    el.querySelectorAll('[data-hd]').forEach(b => b.addEventListener('click', () => set(sameClock(ds, b.dataset.hd, all[st.i].clock), true)));
    el.querySelectorAll('[data-step]').forEach(b => b.addEventListener('click', () => set(st.i + +b.dataset.step)));
    range.addEventListener('input', () => set(+range.value, false, true)); range.addEventListener('change', settle);
    svg.addEventListener('click', e => { const r = svg.getBoundingClientRect(); set(Math.floor((e.clientX - r.left) / PX)); });
    // Pointing at an hour reads it; a click or a tap picks it.
    if (window.Marks && window.Marks.over) window.Marks.over(svg, e => { const r = svg.getBoundingClientRect(), h = all[Math.floor((e.clientX - r.left) / PX)]; q('.sw-over').setAttribute('x', h ? h.i * PX : -PX); return h ? { words: hourSaid(doc, h), x: r.left + (h.i + .5) * PX, y: r.top } : null; });
    svg.addEventListener('pointerleave', () => q('.sw-over').setAttribute('x', -PX));
    show(true);
  }
  // The hour of another day at the same clock time, so "08:00" stays 08:00; the nearest one that day has.
  function sameClock(ds, day, clock) { const d = ds.find(x => x.day === day); if (!d) return 0; const h = d.hours.find(x => x.clock === clock) || (clock < d.hours[0].clock ? d.hours[0] : d.hours[d.hours.length - 1]); return h.i; }
  // Where to open: the hour picked before while the page's day is the same; else the address's hour on the page's day
  // (today, an hour gone by opens on now); on a later day, that day at the clock time picked before, or 08:00; today, now.
  function opening(doc, kept, day, hour = null) {
    const all = hours(doc), ds = days(doc);
    if (kept && kept.pageDay === day) { const at = all.findIndex(h => h.t === kept.t); return Math.max(at, 0); }
    if (hour && ds.some(d => d.day === day)) return sameClock(ds, day, `${hour}:00`);
    return !ds.some(d => d.day === day) || day === ds[0].day ? 0 : sameClock(ds, day, kept ? kept.clock : '08:00');
  }

  // The wind at one hour, or null where its speed or direction is missing.
  const windAt = (doc, h) => { const H = doc.hourly, i = h.i; return nil(H.wind[i]) || nil(H.from[i]) ? null : { from: H.from[i], kmh: H.wind[i], gust: nil(H.gust[i]) ? null : H.gust[i], said: `${LONG.format(h.t)}, ${h.clock}` }; };

  const files = new Map(); let kept = null;   // kept: the hour picked at the place on screen, so drawing the page again keeps it
  const load = id => { if (!files.has(id)) files.set(id, fetch(`data/hourly/${encodeURIComponent(id)}.json`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(d => { if (d.id !== id) throw new Error('shape'); files.set(id, d); return d; }).catch(() => { files.delete(id); return null; })); return files.get(id); };
  // The page's place: #hours-slot takes the hours, and #hours-daily, the daily figures they stand in for, goes.
  // `kept` holds a pick the address cannot: a sixth day's hour, which the page's five days do not reach. A new hour in the
  // address (kept.url is the one it was made under) or another day replaces it.
  function mount(root, s, { day, hour: want = null, now, dates, answer, onWind = () => {}, onPick = () => {} }) {
    const el = root.querySelector('#hours-slot'), daily = root.querySelector('#hours-daily'); if (!el || !daily || !s || s.unlisted) return;
    if (!kept || kept.id !== s.id || kept.url !== want) kept = null;
    const put = d => {
      const doc = fromNow(d, now); if (!doc || !root.contains(el)) return;
      const hour = opening(doc, kept, day, want), pick = h => { kept = { id: s.id, t: h.t, clock: h.clock, pageDay: day, url: want }; onWind(windAt(doc, h)); };
      const settle = h => { if (!dates.includes(h.day)) return; want = h.clock.slice(0, 2); if (kept) kept.url = want; onPick({ day: h.day, hour: want }); };
      el.hidden = false;
      try { draw(el, doc, { hour, onHour: pick, onSettle: settle, dates, answer }); daily.hidden = true; if (kept) pick(hours(doc)[hour]); else onWind(windAt(doc, hours(doc)[hour])); } catch (e) { el.hidden = true; el.innerHTML = ''; daily.hidden = false; }
    };
    const got = load(s.id); if (got instanceof Promise) got.then(put); else put(got);
  }
  return { mount, draw, load, windAt, fromNow, opening, hours, days, light, runsSaid, fromSaid, atHour, allDay, chart, table };
})();
if (typeof window !== 'undefined') window.SwimHours = SwimHours;
if (typeof module === 'object' && module.exports) module.exports = SwimHours;
