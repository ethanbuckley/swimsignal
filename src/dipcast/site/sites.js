// The sites view (sites.html): several listed spots on one page, for an activity centre, a club or a
// council, to bookmark and print before a session (docs/MARKETS-2026-10.md). Each spot is one row:
// its name, its headline, the five days as the list's bars, the reason in one line, and links to the
// spot's page and to a decision record (record.html). The forecast's issue time and its issue id are said
// once at the top, with the app's stale notice, and the data credits for the listed spots close the page
// (printed.js). Printed, nine rows and the credits fit one A4 page.
//
// The words are the site's own: the headline and the reason are levels.js's (headParts, weekNext), and a
// low day's clause is organisers.js's (spilling, the spot page's words), so a row never disagrees with the
// spot's page, the list or an alert.
//
// Nothing is stored or sent: the spots and the name are after the # in the address,
// sites.html#spots=wharfe-burnsall,grasmere&name=Club%20launches (lists.js, sitesHash, makes it). An id
// that is not in the forecast, renamed or removed, is listed as not found; the page never fails on one.
//
// The same file runs "Put several spots on one page" on the organisers' page (maker), from the spots that page has
// already loaded into its spot list.
//
// A plain script, as organisers.js: the page loads levels.js, lists.js, organisers.js and printed.js first, and
// this file finds their names there; Node requires them for the tests (tests/site_sites.test.cjs). The
// organisers' page loads this file for the maker alone, without printed.js.
const Sites = (() => {
  const node = typeof module === 'object' && module.exports;
  const R = node ? require('./levels.js')
    : { ORDER, COVER, NO_FORECAST, NO_OVERFLOWS, NO_RIVER, OTHER_RISKS, setToday, today, readerDay, fromDay, rank, risk, level, dayLevel, headParts, dayHeadline, weekNext, daily, walesWords, trialWords, eaUnchecked };   // levels.js's globals
  // The reader's day, as the swimmer pages take it (levels.js, readerDay and fromDay): with the build's date, between
  // midnight and the next build this page called yesterday "Today" (docs/RELIABILITY-CHECKS-2026-11.md, "Midnight";
  // these pages were left on the build's day then, and moved on 11 December 2026). Each row keeps its own date.
  const readerSet = (data, now) => { const built = String(data.generated_at).slice(0, 10), day = R.readerDay(data.generated_at, now);
    R.setToday(day); for (const x of data.spots || []) R.fromDay(x, day, built); };
  const Li = node ? require('./lists.js') : { listName, listIds, sitesHash, LINK_SPOTS_MAX };
  const O = node ? require('./organisers.js') : Organisers;
  const P = node ? require('./printed.js') : typeof Printed === 'undefined' ? null : Printed;
  // Reviewed official advice, in the compact form the app's rows use (eatoday.js, eaTodayBrief): under the
  // headline, never in it. Without eatoday.js (an older page), none.
  const brief = node ? require('./eatoday.js').eaTodayBrief : typeof eaTodayBrief === 'function' ? eaTodayBrief : () => '';
  const first = node ? require('./eatoday.js').eaTodayFirst : typeof eaTodayFirst === 'function' ? eaTodayFirst : () => 'Read the official notice first';   // follow only a restricting notice
  const lead = node ? require('./eatoday.js').eaTodayLead : typeof eaTodayLead === 'function' ? eaTodayLead : () => 'Official';   // or "Local advice", for a council's or an owner's own
  const restricts = node ? require('./eatoday.js').eaTodayRestricts : typeof eaTodayRestricts === 'function' ? eaTodayRestricts : () => false;
  const PAGE_ID = /^[A-Za-z0-9_-]+$/;   // the app and build_site.py use the same rule
  const DEFAULT_NAME = 'Sites view';
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const cap = s => s ? s.charAt(0).toUpperCase() + s.slice(1) : '';
  const nil = v => v === null || v === undefined;
  const tone = l => l === R.NO_OVERFLOWS || l === R.NO_RIVER ? 'clear' : R.ORDER[l] === undefined ? 'na' : l.replace(' ', '');   // index.html's
  const spotHref = id => PAGE_ID.test(id) ? `spot/${id}/` : `./?spot=${encodeURIComponent(id)}`;
  const recordHref = (id, iso) => `record.html#spot=${encodeURIComponent(id)}&day=${iso}`;
  const initial = iso => new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', { weekday: 'narrow' });
  const shortDay = iso => new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', { weekday: 'short' });
  const ago = m => { const t = Math.max(0, Math.round(m)); return t < 60 ? `${t} min` : t % 60 ? `${Math.floor(t / 60)} h ${t % 60} min` : `${t / 60} h`; };
  const dated = iso => new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });   // "Thu 22 Oct"
  const ISO = /^\d{4}-\d{2}-\d{2}$/;
  // The day the link asks for (day=), while view draws, where it is one of the forecast's five days; else null,
  // and the rows give the usual headline. Set as levels.js sets its today (setToday).
  let DAY = null;

  // ------------------------------------------------------------------ the address
  // What the link holds: the spots, in order, each once, and the name. Read as lists.js reads a shared
  // list: a part that cannot be decoded is dropped, not fatal; at most LINK_SPOTS_MAX spots.
  // A briefing's link also holds its session's day (scripts/briefing.py, sites_url): &day=2026-10-22.
  function fromHash(hash) {
    const parts = String(hash || '').replace(/^#/, '').split('&').map(p => { const i = p.indexOf('='); return i < 0 ? [p, ''] : [p.slice(0, i), p.slice(i + 1)]; });
    const raw = k => { const p = parts.find(([key]) => key === k); return p ? p[1] : null; };
    const dec = s => { try { return decodeURIComponent(s); } catch (e) { return ''; } };
    const spots = raw('spots');
    const ids = spots === null ? [] : Li.listIds(spots.split(',').map(dec)).slice(0, Li.LINK_SPOTS_MAX);
    const day = raw('day');
    return { ids, name: Li.listName(dec((raw('name') || '').replace(/\+/g, ' '))), ...(ISO.test(day || '') ? { day } : {}) };
  }
  // The spots in the forecast, in the link's order, and the ids that are not.
  function pick(data, ids) {
    const by = new Map((data.spots || []).map(s => [s.id, s]));
    return { found: ids.filter(id => by.has(id)).map(id => by.get(id)), missing: ids.filter(id => !by.has(id)) };
  }

  // ------------------------------------------------------------------ a row
  // The five days as the list draws them: a bar a day in its level's colour, the day's letter under it.
  // Where nothing upstream can spill there is no level to colour, so the bars show the rain (40 mm fills
  // one), as the list's do. Read out as words, since the bars alone say nothing to a screen reader.
  // Today's letter is dark; with a day asked for, that day's letter instead, underlined (.wk.on).
  const mark = (x, i) => DAY ? (x.date === DAY ? ' on' : '') : i ? '' : ' first';
  function week(s) {
    const days = (s.days || []).slice(0, 5);
    if (!days.length) return '';
    if (!R.daily(s)) {
      if (!days.some(x => !nil(x.rain_48h_mm))) return '';
      const said = days.map(x => `${shortDay(x.date)} ${nil(x.rain_48h_mm) ? 'no figure' : Math.round(x.rain_48h_mm) + ' mm'}`).join(', ');
      return `<span class="week rain" role="img" aria-label="Rain in the 2 days to midday: ${esc(said)}">${days.map((x, i) =>
        `<span class="wk${mark(x, i)}"><i style="--h:${nil(x.rain_48h_mm) ? 3 : Math.round(3 + 21 * Math.min(1, x.rain_48h_mm / 40))}px"></i><b>${initial(x.date)}</b></span>`).join('')}</span>`;
    }
    if (R.ORDER[R.level(s)] === undefined) return '';
    const lv = days.map(x => R.risk(s, x).level);
    const said = days.map((x, i) => `${shortDay(x.date)} ${lv[i] ? lv[i] + ' risk' : 'no forecast'}`).join(', ');
    return `<span class="week" role="img" aria-label="Pollution risk, next five days: ${esc(said)}">${days.map((x, i) =>
      `<span class="wk${mark(x, i)}"><i class="${lv[i] ? tone(lv[i]) : ''}"></i><b>${initial(x.date)}</b></span>`).join('')}</span>`;
  }
  // The headline, as the list and the spot's page give it ("High risk tomorrow", "High risk: rated poor"), and the
  // reason in one line: what set it and where the five days go, or, at a low spot, how many of the
  // overflows upstream are expected to spill today, in the spot page's words.
  // Then what it cannot count or check, short, as under the list's rows: the overflows in Wales, and at a
  // bathing water the EA's advice for today (levels.js, walesWords and eaUnchecked).
  // A reviewed notice on the row (brief) says when it was checked, so "not checked" is left out there.
  const gaps = (s, onDay = false) => [R.walesWords(s, true), R.trialWords(s, true), R.eaUnchecked(s) && !brief(s) ?`${onDay ? 'EA advice on the day' : "Today's EA advice"} not shown: see the EA's page` : ''].filter(Boolean).map(w => w + '.').join(' ');
  function words(s) {
    const lv = R.level(s), [head, why] = R.headParts(s), g = gaps(s);
    if (R.COVER[lv]) return { head, tone: tone(lv), why: [lv === R.NO_OVERFLOWS || lv === R.NO_RIVER ? R.OTHER_RISKS : '', g].filter(Boolean).join(' ') };
    const next = R.daily(s) ? R.weekNext(s) : '';   // left out where the headline already says it ("Low risk now · Moderate risk on Wednesday")
    const parts = [why && cap(why), next && !head.includes(next) ? next : ''].filter(Boolean);
    const x0 = (s.days || [])[0], total = (s.upstream_summary || {}).overflows || 0;
    if (!parts.length && x0 && !nil(x0.risk)) { const k = O.spilling(x0, total); if (k) parts.push(`${cap(k)} today`); }
    return { head, tone: tone(lv), why: [parts.length ? parts.join('. ') + '.' : '', g].filter(Boolean).join(' ') };
  }
  // One day's level, for a briefing (scripts/briefing.py adds the session's day to the link): the day named
  // by its date, never "today" or "tomorrow", since the printed copy is kept and read on later days. The
  // level and its cause are dayHeadline's, which the record and alerts.json use, then how many overflows are
  // expected to spill that day, as on the record.
  function dayWords(s, iso) {
    const lv = R.dayLevel(s, iso), g = gaps(s, true);
    if (lv === R.NO_FORECAST && R.daily(s)) return { head: `No forecast for ${dated(iso)}`, lv, tone: 'na', why: ['Treat it as unknown, never as low.', g].filter(Boolean).join(' ') };
    if (R.COVER[lv]) return { head: R.COVER[lv], lv, tone: tone(lv), why: [lv === R.NO_OVERFLOWS || lv === R.NO_RIVER ? R.OTHER_RISKS : '', g].filter(Boolean).join(' ') };
    const line = R.dayHeadline(s, iso), i = line.indexOf(': ');
    const x = (s.days || []).slice(0, 5).find(d => d.date === iso), total = (s.upstream_summary || {}).overflows || 0;
    const k = R.daily(s) && x && !nil(x.risk) ? O.spilling(x, total) : '';
    const parts = [i < 0 ? '' : cap(line.slice(i + 2)), cap(k)].filter(Boolean);
    return { head: `${i < 0 ? line : line.slice(0, i)} on ${dated(iso)}`, lv, tone: tone(lv), why: [parts.length ? parts.join('. ') + '.' : '', g].filter(Boolean).join(' ') };
  }
  function row(s) {
    const w = DAY ? dayWords(s, DAY) : words(s), loc = s.location || {};
    const meta = [cap(s.kind || 'river'), s.source === 'designated' || s.source === 'sepa' ? 'bathing water' : null, loc.watercourse || null].filter(Boolean).map(esc).join(' · ');
    const days = DAY ? [DAY] : (s.days || []).slice(0, 2).map(x => x.date), t = R.today();
    const rec = days.length ? days.map(iso => `<a href="${esc(recordHref(s.id, iso))}">${DAY ? dated(iso) : iso === t ? 'today' : 'tomorrow'}</a>`).join(' · ')
      : `<a href="${esc(recordHref(s.id, t))}">today</a>`;
    // With a day, the row says which spot, day and level it drew, for briefing.py to check against alerts.json.
    // The name is the row's h2, under the page's h1, so a screen reader can step from spot to spot; it looks as
    // it did (sites.html, .s-h).
    return `<li class="site"${DAY ? ` data-spot="${esc(s.id)}" data-day="${DAY}" data-level="${esc(w.lv)}"` : ''}><div class="s-place"><h2 class="s-h"><a class="s-name" href="${esc(spotHref(s.id))}">${esc(s.name)}</a></h2><span class="s-meta">${meta}</span></div>`
      + `<div class="s-say">${brief(s) ? `<p class="o-tag">${lead(s)}: ${esc(brief(s))}. ${first(s)}; the level is SwimSignal's sewage forecast only.</p>` : ''}<p class="s-head ${w.tone}">${esc(w.head)}</p>`
      + `${w.why ? `<p class="s-why">${esc(w.why)}</p>` : ''}`
      + `<p class="s-rec screen-only">Decision record: ${rec}</p></div>`
      + `<div class="s-week">${week(s)}</div></li>`;
  }


  // ------------------------------------------------------------------ the board
  // The venues side by side (docs/DESIGN.md, "The organiser board", 21 December 2026): a table with a row for each venue
  // and a column for each forecast day, so a programme of sessions across several venues can be read, compared and
  // filed in one look. Every cell is the venue's own level for that day, from levels.js (risk), in words and a mark,
  // so it cannot disagree with the venue's page. A venue with no pollution level (nothing monitored upstream, no daily
  // forecast) has one cell across the days in its own words, never a column of marks. A day with no forecast says
  // "No forecast" and counts as unknown, never as low. Official advice stays on the venue's row. The foot row is the
  // highest level at any venue that day, with how many venues have none to count. Only for two venues or more.
  // A day's level only where levels.js gives it one of the four; any other answer for a day (no forecast, a cover level) is none.
  const levelOn = (s, x) => { const lv = x ? R.risk(s, x).level : null; return lv && R.ORDER[lv] !== undefined ? lv : null; };
  const cellOf = (s, x) => { const lv = levelOn(s, x);
    return { lv, tone: lv ? tone(lv) : 'na', word: lv ? `${cap(lv)} risk` : 'No forecast', said: lv ? `${lv} risk` : 'no forecast' }; };
  // A venue is drawn day by day when it has a daily forecast and any of its days has a level. The headline (R.level) is the near
  // term's and can be "no forecast" while a later day has a level (no forecast for now, today and tomorrow, very high on day five),
  // so it never decides this alone: only a venue whose headline is a cover (nothing upstream) or with no level on any day is
  // one cell across (docs/DESIGN.md, "The organiser board", 21 Dec 2026 review).
  const leveled = s => R.daily(s) && (R.ORDER[R.level(s)] !== undefined || (s.days || []).slice(0, 5).some(x => levelOn(s, x) !== null));
  function boardDays(found) {
    const s = found.find(leveled) || found.find(x => (x.days || []).length);
    return s ? (s.days || []).slice(0, 5).map(x => x.date) : [];
  }
  function board(found, print = true) {
    if (found.length < 2) return '';
    const ds = boardDays(found); if (!ds.length) return '';
    const head = `<tr><th scope="col" class="bd-v">Venue</th>${ds.map(d => `<th scope="col" class="bd-d${DAY === d ? ' on' : ''}"><span>${esc(shortDay(d))}</span> ${new Date(d + 'T12:00:00').getDate()}</th>`).join('')}</tr>`;
    const body = found.map(s => {
      const o = brief(s), name = `<th scope="row" class="bd-v"><a href="${esc(spotHref(s.id))}">${esc(s.name)}</a>${o ? `<span class="o-tag">${lead(s)}: ${esc(o)}. ${esc(first(s))}.</span>` : ''}</th>`;
      if (!leveled(s)) { const w = words(s); return `<tr>${name}<td colspan="${ds.length}" class="bd-all ${w.tone}"><b>${esc(w.head)}</b> <span>Not a level for these days: see the venue's page.</span></td></tr>`; }
      const by = new Map((s.days || []).map(x => [x.date, x]));
      return `<tr>${name}${ds.map(d => { const c = cellOf(s, by.get(d));
        return `<td class="bd-c${DAY === d ? ' on' : ''}" data-lv="${esc(c.lv || '')}" aria-label="${esc(`${s.name}, ${dated(d)}: ${c.said}${o ? ', under an official notice: read it first' : ''}`)}"><i class="bd-m ${restricts(s) ? 'na' : c.tone}" aria-hidden="true"></i><span class="bd-w ${restricts(s) ? 'na' : c.tone}">${esc(c.word)}</span>${o ? '<small>Official notice: read it first</small>' : ''}</td>`; }).join('')}</tr>`; }).join('');
    // The last row is the highest level among the venues that have one that day. Where any venue has none (no forecast, no
    // pollution level, or an official notice that restricts swimming) the row says whose level it is: "2 of 3 venues
    // included", a neutral tone when low, never a green "Low risk" alone, and counts what is missing and what is held.
    const foot = ds.map(d => { const cs = found.filter(leveled).map(s => ({ s, c: cellOf(s, (s.days || []).find(x => x.date === d)) }));
      const ok = cs.filter(x => x.c.lv && R.ORDER[x.c.lv] !== undefined && !restricts(x.s)), top = ok.sort((a, b) => R.rank(b.c.lv) - R.rank(a.c.lv))[0];
      const dead = found.filter(s => !leveled(s) && R.daily(s) && R.level(s) === R.NO_FORECAST).length;   // a daily forecast with no level on any day: no forecast
      const none = cs.filter(x => !x.c.lv).length + dead, other = found.length - cs.length - dead;
      // A notice that restricts swimming is counted for every venue under one, whether or not it has a forecast that day; a
      // venue with both is in the missing count too, and the line says so.
      const held = found.filter(restricts).length, heldMissing = found.filter(s => restricts(s) && !cs.some(x => x.s === s && x.c.lv)).length;
      const miss = [none ? `${none} no forecast` : '', other ? `${other} without a level` : ''].filter(Boolean);
      const lv = top && top.c.lv, partial = miss.length > 0 || held > 0, tn = !lv ? 'na' : partial && R.rank(lv) < 1 ? 'na' : tone(lv);
      const word = !lv ? 'No forecast' : `${cap(lv)} risk`;
      const inc = `${ok.length} of ${found.length} venue${found.length === 1 ? '' : 's'} included`;
      return `<td class="bd-c"><i class="bd-m ${tn}" aria-hidden="true"></i><span class="bd-w ${tn}">${esc(word)}</span><small>${esc(inc)}</small>${miss.length ? `<small>${esc(`Missing: ${miss.join(', ')}`)}</small>` : ''}${held ? `<small class="bd-held">${esc(`${held} under an official notice: read it first${heldMissing ? ` (${heldMissing === held ? (held === 1 ? 'also' : 'all also') : `${heldMissing} also`} counted as missing)` : ''}`)}</small>` : ''}</td>`; }).join('');
    return `<section class="board" aria-labelledby="board-h"><h2 id="board-h" class="bd-h">The venues by day</h2>
      <p class="s-missing">Each cell is that venue's pollution level for that day, as its own page says it. "No forecast" is unknown, not "low risk". The last row is the highest forecast or pollution level that day among the venues that have one. It says how many venues it includes, how many are missing, and how many are under an official notice, which is never counted as a level.</p>
      <p class="bd-hint screen-only">Scroll the table sideways to see every day.</p>
      <div class="bd-scroll"><table class="bd"><thead>${head}</thead><tbody>${body}</tbody><tfoot><tr><th scope="row" class="bd-v">Highest forecast or pollution level</th>${foot}</tr></tfoot></table></div>
      ${print ? '<p class="actions screen-only"><button type="button" class="btn" id="board-csv">Download the board as CSV</button></p>' : ''}</section>`;
  }
  // The board as a CSV file, one row a venue and day, under comment lines that say what it is and carry the credits, as
  // organisers.js's overflows file does. level is the words ("low", "no forecast"); official_notice is the reviewed notice's
  // words or empty; a venue with no level for the days has one row, level "none for these days".
  function boardCsv(data, found, base = '') {
    const cr = data.credits || {}, lic = Object.entries(cr.licences || {}).map(([k, v]) => `${k} ${v}`).join('; '), id = P.issueId(data);
    const notes = [`SwimSignal: the venues by day, from the forecast issued ${data.generated_at} (issue id ${id}). ${base}`,
      'level is the sewage pollution risk forecast for that venue and day: low, moderate, high or very high. "no forecast" is unknown, never low.',
      'A forecast, not a water test: check the signs at the water. official_notice is the reviewed official advice, where there is one; read it first.',
      'Lines that start with # are notes: skip them when reading (pandas: comment=\'#\'; R: comment.char=\'#\').',
      ...(cr.attribution ? [`Credits: ${cr.attribution}`] : []), ...(cr.modified ? [cr.modified] : []),
      `${lic ? `Licences: ${lic}. ` : ''}Full credits: ${cr.full || base + 'terms.html#data'}`];
    const f = O.field, rows = [];
    for (const s of found) { const o = brief(s) || '';
      if (!leveled(s)) { rows.push([s.name, s.id, '', 'none for these days', o, data.generated_at, id]); continue; }
      for (const x of (s.days || []).slice(0, 5)) rows.push([s.name, s.id, x.date, cellOf(s, x).lv || 'no forecast', o, data.generated_at, id]); }
    return notes.map(n => `# ${n.replace(/[\r\n]+/g, ' ')}\n`).join('') + ['venue', 'spot_id', 'date', 'level', 'official_notice', 'forecast_issued_at', 'issue_id'].join(',') + '\n'
      + rows.map(r => r.map(f).join(',') + '\n').join('');
  }

  // ------------------------------------------------------------------ the page
  // The issue time and the issue id once, with the app's notice when the forecast is over 8 h old (index.html,
  // STALE_MIN), and where the latest is. Printed, this line stands in for a foot that would say the same, so
  // the room goes to the credits. How long ago is said on the screen only: a printed sheet is kept and read
  // later, when "(31 min ago)" no longer is, and nothing on it says when it was printed (the decision record
  // counts its ages from "when this page was opened").
  function issue(data, now, base = '') {
    const m = (now - Date.parse(data.generated_at)) / 60000;
    const at = new Date(data.generated_at).toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/London' });
    return (m > O.STALE_MIN ? `<p class="notice" role="alert"><b>Stale.</b> This forecast is ${ago(m)} old (issued ${esc(at)}). The automatic update has not run since; treat everything below as out of date.</p>` : '')
      + `<p class="s-issued">Forecast issued ${esc(at)}${m <= O.STALE_MIN ? `<span class="screen-only"> (${ago(m)} ago)</span>` : ''}, issue id <b>${esc(P.issueId(data))}</b>. It is updated several times a day${base ? ` at ${esc(base.replace(/^https?:\/\//, '').replace(/\/$/, ''))}` : ''}. A forecast, not a water test: check the signs at the water before you swim.</p>`;
  }
  // print: false leaves out the print button, where the rows sit inside another page (the organisers' demo, demo.js).
  function view(data, st, now = Date.now(), base = '', { print = true } = {}) {
    readerSet(data, now);
    DAY = st.day && (data.spots || []).some(s => (s.days || []).slice(0, 5).some(x => x.date === st.day)) ? st.day : null;
    if (!st.ids.length) return '<p>This link has no spots in it. Make one from a named list on the <a href="saved/">Saved page</a>, or pick several spots on the <a href="organisers.html#sites-maker">organisers\' page</a>.</p>';
    const { found, missing } = pick(data, st.ids);
    let h = issue(data, now, base);
    if (found.length) h += board(found, print) + `<ol class="sites">${found.map(row).join('')}</ol>`;
    if (st.day && !DAY && found.length) h += `<p class="s-missing">${esc(dated(st.day))} is not in this forecast's five days, so the levels above are the usual ones, from today.</p>`;
    if (missing.length) h += `<p class="s-missing">Not found in this forecast: ${missing.map(id => `<b>${esc(id)}</b>`).join(', ')}. ${missing.length === 1 ? 'The spot may have been renamed or removed' : 'They may have been renamed or removed'}; the link still works for the rest.</p>`;
    if (!found.length) return h;
    return h + P.credits(data, found, base, [], 2)   // an h2, as the spots' names are
      + (print ? '<p class="actions screen-only"><button type="button" class="btn" id="print">Print this page</button></p>' : '');
  }

  async function start() {
    const out = document.getElementById('sites'), h1 = document.getElementById('sites-h'), base = new URL('./', location.href).href;
    let data;
    try {
      const res = await fetch('data/spots-lite.json', { cache: 'no-cache' });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      data = await res.json();
    } catch (e) { out.innerHTML = '<p class="notice">The forecasts could not be loaded. Try again later.</p>'; return; }
    const draw = () => {
      const st = fromHash(location.hash), name = st.name || DEFAULT_NAME;
      h1.textContent = name; document.title = `${name} · SwimSignal`;
      out.innerHTML = view(data, st, Date.now(), base);
      const pr = document.getElementById('print'); if (pr) pr.addEventListener('click', () => window.print());
      const bc = document.getElementById('board-csv');
      if (bc) bc.addEventListener('click', () => { const a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([boardCsv(data, pick(data, st.ids).found, base)], { type: 'text/csv;charset=utf-8' }));
        a.download = `swimsignal-board-${P.issueId(data)}.csv`; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); });
    };
    window.addEventListener('hashchange', draw);
    draw();
  }

  // ------------------------------------------------------------------ "Put several spots on one page", on the organisers' page
  // The spots come from the page's own spot list (#spot), once organisers.js has filled it. Picked spots
  // keep the order they were picked in, which is the order of the rows.
  function maker() {
    const box = document.getElementById('sites-maker'), list = document.getElementById('sm-list'), find = document.getElementById('sm-find');
    const nameIn = document.getElementById('sm-name'), count = document.getElementById('sm-count'), out = document.getElementById('sm-out');
    const sel = document.getElementById('spot');
    if (!box || !list || !sel) return;
    // A link that names the fold opens it (For organisations' "Compare your venues", 17 Nov 2026). This runs before
    // organisers.js rewrites the address with the spot and the day.
    if (location.hash === '#sites-maker') box.open = true;
    const picked = [];
    let spots = [];
    const norm = t => t.normalize('NFD').replace(/[̀-ͯ']/g, '').toLowerCase();
    const say = () => { count.textContent = picked.length ? `${picked.length} spot${picked.length === 1 ? '' : 's'} picked.` : 'No spots picked.'; };
    const draw = () => {
      const q = norm(find.value.trim());
      const shown = spots.filter(s => !q || norm(s.name).includes(q));
      list.innerHTML = shown.length ? shown.map(s => `<label><input type="checkbox" value="${esc(s.id)}"${picked.includes(s.id) ? ' checked' : ''}> ${esc(s.name)}</label>`).join('')
        : '<p class="hint">No spot matches.</p>';
    };
    const load = () => {
      spots = [...sel.options].filter(o => o.value).map(o => ({ id: o.value, name: o.textContent }));
      if (!spots.length) return false;
      if (sel.value && !picked.length) picked.push(sel.value);   // the spot already chosen above
      draw(); say(); return true;
    };
    if (!load()) new MutationObserver((_, ob) => { if (load()) ob.disconnect(); }).observe(sel, { childList: true });
    box.addEventListener('toggle', () => { if (box.open && !picked.length && sel.value) { picked.push(sel.value); draw(); say(); } });
    find.addEventListener('input', draw);
    list.addEventListener('change', e => {
      const id = e.target.value; if (!id) return;
      const i = picked.indexOf(id);
      if (e.target.checked && i < 0) picked.push(id); else if (!e.target.checked && i >= 0) picked.splice(i, 1);
      say(); out.textContent = '';
    });
    document.getElementById('sm-make').addEventListener('click', async () => {
      if (!picked.length) { out.textContent = 'Pick at least one spot first.'; return; }
      const url = new URL('sites.html', location.href).href + Li.sitesHash(nameIn.value, picked);
      let copied = false;
      try { await navigator.clipboard.writeText(url); copied = true; } catch (e) { copied = false; }
      out.innerHTML = `${copied ? 'Link copied' : 'Copy this link'}: <a href="${esc(url)}">${esc(url)}</a>`;
    });
  }

  return { fromHash, pick, week, words, dayWords, row, issue, view, start, maker, board, boardCsv, DEFAULT_NAME };
})();

if (typeof module === 'object' && module.exports) module.exports = Sites;
else {
  if (document.getElementById('sites')) Sites.start();
  if (document.getElementById('sites-maker')) Sites.maker();
}
