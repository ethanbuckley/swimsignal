(function () {
  'use strict';
  const D = window.WT, S = window.WT_SHAPES.catchments, M = D.map, H = M.hours;
  const $ = (id) => document.getElementById(id), num = (x) => x.toLocaleString('en-GB');
  // Every name that comes from a feed goes through esc before it reaches innerHTML (tests/browser_water_today.mjs, "hostile").
  const esc = (s) => String(s).replace(/[&<>"'`]/g, (c) => `&#${c.charCodeAt(0)};`);
  const uk = (d, o) => new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', ...o }).format(d);
  const T0 = Date.parse(M.t0), at = (h) => new Date(T0 + h * 36e5);
  const dayTime = (d) => uk(d, { weekday: 'short', day: 'numeric', month: 'short' }) + ', ' + uk(d, { hour: '2-digit', minute: '2-digit' });
  const pct = (a, b) => { if (!b) return '-'; const p = 100 * a / b; return p > 0 && p < 1 ? 'under 1%' : Math.round(p) + '%'; };
  const small = matchMedia('(max-width: 640px)').matches, first = small ? 6 : 20;
  const still = matchMedia('(prefers-reduced-motion: reduce)');
  const st = { district: '', cat: -1, layer: 'ov', hour: H, brief: 'daily', by: 'day', shown: first };
  const inArea = (c) => st.cat >= 0 ? c === st.cat : !st.district || (c >= 0 && S[c].district === st.district);
  const areaName = () => st.cat >= 0 ? S[st.cat].name : st.district || 'England';
  const areaFigs = () => st.cat >= 0 ? D.catchments[st.cat] : st.district ? D.districts.find((x) => x.name === st.district) : D.nation;

  // ---- the replay: which overflows were discharging at hour k -------------------------------------------------------
  const onAt = (e, k) => e[1] <= k && (e[2] > k || (k === H && e[3] === 1));
  function countAt(k) { const s = new Set(); for (const e of M.ev) if (onAt(e, k) && inArea(M.ov[e[0]][2])) s.add(e[0]); return s.size; }
  function series() { return Array.from({ length: H + 1 }, (_, k) => countAt(k)); }
  let hours = series();

  // ---- the map ------------------------------------------------------------------------------------------------------
  const cv = $('map'), cx = cv.getContext('2d'), K = Math.cos(53 * Math.PI / 180);
  const px = (lon) => lon * K, py = (lat) => -lat;
  const pathOf = (rings) => { const p = new Path2D(); rings.forEach((r) => { r.forEach(([x, y], i) => p[i ? 'lineTo' : 'moveTo'](px(x), py(y))); p.closePath(); }); return p; };
  const shapes = S.map((c) => pathOf(c.rings));
  const land = Object.entries(window.WT_OUTLINE.countries).map(([n, r]) => [n, pathOf(r)]);
  const boxOf = (list) => { const b = [1e9, 1e9, -1e9, -1e9]; list.forEach((c) => c.rings.forEach((r) => r.forEach(([x, y]) => { b[0] = Math.min(b[0], px(x)); b[1] = Math.min(b[1], py(y)); b[2] = Math.max(b[2], px(x)); b[3] = Math.max(b[3], py(y)); }))); return b; };
  const home = boxOf(S);
  let view = home.slice(), W = 0, HH = 0, sc = 1, ox = 0, oy = 0, anim = 0;
  const target = () => st.cat >= 0 ? boxOf([S[st.cat]]) : st.district ? boxOf(S.filter((c) => c.district === st.district)) : home;
  function fit() { const w = view[2] - view[0], h = view[3] - view[1], pad = 18; sc = Math.min((W - 2 * pad) / w, (HH - 2 * pad) / h); ox = W / 2 - sc * (view[0] + w / 2); oy = HH / 2 - sc * (view[1] + h / 2); }
  const X = (lon) => px(lon) * sc + ox, Y = (lat) => py(lat) * sc + oy;
  function size() { const r = cv.getBoundingClientRect(), d = Math.min(devicePixelRatio || 1, 2); W = r.width; HH = r.height; cv.width = W * d; cv.height = HH * d; draw(); }
  function dot(x, y, r, fill, ring) { cx.beginPath(); cx.arc(x, y, r, 0, 7); if (ring) { cx.lineWidth = 1.5; cx.strokeStyle = '#0a3c43'; cx.stroke(); } cx.fillStyle = fill; cx.fill(); }
  function tri(x, y, r, up, fill) { const s = up ? 1 : -1; cx.beginPath(); cx.moveTo(x, y - s * r); cx.lineTo(x + r * .95, y + s * r * .75); cx.lineTo(x - r * .95, y + s * r * .75); cx.closePath(); cx.lineWidth = 1.5; cx.strokeStyle = '#0a3c43'; cx.stroke(); cx.fillStyle = fill; cx.fill(); }
  const HOT = '#ff7a55', HIGH = '#ffd166', PALE = '#a9d6d9', RAIN = '#7db8ff';
  let marks = [];
  function draw() {
    if (!W) return;
    const d = cv.width / W; fit(); cx.setTransform(d, 0, 0, d, 0, 0); cx.clearRect(0, 0, W, HH);
    const into = () => cx.setTransform(d * sc, 0, 0, d * sc, d * ox, d * oy), out = () => cx.setTransform(d, 0, 0, d, 0, 0);
    into(); land.forEach(([n, p]) => { if (n !== 'England') { cx.fillStyle = '#0d444b'; cx.fill(p); } });
    S.forEach((c, i) => { const on = inArea(i); cx.fillStyle = on ? '#17555e' : '#10464d'; cx.fill(shapes[i]); });
    cx.lineWidth = (st.district ? .9 : .5) / sc; cx.strokeStyle = '#0a3c43'; shapes.forEach((p) => cx.stroke(p));
    if (hover >= 0) { cx.fillStyle = '#ffffff1c'; S.forEach((c, i) => { if (st.district ? i === hover : c.district === S[hover].district) cx.fill(shapes[i]); }); }
    out(); marks = [];
    const zoom = st.cat >= 0 ? 2 : st.district ? 1 : 0, big = [0, 1.2, 2.4][zoom];
    const put = (x, y, t) => { if (x > -9 && y > -9 && x < W + 9 && y < HH + 9) marks.push([x, y, t]); };
    if (st.layer === 'ov') {
      const run = new Set(); M.ev.forEach((e) => { if (onAt(e, st.hour)) run.add(e[0]); });
      M.ov.forEach((o, i) => { if (run.has(i) || !inArea(o[2])) return; const x = X(o[0]), y = Y(o[1]);
        if (o[3] === -1 && st.hour === H && zoom) { cx.beginPath(); cx.arc(x, y, 2.4 + big / 2, 0, 7); cx.lineWidth = 1; cx.strokeStyle = '#a9c6c8'; cx.stroke(); } else { cx.fillStyle = '#7fb0b34d'; const s = 1.3 + big; cx.fillRect(x - s / 2, y - s / 2, s, s); }
        if (zoom) put(x, y, ['ov', i, false]); });
      run.forEach((i) => { const o = M.ov[i], x = X(o[0]), y = Y(o[1]), a = inArea(o[2]); cx.globalAlpha = a ? 1 : .35; dot(x, y, 3.6 + big, HOT, true); cx.globalAlpha = 1; if (a) put(x, y, ['ov', i, true]); });
    } else if (st.layer === 'lev') {
      const order = M.lev.map((g, i) => i).filter((i) => !['none', 'odd'].includes(M.lev[i][5]) && inArea(M.lev[i][2])).sort((a, b) => rank(M.lev[a]) - rank(M.lev[b]));
      order.forEach((i) => { const g = M.lev[i], x = X(g[0]), y = Y(g[1]), f = g[5] === 'above' ? HIGH : PALE;
        if (g[6] === 'rising' || g[6] === 'falling') tri(x, y, 5 + big, g[6] === 'rising', f); else dot(x, y, (g[5] === 'above' ? 4 : 1.8) + big, g[5] === 'above' ? HIGH : '#a9d6d999', g[5] === 'above'); put(x, y, ['lev', i]); });
    } else M.rain.forEach((r, i) => { if (!inArea(r[2])) return; const x = X(r[0]), y = Y(r[1]), k = 1.4 + Math.sqrt(r[3]) * (2.1 + big * .6); if (r[3] > 0) dot(x, y, k, '#7db8ff80'); else { cx.beginPath(); cx.arc(x, y, 2, 0, 7); cx.lineWidth = 1; cx.strokeStyle = '#7db8ff'; cx.stroke(); } put(x, y, ['rain', i]); });
    if (zoom) M.places.forEach((p, i) => { if (!inArea(p[5])) return; const x = X(p[3]), y = Y(p[4]); cx.beginPath(); cx.arc(x, y, 6, 0, 7); cx.lineWidth = 2.5; cx.strokeStyle = '#fff'; cx.stroke(); put(x, y, ['place', i]); });
  }
  const rank = (g) => (g[5] === 'above' ? 2 : 0) + (g[6] === 'rising' || g[6] === 'falling' ? 1 : 0);
  function flyTo() { const to = target(), from = view.slice(), t = performance.now(); cancelAnimationFrame(anim); if (still.matches) { view = to; draw(); return; }
    const step = (n) => { const k = Math.min(1, (n - t) / 420), e = 1 - Math.pow(1 - k, 3); view = to.map((v, i) => from[i] + (v - from[i]) * e); draw(); if (k < 1) anim = requestAnimationFrame(step); }; anim = requestAnimationFrame(step); }
  let hover = -1;
  function shapeAt(x, y) { const u = (x - ox) / sc, v = (y - oy) / sc; cx.save(); cx.setTransform(1, 0, 0, 1, 0, 0); let r = -1; for (let i = 0; i < shapes.length; i++) if (cx.isPointInPath(shapes[i], u, v)) { r = i; break; } cx.restore(); return r; }
  function markAt(x, y) { let b = null, m = 121; for (const k of marks) { const q = (k[0] - x) ** 2 + (k[1] - y) ** 2 - (k[2][0] === 'place' ? 30 : 0); if (q < m) { m = q; b = k; } } return b; }
  function words(t) {
    if (t[0] === 'place') return `<b>${esc(M.places[t[1]][1])}</b>A swimming place on SwimSignal`;
    if (t[0] === 'rain') return `<b>${(+M.rain[t[1]][3]).toFixed(1)} mm</b>Rain gauge, ${uk(new Date(D.asof.rain_day), { day: 'numeric', month: 'short' })}`;
    if (t[0] === 'lev') { const g = M.lev[t[1]]; return `<b>${esc(g[4])}, ${esc(g[3])}</b>${(+g[7]).toFixed(2)} m. Typical range ${g[9].toFixed(2)} to ${g[10].toFixed(2)} m.${g[8] === null ? '' : ' ' + change(g[8]) + ' in 24 hours.'}`; }
    const o = M.ov[t[1]], w = water(t[1]); let s;
    if (t[2]) { const e = M.ev.filter((q) => q[0] === t[1] && onAt(q, st.hour)).pop(); s = 'Reported as discharging' + (e[1] > 0 ? ' since ' + dayTime(at(e[1])) : ' for over 7 days'); } else s = st.hour < H ? 'No discharge reported at this hour' : o[3] === -1 ? 'No current reading' : 'Not discharging, on a current reading';
    return `<b>${esc(w)}</b>${s}`;
  }
  const water = (i) => M.waters[M.water[i]] || 'Receiving water not given';
  const change = (c) => c > 0 ? `Up ${c.toFixed(2)} m` : c < 0 ? `Down ${(-c).toFixed(2)} m` : 'No change';
  function point(ev) { const r = cv.getBoundingClientRect(); return [ev.clientX - r.left, ev.clientY - r.top]; }
  function tipAt(x, y, html) { const t = $('tip'); if (!html) { t.hidden = true; return; } t.innerHTML = html; t.hidden = false; t.style.left = Math.max(0, Math.min(x + 14, W - t.offsetWidth)) + 'px'; t.style.top = Math.max(0, y - t.offsetHeight - 12) + 'px'; }
  cv.addEventListener('pointermove', (e) => { if (e.pointerType === 'touch') return; const [x, y] = point(e), m = markAt(x, y), h = shapeAt(x, y); if (h !== hover) { hover = h; draw(); } tipAt(x, y, m ? words(m[2]) : h >= 0 ? `<b>${esc(st.district ? S[h].name : S[h].district)}</b>Select to open` : ''); });
  cv.addEventListener('pointerleave', () => { hover = -1; tipAt(0, 0, ''); draw(); });
  cv.addEventListener('click', (e) => { const [x, y] = point(e), m = markAt(x, y), h = shapeAt(x, y);
    if (m && m[2][0] === 'place' && e.pointerType !== 'touch') { location.href = placeUrl(M.places[m[2][1]]); return; }
    if (m && st.district && e.pointerType === 'touch') { tipAt(x, y, words(m[2])); return; }
    if (h < 0) { if (st.district) go(st.cat >= 0 ? st.district : '', -1); return; }
    if (!st.district || S[h].district !== st.district) go(S[h].district, -1); else go(st.district, st.cat === h ? -1 : h); });
  const placeUrl = (p) => 'https://swimsignal.co.uk/spot/' + encodeURIComponent(p[0]) + '/';

  // ---- the panel beside the map -------------------------------------------------------------------------------------
  const how = (k) => `<button type="button" class="how" data-how="${k}">How this is counted<span class="vh">: ${esc(D.metrics[k].label)}</span></button>`;
  const fig = (k, l, v, o) => `<div class="fig"><p class="l">${l}</p><p class="v">${v}</p><p class="o">${o}</p>${how(k)}</div>`;
  function panel() {
    const x = areaFigs(); $('where').textContent = areaName() + (st.cat >= 0 ? ' catchment' : st.district ? ' district' : '');
    $('figs').innerHTML = (x.overflows ? fig('now', 'Discharging at ' + uk(new Date(D.asof.overflows), { hour: '2-digit', minute: '2-digit' }), num(x.now), `of ${num(x.live)} overflows with a current reading`) + fig('new24', 'Began in 24 hours', num(x.new24), `of ${num(x.read24)} overflows read in that time`) : '<div class="fig"><p class="l">Storm overflows</p><p class="o">None in these feeds is in this area.</p></div>')
      + (x.read ? fig('above', 'Rivers above typical range', num(x.above), `of ${num(x.read)} gauges. ${num(x.rising)} rising, ${num(x.falling)} falling`) : '<div class="fig"><p class="l">River gauges</p><p class="o">None with a recent reading.</p></div>')
      + (x.rain_gauges ? fig('rain', 'Rain on ' + uk(new Date(D.asof.rain_day), { day: 'numeric', month: 'long' }), x.rain_mid.toFixed(1) + ' mm', `at the middle of ${num(x.rain_gauges)} gauge${x.rain_gauges === 1 ? '' : 's'}. Wettest ${x.rain_max.toFixed(1)}&nbsp;mm`) : '<div class="fig"><p class="l">Rain gauges</p><p class="o">None with a full day of readings.</p></div>');
    const miss = x.overflows - x.live;
    $('sidewords').innerHTML = `<p>Overflows read at ${uk(new Date(D.asof.overflows), { hour: '2-digit', minute: '2-digit' })}, rivers at ${uk(new Date(D.asof.levels), { hour: '2-digit', minute: '2-digit' })}, ${uk(new Date(D.asof.overflows), { day: 'numeric', month: 'long', year: 'numeric' })}.${miss ? ` ${num(miss)} of ${num(x.overflows)} overflows here had no current reading, so what they were doing is not known.` : ''}</p>`;
    const p = M.places.filter((q) => inArea(q[5]));
    $('sideplaces').innerHTML = !st.district ? `<h3>Choose a district</h3><p>In name order. Discharging, of those with a current reading.</p><ul class="dl">${D.districts.filter((r) => r.overflows).map((r) => `<li><button type="button" data-pick="${esc(r.name)}">${esc(r.name)}</button> <span>${num(r.now)} of ${num(r.live)}</span></li>`).join('')}</ul>` : p.length ? `<h3>Swimming places here</h3><p>A discharge in the same area may be downstream of a place, or on another river. Each place's page shows what is upstream of it.</p><ul>${p.map((q) => `<li><a href="${placeUrl(q)}">${esc(q[1])}</a></li>`).join('')}</ul>` : '<p>SwimSignal has no forecast place in this area.</p>';
    document.querySelectorAll('.scope').forEach((e) => { e.textContent = areaName(); });
  }
  const sw = (s) => `<svg viewBox="0 0 16 16" aria-hidden="true">${s}</svg>`;
  function key() {
    const pl = st.district ? `<span>${sw('<circle cx="8" cy="8" r="5.5" fill="none" stroke="#fff" stroke-width="2.5"/>')}Swimming place</span>` : '';
    $('key').innerHTML = { ov: `<span>${sw(`<circle cx="8" cy="8" r="5" fill="${HOT}"/>`)}Reported as discharging</span><span>${sw('<rect x="6" y="6" width="4" height="4" fill="#7fb0b3"/>')}No discharge reported</span>${st.district ? `<span>${sw('<circle cx="8" cy="8" r="4" fill="none" stroke="#a9c6c8"/>')}No current reading</span>` : ''}`,
      lev: `<span>${sw(`<circle cx="8" cy="8" r="5" fill="${HIGH}"/>`)}Above its typical range</span><span>${sw(`<circle cx="8" cy="8" r="4" fill="${PALE}"/>`)}Within or below it</span><span>${sw(`<path d="M8 2l6 11H2z" fill="${PALE}"/>`)}Rising</span><span>${sw(`<path d="M8 14l6-11H2z" fill="${PALE}"/>`)}Falling</span>`,
      rain: `<span>${sw(`<circle cx="8" cy="8" r="7" fill="${RAIN}80"/>`)}Rain in the day, larger for more</span><span>${sw(`<circle cx="8" cy="8" r="3" fill="none" stroke="${RAIN}"/>`)}None recorded</span>` }[st.layer] + pl;
    $('replay').hidden = st.layer !== 'ov';
  }

  // ---- the replay's chart, which is also its slider -----------------------------------------------------------------
  function replay() {
    const max = Math.max(1, ...hours), w = 1000, h = 84, x = (k) => k / H * w, y = (v) => h - 4 - v / max * (h - 12);
    const line = hours.map((v, k) => (k ? 'L' : 'M') + x(k).toFixed(1) + ' ' + y(v).toFixed(1)).join('');
    const s = $('rsvg'); s.setAttribute('viewBox', `0 0 ${w} ${h}`);
    s.innerHTML = `<path d="${line}L${w} ${h}L0 ${h}Z" fill="#ff7a5526"/><path d="${line}" fill="none" stroke="${HOT}" stroke-width="2" vector-effect="non-scaling-stroke" stroke-linejoin="round"/><line id="rline" y1="0" y2="${h}" stroke="#fff" stroke-width="2" vector-effect="non-scaling-stroke"/>`;
    const out = []; for (let k = 0; k <= H; k++) if (uk(at(k), { hour: '2-digit', hourCycle: 'h23' }) === '00') out.push(`<span style="left:${(k / H * 100).toFixed(2)}%">${uk(at(k), { weekday: 'short' })}<i> ${uk(at(k), { day: 'numeric' })}</i></span>`);
    $('rdays').innerHTML = out.join(''); tick();
  }
  function tick() {
    const k = st.hour, n = hours[k], l = $('rline'); if (l) { l.setAttribute('x1', k / H * 1000); l.setAttribute('x2', k / H * 1000); }
    $('rtime').textContent = dayTime(at(k)); $('rcount').textContent = `${num(n)} overflow${n === 1 ? '' : 's'} discharging in ${areaName()}`;
    $('rslide').value = k; $('rslide').setAttribute('aria-valuetext', `${dayTime(at(k))}: ${n} overflows discharging`); $('rnow').hidden = k === H || !!timer;
  }
  let timer = 0;
  const ICON = { play: 'M8 5v14l11-7z', stop: 'M7 5h4v14H7zM13 5h4v14h-4z' };
  function stop() { clearInterval(timer); timer = 0; $('play').querySelector('path').setAttribute('d', ICON.play); $('play').setAttribute('aria-label', 'Play the last 7 days'); tick(); }
  function setHour(k) { st.hour = k; tipAt(0, 0, ''); tick(); draw(); }
  $('play').onclick = () => { if (timer) return stop(); if (st.hour === H) st.hour = 0; timer = setInterval(() => { if (st.hour >= H) return stop(); setHour(st.hour + 1); }, 90); $('play').querySelector('path').setAttribute('d', ICON.stop); $('play').setAttribute('aria-label', 'Pause'); setHour(st.hour); };
  $('rslide').oninput = (e) => { if (timer) stop(); setHour(+e.target.value); };
  $('rnow').onclick = () => { setHour(H); $('rslide').focus(); };

  // ---- tables -------------------------------------------------------------------------------------------------------
  const table = (head, rows, cap) => `<table><caption class="vh">${cap}</caption><thead><tr>${head.map((h) => `<th scope="col"${h[1] ? ' class="n"' : ''}>${h[0]}</th>`).join('')}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c, i) => i ? `<td data-l="${head[i][0]}"${head[i][1] ? ' class="n"' : ''}><div>${c}</div></td>` : `<th scope="row">${c}</th>`).join('')}</tr>`).join('')}</tbody></table>`;
  function regions() {
    const top = Math.max(...D.districts.filter((r) => r.comparable).map((r) => Math.max(r.wk, r.prev) / r.steady));
    $('r-table').innerHTML = table([['District'], ['Discharging when last read'], ['A discharge began, last 7 days and the 7 before'], ['Rain at the middle gauge', 1], ['River gauges above typical range', 1], ['Rising and falling', 1]], D.districts.map((r) => [
      `<button type="button" class="row" data-go="${esc(r.name)}">${esc(r.name)}</button>`,
      !r.overflows ? 'No overflows in these feeds' : `${num(r.now)}${r.comparable ? `, ${pct(r.now, r.live)}` : ''}<small>of ${num(r.live)} reporting, ${num(r.overflows)} in all</small>`,
      !r.overflows ? '-' : !r.comparable ? 'Too few reporting to compare' : `${pct(r.wk, r.steady)}, before ${pct(r.prev, r.steady)}<span class="bar" style="width:${(100 * r.wk / r.steady / top).toFixed(1)}%"></span><span class="bar b" style="width:${(100 * r.prev / r.steady / top).toFixed(1)}%"></span><small>${num(r.wk)} and ${num(r.prev)} of the same ${num(r.steady)}</small>`,
      r.rain_gauges ? `${r.rain_mid.toFixed(1)} mm<small>${num(r.rain_gauges)} gauges, wettest ${r.rain_max.toFixed(1)}</small>` : 'No full gauge',
      r.read ? `${num(r.above)}<small>of ${num(r.read)} read</small>` : 'None read', r.moved_of ? `${num(r.rising)} up, ${num(r.falling)} down<small>of ${num(r.moved_of)} compared</small>` : '-']), 'Figures for each river basin district');
  }
  function rivers() {
    const g = M.lev.filter((q) => inArea(q[2]) && q[8] !== null && !['none', 'odd'].includes(q[5]));
    const rel = (q) => q[8] / (q[10] - q[9]);
    const t = (l, w) => l.length ? table([['River and gauge'], ['24 hour change', 1], ['Now', 1], ['Typical range', 1]], l.map((q) => [`${esc(q[4])}<small>${esc(q[3])}</small>`, change(q[8]), `${q[7].toFixed(2)} m<small>${{ above: 'above range', below: 'below range', within: 'within range' }[q[5]]}</small>`, `${q[9].toFixed(2)} to ${q[10].toFixed(2)} m`]), w) : `<p class="note">No gauge here moved by a tenth of its range.</p>`;
    $('v-up').innerHTML = t(g.filter((q) => q[6] === 'rising').sort((a, b) => rel(b) - rel(a)).slice(0, small ? 4 : 8), 'Gauges rising most, against their own range');
    $('v-down').innerHTML = t(g.filter((q) => q[6] === 'falling').sort((a, b) => rel(a) - rel(b)).slice(0, small ? 4 : 8), 'Gauges falling most, against their own range');
  }
  const isNow = (e) => e[3] === 1;
  function endWords(e) { return isNow(e) ? 'Still discharging at the last reading' : D.map.noend.includes(M.ev.indexOf(e)) ? 'End not reported' : dayTime(at(e[2])); }
  function events() {
    const l = M.ev.filter((e) => e[1] > 0 && inArea(M.ov[e[0]][2])).sort((a, b) => b[1] - a[1]);
    $('e-table').innerHTML = l.length ? table([['Receiving water'], ['Catchment'], ['Began'], ['Ended']], l.slice(0, st.shown).map((e) => { const c = M.ov[e[0]][2]; return [esc(water(e[0])), c >= 0 ? esc(S[c].name) : 'Off the coast', dayTime(at(e[1])), endWords(e)]; }), 'Latest reported discharges') : '<p class="note">No discharge began here in the last 7 days, as far as the feeds show.</p>';
    $('e-more').hidden = l.length <= st.shown; return l;
  }
  function fixed() {
    const x = D.nation, h = D.health;
    $('h1').textContent = `${num(x.now)} of ${num(x.live)} storm overflows were reported as discharging at ${uk(new Date(D.asof.overflows), { hour: '2-digit', minute: '2-digit' })} on ${uk(new Date(D.asof.overflows), { day: 'numeric', month: 'long' })}`;
    $('y-table').innerHTML = table([['Year'], ['Overflows that reported', 1], ['Counted spills', 1], ['Spills for each', 1], ['Same overflows every year', 1]], D.yearly.map((y) => [y.year, `${num(y.reported)}<small>of ${num(y.listed)} listed</small>`, num(y.spills), y.per_overflow.toFixed(1), `${y.same_per_overflow.toFixed(1)}<small>${num(y.same_n)} overflows</small>`]), 'Annual returns by year');
    if (h.replay.polls) $('rgap').textContent = `Against what the feeds showed at ${num(h.replay.polls)} readings that week, the count is typically ${h.replay.middle_pct}% out and at most ${h.replay.largest_pct}%.`;
    $('n-table').innerHTML = table([['Nation'], ['Publisher'], ['Why there is no count'], ['Check']], D.advice.map((a) => [esc(a.nation), esc(a.publisher), esc(a.why), `<a href="${esc(a.link)}">${esc(a.publisher)}</a>`]), 'Official bathing notices by nation');
    const f = D.floods;
    $('n-flood').innerHTML = `<b>Flood alerts are a separate list, and it could be read.</b> At ${uk(new Date(D.asof.levels), { hour: '2-digit', minute: '2-digit' })} England had ${f.alerts || 'no'} flood alert${f.alerts === 1 ? '' : 's'}, ${f.warnings || 'no'} flood warning${f.warnings === 1 ? '' : 's'} and ${f.severe || 'no'} severe flood warning${f.severe === 1 ? '' : 's'} in force.`;
    $('s-table').innerHTML = table([['Nation'], ['Waters with a dated sample', 1], ['Newest sample'], ['Sampled in the last 30 days', 1]], D.samples.map((s) => s.dated ? [s.nation, `${num(s.dated)}<small>of ${num(s.waters)} listed</small>`, uk(new Date(s.newest), { day: 'numeric', month: 'long', year: 'numeric' }), num(s.within_30d)] : [s.nation, `Not shown<small>${num(s.waters)} listed</small>`, esc(s.why), '-']), 'Newest lab samples by nation');
    $('d-table').innerHTML = table([['Feed'], ['Current readings', 1], ['Monitor offline', 1], ['Record not updating', 1], ['Feed last updated'], ['Reads that failed, 7 days', 1]], h.feeds.map((q) => [esc(q.company), `${num(q.live)}<small>of ${num(q.overflows)}, ${pct(q.live, q.overflows)}</small>`, num(q.offline), num(q.stale), q.updated ? dayTime(new Date(q.updated)) : 'Not given', `${num(q.missed)}<small>of ${num(q.polls)}</small>`]), 'State of each company feed');
    $('d-facts').innerHTML = [`<b>Repeats removed.</b> The history holds ${num(h.raw_starts)} start times since September. ${num(h.raw_starts - h.spells)} of them are the same discharge written with a slightly different time, so they are counted once.`,
      `<b>Gaps between readings.</b> The feeds were read ${num(h.polls14)} times in 14 days. The longest gap was ${h.gap14_h} hours. A short discharge inside a gap can be missed.`,
      `<b>Ends that were never reported.</b> ${num(h.no_end_wk)} of the ${num(h.spells_wk)} discharges in the last 7 days have no end time, mostly because the next one replaced it in the feed.`,
      `<b>Long discharges.</b> ${num(D.events.long_running)} of the ${num(x.now)} overflows discharging now have been reported that way for over a week. Some may be a stuck monitor.`,
      `<b>Out-of-date reports left out.</b> ${num(D.events.stale_running)} more overflows last said they were discharging, but their record has stopped updating.`,
      `<b>Size of the network.</b> The feeds listed ${num(h.network_now)} overflows at the last reading and ${num(h.network_first)} on 5 October.`,
      `<b>River and rain gauges.</b> ${num(h.levels_no_read)} river gauges had no reading in the last 6 hours. ${num(h.levels_odd)} read so far below their range that the reading is not used. ${num(h.rain.incomplete)} rain gauges had an incomplete day.`].map((s) => `<li>${s}</li>`).join('');
    $('defs').innerHTML = Object.values(D.metrics).map((m) => `<details><summary>${esc(m.label)}</summary><p>${defn(m)}</p></details>`).join('');
  }
  const defn = (m) => `${esc(m.means)} ${esc(m.coverage)} As at ${esc(m.asof)}. Source: ${esc(m.source)}.`;
  function brief() { $('brief').innerHTML = D.briefing[st.brief].map((s) => `<p>${esc(s.text)}</p>`).join(''); }

  // ---- days, weeks and months ---------------------------------------------------------------------------------------
  function grouped() {
    const d = D.daily, last = d.length - 1;
    if (st.by === 'day') return d.map((x, i) => ({ k: uk(new Date(x.day), { weekday: 'short', day: 'numeric', month: 'short' }), v: x.n, of: x.of, polls: x.polls, part: i === last, t: new Date(x.day).getUTCDate() === 1 || !i ? uk(new Date(x.day), { month: 'long' }) : '' }));
    const m = new Map(); d.slice(0, last).forEach((x) => { const t = new Date(x.day); let k = x.day.slice(0, 7); if (st.by === 'week') { t.setUTCDate(t.getUTCDate() - (t.getUTCDay() + 6) % 7); k = t.toISOString().slice(0, 10); } if (!m.has(k)) m.set(k, []); m.get(k).push(x); });
    return [...m].map(([k, a]) => { const mean = (f) => Math.round(a.reduce((s, q) => s + q[f], 0) / a.length), t = new Date(k.length === 7 ? k + '-01' : k), full = st.by === 'week' ? 7 : new Date(Date.UTC(t.getUTCFullYear(), t.getUTCMonth() + 1, 0)).getUTCDate();
      const name = st.by === 'week' ? 'Week of ' + uk(t, { day: 'numeric', month: 'short' }) : uk(t, { month: 'long' }); return { k: name + (a.length < full ? ` (${a.length} days)` : ''), v: mean('n'), of: mean('of'), polls: null, part: a.length < full, t: st.by === 'week' ? uk(t, { day: 'numeric', month: 'short' }) : name }; });
  }
  function changes() {
    const g = grouped(), box = $('c-chart'), w = Math.max(300, box.clientWidth), h = 260, L = 48, B = 26, max = Math.max(...g.map((x) => x.v)), step = [100, 200, 250, 500, 1000, 2000].find((s) => max / s <= 5) || 5000, top = Math.ceil(max / step) * step;
    const bw = (w - L) / g.length, y = (v) => 8 + (h - B - 8) * (1 - v / top), t = Math.min(24, Math.max(1, bw - (bw > 6 ? 2 : 1)));
    let s = ''; for (let v = 0; v <= top; v += step) s += `<line x1="${L}" x2="${w}" y1="${y(v)}" y2="${y(v)}" stroke="#cbd8d7"/><text x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${num(v)}</text>`;
    const every = st.by === 'week' ? Math.ceil(56 / bw) : 1;
    g.forEach((x, i) => { const cx0 = L + bw * i + bw / 2, a = cx0 - t / 2, r = Math.min(4, t / 2), yy = y(x.v); s += `<path d="M${a} ${h - B}V${yy + r}q0 ${-r} ${r} ${-r}h${t - 2 * r}q${r} 0 ${r} ${r}V${h - B}z" fill="${x.part ? '#d9977f' : '#b23a17'}"/>`; if (x.t && i % every === 0 && !(st.by === 'day' && i + 40 / bw > g.length)) s += `<text x="${st.by === 'day' ? a : cx0}" y="${h - 6}" text-anchor="${st.by === 'day' ? 'start' : 'middle'}">${x.t}</text>`; });
    box.innerHTML = `<svg viewBox="0 0 ${w} ${h}" height="${h}" role="img" aria-label="Bar chart. The table below has the same figures.">${s}</svg><div class="tip" hidden></div>`;
    const tip = box.querySelector('.tip'); box.onpointermove = (e) => { const r = box.getBoundingClientRect(), i = Math.floor((e.clientX - r.left - L) / bw), x = g[i]; if (!x) { tip.hidden = true; return; } tip.innerHTML = `<b>${num(x.v)}${st.by === 'day' ? '' : ' a day'}</b>${x.k}, of ${num(x.of)} read${x.polls ? `. Feeds read ${x.polls} times` : ''}${x.part && st.by === 'day' ? '. Day not over' : ''}`; tip.hidden = false; tip.style.left = Math.max(0, Math.min(L + bw * i - 60, w - tip.offsetWidth)) + 'px'; tip.style.top = Math.max(0, y(x.v) - tip.offsetHeight - 8) + 'px'; }; box.onpointerleave = () => { tip.hidden = true; };
    $('c-note').textContent = (st.by === 'day' ? 'How many overflows had at least one discharge that began on each day. ' : `The average for each day in the ${st.by}, so that ${st.by}s of different length can be compared. Today is left out. `) + 'England only. The record starts on 5 October 2026, when all nine feeds first gave event times, so there is no earlier year to compare with. Paler bars are unfinished.';
    $('c-table').innerHTML = table([[{ day: 'Day', week: 'Week', month: 'Month' }[st.by]], [st.by === 'day' ? 'Overflows' : 'Overflows a day', 1], ['Overflows read', 1]].concat(st.by === 'day' ? [['Times the feeds were read', 1]] : []), g.map((x) => [x.k, num(x.v), num(x.of)].concat(st.by === 'day' ? [x.polls] : [])), 'Overflows where a discharge began');
  }

  // ---- state, links, files ------------------------------------------------------------------------------------------
  function menus() {
    $('district').innerHTML = '<option value="">All of England</option>' + D.districts.map((r) => `<option${r.name === st.district ? ' selected' : ''}>${esc(r.name)}</option>`).join('');
    const c = S.map((q, i) => [q, i]).filter(([q]) => q.district === st.district);
    $('catchment').disabled = !st.district; $('catchment').innerHTML = `<option value="-1">${st.district ? 'All catchments' : 'Choose a district first'}</option>` + c.map(([q, i]) => `<option value="${i}"${i === st.cat ? ' selected' : ''}>${esc(q.name)}</option>`).join('');
  }
  function go(d, c, quiet) { st.district = d; st.cat = c; st.shown = first; hover = -1; tipAt(0, 0, ''); hours = series(); menus(); panel(); key(); replay(); rivers(); events(); flyTo(); if (!quiet) history.replaceState(null, '', d ? '#area=' + encodeURIComponent(d) + (c >= 0 ? '&catchment=' + encodeURIComponent(S[c].name) : '') : location.pathname + location.search); }
  function fromHash() { const q = new URLSearchParams(location.hash.slice(1)), d = q.get('area') || ''; if (!D.districts.some((r) => r.name === d)) return ['', -1]; return [d, S.findIndex((c) => c.district === d && c.name === q.get('catchment'))]; }
  $('district').onchange = (e) => go(e.target.value, -1);
  $('catchment').onchange = (e) => go(st.district, +e.target.value);
  const press = (attr, val) => document.querySelectorAll(`[data-${attr}]`).forEach((b) => b.setAttribute('aria-pressed', b.dataset[attr] === val));
  function cell(v) { const s = v === null || v === undefined ? '' : String(v); return /[",\r\n]/.test(s) || /^[=+@\t-]/.test(s) && isNaN(s) ? '"' + s.replace(/^([=+@\t-])/, isNaN(s) ? "'$1" : '$1').replace(/"/g, '""') + '"' : s; }
  function save(name, rows) { const a = document.createElement('a'), u = URL.createObjectURL(new Blob(['\ufeff' + rows.map((r) => r.map(cell).join(',')).join('\r\n')], { type: 'text/csv' })); a.href = u; a.download = name; a.click(); setTimeout(() => URL.revokeObjectURL(u), 1000); }
  const stamp = D.asof.overflows.slice(0, 10);
  document.addEventListener('click', (e) => {
    const b = e.target.closest('button'); if (!b) return; const s = b.dataset;
    if (s.layer) { if (timer) stop(); st.layer = s.layer; press('layer', s.layer); key(); tipAt(0, 0, ''); draw(); }
    if (s.brief) { st.brief = s.brief; press('brief', s.brief); brief(); }
    if (s.by) { st.by = s.by; press('by', s.by); changes(); }
    if (s.go) { go(s.go, -1); document.querySelector('.stage').scrollIntoView(); $('district').focus({ preventScroll: true }); }
    if (s.pick) { go(s.pick, -1); $('district').focus({ preventScroll: true }); }
    if (s.how) { const m = D.metrics[s.how]; $('how-h').textContent = m.label; $('how-b').innerHTML = `<p>${esc(m.means)}</p><dl><dt>Across England</dt><dd>${num(m.value)}${s.how === 'rain' ? ' mm, from' : ' of'} ${num(m.of)} ${esc(m.of_words)}</dd><dt>Coverage</dt><dd>${esc(m.coverage)}</dd><dt>As at</dt><dd>${esc(m.asof)}</dd><dt>Source</dt><dd>${esc(m.source)}</dd></dl>`; $('how').showModal(); }
  });
  $('e-more').onclick = () => { st.shown += 20; events(); };
  $('print').onclick = () => print();
  $('copy').onclick = async () => { try { await navigator.clipboard.writeText(D.reports[st.brief]); $('copied').textContent = 'Copied'; } catch (_) { $('copied').textContent = 'This browser did not allow copying'; } };
  $('csv-figs').onclick = () => save(`water-today-figures-${stamp}.csv`, [['PROTOTYPE, not for quotation'], ['figure', 'value', 'out_of', 'out_of_what', 'what_is_counted', 'coverage', 'as_at', 'source']].concat(Object.values(D.metrics).map((m) => [m.label, m.value, m.of, m.of_words, m.means, m.coverage, m.asof, m.source])));
  $('csv-ev').onclick = () => save(`water-today-discharges-${stamp}.csv`, [['PROTOTYPE, not for quotation'], ['receiving_water', 'catchment', 'district', 'began_utc', 'ended_utc', 'state']].concat(events().map((e) => { const c = M.ov[e[0]][2], no = D.map.noend.includes(M.ev.indexOf(e)); return [water(e[0]), c >= 0 ? S[c].name : '', c >= 0 ? S[c].district : '', at(e[1]).toISOString().slice(0, 16) + 'Z', isNow(e) || no ? '' : at(e[2]).toISOString().slice(0, 16) + 'Z', isNow(e) ? 'discharging at last reading' : no ? 'end not reported' : 'ended']; })));
  const defs = (open) => document.querySelectorAll('#defs details').forEach((x) => { x.open = open; });      // on paper every definition is open
  addEventListener('beforeprint', () => defs(true)); addEventListener('afterprint', () => defs(false));
  addEventListener('resize', () => { size(); changes(); });
  addEventListener('hashchange', () => { if (location.hash.startsWith('#area=')) go(...fromHash(), true); });
  fixed(); brief(); changes(); regions(); const a = fromHash(); view = home; go(a[0], a[1], true); size();
  window.WTPage = { state: st, countAt, go, setHour };
})();
