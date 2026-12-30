// SwimSignal, the redesign preview: the maps. Two of them: every place on the day shown (the Map view), and one
// place with the water that reaches it and the monitored overflows on that water (a place's Upstream section).
// The map library is the live site's copy of Leaflet 1.9.4 (vendor/leaflet/, with its licence) and is asked for
// only when a map is first opened. The tiles are the live map's: the build writes their address, credit and colour
// filter to preview/map.json (build_site.write_preview), so the two maps look the same. window.PVMap.
(function () {
'use strict';
const LIB = { css: ['vendor/leaflet/leaflet.css', 'sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY='], js: ['vendor/leaflet/leaflet.js', 'sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo='] };
const OSM = { url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', credit: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>', filter: '' };
// The level colours and the rings: preview.css's own (--low to --clear, --bg, --brand, --ink), written here for the canvas.
const FILL = { 'lv-low': '#2f9e5f', 'lv-moderate': '#d8980a', 'lv-high': '#e2622b', 'lv-veryhigh': '#c2302f', 'lv-clear': '#2c9f9a', 'lv-none': '#98a2aa' };
const PAPER = '#f2f5f6', RING = '#0b6e78', ADVICE = '#e5a53a', QUIET = '#5b6470', NONE = '#7b848c', SPILL = '#c2302f', INK = '#0f1c23';
const TOUCH = matchMedia('(pointer: coarse)').matches, still = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
let ready = null, CONF = OSM, tint = null, SAT = null;

// The tiles' colours, worked out once per colour from the build's filter and drawn into a canvas as each tile
// loads (the live map's way: as a CSS filter, iOS Safari recomputed it on every frame of a pan).
function tinter(svg) {
  let f = null;
  try { f = new DOMParser().parseFromString(`<svg xmlns="http://www.w3.org/2000/svg">${svg}</svg>`, 'image/svg+xml').querySelector('filter'); } catch (e) { f = null; }
  if (!f) return null;
  const steps = [...f.children].map(e => ({ tag: e.tagName.replace(/^.*:/, ''), result: e.getAttribute('result'), in1: e.getAttribute('in'), in2: e.getAttribute('in2'), op: e.getAttribute('operator'),
    k: ['k1', 'k2', 'k3', 'k4'].map(a => +(e.getAttribute(a) || 0)), m: (e.getAttribute('values') || '').trim().split(/[\s,]+/).map(Number), nodes: [...e.children].map(n => n.getAttribute('in')) }));
  const cl = x => x < 0 ? 0 : x > 1 ? 1 : x, cache = new Map();
  return (r, g, b) => {
    const key = (r << 16) | (g << 8) | b, hit = cache.get(key); if (hit) return hit;
    const src = [r / 255, g / 255, b / 255, 1], got = { SourceGraphic: src }; let last = src;
    const take = n => (n && got[n]) || (n ? src : last);
    for (const st of steps) { let o;
      if (st.tag === 'feColorMatrix') { const i = take(st.in1), a = i[3], u = a ? [i[0] / a, i[1] / a, i[2] / a, a] : [0, 0, 0, 0], m = st.m;
        const row = j => cl(m[j] * u[0] + m[j + 1] * u[1] + m[j + 2] * u[2] + m[j + 3] * u[3] + m[j + 4]), oa = row(15); o = [row(0) * oa, row(5) * oa, row(10) * oa, oa]; }
      else if (st.tag === 'feComposite') { const i1 = take(st.in1), i2 = take(st.in2);
        if (st.op === 'in') o = i1.map(c => c * i2[3]);
        else { const [k1, k2, k3, k4] = st.k; o = i1.map((c, j) => cl(k1 * c * i2[j] + k2 * c + k3 * i2[j] + k4)); o = o.map((c, j) => j < 3 ? Math.min(c, o[3]) : c); } }
      else if (st.tag === 'feMerge') { o = [0, 0, 0, 0]; for (const n of st.nodes) { const i = take(n); o = o.map((c, j) => i[j] + c * (1 - i[3])); } }
      else continue;
      last = o; if (st.result) got[st.result] = o; }
    const a = last[3] || 1, out = [0, 1, 2].map(j => Math.round(cl(last[j] / a) * 255));
    cache.set(key, out); return out;
  };
}
function load() {
  if (ready) return ready;
  ready = new Promise((resolve, reject) => {
    const css = document.createElement('link'); css.rel = 'stylesheet'; css.href = LIB.css[0]; css.integrity = LIB.css[1]; document.head.appendChild(css);
    if (window.L) { resolve(); return; }
    const js = document.createElement('script'); js.src = LIB.js[0]; js.integrity = LIB.js[1]; js.onload = resolve; js.onerror = () => reject(new Error('the map could not be read'));
    document.head.appendChild(js);
  }).then(() => fetch('preview/map.json').then(r => r.ok ? r.json() : null).catch(() => null)).then(c => {
    if (c && /^https:\/\/[^\s"'<>]+$/.test(c.url || '') && typeof c.credit === 'string') CONF = { url: c.url, credit: c.credit, filter: typeof c.filter === 'string' ? c.filter : '' };
    CONF.sat = c && c.sat && typeof c.sat.url === 'string' ? c.sat : null;
    tint = CONF.filter ? tinter(CONF.filter) : null;
    // The satellite pictures' index and the towns named over them. Without either the maps are the street map alone.
    const read = u => fetch(u).then(r => r.ok ? r.json() : Promise.reject(new Error(u)));
    return CONF.sat ? Promise.all([read(CONF.sat.index), read(CONF.sat.towns)]).then(([i, t]) => { SAT = { index: i, towns: t }; }).catch(() => { SAT = null; }) : null;
  });
  ready.catch(() => { ready = null; });
  return ready;
}
// The next look (docs/DESIGN.md, "The next look", 19 December 2026) shows the provider's own colours: the same tiles
// and licence, without the grey-land filter, so parks, woods and fells read as they do outdoors.
const natural = () => document.documentElement.classList.contains('nx');
function tiles() {
  const opts = { maxZoom: 19, attribution: CONF.credit };
  if (!tint || natural()) return L.tileLayer(CONF.url, opts);
  const Tinted = L.TileLayer.extend({ createTile(coords, done) {
    const c = document.createElement('canvas'), img = new Image(); img.crossOrigin = 'anonymous';
    img.onload = () => { c.width = img.naturalWidth; c.height = img.naturalHeight;
      const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(img, 0, 0);
      try { const d = g.getImageData(0, 0, c.width, c.height), px = d.data;
        for (let i = 0; i < px.length; i += 4) { if (px[i + 3] !== 255) continue; const o = tint(px[i], px[i + 1], px[i + 2]); px[i] = o[0]; px[i + 1] = o[1]; px[i + 2] = o[2]; }
        g.putImageData(d, 0, 0); } catch (e) { /* a provider without CORS: its own colours */ }
      done(null, c); };
    img.onerror = e => done(e, c); img.src = this.getTileUrl(coords); return c; } });
  return new Tinted(CONF.url, opts);
}
// ------------------------------------------------------------------------------------------------ satellite or street
// docs/DESIGN.md, "A satellite map" (23 December 2026). The pictures are the site's own files (scripts/make_satellite_tiles.py),
// 512 pixels to a 256-pixel square. Zoom 12 is there only near a swimming place or a beach, and open sea has no file, so a square
// not in the index is drawn from the nearest zoom out that has one. From SHARP + 1 the 10 m pictures are too soft to help and
// the street map takes over by itself.
const SHARP = 14;
function held(index, z, x, y) { const runs = (index[z] || {})[x] || []; for (let i = 0; i < runs.length; i += 2) if (y >= runs[i] && y < runs[i] + runs[i + 1]) return true; return false; }
function satAt(index, z, x, y) { for (let up = 0; z - up >= 3; up++) if (held(index, z - up, x >> up, y >> up)) return { z: z - up, x: x >> up, y: y >> up, up }; return null; }
function satellite() {
  const Sat = L.GridLayer.extend({ createTile(at, done) {
    const box = document.createElement('div'), from = satAt(SAT.index, at.z, at.x, at.y); box.style.cssText = 'overflow:hidden';
    if (!from) { setTimeout(() => done(null, box), 0); return box; }
    const img = new Image(), n = 2 ** from.up; img.alt = ''; img.decoding = 'async';
    img.style.cssText = `position:absolute;width:${n * 256 + 1}px;height:${n * 256 + 1}px;max-width:none;left:${-(at.x - from.x * n) * 256}px;top:${-(at.y - from.y * n) * 256}px`;
    img.onload = () => done(null, box); img.onerror = e => { img.remove(); done(e, box); };
    img.src = CONF.sat.url.replace('{z}', from.z).replace('{x}', from.x).replace('{y}', from.y); box.appendChild(img); return box; } });
  // The names are drawn on each square whole or in part, so one that crosses an edge meets itself. Each town has the first zoom it fits at.
  const Names = L.GridLayer.extend({ createTile(at) {
    const c = document.createElement('canvas'), d = Math.min(3, Math.ceil(devicePixelRatio || 1)), g = c.getContext('2d'), n = 2 ** at.z * 256; c.width = c.height = 256 * d; g.scale(d, d);
    g.textAlign = 'center'; g.textBaseline = 'top'; g.lineJoin = 'round'; g.lineWidth = 3; g.strokeStyle = 'rgba(6, 26, 36, .8)'; g.fillStyle = '#fff';
    for (const [name, lat, lon, from] of SAT.towns) { if (from > at.z) continue;
      const s = Math.sin(lat * Math.PI / 180), x = (lon + 180) / 360 * n - at.x * 256, y = (.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * n - at.y * 256;
      if (x < -110 || x > 366 || y < -28 || y > 256) continue;
      g.font = `600 ${from <= 7 || at.z - from > 3 ? 13.5 : 12}px Figtree, system-ui, sans-serif`; g.strokeText(name, x, y + 9); g.fillText(name, x, y + 9); }   // under the town, so its beaches' rings stay clear
    return c; } });
  return L.layerGroup([new Sat({ maxZoom: SHARP, attribution: CONF.sat.credit, className: 'pv-sat' }), new Names({ maxZoom: SHARP, zIndex: 2 })]);
}
// The one choice for every map on the page, for as long as the page is open: nothing is kept in the browser for it.
let LOOK = 'sat';
const MAPS = [];
function dress(m) {
  if (m.back) m.map.removeLayer(m.back);
  const sat = !!SAT && LOOK === 'sat' && m.map.getZoom() <= SHARP; m.sat = sat; m.back = sat ? satellite() : tiles(); m.back.addTo(m.map); m.el.classList.toggle('on-sat', sat);
  if (m.look) for (const b of m.look.querySelectorAll('button')) b.setAttribute('aria-pressed', (b.dataset.look === 'sat') === sat);
}
function looks(m) {
  if (!SAT) return;
  const box = document.createElement('div'); box.className = 'pv-look'; box.setAttribute('role', 'group'); box.setAttribute('aria-label', 'Map background');
  for (const [k, w] of [['sat', 'Satellite'], ['street', 'Street']]) { const b = document.createElement('button'); b.type = 'button'; b.dataset.look = k; b.textContent = w;
    b.addEventListener('click', () => { LOOK = k; if (k === 'sat' && m.map.getZoom() > SHARP) m.map.setZoom(SHARP); MAPS.forEach(dress); }); box.appendChild(b); }
  L.DomEvent.disableClickPropagation(box); L.DomEvent.disableScrollPropagation(box); m.look = box; m.el.appendChild(box);
  m.map.on('zoomend', () => { if (m.sat !== (LOOK === 'sat' && m.map.getZoom() <= SHARP)) dress(m); });
}
// A map in an element of its own, which is moved into each new drawing of the page: the page is drawn again on
// every change, and a map made again each time would lose its place and its tiles.
function make(label, drag) {
  const el = document.createElement('div'); el.className = 'pv-map'; el.setAttribute('role', 'application'); el.setAttribute('aria-label', label);
  const map = L.map(el, { zoomControl: true, dragging: drag, zoomAnimation: !still(), fadeAnimation: !still(), markerZoomAnimation: !still(), inertia: !still() }).setView([53.6, -2.0], 6);
  map.attributionControl.setPrefix(false); 
  if (!drag) { const hint = document.createElement('div'); let t = null; hint.className = 'pv-map-hint'; hint.setAttribute('aria-hidden', 'true'); hint.textContent = 'Use two fingers to move the map';
    el.appendChild(hint);
    el.addEventListener('touchmove', e => { if (e.touches.length !== 1) { hint.classList.remove('show'); return; } hint.classList.add('show'); clearTimeout(t); t = setTimeout(() => hint.classList.remove('show'), 1400); }, { passive: true }); }
  const m = { el, map, layer: L.layerGroup().addTo(map) }; looks(m); dress(m); MAPS.push(m);
  return m;
}
const move = () => still() ? { animate: false } : {};
const tip = text => { const s = document.createElement('span'); s.textContent = text; return s; };
const seat = (m, slot) => { if (m.el.parentElement !== slot) slot.appendChild(m.el); m.map.invalidateSize(); };

// The page's own preview of a place under the mouse (app.js, mapQuick), in place of the map library's one-line label:
// told the place's id and where its dot is in the window, and null when the mouse leaves it or the map moves.
let HOVER = null;
const hover = fn => { HOVER = fn; };
const glance = (id, at, r, on = HOME) => ({ mouseover: () => { const q = on.map.latLngToContainerPoint([at.lat, at.lon]), b = on.el.getBoundingClientRect(); HOVER(id, { x: b.left + q.x, y: b.top + q.y, r }); }, mouseout: () => HOVER(null) });

// ------------------------------------------------------------------------------------------------ every place
let HOME = null;
// points: model.js mapPoints. picked: the place whose card is open. onPick(id or null). here: { lat, lon } or null.
// onWater(lat, lon, zoom): a tap that is on no listed place, which the page reads as a river or lake to forecast.
// waters: the bathing waters outside the forecast, [{ id, name, lat, lon }], or none. They are small hollow rings in
// ink under the places' dots: no level and no level's colour, since SwimSignal gives them none. A tap on one
// picks 'water:<id>'. A listed place within reach of the tap always wins.
// ov: { mark(properties), said(properties) -> lines, shown(counts or null) }, model.js's words for an overflow's status.
async function home(slot, points, picked, onPick, here, onWater, waters, ov) {
  await load(); if (!slot.isConnected) return;
  if (!HOME) { HOME = make('Map of every listed place. The same places are in the list.', true); HOME.fitted = false;
    // A tap picks the nearest place within a finger's width, so a 16 px dot is not a 16 px target.
    HOME.map.on('click', e => { const at = HOME.map.latLngToContainerPoint(e.latlng); let best = null, d = 26;
      for (const p of HOME.shown || HOME.points) { const q = HOME.map.latLngToContainerPoint([p.lat, p.lon]), r = Math.hypot(q.x - at.x, q.y - at.y); if (r < d) { d = r; best = p; } }
      if (!best) { let dw = 20; for (const w of HOME.waters && SHOW.waters ? HOME.waters : []) { const q = HOME.map.latLngToContainerPoint([w.lat, w.lon]), r = Math.hypot(q.x - at.x, q.y - at.y); if (r < dw) { dw = r; best = { id: 'water:' + w.id }; } } }
      // Then an overflow within 16 px, whose dot is 7 px across: its own words open, and the tap is not read as water.
      if (!best && ovOn()) { let dov = 16, hit = null; HOME.olayer.eachLayer(l => { if (!l.getPopup()) return; const q = HOME.map.latLngToContainerPoint(l.getLatLng()), r = Math.hypot(q.x - at.x, q.y - at.y); if (r < dov) { dov = r; hit = l; } });
        if (hit) { hit.openPopup(); return; } }
      if (best || !HOME.onWater) HOME.onPick(best ? best.id : null); else HOME.onWater(e.latlng.lat, e.latlng.lng, HOME.map.getZoom()); });
    HOME.map.on('movestart zoomstart', () => { if (HOVER) HOVER(null, null, true); });
    HOME.map.createPane('overflows').style.zIndex = 380; HOME.olayer = L.layerGroup(); if (ovOn()) HOME.olayer.addTo(HOME.map);
    HOME.map.on('moveend', () => homeOverflows().catch(() => { HOME.olayer.clearLayers(); if (HOME.ov) HOME.ov.shown(null); }));
    HOME.map.createPane('outside').style.zIndex = 390; HOME.wlayer = L.layerGroup(); if (SHOW.waters) HOME.wlayer.addTo(HOME.map); HOME.canvas = L.canvas({ pane: 'outside' });
    // Smaller with the whole country in view, where 906 full rings drew the coast as a black line.
    HOME.map.on('zoomend', () => { if (SHOW.cluster) placeDots(); });
    HOME.map.on('zoomend', () => HOME.wlayer.eachLayer(l => { if (!l.options.picked) l.setStyle({ weight: small() ? 1 : 1.5 }).setRadius(small() ? 2.5 : 4); })); }
  const small = () => HOME.map.getZoom() < 8;
  // Drawn once for a list and a pick: 906 rings on one canvas, under the places' dots.
  const wkey = `${waters ? waters.length : 0}|${String(picked).startsWith('water:') ? picked : ''}`;
  if (HOME.wkey !== wkey) { HOME.wkey = wkey; HOME.waters = waters || []; HOME.wlayer.clearLayers();
    for (const w of HOME.waters) { const on = picked === 'water:' + w.id;
      const m = L.circleMarker([w.lat, w.lon], { renderer: HOME.canvas, pane: 'outside', radius: on ? 7 : small() ? 2.5 : 4, color: on ? RING : INK, weight: on ? 3 : small() ? 1 : 1.5, fillColor: PAPER, fillOpacity: 1, picked: on }).addTo(HOME.wlayer);
      if (HOVER) m.on(glance('water:' + w.id, w, 4)); else m.bindTooltip(tip(w.name), { direction: 'top', offset: [0, -6] }); } }
  HOME.ov = ov || null;
  HOME.points = points; HOME.onPick = onPick; HOME.onWater = onWater || null; seat(HOME, slot);
  HOME.picked = picked; HOME.here = here; placeDots();
  // Fitted in quarter steps of zoom, as the live map's tile is (index.html, snapMap): at whole steps a wide screen showed
  // Norway to France with Britain in its left third (a review, 1 Dec 2026). The zoom buttons still step whole levels.
  if (!HOME.fitted && points.length) { HOME.fitted = true; HOME.map.options.zoomSnap = 0.25;
    // On a wide screen in the next look the search, the days and the place's card float over the map's left 432 px, so
    // the places are fitted into the rest of it (premium pass, 21 December 2026).
    const wide = natural() && matchMedia('(min-width: 960px)').matches, low = natural() && !wide && matchMedia('(max-height: 500px) and (min-width: 600px)').matches, side = wide || low;
    // On a phone the same controls lie across the top and the foot, so no place starts out beneath them: the days and
    // the map's credit above, the card and the Satellite and Street buttons below.
    HOME.map.fitBounds(L.latLngBounds(points.map(p => [p.lat, p.lon])), side ? { paddingTopLeft: [low ? 316 : 448, 24], paddingBottomRight: [72, 24], animate: false } : natural() ? { paddingTopLeft: [16, 144], paddingBottomRight: [16, 184], animate: false } : { padding: [18, 18], animate: false }); HOME.map.options.zoomSnap = 1; }
  homeOverflows().catch(() => {});
}
// The places' dots. With clustering on (the next look) and the map zoomed out past CLUSTER_ZOOM, places within
// CLUSTER_PX of each other on screen are one numbered circle, with no level colour, so a country view is not a wall of
// dots; a tap on it zooms to its places. The place picked is always its own dot. A tap on the map picks among the dots
// drawn (HOME.shown), never a place inside a circle.
const CLUSTER_ZOOM = 10, CLUSTER_PX = 46;
function placeDots() {
  const { points, picked, here } = HOME, z = HOME.map.getZoom(); HOME.layer.clearLayers();
  const draw = (p, on) => { const m = L.circleMarker([p.lat, p.lon], { radius: on ? 11 : 8, color: on ? RING : p.advised ? ADVICE : PAPER, weight: on || p.advised ? 3 : 2, fillColor: FILL[p.cls] || FILL['lv-none'], fillOpacity: 1 });
    if (HOVER) m.on(glance(p.id, p, 9)); else m.bindTooltip(tip(`${p.name}: ${p.words}`), { direction: 'top', offset: [0, -8] });
    return m.addTo(HOME.layer); };
  let shown = points;
  if (SHOW.cluster && z < CLUSTER_ZOOM) {
    const cells = new Map(); shown = [];
    for (const p of points) { if (p.id === picked) { shown.push(p); continue; }
      const q = HOME.map.project([p.lat, p.lon], z), k = `${Math.floor(q.x / CLUSTER_PX)}:${Math.floor(q.y / CLUSTER_PX)}`;
      if (!cells.has(k)) cells.set(k, []); cells.get(k).push(p); }
    for (const g of cells.values()) {
      if (g.length === 1) { shown.push(g[0]); continue; }
      const lat = g.reduce((a, p) => a + p.lat, 0) / g.length, lon = g.reduce((a, p) => a + p.lon, 0) / g.length;
      const say = `${g.length} places here. Zoom in to see them`;
      const zoomTo = () => HOME.map.fitBounds(L.latLngBounds(g.map(p => [p.lat, p.lon])), { padding: [70, 70], maxZoom: CLUSTER_ZOOM });
      L.marker([lat, lon], { icon: L.divIcon({ className: 'pv-cluster', html: `<span aria-hidden="true">${g.length}</span>`, iconSize: [40, 40] }), title: say, alt: say, keyboard: true })
        .on('add', e => { const el = e.target.getElement(); if (!el) return; el.setAttribute('aria-label', say);
          // Enter or Space zooms in too: Leaflet listens for keypress, which a browser no longer sends for Enter alone.
          el.addEventListener('keydown', k => { if (k.key === 'Enter' || k.key === ' ') { k.preventDefault(); zoomTo(); } }); })
        .on('click', () => zoomTo())
        .addTo(HOME.layer); }
  }
  HOME.shown = shown;
  for (const p of shown) if (p.id !== picked) draw(p, false);
  const sel = points.find(p => p.id === picked); if (sel) draw(sel, true);
  if (here) L.circleMarker([here.lat, here.lon], { radius: 6, color: '#fff', weight: 2, fillColor: INK, fillOpacity: 1, interactive: false }).bindTooltip('Where you are').addTo(HOME.layer);
}
// The monitored overflows in view, once the map is zoomed in to OV_ZOOM: the earlier app's layer (index.html,
// loadOverflows), which the redesign's map had lost. They come by map tile (build_site.write_overflow_tiles):
// data/overflows/index.json names the tiles that hold any, and only those in view are asked for, a few kB each. The
// last OV_KEEP are kept. Under the places and the bathing waters. A quiet one is a small solid grey dot here, not
// Upstream's white ring, which beside a bathing water's ring read as the same thing.
const OV_ZOOM = 10, OV_KEEP = 96, OV_TILES = new Map();
let OV_INDEX = null, ovCall = 0;
const ovTile = (lat, lon, z) => { const n = 2 ** z, r = Math.max(-85.0511, Math.min(85.0511, lat)) * Math.PI / 180;
  const y = (1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2 * n;
  return [Math.min(n - 1, Math.max(0, Math.floor((lon + 180) / 360 * n))), Math.min(n - 1, Math.max(0, Math.floor(y)))]; };
function ovFetch(k) {
  let p = OV_TILES.get(k);
  if (p) { OV_TILES.delete(k); OV_TILES.set(k, p); return p; }
  p = fetch(`data/overflows/${k}.json`).then(r => { if (!r.ok) throw new Error(`overflow tile ${k}: ${r.status}`); return r.json(); }).then(j => j.features || []);
  p.catch(() => { if (OV_TILES.get(k) === p) OV_TILES.delete(k); });
  OV_TILES.set(k, p); if (OV_TILES.size > OV_KEEP) OV_TILES.delete(OV_TILES.keys().next().value);
  return p;
}
// recent: a spill that stopped in the last 48 hours (model.js recentStop), a ring in the spill's colour around paper,
// never filled, so it does not read as discharging.
const MARK = { spilling: { radius: 7, color: PAPER, weight: 2, fillColor: SPILL, fillOpacity: 1 }, quiet: { radius: 3.5, color: PAPER, weight: 1, fillColor: QUIET, fillOpacity: 1 },
  recent: { radius: 5, color: SPILL, weight: 2, fillColor: PAPER, fillOpacity: 1 },
  unknown: { radius: 4, color: NONE, weight: 1.5, dashArray: '2 2', fillColor: PAPER, fillOpacity: 1 } };
async function homeOverflows() {
  const call = ++ovCall, ov = HOME && HOME.ov; if (!ov || !ovOn()) return;
  if (!OV_INDEX) { OV_INDEX = fetch('data/overflows/index.json').then(r => { if (!r.ok) throw new Error('overflow index'); return r.json(); })
      .then(j => ({ z: j.z, have: new Set(j.tiles), live: Number.isFinite(j.live) ? j.live : null, idx: j,
        now: Array.isArray(j.discharging) ? j.discharging.filter(p => Array.isArray(p) && Number.isFinite(p[0]) && Number.isFinite(p[1])) : null }));
    OV_INDEX.catch(() => { OV_INDEX = null; }); }
  const { z, have, live, now, idx } = await OV_INDEX, b = HOME.map.getBounds(), keys = [];
  // The recent stops, checked against this device's clock (model.js recentStops), for every zoom: zoomed in, a tile's
  // overflow is a ring only when this list has it, as the tile carries no feed time for a live overflow.
  const recent = SHOW.recent && ov.stops ? ov.stops(idx) : null;
  // Further out than the tiles' zoom: only the overflows discharging at the build's poll, which the index lists by
  // position, as small red dots with no words of their own. The whole country's spills, without reading a tile.
  // With the recent layer on, the spills that stopped in the last 48 hours as rings under them (model.js recentStops).
  if (HOME.map.getZoom() < OV_ZOOM) { if (call !== ovCall) return; HOME.olayer.clearLayers();
    // Smaller and fainter with the country in view, where about 1,800 rings (20 Dec 2026) hid the discharging dots.
    const wide = HOME.map.getZoom() < 8;
    for (const p of recent ? recent.stops : []) L.circleMarker([p.lat, p.lon], { radius: wide ? 2 : 3, color: SPILL, weight: wide ? 1 : 1.5, opacity: wide ? 0.55 : 1, fillColor: PAPER, fillOpacity: wide ? 0.55 : 1, pane: 'overflows', interactive: false }).addTo(HOME.olayer);
    for (const p of now || []) L.circleMarker(p, { radius: 3.5, color: PAPER, weight: 1, fillColor: SPILL, fillOpacity: 1, pane: 'overflows', interactive: false }).addTo(HOME.olayer);
    ov.shown(null, now ? { now: now.length, live, recent: SHOW.recent ? recent : undefined } : null); return; }
  const [x0, y0] = ovTile(b.getNorth(), b.getWest(), z), [x1, y1] = ovTile(b.getSouth(), b.getEast(), z);
  for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) if (have.has(`${x}-${y}`)) keys.push(`${x}-${y}`);
  const all = (await Promise.all(keys.map(k => ovFetch(k).catch(() => [])))).flat();
  if (call !== ovCall) return;   // a later move took over while the tiles loaded
  HOME.olayer.clearLayers();
  const n = { spilling: 0, quiet: 0, unknown: 0, recent: 0 };
  // The recent layer alone draws only what is discharging and what stopped in the last 48 hours; with it on, a stop is
  // a ring whichever layer draws it.
  // A ring where the checked index names a stop (model.js recentStop, which needs status 0); otherwise the map's own
  // mark where the page gives one (model.js mapMark: fails closed on the tile's feed time).
  const markOf = p => recent && ov.recent && ov.recent(p, recent) ? 'recent' : (ov.markNow || ov.mark)(p);
  const inView = all.filter(f => f && f.geometry && b.contains([f.geometry.coordinates[1], f.geometry.coordinates[0]])).map(f => ({ f, mark: markOf(f.properties) }))
    .filter(o => SHOW.overflows || o.mark === 'spilling' || o.mark === 'recent');
  // Spilling ones last, so they sit on top of the rest.
  for (const { f, mark } of inView.sort((a, c) => (a.mark === 'spilling') - (c.mark === 'spilling'))) { n[mark] = (n[mark] || 0) + 1;
    const box = document.createElement('div'), t = (ov.saidNow || ov.said)(f.properties); box.className = 'pv-pop';
    // The name, its status, and last its company, in the muted ink; then any lines with links (ov.links).
    t.forEach((line, i) => { const e = document.createElement(i ? 'span' : 'b'); e.textContent = line; if (i && i === t.length - 1) e.className = 'co'; box.appendChild(e); });
    for (const line of ov.links ? ov.links(f.properties) : []) box.appendChild(popLinks(line));
    // A tap on an overflow opens its own words and is not also read as a tap on the water under it.
    L.circleMarker([f.geometry.coordinates[1], f.geometry.coordinates[0]], { ...(MARK[mark] || MARK.unknown), pane: 'overflows', bubblingMouseEvents: false }).bindPopup(box).addTo(HOME.olayer); }
  ov.shown(n, null, recent);
}
// A line of an overflow's words that carries links: its pieces are text, or { text, href } for a link. Built as
// nodes, so a name from a feed is never read as markup.
function popLinks(pieces) {
  const e = document.createElement('span'); e.className = 'go';
  for (const p of pieces) if (typeof p === 'string') e.append(p); else { const a = document.createElement('a'); a.href = p.href; a.textContent = p.text; e.append(a); }
  return e;
}
// Which layers are drawn (the next look's Layers sheet): the bathing waters outside the forecast and the monitored
// overflows. The listed places are always drawn. Both on unless the page says otherwise. cluster: the places' dots
// grouped when zoomed out (placeDots), off unless the page turns it on.
// recent: the spills discharging and those that stopped in the last 48 hours, at any zoom (the next look's "Spills in
// the last 48 hours"), off unless the page turns it on. It shares the overflows' layer and pane.
const SHOW = { waters: true, overflows: true, cluster: false, recent: false };
const ovOn = () => SHOW.overflows || SHOW.recent;
function layers(o) {
  Object.assign(SHOW, o || {}); if (!HOME) return;
  for (const [l, want] of [[HOME.wlayer, SHOW.waters], [HOME.olayer, ovOn()]]) { const on = HOME.map.hasLayer(l); if (want && !on) l.addTo(HOME.map); else if (!want && on) HOME.map.removeLayer(l); }
  if (!ovOn() && HOME.ov) HOME.ov.shown(null);
  if (HOME.points && 'cluster' in (o || {})) placeDots();
  if (ovOn()) homeOverflows().catch(() => {});
}
const homeTo = (at, zoom = 10) => { if (HOME) HOME.map.setView([at.lat, at.lon], zoom, move()); };

// ------------------------------------------------------------------------------------------------ one place
let PLACE = null;
// s: the place { id, name, lat, lon, cls, advised }. points: model.js overflowPoints. lines: the traced water, or null.
async function place(slot, s, points, lines) {
  await load(); if (!slot.isConnected) return;
  if (!PLACE) { PLACE = make('Map of the water upstream of this place and its monitored overflows. The same overflows are listed under As a line.', !TOUCH);
    PLACE.map.createPane('trace').style.zIndex = 350; }
  seat(PLACE, slot); PLACE.layer.clearLayers();
  if (lines && lines.length) {      // a white edge under the line, shown on satellite only (waterline.css), where teal on fields is hard to follow
    L.polyline(lines, { pane: 'trace', color: '#fff', weight: 5, className: 'pv-edge', interactive: false }).addTo(PLACE.layer);
    L.polyline(lines, { pane: 'trace', color: RING, weight: 2.5, opacity: .6, className: 'pv-flow', interactive: false }).addTo(PLACE.layer);
  }
  const mark = p => p.mark === 'spilling' ? { radius: 8, color: PAPER, weight: 2, fillColor: SPILL, fillOpacity: 1 }
    : p.mark === 'quiet' ? { radius: 6, color: QUIET, weight: 2, fillColor: '#fff', fillOpacity: 1 } : { radius: 6, color: NONE, weight: 2, dashArray: '3 3', fillColor: PAPER, fillOpacity: 1 };
  // Spilling ones last, so they sit on top of the rest.
  for (const p of [...points].sort((a, b) => (a.mark === 'spilling') - (b.mark === 'spilling'))) { const box = document.createElement('div');
    const b = document.createElement('b'); b.textContent = p.name; const t = document.createElement('span'); t.textContent = p.said; const c = document.createElement('span'); c.textContent = p.company;
    c.className = 'co'; box.className = 'pv-pop'; box.append(b, t, c);
    if (p.record) box.append(popLinks([{ text: "This overflow's record", href: p.record }]));
    L.circleMarker([p.lat, p.lon], mark(p)).bindPopup(box).addTo(PLACE.layer); }
  L.circleMarker([s.lat, s.lon], { radius: 15, color: RING, weight: 3, fill: false, interactive: false }).addTo(PLACE.layer);
  L.circleMarker([s.lat, s.lon], { radius: 9, color: s.advised ? ADVICE : PAPER, weight: s.advised ? 3.5 : 2, fillColor: FILL[s.cls] || FILL['lv-none'], fillOpacity: 1, interactive: false }).addTo(PLACE.layer);
  const key = `${s.id}|${points.length}|${lines ? lines.length : 0}`;
  if (PLACE.key !== key) { PLACE.key = key;
    const b = L.latLngBounds([[s.lat, s.lon], ...points.map(p => [p.lat, p.lon])]);
    if (points.length) PLACE.map.fitBounds(b, { padding: [28, 28], maxZoom: 14, animate: false }); else PLACE.map.setView([s.lat, s.lon], 12, { animate: false }); }
}
// ------------------------------------------------------------------------------------------------ Plan's answer
// Plan a swim on a wide screen (docs/DESIGN.md, "The premium pass", 21 December 2026): the start, the reach as a faint
// ring, and the places offered, each a numbered pin in its level's colour, as numbered in the list beside it. A place
// under official advice is a small dot ringed in amber with no number: drawn so it is not missing, never offered.
let PLAN = null;
// all: { places, waters } drawn under the pins: before a start is chosen, every place and beach, each a way to begin; after
// it, the beaches round the start that the list does not number. A press picks the nearest within a finger's width.
async function plan(slot, start, pins, km, onPick, all = {}) {
  await load(); if (!slot.isConnected) return;
  const { places = [], waters = [] } = all;
  if (!PLAN) { PLAN = make('Map of the places and beaches Plan offers. The same places are in the list.', true);
    PLAN.map.createPane('begin').style.zIndex = 390; PLAN.canvas = L.canvas({ pane: 'begin' });
    PLAN.map.on('movestart zoomstart', () => { if (HOVER) HOVER(null, null, true); });
    PLAN.map.on('zoomend', () => { const r = PLAN.map.getZoom() < 8 ? 2.5 : 4.5; for (const w of PLAN.rings || []) w.setRadius(r); });
    PLAN.map.on('click', e => { const at = PLAN.map.latLngToContainerPoint(e.latlng), near = (list, d) => { let best = null; for (const p of list) { const q = PLAN.map.latLngToContainerPoint([p.lat, p.lon]), r = Math.hypot(q.x - at.x, q.y - at.y); if (r < d) { d = r; best = p; } } return best; };
      const p = near(PLAN.places, 22), w = p ? null : near(PLAN.waters, 18); if (p) PLAN.onPick(p.id); else if (w) PLAN.onPick('water:' + w.id); }); }
  seat(PLAN, slot); PLAN.layer.clearLayers(); PLAN.marks = new Map(); PLAN.places = places; PLAN.waters = waters; PLAN.onPick = onPick;
  PLAN.rings = waters.map(w => { const m = L.circleMarker([w.lat, w.lon], { renderer: PLAN.canvas, pane: 'begin', radius: 2.5, color: RING, weight: 1.5, fillColor: PAPER, fillOpacity: 1 }).addTo(PLAN.layer); if (HOVER) m.on(glance('water:' + w.id, w, 5, PLAN)); return m; });
  for (const p of places) { const m = L.circleMarker([p.lat, p.lon], { radius: 7, color: p.advised ? ADVICE : '#fff', weight: 2, fillColor: FILL[p.cls] || FILL['lv-none'], fillOpacity: 1 }).addTo(PLAN.layer); if (HOVER) m.on(glance(p.id, p, 8, PLAN)); }
  if (start && km > 0) L.circle([start.lat, start.lon], { radius: km * 1000, color: RING, weight: 1.5, opacity: .5, fill: false, dashArray: '4 6', interactive: false }).addTo(PLAN.layer);
  if (start) L.circleMarker([start.lat, start.lon], { radius: 7, color: '#fff', weight: 3, fillColor: INK, fillOpacity: 1, interactive: false }).bindTooltip('Your start').addTo(PLAN.layer);
  for (const p of [...pins].reverse()) {
    if (p.advised) { L.circleMarker([p.lat, p.lon], { radius: 6, color: ADVICE, weight: 3, fillColor: FILL[p.cls] || FILL['lv-none'], fillOpacity: 1 })
      .bindTooltip(tip(`${p.name}: ${p.words}`), { direction: 'top', offset: [0, -6] }).on('click', () => onPick(p.id)).addTo(PLAN.layer); continue; }
    const say = `${p.n}. ${p.name}: ${p.words}`;
    const m = L.marker([p.lat, p.lon], { icon: L.divIcon({ className: `pv-pin ${p.cls}`, html: `<span>${p.n}</span>`, iconSize: [30, 30], iconAnchor: [15, 15] }), title: say, alt: say, keyboard: true, riseOnHover: true, zIndexOffset: 1000 - p.n })
      .on('click', () => onPick(p.id)).on('add', e => { const el = e.target.getElement(); if (el) { el.setAttribute('aria-label', say);
        el.addEventListener('keydown', k => { if (k.key === 'Enter' || k.key === ' ') { k.preventDefault(); onPick(p.id); } }); } })
      .bindTooltip(tip(say), { direction: 'top', offset: [0, -14] }).addTo(PLAN.layer);
    PLAN.marks.set(p.id, m); }
  const key = `${start ? `${start.lat},${start.lon}` : places.length ? 'places' : waters.length ? 'waters' : '-'}|${start ? km : ''}|${pins.map(p => p.id).join()}`;
  if (PLAN.key !== key) { PLAN.key = key;
    const pts = [...(start ? [[start.lat, start.lon]] : []), ...pins.filter(p => !p.advised).map(p => [p.lat, p.lon]), ...(start ? [] : (places.length ? places : waters).map(p => [p.lat, p.lon]))];
    // Nothing suggested within the reach: the whole reach, so the beaches in it show.
    if (start && km > 0 && pts.length < 2) { const b = L.latLng(start.lat, start.lon).toBounds(km * 2000); pts.push(b.getSouthWest(), b.getNorthEast()); }
    if (!pts.length) { PLAN.key = null; return; }
    PLAN.map.options.zoomSnap = 0.25; PLAN.map.fitBounds(L.latLngBounds(pts), { paddingTopLeft: [56, start ? 56 : 24], paddingBottomRight: [56, start ? 56 : 92], maxZoom: 13, animate: false }); PLAN.map.options.zoomSnap = 1; }
  const r = PLAN.map.getZoom() < 8 ? 2.5 : 4.5; for (const w of PLAN.rings) w.setRadius(r);
}
function planHi(id) { if (!PLAN || !PLAN.marks) return;
  for (const [k, m] of PLAN.marks) { const el = m.getElement(); if (el) el.classList.toggle('hi', k === id); if (k === id) m.setZIndexOffset(5000); else m.setZIndexOffset(1000); } }
window.PVMap = { hover, home, homeTo, place, plan, planHi, load, tiles, layers, satAt, size: () => { if (HOME) HOME.map.invalidateSize(); if (PLAN) PLAN.map.invalidateSize(); } };
})();
