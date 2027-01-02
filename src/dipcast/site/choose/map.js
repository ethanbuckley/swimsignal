// "Choose where to swim" (choose/): the satellite picture and one canvas of places. The pictures, their index and the town
// names are the site's own (preview/satellite/, preview/towns.json), as its Map page has them. window.ChooseMap.
(function () {
'use strict';
const { LEVELS, leftOut } = window.ChooseRules, still = matchMedia('(prefers-reduced-motion: reduce)');
const PAPER = '#f4f8f8', INK = '#0c2a30', AMBER = '#ffb638', NO_LEVEL = '#8fd3e6', OUT = '#98a2aa';
const SAT = 'preview/satellite';
// A picture is 512 pixels wide and laid over 512 here, so it is asked for one zoom further out than Leaflet's: a quarter of
// the files the Map page needs for the same view, which is what a slow phone waits for.
const warned = p => !!(p.notice || p.official || p.danger || (p.flood || []).length);
const held = (index, z, x, y) => { const r = (index[z - 1] || {})[x] || []; for (let i = 0; i < r.length; i += 2) if (y >= r[i] && y < r[i] + r[i + 1]) return true; return false; };
const tileUrl = (z, x, y) => `${SAT}/${z - 1}/${x}/${y}.webp`;

class SwimMap {
  constructor(el, d, index, towns, hooks) {
    Object.assign(this, { d, index, towns, hooks, sel: null, day: d.days[0], state: null, here: null, pad: { l: 0, t: 0, r: 0, b: 0 } });
    const m = this.map = L.map(el, { zoomControl: false, attributionControl: false, zoomSnap: 0.25, minZoom: 5, maxZoom: 13, maxBounds: [[36, -40], [69, 32]], maxBoundsViscosity: 0.8,
      zoomAnimation: !still.matches, fadeAnimation: !still.matches, inertia: !still.matches, wheelPxPerZoomLevel: 90 });
    m.createPane('marks').style.zIndex = 450; m.getPane('marks').style.pointerEvents = 'none'; this.home();
    const Picture = L.GridLayer.extend({ createTile(at, done) {
      const box = document.createElement('div'); let from = null; box.style.overflow = 'hidden';
      for (let up = 0; at.z - up >= 4; up++) if (held(index, at.z - up, at.x >> up, at.y >> up)) { from = { z: at.z - up, x: at.x >> up, y: at.y >> up, n: 2 ** up }; break; }
      if (!from) { setTimeout(() => done(null, box), 0); return box; }
      const img = new Image(), size = from.n * 512 + 1; img.alt = ''; img.decoding = 'async';
      img.style.cssText = `position:absolute;width:${size}px;height:${size}px;max-width:none;left:${-(at.x - from.x * from.n) * 512}px;top:${-(at.y - from.y * from.n) * 512}px`;
      img.onload = () => done(null, box); img.onerror = e => { img.remove(); done(e, box); }; img.src = tileUrl(from.z, from.x, from.y); box.appendChild(img); return box; } });
    new Picture({ tileSize: 512, maxZoom: 13, minZoom: 5, keepBuffer: 1 }).addTo(m);
    const self = this, Marks = L.Renderer.extend({
      _initContainer() { this._container = document.createElement('canvas'); this._ctx = this._container.getContext('2d'); this._container.setAttribute('aria-hidden', 'true'); },
      _destroyContainer() { L.DomUtil.remove(this._container); },
      _update() { if (this._map._animatingZoom && this._bounds) return; L.Renderer.prototype._update.call(this);
        const b = this._bounds, s = b.getSize(), r = Math.min(3, devicePixelRatio || 1), c = this._container; L.DomUtil.setPosition(c, b.min);
        if (c.width !== s.x * r || c.height !== s.y * r) { c.width = s.x * r; c.height = s.y * r; c.style.width = s.x + 'px'; c.style.height = s.y + 'px'; }
        this._r = r; self.marks(); },
      _reset() { this._update(); this._updateTransform(this._center, this._zoom); } });
    this.pen = new Marks({ pane: 'marks', padding: 0.15 }).addTo(m);
    m.on('click', e => this.tap(e)); m.on('moveend', () => hooks.moved());
  }
  home() { const w = this.map.getContainer().clientWidth, p = this.pad;
    this.map.fitBounds(w < 700 ? [[50, -9.6], [58.6, 1.7]] : [[50, -10.4], [57.6, 2]], { paddingTopLeft: [p.l + (w < 700 ? 0 : 20), p.t], paddingBottomRight: [p.r, p.b], animate: false }); }
  go(p, zoom = 9) { const m = this.map, z = Math.max(zoom, m.getZoom()), pad = this.pad;
    const at = m.unproject(m.project([p.lat, p.lon], z).add([(pad.r - pad.l) / 2, (pad.b - pad.t) / 2]), z);
    if (still.matches) m.setView(at, z, { animate: false }); else m.flyTo(at, z, { duration: 0.7 }); }
  show(p) { const m = this.map, q = m.latLngToContainerPoint([p.lat, p.lon]), s = m.getSize(), pad = this.pad;
    if (q.x < pad.l + 20 || q.x > s.x - pad.r - 20 || q.y < pad.t + 20 || q.y > s.y - pad.b - 20) this.go(p, m.getZoom()); }
  fit(pts) { const p = this.pad, o = { paddingTopLeft: [p.l + 34, p.t + 24], paddingBottomRight: [p.r + 34, p.b + 30], maxZoom: 11 }, b = L.latLngBounds(pts.map(x => [x.lat, x.lon]));
    if (still.matches) this.map.fitBounds(b, { ...o, animate: false }); else this.map.flyToBounds(b, { ...o, duration: 0.7 }); }
  set(o) { Object.assign(this, o); this.marks(); }
  // A place not offered that day is a grey dot with an amber ring, whatever its level is: a green dot there would read as an offer.
  look(p) { const st = this.state ? this.state.get(p.id) : 'yes', level = (p.levels || {})[this.day];
    return leftOut(p, this.day) ? { col: OUT, out: true, words: '' } : st !== 'yes' ? { col: null, words: '' } : { col: level ? LEVELS[level][1] : NO_LEVEL, words: level ? LEVELS[level][0] : '' }; }
  marks() {
    const r = this.pen; if (!r || !r._bounds) return;
    const m = this.map, x = r._ctx, b = r._bounds, z = m.getZoom(), S = b.getSize(), boxes = [], order = [], say = []; this.shown = [];
    x.setTransform(r._r, 0, 0, r._r, -b.min.x * r._r, -b.min.y * r._r); x.clearRect(b.min.x, b.min.y, S.x, S.y);
    const at = (la, lo) => m.latLngToLayerPoint([la, lo]), inside = q => q.x > b.min.x - 20 && q.x < b.max.x + 20 && q.y > b.min.y - 20 && q.y < b.max.y + 20;
    const free = (X, Y, w, H) => { for (const q of boxes) if (X < q[0] + q[2] && X + w > q[0] && Y < q[1] + q[3] && Y + H > q[1]) return false; boxes.push([X, Y, w, H]); return true; };
    const dot = (q, R, fill, line, width) => { x.beginPath(); x.arc(q.x, q.y, R, 0, 7); x.fillStyle = fill; x.fill(); if (line) { x.lineWidth = width; x.strokeStyle = line; x.stroke(); } };
    const plate = (X, Y, w, H) => { x.fillStyle = 'rgba(244,248,248,.94)'; x.beginPath(); if (x.roundRect) x.roundRect(X, Y, w, H, 6); else x.rect(X, Y, w, H); x.fill(); x.fillStyle = INK; };
    const big = Math.min(9, 4.2 + (z - 5) * 0.95), tiny = Math.min(7, 2.3 + (z - 5) * 0.9);
    for (const p of this.d.places) { if (this.kind && !this.kind(p)) continue; const q = at(p.lat, p.lon); if (inside(q)) order.push([p, q, this.look(p)]); }
    order.sort((a, c) => (a[2].col ? 1 : 0) - (c[2].col ? 1 : 0) || (a[0].listed || 0) - (c[0].listed || 0));
    for (const [p, q, k] of order) {
      if (p.id === this.sel) continue;
      const R = p.listed ? big : tiny, warn = k.out || warned(p); this.shown.push([p, q, R]);
      if (!k.col) { x.globalAlpha = z < 8 ? 0.75 : 1; dot(q, Math.max(1.6, R * 0.55), 'rgba(12,42,48,.55)', 'rgba(244,248,248,.8)', 1); x.globalAlpha = 1; continue; }
      dot(q, R, k.col, warn ? AMBER : PAPER, warn ? 2.5 : p.listed ? 1.75 : z < 7 ? 0.7 : 1.25);
      if (z >= 7.75 && !k.out) say.push([p, q, R, k]);
    }
    const p = this.d.byId.get(this.sel);
    if (p) { const q = at(p.lat, p.lon), k = this.look(p); this.shown.push([p, q, 12]); dot(q, 13, PAPER, INK, 2); dot(q, 8.5, k.col || OUT, k.out || warned(p) ? AMBER : null, 3); boxes.push([q.x - 14, q.y - 14, 28, 28]); say.push([p, q, 13, k]); }
    if (this.here) dot(at(this.here.lat, this.here.lon), 7, '#1a73e8', '#fff', 3);
    const font = (w, s) => { x.font = `${w} ${s}px Figtree, system-ui, sans-serif`; }; x.textBaseline = 'middle'; x.lineJoin = 'round';
    say.sort((a, c) => (c[0].id === this.sel) - (a[0].id === this.sel) || (c[0].listed || 0) - (a[0].listed || 0));
    for (const [s, q, R, k] of say) {
      const v = k.words, name = z >= 9 || s.id === this.sel ? s.name : ''; if (!v && !name) continue;
      font(700, 12.5); const wv = v ? x.measureText(v).width : 0; font(550, 12); const wn = name ? x.measureText(name).width : 0, w = Math.max(wv, wn) + 12, H = v && name ? 34 : 20, X = q.x + R + 4, Y = q.y - H / 2;
      if (!free(X, Y, w, H)) continue; plate(X, Y, w, H);
      if (name) { font(550, 12); x.fillText(name, X + 6, v ? Y + 11 : Y + H / 2 + 0.5); } if (v) { font(700, 12.5); x.fillText(v, X + 6, name ? Y + 25 : Y + H / 2 + 0.5); } }
    x.textAlign = 'center'; x.lineWidth = 3; x.strokeStyle = 'rgba(6,26,36,.75)'; x.fillStyle = 'rgba(255,255,255,.92)';
    for (const [name, la, lo, z0] of this.towns) { if (z0 > z + 0.5) continue; const q = at(la, lo); if (!inside(q)) continue;
      font(600, z0 <= 6 ? 13 : 12); const w = x.measureText(name).width; if (!free(q.x - w / 2, q.y - 8, w, 16)) continue; x.strokeText(name, q.x, q.y); x.fillText(name, q.x, q.y); }
    x.textAlign = 'left';
  }
  tap(e) { const q = e.layerPoint, reach = matchMedia('(pointer: coarse)').matches ? 22 : 14; let best = null, far = 1e9;
    for (const [p, c] of this.shown || []) { const g = Math.hypot(q.x - c.x, q.y - c.y) - (p.listed ? 4 : 0); if (g < reach && g < far) { far = g; best = p; } }
    this.hooks.pick(best ? best.id : null); }
}
window.ChooseMap = { SwimMap, held, tileUrl };
})();
