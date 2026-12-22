// The river level over the last day, two days or week on a place's page (docs/DESIGN.md, "River level over the last
// week on a place's page", 19 December 2026). Its data: data/levels/<gauge>.json, written by the build from the gauge's
// own readings (src/dipcast/level_history.py), named by river_state.history. Today's tab only, as the Conditions row.
//
// - Measured readings only. A slot the gauge sent no reading for is null in the file and a gap in the line: nothing is
//   drawn between two readings that have a missing one between them.
// - The shaded band is the range the River level row already uses for its word (the EA's typical range, or SEPA's from
//   five years of daily means), named under the chart with where it comes from.
// - The rising, falling or steady word is the Conditions row's (model.js, gaugeCondition), never worked out here.
// - Days 1 to 3 of RIVER-LEVEL-AHEAD (river_state.ahead), when the build put them on the page: on the week's chart a
//   dashed bar a day after a "Now" line, labelled "Forecast", and the wording outing.js already uses (levelAhead).
// app.js calls RiverChart.slot when it draws a place, and RiverChart.mount after. In Node (tests/site_river_chart.test.cjs)
// the last lines export the functions that shape the data.
(function () {
const RC_VIEWS = [['24', '24 hours'], ['48', '48 hours'], ['168', '7 days']];
const RC_DEFAULT = '48';
const rcEsc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const rcUk = (ms, o) => new Date(ms).toLocaleString('en-GB', { timeZone: 'Europe/London', ...o });
const rcTime = ms => rcUk(ms, { hour: '2-digit', minute: '2-digit' });
const rcDay = ms => rcUk(ms, { weekday: 'short' });
const rcWhen = ms => `${rcUk(ms, { weekday: 'short', day: 'numeric', month: 'short' })}, ${rcTime(ms)}`;
const rcM = mm => (mm / 1000).toFixed(2);
// The gap between two levels, from the figures as shown: 1.12 m and 0.37 m are 0.75 m apart, whatever the millimetres say.
const rcGap = (a, b) => (Math.abs(Number(rcM(a)) - Number(rcM(b)))).toFixed(2);

// The file's series as [{t, mm}], one a slot, mm null where the gauge sent nothing. [] for a file that cannot be read.
function rcPoints(doc) {
  const t0 = Date.parse(doc && doc.t0), step = Number(doc && doc.step_min) * 60000, v = doc && doc.mm;
  if (!Number.isFinite(t0) || !(step > 0) || !Array.isArray(v)) return [];
  return v.map((x, i) => ({ t: t0 + i * step, mm: Number.isFinite(x) ? x : null }));
}
// The slots within `hours` before `nowMs` (none after it).
function rcWindow(pts, hours, nowMs) {
  const lo = nowMs - hours * 36e5;
  return pts.filter(p => p.t >= lo && p.t <= nowMs + 60000);
}
// Runs of readings with no missing slot inside: the line's pieces. A gap is a run of null slots between two runs.
function rcRuns(pts) {
  const runs = []; let cur = null;
  for (const p of pts) {
    if (p.mm === null) { cur = null; continue; }
    if (!cur) runs.push(cur = []);
    cur.push(p);
  }
  return runs;
}
// What the chart says in words: first and last reading, highest and lowest with their times, and how many gaps.
function rcSummary(pts) {
  const got = pts.filter(p => p.mm !== null);
  if (!got.length) return null;
  const hi = got.reduce((a, b) => (b.mm > a.mm ? b : a)), lo = got.reduce((a, b) => (b.mm < a.mm ? b : a));
  const runs = rcRuns(pts);
  const missing = pts.length - got.length;
  return { first: got[0], last: got[got.length - 1], hi, lo, gaps: Math.max(0, runs.length - 1), missing, n: got.length };
}
// The forecast days the chart draws: days 1 to 3 that the build put on the page and that are still the forecast at
// `nowMs` (outing.js, aheadCurrent: not a day already started, not an issue a newer one would have replaced), each a
// day mean on its UK day.
function rcAhead(rs, nowMs) {
  return (typeof aheadCurrent === 'function' ? aheadCurrent(rs, nowMs) : rs && Array.isArray(rs.ahead) ? rs.ahead : [])
    .filter(a => a && a.lead >= 1 && a.lead <= 3 && Number.isFinite(a.level_m) && /^\d{4}-\d{2}-\d{2}$/.test(a.day))
    .map(a => ({ ...a, from: Date.parse(`${a.day}T00:00:00Z`), to: Date.parse(`${a.day}T00:00:00Z`) + 864e5 }));
}
// An SVG path through each run: "M x y L x y ...", a new M after each gap; a run of one reading is a dot, drawn apart.
function rcPath(runs, x, y) {
  return runs.filter(r => r.length > 1).map(r => r.map((p, i) => `${i ? 'L' : 'M'}${x(p.t).toFixed(1)} ${y(p.mm).toFixed(1)}`).join(' ')).join(' ');
}
// Three to five round values between lo and hi (metres, as mm), for the left axis.
function rcTicks(lo, hi) {
  const span = Math.max(hi - lo, 10), raw = span / 4, mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map(k => k * mag).find(s => s >= raw * 0.9) || 10 * mag;
  const out = []; for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(Math.round(v));
  return out;
}

const rcPV = () => (typeof window !== 'undefined' && window.PV) || (typeof globalThis !== 'undefined' && globalThis.PV) || null;
// When RIVER-LEVEL-AHEAD made today's rows (river_state.ahead[].issued_at, the log's own time), and whether that was
// before the reading the page shows: a forecast made at 07:20 does not know a rise at 12:45. null with no time.
function rcIssued(rs, readingMs, nowMs) {
  const t = Math.min(...rcAhead(rs, nowMs).map(a => Date.parse(a.issued_at)).filter(Number.isFinite));
  if (!Number.isFinite(t)) return null;
  const sameDay = rcUk(t, { dateStyle: 'short' }) === rcUk(readingMs, { dateStyle: 'short' });
  const when = `${rcTime(t)}${sameDay ? ' today' : ` on ${rcUk(t, { weekday: 'short', day: 'numeric', month: 'short' })}`}`;
  const before = Number.isFinite(readingMs) && t < readingMs;
  return { t, short: rcTime(t), said: `Forecast issued ${when}${before ? ', before the latest readings' : ''}.` };
}
// The chart's readings end at the reading the page shows (river_state: level_m at observed_at), so the line, the words
// under it and the reading above it agree. Readings after it are left off; if the page's reading is newer than the
// file's last, it is added at its own time, joined to the line only when it is the next slot (else a dot after a gap).
function rcUpTo(pts, rs, stepMs) {
  const t = Date.parse(rs && rs.observed_at), mm = Number.isFinite(rs && rs.level_m) ? Math.round(rs.level_m * 1000) : null;
  if (!Number.isFinite(t) || mm === null) return pts;
  const out = pts.filter(p => p.t <= t + 60000);
  const last = out.length ? out[out.length - 1].t : -Infinity;
  if (t - last > 60000) {
    if (out.length && t - last > stepMs * 1.5) out.push({ t: last + stepMs, mm: null });
    out.push({ t, mm });
  }
  return out;
}
function rcCond(s, nowMs) {
  const P = rcPV();
  return P && typeof P.gaugeCondition === 'function' ? P.gaugeCondition(s, nowMs) : null;
}
// Whether a place gets the chart: a current reading on a gauge whose file the build wrote, on today's tab.
function rcWanted(s, isToday, nowMs) {
  const rs = s && s.river_state;
  if (!isToday || !rs || rs.stale || !rs.history || !/^levels\/[A-Za-z0-9_.-]+\.json$/.test(rs.history)) return false;
  const c = rcCond(s, nowMs);
  return !!c && c.v !== 'No current reading';
}

// The section as the page is first drawn (and as the build writes it): the words, the choice of span and an empty
// chart of a fixed height, which mount fills, so nothing below it moves.
function slot(s, isToday, nowMs) {
  if (!rcWanted(s, isToday, nowMs)) return '';
  const rs = s.river_state, lake = rs.water === 'lake' || s.kind === 'lake', c = rcCond(s, nowMs);
  const what = lake ? 'Lake level' : 'River level';
  const where = `${rs.station ? `at ${rcEsc(rs.station)}` : 'at the nearest gauge'}${rs.same_river === false ? ', on a different watercourse' : ''}`;
  const t = Date.parse(rs.observed_at);
  return `<div class="more rc-more"><section class="rc" id="rc" aria-labelledby="rc-h" data-spot="${rcEsc(s.id)}">
    <h2 id="rc-h">${what}</h2>
    <p class="sec-lede">The water level measured ${where}${Number.isFinite(rs.distance_km) ? `, ${rcEsc(rs.distance_km)} km away` : ''}.</p>
    <p class="rc-now"><b>${rcEsc(c.v)}</b> <span>${rcEsc(rcM(rs.level_m * 1000))} m, measured ${rcEsc(rcWhen(t))}<span data-rc-age></span></span></p>
    <p class="chips rc-views" role="group" aria-label="How far back">${RC_VIEWS.map(([k, w]) => `<button type="button" class="chip${k === RC_DEFAULT ? ' on' : ''}" data-rc="${k}" aria-pressed="${k === RC_DEFAULT}">${w}</button>`).join('')}</p>
    <p class="rc-read" id="rc-read" aria-live="polite">Touch the chart, or focus it and use the arrow keys, to read a level.</p>
    <div class="rc-chart" id="rc-chart" tabindex="0" role="group" aria-label="Level chart. Left and right arrow keys step through the readings." aria-describedby="rc-note rc-said"></div>
    <p class="rc-legend" id="rc-legend" aria-hidden="true"></p>
    <p class="rc-note" id="rc-note"></p>
    <div class="rc-span" id="rc-span"></div>
    <p class="sr" id="rc-said"></p>
    ${rcSince(rs, lake)}
    ${aheadLines(s, nowMs)}
  </section></div>`;
}
// "Since the highest reading" (docs/DESIGN.md, "Since the peak: the river's level after a high", 20 December 2026): the
// measured facts the build worked out from the same file (river_state.recovery, src/dipcast/river_recovery.py), in words.
// Measured only: no time to return is forecast here (docs/RIVER-RECOVERY-2026-12.md), and every version says the level is
// not a measure of water quality. Nothing without the facts or without a usual range to measure against.
function rcSinceWords(f, lake) {
  const it = lake ? 'The lake' : 'The river';
  if (!f || !f.range || f.ever_above === null || f.ever_above === undefined) return null;
  const at = iso => { const t = Date.parse(iso); return Number.isFinite(t) ? rcWhen(t) : 'an unknown time'; };
  // The top to 3 places when 2 would make the highest reading and the top read the same (0.21 above a top of 0.21).
  const close = (f.peak_mm / 1000).toFixed(2) === Number(f.range.high_m).toFixed(2);
  const top = Number(f.range.high_m).toFixed(close ? 3 : 2);
  const early = f.peak_at_start ? ' (it may have been higher before these readings start)' : '';
  const peak = `The highest reading in the last 7 days was ${rcM(f.peak_mm)} m, at ${at(f.peak_at)}${early}.`;
  const nowSaid = f.below_peak_mm > 0 ? rcGap(f.peak_mm, f.now_mm) === '0.00' ? `The latest is ${rcM(f.now_mm)} m, less than 0.01 m below that.` : `The latest is ${rcM(f.now_mm)} m, ${rcGap(f.peak_mm, f.now_mm)} m below that.` : 'The latest reading is that highest one.';
  const miss = f.missing ? ` ${f.missing} of ${f.slots} readings are missing.` : '';
  if (!f.ever_above) return { k: 'inside', said: `${peak} No reading was above the usual range (top ${top} m). ${nowSaid}${miss}` };
  const from = f.above_from_start ? 'since before these readings start' : `from ${at(f.above_from)}`;
  if (f.above_now) {
    return { k: 'above', said: `${peak} ${it} has been above its usual range ${from}, and the latest reading is still `
      + `${rcM(f.over_top_mm)} m above its top (${top} m). ${nowSaid}${miss} When it will be back inside is not forecast here.` };
  }
  const back = f.back_gap ? `between ${at(f.last_above_at)} and ${at(f.back_at)} (readings are missing between them)` : `at ${at(f.back_at)}`;
  const after = !Number.isFinite(f.hours_after_peak) ? '' : f.hours_after_peak < 1 ? ', less than an hour after the highest reading'
    : `, ${Math.round(f.hours_after_peak)} hour${Math.round(f.hours_after_peak) === 1 ? '' : 's'} after the highest reading`;
  return { k: 'back', said: `${peak} It was above its usual range ${from} and came back inside it (top ${top} m) ${back}${after}. ${nowSaid}${miss}` };
}
function rcSince(rs, lake) {
  const w = rcSinceWords(rs && rs.recovery, lake), what = lake ? 'lake' : 'river';
  if (!w) return '';
  return `<div class="rc-since" data-k="${w.k}"><h3>Since the highest reading</h3><p class="sr">${rcEsc(w.said)}</p>${rcScale(rs.recovery)}`
    + `<p class="rc-not"><b>The ${what} level is not a measure of water quality.</b> A ${what} back inside its usual range can still carry `
    + 'sewage or farm run-off: the level says nothing about bacteria in the water.</p></div>';
}
// Figures in a row, each with what it is above it and when, or against what, under it. A screen reader is given the
// sentence these came from instead (rcSinceWords, chartSvg's `said`), so each fact is said once.
const rcFigs = rows => `<div class="rc-figs" aria-hidden="true">${rows.map(([k, v, sub]) => `<div><span>${rcEsc(k)}</span><b>${rcEsc(v)}</b><small>${rcEsc(sub)}</small></div>`).join('')}</div>`;
// The week's highest and the latest reading on one line, with the usual range as its thick part, to scale. The same
// facts as rcSinceWords, whose cases these follow.
function rcScale(f) {
  const lo = Number(f.range.low_m) * 1000, hi = Number(f.range.high_m) * 1000, m = v => `${rcM(v)} m`;
  const at = iso => { const t = Date.parse(iso); return Number.isFinite(t) ? rcWhen(t) : 'time not known'; };
  const top = Number(f.range.high_m).toFixed((f.peak_mm / 1000).toFixed(2) === Number(f.range.high_m).toFixed(2) ? 3 : 2);
  const band = !f.ever_above ? ['Usual range', 'Not above it', `Top is ${top} m`]
    : f.above_now ? ['Usual range', `${m(f.over_top_mm)} above`, `Top is ${top} m. Above ${f.above_from_start ? 'since before these readings' : `from ${at(f.above_from)}`}`]
    : ['Usual range', 'Back inside', `${f.back_gap ? `Between ${at(f.last_above_at)} and ${at(f.back_at)}` : `Since ${at(f.back_at)}`}. Top is ${top} m`];
  const figs = rcFigs([['Latest', m(f.now_mm), f.below_peak_mm > 0 ? rcGap(f.peak_mm, f.now_mm) === '0.00' ? 'Under 0.01 m below the highest' : `${rcGap(f.peak_mm, f.now_mm)} m below the highest` : 'The highest of the 7 days'], ['Highest in 7 days', m(f.peak_mm), at(f.peak_at)], band]);
  const notes = [f.peak_at_start ? 'It may have been higher before these readings start.' : '', f.missing ? `${f.missing} of ${f.slots} readings are missing.` : '', f.above_now ? 'When it will be back inside is not forecast here.' : ''].filter(Boolean);
  const said = notes.length ? `<p class="meta" aria-hidden="true">${rcEsc(notes.join(' '))}</p>` : '';
  if (!Number.isFinite(lo) || !(hi > lo)) return figs + said;
  const from = Math.min(lo, f.now_mm), to = Math.max(hi, f.peak_mm), pad = (to - from) * 0.04, pc = v => ((v - from + pad) / (to - from + 2 * pad) * 100).toFixed(1);
  return `${figs}<div class="rc-scale" aria-hidden="true"><div class="rc-track"><i class="rc-usual" style="left:${pc(lo)}%;width:${(pc(hi) - pc(lo)).toFixed(1)}%"></i><i class="rc-fell" style="left:${pc(f.now_mm)}%;width:${(pc(f.peak_mm) - pc(f.now_mm)).toFixed(1)}%"></i><i class="rc-pk" style="left:${pc(f.peak_mm)}%"></i><i class="rc-nw" style="left:${pc(f.now_mm)}%"></i></div>
    <p class="rc-ends">${pc(hi) - pc(lo) > 30 ? `<span style="left:${pc(lo)}%">${m(lo)}</span>` : ''}<span${pc(hi) > 30 ? ' class="end"' : ''} style="left:${pc(hi)}%">${top} m</span></p>
    <p class="rc-legend"><span><i class="rc-k-nw"></i>Latest</span><span><i class="rc-k-pk"></i>Highest in 7 days</span><span><i class="rc-key rc-key-band"></i>Usual range</span></p></div>${said}`;
}
// RIVER-LEVEL-AHEAD's lines, in the words Ethan picked by the switch's letter (outing.js, levelAhead), each tagged an
// estimate. Nothing when the build put no forecast on the page.
const RC_BAND = { low: 'Low', normal: 'Usual', high: 'High', 'very high': 'Very high' };   // outing.js, OUT_AHEAD_BAND
function aheadLines(s, nowMs) {
  const rs = s.river_state, f = typeof levelAhead === 'function' ? levelAhead : null;
  if (!f || rs.water === 'lake' || s.kind === 'lake') return '';
  // The day named as model.js names it (dayNm: "tomorrow", "Monday"), so a line here reads exactly as the "River level
  // forecast" row does on that day's tab (model.js, answer); outing.js's estimate tag, as on Plan's River level cell.
  const P = rcPV(), name = P && typeof P.dayNm === 'function' ? P.dayNm : d => rcUk(Date.parse(`${d}T12:00:00Z`), { weekday: 'long' });
  const tag = w => (typeof outTag === 'function' ? outTag('estimate', rcEsc(w)) : `<span class="vt vt-estimate">${rcEsc(w)}</span>`);
  const rows = rcAhead(rs, nowMs).map(a => ({ day: a.day, said: f(rs, a.day, name(a.day), nowMs), band: RC_BAND[a.band] })).filter(r => r.said);
  const at = Date.parse(rs.observed_at), issued = rcIssued(rs, at, nowMs), apart = rcApart(rs, at, nowMs);
  // When it was made comes first and in ink: a forecast made at 07:20 does not know a rise at 12:45.
  const head = issued ? `<p class="rc-issued${apart ? ' rc-warn' : ''}"><b>${rcEsc(issued.said)}</b>${apart ? ` ${rcEsc(apart.said)}` : ''}</p>`
    : '<p class="rc-issued">The forecast\'s issue time is not on this page.</p>';
  // A day is its name and its word, in the dashed outline a prediction has. Its sentence is there for a screen reader.
  const cell = r => (r.band ? `<li><span class="sr">${tag(r.said)}</span><span class="rc-day" aria-hidden="true"><small>${rcEsc(rcUk(Date.parse(`${r.day}T12:00:00Z`), { weekday: 'short', day: 'numeric' }))}</small><b>${r.band}</b></span></li>` : `<li>${tag(r.said)}</li>`);
  return rows.length ? `<div class="rc-fc-block"><h3>River level, next ${rows.length === 1 ? 'day' : `${rows.length} days`}</h3>${head}<ul class="rc-ahead" aria-label="Daily average forecast">${rows.map(cell).join('')}</ul>`
    + `<p class="meta rc-ahead-note">${rs.station ? `Gauge at ${rcEsc(rs.station)}. ` : ''}An estimate from a recent reading and the rain forecast, not a reading. Not part of the level.</p></div>` : '';
}

// The usual range in words, with where it comes from (level_history.page_doc's `from`). The EA does not publish the
// years its typical range covers, so its range says so.
function rcRangeWords(rng, source) {
  const span = `${rng.low_m.toFixed(2)} to ${rng.high_m.toFixed(2)} m`;
  return source === 'SEPA' ? `the usual range ${rcEsc(rng.from)} (${span})`
    : `the usual range ${rcEsc(rng.from)} (${span}; the EA does not publish the years it covers)`;
}
// RIVER-LEVEL-AHEAD day 1 against the reading shown, when the forecast was made before it. "Well above" or "well
// below" when the reading is more than RC_APART_M from day 1's forecast mean (twice the backtest's day-1 error, 0.060 m:
// docs/RIVER-LEVEL-AHEAD-2026-12.md) or in another band word. A day mean and a 15-minute reading are not the same
// thing, so this is a warning to look again, not a score. null when it does not apply.
const RC_APART_M = 0.12;
function rcApart(rs, readingMs, nowMs) {
  const a = rcAhead(rs, nowMs).find(x => x.lead === 1), is = rcIssued(rs, readingMs, nowMs);
  if (!a || !is || !(is.t < readingMs) || !Number.isFinite(rs.level_m)) return null;
  const d = rs.level_m - a.level_m, words = rs.label && a.band && rs.label !== a.band;
  if (Math.abs(d) <= RC_APART_M && !words) return null;
  return { dir: d > 0 ? 'above' : 'below', m: Math.abs(d), said: `Readings since then are well ${d > 0 ? 'above' : 'below'} this forecast.` };
}

// The chart for one span, as SVG markup `w` pixels wide, with its words and what the inspector needs.
function chartSvg(doc, rs, hours, nowMs, w) {
  const h = w < 480 ? 190 : 230, padL = 44, padR = 12, padT = 34, padB = 26;
  const pts = rcUpTo(rcWindow(rcPoints(doc), hours, nowMs), rs, Number(doc.step_min) * 60000 || 9e5), sum = rcSummary(pts);
  if (!sum) return { svg: '', note: '', said: 'No readings from this gauge in this span.', geo: null };
  const ahead = hours >= 168 ? rcAhead(rs, nowMs) : [], issued = ahead.length ? rcIssued(rs, sum.last.t, nowMs) : null;
  const apart = ahead.length ? rcApart(rs, sum.last.t, nowMs) : null;
  const t0 = nowMs - hours * 36e5, t1 = ahead.length ? Math.max(...ahead.map(a => a.to)) : nowMs;
  const rng = doc.range && doc.range.high_m > doc.range.low_m ? doc.range : null;
  // The height is the readings' and the forecast's, never stretched to fit the usual range.
  const vals = [sum.lo.mm, sum.hi.mm, ...ahead.map(a => a.level_m * 1000)];
  let lo = Math.min(...vals), hi = Math.max(...vals); const pad = Math.max((hi - lo) * 0.1, 30); lo -= pad; hi += pad;
  const x = t => padL + (t - t0) / (t1 - t0) * (w - padL - padR), y = mm => padT + (hi - mm) / (hi - lo) * (h - padT - padB);
  const bLo = rng && rng.low_m * 1000, bHi = rng && rng.high_m * 1000;
  // Where the band sits against what is drawn: all of it inside (no shading, a sentence instead), all above or below
  // it (no shading either), or crossing it (shaded where it is).
  const where = !rng ? null : bLo <= lo && bHi >= hi ? 'inside' : bHi <= lo ? 'above' : bLo >= hi ? 'below' : 'crosses';
  const out = [];
  if (where === 'crosses') {
    const top = Math.max(padT, y(bHi)), bot = Math.min(h - padB, y(bLo));
    out.push(`<rect class="rc-band" x="${padL}" y="${top.toFixed(1)}" width="${(w - padL - padR).toFixed(1)}" height="${(bot - top).toFixed(1)}"/>`);
  }
  for (const v of rcTicks(lo, hi)) out.push(`<line class="rc-grid" x1="${padL}" x2="${w - padR}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/><text class="rc-ax" x="${padL - 6}" y="${(y(v) + 4).toFixed(1)}" text-anchor="end">${rcM(v)}</text>`);
  // Time marks: every 6 hours on a day, every 12 on two, each midnight on a week (and on the forecast's days).
  const every = hours <= 24 ? 6 : hours <= 48 ? 12 : 24;
  const startUk = Date.parse(new Date(t0).toISOString().slice(0, 10) + 'T00:00:00Z');
  let lastLabel = -Infinity;   // a label closer than 34 px to the one before is left out (a week on a phone: every other day)
  for (let t = startUk; t <= t1; t += 36e5) {
    if (t < t0) continue;
    const hr = Number(rcUk(t, { hour: '2-digit', hourCycle: 'h23' }));
    if (hr % every) continue;
    const label = every === 24 ? rcDay(t + 12 * 36e5) : hr === 0 ? rcDay(t) : rcTime(t);
    const lx = every === 24 ? Math.min(x(t + 12 * 36e5), w - padR - 14) : x(t);
    out.push(`<line class="rc-tick" x1="${x(t).toFixed(1)}" x2="${x(t).toFixed(1)}" y1="${h - padB}" y2="${h - padB + 4}"/>`);
    if (lx - lastLabel < 34) continue;
    lastLabel = lx;
    out.push(`<text class="rc-ax" x="${lx.toFixed(1)}" y="${h - 8}" text-anchor="middle">${rcEsc(label)}</text>`);
  }
  const runs = rcRuns(pts);
  out.push(`<path class="rc-line" d="${rcPath(runs, x, y)}"/>`);
  for (const r of runs.filter(r => r.length === 1)) out.push(`<circle class="rc-dot" cx="${x(r[0].t).toFixed(1)}" cy="${y(r[0].mm).toFixed(1)}" r="2.5"/>`);
  out.push(`<circle class="rc-last" cx="${x(sum.last.t).toFixed(1)}" cy="${y(sum.last.mm).toFixed(1)}" r="4"/>`);
  if (ahead.length) {
    // The forecast stands apart: a dotted "Now" line, then one bar a day across that day, from midnight, never joined
    // to the readings. Its issue time sits on it, stronger when the readings since have moved well away from it.
    const nx = x(nowMs);
    out.push(`<line class="rc-nowline" x1="${nx.toFixed(1)}" x2="${nx.toFixed(1)}" y1="${padT - 6}" y2="${h - padB}"/>`);
    // Its labels end at the chart's right edge, above the plot, so a phone does not cut them off.
    out.push(`<text class="rc-ax rc-fc" x="${w - padR}" y="12" text-anchor="end">Daily average forecast</text>`);
    out.push(`<text class="rc-ax rc-fc${apart ? ' rc-fc-warn' : ''}" x="${w - padR}" y="25" text-anchor="end">${issued ? `Issued ${rcEsc(issued.short)}${apart ? `, readings now well ${apart.dir}` : ''}` : 'Issue time not given'}</text>`);
    for (const a of ahead) out.push(`<rect class="rc-fc-bar" x="${(x(a.from) + 2).toFixed(1)}" y="${(y(a.level_m * 1000) - 4).toFixed(1)}" width="${Math.max(2, x(a.to) - x(a.from) - 4).toFixed(1)}" height="8" rx="2"/>`);
  }
  const span = hours >= 168 ? '7 days' : `${hours} hours`;
  const gaps = sum.gaps ? ` ${sum.gaps === 1 ? 'One gap' : `${sum.gaps} gaps`} where the gauge sent no reading.` : '';
  // Where the readings start over an hour into the window, the change is over less than the window: say from when.
  const late = sum.first.t - t0 > 36e5, since = rcWhen(sum.first.t);
  const said = `${late ? `Since ${since}` : `Last ${span}`}: from ${rcM(sum.first.mm)} m to ${rcM(sum.last.mm)} m (the reading above, ${rcTime(sum.last.t)}). Highest ${rcM(sum.hi.mm)} m (${rcWhen(sum.hi.t)}), lowest ${rcM(sum.lo.mm)} m (${rcWhen(sum.lo.t)}).${gaps}`;
  const what = ahead.length ? `Every reading in the last ${span} and the forecast` : `Every reading in the last ${span}`;
  const note = !rng ? 'This gauge has no usual range.'
    : where === 'inside' ? `${what} ${ahead.length ? 'were' : 'was'} inside ${rcRangeWords(rng, doc.source)}.`
    : where === 'above' ? `${what} ${ahead.length ? 'were' : 'was'} above ${rcRangeWords(rng, doc.source)}.`
    : where === 'below' ? `${what} ${ahead.length ? 'were' : 'was'} below ${rcRangeWords(rng, doc.source)}.`
    : `Shaded: ${rcRangeWords(rng, doc.source)}.`;
  const fc = ahead.length ? ` Bars after the dotted line: daily average forecast, not readings. ${issued ? issued.said : 'The forecast\'s issue time is not on this page.'}${apart ? ` ${apart.said}` : ''}` : '';
  const src = doc.source === 'SEPA' ? 'Readings: SEPA, Open Government Licence.' : 'Readings: Environment Agency, Open Government Licence.';
  // The span's three figures, and under them what the figures leave out: gaps, what the bars are, and whose readings.
  const moved = sum.last.mm - sum.first.mm, day = p => rcWhen(p.t);
  const span3 = rcFigs([[late ? `Since ${rcUk(sum.first.t, { weekday: 'short' })} ${rcTime(sum.first.t)}` : `Over ${span}`, Math.abs(moved) < 5 ? 'No change' : `${moved > 0 ? 'Up' : 'Down'} ${rcM(Math.abs(moved))} m`, `${rcM(sum.first.mm)} m to ${rcM(sum.last.mm)} m`],
    ['Highest', `${rcM(sum.hi.mm)} m`, day(sum.hi)], ['Lowest', `${rcM(sum.lo.mm)} m`, day(sum.lo)]]) + `<p class="meta" aria-hidden="true">${rcEsc(`${gaps}${fc} ${src}`.trim())}</p>`;
  const geo = { w, h, padT, padB, t0, t1, lo, hi, pts: pts.filter(p => p.mm !== null).map(p => ({ t: p.t, mm: p.mm, x: x(p.t), y: y(p.mm) })),
    slots: pts.map(p => ({ t: p.t, gap: p.mm === null, x: x(p.t) })),
    ahead: ahead.map(a => ({ ...a, x0: x(a.from), x1: x(a.to), y: y(a.level_m * 1000) })), nowX: x(nowMs), issued };
  return { svg: `<svg class="rc-svg" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" aria-hidden="true">${out.join('')}`
      + `<g class="rc-cross" display="none"><line x1="0" x2="0" y1="${padT}" y2="${h - padB}"/><circle cx="0" cy="0" r="5"/></g></svg>`,
    note, said: `${said}${fc} ${src}`, figs: span3, geo, apart };
}
// What the inspector reads at svg x `px`: the nearest real reading, or nothing in a gap or before the first reading,
// or the forecast day under the finger after the dotted line. {kind, x, y, words} or null.
function rcAt(geo, px) {
  if (!geo || !geo.pts.length) return null;
  const f = geo.ahead.find(a => px >= a.x0 && px <= a.x1);
  if (f) return { kind: 'forecast', x: (f.x0 + f.x1) / 2, y: f.y,
    words: `Daily average forecast for ${rcUk(Date.parse(`${f.day}T12:00:00Z`), { weekday: 'short', day: 'numeric', month: 'short' })}: ${f.level_m.toFixed(2)} m${geo.issued ? `, issued ${geo.issued.short}` : ''}. Not a reading.` };
  if (px > geo.pts[geo.pts.length - 1].x + 6) return null;
  let best = null;
  for (const s of geo.slots) if (!best || Math.abs(s.x - px) < Math.abs(best.x - px)) best = s;
  if (!best || best.gap) return null;   // a gap: nothing was read here, so nothing is said
  const p = geo.pts.find(q => q.t === best.t);
  return p ? { kind: 'reading', x: p.x, y: p.y, i: geo.pts.indexOf(p), words: `${rcM(p.mm)} m, measured ${rcWhen(p.t)}` } : null;
}

// Fill the chart once the place is drawn: the gauge's file is asked for when the section comes near the screen.
let rcDoc = null, rcKey = null, rcView = RC_DEFAULT, rcObs = null, rcAge = null, rcTimer = null;
function mount(root, s, nowFn) {
  const sec = root && root.querySelector && root.querySelector('#rc');
  if (rcObs) { rcObs.disconnect(); rcObs = null; }
  rcAge = null;
  if (!sec || !s || !s.river_state) return;
  const rs = s.river_state, key = rs.history, box = sec.querySelector('#rc-chart'), said = sec.querySelector('#rc-said');
  const read = sec.querySelector('#rc-read'), note = sec.querySelector('#rc-note'), legend = sec.querySelector('#rc-legend');
  const READ0 = read.textContent;
  let geo = null, at = null, held = null;   // held: what is being read, kept when the chart is drawn again at a new width
  // The inspector: a cross on the nearest real reading under a finger, pointer or arrow key, its time and level above
  // the chart. Nothing in a gap. After the dotted line, the forecast day under the finger, said to be one.
  const show = hit => {
    const g = box.querySelector('.rc-cross');
    if (!g) return;
    if (!hit) { g.setAttribute('display', 'none'); read.textContent = READ0; read.classList.remove('on'); at = null; held = null; return; }
    g.removeAttribute('display'); held = hit.kind === 'reading' ? { t: geo.pts[hit.i].t } : { px: hit.x, w: geo.w }; g.setAttribute('class', `rc-cross${hit.kind === 'forecast' ? ' fc' : ''}`);
    g.querySelector('line').setAttribute('x1', hit.x); g.querySelector('line').setAttribute('x2', hit.x);
    const c = g.querySelector('circle'); c.setAttribute('cx', hit.x); c.setAttribute('cy', hit.y);
    read.textContent = hit.words; read.classList.add('on'); at = hit.kind === 'reading' ? hit.i : null;
  };
  const px = e => { const r = box.getBoundingClientRect(); return geo ? (e.clientX - r.left) * (geo.w / r.width) : 0; };
  box.onpointerdown = e => { if (!geo) return; try { box.setPointerCapture(e.pointerId); } catch (err) { /* a pointer the page cannot hold */ } show(rcAt(geo, px(e))); };
  box.onpointermove = e => { if (geo && (e.buttons || e.pointerType === 'mouse')) show(rcAt(geo, px(e))); };
  box.onpointerleave = e => { if (e.pointerType === 'mouse') show(null); };
  box.onkeydown = e => {
    if (!geo || !geo.pts.length) return;
    const n = geo.pts.length, k = e.key;
    let i = at === null ? n - 1 : at;
    if (k === 'ArrowLeft') i = Math.max(0, at === null ? n - 1 : i - 1);
    else if (k === 'ArrowRight') i = Math.min(n - 1, at === null ? n - 1 : i + 1);
    else if (k === 'Home') i = 0; else if (k === 'End') i = n - 1;
    else if (k === 'Escape') { show(null); return; } else return;
    e.preventDefault();
    const p = geo.pts[i];
    show({ kind: 'reading', x: p.x, y: p.y, i, words: `${rcM(p.mm)} m, measured ${rcWhen(p.t)}` });
  };
  const draw = () => {
    if (!rcDoc || rcKey !== key) return;
    const w = Math.max(280, Math.round(box.clientWidth || 320));
    const c = chartSvg(rcDoc, rs, Number(rcView), nowFn(), w);
    const keep = held;
    box.innerHTML = c.svg; said.textContent = c.said; sec.querySelector('#rc-span').innerHTML = c.figs || `<p class="meta" aria-hidden="true">${rcEsc(c.said)}</p>`; note.textContent = c.note; geo = c.geo; show(null);
    if (keep && geo) {
      const i = keep.t !== undefined ? geo.pts.findIndex(p => p.t === keep.t) : -1;
      if (i >= 0) { const p = geo.pts[i]; show({ kind: 'reading', x: p.x, y: p.y, i, words: `${rcM(p.mm)} m, measured ${rcWhen(p.t)}` }); }
      else if (keep.px !== undefined) show(rcAt(geo, keep.px * geo.w / (keep.w || geo.w)));
    }
    const band = box.querySelector('.rc-band'), fc = box.querySelector('.rc-fc-bar');
    legend.innerHTML = '<span><i class="rc-key rc-key-line"></i>Measured level</span>'
      + (band ? '<span><i class="rc-key rc-key-band"></i>Usual range</span>' : '')
      + (fc ? '<span><i class="rc-key rc-key-fc"></i>Daily average forecast</span>' : '');
    for (const b of sec.querySelectorAll('[data-rc]')) { const on = b.dataset.rc === rcView; b.classList.toggle('on', on); b.setAttribute('aria-pressed', String(on)); }
    age();
  };
  const age = () => {
    const el = sec.querySelector('[data-rc-age]'), t = Date.parse(rs.observed_at), mins = Math.floor((nowFn() - t) / 60000);
    if (el) el.textContent = Number.isFinite(mins) && mins >= 0 ? ` (${mins < 60 ? `${mins} min` : `${Math.floor(mins / 60)} h`} ago)` : '';
  };
  // The age beside the reading's time, kept current each minute as the Conditions row's is (app.js, refreshGauge).
  rcAge = age;
  if (!rcTimer) rcTimer = setInterval(() => { if (rcAge && !document.hidden) rcAge(); }, 60000);
  sec.addEventListener('click', e => { const b = e.target.closest && e.target.closest('[data-rc]'); if (!b) return; rcView = b.dataset.rc; draw(); });
  age();
  if (rcDoc && rcKey === key) { draw(); } else {
    const go = () => fetch(`data/${key}`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(d => { rcDoc = d; rcKey = key; if (document.contains(sec)) draw(); })
      .catch(() => { if (document.contains(sec)) { box.innerHTML = ''; said.textContent = 'The readings could not be loaded.'; sec.querySelector('#rc-span').innerHTML = '<p class="meta" aria-hidden="true">The readings could not be loaded.</p>'; } });
    if ('IntersectionObserver' in window) {
      const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); go(); } }, { rootMargin: '100% 0px' });
      io.observe(sec);
    } else go();
  }
  if ('ResizeObserver' in window) { let last = box.clientWidth; rcObs = new ResizeObserver(() => { if (box.clientWidth !== last) { last = box.clientWidth; draw(); } }); rcObs.observe(box); }
}

const api = { slot, mount, chartSvg, rcGap, rcSince, rcSinceWords, aheadLines, rcIssued, rcUpTo, rcApart, rcAt, RC_APART_M, rcPoints, rcWindow, rcRuns, rcSummary, rcAhead, rcPath, rcTicks, rcWanted, RC_VIEWS };
if (typeof window !== 'undefined') window.RiverChart = api;
if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
