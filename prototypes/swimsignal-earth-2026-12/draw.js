// SwimSignal Earth, a prototype: the drawing. Four canvases in Leaflet (the site's copy of it): the land's water, the
// forecast field, the marks and the wind. Everything drawn comes from the region's file through model.js; nothing here
// decides what a figure is. window.EarthDraw.
//
// One look for each kind of figure, wherever it is on the map:
//   measured or reported   a solid mark with a white edge
//   predicted              colour with no edge, or a dashed edge
//   missing                an empty, dashed mark, never left out
(function () {
'use strict';
const M = window.EarthModel;
const C = { deep: '#0b434b', deeper: '#07303a', ink: '#0c2a30', paper: '#fff', river: '#2f7f95', lake: '#5fa3b3', lakeEdge: '#2b7284', spill: '#c2302f', quiet: '#5b6470', none: '#7b848c', rain: '#2f6fae', level: '#1d7fa6', high: '#0b3f78', trace: '#0b6e78' };
const LEVEL = { 1: '#2f9e5f', 2: '#d8980a', 3: '#e2622b', 4: '#c2302f' };
const RAINS = [[0, [122, 176, 214, 0]], [.1, [122, 176, 214, 70]], [.5, [92, 152, 203, 120]], [1.5, [58, 116, 186, 155]], [4, [44, 76, 156, 180]], [8, [62, 40, 122, 200]], [16, [104, 24, 92, 215]]];
const WINDS = [[0, [240, 246, 240, 20]], [10, [214, 233, 214, 90]], [20, [164, 211, 196, 130]], [35, [94, 172, 178, 150]], [50, [54, 118, 158, 165]], [70, [66, 66, 132, 180]], [100, [84, 28, 92, 195]]];
const ramp = (r, v) => { let i = 1; while (i < r.length - 1 && v > r[i][0]) i++; const [a, ca] = r[i - 1], [b, cb] = r[i], k = Math.max(0, Math.min(1, (v - a) / (b - a))); return ca.map((x, j) => x + (cb[j] - x) * k); };
const css = c => `rgba(${c.slice(0, 3).map(Math.round)}, ${(c[3] / 255).toFixed(2)})`;
const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

// A canvas Leaflet keeps in place while the map moves, and that draws itself again when it stops.
const Sheet = L.Renderer.extend({
  initialize(paint, opts) { L.Renderer.prototype.initialize.call(this, opts); this._paint = paint; this._layers = {}; },
  _initContainer() { this._container = document.createElement('canvas'); this._container.setAttribute('aria-hidden', 'true'); this._container.style.pointerEvents = 'none'; },
  _destroyContainer() { this._container.remove(); delete this._container; },
  _updatePaths() {}, _onZoomEnd() {},
  _update() { if (this._map._animatingZoom && this._bounds) return; L.Renderer.prototype._update.call(this); const s = this._bounds.getSize(), c = this._container, k = Math.min(2, devicePixelRatio || 1);
    L.DomUtil.setPosition(c, this._bounds.min); c.width = Math.round(s.x * k); c.height = Math.round(s.y * k); c.style.width = s.x + 'px'; c.style.height = s.y + 'px'; this.k = k; this.redraw(); },
  redraw() { if (!this._container || !this._map || !this._bounds) return; const g = this._container.getContext('2d'); g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, this._container.width, this._container.height);
    g.setTransform(this.k, 0, 0, this.k, -this._bounds.min.x * this.k, -this._bounds.min.y * this.k); this._paint(g, this._map, this._bounds); },
});

// Lines are kept once as paths in one zoom's pixels, and scaled: 2,700 rivers are not projected again at every move.
const REF = 12;
function path(map, rings, close) { const p = new Path2D(); for (const r of rings) { for (let i = 0; i < r.length; i += 2) { const q = map.project([r[i], r[i + 1]], REF); i ? p.lineTo(q.x, q.y) : p.moveTo(q.x, q.y); } if (close) p.closePath(); } return p; }
function scaled(g, map, fn) { const k = map.getZoomScale(map.getZoom(), REF), o = map.getPixelOrigin(); g.save(); g.translate(-o.x, -o.y); g.scale(k, k); fn(1 / k); g.restore(); }

function make(el, hooks) {
  const map = L.map(el, { zoomControl: false, attributionControl: false, minZoom: 9, maxZoom: 14, zoomSnap: .5, zoomAnimation: !still(), fadeAnimation: false, inertia: !still(), maxBoundsViscosity: .7, keyboard: true });
  map.setView([54, -2], 10);
  for (const [name, z] of [['base', 200], ['space', 260], ['field', 300], ['water', 320], ['wind', 340], ['marks', 420]]) { const p = map.createPane(name); p.style.zIndex = z; p.style.pointerEvents = 'none'; }
  L.control.zoom({ position: 'topright', zoomInTitle: 'Zoom in', zoomOutTitle: 'Zoom out' }).addTo(map); L.control.scale({ position: 'topright', imperial: false }).addTo(map);
  const S = { doc: null, water: null, view: null, hits: [], base: null, pics: [], places: new Map(), labels: [], hidden: new Set(), paths: null };
  const view = () => hooks.view();

  // ---------------------------------------------------------------- lakes, rivers, and the water above a place
  const water = new Sheet((g, m) => {
    if (!S.paths) return; const v = view(), z = m.getZoom(), up = v.on.upstream && v.picked && v.picked.trace;
    scaled(g, m, px => { g.lineCap = g.lineJoin = 'round';
      if (!v.on.satellite) { g.fillStyle = up ? 'rgba(95, 163, 179, .5)' : C.lake; g.fill(S.paths.lakes, 'evenodd'); }
      g.strokeStyle = C.lakeEdge; g.lineWidth = .9 * px; g.globalAlpha = up ? .4 : .8; g.stroke(S.paths.lakes);
      const w = [.55, 1, 1.9, 3.2].map(x => x * Math.max(.7, Math.min(1.7, (z - 8) / 3)));
      for (let o = z < 10.5 ? 1 : 0; o < 4; o++) { g.globalAlpha = (up ? .3 : 1) * [.45, .7, .9, 1][o]; g.strokeStyle = C.river; g.lineWidth = w[o] * px; g.stroke(S.paths.rivers[o]); }
      g.globalAlpha = 1;
      if (up) { const p = S.trace && S.trace.id === v.picked.id ? S.trace.p : null; if (p) { g.strokeStyle = 'rgba(255,255,255,.9)'; g.lineWidth = 5 * px; g.stroke(p); g.strokeStyle = C.trace; g.lineWidth = 2.2 * px; g.stroke(p); } } });
  }, { pane: 'water', padding: .25 });

  // ---------------------------------------------------------------- the forecast grid: rain or wind, as colour
  const small = document.createElement('canvas');
  const field = new Sheet((g, m) => { const f = S.field; if (!f || !S.doc) return; const v = view();
    const what = v.kind('rain') === 'predicted' && v.on.rain ? 'rain' : v.kind('wind') === 'predicted' && v.on.wind ? 'wind' : null; if (!what) return;
    const h = what === 'rain' ? v.h - 1 : v.h, up = 6, W = (f.nx - 1) * up + 1, H = (f.ny - 1) * up + 1, [s, w, n, e] = f.box; small.width = W; small.height = H;
    const c = small.getContext('2d'), im = c.createImageData(W, H);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const la = n - y / (H - 1) * (n - s), lo = w + x / (W - 1) * (e - w); let q;
      if (what === 'rain') q = ramp(RAINS, f.get('rain', h, la, lo) || 0); else { const a = f.get('u', h, la, lo), b = f.get('v', h, la, lo); q = ramp(WINDS, Math.hypot(a, b)); }
      im.data.set(q, (y * W + x) * 4); }
    c.putImageData(im, 0, 0); const a = m.latLngToLayerPoint([n, w]), b = m.latLngToLayerPoint([s, e]); g.imageSmoothingEnabled = true; g.imageSmoothingQuality = 'high'; g.drawImage(small, a.x, a.y, b.x - a.x, b.y - a.y);
    // The edge of what the model covers here, dashed as every prediction is.
    g.setLineDash([7, 6]); g.strokeStyle = 'rgba(11, 67, 75, .55)'; g.lineWidth = 1.5; g.strokeRect(a.x, a.y, b.x - a.x, b.y - a.y); g.setLineDash([]);
  }, { pane: 'field', padding: .1 });

  // ---------------------------------------------------------------- the marks: gauges, rain, overflows, sensors, names
  const marks = new Sheet((g, m, bounds) => { const d = S.doc; if (!d) return; const v = view(); S.hits = []; const z = m.getZoom(), pt = o => m.latLngToLayerPoint([o.lat, o.lon]), seen = q => bounds.contains(q), big = z >= 11 ? 1 : z >= 10 ? .85 : .7, taken = [];
    const free = b => { for (const t of taken) if (b[0] < t[2] && b[2] > t[0] && b[1] < t[3] && b[3] > t[1]) return false; taken.push(b); return true; };
    const ring = (q, r, fill, edge, w, dash) => { g.beginPath(); g.arc(q.x, q.y, r, 0, 7); if (fill) { g.fillStyle = fill; g.fill(); } if (edge) { g.setLineDash(dash || []); g.strokeStyle = edge; g.lineWidth = w; g.stroke(); g.setLineDash([]); } };
    const hit = (kind, o, q, r) => S.hits.push({ kind, o, x: q.x, y: q.y, r }), chosen = (kind, o) => v.sel && v.sel[0] === kind && v.sel[1] === o.id;
    const above = v.on.upstream && v.picked && v.picked.trace ? new Set(v.picked.trace.overflows) : null;
    for (const p of d.places) { const q = pt(p); taken.push([q.x - 12, q.y - 12, q.x + 12, q.y + 24]); } const pins = taken.length; taken.push(...S.labels);
    if (v.on.notices && v.kind('notices') !== 'none') for (const w of d.waters) { const q = pt(w); if (!seen(q)) continue; ring(q, 6, C.paper, C.ink, 2); hit('water', w, q, 14); if (chosen('water', w)) ring(q, 11, null, C.deep, 3); }
    if (v.on.spills) { const order = { quiet: 0, late: 0, none: 1, off: 1, recent: 2, maybe: 3, on: 4 }, all = d.overflows.map(o => ({ o, s: M.spill(o, d, v.mode, v.i) })).sort((a, b) => order[a.s] - order[b.s]);
      for (const { o, s } of all) { const q = pt(o); if (s === 'late' || !seen(q)) continue; g.globalAlpha = above && !above.has(o.id) ? .25 : 1;
        if (s === 'on') { ring(q, 11 * big, 'rgba(194, 48, 47, .2)'); ring(q, 6.5 * big, C.spill, C.paper, 2); } else if (s === 'maybe') ring(q, 5.5 * big, C.paper, C.spill, 2, [3, 2.5]);
        else if (s === 'recent') ring(q, 4.5 * big, C.paper, C.spill, 2); else if (s === 'quiet') ring(q, (z >= 11 ? 3 : 2), C.quiet, C.paper, 1); else ring(q, (z >= 11 ? 3.5 : 2.5), C.paper, C.none, 1.2, [2, 2]);
        g.globalAlpha = 1; hit('spill', o, q, s === 'on' || s === 'recent' || s === 'maybe' ? 13 : 8); if (chosen('spill', o)) ring(q, 12, null, C.deep, 3); } }
    if (v.on.rain && v.kind('rain') === 'measured') for (const r of d.rain) { const q = pt(r), x = M.rainAt(r, d, v.mode, v.i); if (!seen(q)) continue;
      if (x.kind !== 'measured') ring(q, 5, 'rgba(255,255,255,.7)', C.none, 1.5, [2.5, 2.5]); else if (x.low) ring(q, 5, C.paper, C.none, 1.5, [2.5, 2.5]); else if (!x.mm) ring(q, 4, C.paper, C.rain, 1.5);
      else { const R = (6 + 8 * Math.sqrt(x.mm)) * big; ring(q, R, 'rgba(47, 111, 174, .78)', C.paper, 2); if (R > 10) { g.fillStyle = '#fff'; g.font = '650 12px Figtree, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(x.mm.toFixed(1), q.x, q.y + .5); } taken.push([q.x - R, q.y - R, q.x + R, q.y + R]); }
      hit('rain', r, q, 14); if (chosen('rain', r)) ring(q, 20, null, C.deep, 3); }
    if (v.on.levels && v.kind('levels') !== 'none') for (const o of d.gauges) { const q = pt(o), x = M.level(o, d, v.mode, v.i); if (!seen(q)) continue; if (x.kind === 'none' && v.kind('levels') === 'predicted') continue;
      const w = 9 * big, H = 26 * big, X = q.x - w / 2, Y = q.y - H / 2, dash = x.kind === 'predicted';
      const box = () => { g.beginPath(); g.roundRect(X, Y, w, H, w / 2); };
      box(); g.fillStyle = x.kind === 'none' ? 'rgba(255,255,255,.55)' : 'rgba(255,255,255,.95)'; g.fill();
      if (x.kind !== 'none' && x.x !== null) { const f = Math.max(.06, Math.min(1, x.x)); g.save(); box(); g.clip(); g.fillStyle = x.x > 1 ? C.high : C.level; g.globalAlpha = dash ? .6 : 1; g.fillRect(X, Y + H * (1 - f), w, H * f); g.restore(); }
      box(); g.setLineDash(x.kind === 'measured' ? [] : [3, 2.5]); g.strokeStyle = x.kind === 'none' ? C.none : x.x > 1 ? C.high : C.deep; g.lineWidth = x.x > 1 ? 2.4 : 1.5; g.stroke(); g.setLineDash([]);
      if (x.x > 1) { g.fillStyle = C.high; g.beginPath(); g.moveTo(q.x, Y - 8); g.lineTo(q.x + 6, Y - 1); g.lineTo(q.x - 6, Y - 1); g.fill(); }
      const t = v.on.riverModel && v.mode === 'replay' ? M.trialAt(d, o, v.i) : null;
      if (t && M.share(o, t.p50) !== null) { const y = u => Y + H * (1 - Math.max(-.1, Math.min(1.3, M.share(o, u)))), X2 = X + w + 6; g.fillStyle = 'rgba(12,42,48,.16)'; g.fillRect(X2, y(t.p90), 8, Math.max(2, y(t.p10) - y(t.p90))); g.strokeStyle = C.ink; g.lineWidth = 1; g.setLineDash([2, 2]); g.strokeRect(X2, y(t.p90), 8, Math.max(2, y(t.p10) - y(t.p90))); g.setLineDash([]); g.fillStyle = C.ink; g.fillRect(X2 - 1, y(t.p50) - 1, 10, 2); }
      taken.push([X - 2, Y - 2, X + w + 2, Y + H + 2]); hit('gauge', o, q, 16); if (chosen('gauge', o)) { g.beginPath(); g.roundRect(X - 6, Y - 6, w + 12, H + 12, 10); g.strokeStyle = C.deep; g.lineWidth = 3; g.stroke(); } }
    const label = (text, q, dashed) => { g.font = '650 13px Figtree, sans-serif'; const w = g.measureText(text).width + 14, X = q.x + 14, Y = q.y - 12, b = [X, Y, X + w, Y + 24]; taken.push(b); g.beginPath(); g.roundRect(X, Y, w, 24, 8); g.fillStyle = dashed ? 'rgba(11, 67, 75, .92)' : '#fff'; g.fill(); g.setLineDash(dashed ? [3, 2.5] : []); g.strokeStyle = dashed ? '#fff' : C.deep; g.lineWidth = 1.4; g.stroke(); g.setLineDash([]); g.fillStyle = dashed ? '#fff' : C.ink; g.textAlign = 'left'; g.textBaseline = 'middle'; g.fillText(text, X + 7, Y + 12.5); };
    if (v.on.temp) { for (const s of d.temps) { const q = pt(s), x = M.sensor(s, d, v.mode, v.i); if (!seen(q) || x.kind === 'none') continue; ring(q, 4, C.deep, C.paper, 2); const b = [q.x + 14, q.y - 12, q.x + 62, q.y + 12]; if (chosen('sensor', s) || !taken.slice(pins).some(t => b[0] < t[2] && b[2] > t[0] && b[1] < t[3] && b[3] > t[1])) label(`${x.c.toFixed(1)}°`, q, false); hit('sensor', s, q, 14); }
      for (const p of d.places) if (!S.hidden.has(p.id)) { const q = pt(p), x = M.waterTemp(p, d, v.mode, v.i); if (!seen(q) || x.kind === 'none') continue; const w = 40, b = [q.x + 14, q.y - 12, q.x + 14 + w, q.y + 12]; if (taken.slice(pins).some(t => b[0] < t[2] && b[2] > t[0] && b[1] < t[3] && b[3] > t[1])) continue; label(`~${x.c}°`, q, true); } }
    if (v.on.wind && v.kind('wind') === 'predicted' && S.field) for (const p of d.places) if (!S.hidden.has(p.id)) { const q = pt(p), w = M.weather(p, d, v.h); if (!w || !seen(q)) continue; const b = [q.x - 26, q.y - 40, q.x + 26, q.y - 16]; if (!free(b)) continue; g.beginPath(); g.roundRect(b[0], b[1], 52, 24, 8); g.fillStyle = 'rgba(11, 67, 75, .92)'; g.fill(); g.setLineDash([3, 2.5]); g.strokeStyle = '#fff'; g.lineWidth = 1.2; g.stroke(); g.setLineDash([]);
      g.save(); g.translate(b[0] + 14, q.y - 28); g.rotate((w.from + 180) * Math.PI / 180); g.strokeStyle = '#fff'; g.lineWidth = 1.8; g.beginPath(); g.moveTo(0, 6); g.lineTo(0, -6); g.moveTo(-4, -2); g.lineTo(0, -6); g.lineTo(4, -2); g.stroke(); g.restore(); g.fillStyle = '#fff'; g.font = '650 13px Figtree, sans-serif'; g.textAlign = 'left'; g.textBaseline = 'middle'; g.fillText(String(Math.round(w.kmh)), b[0] + 26, q.y - 27.5); }
    if (v.on.satellite) for (const x of d.satellite) { const q = m.latLngToLayerPoint([x.box[0], x.box[1]]), t = M.isoSaid(x.date); if (z < 10.5) break; g.font = '650 12px Figtree, sans-serif'; const w = g.measureText(t).width + 12; if (m.latLngToLayerPoint([x.box[0], x.box[3]]).x - q.x < w) continue; const b = [q.x + 3, q.y - 23, q.x + 3 + w, q.y - 3]; taken.push(b); g.fillStyle = '#fff'; g.beginPath(); g.roundRect(b[0], b[1], w, 20, 4); g.fill(); g.fillStyle = C.ink; g.textAlign = 'left'; g.textBaseline = 'middle'; g.fillText(t, b[0] + 6, b[1] + 10.5); }
    // Names last, where there is room: lakes on their water, then towns in the order Ordnance Survey lists them (cities first).
    const name = (text, q, font, fill, halo) => { g.font = font; const w = g.measureText(text).width; if (!free([q.x - w / 2 - 12, q.y - 14, q.x + w / 2 + 12, q.y + 14])) return; g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round'; g.strokeStyle = halo; g.lineWidth = 3.5; g.strokeText(text, q.x, q.y); g.fillStyle = fill; g.fillText(text, q.x, q.y); };
    for (const l of [...S.water.lakes].sort((a, b) => b.km2 - a.km2)) if (l.name && l.km2 * 4 ** (z - 11) > 1.2) { const q = m.latLngToLayerPoint(l.at); if (seen(q)) name(l.name.replace(/ \([NS] Basin\)/, ''), q, 'italic 600 13px Figtree, sans-serif', '#0b434b', 'rgba(255,255,255,.75)'); }
    const cap = z < 10.5 ? 24 : z < 11.5 ? 90 : z < 12.5 ? 260 : 9999; S.water.names.slice(0, cap).forEach((n, i) => { const q = m.latLngToLayerPoint([n[1], n[2]]); if (seen(q)) name(n[0].split(',')[0], q, `${i < 12 ? 650 : 500} ${i < 12 ? 14 : 12.5}px Figtree, sans-serif`, '#33474c', 'rgba(240,245,242,.85)'); });
  }, { pane: 'marks', padding: .15 });

  // ---------------------------------------------------------------- the wind, moving. Each streak follows the forecast hour.
  const wc = document.createElement('canvas'); wc.className = 'windc'; wc.setAttribute('aria-hidden', 'true'); let bits = [], raf = 0, last = 0;
  const windOn = () => { if (!S.doc) return false; const v = view(); return v.on.wind && v.kind('wind') === 'predicted' && S.field; };
  function seedWind() { const s = map.getSize(), k = Math.min(1.5, devicePixelRatio || 1); wc.width = s.x * k; wc.height = s.y * k; wc.style.width = s.x + 'px'; wc.style.height = s.y + 'px'; wc._k = k; L.DomUtil.setPosition(wc, map.containerPointToLayerPoint([0, 0]));
    const n = Math.min(900, Math.round(s.x * s.y / 1100)); bits = Array.from({ length: n }, () => ({ x: Math.random() * s.x, y: Math.random() * s.y, a: Math.random() * 90 })); }
  function arrows() { const g = wc.getContext('2d'), s = map.getSize(), v = view(); g.setTransform(wc._k, 0, 0, wc._k, 0, 0); g.clearRect(0, 0, s.x, s.y); g.strokeStyle = 'rgba(7, 48, 58, .6)'; g.lineWidth = 1.5;
    for (let x = 30; x < s.x; x += 54) for (let y = 30; y < s.y; y += 54) { const p = map.containerPointToLatLng([x, y]), w = S.field.wind(v.h, p.lat, p.lng); if (!w) continue; const l = 5 + Math.min(14, w.kmh / 4), a = Math.atan2(-w.v, w.u); g.save(); g.translate(x, y); g.rotate(a); g.beginPath(); g.moveTo(-l, 0); g.lineTo(l, 0); g.moveTo(l - 5, -4); g.lineTo(l, 0); g.lineTo(l - 5, 4); g.stroke(); g.restore(); } }
  function blow(ts) { raf = 0; if (!windOn() || document.hidden) return; raf = requestAnimationFrame(blow); if (ts - last < 32 || map._animatingZoom) return; last = ts;
    const g = wc.getContext('2d'), s = map.getSize(), v = view(), f = S.field; g.setTransform(wc._k, 0, 0, wc._k, 0, 0); g.globalCompositeOperation = 'destination-in'; g.fillStyle = 'rgba(0,0,0,.95)'; g.fillRect(0, 0, s.x, s.y); g.globalCompositeOperation = 'source-over'; g.strokeStyle = 'rgba(255, 255, 255, .95)'; g.lineWidth = 1.5; g.beginPath();
    const a = map.containerPointToLatLng([0, 0]), b = map.containerPointToLatLng([s.x, s.y]);
    for (const p of bits) { const la = a.lat + (b.lat - a.lat) * p.y / s.y, lo = a.lng + (b.lng - a.lng) * p.x / s.x, u = f.get('u', v.h, la, lo); if (u === null || p.a++ > 90) { p.x = Math.random() * s.x; p.y = Math.random() * s.y; p.a = Math.random() * 40; continue; }
      const w = f.get('v', v.h, la, lo), x = p.x + u * .075, y = p.y - w * .075; g.moveTo(p.x, p.y); g.lineTo(x, y); p.x = x; p.y = y; }
    g.stroke(); }
  function wind() { if (!windOn()) { wc.style.display = 'none'; if (raf) cancelAnimationFrame(raf); raf = 0; return; } if (wc.style.display !== 'block' || !bits.length) { wc.style.display = 'block'; seedWind(); } if (still()) arrows(); else if (!raf) raf = requestAnimationFrame(blow); }
  map.getPane('wind').appendChild(wc); wc.style.display = 'none';
  map.on('movestart zoomstart', () => { const g = wc.getContext('2d'); g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, wc.width, wc.height); }); map.on('moveend resize', () => { if (windOn()) { seedWind(); wind(); } });
  document.addEventListener('visibilitychange', wind);
  for (const s of [field, water, marks]) s.addTo(map);

  // ---------------------------------------------------------------- the places: buttons, so a keyboard and a screen reader have them
  function placeMarks() { const d = S.doc, v = view(), names = [], o0 = map.containerPointToLayerPoint([0, 0]); const z = map.getZoom(), at = new Map(d.places.map(p => [p.id, map.latLngToContainerPoint([p.lat, p.lon])]));
    // Places closer than NEAR pixels share one mark with their number on it, in the colour of the highest level among them. The
    // place picked is never folded in, and at the closest zoom nothing is.
    const groups = [], NEAR = 34; for (const p of d.places) { const q = at.get(p.id), alone = z >= 13.5 || (v.picked && v.picked.id === p.id), g = alone ? null : groups.find(o => !o.alone && Math.hypot(at.get(o.p.id).x - q.x, at.get(o.p.id).y - q.y) < NEAR); if (g) g.in.push(p); else groups.push({ p, in: [p], alone }); }
    S.hidden = new Set(groups.flatMap(g => g.in.slice(1).map(p => p.id))); S.groups = new Map(groups.filter(g => g.in.length > 1).map(g => [g.p.id, g.in]));
    for (const p of d.places) { const box_ = S.places.get(p.id).getElement(); if (box_) box_.hidden = S.hidden.has(p.id); if (S.hidden.has(p.id)) continue; const many = S.groups.get(p.id);
      if (many) { const lv = v.on.pollution ? many.map(q => M.pollution(q, d, v.mode, v.i)).filter(x => x.kind === 'predicted').sort((a, b) => b.rank - a.rank)[0] : null, b = box_ && box_.firstChild; if (!b) continue; b.className = `pl many ${lv ? `r${lv.rank}` : 'nolevel'}${v.on.notices && v.kind('notices') !== 'none' && many.some(q => q.poor || q.official.length) ? ' off' : ''}`; b.dataset.n = many.length; b.removeAttribute('aria-pressed'); b.setAttribute('aria-label', `${many.length} places close together: ${many.map(q => q.name).join('; ')}.${lv ? ` Highest level: ${lv.level} risk predicted.` : ''} Zoom in`); box_.style.zIndex = 600; continue; }
      const x = M.pollution(p, d, v.mode, v.i), on = v.picked && v.picked.id === p.id, pol = v.on.pollution, off = v.on.notices && v.kind('notices') !== 'none' && (p.official.length || p.poor);
      const word = !pol ? '' : x.kind === 'predicted' ? `${x.level} risk predicted` : x.plain ? 'no level: no monitored overflow found upstream' : 'no forecast at this time';
      const el = S.places.get(p.id).getElement(); if (!el) continue; const b = el.firstChild; b.className = `pl ${pol && x.kind === 'predicted' ? `r${x.rank}` : pol && x.plain ? 'plain' : 'nolevel'}${on ? ' on' : ''}${off ? ' off' : ''}`;
      b.setAttribute('aria-label', [p.name, word, off && p.official.length ? 'official notice' : off ? 'rated poor by the Environment Agency' : ''].filter(Boolean).join(', ')); b.setAttribute('aria-pressed', String(!!on));
      const q = map.latLngToContainerPoint([p.lat, p.lon]), w = Math.min(180, b.querySelector('span').textContent.length * 6.6 + 18), box = [q.x + 10, q.y - 12, q.x + 10 + w, q.y + 12];
      const show = on || (z >= 10.5 && !v.on.temp && !names.some(n => box[0] < n[2] && box[2] > n[0] && box[1] < n[3] && box[3] > n[1]) && !d.places.some(o => { if (o === p || S.hidden.has(o.id)) return false; const r = map.latLngToContainerPoint([o.lat, o.lon]); return r.x > box[0] - 8 && r.x < box[2] + 8 && r.y > box[1] - 10 && r.y < box[3] + 8; }));
      if (show) names.push(box); b.classList.toggle('named', show); el.style.zIndex = on ? 900 : 500; }
    S.labels = names.map(n => [n[0] + o0.x, n[1] + o0.y, n[2] + o0.x, n[3] + o0.y]); }
  function region(doc, wtr, src) {
    for (const m of S.places.values()) m.remove(); S.places.clear(); for (const m of S.pics) m.remove(); S.pics = []; if (S.base) S.base.remove();
    S.doc = S.paths = null; S.water = wtr; S.field = M.field(doc.field); S.trace = null; bits = [];
    const [s, w, n, e] = doc.box, b = L.latLngBounds([s, w], [n, e]);
    S.base = L.imageOverlay(src.base(doc.id), b, { pane: 'base', className: 'land' }).addTo(map); map.setMaxBounds(b.pad(1));
    S.paths = { lakes: path(map, wtr.lakes.flatMap(l => l.p.flat()), true), rivers: [0, 1, 2, 3].map(o => path(map, wtr.rivers.filter(r => r[0] === o).map(r => r[2]))) };
    for (const p of doc.places) { const m = L.marker([p.lat, p.lon], { keyboard: false, icon: L.divIcon({ className: 'plm', iconSize: [28, 28], iconAnchor: [14, 14], html: '<button type="button" class="pl"><i></i><b></b><span></span></button>' }) }).addTo(map);
      const el = m.getElement(); el.removeAttribute('role'); el.querySelector('span').textContent = p.name.replace(/^River \w+, |^Windermere, |^Ullswater, |^Coniston Water, |^Derwent Water, /, ''); L.DomEvent.disableClickPropagation(el); el.firstChild.addEventListener('click', () => { const g = S.groups && S.groups.get(p.id); if (g) hooks.near(g); else hooks.pick(p.id); }); S.places.set(p.id, m); }
    for (const x of doc.satellite) { const [a, c, d, f] = x.box, m = L.imageOverlay(src.picture(x.img), [[a, c], [d, f]], { pane: 'space', className: 'pic', alt: `${x.lake} from a satellite on ${M.isoSaid(x.date)}` }); m._d = x; S.pics.push(m); }
    S.doc = doc;   // last: Leaflet redraws while the marks are being put in
  }
  function draw(what) { if (!S.doc) return; const v = view();
    if (v.on.upstream && v.picked && v.picked.trace && (!S.trace || S.trace.id !== v.picked.id)) { const lines = v.picked.trace.lines.map(M.decode); S.trace = { id: v.picked.id, p: path(map, lines.map(l => l.flat())), box: L.latLngBounds(lines.flat()) }; }
    for (const m of S.pics) { const want = v.on.satellite, has = map.hasLayer(m); if (want && !has) m.addTo(map); else if (!want && has) m.remove(); }
    if (what !== 'time') water.redraw(); field.redraw(); placeMarks(); marks.redraw(); wind(); }
  map.on('dragstart', () => hooks.moved());
  map.on('moveend', () => { if (S.doc) { placeMarks(); marks.redraw(); } });
  // The nearest mark within reach of a tap; the places are buttons and take their own.
  map.on('click', e => { const q = map.mouseEventToLayerPoint(e.originalEvent); let b = null, d = 1e9; for (const h of S.hits) { const r = Math.hypot(h.x - q.x, h.y - q.y); if (r <= Math.max(h.r, matchMedia('(pointer: coarse)').matches ? 20 : 0) && r < d) { d = r; b = h; } } hooks.tap(b ? [b.kind, b.o.id] : null); });
  map.on('mousemove', e => { const q = map.mouseEventToLayerPoint(e.originalEvent); el.classList.toggle('over', S.hits.some(h => Math.hypot(h.x - q.x, h.y - q.y) <= h.r)); });
  const go = (at, zoom, pad) => { const z = zoom || Math.max(map.getZoom(), 11.5); let c = L.latLng(at); if (pad) { const p = map.project(c, z).add([(pad.right - pad.left) / 2, (pad.bottom - pad.top) / 2]); c = map.unproject(p, z); } map.setView(c, z, { animate: !still() }); };
  const fit = (box, pad) => map.fitBounds(box, { paddingTopLeft: [pad.left + 20, pad.top + 20], paddingBottomRight: [pad.right + 20, pad.bottom + 20], maxZoom: 13, animate: !still() });
  return { map, region, draw, go, fit, state: S, traceBox: () => S.trace && S.trace.box };
}
window.EarthDraw = { make, C, LEVEL, RAINS, WINDS, css, still };
})();
