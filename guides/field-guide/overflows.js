(function () {
  'use strict';
  const { $, clamp, mix, blend, scatter, settings, setRange, hours, graph, rain, word, num, later } = G, M = WFG;
  const form = $('#set'), said = $('#said'), chart = graph($('#graph'), M.SEWER_SPAN);
  let run, before = null, ghost = null, touched = false;
  const read = settings(form, () => { update(); page.best(); }, () => { touched = true; update(); if (before) { ghost = before; $('#ghost-key').hidden = false; } before = line(); draw(); page.again(); });
  const line = () => run.steps.map(s => [s.t, s.flow]);
  const speak = later(s => { said.innerHTML = s; }, 60);
  const span = v => { const m = Math.round(v * 60 / 5) * 5; if (m < 60) return `${Math.max(5, m)} minutes`; const h = Math.round(v * 2) / 2, w = Math.floor(h), half = h % 1; return w === 1 && !half ? 'an hour' : `${w}${half ? '½' : ''} hours`; };
  const round2 = v => { const p = Math.pow(10, Math.floor(Math.log10(v)) - 1); return Math.round(v / p) * p; };

  function update() {
    const rate = read('rate'), hrs = read('hours'), share = +read('share'), tank = +read('tank'); run = M.sewer({ rate, hours: hrs, share, tank });
    $('#rate-n').textContent = `${rate} mm`; $('#rate').setAttribute('aria-valuetext', `${rate} millimetres an hour`); $('#hours-n').textContent = hrs === 1 ? '1 hour' : `${hrs} hours`; $('#hours').setAttribute('aria-valuetext', hrs === 1 ? '1 hour' : `${hrs} hours`);
    $('#rate-say').textContent = rate === 0 ? 'Dry.' : rate <= 2 ? 'Light rain.' : rate < 5 ? 'Steady rain.' : rate < 8 ? 'Heavy rain.' : 'A downpour.';
    $('#tank-say').textContent = tank ? `It holds ${num(tank)} cubic metres, and empties back into the sewer when there is room.` : 'Anything that will not fit in the pipe goes to the river.';
    const wet = rate ? `${rate} mm of rain an hour for ${hrs === 1 ? 'an hour' : hrs + ' hours'}.` : 'No rain.'; let s, more;
    if (!run.spilled) { s = `${wet} Nothing spills.`; const top = Math.max(...run.steps.map(x => x.held)); more = top > 1 ? `The tank takes ${num(round2(top))} cubic metres and gives it back later.` : 'The pipe carries it all to the sewage works.'; }
    else { const pct = Math.max(1, Math.round(run.sewage * 100)), v = round2(run.spilled), pools = v / 2500;
      s = `${wet} The overflow starts ${span(run.first)} after the rain does, and spills for ${span(run.last - run.first)}.`;
      more = `${num(v)} cubic metres go into the river, ${pools < .75 ? 'less than an Olympic pool' : pools < 1.25 ? 'about an Olympic pool' : `about ${num(Math.round(pools * 2) / 2, pools * 2 % 2 >= .5 && pools * 2 % 2 < 1.5 ? 1 : 0)} Olympic pools`}. ${pct} litres in every 100 are sewage.`; }
    speak(`${s}<span>${more}</span>`); draw();
  }
  function draw() {
    const rate = read('rate'), hrs = read('hours'), top = Math.max(600, ...run.steps.map(s => s.flow), ...(ghost || []).map(p => p[1]));
    chart.set({ line: line(), ghost, max: top * 1.02, limit: run.pass, limitWord: 'as much as the pipe can carry', above: true, rainMax: 12, rain: Array.from({ length: hrs }, (_, i) => [i, i + 1, rate]), rainEnd: rate ? hrs : 0, rainWord: rate ? `${rate} mm an hour` : '', fmt: v => num(Math.round(v / 5) * 5) + ' litres' });
  }
  const at = t => run.steps[clamp(Math.round(t / M.SEWER_STEP), 0, run.steps.length - 1)];
  const SEW = '#8a6a3f', CLEAR = '#5fa9c9', tint = f => blend(CLEAR, SEW, Math.pow(f, .27));

  /* ------------------------------------------------------------------ the drawing */
  function paint(c, w, h, k, t) {
    const s = at(t), rate = read('rate'), share = +read('share'), tank = +read('tank'), small = w < 640;
    const street = h * .44, bankL = w * (small ? .70 : .74), bankR = w * 1.02, riverTop = h * .60, riverBed = h * .86;
    const pipeT = h * .585, pipeB = h * .735, dia = pipeB - pipeT, chamL = w * (small ? .40 : .50), chamR = chamL + w * (small ? .115 : .075), wall = chamL + (chamR - chamL) * .52;
    const wallTop = pipeT + dia * .30, col = tint(s.sewage), over = s.spill > 0, fullness = clamp(Math.pow(s.flow / run.pass, .55), .12, 1);
    const ground = x => x < bankL ? street : x < bankL + w * .05 ? mix(street, riverBed, G.clamp((x - bankL) / (w * .05), 0, 1) ** 1.3) : riverBed + Math.sin((x - bankL) / w * 9) * 3;
    // far roofs, pale, so that the street is in a town
    c.fillStyle = '#d5e2e1'; const far = scatter(8); for (let x = -10; x < w * .72; ) { const b = 26 + far() * 40, tall = h * (.10 + far() * .10); c.beginPath(); c.moveTo(x, street); c.lineTo(x, street - tall); c.lineTo(x + b / 2, street - tall - 14); c.lineTo(x + b, street - tall); c.lineTo(x + b, street); c.fill(); x += b + 3; }
    c.beginPath(); c.moveTo(w * .66, h); for (let x = w * .66; x <= w + 6; x += 6) c.lineTo(x, street - Math.sin((x - w * .66) / (w * .34) * 2.2) * h * .11); c.lineTo(w, h); c.fill();
    rain(c, w, 0, x => x < bankL ? street : riverTop, k, s.raining ? rate / 12 : 0);
    // the ground
    const earth = c.createLinearGradient(0, street, 0, h); earth.addColorStop(0, '#b39a78'); earth.addColorStop(.45, '#8f8570'); earth.addColorStop(1, '#0b434b');
    c.fillStyle = earth; c.beginPath(); c.moveTo(0, h); c.lineTo(0, street); for (let x = 0; x <= w + 4; x += 4) c.lineTo(x, ground(x)); c.lineTo(w + 4, h); c.fill();
    const r = scatter(17); for (let i = 0; i < w / 5; i++) { const x = r() * bankL, y = street + 10 + r() * h * .42; c.fillStyle = r() > .5 ? 'rgba(255,240,214,.22)' : 'rgba(50,40,24,.2)'; c.beginPath(); c.arc(x, y, 1 + r() * 2, 0, 7); c.fill(); }
    // the river
    const swell = clamp(s.spilled / 9000, 0, 1) * h * .012, wave = x => riverTop - swell + Math.sin(x / 19 + k * 1.8) * 1.6 + Math.sin(x / 8 - k * 2.3) * .7;
    c.save(); c.beginPath(); c.moveTo(bankL - 2, 0); for (let x = bankL - 2; x <= w + 4; x += 4) c.lineTo(x, ground(x)); c.lineTo(w + 4, 0); c.clip(); const rv = c.createLinearGradient(0, riverTop, 0, riverBed); rv.addColorStop(0, '#5fb0cf'); rv.addColorStop(1, '#1b6076'); c.fillStyle = rv; c.beginPath(); c.moveTo(bankL, h); for (let x = bankL; x <= w + 4; x += 4) c.lineTo(x, wave(x)); c.lineTo(w + 4, h); c.fill();
    const mouthX = bankL + w * .017, mouthY = wallTop + dia * .19, d = scatter(31);
    const plume = over ? 1 : run.last !== null && t > run.last ? clamp(1 - (t - run.last) / 4, 0, 1) : 0;
    if (plume > 0) for (let i = 0; i < 60; i++) { const f = (d() + k * .10 * (.6 + d() * .6)) % 1, x = mouthX + 14 + f * (w - mouthX) * .95, y = riverTop + 8 + (d() * .5 + f * .3) * (riverBed - riverTop), rad = 8 + f * (small ? 18 : 30); c.globalAlpha = plume * .26 * (1 - f * .75); c.fillStyle = blend(col, SEW, .55); c.beginPath(); c.ellipse(x, y, rad * 1.5, rad * .7, 0, 0, 7); c.fill(); } c.globalAlpha = 1;
    c.strokeStyle = 'rgba(255,255,255,.85)'; c.lineWidth = 1.5; c.beginPath(); for (let x = bankL; x <= w + 4; x += 4) x === bankL ? c.moveTo(x, wave(x)) : c.lineTo(x, wave(x)); c.stroke(); c.restore();
    // the tank, under the chamber
    const tankW = w * (small ? (tank > 1000 ? .22 : .12) : tank > 1000 ? .155 : .07), tankT = h * .80, tankB = h * .945, tankL = wall + 4;
    const pipe = (path, wide, fill) => { c.lineJoin = 'round'; c.lineCap = 'butt'; c.strokeStyle = '#4c5b5e'; c.lineWidth = wide + 9; path(); c.stroke(); c.strokeStyle = fill || '#dfe3da'; c.lineWidth = wide; path(); c.stroke(); };
    if (tank) { c.fillStyle = '#4c5b5e'; c.fillRect(tankL - 5, tankT - 5, tankW + 10, tankB - tankT + 10); c.fillStyle = '#dfe3da'; c.fillRect(tankL, tankT, tankW, tankB - tankT); const f = clamp(s.held / tank, 0, 1); c.fillStyle = blend(col, SEW, .25); c.fillRect(tankL, tankB - (tankB - tankT) * f, tankW, (tankB - tankT) * f); c.fillStyle = '#4c5b5e'; c.fillRect(wall + 6, pipeB, chamR - wall - 6, tankT - pipeB + 1); c.fillStyle = '#dfe3da'; c.fillRect(wall + 10, pipeB - 2, chamR - wall - 14, tankT - pipeB + 3); if (over || s.held > 0 && s.flow > run.pass) { c.fillStyle = col; c.fillRect(wall + 12, pipeB - 2, chamR - wall - 18, tankT - pipeB + 4); }
      if (!small || tank > 1000) word(c, 'Tank', tankL + tankW / 2 + (small ? 8 : 10), (tankT + tankB) / 2, { align: 'center', size: 13, edge: 'rgba(240,244,240,.85)' }); }
    // the pipe on to the works: small, low, going away to the left foot of the drawing
    const works = small ? 11 : 14, wx = chamL + (wall - chamL) * .45, wy = h * .885, wEnd = -20; const toWorks = () => { c.beginPath(); c.moveTo(wx, pipeB - 4); c.lineTo(wx, wy - 14); c.quadraticCurveTo(wx, wy, wx - 14, wy); c.lineTo(wEnd, wy); };
    pipe(toWorks, works, col); c.save(); c.setLineDash([3, 16]); c.lineDashOffset = -k * 60; c.strokeStyle = 'rgba(255,255,255,.6)'; c.lineWidth = 2; toWorks(); c.stroke(); c.restore();
    // the outfall, from over the wall to the river
    c.fillStyle = '#4c5b5e'; c.fillRect(chamR - 2, wallTop - 5, mouthX - chamR + 6, dia * .38 + 10); c.fillStyle = '#dfe3da'; c.fillRect(chamR - 4, wallTop, mouthX - chamR + 8, dia * .38);
    // the big sewer under the street, and the chamber it ends in
    c.fillStyle = '#4c5b5e'; c.fillRect(-10, pipeT - 6, chamL + 14, dia + 12); c.fillRect(chamL - 6, pipeT - h * .035 - 6, chamR - chamL + 12, dia + h * .035 + 12); c.fillStyle = '#dfe3da'; c.fillRect(-10, pipeT, chamL + 14, dia); c.fillRect(chamL, pipeT - h * .035, chamR - chamL, dia + h * .035);
    if (tank) c.fillRect(wall + 10, pipeB - 2, chamR - wall - 14, 9); c.fillStyle = '#dfe3da'; c.fillRect(chamR - 3, wallTop, 8, dia * .38);
    const level = over || s.flow > run.pass ? wallTop - dia * .10 : pipeB - (pipeB - wallTop) * fullness * .96, ripple = x => level + Math.sin(x / 13 + k * 4) * 1.2;
    c.fillStyle = col; c.beginPath(); c.moveTo(-10, pipeB); for (let x = -10; x <= wall; x += 4) c.lineTo(x, ripple(x)); c.lineTo(wall, pipeB); c.fill();
    const flow = scatter(41), quick = 30 + 90 * clamp(s.flow / 600, 0, 1); for (let i = 0; i < (small ? 26 : 50); i++) { const x = (flow() * wall + k * quick * (.7 + flow() * .6)) % wall, y = level + 5 + flow() * Math.max(0, pipeB - level - 8); if (y < pipeB - 2) { c.fillStyle = flow() < s.sewage * 1.3 + .06 ? 'rgba(74,52,24,.75)' : 'rgba(255,255,255,.55)'; c.beginPath(); c.ellipse(x, y, 3.2, 1.6, 0, 0, 7); c.fill(); } }
    if (s.flow > run.pass) { // over the wall
      const into = tank && !over; c.strokeStyle = col; c.lineWidth = dia * .17; c.lineCap = 'butt'; c.beginPath(); c.moveTo(wall - 6, wallTop - dia * .03); c.quadraticCurveTo(wall + 16, wallTop - dia * .03, wall + 20, wallTop + dia * .22); c.lineTo(wall + 20, pipeB); c.stroke();
      if (!into) { const y = wallTop + dia * .38 - dia * .11; c.fillStyle = col; c.fillRect(wall + 4, y, mouthX - wall + 2, dia * .22 - dia * .11 + 2); c.fillRect(wall + 4, y, chamR - wall - 4, pipeB - y); c.beginPath(); c.moveTo(mouthX + 3, y); c.quadraticCurveTo(mouthX + w * .022, y, mouthX + w * .026, riverTop + 6); c.lineTo(mouthX + w * .010, riverTop + 6); c.quadraticCurveTo(mouthX + w * .010, y + 10, mouthX + 3, y + dia * .11 + 2); c.fill();
        const o = scatter(51); c.fillStyle = 'rgba(255,255,255,.75)'; for (let i = 0; i < 12; i++) { const x = wall + 14 + ((o() + k * .9) % 1) * (mouthX - wall - 14); c.beginPath(); c.ellipse(x, y + 3 + o() * 4, 3.4, 1.3, 0, 0, 7); c.fill(); } } }
    c.fillStyle = '#3b494c'; c.fillRect(wall, wallTop, small ? 5 : 7, pipeB - wallTop + 4);
    // the street and its houses, each with a pipe for the roof and a pipe for the home
    c.fillStyle = '#6b777b'; c.fillRect(0, street - 1, bankL - w * .03, 7); c.fillStyle = '#6d9563'; c.fillRect(bankL - w * .03, street - 1, w * .034, 5);
    const n = small ? 2 : 4, W = (chamL - w * .02) / n, walls = ['#d9c7ab', '#c9b08f', '#e3d8c3', '#cfb99b'], drain = clamp(s.rain / 500, 0, 1) * (share > 0 ? 1 : 0);
    for (let i = 0; i < n; i++) { const b = Math.min(W * .56, 150), x = w * .02 + W * i + W * .08, y = street, tall = h * .165, joined = share === 1 || share === .5 && i % 2 === 0;
      c.fillStyle = walls[i % 4]; c.fillRect(x, y - tall, b, tall); c.fillStyle = '#5b6b70'; c.beginPath(); c.moveTo(x - 7, y - tall); c.lineTo(x + b * .2, y - tall - h * .075); c.lineTo(x + b * .8, y - tall - h * .075); c.lineTo(x + b + 7, y - tall); c.fill(); c.fillStyle = '#47565a'; c.fillRect(x - 7, y - tall - 1, b + 14, 3.5);
      c.fillStyle = '#49626a'; const u = b * .17; for (const f of [.14, .66]) { c.fillRect(x + b * f, y - tall * .8, u, tall * .26); } c.fillRect(x + b * .14, y - tall * .38, u, tall * .24); c.fillStyle = '#7a4f3a'; c.fillRect(x + b * .66, y - tall * .44, u, tall * .44);
      const tube = (px, wide, from, to, water) => { c.fillStyle = '#4c5b5e'; c.fillRect(px - wide / 2 - 2, from, wide + 4, to - from); c.fillStyle = '#dfe3da'; c.fillRect(px - wide / 2, from, wide, to - from); if (water) { c.fillStyle = water; c.fillRect(px - wide / 2 + 1, from, wide - 2, to - from); } };
      tube(x + b * .42, 6, y + 6, pipeT + 1, '#8a6a3f');                                                                                                             // the home
      const gx = x + b + 5; if (joined) tube(gx, 7, y - tall, pipeT + 1, drain > .02 ? blend('#cfe3ea', '#4f9cc4', .4 + drain) : null); else { c.fillStyle = '#4c5b5e'; c.fillRect(gx - 4, y - tall, 7, tall - 2); if (s.raining) { c.fillStyle = '#4f9cc4'; c.fillRect(gx - 2, y - tall, 3, tall - 4); } const sx = gx; c.fillStyle = '#6d9563'; c.beginPath(); c.ellipse(sx + 6, y - 1, 15, 5, 0, Math.PI, 0); c.fill(); }
      if (!small && joined || small && joined && i === 0) { const dx = x + b + W * .27; if (dx < chamL - 12) { tube(dx, 7, y + 2, pipeT + 1, drain > .02 ? blend('#cfe3ea', '#4f9cc4', .4 + drain) : null); c.fillStyle = '#2f3b3e'; c.fillRect(dx - 9, y - 1, 18, 4); } } }
    // names
    const e = 'rgba(237,244,243,.92)', z = small ? 13 : 14; word(c, small ? 'Sewer' : 'Sewer under the street', small ? 10 : w * .03, pipeT + dia * .17 - (small ? 0 : 1), { size: z, edge: '#dfe3da' });
    word(c, small ? 'To the sewage works' : 'On to the sewage works', small ? 10 : w * .03, wy - (small ? 17 : 20), { size: z, fill: '#fff', edge: 'rgba(30,60,64,.55)' });
    word(c, 'Storm overflow', chamL + (small ? -2 : 0), pipeT - h * .035 - (small ? 17 : 20), { size: z, fill: '#fff', edge: 'rgba(70,58,40,.6)' });
    word(c, 'River', small ? w * .93 : w * .90, riverBed - h * .055, { align: 'center', size: z, fill: '#fff' });
  }

  const page = hours({ canvas: $('#scene'), paint, graph: chart, slider: $('#time'), button: $('#play'), span: M.SEWER_SPAN, seconds: 16, touched: () => touched,
    best: () => { if (!run) update(); const s = run.steps.reduce((a, b) => b.flow > a.flow + .5 ? b : a); return run.spilled ? Math.round(mix(run.first, run.last, .8) * 4) / 4 : Math.round(s.t * 4) / 4; },
    say: t => { const s = at(t); return `${num(t, t % 1 ? 2 : 0)} hours after the rain began: ${num(Math.round(s.flow))} litres a second in the sewer, ${s.spill > 0 ? 'spilling into the river' : 'not spilling'}`; } });
  before = line();

  /* ------------------------------------------------------------------ thinned by the river */
  const thin = $('#thin'), W = v => clamp(Math.log10(v) / 7 * 100, 0, 100);
  const show = () => { setRange(thin, thin.value); const x = +thin.value === 0 ? 0 : round2(Math.pow(10, +thin.value)); $('#thin-n').textContent = x === 0 ? 'none' : num(x); thin.setAttribute('aria-valuetext', x === 0 ? 'none' : num(x) + ' litres');
    const [lo, hi] = M.ecoli(.05, x), tidy = v => v >= 1000 ? round2(v) : v >= 100 ? Math.round(v / 10) * 10 : Math.round(v), range = `${num(tidy(lo))} to ${num(tidy(hi))}`, times = v => num(v / 900 < 10 ? Math.round(v / 900) : round2(v / 900));
    $('#thin-fill').style.left = W(lo) + '%'; $('#thin-fill').style.width = W(hi) - W(lo) + '%'; const a = $('#thin-at'); a.textContent = range; a.style.left = clamp((W(lo) + W(hi)) / 2, 16, 84) + '%'; $('#thin-line').style.left = W(900) + '%'; $('#thin-900').style.left = W(900) + '%';
    $('#thin-say').textContent = `About ${range} E. coli in 100 ml of water. ${lo > 1350 ? `Even the low end is ${times(lo)} times 900.` : lo > 900 ? 'Even the low end is over 900.' : hi > 900 ? 'It could be under 900 or over it.' : 'All of that is under 900. Everything else that sewage carries is thinned as much, but it is still there.'}`; };
  thin.addEventListener('input', show); show();
})();
