// The event-day pack (event.html): one venue on one day, for an open-water event organiser deciding go or no-go,
// and a plain summary to paste into an email. A prototype for the organiser interviews (docs/MARKETS-2026-10.md
// §6a: interviews first, nothing sold). The build writes the page only when DIPCAST_EVENT_PACK is "1"
// (build_site.write_event); it is noindex, in no sitemap and linked from no page, so nothing changes for swimmers.
//
// In order: official advice first; the day's level and why (record.js's levelBlock, so it never disagrees with the
// decision record or the spot's page); the five days; the overflows upstream, with the spills of the last 48 hours
// and where the spill map puts their water at the event's start time (plume.js's words); past lab samples; the
// conditions (rain, water temperature in the app's own words, river or lake level, weather, flood alerts, algae);
// what changed since the last update (since.js); what the forecast cannot see (record.js); the email summary; the
// data credits and issue id (printed.js).
//
// The address: event.html#spot=<id>&day=YYYY-MM-DD&start=HH:MM&org=<name>. Nothing is stored or sent. While open,
// the page asks for the forecast again every 20 minutes and when it comes back into view (the live sign's pace),
// and redraws only when a newer forecast has been issued.
//
// A plain script, as record.js: the page loads levels.js, evidence.js, organisers.js, printed.js, eatoday.js,
// experience.js, since.js, plume.js, record.js and preview/model.js first, and this file finds their names there.
// In Node it requires them (tests/site_event.test.cjs); preview/model.js and since.js need levels.js's and
// eatoday.js's names as globals there, which the test sets.
const EventPack = (() => {
  const node = typeof module === 'object' && module.exports;
  const R = node ? require('./levels.js') : { ORDER, setToday, today, readerDay, fromDay, risk, level, daily, dayHeadline };
  const O = node ? require('./organisers.js') : Organisers;
  const Rec = node ? require('./record.js') : Record;
  const P = node ? require('./printed.js') : Printed;
  const E = node ? require('./evidence.js') : { evidenceAge, evidenceSample };
  const EA = node ? require('./eatoday.js') : { eaTodayBrief, eaTodayFirst, eaTodayLabel, eaTodayLead };
  const PL = node ? require('./plume.js') : { plumeSaid, plumeRowSaid, plumeGapsSaid, plumeTime, PLUME_ESTIMATE, PLUME_BACK_H, PLUME_AHEAD_H };
  const SN = node ? require('./since.js') : { lastSaid, seenRecord };
  const PV = node ? require('./preview/model.js') : window.PV;

  const TZ = 'Europe/London';
  const PAGE_ID = /^[A-Za-z0-9_-]+$/;
  const ISO = /^\d{4}-\d{2}-\d{2}$/;
  const HM = /^([01]\d|2[0-3]):[0-5]\d$/;
  const REFRESH_MIN = 20;   // as the live sign (embed.html?screen)
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const plain = h => String(h ?? '').replace(/<[^>]+>/g, '').replace(/&nbsp;/g, ' ').replace(/&lt;/g, '<').replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim();
  const cap = s => s ? s.charAt(0).toUpperCase() + s.slice(1) : '';
  const nil = v => v === null || v === undefined;
  const noon = iso => new Date(iso + 'T12:00:00');
  const longDate = iso => noon(iso).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
  const shortDay = iso => noon(iso).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });
  const shortDate = iso => noon(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
  const at = t => new Date(t).toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: TZ });
  const clock = t => new Date(t).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: TZ });
  const spotHref = id => PAGE_ID.test(id) ? `spot/${id}/` : `./?spot=${encodeURIComponent(id)}`;
  const row = (label, body) => body ? `<dt>${label}</dt><dd>${body}</dd>` : '';
  const n1 = (k, one, many) => `${k} ${k === 1 ? one : many}`;
  const readerSet = (data, now) => { const built = String(data.generated_at).slice(0, 10), day = R.readerDay(data.generated_at, now);
    R.setToday(day); for (const x of data.spots || []) R.fromDay(x, day, built); };

  // A UK clock time on a UK date as a moment: the wall time is tried as UTC, then moved by London's offset then.
  function londonMs(iso, hm) {
    const guess = Date.parse(`${iso}T${hm}:00Z`);
    const [h, m] = new Intl.DateTimeFormat('en-GB', { timeZone: TZ, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(new Date(guess)).split(':').map(Number);
    const [H, M] = hm.split(':').map(Number);
    let d = (h * 60 + m) - (H * 60 + M);
    if (d > 720) d -= 1440; if (d < -720) d += 1440;
    return guess - d * 6e4;
  }

  // ------------------------------------------------------------------ the day's level, and the five days
  // The level a day shows, as the spot's page and the record give it: "Low risk", "No forecast for this day".
  function dayLevel(s, iso) {
    const head = R.dayHeadline(s, iso);
    return { head, level: (R.daily(s) ? (((s.days || []).find(d => d.date === iso)) ? R.risk(s, (s.days || []).find(d => d.date === iso)).level : null) : R.level(s)) || null };
  }
  function fiveDays(s, iso) {
    const days = (s.days || []).slice(0, 5);
    if (!R.daily(s) || !days.length) return [];
    return days.map(d => { const { head, level } = dayLevel(s, d.date);
      return { date: d.date, event: d.date === iso, words: R.ORDER[level] !== undefined ? `${cap(level)} risk` : head, level, rain: d.rain_48h_mm }; });
  }

  // ------------------------------------------------------------------ the overflows and the last 48 hours
  // The counts the spot's page gives (s.now), and the replay's spills with where the spill map puts their water at
  // the event's start. Beyond the map's 48 hours after the update it says so: spills that start after the update
  // are never drawn, so the map has nothing to say about a start three days away.
  function spills(s, replay, startMs, data) {
    const total = (s.upstream_summary || {}).overflows || 0, n = s.now || {};
    const out = { total, discharging: n.discharging_upstream, monitored: n.monitored_upstream, rows: [], at: '', gaps: '', missing: false };
    if (!total) return out;
    if (!replay) { out.missing = true; return out; }
    out.rows = (replay.overflows || []).filter(r => (r.spills || []).length);
    out.gaps = PL.plumeGapsSaid(replay, {});
    const gen = Date.parse(replay.generated_at || data.generated_at);
    const dark = ['stale', 'offline', 'no_feed'].reduce((m, k) => m + (((replay.quiet || {})[k] || {}).n || 0), 0);
    if (Number.isFinite(startMs) && startMs - gen <= PL.PLUME_AHEAD_H * 36e5 && gen - startMs <= PL.PLUME_BACK_H * 36e5)
      out.at = PL.plumeSaid(replay.overflows || [], gen, startMs, dark, replay.recent_spill_hours || 48);
    else if (Number.isFinite(startMs) && startMs > gen)
      out.at = `The start is more than ${PL.PLUME_AHEAD_H} hours after this update, so the spill map cannot place any water there yet. It draws only spills already reported, and new spills can start before then.`;
    return out;
  }
  function spillCounts(x) {
    if (!x.total) return '';
    const parts = [`${n1(x.total, 'storm overflow', 'storm overflows')} upstream counted by the forecast`];
    if (!nil(x.discharging)) parts.push(`${x.discharging} discharging when it was issued`);
    if (!x.missing) parts.push(x.rows.length ? `${n1(x.rows.length, 'overflow', 'overflows')} with a spill reported in the last 48 hours` : 'no spill reported at any of them in the last 48 hours');
    return cap(parts.join('; ')) + '.';
  }

  // ------------------------------------------------------------------ past lab samples
  // The latest few from the sample page's file (data/research/ecoli/<id>.json), a count given as a limit in words,
  // as samples.js says it. Another group's samples nearby, from local-samples.json, as a line. None is never "clean".
  const count = x => x.q === '<' ? `below ${x.ecoli}` : x.q === '>' ? `above ${x.ecoli}` : `${x.ecoli}`;
  function samples(s, ecoli, local) {
    const out = { latest: [], summary: '', other: '', none: false, rating: '' };
    const cl = s.classification;
    if (cl && cl.class) out.rating = `Environment Agency rating: ${cap(String(cl.class).toLowerCase())}, for ${cl.year}, from its lab samples over up to four seasons.`;
    if (ecoli && Array.isArray(ecoli.samples) && ecoli.samples.length) {
      out.latest = ecoli.samples.slice(-5).reverse().map(x => ({ date: String(x.t).slice(0, 10), said: `${count(x)} E. coli per 100 ml${x.over ? ', over the 900 line' : ''}` }));
      const m = ecoli.summary || {};
      if (m.samples) out.summary = `${m.samples} Environment Agency samples from ${shortDate(m.first)} to ${shortDate(m.last)}, ${m.over_900 || 0} of them over 900 E. coli per 100 ml.`;
    } else if (s.lab_sample && s.lab_sample.taken_at) {
      out.latest = [{ date: String(s.lab_sample.taken_at).slice(0, 10), said: `${s.lab_sample.ecoli} E. coli per 100 ml` }];
    }
    const l = ((local || {}).spots || {})[s.id];
    if (l && l.samples) out.other = `${esc(l.by)} also sample ${l.elsewhere ? `at ${esc(l.place)}${nil(l.km) ? '' : `, ${l.km} km away`}` : 'here'}: ${l.samples} samples from ${shortDate(l.first)} to ${shortDate(l.last)}.`;
    out.none = !out.latest.length && !out.other && !out.rating;
    return out;
  }

  // ------------------------------------------------------------------ conditions on the day (not part of the level)
  function conditions(s, iso, data, now) {
    const c = [];
    const x = (s.days || []).find(d => d.date === iso);
    if (x && !nil(x.rain_48h_mm)) c.push(['Rain', `${Math.round(x.rain_48h_mm)} mm forecast in the 2 days to midday on the day.`]);
    const wt = PV && PV.waterTemp ? PV.waterTemp(s, iso, now) : null;
    if (wt) c.push(['Water temperature', `${wt.value}. ${wt.note}`]);
    const rs = s.river_state;
    if (rs && !nil(rs.level_m) && rs.observed_at) c.push([rs.water === 'lake' ? 'Lake level' : 'River level', `${rs.level_m.toFixed(2)} m at ${rs.station}${nil(rs.distance_km) ? '' : `, ${rs.distance_km} km away`}`
      + `${!nil(rs.typical_low_m) && !nil(rs.typical_high_m) ? `; its usual range is ${rs.typical_low_m.toFixed(2)} to ${rs.typical_high_m.toFixed(2)} m` : ''}. Read ${at(rs.observed_at)}, ${E.evidenceAge(rs.observed_at, now).toLowerCase()}. Today's reading, not a forecast for the day.`]);
    const w = PV && PV.dayWeather ? PV.dayWeather(s, iso) : '';
    const wd = (((s.weather || {}).days) || []).find(d => d.date === iso);
    if (w) c.push(['Weather', `${w}${wd && !nil(wd.gust_kmh) ? `, gusts ${Math.round(wd.gust_kmh * 0.621371)} mph` : ''}.`]);
    if (Array.isArray(s.flood_alerts)) { const fl = s.flood_alerts.filter(f => f && f.severity);
      c.push(['Flood alerts', fl.length ? fl.map(f => `${f.severity} in force here: ${f.area}.`).join(' ') : 'None in force within 10 km when the forecast was made.']); }
    else if (s.flood_alerts === null) c.push(['Flood alerts', 'Not checked: the Environment Agency did not answer when this forecast was made.']);
    if (s.algae && s.algae.date) c.push(['Algae at the last check', `${cap(s.algae.phrase)}, on ${shortDate(s.algae.date)}. By eye, not a lab test.`]);
    return c;
  }

  // ------------------------------------------------------------------ the parts, gathered once for both outputs
  function gather(st, data, replay, ecoli, local, since, now) {
    readerSet(data, now);
    const s = st.spot ? (data.spots || []).find(x => x.id === st.spot) || null : null;
    const iso = st.day && ISO.test(st.day) ? st.day : R.today();
    const start = st.start && HM.test(st.start) ? st.start : null;
    const startMs = start ? londonMs(iso, start) : NaN;
    if (!s) return { s: null, iso, start, st };
    const w = O.when(s, iso);
    const official = EA.eaTodayBrief(s);
    const prev = since && since.issued_at === data.generated_at ? ((since.spots || {})[s.id] || null) : undefined;
    return { s, iso, start, startMs, st, w, data, now,
      official: official ? { label: EA.eaTodayLabel(s), lead: EA.eaTodayLead(s), brief: official, first: EA.eaTodayFirst(s) } : null,
      day: dayLevel(s, iso), days: fiveDays(s, iso), spill: spills(s, replay, startMs, data), lab: samples(s, ecoli, local),
      cond: conditions(s, iso, data, now),
      changed: prev === undefined ? '' : SN.lastSaid(since, prev, SN.seenRecord(s, data.generated_at, now)) };
  }

  // ------------------------------------------------------------------ the page
  const LIMITS = 'It is a forecast, not a water test: nothing was sampled at the water for it, and no level means the water is safe or clean. '
    + 'It does not cover algae, leptospirosis (Weil\'s disease), runoff from farms and roads, outfalls no one monitors, or physical dangers such as cold water and currents. '
    + 'Missing data never means low risk: treat it as unknown. Your organisation makes the decision.';
  // The answer first, then one line, as For organisations opens (docs/DESIGN.md, "The answer first on Accuracy,
  // Research and For organisations", 17 November 2026); the full limits and the live scores under "What it is and is not".
  const ONE_LINE = 'It is a forecast, not a water test. It misses many spills, and your organisation makes the decision.';
  function isAndIsNot(g, ver, base) {
    return `<h3>What it is and is not</h3><p>SwimSignal's pollution risk forecast for one venue on one day${g.st.org ? `, prepared for <b>${esc(g.st.org)}</b>` : ''}. `
      + `Use it beside lab tests, checks at the water, the Environment Agency's advice and the water companies' own spill alerts. ${esc(LIMITS)}</p>`
      + `<p class="r-note">${Rec.accuracy(ver, base)}</p>`;
  }
  function view(g, ver, base) {
    if (!g.s) return `<p class="notice">${g.st.spot ? `No spot with the id <b>${esc(g.st.spot)}</b> is in this forecast.` : 'Choose a venue.'}</p>`;
    const { s, iso, w, data } = g;
    let h = `<h2 class="r-spot">${esc(s.name)}</h2><p class="r-day">${esc(longDate(iso))}${g.start ? `, start ${esc(g.start)}` : ''}</p>`
      + `<p class="r-meta">${g.st.org ? `Prepared for ${esc(g.st.org)} · ` : ''}forecast issued ${esc(at(data.generated_at))} · issue id <b>${esc(P.issueId(data))}</b> · <a href="${esc(spotHref(s.id))}">the venue's page</a></p>`;
    const m = (g.now - Date.parse(data.generated_at)) / 60000;
    if (m > O.STALE_MIN) h += `<p class="notice" role="alert"><b>Stale.</b> This forecast was issued ${esc(at(data.generated_at))} and has not been updated since. Treat everything below as out of date.</p>`;
    if (w.state === 'past') return h + '<p>That day has passed. This page shows only the latest forecast.</p>';
    if (w.state === 'later') return h + `<p>The forecast for ${esc(longDate(iso))} first appears on <b>${esc(longDate(w.from))}</b>, as the last of its five days. Until then the organisers' page gives the dates to plan for: <a href="organisers.html#spot=${encodeURIComponent(s.id)}&amp;date=${iso}">dates to plan for</a>.</p>`;
    if (g.official) h += `<p class="r-official"><b>${esc(g.official.label)}:</b> ${esc(g.official.brief)}. Not part of the level below; ${esc(g.official.first.toLowerCase())}.</p>`;
    h += `<h3>The level for the day, and why</h3>${Rec.levelBlock(s, iso, w, data)}<p class="r-note">${ONE_LINE}</p>`;
    if (g.days.length) h += '<h3>The five days</h3><ul class="e-days">' + g.days.map(d => `<li${d.event ? ' class="e-on"' : ''}><span class="e-d">${esc(shortDay(d.date))}${d.event ? ' (event)' : ''}</span>`
      + `<span class="e-w ${esc((d.level || 'na').replace(' ', ''))}">${esc(d.words)}</span>${nil(d.rain) ? '' : `<span class="e-rain">${Math.round(d.rain)} mm rain in 2 days</span>`}</li>`).join('') + '</ul>';
    const x = g.spill;
    h += '<h3>Storm overflows upstream, the last 48 hours</h3>';
    if (!x.total) h += `<p>${esc(R.dayHeadline(s, iso))}.</p>`;
    else {
      h += `<p>${esc(spillCounts(x))}</p>`;
      if (x.missing) h += '<p class="notice">The list of recent spills could not be loaded, so they are not known here. The venue\'s page has them.</p>';
      else {
        if (x.at) h += `<p><b>At the start time.</b> ${esc(x.at)}</p>`;
        if (x.rows.length) h += `<ul class="r-ovs">${x.rows.map(r => PL.plumeRowSaid(r)).join('')}</ul>`;
        h += `<p class="r-note">${esc(PL.PLUME_ESTIMATE)} ${esc(x.gaps)} <a href="${esc(spotHref(s.id))}#spill-map">The spill map</a> draws it.</p>`;
      }
    }
    const L = g.lab;
    h += '<h3>Past lab samples</h3>';
    if (L.none) h += '<p>SwimSignal has no lab samples for this venue. That is not a sign the water is clean: no one\'s results are in its data.</p>';
    else {
      if (L.rating) h += `<p>${esc(L.rating)}${g.s.classification && /^https:\/\//.test(g.s.classification.url || '') ? ` <a href="${esc(g.s.classification.url)}">The Environment Agency's page</a>.` : ''}</p>`;
      if (L.latest.length) h += `<ul class="e-lab">${L.latest.map(y => `<li><b>${esc(shortDate(y.date))}</b>: ${esc(y.said)}</li>`).join('')}</ul>`;
      if (L.summary) h += `<p class="r-note">${esc(L.summary)} <a href="samples.html#spot=${encodeURIComponent(s.id)}">Every sample</a>.</p>`;
      if (L.other) h += `<p class="r-note">${L.other}</p>`;
      h += '<p class="r-note">Past samples, not the water on the day.</p>';
    }
    if (g.cond.length) h += `<h3>Conditions on the day</h3><p class="r-note">Not part of the pollution level.</p><dl class="fields">${g.cond.map(([k, v]) => row(esc(k), esc(v))).join('')}</dl>`;
    if (g.changed) h += `<h3>What changed</h3><p>${esc(g.changed)}</p>`;
    h += isAndIsNot(g, ver, base) + `<h3>What the forecast cannot see</h3><ul class="r-cannot">${Rec.cannotSee(s).map(t => `<li>${esc(t)}</li>`).join('')}</ul>`;
    h += `<h3 id="e-mail-h">For an email</h3><p class="r-note screen-only">The same, in plain text to paste into an email to the people who decide.</p>`
      + `<pre class="e-mail" id="e-mail">${esc(emailText(g, base))}</pre>`
      + '<p class="actions screen-only"><button type="button" class="btn" id="e-copy">Copy the summary</button> <button type="button" class="btn" id="print">Print this page</button></p>'
      + `<p class="r-note">For a signed record of the decision: <a href="record.html#spot=${encodeURIComponent(s.id)}&amp;day=${iso}${g.st.org ? `&amp;org=${encodeURIComponent(g.st.org)}` : ''}">the decision record for this day</a>.</p>`;
    return h + P.credits(data, [s], base, Rec.gauge(s) ? ['gauge'] : []);
  }

  // ------------------------------------------------------------------ the email summary
  // Plain text, about twenty lines, the page's own words in the page's order. Official advice first.
  function emailText(g, base) {
    const { s, iso, data } = g;
    const L = [], x = g.spill, lab = g.lab;
    L.push(`${s.name}: ${longDate(iso)}${g.start ? `, start ${g.start}` : ''}`);
    L.push(`SwimSignal forecast issued ${at(data.generated_at)} (issue id ${P.issueId(data)})${g.st.org ? `, prepared for ${g.st.org}` : ''}.`);
    L.push('');
    const ea = s.classification && /^https:\/\//.test(s.classification.url || '') ? ` Check the Environment Agency's own page too: ${s.classification.url}` : '';
    L.push(g.official ? `${g.official.lead}: ${g.official.brief}. ${g.official.first}; the rest is SwimSignal's forecast only.` : `Official advice: none in SwimSignal's data for this venue.${ea}`);
    L.push(`Pollution level for the day: ${g.day.head}.`);
    if (g.days.length) L.push(`Five days: ${g.days.map(d => `${shortDay(d.date)} ${d.words.toLowerCase()}${d.event ? ' (event)' : ''}`).join('; ')}.`);
    if (x.total) {
      L.push(spillCounts(x));
      if (x.at) L.push(`At the start time: ${x.at}`);
      if (x.gaps) L.push(x.gaps);
      for (const r of x.rows.slice(0, 5)) L.push(`- ${plain(PL.plumeRowSaid(r))}`);
      if (x.rows.length > 5) L.push(`- ${x.rows.length - 5} more on the page.`);
    }
    if (lab.rating) L.push(lab.rating);
    L.push(lab.latest.length ? `Latest lab sample: ${lab.latest[0].said}, ${shortDate(lab.latest[0].date)}. Past samples, not the water on the day.`
      : lab.other ? plain(lab.other) : 'Lab samples: none in SwimSignal\'s data. That is not a sign the water is clean.');
    for (const [k, v] of g.cond) L.push(`${k}: ${v}`);
    if (g.changed) L.push(g.changed);
    L.push('');
    L.push(LIMITS);
    L.push(`Live page: ${base}event.html${toHash(g.st)}`);
    return L.join('\n');
  }

  // ------------------------------------------------------------------ the address
  const fromHash = h => { const p = new URLSearchParams(String(h || '').replace(/^#/, ''));
    const day = p.get('day'), start = p.get('start'), org = (p.get('org') || '').trim().slice(0, 80);
    return { spot: p.get('spot') || null, day: day && ISO.test(day) ? day : null, start: start && HM.test(start) ? start : null, ...(org ? { org } : {}) }; };
  const toHash = st => { const p = new URLSearchParams();
    for (const k of ['spot', 'day', 'start', 'org']) if (st[k]) p.set(k, st[k]);
    const q = p.toString(); return q ? '#' + q : ''; };

  async function start() {
    const sel = document.getElementById('spot'), date = document.getElementById('day'), time = document.getElementById('start'), out = document.getElementById('pack');
    const status = document.getElementById('checked');
    const base = new URL('./', location.href).href;
    const json = (u, opt = true) => fetch(u, { cache: 'no-cache' }).then(r => r.ok ? r.json() : null).catch(() => opt ? null : Promise.reject());
    let data = null, ver = null, since = null, local = null;
    const files = new Map();   // the venue's replay and samples, per forecast
    async function load() {
      const d = await json('data/spots.json');
      if (!d) return false;
      if (data && d.generated_at === data.generated_at) return false;
      [ver, since, local] = await Promise.all([json('data/verification.json'), json('data/since-last.json'), local ? Promise.resolve(local) : json('data/research/local-samples.json')]);
      data = d; files.clear(); return true;
    }
    async function venueFiles(s) {
      const k = s.id;
      if (!files.has(k)) files.set(k, Promise.all([
        PAGE_ID.test(s.id) && (s.upstream_summary || {}).overflows ? json(`data/spot/${s.id}-replay.json`) : null,
        PAGE_ID.test(s.id) && (s.sample_history || {}).samples ? json(`data/research/ecoli/${s.id}.json`) : null]));
      return files.get(k);
    }
    async function draw() {
      if (!data) return;
      const st = fromHash(location.hash), s0 = st.spot ? (data.spots || []).find(x => x.id === st.spot) : null;
      sel.value = s0 ? s0.id : ''; date.value = st.day || R.today(); time.value = st.start || '';
      const [replay, ecoli] = s0 ? await venueFiles(s0) : [null, null];
      const g = gather(st, data, replay, ecoli, local, since, Date.now());
      document.title = g.s ? `${g.s.name}, ${shortDay(g.iso)}: event day · SwimSignal` : 'Event day · SwimSignal';
      out.innerHTML = view(g, ver, base);
      const pr = document.getElementById('print'); if (pr) pr.addEventListener('click', () => window.print());
      const cp = document.getElementById('e-copy');
      if (cp) cp.addEventListener('click', () => { const t = document.getElementById('e-mail').textContent;
        (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(() => { cp.textContent = 'Copied'; setTimeout(() => { cp.textContent = 'Copy the summary'; }, 2000); }, () => { cp.textContent = 'Select the text above and copy it'; }); });
    }
    async function check() {
      const fresh = await load();
      if (status) status.textContent = data ? `Checked for a newer forecast at ${clock(Date.now())}. This page asks again every ${REFRESH_MIN} minutes while it is open.` : '';
      if (fresh) { fill(); await draw(); }
    }
    function fill() {
      const spots = (data.spots || []).slice().sort((a, b) => a.name.localeCompare(b.name, 'en-GB'));
      const keep = sel.value;
      sel.innerHTML = '<option value="">Choose a venue</option>' + spots.map(s => `<option value="${esc(s.id)}">${esc(s.name)}</option>`).join('');
      sel.value = keep; sel.disabled = false;
    }
    if (!(await load())) { sel.innerHTML = '<option value="">The venues could not be loaded</option>'; out.innerHTML = '<p class="notice">The forecast could not be loaded. Try again later.</p>'; return; }
    fill();
    const go = () => { const st = { ...fromHash(location.hash), spot: sel.value || null, day: ISO.test(date.value) ? date.value : null, start: HM.test(time.value) ? time.value : null };
      const addr = location.pathname + location.search + toHash(st);
      if (addr !== location.pathname + location.search + location.hash) { history.replaceState(null, '', addr); draw(); } };
    for (const el of [sel, date, time]) el.addEventListener('change', go);
    document.getElementById('pick').addEventListener('submit', e => { e.preventDefault(); go(); });
    window.addEventListener('hashchange', draw);
    document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') check(); });
    setInterval(check, REFRESH_MIN * 60e3);
    if (status) status.textContent = `Checked for a newer forecast at ${clock(Date.now())}. This page asks again every ${REFRESH_MIN} minutes while it is open.`;
    await draw();
  }

  return { ONE_LINE, gather, view, emailText, fromHash, toHash, londonMs, fiveDays, spills, samples, conditions, start, LIMITS, REFRESH_MIN };
})();

if (typeof module === 'object' && module.exports) module.exports = EventPack;
else if (document.getElementById('pack')) EventPack.start();
