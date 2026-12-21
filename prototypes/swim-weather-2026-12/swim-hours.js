// The hours ahead at one place, for a swimmer (docs/SWIM-WEATHER-2026-12.md). Isolated: it reads one place's record and
// draws in the element it is given. Forecasts, readings and estimates are named as what they are. No score, no verdict.
//   SwimHours.mount(element, record, place, { hour, onHour })
const SwimHours = (() => {
  const FROM = ['north', 'north east', 'east', 'south east', 'south', 'south west', 'west', 'north west'];
  const nil = v => v === null || v === undefined || Number.isNaN(v);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const mph = kmh => Math.round(kmh / 1.609344);
  const fromSaid = deg => FROM[Math.round((((deg % 360) + 360) % 360) / 45) % 8];
  const LONDON = o => new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hourCycle: 'h23', ...o });
  const HHMM = LONDON({ hour: '2-digit', minute: '2-digit' }), DAY = LONDON({ weekday: 'short', day: 'numeric' }), LONG = LONDON({ weekday: 'long', day: 'numeric', month: 'long' }), ISO = LONDON({ year: 'numeric', month: '2-digit', day: '2-digit' });
  const isoDay = ms => { const p = Object.fromEntries(ISO.formatToParts(ms).map(x => [x.type, x.value])); return `${p.year}-${p.month}-${p.day}`; };
  const HOUR = 36e5;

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
  function waterSaid(p, date) {
    const w = p.water; if (!w) return { v: 'Not known', tag: '', note: 'No sensor or estimate here' };
    if (w.kind === 'model') { const d = w.days.find(x => x[0] === date); return !d ? { v: 'Not known', tag: 'Forecast', note: 'No sea model figure for this day' } : { v: `About ${d[1]}°`, tag: 'Forecast', note: `Sea model’s average for the day, ${w.km < 1.5 ? 'about 1 km' : `${Math.round(w.km)} km`} off the beach` }; }
    return w.kind === 'measured' ? { v: `${w.temp_c}°`, tag: 'Measured', note: '' } : { v: `About ${w.temp_c}°`, tag: 'Estimate', note: `Worked out from air temperature, typically within ${w.within_c}°` };
  }

  // ------------------------------------------------------------------ drawing
  const W = 720, L = 44, R = 10, NS = 'http://www.w3.org/2000/svg';
  const nice = (max, steps) => steps.find(s => s >= max) || Math.ceil(max / 10) * 10;
  const line = pts => { let d = '', pen = false; for (const [x, y] of pts) { if (y === null) { pen = false; continue; } d += `${pen ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`; pen = true; } return d; };

  function chart(place, day, sun, w = W) {
    const n = day.hours.length, cw = (w - L - R) / n, X = k => L + k * cw, mid = k => X(k) + cw / 2, H = place.hourly, at = (k, key) => H[key][day.hours[k].i], ks = [...day.hours.keys()];
    const max = key => Math.max(0, ...ks.map(k => at(k, key) ?? 0));
    let y = 8; const out = [], lane = (name, unit, h) => { const top = y + 20; out.push(`<text class="sw-lane" x="0" y="${y + 11}">${name}<tspan class="sw-unit"> ${unit}</tspan></text>`); y = top + h + 16; return { top, bot: top + h, h }; };
    const rule = (l, v, m) => { const yy = l.bot - v / m * l.h; return `<line class="sw-grid" x1="${L}" x2="${w - R}" y1="${yy}" y2="${yy}"/><text class="sw-tick" x="${L - 6}" y="${yy + 4}" text-anchor="end">${v}</text>`; };
    // Rain
    const rm = nice(max('rain'), [1, 2, 4, 8, 16]), rain = lane('Rain', 'mm in the hour', 46);
    out.push(rule(rain, 0, rm), rule(rain, rm, rm), ...ks.map(k => { const v = at(k, 'rain'); if (nil(v)) return `<text class="sw-tick" x="${mid(k)}" y="${rain.bot - 4}" text-anchor="middle">?</text>`; if (v < 0.05) return ''; const h = Math.max(2, v / rm * rain.h), bw = Math.min(24, cw - 2), r = Math.min(4, h, bw / 2), x = mid(k) - bw / 2; return `<path class="sw-rain" d="M${x} ${rain.bot}v${-(h - r)}q0 ${-r} ${r} ${-r}h${bw - 2 * r}q${r} 0 ${r} ${r}v${h - r}z"/>`; }));
    const gaps = ks.filter(k => nil(at(k, 'rain'))).length;
    if (max('rain') < 0.05) out.push(`<text class="sw-none" x="${L + 8}" y="${rain.top + rain.h / 2 - 2}">${gaps === n ? 'Not known in these hours' : gaps ? 'None forecast. A ? marks an hour not known' : 'None forecast in these hours'}</text>`);
    // Wind and gusts, one scale; arrows point the way the wind blows.
    const wm = nice(mph(Math.max(max('gust'), max('wind'))), [20, 30, 40, 60, 80, 100]), wind = lane('Wind', 'mph', 84), Y = v => wind.bot - v / wm * wind.h;
    const g = ks.map(k => [mid(k), nil(at(k, 'gust')) ? null : Y(at(k, 'gust') / 1.609344)]), s = ks.map(k => [mid(k), nil(at(k, 'wind')) ? null : Y(at(k, 'wind') / 1.609344)]);
    out.push(rule(wind, 0, wm), rule(wind, wm / 2, wm), rule(wind, wm, wm));
    if (g.every(p => p[1] !== null) && s.every(p => p[1] !== null) && n > 1) out.push(`<path class="sw-band" d="${line(g)}${line([...s].reverse()).replace('M', 'L')}Z"/>`);
    out.push(`<path class="sw-gust" d="${line(g)}"/><path class="sw-wind" d="${line(s)}"/>`);
    if (n > 1) { const e = n - 1, close = Math.abs((g[e][1] ?? 0) - (s[e][1] ?? 0)) < 14; if (g[e][1] !== null && !close) out.push(`<text class="sw-end" x="${w - R - 2}" y="${g[e][1] - 6}" text-anchor="end">Gusts</text>`); }
    const every = cw < 20 ? 3 : cw < 30 ? 2 : 1; y += 6;
    ks.forEach(k => { if (k % every || nil(at(k, 'from'))) return; out.push(`<g class="sw-arrow" transform="translate(${mid(k)} ${y}) rotate(${at(k, 'from')})"><path d="M0 -7V6M-4 1.5L0 7L4 1.5"/></g>`); });
    y += 20;
    // Air
    const av = ks.map(k => at(k, 'air')).filter(v => !nil(v)), lo = Math.floor(Math.min(...av) - 1), hi = Math.ceil(Math.max(...av) + 1), air = lane('Air', '°C', 44), YA = v => air.bot - (v - lo) / (hi - lo) * air.h;
    if (!av.length) out.push(`<text class="sw-none" x="${L + 8}" y="${air.top + air.h / 2 + 4}">Not known in these hours</text>`);
    else out.push(...[lo, hi].map(v => `<line class="sw-grid" x1="${L}" x2="${w - R}" y1="${YA(v)}" y2="${YA(v)}"/><text class="sw-tick" x="${L - 6}" y="${YA(v) + 4}" text-anchor="end">${v}</text>`), `<path class="sw-air" d="${line(ks.map(k => [mid(k), nil(at(k, 'air')) ? null : YA(at(k, 'air'))]))}"/>`);
    // Cloud, as a strip of tones
    const cl = lane('Cloud', '% of sky', 14); out.push(...ks.map(k => (nil(at(k, 'cloud')) ? '' : `<rect class="sw-cloud" x="${X(k) + 1}" y="${cl.top}" width="${Math.max(1, cw - 2)}" height="${cl.h}" rx="3" style="opacity:${(0.1 + at(k, 'cloud') / 100 * 0.8).toFixed(2)}"/>`)));
    if (place.waves) {
      const ws = ks.map(k => { const v = waveAt(place, day.hours[k].t); return v ? v.height : null; }), m = nice(Math.max(...ws.map(v => v ?? 0)), [1, 2, 3, 4, 6, 8, 12]), wl = lane('Waves', 'metres, open water', 44);
      out.push(rule(wl, 0, m), rule(wl, m, m), `<path class="sw-wave" d="${line(ws.map((v, k) => [mid(k), nil(v) ? null : wl.bot - v / m * wl.h]))}"/>`);
    }
    if (place.tide) {
      const tl = lane('Tide', `at ${esc(place.tide.gauge)}`, w < 480 ? 42 : 26), a = day.hours[0].t, b = day.hours.at(-1).t + HOUR;
      place.tide.times.forEach(([iso, k]) => { const t = Date.parse(iso); if (t < a || t >= b) return; const x = L + (t - a) / HOUR * cw, end = x > w - 70 ? 'end' : x < L + 30 ? 'start' : 'middle'; out.push(`<path class="sw-tide" d="M${x} ${k === 'high' ? tl.top : tl.top + 9}l5 ${k === 'high' ? 9 : -9}h-10z"/><text class="sw-tick" x="${x}" y="${tl.bot - 1}" text-anchor="${end}">${w < 480 ? `<tspan x="${x}" dy="-13">${k === 'high' ? 'High' : 'Low'}</tspan><tspan x="${x}" dy="13">${HHMM.format(t)}</tspan>` : `${k === 'high' ? 'High' : 'Low'} ${HHMM.format(t)}`}</text>`); });
    }
    const foot = y + 2;
    ks.forEach(k => { if (k % (cw < 20 ? 6 : 3) === 0) out.push(`<text class="sw-tick" x="${mid(k)}" y="${foot + 10}" text-anchor="middle">${day.hours[k].clock.slice(0, 2)}</text>`); });
    const dark = ks.map(k => { const v = light(day.hours[k].clock, sun); if (!sun || v === 'light') return ''; const m = c => +c.slice(0, 2) + +c.slice(3) / 60, h = m(day.hours[k].clock), up = m(sun.sunrise), dn = m(sun.sunset); const [a, b] = v === 'dark' ? [0, 1] : h < up ? [0, up - h] : [dn - h, 1]; return `<rect class="sw-dark" x="${X(k) + a * cw}" y="0" width="${(b - a) * cw + 0.4}" height="${foot - 4}"/>`; }).join('');
    return { svg: `<svg viewBox="0 0 ${w} ${foot + 14}" xmlns="${NS}" aria-hidden="true">${dark}${out.join('')}<rect class="sw-at" y="0" height="${foot - 4}" width="${cw}" x="${L}"/></svg>`, cw };
  }

  function spark(l) {
    const v = l.mm.filter(x => !nil(x)), lo = Math.min(...v), hi = Math.max(...v), r = Math.max(hi - lo, 40), pts = l.mm.map((x, i) => [i / (l.mm.length - 1) * 236 + 2, nil(x) ? null : 46 - (x - lo) / r * 40]);
    return `<svg viewBox="0 0 240 50" class="sw-spark" aria-hidden="true"><path d="${line(pts)}"/><circle cx="238" cy="${pts.at(-1)[1] ?? 46}" r="4"/></svg>`;
  }

  function cards(place, h, sun) {
    const H = place.hourly, i = h.i, c = [], add = (k, v, tag, note) => c.push(`<div class="sw-card"><p class="sw-k">${k}${tag ? `<span class="sw-tag" data-t="${tag}">${tag}</span>` : ''}</p><p class="sw-v">${v}</p>${note ? `<p class="sw-note">${note}</p>` : ''}</div>`);
    const runs = runsSaid(H.chance[i]);
    add('Wind', nil(H.wind[i]) ? 'Not known' : `${mph(H.wind[i])} mph`, 'Forecast', nil(H.from[i]) ? '' : `From the ${fromSaid(H.from[i])}${nil(H.gust[i]) ? '' : `, gusts to ${mph(H.gust[i])}`}`);
    add('Rain', rainSaid(H.rain[i]), 'Forecast', runs ? `In the hour. ${runs[0].toUpperCase()}${runs.slice(1)} other forecast runs have rain` : 'In the hour');
    add('Air', nil(H.air[i]) ? 'Not known' : `${Math.round(H.air[i])}°`, 'Forecast', nil(H.cloud[i]) ? '' : `Cloud ${H.cloud[i]}%, UV index ${nil(H.uv[i]) ? 'not known' : Math.round(H.uv[i])}`);
    const w = waterSaid(place, sun && sun.date); add('Water', w.v, w.tag, w.note);
    const v = waveAt(place, h.t); if (v) add('Waves', `${v.height.toFixed(1)} m`, 'Forecast', `Every ${Math.round(v.period)} s from the ${fromSaid(v.from)}, in open water ${Math.round(place.waves.km)} km away`);
    const t = tideSaid(place, h.t); if (t) add('Tide', t, 'Estimate', `At ${esc(place.tide.gauge)}, ${Math.round(place.tide.km)} km away. 9 times in 10 within ${place.tide.within_min} minutes`);
    if (sun) add('Daylight', `${sun.sunrise} to ${sun.sunset}`, 'Worked out', { dark: 'Dark at this hour', light: 'Light at this hour', part: 'The sun rises or sets in this hour' }[light(h.clock, sun)]);
    return c.join('');
  }

  function table(place, ds) {
    const H = place.hourly, c = v => (nil(v) ? 'not known' : v), r = h => `<tr><th scope="row">${h.clock}</th><td>${c(H.rain[h.i])}</td><td>${runsSaid(H.chance[h.i]) || 'not known'}</td><td>${nil(H.wind[h.i]) ? 'not known' : mph(H.wind[h.i])}</td><td>${nil(H.gust[h.i]) ? 'not known' : mph(H.gust[h.i])}</td><td>${nil(H.from[h.i]) ? 'not known' : fromSaid(H.from[h.i])}</td><td>${c(H.air[h.i])}</td><td>${c(H.cloud[h.i])}</td><td>${c(H.uv[h.i])}</td></tr>`;
    return `<details class="sw-table"><summary>Every hour as a table</summary><div class="sw-scroll" tabindex="0" role="region" aria-label="Hourly forecast table"><table><thead><tr><th scope="col">Hour</th><th scope="col">Rain, mm</th><th scope="col">Runs with rain</th><th scope="col">Wind, mph</th><th scope="col">Gust, mph</th><th scope="col">From</th><th scope="col">Air, °C</th><th scope="col">Cloud, %</th><th scope="col">UV</th></tr></thead>${ds.map(d => `<tbody><tr><th colspan="9" scope="rowgroup">${esc(d.long)}</th></tr>${d.hours.map(r).join('')}</tbody>`).join('')}</table></div></details>`;
  }

  function mount(el, doc, place, opt = {}) {
    const all = hours(doc), ds = days(doc), sunOf = d => (place.light || []).find(x => x.date === d.day), lv = levelSaid(place.level);
    const st = { i: Math.min(Math.max(opt.hour ?? 0, 0), all.length - 1) };
    const dayOf = () => ds.find(d => d.hours.some(h => h.i === st.i));
    el.classList.add('sw', 'sw-hours');
    el.innerHTML = `<div class="sw-head"><h2>The next two days, hour by hour</h2><div class="sw-days" role="group" aria-label="Day">${ds.map(d => `<button type="button" data-day="${d.day}">${esc(d.label)}</button>`).join('')}</div></div>
      <p class="sw-when" aria-live="polite"></p><div class="sw-cards"></div>
      <div class="sw-plot"><div class="sw-svg"></div><input type="range" min="0" step="1" aria-label="Hour"></div>
      <p class="sw-key"><span class="k-wind"></span>Wind <span class="k-gust"></span>Gusts <span class="k-dark"></span>Dark. Arrows point the way the wind blows.</p>
      ${lv ? `<div class="sw-level"><div><p class="sw-k">${place.kind === 'river' ? 'River' : 'Lake'} level<span class="sw-tag" data-t="Measured">Measured</span></p><p class="sw-v">${lv.now}</p><p class="sw-note">${lv.change}. ${lv.range ? `${lv.range}. ` : ''}${esc(place.level.station)} gauge${nil(place.level.km) ? '' : `, ${place.level.km} km away`}, read ${HHMM.format(Date.parse(place.level.end))} ${DAY.format(Date.parse(place.level.end))}.</p></div>${spark(place.level)}</div>` : ''}
      ${table(place, ds)}`;
    const q = s => el.querySelector(s), range = q('input'), plot = q('.sw-plot'); let cw = 0, vb = W, day;
    function draw(force) {
      const d = dayOf();
      if (force || d !== day) { day = d; vb = Math.max(300, Math.min(900, plot.clientWidth || W)); const c = chart(place, d, sunOf(d), vb); q('.sw-svg').innerHTML = c.svg; cw = c.cw; range.max = d.hours.length - 1; range.style.marginLeft = `${L / vb * 100}%`; range.style.width = `${(vb - L - R) / vb * 100}%`; el.querySelectorAll('[data-day]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.day === d.day))); }
      const k = d.hours.findIndex(h => h.i === st.i), h = d.hours[k];
      range.value = k; range.setAttribute('aria-valuetext', `${d.long}, ${h.clock}`); q('.sw-at').setAttribute('x', L + k * cw);
      q('.sw-when').textContent = `${d.long}, ${h.clock}`; q('.sw-cards').innerHTML = cards(place, h, sunOf(d));
    }
    const set = (i, quiet) => { if (i === st.i || i < 0 || i >= all.length) return; st.i = i; draw(); if (!quiet && opt.onHour) opt.onHour(i); };
    el.querySelectorAll('[data-day]').forEach(b => b.addEventListener('click', () => { const d = ds.find(x => x.day === b.dataset.day), noon = d.hours.find(h => h.clock === '12:00') || d.hours[0]; if (d !== dayOf()) set(noon.i); }));
    range.addEventListener('input', () => set(day.hours[+range.value].i));
    const pick = e => { const r = plot.querySelector('svg').getBoundingClientRect(), k = Math.floor(((e.clientX - r.left) / r.width * vb - L) / cw); if (k >= 0 && k < day.hours.length) set(day.hours[k].i); };
    q('.sw-svg').addEventListener('pointerdown', pick); q('.sw-svg').addEventListener('pointermove', e => { if (e.pointerType === 'mouse' || e.buttons) pick(e); });
    let wide = plot.clientWidth; const ro = typeof ResizeObserver === 'function' ? new ResizeObserver(() => { if (Math.abs(plot.clientWidth - wide) > 4) { wide = plot.clientWidth; draw(true); } }) : null; if (ro) ro.observe(plot);
    draw(true);
    return { setHour: i => set(i, true), get hour() { return st.i; }, destroy() { if (ro) ro.disconnect(); el.innerHTML = ''; } };
  }
  return { mount, hours, days, light, runsSaid, rainSaid, fromSaid, mph, levelSaid, waterSaid, waveAt, tideSaid, cards, chart };
})();
if (typeof module === 'object' && module.exports) module.exports = SwimHours;
