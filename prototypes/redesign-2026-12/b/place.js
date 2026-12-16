/* Prototype B: a place, and its five days in depth. */
(function () {
  const SS = window.SS, D = SS.D;
  const { esc, $, $$, lv, mark, kind, thumb, card, issuedHTML, placeMeta, href, dlong, dshort, fmtStamp, mapStyle, key, raised } = window.B;
  const LVAR = { low: '--low', moderate: '--mod', high: '--high', 'very high': '--vhigh' };
  const Q = { low: 1, moderate: 2, high: 3, 'very high': 4 };
  const BANDS = [['low', 0, 15, 'Low, under 15'], ['moderate', 15, 40, 'Moderate, 15 to 39'], ['high', 40, 70, 'High, 40 to 69'], ['very high', 70, 100, 'Very high, 70 and over']];
  const levelOfScore = s => s >= 70 ? 'very high' : s >= 40 ? 'high' : s >= 15 ? 'moderate' : 'low';
  const lc = l => SS.levelWord(l).toLowerCase();
  // chart widths in CSS pixels, so a chart's text stays at its set size: the frame, less its padding and the panel's
  function widths() {
    const vw = document.documentElement.clientWidth, phone = vw <= 760, mid = vw <= 1080;
    const frame = Math.min(vw, 1240) - (phone ? 36 : 56);
    const wide = frame - (phone ? 34 : 42);
    const half = phone ? wide : mid ? wide : Math.round((frame - 28) / 2 - 42);
    return { wide: Math.max(240, wide), half: Math.max(240, half), frame };
  }
  const pct = w => w < 0.005 ? 'under 1%' : `${Math.round(w * 100)}%`;
  const POLL = new Date(D.overflows_at.replace(' ', 'T'));
  const pollWord = () => (SS.isStale() ? SS.F.wds.format(POLL) + ' ' : '') + SS.clock(POLL);

  // the three rain runs, as a range of the exposure index, for days 1 to 4 (members are 0..1)
  function range(p, i) {
    if (i < 1 || i > 4) return null;
    const pt = (p.points || []).find(x => x.lead === i);
    if (!pt || !pt.members || pt.members.length < 2) return null;
    const ms = pt.members.map(m => Math.round(m * 100));
    return { ms, lo: Math.min(...ms), hi: Math.max(...ms) };
  }
  function spillsSet(p, i) { const d = (p.days || [])[i]; return d && /sewage spills/.test(d.by || ''); }
  // in words: "high to very high" across the issued level and the three runs
  function rangeWords(p, i) {
    const r = range(p, i), d = (p.days || [])[i];
    if (!r || !d || !spillsSet(p, i)) return null;
    const ls = [...r.ms, d.score].map(levelOfScore);
    const lo = ls.reduce((a, b) => Q[b] < Q[a] ? b : a), hi = ls.reduce((a, b) => Q[b] > Q[a] ? b : a);
    return lo === hi ? null : `${SS.levelShort(lo).toLowerCase()} to ${SS.levelShort(hi).toLowerCase()}`;
  }

  function status(o) {
    const s = fmtStamp(o.ls), e = fmtStamp(o.le);
    if (o.live === false) return { c: 's3', t: '<b>No live monitor</b>' };
    if (o.st === 1) return { c: 's1', t: `<b>Discharging now</b>${s ? `, since ${esc(s.text)}` : ''}` };
    if (o.st === -1 || o.down) return { c: 's3', t: `<b>No current reading</b>${e ? `. Last spill ended ${esc(e.text)}` : ''}` };
    const recent = e && (POLL - e.d) < 48 * 3600e3;
    return { c: recent ? 's2' : 's0', t: recent ? `<b>Stopped ${esc(e.text)}</b>` : `Not discharging${e ? `. Last spill ended ${esc(e.text)}` : ''}` };
  }

  // ---------- charts (hand-drawn SVG, readable without colour) ----------
  function historyChart(p, W) {
    const h = D.history[p.id] || [];
    if (!h.length) return '';
    const H = 180, top = 14, base = 112, n = h.length, gap = W / n, bw = Math.max(3, gap - 2.2);
    const maxR = Math.max(10, ...h.map(r => r[3] || 0));
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Level each day from ${dlong(h[0][0])} to today, with the rain each day under it.">`;
    for (let q = 1; q <= 4; q++) { const y = base - q * 23; s += `<line class="tick" x1="0" x2="${W}" y1="${y}" y2="${y}"/>`; }
    s += `<text x="${W}" y="${base - 4 * 23 - 5}" text-anchor="end">Very high</text><text x="${W}" y="${base - 23 - 5}" text-anchor="end">Low</text>`;
    h.forEach((r, i) => {
      const x = i * gap + (gap - bw) / 2, l = r[1];
      if (Q[l]) s += `<rect x="${x.toFixed(1)}" y="${base - Q[l] * 23}" width="${bw.toFixed(1)}" height="${Q[l] * 23}" fill="var(${LVAR[l]})"/>`;
      else s += `<rect x="${x.toFixed(1)}" y="${base - 8}" width="${bw.toFixed(1)}" height="8" fill="none" stroke="var(--unk)" stroke-dasharray="2 2"/>`;
      const rh = (r[3] || 0) / maxR * 46;
      if (rh > 0.3) s += `<rect x="${x.toFixed(1)}" y="${base + 8}" width="${bw.toFixed(1)}" height="${rh.toFixed(1)}" fill="var(--fresh)" opacity=".7"/>`;
      if (r[0].endsWith('-01') || i === n - 1) s += `<text x="${i === n - 1 ? x + bw : x}" y="${H - 4}" text-anchor="${i === n - 1 ? 'end' : 'start'}"${i === n - 1 ? ' class="lab-strong"' : ''}>${i === n - 1 ? 'Today' : dshort(r[0])}</text>`;
    });
    s += `<line class="base" x1="0" x2="${W}" y1="${base + 4}" y2="${base + 4}"/><text x="2" y="${base + 22}">Rain, up to ${Math.round(maxR)} mm a day</text></svg>`;
    return s;
  }
  function riverChart(L, W) {
    const rs = L.readings; const H = 180, top = 12, bot = 150, left = 0, right = W - 52;
    const vals = rs.map(r => r[1]);
    const y0 = 0, y1 = Math.max(L.high * 1.05, ...vals);
    const X = i => left + i / (rs.length - 1) * (right - left), Y = v => bot - (v - y0) / (y1 - y0) * (bot - top);
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="River level at ${esc(L.station)} over the last week, against its typical range of ${L.low} to ${L.high} metres.">`;
    s += `<rect x="${left}" y="${Y(L.high)}" width="${right - left}" height="${Y(L.low) - Y(L.high)}" fill="var(--fresh)" opacity=".1"/>`;
    s += `<line class="tick" x1="${left}" x2="${right}" y1="${Y(L.high)}" y2="${Y(L.high)}" stroke-dasharray="3 3"/><line class="tick" x1="${left}" x2="${right}" y1="${Y(L.low)}" y2="${Y(L.low)}" stroke-dasharray="3 3"/>`;
    s += `<text x="${right + 6}" y="${Y(L.high) + 4}">${L.high} m</text><text x="${right + 6}" y="${Y(L.low) + 4}">${L.low} m</text><text x="${left + 6}" y="${Y(L.high) + 15}">Typical range</text>`;
    s += `<path d="${rs.map((r, i) => (i ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(r[1]).toFixed(1)).join('')}" fill="none" stroke="var(--ink)" stroke-width="2"/>`;
    const last = rs[rs.length - 1];
    s += `<circle cx="${X(rs.length - 1)}" cy="${Y(last[1])}" r="4" fill="var(--ink)"/><text x="${X(rs.length - 1) - 6}" y="${Y(last[1]) - 9}" text-anchor="end" class="lab-strong">${last[1].toFixed(2)} m</text>`;
    rs.forEach((r, i) => { if (r[0].endsWith('T00:00') && i > 0) { s += `<line class="tick" x1="${X(i)}" x2="${X(i)}" y1="${bot}" y2="${bot + 5}"/><text x="${X(i) + 3}" y="${H - 8}">${SS.F.wds.format(new Date(r[0] + 'Z'))}</text>`; } });
    s += `<line class="base" x1="${left}" x2="${right}" y1="${bot}" y2="${bot}"/></svg>`;
    return s;
  }
  function samplesChart(ss, W) {
    const H = 190, top = 10, bot = 160, left = 44, right = W - 8;
    const lg = v => Math.log10(Math.max(10, v));
    const ymin = 1, ymax = 4.3;
    const Y = v => bot - (lg(v) - ymin) / (ymax - ymin) * (bot - top);
    const t0 = SS.dateOf('2026-05-01').getTime(), t1 = SS.dateOf('2026-10-01').getTime();
    const X = d => left + (SS.dateOf(d).getTime() - t0) / (t1 - t0) * (right - left);
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${ss.length} lab samples, May to September 2026, E. coli per 100 ml on a log scale, with the 900 line.">`;
    for (const v of [10, 100, 1000, 10000]) s += `<line class="tick" x1="${left}" x2="${right}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${left - 6}" y="${Y(v) + 4}" text-anchor="end">${v.toLocaleString('en-GB')}</text>`;
    s += `<line x1="${left}" x2="${right}" y1="${Y(900)}" y2="${Y(900)}" stroke="var(--high)" stroke-width="1.5" stroke-dasharray="5 3"/><text x="${right}" y="${Y(900) - 5}" text-anchor="end" class="lab-strong">900 per 100 ml</text>`;
    for (const [d, v, q] of ss) {
      const over = v >= 900;
      s += over ? `<rect x="${X(d) - 4.5}" y="${Y(v) - 4.5}" width="9" height="9" fill="var(--high)" transform="rotate(45 ${X(d)} ${Y(v)})"/>` : `<circle cx="${X(d)}" cy="${Y(v)}" r="4.2" fill="var(--ink)"/>`;
      if (q && q !== '=') s += `<text x="${X(d)}" y="${Y(v) + 15}" text-anchor="middle">${esc(q)}</text>`;
    }
    ['2026-05-01', '2026-06-01', '2026-07-01', '2026-08-01', '2026-09-01'].forEach(d => { s += `<text x="${X(d) + 2}" y="${H - 8}">${SS.F.dms.format(SS.dateOf(d)).replace(/^1 /, '')}</text>`; });
    s += `<line class="base" x1="${left}" x2="${right}" y1="${bot}" y2="${bot}"/></svg>`;
    return s;
  }
  // The five days: the issued exposure index per day, the three rain runs as a range (days 1 to 4), the level bands,
  // and the rain under it.
  function daysChart(p, W) {
    const phone = W < 520;
    const H = 330, top = 12, bot = 210, left = phone ? 6 : 10, right = W - (phone ? 70 : 132);
    const n = 5, col = (right - left) / n, X = i => left + col * (i + 0.5), Y = v => bot - v / 100 * (bot - top);
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Exposure index each day with the range of the three rain forecasts, against the level bands, and the rain each day.">`;
    BANDS.forEach(([l, a, b, w], k) => {
      s += `<rect x="${left}" y="${Y(b)}" width="${right - left}" height="${Y(a) - Y(b)}" fill="var(${LVAR[l]})" opacity="${0.07 + k * 0.025}"/>`;
      s += `<line class="tick" x1="${left}" x2="${right}" y1="${Y(a)}" y2="${Y(a)}"/>`;
      s += `<text x="${right + 8}" y="${(Y(a) + Y(b)) / 2 + 4}"${k ? '' : ''}>${phone ? SS.levelShort(l) : w}</text>`;
    });
    const pts = [];
    p.days.forEach((d, i) => {
      const r = range(p, i);
      if (r) {
        s += `<rect x="${X(i) - 9}" y="${Y(r.hi)}" width="18" height="${Math.max(3, Y(r.lo) - Y(r.hi))}" rx="3" fill="var(--ink)" opacity=".16"/>`;
        r.ms.forEach(m => { s += `<line x1="${X(i) - 9}" x2="${X(i) + 9}" y1="${Y(m)}" y2="${Y(m)}" stroke="var(--ink-2)" stroke-width="1.4"/>`; });
      }
      pts.push([X(i), Y(d.score)]);
    });
    s += `<path d="${pts.map((q, i) => (i ? 'L' : 'M') + q[0].toFixed(1) + ' ' + q[1].toFixed(1)).join('')}" fill="none" stroke="var(--ink)" stroke-width="1.6" stroke-dasharray="4 3"/>`;
    p.days.forEach((d, i) => {
      s += `<circle cx="${X(i)}" cy="${Y(d.score)}" r="6" fill="var(--raise)" stroke="var(--ink)" stroke-width="2.4"/>`;
      s += `<text x="${X(i) + 11}" y="${Y(d.score) + 4}" class="lab-strong">${d.score}</text>`;
    });
    // rain
    const maxR = Math.max(10, ...p.days.map(d => d.rain || 0)), rb = 300, rt = 236;
    s += `<text x="${left}" y="${rt - 8}">Rain in the 48 h to midday, mm</text>`;
    p.days.forEach((d, i) => {
      const hh = (d.rain || 0) / maxR * (rb - rt - 14);
      s += `<rect x="${X(i) - 14}" y="${rb - hh}" width="28" height="${hh}" fill="var(--fresh)" opacity=".75"/>`;
      s += `<text x="${X(i)}" y="${rb - hh - 4}" text-anchor="middle" class="lab-strong">${(d.rain || 0).toFixed(1)}</text>`;
      s += `<text x="${X(i)}" y="${H - 8}" text-anchor="middle"${i === 0 ? ' class="lab-strong"' : ''}>${esc(SS.dayShort(d.date))}</text>`;
    });
    s += `<line class="base" x1="${left}" x2="${right}" y1="${rb}" y2="${rb}"/></svg>`;
    return s;
  }

  // ---------- the place ----------
  function nearby(p, n = 4) {
    return SS.places.filter(q => q.id !== p.id).map(q => ({ q, km: SS.distanceKm(p, q) })).sort((a, b) => a.km - b.km).slice(0, n);
  }
  function placeHead(p, opt = {}) {
    const saved = SS.saved().includes(p.id);
    const sub = p.kind === 'lake' ? `A lake in ${p.area}` : `On the ${p.river || 'river'}, ${p.area}`;
    return `<nav class="crumbs" aria-label="Breadcrumb"><a href="#/">Today</a><span class="sep">›</span><a href="#/map?area=${encodeURIComponent(p.area)}">${esc(p.area)}</a>${opt.days ? `<span class="sep">›</span><a href="${href(p)}">${esc(p.name)}</a>` : ''}</nav>
      <div class="p-title"><div><h1>${opt.days ? `Five days at ${esc(p.name)}` : esc(p.name)}</h1><p class="sub">${esc(sub)} · ${esc(SS.sourceWord(p))}</p></div>
      <div class="p-actions">${opt.days ? `<a class="btn" href="${href(p)}">Back to the place</a>` : `<button type="button" class="btn save-btn" aria-pressed="${saved}" data-save="${p.id}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3.5h12v17l-6-4.2-6 4.2z"/></svg><span>${saved ? 'Saved' : 'Save'}</span></button><a class="btn" href="#/map?lat=${p.lat}&lon=${p.lon}&near=${encodeURIComponent(p.name)}">On the map</a>`}</div></div>`;
  }

  function answer(p) {
    const l = SS.level(p, 0), k = key(l);
    const isRaised = l === 'high' || l === 'very high';
    const live = SS.liveLine(p), clears = SS.clearsLine(p);
    const kindOfLevel = SS.isForecast(l) ? kind('modelled', `from rain, spill records${p.now && p.now.reporting ? ' and live status' : ''}`) : '';
    const none = l === SS.NO_OVERFLOWS;
    const rain0 = p.days && p.days[0] && p.days[0].rain;
    let official = '';
    if (p.official && p.official.restricts) {
      const what = (p.official.key || '').split('|')[1] || 'Environment Agency: advice against bathing';
      official = `<section class="official" aria-label="Official advice">
        <h2><svg viewBox="0 0 11 11" aria-hidden="true"><path d="M5.5 1 9.5 2.6v3c0 2.4-1.8 4-4 4.6-2.2-.6-4-2.2-4-4.6v-3z" fill="currentColor"/></svg>${esc(what.replace(/ since .*/, ''))}</h2>
        <p><b>${esc(SS.action(p, 0))}</b></p>
        <p>${esc(p.official.brief)}.</p>
        ${kind('official', p.official.publisher)}</section>`;
    }
    return `${official}<section class="answer l-${k}${isRaised ? ' raised' : ''}${official ? ' under-official' : ''}" aria-label="Today's level">
      <div class="answer-in">
        ${SS.isStale() ? issuedHTML() : ''}
        <p class="when"><span><b>${SS.isStale() ? SS.F.wd.format(SS.dateOf(SS.TODAY)) : 'Today'}</b>, ${esc(SS.isStale() ? SS.F.dm.format(SS.dateOf(SS.TODAY)) : dlong(SS.TODAY))}</span>${kindOfLevel}</p>
        <div class="headline">${mark(l, 44)}<h2 class="lv-${k}">${esc(SS.headline(p, 0))}</h2></div>
        ${official ? `<p class="muted">The sewage forecast. It does not lift the official advice above.</p>` : `<p class="action">${esc(SS.action(p, 0))}</p>`}
        ${none ? `<p>${esc(SS.OTHER_RISKS)}</p>${rain0 != null ? `<p class="muted">${rain0.toFixed(1)} mm of rain in the two days to midday today.</p>` : ''}` : ''}
        ${l === null ? `<p class="muted">This is not a low level. Look again after the next issue, and check the signs at the water.</p>` : ''}
        ${live ? `<div class="live">${kind('live', pollWord())}<span>${esc(live)}</span>${clears ? `<span>${esc(clears)}.</span>` : ''}</div>` : ''}
        ${none ? '' : `<p class="caveat">${esc(SS.CAVEAT)}</p>`}
      </div>
      <div class="answer-foot">${issuedHTML()}${p.days && p.days.length ? `<a href="${href(p)}/days">Five days in depth</a>` : ''}</div>
    </section>`;
  }

  function plate(p) {
    const l = SS.level(p, 0);
    if (p.photo) {
      const ph = p.photo;
      return `<figure class="plate">${thumb(p)}<figcaption><span class="serif">${esc(ph.caption || ph.title)}</span><span>Photo <a href="${esc(ph.source)}" rel="noopener">${esc(ph.credit)}</a>, <a href="${esc(ph.licence)}" rel="license noopener">${esc(ph.licence_name)}</a></span></figcaption>
        ${raised(p) ? `<p class="muted-note">Shown without colour while the risk here is ${esc(SS.levelShort(l).toLowerCase())}.</p>` : ''}</figure>`;
    }
    return `<figure class="plate"><div class="th nophoto">${window.B.sketch(p, 0.75)}</div><figcaption><span class="serif">${esc(p.kind === 'lake' ? 'The lake and the water around it' : `The ${p.river || 'river'} around the place`)}, drawn from OS Open Rivers${D.paths[p.id] ? ', with the river traced upstream in teal' : ''}.</span><span>No photo yet</span></figcaption></figure>`;
  }

  function changes(p) {
    const l = SS.level(p, 0);
    const out = [];
    const ch = SS.changeSince(p.id);
    if (ch) {
      let t = ch.text.replace('since on ', 'since ');
      if (ch.now !== l) t = `Sewage spills right now: ${t[0].toLowerCase()}${t.slice(1)}`;
      out.push([kind('history', null, 'Since yesterday'), t, '']);
    }
    if (p.days && p.days.length && SS.isForecast(l)) {
      const i = p.days.findIndex((d, j) => j > 0 && d.level !== l);
      if (i < 0) out.push([kind('forecast', null, 'Next five days'), `${SS.levelWord(l)} all five days`, SS.clearsLine(p) ? SS.clearsLine(p) + '.' : '']);
      else {
        const nl = p.days[i].level, up = Q[nl] > Q[l];
        out.push([kind('forecast', null, 'Next five days'), `${up ? 'Rises' : 'Falls'} to ${lc(nl)} ${SS.dayWord(p.days[i].date)}`, best(p) ? `Lowest this week: ${best(p)}.` : '']);
      }
    } else if (l === SS.NO_OVERFLOWS) out.push([kind('modelled', null, 'Next five days'), SS.FOUND_NONE, 'Nothing for the model to forecast here. The rain still matters: ' + SS.PLAIN_ACTION.toLowerCase()]);
    const c = D.contributors[p.id] || [];
    const dis = c.filter(o => o.st === 1).sort((a, b) => b.w - a.w)[0];
    if (dis) { const s = fmtStamp(dis.ls); out.push([kind('live', null, 'Upstream now'), `${window.B.ovName(dis.name)} discharging`, `${s ? 'Since ' + s.text + '. ' : ''}${dis.km ? dis.km.toFixed(1) + ' km upstream, ' : ''}${pct(dis.w)} weight.`]); }
    // how sure
    const sure = [];
    if (p.now && p.now.upstream) {
      if (p.now.discharging == null) sure.push('No live status from upstream: the level is modelled from rain and past spills');
      else sure.push(p.now.reporting === p.now.upstream ? `Live status from all ${p.now.upstream} overflows upstream` : `${p.now.upstream - p.now.reporting} of ${p.now.upstream} overflows upstream do not report live`);
    }
    const rw = rangeWords(p, 1);
    if (p.days && p.days[1] && spillsSet(p, 1)) sure.push(rw ? `The three rain forecasts put tomorrow at ${rw}` : `The three rain forecasts agree on ${lc(p.days[1].level)} tomorrow`);
    if (SS.isStale()) sure.unshift(`This forecast is ${Math.round(SS.staleHours())} hours old`);
    if (sure.length) out.push([kind('modelled', null, 'How sure'), sure[0], sure.slice(1).join('. ') + (sure.length > 1 ? '.' : '')]);
    return `<div class="changes">${out.map(([k, t, d]) => `<div class="change">${k}<span class="t">${esc(t)}</span>${d ? `<span class="d">${esc(d)}</span>` : ''}</div>`).join('')}</div>`;
  }
  function best(p) {
    if (!p.days || !p.days.length) return null;
    let bi = 0; p.days.forEach((d, i) => { if (SS.rankOf(p, i) < SS.rankOf(p, bi)) bi = i; });
    const same = p.days.filter((d, i) => SS.rankOf(p, i) === SS.rankOf(p, bi)).length;
    if (same === 5) return null;
    return `${SS.dayWord(p.days[bi].date).replace(/^on /, '')}, ${lc(p.days[bi].level)}`;
  }

  function conds(p) {
    const cs = [];
    const wt = SS.waterTemp(p, 0);
    cs.push(wt != null ? ['Water temperature', `${wt}<small> °C</small>`, 'Give or take 3 °C', kind('modelled', null, 'Estimate')]
      : ['Water temperature', null, 'No estimate for this place in this update', kind('modelled', null, 'Estimate')]);
    if (p.days && p.days[1]) cs.push(['Rain tomorrow', `${p.days[1].rain.toFixed(1)}<small> mm</small>`, 'In the 48 hours to midday', kind('forecast')]);
    if (p.now && p.now.upstream) {
      const n = p.now;
      if (n.discharging == null) cs.push(['Overflows upstream', null, `${SS.LIVE_NONE} from ${n.upstream} overflows`, kind('live')]);
      else cs.push(['Overflows upstream', `${n.discharging}<small> of ${n.upstream}</small>`, `discharging at the last poll, ${SS.clock(POLL)}`, kind('live')]);
    } else if (p.level === SS.NO_OVERFLOWS) cs.push(['Overflows upstream', `<span class="lv-none-upstream">None found</span>`, 'within 60 km upstream', kind('modelled', null, 'River trace')]);
    if (p.rating) cs.push(['Bathing water rating', esc(SS.ratingWord(p).replace(/ \(2026 rating\)/, '')), `2026, ${p.source === 'sepa' ? 'SEPA' : 'Environment Agency'}${p.rating.startsWith('poor') ? '. This sets the level' : ''}`, kind('official')]);
    else if (window.SS_LEVELS && SS_LEVELS[p.id]) { const L = SS_LEVELS[p.id], last = L.readings[L.readings.length - 1]; cs.push(['River level', `${last[1].toFixed(2)}<small> m</small>`, `${L.station}, ${L.km} km away. Typical ${L.low} to ${L.high} m`, kind('measured', null, 'Gauge')]); }
    else cs.push(['E. coli estimate', null, 'Out of season, not given from October to April', kind('research', null, 'Experimental')]);
    return `<div class="conds">${cs.slice(0, 4).map(([lab, fig, ln, k]) => `<div class="cond"><span class="lab">${esc(lab)}</span>${fig != null ? `<span class="fig">${fig}</span>` : `<span class="fig na">Not available</span>`}<span class="ln">${esc(ln)}</span>${k}</div>`).join('')}</div>`;
  }

  function fiveDays(p) {
    if (!p.days || !p.days.length) return `<section class="p-sec"><h2>Next five days</h2><p class="lede">${esc(SS.NO_FORECAST)}. ${esc(SS.PLAIN_ACTION)}</p></section>`;
    const maxR = Math.max(10, ...p.days.map(d => d.rain || 0));
    return `<section class="p-sec" aria-labelledby="h-five"><div class="p-sec-head"><h2 id="h-five">Next five days</h2><a href="${href(p)}/days">Compare the days in depth</a></div>
      <p class="lede">Pollution risk each day, and the rain in the 48 hours to its midday. Tomorrow is the surest; later days rest on rain forecasts further ahead and are less certain.</p>
      <div class="five">${p.days.map((d, i) => { const l = SS.level(p, i), rw = rangeWords(p, i); return `<a class="d${i === 0 ? ' today' : ''}" href="${href(p)}/days#d${i}">
        <span class="dn"><span class="dn-l">${esc(i === 0 ? 'Today' : SS.F.wd.format(SS.dateOf(d.date)))}</span><span class="dn-s" aria-hidden="true">${esc(SS.dayShort(d.date))}</span><small>${esc(dshort(d.date))}</small></span>
        <span class="lvw">${lv(l, { short: true, size: 18 })}</span>
        ${rw ? `<span class="rng">Could be ${esc(rw)}</span>` : `<span class="rng">${i === 0 ? 'Now' : i === 1 ? 'Surest forecast' : 'Less certain'}</span>`}
        <span class="rain"><i style="width:${Math.max(2, (d.rain || 0) / maxR * 100)}%"></i><span>${(d.rain || 0).toFixed(1)} mm<span class="rain-w"> rain</span></span></span></a>`; }).join('')}</div></section>`;
  }

  function overflowsPanel(p) {
    const c = D.contributors[p.id] || [];
    const lake = p.kind === 'lake';
    if (p.level === SS.NO_OVERFLOWS) {
      return `<div class="panel"><h3>Overflows upstream ${kind('modelled', null, 'River trace')}</h3>
        <p class="plain"><b class="lv-none-upstream">${esc(SS.FOUND_NONE)}.</b> The trace followed the water up${lake ? ' the streams that feed the lake' : 'stream'} and found no overflow that a water company monitors. That does not make the water clean: ${esc(SS.OTHER_RISKS.replace(/^Other risks apply: /, 'algae, wildlife, runoff and bathers still apply. ').replace(/ Check the signs at the water\.$/, ''))}</p>
        <p class="plain">${esc(SS.PLAIN_ACTION)}</p></div>`;
    }
    if (!c.length) return `<div class="panel"><h3>Overflows upstream</h3><p class="plain">No overflow list in this update.</p></div>`;
    const n = p.now || {};
    const item = o => { const s = status(o); return `<li><span class="dot ${s.c}" aria-hidden="true"></span><span><span class="nm">${esc(window.B.ovName(o.name))}</span><br><span class="co">${esc(o.co || '')}${o.rw ? ' · on ' + esc(o.rw) : ''}</span></span><span class="wt">${pct(o.w)} weight<small>${o.km ? o.km.toFixed(1) + ' km · ' : ''}${Math.round(o.h)} h</small></span><span class="st ${s.c}">${s.t}</span></li>`; };
    const head = c.slice(0, 5), rest = c.slice(5);
    return `<div class="panel"><h3>${lake ? 'Overflows on the streams feeding the lake' : 'Overflows upstream'} ${kind('live', pollWord())}</h3>
      <p class="plain">${n.upstream ? `${n.upstream} monitored overflow${n.upstream === 1 ? '' : 's'} upstream, ${n.discharging == null ? 'with live status unavailable' : `${n.discharging} discharging at the last poll`}${n.recent ? ` and ${n.recent} stopped within 48 hours` : ''}.` : ''} Listed by weight: how much a spill there counts here.${c.length < (n.upstream || 0) ? ` The ${c.length} that count most are shown.` : ''}</p>
      <ul class="ovl">${head.map(item).join('')}</ul>
      ${rest.length ? `<details class="tech"><summary>${rest.length} more overflow${rest.length === 1 ? '' : 's'}</summary><ul class="ovl">${rest.map(item).join('')}</ul></details>` : ''}
      <details class="tech"><summary>What the weight means</summary><p class="plain">${esc(SS.WEIGHT_SAID)} The hours are how long its water takes to arrive.</p></details></div>`;
  }

  function mapPanel(p) {
    const hasPath = !!D.paths[p.id];
    return `<div class="panel"><h3>${hasPath ? (p.kind === 'lake' ? 'The water that reaches the lake' : 'The river traced upstream') : 'Around the place'}</h3>
      <div class="mapbox" id="pmap"></div>
      <div class="mapkey"><span><i style="background:var(--vhigh)"></i>Discharging now</span><span><i style="background:var(--mod)"></i>Stopped within 48 h</span><span><i style="background:var(--unk)"></i>No current reading</span>${hasPath ? '<span><i style="background:var(--teal);border-radius:1px;height:4px;width:16px"></i>Traced path</span>' : ''}</div>
      ${hasPath ? '' : `<p class="plain small muted">The traced river path is not in this prototype's data for this place: the map shows every monitored overflow nearby.</p>`}</div>`;
  }

  function historyPanel(p, W) {
    const h = D.history[p.id] || [];
    if (!h.length) return '';
    const raisedDays = h.filter(r => r[1] === 'high' || r[1] === 'very high').length;
    const lowDays = h.filter(r => r[1] === 'low').length;
    const isNone = p.level === SS.NO_OVERFLOWS;
    const text = isNone ? `Nothing monitored upstream, so there is no past level to show. The rain each day is below.`
      : `High or very high on ${raisedDays} of the last ${h.length} days, low on ${lowDays}. The raised days follow heavy rain.`;
    return `<div class="panel wide"><h3>Past levels since November ${kind('history', null, 'Past levels')}</h3><p class="plain">${esc(text)}</p>
      ${isNone ? '' : historyChart(p, W)}
      <details class="tech"><summary>How to read this</summary><p class="plain">Each bar is the level at the evening issue that day: the taller, the higher the risk (one step for low, four for very high). The blue bars under the line are that day's rain in the 48 hours to midday. A dashed box means no level that day.</p></details></div>`;
  }

  function evidence(p) {
    const { wide: W, half } = widths();
    const L = window.SS_LEVELS && SS_LEVELS[p.id];
    const ss = D.samples[p.id.replace(/^bw-/, '')];
    const panels = [];
    panels.push(overflowsPanel(p), mapPanel(p));
    panels.push(historyPanel(p, W));
    if (L) panels.push(`<div class="panel"><h3>River level ${kind('measured', null, 'Gauge reading')}</h3><p class="plain">At ${esc(L.station)}, ${L.km} km away on the ${esc(L.river)}. Last reading ${esc(SS.F.wds.format(new Date(L.readings[L.readings.length - 1][0] + 'Z')))} ${L.readings[L.readings.length - 1][0].slice(11)}. Not part of the pollution level.</p>${riverChart(L, half)}<p class="small muted">Environment Agency flood-monitoring data, Open Government Licence.</p></div>`);
    if (ss && ss.length) {
      const over = ss.filter(s => s[1] >= 900).length;
      panels.push(`<div class="panel"><h3>Lab samples, 2026 ${kind('measured', null, 'Measured')}</h3><p class="plain">${ss.length} samples taken by the ${p.source === 'sepa' ? 'SEPA' : 'Environment Agency'} from ${esc(dshort(ss[0][0]))} to ${esc(dshort(ss[ss.length - 1][0]))}. ${over ? `${over} at or over 900 E. coli per 100 ml.` : 'None at or over 900 E. coli per 100 ml.'} No samples are taken from October to April.</p>${samplesChart(ss, half)}
        ${p.rating ? `<p class="small">${kind('official')} Rated <b>${esc(SS.ratingWord(p).replace(/ \(2026 rating\)/, ''))}</b> in 2026 from these samples and the years before.</p>` : ''}</div>`);
    }
    panels.push(`<div class="panel"><h3>The E. coli estimate ${kind('research', null, 'Experimental')}</h3><p class="plain">${esc(SS.ECOLI_OFF)}</p></div>`);
    panels.push(limits(p));
    return `<section class="p-sec" aria-labelledby="h-ev"><h2 id="h-ev">What the level rests on</h2><p class="lede">The evidence under today's answer, each kind marked: live monitors, gauge readings and lab samples are measured; the level and water temperature are a model's estimates.</p>
      <div class="evid">${panels.join('')}</div></section>`;
  }

  function limits(p) {
    const n = p.now || {};
    const items = [SS.CAVEAT];
    if (n.upstream && n.discharging != null && n.reporting < n.upstream) items.push(`${n.upstream - n.reporting} of the ${n.upstream} overflows upstream do not report live, so could be spilling unseen.`);
    if (n.upstream && n.discharging == null) items.push(`${SS.LIVE_NONE} here: the level is modelled from rain and past spills.`);
    if (p.level === SS.NO_OVERFLOWS) items.push('Only overflows a water company monitors are counted. Private sewage, septic tanks and farm runoff are not.');
    else items.push('Only monitored overflows are counted, not farm runoff, septic tanks or wildlife.');
    if (p.kind === 'lake') items.push('For a lake, the level counts the overflows on the streams that feed it.');
    items.push('Tomorrow rests on the surest rain forecast; days three to five rest on forecasts further ahead, which change.');
    if (p.days && p.days.some(d => d.by === 'rated poor')) items.push('A poor bathing-water rating keeps the level high whatever the spills: it reflects years of lab samples.');
    items.push(SS.OTHER_RISKS);
    return `<div class="panel wide"><h3>Its limits, in plain words</h3><ul class="limits">${items.map(t => `<li>${esc(t)}</li>`).join('')}</ul>
      <p class="small muted">How well the forecast has matched lab samples is set out on SwimSignal's Accuracy page, which this prototype does not include.</p></div>`;
  }

  function nearbySec(p) {
    const ns = nearby(p, 4);
    return `<section class="p-sec" aria-labelledby="h-near"><div class="p-sec-head"><h2 id="h-near">Nearby, to compare</h2><a href="#/map?lat=${p.lat}&lon=${p.lon}&near=${encodeURIComponent(p.name)}">More on the map</a></div>
      <div class="nearby">${ns.map(x => card(x.q, { meta: `${SS.miles(x.km)} away · ${x.q.kind === 'lake' ? 'Lake' : x.q.river || 'River'}`, strip: true })).join('')}</div></section>`;
  }

  function place(main, id) {
    const p = SS.byId[id];
    if (!p) { main.innerHTML = `<div class="wrap" style="padding:60px 0"><h1>No place by that name</h1><p><a href="#/">Search the places</a></p></div>`; return; }
    document.title = `${p.name}: pollution risk forecast · SwimSignal`;
    main.innerHTML = `<article class="wrap place">${placeHead(p)}
      <div class="p-top"><div>${answer(p)}</div>${plate(p)}</div>
      ${changes(p)}
      ${conds(p)}
      ${fiveDays(p)}
      ${evidence(p)}
      ${nearbySec(p)}
    </article>`;
    // the small map: the traced path and every overflow, fitted to the water that reaches the place
    const box = $('#pmap');
    if (box) {
      const c = (D.contributors[p.id] || []).filter(o => o.lat);
      const m = SSMap.create(box, { style: mapStyle({ clusterUntil: 3 }), places: [p], center: [p.lon, p.lat], zoom: 10.5, layers: { overflows: true, path: D.paths[p.id] || null }, onPick: () => {}, minZoom: 6 });
      m.select(p.id);
      const pts = [p, ...c.filter(o => o.w >= 0.01 || o.st === 1)];
      requestAnimationFrame(() => m.fit(pts.length > 1 ? pts : [p, { lat: p.lat + 0.05, lon: p.lon + 0.08 }, { lat: p.lat - 0.05, lon: p.lon - 0.08 }], 30, 12));
      return m;
    }
  }

  function days(main, id) {
    const p = SS.byId[id];
    if (!p) return place(main, id);
    document.title = `Five days at ${p.name} · SwimSignal`;
    const has = p.days && p.days.length;
    const spills = has && p.days.some((d, i) => spillsSet(p, i));
    let bi = 0; if (has) p.days.forEach((d, i) => { if (SS.rankOf(p, i) < SS.rankOf(p, bi)) bi = i; });
    const allSame = has && p.days.every((d, i) => SS.rankOf(p, i) === SS.rankOf(p, 0));
    const sure = i => i === 0 ? 'Now, from rain fallen and live status' : i === 1 ? 'Surest forecast' : 'Less certain';
    const certMark = i => `<span class="cert" aria-hidden="true">${[0, 1, 2].map(k => `<i class="${k < (i === 0 ? 3 : i === 1 ? 2 : 1) ? '' : 'off'}"></i>`).join('')}</span>`;
    const W = widths().wide;
    const c = D.contributors[p.id] || [];
    main.innerHTML = `<article class="wrap place">${placeHead(p, { days: true })}
      ${issuedHTML(`<span>${esc(SS.CAVEAT)}</span>`)}
      ${!has ? `<section class="answer l-unknown" style="margin-top:18px"><div class="answer-in"><div class="headline">${mark(null, 44)}<h2 class="lv-unknown">${esc(SS.NO_FORECAST)}</h2></div><p class="action">${esc(SS.PLAIN_ACTION)}</p></div></section>` : `
      <section class="p-sec" style="margin-top:22px" aria-labelledby="h-cmp"><h2 id="h-cmp">The days side by side</h2>
        <p class="lede">${allSame ? `${esc(SS.levelWord(SS.level(p, 0)))} on all five days.` : `Lowest this week: <b>${esc(SS.dayWord(p.days[bi].date).replace(/^on /, ''))}</b>, ${esc(lc(SS.level(p, bi)))}.`} Tomorrow is the surest forecast. Later days are less certain, so look again nearer the day.</p>
        <div class="glance" aria-hidden="true">${p.days.map((d, i) => `<a href="#/place/${p.id}/days#d${i}"><span>${esc(SS.dayShort(d.date))}</span>${mark(SS.level(p, i), 22)}<span class="lv-${key(SS.level(p, i))}">${esc(SS.levelShort(SS.level(p, i)))}</span></a>`).join('')}</div>
        <div class="days-cmp">${p.days.map((d, i) => { const l = SS.level(p, i), rw = rangeWords(p, i); return `<div class="dc${i === bi && !allSame ? ' best' : ''}" id="d${i}">
          <span class="dn">${esc(i === 0 ? 'Today' : i === 1 ? 'Tomorrow' : SS.F.wd.format(SS.dateOf(d.date)))}<small>${esc(SS.F.dm.format(SS.dateOf(d.date)))}</small></span>
          <span class="cert-w">${certMark(i)}${esc(sure(i))}</span>
          <span class="big">${lv(l, { text: i === 0 ? SS.headline(p, 0) : SS.levelWord(l), size: 20 })}</span>
          <span class="ln act">${esc(SS.action(p, i))}</span>
          <span class="ln muted">${(d.rain || 0).toFixed(1)} mm rain${rw ? ` · rain runs: ${esc(rw)}` : ''}</span>
          ${i === bi && !allSame ? '<span class="tag">Lowest this week</span>' : ''}
        </div>`; }).join('')}</div>
      </section>
      <section class="p-sec" aria-labelledby="h-chart"><h2 id="h-chart">How the risk moves</h2>
        ${spills && p.level !== SS.NO_OVERFLOWS ? `<p class="lede">Each circle is the day's exposure index: a 0 to 100 score for sewage from upstream reaching the place. It is a score, not a probability. The grey bars are the spread of the three rain forecasts, from tomorrow to Saturday; the taller the bar, the less sure the day.</p>
        ${p.days.some(d => d.by === 'rated poor') ? `<p class="lede"><b>Here the poor rating sets the level</b>, so it stays high whatever this score does.</p>` : ''}
        <div class="panel" style="margin-top:14px">${daysChart(p, W)}
          <details class="tech"><summary>The figures</summary><div class="tbl-wrap"><table class="tbl"><thead><tr><th>Day</th><th>Level</th><th class="r">Exposure index</th><th class="r">Three rain runs</th><th class="r">Rain, mm</th><th class="r">Overflows expected to spill</th><th>Set by</th></tr></thead><tbody>
          ${p.days.map((d, i) => { const r = range(p, i); return `<tr><td>${esc(SS.dayShort(d.date))} ${esc(dshort(d.date))}</td><td>${esc(SS.levelShort(d.level))}</td><td class="r">${d.score}</td><td class="r">${r ? r.ms.join(', ') : 'one value'}</td><td class="r">${(d.rain || 0).toFixed(1)}</td><td class="r">${d.expect != null ? d.expect.toFixed(1) : '–'}</td><td>${esc(d.by || '–')}</td></tr>`; }).join('')}
          </tbody></table></div><p class="small muted" style="margin-top:8px">Today has one value: it rests on rain already measured. The three rain runs are the forecast's members for tomorrow to Saturday. The issued index is not always inside the runs' spread: read the spread as how far the rain forecasts disagree.</p></details>
          ${c.length ? `<details class="tech"><summary>Chance of a spill at each overflow</summary><div class="tbl-wrap"><table class="tbl"><thead><tr><th>Overflow</th><th class="r">Weight</th>${p.days.map(d => `<th class="r">${esc(SS.dayShort(d.date))}</th>`).join('')}</tr></thead><tbody>
            ${c.slice(0, 15).map(o => `<tr><td>${esc(window.B.ovName(o.name))}<br><span class="small muted">${esc(o.co || '')}</span></td><td class="r">${pct(o.w)}</td>${o.p.map(v => `<td class="r">${v == null ? '–' : Math.round(v * 100) + '%'}</td>`).join('')}</tr>`).join('')}
          </tbody></table></div><p class="small muted" style="margin-top:8px">${esc(SS.WEIGHT_SAID)}</p></details>` : ''}
        </div>` : `<p class="lede">${p.level === SS.NO_OVERFLOWS ? `${esc(SS.FOUND_NONE)}, so there is no spill score to chart. ${esc(SS.OTHER_RISKS)}` : 'The level here is not set by spills.'} The rain each day:</p>
        <div class="panel" style="margin-top:14px">${rainOnly(p, W)}</div>`}
      </section>`}
    </article>`;
    if (location.hash.includes('#d')) { /* deep link to a day */ }
  }
  function rainOnly(p, W) {
    const H = 120, maxR = Math.max(10, ...p.days.map(d => d.rain || 0)), col = W / 5;
    let s = `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Rain each day.">`;
    p.days.forEach((d, i) => { const x = col * (i + 0.5), hh = (d.rain || 0) / maxR * 70; s += `<rect x="${x - 16}" y="${92 - hh}" width="32" height="${hh}" fill="var(--fresh)" opacity=".75"/><text x="${x}" y="${88 - hh}" text-anchor="middle" class="lab-strong">${(d.rain || 0).toFixed(1)} mm</text><text x="${x}" y="${H - 6}" text-anchor="middle">${esc(SS.dayShort(d.date))}</text>`; });
    return s + `<line class="base" x1="0" x2="${W}" y1="92" y2="92"/></svg>`;
  }

  window.BP = { place, days };
})();
