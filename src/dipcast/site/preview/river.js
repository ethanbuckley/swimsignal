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
// The forecast days the chart draws: days 1 to 3 that the build put on the page, each a day mean on its UK day.
function rcAhead(rs) {
  return (rs && Array.isArray(rs.ahead) ? rs.ahead : [])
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

function rcCond(s, nowMs) {
  const P = (typeof window !== 'undefined' && window.PV) || null;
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
    <p class="sec-lede">The water level measured ${where}${Number.isFinite(rs.distance_km) ? `, ${rcEsc(rs.distance_km)} km away` : ''}.${rs.typical_high_m > rs.typical_low_m ? ' Higher than the shaded band means higher than usual for this gauge.' : ''}</p>
    <p class="rc-now"><b>${rcEsc(c.v)}</b> <span>${rcEsc(rcM(rs.level_m * 1000))} m, measured ${rcEsc(rcWhen(t))}<span data-rc-age></span></span></p>
    <p class="chips rc-views" role="group" aria-label="How far back">${RC_VIEWS.map(([k, w]) => `<button type="button" class="chip${k === RC_DEFAULT ? ' on' : ''}" data-rc="${k}" aria-pressed="${k === RC_DEFAULT}">${w}</button>`).join('')}</p>
    <div class="rc-chart" id="rc-chart"></div>
    <p class="meta rc-said" id="rc-said"></p>
    ${aheadLines(s)}
  </section></div>`;
}
// RIVER-LEVEL-AHEAD's lines, in the words Ethan picked by the switch's letter (outing.js, levelAhead), each tagged an
// estimate. Nothing when the build put no forecast on the page.
function aheadLines(s) {
  const rs = s.river_state, f = typeof levelAhead === 'function' ? levelAhead : null;
  if (!f || rs.water === 'lake' || s.kind === 'lake') return '';
  const rows = rcAhead(rs).map(a => f(rs, a.day, rcUk(Date.parse(`${a.day}T12:00:00Z`), { weekday: 'short', day: 'numeric', month: 'short' }))).filter(Boolean);
  return rows.length ? `<ul class="rc-ahead" aria-label="Forecast">${rows.map(w => `<li><span class="tag">Estimate</span> ${rcEsc(w)}</li>`).join('')}</ul>` : '';
}

// The chart for one span, as SVG markup `w` pixels wide.
function chartSvg(doc, rs, hours, nowMs, w) {
  const h = w < 480 ? 180 : 220, padL = 44, padR = 12, padT = 12, padB = 26;
  const pts = rcWindow(rcPoints(doc), hours, nowMs), sum = rcSummary(pts);
  if (!sum) return { svg: '', said: 'No readings from this gauge in this span.' };
  const ahead = hours >= 168 ? rcAhead(rs) : [];
  const t0 = nowMs - hours * 36e5, t1 = ahead.length ? Math.max(...ahead.map(a => a.to)) : nowMs;
  const rng = doc.range && doc.range.high_m > doc.range.low_m ? doc.range : null;
  const vals = [sum.lo.mm, sum.hi.mm, ...ahead.map(a => a.level_m * 1000), ...(rng ? [rng.low_m * 1000, rng.high_m * 1000] : [])];
  let lo = Math.min(...vals), hi = Math.max(...vals); const pad = Math.max((hi - lo) * 0.08, 20); lo -= pad; hi += pad;
  const x = t => padL + (t - t0) / (t1 - t0) * (w - padL - padR), y = mm => padT + (hi - mm) / (hi - lo) * (h - padT - padB);
  const out = [];
  if (rng) out.push(`<rect class="rc-band" x="${padL}" y="${y(rng.high_m * 1000).toFixed(1)}" width="${(w - padL - padR).toFixed(1)}" height="${(y(rng.low_m * 1000) - y(rng.high_m * 1000)).toFixed(1)}"/>`);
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
    out.push(`<line class="rc-nowline" x1="${x(nowMs).toFixed(1)}" x2="${x(nowMs).toFixed(1)}" y1="${padT}" y2="${h - padB}"/><text class="rc-ax rc-fc" x="${(x(nowMs) + 4).toFixed(1)}" y="${padT + 10}">Forecast</text>`);
    for (const a of ahead) out.push(`<line class="rc-ahead-bar" x1="${(x(a.from) + 3).toFixed(1)}" x2="${(x(a.to) - 3).toFixed(1)}" y1="${y(a.level_m * 1000).toFixed(1)}" y2="${y(a.level_m * 1000).toFixed(1)}"/>`);
  }
  const span = hours >= 168 ? '7 days' : `${hours} hours`;
  const gaps = sum.gaps ? ` ${sum.gaps === 1 ? 'One gap' : `${sum.gaps} gaps`} where the gauge sent no reading.` : '';
  const said = `Last ${span}: from ${rcM(sum.first.mm)} m to ${rcM(sum.last.mm)} m. Highest ${rcM(sum.hi.mm)} m (${rcWhen(sum.hi.t)}), lowest ${rcM(sum.lo.mm)} m (${rcWhen(sum.lo.t)}).${gaps}`;
  const band = rng ? ` Shaded: usual range ${rng.low_m.toFixed(2)} to ${rng.high_m.toFixed(2)} m (${rng.from}).` : '';
  const fc = ahead.length ? ' Dashed bars after the dotted line: forecast day means, not readings.' : '';
  const src = doc.source === 'SEPA' ? 'Readings: SEPA, Open Government Licence.' : 'Readings: Environment Agency, Open Government Licence.';
  return { svg: `<svg class="rc-svg" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" role="img" aria-label="${rcEsc(said)}">${out.join('')}</svg>`,
    said: `${said}${band}${fc} ${src}` };
}

// Fill the chart once the place is drawn: the gauge's file is asked for when the section comes near the screen.
let rcDoc = null, rcKey = null, rcView = RC_DEFAULT, rcObs = null, rcAge = null, rcTimer = null;
function mount(root, s, nowFn) {
  const sec = root && root.querySelector && root.querySelector('#rc');
  if (rcObs) { rcObs.disconnect(); rcObs = null; }
  rcAge = null;
  if (!sec || !s || !s.river_state) return;
  const rs = s.river_state, key = rs.history, box = sec.querySelector('#rc-chart'), said = sec.querySelector('#rc-said');
  const draw = () => {
    if (!rcDoc || rcKey !== key) return;
    const w = Math.max(280, Math.round(box.clientWidth || 320));
    const c = chartSvg(rcDoc, rs, Number(rcView), nowFn(), w);
    box.innerHTML = c.svg; said.textContent = c.said;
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
      .catch(() => { if (document.contains(sec)) { box.innerHTML = ''; said.textContent = 'The readings could not be loaded.'; } });
    if ('IntersectionObserver' in window) {
      const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { io.disconnect(); go(); } }, { rootMargin: '100% 0px' });
      io.observe(sec);
    } else go();
  }
  if ('ResizeObserver' in window) { let last = box.clientWidth; rcObs = new ResizeObserver(() => { if (box.clientWidth !== last) { last = box.clientWidth; draw(); } }); rcObs.observe(box); }
}

const api = { slot, mount, chartSvg, aheadLines, rcPoints, rcWindow, rcRuns, rcSummary, rcAhead, rcPath, rcTicks, rcWanted, RC_VIEWS };
if (typeof window !== 'undefined') window.RiverChart = api;
if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
