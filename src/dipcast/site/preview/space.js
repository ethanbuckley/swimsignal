// A lake's year from space on its place's page (docs/LAKE-SPACE-2026-12.md; scripts/lake_year.py, behind
// DIPCAST_LAKE_SPACE): one wide Sentinel-2 picture a month and the newest with the lake clear, all of one frame, with
// this place ringed. They are pictures of days: the section says nothing about the water, and a day without one is not
// read as anything.
//   LakeSpace.slot(spot) -> html, or '' where the build gave none     LakeSpace.mount(root, spot)
const LakeSpace = (() => {
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const noon = iso => new Date(`${iso}T12:00:00`);
  const said = (iso, o) => noon(iso).toLocaleDateString('en-GB', o);
  const long = iso => said(iso, { day: 'numeric', month: 'long', year: 'numeric' });
  const day = iso => said(iso, { day: 'numeric', month: 'long' });
  const DATE = /^\d{4}-\d{2}-\d{2}$/, FILE = /^[A-Za-z0-9_.-]+\.webp$/, PATH = /^satyear\/[A-Za-z0-9_-]+\.json$/;
  const ago = (iso, today) => { const n = Math.round((noon(today) - noon(iso)) / 864e5);
    return n <= 0 ? 'today' : n === 1 ? 'yesterday' : n < 61 ? `${n} days ago` : `${Math.round(n / 30.4)} months ago`; };

  // The file as the page uses it: only what has a date and a well-formed name, oldest first. null if nothing is left.
  // The picture shown first: of those from the last 60 days, the one with most of the frame clear of cloud (the newest
  // of any within a hair of each other). With none that recent, the newest.
  function lead(frames, today) {
    const near = frames.map((f, i) => [i, f.clear || 0]).filter(([i]) => (noon(today) - noon(frames[i].date)) / 864e5 <= 60);
    const best = Math.max(...near.map(x => x[1]));
    return near.length ? near.filter(x => x[1] >= best - .03).pop()[0] : frames.length - 1;
  }
  function read(doc, id, today) {
    const frames = ((doc || {}).frames || []).filter(f => f && DATE.test(f.date) && FILE.test(f.img) && FILE.test(f.thumb) && f.w > 0 && f.h > 0)
      .sort((a, b) => a.date.localeCompare(b.date));
    if (!frames.length) return null;
    const m = ((doc.spots || {})[id] || null);
    return { frames, lead: today ? lead(frames, today) : frames.length - 1, mark: Array.isArray(m) && m.every(v => v >= 0 && v <= 1) ? m : null,
      since: Number.isInteger(doc.passes_since) ? doc.passes_since : null };
  }
  // What the line under the picture says. The newest picture says how long the lake has been hidden; an older one says
  // that it is older, and why it came first if it did. Neither says why in more words than the read knows.
  function status(data, k) {
    const newest = data.frames[data.frames.length - 1];
    if (k < data.frames.length - 1 && k === data.lead) return `The clearest recent picture. The newest clear view of the lake is from ${day(newest.date)}.`;
    if (k < data.frames.length - 1) return `An older picture. The newest clear one is from ${day(newest.date)}.`;
    if (data.since === null) return 'The newest clear picture we hold.';
    if (data.since === 0) return 'The newest clear picture. The satellite has not passed since.';
    return `The newest clear picture. The satellite has passed on ${data.since} ${data.since === 1 ? 'day' : 'days'} since, with no clear view of the lake.`;
  }
  const HOW = 'Sentinel-2 satellites pass over most days of the week here, and cloud hides the lake on most of them. We keep one picture a month, where the lake was clear and most of the land round it was too, and the newest picture with the lake clear. The one shown first is the clearest from the last two months. A month with no such picture is left out. The colours are lightened so that dull winter days can be seen. Colour in a picture is not a test of the water: it cannot show sewage, bacteria or algae, or say whether it is safe to swim.';

  const slot = s => s && s.kind === 'lake' && PATH.test(s.lake_space || '') ? `<section class="ls" data-ls="${esc(s.lake_space)}" aria-labelledby="ls-h">
      <h2 id="ls-h">From space</h2>
      <div class="ls-body"><p class="ls-wait">A year of satellite pictures of this lake.</p></div></section>` : '';

  function draw(el, data, name, today) {
    const base = el.dataset.ls.replace(/[^/]+$/, ''), n = data.frames.length, last = data.frames[n - 1];
    el.querySelector('.ls-body').innerHTML = `<div class="ls-grid">
      <figure class="ls-stage" style="--ar:${last.w}/${last.h}">
        <img class="ls-img ls-under" alt="" decoding="async"><img class="ls-img ls-over" alt="" decoding="async">
        ${data.mark ? '<span class="ls-mark" hidden><i></i><b>This place</b></span>' : ''}
        <figcaption class="ls-when"><b class="ls-date"></b><span class="ls-ago"></span></figcaption>
        <button type="button" class="ls-full" aria-label="See the whole picture, full screen"><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M12 4h4v4M16 4l-5 5M8 16H4v-4M4 16l5-5"/></svg></button>
      </figure>
      <div class="ls-side">
        <p class="ls-status" aria-live="polite"></p>
        ${n > 1 ? `<div class="ls-head"><h3>Through the year</h3><button type="button" class="ls-play" aria-pressed="false">Play</button></div>
        <ul class="ls-strip">${data.frames.map((f, i) => `<li><button type="button" data-i="${i}" aria-pressed="false" aria-label="${esc(long(f.date))}"><img src="${base}${f.thumb}" width="176" height="${Math.round(176 * f.h / f.w)}" alt="" loading="lazy" decoding="async"><span>${esc(said(f.date, { day: 'numeric', month: 'short' }))}</span></button></li>`).join('')}</ul>` : ''}
        <p class="ls-note">Each picture shows one day. None shows whether the water is clean, free of algae or safe to swim in.</p>
        <details class="ls-how"><summary>How we know</summary><p>${HOW}</p></details>
        <p class="ls-credit"></p>
      </div></div>
      <dialog class="ls-dialog" aria-label="The whole satellite picture"><div class="ls-pan"><img alt=""></div><p></p><button type="button" class="ls-close">Close</button><button type="button" class="ls-zoom" aria-pressed="false">Zoom in</button></dialog>`;

    const $ = q => el.querySelector(q), stage = $('.ls-stage'), over = $('.ls-over'), under = $('.ls-under'), mark = $('.ls-mark');
    const strip = $('.ls-strip'), play = $('.ls-play'), dialog = $('.ls-dialog');
    let at = data.lead, timer = null;
    const alt = f => `Satellite picture of ${name} and the land round it, ${long(f.date)}.`;
    // The stage may be narrower than the picture's shape (a phone): the picture then fills it, held so this place stays
    // in view, and the ring goes where the place has landed.
    function place() {
      const f = data.frames[at], cw = stage.clientWidth, ch = stage.clientHeight, z = Math.max(cw / f.w, ch / f.h), iw = f.w * z, ih = f.h * z;
      const [mx, my] = data.mark || [.5, .5], hold = (c, i, m) => Math.min(0, Math.max(c - i, c / 2 - m * i));
      const x = hold(cw, iw, mx), y = hold(ch, ih, my);
      over.style.objectPosition = under.style.objectPosition = `${x}px ${y}px`;
      if (mark) { mark.hidden = false; mark.style.left = `${x + mx * iw}px`; mark.style.top = `${y + my * ih}px`; mark.classList.toggle('flip', x + mx * iw > cw - 110); }
      stage.classList.toggle('low', !!data.mark && y + my * ih > ch * .66);   // the date moves off the ring
    }
    function show(i) {
      at = i; const f = data.frames[i];
      if (over.src) under.src = over.src;
      over.classList.remove('in'); over.onload = () => over.classList.add('in'); over.src = base + f.img; over.alt = alt(f);
      $('.ls-date').textContent = long(f.date); $('.ls-ago').textContent = ago(f.date, today);
      $('.ls-status').textContent = status(data, i);
      $('.ls-credit').textContent = `Contains modified Copernicus Sentinel data ${f.date.slice(0, 4)}.`;
      for (const b of el.querySelectorAll('.ls-strip button')) b.setAttribute('aria-pressed', String(+b.dataset.i === i));
      if (strip) { const b = strip.querySelector(`button[data-i="${i}"]`).parentElement;   // across the strip only: the page does not move
        if (b.offsetLeft < strip.scrollLeft || b.offsetLeft + b.offsetWidth > strip.scrollLeft + strip.clientWidth) strip.scrollLeft = b.offsetLeft - strip.clientWidth / 2; }
      place();
    }
    const stop = () => { if (timer) clearInterval(timer); timer = null; if (play) { play.textContent = 'Play'; play.setAttribute('aria-pressed', 'false'); } };
    if (play) play.addEventListener('click', () => {
      if (timer) return stop();
      play.textContent = 'Pause'; play.setAttribute('aria-pressed', 'true'); show(at === n - 1 || at === data.lead ? 0 : at + 1);
      timer = setInterval(() => { if (!el.isConnected) return stop(); show((at + 1) % n); if (at === n - 1) stop(); }, 1400);
    });
    el.addEventListener('click', e => {
      const b = e.target.closest('.ls-strip button');
      if (b) { stop(); show(+b.dataset.i); }
    });
    const full = dialog.querySelector('img'), zoom = $('.ls-zoom'), pan = $('.ls-pan');
    $('.ls-full').addEventListener('click', () => {
      stop(); const f = data.frames[at];
      full.src = base + f.img; full.alt = alt(f); dialog.querySelector('p').textContent = `${long(f.date)}. Contains modified Copernicus Sentinel data ${f.date.slice(0, 4)}.`;
      pan.classList.remove('big'); zoom.textContent = 'Zoom in'; zoom.setAttribute('aria-pressed', 'false'); dialog.showModal();
    });
    zoom.addEventListener('click', () => {
      const big = pan.classList.toggle('big'); zoom.textContent = big ? 'Zoom out' : 'Zoom in'; zoom.setAttribute('aria-pressed', String(big));
      if (big) { const [mx, my] = data.mark || [.5, .5]; pan.scrollLeft = mx * pan.scrollWidth - pan.clientWidth / 2; pan.scrollTop = my * pan.scrollHeight - pan.clientHeight / 2; }
    });
    $('.ls-close').addEventListener('click', () => dialog.close());
    if ('ResizeObserver' in window) new ResizeObserver(place).observe(stage);
    show(at);
  }

  // The file and the pictures are asked for only when the section is near the screen.
  function mount(root, s, today) {
    const el = root.querySelector('.ls[data-ls]');
    if (!el || el.dataset.ready) return;
    const go = () => {
      el.dataset.ready = '1';
      fetch(el.dataset.ls).then(r => (r.ok ? r.json() : null)).then(doc => {
        const data = read(doc, s.id, today);
        if (!data) return void (el.hidden = true);
        draw(el, data, s.name, today);
      }).catch(() => { el.hidden = true; });
    };
    if (!('IntersectionObserver' in window)) return go();
    const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); go(); } }, { rootMargin: '600px 0px' });
    io.observe(el);
  }
  return { slot, mount, read, lead, status, ago };
})();
if (typeof window !== 'undefined') window.LakeSpace = LakeSpace;
if (typeof module !== 'undefined') module.exports = LakeSpace;
