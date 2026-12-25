// The app's charts, as SVG text. No page and no clock: a chart is given its data and its width. A missing figure is a gap.
'use strict';
const Charts = (() => {
  const nil = v => v === null || v === undefined || Number.isNaN(v);
  const LONDON = o => new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hourCycle: 'h23', ...o });
  const HH = LONDON({ hour: '2-digit' }), DAY = LONDON({ weekday: 'long', day: 'numeric' }), P3 = LONDON({ year: 'numeric', month: '2-digit', day: '2-digit' });
  const iso = t => { const p = Object.fromEntries(P3.formatToParts(t).map(x => [x.type, x.value])); return `${p.year}-${p.month}-${p.day}`; };
  const DEPTH = { low: .24, moderate: .48, high: .74, 'very high': 1 }, KEY = { low: 'low', moderate: 'moderate', high: 'high', 'very high': 'veryhigh' };
  const mph = k => (nil(k) ? null : Math.round(k * 0.621371));   // kept in km/h, said in mph, as on the site
  const cap = s => s[0].toUpperCase() + s.slice(1);
  const mins = s => +s.slice(0, 2) + +s.slice(3) / 60;
  // Every hour the hourly file still covers from `now`, inside the days of the pollution forecast.
  function hours(p, now) {
    const h = p.hourly; if (!h) return []; const t0 = Date.parse(h.start), last = p.days[p.days.length - 1].date, out = [];
    for (let i = Math.max(0, Math.floor((now - t0) / 36e5)); i < h.wind.length; i++) { const t = t0 + i * 36e5, day = iso(t); if (day > last) break; out.push({ i, t, day, hh: HH.format(t).slice(0, 2), wind: h.wind[i], gust: h.gust[i], from: h.from[i], rain: h.rain[i], air: h.air[i], cloud: h.cloud[i], chance: h.chance[i], coarse: i >= h.coarse_from }); }
    return out;
  }
  const curve = pts => { let d = '', on = false, a = null; for (const [x, y] of pts) { if (nil(y)) { on = false; continue; } d += on ? `C${((a[0] + x) / 2).toFixed(1)} ${a[1].toFixed(1)} ${((a[0] + x) / 2).toFixed(1)} ${y.toFixed(1)} ${x.toFixed(1)} ${y.toFixed(1)}` : `M${x.toFixed(1)} ${y.toFixed(1)}`; on = true; a = [x, y]; } return d; };

  // The waterline: hours along it. Above, the weather of each hour. Below, the day's level, hanging as deep as the risk is
  // high, across the whole of its day, because the forecast is for a day and never for an hour.
  function waterline(p, hs, o) {
    const px = o.px, W = hs.length * px, up = o.up, dn = o.dn, sky = [], bank = [], deep = [], mid = i => (i + .5) * px, light = Object.fromEntries((p.hourly.light || []).map(l => [l.date, l]));
    const wmax = Math.max(40, ...hs.map(h => h.gust || 0)), wy = v => (nil(v) ? null : (o.slim ? 4 : o.top ? 56 : 40) + (1 - v / wmax) * Math.max(18, up - (o.slim ? 26 : o.top ? 108 : 98))), rmax = Math.max(2, ...hs.map(h => h.rain || 0));
    const days = []; hs.forEach((h, i) => { const d = days[days.length - 1]; if (d && d.day === h.day) d.b = i + 1; else days.push({ day: h.day, a: i, b: i + 1, h0: +h.hh }); });
    for (const d of days) { const l = light[d.day]; if (l) { const x = m => Math.min(d.b, Math.max(d.a, d.a + m - d.h0)) * px, r = x(mins(l.sunrise)), s = x(mins(l.sunset)); if (s > r) sky.push(`<rect class="c-day" x="${r}" width="${s - r}" y="0" height="${up}"/>`); if (!o.quiet && r > d.a * px) sky.push(`<text class="c-sun" x="${r + 4}" y="${up - 8}">${l.sunrise}</text>`); if (!o.quiet && s > d.a * px && s < d.b * px - 30) sky.push(`<text class="c-sun" x="${s - 4}" y="${up - 8}" text-anchor="end">${l.sunset}</text>`); } }
    const G = hs.map((h, i) => [mid(i), wy(h.gust)]), Wd = hs.map((h, i) => [mid(i), wy(h.wind)]);
    bank.push(`<path class="c-gust" d="${curve(G)}"/><path class="c-wind" d="${curve(Wd)}"/>`);
    hs.forEach((h, i) => { if (h.rain >= .05) { const y = Math.max(2, h.rain / rmax * (o.slim ? 22 : 34)); bank.push(`<rect class="c-rain" x="${i * px + (h.coarse ? 0 : 1.5)}" width="${px - (h.coarse ? 0 : 3)}" y="${up - y}" height="${y}" ${h.coarse ? '' : 'rx="1.5"'}/>`); } const e = o.every || 3; if (!o.slim && +h.hh % e === 0) { if (o.top) bank.push(`<text class="c-hr" x="${mid(i)}" y="10" text-anchor="middle">${h.hh}</text>`); if (!nil(h.air)) bank.push(`<text class="c-air" x="${mid(i)}" y="${o.top ? 27 : 12}" text-anchor="middle">${Math.round(h.air)}°</text>`); if (!nil(h.from)) bank.push(`<path class="c-arrow" transform="translate(${mid(i)} ${o.top ? 41 : 25}) rotate(${h.from})" d="M0 -5V5M-3 2L0 5.5L3 2"/>`); } });
    days.forEach((d, k) => {
      const f = p.days.find(x => x.date === d.day), x = d.a * px, w = (d.b - d.a) * px, key = f && KEY[f.level], h = f && f.level ? DEPTH[f.level] * (dn - (o.top || o.slim ? 4 : 30)) : 0;
      if (k) bank.push(`<line class="c-mid" x1="${x}" x2="${x}" y1="0" y2="${up}"/>`);
      if (key) deep.push(`<g class="lv-${key}"><rect class="c-slab" x="${x + 1}" y="${up}" width="${w - 2}" height="${h}"/><path class="c-foot" d="M${x + 1} ${up + h}H${x + w - 1}"/></g>`);
      else deep.push(`<rect class="c-none" x="${x + 2}" y="${up + 2}" width="${w - 4}" height="${o.top ? 12 : dn - 34}" rx="4"/>`);
    });
    if (!o.top && !o.slim) hs.forEach((h, i) => { if (+h.hh % 6 === 0) deep.push(`<text class="c-hr" x="${mid(i)}" y="${up + dn - 6}" text-anchor="middle">${h.hh}:00</text>`); });
    return { days, svg: `<svg class="wl-chart" width="${W}" height="${up + dn}" viewBox="0 0 ${W} ${up + dn}" aria-hidden="true">${sky.join('')}${deep.join('')}${bank.join('')}<path class="c-line" d="M0 ${up}H${W}"/></svg>` };
  }

  // A gauge's last seven days, and its three daily forecasts where there are any, after a gap in style as well as place.
  function gauge(g, w, h, o = {}) {
    const mm = g.series ? g.series.mm : []; if (mm.length < 24) return ''; const end = Date.parse(g.series.end), ah = (g.ahead || []).map(a => [Date.parse(`${a.day}T12:00:00Z`), a.m * 1000]), t0 = end - (mm.length - 1) * 36e5, t1 = ah.length ? ah[ah.length - 1][0] + 36e5 * 8 : end + 36e5 * 6;
    const T = g.typical ? g.typical.map(v => v * 1000) : [], vals = [...mm.filter(v => !nil(v)), ...ah.map(a => a[1])], lo = Math.min(...vals), hi = Math.max(...vals), pad = Math.max(20, (hi - lo) * .16), a = lo - pad, b = hi + pad;
    const X = t => 4 + (t - t0) / (t1 - t0) * (w - 8), Y = v => 14 + (1 - (v - a) / (b - a)) * (h - 36), pts = mm.map((v, i) => [X(t0 + i * 36e5), nil(v) ? null : Y(v)]), out = [];
    let run = []; const areas = []; for (const q of [...pts, [0, null]]) { if (nil(q[1])) { if (run.length > 1) areas.push(`M${run[0][0].toFixed(1)} ${h - 20}L${run.map(r => `${r[0].toFixed(1)} ${r[1].toFixed(1)}`).join('L')}L${run[run.length - 1][0].toFixed(1)} ${h - 20}Z`); run = []; } else run.push(q); }
    for (const [i, v] of T.entries()) if (v > a && v < b) out.push(`<line class="c-typ" x1="0" x2="${w}" y1="${Y(v)}" y2="${Y(v)}"/><text class="c-typt" x="${w - 2}" y="${Y(v) - 4}" text-anchor="end">${i ? 'Top' : 'Foot'} of its typical range, ${(v / 1000).toFixed(2)} m</text>`);
    out.push(`<path class="c-area" d="${areas.join('')}"/><path class="c-river" d="${pts.map((p, i) => (nil(p[1]) ? '' : `${i && !nil(pts[i - 1][1]) ? 'L' : 'M'}${p[0].toFixed(1)} ${p[1].toFixed(1)}`)).join('')}"/>`);
    const L = pts[pts.length - 1];
    if (ah.length && !nil(L[1])) { out.push(`<path class="c-ahead" d="M${L[0]} ${L[1]}${ah.map(([t, v]) => `L${X(t).toFixed(1)} ${Y(v).toFixed(1)}`).join('')}"/>`); for (const [t, v] of ah) out.push(`<circle class="c-aheadp" cx="${X(t)}" cy="${Y(v)}" r="3.5"/>`); }
    if (!nil(L[1])) out.push(`<circle class="c-now" cx="${L[0]}" cy="${L[1]}" r="4.5"/>`);
    const step = ah.length ? 2 : 1; for (let t = Math.ceil(t0 / 864e5) * 864e5 + 432e5, k = 0; t < t1 - 2e7; t += 864e5, k++) if (k % step === 0 && t > t0 + 2e7) out.push(`<text class="c-hr" x="${X(t)}" y="${h - 4}" text-anchor="middle">${LONDON({ weekday: 'short' }).format(t)}</text>`);
    return `<svg class="wl-chart" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" ${o.label ? `role="img" aria-label="${o.label}"` : 'aria-hidden="true"'}>${out.join('')}</svg>`;
  }

  // Five days as marks hanging from one line: deeper is a higher risk.
  function marks(days, w, h) {
    const n = days.length, c = w / n; return `<svg class="wl-chart" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><path class="c-line" d="M0 1H${w}"/>${days.map((d, i) => (KEY[d.level] ? `<rect class="lv-${KEY[d.level]} c-mark" x="${i * c + 1.5}" y="1" width="${c - 3}" height="${DEPTH[d.level] * (h - 2)}" rx="1.5"/>` : `<rect class="c-none" x="${i * c + 2}" y="3" width="${c - 4}" height="6" rx="1.5"/>`)).join('')}</svg>`;
  }

  // One mark a year against now: a dot for a level or a temperature, a bar for rain.
  function years(q, w, h) {
    const ys = q.years, bar = q.key === 'rain', vals = [...ys.map(y => y[1]), q.v, ...(bar ? [0] : [q.lo, q.hi])], a = Math.min(...vals), b = Math.max(...vals), pad = bar ? 0 : (b - a) * .12 || 1, Y = v => 8 + (1 - (v - a + pad) / (b - a + 2 * pad)) * (h - 28), y0 = ys[0][0], n = ys[ys.length - 1][0] - y0 + 1, c = (w - 44) / n, X = y => (y - y0 + .5) * c;
    return `<svg class="wl-chart" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true">${bar ? '' : `<rect class="c-band" x="0" width="${w - 44}" y="${Y(q.hi)}" height="${Y(q.lo) - Y(q.hi)}" rx="3"/>`}${ys.map(([y, v]) => (bar ? `<rect class="c-yr" x="${X(y) - c * .32}" width="${c * .64}" y="${Y(v)}" height="${h - 20 - Y(v)}" rx="1"/>` : `<circle class="c-yr" cx="${X(y)}" cy="${Y(v)}" r="2.6"/>`)).join('')}<line class="c-nowl" x1="0" x2="${w - 30}" y1="${Y(q.v)}" y2="${Y(q.v)}"/><circle class="c-now" cx="${w - 24}" cy="${Y(q.v)}" r="5"/><text class="c-hr" x="0" y="${h - 4}">${y0}</text><text class="c-hr" x="${w - 46}" y="${h - 4}" text-anchor="end">${ys[ys.length - 1][0]}</text><text class="c-hr c-strong" x="${w - 24}" y="${h - 4}" text-anchor="middle">Now</text></svg>`;
  }
  return { mph, hours, waterline, gauge, marks, years, iso, cap, DEPTH, KEY, DAY, nil, LONDON };
})();
if (typeof module === 'object' && module.exports) module.exports = Charts;
