// One spot's forecast as a card for another site's page (a beach's is embed.html?beach=<id>, below): embed.html?spot=<id>, which a club or a
// council puts in an iframe (the About page says how, the terms allow it with the credits intact).
// The card holds the spot's headline and the five days by the page's own rules (levels.js, so it
// never disagrees with the spot's page or an alert), the caveat, when the forecast was issued, a
// link back to the spot's page and the data credits. Nothing is stored in the browser. With &screen in
// the address the same card is the live sign for a screen at the venue (screen, below).
//
// A plain script, as levels.js: embed.html loads levels.js first, and this file finds its names
// there; Node requires both for the tests (tests/site_embed.test.cjs). Everything sits inside
// `Embed`, so no name here can clash with one of levels.js's.
const Embed = (() => {
  const R = typeof module === 'object' && module.exports ? require('./levels.js')
    : { ORDER, NO_OVERFLOWS, NO_RIVER, setToday, today, readerDay, fromDay, rank, risk, level, headline, weekNext, daily, levelAction, walesWords, trialWords, eaUnchecked, EA_UNCHECKED, liveCover, liveLine };   // levels.js's globals
  // Reviewed official advice, in the compact form the app's rows use (eatoday.js, eaTodayBrief), which
  // embed.html loads before this file. Without it (a page cached from before), none.
  const brief = typeof module === 'object' && module.exports ? require('./eatoday.js').eaTodayBrief
    : typeof eaTodayBrief === 'function' ? eaTodayBrief : () => '';
  // The line in place of the level's, while a notice shows: "Follow" only for one that restricts swimming.
  const act = typeof module === 'object' && module.exports ? require('./eatoday.js').eaTodayAct
    : typeof eaTodayAct === 'function' ? eaTodayAct : () => 'Read the official notice above first.';
  const lead = typeof module === 'object' && module.exports ? require('./eatoday.js').eaTodayLead : typeof eaTodayLead === 'function' ? eaTodayLead : () => 'Official';   // or "Local advice", for a council's or an owner's own
  const restricts = typeof module === 'object' && module.exports ? require('./eatoday.js').eaTodayRestricts
    : typeof eaTodayRestricts === 'function' ? eaTodayRestricts : () => false;
  // The water temperature's figure and words, as a place's page gives them (preview/model.js, waterTemp), which
  // embed.html loads before this file. model.js reads levels.js's and eatoday.js's names as globals, as they are in the
  // page. In Node it is loaded only where a test has put them there (site_embed.test.cjs): this file never changes
  // globalThis itself, which other tests' pages read; without them the card has no temperature line.
  const PV = typeof module === 'object' && module.exports
    ? (typeof globalThis.today === 'function' ? require('./preview/model.js') : null)
    : typeof window === 'object' && window.PV ? window.PV : null;
  const PAGE_ID = /^[A-Za-z0-9_-]+$/;   // the page and build_site.py use the same rule
  const STALE_MIN = 8 * 60;   // the app's "Stale" notice waits as long (index.html, STALE_MIN)
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
  const tone = l => l === R.NO_OVERFLOWS || l === R.NO_RIVER ? 'clear' : R.ORDER[l] === undefined ? 'na' : l.replace(' ', '');   // index.html's
  const shortDay = iso => iso === R.today() ? 'Today' : new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', { weekday: 'short' });
  const ago = m => { const t = Math.max(0, Math.round(m)); return t < 60 ? `${t} min` : t % 60 ? `${Math.floor(t / 60)} h ${t % 60} min` : `${t / 60} h`; };
  // Links open the site in a new tab: inside a frame, a link that opened in place would leave the
  // reader with SwimSignal's page squeezed into a corner of someone else's.
  const out = (href, text, cls = '') => `<a${cls ? ` class="${cls}"` : ''} href="${esc(href)}" target="_blank" rel="noopener">${text}</a>`;
  const spotHref = id => PAGE_ID.test(id) ? `spot/${id}/` : `./?spot=${encodeURIComponent(id)}`;
  // The credits travel with the card, as with every data file (build_site.data_credits): the sources
  // and licences in short, and the Ordnance Survey and Copernicus notices word for word
  // (tests/test_site_pages.py checks them against data_credits). The terms page has every credit.
  const CREDIT = 'Data: water companies via the National Storm Overflow Hub (CC BY 4.0); overflow identifiers '
    + 'matched with the Stream ID lookup, via Stream (CC BY 4.0); Environment Agency and Ordnance Survey (OGL v3.0); '
    + 'Open-Meteo, from Met Office forecasts (CC BY 4.0, CC BY-SA 4.0). Contains OS data © Crown copyright and '
    + 'database right 2026. The models were trained on ERA5-Land reanalysis: contains modified Copernicus Climate '
    + 'Change Service information 2026; neither the European Commission nor ECMWF is responsible for any use that '
    + 'may be made of the Copernicus information or data it contains. '
    + `None of these bodies endorses SwimSignal. ${out('terms.html#data', 'All credits and licences')}.`;
  // A spot from spots-osm.csv shows OpenStreetMap's name and position, so ODbL asks for its notice
  // wherever it is shown; the spot's page has it in the line over the name (its notes).
  const OSM = `Location © ${out('https://www.openstreetmap.org/copyright', 'OpenStreetMap contributors')} (ODbL 1.0). `;

  // The five days as the spot's page shows them, a row each: the day, its level with its noun ("High risk", never a
  // bare "High": a level word always says what it is a level of) and a bar. The bar
  // fills the day's band, one quarter for low to four for very high. The spot's page also places a
  // day within its band (levelPlace in index.html); the card leaves that out rather than keep a
  // second copy of the rule.
  const DAYS_SAID = ['', 'day', 'two days', 'three days', 'four days', 'five days'];
  const rows = s => s.days.slice(0, 5).map(x => {
    const lv = R.risk(s, x).level;
    return `<li class="drow ${lv ? tone(lv) : 'na'}"><span class="d">${shortDay(x.date)}</span><span class="l">${lv ? `${cap(lv)} risk` : 'No data'}</span>`
      + `<span class="dbar" aria-hidden="true"><i style="width:${lv ? (R.rank(lv) + 1) * 25 : 0}%"></i></span></li>`;
  }).join('');

  // The caveat, as the spot's page puts it beside the forecast (check() in index.html).
  const check = () => 'A forecast, not a water test: check the signs at the water before you swim.';
  // What the card cannot count or check, under what to do, as the spot page's answer says it (index.html,
  // unchecked): the overflows in Wales, and at a bathing water the Environment Agency's advice for today,
  // which nothing here can read (levels.js, EA_UNCHECKED). The EA's page is the one place with advice
  // against bathing given at short notice, so it is linked.
  const gaps = s => {
    const url = (s.classification || {}).url;
    // A reviewed notice on the card (brief) says when it was checked, so "could not be checked" is left out,
    // as the spot page's coverage line leaves it out (eatoday.js, eaTodayCover).
    const ea = R.eaUnchecked(s) && !brief(s) ? `${esc(R.EA_UNCHECKED)} ${/^https:\/\//.test(url || '') ? out(url, 'The Environment Agency’s page') : 'The Environment Agency’s page'} says when bathing is not advised.` : '';
    // Overflows upstream that give no live reading, as the spot's page says under its five days (levels.js, liveLine):
    // the card left them out, so it read as fully watched where they could be spilling unseen (5 Nov 2026).
    const c = R.liveCover(s), live = c && (c.kind === 'none' || c.total > c.mon) ? `${esc(R.liveLine(s))}.` : '';
    const said = [live, esc(R.walesWords(s)), esc(R.trialWords(s)), ea].filter(Boolean);
    return said.length ? `<p class="act">${said.join(' ')}</p>` : '';
  };

  // Today's water temperature, as the place's page shows it (figure and how sure). Where the page shows no figure, the
  // card says there is none rather than leave the line out, so its absence is not read as an oversight or as warm
  // water. The cold-water line the place's page adds under 15 °C is left to that page, one link away: at 87 px on a
  // 320 px card it was the largest single addition (docs/DESIGN.md, "The widget and its page"). Nothing at all if
  // model.js did not load.
  const water = (s, now) => {
    if (!PV || typeof PV.waterTemp !== 'function') return '';
    const t = PV.waterTemp(s, R.today(), now);
    if (!t) return '<p class="wt">Water temperature: no figure for this place today.</p>';
    return `<p class="wt">Water temperature: <b>${esc(t.value)}</b>. ${esc(t.note)}</p>`;
  };

  // The card's HTML for spot s from spots.json (data); now is a time in ms, for the age. offline: the
  // live sign (screen, below) could not fetch a newer forecast, so its age is not the build's fault.
  // temp: the water temperature line, left off the live sign, whose two columns have no place for it.
  function card(s, data, now = Date.now(), { offline = false, temp = true } = {}) {
    // The reader's day, as the site's pages take it (levels.js, readerDay and fromDay): with the build's date, a card or
    // a venue's screen between midnight and the next build called yesterday "Today" and gave its level (11 Dec 2026).
    const built = String(data.generated_at).slice(0, 10), day = R.readerDay(data.generated_at, now);
    R.setToday(day); R.fromDay(s, day, built);
    const page = spotHref(s.id), next = R.weekNext(s), age = (now - Date.parse(data.generated_at)) / 60000;
    const issued = new Date(data.generated_at).toLocaleString('en-GB', { weekday: 'short', hour: '2-digit', minute: '2-digit' });
    let h = `<h1 class="name">${out(page, esc(s.name))}</h1>`;
    if (age > STALE_MIN) h += `<p class="notice" role="alert"><b>Stale.</b> This forecast is ${ago(age)} old: ${offline ? 'this screen has not been able to fetch a newer one' : 'the automatic update has not run since'}. Treat it as out of date.</p>`;
    // Where the week goes, unless the headline already says it, so "Very high risk on Thursday" is said
    // once. A worse later day is in both (levels.js, headParts).
    const head = R.headline(s);
    // Official advice above the level, never in it: a card on another site must not lead with a clean "Low".
    const o = brief(s);
    if (o) h += `<p class="o-tag">${lead(s)}: ${esc(o)}. ${restricts(s) ? 'Follow it first' : 'Read the official notice first'}; the level is SwimSignal's sewage forecast only.</p>`;
    h += `<p class="hl ${tone(R.level(s))}">${esc(head)}</p>` + (next && !head.includes(next) ? `<p class="next">${esc(next)}</p>` : '');
    // While a reviewed notice shows, it comes first, in place of the level's line (eatoday.js, eaTodayAct).
    h += `<p class="act">${esc(o ? act(s) : R.levelAction(s))}</p>` + gaps(s);   // what to do, as under the spot page's answer
    if (R.daily(s) && s.days.length) h += `<h2 class="lab" id="days-h">Pollution risk, next ${DAYS_SAID[Math.min(5, s.days.length)]}</h2><ul class="drows" aria-labelledby="days-h">${rows(s)}</ul>`;
    return h + (temp ? water(s, now) : '') + `<p class="check">${check()}</p>`
      + `<p class="foot">Issued ${esc(issued)}, ${ago(age)} ago · ${out(page, 'Full forecast on SwimSignal', 'back')}</p>`
      + `<p class="credit">${s.source === 'openstreetmap' ? OSM : ''}${CREDIT}</p>`;
  }

  // No spot by that id (or none asked for): say how to find one, and keep the way to the site.
  function missing(id) {
    return `<h1 class="name">${id ? 'No spot with this id' : 'No spot chosen'}</h1>`
      + `<p class="say">${id ? `There is no spot “${esc(id)}”. ` : ''}The address needs a spot’s id after <code>?spot=</code>: `
      + 'the last part of the spot’s page address on SwimSignal, so <code>wharfe-burnsall</code> for swimsignal.co.uk/spot/wharfe-burnsall/.</p>'
      + `<p class="foot">${out('./', 'All spots on SwimSignal', 'back')}</p>`;
  }

  const failed = () => '<h1 class="name">The forecast could not be loaded</h1>'
    + `<p class="say">Try again later, or ${out('./', 'open SwimSignal', 'back')}.</p>`;

  // The forecast, from the server each time (no-cache, as the app asks): GitHub Pages answers an
  // unchanged file with a 304, so a screen asking every few minutes downloads it only when it changes.
  async function load() {
    const res = await fetch('data/spots-lite.json', { cache: 'no-cache' });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res.json();
  }

  // ---------------------------------------------------------------- the live sign
  // A screen at the venue: embed.html?spot=<id>&screen. The same card, so it says what the embed and the
  // spot's page say, in two columns on the paper, with the sign's QR code (spot/<id>/qr.svg, which
  // src/dipcast/signs.py writes) and when the screen last asked for the forecast. It asks every
  // REFRESH_MIN minutes: the build is due every 30 minutes but runs a median 2.9 h apart (index.html,
  // STALE_MIN), so asking more often would find nothing new. It redraws every minute, so the age and the
  // stale notice keep up while the network is down. It has no map, no counter and stores nothing.
  const REFRESH_MIN = 20;
  const W = 960, H = 540;   // laid out at this size, then zoomed to fill the screen: 1920 by 1080 shows it at twice
  const clock = t => new Date(t).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  // The parts only a screen has; base is the site's address, for the printed one under the code.
  function screenParts(s, base, checked, failedAt) {
    const page = new URL(spotHref(s.id), base).href.replace(/^https?:\/\//, '').replace(/\/$/, '');
    const qr = PAGE_ID.test(s.id) ? `<img class="qr" src="spot/${esc(s.id)}/qr.svg" alt="" width="120" height="120">` : '';
    return `<div class="scan">${qr}<p>Scan for the full forecast, or go to <b>${esc(page)}</b></p></div>`
      + `<p class="status">${failedAt ? `Could not reach SwimSignal at ${clock(failedAt)}. Trying again every ${REFRESH_MIN} minutes.`
        : `Checked at ${clock(checked)}. Checks again every ${REFRESH_MIN} minutes.`}</p>`;
  }
  const fit = el => { el.style.zoom = ''; el.style.zoom = String(Math.max(0.3, Math.min(innerWidth / W, innerHeight / Math.max(H, el.offsetHeight)))); };
  async function screen(el, id) {
    document.documentElement.classList.add('screen');
    el.removeAttribute('aria-live');   // redrawn every minute: a screen reader would read it out each time
    let data = null, checked = null, failedAt = null;
    const draw = () => {
      const s = data && (data.spots || []).find(x => x.id === id);
      if (s) document.title = `${s.name}: live sign · SwimSignal`;
      el.innerHTML = !id ? missing(null) : s ? card(s, data, Date.now(), { offline: !!failedAt, temp: false }) + screenParts(s, location.href, checked, failedAt)
        : data ? missing(id) : failed() + `<p class="status">Could not reach SwimSignal at ${clock(failedAt)}. Trying again every ${REFRESH_MIN} minutes.</p>`;
      fit(el);
    };
    const poll = async () => { try { data = await load(); checked = Date.now(); failedAt = null; } catch (e) { failedAt = Date.now(); } draw(); };
    addEventListener('resize', () => fit(el));
    await poll();
    if (!id) return;
    setInterval(poll, REFRESH_MIN * 60e3);
    setInterval(draw, 60e3);
  }

  // ---------------------------------------------------------------- counting, off unless the build turns it on
  // One count each time a card is shown on another site, with which place, so SwimSignal can tell whether the card is
  // used and where (actions/, the Worker's "embed"). On only when the build put the counter's address in
  // <meta name="swimsignal-actions"> on this page (DIPCAST_EMBED_COUNT, scripts/build_site.py). Not counted: the live
  // sign (a screen, not a web page), the builder's own preview (&preview), a frame on SwimSignal itself, or where the
  // reader's browser has objected (SwimSignal's "Don't count my visits", Global Privacy Control, Do Not Track). The
  // request holds the action's name and the place's id, nothing else; it never throws and never waits.
  function countable(q, loc, ref, nav, stored) {
    if (q.has('screen') || q.has('preview')) return false;
    if (stored === 'off' || nav.globalPrivacyControl === true || nav.doNotTrack === '1') return false;
    try { if (ref && new URL(ref).origin === loc.origin) return false; } catch (e) { /* no referrer to read */ }
    return true;
  }
  function countShown(id) {
    const meta = document.querySelector('meta[name="swimsignal-actions"]'), url = meta && meta.content;
    if (!url || !PAGE_ID.test(id)) return;
    let stored = null; try { stored = localStorage.getItem('dipcast.count'); } catch (e) { /* storage blocked in a frame */ }
    if (!countable(new URLSearchParams(location.search), location, document.referrer, navigator, stored)) return;
    const body = JSON.stringify({ event: 'embed', spot_id: id });
    try { if (navigator.sendBeacon && navigator.sendBeacon(url, body)) return; } catch (e) { /* try fetch */ }
    try { fetch(url, { method: 'POST', body, keepalive: true, mode: 'no-cors', credentials: 'omit' }).catch(() => {}); } catch (e) { /* not counted */ }
  }

  // &theme=auto follows the reader's device while the card is open; embed.html set the first theme before drawing.
  function followTheme() {
    if (new URLSearchParams(location.search).get('theme') !== 'auto' || !window.matchMedia) return;
    const m = matchMedia('(prefers-color-scheme: dark)');
    const set = () => document.documentElement.classList.toggle('dark', m.matches);
    if (m.addEventListener) m.addEventListener('change', set);
  }

  // A beach's card, embed.html?beach=<id> (embed-beach.js words it, from the file beach_card.py writes).
  async function beach(el, id) {
    const B = typeof BeachCard === 'object' ? BeachCard : null;
    if (!B) { el.innerHTML = failed(); return; }
    if (!PAGE_ID.test(id)) { el.innerHTML = B.missing(id); return; }
    let d;
    try {
      const res = await fetch(`beach-card/${id}.json`, { cache: 'no-cache' });
      if (res.status === 404) { el.innerHTML = B.missing(id); return; }
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      d = await res.json();
      el.innerHTML = B.card(d);
    } catch (e) { el.innerHTML = B.failed(); return; }
    document.title = `${d.name}: beach conditions · SwimSignal`;
    countShown(id);
  }

  // In the page: read the id from the address, fetch the forecast and fill the card, or start the live sign.
  async function start(el) {
    const q = new URLSearchParams(location.search), id = q.get('spot');
    if (q.has('beach')) { followTheme(); return beach(el, q.get('beach')); }
    if (q.has('screen')) return screen(el, id);
    followTheme();
    if (!id) { el.innerHTML = missing(null); return; }
    let data;
    try { data = await load(); } catch (e) { el.innerHTML = failed(); return; }
    const s = (data.spots || []).find(x => x.id === id);
    if (!s) { el.innerHTML = missing(id); return; }
    document.title = `${s.name}: sewage spill risk for swimming · SwimSignal`;
    el.innerHTML = card(s, data);
    countShown(id);
  }

  return { card, missing, failed, screenParts, start, countable, STALE_MIN, REFRESH_MIN, CREDIT, OSM };
})();

if (typeof module === 'object' && module.exports) module.exports = Embed;
else Embed.start(document.getElementById('card'));
