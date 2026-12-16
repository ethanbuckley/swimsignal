/* Prototype C's copy of ../shared/map.js, extended (the shared file is unchanged). Additions, each marked "C:":
 * setStyle (night and day basemaps), river glow, a hook to draw the overflow layer with shapes (style.drawOverflows,
 * with the 14,214 points bucketed by status once), a glow under the traced path, insets so a fly-to centres the
 * place in the part of the map that the panel or sheet leaves visible, style.drawLabels after the markers, and
 * visibleCenter().
 *
 * SwimSignal redesign prototypes: a small vector map drawn on a canvas.
 *
 * Why not tiles: the live site pays nothing for CARTO's raster tiles today, but CARTO's free basemaps are licensed
 * for non-commercial use only, and every raster provider draws roads and towns first and water second. This map
 * draws only what a swimmer needs: land, lakes, and the river network from OS Open Rivers (Open Government Licence),
 * coloured by the direction's own style, with no third-party request at all. It is a prototype of the idea; a
 * production version would serve vector tiles (PMTiles, self-hosted) through MapLibre GL. See ../README.md.
 *
 *   const m = SSMap.create(el, { style, places, onPick, onHover, center:[lon,lat], zoom });
 *   m.flyTo(lon, lat, zoom); m.setDay(i); m.setLayers({ overflows: true }); m.redraw();
 *
 * Interaction: drag to pan, wheel or pinch to zoom, double-click or double-tap to zoom in, keyboard arrows and
 * + / - when the map has focus. Transitions respect prefers-reduced-motion.
 */
(function () {
  const G = window.SS_GEO, D = window.SS_DATA;
  const RAD = Math.PI / 180;
  const mx = lon => (lon + 180) / 360;
  const my = lat => { const s = Math.sin(lat * RAD); return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI); };
  const lonOf = x => x * 360 - 180;
  const latOf = y => { const n = Math.PI - 2 * Math.PI * y; return Math.atan(Math.sinh(n)) / RAD; };
  const reduced = () => window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Pre-project the basemap once: every line and polygon to world units (0..1), with its bounding box.
  function prep(arr) {
    return arr.map(flat => {
      const n = flat.length / 2, xs = new Float64Array(n), ys = new Float64Array(n);
      let x0 = 1, y0 = 1, x1 = 0, y1 = 0;
      for (let i = 0; i < n; i++) {
        const x = mx(flat[2 * i]), y = my(flat[2 * i + 1]);
        xs[i] = x; ys[i] = y;
        if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
      }
      return { xs, ys, x0, y0, x1, y1 };
    });
  }
  let BASE = null;
  function base() {
    if (BASE) return BASE;
    BASE = { land: prep(G.land), lakes: prep(G.lakes), r1: prep(G.r1), r2: prep(G.r2), r3: prep(G.r3) };
    BASE.over = D.overflows.map(o => ({ x: mx(o[1]), y: my(o[0]), c: o[2] }));
    // C: bucket by status once, so each paint walks only the codes it draws
    BASE.byCode = { 0: [], 1: [], 2: [], 3: [] };
    for (const o of BASE.over) BASE.byCode[o.c].push(o);
    return BASE;
  }

  const DEFAULT_STYLE = {
    sea: '#dfe7ea', land: '#f4f1ea', landEdge: '#cfd6d6', lake: '#c9dbe2', lakeEdge: '#aac3cc',
    river: ['#6f9fb3', '#8fb5c4', '#a9c6d1'], riverW: [1.6, 1.0, 0.7], showR2: 7.2, showR3: 9.0,
    overflow: { 1: '#a3322c', 2: '#c77a2a', 3: '#9aa3a8', 0: '#7c8a91' },
  };

  function create(el, opt) {
    let style = Object.assign({}, DEFAULT_STYLE, opt.style || {});
    const canvas = document.createElement('canvas');
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', opt.label || 'Map of swim places. Use the list for the same places in text.');
    canvas.tabIndex = 0;
    canvas.style.cssText = 'display:block;width:100%;height:100%;touch-action:none;outline-offset:-3px;cursor:grab';
    el.appendChild(canvas);
    const ctx = canvas.getContext('2d');
    const B = base();
    const st = {
      x: mx(opt.center ? opt.center[0] : -2.6), y: my(opt.center ? opt.center[1] : 54.2), z: opt.zoom || 5.6,
      w: 0, h: 0, dpr: 1, day: 0, layers: Object.assign({ overflows: false, rivers: true, rain: false, path: null }, opt.layers || {}),
      selected: null, hover: null, places: opt.places || [], anim: null, inset: { l: 0, r: 0, t: 0, b: 0 },
    };
    const scale = () => 256 * Math.pow(2, st.z);
    const toScreen = (x, y) => [(x - st.x) * scale() + st.w / 2, (y - st.y) * scale() + st.h / 2];
    const toWorld = (sx, sy) => [(sx - st.w / 2) / scale() + st.x, (sy - st.h / 2) / scale() + st.y];
    const clampZ = z => Math.max(opt.minZoom || 4.6, Math.min(opt.maxZoom || 13, z));

    function resize() {
      const r = el.getBoundingClientRect();
      st.dpr = Math.min(window.devicePixelRatio || 1, 2);
      st.w = Math.max(1, r.width); st.h = Math.max(1, r.height);
      canvas.width = Math.round(st.w * st.dpr); canvas.height = Math.round(st.h * st.dpr);
      draw();
    }

    function path(g, close) {
      const s = scale(), ox = st.w / 2 - st.x * s, oy = st.h / 2 - st.y * s;
      ctx.moveTo(g.xs[0] * s + ox, g.ys[0] * s + oy);
      for (let i = 1; i < g.xs.length; i++) ctx.lineTo(g.xs[i] * s + ox, g.ys[i] * s + oy);
      if (close) ctx.closePath();
    }
    function visible(g, vx0, vy0, vx1, vy1) { return !(g.x1 < vx0 || g.x0 > vx1 || g.y1 < vy0 || g.y0 > vy1); }

    let pending = false;
    function draw() {
      if (pending) return;
      pending = true;
      requestAnimationFrame(() => { pending = false; paint(); });
    }
    function paint() {
      const { w, h, dpr } = st;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = style.sea; ctx.fillRect(0, 0, w, h);
      const [vx0, vy0] = toWorld(0, 0), [vx1, vy1] = toWorld(w, h);
      // land
      ctx.beginPath();
      for (const g of B.land) if (visible(g, vx0, vy0, vx1, vy1)) path(g, true);
      ctx.fillStyle = style.land; ctx.fill();
      if (style.landEdge) { ctx.strokeStyle = style.landEdge; ctx.lineWidth = 0.8; ctx.stroke(); }
      if (style.hillshade) style.hillshade(ctx, st);
      // lakes
      ctx.beginPath();
      for (const g of B.lakes) if (visible(g, vx0, vy0, vx1, vy1)) path(g, true);
      ctx.fillStyle = style.lake; ctx.fill();
      if (style.lakeEdge) { ctx.strokeStyle = style.lakeEdge; ctx.lineWidth = 0.6; ctx.stroke(); }
      // rivers, finer tiers as the map zooms in
      if (st.layers.rivers) {
        ctx.lineCap = 'round'; ctx.lineJoin = 'round';
        const tiers = [['r1', 0]];
        if (st.z >= style.showR2) tiers.push(['r2', 1]);
        if (st.z >= style.showR3) tiers.push(['r3', 2]);
        for (const [k, i] of tiers.reverse()) {
          ctx.beginPath();
          for (const g of B[k]) if (visible(g, vx0, vy0, vx1, vy1)) path(g, false);
          const lw = style.riverW[i] * Math.max(0.7, Math.min(2.2, (st.z - 4) / 3.2));
          // C: a soft glow under the main rivers (night style), drawn as one wider translucent stroke
          if (style.riverGlow && style.riverGlow[i]) {
            ctx.strokeStyle = style.riverGlow[i]; ctx.lineWidth = lw * (style.glowW || 4.5); ctx.stroke();
          }
          ctx.strokeStyle = style.river[i];
          ctx.lineWidth = lw;
          ctx.stroke();
        }
      }
      // a place's traced river path (the water that reaches it)
      if (st.layers.path && st.layers.path.length) {
        ctx.save();
        ctx.beginPath();
        for (const flat of st.layers.path) {
          for (let i = 0; i < flat.length; i += 2) {
            const [sx, sy] = toScreen(mx(flat[i]), my(flat[i + 1]));
            if (i === 0) ctx.moveTo(sx, sy); else ctx.lineTo(sx, sy);
          }
        }
        if (style.pathGlow) { ctx.strokeStyle = style.pathGlow; ctx.lineWidth = (style.pathWidth || 3.2) * 4; ctx.stroke(); }
        ctx.strokeStyle = style.pathColor || '#0f6f78'; ctx.lineWidth = style.pathWidth || 3.2; ctx.globalAlpha = 0.95;
        ctx.stroke(); ctx.restore();
      }
      // forecast rain at each place for the chosen day, as a soft disc (only where the forecast has it)
      if (st.layers.rain && style.drawRain) style.drawRain(ctx, st, toScreen, mx, my);
      // overflows: discharging now, stopped within 48 h, no current reading
      if (st.layers.overflows && style.drawOverflows) style.drawOverflows(ctx, B.byCode, st, toScreen, [vx0, vy0, vx1, vy1]);
      else if (st.layers.overflows) {
        const r = Math.max(1.4, Math.min(4, (st.z - 4) * 0.7));
        for (const code of [0, 3, 2, 1]) {
          if (code === 0 && st.z < 8) continue;
          ctx.fillStyle = style.overflow[code];
          ctx.beginPath();
          for (const o of B.over) {
            if (o.c !== code || o.x < vx0 || o.x > vx1 || o.y < vy0 || o.y > vy1) continue;
            const [sx, sy] = toScreen(o.x, o.y);
            const rr = code === 1 ? r + 1.2 : r;
            ctx.moveTo(sx + rr, sy); ctx.arc(sx, sy, rr, 0, 2 * Math.PI);
          }
          ctx.fill();
        }
      }
      if (style.drawOverlay) style.drawOverlay(ctx, st, toScreen, mx, my);
      // places, clustered when they crowd (grid clustering in screen space)
      st.drawn = [];
      const cell = typeof style.clusterPx === 'function' ? style.clusterPx(st) : (style.clusterPx || 34);   // C: may depend on zoom
      const clusters = new Map();
      for (const p of st.places) {
        const [sx, sy] = toScreen(mx(p.lon), my(p.lat));
        if (sx < -40 || sy < -40 || sx > w + 40 || sy > h + 40) continue;
        const key = st.z < (style.clusterUntil || 7.4) ? Math.floor(sx / cell) + ':' + Math.floor(sy / cell) : p.id;
        if (!clusters.has(key)) clusters.set(key, []);
        clusters.get(key).push({ p, sx, sy });
      }
      for (const items of clusters.values()) {
        if (items.length === 1 || items.some(i => i.p.id === st.selected)) {
          for (const it of items) { style.drawPlace(ctx, it.p, it.sx, it.sy, st, it.p.id === st.selected, it.p.id === st.hover); st.drawn.push({ p: it.p, sx: it.sx, sy: it.sy, r: 14 }); }
        } else {
          const sx = items.reduce((a, i) => a + i.sx, 0) / items.length, sy = items.reduce((a, i) => a + i.sy, 0) / items.length;
          style.drawCluster(ctx, items.map(i => i.p), sx, sy, st);
          st.drawn.push({ cluster: items.map(i => i.p), sx, sy, r: 18 });
        }
      }
      if (style.drawLabels) style.drawLabels(ctx, st.drawn, st);
      if (style.drawTop) style.drawTop(ctx, st, toScreen, mx, my);
      if (opt.onDraw) opt.onDraw(st);
    }

    function hit(sx, sy) {
      let best = null, bd = 1e9;
      for (const d of st.drawn || []) {
        const dd = Math.hypot(d.sx - sx, d.sy - sy);
        if (dd < Math.max(d.r, 22) && dd < bd) { bd = dd; best = d; }   // 44 px touch target
      }
      return best;
    }

    // ---- motion
    function animateTo(tx, ty, tz, ms) {
      if (st.anim) cancelAnimationFrame(st.anim);
      if (reduced() || !ms) { st.x = tx; st.y = ty; st.z = tz; draw(); return; }
      const x0 = st.x, y0 = st.y, z0 = st.z, t0 = performance.now();
      const ease = t => t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
      const step = now => {
        const t = Math.min(1, (now - t0) / ms), e = ease(t);
        st.x = x0 + (tx - x0) * e; st.y = y0 + (ty - y0) * e;
        // a gentle zoom-out in the middle of a long move, as a map app does
        const far = Math.hypot(tx - x0, ty - y0) * 256 * Math.pow(2, z0);
        const dip = far > st.w ? Math.min(1.6, Math.log2(far / st.w) + 0.4) : 0;
        st.z = z0 + (tz - z0) * e - dip * Math.sin(Math.PI * e);
        paint();
        if (t < 1) st.anim = requestAnimationFrame(step); else st.anim = null;
      };
      st.anim = requestAnimationFrame(step);
    }
    // C: the centre of the part of the map the panel or sheet leaves visible, in screen pixels
    const vcx = () => (st.inset.l + st.w - st.inset.r) / 2, vcy = () => (st.inset.t + st.h - st.inset.b) / 2;
    function flyTo(lon, lat, z, ms = 900) {
      const tz = clampZ(z ?? st.z), s = 256 * Math.pow(2, tz);
      animateTo(mx(lon) - (vcx() - st.w / 2) / s, my(lat) - (vcy() - st.h / 2) / s, tz, ms);
    }
    function fit(points, pad = 60, maxZ = 11) {
      if (!points.length) return;
      const xs = points.map(p => mx(p.lon)), ys = points.map(p => my(p.lat));
      const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
      const aw = Math.max(80, st.w - st.inset.l - st.inset.r), ah = Math.max(80, st.h - st.inset.t - st.inset.b);
      const zx = Math.log2(Math.max(40, aw - 2 * pad) / 256 / Math.max(1e-6, x1 - x0));
      const zy = Math.log2(Math.max(40, ah - 2 * pad) / 256 / Math.max(1e-6, y1 - y0));
      const tz = clampZ(Math.min(zx, zy, maxZ)), s = 256 * Math.pow(2, tz);
      animateTo((x0 + x1) / 2 - (vcx() - st.w / 2) / s, (y0 + y1) / 2 - (vcy() - st.h / 2) / s, tz, 700);
    }
    function zoomAt(sx, sy, dz) {
      const [wx, wy] = toWorld(sx, sy);
      st.z = clampZ(st.z + dz);
      const s = scale();
      st.x = wx - (sx - st.w / 2) / s; st.y = wy - (sy - st.h / 2) / s;
      draw();
    }

    // ---- input
    const ptrs = new Map();
    let drag = null, moved = false, lastTap = 0;
    canvas.addEventListener('pointerdown', e => {
      canvas.setPointerCapture(e.pointerId);
      ptrs.set(e.pointerId, [e.offsetX, e.offsetY]);
      if (st.anim) { cancelAnimationFrame(st.anim); st.anim = null; }
      if (ptrs.size === 1) { drag = { sx: e.offsetX, sy: e.offsetY, x: st.x, y: st.y }; moved = false; canvas.style.cursor = 'grabbing'; }
      else if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; drag = { pinch: Math.hypot(a[0] - b[0], a[1] - b[1]), z: st.z, cx: (a[0] + b[0]) / 2, cy: (a[1] + b[1]) / 2 }; }
    });
    canvas.addEventListener('pointermove', e => {
      if (ptrs.has(e.pointerId)) ptrs.set(e.pointerId, [e.offsetX, e.offsetY]);
      if (drag && ptrs.size === 1 && !drag.pinch) {
        const dx = e.offsetX - drag.sx, dy = e.offsetY - drag.sy;
        if (Math.abs(dx) + Math.abs(dy) > 4) moved = true;
        st.x = drag.x - dx / scale(); st.y = drag.y - dy / scale(); draw();
      } else if (drag && drag.pinch && ptrs.size === 2) {
        const [a, b] = [...ptrs.values()];
        const d = Math.hypot(a[0] - b[0], a[1] - b[1]);
        const target = clampZ(drag.z + Math.log2(d / drag.pinch));
        zoomAt(drag.cx, drag.cy, target - st.z); moved = true;
      } else if (!drag) {
        const h = hit(e.offsetX, e.offsetY);
        const id = h && h.p ? h.p.id : null;
        canvas.style.cursor = h ? 'pointer' : 'grab';
        if (id !== st.hover) { st.hover = id; draw(); if (opt.onHover) opt.onHover(h ? h.p : null, e.offsetX, e.offsetY); }
      }
    });
    const end = e => {
      ptrs.delete(e.pointerId);
      canvas.style.cursor = 'grab';
      if (ptrs.size === 0) {
        if (!moved && drag && !drag.pinch) {
          const now = performance.now();
          const h = hit(e.offsetX, e.offsetY);
          if (h && h.cluster) fit(h.cluster, 80, 12);
          else if (h && h.p) { if (opt.onPick) opt.onPick(h.p); }
          else if (now - lastTap < 320) animateTo(...toWorld(e.offsetX, e.offsetY), clampZ(st.z + 1), 300);
          else if (opt.onPick && opt.pickNothing) opt.onPick(null);
          lastTap = now;
        }
        drag = null;
      } else if (ptrs.size === 1) { const [p] = [...ptrs.values()]; drag = { sx: p[0], sy: p[1], x: st.x, y: st.y }; }
    };
    canvas.addEventListener('pointerup', end);
    canvas.addEventListener('pointercancel', end);
    canvas.addEventListener('pointerleave', () => { if (st.hover) { st.hover = null; draw(); if (opt.onHover) opt.onHover(null); } });
    canvas.addEventListener('wheel', e => { e.preventDefault(); zoomAt(e.offsetX, e.offsetY, -e.deltaY * (e.ctrlKey ? 0.012 : 0.0028)); }, { passive: false });
    canvas.addEventListener('keydown', e => {
      const step = 80 / scale();
      const k = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
      if (k) { st.x += k[0]; st.y += k[1]; draw(); e.preventDefault(); }
      else if (e.key === '+' || e.key === '=') { zoomAt(st.w / 2, st.h / 2, 0.5); e.preventDefault(); }
      else if (e.key === '-') { zoomAt(st.w / 2, st.h / 2, -0.5); e.preventDefault(); }
    });
    new ResizeObserver(resize).observe(el);
    resize();

    return {
      el, canvas, st, draw, flyTo, fit, zoomBy: dz => animateTo(st.x, st.y, clampZ(st.z + dz), 250),
      setDay(i) { st.day = i; draw(); },
      setLayers(l) { Object.assign(st.layers, l); draw(); },
      setPlaces(ps) { st.places = ps; draw(); },
      setStyle(s2) { style = Object.assign({}, DEFAULT_STYLE, s2); draw(); },
      setInsets(i) { Object.assign(st.inset, i); },
      visibleCenter() { const [x, y] = toWorld(vcx(), vcy()); return [lonOf(x), latOf(y)]; },
      visibleBounds() { const [a, b] = toWorld(st.inset.l, st.inset.t), [c, d] = toWorld(st.w - st.inset.r, st.h - st.inset.b); return [lonOf(a), latOf(d), lonOf(c), latOf(b)]; },
      isAnimating: () => !!st.anim,
      select(id) { st.selected = id; draw(); },
      project: (lon, lat) => toScreen(mx(lon), my(lat)),
      center: () => [lonOf(st.x), latOf(st.y)],
    };
  }

  window.SSMap = { create, mx, my, lonOf, latOf };
})();
