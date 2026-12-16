/* SwimSignal stage 2 prototype: the pages. Everything here works without the map: the map (boot.js, map.js) is
 * added when it loads, and the forecast stays readable when it does not. Prototype only. */
(function () {
  const SS = window.SS, C = window.SSC, esc = C.esc;
  const $ = (s, el = document) => el.querySelector(s);
  const Q = new URLSearchParams(location.search);
  const PHOTO = '../../../guides/photos/';
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const isPhone = () => matchMedia('(max-width: 759px)').matches;

  const S = { day: 0, place: null, route: 'home', near: null, inView: null, map: null, playing: null, area: null };
  if (Q.get('day')) S.day = Math.max(0, Math.min(4, +Q.get('day') || 0));
  if (Q.get('near')) { const [a, b] = Q.get('near').split(',').map(Number); if (isFinite(a) && isFinite(b)) S.near = { lat: a, lon: b, label: 'the location given' }; }

  // The live scoring on the site's accuracy page (swimsignal.co.uk/verification.html, read 16 Dec 2026).
  const SCORE = { from: '29 Sept 2026', to: '14 Dec 2026', n: '258,532', warned: 29, cameTrue: 47 };

  const lvl = (p, d = S.day) => SS.level(p, d);
  const dayName = (d, cap = true) => SS.dayWord(SS.dates[d], cap);
  const dayShort = d => SS.dayShort(SS.dates[d]);
  const longDate = d => `${SS.F.wd.format(SS.dateOf(SS.dates[d]))} ${SS.F.dm.format(SS.dateOf(SS.dates[d]))}`;
  const word = l => SS.levelShort(l);
  const photoUrl = p => p.photo ? PHOTO + p.photo.file : null;
  const raised = l => l === 'high' || l === 'very high';

  /* ---- The timeline: the signature. One state, drawn on the map (desktop and the phone's map) and on the phone's
   * briefing. Moving it re-colours every mark on the map, every list, and the open place's answer. */
  const COLS = [['low', 'var(--low)'], ['moderate', 'var(--mod)'], ['high', 'var(--high)'], ['very high', 'var(--vh)'], ['none', 'var(--none)'], ['unknown', 'var(--nofc)']];
  function timelineHTML(compact) {
    const p = S.place && SS.byId[S.place];
    const days = SS.dates.map((date, d) => {
      let w, bar = '';
      if (p) {
        const l = lvl(p, d);
        w = `${C.mark(l, 14)}<span>${esc(word(l))}</span>`;
      } else {
        const c = SS.counts(d), n = SS.places.length;
        bar = `<span class="bar5" aria-hidden="true">${COLS.map(([k, v]) => c[k] ? `<span style="flex:${c[k]};background:${v}"></span>` : '').join('')}</span>`;
        w = `<span>${c.low} low</span>`;
        void n;
      }
      return `<button type="button" role="radio" class="tl-day" aria-checked="${d === S.day}" tabindex="${d === S.day ? 0 : -1}" data-day="${d}"
        aria-label="${esc(`${dayName(d)}, ${longDate(d)}${p ? `: ${SS.levelWord(lvl(p, d))}` : `: ${SS.counts(d).low} of ${SS.places.length} places at low risk`}`)}">
        <span class="d">${esc(dayShort(d))}<small>${esc(SS.F.d.format(SS.dateOf(date)))}</small></span>${bar}<span class="w">${w}</span></button>`;
    }).join('');
    const note = p ? `${esc(p.name)}` : `All ${SS.places.length} places`;
    return `${compact ? '' : `<button type="button" class="play" aria-label="${S.playing ? 'Stop' : 'Play the five days'}" data-play>${S.playing
      ? '<svg viewBox="0 0 16 16"><rect x="3" y="3" width="4" height="10" fill="currentColor"/><rect x="9" y="3" width="4" height="10" fill="currentColor"/></svg>'
      : '<svg viewBox="0 0 16 16"><path d="M4 2.5l9 5.5-9 5.5z" fill="currentColor"/></svg>'}</button>`}
      <div class="tl-days" role="radiogroup" aria-label="Day shown">${days}</div>
      <div class="tl-note"><span>${note}</span><span>${S.day === 0 ? 'Today, with live overflow status' : S.day === 1 ? 'Tomorrow: the most certain day ahead' : 'Further ahead, less certain'}</span></div>`;
  }
  function drawTimelines() {
    const t = $('#timeline'); if (t) t.innerHTML = timelineHTML(false);
    document.querySelectorAll('.phone-tl .timeline').forEach(el => { el.innerHTML = timelineHTML(true); });
  }
  function setDay(d, focus) {
    d = Math.max(0, Math.min(4, d));
    if (d === S.day) return;
    S.day = d;
    drawTimelines();
    if (S.map) S.map.setTime({ day: d });
    renderView(true);
    if (focus) { const b = document.querySelector(`${focus} [data-day="${d}"]`); if (b) b.focus(); }
  }
  function togglePlay() {
    if (S.playing) { clearInterval(S.playing); S.playing = null; drawTimelines(); return; }
    S.playing = setInterval(() => { setDay((S.day + 1) % 5); }, reduced ? 2600 : 1600);
    drawTimelines();
  }
  document.addEventListener('click', e => {
    // Skip links move focus without touching the address, which the router owns.
    const sk = e.target.closest('[data-skip]');
    if (sk) { e.preventDefault(); const t = [...document.querySelectorAll(sk.dataset.skip)].find(x => x.offsetParent || x.id === 'view'); if (t) t.focus(); return; }
    const b = e.target.closest('[data-day]'); if (b) { if (S.playing) togglePlay(); setDay(+b.dataset.day); return; }
    if (e.target.closest('[data-play]')) togglePlay();
  });
  document.addEventListener('keydown', e => {
    const b = e.target.closest && e.target.closest('.tl-days, .days');
    if (!b) return;
    const k = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (k) { e.preventDefault(); const host = b.closest('#timeline') ? '#timeline' : b.closest('.phone-tl') ? '.phone-tl' : '.days'; setDay(S.day + k, host); }
  });

  /* ---- Pieces ------------------------------------------------------------------------------------------------- */
  function fiveDots(p) {
    return `<span class="five" aria-hidden="true">${SS.dates.map((_, d) => { const l = lvl(p, d);
      return `<i class="${d === S.day ? 'sel' : ''}" style="background:${SS.isForecast(l) ? C.VAR[l] : 'transparent'};${SS.isForecast(l) ? '' : `box-shadow: inset 0 0 0 1.5px ${l === SS.NO_OVERFLOWS ? 'var(--none)' : 'var(--nofc)'}`}"></i>`; }).join('')}</span>`;
  }
  function row(p, sub) {
    const l = lvl(p);
    return `<li><a class="row" href="#/place/${p.id}" data-place="${p.id}">${C.mark(l, 26)}<span class="nm">${esc(p.name)}</span>
      <span class="lv ${C.lvClass(l)}">${esc(SS.isForecast(l) ? word(l) : l === SS.NO_OVERFLOWS ? 'None monitored' : 'No forecast')}</span>
      <span class="sub">${sub || esc(`${p.river || SS.kindWord(p)} · ${p.area}`)}</span></a></li>`;
  }
  function changeLine(p) {
    if (S.day === 0) { const c = SS.changeSince(p.id); if (c) return c.text + '.'; }
    const l = lvl(p), first = SS.dates.findIndex((_, d) => d > S.day && lvl(p, d) !== l);
    if (!SS.isForecast(l)) return SS.levelWord(l) + '.';
    return first > 0 ? `${SS.levelWord(lvl(p, first))} ${dayName(first, false)}.` : `${SS.levelWord(l)} to Saturday.`.replace('Saturday', SS.F.wd.format(SS.dateOf(SS.dates[4])));
  }
  function stale() {
    if (!SS.isStale()) return '';
    return `<p class="stale" role="status"><b>Older forecast.</b> This forecast was issued ${esc(SS.ago(SS.ISSUED))}, longer ago than usual. Levels and live readings may have changed since.</p>`;
  }
  function spread(d) {
    const c = SS.counts(d), n = SS.places.length;
    return `<p class="big">${c.low} of ${n} places at low risk ${esc(dayName(d, false))}</p>
      <div class="spread" aria-hidden="true">${COLS.map(([k, v]) => c[k] ? `<span style="flex:${c[k]};background:${v}"></span>` : '').join('')}</div>
      <div class="spread-key"><span><b>${c.low}</b> low</span><span><b>${c.moderate}</b> moderate</span><span><b>${c.high}</b> high</span><span><b>${c['very high']}</b> very high</span>
      <span><b>${c.none}</b> no monitored overflow upstream</span>${c.unknown ? `<span><b>${c.unknown}</b> no forecast</span>` : ''}</div>
      <p class="small muted" style="margin-top:8px">No monitored overflow upstream is not counted as low. ${esc(SS.OTHER_RISKS)}</p>`;
  }
  function trust() {
    return `<section class="sec trust"><h2>How good is the forecast?</h2>
      <div class="fig"><span><b>${SCORE.warned}%</b>of spills warned of</span><span><b>${SCORE.cameTrue}%</b>of warnings came true</span></div>
      <p class="muted">${SCORE.n} spill forecasts for monitored overflows, scored against what the overflows then did, ${SCORE.from} to ${SCORE.to}. These describe overflows, not the water at a place. <a class="link" href="https://swimsignal.co.uk/verification.html">How it is scored</a></p></section>`;
  }
  function protoSettings() {
    const t = document.documentElement.dataset.type;
    return `<section class="proto" aria-label="Prototype settings"><b>Prototype settings</b>
      <label>Typeface <select id="typesel">${[['figtree', 'Figtree (the site now)'], ['instrument', 'Instrument Sans'], ['archivo', 'Archivo']].map(([v, n]) => `<option value="${v}"${v === t ? ' selected' : ''}>${n}</option>`).join('')}</select></label>
      <p>Forecast issued ${esc(SS.F.wd.format(SS.ISSUED))} ${esc(SS.clock(SS.ISSUED))}, frozen for review. <a class="link" href="type.html">Compare the typefaces</a> · <a class="link" href="?stale">See an older forecast</a> · <a class="link" href="?nomap">See it with no map</a></p>
      <p>Map: ${S.map ? (S.map.withOsm ? 'OpenStreetMap basemap and OS Open Rivers, self-hosted' : 'rivers only (no OpenStreetMap file found: see tools/fetch_basemap.sh)') : 'not loaded'}.</p></section>`;
  }

  /* ---- Home: the briefing on a phone; the panel beside the map on a wide screen ----------------------------------- */
  function viewHome() {
    const saved = SS.saved(), ids = saved.length ? saved : ['wharfe-burnsall', 'bw-ukd1203-45625', 'lune-crook-o-lune'];
    const mine = ids.map(id => SS.byId[id]).filter(Boolean);
    let h = `<header class="mast"><h1 class="date">${esc(longDate(S.day))}</h1>
      <p class="issued"><span class="dot" aria-hidden="true"></span>${esc(SS.issuedLine())}. Pollution risk from sewage, five days ahead.</p>${stale()}</header>
      <div class="phone-tl phone-only"><div class="timeline">${timelineHTML(true)}</div></div>`;
    h += `<section class="sec first"><h2>${saved.length ? 'Your places' : 'Your places'}<a href="#/search">Add</a></h2>
      ${saved.length ? '' : '<p class="small muted">Examples until you save your own. Save a place from its page; the list stays on this device.</p>'}
      <ul class="rows">${mine.map(p => row(p, esc(changeLine(p)))).join('')}</ul></section>`;
    // Near you: the reader's location when given, else a button. On a wide screen, the places in the map's view too.
    if (S.near) {
      const near = SS.places.map(p => ({ p, km: SS.distanceKm(S.near, p) })).sort((a, b) => a.km - b.km).slice(0, 4);
      h += `<section class="sec"><h2>Near you</h2><ul class="rows">${near.map(({ p, km }) => row(p, esc(`${SS.miles(km)} away · ${p.river || SS.kindWord(p)}`))).join('')}</ul></section>`;
    } else {
      h += `<section class="sec"><h2>Near you</h2><p class="small muted">Your location is used on this device only, to sort places by distance.</p>
        <button type="button" class="btn" data-locate><svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="3.2" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="M10 2v3M10 15v3M2 10h3M15 10h3" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg>Show places near me</button></section>`;
    }
    if (S.inView && !isPhone()) {
      const list = S.inView.slice().sort((a, b) => SS.rankOf(a, S.day) - SS.rankOf(b, S.day) || a.name.localeCompare(b.name));
      h += `<section class="sec wide-only"><h2>In the map view<span class="muted">${list.length} place${list.length === 1 ? '' : 's'}, lowest risk first</span></h2>
        ${list.length ? `<ul class="rows">${list.slice(0, 6).map(p => row(p)).join('')}</ul>${list.length > 6 ? `<p class="small muted">And ${list.length - 6} more: zoom in to narrow the list.</p>` : ''}` : '<p class="small muted">No listed places in this view. Zoom out, or click a river to see what flows into it.</p>'}</section>`;
    }
    h += `<section class="sec"><h2>Across the map ${esc(dayName(S.day, false))}</h2>${spread(S.day)}</section>`;
    h += discover();
    h += trust() + protoSettings();
    return h;
  }

  /* ---- Discovery (B): photographs, chosen by the forecast for the day shown ------------------------------------------ */
  function discover() {
    const d = S.day;
    const low = SS.places.filter(p => lvl(p, d) === 'low' && p.photo).sort((a, b) => (a.days[d].score ?? 99) - (b.days[d].score ?? 99)).slice(0, 8);
    const lakes = SS.places.filter(p => p.kind === 'lake' && p.photo).sort((a, b) => SS.rankOf(a, d) - SS.rankOf(b, d)).slice(0, 8);
    const none = SS.places.filter(p => lvl(p, d) === SS.NO_OVERFLOWS && p.photo).slice(0, 8);
    const card = p => { const l = lvl(p, d);
      return `<a class="card" href="#/place/${p.id}" data-place="${p.id}"><span class="ph${raised(l) ? ' grey' : ''}"><img loading="lazy" decoding="async" src="${photoUrl(p)}" alt=""></span>
        <span class="cap"><b>${esc(p.name.replace(/^River |^Lake /, ''))}</b><span class="${C.lvClass(l)}">${esc(SS.isForecast(l) ? SS.levelWord(l) : l === SS.NO_OVERFLOWS ? 'No monitored overflow upstream' : 'No forecast')}</span></span></a>`; };
    let h = '';
    if (low.length) h += `<section class="sec"><h2>Low risk ${esc(dayName(d, false))}<span class="muted">${SS.counts(d).low} places</span></h2><div class="shelf">${low.map(card).join('')}</div></section>`;
    h += `<section class="sec"><h2>Lakes</h2><div class="shelf">${lakes.map(card).join('')}</div></section>`;
    if (none.length) h += `<section class="sec"><h2>No monitored overflow upstream</h2><p class="small muted">No sewage overflow that a water company monitors drains to these places. That is not a clean bill. ${esc(SS.OTHER_RISKS)}</p><div class="shelf">${none.map(card).join('')}</div></section>`;
    const areas = [...new Set(SS.places.map(p => p.area))].map(a => { const ps = SS.places.filter(p => p.area === a);
      return { a, ps, low: ps.filter(p => lvl(p, d) === 'low').length, img: (ps.find(p => p.photo) || {}).photo }; }).sort((x, y) => y.ps.length - x.ps.length);
    h += `<section class="sec"><h2>By area</h2><ul class="areas">${areas.map(x => `<li><a class="area" href="#/area/${encodeURIComponent(x.a)}">
      ${x.img ? `<img loading="lazy" src="${PHOTO + x.img.file}" alt="">` : '<span class="noimg"></span>'}<span><b>${esc(x.a)}</b><span>${x.ps.length} places · ${x.low} at low risk ${esc(dayName(d, false))}</span></span>
      <svg width="14" height="14" viewBox="0 0 16 16" aria-hidden="true"><path d="M6 3l5 5-5 5" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></a></li>`).join('')}</ul></section>`;
    return h;
  }

  function viewArea(a) {
    const ps = SS.places.filter(p => p.area === a);
    if (!ps.length) return `<p>No area called ${esc(a)}.</p>`;
    const rivers = [...new Set(ps.map(p => p.river || SS.kindWord(p) + 's'))];
    let h = `<p class="crumb"><a href="#/">Today</a><span aria-hidden="true">/</span><span>${esc(a)}</span></p><h1 class="ptitle">${esc(a)}</h1>
      <p class="psub">${ps.length} places · ${ps.filter(p => lvl(p) === 'low').length} at low risk ${esc(dayName(S.day, false))}</p>
      <div class="phone-tl phone-only"><div class="timeline">${timelineHTML(true)}</div></div>`;
    for (const r of rivers) {
      const list = ps.filter(p => (p.river || SS.kindWord(p) + 's') === r).sort((x, y) => x.lat < y.lat ? 1 : -1);
      h += `<section class="sec"><h2>${esc(r)}${list.length > 1 && /River/.test(r) ? '<span class="muted">north to south</span>' : ''}</h2><ul class="rows">${list.map(p => row(p, esc(changeLine(p)))).join('')}</ul></section>`;
    }
    return h;
  }

  function viewSearch(q) {
    q = (q || '').trim().toLowerCase();
    const hits = q ? SS.places.filter(p => `${p.name} ${p.river || ''} ${p.area}`.toLowerCase().includes(q)) : [];
    return `<header class="mast"><h1 class="date">Find a place</h1><p class="issued">${SS.places.length} rivers and lakes with a forecast.</p></header>
      ${q ? `<section class="sec first"><h2>${hits.length} match${hits.length === 1 ? '' : 'es'}</h2><ul class="rows">${hits.slice(0, 40).map(p => row(p)).join('')}</ul></section>`
        : `<section class="sec first"><h2>Rivers and lakes</h2><ul class="areas">${[...new Set(SS.places.map(p => p.river).filter(Boolean))].sort().slice(0, 60).map(r => `<li><button class="area" style="grid-template-columns:1fr auto" data-q="${esc(r)}"><b>${esc(r)}</b><span>${SS.places.filter(p => p.river === r).length}</span></button></li>`).join('')}</ul></section>`}`;
  }

  /* ---- A place (A's forecast, B's photograph) ----------------------------------------------------------------------- */
  function overflowState(o) {
    if (o.live === false) return { k: 'none', t: 'No live monitor' };
    if (o.st === 1) return { k: 'dis', t: `Discharging${o.ls ? ` since ${SS.clock(new Date(o.ls.replace(' ', 'T') + 'Z'))}` : ''}` };
    if (o.st === -1 || o.down) return { k: 'none', t: 'No current reading' };
    const ended = o.le ? new Date(o.le.replace(' ', 'T') + 'Z') : null;
    if (ended && (SS.ISSUED - ended) < 48 * 3600e3) return { k: 'stop', t: `Stopped ${SS.ago(ended)}` };
    return { k: 'quiet', t: 'Not discharging' };
  }
  function viewPlace(id) {
    const p = SS.byId[id];
    if (!p) return `<p class="crumb"><a href="#/">Today</a></p><h1 class="ptitle">No place here</h1><p>That address does not match a place. <a class="link" href="#/search">Find a place</a></p>`;
    const d = S.day, l = lvl(p, d), day = (p.days || [])[d], isSaved = SS.saved().includes(p.id);
    const cons = (SS.D.contributors[p.id] || []).slice().sort((a, b) => b.w - a.w);
    let h = `<p class="crumb"><a href="#/">Today</a><span aria-hidden="true">/</span><a href="#/area/${encodeURIComponent(p.area)}">${esc(p.area)}</a></p>
      <h1 class="ptitle">${esc(p.name)}</h1><p class="psub">${esc([p.river, SS.kindWord(p), SS.sourceWord(p)].filter(Boolean).join(' · '))}</p>
      <div class="btns" style="margin-bottom:14px"><button type="button" class="btn" data-save="${p.id}" aria-pressed="${isSaved}">${isSaved ? 'Saved' : 'Save'}</button>
      <button type="button" class="btn" data-share>Share</button><a class="btn phone-only" href="#/map">On the map</a></div>`;
    if (p.official && p.official.restricts) {
      h += `<div class="official" role="note">${C.diamond(24)}<div><b>Official advice: ${esc(p.official.brief.split(' · ')[0].replace(/^EA /, 'Environment Agency '))}</b><br>
        <span class="small">${esc(p.official.brief.split(' · ').slice(1).join(' · '))}. This comes from ${esc(p.official.publisher)} and outranks the forecast below.</span></div></div>`;
    }
    // The days (on a phone; on a wide screen the timeline on the map does this).
    h += `<div class="days phone-only" role="radiogroup" aria-label="Day shown">${SS.dates.map((dt, k) => { const lk = lvl(p, k);
      return `<button type="button" role="radio" aria-checked="${k === d}" tabindex="${k === d ? 0 : -1}" data-day="${k}">${C.mark(lk, 18)}<b>${esc(dayShort(k))}</b><span class="${C.lvClass(lk)}">${esc(SS.isForecast(lk) ? word(lk) : lk === SS.NO_OVERFLOWS ? 'None monitored' : 'No forecast')}</span></button>`; }).join('')}</div>`;
    // The answer for the day shown.
    const hl = SS.headline(p, d);
    const [top, rest] = SS.isForecast(l) && / from sewage spills|: rated poor/.test(hl) ? [hl.replace(/( from sewage spills|: rated poor)$/, ''), hl.match(/( from sewage spills|: rated poor)$/)[0].replace(/^: /, '').trim()] : [hl, ''];
    h += `<section class="answer" aria-labelledby="ans"><p class="when">${esc(dayName(d))}, ${esc(longDate(d))}</p>
      <div class="hl">${C.mark(l, 38)}<h2 id="ans" class="${C.lvClass(l)}">${esc(top)}${rest ? `<small>${esc(rest)}</small>` : ''}</h2></div>`;
    if (SS.isForecast(l)) h += `<div class="scale" aria-hidden="true">${SS.LEVELS.map(x => `<i style="${SS.ORDER[x] <= SS.ORDER[l] ? `background:${C.VAR[l]}` : ''}"></i>`).join('')}${SS.LEVELS.map(x => `<span class="${x === l ? 'on' : ''}">${esc(word(x))}</span>`).join('')}</div>`;
    if (d === 0) {
      const live = SS.liveLine(p);
      if (live) h += `<p class="kind"><svg viewBox="0 0 14 14" aria-hidden="true"><circle cx="7" cy="7" r="5.5" fill="none" stroke="currentColor" stroke-width="1.4"/><circle cx="7" cy="7" r="2.2" fill="currentColor"/></svg>Live monitors, polled ${esc(SS.clock(new Date((SS.D.overflows_at || SS.D.issued_at).replace(' ', 'T'))))}</p><p class="live">${esc(live)}</p>`;
    } else {
      h += `<p class="kind"><svg viewBox="0 0 14 14" aria-hidden="true"><circle cx="7" cy="7" r="5.5" fill="none" stroke="currentColor" stroke-width="1.4" stroke-dasharray="2 1.6"/></svg>Forecast from the rain forecast and each overflow's spill record${d > 1 ? '; less certain than tomorrow' : ''}</p>`;
    }
    h += `<p class="act l-${SS.KEY(l)}">${esc(SS.action(p, d))}</p>`;
    if (d === 0 && SS.clearsLine(p)) h += `<p class="small">${esc(SS.clearsLine(p))}.</p>`;
    if (!SS.isForecast(l)) h += `<p class="small muted">${esc(SS.OTHER_RISKS)}</p>`;
    h += `<p class="foot">${esc(SS.CAVEAT)} ${esc(SS.issuedLine())}.</p></section>`;
    // What is changing (A).
    const ch = [];
    const since = SS.changeSince(p.id);
    if (since) ch.push(['trend', since.text + '.']);
    const nxt = SS.dates.findIndex((_, k) => k > d && lvl(p, k) !== l);
    if (nxt > 0 && SS.isForecast(lvl(p, nxt))) ch.push([SS.ORDER[lvl(p, nxt)] > SS.ORDER[l] ? 'up' : 'down', `${SS.ORDER[lvl(p, nxt)] > SS.ORDER[l] ? 'Rises' : 'Falls'} to ${SS.levelWord(lvl(p, nxt)).toLowerCase()} ${dayName(nxt, false)}.`]);
    const best = SS.dates.map((_, k) => k).filter(k => SS.isForecast(lvl(p, k))).sort((a, b) => SS.ORDER[lvl(p, a)] - SS.ORDER[lvl(p, b)] || a - b)[0];
    if (best !== undefined && best !== d && SS.ORDER[lvl(p, best)] < SS.ORDER[l]) ch.push(['star', `Lowest this week: ${dayName(best, false).replace(/^on /, '')}, ${SS.levelWord(lvl(p, best)).toLowerCase()}.`]);
    if (day) ch.push(['rain', `${Math.round(day.rain)} mm of rain in the two days to midday ${d === 0 ? 'today' : dayName(d, false).replace(/^on /, 'on ')}.`]);
    const ICON = { trend: '<path d="M3 13l4-4 3 3 5-6" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>', up: '<path d="M9 15V4M4.5 8.5L9 4l4.5 4.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>', down: '<path d="M9 3v11M4.5 9.5L9 14l4.5-4.5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>', star: '<circle cx="9" cy="9" r="6" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M6.5 9.2l1.8 1.8 3.4-3.6" fill="none" stroke="currentColor" stroke-width="1.6"/>', rain: '<path d="M9 3c2.5 3.4 4 5.6 4 7.6a4 4 0 01-8 0C5 8.6 6.5 6.4 9 3z" fill="none" stroke="currentColor" stroke-width="1.6"/>' };
    h += `<section class="sec"><h2>What is changing</h2><ul class="changes">${ch.map(([i, t]) => `<li><svg viewBox="0 0 18 18" aria-hidden="true">${ICON[i]}</svg><span>${esc(t)}</span></li>`).join('')}</ul></section>`;
    // The five days chart.
    if (p.days && p.days.length) {
      const fd = C.fiveDay(p, d);
      h += `<section class="sec"><h2>Five days</h2><figure class="figure">${fd.svg}<figcaption>${SS.isForecast(SS.level(p, 0))
        ? `Dots: the day's score, 0 to 100, on the level bands. Lines, from tomorrow: the range across three rain forecasts; the taller the line, the less sure the day.${fd.outside ? ` On ${fd.outside} day${fd.outside === 1 ? '' : 's'} here the score sits outside that range, because days 3 to 5 combine each overflow's chance across the forecasts.` : ''} Bars: rain in the two days to midday.`
        : 'Rain in the two days to midday each day. There is no spill score here.'}</figcaption></figure></section>`;
    }
    // Conditions: measurements and estimates, labelled as which.
    const g = window.SS_LEVELS && SS_LEVELS[p.id], wt = SS.waterTemp(p, d);
    const last = g && g.readings.length ? g.readings[g.readings.length - 1] : null;
    h += `<section class="sec"><h2>Conditions ${esc(dayName(d, false))}</h2><dl class="conds">
      <div class="cond"><dt>Water</dt><dd>${wt != null ? `${Math.round(wt)}<small> °C</small>` : '<small>No estimate</small>'}</dd><dd class="note">${wt != null ? 'Estimated, give or take 3 °C' : 'Not estimated for this place'}</dd></div>
      <div class="cond"><dt>Rain</dt><dd>${day ? Math.round(day.rain) : '–'}<small> mm</small></dd><dd class="note">Forecast, two days to midday</dd></div>
      <div class="cond"><dt>River level</dt><dd>${last && d === 0 ? `${last[1].toFixed(2)}<small> m</small>` : '<small>–</small>'}</dd><dd class="note">${last ? (d === 0 ? `Measured at ${esc(g.station)}, ${g.km} km away` : 'Measured today only') : 'No gauge matched'}</dd></div></dl>
      ${last && d === 0 ? `<figure class="figure">${C.gauge(g) || ''}<figcaption>River level at ${esc(g.station)} over the last week. Shaded: its usual range, ${g.low} to ${g.high} m. A separate hazard from pollution: fast or high water is dangerous to swim in.</figcaption></figure>` : ''}</section>`;
    // Upstream (A's table), by weight; the open place's overflows are also drawn on the map.
    if (p.level !== SS.NO_OVERFLOWS && cons.length) {
      const shown = cons.filter(o => o.w >= 0.005 || o.st === 1).slice(0, 8);
      h += `<section class="sec"><h2>Upstream<span class="muted">${p.now && p.now.upstream ? `${p.now.upstream} monitored overflows` : `${cons.length} overflows`}</span></h2>
        <table class="ups"><thead><tr><th>Overflow</th><th>${d === 0 ? 'Now' : `Chance ${esc(dayShort(d))}`}</th><th class="r">Weight</th></tr></thead><tbody>
        ${shown.map(o => { const s = overflowState(o), ch2 = o.p ? Math.round(o.p[d] * 100) : null;
          return `<tr><td><b>${esc(SS.plainName(o.name))}</b><br><span class="muted">${o.km != null ? `${o.km.toFixed(1)} km upstream` : ''}${o.h != null ? `, about ${o.h < 1 ? 'under an hour' : Math.round(o.h) + ' h'} away` : ''}</span></td>
          <td>${d === 0 ? `<span class="st ${s.k === 'dis' ? 's1' : ''}">${C.tri(s.k)}${esc(s.t)}</span>` : `<span class="st">${C.tri('fc')}${ch2 != null ? ch2 + '%' : '–'}</span>`}</td>
          <td class="r num">${Math.round(o.w * 100)}%</td></tr>`; }).join('')}</tbody></table>
        <details class="more"><summary>What weight and chance mean</summary><p>${esc(SS.WEIGHT_SAID)}</p><p>Chance: the modelled chance that the overflow spills that day, from the rain forecast and its own spill record. Live status is shown for today only.</p></details></section>`;
    } else if (p.level === SS.NO_OVERFLOWS) {
      h += `<section class="sec"><h2>Upstream</h2><p>${esc(SS.FOUND_NONE)}, so there is no spill score here. ${esc(SS.OTHER_RISKS)}</p></section>`;
    }
    // The photograph (B): never larger than it can bear; without colour while the risk is raised.
    if (p.photo) {
      h += `<section class="sec"><figure class="photo${raised(l) ? ' grey' : ''}"><div class="ph"><img loading="lazy" src="${photoUrl(p)}" alt="${esc(p.photo.title || p.name)}"></div>
        <figcaption>${esc(p.photo.caption || p.photo.title || '')} Photo: ${esc(p.photo.credit)}, ${esc(p.photo.licence_name)}, ${esc(SS.F.dms.format(new Date(p.photo.taken)))} ${new Date(p.photo.taken).getFullYear()}.${raised(l) ? ' Shown without colour while the risk here is raised.' : ''}</figcaption></figure></section>`;
    }
    // The record (Oura's sleep-stage idea).
    const past = C.pastLevels(p.id);
    if (past) h += `<section class="sec"><h2>Since November</h2><figure class="figure">${past.svg}<figcaption>The level each day as issued that evening. ${SS.LEVELS.filter(x => past.counts[x]).map(x => `${past.counts[x]} ${x}`).join(', ')}, of ${past.days} days.</figcaption></figure></section>`;
    const smp = SS.D.samples[p.id.replace(/^bw-/, '')];
    if (smp && smp.length) {
      const over = smp.filter(r => r[1] > 900).length, lastS = smp[smp.length - 1];
      h += `<section class="sec"><h2>Lab samples in 2026</h2><p>${smp.length} samples by the Environment Agency, ${over} over 900 E. coli per 100 ml. The last, on ${esc(SS.F.dm.format(SS.dateOf(lastS[0])))}, found ${lastS[2] === '<' ? 'under ' : lastS[2] === '>' ? 'over ' : ''}${lastS[1].toLocaleString()}.</p><p class="small muted">Past samples, not today's water. ${esc(SS.inSeason() ? '' : SS.ECOLI_OFF)}</p></section>`;
    }
    h += trust();
    return h;
  }

  /* ---- Rendering and routes -------------------------------------------------------------------------------------- */
  function renderView(keepScroll) {
    const v = $('#view'), panel = $('#panel'), y = panel.scrollTop, wy = window.scrollY;
    let h;
    if (S.route === 'place') h = viewPlace(S.place);
    else if (S.route === 'area') h = viewArea(S.area);
    else if (S.route === 'search') h = viewSearch($('#q').value || S.q);
    else h = viewHome();
    v.innerHTML = h;
    if (keepScroll) { panel.scrollTop = y; window.scrollTo(0, wy); }
    const ts = $('#typesel'); if (ts) ts.onchange = () => { document.documentElement.dataset.type = ts.value; try { localStorage.setItem('ss2-type', ts.value); } catch (e) {} if (S.map) S.map.setFont(ts.value); };
  }
  function route() {
    const hsh = location.hash.replace(/^#\/?/, '');
    const [a, b] = hsh.split('/');
    const prevPlace = S.place;
    document.body.classList.remove('r-map', 'r-search', 'r-place');
    if (a === 'place' && b) { S.route = 'place'; S.place = decodeURIComponent(b); document.body.classList.add('r-place'); }
    else if (a === 'area' && b) { S.route = 'area'; S.area = decodeURIComponent(b); S.place = null; }
    else if (a === 'search') { S.route = 'search'; S.place = null; document.body.classList.add('r-search'); }
    else if (a === 'map') { S.route = 'home'; S.place = null; document.body.classList.add('r-map'); }
    else { S.route = 'home'; S.place = null; }
    document.querySelectorAll('.tabs a').forEach(t => t.toggleAttribute('aria-current', false));
    const tab = document.querySelector(`.tabs a[data-tab="${a === 'map' ? 'map' : a === 'search' ? 'search' : 'today'}"]`); if (tab) tab.setAttribute('aria-current', 'page');
    renderView();
    drawTimelines();
    $('#panel').scrollTop = 0; window.scrollTo(0, 0);
    if (S.map) {
      S.map.setTime({ place: S.place });
      if (a === 'map') setTimeout(() => S.map.map.resize(), 0);
      if (S.place && S.place !== prevPlace) S.focusPlace(S.place);
    }
    const p = S.place && SS.byId[S.place];
    document.title = p ? `${p.name}: ${SS.levelWord(lvl(p, 0))} | SwimSignal` : 'SwimSignal: pollution risk where you swim';
  }
  window.addEventListener('hashchange', route);

  document.addEventListener('click', e => {
    const s = e.target.closest('[data-save]');
    if (s) { const on = SS.toggleSaved(s.dataset.save); s.setAttribute('aria-pressed', on); s.textContent = on ? 'Saved' : 'Save'; return; }
    if (e.target.closest('[data-share]')) { const u = location.href; (navigator.clipboard ? navigator.clipboard.writeText(u) : Promise.reject()).then(() => { e.target.closest('[data-share]').textContent = 'Link copied'; }, () => {}); return; }
    if (e.target.closest('[data-locate]') || e.target.closest('#locbtn')) { locate(); return; }
    const q = e.target.closest('[data-q]'); if (q) { $('#q').value = q.dataset.q; S.q = q.dataset.q; renderView(); return; }
  });
  $('#q').addEventListener('input', () => { S.q = $('#q').value; if (S.route !== 'search') { location.hash = '#/search'; } else renderView(true); setTimeout(() => $('#q').focus()); });

  function locate() {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(pos => {
      S.near = { lat: pos.coords.latitude, lon: pos.coords.longitude };
      if (S.map) S.map.map.flyTo({ center: [S.near.lon, S.near.lat], zoom: 9, duration: reduced ? 0 : 1200 });
      renderView(true);
    }, () => { const b = document.querySelector('[data-locate]'); if (b) b.insertAdjacentHTML('afterend', '<p class="small muted">Your location was not available. Search for a town instead.</p>'); }, { timeout: 8000 });
  }

  /* ---- The map's key ---------------------------------------------------------------------------------------------- */
  function keyHTML() {
    const lv = SS.LEVELS.map(l => `<li>${C.mark(l, 22)}<span>${esc(SS.levelWord(l))}</span></li>`).join('');
    return `<h3>Places: pollution risk, forecast</h3><ul>${lv}
      <li>${C.mark(SS.NO_OVERFLOWS, 22)}<span>${esc(SS.FOUND_NONE)}: not a level, not counted as low</span></li>
      <li>${C.mark(null, 22)}<span>No forecast in this update</span></li>
      <li>${C.diamond(22)}<span>Official advice against bathing (Environment Agency)</span></li></ul>
      <h3>Sewage overflows: live status</h3><ul>
      <li>${C.tri('dis', 16)}<span>Discharging at the last poll</span></li><li>${C.tri('stop', 16)}<span>Stopped in the last 48 hours</span></li><li>${C.tri('none', 16)}<span>No current reading: could be spilling unseen</span></li></ul>
      <p class="note">${S.day === 0 ? `${SS.discharging.toLocaleString()} of ${SS.D.overflows.length.toLocaleString()} monitored overflows discharging at the last poll. Shown from zoom 9; discharging ones from further out.` : 'Overflow status is live, so it is shown for today only. On other days the open place\'s overflows show their chance of spilling.'}</p>
      <h3>Rivers</h3><p class="note" style="margin-top:0">Every river in Great Britain from OS Open Rivers, drawn wider the more river flows into it.</p>
      ${S.map && !S.map.withOsm ? '<p class="note"><b>Street map unavailable.</b> Showing rivers, land and lakes only.</p>' : ''}`;
  }
  const keyBtn = $('#keybtn');
  keyBtn.addEventListener('click', () => { const k = $('#key'), open = k.hidden; k.hidden = !open; keyBtn.setAttribute('aria-expanded', open); if (open) k.innerHTML = keyHTML(); });

  window.App = { S, route, renderView, drawTimelines, setDay, keyHTML, isPhone, reduced };
  route();
})();
