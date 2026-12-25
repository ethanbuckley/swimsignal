// "Put SwimSignal on your website" (widget.html): pick a river or lake spot, or a beach, and the colours, see the card
// in a frame, copy the code. The card is embed.html (embed.js; a beach's, embed-beach.js); this page only makes its address and the iframe around it. Nothing is stored or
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
  // A beach's card has its own ceiling, measured the same way (docs/DESIGN.md, "A beach's card").
  const BEACH_HEIGHT = 1340;
  const ceiling = kind => kind === 'beach' ? BEACH_HEIGHT : HEIGHT;
  const heightFor = (px, kind = 'spot') => Number.isFinite(px) && px > 0 ? Math.min(ceiling(kind), Math.ceil((px + ROOM) / 20) * 20) : ceiling(kind);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

  // The card's address on the site at base (its root, ending in /): the place, then the colours if not light.
  // preview: the builder's own frame, which the card never counts.
  function cardUrl(base, id, theme = 'light', preview = false, kind = 'spot') {
    if (!PAGE_ID.test(id || '')) throw new Error(`not a place's id: ${id}`);
    const q = [`${kind === 'beach' ? 'beach' : 'spot'}=${id}`];
    if (theme !== 'light' && THEMES.includes(theme)) q.push(`theme=${theme}`);
    if (preview) q.push('preview');
    return `${base}embed.html?${q.join('&')}`;
  }

  // The code to paste: one iframe, no script. Its title names the place for a screen reader, and the frame stays in a
  // 480 px column, the card's own width, however wide the page.
  function snippet(base, place, theme = 'light', height, kind = 'spot') {
    const max = ceiling(kind);
    const title = kind === 'beach' ? `Beach conditions at ${place.name}, from SwimSignal. No pollution forecast` : `Pollution risk forecast for ${place.name}, from SwimSignal`;
    return `<iframe src="${esc(cardUrl(base, place.id, theme, false, kind))}" title="${esc(title)}" `
      + `width="100%" height="${Number.isInteger(height) && height > 0 && height <= max ? height : max}" style="border:0; max-width:480px" loading="lazy"></iframe>`;
  }

  // The card for place at NARROW px wide, in a frame off the screen, measured once it is drawn: its height in px, or
  // null if it did not draw in time. Same site, so this page can read the frame.
  function measure(base, id, theme, kind) {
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
      f.src = cardUrl(base, id, theme, true, kind);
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

  // The beaches, by country and stretch of coast, as the build lists them (beach-card/index.json).
  const beachGroups = doc => ((doc && doc.groups) || []).map(g => ({ area: g.area, places: (g.places || []).filter(p => p && PAGE_ID.test(p.id || '') && p.name) })).filter(g => g.places.length);

  // The places whose name (or whose group's) holds every word typed. The chosen one always stays listed.
  function matching(list, typed, keep = '') {
    const words = String(typed || '').toLocaleLowerCase('en-GB').split(/\s+/).filter(Boolean);
    return list.map(g => ({ area: g.area, places: g.places.filter(p => p.id === keep || words.every(w => `${p.name} ${g.area}`.toLocaleLowerCase('en-GB').includes(w))) }))
      .filter(g => g.places.length);
  }

  // What the address after # holds: the place, which kind it is and the colours, or nothing that is not one of them.
  function readHash(hash) {
    const q = new URLSearchParams(String(hash || '').replace(/^#/, ''));
    const kind = q.has('beach') ? 'beach' : 'spot';
    const id = q.get(kind), theme = q.get('theme');
    return { id: PAGE_ID.test(id || '') ? id : '', theme: THEMES.includes(theme) ? theme : 'light', ...(kind === 'beach' ? { kind } : {}) };
  }
  const writeHash = (id, theme, kind = 'spot') => `#${kind}=${encodeURIComponent(id)}${theme === 'light' ? '' : `&theme=${theme}`}`;

  // ------------------------------------------------------------------------------------------------ the page
  async function start() {
    const sel = document.getElementById('place'), code = document.getElementById('code'), copy = document.getElementById('copy');
    const said = document.getElementById('copy-said'), frame = document.getElementById('preview'), stage = document.getElementById('stage');
    const find = document.getElementById('find'), label = document.getElementById('place-label');
    const base = new URL('./', location.href).href, heightSaid = document.getElementById('height-said');
    const checked = name => (document.querySelector(`input[name="${name}"]:checked`) || {}).value;
    const theme = () => checked('theme') || 'light', kind = () => checked('kind') === 'beach' ? 'beach' : 'spot';
    const first = readHash(location.hash);
    for (const [name, value] of [['theme', first.theme], ['kind', first.kind || 'spot']]) {
      const radio = document.querySelector(`input[name="${name}"][value="${value}"]`);
      if (radio) radio.checked = true;
    }

    const lists = {};   // each kind's groups, fetched once
    const load = async k => {
      if (!lists[k]) {
        const res = await fetch(k === 'beach' ? 'beach-card/index.json' : 'data/spots-lite.json', { cache: 'no-cache' });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const doc = await res.json();
        lists[k] = k === 'beach' ? beachGroups(doc) : groups(doc.spots);
      }
      return lists[k];
    };
    const places = () => new Map((lists[kind()] || []).flatMap(g => g.places.map(p => [p.id, p])));
    const fill = id => {
      const list = matching(lists[kind()] || [], find.value, id), n = list.reduce((t, g) => t + g.places.length, 0);
      sel.innerHTML = `<option value="">${n ? (kind() === 'beach' ? 'Choose a beach' : 'Choose a place') : 'Nothing by that name'}</option>`
        + list.map(g => `<optgroup label="${esc(g.area)}">` + g.places.map(p => `<option value="${esc(p.id)}">${esc(p.name)}</option>`).join('') + '</optgroup>').join('');
      sel.value = places().has(id) ? id : '';
    };

    let shown = '', turn = 0;
    const sized = new Map();
    const draw = async () => {
      const k = kind(), p = places().get(sel.value), t = theme(), mine = ++turn;
      stage.classList.toggle('dark', t === 'dark' && !!p);   // with no card, the line on the light backing stays readable
      said.textContent = '';
      stage.classList.toggle('empty', !p);
      if (!p) { code.value = 'Pick a place first.'; copy.disabled = true; frame.removeAttribute('src'); shown = ''; heightSaid.textContent = String(ceiling(k)); return; }
      const src = cardUrl(base, p.id, t, true, k);
      if (src !== shown) { frame.src = src; shown = src; }
      history.replaceState(null, '', writeHash(p.id, t, k));
      copy.disabled = true;
      code.value = 'Measuring the card…';
      const key = `${k} ${p.id}`;
      if (!sized.has(key)) sized.set(key, heightFor(await measure(base, p.id, 'light', k), k));   // the colours do not change its height
      if (mine !== turn) return;   // another place was picked meanwhile
      const h = sized.get(key);
      code.value = snippet(base, p, t, h, k);
      heightSaid.textContent = String(h);
      stage.style.setProperty('--h', `${h}px`);
      copy.disabled = false;
    };

    // Show a kind's list, with id chosen if it is one of them.
    const show = async id => {
      const k = kind();
      label.textContent = k === 'beach' ? 'Beach' : 'Place';
      stage.style.setProperty('--h', `${ceiling(k)}px`);
      sel.disabled = find.disabled = true;
      sel.innerHTML = '<option value="">Loading the places…</option>';
      try { await load(k); }
      catch (e) {
        if (k !== kind()) return;
        sel.innerHTML = '<option value="">The places could not be loaded</option>';
        stage.classList.add('empty'); copy.disabled = true;
        code.value = 'The places could not be loaded. Try again later.';
        return;
      }
      if (k !== kind()) return;   // the other kind was picked meanwhile
      sel.disabled = find.disabled = false;
      fill(id);
      draw();
    };

    sel.addEventListener('change', draw);
    find.addEventListener('input', () => fill(sel.value));
    document.querySelectorAll('input[name="theme"]').forEach(r => r.addEventListener('change', draw));
    document.querySelectorAll('input[name="kind"]').forEach(r => r.addEventListener('change', () => { find.value = ''; show(''); }));
    copy.addEventListener('click', async () => {
      try { await navigator.clipboard.writeText(code.value); said.textContent = 'Copied. Paste it into your page.'; }
      catch (e) { code.focus(); code.select(); said.textContent = 'Press Ctrl+C, or Cmd+C on a Mac, to copy it.'; }
    });
    await show(first.id);
  }

  return { cardUrl, snippet, heightFor, groups, beachGroups, matching, readHash, writeHash, start, HEIGHT, BEACH_HEIGHT, ROOM, THEMES };
})();

if (typeof module === 'object' && module.exports) module.exports = Widget;
else Widget.start();
