// SwimSignal, "Hours that fit your limits" on a place's page (docs/WEEKEND-2026-12.md). window.PVBest.
// The rule is swimwindow.js; this file only draws it. The limits are the ones set on "Where should I swim this
// weekend?" (localStorage swimsignal.weekend), or that page's defaults. Where the day shown has no fit here, nearby
// places that fit every limit that day are listed, nearest first: never for a low level alone, never one whose advice
// is restricting or unread, and in order of distance.
(function () {
'use strict';
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const noon = d => new Date(`${d}T12:00:00Z`);
const dayWord = (d, today) => (d === today ? 'Today' : noon(d).toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'short', timeZone: 'UTC' }));
const limitsKept = () => { try { return { ...window.PVWindow.DEFAULTS, ...JSON.parse(localStorage.getItem('swimsignal.weekend') || '{}') }; } catch (e) { return { ...window.PVWindow.DEFAULTS }; } };

// "up to moderate risk, wind 15 mph, rain 1 mm"
function limitsSaid(L, beach) {
  const out = [];
  if (!beach && L.level) out.push(`up to ${L.level} risk`);
  if (L.wind) out.push(`wind ${L.wind} mph`);
  if (L.gust) out.push(`gusts ${L.gust} mph`);
  if (L.rain !== null && L.rain !== '') out.push(L.rain === 0 ? 'no rain' : `rain ${L.rain} mm`);
  if (L.air !== null && L.air !== '') out.push(`air at least ${L.air} °C`);
  if (beach && L.waves) out.push(`waves ${L.waves} m`);
  return out.length ? out.join(', ') : 'none';
}

// One day's words. beach: its warnings are not looked at.
function daySaid(d) {
  const W = window.PVWindow, span = d.from ? `${d.from} to ${d.to}` : '';
  if (d.state === 'window') return `<b>${span}.</b> ${esc(cap(W.why(d)))}.`;
  if (d.state === 'none') return `No fit: ${esc(d.outside.join(', '))}.`;
  if (d.state === 'advised') return 'Official advice restricts swimming.';
  if (span && d.missing.length === 1 && d.missing[0] === 'official advice') return `Cannot say. Weather and risk level are within your limits from ${span}, but the official advice was not checked.`;
  if (d.missing.length === 1 && d.missing[0] === 'waves') return 'Cannot say: no wave forecast that far ahead.';
  return `Cannot say: no ${esc(d.missing.filter(m => m !== 'official advice').join(', ') || 'official advice')}.`;
}
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);

// The card's body from a result. o: { today, beach, limits, advice, changeHref }
function body(found, o) {
  const b = found.best;
  const held = !b && !o.beach && o.limits.level && found.days.every(d => d.outside.some(t => t.endsWith('risk level') || t === 'no daylight left') || d.state === 'advised');
  const unlevelled = !b && !o.beach && o.limits.level && found.days.every(d => d.missing.includes('current risk level'));
  if (o.stale && !o.beach && o.advice !== 'restricts') return `<p><b>The pollution forecast here is over eight hours old, so no hours are called a fit.</b></p><p class="meta"><a href="${esc(o.changeHref)}">Your limits</a></p>`;
  const head = b ? `<p class="bw-best"><span class="meta">Calmest fit in the days ahead</span><b>${esc(dayWord(b.date, o.today))}, ${b.from} to ${b.to}</b><span class="meta">Chosen for ${o.beach ? 'the smallest waves, then the lightest wind' : 'the lowest risk level, then the lightest wind'}.</span></p>`
    : held && o.advice !== 'restricts' ? `<p><b>The risk level here is above your limit on every day shown.</b>${o.poor ? ' The bathing water\'s poor rating holds it there.' : ''}</p>`
    : unlevelled && o.advice !== 'restricts' ? '<p><b>This place has no day-by-day risk level, so no hours are called a fit while you limit it.</b></p>'
    : `<p><b>${o.advice === 'restricts' ? (o.beach ? 'No hours are offered: this page carries official advice against bathing. Read it above.' : 'No hours are offered: official advice restricts swimming here.') : o.advice === 'unread' ? 'No hours are called a fit: the official advice here could not be checked.' : 'No hours are called a fit in the days ahead.'}</b></p>`;
  const rows = o.advice === 'restricts' ? '' : `<ul class="bw-days">${found.days.map(d => `<li><span class="bw-day">${esc(dayWord(d.date, o.today))}</span><span>${daySaid(d)}</span></li>`).join('')}</ul>`;
  const note = o.beach && o.advice !== 'restricts' ? '<b>Pollution and warnings are not part of this.</b> Read them on this page before you go.' : o.advice === 'none' ? 'No routine official advice is read for this place.' : '';
  return `${head}${rows}<p class="meta">Your limits: ${esc(limitsSaid(o.limits, o.beach))}. <a href="${esc(o.changeHref)}">Change them</a></p>
    <p class="meta">${note} Daylight hours only, at least two in a row. Not a safety check. The level and weather for a later day often change.</p>`;
}
const shell = inner => `<h2>Hours that fit your limits</h2>${inner}`;
const slot = () => (window.PVWindow ? `<section class="bw" id="best-hours" aria-labelledby="best-h">${shell('<p class="meta">Reading the forecast…</p>').replace('<h2>', '<h2 id="best-h">')}</section>` : '');

// ctx: { P, data, now, day, today, dates, stale, unread(s), link(s, day), loadDoc(id), changeHref }
function placeOf(ctx, s, doc) {
  const o = ctx.P.official(s), tabs = ctx.P.dayTabs(s, ctx.data);
  return window.PVWindow.record({ restricts: !!(o && o.restricts), unread: ctx.unread(s), staleLevels: ctx.stale, dates: ctx.dates,
    levelOn: d => { const t = tabs.find(x => x.date === d); return t ? t.level : null; }, doc });
}

async function mount(app, s, ctx) {
  const el = app.querySelector('#best-hours'); if (!el || !window.PVWindow) return;
  const W = window.PVWindow, L = limitsKept(), place = placeOf(ctx, s, await ctx.loadDoc(s.id)), found = W.find(place, L, ctx.now);
  if (!el.isConnected) return;
  const poor = String((s.classification && s.classification.class) || '').toLowerCase() === 'poor';
  const draw = near => { el.innerHTML = shell(body(found, { today: ctx.today, beach: false, limits: L, advice: place.advice, poor, stale: ctx.stale, changeHref: ctx.changeHref }) + near).replace('<h2>', '<h2 id="best-h">'); };
  // Somewhere else for the day the page shows. Once today's daylight is over, that is tomorrow.
  let at = found.days.findIndex(d => d.date === ctx.day);
  if (at >= 0 && found.days[at].outside.includes('no daylight left')) at += 1;
  const shown = found.days[at];
  if (ctx.stale || !shown || shown.state === 'window') return draw('');
  draw('');
  const others = W.candidates(s, ctx.data.spots);
  if (!others.length) return;
  const docs = await Promise.all(others.map(o => ctx.loadDoc(o.spot.id)));
  if (!el.isConnected) return;
  const fit = W.fitting(others.map((o, i) => ({ ...o, place: placeOf(ctx, o.spot, docs[i]) })), L, ctx.now, shown.date);
  const word = dayWord(shown.date, ctx.today), when = word === 'Today' ? 'today' : `on ${esc(word)}`;
  draw(fit.length ? `<h3>Nearby, within your limits ${when}</h3><ul class="bw-near">${fit.map(o => `<li><a href="${esc(ctx.link(o.spot, shown.date))}">${esc(o.spot.name)}</a><span class="meta">${o.miles < 1.5 ? 'About 1 mile' : `${Math.round(o.miles)} miles`} in a straight line · ${o.day.from} to ${o.day.to} · ${esc(W.why(o.day))}</span></li>`).join('')}</ul>`
    : `<p class="meta">No river or lake within ${W.NEAR_MILES} miles has hours that fit ${when}.</p>`);
}

// ------------------------------------------------------------------ a beach's own page (water/<id>/, a built page)
// Waves from the page's own hours (data-co: today and tomorrow), wind, rain and air from water/hours/<id>.json. Official
// advice against bathing is read as the page shows it (data-advised); pollution is not forecast and not part of this.
const addDays = (d, n) => new Date(noon(d).getTime() + n * 864e5).toISOString().slice(0, 10);
const json = url => fetch(url).then(r => (r.ok ? r.json() : null)).catch(() => null);
const coFrom = html => { const m = String(html).match(/\bdata-co="([^"]*)"/); if (!m) return null;
  try { return JSON.parse(m[1].replace(/&quot;/g, '"').replace(/&#x27;|&#39;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&')); } catch (e) { return null; } };
const NEAR_BEACHES = 6;

async function beach(document) {
  const W = window.PVWindow, waves = document.getElementById('by-the-hour'), slotEl = document.getElementById('today-slot');
  const id = (location.pathname.match(/\/water\/([^/]+)\//) || [])[1];
  if (!W || !waves || !id) return;
  const doc = await json(`water/hours/${id}.json`);
  if (!doc) return;
  const co = JSON.parse(waves.dataset.co), now = Date.now(), today = W.ukParts(now).date, dates = [0, 1, 2, 3, 4].map(n => addDays(today, n));
  const advised = !!(slotEl && 'advised' in slotEl.dataset), L = limitsKept();
  const found = W.find(W.record({ beach: true, restricts: advised, dates, doc, co }), L, now);
  const el = document.createElement('section'); el.className = 'bw'; el.id = 'best-hours'; el.setAttribute('aria-label', 'Hours that fit your limits');
  el.innerHTML = shell(body(found, { today, beach: true, limits: L, advice: advised ? 'restricts' : 'unchecked', changeHref: 'preview/?view=weekend' }));
  waves.after(el);
  let at = 0; if (found.days[0].outside.includes('no daylight left')) at = 1;
  const day = found.days[at];
  if (!advised && day.state === 'window') return;
  const word = dayWord(day.date, today), when = word === 'Today' ? 'today' : `on ${word}`;
  const more = document.createElement('p'); more.innerHTML = `<button type="button" class="bw-check">Look for a nearby beach ${esc(when)}</button>`;
  el.append(more);
  more.firstChild.addEventListener('click', async () => {
    more.innerHTML = '<span class="meta">Reading the nearby beaches…</span>';
    const [index, quick] = await Promise.all([json('water/index.json'), json('water/quick.json')]);
    const rows = ((index && index.waters) || []).map(w => ({ name: w[0], id: w[1], lat: w[3], lon: w[4], kind: w[5] }));
    const here = rows.find(w => w.id === id);
    // Without quick.json nobody here knows which beaches have advice against bathing, so none is offered.
    if (!here || !quick) { more.innerHTML = '<span class="meta">The nearby beaches could not be read.</span>'; return; }
    const near = W.candidates(here, rows.filter(w => w.kind === 'sea' && Number.isFinite(w.lat) && !((quick.waters || {})[w.id] || {}).a)).slice(0, NEAR_BEACHES);
    const got = await Promise.all(near.map(o => Promise.all([fetch(`water/${encodeURIComponent(o.spot.id)}/`).then(r => (r.ok ? r.text() : '')).then(coFrom).catch(() => null), json(`water/hours/${encodeURIComponent(o.spot.id)}.json`)])));
    const fit = W.fitting(near.map((o, i) => ({ ...o, place: W.record({ beach: true, dates, co: got[i][0], doc: got[i][1] }) })), L, Date.now(), day.date, d => d.state === 'window');
    more.outerHTML = fit.length ? `<h3>Nearby beaches, within your limits on waves and weather ${esc(when)}</h3><ul class="bw-near">${fit.map(o => `<li><a href="water/${encodeURIComponent(o.spot.id)}/">${esc(o.spot.name)}</a><span class="meta">${o.miles < 1.5 ? 'About 1 mile' : `${Math.round(o.miles)} miles`} in a straight line · ${o.day.from} to ${o.day.to} · ${esc(W.why(o.day))}</span></li>`).join('')}</ul><p class="meta">None of these carried official advice against bathing at the last build. Pollution is not forecast. Read each beach's page before you go.</p>`
      : `<p class="meta">No beach found nearby with hours that fit ${esc(when)}.</p>`;
  });
}

window.PVBest = { slot, mount, beach, body, limitsSaid, limitsKept, coFrom };
if (document.getElementById && !document.getElementById('app') && document.getElementById('by-the-hour')) beach(document);
})();
