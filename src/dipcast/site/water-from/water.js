// "Where your water comes from" (docs/WATER-FROM-2026-12.md): the land that drains to one place, and one past storm.
// Data: data/<id>.v1.json and data/<id>.webp, written by scripts/make_water_from.py. "Now" comes from the site's own
// data/upstream/<id>.json, which the build already writes.
//
// Measured and reported things only. Nothing here moves down a river and nothing says when water reaches the place:
// the held-out test of arrival times failed (docs/UPSTREAM-1-TEST-2026-12.md).
(function () {
'use strict';
const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const uk = (ms, o) => new Date(ms).toLocaleString('en-GB', { timeZone: 'Europe/London', ...o });
const day = ms => uk(ms, { weekday: 'short', day: 'numeric', month: 'short' }).replace(',', '');
const when = ms => `${day(ms)}, ${uk(ms, { hour: '2-digit', minute: '2-digit' })}`;
const num = n => Math.round(n).toLocaleString('en-GB');

// ------------------------------------------------------------------ what the record says at an hour of the storm

// An overflow at hour h: 'on' while its company's feed reported a discharge; 'blind' when nothing can be said
// (no feed, monitor offline, or a spill whose end is not known); 'quiet' when the feed ran and reported none.
function stateAt(o, h) {
  const m = h * 60;
  if (o.spills.some(s => m >= s.a && m <= s.b)) return 'on';
  if (!o.feed || o.offline.some(([a, b]) => m >= a && m <= b)) return 'blind';
  if (o.spills.some(s => m > s.b && (s.open || (s.maybe !== undefined && m < s.maybe)))) return 'blind';
  return 'quiet';
}
// No usable record for the whole window, and no spill reported in it.
const blind = (o, hours) => !o.spills.length && (!o.feed || o.offline.some(([a, b]) => a <= 0 && b >= hours * 60));
function counts(doc) {
  const known = doc.overflows.filter(o => !blind(o, doc.storm.hours));
  return { all: doc.overflows.length, known: known.length, spilled: doc.overflows.filter(o => o.spills.length).length };
}
const rainAt = (doc, h) => {
  if (h < 1) return 0;
  const v = doc.storm.rain.map(r => r.mm[h - 1]).filter(x => x !== null && x !== undefined);
  return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
};
const meanRain = doc => (doc.storm.rain.length ? doc.storm.rain.reduce((a, r) => a + r.total, 0) / doc.storm.rain.length : null);
const spillingAt = (doc, h) => doc.overflows.filter(o => stateAt(o, h) === 'on').length;
const ownGauge = doc => doc.storm.gauges.find(g => g.own) || doc.storm.gauges[0];
const lastSeen = (vals, h) => { for (let i = h; i >= Math.max(0, h - 2); i--) if (vals[i] !== null) return vals[i]; return null; };
// Where a level sits in its gauge's own usual range, 0 at the bottom and 1 at the top; above 1 is above usual.
const inRange = (g, v) => (v === null || g.low === null || g.high === null ? null : (v - g.low) / (g.high - g.low));

// The place's own name without its river: "Wharfe at Cromwheel, Ilkley" -> "Cromwheel, Ilkley". The marker takes it:
// "You swim here" would be wrong at a water where swimming is advised against.
const shortName = n => n.replace(/^.+? at /, '');
// A live state said with its time: "Now" only while the site's last read is under three hours old.
const asOf = (ms, nowMs) => (nowMs - ms < 3 * 36e5 ? 'Now' : when(ms));

const pure = { shortName, asOf, stateAt, blind, counts, rainAt, meanRain, spillingAt, inRange, lastSeen };
if (typeof module !== 'undefined') { module.exports = pure; return; }

// ------------------------------------------------------------------ the page

const main = document.getElementById('main');
const params = new URLSearchParams(location.search);
const id = (params.get('place') || 'bw-uke4100-08901').replace(/[^A-Za-z0-9_-]/g, '');

function mapSvg(doc) {
  const [px, py] = doc.place.xy, ring = [];
  for (let i = 0; i < doc.land.length; i += 2) ring.push(`${doc.land[i]},${doc.land[i + 1]}`);
  const rivers = [...doc.rivers].sort((a, b) => a.w - b.w).map(r => {
    const p = []; for (let i = 0; i < r.p.length; i += 2) p.push(`${r.p[i]},${r.p[i + 1]}`);
    return `<polyline points="${p.join(' ')}" stroke-width="${[1.4, 2.4, 3.8, 5.6, 7.5][r.w - 1]}"/>`;
  }).join('');
  const names = doc.storm.gauges.filter(g => /Wharfe|^$/.test(g.river) || !g.river)
    .filter(g => Math.hypot(g.xy[0] - px, g.xy[1] - py) > 110).filter(g => !/Addingham|Netherside/.test(g.name));
  const label = (xy, text, dy = 8) => `<text class="label" x="${xy[0] > doc.frame.w * 0.65 ? xy[0] - 22 : xy[0] + 22}" y="${xy[1] + dy}" text-anchor="${xy[0] > doc.frame.w * 0.65 ? 'end' : 'start'}">${esc(text)}</text>`;
  return `<svg viewBox="0 0 ${doc.frame.w} ${doc.frame.h}" role="img" aria-label="${esc(`Map of the ${num(doc.area_km2)} square kilometres that drain to ${doc.place.name}, with rivers, ${doc.overflows.length} storm overflows, ${doc.storm.gauges.length} river level gauges and ${doc.storm.rain.length} rain gauges.`)}">
    <polygon class="land" points="${ring.join(' ')}"/>
    <g class="rivers">${rivers}</g>
    <g class="drop">${doc.storm.rain.map(r => `<circle cx="${r.xy[0]}" cy="${r.xy[1]}" r="0"/>`).join('')}</g>
    <g class="gauge">${doc.storm.gauges.map(g => `<g transform="translate(${g.xy[0] - 7} ${g.xy[1] - 40})"><rect class="tube" width="14" height="40" rx="3"/><rect class="fill" x="2" width="10" y="38" height="0"/><line x1="-3" x2="17" y1="8" y2="8"/></g>`).join('')}</g>
    <g class="ov">${doc.overflows.map(o => `<circle class="halo" cx="${o.xy[0]}" cy="${o.xy[1]}" r="0"/><circle class="dot" cx="${o.xy[0]}" cy="${o.xy[1]}" r="9"/>`).join('')}</g>
    ${names.map(g => label(g.xy, g.name, -12)).join('')}
    <g class="here"><circle cx="${px}" cy="${py}" r="14"/></g>
    ${label(doc.place.xy, shortName(doc.place.name), 34)}
  </svg>`;
}

function chart(doc) {
  const n = doc.storm.hours, W = n * 10, H = 150, g = ownGauge(doc);
  const lv = g.m.filter(v => v !== null), top = Math.max(g.high ?? 0, ...lv) * 1.06;
  const ly = v => (H - 4 - (v / top) * 96).toFixed(1);
  const pts = g.m.map((v, i) => (v === null ? null : `${i * 10},${ly(v)}`)).filter(Boolean).join(' ');
  const mm = Array.from({ length: n }, (_, i) => rainAt(doc, i + 1) || 0), mmTop = Math.max(2, ...mm);
  const spills = Array.from({ length: n + 1 }, (_, i) => spillingAt(doc, i)), sTop = Math.max(1, ...spills);
  const area = `0,${H} ${spills.map((s, i) => `${i * 10},${(H - (s / sTop) * 56).toFixed(1)}`).join(' ')} ${W},${H}`;
  return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
    ${mm.map((v, i) => (v ? `<rect x="${i * 10 + 1}" y="0" width="8" height="${((v / mmTop) * 38).toFixed(1)}" fill="var(--rain)"/>` : '')).join('')}
    <polygon points="${area}" fill="var(--spill)" opacity=".5"/>
    ${g.high === null ? '' : `<line x1="0" x2="${W}" y1="${ly(g.high)}" y2="${ly(g.high)}" stroke="#ffd36b" stroke-dasharray="5 6" vector-effect="non-scaling-stroke"/>`}
    <polyline points="${pts}" fill="none" stroke="var(--water)" stroke-width="3" vector-effect="non-scaling-stroke"/>
    <line id="cursor" y1="0" y2="${H}" x1="0" x2="0" stroke="#fff" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`;
}

// The advice the place's own page carries: each reviewed official or local notice, and the Poor rating's line, in the
// same words (eatoday.js, eaTodayAdvice; levels.js, poorAdvice). doc.spot is written in by the build (build_site.py).
function adviceHtml(spot) {
  if (!spot) return '';
  const link = (href, text) => (/^https:\/\/[^\s"<>]+$/.test(href || '') ? ` <a href="${esc(href)}">${esc(text)}</a>` : '');
  const lines = eaTodayAdvice(spot).map(o => `<li>${esc(o.line)}${link(o.link, `${o.publisher} page`)} <small>${esc(eaTodayChecked(o))}</small></li>`);
  const c = spot.classification;
  if (c && String(c.class).toLowerCase() === 'poor') lines.push(`<li><b>Rated poor</b> for ${esc(c.year)} by the Environment Agency. ${esc(poorAdvice(today()))}${link(c.url, 'Its Environment Agency page')}</li>`);
  return lines.length ? `<ul class="advice">${lines.join('')}</ul>` : '';
}

function render(doc) {
  const s = doc.storm, t0 = Date.parse(s.from), c = counts(doc), g = ownGauge(doc), rain = meanRain(doc);
  const lv = g.m.filter(v => v !== null), lo = Math.min(...lv), hi = Math.max(...lv);
  const span = `${uk(t0, { day: 'numeric' })} to ${uk(t0 + (s.hours - 1) * 36e5, { day: 'numeric', month: 'long' })}`;
  const totals = s.rain.map(r => r.total), water = rain === null ? null : (rain * doc.area_km2) / 1000;   // million m3
  const big = doc.overflows.filter(o => o.hours_a_year > 0).sort((a, b) => b.hours_a_year - a.hours_a_year).slice(0, 5);
  const days = Array.from({ length: s.hours / 24 }, (_, i) => `<span>${esc(uk(t0 + i * 864e5, { weekday: 'short', day: 'numeric' }))}</span>`).join('');
  main.innerHTML = `
    <div class="top"><a href="../spot/${esc(doc.place.id)}/">&#8249; Today's forecast</a><a href="../">SwimSignal</a></div>
    <h1>Where your water comes from</h1>
    <p class="where">${esc(doc.place.name)}</p>
    ${adviceHtml(doc.spot)}
    <p class="answer">The land inside the white line drains towards this spot: <b>${num(doc.area_km2)}&nbsp;km²</b> of hills with <b>${c.all} storm overflows</b>. Some rain there evaporates or stays in the ground, so not all of it gets here.</p>
    <p class="clock" id="clock"></p>
    <div class="map"><img src="data/${esc(id)}.webp" alt="" width="${doc.frame.w}" height="${doc.frame.h}">${mapSvg(doc)}</div>
    <div class="ctl"><button class="play" type="button" aria-label="Play the storm"><svg viewBox="0 0 24 24" aria-hidden="true"><path class="go" d="M8 5v14l11-7z"/><path class="stop" d="M7 5h4v14H7zM13 5h4v14h-4z"/></svg></button>
      <p><b>Play the storm of ${esc(span)}</b><span>Or drag across the chart below</span></p></div>
    <div class="chart">${chart(doc)}<input type="range" min="0" max="${s.hours}" step="1" value="0" aria-label="Hour of the storm"></div>
    <p class="days">${days}</p>
    <dl class="now"><div><dt>Rain in the last hour</dt><dd id="v-rain"></dd></div><div><dt>River at ${esc(g.name)}</dt><dd id="v-level"></dd></div><div><dt>Overflows reporting a spill</dt><dd id="v-spill"></dd></div></dl>
    <p class="note">A storm overflow is a pipe that releases sewage and rainwater when sewers fill. On the map, blue circles are rain, tall markers are river levels and orange dots are overflows reporting a spill. On the chart, blue bars are rain, the line is the river at ${esc(g.name)}, the dashed yellow line is the top of its usual range, and orange is how many overflows were spilling.</p>
    <h2>What the storm did</h2>
    <ul class="story">
      ${rain === null ? '' : `<li>The ${s.rain.length} rain gauges in and beside this area caught <b>${num(Math.min(...totals))} to ${num(Math.max(...totals))} mm</b> in ${s.hours / 24} days. If they are typical of the whole area, about <b>${num(water)} million tonnes</b> of water fell on it.</li>`}
      <li>The river at ${esc(g.name)} went from <b>${lo.toFixed(2)} m to ${hi.toFixed(2)} m</b>${g.high !== null && hi > g.high ? `, above the top of its usual range (${g.high.toFixed(2)} m)` : ''}.</li>
      <li><b>${c.spilled} of the ${c.known} overflows</b> with a usable record reported a spill.${c.all > c.known ? ` ${c.all - c.known} more sent no usable record, which does not mean they were quiet.` : ''}</li>
    </ul>
    <h2>The ones that run longest</h2>
    <p class="note">Hours each overflow above you discharged in 2025, from the water company's yearly return. A long total is not a measure of how much reached your spot.</p>
    <ol class="big">${big.map(o => `<li><b>${esc(o.name)}</b><span class="h">${num(o.hours_a_year)} h</span><small>${o.km < 0.95 ? 'Under 1 km' : `${num(o.km)} km`} upstream</small><small class="h" data-live="${esc(o.id)}"></small><span class="bar"><i style="width:${((o.hours_a_year / big[0].hours_a_year) * 100).toFixed(1)}%"></i></span></li>`).join('')}</ol>
    <p id="live" class="note" aria-live="polite"></p>
    <a class="cta" href="../spot/${esc(doc.place.id)}/">See today's forecast for this spot</a>
    <p class="note"><b>What this does not tell you.</b> It does not say when rain or sewage from up here reaches your spot, or whether it does. We tested arrival times against past records and they failed. A river with no spill reported can still carry pollution from farms, roads and wildlife.</p>
    <details><summary>How this was made, and sources</summary>
      <p>The line is worked out from a height map (Copernicus DEM, 30 m, resampled to 50 m): each square drains to its lowest way out, and the line holds every square that ends at this spot. Mapped rivers are cut 10 m into the height map first, so flat ground does not send water the wrong way. Checked against the official area for the river gauge at Ilkley, 443 km²: the same method gives 448 km² there. It follows the surface, so drains, pumping and water moved between valleys are not in it.</p>
      <p>River and rain readings: Environment Agency real-time data (Beta), Open Government Licence v3.0. Readings are taken on the hour; some are unchecked. Spills: the water company's live feed as SwimSignal read it, through the National Storm Overflow Hub, CC BY 4.0. A spill that began and ended between two readings can be missed. Yearly hours: company Event Duration Monitoring returns, OGL v3.0. Rivers: Contains OS data © Crown copyright and database right 2026. Heights and drainage line produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA; all rights reserved. The organisations in charge of the Copernicus programme accept no liability for any use of it.</p>
    </details>`;

  const input = main.querySelector('input'), play = main.querySelector('.play'), dots = [...main.querySelectorAll('.ov .dot')],
    halos = [...main.querySelectorAll('.ov .halo')], drops = [...main.querySelectorAll('.drop circle')], fills = [...main.querySelectorAll('.gauge .fill')],
    cursor = main.querySelector('#cursor'), clock = main.querySelector('#clock');
  let h = 0, timer = 0;
  function set(to) {
    h = Math.max(0, Math.min(s.hours, to)); input.value = h;
    const ms = t0 + h * 36e5, mm = rainAt(doc, h), v = lastSeen(g.m, h);
    clock.innerHTML = `<span>Replay of a past storm</span> ${esc(when(ms))}`;
    input.setAttribute('aria-valuetext', when(ms));
    cursor.setAttribute('x1', h * 10); cursor.setAttribute('x2', h * 10);
    doc.overflows.forEach((o, i) => { const st = stateAt(o, h); dots[i].setAttribute('class', `dot ${st}`); dots[i].setAttribute('r', st === 'on' ? 13 : 9); if (st === 'on') dots[i].parentNode.append(dots[i]); halos[i].setAttribute('r', st === 'on' ? 28 : 0); });
    s.rain.forEach((r, i) => { const x = h ? r.mm[h - 1] : 0; drops[i].setAttribute('r', x ? (14 + 17 * Math.sqrt(x)).toFixed(0) : 0); });
    s.gauges.forEach((q, i) => { const f = inRange(q, lastSeen(q.m, h)), tall = f === null ? 0 : Math.max(0.04, Math.min(1.2, f)) * 30; fills[i].setAttribute('y', 38 - tall); fills[i].setAttribute('height', tall); });
    main.querySelector('#v-rain').textContent = mm === null ? 'No reading' : `${mm.toFixed(1)} mm`;
    main.querySelector('#v-level').textContent = v === null ? 'No reading' : `${v.toFixed(2)} m`;
    main.querySelector('#v-spill').textContent = `${spillingAt(doc, h)} of ${c.all}`;
  }
  function stop() { clearInterval(timer); timer = 0; play.classList.remove('on'); play.setAttribute('aria-label', 'Play the storm'); }
  play.addEventListener('click', () => {
    if (timer) return stop();
    if (h >= s.hours) set(0);
    play.classList.add('on'); play.setAttribute('aria-label', 'Pause');
    const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
    timer = setInterval(() => { set(h + (calm ? 6 : 1)); if (h >= s.hours) stop(); }, calm ? 1200 : 180);
  });
  input.addEventListener('input', () => { stop(); set(+input.value); });
  // Opens on the hour with most overflows spilling, so the first screen shows what the storm was.
  const counted = Array.from({ length: s.hours + 1 }, (_, i) => spillingAt(doc, i));
  set(params.has('h') ? +params.get('h') : counted.indexOf(Math.max(...counted)));
  live(doc);
}

// "Now": what each overflow above the place was doing at the site's last read, from the file the build already writes.
function live(doc) {
  fetch(`../data/upstream/${id}.json`).then(r => (r.ok ? r.json() : null)).then(d => {
    if (!d) return;
    const by = new Map(d.overflows.map(o => [o.site_id, o]));
    const at = Date.parse(d.generated_at), said = asOf(at, Date.now());
    const known = d.overflows.filter(o => o.data_state === 'live'), on = known.filter(o => o.status === 1);
    main.querySelectorAll('[data-live]').forEach(el => { const o = by.get(el.dataset.live); el.textContent = `${said}: ${!o || o.data_state !== 'live' ? 'no live record' : o.status === 1 ? 'spilling' : 'not spilling'}`; });
    main.querySelector('#live').textContent = `At the last read, ${when(at)}: ${on.length} of the ${known.length} overflows with a live record ${on.length === 1 ? 'was' : 'were'} reporting a spill.`;
  }).catch(() => {});
}

fetch(`data/${id}.v1.json`).then(r => { if (!r.ok) throw new Error(); return r.json(); }).then(render)
  .catch(() => { main.innerHTML = '<p class="note">There is no map for this place yet. <a href="../">Back to SwimSignal</a></p>'; });
})();
