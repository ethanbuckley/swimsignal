/* Prototype A: the screens. Hash routes: #/, #/you, #/map, #/place/<id>, #/place/<id>/days[/<n>]. */
(function () {
  const A = window.A, AC = window.AC, S = A.S, D = A.D;
  const { esc, lvTag, kind, meter, ICON } = A;
  const view = document.getElementById('view');
  const TOTAL = S.places.length;
  const stale = S.isStale();

  // ---------- pieces used on several screens
  const freshLine = () => `<span class="fresh${stale ? ' is-stale' : ''}"><i aria-hidden="true"></i>${esc(S.issuedLine())}${stale ? ': out of date' : ''}</span>`;
  const forecastFor = () => `${stale ? 'Forecast for' : 'Today,'} ${S.F.wd.format(S.ISSUED)} ${S.F.dm.format(S.ISSUED)}`;
  function staleNotice() {
    const slot = document.getElementById('stale-slot');
    if (!stale) { slot.innerHTML = ''; return; }
    slot.innerHTML = `<div class="stale" role="alert"><div class="frame">${ICON.warn.replace('<svg', '<svg aria-hidden="true"')}<p><b>This forecast is ${Math.round(S.staleHours())} hours old.</b> Nothing newer has arrived since ${esc(S.F.wd.format(S.ISSUED))} ${esc(S.clock(S.ISSUED))}, so levels may have changed. Check the signs at the water.</p></div></div>`;
  }
  // Five small marks with their words; places with one plain answer for every day get one line.
  function fiveMini(p) {
    const l0 = S.level(p, 0);
    if (!S.isForecast(l0)) return `<div class="five" style="grid-template-columns:1fr">${lvTag(l0, { size: 's', cls: 'xs' })}</div>`;
    return `<div class="five" role="list" aria-label="Next five days">${p.days.map((d, i) => {
      const l = S.level(p, i);
      return `<div class="c" role="listitem"><span>${esc(S.dayShort(d.date))}</span><span class="lv lv-${A.key(l)}">${meter(l, 's')}<span>${esc(S.levelShort(l))}</span></span></div>`;
    }).join('')}</div>`;
  }
  const foot = () => `<footer class="foot"><div class="frame">
    <p>${esc(S.CAVEAT)}</p>
    <p>Overflow status from the water companies’ live feeds, polled ${esc(S.clock(new Date(D.overflows_at.replace(' ', 'T'))))}. River levels: Environment Agency flood-monitoring, Open Government Licence. Rivers: OS Open Rivers (OGL) and Natural Earth. Photos: Geograph contributors, CC BY-SA 2.0. Type: Newsreader and Schibsted Grotesk, SIL Open Font Licence.</p>
    <p>Prototype A of the December 2026 redesign, fixed at the forecast issued ${esc(S.F.wd.format(S.ISSUED))} ${esc(S.F.dm.format(S.ISSUED))} at ${esc(S.clock(S.ISSUED))}. Not the live site.</p>
  </div></footer>`;
  const nextChange = p => {
    const l0 = S.level(p, 0);
    if (!S.isForecast(l0)) return null;
    for (let i = 1; i < p.days.length; i++) {
      const l = S.level(p, i);
      if (l !== l0) return { i, l, up: S.ORDER[l] > S.ORDER[l0], text: `${S.ORDER[l] > S.ORDER[l0] ? 'Rises' : 'Falls'} to ${S.levelWord(l).toLowerCase()} ${S.dayWord(p.days[i].date)}` };
    }
    return { same: true, text: `${S.levelWord(l0)} on all five days` };
  };
  const sampleRows = p => D.samples[p.id.replace(/^bw-/, '')] || null;
  const saveBtn = p => { const on = S.saved().includes(p.id); return `<button class="btn" type="button" data-save="${p.id}" aria-pressed="${on}">${ICON.save}<span>${on ? 'Saved' : 'Save'}</span></button>`; };
  function bindSave(root) {
    root.querySelectorAll('[data-save]').forEach(b => b.addEventListener('click', () => {
      const on = S.toggleSaved(b.dataset.save);
      b.setAttribute('aria-pressed', on); b.querySelector('span').textContent = on ? 'Saved' : 'Save';
    }));
  }
  function jumpLinks(root) {
    root.querySelectorAll('[data-jump]').forEach(a => a.addEventListener('click', e => {
      e.preventDefault();
      const t = document.getElementById(a.dataset.jump);
      if (t) { t.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); t.focus({ preventScroll: true }); }
    }));
  }
  const dayCap = iso => { const t = S.dayWord(iso); return t.startsWith('on ') ? A.wd(iso) : t[0].toUpperCase() + t.slice(1); };
  const ago = iso => iso ? S.ago(new Date(iso.replace(' ', 'T') + 'Z')) : 'not known';

  // =====================================================================================================
  // Home, for a first visit
  function home() {
    document.title = 'SwimSignal · pollution risk forecasts for swim spots';
    const c0 = S.counts(0);
    const lows = S.dates.map((d, i) => S.counts(i).low);
    const best = lows.indexOf(Math.max(...lows));
    const areas = [...new Set(S.places.map(p => p.area))].sort();
    view.innerHTML = `
    <div class="frame">
      <section class="hero" aria-labelledby="h-home">
        <div>
          <p class="eyebrow">${freshLine()}</p>
          <h1 class="display" id="h-home">Sewage pollution risk at ${TOTAL} swimming places, five days ahead</h1>
          <p class="lede">SwimSignal forecasts the risk of sewage in rivers and lakes across the UK and Ireland, from the rain forecast, live overflow monitors and the way water flows downstream. Free, with no account.</p>
          <div id="home-search"></div>
          <nav class="areas" aria-label="Areas">${areas.map(a => `<a href="#/" data-area="${esc(a)}">${esc(a)}</a>`).join('')}</nav>
        </div>
        <aside class="readout" aria-labelledby="h-readout">
          <div class="readout-head"><h2 class="h3" id="h-readout">Across all ${TOTAL} places</h2>${kind('forecast')}</div>
          <div id="dist"></div>
          <div class="week" role="group" aria-label="Places at low risk, by day">${S.dates.map((d, i) => `<button type="button" data-day="${i}" aria-pressed="${i === 0}" class="${i === best ? 'best' : ''}"><span class="d">${esc(S.dayShort(d))}</span><span class="n">${lows[i]}</span><span class="s">at low risk</span></button>`).join('')}</div>
          <p class="readout-foot"><span style="display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--teal);vertical-align:middle;margin-right:6px"></span>The most places at low risk: <b>${esc(S.dayWord(S.dates[best]))}</b>. ${esc(S.CAVEAT)}</p>
        </aside>
      </section>

      <section class="section" aria-labelledby="h-where" id="where">
        <div class="sec-head"><h2 class="h2" id="h-where">Where and when you could swim</h2><span class="muted small">Lowest risk across the five days first</span></div>
        <div class="list-tools">
          <label class="select"><span class="sr">Area</span><select id="area"><option value="">All areas</option>${areas.map(a => `<option>${esc(a)}</option>`).join('')}</select></label>
          <label class="select"><span class="sr">Kind of water</span><select id="wkind"><option value="">Rivers and lakes</option><option value="river">Rivers</option><option value="lake">Lakes</option></select></label>
          <span class="muted small" id="where-n" aria-live="polite"></span>
        </div>
        <ul class="places" id="plist"></ul>
        <button class="btn" type="button" id="more" style="margin-top:16px">Show all</button>
      </section>

      <section class="section" aria-labelledby="h-sci">
        <div class="science">
          <div>
            <h2 class="h2" id="h-sci" style="margin-bottom:14px">How the forecast works</h2>
            <ol class="steps">
              <li><div><b>Rain fills the sewers</b><span>When heavy rain fills a sewer, storm overflows release diluted sewage into rivers and lakes. Most of England’s overflows report whether they are discharging.</span></div></li>
              <li><div><b>We trace the water upstream</b><span>For each place, the model follows its river up to 60 km and finds every monitored overflow that drains to it, with how long the water takes to arrive.</span></div></li>
              <li><div><b>Each overflow is weighed</b><span>Live status, past spills, the rain forecast and dilution on the way down give a spill score from 0 to 100 for each day. It is a score, not a probability.</span></div></li>
              <li><div><b>A level, with what to do</b><span>The score becomes low, moderate, high or very high risk. A poor bathing-water rating can raise it. Where the Environment Agency advises against bathing, that advice comes first.</span></div></li>
            </ol>
          </div>
          <div>
            ${diagram()}
            <h3 class="h3" style="margin:22px 0 6px">How far to trust it</h3>
            <p class="small" style="color:var(--ink-2)">Today’s level leans on what the overflow monitors report now. Tomorrow’s rests on the rain forecast, and days three to five are less certain. Where nothing upstream reports, the page says so. Every figure carries what kind of figure it is:</p>
            <div class="kinds-list">
              <div>${kind('forecast')}<span>A level or score for a day ahead, from the rain forecast.</span></div>
              <div>${kind('modelled')}<span>Worked out by the model, not measured: today’s level, the water temperature.</span></div>
              <div>${kind('live')}<span>What an overflow’s monitor reported at the last poll.</span></div>
              <div>${kind('measured')}<span>A lab sample or a gauge reading, with its own date.</span></div>
              <div>${kind('official')}<span>The Environment Agency’s advice or rating. It always comes first.</span></div>
            </div>
          </div>
        </div>
        <div class="facts" style="margin-top:36px">
          <div class="fact"><b class="tnum">${D.overflows.length.toLocaleString('en-GB')}</b><span>monitored overflows on the map</span></div>
          <div class="fact"><b class="tnum">${S.discharging}</b><span>discharging at the last poll, ${esc(S.clock(new Date(D.overflows_at.replace(' ', 'T'))))}</span></div>
          <div class="fact"><b class="tnum">${S.noReading}</b><span>with no current reading</span></div>
          <div class="fact"><b class="tnum">${c0.none}</b><span>places with no monitored overflow found upstream</span></div>
        </div>
      </section>
    </div>${foot()}`;

    A.searchBox(document.getElementById('home-search'), { placeholder: 'Place, river or area' });
    const dist = document.getElementById('dist');
    const paintDist = i => {
      const c = S.counts(i);
      dist.innerHTML = `<div class="dist">${AC.distribution(c, TOTAL)}
        <div class="dist-key">${[['low', c.low], ['moderate', c.moderate], ['high', c.high], ['very high', c['very high']], [S.NO_OVERFLOWS, c.none], [null, c.unknown]].map(([l, n]) => `<div>${lvTag(l, { size: 's', text: l === S.NO_OVERFLOWS ? 'Nothing upstream monitored' : l === null ? 'No forecast' : S.levelWord(l) })}<b>${n}</b></div>`).join('')}</div></div>
        <p class="small muted" style="margin-top:-4px">${esc(dayCap(S.dates[i]))}, ${esc(A.fmtDate(S.dates[i]))}. “Nothing upstream monitored” is not counted as low.</p>`;
    };
    paintDist(0);
    view.querySelectorAll('.week button').forEach(b => b.addEventListener('click', () => {
      view.querySelectorAll('.week button').forEach(x => x.setAttribute('aria-pressed', x === b));
      paintDist(+b.dataset.day);
    }));
    let all = false;
    const area = document.getElementById('area'), wk = document.getElementById('wkind');
    const paintList = () => {
      const ps = S.places.filter(p => (!area.value || p.area === area.value) && (!wk.value || p.kind === wk.value)).sort((a, b) => A.weekRank(a) - A.weekRank(b) || a.name.localeCompare(b.name));
      const shown = all ? ps : ps.slice(0, 8);
      document.getElementById('plist').innerHTML = shown.map(p => `<li class="prow"><a href="#/place/${p.id}"><span><span class="pname">${esc(p.name)}</span><br><span class="psub">${esc([p.kind === 'lake' ? 'Lake' : p.river, p.area].filter(Boolean).join(' · '))}</span>${p.official && p.official.restricts ? `<br><span class="psub" style="color:var(--warn);font-weight:600">Environment Agency advises against bathing</span>` : ''}</span>${fiveMini(p)}</a></li>`).join('');
      document.getElementById('where-n').textContent = `${ps.length} place${ps.length === 1 ? '' : 's'}`;
      const more = document.getElementById('more');
      more.hidden = ps.length <= 8; more.textContent = all ? 'Show fewer' : `Show all ${ps.length}`;
    };
    area.addEventListener('change', paintList); wk.addEventListener('change', paintList);
    document.getElementById('more').addEventListener('click', () => { all = !all; paintList(); });
    view.querySelectorAll('[data-area]').forEach(a => a.addEventListener('click', e => { e.preventDefault(); area.value = a.dataset.area; all = true; paintList(); document.getElementById('where').scrollIntoView(); }));
    paintList();
  }

  // The idea in one drawing: rain, an overflow, the river, travel time, the place.
  function diagram() {
    return `<svg class="diagram" viewBox="0 0 520 210" role="img" aria-label="Diagram: rain falls on a sewer, a storm overflow spills into the river, and the water takes some hours to reach the swim place downstream.">
      <g stroke="var(--fresh)" stroke-width="1.6" stroke-linecap="round" opacity=".8">${[0, 1, 2, 3, 4, 5].map(k => `<path d="M${40 + k * 18} ${18 + (k % 2) * 6}l-5 12"/>`).join('')}</g>
      <text x="40" y="58" style="font:500 12px var(--sans);fill:var(--muted)">Rain</text>
      <path d="M10 150 C 120 120, 170 180, 280 150 S 420 120, 510 150" fill="none" stroke="var(--map-r1)" stroke-width="9" stroke-linecap="round" opacity=".55"/>
      <path d="M10 150 C 120 120, 170 180, 280 150 S 420 120, 510 150" fill="none" stroke="var(--fresh)" stroke-width="1.4" stroke-dasharray="1 6" stroke-linecap="round"/>
      <rect x="92" y="84" width="34" height="22" rx="3" fill="none" stroke="var(--ink-2)" stroke-width="1.4"/>
      <path d="M109 106v26" stroke="var(--ink-2)" stroke-width="1.4"/>
      <circle cx="109" cy="137" r="6" fill="var(--l-vh)"/>
      <text x="136" y="92" style="font:600 12px var(--sans);fill:var(--ink)">Storm overflow</text>
      <text x="136" y="108" style="font:400 12px var(--sans);fill:var(--muted)">live monitor: discharging</text>
      <path d="M130 178 H 380" stroke="var(--ink-2)" stroke-width="1" marker-end="url(#ah)"/>
      <defs><marker id="ah" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0 8 4 0 8Z" fill="var(--ink-2)"/></marker></defs>
      <text x="255" y="198" text-anchor="middle" style="font:400 12px var(--sans);fill:var(--muted)">travel time, die-off and dilution on the way down</text>
      <circle cx="420" cy="138" r="11" fill="var(--page)" stroke="var(--ink)" stroke-width="2"/>
      <circle cx="420" cy="138" r="3.5" fill="var(--ink)"/>
      <text x="420" y="106" text-anchor="middle" style="font:600 12px var(--sans);fill:var(--ink)">Your swim place</text>
    </svg>`;
  }

  // =====================================================================================================
  // You, for a returning swimmer
  function you() {
    document.title = 'Saved · SwimSignal';
    const ids = S.demoSaved(), demo = !S.saved().length;
    const ps = ids.map(id => S.byId[id]).filter(Boolean);
    // the day with the lowest risk across your places, counting only places with a forecast
    const fc = ps.filter(p => S.isForecast(S.level(p, 0)));
    let bi = 0, bs = 1e9;
    S.dates.forEach((d, i) => { const s = fc.reduce((a, p) => a + S.ORDER[S.level(p, i)], 0); if (s < bs) { bs = s; bi = i; } });
    // alerts, from real data only
    const alerts = [];
    for (const p of ps) {
      if (p.official && p.official.restricts) alerts.push(['warn', `<b>${esc(p.name)}</b>: the Environment Agency advises against bathing. ${esc(p.official.brief)}.`]);
      if (p.now && p.now.discharging) alerts.push(['dis', `<b>${esc(p.name)}</b>: ${p.now.discharging} overflow${p.now.discharging === 1 ? '' : 's'} upstream discharging at the last poll, ${esc(S.clock(new Date(D.overflows_at.replace(' ', 'T'))))}.`]);
      const n = nextChange(p); if (n && !n.same && n.up) alerts.push(['up', `<b>${esc(p.name)}</b>: ${esc(n.text.toLowerCase())}.`]);
      // overflows discharging near the place, from the live map
      const near = D.overflows.filter(o => o[2] === 1 && S.distanceKm({ lat: o[0], lon: o[1] }, p) < 10).length;
      if (near) alerts.push(['near', `${near} overflow${near === 1 ? '' : 's'} discharging within 10 km of <b>${esc(p.name)}</b>, upstream or not.`]);
    }
    const aIcon = k => k === 'warn' ? `<svg class="ic" width="16" height="16" viewBox="0 0 11 11">${A.KINDS.official[1]}</svg>`.replace('currentColor', 'var(--warn)') : k === 'dis' || k === 'near' ? `<span class="ic">${A.ovGlyph('dis', 14)}</span>` : `<span class="ic delta" style="color:var(--t-high)">${ICON.up}</span>`;
    view.innerHTML = `<div class="frame">
      <section class="greet">
        <p class="eyebrow">${freshLine()}</p>
        <h1>Since you last looked</h1>
        <p class="lede">Your saved places against the evening forecast of ${esc(S.F.wd.format(S.dateOf(S.D.history[ps[0].id].slice(-2)[0][0])))}, and the week ahead.${demo ? ' Showing three example places until you save your own; saved places stay on this device.' : ' Saved places stay on this device.'}</p>
      </section>
      <div class="you-grid" style="padding:24px 0 48px">
        <section aria-labelledby="h-saved">
          <h2 class="sr" id="h-saved">Your places</h2>
          <div class="saved-list">${ps.map(p => {
            const l = S.level(p, 0), ch = S.isForecast(l) ? S.changeSince(p.id) : null;
            const ic = !ch ? '' : ch.same ? ICON.same : ch.up ? ICON.up : ICON.down;
            return `<article class="saved">
              <div>
                <a class="sname" href="#/place/${p.id}">${esc(p.name)}</a>
                <p class="ssub">${esc(A.geoLine(p))}</p>
                <div class="snow">${lvTag(l, { text: S.headline(p, 0) })}${ch ? `<span class="delta">${ic}${esc(ch.text.replace('since on ', 'since '))}</span>` : ''}</div>
                ${S.liveLine(p) ? `<p class="small muted" style="margin-top:8px">${esc(S.liveLine(p))}</p>` : ''}
              </div>
              <div>${fiveMini(p)}</div>
            </article>`;
          }).join('')}</div>
          <div style="margin-top:22px" id="you-search"></div>
        </section>
        <aside style="display:grid;gap:40px;align-content:start">
          ${fc.length ? `<section class="bestday" aria-labelledby="h-best">
            <h2 class="h3" id="h-best">Best day this week for your places</h2>
            <p class="big">${esc(bi < 2 ? dayCap(S.dates[bi]) : A.wd(S.dates[bi]))}</p>
            <p class="small muted">${esc(A.fmtDate(S.dates[bi]))}: the lowest risk across your places with a forecast.</p>
            <ul class="alerts" style="margin-top:14px">${fc.map(p => `<li style="grid-template-columns:1fr auto"><span>${esc(p.name)}</span>${lvTag(S.level(p, bi), { short: true, size: 's' })}</li>`).join('')}</ul>
          </section>` : ''}
          <section aria-labelledby="h-alerts">
            <div class="sec-head" style="margin-bottom:10px"><h2 class="h3" id="h-alerts">Alerts for your places</h2>${kind('live')}</div>
            ${alerts.length ? `<ul class="alerts">${alerts.map(([k, h]) => `<li>${aIcon(k)}<span>${h}</span></li>`).join('')}</ul>` : `<p class="muted">Nothing new for your places since the last forecast.</p>`}
          </section>
        </aside>
      </div>
    </div>${foot()}`;
    A.searchBox(document.getElementById('you-search'), { placeholder: 'Add a place: search by name, river or area' });
  }

  // =====================================================================================================
  // Map
  let mapState = { day: 0, show: { low: true, moderate: true, high: true, 'very-high': true, 'none-upstream': true, unknown: true }, ov: { 1: true, 2: false, 3: false, 0: false }, sel: null };
  function mapStyle() {
    const c = A.css;
    const col = k => c(k);
    return {
      sea: col('--map-sea'), land: col('--map-land'), landEdge: col('--map-edge'), lake: col('--map-lake'), lakeEdge: col('--map-lake-edge'),
      river: [col('--map-r1'), col('--map-r2'), col('--map-r3')], pathColor: col('--teal'), pathWidth: 3.4,
      clusterUntil: 6.6, clusterPx: 26,
    };
  }
  // A place on the map: the same four-step meter as everywhere, on a small plate.
  function drawPlaceFn(get) {
    return (ctx, p, sx, sy, st, sel, hov) => {
      const l = S.level(p, st.day), k = A.key(l), c = A.css;
      const ink = c('--ink'), plate = c('--raise'), rule = c('--rule');
      ctx.save();
      const s = sel ? 1.35 : hov ? 1.15 : 1;
      ctx.translate(sx, sy); ctx.scale(s, s);
      if (S.isForecast(l)) {
        ctx.fillStyle = plate; ctx.strokeStyle = sel ? ink : rule; ctx.lineWidth = sel ? 2 : 1;
        roundRect(ctx, -13, -9, 26, 18, 4); ctx.fill(); ctx.stroke();
        const n = A.RANK[l], col = c(AC.lvVar(l));
        for (let i = 0; i < 4; i++) {
          const h = 9 * (0.45 + 0.55 * (i + 1) / 4);
          ctx.fillStyle = i < n ? col : rule;
          ctx.fillRect(-9 + i * 5, 4.5 - h, 3.4, h);
        }
      } else if (l === S.NO_OVERFLOWS) {
        ctx.fillStyle = plate; ctx.beginPath(); ctx.arc(0, 0, 8, 0, 7); ctx.fill();
        ctx.strokeStyle = c('--l-none'); ctx.lineWidth = 2.2; ctx.beginPath(); ctx.arc(0, 0, 6, 0, 7); ctx.stroke();
        if (sel) { ctx.strokeStyle = ink; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(0, 0, 9.5, 0, 7); ctx.stroke(); }
      } else {
        ctx.fillStyle = plate; ctx.beginPath(); ctx.arc(0, 0, 7.5, 0, 7); ctx.fill();
        ctx.strokeStyle = c('--l-unk'); ctx.setLineDash([2, 2]); ctx.lineWidth = 1.6; ctx.beginPath(); ctx.arc(0, 0, 6, 0, 7); ctx.stroke(); ctx.setLineDash([]);
      }
      ctx.restore();
      if (sel || hov || (st.z >= 10.6 && get().labels)) {
        ctx.save(); ctx.font = `600 12px ${c('--sans')}`; ctx.textBaseline = 'middle';
        const label = p.name.length > 30 ? p.name.slice(0, 29) + '…' : p.name;
        ctx.lineWidth = 3.5; ctx.strokeStyle = plate; ctx.strokeText(label, sx + 18, sy); ctx.fillStyle = ink; ctx.fillText(label, sx + 18, sy); ctx.restore();
      }
    };
  }
  function roundRect(ctx, x, y, w, h, r) { ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath(); }
  function drawCluster(ctx, ps, sx, sy, st) {
    const c = A.css; const r = 10 + Math.min(5, ps.length * .6);
    ctx.fillStyle = c('--raise'); ctx.beginPath(); ctx.arc(sx, sy, r, 0, 7); ctx.fill();
    ctx.strokeStyle = c('--ink-2'); ctx.lineWidth = 1.4; ctx.stroke();
    ctx.fillStyle = c('--ink'); ctx.font = `600 12px ${c('--sans')}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(ps.length, sx, sy + .5); ctx.textAlign = 'start';
  }
  // Overflows drawn by status, each with its own shape: filled (discharging), ring and dot (stopped within 48 h),
  // dashed ring (no current reading), small ring (not discharging, close in only).
  let OVPROJ = null;
  function drawOverflows(ctx, st, toScreen, mx, my, which) {
    if (!OVPROJ) OVPROJ = D.overflows.map(o => [mx(o[1]), my(o[0]), o[2]]);
    const c = A.css, r = Math.max(1.8, Math.min(4.2, (st.z - 4) * .75));
    const [w, h] = [st.w, st.h];
    const draw = (code, fn) => { if (!which[code]) return; for (const o of OVPROJ) { if (o[2] !== code) continue; const [x, y] = toScreen(o[0], o[1]); if (x < -6 || y < -6 || x > w + 6 || y > h + 6) continue; fn(x, y); } };
    if (st.z >= 8) { ctx.strokeStyle = c('--faint'); ctx.lineWidth = 1; draw(0, (x, y) => { ctx.beginPath(); ctx.arc(x, y, r * .7, 0, 7); ctx.stroke(); }); }
    ctx.strokeStyle = c('--l-unk'); ctx.lineWidth = 1.2; ctx.setLineDash([1.6, 1.6]); draw(3, (x, y) => { ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.stroke(); }); ctx.setLineDash([]);
    ctx.strokeStyle = c('--l-mod'); ctx.fillStyle = c('--l-mod'); ctx.lineWidth = 1.4; draw(2, (x, y) => { ctx.beginPath(); ctx.arc(x, y, r + .6, 0, 7); ctx.stroke(); ctx.beginPath(); ctx.arc(x, y, r * .4, 0, 7); ctx.fill(); });
    ctx.fillStyle = c('--l-vh'); ctx.strokeStyle = c('--raise'); ctx.lineWidth = 1; draw(1, (x, y) => { ctx.beginPath(); ctx.arc(x, y, r + 1.2, 0, 7); ctx.fill(); ctx.stroke(); });
  }

  function mapScreen(arg) {
    document.title = 'Map · SwimSignal';
    if (arg && S.byId[arg]) mapState.sel = arg;
    const c = i => S.counts(i);
    const daySwitch = id => `<div class="dayswitch" role="group" aria-label="Day" id="${id}">${S.dates.map((d, i) => `<button type="button" data-day="${i}" aria-pressed="${i === mapState.day}"><b>${esc(S.dayShort(d))}</b><span>${esc(S.F.d.format(S.dateOf(d)))} ${esc(S.F.dms.format(S.dateOf(d)).split(' ')[1])}</span></button>`).join('')}</div>`;
    const LV = [['low', 'Low risk'], ['moderate', 'Moderate risk'], ['very high', 'Very high risk'], ['high', 'High risk']];
    const order = [['low'], ['moderate'], ['high'], ['very high'], [S.NO_OVERFLOWS], [null]];
    const layerControls = pre => {
      const cc = c(mapState.day), cnt = { low: cc.low, moderate: cc.moderate, high: cc.high, 'very high': cc['very high'], [S.NO_OVERFLOWS]: cc.none, null: cc.unknown };
      return `<div class="mp-title">Places by level</div><div class="checks">${order.map(([l]) => { const k = A.key(l); return `<label class="check"><input type="checkbox" data-lv="${k}" ${mapState.show[k] ? 'checked' : ''}>${meter(l, 's').replace('class="meter"', `class="meter lv-${k}"`).replace('<svg', `<svg style="color:var(${AC.lvVar(l)})"`)}<span>${esc(l === S.NO_OVERFLOWS ? S.FOUND_NONE : S.levelWord(l))}</span><span class="c">${cnt[l]}</span></label>`; }).join('')}</div>
      <div class="mp-title" style="margin-top:16px">Overflows ${kind('live', 'polled ' + S.clock(new Date(D.overflows_at.replace(' ', 'T'))))}</div>
      <div class="checks">
        <label class="check"><input type="checkbox" data-ov="1" ${mapState.ov[1] ? 'checked' : ''}>${A.ovGlyph('dis', 13)}<span>Discharging now</span><span class="c">${S.discharging}</span></label>
        <label class="check"><input type="checkbox" data-ov="2" ${mapState.ov[2] ? 'checked' : ''}>${A.ovGlyph('recent', 13)}<span>Stopped within 48 h</span><span class="c">${D.overflows.filter(o => o[2] === 2).length}</span></label>
        <label class="check"><input type="checkbox" data-ov="3" ${mapState.ov[3] ? 'checked' : ''}>${A.ovGlyph('noread', 13)}<span>No current reading</span><span class="c">${S.noReading}</span></label>
        <label class="check"><input type="checkbox" data-ov="0" ${mapState.ov[0] ? 'checked' : ''}>${A.ovGlyph('quiet', 13)}<span>Not discharging (zoom in)</span><span class="c">${D.overflows.filter(o => o[2] === 0).length.toLocaleString('en-GB')}</span></label>
      </div>`;
    };
    view.innerHTML = `<h1 class="sr">Map of swim places and overflows</h1><div class="mapview">
      <aside class="mappanel" aria-label="Map controls">
        <div class="mp-sec"><h2>The map</h2><p class="small muted">${freshLine()}</p></div>
        <div class="mp-sec"><div class="mp-title">Day</div>${daySwitch('ds1')}<p class="xs muted" style="margin-top:8px" id="daynote"></p></div>
        <div class="mp-sec" id="layers1">${layerControls()}</div>
        <div class="mp-sec"><div class="mp-title" id="inview-h">Places in view</div><ul class="maplist" id="inview"></ul></div>
      </aside>
      <div class="mapcanvas">
        <div class="m" id="mapel"></div>
        <div class="mapfloat">${daySwitch('ds2')}<button class="btn" type="button" id="layersbtn" aria-expanded="false" aria-controls="layersheet">Layers</button></div>
        <div class="zoom"><button type="button" aria-label="Zoom in" data-z="1">+</button><button type="button" aria-label="Zoom out" data-z="-1">−</button></div>
        <div class="maptip" id="maptip" hidden></div>
        <div class="layersheet" id="layersheet" hidden><div class="sheet-grab"></div><div style="display:flex;justify-content:space-between;align-items:center"><b>Layers</b><button class="textbtn" type="button" id="layersclose">Done</button></div><div id="layers2">${layerControls()}</div></div>
        <section class="placecard" id="placecard" hidden aria-live="polite"></section>
      </div>
    </div>`;
    const visible = () => S.places.filter(p => mapState.show[A.key(S.level(p, mapState.day))]);
    let lastList = '';
    const m = SSMap.create(document.getElementById('mapel'), {
      style: Object.assign(mapStyle(), {
        drawPlace: drawPlaceFn(() => ({ labels: true })), drawCluster,
        drawOverlay: (ctx, st, toScreen, mx, my) => drawOverflows(ctx, st, toScreen, mx, my, mapState.ov),
      }),
      places: visible(), center: innerWidth < 600 ? [-2.6, 54.5] : [-3.6, 54.3], zoom: innerWidth < 600 ? 5.35 : 5.9, pickNothing: true,
      label: 'Map of swim places by level and overflows by status. The list beside the map has the same places in text.',
      onPick: p => select(p ? p.id : null),
      onHover: (p, x, y) => { const t = document.getElementById('maptip'); if (!p) { t.hidden = true; return; } t.hidden = false; t.style.left = x + 'px'; t.style.top = y + 'px'; t.textContent = `${p.name}: ${S.levelWord(S.level(p, mapState.day))}`; },
      onDraw: st => {
        const ids = []; for (const d of st.drawn || []) { if (d.p) ids.push(d.p); else if (d.cluster) ids.push(...d.cluster); }
        const sorted = ids.sort((a, b) => S.rankOf(a, mapState.day) - S.rankOf(b, mapState.day) || a.name.localeCompare(b.name)).slice(0, 40);
        const key = mapState.day + sorted.map(p => p.id).join();
        if (key === lastList) return; lastList = key;
        const ul = document.getElementById('inview'); if (!ul) return;
        document.getElementById('inview-h').textContent = `Places in view, ${S.dayWord(S.dates[mapState.day])}: ${ids.length}`;
        ul.innerHTML = sorted.map(p => `<li><button type="button" data-pick="${p.id}"><span class="pname" style="font-size:15px">${esc(p.name)}</span>${lvTag(S.level(p, mapState.day), { short: true, size: 's', cls: 'xs' })}<span class="psub">${esc(p.area)}</span></button></li>`).join('');
      },
    });
    m.setLayers({ overflows: false });
    window._map = m;
    const el = document.getElementById('placecard');
    function select(id) {
      mapState.sel = id; m.select(id);
      if (!id) { el.hidden = true; return; }
      const p = S.byId[id], i = mapState.day, l = S.level(p, i);
      el.hidden = false;
      el.innerHTML = `<div class="pc-head"><div><h3>${esc(p.name)}</h3><p class="small muted">${esc(A.geoLine(p))}</p></div><button class="x" type="button" aria-label="Close">×</button></div>
        ${p.official && p.official.restricts ? `<p style="margin:10px 0 0;color:var(--warn);font-weight:600" class="small">${kind('official')}<br>Environment Agency: advice against bathing</p>` : ''}
        <p class="small muted" style="margin:12px 0 4px">${esc(dayCap(S.dates[i]))}, ${esc(A.fmtDate(S.dates[i]))} ${i === 0 ? '' : '· ' + kind('forecast')}</p>
        <div class="headline lv-${A.key(l)} quiet" style="margin-bottom:8px"><span class="big-meter" style="margin-top:6px">${meter(l, 'm')}</span><h2 style="font-size:22px">${esc(S.headline(p, i))}</h2></div>
        <p class="small" style="margin-bottom:10px">${esc(S.action(p, i))}</p>
        ${i === 0 && S.liveLine(p) ? `<p class="xs muted" style="margin-bottom:10px">${esc(S.liveLine(p))}</p>` : ''}
        ${fiveMini(p)}
        <p style="margin-top:12px;display:flex;gap:8px;flex-wrap:wrap"><a class="btn primary" href="#/place/${p.id}">Open place ${ICON.arrow}</a><a class="btn" href="#/place/${p.id}/days">Five days</a></p>`;
      el.querySelector('.x').addEventListener('click', () => select(null));
    }
    const setDay = i => {
      mapState.day = i; m.setDay(i); m.setPlaces(visible());
      view.querySelectorAll('.dayswitch button').forEach(b => b.setAttribute('aria-pressed', +b.dataset.day === i));
      document.getElementById('daynote').textContent = i === 0 ? 'Today: modelled level with live status.' : i === 1 ? 'Tomorrow: forecast from the rain forecast.' : `${dayCap(S.dates[i])}: a forecast further ahead, so less certain.`;
      view.querySelectorAll('#layers1, #layers2').forEach(x => { x.innerHTML = layerControls(); bindLayers(x); });
      if (mapState.sel) select(mapState.sel);
    };
    function bindLayers(root) {
      root.querySelectorAll('[data-lv]').forEach(cb => cb.addEventListener('change', () => { mapState.show[cb.dataset.lv] = cb.checked; view.querySelectorAll(`[data-lv="${cb.dataset.lv}"]`).forEach(x => x.checked = cb.checked); m.setPlaces(visible()); }));
      root.querySelectorAll('[data-ov]').forEach(cb => cb.addEventListener('change', () => { mapState.ov[cb.dataset.ov] = cb.checked; view.querySelectorAll(`[data-ov="${cb.dataset.ov}"]`).forEach(x => x.checked = cb.checked); m.draw(); }));
    }
    view.querySelectorAll('.dayswitch button').forEach(b => b.addEventListener('click', () => setDay(+b.dataset.day)));
    view.querySelectorAll('[data-z]').forEach(b => b.addEventListener('click', () => m.zoomBy(+b.dataset.z)));
    const sheet = document.getElementById('layersheet'), lb = document.getElementById('layersbtn');
    lb.addEventListener('click', () => { sheet.hidden = !sheet.hidden; lb.setAttribute('aria-expanded', !sheet.hidden); });
    document.getElementById('layersclose').addEventListener('click', () => { sheet.hidden = true; lb.setAttribute('aria-expanded', 'false'); lb.focus(); });
    document.getElementById('inview').addEventListener('click', e => { const b = e.target.closest('[data-pick]'); if (!b) return; const p = S.byId[b.dataset.pick]; select(p.id); m.flyTo(p.lon, p.lat, Math.max(m.st.z, 9.5)); });
    setDay(mapState.day);
    if (mapState.sel) { const p = S.byId[mapState.sel]; select(p.id); m.flyTo(p.lon, p.lat, 9, 0); }
  }

  // =====================================================================================================
  // A place
  function readings(p) {
    const l = S.level(p, 0), none = l === S.NO_OVERFLOWS;
    const r = [];
    const wt = S.waterTemp(p, 0);
    r.push(`<div class="reading">${kind('modelled', 'today')}<span class="rk">Water temperature</span><span class="rv">${wt != null ? `${wt}<span style="font-size:15px"> °C</span>` : '<span class="rv word muted">Not estimated here</span>'}</span>${wt != null ? `<span class="rs">Estimated for the river, not measured.</span>` : `<span class="rs">No water temperature estimate for this place in this update.</span>`}</div>`);
    if (!none && S.isForecast(l)) r.push(`<div class="reading">${kind('modelled')}<span class="rk">E. coli estimate</span><span class="rv word">Out of season</span><span class="rs">${esc(S.ECOLI_OFF.replace(/^Out of season\. /, ''))}</span></div>`);
    if (p.rating) r.push(`<div class="reading">${kind('rating', 'Environment Agency')}<span class="rk">Bathing water rating</span><span class="rv word" style="color:var(${/poor/.test(p.rating) ? '--t-high' : '--ink'})">${esc(S.ratingWord(p))}</span><span class="rs">${/poor/.test(p.rating) ? 'A poor rating sets the level at high risk whatever the spill forecast says.' : 'Set by the Environment Agency from its summer samples.'}</span></div>`);
    else if (p.source !== 'designated') r.push(`<div class="reading">${kind('rating')}<span class="rk">Bathing water rating</span><span class="rv word muted">Not rated</span><span class="rs">Not a designated bathing water, so the Environment Agency does not sample or rate it.</span></div>`);
    const sm = sampleRows(p);
    if (sm && sm.length) { const last = sm[sm.length - 1]; r.push(`<div class="reading">${kind('measured', A.fmtDate(last[0]))}<span class="rk">Last lab sample</span><span class="rv">${last[2] === '<' ? '<' : ''}${last[1].toLocaleString('en-GB')}</span><span class="rs">E. coli per 100 ml. Samples are taken May to September; this one is ${Math.round((S.NOW - Date.parse(last[0])) / 864e5)} days old.</span></div>`); }
    if (p.algae) r.push(`<div class="reading">${kind('check', 'Environment Agency')}<span class="rk">Algae check</span><span class="rv word">${esc(A.fmtDate(p.algae.slice(0, 10)))}</span><span class="rs">The date of the last check for algae here. Stay out of any scum or bloom.</span></div>`);
    return r.join('');
  }

  function answerBlock(p) {
    const l = S.level(p, 0), k = A.key(l), off = p.official && p.official.restricts, none = l === S.NO_OVERFLOWS;
    const live = S.liveLine(p);
    const h = `<p class="when"><span>${esc(forecastFor())}</span>${freshLine()}</p>${S.isForecast(l) ? `<div style="margin:-4px 0 8px">${kind('modelled', 'today’s level')}</div>` : ''}
      <div class="headline lv-${k}"><span class="big-meter">${meter(l, 'l')}</span><h2>${esc(S.headline(p, 0))}</h2></div>`;
    const liveH = live ? `<div class="liveline"><div class="lk">${kind('live')}</div><p>${A.ovGlyph(p.now.discharging ? 'dis' : (p.now.discharging == null ? 'noread' : 'quiet'), 12)}<span>${esc(live)}</span></p></div>` : '';
    const rain0 = p.days && p.days[0] && p.days[0].rain;
    let body;
    if (off) {
      body = `<div class="official" role="note">${kind('official', p.official.publisher)}
          <h2>The Environment Agency advises against bathing here</h2>
          <p>${esc(p.official.brief.replace(/^EA /, 'Environment Agency '))}.</p>
          <p class="action">${esc(S.action(p, 0))}</p>
        </div>
        <div class="under-official">
          <p class="when"><span>Our forecast, sewage spills only</span>${freshLine()}</p>
          <div class="headline lv-${k}"><span class="big-meter">${meter(l, 'm')}</span><h2>${esc(S.headline(p, 0))}</h2></div>
          <p class="note">The sewage forecast does not change the official advice, which covers harmful algae.</p>
          ${liveH}
          <p class="caveat">${esc(S.CAVEAT)}</p>
        </div>`;
    } else if (none) {
      body = `${h}<p class="liveline" style="margin-bottom:12px"><span>No overflow with a monitor drains to this place within 60 km upstream, so there is no sewage spill forecast. This is not a low level.</span></p>
        <p class="action">${esc(S.action(p, 0))}</p>
        <p class="caveat">${esc(S.OTHER_RISKS)}${rain0 != null ? ` ${Math.round(rain0)} mm of rain in the last two days.` : ''}</p>`;
    } else if (!S.isForecast(l)) {
      body = `${h}<p class="liveline"><span>This place had no forecast in the update of ${esc(S.clock(S.ISSUED))}. That says nothing about the water: it is not a low level.</span></p>
        <p class="action">${esc(S.action(p, 0))}</p><p class="caveat">${esc(S.CAVEAT)}</p>`;
    } else {
      body = `${h}${liveH}<p class="action lv-${k}">${esc(S.action(p, 0))}</p><p class="caveat">${esc(S.CAVEAT)}</p>`;
    }
    const reporting = p.now && p.now.upstream ? (p.now.reporting != null ? `${p.now.reporting} of ${p.now.upstream} overflows upstream report live` : `none of ${p.now.upstream} overflows upstream report live here`) : null;
    const issued = `<div class="issued"><span>Overflow status polled ${esc(S.clock(new Date(D.overflows_at.replace(' ', 'T'))))}</span>${reporting ? `<span>${esc(reporting[0].toUpperCase() + reporting.slice(1))}</span>` : ''}</div>`;
    return body + issued;
  }

  function changesBlock(p) {
    const out = [];
    const ch = S.isForecast(S.level(p, 0)) ? S.changeSince(p.id) : null;
    if (ch) out.push([ch.same ? ICON.same : ch.up ? ICON.up : ICON.down, `${ch.text.replace('since on ', 'since ')}.`]);
    const n = nextChange(p);
    if (n) out.push([n.same ? ICON.same : n.up ? ICON.up : ICON.down, `${n.text}.`]);
    const cl = S.clearsLine(p);
    if (cl) out.push(['<svg viewBox="0 0 16 16"><circle cx="8" cy="8" r="6"/><path d="M8 4.5V8l2.5 1.5"/></svg>', `${cl}.`]);
    const wet = (p.days || []).map((d, i) => [d.rain, i]).filter(x => x[0] >= 10 && x[1] > 0)[0];
    if (wet) out.push(['<svg viewBox="0 0 16 16"><path d="M8 2.5s4 4.6 4 7.3a4 4 0 0 1-8 0c0-2.7 4-7.3 4-7.3Z"/></svg>', `${Math.round(wet[0])} mm of rain forecast in the 48 hours to midday ${S.dayWord(p.days[wet[1]].date)}.`]);
    if (!out.length) return '';
    return `<div style="margin-top:28px"><h3 class="h3" style="margin-bottom:8px">What is changing</h3><div class="changes">${out.map(([i, t]) => `<div class="change">${i}<span>${esc(t)}</span></div>`).join('')}</div></div>`;
  }

  function place(id) {
    const p = S.byId[id];
    if (!p) return notFound();
    document.title = `${p.name}: pollution risk forecast · SwimSignal`;
    const l = S.level(p, 0), none = l === S.NO_OVERFLOWS, nofc = !S.isForecast(l) && !none;
    const cons = D.contributors[id] || [], path = D.paths[id], gauge = (window.SS_LEVELS || {})[id], sm = sampleRows(p);
    const secs = [['now', 'Now'], ['five', 'Five days'], cons.length ? ['upstream', isLakeWord(p) ? 'Overflows draining here' : 'Upstream'] : null, ['past', 'Past levels'], sm ? ['samples', 'Lab samples'] : null, gauge ? ['gauge', 'River level'] : null, ['limits', 'Limits']].filter(Boolean);
    view.innerHTML = `<div class="frame">
      <nav class="crumbs" aria-label="Breadcrumb"><a href="#/">Today</a><span aria-hidden="true">/</span><span>${esc(p.area)}</span>${p.kind === 'river' && p.river ? `<span aria-hidden="true">/</span><span>${esc(p.river)}</span>` : ''}</nav>
      <header class="ptitle">
        <div><h1>${esc(p.name)}</h1><p class="geo">${esc(A.geoLine(p))}</p></div>
        <div class="actions">${saveBtn(p)}<a class="btn" href="#/map/${p.id}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 4.5 3.5 6.5v13l5.5-2 6 2 5.5-2v-13l-5.5 2-6-2Z"/></svg>Map</a></div>
      </header>
      <nav class="subnav" aria-label="On this page">${secs.map(([k, w], i) => `<a href="#/place/${id}" data-jump="s-${k}"${i === 0 ? ' class="on"' : ''}>${esc(w)}</a>`).join('')}</nav>
      <section class="answer-grid" id="s-now" tabindex="-1" aria-label="The answer">
        <div class="answer">${answerBlock(p)}${changesBlock(p)}</div>
        <div class="side">
          ${p.photo ? `<figure class="photo"><img src="${A.photoUrl(p)}" alt="${esc(p.photo.caption)}" width="${p.photo.w}" height="${p.photo.h}" loading="lazy"><figcaption>${esc(p.photo.title)}. Photo © <a href="${esc(p.photo.source)}" rel="noopener">${esc(p.photo.credit)}</a>, ${esc(p.photo.licence_name)}.</figcaption></figure>` : ''}
          <div class="readings">${readings(p)}</div>
        </div>
      </section>

      <section class="section" id="s-five" tabindex="-1" aria-labelledby="h-five">
        <div class="sec-head"><div class="ev-head"><h2 class="h2" id="h-five">The next five days</h2></div>${p.days && p.days.length ? `<a class="link-row" href="#/place/${id}/days">Compare the days ${ICON.arrow}</a>` : ''}</div>
        ${p.days && p.days.length ? `
        <div class="days5">${p.days.map((d, i) => { const li = S.level(p, i); return `<a class="day" href="#/place/${id}/days/${i}"><span class="dn">${esc(S.dayShort(d.date))}</span><span class="dd">${esc(A.fmtDateS(d.date))}</span>${lvTag(li, { short: true, size: 'm' })}<span class="rain"><b>${A.mm(d.rain)} mm</b><span class="wide"> rain</span></span></a>`; }).join('')}</div>
        <figure class="figure" style="margin-top:30px">
          <div class="fig-title"><h3 class="h3">${none ? 'Rain at this place' : 'Spill score and rain, day by day'}</h3><span style="display:flex;gap:14px;flex-wrap:wrap">${kind('forecast', 'days 2 to 5')}${kind('modelled', 'today')}</span></div>
          <div id="fig-five"></div>
          <p class="plain">${none ? 'There is no spill score here because no monitored overflow drains to this place. Rain still washes other things in: wait a couple of days after heavy rain if you can.' : p.days.some(d => d.by === 'rated poor') ? 'The dots show the spill score; the level stays high all week because of the poor bathing-water rating. The shaded bars show how far the score could move with the rain forecast.' : `Each dot is the day’s spill score, which sets the level by the band it falls in. The shaded bar is the range the three rain forecasts give: wider means less certain. Days further ahead are less certain than tomorrow.`}</p>
          <details class="tech"><summary>Technical detail</summary>
            <p>The spill score (the exposure index) is a 0 to 100 score for sewage from upstream reaching this place. It is a score, not a probability. Bands: low under 15, moderate 15 to 39, high 40 to 69, very high 70 and over.</p>
            <p>Today’s score uses each overflow’s live status. Days 2 to 5 use the calibrated chance of each overflow spilling, from three members of the rain forecast; the bar spans the lowest and highest member, the dot is the issued score. Rain is the forecast total in the 48 hours to midday each day.</p>
          </details>
        </figure>` : `<p class="lede">${esc(S.NO_FORECAST)}. Without a forecast, nothing here should be read as favourable. ${esc(S.PLAIN_ACTION)}</p>`}
      </section>

      <section class="section" aria-labelledby="h-ev">
        <div class="sec-head"><h2 class="h2" id="h-ev">What the forecast rests on</h2></div>
        <div class="evidence-grid">
          ${cons.length ? upstreamBlock(p, cons, path) : `<div class="ev" id="s-upstream"><div class="ev-head">${kind('live')}<h3 class="h3">${none ? esc(S.FOUND_NONE) : 'No overflow data'}</h3></div><p class="small" style="color:var(--ink-2);max-width:62ch">${none ? 'The trace follows the water up to 60 km and finds no overflow with a monitor. Unmonitored discharges, farm runoff, wildlife and other bathers can still affect the water.' : 'This update has no overflow data for this place.'}</p>${path ? `<div class="minimap" id="mini" style="max-width:640px"></div>` : ''}</div>`}
          <div class="ev" id="s-past" tabindex="-1">
            <div class="ev-head">${kind('history')}<h3 class="h3">Past levels since 1 November</h3></div>
            ${(D.history[id] || []).some(r => r[1]) ? `<div id="fig-hist"></div><p class="plain small" style="font-size:15px">${histSentence(p)}</p>
            <details class="tech"><summary>Technical detail</summary><p>Each step is the level issued for that day in the evening forecast. The blue bars are the rain in the 48 hours to midday. Gaps mean no level was issued. These are past forecasts, not measurements.</p></details>` : `<p class="small muted">${none ? 'No level has been issued here since November: there is nothing monitored upstream to forecast from.' : 'No past levels for this place.'}</p>`}
          </div>
          ${sm || gauge ? `<div class="${sm && gauge ? 'two' : 'one'}">
            ${sm ? `<div class="ev" id="s-samples" tabindex="-1"><div class="ev-head">${kind('measured', 'Environment Agency')}<h3 class="h3">Lab samples, summer 2026</h3></div><div id="fig-samples"></div>
              <p class="plain small" style="font-size:15px">${sampleSentence(sm)}</p>
              <details class="tech"><summary>Technical detail</summary><p>E. coli per 100 ml from the Environment Agency’s bathing-water samples, on a log scale. Open circles with a tick are below the lab’s lowest count. The dashed line is 900 per 100 ml, the count the E. coli estimate is about. Samples are taken from May to September only, so the newest here is months old.</p></details></div>` : ''}
            ${gauge ? `<div class="ev" id="s-gauge" tabindex="-1"><div class="ev-head">${kind('gauge', 'Environment Agency')}<h3 class="h3">River level at ${esc(gauge.station)}</h3></div><div id="fig-gauge"></div>
              <p class="plain small" style="font-size:15px">${gaugeSentence(gauge)} Not part of the pollution level.</p>
              <details class="tech"><summary>Technical detail</summary><p>Hourly stage at the Environment Agency gauge ${esc(gauge.station)} (${esc(gauge.ref)}) on the ${esc(gauge.river)}, ${gauge.km} km from this place. The band is the gauge’s typical range, ${gauge.low} to ${gauge.high} m. Open Government Licence.</p></details></div>` : ''}
          </div>` : ''}
          <div class="ev" id="s-limits" tabindex="-1">
            <div class="ev-head"><h3 class="h3">How the model does here, and its limits</h3></div>
            <ul class="limits">${limits(p, cons).map(t => `<li><span>${t}</span></li>`).join('')}</ul>
          </div>
        </div>
      </section>
    </div>${foot()}`;
    bindSave(view); jumpLinks(view);
    if (p.days && p.days.length) AC.fiveDay(document.getElementById('fig-five'), p);
    if (document.getElementById('fig-hist')) AC.history(document.getElementById('fig-hist'), p);
    if (sm) AC.samples(document.getElementById('fig-samples'), sm, p);
    if (gauge) AC.hydro(document.getElementById('fig-gauge'), gauge, p);
    if (document.getElementById('mini')) miniMap(p, cons, path);
    // the sub-navigation follows the reading position
    const links = [...view.querySelectorAll('.subnav a')];
    const io = new IntersectionObserver(es => { es.forEach(e => { if (e.isIntersecting) links.forEach(a => a.classList.toggle('on', a.dataset.jump === e.target.id)); }); }, { rootMargin: '-45% 0px -50% 0px' });
    secs.forEach(([k]) => { const t = document.getElementById('s-' + k); if (t) io.observe(t); });
  }
  const isLakeWord = p => p.kind === 'lake';

  function upstreamBlock(p, cons, path) {
    const n = p.now || {};
    const counts = { dis: 0, recent: 0, noread: 0, unmon: 0, quiet: 0 };
    cons.forEach(o => counts[A.ovStatus(o).k]++);
    const rows = cons.map(o => {
      const s = A.ovStatus(o);
      return `<tr><td class="c-name"><span class="oname">${esc(A.ovName(o.name))}</span><br><span class="oco">${esc(o.name || o.id)} · ${esc(o.co || 'company not known')}</span></td>
        <td class="c-st"><span class="ost">${A.ovGlyph(s.k, 12)}${esc(s.word)}</span>${s.k === 'dis' && o.ls ? `<br><span class="oco">since ${esc(ago(o.ls))}</span>` : o.le && s.k !== 'unmon' ? `<br><span class="oco">last spill ${esc(ago(o.le))}</span>` : ''}</td>
        <td class="n" data-l="Weight"><span class="wbar" aria-hidden="true"><i style="width:${Math.round(o.w * 100)}%"></i></span>${o.w >= .005 ? Math.round(o.w * 100) + '%' : 'under 1%'}</td>
        <td class="n" data-l="Water takes">${o.h != null ? (o.h < 1 ? 'under 1' : Math.round(o.h)) + ' h' : '–'}</td>
        <td class="n" data-l="Distance">${o.km != null ? o.km.toFixed(1) + ' km' : '–'}</td>
        <td class="n" data-l="Spills a year">${o.yr != null ? Math.round(o.yr) : '–'}</td></tr>`;
    }).join('');
    const say = n.upstream ? `${n.upstream} monitored overflow${n.upstream === 1 ? '' : 's'} count${n.upstream === 1 ? 's' : ''} at this place${cons.length < n.upstream ? `; the ${cons.length} with the most weight are listed` : ''}.` : '';
    return `<div class="ev" id="s-upstream" tabindex="-1">
      <div class="ev-head">${kind('live', 'polled ' + S.clock(new Date(D.overflows_at.replace(' ', 'T'))))}<h3 class="h3">${p.kind === 'lake' ? 'Overflows that drain to this lake' : 'Overflows upstream'}</h3></div>
      <div class="up-top"><div><p class="plain" style="font-size:15px;color:var(--ink-2);max-width:60ch;margin:0">${esc(say)} ${counts.dis ? `<b>${counts.dis} discharging now.</b> ` : 'None of these discharging at the last poll. '}${counts.recent ? `${counts.recent} stopped within the last 48 hours. ` : ''}${counts.noread + counts.unmon ? `${counts.noread + counts.unmon} give no current reading, so could be spilling unseen.` : ''}</p>
          <div class="mapkey" style="margin-top:14px"><span><svg width="18" height="4"><path d="M0 2h18" stroke="var(--teal)" stroke-width="3.4"/></svg>Traced river path</span><span>${A.ovGlyph('dis', 11)}Discharging</span><span>${A.ovGlyph('recent', 11)}Stopped in 48 h</span><span>${A.ovGlyph('quiet', 11)}Not discharging</span><span>${A.ovGlyph('noread', 11)}No reading</span></div></div>
        <div class="minimap" id="mini"></div></div>
        <div class="scroll-x"><table class="ovs"><thead><tr><th>Overflow</th><th>Status</th><th class="n">Weight</th><th class="n">Water takes</th><th class="n">Distance</th><th class="n">Spills a year</th></tr></thead><tbody>${rows}</tbody></table></div>
      <details class="tech"><summary>Technical detail</summary><p>${esc(S.WEIGHT_SAID)}</p><p>Water takes: the modelled travel time from the overflow to this place. Distance is along the river. Spills a year: the overflow’s yearly spill count from the companies’ returns. Status is each company’s live feed at the last poll; a monitor that has not updated within six hours counts as no current reading.</p></details>
    </div>`;
  }

  function miniMap(p, cons, path) {
    const el = document.getElementById('mini');
    const pts = [{ lon: p.lon, lat: p.lat }, ...cons.filter(o => o.lat).map(o => ({ lon: o.lon, lat: o.lat }))];
    if (path) path.forEach(f => { for (let i = 0; i < f.length; i += 12) pts.push({ lon: f[i], lat: f[i + 1] }); });
    const m = SSMap.create(el, {
      style: Object.assign(mapStyle(), {
        showR2: 6, showR3: 7.5,
        drawPlace: (ctx, q, sx, sy) => { const c = A.css; ctx.fillStyle = c('--raise'); ctx.strokeStyle = c('--ink'); ctx.lineWidth = 2.5; ctx.beginPath(); ctx.arc(sx, sy, 8, 0, 7); ctx.fill(); ctx.stroke(); ctx.fillStyle = c('--ink'); ctx.beginPath(); ctx.arc(sx, sy, 3, 0, 7); ctx.fill(); ctx.font = `600 12px ${c('--sans')}`; ctx.lineWidth = 3.5; ctx.strokeStyle = c('--raise'); ctx.strokeText('Swim place', sx + 13, sy + 4); ctx.fillStyle = c('--ink'); ctx.fillText('Swim place', sx + 13, sy + 4); },
        drawCluster: () => {},
        drawOverlay: (ctx, st, toScreen, mx, my) => {
          const c = A.css;
          for (const o of cons) {
            if (!o.lat) continue;
            const [x, y] = toScreen(mx(o.lon), my(o.lat)), k = A.ovStatus(o).k;
            ctx.lineWidth = 1.6; ctx.setLineDash(k === 'noread' || k === 'unmon' ? [2, 2] : []);
            const col = c(k === 'dis' ? '--l-vh' : k === 'recent' ? '--l-mod' : k === 'quiet' ? '--muted' : '--l-unk');
            ctx.fillStyle = c('--raise'); ctx.beginPath(); ctx.arc(x, y, 5.5, 0, 7); ctx.fill();
            ctx.strokeStyle = col; ctx.beginPath(); ctx.arc(x, y, 5.5, 0, 7); ctx.stroke(); ctx.setLineDash([]);
            if (k === 'dis') { ctx.fillStyle = col; ctx.beginPath(); ctx.arc(x, y, 5.5, 0, 7); ctx.fill(); }
            if (k === 'recent') { ctx.fillStyle = col; ctx.beginPath(); ctx.arc(x, y, 2.2, 0, 7); ctx.fill(); }
          }
        },
      }),
      places: [p], center: [p.lon, p.lat], zoom: 10, maxZoom: 14, label: `Map of the traced river path and the overflows upstream of ${p.name}. The table lists the same overflows.`,
      layers: { path: path || null },
    });
    requestAnimationFrame(() => m.fit(pts, 30, 12.5));
  }

  function histSentence(p) {
    const h = (D.history[p.id] || []).filter(r => r[1]);
    const c = { low: 0, moderate: 0, high: 0, 'very high': 0 };
    h.forEach(r => c[r[1]]++);
    const raised = c.high + c['very high'];
    return `Of ${h.length} days since 1 November, ${raised} were at high or very high risk and ${c.low} at low risk. The raised days follow the wet spells in the blue bars.`;
  }
  function sampleSentence(sm) {
    const over = sm.filter(r => r[1] > 900 && r[2] !== '<').length;
    const max = Math.max(...sm.map(r => r[1]));
    return `${sm.length} samples from May to September. ${over ? `${over} were above 900 E. coli per 100 ml` : 'None was above 900 E. coli per 100 ml'}; the highest was ${max.toLocaleString('en-GB')}. Lab samples are not taken in winter.`;
  }
  function gaugeSentence(g) {
    const r = g.readings, last = r[r.length - 1], first = r[0];
    const pos = last[1] > g.high ? 'above its typical range' : last[1] < g.low ? 'below its typical range' : 'within its typical range';
    const dt = new Date(last[0] + ':00Z');
    return `The river stood at ${last[1].toFixed(2)} m at ${S.clock(dt)} on ${S.F.wd.format(dt)}, ${pos}, ${last[1] > first[1] ? 'higher' : 'lower'} than a week before.`;
  }
  function limits(p, cons) {
    const l = S.level(p, 0), n = p.now || {};
    const out = [];
    out.push('How often the forecast has been right at this place is not in this prototype’s data; the live site’s Accuracy page reports the checks. The E. coli estimate is tested against Environment Agency samples, taken only at designated bathing waters from May to September.');
    if (n.upstream && n.reporting != null && n.reporting < n.upstream) out.push(`${n.upstream - n.reporting} of the ${n.upstream} overflows that count here do not report live, so a spill there would not show until the model’s rain-based estimate catches it.`);
    if (n.gap || (n.upstream && n.discharging == null)) out.push('Live status is unavailable from at least one company here, so today’s level is modelled from rain and past spills rather than read from the monitors.');
    if (S.isForecast(l)) out.push('Later days rest on the rain forecast. Tomorrow is the most reliable day ahead; days three to five are less certain and can change by a level between updates.');
    if (p.kind === 'lake') out.push('A lake mixes spill water differently from a river, so the water can differ from one shore to another. The level is for this place’s position on the lake.');
    if (l === S.NO_OVERFLOWS) out.push('“No monitored overflow found upstream” is not a clean bill: unmonitored discharges, farm runoff, wildlife and other bathers still affect the water.');
    out.push('The forecast covers sewage. It does not cover blue-green algae, which the Environment Agency checks at bathing waters, or other hazards such as cold water and currents.');
    out.push(S.ECOLI_OFF);
    return out.map(esc);
  }

  // =====================================================================================================
  // Five days in depth
  function days(id, sel) {
    const p = S.byId[id];
    if (!p) return notFound();
    document.title = `Five days at ${p.name} · SwimSignal`;
    if (!p.days || !p.days.length) { view.innerHTML = `<div class="frame empty"><p class="crumbs"><a href="#/place/${id}">${ICON.back} ${esc(p.name)}</a></p><h1 class="h2" style="margin-top:12px">${esc(S.NO_FORECAST)}</h1><p class="lede" style="margin-top:8px">There is no five-day forecast for ${esc(p.name)} in this update. That is not a low level. ${esc(S.PLAIN_ACTION)}</p></div>${foot()}`; return; }
    let cur = Math.max(0, Math.min(4, +sel || 0));
    const cons = D.contributors[id] || [], pts = p.points || [], none = S.level(p, 0) === S.NO_OVERFLOWS;
    const range = i => { const m = (pts[i] && pts[i].members) || []; return i > 0 && m.length > 1 ? [Math.round(Math.min(...m) * 100), Math.round(Math.max(...m) * 100)] : null; };
    const cert = i => i === 0 ? [4, 'Highest: today uses live status'] : i === 1 ? [3, 'High: tomorrow'] : i === 2 ? [2, 'Lower: three days out'] : [1, 'Lowest: four or five days out'];
    view.innerHTML = `<div class="frame">
      <nav class="crumbs" aria-label="Breadcrumb"><a href="#/">Today</a><span aria-hidden="true">/</span><a href="#/place/${id}">${esc(p.name)}</a></nav>
      <header class="ptitle"><div><h1>The next five days</h1><p class="geo">${esc(p.name)} · ${esc(A.geoLine(p))}</p></div><div class="actions"><a class="btn" href="#/place/${id}">${ICON.back.replace('<svg', '<svg width="16" height="16"')} Place</a></div></header>
      <p class="eyebrow" style="margin:16px 0 0">${freshLine()}</p>
      <div class="daytabs" role="tablist" aria-label="Day">${p.days.map((d, i) => `<button type="button" role="tab" id="dt${i}" aria-controls="dp" aria-selected="${i === cur}" tabindex="${i === cur ? 0 : -1}" data-i="${i}"><span class="dn">${esc(S.dayShort(d.date))}</span><span class="dd">${esc(A.fmtDateS(d.date))}</span>${lvTag(S.level(p, i), { short: true })}</button>`).join('')}</div>
      <section class="daypanel" id="dp" role="tabpanel" aria-labelledby="dt${cur}"></section>
      <section class="section" aria-labelledby="h-cmp">
        <figure class="figure">
          <div class="fig-title"><h2 class="h2" id="h-cmp">${none ? 'Rain, day by day' : 'How the days compare'}</h2><span style="display:flex;gap:14px;flex-wrap:wrap">${kind('forecast')}</span></div>
          <div id="fig-days"></div>
          <p class="plain">${none ? 'No monitored overflow drains here, so there is no spill score. After heavy rain, wait a couple of days if you can.' : 'The dots are each day’s spill score; the bands behind them are the four levels. The shaded bar shows the range from three versions of the rain forecast. Today has none, because it uses what the monitors report now. Later days are less certain: treat Thursday to Saturday as a guide that can change by a level.'.replace('Thursday to Saturday', `${S.F.wd.format(S.dateOf(p.days[2].date))} to ${S.F.wd.format(S.dateOf(p.days[4].date))}`)}</p>
          <details class="tech"><summary>Technical detail</summary><p>The three rain-forecast members give three spill scores for days 2 to 5; the bar spans the lowest and highest. The issued score, the dot, comes from the forecast’s own combination and can sit outside the members’ range. The bands: low under 15, moderate 15 to 39, high 40 to 69, very high 70 and over.</p></details>
        </figure>
        <div class="scroll-x" style="margin-top:32px"><table class="compare"><caption class="sr">The five days side by side</caption>
          <thead><tr><th scope="col">Day</th>${p.days.map(d => `<th scope="col">${esc(S.dayShort(d.date))}<br>${esc(A.fmtDateS(d.date))}</th>`).join('')}</tr></thead>
          <tbody>
            <tr><th scope="row">Level</th>${p.days.map((d, i) => `<td>${lvTag(S.level(p, i), { short: true, size: 's' })}</td>`).join('')}</tr>
            ${none ? '' : `<tr><th scope="row">Spill score</th>${p.days.map(d => `<td class="n">${d.score ?? '–'}</td>`).join('')}</tr>
            <tr><th scope="row">Range, 3 rain forecasts</th>${p.days.map((d, i) => `<td class="n">${range(i) ? `${range(i)[0]} to ${range(i)[1]}` : i === 0 ? 'live' : '–'}</td>`).join('')}</tr>`}
            <tr><th scope="row">Rain, 48 h to midday</th>${p.days.map(d => `<td class="n">${A.mm(d.rain)} mm</td>`).join('')}</tr>
            ${p.wt ? `<tr><th scope="row">Water temperature</th>${p.days.map((d, i) => `<td class="n">${S.waterTemp(p, i) ?? '–'} °C</td>`).join('')}</tr>` : ''}
            <tr><th scope="row">Certainty</th>${p.days.map((d, i) => `<td><span class="certainty" aria-label="${cert(i)[1]}">${[0, 1, 2, 3].map(k => `<i class="${k < cert(i)[0] ? 'on' : ''}"></i>`).join('')}</span></td>`).join('')}</tr>
          </tbody></table></div>
      </section>
    </div>${foot()}`;
    AC.fiveDay(document.getElementById('fig-days'), p, { tall: true });
    const panel = document.getElementById('dp');
    const paint = () => {
      const d = p.days[cur], l = S.level(p, cur), r = range(cur), c = cert(cur);
      const top = cons.filter(o => o.p && o.p[cur] != null).map(o => Object.assign({}, o, { x: o.w * o.p[cur] })).sort((a, b) => b.x - a.x).slice(0, 5);
      panel.setAttribute('aria-labelledby', 'dt' + cur);
      panel.innerHTML = `<div>
          <p class="when" style="font-size:15px;color:var(--muted);display:flex;gap:10px;flex-wrap:wrap;margin-bottom:10px"><span>${esc(dayCap(d.date))}, ${esc(A.fmtDate(d.date))}</span>${kind(cur === 0 ? 'modelled' : 'forecast')}</p>
          ${p.official && p.official.restricts ? `<div class="official" role="note">${kind('official', p.official.publisher)}<p style="margin-top:6px;font-weight:600;color:var(--ink)">${esc(p.official.brief.replace(/^EA /, 'Environment Agency '))}</p></div>` : ''}
          <div class="headline lv-${A.key(l)}"><span class="big-meter">${meter(l, 'l')}</span><h2>${esc(S.headline(p, cur))}</h2></div>
          <p class="action lv-${A.key(l)}">${esc(S.action(p, cur))}</p>
          <div class="readings" style="margin-top:22px">
            ${none ? '' : `<div class="reading"><span class="rk">Spill score</span><span class="rv">${d.score}${r ? `<span style="font-size:15px;color:var(--muted)"> (${r[0]} to ${r[1]})</span>` : ''}</span><span class="rs">${r ? 'Range from three rain forecasts.' : 'Today uses live overflow status, so there is no forecast range.'}${d.by === 'rated poor' ? ' The level is set by the poor rating, not this score.' : ''}</span></div>`}
            <div class="reading"><span class="rk">Rain</span><span class="rv">${A.mm(d.rain)}<span style="font-size:15px"> mm</span></span><span class="rs">Forecast total in the 48 hours to midday.</span></div>
            <div class="reading"><span class="rk">Certainty</span><span class="rv word"><span class="certainty" aria-hidden="true">${[0, 1, 2, 3].map(k => `<i class="${k < c[0] ? 'on' : ''}"></i>`).join('')}</span></span><span class="rs">${esc(c[1])}.${cur >= 2 ? ' Later days are less certain than tomorrow.' : ''}</span></div>
          </div>
        </div>
        <div>
          <h3 class="h3" style="margin-bottom:4px">${none ? esc(S.FOUND_NONE) : `Where the risk comes from ${esc(S.dayWord(d.date))}`}</h3>
          ${none ? `<p class="small muted">${esc(S.OTHER_RISKS)}</p>` : top.length ? `<p class="small muted" style="margin-bottom:6px">The overflows that count most this day, by spill chance and weight.</p><ul class="contrib">${top.map(o => `<li><span><b style="font-weight:600">${esc(A.ovName(o.name))}</b></span><span class="tnum">${Math.round(o.p[cur] * 100)}% chance of spilling</span><span class="s">${Math.round(o.w * 100)}% weight · water takes ${Math.round(o.h)} h · ${esc(o.co || '')}</span></li>`).join('')}</ul><details class="tech"><summary>What weight means</summary><p>${esc(S.WEIGHT_SAID)}</p></details>` : '<p class="small muted">No overflow data for this day.</p>'}
        </div>`;
    };
    const tabs = [...view.querySelectorAll('[role="tab"]')];
    const go = (i, focus) => { cur = i; tabs.forEach((t, k) => { t.setAttribute('aria-selected', k === i); t.tabIndex = k === i ? 0 : -1; }); if (focus) tabs[i].focus(); paint(); history.replaceState(null, '', `#/place/${id}/days/${i}`); };
    tabs.forEach((t, i) => { t.addEventListener('click', () => go(i)); t.addEventListener('keydown', e => { if (e.key === 'ArrowRight') go((i + 1) % 5, true); if (e.key === 'ArrowLeft') go((i + 4) % 5, true); }); });
    paint();
  }

  function notFound() {
    view.innerHTML = `<div class="frame empty"><h1 class="h2">No place with that address</h1><p class="lede" style="margin-top:8px">Search the ${TOTAL} places instead.</p><div id="nf-search" style="max-width:560px;margin-top:18px"></div></div>`;
    A.searchBox(document.getElementById('nf-search'));
  }

  // =====================================================================================================
  // Router, search sheet, theme
  let lastRoute = '';
  function route() {
    const h = location.hash.replace(/^#/, '') || '/';
    const parts = h.split('/').filter(Boolean);
    const navKey = parts[0] === 'map' ? 'map' : parts[0] === 'you' ? 'you' : parts[0] === 'place' ? '' : 'home';
    document.querySelectorAll('[data-nav]').forEach(a => { if (a.dataset.nav === navKey) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
    document.body.dataset.route = parts[0] || 'home';
    A.hideTip();
    const same = lastRoute && lastRoute.split('/').slice(0, 3).join('/') === h.split('/').slice(0, 3).join('/') && parts[2] === 'days';
    lastRoute = h;
    if (parts[0] === 'place' && parts[2] === 'days') days(parts[1], parts[3]);
    else if (parts[0] === 'place') place(parts[1]);
    else if (parts[0] === 'map') mapScreen(parts[1]);
    else if (parts[0] === 'you') you();
    else home();
    if (!same) window.scrollTo(0, 0);
  }
  window.addEventListener('hashchange', route);
  window.addEventListener('ssa-theme', route);
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { if (!document.documentElement.dataset.theme) route(); });
  document.getElementById('theme').addEventListener('click', () => A.setTheme(A.isDark() ? 'light' : 'dark'));
  A.themeLabel();

  const sheet = document.getElementById('searchsheet');
  let sheetQ = null, opener = null;
  function openSearch(e) {
    opener = e && e.currentTarget;
    sheet.hidden = false;
    if (!sheetQ) sheetQ = A.searchBox(document.getElementById('sheet-search'), { onGo: closeSearch });
    sheetQ.value = ''; sheetQ.dispatchEvent(new Event('input'));
    setTimeout(() => sheetQ.focus(), 0);
  }
  function closeSearch() { sheet.hidden = true; if (opener) opener.focus(); }
  document.getElementById('open-search').addEventListener('click', openSearch);
  document.getElementById('tab-search').addEventListener('click', openSearch);
  document.getElementById('close-search').addEventListener('click', closeSearch);
  sheet.addEventListener('click', e => { if (e.target === sheet) closeSearch(); });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && !sheet.hidden) closeSearch();
    if (e.key === '/' && sheet.hidden && !/input|select|textarea/i.test(document.activeElement.tagName)) { e.preventDefault(); openSearch(); }
  });

  staleNotice();
  route();
})();
