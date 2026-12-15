// "Put SwimSignal on your website" (widget.html): pick a place and the colours, see the card in a frame, copy the code.
// The card is embed.html (embed.js); this page only makes its address and the iframe around it. Nothing is stored or
// sent: the choice is kept after the # in the page's own address, so a link to the page opens on it.
//
// A plain script; Node requires it for the tests (tests/site_widget.test.cjs), which call snippet and the rest.
const Widget = (() => {
  const PAGE_ID = /^[A-Za-z0-9_-]+$/;   // a place with a page of its own; embed.js and build_site.py use the same rule
  const THEMES = ['light', 'dark', 'auto'];
  // The frame's height. A frame cannot grow to fit what is in it without a script on the host's page, which the card
  // does without, so the code asks for a height. HEIGHT is the tallest card measured over every place at 320 px wide,
  // rounded up to 20 px (1,128 px on 14 December 2026; docs/DESIGN.md, "The widget and its page"; About says the same,
  // a test holds them equal). For a chosen place the code asks for less: its own card at 320 px, measured on this
  // page, with ROOM for a day with more to say (a notice, a longer reason), up to HEIGHT. A taller card scrolls inside.
  const HEIGHT = 1140, ROOM = 120, NARROW = 320;
  const heightFor = px => Number.isFinite(px) && px > 0 ? Math.min(HEIGHT, Math.ceil((px + ROOM) / 20) * 20) : HEIGHT;
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

  // The card's address on the site at base (its root, ending in /): the place, then the colours if not light.
  // preview: the builder's own frame, which the card never counts.
  function cardUrl(base, id, theme = 'light', preview = false) {
    if (!PAGE_ID.test(id || '')) throw new Error(`not a place's id: ${id}`);
    const q = [`spot=${id}`];
    if (theme !== 'light' && THEMES.includes(theme)) q.push(`theme=${theme}`);
    if (preview) q.push('preview');
    return `${base}embed.html?${q.join('&')}`;
  }

  // The code to paste: one iframe, no script. Its title names the place for a screen reader, and the frame stays in a
  // 480 px column, the card's own width, however wide the page.
  function snippet(base, place, theme = 'light', height = HEIGHT) {
    return `<iframe src="${esc(cardUrl(base, place.id, theme))}" title="${esc(`Pollution risk forecast for ${place.name}, from SwimSignal`)}" `
      + `width="100%" height="${Number.isInteger(height) && height > 0 && height <= HEIGHT ? height : HEIGHT}" style="border:0; max-width:480px" loading="lazy"></iframe>`;
  }

  // The card for place at NARROW px wide, in a frame off the screen, measured once it is drawn: its height in px, or
  // null if it did not draw in time. Same site, so this page can read the frame.
  function measure(base, id, theme) {
    return new Promise(done => {
      const f = document.createElement('iframe');
      f.setAttribute('aria-hidden', 'true'); f.tabIndex = -1;
      f.style.cssText = `position:absolute; left:-10000px; top:0; width:${NARROW}px; height:400px; border:0; visibility:hidden`;
      let tries = 0;
      const look = () => {
        const doc = f.contentDocument, card = doc && doc.getElementById('card');
        if (card && doc.querySelector('#card .foot')) { const h = Math.ceil(card.getBoundingClientRect().bottom); f.remove(); done(h); return; }
        if (++tries > 100) { f.remove(); done(null); return; }
        setTimeout(look, 50);
      };
      f.addEventListener('load', look);
      f.src = cardUrl(base, id, theme, true);
      document.body.appendChild(f);
    });
  }

  // The places that can have a card, by area then by name, as the select's groups.
  function groups(spots) {
    const by = new Map();
    for (const s of spots || []) {
      if (!s || !PAGE_ID.test(s.id || '') || !s.name) continue;
      const a = s.area || 'Other places';
      if (!by.has(a)) by.set(a, []);
      by.get(a).push({ id: s.id, name: s.name });
    }
    return [...by.entries()].sort((x, y) => x[0].localeCompare(y[0], 'en-GB'))
      .map(([area, list]) => ({ area, places: list.sort((x, y) => x.name.localeCompare(y.name, 'en-GB')) }));
  }

  // What the address after # holds: the place and the colours, or nothing that is not one of them.
  function readHash(hash) {
    const q = new URLSearchParams(String(hash || '').replace(/^#/, ''));
    const id = q.get('spot'), theme = q.get('theme');
    return { id: PAGE_ID.test(id || '') ? id : '', theme: THEMES.includes(theme) ? theme : 'light' };
  }
  const writeHash = (id, theme) => `#spot=${encodeURIComponent(id)}${theme === 'light' ? '' : `&theme=${theme}`}`;

  // ------------------------------------------------------------------------------------------------ the page
  async function start() {
    const sel = document.getElementById('place'), code = document.getElementById('code'), copy = document.getElementById('copy');
    const said = document.getElementById('copy-said'), frame = document.getElementById('preview'), stage = document.getElementById('stage');
    const base = new URL('./', location.href).href, heightSaid = document.getElementById('height-said');
    heightSaid.textContent = String(HEIGHT);
    stage.style.setProperty('--h', `${HEIGHT}px`);
    let list;
    try {
      const res = await fetch('data/spots-lite.json', { cache: 'no-cache' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      list = groups((await res.json()).spots);
    } catch (e) {
      sel.innerHTML = '<option value="">The places could not be loaded</option>';
      code.value = 'The places could not be loaded. Try again later, or copy the code on the About page.';
      return;
    }
    const places = new Map(list.flatMap(g => g.places.map(p => [p.id, p])));
    sel.innerHTML = '<option value="">Choose a place</option>' + list.map(g => `<optgroup label="${esc(g.area)}">`
      + g.places.map(p => `<option value="${esc(p.id)}">${esc(p.name)}</option>`).join('') + '</optgroup>').join('');
    sel.disabled = false;
    const theme = () => (document.querySelector('input[name="theme"]:checked') || {}).value || 'light';
    const first = readHash(location.hash);
    if (places.has(first.id)) sel.value = first.id;
    const radio = document.querySelector(`input[name="theme"][value="${first.theme}"]`);
    if (radio) radio.checked = true;

    let shown = '', sized = new Map(), turn = 0;
    const draw = async () => {
      const p = places.get(sel.value), t = theme(), mine = ++turn;
      stage.classList.toggle('dark', t === 'dark' && !!p);   // with no card, the line on the light backing stays readable
      said.textContent = '';
      stage.classList.toggle('empty', !p);
      if (!p) { code.value = 'Pick a place first.'; copy.disabled = true; frame.removeAttribute('src'); shown = ''; heightSaid.textContent = String(HEIGHT); return; }
      const src = cardUrl(base, p.id, t, true);
      if (src !== shown) { frame.src = src; shown = src; }
      history.replaceState(null, '', writeHash(p.id, t));
      copy.disabled = true;
      code.value = 'Measuring the card…';
      if (!sized.has(p.id)) sized.set(p.id, heightFor(await measure(base, p.id, 'light')));   // the colours do not change its height
      if (mine !== turn) return;   // another place was picked meanwhile
      const h = sized.get(p.id);
      code.value = snippet(base, p, t, h);
      heightSaid.textContent = String(h);
      stage.style.setProperty('--h', `${h}px`);
      copy.disabled = false;
    };
    sel.addEventListener('change', draw);
    document.querySelectorAll('input[name="theme"]').forEach(r => r.addEventListener('change', draw));
    copy.addEventListener('click', async () => {
      try { await navigator.clipboard.writeText(code.value); said.textContent = 'Copied. Paste it into your page.'; }
      catch (e) { code.focus(); code.select(); said.textContent = 'Press Ctrl+C, or Cmd+C on a Mac, to copy it.'; }
    });
    draw();
  }

  return { cardUrl, snippet, heightFor, groups, readHash, writeHash, start, HEIGHT, ROOM, THEMES };
})();

if (typeof module === 'object' && module.exports) module.exports = Widget;
else Widget.start();
