/* SwimSignal stage 2 prototype: marks and charts as SVG, readable without colour. Prototype only. */
(function () {
  const SS = window.SS;
  const VAR = { low: 'var(--low)', moderate: 'var(--mod)', high: 'var(--high)', 'very high': 'var(--vh)', 'no overflows': 'var(--none)' };
  const BARS = { low: 1, moderate: 2, high: 3, 'very high': 4 };
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const lvClass = l => 'lv-' + SS.KEY(l);

  // The same marks as the map: bars for a level, an open ring for nothing monitored upstream, a dashed ring for no forecast.
  function mark(l, size = 22) {
    const r = size / 2, c = r;
    if (SS.isForecast(l)) {
      const n = BARS[l], rr = r - 1, bw = rr * 0.22, gap = rr * 0.12, base = c + rr * 0.45, x0 = c - (4 * bw + 3 * gap) / 2;
      let bars = '';
      for (let i = 0; i < 4; i++) {
        const h = rr * (0.35 + 0.22 * i);
        bars += `<rect x="${(x0 + i * (bw + gap)).toFixed(2)}" y="${(base - h).toFixed(2)}" width="${bw.toFixed(2)}" height="${h.toFixed(2)}" fill="#fff" fill-opacity="${i < n ? 1 : 0.32}"/>`;
      }
      return `<svg class="mk" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true"><circle cx="${c}" cy="${c}" r="${rr}" fill="${VAR[l]}"/>${bars}</svg>`;
    }
    if (l === SS.NO_OVERFLOWS) return `<svg class="mk" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true"><circle cx="${c}" cy="${c}" r="${r - 2.6}" fill="none" stroke="var(--none)" stroke-width="3"/></svg>`;
    return `<svg class="mk" width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" aria-hidden="true"><circle cx="${c}" cy="${c}" r="${r - 2.2}" fill="none" stroke="var(--nofc)" stroke-width="2" stroke-dasharray="3 2.4"/></svg>`;
  }
  function diamond(size = 22) {
    return `<svg class="mk" width="${size}" height="${size}" viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="5" width="14" height="14" transform="rotate(45 12 12)" fill="none" stroke="var(--official)" stroke-width="2.4"/><path d="M12 8v5M12 15.6v.4" stroke="var(--official)" stroke-width="2.2" stroke-linecap="round"/></svg>`;
  }
  // Overflows: triangles pointing down. kind: dis (discharging now), stop (stopped in the last 48 h), quiet (monitored,
  // not discharging), none (no current reading or no live monitor), fc (a forecast chance, not an observation).
  function tri(kind, size = 14) {
    const p = 'M2 3h12l-6 10.5z';
    if (kind === 'dis') return `<svg width="${size}" height="${size}" viewBox="0 0 16 16" aria-hidden="true"><path d="${p}" fill="var(--vh-t)" stroke="var(--vh-t)" stroke-width="1.4" stroke-linejoin="round"/></svg>`;
    if (kind === 'stop') return `<svg width="${size}" height="${size}" viewBox="0 0 16 16" aria-hidden="true"><path d="${p}" fill="none" stroke="var(--vh-t)" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
    if (kind === 'quiet') return `<svg width="${size}" height="${size}" viewBox="0 0 16 16" aria-hidden="true"><path d="${p}" fill="none" stroke="var(--muted)" stroke-width="1.4" stroke-linejoin="round"/></svg>`;
    if (kind === 'fc') return `<svg width="${size}" height="${size}" viewBox="0 0 16 16" aria-hidden="true"><path d="${p}" fill="none" stroke="var(--ink2)" stroke-width="1.5" stroke-dasharray="2 1.6" stroke-linejoin="round"/></svg>`;
    return `<svg width="${size}" height="${size}" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" stroke="var(--nofc)" stroke-width="1.6" stroke-linecap="round"/></svg>`;
  }

  /* The five days (A): the issued score on the level bands, the three rain-forecast members as a range for days 2 to 5,
   * and rain as bars underneath. The issued score for days 3 to 5 comes from the ensemble average of each overflow's
   * chance, so it can sit outside the members' range: the caption says so when it does. */
  function fiveDay(p, sel, W = 392) {
    const days = p.days || [], pts = p.points || [];
    const top = 16, plotH = 120, dayY = top + plotH + 20, rainTop = dayY + 14, rainH = 34, H = rainTop + rainH + 18, left = 30, right = 12;
    const cw = (W - left - right) / 5, y = s => top + plotH - (s / 100) * plotH;
    const bands = [[0, 15, 'low'], [15, 40, 'moderate'], [40, 70, 'high'], [70, 100, 'very high']];
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`The five days at ${p.name}: ` + days.map((d, i) => `${SS.dayShort(d.date)} ${SS.levelShort(SS.level(p, i)).toLowerCase()}${d.score != null ? `, score ${d.score}` : ''}, ${d.rain} mm rain`).join('; '))}">`;
    const spills = SS.isForecast(SS.level(p, 0)) || days.some(d => SS.isForecast(d.level));
    if (spills) {
      for (const [a, b, l] of bands) {
        s += `<rect x="${left}" y="${y(b)}" width="${W - left - right}" height="${y(a) - y(b)}" fill="${VAR[l]}" fill-opacity="0.08"/>`;
        s += `<text x="${left - 6}" y="${y(a) + 4}" text-anchor="end">${a}</text>`;
      }
      s += `<line x1="${left}" x2="${W - right}" y1="${y(0)}" y2="${y(0)}" stroke="var(--line)"/>`;
    }
    const maxRain = Math.max(20, ...days.map(d => d.rain || 0));
    days.forEach((d, i) => {
      const cx = left + cw * i + cw / 2, l = SS.level(p, i), on = i === sel;
      if (on) s += `<rect x="${left + cw * i + 2}" y="${top - 4}" width="${cw - 4}" height="${H - top + 2}" rx="8" fill="var(--chip)"/>`;
      const pt = pts[i];
      let labelY = d.score != null ? y(d.score) - 11 : 0;
      const band = spills && pt && i >= 2 && pt.members && pt.members.length && d.by === 'sewage spills' ? [Math.min(...pt.members) * 100, Math.max(...pt.members) * 100] : null;
      if (band && band[1] - band[0] >= 1) {   // DESIGN.md, 7 Dec 2026: days 3 to 5, none where the three agree
        const [lo, hi] = band;
        labelY = Math.min(labelY, y(hi) - 9);
        s += `<line x1="${cx}" x2="${cx}" y1="${y(hi)}" y2="${y(lo)}" stroke="var(--ink2)" stroke-width="2" stroke-linecap="round" opacity="0.55"/>`;
        for (const m of pt.members) s += `<line x1="${cx - 5}" x2="${cx + 5}" y1="${y(m * 100)}" y2="${y(m * 100)}" stroke="var(--ink2)" stroke-width="1.5" opacity="0.6"/>`;
      }
      if (spills && d.score != null && SS.isForecast(l)) {
        s += `<circle cx="${cx}" cy="${y(d.score)}" r="${on ? 7 : 5.5}" fill="${VAR[l]}" stroke="var(--panel)" stroke-width="2"/>`;
        s += `<text x="${cx}" y="${labelY}" text-anchor="middle" class="lbl">${d.score}</text>`;
      }
      const rh = (d.rain || 0) / maxRain * rainH;
      s += `<rect x="${cx - 9}" y="${rainTop + rainH - rh}" width="18" height="${Math.max(rh, 1)}" rx="2" fill="var(--rain)"/>`;
      s += `<text x="${cx}" y="${rainTop + rainH + 13}" text-anchor="middle">${Math.round(d.rain || 0)} mm</text>`;
      s += `<text x="${cx}" y="${dayY}" text-anchor="middle" class="lbl">${esc(SS.dayShort(d.date))}</text>`;
    });
    s += `<text x="${left - 6}" y="${rainTop + rainH - 4}" text-anchor="end">Rain</text>`;
    s += '</svg>';
    const outside = pts.slice(1).filter((x, k) => x && x.members && x.members.length && days[k + 1] && days[k + 1].score != null &&
      (days[k + 1].score < Math.min(...x.members) * 100 - 0.5 || days[k + 1].score > Math.max(...x.members) * 100 + 0.5)).length;
    return { svg: s, outside };
  }

  /* Past levels, Oura's sleep-stage idea: one step line through four rows, a cell per day since 1 November. */
  function pastLevels(id, W = 392) {
    const h = (SS.D.history[id] || []).filter(r => r[4] || r[1]);
    if (h.length < 3) return null;
    const rows = ['very high', 'high', 'moderate', 'low'], H = 118, left = 66, top = 6, rh = 22, cw = (W - left - 6) / h.length;
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Levels each day since ${esc(SS.F.dm.format(SS.dateOf(h[0][0])))}">`;
    rows.forEach((l, i) => { s += `<text x="${left - 8}" y="${top + i * rh + rh / 2 + 4}" text-anchor="end">${esc(SS.levelShort(l))}</text><line x1="${left}" x2="${W - 6}" y1="${top + i * rh + rh / 2}" y2="${top + i * rh + rh / 2}" stroke="var(--line2)"/>`; });
    let path = '';
    h.forEach((r, k) => {
      const l = r[4] || r[1], x = left + k * cw;
      if (!SS.isForecast(l)) { s += `<rect x="${x + 1}" y="${top}" width="${Math.max(cw - 2, 1)}" height="${rh * 4}" fill="var(--nofc)" opacity="0.12"/>`; return; }
      const yy = top + rows.indexOf(l) * rh + rh / 2;
      s += `<rect x="${x + 0.5}" y="${yy - 4}" width="${Math.max(cw - 1, 1)}" height="8" rx="2" fill="${VAR[l]}"/>`;
      path += `${path ? 'L' : 'M'}${(x + cw / 2).toFixed(1)} ${yy}`;
    });
    s += `<path d="${path}" fill="none" stroke="var(--ink2)" stroke-width="1" opacity="0.35"/>`;
    const first = SS.dateOf(h[0][0]), last = SS.dateOf(h[h.length - 1][0]);
    s += `<text x="${left}" y="${H - 4}">${esc(SS.F.dms.format(first))}</text><text x="${W - 6}" y="${H - 4}" text-anchor="end">${esc(SS.F.dms.format(last))}</text></svg>`;
    const counts = {};
    h.forEach(r => { const l = r[4] || r[1]; counts[l] = (counts[l] || 0) + 1; });
    return { svg: s, days: h.length, counts };
  }

  /* River level at the gauge: the last week, with the gauge's typical range shaded. A measurement. */
  function gauge(g, W = 392) {
    const rs = g.readings.slice(-24 * 7);
    if (rs.length < 2) return null;
    const H = 96, left = 34, top = 8, ph = 66;
    const vals = rs.map(r => r[1]), lo = Math.min(g.low, ...vals), hi = Math.max(g.high, ...vals);
    const y = v => top + ph - (v - lo) / (hi - lo || 1) * ph, x = i => left + i / (rs.length - 1) * (W - left - 6);
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="River level at ${esc(g.station)} over the last week: now ${vals[vals.length - 1].toFixed(2)} m; typical ${g.low} to ${g.high} m">`;
    s += `<rect x="${left}" y="${y(g.high)}" width="${W - left - 6}" height="${y(g.low) - y(g.high)}" fill="var(--river)" opacity="0.08"/>`;
    s += `<text x="${left - 6}" y="${y(g.high) + 4}" text-anchor="end">${g.high}</text><text x="${left - 6}" y="${y(g.low) + 4}" text-anchor="end">${g.low}</text>`;
    s += `<path d="${rs.map((r, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(r[1]).toFixed(1)}`).join('')}" fill="none" stroke="var(--river)" stroke-width="1.8"/>`;
    s += `<circle cx="${x(rs.length - 1)}" cy="${y(vals[vals.length - 1])}" r="3.5" fill="var(--river)"/>`;
    s += `<text x="${left}" y="${H - 2}">${esc(SS.F.dms.format(new Date(rs[0][0] + 'Z')))}</text><text x="${W - 6}" y="${H - 2}" text-anchor="end">${esc(SS.clock(new Date(rs[rs.length - 1][0] + 'Z')))}</text></svg>`;
    return s;
  }

  window.SSC = { mark, diamond, tri, fiveDay, pastLevels, gauge, esc, lvClass, VAR };
})();
