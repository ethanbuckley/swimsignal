/* SwimSignal stage 2 prototype: the map.
 *
 * MapLibre GL JS drawing vector tiles from two PMTiles files served as static files:
 *   tiles/uk-osm.pmtiles        the OpenStreetMap basemap (Protomaps build, ODbL), optional; 320 MB to zoom 12;
 *   tiles/region/               the same basemap cut into a light first file (light.pmtiles, zooms 0 to 8, 8.5 MB)
 *                               and regional files for zooms 9 to 12 (index.json lists them), built by
 *                               tools/split_basemap.py; used instead of the single file when present;
 *   tiles/river-basemap.pmtiles every river in Great Britain (OS Open Rivers, OGL) with land and lakes
 *                               (Natural Earth), built by tools/make_rivers.py and tippecanoe, 25.7 MB.
 * If the OpenStreetMap file is missing the map falls back to the river basemap alone. If WebGL or MapLibre
 * fails, the page says so and every forecast stays readable in the panel (app.js never depends on the map).
 *
 * Layers are registered with a group and a time rule, so later layers (rainfall radar, river flow, spill water
 * moving downstream, uncertainty) plug into the same timeline. See ARCHITECTURE in NOTES.md.
 * Prototype only: not part of the site build.
 */
(function () {
  const SS = window.SS;

  // Colours. Light is the default; dark is C's night map, optional.
  const THEMES = {
    light: {
      sea: '#c4dae5', earth: '#f3f1eb', park: '#e1e8d6', wood: '#dbe4d2', water: '#c4dae5', building: '#e7e3da',
      roadCase: '#d9d3c7', road: '#ffffff', minor: '#fbfaf6', path: '#bdb5a5', rail: '#c9c4ba', boundary: '#9aa6ae',
      label: '#4a5661', labelHalo: '#f3f1eb', town: '#1c2a38', river: '#2f7fb8', riverLabel: '#24648f', glow: null,
      level: { low: '#3b7d4f', moderate: '#b7791f', high: '#c2552a', 'very high': '#a32d2d' },
      none: '#4aa39a', nofc: '#98a2aa', ring: '#ffffff', edge: 'rgba(14,27,44,0.32)', official: '#7d1f2c', overflow: '#5b1a1a', overflowLine: '#ffffff', path: '#0b6c72',
    },
    dark: {
      sea: '#0a1723', earth: '#0d1a26', park: '#11222d', wood: '#10202b', water: '#0a1723', building: '#16242f',
      roadCase: '#0d1a26', road: '#1d2d3b', minor: '#17252f', path: '#24394a', rail: '#22313d', boundary: '#3c5163',
      label: '#8fa3b3', labelHalo: '#0d1a26', town: '#d5e0e8', river: '#4fb3d9', riverLabel: '#7cc7e6', glow: '#4fb3d9',
      level: { low: '#4fbf7f', moderate: '#e3a72a', high: '#ef7a45', 'very high': '#e45a55' },
      none: '#3fc1bb', nofc: '#7f8c97', ring: '#0d1a26', edge: null, official: '#f08aa0', overflow: '#f4a3a3', overflowLine: '#0d1a26', path: '#7de3dc',
    },
  };
  const BARS = { low: 1, moderate: 2, high: 3, 'very high': 4 };
  const KEYS = { low: 'low', moderate: 'mod', high: 'high', 'very high': 'vh', 'no overflows': 'none' };
  const keyOf = l => KEYS[l] || 'nofc';

  // River width by the length of river upstream (km) and zoom.
  const SIZE = ['step', ['get', 'u'], 0.35, 3, 0.6, 10, 1, 40, 1.5, 150, 2.2];
  const riverWidth = k => ['interpolate', ['exponential', 1.6], ['zoom'], 5, ['*', SIZE, 0.45 * k], 9, ['*', SIZE, 1.0 * k], 13, ['*', SIZE, 2.4 * k], 16, ['*', SIZE, 5 * k]];

  function buildStyle(theme, font, withOsm) {
    const c = THEMES[theme];
    const F = [`${font}-500`], FB = [`${font}-700`];
    const kind = ['get', 'pmap:kind'];
    const L = [];
    L.push({ id: 'bg', type: 'background', paint: { 'background-color': c.sea } });
    if (withOsm === 'regional' && !/[?&]nolite\b/.test(location.search)) {   // ?nolite: without it, to measure its cost
      // Under the detail: the river file's own land and lakes (Natural Earth, already loaded with the rivers), so a
      // region whose file has not arrived yet still shows its coast and big lakes, at no extra download. The
      // street map draws over it once its file comes.
      L.push({ id: 'lite-earth', type: 'fill', source: 'rb', 'source-layer': 'land', minzoom: 8, paint: { 'fill-color': c.earth } });
      L.push({ id: 'lite-water', type: 'fill', source: 'rb', 'source-layer': 'lakes', minzoom: 8, paint: { 'fill-color': c.water } });
    }
    if (withOsm) {
      L.push({ id: 'earth', type: 'fill', source: 'osm', 'source-layer': 'earth', paint: { 'fill-color': c.earth } });
      L.push({ id: 'landuse-park', type: 'fill', source: 'osm', 'source-layer': 'landuse',
        filter: ['in', kind, ['literal', ['park', 'nature_reserve', 'grass', 'meadow', 'recreation_ground', 'golf_course', 'cemetery', 'village_green', 'garden']]],
        paint: { 'fill-color': c.park, 'fill-opacity': ['interpolate', ['linear'], ['zoom'], 6, 0.5, 11, 1] } });
      L.push({ id: 'natural-wood', type: 'fill', source: 'osm', 'source-layer': 'natural',
        filter: ['in', kind, ['literal', ['wood', 'forest', 'scrub', 'heath']]], paint: { 'fill-color': c.wood, 'fill-opacity': 0.9 } });
      L.push({ id: 'landuse-wood', type: 'fill', source: 'osm', 'source-layer': 'landuse',
        filter: ['in', kind, ['literal', ['wood', 'forest']]], paint: { 'fill-color': c.wood } });
      L.push({ id: 'water', type: 'fill', source: 'osm', 'source-layer': 'water', paint: { 'fill-color': c.water } });
      L.push({ id: 'buildings', type: 'fill', source: 'osm', 'source-layer': 'buildings', minzoom: 13,
        paint: { 'fill-color': c.building, 'fill-opacity': ['interpolate', ['linear'], ['zoom'], 13, 0, 14, 0.9] } });
      L.push({ id: 'boundaries', type: 'line', source: 'osm', 'source-layer': 'boundaries',
        filter: ['<=', ['get', 'pmap:min_admin_level'], 2],
        paint: { 'line-color': c.boundary, 'line-width': 0.8, 'line-dasharray': [3, 2] } });
      L.push({ id: 'paths', type: 'line', source: 'osm', 'source-layer': 'roads', minzoom: 13,
        filter: ['==', kind, 'path'], paint: { 'line-color': c.path, 'line-width': 1, 'line-dasharray': [2, 1.5] } });
      L.push({ id: 'roads-minor', type: 'line', source: 'osm', 'source-layer': 'roads', minzoom: 11,
        filter: ['in', kind, ['literal', ['minor_road', 'other']]],
        paint: { 'line-color': c.minor, 'line-width': ['interpolate', ['exponential', 1.6], ['zoom'], 11, 0.5, 16, 7] } });
      L.push({ id: 'roads-major-case', type: 'line', source: 'osm', 'source-layer': 'roads', minzoom: 7,
        filter: ['in', kind, ['literal', ['highway', 'major_road']]], layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: { 'line-color': c.roadCase, 'line-width': ['interpolate', ['exponential', 1.6], ['zoom'], 7, 1, 16, 14] } });
      L.push({ id: 'roads-major', type: 'line', source: 'osm', 'source-layer': 'roads', minzoom: 6,
        filter: ['in', kind, ['literal', ['highway', 'major_road']]], layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: { 'line-color': c.road, 'line-width': ['interpolate', ['exponential', 1.6], ['zoom'], 6, 0.4, 16, 11] } });
      L.push({ id: 'rail', type: 'line', source: 'osm', 'source-layer': 'roads', minzoom: 10, filter: ['==', kind, 'rail'],
        paint: { 'line-color': c.rail, 'line-width': 1, 'line-dasharray': [4, 3] } });
    } else {
      L.push({ id: 'rb-land', type: 'fill', source: 'rb', 'source-layer': 'land', paint: { 'fill-color': c.earth } });
      L.push({ id: 'rb-lakes', type: 'fill', source: 'rb', 'source-layer': 'lakes', paint: { 'fill-color': c.water } });
    }
    // The rivers: the subject of the map. OS Open Rivers in Great Britain, Natural Earth in Ireland.
    // With the street map underneath, lines through lakes are hidden from zoom 9, where the lake itself is drawn.
    const notInLake = withOsm ? { filter: ['any', ['!=', ['get', 'lk'], 1], ['<', ['zoom'], 9]] } : {};
    if (c.glow) L.push({ id: 'river-glow', type: 'line', source: 'rb', 'source-layer': 'rivers', ...notInLake, layout: { 'line-cap': 'round', 'line-join': 'round' },
      paint: { 'line-color': c.glow, 'line-opacity': 0.22, 'line-blur': 3, 'line-width': riverWidth(3.2) } });
    L.push({ id: 'rivers', type: 'line', source: 'rb', 'source-layer': 'rivers', ...notInLake, layout: { 'line-cap': 'round', 'line-join': 'round' },
      paint: { 'line-color': c.river, 'line-width': riverWidth(1),
        'line-opacity': ['interpolate', ['linear'], ['zoom'], 5, ['step', ['get', 'u'], 0.45, 40, 0.8, 150, 0.95], 11, ['step', ['get', 'u'], 0.6, 3, 0.85, 10, 1]] } });
    L.push({ id: 'river-names', type: 'symbol', source: 'rb', 'source-layer': 'rivers', minzoom: 8.5,
      filter: ['all', ['has', 'n'], ['>=', ['get', 'u'], ['step', ['zoom'], 40, 10, 10, 12, 2]]],
      layout: { 'symbol-placement': 'line', 'text-field': ['get', 'n'], 'text-font': F, 'text-size': 12, 'text-letter-spacing': 0.04, 'symbol-spacing': 400, 'text-max-angle': 30 },
      paint: { 'text-color': c.riverLabel, 'text-halo-color': c.labelHalo, 'text-halo-width': 1.4 } });
    if (withOsm) {
      L.push({ id: 'road-names', type: 'symbol', source: 'osm', 'source-layer': 'roads', minzoom: 14,
        layout: { 'symbol-placement': 'line', 'text-field': ['get', 'name'], 'text-font': F, 'text-size': 11 },
        paint: { 'text-color': c.label, 'text-halo-color': c.labelHalo, 'text-halo-width': 1.2 } });
      L.push({ id: 'towns', type: 'symbol', source: 'osm', 'source-layer': 'places', filter: ['==', kind, 'locality'],
        layout: { 'text-field': ['coalesce', ['get', 'name:en'], ['get', 'name']], 'text-font': F,
          'text-size': ['interpolate', ['linear'], ['zoom'], 6, 11, 12, 14], 'text-padding': 6, 'text-max-width': 8 },
        paint: { 'text-color': c.town, 'text-halo-color': c.labelHalo, 'text-halo-width': 1.6, 'text-opacity': 0.85 } });
    }
    const sources = {
      rb: { type: 'vector', url: 'pmtiles://tiles/river-basemap.pmtiles',
        attribution: 'Rivers: contains OS data &copy; Crown copyright and database right 2026 (OS Open Rivers). Land and lakes: Natural Earth.' },
    };
    const osmCredit = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors (Protomaps build)';
    if (withOsm === 'regional') {
      sources.osm = { type: 'vector', tiles: ['ssregion://{z}/{x}/{y}'], minzoom: 0, maxzoom: 12, bounds: [-10.7, 49.8, 1.9, 60.95], attribution: osmCredit };
    } else if (withOsm) sources.osm = { type: 'vector', url: `pmtiles://${OSM_FILE}`, attribution: osmCredit };
    return { version: 8, glyphs: 'glyphs/{fontstack}/{range}.pbf', sources, layers: L };
  }

  // Marks drawn here as images, so no sprite file is needed. A level is never colour alone: places carry one to
  // four bars, nothing-monitored-upstream is an open ring, no forecast is a dashed grey ring, official advice is a
  // diamond. Overflows are triangles (pointing down, like an outfall), so they never read as places.
  function drawIcons(map, theme) {
    const c = THEMES[theme], R = window.devicePixelRatio > 1 ? 2 : 1;
    const make = (w, h, fn) => {
      const cv = document.createElement('canvas'); cv.width = w * R; cv.height = h * R;
      const x = cv.getContext('2d'); x.scale(R, R); fn(x);
      return { width: w * R, height: h * R, data: x.getImageData(0, 0, w * R, h * R).data };
    };
    // A hairline outside the white ring keeps the amber, teal and grey marks visible on pale land (they are under 3:1
    // against it on their own).
    const edge = (x, m, r) => { if (!c.edge) return; x.beginPath(); x.arc(m, m, r, 0, 7); x.fillStyle = c.edge; x.fill(); };
    const add = (id, img) => { if (map.hasImage(id)) map.removeImage(id); map.addImage(id, img, { pixelRatio: R }); };
    const S = 26, mid = S / 2;
    const mark = (x, m, r, l, n) => {
      edge(x, m, r + 2.5); x.beginPath(); x.arc(m, m, r + 1.6, 0, 7); x.fillStyle = c.ring; x.fill();
      x.beginPath(); x.arc(m, m, r, 0, 7); x.fillStyle = c.level[l]; x.fill();
      const bw = r * 0.22, gap = r * 0.12, base = m + r * 0.45, x0 = m - (4 * bw + 3 * gap) / 2;
      for (let i = 0; i < 4; i++) {
        const h = r * (0.35 + 0.22 * i);
        x.fillStyle = i < n ? '#ffffff' : 'rgba(255,255,255,0.32)';
        x.fillRect(x0 + i * (bw + gap), base - h, bw, h);
      }
    };
    // A live spill upstream of a place forecast at low or moderate risk: the same mark with the filled red triangle of
    // a discharging overflow at its top right, so the map shows the disagreement rather than hiding it.
    const badge = (x, cx, cy) => {
      x.save(); x.translate(cx - 8, cy - 8);
      x.beginPath(); x.moveTo(2, 3); x.lineTo(14, 3); x.lineTo(8, 13.5); x.closePath();
      x.lineJoin = 'round'; x.lineWidth = 3; x.strokeStyle = c.ring; x.stroke(); x.fillStyle = c.overflow; x.fill();
      x.lineWidth = 1; x.strokeStyle = c.overflowLine; x.stroke(); x.restore();
    };
    for (const [l, n] of Object.entries(BARS)) {
      for (const big of [false, true]) {
        const s = big ? 34 : S, m = s / 2, r = big ? 14 : 10.5;
        add(`pl-${KEYS[l]}${big ? '-big' : ''}`, make(s, s, x => mark(x, m, r, l, n)));
        if (l === 'low' || l === 'moderate') {
          const s2 = s + 14, m2 = s2 / 2;
          add(`pl-${KEYS[l]}-cf${big ? '-big' : ''}`, make(s2, s2, x => { mark(x, m2, r, l, n); badge(x, m2 + r * 0.8, m2 - r * 0.85); }));
        }
      }
    }
    for (const big of [false, true]) {
      const s = big ? 34 : S, m = s / 2, r = big ? 13 : 9.5, sfx = big ? '-big' : '';
      add(`pl-none${sfx}`, make(s, s, x => {
        edge(x, m, r + 2.4); x.beginPath(); x.arc(m, m, r + 1.5, 0, 7); x.fillStyle = c.ring; x.fill();
        x.beginPath(); x.arc(m, m, r - 1.6, 0, 7); x.lineWidth = 3.4; x.strokeStyle = c.none; x.stroke();
      }));
      add(`pl-nofc${sfx}`, make(s, s, x => {
        edge(x, m, r + 2.4); x.beginPath(); x.arc(m, m, r + 1.5, 0, 7); x.fillStyle = c.ring; x.fill();
        x.setLineDash([3, 2.4]); x.beginPath(); x.arc(m, m, r - 1.4, 0, 7); x.lineWidth = 2.2; x.strokeStyle = c.nofc; x.stroke();
      }));
    }
    add('official', make(36, 36, x => {
      x.translate(18, 18); x.rotate(Math.PI / 4);
      x.lineWidth = 2.6; x.strokeStyle = c.official; x.strokeRect(-11.5, -11.5, 23, 23);
    }));
    const tri = (x, fill) => {
      x.beginPath(); x.moveTo(2, 3); x.lineTo(14, 3); x.lineTo(8, 13.5); x.closePath();
      x.lineJoin = 'round'; x.lineWidth = 2.6; x.strokeStyle = c.overflowLine; x.stroke();
      if (fill) { x.fillStyle = c.overflow; x.fill(); } else { x.lineWidth = 1.6; x.strokeStyle = c.overflow; x.stroke(); }
    };
    add('of-dis', make(16, 16, x => tri(x, true)));
    add('of-stop', make(16, 16, x => tri(x, false)));
    // A forecast chance of spilling, not an observation: a dashed outline in ink, never the filled red of a live spill.
    add('of-fc', make(16, 16, x => {
      x.beginPath(); x.moveTo(2, 3); x.lineTo(14, 3); x.lineTo(8, 13.5); x.closePath();
      x.lineJoin = 'round'; x.lineWidth = 2.6; x.strokeStyle = c.overflowLine; x.stroke();
      x.setLineDash([2.2, 1.8]); x.lineWidth = 1.6; x.strokeStyle = c.town; x.stroke();
    }));
    add('of-none', make(12, 12, x => { x.strokeStyle = c.nofc; x.lineWidth = 1.4; x.beginPath(); x.moveTo(3, 3); x.lineTo(9, 9); x.moveTo(9, 3); x.lineTo(3, 9); x.stroke(); }));
    void mid;
  }

  // Placement order: a place under official advice first, then saved places, then the higher level. Lower keys are placed first.
  // The mark for day d; on a live day a place with a spill upstream against a low or moderate forecast gets the badge.
  const placeIcon = (d, sfx) => liveDay(d) ? ['concat', 'pl-', ['get', 'k' + d], ['case', ['==', ['get', 'cf'], 1], '-cf', ''], sfx] : ['concat', 'pl-', ['get', 'k' + d], sfx];
  const placeKey = d => ['-', 0, ['+', ['get', 'r' + d], ['*', 10, ['get', 'sv']], ['*', 20, ['get', 'off']]]];
  // Labels: the name from zoom 9, the level word under it from zoom 11.
  const placeText = (map, d) => ['step', ['zoom'], '', 9, ['get', 'name'], 11,
    ['format', ['get', 'name'], {}, '\n', {}, ['get', 'w' + d], { 'text-font': ['literal', [`${map.__font}-700`]] }]];
  function placesGeoJSON() {
    return { type: 'FeatureCollection', features: SS.places.map(p => {
      const l0 = SS.level(p, 0);
      const cf = (l0 === 'low' || l0 === 'moderate') && p.now && p.now.discharging > 0 ? 1 : 0;
      const props = { id: p.id, name: p.name, off: p.official && p.official.restricts ? 1 : 0, sv: SS.saved().includes(p.id) ? 1 : 0, cf };
      for (let d = 0; d < 5; d++) {
        const l = SS.level(p, d);
        props['k' + d] = keyOf(l); props['w' + d] = SS.levelShort(l);
        props['r' + d] = SS.isForecast(l) ? SS.ORDER[l] : l === SS.NO_OVERFLOWS ? 0.5 : -1;
      }
      return { type: 'Feature', id: SS.places.indexOf(p), properties: props, geometry: { type: 'Point', coordinates: [p.lon, p.lat] } };
    }) };
  }
  const OF_CODE = { 1: 'of-dis', 2: 'of-stop', 3: 'of-none' };
  function overflowsGeoJSON() {
    return { type: 'FeatureCollection', features: SS.D.overflows.filter(o => o[2]).map(o => ({ type: 'Feature',
      properties: { s: o[2], icon: OF_CODE[o[2]] }, geometry: { type: 'Point', coordinates: [o[1], o[0]] } })) };
  }

  /* ---- The layer registry ------------------------------------------------------------------------------------
   * group: 'forecast' (modelled, the level), 'observed' (measured or reported now), 'official' (advice from a
   * regulator), 'context' (what helps read the map). time: 'day' (follows the timeline), 'live' (now only; dimmed
   * on other days, and the key says so), 'none'. add() runs after every style load, so the theme can change.
   */
  const REG = [];
  // Live status is drawn as live only on the issue's own day, while it is today and the poll is under six hours old.
  const liveDay = d => d === 0 && SS.firstDay === 0 && SS.liveFresh();
  const register = def => REG.push(def);

  register({ id: 'overflows', group: 'observed', time: 'live', label: 'Overflows: live status', on: true,
    add(map) {
      map.addSource('overflows', { type: 'geojson', data: overflowsGeoJSON() });
      map.addLayer({ id: 'overflows', type: 'symbol', source: 'overflows', minzoom: 6,
        // Discharging ones from zoom 6; stopped and no-reading ones only from zoom 11, where they no longer crowd the places.
        filter: ['any', ['==', ['get', 's'], 1], ['>=', ['zoom'], 11]],
        layout: { 'icon-image': ['get', 'icon'], 'icon-size': ['interpolate', ['linear'], ['zoom'], 6, 0.55, 10, 0.9, 14, 1.1],
          'icon-allow-overlap': true, 'symbol-sort-key': ['-', 0, ['get', 's']] },
        paint: { 'icon-opacity': 1 } });
    },
    update(map, t) { map.setPaintProperty('overflows', 'icon-opacity', liveDay(t.day) ? 1 : 0.18); },
  });
  register({ id: 'upstream', group: 'forecast', time: 'day', label: 'The open place\'s overflows', on: true,
    add(map) {
      map.addSource('path', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
      map.addSource('upstream', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
      const c = THEMES[map.__theme];
      map.addLayer({ id: 'path-case', type: 'line', source: 'path', layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: { 'line-color': c.ring, 'line-width': ['interpolate', ['linear'], ['zoom'], 8, 5, 14, 10], 'line-opacity': 0.9 } });
      map.addLayer({ id: 'path', type: 'line', source: 'path', layout: { 'line-cap': 'round', 'line-join': 'round' },
        paint: { 'line-color': c.path, 'line-width': ['interpolate', ['linear'], ['zoom'], 8, 2.6, 14, 5] } });
      map.addLayer({ id: 'upstream', type: 'symbol', source: 'upstream',
        layout: { 'icon-image': ['get', 'icon'], 'icon-size': 1.15, 'icon-allow-overlap': true,
          'text-field': ['get', 'label'], 'text-font': [`${map.__font}-500`], 'text-size': 11.5, 'text-offset': [0, 1.1], 'text-anchor': 'top', 'text-optional': true },
        paint: { 'text-color': c.town, 'text-halo-color': c.labelHalo, 'text-halo-width': 1.6 } });
    },
    update(map, t) {
      const p = t.place && SS.byId[t.place];
      const path = p && SS.D.paths[p.id];
      // A traced path is a list of polylines, each a flat [lon, lat, lon, lat, ...] array.
      const pairs = flat => flat.reduce((a, v, i) => (i % 2 ? a[a.length - 1].push(v) : a.push([v]), a), []);
      map.getSource('path').setData({ type: 'FeatureCollection', features: path ? [{ type: 'Feature', properties: {},
        geometry: { type: 'MultiLineString', coordinates: path.map(pairs) } }] : [] });
      const cons = p ? (SS.D.contributors[p.id] || []) : [];
      map.getSource('upstream').setData({ type: 'FeatureCollection', features: cons.filter(o => o.lat).map(o => {
        const chance = o.p ? o.p[t.day] : null;
        const label = liveDay(t.day) ? (o.st === 1 ? 'Discharging now' : '') : t.day === 0 ? '' : (chance != null ? `${Math.round(chance * 100)}% chance ${SS.dayShort(SS.dates[t.day]).replace('Today', 'today')}` : '');
        const icon = liveDay(t.day) ? (o.st === 1 ? 'of-dis' : o.st === 2 ? 'of-stop' : o.st === 3 ? 'of-none' : 'of-stop') : t.day === 0 ? 'of-none' : 'of-fc';
        return { type: 'Feature', properties: { icon, label },
          geometry: { type: 'Point', coordinates: [o.lon, o.lat] } };
      }) });
    },
  });
  register({ id: 'places', group: 'forecast', time: 'day', label: 'Places: pollution risk', on: true,
    add(map) {
      map.addSource('places', { type: 'geojson', data: placesGeoJSON() });
      const c = THEMES[map.__theme];
      map.addLayer({ id: 'official', type: 'symbol', source: 'places', filter: ['==', ['get', 'off'], 1],
        layout: { 'icon-image': 'official', 'icon-allow-overlap': true, 'icon-size': ['interpolate', ['linear'], ['zoom'], 5, 0.8, 10, 1.05] } });
      map.addLayer({ id: 'places', type: 'symbol', source: 'places',
        // Decluttered: marks do not overlap. Where two would, the higher risk is placed first and stays (a saved place
        // ranks above all), so hiding can only ever hide an equal or lower level; the key says to zoom in.
        layout: { 'icon-image': placeIcon(0, ''), 'icon-allow-overlap': false, 'icon-padding': 0,
          'icon-size': ['interpolate', ['linear'], ['zoom'], 4.5, 0.58, 8, 0.82, 11, 1],
          'symbol-sort-key': placeKey(0),
          'text-field': placeText(map, 0),
          'text-font': [`${map.__font}-500`], 'text-size': 12, 'text-variable-anchor': ['top', 'bottom', 'right', 'left'], 'text-radial-offset': 1.15,
          'text-justify': 'auto', 'text-optional': true, 'text-max-width': 10, 'text-padding': 3 },
        paint: { 'text-color': c.town, 'text-halo-color': c.labelHalo, 'text-halo-width': 1.6 } });
      map.addLayer({ id: 'place-selected', type: 'symbol', source: 'places', filter: ['==', ['get', 'id'], ''],
        layout: { 'icon-image': placeIcon(0, '-big'), 'icon-allow-overlap': true, 'text-allow-overlap': true,
          'text-field': ['format', ['get', 'name'], {}, '\n', {}, ['get', 'w0'], { 'text-font': ['literal', [`${map.__font}-700`]] }],
          'text-font': [`${map.__font}-700`], 'text-size': 13, 'text-offset': [0, 1.6], 'text-anchor': 'top', 'text-max-width': 12 },
        paint: { 'text-color': c.town, 'text-halo-color': c.labelHalo, 'text-halo-width': 2 } });
    },
    update(map, t) {
      const d = t.day;
      map.setLayoutProperty('places', 'icon-image', placeIcon(d, ''));
      map.setLayoutProperty('places', 'symbol-sort-key', placeKey(d));
      map.setLayoutProperty('places', 'text-field', placeText(map, d));
      map.setLayoutProperty('place-selected', 'icon-image', placeIcon(d, '-big'));
      map.setLayoutProperty('place-selected', 'text-field', ['format', ['get', 'name'], {}, '\n', {}, ['get', 'w' + d], { 'text-font': ['literal', [`${map.__font}-700`]] }]);
      map.setFilter('places', ['!=', ['get', 'id'], t.place || '']);
      map.setFilter('place-selected', ['==', ['get', 'id'], t.place || '']);
    },
  });
  /* Slots for later layers, not built and not shown (their data does not exist yet):
   *  radar      group 'observed', time 'hour': a raster source per hour, opacity 0.6 under the rivers.
   *  flow       group 'observed'/'forecast', time 'hour': river links coloured by flow against usual, joined on
   *             the river tiles' link number (feature-state, promoteId 'i').
   *  transport  group 'forecast', time 'hour': spill water moving down each link, the same join.
   *  uncertainty group 'forecast', time 'day': the members' spread as the width of a ring round each place.
   */

  /* ---- The map object ---------------------------------------------------------------------------------------- */
  async function hasFile(url) {
    try { const r = await fetch(url, { headers: { Range: 'bytes=0-15' } }); return r.ok; } catch (e) { return false; }
  }
  function webglOK() {
    try { const c = document.createElement('canvas'); return !!(c.getContext('webgl2') || c.getContext('webgl')); } catch (e) { return false; }
  }

  // ?osm=z12 or ?osm=z14 picks a cut-out of a given depth (tiles/uk-osm-z12.pmtiles, ...) for comparison;
  // otherwise tiles/uk-osm.pmtiles, whatever depth was fetched.
  const OSM_FILE = (m => m ? `tiles/uk-osm-${m[1]}.pmtiles` : 'tiles/uk-osm.pmtiles')(location.search.match(/[?&]osm=(z\d+)\b/));
  // Regional basemap: zooms 0 to 8 come from one light file for the whole map; zooms 9 to 12 come from the file
  // for the zoom-7 square (or, where that was too big, the zoom-8 square) that holds the tile, so a visitor only
  // ever touches the light file and the files for the area in view. ?osm=single (or ?osm=z12) uses the one file.
  const REGION_DIR = 'tiles/region/';
  const OSM_PICK = (location.search.match(/[?&]osm=(\w+)/) || [])[1];
  async function regionIndex() {
    if (OSM_PICK && OSM_PICK !== 'regional') return null;
    try { const r = await fetch(REGION_DIR + 'index.json'); return r.ok ? await r.json() : null; } catch (e) { return null; }
  }
  function regionFile(index, z, x, y) {
    if (z <= 8) return REGION_DIR + 'light.pmtiles';
    for (const cz of [8, 7]) { const cx = x >> (z - cz), cy = y >> (z - cz); if (index[`${cz}/${cx}/${cy}`] != null) return `${REGION_DIR}${cz}-${cx}-${cy}.pmtiles`; }
    return null;
  }
  async function create(el, opts) {
    if (!window.maplibregl || !webglOK() || /[?&]nomap\b/.test(location.search)) throw new Error('This browser cannot draw the map (no WebGL).');
    const protocol = new pmtiles.Protocol();
    maplibregl.addProtocol('pmtiles', protocol.tile);
    const noOsm = /[?&]noosm\b/.test(location.search);
    const index = noOsm ? null : await regionIndex();
    if (index) maplibregl.addProtocol('ssregion', async (params, ac) => {
      const m = params.url.match(/^ssregion:\/\/(\d+)\/(\d+)\/(\d+)/), z = +m[1], x = +m[2], y = +m[3];
      const url = regionFile(index, z, x, y);
      if (!url) return { data: new Uint8Array() };   // open sea outside every regional file
      let a = protocol.get(url);
      if (!a) { a = new pmtiles.PMTiles(url); protocol.add(a); }
      const t = await a.getZxy(z, x, y, ac.signal);
      return { data: t ? new Uint8Array(t.data) : new Uint8Array() };
    });
    const withOsm = noOsm ? false : index ? 'regional' : await hasFile(OSM_FILE) ? 'single' : false;
    const state = { theme: opts.theme || 'light', font: opts.font || 'figtree', withOsm, t: { day: 0, place: null } };
    const map = new maplibregl.Map({ container: el, style: buildStyle(state.theme, state.font, withOsm),
      bounds: opts.bounds || [[-8.2, 49.9], [1.9, 58.8]], fitBoundsOptions: { padding: opts.padding || 20 },
      maxBounds: [[-16, 47], [8, 63]], minZoom: 4, maxZoom: 17, attributionControl: false, dragRotate: false, pitchWithRotate: false,
      cooperativeGestures: false, fadeDuration: 150 });
    map.touchZoomRotate.disableRotation();
    map.keyboard.enable();
    map.addControl(new maplibregl.AttributionControl({ compact: true }), 'bottom-right');
    // On narrow maps the full credit line runs under the timeline: start it folded behind the (i) button.
    map.once('load', () => { if (el.clientWidth < 900) { const a = el.querySelector('.maplibregl-ctrl-attrib'); if (a) a.classList.remove('maplibregl-compact-show'); } });
    map.__theme = state.theme; map.__font = state.font;
    const ready = () => {
      drawIcons(map, state.theme);
      for (const L of REG) { L.add(map); L.update(map, state.t); }
    };
    map.on('style.load', ready);
    map.on('error', e => { if (opts.onError) opts.onError(e && e.error ? e.error.message : 'map error'); });
    const api = {
      map, withOsm,
      setTime(t) { Object.assign(state.t, t); if (map.isStyleLoaded() && map.getLayer('places')) for (const L of REG) L.update(map, state.t); },
      setTheme(theme) {
        if (theme === state.theme) return; state.theme = theme; map.__theme = theme;
        map.setStyle(buildStyle(theme, state.font, withOsm), { diff: false });
      },
      setFont(font) { state.font = font; map.__font = font; map.setStyle(buildStyle(state.theme, font, withOsm), { diff: false }); },
      // Saving a place changes its placement order on the map.
      refreshPlaces() { const src = map.getSource('places'); if (src) src.setData(placesGeoJSON()); },
      get state() { return state; },
      layers: REG,
    };
    return api;
  }

  window.SSMap2 = { create, THEMES, keyOf, BARS };
})();
