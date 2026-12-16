/* SwimSignal, Prototype C: map first.
 * The map is the home page on every screen. A panel (wide screens) or a draggable sheet (phones) carries the answer,
 * and a five-day timeline re-colours the places day by day. Every sentence about a level is ../shared/model.js's.
 * Prototype only. */
(function () {
  'use strict';
  const SS = window.SS, D = SS.D;
  const $ = s => document.querySelector(s);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
  const isSheet = () => innerWidth < 900 && !(innerHeight < 500 && innerWidth >= 600);   // a phone held sideways gets a side panel
  const store = {
    get(k, d) { try { const v = localStorage.getItem(k); return v === null ? d : v; } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} },
  };

  // ---------------------------------------------------------------- levels, marks and words
  const MARK = { low: '#2f9e5f', moderate: '#d8980a', high: '#e2622b', 'very-high': '#c9302c', 'none-upstream': '#2c9f9a', unknown: '#8b969d' };
  const BARS = { low: 1, moderate: 2, high: 3, 'very-high': 4 };
  const GLYPH_INK = '#0b1620';
  const keyOf = l => SS.KEY(l);
  const lvClass = l => 'lv lv-' + keyOf(l);
  const official = p => !!(p.official && p.official.restricts);
  const word = l => SS.levelWord(l);

  // The glyph: a disc in the level's colour carrying one to four bars (the level as a count, readable without colour),
  // a ring for "no monitored overflow upstream", a dash for no forecast, and a diamond with "!" for official advice.
  function svgGlyph(l, size = 22, p = null) {
    const k = keyOf(l), r = 10, c = MARK[k];
    let inner = '';
    if (p && official(p)) {
      return `<svg class="g" width="${size}" height="${size}" viewBox="-12 -12 24 24" aria-hidden="true"><path d="M0 -11.5 11.5 0 0 11.5 -11.5 0Z" fill="${MARK['very-high']}" stroke="var(--panel)" stroke-width="1.2"/><rect x="-1.3" y="-6" width="2.6" height="7" rx="1" fill="#fff"/><circle cx="0" cy="4.2" r="1.5" fill="#fff"/></svg>`;
    }
    if (BARS[k]) {
      const bw = 2.3, gap = 1.25, x0 = -(4 * bw + 3 * gap) / 2, base = 4.6;
      for (let i = 0; i < 4; i++) {
        const h = 3.4 + i * 2.1;
        inner += `<rect x="${(x0 + i * (bw + gap)).toFixed(2)}" y="${(base - h).toFixed(2)}" width="${bw}" height="${h.toFixed(2)}" rx=".6" fill="${GLYPH_INK}" opacity="${i < BARS[k] ? 1 : .26}"/>`;
      }
    } else if (k === 'none-upstream') inner = `<circle r="4.3" fill="none" stroke="${GLYPH_INK}" stroke-width="1.9"/>`;
    else inner = `<rect x="-5" y="-1.1" width="10" height="2.2" rx="1" fill="${GLYPH_INK}"/>`;
    return `<svg class="g" width="${size}" height="${size}" viewBox="-11 -11 22 22" aria-hidden="true"><circle r="${r}" fill="${c}"/>${inner}</svg>`;
  }
  function canvasGlyph(ctx, l, x, y, r, p, ringCol) {
    const k = keyOf(l);
    ctx.save(); ctx.translate(x, y);
    if (p && official(p)) {
      const d = r * 1.22;
      ctx.beginPath(); ctx.moveTo(0, -d); ctx.lineTo(d, 0); ctx.lineTo(0, d); ctx.lineTo(-d, 0); ctx.closePath();
      ctx.fillStyle = MARK['very-high']; ctx.fill(); ctx.lineWidth = 2; ctx.strokeStyle = ringCol; ctx.stroke();
      ctx.fillStyle = '#fff'; const s = r / 10;
      ctx.fillRect(-1.3 * s, -6 * s, 2.6 * s, 7 * s); ctx.beginPath(); ctx.arc(0, 4.2 * s, 1.5 * s, 0, 7); ctx.fill();
      ctx.restore(); return;
    }
    ctx.beginPath(); ctx.arc(0, 0, r + 1.6, 0, 7); ctx.fillStyle = ringCol; ctx.fill();
    ctx.beginPath(); ctx.arc(0, 0, r, 0, 7); ctx.fillStyle = MARK[k]; ctx.fill();
    const s = r / 10;
    ctx.fillStyle = GLYPH_INK; ctx.strokeStyle = GLYPH_INK;
    if (BARS[k]) {
      const bw = 2.3 * s, gap = 1.25 * s, x0 = -(4 * bw + 3 * gap) / 2, base = 4.6 * s;
      for (let i = 0; i < 4; i++) {
        const h = (3.4 + i * 2.1) * s;
        ctx.globalAlpha = i < BARS[k] ? 1 : 0.26;
        ctx.fillRect(x0 + i * (bw + gap), base - h, bw, h);
      }
      ctx.globalAlpha = 1;
    } else if (k === 'none-upstream') { ctx.lineWidth = 1.9 * s; ctx.beginPath(); ctx.arc(0, 0, 4.3 * s, 0, 7); ctx.stroke(); }
    else ctx.fillRect(-5 * s, -1.1 * s, 10 * s, 2.2 * s);
    ctx.restore();
  }
  // An overflow's live status: shape first, colour second (the key says so).
  const OVF = {
    1: { word: 'Discharging now', col: '#ff5a3c', dcol: '#c9302c' },
    2: { word: 'Stopped within 48 hours', col: '#e9a23b', dcol: '#9a6a12' },
    3: { word: 'No current reading', col: '#93a2ab', dcol: '#7d8a92' },
    0: { word: 'Not discharging at the last poll', col: '#5d7b8a', dcol: '#8fa2ad' },
  };
  function ovfSvg(code, size = 16) {
    const c = night() ? OVF[code].col : OVF[code].dcol;
    const body = code === 1 ? `<circle r="3.6" fill="${c}"/><circle r="6.6" fill="none" stroke="${c}" stroke-width="1.5"/>`
      : code === 2 ? `<circle r="4.6" fill="none" stroke="${c}" stroke-width="2"/>`
      : code === 3 ? `<path d="M-4 -4 4 4M4 -4 -4 4" stroke="${c}" stroke-width="2" stroke-linecap="round"/>`
      : `<circle r="2.6" fill="${c}"/>`;
    return `<svg class="g" width="${size}" height="${size}" viewBox="-8 -8 16 16" aria-hidden="true">${body}</svg>`;
  }
  function ovfCanvas(ctx, code, x, y, s, col) {
    ctx.strokeStyle = col; ctx.fillStyle = col;
    if (code === 1) {
      ctx.beginPath(); ctx.arc(x, y, 3.6 * s, 0, 7); ctx.fill();
      ctx.lineWidth = 1.5 * s; ctx.beginPath(); ctx.arc(x, y, 6.6 * s, 0, 7); ctx.stroke();
    } else if (code === 2) { ctx.lineWidth = 1.8 * s; ctx.beginPath(); ctx.arc(x, y, 4.4 * s, 0, 7); ctx.stroke(); }
    else if (code === 3) { ctx.lineWidth = 1.7 * s; ctx.beginPath(); ctx.moveTo(x - 3.6 * s, y - 3.6 * s); ctx.lineTo(x + 3.6 * s, y + 3.6 * s); ctx.moveTo(x + 3.6 * s, y - 3.6 * s); ctx.lineTo(x - 3.6 * s, y + 3.6 * s); ctx.stroke(); }
    else { ctx.beginPath(); ctx.arc(x, y, 2 * s, 0, 7); ctx.fill(); }
  }
  // A contributor's status code from its own fields, as make_data.py codes the map's points.
  function cStatus(o) {
    if (o.st === -1 || o.down) return 3;
    if (o.st === 1) return 1;
    if (o.le && (SS.ISSUED - new Date(o.le.replace(' ', 'T') + 'Z')) < 48 * 3600e3) return 2;
    return 0;
  }
  const fmtStamp = s => {
    if (!s) return '';
    const d = new Date(s.replace(' ', 'T') + 'Z');
    const today = SS.iso(SS.ISSUED) === s.slice(0, 10);
    return (today ? 'today ' : SS.F.dms.format(d) + (s.slice(0, 4) !== '2026' ? ' ' + s.slice(0, 4) : '') + ', ') + SS.clock(d);
  };
  function cStatusLine(o) {
    const c = cStatus(o);
    if (c === 1) return `Discharging since ${fmtStamp(o.ls)}`;
    if (c === 2) return `Stopped ${fmtStamp(o.le)}`;
    if (c === 3) return 'No current reading: could be spilling unseen';
    return o.le ? `Not discharging; last spill ended ${fmtStamp(o.le)}` : 'Not discharging at the last poll';
  }

  const shortName = p => {
    const parts = p.name.split(',').map(s => s.trim());
    if (parts.length > 1 && /^(River|Afon) /.test(parts[0])) return parts[1];
    return parts[0];
  };
  const fullDate = iso => SS.F.wd.format(SS.dateOf(iso)) + ' ' + SS.F.dm.format(SS.dateOf(iso));
  const dayName = (i, cap = true) => SS.dayWord(SS.dates[i], cap);
  const certainty = i => i === 0 ? 'Today: modelled now, with the live monitors' : i === 1 ? 'Tomorrow: the most certain forecast day' : 'Days 3 to 5 are less certain than tomorrow';
  const sinceFix = t => t && t.replace('since on ', 'since ');   // model.js composes "since on Monday" (see NOTES)

  // ---------------------------------------------------------------- state
  const S = {
    route: '', id: null, day: 0, theme: document.documentElement.dataset.theme || 'night',
    layers: { places: true, overflows: false, path: true, rain: false, gauges: false },
    snap: 'half', playing: null, me: null, hoverOvf: null, lastRoute: '', lab: { t: 0, playing: null },
  };
  const q = new URLSearchParams(location.search);
  if (q.get('layers')) for (const l of q.get('layers').split(',')) if (l in S.layers) S.layers[l] = true;
  if (q.has('labt')) S.lab.t = +q.get('labt');
  if (q.has('day')) S.day = Math.max(0, Math.min(4, +q.get('day') || 0));
  const night = () => S.theme === 'night';

  // ---------------------------------------------------------------- map styles
  const NIGHT = {
    sea: '#071019', land: '#0f1f2a', landEdge: '#1d3644', lake: '#123a4c', lakeEdge: '#2a6278',
    river: ['#63d0e6', '#3e9fbd', '#2a6f87'], riverGlow: ['rgba(80,200,230,.16)', 'rgba(70,170,210,.08)', null], glowW: 5,
    riverW: [1.7, 1.05, 0.7], showR2: 7.0, showR3: 8.8,
    pathColor: '#b8fff2', pathGlow: 'rgba(120,255,230,.22)', pathWidth: 3,
    ring: '#071019', halo: 'rgba(7,16,25,.92)', label: '#eaf2f4', labelMuted: '#a9bcc5', rain: '#7cc0ff', accent: '#5cc8bb', lab: '#f0a35e',
  };
  const DAY = {
    sea: '#d9e4e8', land: '#f6f3ec', landEdge: '#d3d2c9', lake: '#b9d3de', lakeEdge: '#8fb6c6',
    river: ['#2b7fae', '#4f97c0', '#86b6cf'], riverGlow: null,
    riverW: [1.7, 1.05, 0.7], showR2: 7.0, showR3: 8.8,
    pathColor: '#0b6e78', pathGlow: 'rgba(11,110,120,.16)', pathWidth: 3.2,
    ring: '#ffffff', halo: 'rgba(246,243,236,.94)', label: '#13222c', labelMuted: '#4f5f68', rain: '#2a6fb8', accent: '#0b6e78', lab: '#a65a14',
  };
  const base = () => night() ? NIGHT : DAY;

  const labels = [];   // label boxes placed this frame, to skip overlaps
  function placeVisible(p) {
    if (S.route === 'lab') return p.id === 'wharfe-burnsall';
    return S.layers.places || p.id === S.id;
  }
  const mapStyle = () => {
    const b = base();
    return Object.assign({}, b, {
      overflow: { 1: OVF[1].col, 2: OVF[2].col, 3: OVF[3].col, 0: OVF[0].col },
      clusterPx: st => st.z < 6 ? 46 : st.z < 6.6 ? 38 : 30, clusterUntil: 7.0,
      drawPlace(ctx, p, sx, sy, st, sel, hov) {
        if (!placeVisible(p)) return;
        if (S.route === 'lab') {
          ctx.lineWidth = 3; ctx.strokeStyle = b.label; ctx.beginPath(); ctx.arc(sx, sy, 8, 0, 7); ctx.stroke();
          return;
        }
        const r = st.z < 6.5 ? 7 : st.z < 8.5 ? 9 : 10.5;
        if (sel) {
          ctx.beginPath(); ctx.arc(sx, sy, r + 9, 0, 7); ctx.fillStyle = night() ? 'rgba(92,200,187,.18)' : 'rgba(11,110,120,.14)'; ctx.fill();
          ctx.lineWidth = 2; ctx.strokeStyle = b.accent; ctx.stroke();
        } else if (hov) { ctx.beginPath(); ctx.arc(sx, sy, r + 5, 0, 7); ctx.fillStyle = night() ? 'rgba(255,255,255,.14)' : 'rgba(0,0,0,.08)'; ctx.fill(); }
        canvasGlyph(ctx, SS.level(p, st.day), sx, sy, sel ? r + 2 : r, p, b.ring);
      },
      drawCluster(ctx, ps, sx, sy, st) {
        if (S.route === 'lab' || !S.layers.places) return;
        const n = ps.length, r = 11 + Math.min(7, n / 2.5);
        const counts = {};
        for (const p of ps) { const k = official(p) ? 'official' : keyOf(SS.level(p, st.day)); counts[k] = (counts[k] || 0) + 1; }
        ctx.beginPath(); ctx.arc(sx, sy, r + 1.5, 0, 7); ctx.fillStyle = b.ring; ctx.fill();
        ctx.beginPath(); ctx.arc(sx, sy, r - 3.5, 0, 7); ctx.fillStyle = night() ? '#132836' : '#ffffff'; ctx.fill();
        let a = -Math.PI / 2;
        for (const k of ['very-high', 'official', 'high', 'moderate', 'low', 'none-upstream', 'unknown']) {
          if (!counts[k]) continue;
          const da = counts[k] / n * Math.PI * 2;
          ctx.beginPath(); ctx.arc(sx, sy, r - 1.5, a + 0.05, a + da - 0.05); ctx.lineWidth = 4;
          ctx.strokeStyle = k === 'official' ? MARK['very-high'] : MARK[k]; ctx.stroke(); a += da;
        }
        ctx.fillStyle = b.label; ctx.font = `650 ${n > 9 ? 12 : 13}px 'Instrument Sans'`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
        ctx.fillText(n, sx, sy + 0.5);
      },
      drawRain(ctx, st, toScreen, mx, my) {
        if (S.route === 'lab') return;
        const k = Math.max(0.55, Math.min(1.2, (st.z - 4.5) / 3));
        ctx.font = `600 11px 'Instrument Sans'`; ctx.textAlign = 'center'; ctx.textBaseline = 'top';
        for (const p of D.places) {
          const d = (p.days || [])[st.day]; if (!d || d.rain == null) continue;
          const [x, y] = toScreen(mx(p.lon), my(p.lat));
          if (x < -60 || y < -60 || x > st.w + 60 || y > st.h + 60) continue;
          const rr = (6 + Math.sqrt(d.rain) * 4.2) * k;
          ctx.beginPath(); ctx.arc(x, y, rr, 0, 7);
          ctx.fillStyle = night() ? 'rgba(124,192,255,.13)' : 'rgba(42,111,184,.10)'; ctx.fill();
          ctx.lineWidth = 1.2; ctx.strokeStyle = b.rain; ctx.globalAlpha = .75; ctx.stroke(); ctx.globalAlpha = 1;

        }
      },
      drawOverflows(ctx, byCode, st, toScreen, v) {
        if (S.route === 'lab') return;
        const s = Math.max(0.55, Math.min(1.15, (st.z - 4.6) / 4));
        const pad = 0.002;
        for (const code of [0, 3, 2, 1]) {
          if (code === 0 && st.z < 8.6) continue;
          const col = night() ? OVF[code].col : OVF[code].dcol;
          ctx.globalAlpha = code === 0 ? 0.55 : 1;
          for (const o of byCode[code]) {
            if (o.x < v[0] - pad || o.x > v[2] + pad || o.y < v[1] - pad || o.y > v[3] + pad) continue;
            const [x, y] = toScreen(o.x, o.y);
            ovfCanvas(ctx, code, x, y, s, col);
          }
        }
        ctx.globalAlpha = 1;
      },
      drawOverlay(ctx, st, toScreen, mx, my) {
        const p = SS.byId[S.id];
        // river-level gauges, marked beside the place they serve (the gauge itself is the stated distance away)
        if (S.layers.gauges && S.route !== 'lab') {
          for (const id in window.SS_LEVELS) {
            const g = window.SS_LEVELS[id], pl = SS.byId[id]; if (!pl) continue;
            const [x0, y0] = toScreen(mx(pl.lon), my(pl.lat)); const x = x0 + 18, y = y0 - 16;
            if (x < -40 || y < -40 || x > st.w + 40 || y > st.h + 40) continue;
            ctx.fillStyle = b.ring; ctx.fillRect(x - 6, y - 9, 12, 18);
            ctx.lineWidth = 1.6; ctx.strokeStyle = b.rain; ctx.strokeRect(x - 5, y - 8, 10, 16);
            const last = g.readings[g.readings.length - 1][1], f = Math.max(0, Math.min(1, (last - 0) / (g.high * 1.2)));
            ctx.fillStyle = b.rain; ctx.fillRect(x - 3.5, y + 6.5 - 13 * f, 7, 13 * f);
            if (st.z >= 7.5) placeLabel(ctx, x + 10, y, `${g.station} gauge, ${g.km} km away`, `${last.toFixed(2)} m`, b.labelMuted, b, b.rain, 11);
          }
        }
        // where "nearest the centre" measures from, on the overview routes
        if ((S.route === 'home' || S.route === 'map') && st.layers) {
          const c = m.visibleCenter ? m.project(...m.visibleCenter()) : null;
          if (c) {
            ctx.strokeStyle = night() ? 'rgba(234,242,244,.55)' : 'rgba(19,34,44,.45)'; ctx.lineWidth = 1.4;
            ctx.beginPath(); ctx.moveTo(c[0] - 11, c[1]); ctx.lineTo(c[0] - 4, c[1]); ctx.moveTo(c[0] + 4, c[1]); ctx.lineTo(c[0] + 11, c[1]);
            ctx.moveTo(c[0], c[1] - 11); ctx.lineTo(c[0], c[1] - 4); ctx.moveTo(c[0], c[1] + 4); ctx.lineTo(c[0], c[1] + 11); ctx.stroke();
          }
        }
        if (S.me) {
          const [x, y] = toScreen(mx(S.me.lon), my(S.me.lat));
          ctx.beginPath(); ctx.arc(x, y, 7, 0, 7); ctx.fillStyle = '#4c8dff'; ctx.fill(); ctx.lineWidth = 2.5; ctx.strokeStyle = '#fff'; ctx.stroke();
        }
        if (S.route === 'lab') drawLab(ctx, st, toScreen, mx, my);
      },
      drawTop(ctx, st, toScreen, mx, my) {
        const p = SS.byId[S.id];
        // the selected place's upstream overflows, with live status, on place pages
        if (p && (S.route === 'place' || S.route === 'days')) {
          const cs = D.contributors[p.id] || [];
          const s = Math.max(0.8, Math.min(1.35, (st.z - 5) / 4));
          for (const o of cs.slice().sort((a2, c2) => (cStatus(a2) === 1) - (cStatus(c2) === 1))) {
            const [x, y] = toScreen(mx(o.lon), my(o.lat));
            const code = cStatus(o);
            if (code !== 0) { ctx.beginPath(); ctx.arc(x, y, 9 * s, 0, 7); ctx.fillStyle = night() ? 'rgba(7,16,25,.75)' : 'rgba(255,255,255,.85)'; ctx.fill(); }
            ovfCanvas(ctx, code, x, y, s * 1.15, night() ? OVF[code].col : OVF[code].dcol);
            if (S.hoverOvf === o.id) { ctx.lineWidth = 2; ctx.strokeStyle = b.accent; ctx.beginPath(); ctx.arc(x, y, 12 * s, 0, 7); ctx.stroke(); }
          }
          // labels for the overflows that matter most (the discharging ones first), when zoomed in
          if (st.z >= 9.6) {
            const seen = new Set();
            const sorted = cs.filter(o => cStatus(o) !== 1).sort((a, c) => c.w - a.w).slice(0, 6);
            for (const o of sorted) {
              if (seen.has(o.name)) continue; seen.add(o.name);
              const [x, y] = toScreen(mx(o.lon), my(o.lat));
              const t = SS.plainName(o.name).replace(/ storm overflow$/, '').replace(/ overflow$/, ''), sub = cStatus(o) === 1 ? 'discharging' : '';
              placeLabel(ctx, x + 13, y, t, sub, b.labelMuted, b, sub ? (night() ? OVF[1].col : OVF[1].dcol) : b.labelMuted, 11.5, false);
            }
          }
        }
      },
      drawLabels(ctx, drawn, st) {
        labels.length = 0;
        if (S.route === 'lab' || !S.layers.places) {
          if (S.route === 'lab') { const p = SS.byId['wharfe-burnsall']; const [x, y] = m.project(p.lon, p.lat); placeLabel(ctx, x + 14, y, 'Burnsall', 'swim place', b.label, b, b.labelMuted, 13); }
          return;
        }
        // the discharging overflows upstream of the open place are labelled first, so nothing hides them
        const sp = SS.byId[S.id];
        if (sp && (S.route === 'place' || S.route === 'days') && st.z >= 8.5) {
          for (const o of D.contributors[sp.id] || []) {
            if (cStatus(o) !== 1) continue;
            const [x, y] = m.project(o.lon, o.lat);
            placeLabel(ctx, x + 13, y, SS.plainName(o.name).replace(/ storm overflow$/, '').replace(/ overflow$/, ''), 'discharging now', b.label, b, night() ? OVF[1].col : OVF[1].dcol, 12, true);
          }
        }
        const items = drawn.filter(d => d.p).sort((a, c) => (c.p.id === S.id) - (a.p.id === S.id) || (c.p.id === st.hover) - (a.p.id === st.hover) || SS.rankOf(c.p, st.day) - SS.rankOf(a.p, st.day));
        for (const d of items) {
          const sel = d.p.id === S.id || d.p.id === st.hover;
          if (st.z < 7.6 && !sel) continue;
          const l = SS.level(d.p, st.day);
          const sub = official(d.p) ? 'Advice against bathing' : SS.levelShort(l);
          const r = st.z < 8.5 ? 9 : 10.5;
          placeLabel(ctx, d.sx + r + 6, d.sy, shortName(d.p), sub, b.label, b, levelCanvasText(official(d.p) ? 'very high' : l), sel ? 14 : 12.5, sel);
        }
        // rain totals under their rings, only where they fit
        if (S.layers.rain && st.z >= 6.8) {
          ctx.font = `600 11px 'Instrument Sans'`; ctx.textAlign = 'center'; ctx.textBaseline = 'top';
          for (const d of items) {
            const dd = (d.p.days || [])[st.day]; if (!dd || dd.rain == null) continue;
            const t = `${Math.round(dd.rain)} mm`, w = ctx.measureText(t).width, yy = d.sy + 13;
            const bx = [d.sx - w / 2 - 2, yy - 1, d.sx + w / 2 + 2, yy + 13];
            if (labels.some(o => !(bx[2] < o[0] || bx[0] > o[2] || bx[3] < o[1] || bx[1] > o[3]))) continue;
            labels.push(bx); ctx.textAlign = 'center'; ctx.textBaseline = 'top'; haloText(ctx, t, d.sx, yy, b.rain, b.halo);
          }
        }
      },
    });
  };
  function levelCanvasText(l) {
    const v = getComputedStyle(document.documentElement);
    return v.getPropertyValue('--t-' + ({ low: 'low', moderate: 'mod', high: 'high', 'very-high': 'vh', 'none-upstream': 'none', unknown: 'unk' })[keyOf(l)]).trim();
  }
  function haloText(ctx, t, x, y, col, halo) {
    ctx.lineJoin = 'round'; ctx.lineWidth = 3.5; ctx.strokeStyle = halo; ctx.strokeText(t, x, y); ctx.fillStyle = col; ctx.fillText(t, x, y);
  }
  function placeLabel(ctx, x, y, t, sub, col, b, subCol, size, force) {
    ctx.font = `620 ${size}px 'Instrument Sans'`; const w1 = ctx.measureText(t).width;
    ctx.font = `560 ${size - 1}px 'Instrument Sans'`; const w2 = sub ? ctx.measureText(sub).width : 0;
    const w = Math.max(w1, w2), h = sub ? size * 2.3 : size * 1.3;
    const hits = bx => labels.some(o => !(bx[2] < o[0] || bx[0] > o[2] || bx[3] < o[1] || bx[1] > o[3]));
    let box = [x - 2, y - h / 2 - 1, x + w + 2, y + h / 2 + 1];
    if (hits(box)) {
      // try the other side of the mark before giving up (or overlapping, when the label must show)
      const xl = x - 28 - w, left = [xl - 2, box[1], xl + w + 2, box[3]];
      if (!hits(left)) { box = left; x = xl; } else if (!force) return false;
    }
    labels.push(box);
    ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
    ctx.font = `620 ${size}px 'Instrument Sans'`;
    haloText(ctx, t, x, sub ? y - size * 0.58 : y, col, b.halo);
    if (sub) { ctx.font = `560 ${size - 1}px 'Instrument Sans'`; haloText(ctx, sub, x, y + size * 0.62, subCol, b.halo); }
    return true;
  }

  // ---------------------------------------------------------------- the map
  const m = SSMap.create($('#map'), {
    style: mapStyle(), places: D.places, center: [-2.4, 54.0], zoom: 5.4, minZoom: 4.8, maxZoom: 13,
    label: 'Map of swim places coloured by pollution risk for the chosen day. The panel lists the same places in words.',
    onPick(p) { if (p && S.route !== 'lab') go('#/place/' + p.id); },
    onHover(p, x, y) {
      const tip = $('#tip');
      if (!p || isSheet() || S.route === 'lab') { tip.hidden = true; return; }
      const l = SS.level(p, S.day);
      tip.innerHTML = `<b>${esc(p.name)}</b><br><span class="${lvClass(l)}">${esc(official(p) ? 'Environment Agency advises against bathing' : word(l))}</span> <span class="muted">${esc(dayName(S.day, false))}</span>`;
      const r = $('#map').getBoundingClientRect();
      tip.style.left = (r.left + x + 16) + 'px'; tip.style.top = (r.top + y + 12) + 'px'; tip.hidden = false;
    },
    onDraw() { scheduleNearest(); },
  });
  m.setDay(S.day);
  document.fonts && document.fonts.ready.then(() => m.draw());

  // ---------------------------------------------------------------- routes
  function parse() {
    const h = location.hash.replace(/^#\/?/, '');
    const parts = h.split('/').filter(Boolean);
    if (parts[0] === 'place' && SS.byId[parts[1]]) return { route: parts[2] === 'days' ? 'days' : 'place', id: parts[1] };
    if (parts[0] === 'you') return { route: 'you' };
    if (parts[0] === 'map') return { route: 'map' };
    if (parts[0] === 'lab') return { route: 'lab', id: 'wharfe-burnsall' };
    return { route: 'home' };
  }
  const go = h => { if (location.hash !== h) location.hash = h; else render(); };
  addEventListener('hashchange', () => render());

  function render() {
    const r = parse(), prev = S.route + ':' + S.id, changed = prev !== r.route + ':' + (r.id || null);
    S.route = r.route; S.id = r.id || null;
    document.body.dataset.route = S.route;
    if (S.route !== 'lab') stopLab();
    document.querySelectorAll('[data-nav]').forEach(a => a.toggleAttribute('aria-current', false));
    const nav = document.querySelector(`[data-nav="${S.route}"]`); if (nav) nav.setAttribute('aria-current', 'page');
    const v = $('#view');
    const keep = changed ? 0 : v.scrollTop;
    v.innerHTML = ({ home: viewHome, you: viewYou, map: viewMap, place: viewPlace, days: viewDays, lab: viewLab })[S.route]();
    v.scrollTop = keep;
    document.title = S.route === 'place' || S.route === 'days' ? `${SS.byId[S.id].name}: pollution risk forecast · SwimSignal` : S.route === 'lab' ? 'Research Lab · SwimSignal' : S.route === 'you' ? 'Your places · SwimSignal' : 'SwimSignal · pollution risk forecasts for swim spots';
    renderTimeline();
    renderLayers();
    renderStale();
    if (changed) {
      S.hoverOvf = null;
      m.select(S.id);
      const pth = S.id && D.paths[S.id] && D.paths[S.id].length ? D.paths[S.id] : null;
      m.setLayers({ path: S.layers.path && (S.route === 'place' || S.route === 'days' || S.route === 'lab') ? pth : null, overflows: S.layers.overflows && S.route !== 'lab', rain: S.layers.rain });
      const want = q.get('sheet');
      setSnap(want && !S.lastRoute ? want : defaultSnap(), false);
      frame();
      if (changed && S.lastRoute) v.focus({ preventScroll: true });
      S.lastRoute = S.route;
      if (S.route === 'lab') startLab();
    }
    updateNearest();
  }
  function defaultSnap() {
    if (S.route === 'days' || S.route === 'lab') return 'full';
    if (S.route === 'map') return 'peek';
    if (S.route === 'home') return introOpen() ? 'half' : 'peek';
    return 'half';
  }
  // Move the camera for a route: the place, the saved places, or the whole map.
  function frame() {
    applyInsets();
    const p = SS.byId[S.id];
    if (S.route === 'place' || S.route === 'days') {
      const cs = (D.contributors[p.id] || []).filter(o => o.w >= 0.05);
      const pts = [p, ...cs].map(o => ({ lon: o.lon, lat: o.lat }));
      if (pts.length > 1) m.fit(pts, isSheet() ? 40 : 90, 11.2); else m.flyTo(p.lon, p.lat, 10.5);
    } else if (S.route === 'you') {
      const ps = SS.demoSaved().map(id => SS.byId[id]);
      m.fit(ps, isSheet() ? 50 : 110, 10);
    } else if (S.route === 'lab') {
      const r = labRoute(); if (r) m.fit(r.pts.map(([lon, lat]) => ({ lon, lat })), isSheet() ? 30 : 90, 13);
    } else if (q.has('lon') && !S.framedOnce) {
      m.flyTo(+q.get('lon'), +q.get('lat'), +q.get('z') || 8, 0);
    } else if (!S.framedOnce) {
      // the first view: every place, framed in the part of the map the panel or sheet leaves visible
      m.fit(D.places.filter(p => p.lat > 50), isSheet() ? 24 : 40, 7);
    }
    S.framedOnce = true;
  }

  // ---------------------------------------------------------------- shared view parts
  const icon = {
    chev: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m9 5 7 7-7 7"/></svg>',
    back: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m15 5-7 7 7 7"/></svg>',
    close: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>',
    centre: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v5M12 16v5M3 12h5M16 12h5"/></svg>',
    star: f => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3.5h12v17l-6-4.2-6 4.2v-17Z" ${f ? 'fill="currentColor"' : ''}/></svg>`,
    play: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4.5v15l12.5-7.5L7 4.5Z"/></svg>',
    pause: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="4.5" width="4" height="15" rx="1"/><rect x="14" y="4.5" width="4" height="15" rx="1"/></svg>',
  };
  function issuedBits(withStale = true) {
    const stale = withStale && SS.isStale();
    return `<div class="fresh"><span>Forecast <b>${esc(SS.issuedLine())}</b></span><span>Live monitors polled ${esc(SS.clock(new Date(D.overflows_at.replace(' ', 'T'))))}</span></div>`
      + (stale ? `<p class="stalebar" role="status"><b>This forecast is ${Math.round(SS.staleHours())} hours old.</b> No newer forecast has been issued since then, so levels and live status may have changed.</p>` : '');
  }
  function placeRow(p, i = S.day, extra = '') {
    const l = SS.level(p, i);
    const lw = official(p) ? '<span class="lv lv-very-high">Advice against bathing</span>' : `<span class="${lvClass(l)}">${esc(word(l))}</span>`;
    return `<li><a class="prow" href="#/place/${p.id}" data-pid="${p.id}">${svgGlyph(l, 24, p)}<span class="nm">${esc(p.name)}</span>${extra}<span class="meta">${lw}</span></a></li>`;
  }
  const searchNorm = s => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/['’]/g, '');

  // In view: the places inside the visible map, lowest risk first (the swimmer's order), as the live list sorts.
  function inView() {
    const [w, s, e, n] = m.visibleBounds();
    return D.places.filter(p => p.lon >= w && p.lon <= e && p.lat >= s && p.lat <= n);
  }
  function nearestTo(c) {
    let best = null, bd = 1e9;
    for (const p of D.places) { const d = SS.distanceKm({ lat: c[1], lon: c[0] }, p); if (d < bd) { bd = d; best = p; } }
    return { p: best, km: bd };
  }
  function nearestBlock() {
    const from = S.me ? [S.me.lon, S.me.lat] : m.visibleCenter();
    const { p, km } = nearestTo(from);
    const l = SS.level(p, S.day);
    const lw = official(p) ? 'Environment Agency advises against bathing' : SS.headline(p, S.day);
    return `<div class="eyebrow">${S.me ? 'Nearest to you' : icon.centre + 'Nearest the centre of the map'} · ${esc(SS.miles(km))}${S.me ? ' away' : ''}</div>
      <a class="card" href="#/place/${p.id}">${svgGlyph(l, 30, p)}<span class="nm">${esc(p.name)}</span><span class="chev">${icon.chev}</span>
      <span class="lvl"><span class="${official(p) ? 'lv lv-very-high' : lvClass(l)}">${esc(lw)}</span> <span class="muted">${esc(dayName(S.day, false))}</span></span></a>
      <p class="act">${esc(SS.action(p, S.day))}</p>`;
  }
  let nearT = null;
  function scheduleNearest() { if (S.route !== 'home' && S.route !== 'map') return; clearTimeout(nearT); nearT = setTimeout(updateNearest, 120); }
  function updateNearest() {
    const el = document.getElementById('nearest'); if (el) el.innerHTML = nearestBlock();
    const iv = document.getElementById('inview'); if (iv) iv.innerHTML = inViewBlock();
  }
  function inViewBlock() {
    const ps = inView().sort((a, b) => SS.rankOf(a, S.day) - SS.rankOf(b, S.day) || a.name.localeCompare(b.name));
    if (!ps.length) return `<h2>In view</h2><p class="sub" style="margin-top:6px">No swim place in this part of the map. Zoom out or search.</p>`;
    const n = ps.length, show = ps.slice(0, 8);
    return `<div class="between"><h2>In view, lowest risk first</h2><span class="sub">${n} place${n === 1 ? '' : 's'}</span></div>
      <ul class="plist" style="margin-top:6px">${show.map(p => placeRow(p)).join('')}</ul>
      ${n > 8 ? `<p class="sub small" style="margin-top:6px">${n - 8} more in view: zoom in or search to reach them.</p>` : ''}`;
  }

  // ---------------------------------------------------------------- #/ first visit
  const introOpen = () => store.get('ss-c-intro', '') !== 'done';
  function bestDayLine() {
    const cs = SS.dates.map((d, i) => SS.counts(i).low);
    const max = Math.max(...cs), i = cs.indexOf(max);
    return `Most places at low risk this week: <b>${esc(dayName(i, false).replace(/^on /, ''))}</b>, ${max} of ${D.places.length}.`;
  }
  function viewHome() {
    const intro = introOpen() ? `
      <section class="blk intro" aria-labelledby="ih">
        <div class="intro-top"><h1 id="ih">Sewage pollution risk at ${D.places.length} swim places, for the next five days.</h1>
          <button class="x" data-act="intro-close" aria-label="Close the introduction">${icon.close}</button></div>
        <ul class="lines">
          <li><svg viewBox="0 0 24 24"><path d="M3 17c3-4 5 2 9-2s6 2 9-2"/><circle cx="17" cy="7" r="2.2"/></svg><span><b>Each mark is a river or lake</b> at its level for the day picked below the map. Tap one for why, what to do and the evidence.</span></li>
          <li><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></svg><span><b>Built from</b> the rain forecast, live overflow monitors and the traced river network. ${esc(SS.issuedLine())}.</span></li>
          <li><svg viewBox="0 0 24 24"><path d="M12 3.5 20 7v5c0 4.5-3.4 7.7-8 8.5-4.6-.8-8-4-8-8.5V7l8-3.5Z"/></svg><span><b>How far to trust it:</b> ${esc(SS.CAVEAT)} Tomorrow is the most certain day; days 3 to 5 less so.</span></li>
          <li><svg viewBox="0 0 24 24"><path d="M6 3.5h12v17l-6-4.2-6 4.2v-17Z"/></svg><span><b>Free, no account.</b> Places you save stay on this device.</span></li>
        </ul>
        <div class="acts"><button class="btn primary" data-act="locate">Show places near me</button><button class="btn" data-act="intro-close">Explore the map</button></div>
      </section>` : '';
    return `${intro}
      <section class="blk nearest peek" id="nearest" aria-live="polite">${nearestBlock()}</section>
      <section class="blk"><p>${bestDayLine()}</p>${issuedBits()}</section>
      <section class="blk" id="inview">${inViewBlock()}</section>
      ${introOpen() ? '' : `<section class="blk"><p class="sub">${esc(SS.CAVEAT)}</p><button class="linkish small" data-act="intro-open">What SwimSignal is</button></section>`}`;
  }

  // ---------------------------------------------------------------- #/you
  function bestDayFor(p) {
    if (!p.days || !p.days.length) return null;
    if (p.level === SS.NO_OVERFLOWS) return SS.FOUND_NONE;
    const ranks = p.days.map((d, i) => SS.rankOf(p, i));
    const min = Math.min(...ranks), i = ranks.indexOf(min);
    if (ranks.every(r => r === min)) return `${word(SS.level(p, 0))} all five days`;
    return `Lowest this week: ${dayName(i, false).replace(/^on /, '')}, ${word(SS.level(p, i)).toLowerCase()}`;
  }
  function viewYou() {
    const ids = SS.demoSaved(), own = SS.saved().length > 0;
    const rows = ids.map(id => {
      const p = SS.byId[id], l = SS.level(p, S.day), ch = SS.changeSince(id);
      const arrow = ch && !ch.same ? (ch.up ? '↑ ' : '↓ ') : '';
      const strip = (p.days || []).map((d, i) => `<span title="${esc(dayName(i) + ': ' + word(SS.level(p, i)))}" style="display:inline-flex;flex-direction:column;align-items:center;gap:2px;font-size:11.5px;color:var(--faint)">${svgGlyph(SS.level(p, i), 18, p)}${esc(SS.dayShort(d.date))}</span>`).join('');
      return `<li class="blk" style="padding-left:0;padding-right:0">
        <a class="prow" href="#/place/${id}" data-pid="${id}" style="grid-template-columns:auto 1fr">${svgGlyph(l, 30, p)}<span class="nm" style="font-size:16.5px">${esc(p.name)}</span>
        <span class="meta"><span class="${official(p) ? 'lv lv-very-high' : lvClass(l)}">${esc(official(p) ? 'Advice against bathing' : SS.headline(p, S.day))}</span> · ${esc(dayName(S.day, false))}</span></a>
        <p class="small" style="margin-top:6px">${ch ? `<span class="${ch.same ? 'muted' : ''}">${esc(arrow + sinceFix(ch.text))}</span>` : ''}</p>
        <p class="small muted">${esc(bestDayFor(p) || SS.NO_FORECAST)}</p>
        <div style="display:flex;gap:14px;margin-top:8px" aria-hidden="true">${strip}</div>
      </li>`;
    }).join('');
    return `<section class="blk flush"><div class="between"><h1>Your places</h1><span class="sub">${ids.length}</span></div>
      <p class="sub" style="margin-top:4px">${own ? 'Kept on this device. No account.' : 'Three example places, until you save your own with Save on a place. Kept on this device, no account.'}</p>
      ${issuedBits()}</section>
      <ul class="plist" style="padding:0 20px">${rows}</ul>`;
  }

  // ---------------------------------------------------------------- #/map
  function distRows() {
    const order = ['low', 'moderate', 'high', 'very-high', 'none-upstream', 'unknown'];
    return SS.dates.map((d, i) => {
      const c = SS.counts(i), v = { low: c.low, moderate: c.moderate, high: c.high, 'very-high': c['very high'], 'none-upstream': c.none, unknown: c.unknown };
      let x = 0; const segs = order.map(k => { const w = v[k] / D.places.length * 100; const r = `<rect x="${x}%" width="${Math.max(0, w - 0.4)}%" height="14" fill="${MARK[k]}"/>`; x += w; return r; }).join('');
      return `<button class="drow" data-day="${i}" aria-pressed="${i === S.day}"><span class="dd">${esc(SS.dayShort(d))}</span><svg aria-hidden="true" preserveAspectRatio="none">${segs}</svg><span class="dn">${c.low} low</span><span class="vh">${esc(dayName(i))}: ${c.low} low, ${c.moderate} moderate, ${c.high} high, ${c['very high']} very high risk; ${c.none} with no monitored overflow upstream; ${c.unknown} with no forecast.</span></button>`;
    }).join('');
  }
  function viewMap() {
    const c = SS.counts(S.day);
    return `<section class="blk nearest peek" id="nearest" aria-live="polite">${nearestBlock()}</section>
      <section class="blk"><h2>All ${D.places.length} places, day by day</h2>
        <p class="sub" style="margin-top:4px">${esc(dayName(S.day))}: ${c.low} at low risk, ${c.moderate} moderate, ${c.high} high, ${c['very high']} very high. ${c.none} have no monitored overflow upstream and ${c.unknown} have no forecast; neither is counted as low.</p>
        <div class="dist">${distRows()}</div>
        ${issuedBits()}</section>
      <section class="blk"><h2>Layers and key</h2>${layersHTML()}</section>
      <section class="blk" id="inview">${inViewBlock()}</section>`;
  }

  // ---------------------------------------------------------------- layers and key
  function layersHTML() {
    const L = S.layers, sw = (k, on, dis) => `<button class="sw" role="switch" aria-checked="${!!on}" data-layer="${k}" ${dis ? 'disabled' : ''} aria-label="${k}"></button>`;
    const pth = S.id && D.paths[S.id] && D.paths[S.id].length;
    const keyRow = (g, t) => `${g}<span>${t}</span>`;
    return `
    <div class="lyr"><span class="ln">Swim places by level</span>${sw('places', L.places)}<span class="ld">For the day on the timeline. Bars count the level, so it reads without colour.</span>
      <div class="lk">${keyRow(svgGlyph('low', 20), 'Low risk: one bar')}${keyRow(svgGlyph('moderate', 20), 'Moderate risk: two bars')}${keyRow(svgGlyph('high', 20), 'High risk: three bars')}${keyRow(svgGlyph('very high', 20), 'Very high risk: four bars')}
      ${keyRow(svgGlyph(SS.NO_OVERFLOWS, 20), 'Ring: no monitored overflow found upstream. Not counted as low.')}${keyRow(svgGlyph(null, 20), 'Dash: no forecast in this update')}
      ${keyRow(svgGlyph('low', 20, { official: { restricts: true } }), 'Diamond: the Environment Agency advises against bathing')}
      ${keyRow('<svg class="g" width="20" height="20" viewBox="-10 -10 20 20" aria-hidden="true"><circle r="8" fill="none" stroke="var(--muted)" stroke-width="2.5" stroke-dasharray="6 2"/><text y="3.5" text-anchor="middle" font-size="9" fill="var(--ink)" font-weight="700">5</text></svg>', 'A group of places: the ring shows their mix. Tap to zoom in.')}</div></div>
    <div class="lyr"><span class="ln">Sewage overflows, live</span>${sw('overflows', L.overflows)}<span class="ld">${D.overflows.length.toLocaleString('en-GB')} monitored overflows, status at the last poll (${esc(SS.clock(new Date(D.overflows_at.replace(' ', 'T'))))}).</span>
      <div class="lk">${keyRow(ovfSvg(1), `Dot in a ring: discharging now (${SS.discharging})`)}${keyRow(ovfSvg(2), `Open ring: stopped within 48 hours (${D.overflows.filter(o => o[2] === 2).length})`)}${keyRow(ovfSvg(3), `Cross: no current reading (${SS.noReading})`)}${keyRow(ovfSvg(0), 'Small dot: not discharging (shown zoomed in)')}</div></div>
    <div class="lyr"><span class="ln">Rain at each place</span>${sw('rain', L.rain)}<span class="ld">Forecast rain in the 48 hours to midday at each place, for the day on the timeline. A sized mark at the place, not a rain map.</span>
      <div class="lk">${keyRow('<svg class="g" width="34" height="20" viewBox="0 0 34 20" aria-hidden="true"><circle cx="6" cy="10" r="4.5" fill="none" stroke="var(--rain)" stroke-width="1.3"/><circle cx="23" cy="10" r="9" fill="none" stroke="var(--rain)" stroke-width="1.3"/></svg>', 'Larger ring, more rain: 1 mm to 25 mm')}</div></div>
    <div class="lyr"><span class="ln">Traced river path</span>${sw('path', L.path, !pth)}<span class="ld">${pth ? 'The water that reaches this place, traced upstream through OS Open Rivers.' : `Shown on a place's page where the trace is in this prototype's data (${Object.keys(D.paths).filter(k => D.paths[k].length).length} places).`}</span></div>
    <div class="lyr"><span class="ln">River-level gauges</span>${sw('gauges', L.gauges)}<span class="ld">Environment Agency gauges on the same river for ${Object.keys(window.SS_LEVELS).length} places, marked beside the place they serve; the label gives the gauge's distance. A measurement, not part of the pollution level.</span></div>
    <div class="lyr"><span class="ln">Map style</span><span style="grid-column:2;grid-row:1/span 2;display:flex;gap:4px"><button class="btn" data-act="theme-night" aria-pressed="${night()}" style="min-height:36px;padding:0 10px">Night</button><button class="btn" data-act="theme-day" aria-pressed="${!night()}" style="min-height:36px;padding:0 10px">Day</button></span><span class="ld">Night: luminous rivers on navy. Day: warm white.</span></div>
    <p class="small muted" style="margin-top:8px">Base map: land, lakes and rivers only. No weather, satellite or rain field is drawn: the data does not hold them.</p>`;
  }
  // a line on the map for each overlay that is on, so a mark is never read without its meaning
  function renderMapNote() {
    const el = $('#mapnote'), bits = [];
    if (S.route !== 'lab' && S.layers.overflows) bits.push(`${ovfSvg(1, 14)} discharging ${ovfSvg(2, 14)} stopped within 48 h ${ovfSvg(3, 14)} no current reading <span class="muted">· overflows at ${esc(SS.clock(new Date(D.overflows_at.replace(' ', 'T'))))}</span>`);
    if (S.route !== 'lab' && S.layers.rain) bits.push(`<svg class="g" width="14" height="14" viewBox="-7 -7 14 14" aria-hidden="true"><circle r="5.5" fill="none" stroke="var(--rain)" stroke-width="1.4"/></svg> Rain in the 48 hours to midday at each place, ${esc(dayName(S.day, false))} <span class="muted">· forecast, not a rain map</span>`);
    if (S.route !== 'lab' && S.layers.gauges) bits.push(`<svg class="g" width="10" height="14" viewBox="0 0 10 14" aria-hidden="true"><rect x=".8" y=".8" width="8.4" height="12.4" fill="none" stroke="var(--rain)" stroke-width="1.4"/><rect x="2.5" y="7" width="5" height="4.5" fill="var(--rain)"/></svg> River-level gauge, beside the place it serves <span class="muted">· measured</span>`);
    el.innerHTML = bits.map(b => `<p>${b}</p>`).join('');
    el.hidden = !bits.length;
  }
  function renderLayers() {
    renderMapNote();
    const el = $('#layers');
    el.innerHTML = `<div class="layers-h"><h2>Layers and key</h2><button class="x" data-act="layers-close" aria-label="Close layers">${icon.close}</button></div>${layersHTML()}`;
  }
  $('#btn-layers').addEventListener('click', () => {
    const el = $('#layers'), open = el.hidden;
    el.hidden = !open; $('#btn-layers').setAttribute('aria-expanded', open);
  });

  // ---------------------------------------------------------------- #/place/<id>
  function photoHTML(p) {
    if (!p.photo) return '';
    const ph = p.photo;
    return `<figure class="photo" style="margin-top:4px;margin-bottom:12px"><img src="../../../guides/photos/${esc(ph.file)}" alt="${esc(ph.caption)}" width="640" height="320" loading="lazy">
      <figcaption>${esc(ph.title)}. Photo: ${esc(ph.credit)}, <a href="${esc(ph.source)}">Geograph</a>, ${esc(ph.licence_name)}.</figcaption></figure>`;
  }
  function daysStrip(p) {
    if (!p.days || !p.days.length) return '';
    return `<div class="days5" role="group" aria-label="Five days">${p.days.map((d, i) => {
      const l = SS.level(p, i);
      return `<button data-day="${i}" aria-pressed="${i === S.day}" aria-label="${esc(dayName(i) + ': ' + word(l) + ', ' + Math.round(d.rain) + ' millimetres of rain in the 48 hours to midday')}">
        <span class="d">${esc(SS.dayShort(d.date))}</span>${svgGlyph(l, 22, p)}<span class="w ${lvClass(l)}">${esc(SS.levelShort(l) === 'Nothing upstream monitored' ? 'None found' : SS.levelShort(l))}</span><span class="r">${d.rain == null ? '–' : Math.round(d.rain) + ' mm'}</span></button>`;
    }).join('')}</div>`;
  }
  function answerHTML(p) {
    const i = S.day, l = SS.level(p, i), d = (p.days || [])[i];
    const when = d ? (i === 0 ? 'Today, ' : '') + fullDate(d.date) : 'Today';
    const none = l === SS.NO_OVERFLOWS, nofc = !SS.isForecast(l) && !none;
    const kindTag = nofc ? '' : none ? '<span class="kind k-model"><i></i>Traced river network</span>'
      : i === 0 ? '<span class="kind k-model"><i></i>Modelled level, with live monitor status</span>' : '<span class="kind k-fc"><i></i>Forecast · ' + esc(certainty(i).replace(/^.*?: /, '')) + '</span>';
    const live = i === 0 && SS.liveLine(p) ? `<div class="live"><span class="kind k-live" style="margin:0 0 3px"><i></i>Live monitors, polled ${esc(SS.clock(new Date(D.overflows_at.replace(' ', 'T'))))}</span><br>${esc(SS.liveLine(p))}</div>` : '';
    const clears = i === 0 && SS.clearsLine(p) ? `<p class="small muted" style="margin-top:8px">${esc(SS.clearsLine(p))}.</p>` : '';
    const rain = d && d.rain != null ? `<p class="small muted" style="margin-top:10px">${Math.round(d.rain)} mm of rain forecast in the 48 hours to midday ${esc(dayName(i, false))}.</p>` : '';
    return `<div class="answer">
      <p class="when">${esc(when)}</p>
      ${SS.isStale() ? `<p class="stalebar" role="status" style="margin:4px 0 12px"><b>Old forecast: ${esc(SS.issuedLine())}.</b> No newer forecast has been issued, so this level and the live status may have changed.</p>` : ''}
      ${live ? live.replace('class="live"', 'class="live" style="margin:2px 0 12px"') : ''}
      <div class="head peek-end">${svgGlyph(l, 34, null)}<div><p class="level ${lvClass(l)}">${esc(SS.headline(p, i))}</p></div></div>
      ${kindTag}
      <p class="act">${esc(SS.action(p, i))}</p>
      ${none || nofc ? `<p class="small" style="margin-top:8px">${esc(SS.OTHER_RISKS)}</p>` : ''}
      ${clears}${rain}
      ${issuedBits(false)}
      ${none || nofc ? '' : `<p class="caveat">${esc(SS.CAVEAT)}</p>`}
    </div>`;
  }
  function officialHTML(p) {
    if (!official(p)) return '';
    const o = p.official;
    return `<section class="official" role="note" aria-label="Official advice">
      <div class="oh">${svgGlyph('low', 24, p)}<span>The Environment Agency advises against bathing here</span></div>
      <p>${esc((() => { const b = o.brief.split(' · '); return b[0].replace(/^EA a/, 'A') + (b[1] ? ' ' + b[1] : '') + (b[2] ? '; ' + b[2] : ''); })())}.</p>
      <p><b>${esc(SS.action(p, S.day))}</b> The pollution forecast below does not replace it.</p>
      <span class="kind k-off" style="margin-top:8px"><i></i>Official advice, ${esc(o.publisher)}</span></section>`;
  }
  function changesHTML(p) {
    const ch = SS.changeSince(p.id);
    if (!ch) return '';
    return `<section class="blk"><h2>Since yesterday's forecast</h2><p style="margin-top:4px">${ch.same ? '' : (ch.up ? '↑ ' : '↓ ')}${esc(sinceFix(ch.text))}.</p>
      ${(() => { // the day the level changes next, from the five days
        if (!p.days || !p.days.length || p.level === SS.NO_OVERFLOWS) return '';
        for (let i = 1; i < p.days.length; i++) if (p.days[i].level !== p.days[i - 1].level) return `<p class="sub" style="margin-top:4px">Next change: ${esc(word(p.days[i].level).toLowerCase())} ${esc(dayName(i, false))}.</p>`;
        return '<p class="sub" style="margin-top:4px">No change forecast over the five days.</p>';
      })()}</section>`;
  }
  function waterHTML(p) {
    const t = SS.waterTemp(p, S.day);
    const none = SS.level(p, 0) === SS.NO_OVERFLOWS || !SS.isForecast(SS.level(p, 0));
    return `<section class="blk sec"><h2>The water</h2><div class="facts">
      ${t != null ? `<div class="fact"><div class="fv">About ${t} °C</div><div class="fl">Water temperature ${esc(dayName(S.day, false))}, give or take 3 °C. <span class="kind k-model" style="margin:2px 0 0"><i></i>Modelled estimate</span></div></div>` : ''}
      ${p.rating ? `<div class="fact"><div class="fv">${esc(p.rating.split(' ')[0].replace(/^./, c => c.toUpperCase()))}</div><div class="fl">Bathing-water rating, 2026. <span class="kind k-off" style="margin:2px 0 0"><i></i>Environment Agency</span></div></div>` : ''}
      ${p.algae ? `<div class="fact"><div class="fv">${esc(SS.F.dms.format(new Date(p.algae)))}</div><div class="fl">Last algae check by the Environment Agency.</div></div>` : ''}
      ${none ? '' : `<div class="fact wide"><div class="fl" style="color:var(--ink);font-weight:600;font-size:14.5px">E. coli estimate</div><div class="fl">${esc(SS.ECOLI_OFF)}</div></div>`}
    </div></section>`;
  }
  function overflowsHTML(p) {
    const cs = (D.contributors[p.id] || []).slice().sort((a, b) => b.w - a.w);
    const lake = p.kind === 'lake';
    if (p.level === SS.NO_OVERFLOWS) return `<section class="blk sec"><h2>${lake ? 'Water reaching the lake' : 'Upstream'}</h2>
      <p class="lead"><span class="lv lv-none-upstream">${esc(SS.FOUND_NONE)}.</span> The trace through the river network found no monitored sewage overflow within 60 km upstream. That is not a water test, and it is not counted as low risk.</p></section>`;
    if (!cs.length) return `<section class="blk sec"><h2>${lake ? 'Water reaching the lake' : 'Upstream'}</h2><p class="lead sub">${esc(SS.NO_FORECAST)}: no overflow list in this update.</p></section>`;
    const counted = cs.filter(o => o.w >= 0.005), small = cs.length - counted.length;
    const dis = counted.filter(o => cStatus(o) === 1).length;
    return `<section class="blk sec"><h2>${lake ? 'Overflows draining to the lake' : 'Overflows upstream'} <span class="kind k-live"><i></i>Live status</span></h2>
      <p class="lead">${counted.length} monitored overflow${counted.length === 1 ? '' : 's'}, ${dis ? `<b class="lv lv-very-high">${dis} discharging</b> at the last poll` : 'none discharging at the last poll'}. ${p.id && D.paths[p.id] && D.paths[p.id].length ? 'The map draws the river traced upstream from here, and each overflow on it.' : 'The map marks each one.'}</p>
      <ul class="olist">${counted.map(o => {
        const c = cStatus(o);
        return `<li data-ovf="${esc(o.id)}" tabindex="0">${ovfSvg(c, 18)}<span class="on">${esc(SS.plainName(o.name))}</span>
          <span class="os ${c === 1 ? 'dis' : ''}">${esc(cStatusLine(o))}</span>
          <span class="om">${esc(o.co)} · ${o.km} km ${lake ? 'away' : 'upstream'} · water takes about ${Math.round(o.h)} h · ${Math.round(o.w * 100)}% weight</span></li>`;
      }).join('')}</ul>
      ${small ? `<p class="sub small" style="margin-top:6px">${small} more ${small === 1 ? 'is' : 'are'} upstream, but their model weight here is too small to count.</p>` : ''}
      <details><summary>What weight and travel time mean</summary><div class="more"><p>${esc(SS.WEIGHT_SAID)}</p><p>Travel time is the model's estimate of how long spill water takes to arrive here along the river. Status is each company's own monitor at the last poll; a monitor with no current reading could be spilling unseen.</p></div></details>
    </section>`;
  }
  // Past levels since 1 November: one bar a day, its height the level (readable without colour).
  function historyHTML(p) {
    const h = D.history[p.id]; if (!h || !h.length) return '';
    const W = 360, H = 118, L = 58, T = 8, B = 22, n = h.length, bw = (W - L) / n;
    const yOf = k => ({ low: 1, moderate: 2, high: 3, 'very-high': 4 })[k] || 0;
    const ch = (H - T - B) / 4;
    let bars = '';
    h.forEach(([d, l], i) => {
      const k = keyOf(l), x = L + i * bw, v = yOf(k);
      if (v) bars += `<rect x="${(x + 0.6).toFixed(1)}" y="${(H - B - v * ch).toFixed(1)}" width="${(bw - 1.2).toFixed(1)}" height="${(v * ch).toFixed(1)}" fill="${MARK[k]}"><title>${esc(SS.F.dms.format(SS.dateOf(d)) + ': ' + word(l))}</title></rect>`;
      else bars += `<rect x="${(x + 0.6).toFixed(1)}" y="${H - B - 3}" width="${(bw - 1.2).toFixed(1)}" height="3" fill="${MARK[k]}"><title>${esc(SS.F.dms.format(SS.dateOf(d)) + ': ' + word(l))}</title></rect>`;
    });
    const grid = ['Low', 'Moderate', 'High', 'Very high'].map((t, i) => `<line class="grid" x1="${L}" x2="${W}" y1="${H - B - (i + 1) * ch}" y2="${H - B - (i + 1) * ch}"/><text x="${L - 6}" y="${H - B - (i + 0.5) * ch + 4}" text-anchor="end">${t}</text>`).join('');
    const ticks = h.map(([d], i) => (d.endsWith('-01') || d.endsWith('-15') || i === n - 1) ? `<text x="${L + i * bw + bw / 2}" y="${H - 6}" text-anchor="middle">${esc(SS.F.dms.format(SS.dateOf(d)))}</text>` : '').join('');
    const raised = h.filter(r => ['high', 'very high'].includes(r[1])).length;
    const none = h.every(r => r[1] === SS.NO_OVERFLOWS);
    return `<section class="blk sec"><h2>Past levels since 1 November <span class="kind k-hist"><i></i>History</span></h2>
      <p class="lead">${none ? `${esc(SS.FOUND_NONE)} on every day.` : `High or very high on ${raised} of ${n} days. Each bar is a day's level as issued that evening; taller is higher.`}</p>
      <svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Levels each day since 1 November: high or very high on ${raised} of ${n} days">${grid}<line class="axis" x1="${L}" x2="${W}" y1="${H - B}" y2="${H - B}"/>${bars}${ticks}</svg>
      <details><summary>Past levels as a table</summary><table class="t"><tr><th>Day</th><th>Level</th><th class="n">Rain, mm</th></tr>${h.slice().reverse().map(r => `<tr><td>${esc(SS.F.dms.format(SS.dateOf(r[0])))}</td><td class="${lvClass(r[1])}">${esc(word(r[1]))}</td><td class="n">${r[3] ?? '–'}</td></tr>`).join('')}</table></details></section>`;
  }
  // Lab samples: a direct measurement. Log scale with the 900 line.
  function samplesHTML(p) {
    const s = D.samples[p.id.replace(/^bw-/, '')]; if (!s || !s.length) return '';
    const W = 360, H = 130, L = 40, T = 8, B = 22;
    const t0 = SS.dateOf('2026-05-01'), t1 = SS.dateOf('2026-10-01');
    const x = d => L + (SS.dateOf(d) - t0) / (t1 - t0) * (W - L - 6);
    const lo = Math.log10(5), hi = Math.log10(20000);
    const y = v => T + (1 - (Math.log10(Math.max(5, v)) - lo) / (hi - lo)) * (H - T - B);
    const over = s.filter(r => r[1] > 900).length;
    const dots = s.map(([d, v, qv]) => qv === '<' ? `<circle cx="${x(d)}" cy="${y(v)}" r="3.6" fill="none" stroke="var(--muted)" stroke-width="1.4"><title>${d}: under ${v}</title></circle>`
      : `<circle cx="${x(d)}" cy="${y(v)}" r="3.8" fill="${v > 900 ? MARK['very-high'] : 'var(--ink)'}"><title>${d}: ${v}</title></circle>${v > 900 ? `<path d="M${x(d) - 3} ${y(v) - 7}h6" stroke="var(--ink)" stroke-width="1.4"/>` : ''}`).join('');
    const yt = [10, 100, 1000, 10000].map(v => `<line class="grid" x1="${L}" x2="${W}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 5}" y="${y(v) + 4}" text-anchor="end">${v.toLocaleString('en-GB')}</text>`).join('');
    const months = ['2026-05-01', '2026-06-01', '2026-07-01', '2026-08-01', '2026-09-01'].map(d => `<text x="${x(d) + 14}" y="${H - 6}" text-anchor="middle">${SS.F.dms.format(SS.dateOf(d)).split(' ')[1]}</text>`).join('');
    return `<section class="blk sec"><h2>Lab samples, 2026 season <span class="kind k-meas"><i></i>Measured</span></h2>
      <p class="lead">${s.length} Environment Agency samples from May to September; ${over ? `${over} above 900 E. coli per 100 ml` : 'none above 900 E. coli per 100 ml'}. The last was ${esc(SS.F.dm.format(SS.dateOf(s[s.length - 1][0])))}: no samples are taken in winter.</p>
      <svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="E. coli per 100 ml in each sample, May to September 2026">${yt}
        <line x1="${L}" x2="${W}" y1="${y(900)}" y2="${y(900)}" stroke="${MARK['very-high']}" stroke-dasharray="4 3"/><text x="${W}" y="${y(900) - 5}" text-anchor="end" class="ink">900</text>${dots}${months}</svg>
      <p class="small muted" style="margin-top:4px">E. coli per 100 ml, on a log scale. Open circles were below the lab's limit; a dash marks a sample over 900.</p></section>`;
  }
  // River level at the nearest Environment Agency gauge, with its typical range.
  function riverLevelHTML(p) {
    const g = window.SS_LEVELS[p.id]; if (!g) return '';
    const W = 360, H = 130, L = 36, T = 10, B = 22, r = g.readings;
    const vs = r.map(x => x[1]), mn = Math.min(0, ...vs), mxv = Math.max(g.high, ...vs) * 1.08;
    const t0 = new Date(r[0][0]), t1 = new Date(r[r.length - 1][0]);
    const x = t => L + (new Date(t) - t0) / (t1 - t0) * (W - L - 4), y = v => T + (1 - (v - mn) / (mxv - mn)) * (H - T - B);
    const line = r.map((pt, i) => (i ? 'L' : 'M') + x(pt[0]).toFixed(1) + ' ' + y(pt[1]).toFixed(1)).join('');
    const last = r[r.length - 1], pos = last[1] > g.high ? 'above its typical range' : last[1] < g.low ? 'below its typical range' : 'within its typical range';
    const days = [...new Set(r.map(pt => pt[0].slice(0, 10)))].filter((d, i) => i % 2 === 1).map(d => `<text x="${x(d + 'T12:00')}" y="${H - 6}" text-anchor="middle">${SS.F.dms.format(SS.dateOf(d))}</text>`).join('');
    return `<section class="blk sec"><h2>River level <span class="kind k-meas"><i></i>Measured</span></h2>
      <p class="lead"><b>${last[1].toFixed(2)} m</b> at ${esc(g.station)}, ${pos} (${g.low}–${g.high} m). Reading ${esc(SS.F.dms.format(new Date(last[0])))} ${last[0].slice(11, 16)}. Not part of the pollution level.</p>
      <svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="River level, 8 to 15 December">
        <rect x="${L}" width="${W - L}" y="${y(g.high)}" height="${y(g.low) - y(g.high)}" fill="var(--raise-2)"/>
        <text x="${L + 4}" y="${y(g.high) + 12}">typical range</text>
        <line class="axis" x1="${L}" x2="${W}" y1="${H - B}" y2="${H - B}"/>
        ${[g.low, g.high].map(v => `<text x="${L - 5}" y="${y(v) + 4}" text-anchor="end">${v}</text>`).join('')}
        <path d="${line}" fill="none" stroke="var(--rain)" stroke-width="2"/>
        <circle cx="${x(last[0])}" cy="${y(last[1])}" r="3.5" fill="var(--rain)"/>${days}</svg>
      <p class="small muted" style="margin-top:4px">Environment Agency gauge ${esc(g.station)} on the ${esc(g.river)}, ${g.km} km away. Metres, hourly, 8 to 15 December.</p></section>`;
  }
  function trustHTML(p) {
    const none = p.level === SS.NO_OVERFLOWS, nofc = !p.days || !p.days.length;
    const live = p.now && p.now.upstream ? `${p.now.reporting ?? 0} of the ${p.now.upstream} overflows upstream report a live status; the rest could spill unseen.` : '';
    return `<section class="blk sec"><h2>How far to trust this</h2>
      <ul style="margin:8px 0 0;padding-left:18px" class="small">
        <li>${esc(SS.CAVEAT)}</li>
        ${nofc ? `<li>${esc(SS.NO_FORECAST)}: nothing here reads as favourable.</li>` : none ? '<li>The trace looks for monitored overflows only. Unmonitored discharges, farm runoff, wildlife and bathers are not in it.</li>'
          : `<li>The level comes from a model of spills upstream, the rain forecast and the river's travel time, not from a measurement of the water.</li>
        <li>${esc(certainty(1))}. Days 3 to 5 are less certain: the three rain forecasts drift apart.</li>${live ? `<li>${esc(live)}</li>` : ''}
        <li>The forecast's track record at each place is on the Accuracy page of the live site; it is not part of this prototype's data.</li>`}
      </ul></section>`;
  }
  function viewPlace() {
    const p = SS.byId[S.id], sv = SS.saved().includes(p.id);
    const geo = [p.kind === 'lake' ? 'Lake' : (p.river || 'River'), p.area, SS.sourceWord(p)].filter(Boolean).join(' · ');
    return `<section class="blk flush peek" style="padding-bottom:10px">
        <div class="row" style="align-items:flex-start;gap:6px">
          <div style="flex:1;min-width:0"><a href="#/" class="small" style="text-decoration:none;color:var(--muted);display:inline-flex;align-items:center;gap:2px;min-height:32px"><span style="display:inline-flex;width:16px;height:16px">${icon.back.replace('<svg', '<svg style="width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:2"')}</span>All places</a>
            <h1 style="font-size:24px;margin-top:2px">${esc(p.name)}</h1><p class="sub" style="margin-top:2px">${esc(geo)}</p></div>
          <button class="btn" data-act="save" aria-pressed="${sv}" style="margin-top:6px">${icon.star(sv)}${sv ? 'Saved' : 'Save'}</button>
        </div></section>
      ${officialHTML(p)}
      <section class="blk" style="border-top:0;padding-top:8px">${answerHTML(p)}</section>
      ${photoHTML(p)}
      ${p.days && p.days.length ? `<section class="blk sec"><div class="between"><h2>Next five days</h2><a href="#/place/${p.id}/days" class="small">Five days in depth</a></div>${daysStrip(p)}
        <p class="small muted" style="margin-top:8px">Rain is the forecast total in the 48 hours to midday each day. ${esc(certainty(1))}; days 3 to 5 are less certain.</p></section>` : ''}
      ${changesHTML(p)}
      ${waterHTML(p)}
      <div class="blk" style="padding-bottom:0"><h2 style="font-size:19px">Behind the level</h2><p class="sub small" style="margin-top:2px">The evidence, each kind labelled: live monitors, measurements, history and the model's own limits.</p></div>
      ${overflowsHTML(p)}
      ${historyHTML(p)}
      ${samplesHTML(p)}
      ${riverLevelHTML(p)}
      ${trustHTML(p)}`;
  }

  // ---------------------------------------------------------------- #/place/<id>/days
  function daysChart(p) {
    const pts = p.points || [], days = p.days || [];
    const W = 360, H = 250, L = 64, R = 8, T = 10, Bs = 158, rainTop = 182, rainH = 50;
    const cw = (W - L - R) / 5, cx = i => L + cw * i + cw / 2;
    const y = v => T + (1 - v / 100) * (Bs - T);
    const bands = [[0, 15, 'Low'], [15, 40, 'Moderate'], [40, 70, 'High'], [70, 100, 'Very high']];
    let g = `<rect class="selcol" x="${L + cw * S.day + 2}" y="${T - 6}" width="${cw - 4}" height="${H - T}" rx="8"/>`;
    g += bands.map(([a, b2, t], i) => `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(a)}" y2="${y(a)}"/><text x="${L - 7}" y="${(y(a) + y(b2)) / 2 + 4}" text-anchor="end">${t}</text>`).join('') + `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(100)}" y2="${y(100)}"/>`;
    const maxR = Math.max(10, ...days.map(d => d.rain || 0));
    days.forEach((d, i) => {
      const pt = pts[i], l = SS.level(p, i), score = d.score;
      if (pt && i >= 1 && pt.members && pt.members.length) {
        const ms = pt.members.map(v => v * 100), a = Math.min(...ms), b2 = Math.max(...ms);
        g += `<rect x="${cx(i) - 5}" y="${y(b2)}" width="10" height="${Math.max(2, y(a) - y(b2))}" rx="5" fill="var(--line-2)"/>`;
        g += ms.map(v => `<line x1="${cx(i) - 8}" x2="${cx(i) + 8}" y1="${y(v)}" y2="${y(v)}" stroke="var(--muted)" stroke-width="1.3"/>`).join('');
      }
      if (score != null && SS.isForecast(l)) {
        g += `<g transform="translate(${cx(i)},${y(score)})"><circle r="11.5" fill="var(--panel)"/>${svgGlyph(l, 22).replace('<svg class="g"', '<svg x="-11" y="-11"')}</g>`;
        g += `<text x="${cx(i) + 15}" y="${y(score) + 4}" class="ink" font-weight="600">${score}</text>`;
      }
      const rh = (d.rain || 0) / maxR * rainH;
      g += `<rect x="${cx(i) - 9}" y="${rainTop + rainH - rh}" width="18" height="${Math.max(1, rh)}" rx="3" fill="var(--rain)" opacity=".8"/>`;
      g += `<text x="${cx(i)}" y="${rainTop + rainH - rh - 4}" text-anchor="middle" class="ink">${d.rain == null ? '–' : Math.round(d.rain)}</text>`;
      g += `<text x="${cx(i)}" y="${H - 2}" text-anchor="middle" class="ink" font-weight="600">${esc(SS.dayShort(d.date))}</text>`;
      g += `<rect class="hit" data-day="${i}" x="${L + cw * i}" y="0" width="${cw}" height="${H}"><title>${esc(dayName(i))}</title></rect>`;
    });
    g += `<text x="${L - 7}" y="${rainTop + rainH / 2 + 4}" text-anchor="end">Rain, mm</text><line class="axis" x1="${L}" x2="${W - R}" y1="${rainTop + rainH}" y2="${rainTop + rainH}"/>`;
    return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Exposure index and rain for each of the five days">${g}</svg>`;
  }
  function viewDays() {
    const p = SS.byId[S.id], days = p.days || [], pts = p.points || [];
    const head = `<section class="blk flush"><a href="#/place/${p.id}" class="small" style="text-decoration:none;color:var(--muted);display:inline-flex;align-items:center;gap:2px;min-height:36px">${icon.back.replace('<svg', '<svg style="width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:2"')}${esc(p.name)}</a>
      <h1 style="margin-top:2px">Five days in depth</h1></section>`;
    if (!days.length) return head + `<section class="blk"><p class="level lv lv-unknown" style="font-size:22px">${esc(SS.NO_FORECAST)}</p><p style="margin-top:8px">${esc(SS.PLAIN_ACTION)}</p>${issuedBits()}</section>`;
    const none = p.level === SS.NO_OVERFLOWS, rated = days.some(d => d.by === 'rated poor');
    const i = S.day, d = days[i], pt = pts[i], l = SS.level(p, i);
    const rng = pt && i >= 1 && pt.members ? [Math.round(Math.min(...pt.members) * 100), Math.round(Math.max(...pt.members) * 100)] : null;
    const rows = days.map((dd, k) => {
      const pk = pts[k], lk = SS.level(p, k), r = pk && k >= 1 && pk.members ? `${Math.round(Math.min(...pk.members) * 100)}–${Math.round(Math.max(...pk.members) * 100)}` : '–';
      return `<tr${k === i ? ' style="background:var(--raise)"' : ''}><td><button class="linkish" data-day="${k}" style="min-height:36px">${esc(SS.dayShort(dd.date))}</button></td><td class="${lvClass(lk)}">${esc(SS.levelShort(lk))}</td><td class="n">${none ? '–' : dd.score ?? '–'}</td><td class="n">${none ? '–' : r}</td><td class="n">${dd.rain == null ? '–' : Math.round(dd.rain)}</td></tr>`;
    }).join('');
    return head + `
      <section class="blk" style="border-top:0;padding-top:4px">
        <p class="when sub">${esc(dayName(i).replace(/^On /, ''))}, ${esc(SS.F.dm.format(SS.dateOf(d.date)))} · <span>${i === 0 ? 'modelled now, with the live monitors' : i === 1 ? 'the most certain forecast day' : 'less certain than tomorrow'}</span></p>
        <div class="row" style="margin-top:6px;align-items:flex-start">${svgGlyph(l, 30, null)}<p class="level ${lvClass(l)}" style="font-size:23px;font-weight:660;line-height:1.15">${esc(SS.headline(p, i))}</p></div>
        <p style="margin-top:8px">${esc(SS.action(p, i))}</p>
        ${official(p) ? `<p class="small" style="margin-top:8px;color:var(--t-vh);font-weight:600">The Environment Agency advises against bathing here, whatever the forecast.</p>` : ''}
        ${issuedBits()}
      </section>
      <section class="blk sec">
        <h2>${none ? 'Rain, day by day' : 'The five days compared'}</h2>
        ${none ? `<p class="lead"><span class="lv lv-none-upstream">${esc(SS.FOUND_NONE)}</span>, so there is no spill score to forecast. Rain still matters: ${esc(SS.PLAIN_ACTION.toLowerCase())}</p>`
          : `<p class="lead">Each mark is the day's exposure index: a 0–100 score for sewage from upstream reaching this place, banded into the four levels. The grey bar and its three ticks are the scores from the three rain forecasts${rng ? `; ${esc(dayName(i, false))} they range from ${rng[0]} to ${rng[1]}` : ''}. ${rated ? '<b>Here the level is set by the poor rating, not by this score.</b> ' : ''}Tap a day to show it on the map.</p>`}
        ${daysChart(p)}
        <p class="small muted" style="margin-top:6px">Rain: forecast millimetres in the 48 hours to midday each day, at this place.</p>
        <p class="small" style="margin-top:10px"><b>Later days are less certain.</b> ${esc(certainty(1))}. By Thursday to Saturday the rain forecasts disagree more, and so can the level.</p>
      </section>
      <section class="blk sec"><h2>Day by day</h2>
        <table class="t"><tr><th>Day</th><th>Level</th><th class="n">Score</th><th class="n">Range</th><th class="n">Rain</th></tr>${rows}</table>
        <details><summary>Technical detail</summary><div class="more">
          <p>Score: the issued exposure index (round(100 × risk)); levels cut at 15, 40 and 70. Range: the minimum and maximum of the spill score run on each of three rain-forecast members, for days 1 to 4 (tomorrow to Saturday). Today has no range: it is set from the live monitors and the rain already forecast.</p>
          <p>The issued score is not the mean of the three members: on some days it sits outside their range (${pts.filter((x, k) => k && x.members && (x.risk < Math.min(...x.members) - .005 || x.risk > Math.max(...x.members) + .005)).length} of 4 days here). The prototype shows both as given; see NOTES.</p>
          <p>Members, ×100: ${pts.slice(1).map((x, k) => `${SS.dayShort(days[k + 1].date)} ${x.members.map(v => Math.round(v * 100)).join(', ')}`).join('; ')}.</p>
        </div></details>
      </section>`;
  }

  // ---------------------------------------------------------------- #/lab: the river twin sketch
  let LAB = null;
  function labRoute() {
    if (LAB) return LAB;
    const segs = D.paths['wharfe-burnsall'], src = D.contributors['wharfe-burnsall'].find(o => o.id === 'YWS00185'), dst = SS.byId['wharfe-burnsall'];
    if (!segs || !src) return null;
    // join the traced reaches into one graph and find the way from the overflow down to the place
    const key = (x, y) => x.toFixed(4) + ',' + y.toFixed(4), nodes = new Map();
    const node = (x, y) => { const k = key(x, y); if (!nodes.has(k)) nodes.set(k, { x, y, e: [] }); return nodes.get(k); };
    for (const s of segs) for (let i = 0; i + 3 < s.length; i += 2) {
      const a = node(s[i], s[i + 1]), b = node(s[i + 2], s[i + 3]), d = Math.hypot(a.x - b.x, a.y - b.y);
      a.e.push([b, d]); b.e.push([a, d]);
    }
    const all = [...nodes.values()];
    for (const a of all) for (const b of all) { if (a === b) continue; const d = Math.hypot(a.x - b.x, a.y - b.y); if (d < 0.0012 && a.e.length < 2) { a.e.push([b, d]); b.e.push([a, d]); } }
    const near = (lon, lat) => all.reduce((b, n) => Math.hypot(n.x - lon, n.y - lat) < Math.hypot(b.x - lon, b.y - lat) ? n : b, all[0]);
    const A = near(src.lon, src.lat), Z = near(dst.lon, dst.lat);
    const dist = new Map([[A, 0]]), prev = new Map(), todo = new Set([A]);
    while (todo.size) {
      let u = null; for (const n of todo) if (!u || dist.get(n) < dist.get(u)) u = n;
      todo.delete(u); if (u === Z) break;
      for (const [v, d] of u.e) { const nd = dist.get(u) + d; if (nd < (dist.get(v) ?? 1e9)) { dist.set(v, nd); prev.set(v, u); todo.add(v); } }
    }
    const pts = []; for (let n = Z; n; n = prev.get(n)) pts.unshift([n.x, n.y]);
    if (pts.length < 2) return null;
    pts.unshift([src.lon, src.lat]); pts.push([dst.lon, dst.lat]);
    const cum = [0]; for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + SS.distanceKm({ lon: pts[i - 1][0], lat: pts[i - 1][1] }, { lon: pts[i][0], lat: pts[i][1] }));
    LAB = { pts, cum, len: cum[cum.length - 1], src, dst, start: new Date(src.ls.replace(' ', 'T') + 'Z') };
    return LAB;
  }
  function along(r, f) {
    const t = Math.max(0, Math.min(1, f)) * r.len;
    let i = 1; while (i < r.cum.length - 1 && r.cum[i] < t) i++;
    const a = r.pts[i - 1], b = r.pts[i], s = (t - r.cum[i - 1]) / Math.max(1e-9, r.cum[i] - r.cum[i - 1]);
    return [a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s];
  }
  function drawLab(ctx, st, toScreen, mx, my) {
    const r = labRoute(); if (!r) return;
    const b = base(), H = r.src.h, f = S.lab.t / H;
    const P = ([lon, lat]) => toScreen(mx(lon), my(lat));
    // the other overflows on the traced Wharfe, idle, in the lab's own neutral marks
    for (const o of D.contributors['wharfe-burnsall']) {
      if (o.id === r.src.id) continue;
      const [x, y] = P([o.lon, o.lat]); ctx.lineWidth = 1.6; ctx.strokeStyle = b.labelMuted; ctx.beginPath(); ctx.rect(x - 4, y - 4, 8, 8); ctx.stroke();
    }
    // the spill water: a band from the overflow to how far it has travelled, with particles moving inside it
    const head = Math.min(1, f);
    ctx.save(); ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    ctx.beginPath();
    const steps = 80;
    for (let k = 0; k <= steps; k++) { const [x, y] = P(along(r, head * k / steps)); k ? ctx.lineTo(x, y) : ctx.moveTo(x, y); }
    ctx.strokeStyle = night() ? 'rgba(240,163,94,.32)' : 'rgba(166,90,20,.28)'; ctx.lineWidth = 12; ctx.stroke();
    ctx.strokeStyle = b.lab; ctx.lineWidth = 2.4; ctx.setLineDash([2, 6]); ctx.stroke(); ctx.setLineDash([]);
    const N = 26, phase = (performance.now() / 2600) % 1;
    for (let k = 0; k < N; k++) {
      const g = ((k / N) + (reduced() ? 0 : phase)) % 1 * head;
      const [x, y] = P(along(r, g)); ctx.beginPath(); ctx.arc(x, y, 2.4, 0, 7); ctx.fillStyle = b.lab; ctx.globalAlpha = 0.85; ctx.fill();
    }
    ctx.globalAlpha = 1;
    const [hx, hy] = P(along(r, head)); ctx.beginPath(); ctx.arc(hx, hy, 6, 0, 7); ctx.fillStyle = b.lab; ctx.fill(); ctx.lineWidth = 2; ctx.strokeStyle = b.ring; ctx.stroke();
    ctx.restore();
    const [sx, sy] = P([r.src.lon, r.src.lat]);
    ctx.beginPath(); ctx.arc(sx, sy, 7, 0, 7); ctx.fillStyle = '#F08A4B'; ctx.fill(); ctx.lineWidth = 2; ctx.strokeStyle = b.ring; ctx.stroke();
    labels.length = 0;
    placeLabel(ctx, sx + 12, sy, 'Grassington sewage works', 'discharging since ' + SS.clock(r.start), b.label, b, b.lab, 13, true);
    if (head > 0.04 && head < 0.97) placeLabel(ctx, hx + 12, hy + 4, `+${S.lab.t.toFixed(1)} h`, 'modelled front', b.lab, b, b.labelMuted, 12.5, true);
  }
  function viewLab() {
    const r = labRoute(); if (!r) return '<section class="blk"><p>The traced path is missing.</p></section>';
    const arr = new Date(r.start.getTime() + r.src.h * 3600e3), now = new Date(r.start.getTime() + S.lab.t * 3600e3);
    return `<div class="labview">
      <section class="blk flush"><div class="labhead"><p class="tag">Research Lab · experimental · not validated</p>
        <p class="small" style="margin-top:4px">A sketch of how the Galileo river digital twin could show spill water moving down a river. Nothing here sets or changes any level a swimmer reads on SwimSignal.</p></div></section>
      <section class="blk"><h1 style="font-size:20px">Spill water on the Wharfe, from Grassington to Burnsall</h1>
        <p class="sub" style="margin-top:6px">${esc(SS.plainName(r.src.name))} has been discharging since ${esc(SS.clock(r.start))} (its live monitor). The model's travel time to Burnsall is ${r.src.h} hours over ${r.src.km} km of river. Drawn along the traced path: ${r.len.toFixed(1)} km.</p>
        <div class="between" style="margin-top:14px"><span class="clock" id="labclock">+${S.lab.t.toFixed(1)} h</span><span class="sub" id="labtime">${esc(SS.F.wds.format(now))} ${esc(SS.clock(now))}</span></div>
        <input class="scrub" id="labscrub" type="range" min="0" max="${(r.src.h * 1.15).toFixed(1)}" step="0.1" value="${S.lab.t}" aria-label="Hours since the spill began">
        <div class="row" style="margin-top:6px"><button class="btn" data-act="lab-play">${S.lab.playing ? 'Pause' : 'Play'}</button><span class="small muted">First water at Burnsall about ${esc(SS.F.wds.format(arr))} ${esc(SS.clock(arr))}, if the model's travel time holds.</span></div>
        <div class="labkey"><svg width="18" height="18" viewBox="-9 -9 18 18" aria-hidden="true"><circle r="6" fill="#F08A4B"/></svg><span>Overflow discharging (live monitor)</span>
          <svg width="18" height="18" viewBox="-9 -9 18 18" aria-hidden="true"><path d="M-8 0H8" stroke="var(--lab)" stroke-width="6" opacity=".45"/><circle r="3" fill="var(--lab)"/></svg><span>Modelled spill water, travelling at the model's speed</span>
          <svg width="18" height="18" viewBox="-9 -9 18 18" aria-hidden="true"><rect x="-4" y="-4" width="8" height="8" fill="none" stroke="var(--muted)" stroke-width="1.6"/></svg><span>Other overflows on the traced river, idle at the last poll</span></div>
      </section>
      <section class="blk"><h2>What this is not</h2><ul class="small" style="margin:8px 0 0;padding-left:18px">
        <li>Not a measurement: no sensor follows the water. The front moves at one modelled speed (${(r.src.km / r.src.h).toFixed(2)} km an hour).</li>
        <li>Not validated against samples or tracer studies. Dilution, die-off and how long the spill lasts are not drawn.</li>
        <li>Not the forecast: Burnsall's level comes from the swimmer's model, on its own page.</li></ul>
        <p class="small" style="margin-top:10px"><a href="#/place/wharfe-burnsall">River Wharfe, Burnsall: the forecast</a></p></section></div>`;
  }
  function startLab() {
    stopLab();
    const r = labRoute(); if (!r) return;
    const tick = () => { m.draw(); S.lab.raf = requestAnimationFrame(tick); };
    if (!reduced()) S.lab.raf = requestAnimationFrame(tick);
  }
  function stopLab() { cancelAnimationFrame(S.lab.raf); clearInterval(S.lab.playing); S.lab.playing = null; }
  function labSet(t) {
    const r = labRoute(); S.lab.t = t;
    const now = new Date(r.start.getTime() + t * 3600e3);
    const c = $('#labclock'); if (c) c.textContent = `+${t.toFixed(1)} h`;
    const tt = $('#labtime'); if (tt) tt.textContent = `${SS.F.wds.format(now)} ${SS.clock(now)}`;
    const s = $('#labscrub'); if (s && +s.value !== t) s.value = t;
    m.draw();
  }

  // ---------------------------------------------------------------- timeline
  function renderTimeline() {
    const el = $('#timeline'), p = SS.byId[S.id];
    const per = (S.route === 'place' || S.route === 'days') && p;
    el.innerHTML = `<button class="tl-play" data-act="play" aria-label="${S.playing ? 'Pause the days' : 'Play through the five days'}">${S.playing ? icon.pause : icon.play}</button>
      <div class="tl-days"><span class="tl-thumb" style="transform:translateX(${S.day * 100}%)"></span>${SS.dates.map((d, i) => {
        let s;
        if (per) {
          const l = SS.level(p, i), dd = (p.days || [])[i];
          if (!dd) s = 'No forecast';
          else if (official(p)) s = `${svgGlyph(l, 14, p)}EA advice`;
          else if (l === SS.NO_OVERFLOWS) s = dd.rain == null ? '–' : `${Math.round(dd.rain)} mm rain`;
          else s = `${svgGlyph(l, 14, null)}${esc(SS.levelShort(l))}`;
        }
        else s = `${SS.counts(i).low} low`;
        return `<button class="tl-day" data-day="${i}" aria-pressed="${i === S.day}" aria-label="${esc(dayName(i) + (per ? '' : ', ' + SS.counts(i).low + ' places at low risk'))}"><span class="d">${esc(SS.dayShort(d))}</span><span class="s">${s}</span></button>`;
      }).join('')}</div>
      <span class="tl-note">${per ? esc(p.name) + (p.level === SS.NO_OVERFLOWS ? ', rain each day' : '') : 'Places at low risk each day'} · ${S.day === 0 ? 'today' : S.day === 1 ? 'tomorrow, the most certain day' : 'less certain than tomorrow'}</span>`;
  }
  function setDay(i) {
    S.day = (i + 5) % 5;
    m.setDay(S.day);
    const v = $('#view'), top = v.scrollTop;
    render();
    v.scrollTop = top;
  }
  function togglePlay() {
    if (S.playing) { clearInterval(S.playing); S.playing = null; renderTimeline(); return; }
    S.playing = setInterval(() => setDay(S.day + 1), 1500);
    renderTimeline();
  }

  // ---------------------------------------------------------------- stale notice
  function renderStale() {
    const el = $('#stale');
    if (!SS.isStale()) { el.hidden = true; return; }
    el.hidden = false;
    el.innerHTML = `<b>Old forecast:</b> ${esc(SS.issuedLine())}. Levels and live status may have changed since.`;
  }

  // ---------------------------------------------------------------- the sheet (phones)
  const panel = $('#panel');
  let sheetY = 0;
  function snapY(name) {
    const H = panel.offsetHeight, vh = innerHeight;
    if (name === 'full') return 0;
    if (name === 'half') return Math.round(H - vh * 0.52);
    // peek: down to the end of the first answer block, so the answer is readable at the lowest stop
    const v = $('#view'), pk = v.querySelector('.peek'), pe = v.querySelector('.peek-end');
    let need = 190;
    if (pe) need = pe.getBoundingClientRect().bottom - panel.getBoundingClientRect().top + 14;
    else if (pk) need = v.offsetTop + pk.offsetTop + Math.min(pk.offsetHeight, 230) + 6;
    return Math.round(H - Math.max(150, Math.min(need, vh * 0.48)));
  }
  function setSnap(name, animate = true) {
    S.snap = name;
    if (!isSheet()) { panel.style.removeProperty('--sy'); document.body.classList.remove('sheet-full'); applyInsets(); return; }
    document.body.classList.toggle('snapping', animate && !reduced());
    sheetY = snapY(name);
    panel.style.setProperty('--sy', sheetY + 'px');
    document.body.classList.toggle('sheet-full', name === 'full');
    $('#handle').setAttribute('aria-label', name === 'full' ? 'Show less of the forecast' : 'Show more of the forecast');
    if (name !== 'full') $('#view').scrollTop = 0;
    applyInsets();
  }
  function applyInsets() {
    if (!isSheet()) { m.setInsets(innerWidth < 900 ? { l: 360, r: 0, t: 0, b: 0 } : { l: 0, r: 0, t: 0, b: 90 }); return; }
    const vis = panel.offsetHeight - (sheetY || 0);
    if (innerWidth >= 600) m.setInsets({ l: 444, r: 0, t: 60, b: 0 });
    else m.setInsets({ l: 0, r: 0, t: 60, b: Math.min(innerHeight * 0.75, vis + 70) });
  }
  (function sheetDrag() {
    let st = null;
    const startOk = e => {
      if (!isSheet()) return false;
      if (e.target.closest('input, .results')) return false;
      if (S.snap === 'full' && e.target.closest('.view')) return false;
      return true;
    };
    panel.addEventListener('pointerdown', e => {
      if (!startOk(e) || e.button > 0) return;
      st = { y: e.clientY, y0: sheetY, t: performance.now(), moved: false, id: e.pointerId };
    });
    addEventListener('pointermove', e => {
      if (!st || e.pointerId !== st.id) return;
      const dy = e.clientY - st.y;
      if (!st.moved && Math.abs(dy) < 6) return;
      if (!st.moved) { st.moved = true; document.body.classList.remove('snapping'); try { panel.setPointerCapture(e.pointerId); } catch (x) {} }
      sheetY = Math.max(0, Math.min(panel.offsetHeight - 120, st.y0 + dy));
      panel.style.setProperty('--sy', sheetY + 'px');
    });
    const end = e => {
      if (!st || e.pointerId !== st.id) return;
      if (st.moved) {
        const v = (e.clientY - st.y) / Math.max(1, performance.now() - st.t);
        const cand = ['full', 'half', 'peek'].map(n => [n, snapY(n)]);
        let target;
        if (Math.abs(v) > 0.6) { const order = ['full', 'half', 'peek'], i = order.indexOf(S.snap); target = order[Math.max(0, Math.min(2, i + (v > 0 ? 1 : -1)))]; }
        else target = cand.reduce((a, c) => Math.abs(c[1] - sheetY) < Math.abs(a[1] - sheetY) ? c : a)[0];
        setSnap(target);
        // swallow the click that ends a drag
        const stop = ev => { ev.stopPropagation(); ev.preventDefault(); }; addEventListener('click', stop, { capture: true, once: true }); setTimeout(() => removeEventListener('click', stop, { capture: true }), 50);
      }
      st = null;
    };
    addEventListener('pointerup', end); addEventListener('pointercancel', end);
    // pulling down at the top of the scrolled sheet brings it back to half
    let ty = null;
    $('#view').addEventListener('touchstart', e => { ty = e.touches[0].clientY; }, { passive: true });
    $('#view').addEventListener('touchmove', e => { if (S.snap === 'full' && $('#view').scrollTop <= 0 && e.touches[0].clientY - ty > 60) { setSnap('half'); ty = 1e9; } }, { passive: true });
    $('#handle').addEventListener('click', () => setSnap(S.snap === 'peek' ? 'half' : S.snap === 'half' ? 'full' : 'peek'));
  })();
  let rz = null;
  addEventListener('resize', () => { clearTimeout(rz); rz = setTimeout(() => { setSnap(S.snap, false); }, 60); });

  // ---------------------------------------------------------------- search
  const qi = $('#q'), res = $('#results');
  function doSearch() {
    const t = searchNorm(qi.value.trim());
    if (!t) { res.hidden = true; return; }
    const hits = D.places.filter(p => searchNorm(`${p.name} ${p.river} ${p.area}`).includes(t)).slice(0, 8);
    res.innerHTML = hits.length ? `<ul class="plist">${hits.map(p => placeRow(p)).join('')}</ul>` : `<p class="empty">No swim place matches “${esc(qi.value)}”. Try a river, a lake or an area.</p>`;
    res.hidden = false;
  }
  qi.addEventListener('input', doSearch);
  qi.addEventListener('focus', () => { if (isSheet() && S.snap !== 'full') setSnap('full'); doSearch(); });
  qi.addEventListener('keydown', e => {
    if (e.key === 'Enter') { const a = res.querySelector('a'); if (a) { location.hash = a.getAttribute('href'); qi.value = ''; res.hidden = true; qi.blur(); } }
    if (e.key === 'Escape') { qi.value = ''; res.hidden = true; }
  });
  document.addEventListener('click', e => { if (!e.target.closest('.search')) res.hidden = true; });
  res.addEventListener('click', e => { if (e.target.closest('a')) { qi.value = ''; res.hidden = true; } });

  // ---------------------------------------------------------------- near me
  function locate() {
    if (!navigator.geolocation) return toast('Location is not available here. Search for a place instead.');
    navigator.geolocation.getCurrentPosition(pos => {
      S.me = { lat: pos.coords.latitude, lon: pos.coords.longitude };
      m.flyTo(S.me.lon, S.me.lat, 9);
      updateNearest();
    }, () => toast('Your location was not shared. Search for a place, or move the map: the nearest place to its centre shows below.'), { timeout: 8000 });
  }
  function toast(t) {
    const el = document.createElement('div'); el.className = 'toast'; el.setAttribute('role', 'status'); el.textContent = t;
    document.body.appendChild(el); setTimeout(() => el.remove(), 4200);
  }
  $('#btn-locate').addEventListener('click', locate);
  $('#zin').addEventListener('click', () => m.zoomBy(1));
  $('#zout').addEventListener('click', () => m.zoomBy(-1));

  // ---------------------------------------------------------------- theme
  function setTheme(t) {
    S.theme = t; document.documentElement.dataset.theme = t; store.set('ss-c-theme', t);
    $('#theme-label').textContent = t === 'night' ? 'Day map' : 'Night map';
    m.setStyle(mapStyle()); render();
  }
  $('#btn-theme').addEventListener('click', () => setTheme(S.theme === 'night' ? 'day' : 'night'));
  $('#theme-label').textContent = S.theme === 'night' ? 'Day map' : 'Night map';

  // ---------------------------------------------------------------- one listener for the panel's actions
  document.addEventListener('click', e => {
    const a = e.target.closest('[data-act], [data-day], [data-layer]');
    if (!a) return;
    if (a.dataset.layer) {
      const k = a.dataset.layer; S.layers[k] = !S.layers[k];
      const p = SS.byId[S.id], pth = p && D.paths[p.id] && D.paths[p.id].length ? D.paths[p.id] : null;
      m.setLayers({ overflows: S.layers.overflows, rain: S.layers.rain, path: S.layers.path && (S.route === 'place' || S.route === 'days') ? pth : null });
      document.querySelectorAll(`[data-layer="${k}"]`).forEach(b => b.setAttribute('aria-checked', S.layers[k]));
      renderMapNote();
      m.draw(); return;
    }
    if (a.dataset.day !== undefined && !a.dataset.act) { setDay(+a.dataset.day); return; }
    const act = a.dataset.act;
    if (act === 'play') togglePlay();
    else if (act === 'intro-close') { store.set('ss-c-intro', 'done'); render(); setSnap('peek'); }
    else if (act === 'intro-open') { store.set('ss-c-intro', ''); render(); setSnap('half'); }
    else if (act === 'locate') locate();
    else if (act === 'theme-night' || act === 'theme-day') setTheme(act.slice(6));
    else if (act === 'layers-close') { $('#layers').hidden = true; $('#btn-layers').setAttribute('aria-expanded', 'false'); }
    else if (act === 'save') { SS.toggleSaved(S.id); render(); }
    else if (act === 'lab-play') {
      if (S.lab.playing) { clearInterval(S.lab.playing); S.lab.playing = null; a.textContent = 'Play'; return; }
      const r = labRoute(); if (S.lab.t >= r.src.h * 1.14) S.lab.t = 0;
      a.textContent = 'Pause';
      S.lab.playing = setInterval(() => { const nt = Math.min(r.src.h * 1.15, S.lab.t + 0.1); labSet(nt); if (nt >= r.src.h * 1.15) { clearInterval(S.lab.playing); S.lab.playing = null; a.textContent = 'Play'; } }, reduced() ? 400 : 60);
    }
  });
  document.addEventListener('input', e => { if (e.target.id === 'labscrub') labSet(+e.target.value); });
  // hovering an overflow row rings it on the map
  document.addEventListener('pointerover', e => {
    const li = e.target.closest('[data-ovf]'); const id = li ? li.dataset.ovf : null;
    if (id !== S.hoverOvf) { S.hoverOvf = id; document.querySelectorAll('[data-ovf]').forEach(x => x.classList.toggle('hl', x.dataset.ovf === id)); m.draw(); }
    const pr = e.target.closest('[data-pid]'); const pid = pr ? pr.dataset.pid : null;
    if (pid !== m.st.hover) { m.st.hover = pid; m.draw(); }
  });
  document.addEventListener('keydown', e => {
    if (e.target.matches('input')) return;
    if (e.key === 'ArrowRight' && e.target.closest('.timeline')) { setDay(S.day + 1); $('#timeline').querySelector(`[data-day="${S.day}"]`).focus(); }
    if (e.key === 'ArrowLeft' && e.target.closest('.timeline')) { setDay(S.day - 1); $('#timeline').querySelector(`[data-day="${S.day}"]`).focus(); }
    if (e.key === 'Escape') { $('#layers').hidden = true; $('#btn-layers').setAttribute('aria-expanded', 'false'); }
  });

  // for screenshots and checks
  window.C = { S, m, setSnap, setDay, setTheme, render, labSet };
  render();
})();
