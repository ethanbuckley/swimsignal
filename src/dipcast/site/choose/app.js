// "Choose where to swim" (choose/): pick a start, a day and your own limits, then read the places nearest first.
// Nothing here ranks a place or says whether to swim. rules.js decides which places are offered and which are not;
// map.js draws them. Everything shown is set as text, never as HTML.
(function () {
'use strict';
const R = window.ChooseRules, { LEVELS, BANDS, REGIONS, NONE } = R, { SwimMap, held, tileUrl } = window.ChooseMap;
const $ = id => document.getElementById(id);
const TYPES = [['all', 'All'], ['river', 'Rivers'], ['lake', 'Lakes'], ['sea', 'Beaches']], PAGE = 12, OLD_MS = 8 * 36e5;
const KINDS = { river: 'River', lake: 'Lake', sea: 'Beach', venue: 'Swimming venue', inland: 'Inland water' }, kindOf = p => KINDS[p.kind] || 'Water';
const wide = matchMedia('(min-width: 860px)'), aside = matchMedia('(max-width: 859px) and (max-height: 500px) and (orientation: landscape)');

const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const btn = (cls, text, on) => { const b = el('button', cls, text); b.type = 'button'; b.addEventListener('click', on); return b; };
const link = (text, url, cls) => { const a = el('a', cls || '', text); a.href = url; if (/^https:/.test(url)) { a.target = '_blank'; a.rel = 'noopener'; } return a; };
const store = { get(k) { try { return JSON.parse(localStorage.getItem('swimchoose.' + k)); } catch (e) { return null; } },
  set(k, v) { try { localStorage.setItem('swimchoose.' + k, JSON.stringify(v)); } catch (e) { /* private browsing: the choice lasts until the page closes */ } } };
const json = u => fetch(u).then(r => { if (!r.ok) throw new Error(u); return r.json(); });
const say = t => { $('said').textContent = t; };
let flashEnd = 0;
function flash(t) { say(t); $('flash').textContent = t; $('flash').hidden = false; clearTimeout(flashEnd); flashEnd = setTimeout(() => { $('flash').hidden = true; }, 4500); }

const noon = day => new Date(`${day}T12:00:00Z`), LONG = new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', weekday: 'long', day: 'numeric', month: 'long' }), SHORT = new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', weekday: 'short', day: 'numeric' });
const CLOCK = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
const longDay = day => LONG.format(noon(day)).replace(',', ''), shortDay = day => SHORT.format(noon(day)).replace(',', '');
const plain = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9 ]/g, '');

// a tap on "Near me" or an area made before the figures arrive is kept, and answered when they do
let early = null;
$('ask').querySelector('.regions').replaceChildren(...REGIONS.map(([n]) => { const b = btn('chip', n, () => {}); b.dataset.early = n; return b; }));
$('ask').addEventListener('click', e => { const b = e.target.closest('[data-early]'); if (b) { early = b.dataset.early; b.setAttribute('aria-busy', 'true'); } });

Promise.all([json('choose/places.json'), json('preview/satellite/index.json').catch(() => ({})), json('preview/towns.json').catch(() => [])]).then(([d, index, towns]) => start(d, index, towns))
  .catch(e => { $('deck').hidden = true; const p = el('p', 'broken', 'The map could not be read. Check the connection and reload the page, or '); p.append(link('open Plan a swim', './?view=plan'), '.'); p.lastElementChild.style.color = '#fff'; document.querySelector('main').append(p); if (window.console) console.error(e); });

// How often Choose is used for the first time and again on a later day: two names to the site's counter, with no place
// and no figure. The date last used stays on the device. countAction's rules (preview/app.js).
function countUse() {
  const url = (document.querySelector('meta[name="swimsignal-actions"]') || {}).content, today = R.ukNow(Date.now()).day, last = store.get('used');
  if (!url || last === today) return;
  try { if (localStorage.getItem('dipcast.count') === 'off') return; } catch (e) { /* no storage */ }
  if (navigator.globalPrivacyControl === true || navigator.doNotTrack === '1' || navigator.webdriver === true || /HeadlessChrome/.test(navigator.userAgent || '')) return;
  store.set('used', today); if (store.get('used') !== today) return;   // nothing can be kept: not counted, rather than counted as new each time
  const body = JSON.stringify({ event: last ? 'finderback' : 'finder' });
  try { if (navigator.sendBeacon && navigator.sendBeacon(url, body)) return; } catch (e) { /* try fetch */ }
  try { fetch(url, { method: 'POST', body, keepalive: true, mode: 'no-cors', credentials: 'omit' }).catch(() => {}); } catch (e) { /* not counted */ }
}

function start(d, index, towns) {
  d.byId = new Map(d.places.map(p => [p.id, p]));
  R.turnTo(d, Date.now());
  const made = Date.parse(d.made), all = R.openDays(d, Date.now());
  if (!all.length) throw new Error('the figures are for days that are over');
  const S = { from: store.get('from'), day: all[0], kind: 'all', limits: { ...NONE, ...store.get('limits') }, shown: PAGE, gaps: false, open: null, sel: null, versus: [] };
  let res = { fit: [], gap: [], off: [] }, quiet = 0;
  // swim hours (d.hours, the build's switch): read after the page is up, which works without them until they are here
  let H = null;
  const swim = (p, day, f = S.limits) => H && R.swimHours(window.PVWindow, p, day, (H[p.id] || {})[day], f, Date.now());
  const rowOf = (p, day) => H && (H[p.id] || {})[day];
  const HOUR = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', hour: 'numeric', hourCycle: 'h12' });
  const hour = t => HOUR.format(t).replace(/\s/g, '').toLowerCase();
  const today = R.ukNow(Date.now()).day, deck = $('deck'), sheet = $('sheet'), hours = day => day === today && R.ukNow(Date.now()).hour >= d.from ? 'until 4pm' : '9am to 4pm';
  const dayName = day => day === today ? 'Today' : (noon(day) - noon(today)) === 864e5 ? 'Tomorrow' : shortDay(day);
  const map = new SwimMap($('map'), d, index, towns, { moved, pick: id => id ? open(id) : close() });

  // ---- the row of choices
  function chips() {
    $('days').replaceChildren(...all.map(day => { const b = btn('chip', dayName(day), () => { S.day = day; run(true); say(`${longDay(day)}, ${hours(day)}`); }); b.setAttribute('aria-pressed', day === S.day); return b; }));
    const n = R.active(S.limits), lim = btn('chip lim' + (n ? ' set' : ''), n ? `Limits, ${n} set` : 'Limits', limits); lim.setAttribute('aria-haspopup', 'dialog');
    $('types').replaceChildren(lim, ...TYPES.map(([k, t]) => { const b = btn('chip', t, () => { S.kind = k; run(true); }); b.setAttribute('aria-pressed', k === S.kind); return b; }));
  }

  // ---- a picture: a photo of the place where the site has one, else the satellite picture of it
  function space(p, w, h) {
    const box = el('div', 'space'); let z = 13, x = 0, y = 0;
    for (; z >= 4; z--) { const n = 2 ** (z - 1), s = Math.sin(p.lat * Math.PI / 180); x = (p.lon + 180) / 360 * n; y = (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * n; if (held(index, z, Math.floor(x), Math.floor(y))) break; }
    const left = x * 512 - w / 2, top = y * 512 - h / 2;
    if (z >= 4) for (let i = Math.floor(left / 512); i * 512 < left + w; i++) for (let j = Math.floor(top / 512); j * 512 < top + h; j++) { if (!held(index, z, i, j)) continue;
      const m = el('img'); m.alt = ''; m.loading = 'lazy'; m.decoding = 'async'; m.src = tileUrl(z, i, j); m.style.left = `${Math.round(i * 512 - left)}px`; m.style.top = `${Math.round(j * 512 - top)}px`; box.append(m); }
    box.append(el('i', 'pin')); return box;
  }
  function picture(p, w, h, large) {
    const f = el('div', 'pic'), e = p.photo; if (!e) { f.append(space(p, w, h)); return f; }
    const m = el('img', 'photo'), small = e[1] && !large; m.alt = ''; m.loading = 'lazy'; m.decoding = 'async'; m.src = small ? `guides/photos/sizes/${encodeURIComponent(e[0].replace(/\.jpe?g$/, ''))}-sm.webp` : `guides/photos/${encodeURIComponent(e[0])}`;
    m.addEventListener('error', () => m.replaceWith(space(p, w, h))); f.append(m); return f;
  }

  // ---- figures in words
  const dot = level => { const i = el('i'); i.style.background = LEVELS[level][1]; return i; };
  function pill(p, s) {
    const b = el('span', 'pill'), why = R.leftOut(p, S.day);
    if (why) { b.classList.add('none'); b.append('Not offered on this day'); } else if (s.level) b.append(dot(s.level), `${LEVELS[s.level][0]} pollution risk`); else { b.classList.add('none'); b.append('No pollution forecast'); }
    return b; }
  const wind = s => !s.wind ? null : s.wind[0] === s.wind[1] ? `${s.wind[1]}` : `${s.wind[0]} to ${s.wind[1]}`;
  const wet = s => s.rain === null ? null : s.rain < 0.3 ? 'Dry' : s.rain < 1 ? `${s.rain.toFixed(1)} mm` : s.rain < 10 ? `${Math.round(s.rain * 2) / 2} mm` : `${Math.round(s.rain)} mm`;
  function figures(p, s) {
    const dl = el('dl', 'figs'), add = (name, v, unit) => { const g = el('div'), dd = el('dd', v === null ? 'no' : '', v === null ? 'No figure' : v); if (v !== null && unit) dd.append(el('small', '', ` ${unit}`)); g.append(el('dt', '', name), dd); dl.append(g); };
    add('Rain', wet(s)); add('Wind', s.wind ? String(s.wind[1]) : null, 'mph');
    if (p.kind === 'sea') add('Waves', s.waves === null ? null : s.waves.toFixed(1), 'm'); else if (s.temp !== null) add('Water', String(Math.round(s.temp)), '°C');
    return dl;
  }
  const mph = v => window.PVWindow.mph(v);
  // one bar an hour of daylight: its height the wind, a blue foot for rain, dark the hours that fit
  function strip(row, w, large) {
    const box = el('div', 'strip' + (large ? ' large' : '')), bars = el('div', 'bars'), on = w && w.start && R.active(S.limits) && R.timedLimits(S.limits);
    box.setAttribute('aria-hidden', 'true');
    for (const h of R.hoursOf(row)) { const col = el('span', on && h.t >= w.start && h.t < w.end ? 'on' : ''), bar = el('i');
      bar.style.height = h.wind === null ? '2px' : `${Math.max(12, Math.min(100, mph(h.wind) / 25 * 100))}%`; if (h.rain >= 0.2) col.classList.add('wet');
      if (large) col.append(el('b', '', h.wind === null ? '–' : String(mph(h.wind))), bar, el('small', '', hour(h.t))); else col.append(bar); bars.append(col); }
    box.append(bars); if (!large) { const hs = R.hoursOf(row), ends = el('p', 'ends'); ends.append(el('span', '', hour(hs[0].t)), el('span', '', hour(hs[hs.length - 1].t + 36e5))); box.append(ends); }
    return box;
  }
  const span = w => `${hour(w.start)} to ${hour(w.end)}`;
  // [the hours, what they hold] in words. With no weather limit set nothing "fits": the day's wind and rain are said.
  function hoursSaid(p, row, w) {
    const hs = R.hoursOf(row), all = (k, f) => hs.every(h => h[k] !== null) ? f(hs.map(h => h[k])) : null;
    const rainSaid = v => v === null ? '' : v < 0.3 ? 'dry' : `${v < 10 ? v.toFixed(1) : Math.round(v)} mm rain`;
    if (!R.timedLimits(S.limits)) { const wind = all('wind', v => [mph(Math.min(...v)), mph(Math.max(...v))]), rain = all('rain', v => v.reduce((a, b) => a + b, 0));
      return [wind ? `Wind ${wind[0] === wind[1] ? wind[1] : `${wind[0]} to ${wind[1]}`} mph` : 'No wind figure', rainSaid(rain)]; }
    if (w.state === 'window') { const f = w.figures; return [span(w), [f.wind != null ? `wind to ${f.wind} mph` : '', p.kind === 'sea' && f.waves != null ? `waves ${f.waves.toFixed(1)} m` : '', rainSaid(f.rain ?? null)].filter(Boolean).join(', ')]; }
    if (w.state === 'none') return ['No hours fit', w.outside[0] || ''];
    return ['Can\u2019t say', w.missing[0] ? `no ${w.missing[0].replace(/^current /, '')} figure` : ''];
  }
  function hoursBlock(p, day, w, large) {
    const row = rowOf(p, day); if (!row) return null;
    const box = el('div', 'window'), [a, b] = hoursSaid(p, row, w || swim(p, day)), said = el('p', 'said');
    said.append(el('b', '', a)); if (b) said.append(` ${b}`); box.append(said, strip(row, w || swim(p, day), large)); return box;
  }
  function versus(p) {
    const b = btn('vs', '', () => { if (S.versus.includes(p.id)) S.versus = S.versus.filter(i => i !== p.id); else if (S.versus.length > 2) return flash('Three places at most. Take one out first.'); else S.versus.push(p.id); marked(); tray(); });
    b.dataset.id = p.id; b.dataset.name = p.name; mark1(b); return b; }
  function mark1(b) { const on = S.versus.includes(b.dataset.id); b.classList.toggle('on', on); b.textContent = on ? 'Comparing' : 'Compare'; b.setAttribute('aria-pressed', on); b.setAttribute('aria-label', `${on ? 'Comparing' : 'Compare'} ${b.dataset.name}`); }
  const marked = () => document.querySelectorAll('.vs').forEach(mark1);

  // ---- the cards. A safety notice is on the card itself, in a band of its own, never only behind a tap.
  function tile({ p, s, m, w, why }) {
    const hours = hoursBlock(p, S.day, w), li = el('li', 'tile'), go = btn('go', null, () => open(p.id)), t = el('div', 't-b'), told = R.warnings(p, S.day); li.dataset.id = p.id;
    t.append(el('h3', '', p.name), el('p', why ? 't-w lead' : 't-w', why ? `${why}, ${R.farSaid(m).toLowerCase()}` : `${kindOf(p)}, ${R.farSaid(m).toLowerCase()} away${hours && s.temp !== null ? `, water ${Math.round(s.temp)} °C` : ''}`), pill(p, s), hours || figures(p, s));
    if (hours) li.classList.add('timed'); if (why) li.classList.add('leading');
    const foot = el('div', 't-f' + (told.length ? ' told' : '')); if (told.length) foot.append(el('p', '', told[0].short + (told.length > 1 ? `. ${told.length - 1} more to read` : '')));
    go.append(picture(p, 132, 220), t); foot.append(versus(p)); li.append(go, foot); return li;
  }
  function cards(fresh) {
    const ul = $('tiles'), first = new Set(res.leads.map(x => x.p.id)), rest = [...res.leads, ...res.fit.filter(x => !first.has(x.p.id))], list = S.gaps ? [...rest, ...res.gap] : rest, n = res.gap.length;
    if (fresh) { ul.replaceChildren(); ul.scrollLeft = 0; ul.scrollTop = 0; }
    const last = ul.querySelector('.more'); if (last) last.remove();
    ul.append(...list.slice(ul.querySelectorAll('.tile').length, S.shown).map(tile));
    const li = el('li', 'more');
    if (list.length > S.shown) li.append(btn('ghost', 'Show more places', () => { S.shown += PAGE; cards(false); }));
    else if (!S.gaps && n) li.append(el('p', '', `${n} more ${n === 1 ? 'has' : 'have'} no figure for a limit you set, so we can't say if ${n === 1 ? 'it fits' : 'they fit'}.`), btn('ghost', 'Show them too', () => { S.gaps = true; S.shown = Math.max(S.shown, res.fit.length + PAGE); cards(false); }));
    if (li.children.length) ul.append(li);
  }
  // the count in words says what it covers: the places within a distance, not every place in the country that fits
  const counted = (fit, f) => { if (!d.hours) return { n: fit.length, within: '' }; const far = f.far || 25; return { n: fit.filter(x => x.m <= far).length, within: ` within ${far} miles` }; };
  function head() {
    const lim = R.active(S.limits), { n, within } = counted(res.fit, S.limits), h = $('d-head'), t = el('div'), off = R.offNear(res);
    t.append(el('h2', '', lim ? n ? `${n} ${n === 1 ? 'place' : 'places'}${within} ${n === 1 ? 'fits' : 'fit'} your limits` : `No place${within} fits your limits` : `Nearest to ${S.from.name}`),
      el('p', '', `${longDay(S.day)}, ${H ? 'daylight hours' : hours(S.day)}. ${lim ? `Nearest to ${S.from.name} first` : S.from.area ? 'Miles are from the middle of the area' : 'In order of distance only'}.`));
    if (res.leads.length) t.lastElementChild.textContent = `${longDay(S.day)}. Highlighted ${res.leads.length === 1 ? 'card' : 'cards'} first, then nearest first. A match is not a safety check.`;
    else if (d.hours && n) t.lastElementChild.textContent += ' None near has a low or moderate risk and no warning.';
    h.replaceChildren(t, btn('ghost', 'Change start', () => { S.from = null; store.set('from', null); run(true); $('ask-h').focus(); }));
    if (off.length) t.append(btn('apart', `${off.length} left out near here. See why`, () => apart(off)));   // closed, or advised against
  }
  // the places left out, apart from the rest and with the words of whoever says so
  function apart(off) {
    const list = (why, title) => { const xs = off.filter(x => x.why === why); if (!xs.length) return []; const ul = el('ul', 'left');
      for (const { p, m } of xs) { const li = el('li'), w = R.warnings(p, S.day)[0]; li.append(btn('', p.name, () => { $('more').close(); open(p.id); }), el('small', '', `${kindOf(p)}, ${R.farSaid(m).toLowerCase()} away. ${w ? why === 'advice' ? w.short : `${w.by ? `${w.by}: ` : ''}${w.text}` : ''}`)); ul.append(li); }
      return [el('h3', '', title), ul]; };
    dialog(`Left out on ${longDay(S.day)}`, el('p', '', 'We do not offer these places on this day, whatever their figures are.'), ...list('closed', 'Closed to swimmers on this day'), ...list('advice', 'Swimming advised against or not permitted'));
  }

  // ---- where from
  function near() {
    const no = () => { flash('Your place could not be read. Pick an area, or search for a town.'); $('ask').querySelectorAll('[aria-busy]').forEach(b => b.removeAttribute('aria-busy')); };
    if (!navigator.geolocation) return no();
    navigator.geolocation.getCurrentPosition(g => { map.here = { lat: g.coords.latitude, lon: g.coords.longitude }; begin({ name: 'you', ...map.here }, true); }, no, { maximumAge: 6e5, timeout: 9000 });
  }
  const region = name => { const r = REGIONS.find(x => x[0] === name); if (r) begin({ name: R.inWords(r[0]), lat: r[1], lon: r[2], area: 1 }); };
  // your own place is used for the distances here and is neither kept nor sent
  function begin(from, own) { S.from = from; store.set('from', own ? null : from); $('here').hidden = true; close(); run(true, true); say(`Places nearest to ${from.name}`); }
  $('ask').querySelectorAll('[data-early]').forEach(b => b.addEventListener('click', () => { early = null; b.removeAttribute('aria-busy'); if (b.dataset.early === 'near') near(); else region(b.dataset.early); }));

  // ---- put it together
  const kind = p => R.ofKind(p, S.kind);
  function run(fresh, move) {
    if (fresh) { S.shown = PAGE; S.gaps = false; }
    chips(); const from = S.from; $('ask').hidden = !!from; $('d-head').hidden = !from; $('tiles').hidden = !from;
    res = R.choose(d, { from: from || { lat: 54, lon: -2 }, day: S.day, kind: S.kind, limits: S.limits, hours: swim });
    res.leads = d.hours && from ? R.leads(res.fit, R.timedLimits(S.limits)) : [];
    const state = new Map([...res.fit.map(x => [x.p.id, 'yes']), ...res.gap.map(x => [x.p.id, 'unknown'])]);
    if (from) { head(); cards(fresh); countUse(); }
    if (fresh && !S.open) S.sel = null;
    map.set({ state, kind, day: S.day, sel: S.open || S.sel }); tray(); layout();
    if (from && move) { quiet = Date.now() + 1600; map.fit([from, ...[...res.leads, ...res.fit.slice(0, 7)].map(x => x.p)]); }
    if (S.open) place(false);
    if (from && res.fit.length && !S.open) ring(true);
    if (!from && fresh && !S.open) map.home();
  }
  // the card in the middle of the row is the one ringed on the map
  function ring(stay) {
    if (wide.matches || aside.matches || S.open || !S.from) return; const ul = $('tiles'), mid = ul.scrollLeft + ul.clientWidth / 2; let best = null, far = 1e9;
    for (const t of ul.querySelectorAll('.tile')) { const g = Math.abs(t.offsetLeft + t.offsetWidth / 2 - mid); if (g < far) { far = g; best = t; } }
    if (best && best.dataset.id !== S.sel) { S.sel = best.dataset.id; map.set({ sel: S.sel }); quiet = Date.now() + 1200; if (!stay) map.show(d.byId.get(S.sel)); }
  }
  let wait = 0; $('tiles').addEventListener('scroll', () => { clearTimeout(wait); wait = setTimeout(ring, 120, false); }, { passive: true });
  $('tiles').addEventListener('pointerover', e => { if (!wide.matches || S.open) return; const t = e.target.closest('.tile'); if (t && t.dataset.id !== S.sel) { S.sel = t.dataset.id; map.set({ sel: S.sel }); } });
  $('here').addEventListener('click', () => { const c = map.map.getCenter(); begin({ name: 'the middle of the map', lat: c.lat, lon: c.lng }); });
  function moved() { if (Date.now() < quiet) return; $('here').hidden = !!S.open || map.map.getZoom() < 7; }

  // ---- one place
  const under = on => { deck.inert = on; document.querySelector('.top').inert = on; };   // what the sheet covers is out of reach until it closes
  function open(id) { const p = d.byId.get(id); if (!p) return; S.open = S.sel = id; if (!S.from) S.from = { name: p.name, lat: p.lat, lon: p.lon };
    place(true); map.set({ sel: id }); quiet = Date.now() + 1200; layout(); map.show(p); $('here').hidden = true; sheet.focus({ preventScroll: true }); say(p.name); note(); }
  function close() { if (!S.open) return; const id = S.open; S.open = null; sheet.hidden = true; sheet.replaceChildren(); under(false); if ($('tiles').hidden || !$('tiles').children.length) run(true); layout(); note();
    const t = [...document.querySelectorAll('.tile')].find(x => x.dataset.id === id); (t ? t.querySelector('.go') : $('find')).focus({ preventScroll: true }); }
  function table(p) {
    const rows = all.map(day => [day, R.daySum(d, p, day)]), out = day => R.leftOut(p, day), cols = [['Day', ([day]) => [shortDay(day)]]];
    if (p.kind !== 'sea') cols.push(['Pollution', ([, s]) => s.level ? [LEVELS[s.level][0], s.level] : null]);
    cols.push(['Rain', ([, s]) => wet(s) && [wet(s)]], ['Wind, mph', ([, s]) => wind(s) && [wind(s)]]);
    if (p.kind === 'sea') cols.push(['Waves', ([, s]) => s.waves === null ? null : [`${s.waves.toFixed(1)} m`]]); else cols.push(['River', ([, s]) => s.river && BANDS[s.river] ? [BANDS[s.river]] : null]);
    if (p.temp) cols.push(['Water', ([, s]) => s.temp === null ? null : [`${Math.round(s.temp)} °C`]]);
    for (let i = cols.length; i-- > 1;) if (rows.every(r => !cols[i][1](r))) cols.splice(i, 1);
    if (cols.length < 2) return el('p', 'c-foot', 'We hold no daily figures for this place here.');
    const t = el('table', 'week'), hr = el('tr'), th = el('thead'), tb = el('tbody'); let gap = false;
    t.append(el('caption', 'sr', `${p.name}, day by day, 9am to 4pm`)); hr.append(...cols.map(([n]) => { const h = el('th', '', n); h.scope = 'col'; return h; })); th.append(hr);
    for (const row of rows) { const tr = el('tr', row[0] === S.day ? 'on' : '');
      cols.forEach(([, f], i) => { const v = f(row), c = el(i ? 'td' : 'th', v ? '' : 'no'); if (!i) c.scope = 'row'; if (v && v[1] && !out(row[0])) c.append(dot(v[1])); if (v) c.append(v[0]); else { gap = true; const n = el('span', '', '–'); n.setAttribute('aria-hidden', 'true'); c.append(n, el('span', 'sr', 'No figure')); } tr.append(c); }); tb.append(tr); }
    t.append(th, tb); if (!gap) return t; const w = el('div'); w.append(t, el('p', 'c-foot', 'A dash means we hold no figure for that day.')); return w;
  }
  // the other days, one row each: tap one to move to it
  function daysList(p) {
    const ul = el('ul', 'daylist');
    for (const day of all) { const row = rowOf(p, day); if (!row) continue; const s = R.daySum(d, p, day), w = swim(p, day), out = R.leftOut(p, day), [a] = hoursSaid(p, row, w);
      const li = el('li'), go = btn(day === S.day ? 'on' : '', null, () => { S.day = day; run(true); }), head = el('span', 'dl-h'), lvl = el('span', 'dl-l');
      if (out) lvl.append('Not offered'); else if (s.level) lvl.append(dot(s.level), LEVELS[s.level][0]); else lvl.append(p.kind === 'sea' && s.waves !== null ? `${s.waves.toFixed(1)} m waves` : '');
      head.append(el('b', '', dayName(day)), el('span', '', out ? '' : a), lvl); go.append(head, strip(row, out ? null : w).firstChild); go.setAttribute('aria-pressed', day === S.day); li.append(go); ul.append(li); }
    return ul;
  }
  function place(fresh) {
    const p = d.byId.get(S.open), s = R.daySum(d, p, S.day), why = R.leftOut(p, S.day), m = R.miles(S.from, p), top = sheet.scrollTop, e = p.photo; sheet.hidden = false; under(true);
    const pic = picture(p, wide.matches ? 420 : Math.min(innerWidth, 700), 210, true), x = btn('shut', '×', close); x.setAttribute('aria-label', 'Close this place');
    pic.append(e ? link(`Photo: ${[e[2], e[3], e[5]].filter(Boolean).join(', ')}`, e[4], 'credit') : el('span', 'credit', 'Satellite picture, 2021'), x);
    const b = el('div', 's-b'), act = el('div', 'acts'), foot = t => b.append(el('p', 'c-foot', t));
    b.append(el('h2', '', p.name), el('p', 't-w', `${[kindOf(p), p.where].filter(Boolean).join(', ')}${m > 0.05 && S.from.name !== p.name ? `. ${R.farSaid(m)} from ${S.from.area ? 'the middle of ' : ''}${S.from.name} in a straight line` : ''}`));
    for (const w of R.warnings(p, S.day)) { const box = el('p', 'warn ' + w.kind); if (w.kind === 'closed') box.append(el('b', '', 'Closed to swimmers on this day. ')); if (w.kind === 'advice' && p.notice) box.append(el('b', '', `${p.notice.title}. `)); box.append(w.text); if (w.kind === 'advice' && p.notice) box.append(` ${p.notice.checked}`);
      if (w.link) box.append(' ', link(w.by ? `Read it at ${w.by}` : 'Read it', w.link)); else if (w.by) box.append(` Source: ${w.by}.`); b.append(box); }
    if (!why) act.append(link('Directions', `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lon}`, 'main'));   // not to a place we do not offer that day
    act.append(versus(p)); b.append(act);
    if (rowOf(p, S.day)) { const set = R.timedLimits(S.limits);
      b.append(el('h3', '', set ? `Your hours on ${longDay(S.day)}` : `Hour by hour, ${longDay(S.day)}`), hoursBlock(p, S.day, null, true),
        el('p', 'c-foot', `Bars are wind in mph. A blue foot marks rain.${set ? ' Dark hours fit your wind, rain and wave limits.' : ''} Pollution risk is for the whole day.`), daysList(p)); }
    else b.append(el('h3', '', 'The next days, 9am to 4pm'), table(p));
    if (s.level && (p.why || {})[S.day]) foot(`Pollution on ${longDay(S.day)}: ${p.why[S.day]}.`);
    if (p.near && Date.now() - p.near[3] * 1000 < 6 * 36e5) foot(`${p.near[0] || 'None'} of ${p.near[1]} sewage ${p.near[1] === 1 ? 'overflow' : 'overflows'} near here with a live feed ${p.near[0] === 1 || p.near[1] === 1 ? 'was' : 'were'} reported spilling in the two days to ${CLOCK.format(p.near[3] * 1000)} on ${longDay(R.ukNow(p.near[3] * 1000).day)}.`);
    foot(p.kind === 'sea' ? 'We make no pollution forecast for beaches. Waves are for open water, not the break on the beach, and are the highest from 7am to 7pm. Nothing here covers rip currents.'
      : `Pollution risk is a forecast, not a sample. It says nothing about currents, cold or depth.${p.temp && !p.temp.sea ? ` Water temperature is worked out, not measured${p.temp.off ? `, give or take ${p.temp.off} °C` : ''}.` : ''}`);
    if (!p.notice && !p.official) foot('We hold no advice against swimming here. That does not mean there is none, or that swimming is allowed. Read the signs.');
    if (p.rating && !R.poor(p)) foot(`Officially rated ${p.rating[0]} in ${p.rating[1]}, from samples taken in the bathing season.`);
    const last = el('div', 'acts end'); last.append(link('Everything about this place', p.url, 'ghost')); b.append(last); sheet.replaceChildren(pic, b); sheet.scrollTop = fresh ? 0 : top;
  }

  // ---- a dialog: its title, then whatever it holds
  function dialog(title, ...parts) { const m = $('more'), h = el('h2', '', title); h.id = 'more-h'; m.replaceChildren(h, ...parts); if (!parts.some(x => x.classList && x.classList.contains('acts'))) m.append(btn('done', 'Close', () => m.close())); if (!m.open) m.showModal(); m.scrollTop = 0; }
  $('more').addEventListener('click', e => { if (e.target === $('more')) $('more').close(); });

  function limits() {
    const f = { ...S.limits }, count = el('p', 'count'); count.setAttribute('role', 'status');
    const redo = () => { if (!S.from) { count.textContent = ''; return; } const r = R.choose(d, { from: S.from, day: S.day, kind: S.kind, limits: f, hours: (p, day) => swim(p, day, f) }), { n, within } = counted(r.fit, f);
      count.textContent = !R.active(f) ? 'No limits set.' : `${n} ${n === 1 ? 'place' : 'places'}${within} ${n === 1 ? 'fits' : 'fit'} on ${longDay(S.day)}.${r.gap.length ? ` ${r.gap.length} more ${r.gap.length === 1 ? 'lacks' : 'lack'} a figure.` : ''}`; };
    const one = (name, key, opts) => { const s = el('fieldset'), w = el('div', 'opts'); s.append(el('legend', '', name), w); for (const [v, t] of opts) { const l = el('label'), i = el('input'); i.type = 'radio'; i.name = key; i.checked = f[key] === v; i.addEventListener('change', () => { f[key] = v; redo(); }); l.append(i, el('span', '', t)); w.append(l); } return s; };
    const tick = (key, t, sub) => { const l = el('label', 'tick'), i = el('input'), x = el('span'); i.type = 'checkbox'; i.checked = f[key]; i.addEventListener('change', () => { f[key] = i.checked; redo(); }); x.append(el('b', '', t), el('small', '', sub)); l.append(i, x); return l; };
    const keep = () => { S.limits = f; store.set('limits', f); $('more').close(); run(true); }, foot = el('div', 'acts'); foot.append(btn('main', 'Show places', keep), btn('ghost', 'Clear all', () => { Object.assign(f, NONE); keep(); }));
    dialog('Your limits', el('p', '', H ? 'A place fits if at least two daylight hours in a row are within your limits. That is not a promise that it is safe.' : 'You set the limits. We only check the figures against them, from 9am to 4pm. A place that fits is not a promise that it is safe.'),
      ...(d.hours ? [one('Water at least', 'temp', [[0, 'Any'], [6, '6 °C'], [10, '10 °C'], [15, '15 °C']]), el('p', 'c-foot', 'River and lake temperatures are estimates, mostly for today only.'), one('Within', 'far', [[0, 'Any'], [10, '10 miles'], [25, '25 miles'], [50, '50 miles']])] : []),
      one('Pollution risk', 'pollution', [['any', 'Any'], ['moderate', 'Moderate or lower'], ['low', 'Low only']]), one('Wind, up to', 'wind', [[0, 'Any'], [10, '10 mph'], [15, '15 mph'], [20, '20 mph']]), one('Waves at beaches, up to', 'waves', [[0, 'Any'], [0.5, '0.5 m'], [1, '1 m']]),
      tick('dry', 'Under 1 mm of rain', H ? 'Added up over those hours' : 'Added up over the day'), tick('calmAdvice', 'Leave out places with a warning', 'A notice, a flood alert, a Poor rating or a danger in the water we know of'), count, foot); redo();
  }

  // ---- side by side
  function tray() { const t = $('tray'), n = S.versus.length; t.hidden = !n; if (!n) return; const go = btn('main', n < 2 ? '1 picked. Pick one more' : `Compare ${n} places`, side), x = btn('clear', '×', () => { S.versus = []; marked(); tray(); }); go.disabled = n < 2; x.setAttribute('aria-label', 'Clear the comparison'); t.replaceChildren(go, x); }
  function side() {
    const ps = S.versus.map(i => d.byId.get(i)), ss = ps.map(p => R.daySum(d, p, S.day)), t = el('table', 'side'), th = el('tr');
    const rows = [['Read first', p => { const w = R.warnings(p, S.day)[0]; return w ? w.short : 'No notice held'; }], ['Distance', p => R.farSaid(R.miles(S.from, p))], ...(H && R.timedLimits(S.limits) ? [['Your hours', p => { const w = swim(p, S.day); return R.leftOut(p, S.day) || !w ? null : w.state === 'window' ? span(w) : w.state === 'none' ? 'None' : 'Can\u2019t say'; }]] : []), ['Pollution risk', (p, s) => R.leftOut(p, S.day) ? 'Not offered on this day' : s.level ? [LEVELS[s.level][0], s.level] : null], ['Rain', (p, s) => wet(s)],
      ['Wind', (p, s) => wind(s) && `${wind(s)} mph`], ['Gusts', (p, s) => s.gust === null ? null : `${s.gust} mph`], ['Waves', (p, s) => p.kind !== 'sea' ? 'Not the sea' : s.waves === null ? null : `${s.waves.toFixed(1)} m`],
      ['River level', (p, s) => s.river ? BANDS[s.river] : p.kind === 'river' ? null : 'Not a river'], ['Water', (p, s) => s.temp === null ? null : `${Math.round(s.temp)} °C`]];
    th.append(el('td')); for (const p of ps) { const c = el('th'); c.scope = 'col'; c.append(picture(p, 180, 90), btn('name', p.name, () => { $('more').close(); open(p.id); })); th.append(c); } t.append(th);
    for (const [n, f] of rows) { const vals = ps.map((p, i) => f(p, ss[i])); if (vals.every(v => v === null || /^Not (the sea|a river)$/.test(v))) continue; const tr = el('tr'), k = el('th', '', n); k.scope = 'row'; tr.append(k);
      for (const v of vals) { const c = el('td', v ? '' : 'no'); if (Array.isArray(v)) c.append(dot(v[1]), v[0]); else c.append(v || 'No figure'); tr.append(c); } t.append(tr); }
    dialog('Side by side', el('p', '', `${longDay(S.day)}, ${H ? 'rain and wind from ' : ''}${hours(S.day)}. No place is marked as better: a figure we lack may be the one that matters.`), t);
  }

  // ---- search
  const pool = [...d.places.map(p => [plain(p.name), p.name, p, null]), ...towns.filter(t => t[3] <= 10).map(t => [plain(t[0]), t[0], null, t])], find = $('find'), found = $('found'); let hits = [], on = -1;
  function shut() { found.hidden = true; find.setAttribute('aria-expanded', 'false'); find.removeAttribute('aria-activedescendant'); on = -1; }
  function search() {
    const w = plain(find.value.trim()); shut(); if (w.length < 2) { hits = []; found.replaceChildren(); return; }
    hits = pool.map(e => [e, e[0].startsWith(w) ? 0 : e[0].includes(' ' + w) ? 1 : e[0].includes(w) ? 2 : 9]).filter(e => e[1] < 9)
      .sort((a, b) => a[1] - b[1] || !!a[0][3] - !!b[0][3] || ((b[0][2] || {}).listed || 0) - ((a[0][2] || {}).listed || 0)).slice(0, 7).map(e => e[0]);
    found.replaceChildren(...hits.map((e, i) => { const li = el('li'), p = e[2], w1 = p && R.warnings(p, S.day)[0]; li.id = 'f' + i; li.setAttribute('role', 'option'); li.setAttribute('aria-selected', 'false');
      li.append(el('b', '', e[1]), el('span', '', p ? `${[kindOf(p), p.where].filter(Boolean).join(', ')}${w1 && w1.kind !== 'terms' ? `. ${w1.short}` : ''}` : 'Town')); li.addEventListener('pointerdown', ev => ev.preventDefault()); li.addEventListener('click', () => take(i)); return li; }));
    if (!hits.length) { const li = el('li', 'none', 'Nothing by that name here'); li.setAttribute('role', 'option'); li.setAttribute('aria-disabled', 'true'); found.append(li); }
    found.hidden = false; find.setAttribute('aria-expanded', 'true');
  }
  function take(i) { const e = hits[i]; if (!e) return; find.value = ''; search(); find.blur(); if (e[2]) open(e[2].id); else begin({ name: e[1], lat: e[3][1], lon: e[3][2] }); }
  find.addEventListener('input', search); find.addEventListener('focus', search); find.addEventListener('blur', shut);
  find.addEventListener('keydown', e => {
    if (e.key === 'Enter') { e.preventDefault(); take(Math.max(0, on)); } else if (e.key === 'Escape') { find.value = ''; search(); }
    else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && hits.length) { e.preventDefault(); on = (on + (e.key === 'ArrowDown' ? 1 : hits.length - (on < 0 ? 0 : 1))) % hits.length; [...found.children].forEach((l, i) => l.setAttribute('aria-selected', i === on)); find.setAttribute('aria-activedescendant', 'f' + on); } });
  $('near').addEventListener('click', near);
  $('in').addEventListener('click', () => map.map.zoomIn()); $('out').addEventListener('click', () => map.map.zoomOut()); $('all').addEventListener('click', () => map.home());
  addEventListener('keydown', e => { if (e.key === 'Escape' && !$('more').open && document.activeElement !== find) close(); });

  // temperature and distance limits kept from a visit while the switch was on are dropped once it is off
  if (!d.hours) S.limits = { ...S.limits, temp: 0, far: 0 };
  else json('choose/hours.json').then(h => { if (h.made !== d.made) return; H = h.places; run(true); }).catch(() => { /* the page as it was: whole days */ });

  // ---- what it is made from
  const madeSaid = `${longDay(R.ukNow(made).day)}, ${CLOCK.format(made)}`; $('made').textContent = `Forecast made ${madeSaid}`;
  if (Date.now() - made > OLD_MS) $('deck').prepend(el('p', 'old', `This forecast was made ${madeSaid}, longer ago than usual. It may have changed since.`));
  $('about').addEventListener('click', () => {
    const n = d.places.filter(p => p.levels).length, credits = el('p', 'credits', 'Weather by Open-Meteo.com (CC BY 4.0), from Met Office forecasts © Crown copyright (CC BY-SA 4.0). Waves from the E.U. Copernicus Marine Service Information. Place photos are named on each picture. ');
    const sat = el('span', '', 'Satellite picture © ESA WorldCover 2021, contains modified Copernicus Sentinel data (CC BY 4.0). Town names from GeoNames (CC BY 4.0). Some places © OpenStreetMap contributors. Map drawn with Leaflet. '); credits.append(sat, link('Every source and licence', 'terms.html#data'));
    const T = [['What this page does', 'It lists places in order of distance in a straight line. It does not score them or say whether to swim. Read the signs and look at the water.'],
      ['Places left out', 'We do not offer a place on a day when swimming there is advised against, not permitted or closed for the season, as far as we know. You can still search for it. We do not know every notice, closure or danger, so a place with nothing said about it has not been shown to be safe.'],
      ['Pollution', `Our own daily risk level, the same as on each place's page, at ${n} river and lake places. We make no pollution forecast for beaches.`],
      ['Rain and wind', 'Met Office forecasts, as each place\'s own page shows them. Rain is added up, and wind is the highest, from 9am to 4pm.'],
      ['Waves', 'A model of the open sea: the highest from 7am to 7pm, today and tomorrow. It is not the break on the beach.'],
      ['River level', 'Our forecast for up to three days, at some places only, against the usual range for that gauge.'],
      ['Your limits', 'A place is left out when a figure is past a limit you set. Where we hold no figure, we say so and count it apart.'],
      ['Your location', '"Near me" works out distances on your own device. We do not keep or send where you are.'], ['Picture', 'The satellite picture is from 2021. It is not today\'s water.']];
    dialog('Sources and limits', ...T.flatMap(([a, b]) => [el('h3', '', a), el('p', '', b)]), el('h3', '', 'Credits'), credits);
  });

  // ---- the page's address, and how much of the map the panels leave
  function note() { try { history.replaceState(null, '', location.pathname + location.search + (S.open ? `#place=${encodeURIComponent(S.open)}` : '')); } catch (e) { /* a page that may not */ } }
  function layout() {
    const main = document.querySelector('main').getBoundingClientRect(), t = document.querySelector('.top').getBoundingClientRect(), b = deck.getBoundingClientRect(), top = t.bottom - main.top;
    document.documentElement.style.setProperty('--top', `${Math.round(top)}px`);
    map.pad = wide.matches ? { l: b.right, t: 0, r: 0, b: 0 } : aside.matches ? { l: 0, t: top, r: b.width, b: 0 } : { l: 0, t: top, r: 0, b: Math.min(main.height * 0.6, main.bottom - b.top) };
  }
  const words = () => { find.placeholder = innerWidth < 480 ? 'Place or town' : 'Place, beach or town'; }; words(); addEventListener('resize', words);
  layout(); run(true, !!S.from);
  if (window.ResizeObserver) new ResizeObserver(layout).observe(deck);
  wide.addEventListener('change', () => run(true)); if (document.fonts) document.fonts.ready.then(() => map.marks());
  const asked = new URLSearchParams(location.hash.slice(1)).get('place'); if (asked && d.byId.has(asked)) { open(asked); map.go(d.byId.get(asked), 10); }
  else if (early) { const e = early; early = null; $('ask').querySelectorAll('[aria-busy]').forEach(b => b.removeAttribute('aria-busy')); if (e === 'near') near(); else region(e); }
}
})();
