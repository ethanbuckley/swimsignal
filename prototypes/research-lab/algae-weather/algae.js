// Research Lab exhibit 9, warm weeks and algae. Every figure is read from reads.json (scripts/lab_algae_weather.py, made
// from the frozen ALGAE-WEATHER model and its committed results); nothing is typed here. Fit summers are labelled fitted.
(() => {
  'use strict';
  const $ = id => document.getElementById(id), esc = LAB.esc;
  const n3 = v => Number(v).toFixed(3), n4 = v => Number(v).toFixed(4), pct = v => Math.round(100 * v) + '%';
  const pct1 = v => (100 * v).toFixed(1) + '%', sgn = (v, f = n4) => (v > 0 ? '+' : v < 0 ? '−' : '') + f(Math.abs(v));
  const int = v => Number(v).toLocaleString('en-GB');
  const SAW = ['none', 'a trace', 'some', 'objectionable'];
  const COL = { model: 'var(--brand)', ref: 'var(--ink)', dev: 'var(--faint)', bad: 'var(--pick)' };
  const MODELS = [['R1', "The month and the lake's usual rate"], ['R2', '… and the last check: what a swimmer can already see'],
    ['W1', "The month, the lake's usual rate and the week's weather"], ['W', '… and the last check: the model tested here']];
  const NEAR = 0.002;   // a lake's gain this close to 0 is called near zero, not helped or worse
  let D = null, cur = { lake: 0, season: null };

  const fmtDay = d => new Date(d + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });

  function front() {
    const r = D.read, w = D.weights.tmax, odds = Math.exp(w.per_sd) - 1, wbs = new Set(D.lakes.map(l => l.water_body)).size;
    LAB.answer($('front-answer'),
      `A little, and nearly all of it is temperature. On two summers it never saw, adding the week's weather to the month, the lake's usual rate and the last check brought the chances closer to what the sampler found, by more than the bar set beforehand. `
      + `In the model, a week ${w.sd.toFixed(1)} °C warmer on average raises the odds of algae being seen by about ${Math.round(100 * odds)}%.`,
      `${int(r.rows)} checks in ${D.read_seasons.join(' and ')} at ${D.lakes.length} lake bathing waters on ${wbs} lakes; algae seen at ${int(r.events)} (${pct1(r.rate)}). `
      + `Score (Brier, lower is better): ${n4(r.brier.R2)} without the weather, ${n4(r.brier.W)} with it. Gain ${n4(r.gain)} (${n4(r.ci95[0])} to ${n4(r.ci95[1])}); the bar was ${n4(r.B)} with the interval above 0. `
      + `Better in each summer: ${Object.entries(r.by_season).map(([s, v]) => `${s} ${sgn(v)}`).join(', ')}. Mean chance ${pct1(r.mean_pred.W)} against ${pct1(r.rate)} seen. Verdict: ${esc(r.verdict)}.`);
    $('attrib').textContent = D.credit;
  }

  // ------------------------------------------------------------------ a lake's summers
  function rowsOf(li, season) {
    const c = D.checks, out = [];
    for (let i = 0; i < c.date.length; i++) if (c.lake[i] === li && (!season || +c.date[i].slice(0, 4) === season)) out.push(i);
    return out;
  }
  const seasonsOf = li => [...new Set(rowsOf(li, null).map(i => +D.checks.date[i].slice(0, 4)))].sort();

  function chart(idx, season) {
    const c = D.checks, el = $('chart');
    const W = Math.max(300, Math.round(el.clientWidth || 640)), narrow = W < 520;
    const L = narrow ? 34 : 44, R = 10, T = 26, H1 = narrow ? 170 : 210, G = 42, H2 = 52, B = 22, H = T + H1 + G + H2 + B;
    const t0 = Date.UTC(season, 4, 1), t1 = Date.UTC(season, 8, 30), span = t1 - t0;
    const x = d => L + (Date.parse(d + 'T00:00:00Z') - t0) / span * (W - L - R);
    const y = p => T + (1 - p) * H1, top2 = T + H1 + G, ty = v => top2 + H2 - Math.max(0, Math.min(30, v)) / 30 * H2;
    let g = '';
    for (const p of [0, 0.25, 0.5, 0.75, 1]) g += `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(p)}" y2="${y(p)}"/><text x="${L - 6}" y="${y(p) + 4}" text-anchor="end">${pct(p)}</text>`;
    g += `<text class="lane" x="0" y="${T - 14}">Chance of algae being seen</text>`;
    for (const v of [0, 15, 30]) g += `<line class="grid" x1="${L}" x2="${W - R}" y1="${ty(v)}" y2="${ty(v)}"/><text x="${L - 6}" y="${ty(v) + 4}" text-anchor="end">${v}°</text>`;
    g += `<text class="lane" x="0" y="${top2 - 16}">The week before: average daily high</text>`;
    for (let m = 4; m <= 8; m++) {
      const d = `${season}-${String(m + 1).padStart(2, '0')}-01`, xm = x(d);
      g += `<line class="grid" x1="${xm}" x2="${xm}" y1="${T}" y2="${top2 + H2}"/><text x="${xm + 3}" y="${H - 6}">${fmtDay(d).split(' ')[1]}</text>`;
    }
    for (const i of idx) {
      const xi = x(c.date[i]);
      g += `<rect class="warm" x="${(xi - 3).toFixed(1)}" width="6" y="${ty(c.tmax[i]).toFixed(1)}" height="${(top2 + H2 - ty(c.tmax[i])).toFixed(1)}"/>`;
    }
    for (const i of idx) {
      const xi = x(c.date[i]).toFixed(1), yw = y(c.with_weather[i]).toFixed(1), yr = y(c.without_weather[i]).toFixed(1), lv = c.level[i];
      const tip = `${fmtDay(c.date[i])}: the sampler saw ${SAW[lv]}. Chance ${pct(c.with_weather[i])} with the weather, ${pct(c.without_weather[i])} without. `
        + `The week before: average high ${c.tmax[i]} °C, wind ${c.wind[i]} m/s, sunshine ${c.sun[i]} MJ/m² a day.`;
      g += `<g><title>${esc(tip)}</title><line class="link" x1="${xi}" x2="${xi}" y1="${yr}" y2="${yw}"/>`
        + `<line class="tick" x1="${+xi - 5}" x2="${+xi + 5}" y1="${yr}" y2="${yr}"/>`
        + `<circle class="${lv === 3 ? 'obj' : lv ? 'seen' : 'none'}" cx="${xi}" cy="${yw}" r="${narrow ? 4.5 : 5.5}"/></g>`;
    }
    el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`Each check in ${season}: the model's chance with and without the week's weather, what the sampler saw, and the week's average daily high. The same figures are in the table below.`)}">${g}</svg>`;
  }

  function table(idx) {
    const c = D.checks;
    $('table').innerHTML = `<div class="scroll"><table><thead><tr><th>Date</th><th>The sampler saw</th><th>Chance with the weather</th><th>Without</th><th>Week's high, °C</th><th>Wind, m/s</th><th>Sunshine, MJ/m²</th></tr></thead><tbody>`
      + idx.map(i => `<tr><td>${fmtDay(c.date[i])}</td><td>${SAW[c.level[i]]}</td><td>${pct(c.with_weather[i])}</td><td>${pct(c.without_weather[i])}</td><td>${c.tmax[i]}</td><td>${c.wind[i]}</td><td>${c.sun[i]}</td></tr>`).join('')
      + `</tbody></table></div>`;
  }

  function show(li, season, note = '') {
    const seasons = seasonsOf(li);
    if (!seasons.includes(season)) season = seasons[seasons.length - 1];
    cur = { lake: li, season };
    const lake = D.lakes[li], idx = rowsOf(li, season), c = D.checks;
    $('lake').value = String(li);
    $('seasons').innerHTML = seasons.map(s => `<button type="button" data-s="${s}" aria-pressed="${s === season}">${s}</button>`).join('');
    const fitted = D.fit_seasons.includes(season);
    $('season-status').innerHTML = (note ? `${esc(note)} ` : '') + (fitted
      ? `<b>${season} is a summer the model was fitted on.</b> These chances come from a model that saw these checks.`
      : `<b>${season} is a summer the model never saw.</b> These chances come from the frozen model, read once.`);
    chart(idx, season);
    table(idx);
    const seen = idx.filter(i => c.level[i] >= 1).length;
    const closer = idx.filter(i => Math.abs(c.with_weather[i] - (c.level[i] >= 1)) < Math.abs(c.without_weather[i] - (c.level[i] >= 1))).length;
    $('lake-summary').innerHTML = `${esc(lake.name)}, ${season}: ${idx.length} check${idx.length === 1 ? '' : 's'}, algae seen at ${seen}. `
      + `With the week's weather the chance moved towards what the sampler found at ${closer} of them. Algae is seen at ${pct(lake.own_rate)} of this lake's checks in the fitted summers. `
      + (lake.spot ? `<a href="${esc(LAB.spotURL(lake.spot))}">Today's forecast for ${esc(lake.name)}</a>` : '');
    const h = new URLSearchParams(location.hash.slice(1));   // keep section 3's place (space.js)
    h.set('lake', lake.id);
    h.set('season', season);
    history.replaceState(null, '', `#${h}`);
  }

  function pickers() {
    $('lake').innerHTML = D.lakes.map((l, i) => `<option value="${i}">${esc(l.name)}</option>`).join('');
    $('lake').onchange = e => show(+e.target.value, cur.season);
    $('seasons').onclick = e => { const b = e.target.closest('button[data-s]'); if (b) show(cur.lake, +b.dataset.s); };
    const h = new URLSearchParams(location.hash.slice(1)), want = h.get('lake');
    let li = D.lakes.findIndex(l => l.id === want || l.spot === want), note = '';
    if (li < 0) {
      li = Math.max(0, D.lakes.reduce((b, l, i) => (D.read.by_water_body[l.water_body] ?? -1) > (D.read.by_water_body[D.lakes[b].water_body] ?? -1) ? i : b, 0));
      if (want) note = `This page has no lake "${want}", so ${D.lakes[li].name} is shown.`;
    }
    show(li, +h.get('season') || null, note);
    if (want && !note) {
      const mine = D.checks.lake.map((l, i) => (l === li ? i : -1)).filter(i => i >= 0), seen = mine.filter(i => D.checks.level[i] >= 1).length;
      LAB.atPlace({ id: D.lakes[li].spot, name: D.lakes[li].name, title: 'How often has algae been seen here?', sections: ['s-lake'],
        say: `The Environment Agency's sampler saw algae on ${seen} of ${mine.length} visits since 2020.`,
        limit: 'What the sampler saw on the day, not a test for toxins. Our weather model for algae is not used in any forecast.' });
    }
    let t;
    addEventListener('resize', () => { clearTimeout(t); t = setTimeout(() => chart(rowsOf(cur.lake, cur.season), cur.season), 150); });
  }

  // ------------------------------------------------------------------ the test, and which part of the weather
  function test() {
    const r = D.read;
    $('test').innerHTML = '<div class="fnote"></div>';   // LAB.dots sizes its charts from a note's width
    const by = Object.entries(r.by_water_body).sort((a, b) => b[1] - a[1]);
    const lo = Math.min(...by.map(e => e[1])), hi = Math.max(...by.map(e => e[1]));
    $('test').innerHTML = `
      <div class="fnote"><span class="tag">Note 1 · four models, ${D.read_seasons.join(' and ')}, read once</span>
        <p class="fig">${n4(r.gain)} <small>the weather's gain; the bar was ${n4(r.B)}</small></p>
        <table class="aw-tbl"><thead><tr><th>Knows</th><th>Brier</th><th>AUC</th><th>Mean chance</th></tr></thead><tbody>
        ${MODELS.map(([k, label]) => `<tr${k === 'W' ? ' class="strong"' : ''}><td>${label}</td><td>${n4(r.brier[k])}</td><td>${n3(r.auc[k])}</td><td>${pct1(r.mean_pred[k])}</td></tr>`).join('')}
        </tbody></table>
        <p>Brier is the average squared gap between the chance and what happened (1 if algae was seen, 0 if not): lower is better. AUC is how well the chances put checks with algae above checks without: 1 is perfect, 0.5 is chance. Algae was seen at ${pct1(r.rate)} of these checks.</p>
        <p>The three conditions set beforehand: the gain at least the bar with its interval above 0 (${n4(r.ci95[0])} to ${n4(r.ci95[1])}, ${r.conditions.C1_gain_at_least_B_and_lower_end_above_0 ? 'met' : 'not met'}); a gain in each summer (${r.conditions.C2_gain_above_0_in_each_read_season ? 'met' : 'not met'}); the mean chance close to the rate seen (ratio ${r.calibration_ratio.toFixed(2)}, needed 0.75 to 1.33, ${r.conditions['C3_calibration_ratio_0.75_to_1.33'] ? 'met' : 'not met'}).
          Without the last check, the weather adds more (${n4(r.W1_vs_R1.gain)}): some of what a warm week says, the last check already says.</p></div>
      <div class="fnote"><span class="tag">Note 2 · the gain at each lake, ${D.read_seasons.join(' and ')}</span>
        <p class="fig">${by.filter(e => e[1] >= NEAR).length} of ${by.length} <small>lakes where the weather helped; ${by.filter(e => Math.abs(e[1]) < NEAR).length} near zero, ${by.filter(e => e[1] <= -NEAR).length} worse</small></p>
        ${LAB.dots(by.map(([w, v]) => ({ label: w, v, c: v < 0 ? COL.bad : COL.model })), { min: Math.min(-0.015, lo), max: Math.max(0.03, hi), fmt: v => sgn(v, n3), ref: { v: 0, label: 'no gain' } })}
        <p>Brier without the weather minus Brier with it, at each lake; near zero is within ${NEAR} either way. Lakes share their weather with neighbours (the Hampstead ponds, the Lakeland lakes), so these are not independent.</p></div>`;
  }

  function which() {
    const a = D.after, r = D.read, s = a.gain_with_input_at_fit_mean, w = D.weights;
    const lo = Math.min(...Object.values(a.gain_without_water_body)), hi = Math.max(...Object.values(a.gain_without_water_body));
    $('which').innerHTML = `
      <div class="fnote"><span class="tag">Note 3 · one input held at its usual value</span>
        <p class="fig">${n4(s.tmax)} <small>the gain left without the temperature</small></p>
        ${LAB.dots([
          { label: 'All three inputs', v: r.gain, c: COL.model, strong: true },
          { label: 'Without the temperature', v: s.tmax, c: COL.bad },
          { label: 'Without the wind', v: s.wind, c: COL.model },
          { label: 'Without the sunshine', v: s.sun, c: COL.model },
        ], { min: 0, max: Math.max(0.008, r.gain * 1.3), fmt: n4, ref: { v: r.B, label: 'the bar' } })}
        <p>Each input in turn set to its average over the fitted checks, the model otherwise frozen. Temperature carries the gain. The wind's weight is large (${sgn(w.wind.per_sd, n3)} per ${w.wind.sd.toFixed(2)} m/s) but adds little on these checks; the sunshine's is small (${sgn(w.sun.per_sd, n3)} per ${w.sun.sd.toFixed(1)} MJ/m²).</p></div>
      <div class="fnote"><span class="tag">Note 4 · how much rests on one lake or one weather cell</span>
        <p class="fig">${n4(lo)} to ${n4(hi)} <small>the gain with any one lake left out</small></p>
        <p>${lo >= r.B ? 'Every one of these is above the bar.' : 'Not every one of these is above the bar.'} Resampling the weather cells in place of the lakes, because several lakes share one cell, gives an interval of ${n4(a.ci95_by_cell[0])} to ${n4(a.ci95_by_cell[1])}: still above 0.</p>
        <p>The objectionable checks (${int(a.objectionable.rows)} of them) are put in order no better with the weather (AUC ${n3(a.objectionable.auc.W)}) than without it (${n3(a.objectionable.auc.R2)}).</p>
        <p>These checks were chosen after the read. They change no verdict.</p></div>`;
  }

  fetch('reads.json').then(r => { if (!r.ok) throw new Error(`reads.json ${r.status}`); return r.json(); }).then(d => {
    D = d; front(); pickers(); test(); which();
  }).catch(e => LAB.failed($('front-answer'), e));
})();
