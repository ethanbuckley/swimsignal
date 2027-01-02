// The Explore map: Great Britain drawn on one canvas from files in map/ (tools/basemap.py), so it needs no tile provider
// and no signal. Drag, pinch, wheel and double tap. Points are the caller's: it says how each is drawn.
//   const m = new WaterMap(canvas, { base: 'map/', look: 'dark', onTap(point | null), onMove() })
//   m.points = [{ id, lat, lon, ... }]; m.drawPoint = (ctx, p, x, y, m) => radius; m.fly({ lat, lon, z })
'use strict';
class WaterMap {
  constructor(canvas, o = {}) {
    Object.assign(this, { c: canvas, g: canvas.getContext('2d'), base: 'map/', look: 'dark', points: [], drawPoint: null, onTap: null, onMove: null, under: null, still: false, pad: { top: 0, bottom: 0 }, v: { lat: 54.4, lon: -3.1, z: 5.75 } }, o);
    this.tiles = new Map(); this.cells = new Map(); this.meta = null; this.big = null;
    this.ready = Promise.all([this.json('map.json'), this.json('water.json')]).then(([m, w]) => { this.meta = m; this.big = WaterMap.unpack(w); this.has = new Set(m.cells); this.draw(); });
    if (!this.still) this.wire();
    this.resize();
    if (window.ResizeObserver) new ResizeObserver(() => this.resize()).observe(canvas);
  }
  json(f) { const get = u => fetch(u).then(r => r.json()); if (typeof CONFIG === 'undefined' || !CONFIG.joined) return get(this.base + f); WaterMap.all = WaterMap.all || get(`${this.base}all.json`); return WaterMap.all.then(a => a[f]); }
  static merc(lat) { return Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360)) * 180 / Math.PI; }
  static unmerc(y) { return Math.atan(Math.exp(y * Math.PI / 180)) * 360 / Math.PI - 90; }
  // Steps of 1e-4 degrees to mercator degrees, with each shape's own box, so what is out of sight is skipped.
  static line(a) {
    let la = 0, lo = 0; const n = a.length / 2, p = new Float32Array(a.length); let w = 1e9, e = -1e9, s = 1e9, t = -1e9;
    for (let i = 0; i < n; i++) { la += a[2 * i]; lo += a[2 * i + 1]; const x = lo / 1e4, y = WaterMap.merc(la / 1e4); p[2 * i] = x; p[2 * i + 1] = y; w = Math.min(w, x); e = Math.max(e, x); s = Math.min(s, y); t = Math.max(t, y); }
    return { p, w, e, s, t };
  }
  static unpack(d) { return { r: d.r.map(([name, km, a]) => ({ name, km, ...WaterMap.line(a) })), l: d.l.map(([name, km2, rings, lat, lon]) => ({ name, km2, lat, lon, rings: rings.map(WaterMap.line) })) }; }
  resize() { const r = this.c.getBoundingClientRect(), d = Math.min(window.devicePixelRatio || 1, 3); if (!r.width) return; const w = this.c.clientWidth, h = this.c.clientHeight; this.w = w; this.h = h; this.d = d; this.c.width = w * d; this.c.height = h * d; this.draw(true); }
  get k() { return 256 * 2 ** this.v.z / 360; }                                    // pixels in a degree of longitude
  get mid() { return [this.w / 2, (this.pad.top + this.h - this.pad.bottom) / 2]; }
  xy(lat, lon) { const [cx, cy] = this.mid; return [(lon - this.v.lon) * this.k + cx, (WaterMap.merc(this.v.lat) - WaterMap.merc(lat)) * this.k + cy]; }
  ll(x, y) { const [cx, cy] = this.mid; return [WaterMap.unmerc(WaterMap.merc(this.v.lat) - (y - cy) / this.k), (x - cx) / this.k + this.v.lon]; }
  clamp() { const v = this.v; v.z = Math.min(12.4, Math.max(4.9, v.z)); v.lat = Math.min(59, Math.max(49.9, v.lat)); v.lon = Math.min(1.9, Math.max(-7.6, v.lon)); }
  set(v) { Object.assign(this.v, v); this.clamp(); this.draw(); }
  fly(to, ms = 900) {
    cancelAnimationFrame(this.fa); const a = { ...this.v }, b = { ...this.v, ...to }, t0 = performance.now();
    if (!ms || matchMedia('(prefers-reduced-motion: reduce)').matches) return this.set(b);
    const far = Math.hypot(b.lat - a.lat, b.lon - a.lon), dip = Math.min(1.6, far * 0.5) * (Math.min(a.z, b.z) > 6.4 ? 1 : 0);
    const go = now => { const t = Math.min(1, (now - t0) / ms), e = t < .5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2; this.set({ lat: a.lat + (b.lat - a.lat) * e, lon: a.lon + (b.lon - a.lon) * e, z: a.z + (b.z - a.z) * e - dip * Math.sin(Math.PI * e) }); if (t < 1) this.fa = requestAnimationFrame(go); };
    this.fa = requestAnimationFrame(go);
  }
  fit(pts, pad = 40, ms = 700) {
    if (!pts.length) return; const la = pts.map(p => WaterMap.merc(p.lat)), lo = pts.map(p => p.lon), w = Math.max(...lo) - Math.min(...lo), h = Math.max(...la) - Math.min(...la);
    const k = Math.min((this.w - 2 * pad) / (w || .05), (this.h - this.pad.top - this.pad.bottom - 2 * pad) / (h || .05));
    this.fly({ lat: WaterMap.unmerc((Math.max(...la) + Math.min(...la)) / 2), lon: (Math.max(...lo) + Math.min(...lo)) / 2, z: Math.min(10.5, Math.log2(k * 360 / 256)) }, ms);
  }
  tile(name) { let t = this.tiles.get(name); if (!t) { t = new Image(); t.onload = () => { t.ok = true; this.draw(); }; t.src = `${this.base}${name}.webp`; this.tiles.set(name, t); } return t; }
  cell(id) { if (!this.has.has(id)) return null; let c = this.cells.get(id); if (c === undefined) { this.cells.set(id, null); this.json(`w${id}.json`).then(d => { this.cells.set(id, WaterMap.unpack(d)); this.draw(); }); return null; } return c; }
  draw(now) { if (now) { cancelAnimationFrame(this.ra); this.ra = 0; return this.paint(); } if (!this.ra) this.ra = requestAnimationFrame(() => { this.ra = 0; this.paint(); }); }
  static LOOK = { dark: { sea: '#06212b', river: '#6cc9dd', lake: '#3f9fb8', label: 'rgba(214,240,240,.72)', halo: 'rgba(6,33,43,.85)', town: 'rgba(214,240,240,.5)' }, light: { sea: '#bcd3d8', river: '#3b8ea6', lake: '#5fa9bd', label: '#1c5566', halo: 'rgba(237,244,243,.9)', town: 'rgba(12,42,48,.55)' } };
  static TOWNS = [['London', 51.507, -.128, 1], ['Manchester', 53.48, -2.243, 1], ['Birmingham', 52.48, -1.9, 1], ['Edinburgh', 55.95, -3.19, 1], ['Cardiff', 51.48, -3.18, 1], ['Newcastle', 54.978, -1.612, 1], ['Bristol', 51.455, -2.588, 2], ['Leeds', 53.8, -1.549, 2], ['Inverness', 57.478, -4.225, 1], ['Exeter', 50.722, -3.534, 1], ['Norwich', 52.63, 1.297, 1], ['Oxford', 51.752, -1.258, 2], ['Cambridge', 52.205, .121, 2], ['York', 53.96, -1.087, 2], ['Glasgow', 55.861, -4.25, 2], ['Kendal', 54.328, -2.746, 3], ['Keswick', 54.601, -3.135, 3], ['Ambleside', 54.432, -2.962, 4], ['Penrith', 54.664, -2.752, 3], ['Ilkley', 53.925, -1.822, 3], ['Harrogate', 53.992, -1.542, 3], ['Skipton', 53.962, -2.017, 3], ['Grassington', 54.071, -2.001, 4], ['Bath', 51.381, -2.359, 3], ['Hereford', 52.056, -2.715, 3], ['Shrewsbury', 52.708, -2.754, 3], ['Sheffield', 53.381, -1.47, 2], ['Plymouth', 50.375, -4.143, 2], ['Southampton', 50.909, -1.404, 2], ['Nottingham', 52.954, -1.158, 2], ['Lancaster', 54.047, -2.801, 3], ['Carlisle', 54.893, -2.935, 2], ['Ashburton', 50.516, -3.756, 4], ['Reading', 51.454, -.978, 3], ['Guildford', 51.236, -.57, 3], ['Winchester', 51.063, -1.308, 3], ['Aviemore', 57.19, -3.83, 3], ['Perth', 56.395, -3.43, 2], ['Coniston', 54.369, -3.075, 4], ['Buxton', 53.259, -1.911, 3], ['Wetherby', 53.928, -1.386, 4], ['Otley', 53.905, -1.69, 4]];
  paint() {
    const { g, w, h, d } = this; if (!w) return; const L = WaterMap.LOOK[this.look], k = this.k, z = this.v.z;
    g.setTransform(d, 0, 0, d, 0, 0); g.fillStyle = L.sea; g.fillRect(0, 0, w, h); if (!this.meta) return;
    const m = this.meta, [cx, cy] = this.mid, ox = cx - this.v.lon * k, oy = cy + WaterMap.merc(this.v.lat) * k, X = x => x * k + ox, Y = y => oy - y * k;
    const px = 256 * 2 ** m.zoom / 360, s = k / px, x0 = X(m.west), y0 = Y(WaterMap.merc(m.north)); g.imageSmoothingQuality = 'high';
    for (const [r, c, tw, th] of m.tiles) { const x = x0 + c * m.tile * s, y = y0 + r * m.tile * s; if (x > w || y > h || x + tw * s < 0 || y + th * s < 0) continue; const t = this.tile(`${this.look}-${r}-${c}`); if (t.ok) g.drawImage(t, x, y, tw * s + .6, th * s + .6); }
    const box = { w: (0 - ox) / k, e: (w - ox) / k, t: oy / k, s: (oy - h) / k }, seen = q => q.e > box.w && q.w < box.e && q.t > box.s && q.s < box.t;
    // Near enough, the finer lines take over; until they have come, the coarse ones stay.
    let sets = [this.big];
    if (z >= 8.4) { const near = [], a = Math.floor(WaterMap.unmerc(box.s)), b = Math.floor(WaterMap.unmerc(box.t)); let all = true; for (let i = a; i <= b; i++) for (let j = Math.floor(box.w); j <= Math.floor(box.e); j++) { const id = `${i}_${j}`; if (!this.has.has(id)) continue; const c = this.cell(id); if (c) near.push(c); else all = false; } if (all) sets = near; }
    const path = q => { const p = q.p; g.moveTo(X(p[0]), Y(p[1])); for (let i = 2; i < p.length; i += 2) g.lineTo(X(p[i]), Y(p[i + 1])); };
    g.lineJoin = g.lineCap = 'round'; g.fillStyle = L.lake;
    for (const set of sets) { g.beginPath(); for (const l of set.l) for (const q of l.rings) if (seen(q)) { path(q); g.closePath(); } g.fill('evenodd'); }
    const least = z < 6.4 ? 110 : z < 7.2 ? 70 : z < 9 ? 30 : z < 9.8 ? 14 : 5; g.strokeStyle = L.river;
    for (const [lo, hi, a] of [[least, 45, .5], [45, 120, .75], [120, 1e4, .95]]) { if (hi <= least) continue; g.globalAlpha = a; g.lineWidth = Math.max(.6, (hi > 500 ? 1.7 : hi > 100 ? 1.2 : .8) * Math.min(2.6, 2 ** ((z - 7.5) / 2.4))); g.beginPath(); for (const set of sets) for (const q of set.r) if (q.km >= lo && q.km < hi && seen(q)) path(q); g.stroke(); }
    g.globalAlpha = 1;
    if (this.under) this.under(g, this);
    this.boxes = []; const put = [];
    if (this.drawPoint) for (const p of this.points) { const [x, y] = this.xy(p.lat, p.lon); if (x < -40 || y < -40 || x > w + 40 || y > h + 40) continue; put.push([p, x, y]); }
    this.shown = put; this.labels(g, L, z, sets, seen, put);
    for (const [p, x, y] of put) p._r = this.drawPoint(g, p, x, y, this) || 14;
    if (this.onMove) this.onMove(this);
  }
  labels(g, L, z, sets, seen, put) {
    if (this.noLabels) return; const taken = put.map(([, x, y]) => [x - 13, y - 13, x + 13, y + 13]), free = b => !taken.some(t => b[0] < t[2] && b[2] > t[0] && b[1] < t[3] && b[3] > t[1]);
    const write = (s, x, y, font, col) => { g.font = font; const n = g.measureText(s).width, b = [x - n / 2 - 4, y - 9, x + n / 2 + 4, y + 6]; if (b[0] < 4 || b[2] > this.w - 4 || !free(b)) return; taken.push(b); g.textAlign = 'center'; g.lineWidth = 3; g.strokeStyle = L.halo; g.strokeText(s, x, y); g.fillStyle = col; g.fillText(s, x, y); };
    const lv = z < 6.6 ? 1 : z < 8 ? 2 : z < 9.4 ? 3 : 4;
    for (const [n, la, lo, r] of WaterMap.TOWNS) if (r <= lv) { const [x, y] = this.xy(la, lo); if (x > 0 && y > 0 && x < this.w && y < this.h) write(n, x, y, '500 11px Figtree, system-ui', L.town); }
    if (z < 8.6) return; const done = new Set();
    for (const set of sets) { for (const l of set.l) if (l.name && l.km2 > (z > 10 ? .2 : 1.5)) { const [x, y] = this.xy(l.lat, l.lon); if (x > 0 && y > 0 && x < this.w && y < this.h && !done.has(l.name)) { done.add(l.name); write(l.name, x, y, 'italic 500 11px Figtree, system-ui', L.label); } } }
    for (const set of sets) for (const q of set.r) if (q.km > (z > 10 ? 8 : 40) && !done.has(q.name) && seen(q)) { const i = Math.floor(q.p.length / 4) * 2, x = (q.p[i] - this.v.lon) * this.k + this.mid[0], y = (WaterMap.merc(this.v.lat) - q.p[i + 1]) * this.k + this.mid[1]; if (x > 30 && y > 30 && x < this.w - 30 && y < this.h - 30) { done.add(q.name); write(q.name, x, y - 5, 'italic 500 11px Figtree, system-ui', L.label); } }
  }
  wire() {
    const c = this.c, P = new Map(); let last = null, moved = 0, vx = 0, vy = 0, tapAt = 0, t = 0; c.style.touchAction = 'none';
    const at = e => { const r = c.getBoundingClientRect(), s = r.width / this.w; return [(e.clientX - r.left) / s, (e.clientY - r.top) / s]; };
    const zoomAt = (x, y, dz) => { const [la, lo] = this.ll(x, y); this.v.z = Math.min(12.4, Math.max(4.9, this.v.z + dz)); const [nx, ny] = this.xy(la, lo); this.pan(nx - x, ny - y); };
    this.pan = (dx, dy) => { const [cx, cy] = this.mid, [la, lo] = this.ll(cx + dx, cy + dy); this.set({ lat: la, lon: lo }); };
    this.zoomBy = dz => this.fly({ z: this.v.z + dz }, 260);
    c.addEventListener('pointerdown', e => { cancelAnimationFrame(this.fa); try { c.setPointerCapture(e.pointerId); } catch {} P.set(e.pointerId, at(e)); last = null; if (P.size === 1) moved = 0; vx = vy = 0; });
    c.addEventListener('pointermove', e => {
      if (!P.has(e.pointerId)) return; P.set(e.pointerId, at(e)); const p = [...P.values()], x = p.reduce((s, q) => s + q[0], 0) / p.length, y = p.reduce((s, q) => s + q[1], 0) / p.length, r = p.length > 1 ? Math.hypot(p[0][0] - p[1][0], p[0][1] - p[1][1]) : 0;
      if (last && last.n === p.length) { const dx = last.x - x, dy = last.y - y; moved += Math.hypot(dx, dy); const dt = Math.max(8, e.timeStamp - t); vx = .6 * vx + .4 * dx / dt; vy = .6 * vy + .4 * dy / dt; this.pan(dx, dy); if (r && last.r) { zoomAt(x, y, Math.log2(r / last.r)); moved += 9; } }
      last = { x, y, r, n: p.length }; t = e.timeStamp;
    });
    const up = e => {
      const q = P.get(e.pointerId); if (!P.delete(e.pointerId)) return; last = null; if (P.size) return;
      if (moved < 7 && e.type === 'pointerup') { const now = performance.now(), hit = this.hit(...q); if (!hit && now - tapAt < 300) { const [la, lo] = this.ll(...q); this.fly({ lat: la, lon: lo, z: this.v.z + 1.4 }, 350); tapAt = 0; return; } tapAt = now; if (this.onTap) this.onTap(hit); return; }
      if (Math.hypot(vx, vy) > .15 && e.timeStamp - t < 60) { let l = performance.now(); const go = n => { const dt = n - l; l = n; this.pan(vx * dt, vy * dt); const f = .994 ** dt; vx *= f; vy *= f; if (Math.hypot(vx, vy) > .02) this.fa = requestAnimationFrame(go); }; this.fa = requestAnimationFrame(go); }
    };
    c.addEventListener('pointerup', up); c.addEventListener('pointercancel', up);
    c.addEventListener('wheel', e => { e.preventDefault(); zoomAt(...at(e), -e.deltaY * (e.ctrlKey ? .012 : .0028)); }, { passive: false });
  }
  hit(x, y) { let best = null, d = 1e9; for (const [p, a, b] of this.shown || []) { const q = Math.hypot(a - x, b - y); if (q < Math.max(24, p._r + 6) && q < d) { d = q; best = p; } } return best; }
}
if (typeof window !== 'undefined') window.WaterMap = WaterMap;
