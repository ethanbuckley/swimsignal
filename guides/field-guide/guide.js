/* What the three pages share: a canvas that fits the window, a clock that can be stopped, the settings, the graph. */
(function () {
  'use strict';
  const still = matchMedia('(prefers-reduced-motion: reduce)');
  const $ = (q, el = document) => el.querySelector(q), $$ = (q, el = document) => [...el.querySelectorAll(q)];
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), mix = (a, b, f) => a + (b - a) * f;
  const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const blend = (a, b, f) => { const x = rgb(a), y = rgb(b); return '#' + x.map((v, i) => Math.round(mix(v, y[i], clamp(f, 0, 1))).toString(16).padStart(2, '0')).join(''); };
  // The same scatter every time, so that a drawing does not jump when a setting changes.
  const scatter = seed => () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };

  /* A drawing. paint(ctx, w, h, clock) is called when asked, and each frame while it runs and can be seen. */
  function stage(canvas, paint) {
    const ctx = canvas.getContext('2d'); let w = 0, h = 0, clock = 0, last = 0, id = 0, seen = true, run = false, tick = null;
    const fit = () => { const r = canvas.getBoundingClientRect(), d = Math.min(2, devicePixelRatio || 1); w = r.width; h = r.height;
      const W = Math.round(w * d), H = Math.round(h * d); if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; } ctx.setTransform(d, 0, 0, d, 0, 0); draw(); };
    const draw = () => { if (w) { ctx.clearRect(0, 0, w, h); paint(ctx, w, h, clock); } };
    const frame = now => { id = 0; if (!run || !seen) return; const dt = Math.min(.05, (now - last) / 1000); last = now; clock += dt; if (tick) tick(dt); draw(); if (run) id = requestAnimationFrame(frame); };
    const wake = () => { if (run && seen && !id) { last = performance.now(); id = requestAnimationFrame(frame); } };
    new ResizeObserver(fit).observe(canvas); new IntersectionObserver(e => { seen = e[e.length - 1].isIntersecting; wake(); }).observe(canvas);
    if (document.fonts) document.fonts.ready.then(draw);
    return { draw, get running() { return run; }, start(fn) { tick = fn || null; run = true; wake(); }, stop() { run = false; draw(); } };
  }

  /* The settings of a page: read(name), and what to do when one moves (moving) or is let go (moved). */
  function settings(form, moving, moved) {
    const paint = r => r.style.setProperty('--at', (r.value - r.min) / (r.max - r.min) * 100 + '%');
    $$('input[type=range]', form).forEach(paint); form.addEventListener('submit', e => e.preventDefault());
    form.addEventListener('input', e => { if (e.target.type === 'range') { paint(e.target); moving(); } });
    form.addEventListener('change', () => moved());
    return name => { const c = $$(`[name=${name}]`, form); return c[0].type === 'radio' ? c.find(x => x.checked).value : +c[0].value; };
  }
  const setRange = (r, v) => { r.value = v; r.style.setProperty('--at', (r.value - r.min) / (r.max - r.min) * 100 + '%'); };

  const ICON = { play: '<svg viewBox="0 0 14 14" aria-hidden="true"><path d="M2.5 1v12l10-6z"/></svg>', stop: '<svg viewBox="0 0 14 14" aria-hidden="true"><path d="M2 1h3.6v12H2zM8.4 1H12v12H8.4z"/></svg>' };
  const button = (b, on, words) => { b.innerHTML = (on ? ICON.stop : ICON.play) + (on ? words[1] : words[0]); };

  /* A page whose picture runs through some hours. o: {canvas, paint, graph, slider, button, span, seconds, say, best} */
  function hours(o) {
    let t = o.best(); const words = ['Play', 'Pause'];
    const st = stage(o.canvas, (c, w, h, k) => o.paint(c, w, h, k, t));
    const show = () => { setRange(o.slider, t); o.slider.setAttribute('aria-valuetext', o.say(t)); o.graph.at(t); if (!st.running) st.draw(); };
    const pause = () => { st.stop(); button(o.button, false, words); };
    const play = (from) => { if (from !== undefined) t = from; else if (t >= o.span - .01) t = 0; button(o.button, true, words);
      st.start(dt => { t = Math.min(o.span, t + dt * o.span / o.seconds); show(); if (t >= o.span) { pause(); show(); } }); };
    o.button.addEventListener('click', () => st.running ? pause() : play());
    o.slider.addEventListener('input', e => { e.stopPropagation(); pause(); t = +o.slider.value; show(); });
    o.slider.addEventListener('change', e => e.stopPropagation());
    o.graph.pick(v => { pause(); t = clamp(Math.round(v / +o.slider.step) * +o.slider.step, 0, o.span); show(); });
    button(o.button, false, words); show();
    // It plays once by itself, when most of it can be seen, unless the reader has asked for less movement.
    if (!still.matches) { const io = new IntersectionObserver(e => { if (e.some(x => x.isIntersecting)) { io.disconnect(); if (!o.touched()) play(0); } }, { threshold: .6 }); io.observe(o.canvas); }
    return { best() { pause(); t = o.best(); show(); }, again() { if (still.matches) { t = o.best(); show(); } else play(0); } };
  }

  /* A graph over hours: rain hanging from the top, a line, the line before it, a limit. */
  const NS = 'http://www.w3.org/2000/svg';
  const el = (n, a, to, text) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (text !== undefined) e.textContent = text; if (to) to.append(e); return e; };
  function graph(svg, span) {
    let w = 0, h = 230, d = null, t = 0, cb = null; const L = 0, B = 22, T = 14, TH = 12;       // TH: half the slider's thumb, so the thumb stands under the line
    const X = v => TH + v / span * (w - 2 * TH), Y = v => h - B - v / d.max * (h - B - T - 34);
    const path = a => a.map((p, i) => (i ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1)).join('');
    function draw() {
      w = svg.clientWidth; if (!w || !d) return; svg.setAttribute('viewBox', `0 0 ${w} ${h}`); svg.replaceChildren();
      for (let x = 0; x <= span; x += span > 24 ? 6 : 3) { el('line', { x1: X(x), x2: X(x), y1: T, y2: h - B, stroke: 'rgba(214,240,240,.1)' }, svg); el('text', { x: X(x), y: h - 5, 'text-anchor': x === 0 ? 'start' : x === span ? 'end' : 'middle' }, svg, x === 0 ? (w < 480 ? 'Start' : 'Rain starts') : x + ' h'); }
      const most = d.rainMax; d.rain.forEach(([a, b, v]) => { if (v > 0) el('rect', { x: X(a) + 1, width: Math.max(1, X(b) - X(a) - 2), y: T, height: Math.max(2, 34 * v / most), fill: '#7db4d8' }, svg); });
      el('line', { x1: X(0), x2: X(span), y1: T, y2: T, stroke: 'rgba(214,240,240,.3)' }, svg);
      if (d.rainWord && d.rainEnd > 0) el('text', { x: Math.min(X(d.rainEnd) + 6, w - 60), y: T + 13 }, svg, d.rainWord);
      if (d.above) { const p = d.line.map(p => [p[0], Math.max(p[1], d.limit)]); el('path', { d: path(p) + `L${X(span)} ${Y(d.limit)}L${X(0)} ${Y(d.limit)}Z`, fill: '#c79a5b' }, svg); }
      if (d.limit && d.limit <= d.max) { el('line', { x1: X(0), x2: X(span), y1: Y(d.limit), y2: Y(d.limit), stroke: '#f2f9f8', 'stroke-dasharray': '2 4', opacity: .75 }, svg); el('text', { x: X(span), y: Y(d.limit) - 7, 'text-anchor': 'end' }, svg, d.limitWord); }
      if (d.ghost) el('path', { d: path(d.ghost), fill: 'none', stroke: '#a9cacc', 'stroke-width': 1.75, 'stroke-dasharray': '5 5', opacity: .8 }, svg);
      if (!d.above) el('path', { d: path(d.line) + `L${X(span)} ${Y(0)}L${X(0)} ${Y(0)}Z`, fill: 'rgba(141,201,238,.16)' }, svg);
      el('path', { d: path(d.line), fill: 'none', stroke: '#8dc9ee', 'stroke-width': 2.5, 'stroke-linejoin': 'round' }, svg);
      el('line', { x1: X(0), x2: X(span), y1: Y(0), y2: Y(0), stroke: 'rgba(214,240,240,.3)' }, svg);
      cur = el('g', {}, svg); at(t);
    }
    let cur = null;
    function at(v) { t = v; if (!cur || !d) return; cur.replaceChildren(); const i = clamp(Math.round(t / span * (d.line.length - 1)), 0, d.line.length - 1), y = d.line[i][1], x = X(t);
      el('line', { x1: x, x2: x, y1: T, y2: h - B, stroke: '#fff', 'stroke-width': 1 }, cur); el('circle', { cx: x, cy: Y(y), r: 5.5, fill: '#fff', stroke: '#07303a', 'stroke-width': 2 }, cur);
      const right = x > w - 120; el('text', { x: x + (right ? -10 : 10), y: clamp(Y(y) - 11, T + 50, h - B - 8), 'text-anchor': right ? 'end' : 'start', class: 'on', style: 'paint-order:stroke;stroke:#0a3f47;stroke-width:4px' }, cur, d.fmt(y)); }
    const from = e => { const r = svg.getBoundingClientRect(); cb && cb((e.clientX - r.left - TH) / (w - 2 * TH) * span); };
    svg.addEventListener('pointerdown', e => { from(e); if (e.pointerType === 'mouse') svg.setPointerCapture(e.pointerId); }); svg.addEventListener('pointermove', e => { if (e.pointerType === 'mouse' && e.buttons || e.pointerType !== 'mouse' && e.pressure > 0) from(e); });
    svg.style.touchAction = 'pan-y'; new ResizeObserver(draw).observe(svg);
    return { set(v) { d = v; draw(); }, at, pick(fn) { cb = fn; } };
  }

  /* Rain across a drawing: slanted strokes, few and fine. */
  function rain(c, w, top, floor, k, amount, seed = 7) {
    if (amount <= 0) return; const r = scatter(seed), n = Math.round(w / 1000 * (60 + 230 * amount)); c.lineWidth = 1.3; c.strokeStyle = 'rgba(79,136,176,.62)'; c.beginPath();
    for (let i = 0; i < n; i++) { const x = r() * (w + 60) - 20, l = 9 + r() * 12, v = 330 + r() * 190, f = floor(x), y = top + ((r() * 900 + k * v) % Math.max(20, f - top + l)) - l; if (y + l < f && y > top - l) { c.moveTo(x - y * .12, Math.max(top, y)); c.lineTo(x - (y + l) * .12, y + l); } }
    c.stroke();
    // it thins out towards the top of the drawing, so that it does not start at an edge
    c.save(); c.globalCompositeOperation = 'destination-out'; const g = c.createLinearGradient(0, top, 0, top + 90); g.addColorStop(0, '#000'); g.addColorStop(1, 'rgba(0,0,0,0)'); c.fillStyle = g; c.fillRect(0, top, w, 90); c.restore();
  }
  // Words on a drawing, with a thin edge of the ground behind them so that they can be read over anything.
  function word(c, s, x, y, o = {}) { c.font = `${o.weight || 600} ${o.size || 13}px Figtree, system-ui, sans-serif`; c.textAlign = o.align || 'left'; c.textBaseline = 'middle'; c.lineJoin = 'round'; if (o.edge) { c.strokeStyle = o.edge; c.lineWidth = 4; c.strokeText(s, x, y); } c.fillStyle = o.fill || '#0c2a30'; c.fillText(s, x, y); }

  const num = (v, d = 0) => v.toLocaleString('en-GB', { minimumFractionDigits: d, maximumFractionDigits: d });
  const later = (fn, ms) => { let id; return (...a) => { clearTimeout(id); id = setTimeout(() => fn(...a), ms); }; };
  window.G = { $, $$, clamp, mix, blend, scatter, stage, settings, setRange, hours, graph, rain, word, num, later, still, button, el };
})();
