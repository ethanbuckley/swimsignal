// The lake map on a lake place's page: the land round the lake, and what lies upwind of each part for the wind at the hour
// picked in the hours above it (docs/LAKE-WIND-MAP-2026-12.md). Files: preview/lakes/<lake>.json and .webp, made once by
// scripts/wind_exposure/build.py, and read only when a reader opens the map. Two shapes, each shown on its own: water
// upwind and land upwind. They are not joined into a shelter figure: nothing shows that one would hold. Where the radar check
// held (CALM), a third view says which third of the lake is likely calmer and which rougher for the direction (lakes/calm/<lake>.json). It gives no wind speed for a part of the lake, no wave height and no verdict.
//   LakeWind.slot(spot) -> html, or '' where there is no map   LakeWind.mount(root, spot)   LakeWind.setWind(id, wind)
//   wind: { from, kmh, gust, said }, or null where the hour has none
const LakeWind = (() => {
  const mph = k => Math.round(k * 0.621371);   // the wind is stored in km/h and said in mph, as on a beach's page
  const FROM = ['north', 'north east', 'east', 'south east', 'south', 'south west', 'west', 'north west'];
  // The listed places on a mapped lake. tests/test_lake_wind.py holds this to the files.
  const LAKES = { windermere: ['Windermere', 'bw-ukd1203-45625', 'bw-ukd1203-45650', 'bw-ukd1203-45675', 'bw-ukd1203-45700', 'osm-windermere-waterhead'],
    coniston: ['Coniston Water', 'bw-ukd1230-45725', 'bw-ukd1230-45750', 'bw-ukd1230-45775'], ullswater: ['Ullswater', 'ullswater-glenridding', 'ullswater-pooley-bridge', 'osm-ullswater-sandwick'],
    'derwent-water': ['Derwent Water', 'bw-ukd1101-45800', 'derwent-water-calfclose'], 'wast-water': ['Wast Water', 'wastwater'], 'rutland-water': ['Rutland Water', 'bw-ukf2208-09701', 'bw-ukf2208-09702'],
    'semer-water': ['Semerwater', 'semerwater'], 'frensham-great-pond': ['Frensham Great Pond', 'bw-ukj2310-11945'], bassenthwaite: ['Bassenthwaite Lake', 'bassenthwaite'], 'crummock-water': ['Crummock Water', 'crummock-water'],
    buttermere: ['Buttermere', 'buttermere'], loweswater: ['Loweswater', 'loweswater'], grasmere: ['Grasmere', 'grasmere'], 'rydal-water': ['Rydal Water', 'rydal-water'], 'brothers-water': ['Brothers Water', 'brothers-water'], 'elter-water': ['Elter Water', 'elter-water'] };
  // The lakes where the calmer third held against radar pictures it had not learned from (docs/LAKE-CALMER-WATER-2026-12.md).
  const CALM = ['windermere', 'coniston', 'ullswater', 'derwent-water', 'wast-water', 'rutland-water', 'semer-water', 'bassenthwaite', 'crummock-water', 'loweswater', 'grasmere'];
  const CALM_MPH = [9, 27];   // the winds in the radar pictures: 4 to 12 m/s
  const lakeOf = id => Object.keys(LAKES).find(k => LAKES[k].indexOf(id, 1) > 0) || null;
  const turn = d => ((d % 360) + 360) % 360, fromSaid = d => FROM[Math.round(turn(d) / 45) % 8];
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const LAYERS = {
    water: { name: 'Water upwind', ramp: [[232, 246, 244], [132, 200, 200], [22, 124, 136], [6, 58, 72]], end: lake => `${metres(lake.max.water)} of open water` },
    land: { name: 'Land upwind', ramp: [[241, 236, 247], [193, 172, 217], [122, 86, 163], [58, 32, 92]], end: lake => `${Math.round(lake.max.land)}° above the water` },
    calm: { name: 'Likely calmer', ramp: [[226, 244, 250], [148, 186, 214], [38, 72, 122]] },
  };
  const metres = m => (m < 950 ? `${Math.max(0, Math.round(m / 50) * 50)} m` : `${(m / 1000).toFixed(1)} km`);
  const bytes = s => (typeof atob === 'function' ? Uint8Array.from(atob(s), c => c.charCodeAt(0)) : new Uint8Array(Buffer.from(s, 'base64')));

  function read(doc) {
    const n = 360 / doc.every_deg, water = bytes(doc.fetch), land = bytes(doc.hill);
    const lake = { ...doc, n, count: doc.points.length, tables: { water: [water, doc.fetch_unit_m], land: [land, doc.hill_unit_deg] } };
    if (water.length !== n * (doc.points.length + doc.spots.length) || land.length !== water.length) throw new Error(`${doc.id}: the tables do not match the points`);
    lake.max = { water: water.reduce((a, b) => Math.max(a, b), 0) * doc.fetch_unit_m, land: land.reduce((a, b) => Math.max(a, b), 0) * doc.hill_unit_deg };
    return lake;
  }
  // The figure at point p for a wind from `deg`, between the two nearest directions in the table.
  function value(lake, layer, p, deg) {
    const [t, unit] = lake.tables[layer], f = turn(deg) / lake.every_deg, a = Math.floor(f) % lake.n, b = (a + 1) % lake.n, w = f - Math.floor(f);
    return (t[p * lake.n + a] * (1 - w) + t[p * lake.n + b] * w) * unit;
  }
  // Radar view: 1 calmer third, 2 between, 3 rougher third, 0 not covered; the nearest of the 16 directions.
  function readCalm(lake, doc) {
    const v = bytes(doc.v);
    if (doc.id !== lake.id || v.length !== doc.dirs * (lake.count + lake.spots.length)) throw new Error(`${lake.id}: the radar table does not match the points`);
    return { v, dirs: doc.dirs, pictures: doc.pictures, credit: doc.credit };
  }
  const third = (calm, p, deg) => calm.v[p * calm.dirs + Math.round(turn(deg) / (360 / calm.dirs)) % calm.dirs];
  const THIRDS = ['The radar does not cover this point.', 'Likely in the calmer third of the lake for this wind.', 'Neither among the calmer nor the rougher water for this wind.', 'Likely in the rougher third of the lake for this wind.'];
  // Whether the radar view says anything: a forecast wind has to be inside the winds it was checked in.
  const calmHolds = (wind, free) => free || !wind || (mph(wind.kmh) >= CALM_MPH[0] && mph(wind.kmh) <= CALM_MPH[1]);
  const spotIndex = (lake, id) => { const k = lake.spots.findIndex(s => s.id === id); return k < 0 ? -1 : lake.count + k; };
  function nearest(lake, x, y) { let best = -1, d = Infinity; lake.points.forEach(([a, b], i) => { const q = (a - x) ** 2 + (b - y) ** 2; if (q < d) { d = q; best = i; } }); return d <= (lake.spacing * 1.6) ** 2 ? best : -1; }
  function said(lake, p, deg) {
    const w = value(lake, 'water', p, deg), h = value(lake, 'land', p, deg);
    return { water: w < 75 ? 'Under 100 m of open water upwind: the wind comes off the land here.' : `${metres(w)} of open water upwind.`,
      land: h < 0.5 ? 'No land within 3 km upwind stands above the water’s horizon.' : `Within 3 km upwind, the land stands up to ${h < 1 ? 'about 1' : Math.round(h)}° above the water.` };
  }
  const colour = (ramp, t) => { const f = Math.min(Math.max(t, 0), 1) * (ramp.length - 1), i = Math.min(Math.floor(f), ramp.length - 2), w = f - i; return ramp[i].map((v, k) => Math.round(v + (ramp[i + 1][k] - v) * w)); };

  // The lake's points as a small picture, one pixel a point, spread two pixels past the shore so the edge has colour.
  function field(lake, layer, deg) {
    const s = lake.spacing, xs = lake.points.map(p => p[0]), ys = lake.points.map(p => p[1]), x0 = Math.min(...xs) - 3 * s, y0 = Math.min(...ys) - 3 * s, w = Math.round((Math.max(...xs) - x0) / s) + 4, h = Math.round((Math.max(...ys) - y0) / s) + 4;
    let v = new Float32Array(w * h).fill(NaN);
    lake.points.forEach(([x, y], i) => { const t = layer === 'calm' ? (third(lake.calm, i, deg) || NaN) - 1 : value(lake, layer, i, deg); v[(h - 1 - Math.round((y - y0) / s)) * w + Math.round((x - x0) / s)] = t; });
    for (let pass = 0; pass < 3; pass++) { const u = v.slice(); for (let r = 0; r < h; r++) for (let c = 0; c < w; c++) { if (!Number.isNaN(v[r * w + c])) continue; let t = 0, k = 0; for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) { const q = r + a >= 0 && r + a < h && c + b >= 0 && c + b < w ? v[(r + a) * w + c + b] : NaN; if (!Number.isNaN(q)) { t += q; k++; } } if (k) u[r * w + c] = t / k; } v = u; }
    return { v, w, h, x0: x0 - s / 2, y1: y0 + (h - 0.5) * s, wide: w * s, high: h * s };
  }

  function draw(el, doc, opt = {}) {
    const lake = read(doc); lake.calm = opt.calm ? readCalm(lake, opt.calm) : null;
    const [bx0, by0, bx1, by1] = lake.box, BW = bx1 - bx0, BH = by1 - by0, still = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)');
    const st = { layer: 'water', from: opt.wind ? opt.wind.from : 225, wind: opt.wind || null, free: !opt.wind, p: spotIndex(lake, opt.spot) >= 0 ? spotIndex(lake, opt.spot) : lake.spots.length ? lake.count : Math.floor(lake.count / 2), play: !(still && still.matches), ...(opt.keep || {}) };
    if (!st.free && st.wind) st.from = st.wind.from;
    if (st.layer === 'calm' && !lake.calm) st.layer = 'water';
    el.classList.add('sw', 'sw-lake');
    el.innerHTML = `<div class="lw-map" style="aspect-ratio:${BW}/${BH};--ratio:${BW / BH}"><img alt="" src="${esc(opt.image || '')}"><canvas class="lw-a"></canvas><canvas class="lw-b"></canvas><span class="lw-probe" aria-hidden="true"></span>${lake.spots.map((s, i) => `<button type="button" class="lw-pin" data-spot="${i}" style="left:${s.xy[0] / BW * 100}%;top:${(1 - s.xy[1] / BH) * 100}%"><span class="sw-sr">${esc(s.name)}</span></button>`).join('')}<button type="button" class="lw-pause"></button></div>
      <div class="lw-side"><div class="lw-seg" role="group" aria-label="What to show">${Object.entries(LAYERS).filter(([k]) => k !== 'calm' || lake.calm).map(([k, l]) => `<button type="button" data-layer="${k}">${l.name}</button>`).join('')}</div>
      <div class="lw-legend"><div class="lw-bar"></div><p><span></span><span></span></p></div>
      <div class="lw-wind"><svg viewBox="-60 -60 120 120" class="lw-dial" aria-hidden="true"><circle r="46"/>${['N', 'E', 'S', 'W'].map((t, i) => `<text x="${[0, 53, 0, -53][i]}" y="${[-50, 3.5, 57, 3.5][i]}" text-anchor="middle">${t}</text>`).join('')}<g class="lw-hand"><path d="M0 -40V26M-8 16L0 28L8 16"/><circle cy="-40" r="7"/></g></svg>
      <div><p class="sw-v lw-from"></p><p class="sw-note lw-what"></p><label class="lw-range">Turn the wind<input type="range" min="0" max="355" step="5"></label><button type="button" class="lw-back">Back to the forecast</button></div></div>
      <div class="lw-said" aria-live="polite"><p class="sw-k lw-name"></p><p class="lw-calm" hidden></p><p class="lw-water"></p><p class="lw-land"></p></div>
      ${lake.spots.length ? `<div class="lw-spots" role="group" aria-label="Places on this lake">${lake.spots.map((s, i) => `<button type="button" data-spot="${i}">${esc(s.name.replace(`${lake.name}, `, '').replace(`${lake.name} at `, '').replace(`${lake.name} `, ''))}</button>`).join('')}</div>` : ''}
      <p class="sw-note">Tap the lake to ask about another point. These are shapes from a map, not a wind forecast for part of the lake. Little water upwind does not mean shelter or safety: hills can speed the wind up, and wind off the land pushes floats and boards away from the shore.</p><p class="sw-note lw-about" hidden>"Likely calmer" compares parts of this lake with each other, from radar satellite pictures taken in winds of ${CALM_MPH[0]} to ${CALM_MPH[1]} mph, early in the morning and in the evening. It is often wrong for a part of the lake. It is not a wind speed, a wave height or a sign that the water is safe, and nobody has checked it from the water.</p><p class="sw-foot">${esc(lake.credit)}${lake.calm ? ` ${esc(lake.calm.credit)}` : ''}</p></div>`;
    const q = s => el.querySelector(s), map = q('.lw-map'), A = q('.lw-a'), B = q('.lw-b'), ca = A.getContext('2d'), cb = B.getContext('2d'); let k = 1, dpr = 1, raf = 0, dots = [], dead = false, seen = true;
    const X = x => x * k, Y = y => (BH - y) * k;
    const shape = c => { c.beginPath(); lake.outline.forEach(r => { r.forEach(([x, y], i) => (i ? c.lineTo(X(x), Y(y)) : c.moveTo(X(x), Y(y)))); c.closePath(); }); };
    function size() { const w = map.clientWidth, h = map.clientHeight; if (!w) return; dpr = Math.min(2, window.devicePixelRatio || 1); [A, B].forEach(c => { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); }); k = w / BW * dpr; paint(); seed(); if (!st.play) streaks(false); }
    function paint() {
      const blank = st.layer === 'calm' && !calmHolds(st.wind, st.free), f = field(lake, st.layer, st.from), l = LAYERS[st.layer], m = st.layer === 'calm' ? 2 : lake.max[st.layer] || 1, small = document.createElement('canvas'); small.width = f.w; small.height = f.h;
      const g = small.getContext('2d'), im = g.createImageData(f.w, f.h); f.v.forEach((v, i) => { if (Number.isNaN(v)) return; const c = colour(l.ramp, v / m); im.data.set([...c, 255], i * 4); }); g.putImageData(im, 0, 0);
      ca.clearRect(0, 0, A.width, A.height); ca.save(); shape(ca); ca.clip('evenodd'); ca.fillStyle = `rgb(${l.ramp[0]})`; ca.fillRect(0, 0, A.width, A.height); ca.imageSmoothingEnabled = true; ca.imageSmoothingQuality = 'high'; if (!blank) ca.drawImage(small, X(f.x0), Y(f.y1), f.wide * k, f.high * k); ca.restore();
      shape(ca); ca.lineWidth = 1.25 * dpr; ca.strokeStyle = 'rgba(10, 48, 58, .75)'; ca.stroke();
    }
    // One wind for the whole lake: every streak moves alike, because nothing here says how the wind differs across it.
    const start = d => { const p = lake.points[Math.floor(Math.random() * lake.count)]; d.x = p[0]; d.y = p[1]; d.age = Math.random() * 40; d.life = 50 + Math.random() * 60; return d; };
    const seed = () => { dots = Array.from({ length: Math.min(150, Math.round(map.clientWidth * map.clientHeight / 2600)) }, () => start({})); };
    function streaks(move) {
      const a = (st.from + 180) * Math.PI / 180, dx = Math.sin(a), dy = Math.cos(a), px = dpr / k, kmh = st.wind && !st.free ? st.wind.kmh : 18, v = (0.25 + Math.min(kmh, 70) / 38) * px, len = (9 + Math.min(kmh, 70) / 3) * px;
      cb.clearRect(0, 0, B.width, B.height); cb.save(); shape(cb); cb.clip('evenodd'); cb.lineCap = 'round'; cb.lineWidth = 1.6 * dpr;
      for (const d of dots) { if (move) { d.x += dx * v; d.y += dy * v; if (++d.age > d.life) start(d).age = 0; } const o = move ? Math.sin(Math.PI * Math.min(d.age / d.life, 1)) : 0.8; cb.strokeStyle = 'rgba(6, 40, 52, .30)'; cb.beginPath(); cb.moveTo(X(d.x) + dpr, Y(d.y) + dpr); cb.lineTo(X(d.x - dx * len) + dpr, Y(d.y - dy * len) + dpr); cb.globalAlpha = o; cb.stroke(); cb.strokeStyle = 'rgba(255, 255, 255, .92)'; cb.beginPath(); cb.moveTo(X(d.x), Y(d.y)); cb.lineTo(X(d.x - dx * len), Y(d.y - dy * len)); cb.stroke(); }
      cb.restore();
    }
    const loop = () => { raf = 0; if (dead || !st.play || !seen) return; streaks(true); raf = requestAnimationFrame(loop); };
    const run = () => { if (st.play && seen && !raf) raf = requestAnimationFrame(loop); };
    function words() {
      const l = LAYERS[st.layer], s = st.p >= lake.count ? lake.spots[st.p - lake.count] : null, [x, y] = s ? s.xy : lake.points[st.p], t = said(lake, st.p, st.from);
      el.querySelectorAll('[data-layer]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.layer === st.layer)));
      el.querySelectorAll('[data-spot]').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.spot === st.p - lake.count)));
      q('.lw-bar').style.background = `linear-gradient(90deg, ${l.ramp.map(c => `rgb(${c})`).join(', ')})`; const e = el.querySelectorAll('.lw-legend span'), calm = st.layer === 'calm', holds = calm && calmHolds(st.wind, st.free); e[0].textContent = calm ? 'Likely calmer' : 'None'; e[1].textContent = calm ? 'Likely rougher' : `Up to ${l.end(lake)}`;
      const c = q('.lw-calm'); c.hidden = !calm; q('.lw-about').hidden = !calm;
      c.textContent = !calm ? '' : holds ? THIRDS[third(lake.calm, st.p, st.from)] : `The forecast wind is ${mph(st.wind.kmh)} mph. The radar check covers ${CALM_MPH[0]} to ${CALM_MPH[1]} mph, so no water is coloured.`;
      q('.lw-hand').setAttribute('transform', `rotate(${st.from})`); q('.lw-from').textContent = `From the ${fromSaid(st.from)}`;
      q('.lw-what').textContent = !st.wind ? 'No wind forecast to show for this hour. Turn the wind to try a direction.' : st.free ? 'A direction you chose, not a forecast.' : `Forecast for ${st.wind.said}: ${mph(st.wind.kmh)} mph${st.wind.gust == null ? '' : `, gusts to ${mph(st.wind.gust)}`}. One figure for the whole lake.`;
      const r = q('.lw-range input'); r.value = Math.round(st.from / 5) * 5 % 360; r.setAttribute('aria-valuetext', `Wind from the ${fromSaid(st.from)}, ${Math.round(st.from)} degrees`);
      q('.lw-back').hidden = !st.free || !st.wind; q('.lw-name').textContent = s ? s.name : 'The point you chose'; q('.lw-water').textContent = t.water; q('.lw-land').textContent = t.land;
      const pr = q('.lw-probe'); pr.style.left = `${x / BW * 100}%`; pr.style.top = `${(1 - y / BH) * 100}%`;
      const b = q('.lw-pause'); b.textContent = st.play ? 'Pause' : 'Play'; b.setAttribute('aria-label', st.play ? 'Pause the moving wind' : 'Play the moving wind');
    }
    const all = () => { paint(); words(); if (!st.play) streaks(false); };
    const free = d => { st.from = turn(d); st.free = true; all(); if (opt.onFree) opt.onFree(); };
    el.querySelectorAll('[data-layer]').forEach(b => b.addEventListener('click', () => { st.layer = b.dataset.layer; all(); }));
    el.querySelectorAll('[data-spot]').forEach(b => b.addEventListener('click', e => { e.stopPropagation(); st.p = lake.count + +b.dataset.spot; words(); }));
    q('.lw-range input').addEventListener('input', e => free(+e.target.value)); q('.lw-back').addEventListener('click', () => { st.free = false; st.from = st.wind.from; all(); q('.lw-range input').focus(); });
    q('.lw-pause').addEventListener('click', e => { e.stopPropagation(); st.play = !st.play; words(); if (st.play) run(); else streaks(false); });
    map.addEventListener('click', e => { const r = map.getBoundingClientRect(), p = nearest(lake, (e.clientX - r.left) / r.width * BW, (1 - (e.clientY - r.top) / r.height) * BH); if (p >= 0) { st.p = p; words(); } });
    // Pointing at the water says what the wind crosses to reach it, and pointing at a pin names its place; a click picks the point.
    if (window.Marks && window.Marks.over) window.Marks.over(map, e => {
      const r = map.getBoundingClientRect(), pin = e.target.closest('.lw-pin'), p = pin ? lake.count + +pin.dataset.spot : nearest(lake, (e.clientX - r.left) / r.width * BW, (1 - (e.clientY - r.top) / r.height) * BH);
      return p < 0 || e.target.closest('.lw-pause') ? null : { words: [pin ? lake.spots[+pin.dataset.spot].name : '', said(lake, p, st.from).water].filter(Boolean).join('\n'), x: e.clientX, y: e.clientY - 4 };
    }, { tap: false });
    const dial = q('.lw-dial'), aim = e => { const r = dial.getBoundingClientRect(); free(Math.round(Math.atan2(e.clientX - r.left - r.width / 2, r.top + r.height / 2 - e.clientY) * 180 / Math.PI / 5) * 5); };
    dial.addEventListener('pointerdown', e => { dial.setPointerCapture(e.pointerId); aim(e); }); dial.addEventListener('pointermove', e => { if (e.buttons) aim(e); });
    const ro = typeof ResizeObserver === 'function' ? new ResizeObserver(size) : null; if (ro) ro.observe(map);
    const io = typeof IntersectionObserver === 'function' ? new IntersectionObserver(([x]) => { seen = x.isIntersecting; run(); }) : null; if (io) io.observe(map);
    size(); words(); run();
    return { setSpot(id) { const p = spotIndex(lake, id); if (p >= 0) { st.p = p; words(); } }, setWind(w) { const had = st.wind; st.wind = w; if (!w) { st.free = true; words(); } else if (!st.free || !had) { st.free = false; st.from = w.from; all(); } else words(); }, state: () => ({ layer: st.layer, from: st.from, free: st.free, p: st.p, play: st.play }), destroy() { dead = true; if (raf) cancelAnimationFrame(raf); if (ro) ro.disconnect(); if (io) io.disconnect(); el.innerHTML = ''; } };
  }

  // The page's part. The map is asked for when its line is opened, and stays open while the same place is on screen.
  const slot = s => { const k = s && !s.unlisted && lakeOf(s.id); return k ? `<details class="lw-open" data-lake="${k}"><summary><b>What the wind crosses on ${LAKES[k][0]}</b><span>A map of the water and the land upwind${CALM.includes(k) ? ', and where it is likely calmer' : ''}, for the hour picked</span></summary><div class="lw-slot"></div></details>` : ''; };
  let cur = null;   // { id, open, wind, map, keep }
  const docs = new Map(), load = k => { if (!docs.has(k)) docs.set(k, fetch(`preview/lakes/${k}.json`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).catch(e => { docs.delete(k); throw e; })); return docs.get(k); };
  // The radar table is extra: without it the map opens with its two shapes.
  const calms = new Map(), loadCalm = k => { if (!CALM.includes(k)) return Promise.resolve(null); if (!calms.has(k)) calms.set(k, fetch(`preview/lakes/calm/${k}.json`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).catch(() => { calms.delete(k); return null; })); return calms.get(k); };
  function mount(root, s) {
    if (cur && cur.map) { cur.keep = cur.map.state(); cur.map.destroy(); cur.map = null; }
    const box = root.querySelector('.lw-open'); if (!box) { cur = null; return; }
    if (!cur || cur.id !== s.id) cur = { id: s.id, open: false, wind: null, map: null, keep: null };
    const me = cur, k = box.dataset.lake, el = box.querySelector('.lw-slot');
    const show = () => { if (me.map || me !== cur) return; el.innerHTML = '<p class="meta">Reading the map.</p>';
      Promise.all([load(k), loadCalm(k)]).then(([doc, calm]) => { if (me !== cur || me.map || !me.open || !root.contains(el)) return; el.innerHTML = ''; me.map = draw(el, doc, { calm, image: `preview/lakes/${k}.webp`, spot: s.id, wind: me.wind, keep: me.keep }); })
        .catch(() => { if (root.contains(el)) el.innerHTML = '<p class="meta">The map could not be read. Close this and open it to try again.</p>'; }); };
    box.addEventListener('toggle', () => { me.open = box.open; if (box.open) show(); });
    if (me.open) box.open = true;   // its toggle event draws the map
  }
  function setWind(id, w) { if (!cur || cur.id !== id) return; cur.wind = w; if (cur.map) cur.map.setWind(w); }
  return { slot, mount, setWind, lakeOf, LAKES, CALM, readCalm, third, calmHolds, draw, read, value, said, nearest, spotIndex, field, colour, fromSaid, metres };
})();
if (typeof window !== 'undefined') window.LakeWind = LakeWind;
if (typeof module === 'object' && module.exports) module.exports = LakeWind;
