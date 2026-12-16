/* Prototype A: the figures. Hand-written SVG, drawn at the width they are shown at (so text stays its size on a
   phone), with a crosshair and a tooltip that follow the pointer or the arrow keys. Every level mark carries its
   word in the tooltip and the axis, and the figures read in greyscale by position and shape. */
(function () {
  const { S, esc, meter, RANK } = window.A;
  const V = n => `var(${n})`;
  const lvVar = l => ({ low: '--l-low', moderate: '--l-mod', high: '--l-high', 'very high': '--l-vh' }[l] || (l === S.NO_OVERFLOWS ? '--l-none' : '--l-unk'));

  // Mount a figure: build(W) returns { svg, n, x(i), tip(i), y?(i) }. Re-drawn when its box changes width.
  function mount(el, build, label) {
    let W = 0, spec = null, cur = -1;
    function draw() {
      const w = Math.round(el.clientWidth);
      if (!w || w === W) return;
      W = w; spec = build(W);
      el.innerHTML = spec.svg;
      const svg = el.querySelector('svg');
      svg.setAttribute('tabindex', '0');
      svg.setAttribute('role', 'img');
      svg.setAttribute('aria-label', label + '. Use the left and right arrow keys to read each value.');
      svg.classList.add('chart');
      bind(svg);
    }
    function bind(svg) {
      const xh = svg.querySelector('.xh');
      const show = (i, cx, cy) => {
        cur = i;
        if (xh) { const x = spec.x(i); xh.setAttribute('x1', x); xh.setAttribute('x2', x); xh.style.display = ''; }
        svg.querySelectorAll('[data-i]').forEach(n => n.classList.toggle('on', +n.dataset.i === i));
        const r = svg.getBoundingClientRect();
        const sx = r.width / W;
        window.A.showTip(spec.tip(i), cx ?? r.left + spec.x(i) * sx, cy ?? r.top + (spec.y ? spec.y(i) : 30) * sx);
        svg.setAttribute('aria-valuetext', spec.tip(i).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim());
      };
      const hide = () => { cur = -1; if (xh) xh.style.display = 'none'; window.A.hideTip(); };
      const nearest = px => { let b = 0, bd = 1e9; for (let i = 0; i < spec.n; i++) { const d = Math.abs(spec.x(i) - px); if (d < bd) { bd = d; b = i; } } return b; };
      svg.addEventListener('pointermove', e => { const r = svg.getBoundingClientRect(); const px = (e.clientX - r.left) * W / r.width; show(nearest(px), e.clientX, e.clientY); });
      svg.addEventListener('pointerleave', hide);
      svg.addEventListener('blur', hide);
      svg.addEventListener('keydown', e => {
        if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
          e.preventDefault();
          const i = cur < 0 ? (e.key === 'ArrowRight' ? 0 : spec.n - 1) : Math.max(0, Math.min(spec.n - 1, cur + (e.key === 'ArrowRight' ? 1 : -1)));
          show(i);
        } else if (e.key === 'Home') { e.preventDefault(); show(0); } else if (e.key === 'End') { e.preventDefault(); show(spec.n - 1); } else if (e.key === 'Escape') hide();
      });
      svg.addEventListener('focus', () => { if (spec.focus !== undefined) show(spec.focus); });
    }
    new ResizeObserver(draw).observe(el);
    draw();
  }

  const t = (x, y, s, a = 'start', cls = '', extra = '') => `<text x="${x}" y="${y}" text-anchor="${a}"${cls ? ` class="${cls}"` : ''}${extra}>${esc(s)}</text>`;

  // ---------- five days: the spill score on its four bands, the range from the three rain forecasts, and rain
  function fiveDay(el, p, opts = {}) {
    const days = p.days || [];
    const none = S.level(p, 0) === S.NO_OVERFLOWS;
    const poor = days.some(d => d.by === 'rated poor');
    const pts = p.points || [];
    const range = i => { const m = (pts[i] && pts[i].members) || []; if (i === 0 || m.length < 2) return null; return [Math.min(...m) * 100, Math.max(...m) * 100]; };
    mount(el, W => {
      const narrow = W < 520;
      const L = narrow ? 4 : 8, R = narrow ? 70 : 92, T = 18;
      const sh = none ? 0 : (opts.tall ? 210 : narrow ? 150 : 170), gap = none ? 6 : 34, rh = narrow ? 58 : 66, lab = 40;
      const H = T + sh + gap + rh + lab;
      const cw = (W - L - R) / 5, x = i => L + cw * (i + .5);
      const y = v => T + (1 - v / 100) * sh;
      let s = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">`;
      if (!none) {
        // bands
        const cuts = [[0, 15, 'Low'], [15, 40, 'Moderate'], [40, 70, 'High'], [70, 100, 'Very high']];
        for (const [a, b, w] of cuts) {
          s += `<line class="${a ? 'cut' : 'ax'}" x1="${L}" x2="${W - R + 6}" y1="${y(a)}" y2="${y(a)}"/>`;
          s += t(W - R + 12, (y(a) + y(b)) / 2 + 4, w);
        }
        s += `<line class="grid" x1="${L}" x2="${W - R + 6}" y1="${y(100)}" y2="${y(100)}"/>`;
        // the issued score, joined
        const ok = days.map((d, i) => d.score != null && i < 5);
        let path = '';
        days.forEach((d, i) => { if (ok[i]) path += (path ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(d.score).toFixed(1); });
        s += `<path d="${path}" fill="none" stroke="${V('--ink-2')}" stroke-width="1.3" stroke-opacity=".55"/>`;
        days.forEach((d, i) => {
          const r = range(i);
          if (r) {
            const bw = Math.min(26, cw * .32);
            s += `<rect x="${x(i) - bw / 2}" y="${y(r[1])}" width="${bw}" height="${Math.max(2, y(r[0]) - y(r[1]))}" fill="${V('--fresh-soft')}" stroke="${V('--fresh')}" stroke-width="1" stroke-opacity=".7" rx="2"/>`;
          }
        });
        days.forEach((d, i) => {
          if (!ok[i]) return;
          const c = V(lvVar(d.level));
          s += `<g data-i="${i}"><circle cx="${x(i)}" cy="${y(d.score)}" r="7" fill="${c}" stroke="${V('--page')}" stroke-width="2.5"/>`;
          s += t(x(i), y(d.score) - 13, String(d.score), 'middle', '', ` style="fill:${V('--ink')};font-weight:600;font-size:13px"`) + '</g>';
        });
        if (poor) s += t(L + 2, T + 12, 'The poor rating sets the level here, not this score', 'start', '', ` style="fill:${V('--t-high')};font-weight:600"`);
      }
      // rain
      const ry = T + sh + gap;
      const maxR = Math.max(10, ...days.map(d => d.rain || 0));
      s += t(W - R + 12, ry + 12, 'Rain');
      s += t(W - R + 12, ry + 27, 'mm, 48 h');
      days.forEach((d, i) => {
        const bh = (d.rain || 0) / maxR * (rh - 16), bw = Math.min(34, cw * .42);
        s += `<rect x="${x(i) - bw / 2}" y="${ry + rh - bh}" width="${bw}" height="${Math.max(1, bh)}" fill="${V('--fresh')}" opacity=".85"/>`;
        s += t(x(i), ry + rh - bh - 5, d.rain == null ? '–' : (d.rain < 1 && d.rain > 0 ? '<1' : Math.round(d.rain)), 'middle', '', ` style="fill:${V('--ink-2')}"`);
      });
      s += `<line class="ax" x1="${L}" x2="${W - R + 6}" y1="${ry + rh}" y2="${ry + rh}"/>`;
      days.forEach((d, i) => {
        s += t(x(i), ry + rh + 18, S.dayShort(d.date), 'middle', '', ` style="fill:${V('--ink')};font-weight:600;font-size:12.5px"`);
        s += t(x(i), ry + rh + 33, window.A.fmtDateS(d.date), 'middle');
      });
      s += `<line class="xh" x1="0" x2="0" y1="${T - 8}" y2="${ry + rh}" style="display:none"/>`;
      s += `</svg>`;
      return {
        svg: s, n: days.length, x, y: i => none || days[i].score == null ? ry : y(days[i].score),
        tip: i => {
          const d = days[i], r = range(i), l = S.level(p, i);
          return `<b>${esc(i < 2 ? S.dayWord(d.date, true) : window.A.wd(d.date))}, ${esc(window.A.fmtDate(d.date))}</b><br>${esc(S.levelWord(l))}`
            + (none ? '' : `<br>Spill score ${d.score}${r ? `, range ${Math.round(r[0])} to ${Math.round(r[1])}` : i === 0 ? ', today uses live status' : ''}`)
            + `<br>Rain ${d.rain == null ? 'not known' : (Math.round(d.rain * 10) / 10) + ' mm'} in the 48 h to midday`;
        },
      };
    }, opts.label || `Five-day forecast for ${p.name}`);
  }

  // ---------- past levels since 1 November, as steps (like a sleep chart): one row per level, rain underneath
  function history(el, p) {
    const h = S.D.history[p.id] || [];
    mount(el, W => {
      const narrow = W < 520;
      const L = narrow ? 62 : 78, R = 6, T = 8, rowH = narrow ? 22 : 26, rows = 4, rh = 40;
      const sh = rowH * rows, H = T + sh + 14 + rh + 26;
      const n = h.length, cw = (W - L - R) / n, x = i => L + cw * (i + .5);
      const rowY = l => T + (rows - RANK[l]) * rowH + rowH / 2;
      let s = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">`;
      ['Very high', 'High', 'Moderate', 'Low'].forEach((w, k) => {
        const yy = T + k * rowH + rowH / 2;
        s += `<line class="grid" x1="${L}" x2="${W - R}" y1="${yy}" y2="${yy}"/>` + t(L - 8, yy + 4, w, 'end');
      });
      // connectors, then segments
      let prev = null;
      h.forEach((r, i) => {
        if (!r[1]) { prev = null; return; }
        const yy = rowY(r[1]);
        if (prev !== null && prev !== yy) s += `<line x1="${L + cw * i}" x2="${L + cw * i}" y1="${prev}" y2="${yy}" stroke="${V('--rule')}" stroke-width="1.2"/>`;
        prev = yy;
      });
      h.forEach((r, i) => {
        if (!r[1]) { s += `<line x1="${L + cw * i + 1}" x2="${L + cw * (i + 1) - 1}" y1="${T + sh - 2}" y2="${T + sh - 2}" stroke="${V('--l-unk')}" stroke-dasharray="2 2"/>`; return; }
        const yy = rowY(r[1]);
        s += `<rect data-i="${i}" x="${L + cw * i}" y="${yy - 5}" width="${Math.max(1, cw + .4)}" height="10" fill="${V(lvVar(r[1]))}"/>`;
      });
      const ry = T + sh + 14, maxR = Math.max(10, ...h.map(r => r[3] || 0));
      h.forEach((r, i) => { const bh = (r[3] || 0) / maxR * rh; s += `<rect x="${L + cw * i + cw * .18}" y="${ry + rh - bh}" width="${Math.max(1, cw * .64)}" height="${bh}" fill="${V('--fresh')}" opacity=".7"/>`; });
      s += `<line class="ax" x1="${L}" x2="${W - R}" y1="${ry + rh}" y2="${ry + rh}"/>` + t(L - 8, ry + rh - 4, 'Rain', 'end');
      h.forEach((r, i) => { const dd = +r[0].slice(8); if (dd === 1 || dd === 15) s += `<line class="ax" x1="${L + cw * i}" x2="${L + cw * i}" y1="${ry + rh}" y2="${ry + rh + 5}"/>` + t(L + cw * i, ry + rh + 19, window.A.fmtDateS(r[0]), i > n - 4 ? 'end' : 'start'); });
      s += `<line class="xh" x1="0" x2="0" y1="${T}" y2="${ry + rh}" style="display:none"/></svg>`;
      return {
        svg: s, n, x, focus: n - 1, y: i => h[i][1] ? rowY(h[i][1]) : T + sh,
        tip: i => { const r = h[i]; return `<b>${esc(S.F.wds.format(S.dateOf(r[0])))} ${esc(window.A.fmtDate(r[0]))}</b><br>${r[1] ? esc(S.levelWord(r[1])) + (r[2] != null ? `, spill score ${r[2]}` : '') : 'No level issued'}<br>Rain ${r[3] == null ? 'not known' : r[3] + ' mm'} in 48 h`; },
      };
    }, `Past levels at ${p.name} since 1 November`);
  }

  // ---------- lab samples: E. coli per 100 ml, a log scale, with the 900 line the estimate is about
  function samples(el, rows, p) {
    mount(el, W => {
      const L = 50, R = 10, T = 12, sh = 170, H = T + sh + 30;
      const t0 = Date.parse('2026-05-01'), t1 = Date.parse('2026-10-01');
      const x = d => L + (Date.parse(d) - t0) / (t1 - t0) * (W - L - R);
      const lg = v => Math.log10(Math.max(5, v));
      const y = v => T + (1 - (lg(v) - 1) / (4 - 1)) * sh;
      let s = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">`;
      for (const v of [10, 100, 1000, 10000]) s += `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/>` + t(L - 8, y(v) + 4, v.toLocaleString('en-GB'), 'end');
      s += `<line x1="${L}" x2="${W - R}" y1="${y(900)}" y2="${y(900)}" stroke="${V('--ink-2')}" stroke-dasharray="5 3" stroke-width="1.2"/>` + t(W - R, y(900) - 6, '900', 'end', '', ` style="fill:${V('--ink-2')};font-weight:600"`);
      ['2026-05-01', '2026-06-01', '2026-07-01', '2026-08-01', '2026-09-01'].forEach(d => { s += t(x(d), T + sh + 20, S.F.dms.format(S.dateOf(d)).replace(/^1 /, '')); });
      s += `<line class="ax" x1="${L}" x2="${W - R}" y1="${T + sh}" y2="${T + sh}"/>`;
      rows.forEach((r, i) => {
        const cx = x(r[0]), cy = y(r[1]);
        if (r[2] === '=') s += `<circle data-i="${i}" cx="${cx}" cy="${cy}" r="4.6" fill="${r[1] > 900 ? V('--l-vh') : V('--ink')}"/>`;
        else s += `<circle data-i="${i}" cx="${cx}" cy="${cy}" r="4.2" fill="${V('--page')}" stroke="${V('--ink-2')}" stroke-width="1.4"/><path d="M${cx} ${cy + (r[2] === '<' ? 6 : -6)}v${r[2] === '<' ? 6 : -6}" stroke="${V('--ink-2')}" stroke-width="1.3"/>`;
      });
      s += `<line class="xh" x1="0" x2="0" y1="${T}" y2="${T + sh}" style="display:none"/></svg>`;
      return {
        svg: s, n: rows.length, x: i => x(rows[i][0]), y: i => y(rows[i][1]), focus: rows.length - 1,
        tip: i => { const r = rows[i]; return `<b>Sample, ${esc(window.A.fmtDate(r[0]))}</b><br>${r[2] === '<' ? 'Below ' : r[2] === '>' ? 'Above ' : ''}${r[1].toLocaleString('en-GB')} E. coli per 100 ml${r[2] === '<' ? ' (the lab’s lowest count)' : ''}`; },
      };
    }, `Lab samples at ${p.name}, May to September 2026`);
  }

  // ---------- river level at the nearest gauge, with its typical range
  function hydro(el, g, p) {
    const rd = g.readings;
    mount(el, W => {
      const L = 46, R = 10, T = 12, sh = 160, H = T + sh + 30;
      const vals = rd.map(r => r[1]);
      const lo = Math.min(g.low, ...vals), hi = Math.max(g.high, ...vals);
      const pad = (hi - lo) * .08, y0 = Math.max(0, lo - pad), y1 = hi + pad;
      const x = i => L + i / (rd.length - 1) * (W - L - R), y = v => T + (1 - (v - y0) / (y1 - y0)) * sh;
      let s = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">`;
      s += `<rect x="${L}" y="${y(g.high)}" width="${W - L - R}" height="${y(g.low) - y(g.high)}" fill="${V('--fresh-soft')}" opacity=".55"/>`;
      s += t(L + 6, y(g.high) + 14, 'Typical range', 'start', '', ` style="fill:${V('--fresh')}"`);
      const span = y1 - y0, step = [0.02, 0.05, 0.1, 0.2, 0.25, 0.5, 1, 2].find(st => span / st <= 5) || 5;
      for (let v = Math.ceil(y0 / step) * step; v <= y1 + 1e-9; v += step) { s += `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/>` + t(L - 8, y(v) + 4, v.toFixed(step < .1 ? 2 : 1) + (v + step > y1 ? ' m' : ''), 'end'); }
      let d = ''; rd.forEach((r, i) => { d += (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(r[1]).toFixed(1); });
      s += `<path d="${d}" fill="none" stroke="${V('--fresh')}" stroke-width="2" stroke-linejoin="round"/>`;
      const li = rd.length - 1; s += `<circle cx="${x(li)}" cy="${y(rd[li][1])}" r="4" fill="${V('--fresh')}" stroke="${V('--page')}" stroke-width="2"/>`;
      rd.forEach((r, i) => { if (r[0].endsWith('T00:00') || i === 0) { const dd = r[0].slice(0, 10); s += `<line class="ax" x1="${x(i)}" x2="${x(i)}" y1="${T + sh}" y2="${T + sh + 5}"/>` + (+dd.slice(8) % 2 === 0 || W > 600 ? t(x(i), T + sh + 19, S.F.wds.format(S.dateOf(dd)) + ' ' + +dd.slice(8), 'start') : ''); } });
      s += `<line class="ax" x1="${L}" x2="${W - R}" y1="${T + sh}" y2="${T + sh}"/>`;
      s += `<line class="xh" x1="0" x2="0" y1="${T}" y2="${T + sh}" style="display:none"/></svg>`;
      return {
        svg: s, n: rd.length, x, y: i => y(rd[i][1]), focus: li,
        tip: i => { const r = rd[i], dt = new Date(r[0] + ':00Z'); return `<b>${esc(S.F.wds.format(dt))} ${esc(S.F.dms.format(dt))}, ${esc(S.clock(dt))}</b><br>${r[1].toFixed(2)} m at ${esc(g.station)}<br>Typical range ${g.low} to ${g.high} m`; },
      };
    }, `River level at ${g.station} gauge, 8 to 15 December`);
  }

  // ---------- the national readout: today's places by level, as one rule divided in proportion
  function distribution(c, total) {
    const parts = [['low', c.low], ['moderate', c.moderate], ['high', c.high], ['very high', c['very high']], [S.NO_OVERFLOWS, c.none], [null, c.unknown]];
    return `<div class="dist-bar" role="img" aria-label="${parts.map(([l, n]) => `${n} ${S.levelWord(l).toLowerCase()}`).join(', ')}">${parts.filter(x => x[1]).map(([l, n]) => `<span style="flex:${n};background:var(${lvVar(l)})${l === null ? ';background:repeating-linear-gradient(90deg,var(--l-unk) 0 2px,transparent 2px 4px)' : ''}" title="${esc(S.levelWord(l))}: ${n}"></span>`).join('')}</div>`;
  }

  window.AC = { mount, fiveDay, history, samples, hydro, distribution, lvVar };
})();
