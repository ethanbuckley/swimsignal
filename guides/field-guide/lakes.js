(function () {
  'use strict';
  const { $, clamp, mix, blend, scatter, stage, settings, setRange, word, num, later, still, button } = G, M = WFG;
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'], DEEP = 20, FEET = 1.5;
  const canvas = $('#scene'), said = $('#said'), canv = {}; let temp = null, from = null, to = null, f = 1, st;
  const one = settings($('#set'), () => change(), () => change()), two = settings($('#set2'), () => change(true), () => change(true));
  const deg = v => `${Math.round(v)}°`, speak = later(s => { said.innerHTML = s; }, 60);
  const AIR = { still: 'after a still, sunny day', breeze: 'with a breeze', gale: 'after a gale' };

  function change(lake) {
    const m = two('month'), wind = two('wind'), z = one('depth'); $('#month-n').textContent = MONTHS[m]; $('#month').setAttribute('aria-valuetext', MONTHS[m]);
    if (lake || !to) { from = temp; to = M.lake({ month: m, wind }); if (!from || still.matches || !st.running) { temp = to; f = 1; } else { const a = [], b = to; for (let i = 0; i <= 80; i++) a.push(from(i / 2)); const old = v => { const i = clamp(v * 2, 0, 80), j = Math.floor(i); return mix(a[j], a[Math.min(80, j + 1)], i - j); }; f = 0; temp = v => mix(old(v), b(v), f * f * (3 - 2 * f)); } }
    const T = to, top = T(0), feet = T(FEET), at = T(z), gap = top - at; $('#depth-n').textContent = z === 0 ? 'at the surface' : `${num(z, z % 1 ? 1 : 0)} m down`; $('#depth').setAttribute('aria-valuetext', `${z} metres down: ${Math.round(at)} degrees`);
    let s = `${MONTHS[m]}, ${AIR[wind]}. `; s += z === 0 ? `${deg(top)} at the surface.` : `${deg(top)} at the surface, ${Math.round(gap) < 1 ? `and the same ${num(z, z % 1 ? 1 : 0)} m down` : `${deg(at)} at ${num(z, z % 1 ? 1 : 0)} m`}.`;
    let cold = 0; while (cold < DEEP && top - T(cold) < (top - T(M.LAKE_DEPTH)) / 2) cold += .5;
    const layered = top - T(M.LAKE_DEPTH) > 3; speak(`${s}<span>${Math.round(top) - Math.round(feet) >= 1 ? `Your feet, ${FEET} m down, are in water at ${deg(feet)}. ` : ''}${layered && cold < DEEP ? `The cold begins about ${Math.round(cold)} m down.` : layered ? 'The warm layer goes down past the foot of the drawing.' : 'The lake is much the same all the way down.'}</span>`);
    if (st) st.draw();
  }

  /* Warm to cold, on one scale for every month. */
  const STOPS = [[4, '#0c3f55'], [7, '#0f5365'], [10, '#1e7282'], [13, '#46989f'], [16, '#8cc0bd'], [19, '#dfd3ae'], [22, '#f3c886']];
  const tint = t => { let i = 1; while (i < STOPS.length - 1 && t > STOPS[i][0]) i++; const [a, x] = STOPS[i - 1], [b, y] = STOPS[i]; return blend(x, y, (t - a) / (b - a)); };

  function paint(c, w, h, k) {
    const small = w < 640, m = two('month'), wind = two('wind'), z = one('depth'), top = h * (small ? .27 : .30), foot = h * .955, Y = d => top + d / DEEP * (foot - top);
    const amp = wind === 'gale' ? 6 : wind === 'breeze' ? 2.4 : .7, quick = wind === 'gale' ? 2.1 : 1.2, wave = x => top + Math.sin(x / 46 + k * quick) * amp + Math.sin(x / 19 - k * quick * 1.3) * amp * .4;
    // the fells
    const winter = m < 3 || m > 10; [['#d3e1e1', .20, 2.6, .8], ['#bdd1cf', .13, 4.1, 2.4]].forEach(([col, tall, a, b], i) => { c.fillStyle = col; c.beginPath(); c.moveTo(0, top + 8); for (let x = 0; x <= w + 6; x += 6) { const u = x / w; c.lineTo(x, top - h * tall * (.45 + .32 * Math.sin(u * a * 1.7 + b) + .16 * Math.sin(u * a * 4.3 + b * 2) + .045 * Math.sin(u * a * 11))); } c.lineTo(w, top + 8); c.fill();
      if (winter && !i) { c.save(); c.clip(); const snow = c.createLinearGradient(0, top - h * tall, 0, top - h * tall * .5); snow.addColorStop(0, 'rgba(255,255,255,.95)'); snow.addColorStop(1, 'rgba(255,255,255,0)'); c.fillStyle = snow; c.fillRect(0, 0, w, top); c.restore(); } });
    if (wind === 'still') { const sx = w * (small ? .84 : .80), sy = h * .085; c.fillStyle = '#f0c75e'; c.beginPath(); c.arc(sx, sy, small ? 13 : 19, 0, 7); c.fill(); }
    else { const r = scatter(6), n = wind === 'gale' ? 13 : 4; c.strokeStyle = 'rgba(72,98,106,.45)'; c.lineWidth = 1.4; c.lineCap = 'round'; c.beginPath(); for (let i = 0; i < n; i++) { const l = 40 + r() * 70, x = (r() * (w + 200) + k * (wind === 'gale' ? 260 : 70) * (.7 + r() * .6)) % (w + 200) - 100, y = h * .04 + r() * h * .2; c.moveTo(x, y); c.bezierCurveTo(x + l * .35, y - 5, x + l * .65, y + 5, x + l, y); } c.stroke(); }
    // the water, coloured by its own temperature
    const g = c.createLinearGradient(0, top, 0, foot); for (let i = 0; i <= 40; i++) g.addColorStop(i / 40, tint(temp(i / 40 * DEEP)));
    c.fillStyle = g; c.beginPath(); c.moveTo(0, h); for (let x = 0; x <= w + 5; x += 5) c.lineTo(x, wave(x)); c.lineTo(w, h); c.fill();
    // light coming down through the top, and the last of it
    c.save(); c.clip(); if (!winter) { const r = scatter(12); for (let i = 0; i < 9; i++) { const x = r() * w, b = 14 + r() * 40, l = Y(4 + r() * 5); const lg = c.createLinearGradient(0, top, 0, l); lg.addColorStop(0, 'rgba(255,255,255,.16)'); lg.addColorStop(1, 'rgba(255,255,255,0)'); c.fillStyle = lg; c.beginPath(); c.moveTo(x, top - 8); c.lineTo(x + b, top - 8); c.lineTo(x + b * 1.7 - 34, l); c.lineTo(x - 34, l); c.fill(); } }
    // the shore, sloping away on the left
    const bed = x => { const u = clamp(x / (w * (small ? .17 : .27)), 0, 1); return top - h * .02 + Math.pow(u, 1.5) * (h * 1.02 - top); }; c.fillStyle = '#8f8570'; c.beginPath(); c.moveTo(0, h); for (let x = 0; x <= w * .3; x += 5) c.lineTo(x, bed(x)); c.lineTo(w * .3, h + 20); c.fill(); const sh = c.createLinearGradient(0, top, 0, foot); sh.addColorStop(0, 'rgba(11,67,75,0)'); sh.addColorStop(1, 'rgba(11,67,75,.9)'); c.fillStyle = sh; c.beginPath(); c.moveTo(0, h); for (let x = 0; x <= w * .3; x += 5) c.lineTo(x, bed(x)); c.lineTo(w * .3, h + 20); c.fill();
    // what the wind stirs: slow turning marks, as deep as it reaches
    const reach = [40, 40, 40, 8, 6, 7, 8, 10, 13, 18, 27, 40][m] + (wind === 'gale' ? 3 : 0), stir = wind === 'still' ? .7 : Math.min(DEEP, reach), r2 = scatter(23); c.strokeStyle = 'rgba(255,255,255,.34)'; c.lineWidth = 1.3; c.beginPath(); for (let i = 0; i < (small ? 12 : 26); i++) { const x = w * .12 + r2() * w * .88, y = Y(r2() * stir * .82 + stir * .09), rad = Math.min(4 + r2() * 9, (Y(stir) - top) * .3), a = r2() * 6 + k * quick * (wind === 'gale' ? 1.3 : .55); c.moveTo(x + Math.cos(a) * rad * 1.8, y + Math.sin(a) * rad); c.ellipse(x, y, rad * 1.8, rad, 0, a, a + 2.2); } c.stroke();
    const fade = c.createLinearGradient(0, h * .88, 0, h); fade.addColorStop(0, 'rgba(11,67,75,0)'); fade.addColorStop(1, '#0b434b'); c.fillStyle = fade; c.fillRect(0, h * .88, w, h * .12 + 1); c.restore();
    c.strokeStyle = 'rgba(255,255,255,.9)'; c.lineWidth = 1.6; c.beginPath(); for (let x = 0; x <= w + 5; x += 5) x ? c.lineTo(x, wave(x)) : c.moveTo(x, wave(x)); c.stroke();
    // depths, down the right edge
    for (const d of [5, 10, 15]) { c.strokeStyle = 'rgba(255,255,255,.28)'; c.lineWidth = 1; c.beginPath(); c.moveTo(w * (small ? .20 : .28), Y(d)); c.lineTo(w - (small ? 46 : 62), Y(d)); c.stroke(); word(c, d + ' m', w - (small ? 12 : 32), Y(d), { align: 'right', fill: '#fff', size: 13, edge: 'rgba(7,48,58,.72)' }); }
    // the swimmer: to scale, 1.7 m from head to foot
    const per = Y(1) - Y(0), sx = w * (small ? .36 : .43), sy = wave(sx), sway = Math.sin(k * 2.2) * .12; c.strokeStyle = '#07303a'; c.fillStyle = '#07303a'; c.lineCap = 'round'; c.lineJoin = 'round'; const u = per * 1.7 / 10;
    c.lineWidth = u * 1.9; c.beginPath(); c.moveTo(sx, sy + u * 1.1); c.lineTo(sx + u * .2, sy + u * 4.2); c.stroke(); c.lineWidth = u * 1.0; c.beginPath(); c.moveTo(sx, sy + u * 1); c.lineTo(sx - u * 3, sy + u * (1.5 + sway * 3)); c.moveTo(sx, sy + u * 1); c.lineTo(sx + u * 3, sy + u * (1.5 - sway * 3)); c.moveTo(sx + u * .2, sy + u * 4.2); c.lineTo(sx - u * (.7 + sway * 4), sy + u * 6.4); c.lineTo(sx - u * (.4 + sway * 6), sy + u * 8.6); c.moveTo(sx + u * .2, sy + u * 4.2); c.lineTo(sx + u * (1.1 - sway * 4), sy + u * 6.4); c.lineTo(sx + u * (.8 - sway * 6), sy + u * 8.6); c.stroke();
    c.beginPath(); c.arc(sx, sy - u * .8, u * 1.15, 0, 7); c.fill(); c.fillStyle = '#fff'; c.beginPath(); c.arc(sx, sy - u * 1, u * 1.18, Math.PI, 0); c.fill();
    const feet = temp(FEET), head = temp(0); word(c, deg(head), sx - u * 4.4, sy - 13, { align: 'right', size: small ? 14 : 16, weight: 650 }); if (Math.round(head) !== Math.round(feet)) word(c, `${deg(feet)} at the feet`, sx - u * 2.4, Y(FEET) + 5, { align: 'right', size: 13, fill: '#07303a', edge: 'rgba(255,255,255,.45)' });
    // the thermometer on its line
    const tx = w * (small ? .60 : .62), ty = Y(z), by = wave(tx); canv.x = tx; canv.y = ty; canv.top = top; canv.foot = foot; c.strokeStyle = '#fff'; c.lineWidth = 1.6; c.beginPath(); c.moveTo(tx, by); c.lineTo(tx, ty); c.stroke();
    c.fillStyle = '#fff'; c.beginPath(); c.arc(tx, by - 2, small ? 6 : 7, 0, 7); c.fill(); c.strokeStyle = '#07303a'; c.lineWidth = 1.5; c.stroke();
    c.fillStyle = '#fff'; c.beginPath(); c.arc(tx, ty, 11, 0, 7); c.fill(); c.strokeStyle = '#07303a'; c.lineWidth = 2; c.stroke(); c.fillStyle = tint(temp(z)); c.beginPath(); c.arc(tx, ty, 6, 0, 7); c.fill();
    const label = `${num(temp(z), 0)}°`; c.font = '650 22px Figtree, system-ui, sans-serif'; const lw = c.measureText(label).width + 22, ly = Math.max(ty, top + 20); c.fillStyle = '#fff'; c.beginPath(); c.roundRect(tx + 19, ly - 18, lw, 36, 8); c.fill(); word(c, label, tx + 30, ly + 1, { size: 22, weight: 650 });
  }

  const pick = e => { const r = canvas.getBoundingClientRect(), z = clamp(Math.round((e.clientY - r.top - canv.top) / (canv.foot - canv.top) * DEEP * 2) / 2, 0, DEEP); setRange($('#depth'), z); change(); };
  let held = false; canvas.style.cursor = 'ns-resize';
  // A finger has to start on the thermometer, so that the page can still be scrolled from anywhere else on the drawing.
  const near = e => { const r = canvas.getBoundingClientRect(); return Math.hypot(e.clientX - r.left - canv.x, e.clientY - r.top - canv.y) < 34; };
  canvas.addEventListener('touchstart', e => { if (near(e.touches[0])) { held = true; e.preventDefault(); } }, { passive: false }); canvas.addEventListener('touchmove', e => { if (held) { e.preventDefault(); pick(e.touches[0]); } }, { passive: false }); canvas.addEventListener('touchend', () => { held = false; });
  canvas.addEventListener('pointerdown', e => { if (e.pointerType === 'mouse') { canvas.setPointerCapture(e.pointerId); pick(e); } }); canvas.addEventListener('pointermove', e => { if (e.pointerType === 'mouse' && e.buttons) pick(e); });

  st = null; const T0 = M.lake({ month: 6, wind: 'breeze' }); temp = T0; const b = $('#play'), words = ['Move the water', 'Hold it still']; st = stage(canvas, paint);
  const go = on => { button(b, on, words); if (on) st.start(dt => { if (f < 1) f = Math.min(1, f + dt / .9); }); else { f = 1; if (to) temp = to; st.stop(); } };
  b.addEventListener('click', () => go(!st.running)); change(true); go(!still.matches);
})();
