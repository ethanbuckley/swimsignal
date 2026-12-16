/* Prototype B: home (first visit), your places (returning) and the map. */
(function () {
  const SS = window.SS, D = SS.D;
  const { esc, $, $$, lv, mark, kind, thumb, card, row, rail, railCtl, wireRails, search, placeMeta, href, TOWNS, mapStyle, issuedHTML, dlong } = window.B;
  const LEVELS = ['low', 'moderate', 'high', 'very high'];
  const LVAR = { low: '--low', moderate: '--mod', high: '--high', 'very high': '--vhigh', none: '--none', unknown: '--unk' };

  function distBar(day) {
    const c = SS.counts(day);
    const parts = [['low', c.low], ['moderate', c.moderate], ['high', c.high], ['very high', c['very high']], ['none', c.none], ['unknown', c.unknown]];
    const lvOf = k => k === 'none' ? SS.NO_OVERFLOWS : k === 'unknown' ? null : k;
    return `<div class="dist"><div class="dist-bar" aria-hidden="true">${parts.filter(x => x[1]).map(([k, n]) => `<span style="flex:${n};background:var(${LVAR[k]})${k === 'unknown' ? ';background:repeating-linear-gradient(90deg,var(--unk) 0 3px,transparent 3px 5px)' : ''}"></span>`).join('')}</div>
      <ul class="dist-key">${parts.filter(x => x[1]).map(([k, n]) => `<li>${lv(lvOf(k), { short: true, size: 14, text: k === 'none' ? 'Nothing monitored upstream' : undefined })}<b>${n}</b></li>`).join('')}</ul></div>`;
  }

  // ---------- home: a first visit ----------
  function weekendIndex() {
    const i = SS.dates.findIndex(d => [0, 6].includes(SS.dateOf(d).getUTCDay()));
    return i < 0 ? SS.dates.length - 1 : i;
  }
  function lowOn(day) {
    const seen = {};
    return SS.places.filter(p => SS.level(p, day) === 'low')
      .map(p => ({ p, s: (p.photo ? 0 : 2) + (p.days || []).slice(1, 4).filter(d => d.level !== 'low').length * 0.5 + (p.source === 'openstreetmap' ? 0.3 : 0) }))
      .sort((a, b) => a.s - b.s)
      .filter(({ p }) => { seen[p.area] = (seen[p.area] || 0) + 1; return seen[p.area] <= 2; })
      .map(x => x.p);
  }

  function home(main) {
    const c0 = SS.counts(0);
    const wk = weekendIndex(), wkDate = SS.dates[wk];
    const wkName = SS.F.wd.format(SS.dateOf(wkDate));
    const lows = lowOn(wk).slice(0, 12);
    const nKind = {
      river: SS.places.filter(p => p.kind === 'river').length, lake: SS.places.filter(p => p.kind === 'lake').length,
      des: SS.places.filter(p => p.source === 'designated' || p.source === 'sepa').length, none: c0.none,
    };
    const areas = [...new Set(SS.places.map(p => p.area))].sort();
    const areaPick = a => { const ps = SS.places.filter(p => p.area === a); return ps.filter(p => p.photo && SS.level(p, 0) === 'low')[0] || ps.filter(p => p.photo && !window.B.raised(p))[0] || ps.find(p => p.photo) || ps[0]; };

    main.innerHTML = `
    <section class="home-hero">
      <div class="hero-text">
        <p class="hero-kicker">Rivers, lakes and bathing waters in the UK and Ireland</p>
        <h1 class="hero-title">Sewage pollution risk where you swim, five days ahead</h1>
        <p class="hero-sub">A free forecast for ${SS.places.length} swimming places, made from rain, sewage overflows and their live status. No account needed.</p>
        <div id="home-search"></div>
        <div class="near" id="near">
          <span class="muted">Or start from</span>
          <button class="btn" type="button" id="locate"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="3.5"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4"/></svg>My location</button>
          <label class="vh" for="town">A town</label>
          <select id="town"><option value="">A town…</option>${TOWNS.map(t => `<option>${esc(t.name)}</option>`).join('')}</select>
        </div>
        <div id="near-out" hidden></div>
        <div class="hero-picks"><p class="small"><b>Low risk on ${esc(wkName)}</b> · <a href="#/map?day=${wk}&low=1">all ${SS.counts(wk).low} on the map</a></p>
          <div class="hp-row">${lows.filter(p => p.photo).slice(0, 3).map(p => `<a class="hp" href="${href(p)}">${thumb(p, { day: wk, alt: false })}<span>${esc(shortName(p))}</span></a>`).join('')}</div></div>
        <div class="today-sum">
          <h2>Today, across all ${SS.places.length} places</h2>
          ${distBar(0)}
          ${issuedHTML(`<span>${esc(SS.CAVEAT)}</span>`)}
        </div>
      </div>
      <div class="hero-map">
        <div class="mapbox" id="home-map"></div>
        <a class="btn map-open" href="#/map">Open the full map</a>
        <p class="map-note"><b>The fuller the ring, the higher the risk.</b><span class="mn-more"> A ring with a bar: no monitored overflow found upstream. Dashed: no forecast.</span></p>
      </div>
    </section>

    <section class="section" id="rail-weekend-sec"><div class="wrap">
      <div class="sec-head"><div><h2>Low risk on ${esc(wkName)}</h2><p>${lows.length ? `${SS.counts(wk).low} places are forecast at low risk on ${esc(dlong(wkDate))}. Four days ahead is less certain than tomorrow: look again on the day.` : ''}</p></div><div class="aside">${railCtl('rail-weekend')}</div></div>
      ${rail('rail-weekend', lows.map(p => card(p, { day: wk, when: SS.dayShort(wkDate) })).join(''), `Places at low risk on ${wkName}`)}
      <p class="small" style="margin-top:6px"><a href="#/map?day=${wk}&low=1">All ${SS.counts(wk).low} on the map</a></p>
    </div></section>

    <section class="section"><div class="wrap">
      <div class="sec-head"><div><h2>Find somewhere new</h2><p>By the kind of water, or by area.</p></div></div>
      <div class="ways">
        <a class="way" href="#/map?k=river"><svg viewBox="0 0 54 54" aria-hidden="true"><path class="glyph-line" d="M8 6c10 6 2 14 14 18s20 4 12 14-2 12 6 12"/><path class="glyph-ink" d="M4 48h12"/></svg><h3>Rivers</h3><p>${nKind.river} places: pools, weirs and beaches on rivers and becks</p></a>
        <a class="way" href="#/map?k=lake"><svg viewBox="0 0 54 54" aria-hidden="true"><path class="glyph-fill" d="M10 30c0-9 9-16 19-15s16 8 15 16-9 12-18 11-16-4-16-12z"/><path class="glyph-ink" d="M14 12 22 4l5 5 4-3 8 6"/></svg><h3>Lakes</h3><p>${nKind.lake} lakes, tarns, lochs and ponds</p></a>
        <a class="way" href="#/map?des=1"><svg viewBox="0 0 54 54" aria-hidden="true"><path class="glyph-ink" d="M27 6 44 12v12c0 10-7 17-17 21-10-4-17-11-17-21V12z"/><path class="glyph-line" d="M17 28c3 0 3-2 5-2s3 2 5 2 3-2 5-2 3 2 5 2"/></svg><h3>Bathing waters</h3><p>${nKind.des} designated sites, sampled and rated by the Environment Agency or SEPA</p></a>
        <a class="way" href="#/map?none=1"><svg viewBox="0 0 54 54" aria-hidden="true"><circle class="glyph-teal" cx="27" cy="27" r="17"/><path class="glyph-teal" d="M17 27h20"/></svg><h3>Nothing monitored upstream</h3><p>${nKind.none} places where the trace found no monitored overflow upstream. Not a clean bill: other risks apply.</p></a>
      </div>
      <div class="areas" style="margin-top:28px">${areas.map(a => { const ps = SS.places.filter(p => p.area === a); const low = ps.filter(p => SS.level(p, 0) === 'low').length; return `<a class="area" href="#/map?area=${encodeURIComponent(a)}">${thumb(areaPick(a), { alt: false })}<span><b>${esc(a)}</b><span class="c">${ps.length} place${ps.length === 1 ? '' : 's'} · ${low} at low risk today</span></span><span class="go" aria-hidden="true">›</span></a>`; }).join('')}</div>
    </div></section>

    <section class="section" id="how"><div class="wrap">
      <div class="sec-head"><div><h2>How the forecast works</h2><p>Sewage overflows spill into rivers after heavy rain. The forecast follows that water downstream to each place.</p></div></div>
      <div class="science">
        <ol class="sci-steps">
          <li><div><b>Rain, forecast for five days</b><p>Three runs of the rain forecast, for the catchment above each place. When they disagree, the forecast says so.</p></div></li>
          <li><div><b>Overflows upstream, and whether they are spilling</b><p>${D.overflows.length.toLocaleString('en-GB')} monitored storm overflows, with live status from the water companies. ${SS.discharging.toLocaleString('en-GB')} were discharging at the last poll.</p></div></li>
          <li><div><b>The water's journey</b><p>Each overflow is weighted by how far and how long its water travels to the place, and how much it is diluted on the way.</p></div></li>
          <li><div><b>A level, and what to do</b><p>Low, moderate, high or very high risk, with one sentence on what to do. A poor bathing-water rating or official advice can raise it.</p></div></li>
        </ol>
        <figure class="sci-fig">${scienceFigure()}<figcaption>River Wharfe above Burnsall tonight: five monitored overflows upstream, one discharging. Its water is expected to have passed Burnsall by early Friday.</figcaption></figure>
      </div>
      <div class="trust">
        <div><b>What it rests on</b><p>Rain forecasts, live overflow status, spill records and Environment Agency ratings and advice. It is a model's estimate: a forecast, not a water test.</p></div>
        <div><b>What it cannot see</b><p>Overflows that do not report, farm runoff, algae, wildlife and other bathers. ${esc(SS.OTHER_RISKS.replace(/^Other risks apply: [^.]+\. /, ''))}</p></div>
        <div><b>How fresh it is</b><p>This forecast was issued at ${SS.clock(SS.ISSUED)} on ${esc(dlong(SS.TODAY))}. Every place shows its issue time beside the level, and says so when it is out of date.</p></div>
      </div>
    </div></section>`;

    search($('#home-search'), { big: true, placeholder: 'Search a place, river or area' });
    const m = SSMap.create($('#home-map'), { style: mapStyle({ clusterUntil: 7, noLabels: false }), places: SS.places, center: [-3.2, 54.3], zoom: 5.4, onPick: p => { if (p) location.hash = href(p); }, label: 'Map of the 142 places and today\'s level at each. The same places are in the search and the lists.' });
    requestAnimationFrame(() => m.fit(SS.places.filter(p => p.lat < 57.8), 46, 7));
    wireRails(main);

    const out = $('#near-out');
    function showNear(pt, label) {
      const ps = SS.places.map(p => ({ p, km: SS.distanceKm(pt, p) })).sort((a, b) => a.km - b.km).slice(0, 4);
      out.hidden = false;
      out.innerHTML = `<p class="small muted" style="margin-bottom:2px">Nearest to ${esc(label)}, today</p><div class="rows">${ps.map(x => row(x.p, { right: SS.miles(x.km) })).join('')}</div><p class="small" style="margin-top:8px"><a href="#/map?near=${encodeURIComponent(label)}&lat=${pt.lat.toFixed(3)}&lon=${pt.lon.toFixed(3)}">More near ${esc(label)} on the map</a></p>`;
      m.fit(ps.map(x => x.p).concat([pt]), 50, 10);
    }
    $('#town').addEventListener('change', e => { const t = TOWNS.find(t => t.name === e.target.value); if (t) showNear(t, t.name); else out.hidden = true; });
    $('#locate').addEventListener('click', () => {
      if (!navigator.geolocation) { $('#town').focus(); return; }
      navigator.geolocation.getCurrentPosition(pos => showNear({ lat: pos.coords.latitude, lon: pos.coords.longitude }, 'you'),
        () => { out.hidden = false; out.innerHTML = '<p class="small muted">Your location was not shared. Choose a town instead.</p>'; $('#town').focus(); }, { timeout: 8000 });
    });
    return m;
  }

  // A drawn diagram of how spill water reaches a place, with Burnsall's real figures.
  function scienceFigure() {
    const c = D.contributors['wharfe-burnsall'] || [];
    const g = c.find(o => o.st === 1) || c[0];
    return `<svg viewBox="0 0 520 250" role="img" aria-label="Diagram: rain falls on the catchment, an overflow upstream spills into the river, and the water travels downstream to the swimming place.">
      <defs><pattern id="rainp" width="10" height="12" patternUnits="userSpaceOnUse"><path d="M3 0l-2 6" stroke="var(--fresh)" stroke-width="1.4" stroke-linecap="round"/></pattern></defs>
      <path d="M0 150 70 92l38 28 52-60 64 50 46-30 70 70H0z" fill="var(--paper-2)"/>
      <rect x="40" y="10" width="200" height="56" fill="url(#rainp)" opacity=".8"/>
      <text x="40" y="82" style="font-size:13px">Rain on the catchment</text>
      <path d="M30 160C110 150 140 210 230 200S360 150 500 214" fill="none" stroke="var(--fresh)" stroke-width="9" stroke-linecap="round" opacity=".85"/>
      <circle cx="176" cy="196" r="8" fill="var(--vhigh)"/><circle cx="176" cy="196" r="14" fill="none" stroke="var(--vhigh)" stroke-width="1.6" opacity=".6"/>
      <text x="152" y="232" class="lab-strong" style="font-size:13px">${esc(g ? SS.plainName(g.name) : 'An overflow')}</text>
      <text x="152" y="247" style="font-size:12px">discharging at the last poll</text>
      <path d="M196 182c60-30 130-18 196 2" fill="none" stroke="var(--ink-2)" stroke-width="1.4" stroke-dasharray="4 4" marker-end="url(#arr)"/>
      <defs><marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 10 5 0 10z" fill="var(--ink-2)"/></marker></defs>
      <text x="250" y="160" style="font-size:13px">${g ? `${g.km ? g.km.toFixed(1) + ' km, ' : ''}about ${Math.round(g.h)} h downstream` : 'downstream'}</text>
      <circle cx="420" cy="196" r="10" fill="none" stroke="var(--ink)" stroke-width="2.4"/><circle cx="420" cy="196" r="4" fill="var(--ink)"/>
      <text x="440" y="178" class="lab-strong" style="font-size:13px">Burnsall</text>
      <text x="440" y="193" style="font-size:12px">the swimming place</text>
    </svg>`;
  }

  // ---------- your places: a returning swimmer ----------
  function you(main) {
    const own = SS.saved().length > 0;
    const ids = SS.demoSaved();
    const ps = ids.map(id => SS.byId[id]).filter(Boolean);
    // best day this week across the saved places: most at low risk, then the lowest total
    const dayScore = SS.dates.map((d, i) => ({ i, low: ps.filter(p => SS.level(p, i) === 'low').length, tot: ps.reduce((a, p) => a + SS.rankOf(p, i), 0) }));
    const best = [...dayScore].sort((a, b) => b.low - a.low || a.tot - b.tot)[0];
    const alerts = [];
    for (const p of ps) {
      if (p.official && p.official.restricts) alerts.push({ k: 'official', p, t: `${p.official.publisher} advises against bathing`, d: p.official.brief });
      for (const o of (D.contributors[p.id] || []).filter(o => o.st === 1 && o.w >= 0.02).slice(0, 2)) {
        const s = window.B.fmtStamp(o.ls);
        alerts.push({ k: 'live', p, t: `${window.B.ovName(o.name)} discharging${s ? ' since ' + s.text : ''}`, d: `${o.km ? o.km.toFixed(1) + ' km' : 'Upstream'} upstream, about ${Math.round(o.h)} h away. ${Math.round(o.w * 100)}% weight.` });
      }
      const vh = (p.days || []).filter(d => d.level === 'very high').length;
      if (vh >= 3) alerts.push({ k: 'forecast', p, t: `Very high risk on ${vh} of the next five days`, d: SS.clearsLine(p) ? SS.clearsLine(p) + '.' : '' });
    }
    const near = SS.places.filter(q => !ids.includes(q.id)).map(q => ({ q, km: Math.min(...ps.map(p => SS.distanceKm(p, q))) }))
      .filter(x => x.km < 45).sort((a, b) => SS.rankOf(a.q, 0) - SS.rankOf(b.q, 0) || a.km - b.km).slice(0, 10);
    const nearestTo = q => ps.map(p => ({ p, km: SS.distanceKm(p, q) })).sort((a, b) => a.km - b.km)[0];

    main.innerHTML = `<div class="wrap you">
      <div class="you-head">
        <div><h1>Your places</h1><p class="muted">${own ? `Saved on this device. No account needed.` : `Three example places, until you save your own with the Save button on any place. Saved on this device only.`}</p></div>
        ${issuedHTML()}
      </div>
      <div class="you-grid">
        <div>
          <h2 class="sub-h">Since you last looked</h2>
          <ul class="saved-list">${ps.map(p => savedRow(p)).join('')}</ul>
        </div>
        <aside class="you-side">
          <div class="side-block">
            <h2 class="sub-h">Best day this week</h2>
            <p class="bestday"><b>${esc(best.i === 0 ? 'Today' : best.i === 1 ? 'Tomorrow' : SS.F.wd.format(SS.dateOf(SS.dates[best.i])))}</b>, ${esc(SS.F.dm.format(SS.dateOf(SS.dates[best.i])))}</p>
            <p class="muted small">${best.low} of your ${ps.length} places at low risk${best.i >= 2 ? '. Further ahead is less certain: look again nearer the day' : ''}.</p>
            <div class="bestgrid" role="table" aria-label="Your places over five days">
              <div role="row" class="bg-h"><span role="columnheader"><span class="vh">Place</span></span>${SS.dates.map((d, i) => `<span role="columnheader"${i === best.i ? ' class="on"' : ''}>${esc(SS.dayShort(d))}</span>`).join('')}</div>
              ${ps.map(p => `<div role="row"><span role="rowheader">${esc(shortName(p))}</span>${SS.dates.map((d, i) => `<span role="cell"${i === best.i ? ' class="on"' : ''}>${mark(SS.level(p, i), 16)}<span class="vh">${esc(SS.levelWord(SS.level(p, i)))}</span></span>`).join('')}</div>`).join('')}
            </div>
          </div>
          <div class="side-block">
            <h2 class="sub-h">Alerts for your places</h2>
            ${alerts.length ? `<ul class="alerts">${alerts.map(a => `<li class="al-${a.k}">${kind(a.k)}<a href="${href(a.p)}">${esc(shortName(a.p))}</a><b>${esc(a.t)}</b>${a.d ? `<span class="muted small">${esc(a.d)}</span>` : ''}</li>`).join('')}</ul>` : `<p class="muted">Nothing new: no overflow upstream of your places is discharging, and no official advice applies.</p>`}
          </div>
        </aside>
      </div>
      <section class="section" style="border-bottom:0">
        <div class="sec-head"><div><h2>Near your places</h2><p>Within 28 miles of a place you saved, lowest risk today first.</p></div><div class="aside">${railCtl('rail-near')}</div></div>
        ${rail('rail-near', near.map(x => { const n = nearestTo(x.q); return card(x.q, { meta: `${SS.miles(n.km)} from ${shortName(n.p)}` }); }).join(''), 'Places near your saved places')}
      </section>
    </div>`;
    wireRails(main);
  }
  const shortName = p => p.name.replace(/^River |^Lake /, '').replace(/, Caton$/, '');

  function savedRow(p) {
    const l0 = SS.level(p, 0);
    const ch = SS.changeSince(p.id);
    // changeSince compares the spill level right now; where today's level is set by something else, say which.
    let chText = ch ? ch.text.replace('since on ', 'since ') : null;
    if (ch && ch.now !== l0) chText = 'Sewage spills right now: ' + chText[0].toLowerCase() + chText.slice(1);
    const arrow = !ch || ch.same ? '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8h10" /></svg>' : ch.up ? '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 13V3M4 7l4-4 4 4"/></svg>' : '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3v10M4 9l4 4 4-4"/></svg>';
    return `<li class="saved">
      <a class="saved-th" href="${href(p)}" tabindex="-1" aria-hidden="true">${thumb(p, { alt: false })}</a>
      <div class="saved-main">
        <a class="saved-name" href="${href(p)}">${esc(p.name)}</a>
        <span class="muted small">${esc(placeMeta(p))}</span>
        <div class="saved-lv">${window.B.restricts(p) ? window.B.lvOrAdvice(p, 0) + '<br>' : ''}${lv(l0, { text: SS.headline(p, 0), size: 20 })}</div>
        ${chText ? `<p class="saved-ch ${ch.same ? '' : ch.up ? 'up' : 'down'}">${arrow}<span>${esc(chText)}</span></p>` : ''}
        <p class="small saved-act">${esc(SS.action(p, 0))}</p>
      </div>
      <div class="saved-days">${window.B.strip5(p)}<a class="small" href="${href(p)}/days">Five days</a></div>
    </li>`;
  }

  // ---------- the map ----------
  function parseQ() {
    const q = (location.hash.split('?')[1] || '');
    return Object.fromEntries(new URLSearchParams(q));
  }
  function mapView(main) {
    const q = parseQ();
    const f = { k: q.k || 'all', des: q.des === '1', low: q.low === '1', none: q.none === '1', area: q.area || '', day: Math.min(4, +q.day || 0) };
    const town = q.lat ? { name: q.near || 'there', lat: +q.lat, lon: +q.lon } : null;
    const counts = i => SS.counts(i);
    const daysw = () => `<div class="daysw" role="group" aria-label="Day">${SS.dates.map((d, i) => `<button type="button" data-day="${i}" aria-pressed="${i === f.day}">${esc(SS.dayShort(d))}<small>${counts(i).low} low</small></button>`).join('')}</div>`;
    main.innerHTML = `<div class="mapview">
      <div class="mv-map"><div class="mapbox" id="mv-map"></div>
        <div class="mv-mobilebar"><div class="row"><div id="mv-search-m"></div><button class="btn" type="button" id="mv-filt-m" aria-controls="mv-side">Filters</button></div>${daysw()}</div>
        <div class="legend" aria-label="Key"><span class="lt">Pollution risk</span>${LEVELS.map(l => lv(l, { short: true, size: 15 })).join('')}${lv(SS.NO_OVERFLOWS, { size: 15, text: 'Nothing monitored upstream' })}${lv(null, { size: 15, text: 'No forecast' })}<span class="lv lv-advice"><span class="adv-sq"></span><span>Red square: advice against bathing</span></span></div>
        <div class="map-zoom"><button type="button" data-z="1" aria-label="Zoom in">+</button><button type="button" data-z="-1" aria-label="Zoom out">−</button></div>
        <div id="pop"></div>
      </div>
      <aside class="mv-side" id="mv-side" aria-label="Places in view">
        <button type="button" class="sheet-handle" id="sheet-handle" aria-expanded="false" aria-controls="mv-list"><span id="sheet-title">Places in view</span></button>
        <div class="mv-head" id="mv-head">
          <h1>${f.area ? esc(f.area) : 'Places to swim'}</h1>
          <div id="mv-search"></div>
          ${daysw()}
          <div class="filters">
            <div class="seg" role="group" aria-label="Kind of water">${[['all', 'All'], ['river', 'Rivers'], ['lake', 'Lakes']].map(([k, w]) => `<button type="button" data-k="${k}" aria-pressed="${f.k === k}">${w}</button>`).join('')}</div>
            <label class="chk"><input type="checkbox" data-f="low"${f.low ? ' checked' : ''}>Low risk that day</label>
            <label class="chk"><input type="checkbox" data-f="des"${f.des ? ' checked' : ''}>Bathing waters</label>
            <label class="chk"><input type="checkbox" data-f="none"${f.none ? ' checked' : ''}>Nothing monitored upstream</label>
            ${f.area ? `<a class="small" href="#/map">All areas</a>` : ''}
          </div>
        </div>
        <div class="mv-count" id="mv-count"></div>
        <div class="mv-list" id="mv-list"></div>
      </aside>
    </div>`;

    const side = $('#mv-side'), list = $('#mv-list');
    const phone = () => matchMedia('(max-width: 760px)').matches;
    // On a phone the filters live inside the sheet: move the head in there.
    if (phone()) { const h = $('#mv-head'); h.classList.add('in-sheet'); }
    const filtered = () => SS.places.filter(p => (f.k === 'all' || p.kind === f.k) && (!f.des || p.source === 'designated' || p.source === 'sepa')
      && (!f.low || SS.level(p, f.day) === 'low') && (!f.none || p.level === SS.NO_OVERFLOWS) && (!f.area || p.area === f.area));
    let sel = null;
    const m = SSMap.create($('#mv-map'), {
      style: mapStyle(), places: filtered(), center: [-2.6, 54.0], zoom: 5.6, pickNothing: true,
      onPick: p => pick(p, true), onDraw: () => schedule(),
      label: 'Map of swimming places with the level for the chosen day. The list beside the map holds the same places in text.',
    });
    m.setDay(f.day);
    let tmr = null;
    function schedule() { clearTimeout(tmr); tmr = setTimeout(updateList, 90); }
    function inView() {
      const w = m.st.w, h = m.st.h;
      return m.st.places.filter(p => { const [x, y] = m.project(p.lon, p.lat); return x >= 0 && y >= 0 && x <= w && y <= h; });
    }
    let lastKey = '';
    function updateList() {
      if (!document.body.contains(list)) return;
      const ps = inView();
      const ref = town || null;
      ps.sort((a, b) => ref ? SS.distanceKm(ref, a) - SS.distanceKm(ref, b) : SS.rankOf(a, f.day) - SS.rankOf(b, f.day) || a.name.localeCompare(b.name));
      const k = f.day + ':' + ps.map(p => p.id).join(',') + ':' + sel;
      if (k === lastKey) return; lastKey = k;
      const dayW = f.day === 0 ? 'today' : SS.dayWord(SS.dates[f.day]);
      $('#mv-count').innerHTML = `<span>${ps.length} place${ps.length === 1 ? '' : 's'} in view, ${ref ? 'nearest ' + esc(ref.name) + ' first' : 'lowest risk first'}</span><span>${esc(dayW[0].toUpperCase() + dayW.slice(1))}</span>`;
      $('#sheet-title').textContent = `${ps.length} place${ps.length === 1 ? '' : 's'} in view · ${SS.dayShort(SS.dates[f.day])}`;
      list.innerHTML = ps.length ? `<div class="rows">${ps.slice(0, 80).map(p => row(p, { day: f.day, short: false, cls: p.id === sel ? 'sel' : '', right: ref ? SS.miles(SS.distanceKm(ref, p)) : null })).join('')}</div>`
        : `<p class="muted" style="padding:16px 0">No place in view matches. Zoom out or change the filters.</p>`;
    }
    function pick(p, fromMap) {
      const pop = $('#pop');
      if (!p) { sel = null; m.select(null); pop.innerHTML = ''; lastKey = ''; schedule(); return; }
      sel = p.id; m.select(p.id); lastKey = ''; schedule();
      const l = SS.level(p, f.day);
      const [x, y] = m.project(p.lon, p.lat);
      const left = Math.max(10, Math.min(m.st.w - 310, x + 16)), top = Math.max(10, Math.min(m.st.h - 330, y - 60));
      pop.innerHTML = `<div class="pop" style="left:${left}px;top:${top}px" role="dialog" aria-label="${esc(p.name)}">
        <button class="pop-x" type="button" aria-label="Close">×</button>
        ${thumb(p, { day: f.day, credit: true, alt: false })}
        <div class="pop-body">${window.B.restricts(p) ? window.B.lvOrAdvice(p, f.day) : ''}${lv(l, { text: f.day === 0 ? SS.headline(p, 0) : SS.levelWord(l) + ' ' + SS.dayWord(SS.dates[f.day]), size: 18 })}
          <a class="pc-name" href="${href(p)}" style="color:var(--ink)">${esc(p.name)}</a><span class="pc-meta">${esc(placeMeta(p))}</span>
          <p class="act">${esc(SS.action(p, f.day))}</p><a class="btn" href="${href(p)}" style="justify-self:start">Open this place</a></div></div>`;
      $('.pop-x', pop).addEventListener('click', () => pick(null));
      if (!fromMap) m.flyTo(p.lon, p.lat, Math.max(m.st.z, 9.5));
    }
    // filters
    function apply() {
      m.setPlaces(filtered()); m.setDay(f.day);
      $$('[data-day]').forEach(b => b.setAttribute('aria-pressed', String(+b.dataset.day === f.day)));
      $$('[data-k]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.k === f.k)));
      lastKey = ''; schedule();
      if (sel) pick(SS.byId[sel], true);
    }
    main.addEventListener('click', e => {
      const d = e.target.closest('[data-day]'); if (d) { f.day = +d.dataset.day; apply(); }
      const k = e.target.closest('[data-k]'); if (k) { f.k = k.dataset.k; apply(); }
      const z = e.target.closest('[data-z]'); if (z) m.zoomBy(+z.dataset.z);
      const r = e.target.closest('.mv-list .prow');
      if (r && !e.metaKey && !e.ctrlKey && !phone()) { e.preventDefault(); pick(SS.byId[r.dataset.id], false); }
    });
    main.addEventListener('change', e => { const c = e.target.closest('[data-f]'); if (c) { f[c.dataset.f] = c.checked; apply(); } });
    search($('#mv-search'), { placeholder: 'Search places, rivers, areas' });
    search($('#mv-search-m'), { placeholder: 'Search places' });

    // where to open
    requestAnimationFrame(() => {
      if (town) m.fit(SS.places.map(p => ({ p, km: SS.distanceKm(town, p) })).sort((a, b) => a.km - b.km).slice(0, 6).map(x => x.p).concat([town]), 60, 10);
      else if (f.area) m.fit(filtered(), 60, 10);
      else m.fit(filtered().filter(p => p.lat < 57.8), 40, 7.2);
    });

    // the phone's sheet: drag between peek, half and full; the handle is a button for the keyboard
    const snaps = () => { const H = side.getBoundingClientRect().height; return [150, Math.round(H * 0.55), H]; };
    let snap = 0;
    function setSnap(i) { snap = i; side.style.setProperty('--peek', snaps()[i] + 'px'); $('#sheet-handle').setAttribute('aria-expanded', String(i > 0)); }
    if (phone()) setSnap(0);
    $('#mv-filt-m').addEventListener('click', () => setSnap(2));
    const hd = $('#sheet-handle');
    let drag = null;
    hd.addEventListener('pointerdown', e => { if (!phone()) return; drag = { y: e.clientY, peek: snaps()[snap], moved: false }; hd.setPointerCapture(e.pointerId); side.classList.add('dragging'); });
    hd.addEventListener('pointermove', e => { if (!drag) return; const dy = drag.y - e.clientY; if (Math.abs(dy) > 4) drag.moved = true; const H = snaps()[2]; side.style.setProperty('--peek', Math.max(110, Math.min(H, drag.peek + dy)) + 'px'); });
    const up = e => {
      if (!drag) return; side.classList.remove('dragging');
      const cur = parseFloat(side.style.getPropertyValue('--peek'));
      if (!drag.moved) setSnap((snap + 1) % 3);
      else { const s = snaps(); let bi = 0; s.forEach((v, i) => { if (Math.abs(v - cur) < Math.abs(s[bi] - cur)) bi = i; }); setSnap(bi); }
      drag = null;
    };
    hd.addEventListener('pointerup', up); hd.addEventListener('pointercancel', up);
    hd.addEventListener('keydown', e => { if (e.key === 'ArrowUp') { setSnap(Math.min(2, snap + 1)); e.preventDefault(); } if (e.key === 'ArrowDown') { setSnap(Math.max(0, snap - 1)); e.preventDefault(); } });
    hd.addEventListener('click', e => { if (e.detail === 0) setSnap((snap + 1) % 3); });
    return m;
  }

  window.BV = { home, you, mapView, distBar, shortName, parseQ };
})();
