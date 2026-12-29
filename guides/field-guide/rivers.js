(function () {
  'use strict';
  const { $, clamp, mix, blend, scatter, settings, hours, graph, rain, word, num, later, el } = G, M = WFG;
  const form = $('#set'), said = $('#said'), chart = graph($('#graph'), M.RIVER_SPAN);
  let run, before = null, ghost = null, touched = false;
  const WET = { dry: 'dry ground', damp: 'damp ground', soaked: 'soaked ground' }, FILL = { dry: .1, damp: .45, soaked: .86 };
  const LANDS = { hills: 'Thin soil on steep slopes, over rock that lets little through.', chalk: 'Most of the rain sinks into the chalk and comes out of springs, weeks later.', town: 'Half the ground is roof and road. Rain runs off it at once, wet ground or dry.' };
  const read = settings(form, () => { update(); page.best(); }, () => { touched = true; update(); if (before) { ghost = before; $('#ghost-key').hidden = false; } before = run.steps.map(s => [s.t, s.depth]); draw(); page.again(); });
  const hrs = v => { const n = Math.max(1, Math.round(v)); return n === 1 ? 'an hour' : `${n} hours`; };
  const speak = later(s => { said.innerHTML = s; }, 60);

  function update() {
    const mm = read('rain'), wet = read('wet'), land = read('land'); run = M.river({ rain: mm, wet, land });
    $('#rain-n').textContent = mm + ' mm'; $('#rain').setAttribute('aria-valuetext', mm + ' millimetres');
    // From the Wharfe's own record, 1991 to 2020: days a year with at least this much (field-guide/README.md).
    $('#rain-say').textContent = mm === 0 ? 'A dry day.' : mm < 10 ? 'A wet day, and a common one.' : mm < 20 ? 'The hills above the Wharfe get 10 mm or more on about 50 days a year.' : mm < 25 ? 'The hills above the Wharfe get 20 mm or more on about 14 days a year.' : mm < 40 ? 'The hills above the Wharfe get 25 mm or more on about 8 days a year.' : 'The hills above the Wharfe get 40 mm or more on one or two days a year.';
    $('#land-say').textContent = LANDS[land];
    const p = run.peak, late = p.t - M.RAIN_HOURS, up = p.depth - run.start; let s;
    if (mm === 0) s = `No rain. The river stays ${num(run.start, 1)} m deep.`;
    else if (up < .1) s = `${mm} mm of rain on ${WET[wet]}. The river hardly moves: it rises by ${Math.max(1, Math.round(up * 100))} cm.`;
    else s = `${mm} mm of rain on ${WET[wet]}. The river rises from ${num(run.start, 1)} m to ${num(p.depth, 1)} m deep, and is highest ${late < .5 ? 'as the rain stops' : hrs(late) + ' after the rain stops'}.`;
    const share = mm ? Math.round(run.ran / mm * 100) : 0;
    speak(s + (mm ? `<span>About ${share} of every 100 drops run off within hours. ${p.depth > M.BANK ? 'The river is over its banks.' : 'The ground takes the rest.'}</span>` : '<span>&nbsp;</span>'));
    draw();
  }
  function draw() {
    const mm = read('rain'); chart.set({ line: run.steps.map(s => [s.t, s.depth]), ghost, max: 2.6, limit: M.BANK, limitWord: 'the top of its banks', rainMax: 50 / 6,
      rain: [0, 1, 2, 3, 4, 5].map(i => [i, i + 1, mm / 6]), rainEnd: mm ? 6 : 0, rainWord: mm ? mm + ' mm' : '', fmt: v => num(v, 2) + ' m' });
  }
  const at = t => run.steps[clamp(Math.round(t / M.RIVER_STEP), 0, run.steps.length - 1)];

  /* ------------------------------------------------------------------ the drawing */
  function paint(c, w, h, k, t) {
    const land = read('land'), wet = read('wet'), mm = read('rain'), s = at(t), small = w < 640;
    const L = w * (small ? .60 : .665), R = w * (small ? .90 : .885), top = h * .60, bed = h * .885, high = h * (land === 'chalk' ? .36 : land === 'town' ? .47 : .235);
    const bed0 = L + (R - L) * .20, bed1 = L + (R - L) * .80, perM = (bed - top) / M.BANK, water = bed - s.depth * perM, calm = bed - run.start * perM;
    const ease = f => f * f * (3 - 2 * f);
    const g = x => { // the ground
      if (x <= L) { const f = clamp(x / L, 0, 1), roll = land === 'hills' ? Math.sin(f * 9) * h * .012 + Math.sin(f * 23 + 1) * h * .004 : land === 'chalk' ? Math.sin(f * 5) * h * .01 : 0; return mix(high, top, ease(Math.pow(f, land === 'hills' ? .82 : 1))) + roll * (1 - f); }
      if (x < bed0) return mix(top, bed, ease((x - L) / (bed0 - L))); if (x <= bed1) return bed + Math.sin((x - bed0) / (bed1 - bed0) * Math.PI) * h * .012;
      if (x < R) return mix(bed, top, ease((x - bed1) / (R - bed1))); return top - ease((x - R) / Math.max(1, w - R)) * h * .035; };
    const line = (from, to, dy = 0) => { c.moveTo(from, g(from) + dy); for (let x = from; x < to; x += 4) c.lineTo(x, g(x) + dy); c.lineTo(to, g(to) + dy); };
    // hills behind, so that the ground has somewhere to come from
    c.fillStyle = '#dbe7e6'; c.beginPath(); c.moveTo(0, h); for (let x = 0; x <= w + 8; x += 8) c.lineTo(x, h * .42 - Math.sin(x / w * 5.2 + 2.2) * h * .10 - Math.sin(x / w * 13) * h * .012); c.lineTo(w, h); c.fill();
    rain(c, w, 0, x => g(clamp(x, 0, w)), k, s.raining ? mm / 50 : 0);
    // the rock, fading into the deep at the foot of the drawing
    const rock = c.createLinearGradient(0, high, 0, h); if (land === 'chalk') { rock.addColorStop(0, '#f3f0e4'); rock.addColorStop(.72, '#d9dccf'); } else { rock.addColorStop(0, '#8d9b98'); rock.addColorStop(.72, '#5f7b7c'); } rock.addColorStop(1, '#0b434b');
    c.fillStyle = rock; c.beginPath(); line(0, w); c.lineTo(w, h); c.lineTo(0, h); c.fill();
    c.save(); c.beginPath(); line(0, w); c.lineTo(w, h); c.lineTo(0, h); c.clip();
    const r = scatter(11); c.lineWidth = 1; c.strokeStyle = land === 'chalk' ? 'rgba(90,110,105,.35)' : 'rgba(12,42,48,.22)'; c.beginPath();
    for (let i = 0; i < w / 14; i++) { const x = r() * w, y = g(x) + h * .15 + r() * h * .5, l = 10 + r() * 26; c.moveTo(x, y); c.lineTo(x + l, y + l * (land === 'chalk' ? .02 : .22)); if (land === 'chalk' && r() > .5) { c.moveTo(x + l / 2, y); c.lineTo(x + l / 2 + 2, y + 9); } } c.stroke(); c.restore();
    // the soil, and the water in it
    const thick = h * (land === 'chalk' ? .075 : land === 'town' ? .12 : .125), soil = x => thick * (x <= L ? mix(.75, 1, x / L) : x >= R ? 1 : clamp(1 - Math.min(x - L, R - x) / ((bed0 - L) * .9), 0, 1));
    const band = (a, b) => { c.beginPath(); line(0, w, 0); for (let x = w; x >= 0; x -= 4) c.lineTo(x, g(x) + soil(x)); c.closePath(); };
    band(); c.fillStyle = '#b89d78'; c.fill(); c.save(); band(); c.clip();
    const held = s.fell - s.ran, full = clamp(FILL[wet] + (1 - FILL[wet]) * held / (run.room * (land === 'chalk' ? .45 : .8)), 0, 1);
    c.beginPath(); for (let x = 0; x <= w; x += 4) { const y = g(x) + soil(x) * (1 - full); x ? c.lineTo(x, y) : c.moveTo(x, y); } for (let x = w; x >= 0; x -= 4) c.lineTo(x, g(x) + soil(x) + 1); c.fillStyle = 'rgba(47,111,140,.74)'; c.fill();
    const p = scatter(5); for (let i = 0; i < w * thick / 190; i++) { const x = p() * w, y = g(x) + p() * soil(x), a = .8 + p() * 1.7; c.fillStyle = p() > .5 ? 'rgba(255,240,214,.35)' : 'rgba(70,48,24,.28)'; c.beginPath(); c.arc(x, y, a, 0, 7); c.fill(); } c.restore();
    // what sinks: slow drops through the soil, and far down through chalk
    const soak = s.raining ? mm / 6 * (1 - Math.min(1, full * .9)) : 0;
    if (soak > 0) { const d = scatter(3), n = Math.round(w / 1000 * 40); c.fillStyle = 'rgba(141,201,238,.95)'; for (let i = 0; i < n; i++) { const x = d() * L * .97, deep = land === 'chalk' ? h * .34 : thick * .95, f = (d() + k * .22) % 1; if (d() < .3 + soak / 9) { c.globalAlpha = Math.sin(f * Math.PI); c.beginPath(); c.ellipse(x, g(x) + 4 + f * deep, 1.7, 3, 0, 0, 7); c.fill(); } } c.globalAlpha = 1; }
    // grass, or the street
    c.lineCap = 'round'; c.lineWidth = land === 'town' ? 3 : 4; c.strokeStyle = land === 'chalk' ? '#8fae6a' : '#6d9563'; c.beginPath(); line(0, L + 6); c.moveTo(R - 6, g(R - 6)); line(R - 6, w); c.stroke();
    if (land === 'town') town(c, w, h, g, L, small); else trees(c, w, h, g, L, R, land, small);
    // what runs off: water on top of the ground, faster and thicker as more of it goes
    const next = at(t + .5), rate = Math.max(0, (next.ran - s.ran) / .5), wetTop = clamp(rate / 5, 0, 1);
    if (rate > .12) { c.strokeStyle = '#4f9cc4'; c.lineWidth = 1.5 + wetTop * 4; c.globalAlpha = .35 + wetTop * .55; c.beginPath(); line(land === 'town' ? 0 : L * .06, L + (bed0 - L) * .5, -1); c.stroke(); c.globalAlpha = 1;
      const d = scatter(9), n = Math.round((small ? 16 : 34) * (.35 + wetTop)); c.fillStyle = '#f2f9f8'; for (let i = 0; i < n; i++) { const x = (d() * L * 1.05 + k * (60 + d() * 50)) % (L * 1.05); c.beginPath(); c.ellipse(x, g(x) - 2.5, 3.4, 1.5, Math.atan2(g(x + 4) - g(x - 4), 8), 0, 7); c.fill(); } }
    // the river
    c.save(); c.beginPath(); c.moveTo(0, 0); line(L - w * .25, w); c.lineTo(w, 0); c.closePath(); c.clip(); const wl = L - w * .25;
    const wave = x => water + Math.sin(x / 17 + k * 2.4) * (1 + s.depth * .7) + Math.sin(x / 7.3 - k * 3.1) * .6;
    const blue = c.createLinearGradient(0, water, 0, bed); const murk = clamp((s.depth - run.start) / 1.6, 0, 1); blue.addColorStop(0, blend('#5fb0cf', '#8d8a66', murk * .8)); blue.addColorStop(1, blend('#1f6f86', '#4d5a49', murk * .8));
    c.beginPath(); c.moveTo(wl, h); for (let x = wl; x <= w; x += 4) c.lineTo(x, wave(x)); c.lineTo(w, h); c.fillStyle = blue; c.fill(); c.beginPath(); for (let x = wl; x <= w; x += 4) x === wl ? c.moveTo(x, wave(x)) : c.lineTo(x, wave(x)); c.strokeStyle = 'rgba(255,255,255,.85)'; c.lineWidth = 1.5; c.stroke();
    const d = scatter(21); c.strokeStyle = 'rgba(255,255,255,.35)'; c.lineWidth = 1.2; c.beginPath(); for (let i = 0; i < 26; i++) { const x = L + ((d() + k * (.02 + s.depth * .035)) % 1) * (R - L), y = water + 8 + d() * Math.max(0, bed - water - 12), l = 6 + s.depth * 8; if (y < bed - 3) { c.moveTo(x, y); c.lineTo(x + l, y); } } c.stroke(); c.restore();
    // the gauge board: half metres, as on a real one
    const gx = bed1 - (bed1 - bed0) * .10, gw = small ? 9 : 12; c.fillStyle = '#fff'; c.fillRect(gx, bed - 2.5 * perM, gw, 2.5 * perM + 6); c.fillStyle = '#0c2a30'; for (let i = 0; i < 25; i++) if (i % 2) c.fillRect(gx + (i % 10 < 5 ? 0 : gw / 2), bed - (i + 1) * .1 * perM, gw / 2, .1 * perM);
    c.fillStyle = 'rgba(31,111,134,.55)'; c.fillRect(gx, water, gw, bed - water + 6);
    for (const m of [1, 2]) { const wet = bed - m * perM > water - 5; word(c, m + ' m', gx + gw + 5, bed - m * perM, { size: 13, fill: wet ? '#fff' : '#0c2a30', edge: wet ? 'rgba(12,58,72,.55)' : 'rgba(237,244,243,.9)' }); }
    // where it was before the rain
    if (s.depth - run.start > .12) { c.setLineDash([4, 4]); c.strokeStyle = '#fff'; c.lineWidth = 1.5; c.beginPath(); c.moveTo(L + (bed0 - L) * .7, calm); c.lineTo(gx - 6, calm); c.stroke(); c.setLineDash([]); if ((calm - water) > 24 && bed - calm > 6) word(c, small ? 'before' : 'before the rain', (bed0 + gx) / 2 - 4, calm - 11, { align: 'center', fill: '#fff', size: 13 }); }
    // names, only where there is room
    if (!small) { const x = w * .30; word(c, land === 'chalk' ? 'Chalk' : 'Rock', x, g(x) + thick + h * .10, { fill: land === 'chalk' ? '#48626a' : '#e8f0ef', size: 14 }); word(c, 'Soil', x, g(x) + soil(x) * .5, { fill: '#fff', size: 14, edge: 'rgba(60,60,50,.45)' }); }
  }
  function trees(c, w, h, g, L, R, land, small) {
    const at = small ? [.16, .22, .46] : [.10, .125, .15, .37, .55, .575]; const S = h * (small ? .06 : .066);
    at.forEach((f, i) => { const x = w * f * (small ? .95 : 1), y = g(x), s = S * (1 + (i * 37 % 5) * .09); c.strokeStyle = '#5b4a38'; c.lineWidth = Math.max(2, s * .1); c.beginPath(); c.moveTo(x, y + 2); c.lineTo(x, y - s * .8); c.stroke();
      c.fillStyle = i % 2 ? '#4d7a57' : '#5a8a5f'; for (const [dx, dy, r] of [[0, -1.35, .55], [-.38, -1, .42], [.4, -.98, .44], [0, -.85, .45]]) { c.beginPath(); c.arc(x + dx * s, y + dy * s, r * s, 0, 7); c.fill(); } });
    // a dry stone wall down the hill, on the hills only
    if (land === 'hills' && !small) { const a = w * .235, b = w * .335; c.lineCap = 'butt'; c.strokeStyle = '#8f9b97'; c.lineWidth = 9; c.beginPath(); c.moveTo(a, g(a) - 5); for (let x = a; x <= b; x += 4) c.lineTo(x, g(x) - 5); c.stroke(); c.strokeStyle = '#6f7c79'; c.lineWidth = 1; c.beginPath(); for (let x = a + 4, i = 0; x < b; x += 7, i++) { const y = g(x) - (i % 2 ? 9 : 5); c.moveTo(x, y); c.lineTo(x, y + 4); } c.moveTo(a, g(a) - 5); for (let x = a; x <= b; x += 4) c.lineTo(x, g(x) - 5); c.stroke(); c.lineCap = 'round'; }
  }
  function town(c, w, h, g, L, small) {
    c.strokeStyle = '#6b777b'; c.lineWidth = 7; c.beginPath(); for (let x = 0; x <= L * .93; x += 4) x ? c.lineTo(x, g(x) + 1) : c.moveTo(x, g(x) + 1); c.stroke();
    const n = small ? 4 : 7, W = L * .9 / n; const walls = ['#d9c7ab', '#c9b08f', '#e3d8c3', '#cfb99b'];
    for (let i = 0; i < n; i++) { const x = W * (i + .14), b = W * .62, y = Math.max(g(x), g(x + b)) + 2, tall = h * (.115 + (i * 7 % 3) * .014); c.fillStyle = walls[i % 4]; c.fillRect(x, y - tall, b, tall); c.fillStyle = '#5b6b70'; c.beginPath(); c.moveTo(x - 4, y - tall); c.lineTo(x + b / 2, y - tall - h * .06); c.lineTo(x + b + 4, y - tall); c.fill();
      c.fillStyle = '#49626a'; const u = b * .16; for (const f of [.18, .64]) c.fillRect(x + b * f, y - tall * .78, u, u * 1.15); c.fillRect(x + b * .42, y - tall * .42, u, tall * .42); }
  }

  const page = hours({ canvas: $('#scene'), paint, graph: chart, slider: $('#time'), button: $('#play'), span: M.RIVER_SPAN, seconds: 15, touched: () => touched, best: () => { if (!run) update(); return Math.round(run.peak.t * 2) / 2; },
    say: t => { const s = at(t); return `${num(t, t % 1 ? 1 : 0)} hours after the rain began: ${num(s.depth, 2)} metres deep${s.raining ? ', still raining' : ''}`; } });
  before = run.steps.map(s => [s.t, s.depth]);

  /* ------------------------------------------------------------------ two days on the Wharfe */
  const REAL = [
    { name: 'After a dry fortnight', when: 'July 2005', before: '5 mm in the 14 days before', from: '2005-07-26', rain: [0, 2.2, 24.7, .2, .9, 0], flow: [1.61, 1.58, 2.18, 4.65, 2.91, 2.28] },
    { name: 'After a wet fortnight', when: 'October 1998', before: '63 mm in the 14 days before', from: '1998-10-11', rain: [6.4, .9, 25.7, .3, 1.2], flow: [9.81, 13.9, 49.4, 37.2, 12.7] }];
  const day = (iso, i) => new Date(Date.parse(iso + 'T12:00Z') + i * 864e5).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
  REAL.forEach((e, n) => {
    const f = document.createElement('figure'), days = 5; f.innerHTML = `<figcaption><b>${e.name}</b>${e.when}, ${e.before}</figcaption><svg tabindex="0" role="slider" aria-label="${e.when}: rain and river, day by day" aria-valuemin="1" aria-valuemax="${days}"></svg><p class="line"></p>`; $('#pair').append(f);
    const svg = $('svg', f), out = $('.line', f); let on = e.rain.indexOf(Math.max(...e.rain)) + (n ? 0 : 1);
    const draw = () => { const w = svg.clientWidth, h = 190; if (!w) return; svg.setAttribute('viewBox', `0 0 ${w} ${h}`); svg.replaceChildren(); const cw = w / days, base = h - 22;
      for (let i = 0; i < days; i++) { const x = i * cw + 5, bw = cw - 10, rh = e.rain[i] / 26 * 36, fh = e.flow[i] / 50 * 88; if (i === on) el('rect', { x: i * cw, y: 0, width: cw, height: h, rx: 6, fill: '#fff' }, svg);
        if (rh > .5) el('rect', { x, y: 0, width: bw, height: rh, fill: '#4f88b0' }, svg); el('rect', { x, y: base - fh, width: bw, height: fh, fill: '#0b6e78' }, svg);
        if (e.rain[i] > 20) el('text', { x: x + bw / 2, y: rh + 14, 'text-anchor': 'middle', class: 'on' }, svg, Math.round(e.rain[i]) + ' mm'); el('text', { x: x + bw / 2, y: base - fh - 7, 'text-anchor': 'middle', class: 'on' }, svg, num(e.flow[i], e.flow[i] < 10 ? 1 : 0)); el('text', { x: x + bw / 2, y: h - 5, 'text-anchor': 'middle' }, svg, day(e.from, i)); }
      const s = `${day(e.from, on)}: ${num(e.rain[on], 1)} mm of rain, river ${num(e.flow[on], 1)} cubic metres a second`; out.textContent = s; svg.setAttribute('aria-valuenow', on + 1); svg.setAttribute('aria-valuetext', s); };
    const pick = x => { on = clamp(Math.floor((x.clientX - svg.getBoundingClientRect().left) / svg.clientWidth * days), 0, days - 1); draw(); };
    svg.addEventListener('pointermove', pick); svg.addEventListener('pointerdown', pick); svg.addEventListener('keydown', x => { const d = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[x.key]; if (d) { x.preventDefault(); on = clamp(on + d, 0, days - 1); draw(); } });
    new ResizeObserver(draw).observe(svg); document.fonts.ready.then(draw);
  });
  $('#pair-table').innerHTML = '<caption>River Wharfe at Addingham. Blue bars are the rain on the land above, green bars the river\'s average flow that day.</caption><thead><tr><th>Day</th><th class="num">Rain, mm</th><th class="num">River, cubic metres a second</th></tr></thead><tbody>' +
    REAL.map(e => e.flow.slice(0, 5).map((f, i) => `<tr><td>${day(e.from, i)} ${e.from.slice(0, 4)}</td><td class="num">${num(e.rain[i], 1)}</td><td class="num">${num(f, 1)}</td></tr>`).join('')).join('') + '</tbody>';
})();
