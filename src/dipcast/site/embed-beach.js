// A beach's card for another site's page: embed.html?beach=<id> (embed.js fetches beach-card/<id>.json, which
// src/dipcast/beach_card.py writes, and this file words it). SwimSignal forecasts no pollution at a beach, so the
// card has no level and no level's colour. Official advice comes first, then that there is no pollution forecast, then
// the sea's figures, none of which says whether to swim.
//
// A plain script; Node requires it for the tests (tests/site_embed.test.cjs). Nothing is stored in the browser.
const BeachCard = (() => {
  const STALE_MIN = 8 * 60;   // as a spot's card (embed.js)
  const UK = 'Europe/London';
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const out = (href, text, cls = '') => `<a${cls ? ` class="${cls}"` : ''} href="${esc(href)}" target="_blank" rel="noopener">${text}</a>`;
  // The credits are the build's own HTML (beach_card.py); their links leave the frame like every other.
  const leaving = html => String(html).replace(/<a href=/g, '<a target="_blank" rel="noopener" href=');
  const say = (o, t) => new Intl.DateTimeFormat('en-GB', { timeZone: UK, ...o }).format(t);
  const iso = t => new Intl.DateTimeFormat('en-CA', { timeZone: UK, year: 'numeric', month: '2-digit', day: '2-digit' }).format(t);
  const clock = t => say({ hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }, t);
  const dated = t => `${say({ weekday: 'short', day: 'numeric', month: 'short' }, t)}, ${clock(t)}`;
  const ago = m => { const t = Math.max(0, Math.round(m)); return t < 60 ? `${t} min` : t % 60 ? `${Math.floor(t / 60)} h ${t % 60} min` : `${t / 60} h`; };
  const FROM = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
  const point = d => FROM[Math.round(d / 45) % 8];
  const known = v => v !== null && v !== undefined;
  const height = h => h < 0.05 ? 'Hardly any' : `${h.toFixed(1)} m`;

  // Official advice: what was in force when the build read it, else where to look. Never "none", which a card cannot
  // know by the time it is read.
  function advice(d, now) {
    const o = d.official, link = out(o.href, `Check ${esc(o.what)}`);
    const read = Date.parse(d.advice_read);
    const when = Number.isFinite(read) && !d.advice_unread ? ` Read ${dated(read)}.` : '';
    if (d.warning) {
      const gone = d.warning.expires && now >= Date.parse(d.warning.expires);
      return `<div class="o-tag strong"><p><b>Official advice</b> from ${esc(o.agency)}. ${gone ? 'This advice has passed its end time. ' : ''}${esc(d.warning.text)}${d.advice_unread ? ' We could not read its current advice.' : ''}</p>`
        + `<p class="small">${when.trim()} ${link}.</p></div>`;
    }
    return `<div class="o-tag"><p><b>Official advice first.</b> ${d.advice_unread ? `We could not read ${esc(o.agency)}’s current advice. ` : ''}`
      + `${link} and the signs before you swim.</p></div>`;
  }

  // The hour the reader is in, and today's and tomorrow's: each only where the file holds it.
  function seaFigures(d, now) {
    const h = d.hours;
    const k = h ? Math.floor((now / 1000 - h.start) / 3600) : -1;
    const live = h && k >= 0 && k < h.hours && known(h.h[k]);
    const fig = (name, value, sub = '') => `<div><dt>${name}</dt><dd>${value}</dd><dd class="sub">${sub}</dd></div>`;
    const temp = d.temp && d.temp.days[iso(now)];
    let figs = '';
    if (live) {
      figs += fig('Waves', height(h.h[k]), `about, at ${clock((h.start + 3600 * k) * 1000)}`);
      figs += h.w && known(h.w[k]) && known(h.f[k]) ? fig('Wind', `${h.w[k]} mph`, `from the ${point(h.f[k])}${known(h.g[k]) ? `, gusts ${h.g[k]}` : ''}`)
        : fig('Wind', 'Not known');
    }
    figs += known(temp) ? fig('Sea', `${temp} °C`, d.temp.kind === 'model' ? 'modelled' : 'estimate, not measured') : fig('Sea', 'No figure', 'no temperature today');
    let html = `<dl class="figs">${figs}</dl>`;
    if (!live) html += `<p class="act">${h ? 'The wave and wind figures have passed. Open the full page for new ones.' : 'No wave or wind forecast for this beach today.'}</p>`;
    return html;
  }

  // Today and tomorrow, a line each: the highest wave and strongest wind from 07:00 to 19:00, as the beach's page, and
  // the tide's times at the nearest gauge.
  function days(d, now) {
    const h = d.hours;
    if (!h) return '';
    const today = iso(now), tomorrow = iso(now + 24 * 3600e3), rows = [];
    for (const [day, name] of [[today, 'Today'], [tomorrow, 'Tomorrow']]) {
      const hs = [];
      for (let k = 0; k < h.hours; k++) {
        const t = (h.start + 3600 * k) * 1000, hour = +clock(t).slice(0, 2);
        if (iso(t) === day && hour >= 7 && hour <= 19) hs.push(k);
      }
      const top = a => hs.length === 13 && a && hs.every(k => known(a[k])) ? Math.max(...hs.map(k => a[k])) : null;
      const wave = top(h.h), wind = top(h.w);
      const tides = h.tide ? h.tide.times.filter(x => iso(x[0] * 1000) === day).map(x => `${x[1]} ${clock(x[0] * 1000)}`) : [];
      const said = [known(wave) ? `Waves to ${wave.toFixed(1)} m` : '', known(wind) ? `wind to ${wind} mph` : ''].filter(Boolean).join(' · ');
      const water = tides.join(' · ');
      if (said || water) rows.push(`<li><b>${name}</b><span>${said || 'No wave figure'}</span>${water ? `<span>${water.charAt(0).toUpperCase() + water.slice(1)}</span>` : ''}</li>`);
    }
    if (!rows.length) return '';
    const where = [`Waves: open water ${h.km < 1 ? 'under 1 km' : `about ${Math.round(h.km)} km`} out.`,
      h.tide ? `Tides: ${esc(h.tide.gauge)} gauge, ${h.tide.miles < 1 ? 'under a mile' : `${h.tide.miles} mile${h.tide.miles === 1 ? '' : 's'}`} away.` : ''].join(' ');
    return `<ul class="bdays">${rows.join('')}</ul><p class="note">${where}</p>`;
  }

  function rating(d) {
    const r = d.rating;
    if (!r) return '';
    return r.year ? `<p class="wt">Official ${esc(r.year)} rating: <b>${esc(r.words)}</b>. From past samples, not today’s water.</p>`
      : `<p class="wt">Water quality when sampled on ${say({ day: 'numeric', month: 'short', year: 'numeric' }, Date.parse(r.sampled + 'T12:00:00Z'))}: <b>${esc(r.words)}</b>. Not today’s water.</p>`;
  }

  // The card's HTML for a beach's file d; now is a time in ms.
  function card(d, now = Date.now()) {
    const page = `water/${encodeURIComponent(d.id)}/`, made = Date.parse(d.made_at), age = (now - made) / 60000;
    let h = `<h1 class="name">${out(page, esc(d.name))}</h1><p class="kind">${d.designated ? 'Bathing water' : 'Monitored water'} in ${esc(d.nation)}</p>`;
    if (age > STALE_MIN) h += `<p class="notice" role="alert"><b>Stale.</b> These figures are ${ago(age)} old: the automatic update has not run since. Treat them as out of date.</p>`;
    h += advice(d, now);
    h += '<p class="hl na">No pollution forecast</p><p class="act">SwimSignal cannot say the water here is safe.</p>';
    if (d.overflows) h += `<p class="act"><b>Sewage overflows.</b> ${esc(d.overflows)}</p>`;
    h += seaFigures(d, now) + days(d, now) + rating(d);
    h += '<p class="check">Sea figures do not say it is safe to swim. Read the signs. Emergency: call 999 or 112 and ask for the Coastguard.</p>';
    h += `<p class="foot">Updated ${dated(made)} · ${out(page, 'Full page on SwimSignal', 'back')}</p>`;
    return h + `<p class="credit">${d.credits.map(leaving).join(' ')} None of these bodies endorses SwimSignal. ${out('terms.html#data', 'All credits and licences')}.</p>`;
  }

  function missing(id) {
    return '<h1 class="name">No beach with this id</h1>'
      + `<p class="say">There is no beach card for “${esc(id)}”. Make the code for your beach on SwimSignal.</p>`
      + `<p class="foot">${out('widget.html', 'Put SwimSignal on your website', 'back')}</p>`;
  }

  const failed = () => '<h1 class="name">The beach could not be loaded</h1>'
    + `<p class="say">Try again later, or ${out('beaches/', 'open SwimSignal', 'back')}. Read the official advice and the signs before you swim.</p>`;

  return { card, missing, failed, STALE_MIN };
})();

if (typeof module === 'object' && module.exports) module.exports = BeachCard;
