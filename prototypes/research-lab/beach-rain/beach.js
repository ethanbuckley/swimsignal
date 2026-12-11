// Research Lab exhibit 10, rain at the beach. Every figure is read from coastal_rain_history.v1.json, the file each beach
// page's rain lines come from (src/dipcast/rain_history.py); the test's sentences are the file's own `tested` lines.
// Beaches only: the inland waters in the file count over 900 and were not tested, so they are left out here.
(() => {
  'use strict';
  const $ = id => document.getElementById(id), esc = LAB.esc;
  const int = v => Number(v).toLocaleString('en-GB'), pct = v => (100 * v).toFixed(1) + '%';
  const NATION = { england: 'England', wales: 'Wales', northern_ireland: 'Northern Ireland', ireland: 'Ireland' };
  const ORDER = ['england', 'wales', 'northern_ireland', 'ireland'];
  const site = (document.querySelector('.top .brand') || {}).href || 'https://swimsignal.co.uk/';
  let D = null, NAMES = {}, BEACHES = [];

  const reading = m => typeof m === 'number' ? int(m) : String(m);
  const over = g => g.over_500 || 0;
  const pageOf = id => NAMES[id] ? new URL(`water/${encodeURIComponent(id)}/`, site).href : '';
  const nameOf = id => NAMES[id] || id;

  function front() {
    const n = D.nations, rule = D.rule, en = n.england, beaches = BEACHES.length;
    const times = en.after_rain.share_over_500 / en.dry.share_over_500;
    LAB.answer($('front-answer'),
      `Yes. At English beaches, ${pct(en.after_rain.share_over_500)} of samples taken after ${rule.after_rain_mm} mm or more of rain in the 2 days before were over 500, `
      + `against ${pct(en.dry.share_over_500)} after 2 dry days: about ${Math.round(times)} times as often. In Wales, Northern Ireland and Ireland too, samples were over 500 more often after rain.`,
      ORDER.filter(k => n[k]).map(k => `${NATION[k]} (${esc(n[k].period)}): ${int(n[k].after_rain.samples)} samples after rain, ${int(over(n[k].after_rain))} over 500 (${pct(n[k].after_rain.share_over_500)}); `
        + `${int(n[k].dry.samples)} after 2 dry days, ${int(over(n[k].dry))} over 500 (${pct(n[k].dry.share_over_500)}); ${int(n[k].beaches)} beaches.`).join(' ')
      + ` ${int(beaches)} beaches have enough samples after rain to show their own split below.`);
    $('attrib').textContent = D.credit;
  }

  function test() {
    // One paragraph per distinct `tested` sentence, in the order of the nations it covers.
    const seen = new Map();
    for (const k of ORDER) { const t = D.nations[k] && D.nations[k].tested; if (t) seen.set(t, [...(seen.get(t) || []), NATION[k]]); }
    $('test').innerHTML = [...seen].map(([t, who]) => `<p><b>${esc(who.join(' and '))}.</b> ${esc(t)}</p>`).join('')
      + `<p>The samples behind the pooled shares in the answer had been looked at before these tests, so those shares are a description, not the test. The test is the frozen model's read on seasons it never saw.</p>`;
  }

  function pick(id) {
    const h = D.sites[id];
    if (!h) return;
    $('beach').value = id;
    const wet = h.after_rain, dry = h.dry, yrs = h.first_year === h.last_year ? `${h.first_year}` : `${h.first_year} to ${h.last_year}`;
    const rows = [{ label: `After rain: ${over(wet)} of ${int(wet.samples)}`, v: over(wet) / wet.samples, c: 'var(--brand)', strong: true }];
    if (dry && dry.samples) rows.push({ label: `After 2 dry days: ${over(dry)} of ${int(dry.samples)}`, v: over(dry) / dry.samples, c: 'var(--faint)' });
    const max = Math.max(0.1, ...rows.map(r => r.v)) * 1.15;
    $('beach-fig').innerHTML = `<p class="br-cap">Share of samples over 500 E. coli, ${esc(yrs)}</p>` + LAB.dots(rows, { max, fmt: v => Math.round(100 * v) + '%' });
    const nat = D.nations[h.nation];
    $('beach-line').innerHTML = `${esc(nameOf(id))}: ${int(h.samples)} samples, ${esc(yrs)}. `
      + `After ${D.rule.after_rain_mm} mm or more of rain in the 2 days before, the middle of ${int(wet.samples)} read ${esc(reading(wet.median))} and ${over(wet) ? `${over(wet)} were` : 'none was'} over 500. `
      + (dry && dry.samples ? `After 2 dry days, the middle of ${int(dry.samples)} read ${esc(reading(dry.median))} and ${over(dry) ? `${over(dry)} were` : 'none was'} over 500. ` : 'Too few samples after 2 dry days to count. ')
      + (nat ? `Across ${esc(NATION[h.nation])}'s beaches: ${pct(nat.after_rain.share_over_500)} after rain, ${pct(nat.dry.share_over_500)} after dry days.` : '');
    const href = pageOf(id);
    $('beach-page').innerHTML = href ? `<a href="${esc(href)}">${esc(nameOf(id))}: its page, with today's rain and the latest sample</a>` : '';
    if (location.hash !== `#bw=${encodeURIComponent(id)}`) history.replaceState(null, '', `#bw=${encodeURIComponent(id)}`);
  }

  function picker(first) {
    $('beach').innerHTML = ORDER.map(k => {
      const ids = BEACHES.filter(id => D.sites[id].nation === k);
      return ids.length ? `<optgroup label="${esc(NATION[k])}">${ids.map(id => `<option value="${esc(id)}">${esc(nameOf(id))}</option>`).join('')}</optgroup>` : '';
    }).join('');
    $('beach').onchange = e => pick(e.target.value);
    pick(first);
  }

  // Every beach in the exhibit, by name, each linked to its own page and to itself here. Only where the site's water
  // index named them: a repository preview has no names, and shows no list.
  function list() {
    const named = BEACHES.filter(id => NAMES[id]);
    if (!named.length) return;
    const el = $('beaches');
    el.innerHTML = `<h2 id="beaches-h">${int(named.length)} beaches in this exhibit</h2>`
      + `<p class="meta">Each name opens that beach's page. "Here" shows the beach above.</p>`
      + `<details><summary>Every beach, by name</summary><ul>${named.map(id => `<li><a href="${esc(pageOf(id))}">${esc(nameOf(id))}</a> <a class="here" href="#bw=${esc(encodeURIComponent(id))}" data-id="${esc(id)}" aria-label="${esc(nameOf(id))} in this exhibit">Here</a></li>`).join('')}</ul></details>`;
    el.hidden = false;
    el.addEventListener('click', e => {
      const a = e.target.closest('a.here');
      if (a) { e.preventDefault(); pick(a.dataset.id); $('s-beach').scrollIntoView(); }
    });
  }

  async function names() {
    try {
      const r = await fetch(new URL('water/index.json', site));
      if (r.ok) for (const [name, id] of (await r.json()).waters || []) NAMES[id] = name;
    } catch { /* a repository preview: ids, no list */ }
  }

  Promise.all([fetch('../../../data/research/coastal_rain_history.v1.json').then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); }), names()])
    .then(([doc]) => {
      D = doc;
      BEACHES = Object.keys(D.sites).filter(id => (D.sites[id].line || 500) === 500 && D.sites[id].after_rain && D.sites[id].after_rain.samples)
        .sort((a, b) => nameOf(a).localeCompare(nameOf(b), 'en-GB'));
      front();
      test();
      const want = decodeURIComponent((location.hash.match(/bw=([^&]+)/) || [])[1] || '');
      picker(BEACHES.includes(want) ? want : BEACHES.find(id => D.sites[id].nation === 'england') || BEACHES[0]);
      list();
    })
    .catch(err => LAB.failed($('front-answer'), err));
})();
