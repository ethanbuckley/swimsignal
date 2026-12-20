// Exhibit 1, section 6: which satellites could see the lake, December 2025 to November 2026 (SAT-OBSERVATORY,
// docs/SAT-OBSERVATORY-2026-12.md, "What the strips measure"). Reads sat_observatory_days.v1.json and
// sat_observatory.v1.json as committed. Each mark is an acquisition date (UTC), not the day the picture was available.
// Optical rows, five states (dayState): clear by the rule (filled), checked but the rule not met (pale), covered but not
// checked (short pale: the tile was 98%+ cloud, the lake was never read), part of the outline only (short dark), and no
// catalogued scene (the Lab's hatched gap). Radar: a footprint over the whole outline (tall mark) or part (short); no
// radar pixel is read. Nothing here is a reading of algae, toxins or the water's safety.
(() => {
  const DATA = '../../../data/research/';
  const el = document.getElementById('obs-strips');
  if (!el) return;
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const DAY = 864e5;
  const ROWS = [['s2', 'Sentinel-2', 'S2'], ['landsat', 'Landsat 8 and 9', 'Landsat'], ['s1', 'Radar (Sentinel-1)', 'Radar']];
  const W = 2, GAP = 0, H = 14, LABEL = 0;

  // One optical day: 'use' | 'fail' | 'unread' | 'part' | 'none'. read: Map date -> usable (rows actually read).
  function dayState(iso, read, seen, part) {
    if (read.has(iso)) return read.get(iso) ? 'use' : 'fail';
    if (seen.has(iso)) return 'unread';
    if (part.has(iso)) return 'part';
    return 'none';
  }
  const TIP = { use: 'clear by the rule', fail: 'checked, rule not met', unread: 'covered, not checked (tile almost all cloud)', part: 'part of the lake only, not checked' };

  function strip(name, doc, start, n) {
    const read = { s2: new Map(), landsat: new Map() };
    for (const r of doc.days) if (r.lake === name) {
      const m = read[r.source === 'sentinel-2' ? 's2' : 'landsat'];
      m.set(r.date, m.get(r.date) || r.usable);
    }
    const rows = ROWS.map(([k], i) => {
      const seen = new Set(doc.seen[name][k] || []), part = new Set((doc.partial || {})[name]?.[k] || []);
      const y = i * (H + 6);
      let cells = '';
      for (let d = 0; d < n; d++) {
        const iso = new Date(start + d * DAY).toISOString().slice(0, 10);
        const x = d * (W + GAP);
        if (k === 's1') {
          if (seen.has(iso)) cells += `<rect x="${x}" y="${y + 3}" width="${W}" height="${H - 6}" class="o-radar"><title>${iso}: radar scene over the whole lake, not read</title></rect>`;
          else if (part.has(iso)) cells += `<rect x="${x}" y="${y + 9}" width="${W}" height="${H - 12}" class="o-radar"><title>${iso}: radar scene over part of the lake, not read</title></rect>`;
          continue;
        }
        const st = dayState(iso, read[k], seen, part);
        if (st === 'none') continue;
        const short = st === 'unread' || st === 'part';
        cells += `<rect x="${x}" y="${short ? y + H / 2 : y}" width="${W}" height="${short ? H / 2 : H}" class="o-${st}"><title>${iso}: ${TIP[st]}</title></rect>`;
      }
      return `<g>${k === 's1' ? '' : `<rect x="0" y="${y}" width="${n * (W + GAP)}" height="${H}" fill="url(#o-hatch)"/>`}${cells}</g>`;
    }).join('');
    const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    const months = [];
    for (let d = 0; d < n; d++) {
      const t = new Date(start + d * DAY);
      if (t.getUTCDate() === 1) months.push(`<span style="left:${(100 * d / n).toFixed(2)}%">${MON[t.getUTCMonth()]}</span>`);
    }
    const w = n * (W + GAP), h = ROWS.length * (H + 6) - 6;
    const labels = ROWS.map(([, l, sh]) => `<li><span class="o-long">${esc(l)}</span><span class="o-short">${esc(sh)}</span></li>`).join('');
    return `<figure class="o-lake"><figcaption><b>${esc(name)}</b></figcaption>
      <div class="o-row"><ul class="o-labels">${labels}</ul><div>
      <svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" role="img" aria-label="${esc(name)}: acquisition dates by source and state, December 2025 to November 2026">
      <defs><pattern id="o-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="var(--paper-2)"/><line x1="0" y1="0" x2="0" y2="6" stroke="var(--gap)" stroke-width="1"/></pattern></defs>
      ${rows}</svg><div class="o-months">${months.join('')}</div></div></div></figure>`;
  }

  function counts(sum, doc, name) {
    const l = sum.track_a.lakes[name], s = doc.seen[name], p = (doc.partial || {})[name] || {};
    const unread = s.s2.length - l.s2_days_read + s.landsat.length - l.landsat_days_read;
    const parts = (p.s2 || []).length + (p.landsat || []).length;
    return `Clear by the rule: ${l.s2_days_usable} Sentinel-2 days, ${l.landsat_days_colour_usable} Landsat days (${l.landsat_colour_days_added.length} with no clear Sentinel-2 day within one day). ` +
      `Covered but not checked: ${unread}. Part of the lake only: ${parts}`;
  }

  Promise.all(['sat_observatory_days.v1.json', 'sat_observatory.v1.json'].map(f => fetch(DATA + f).then(r => { if (!r.ok) throw new Error(f); return r.json(); })))
    .then(([doc, sum]) => {
      const [a, b] = doc.period;
      const start = Date.parse(a + 'T00:00:00Z');
      const n = Math.round((Date.parse(b + 'T00:00:00Z') - start) / DAY) + 1;
      const lakes = Object.keys(doc.seen);
      el.innerHTML = lakes.map(name => strip(name, doc, start, n) + `<p class="o-count">${esc(counts(sum, doc, name))}.</p>`).join('');
      const d = sum.track_a, cat = d.catalogue;
      const h = x => x.median_h < 48 ? `${Math.round(x.median_h)} hours` : `${Math.round(x.median_h / 24)} days`;
      document.getElementById('obs-table').innerHTML = `<table><thead><tr><th>Source</th><th>Pixel</th><th>Typical wait after the pass</th><th>What it can show here</th></tr></thead><tbody>
        <tr><td>Sentinel-2</td><td>10 to 20 m</td><td>${h(cat.s2.delay_recent)}</td><td>Colour. The picture on each lake's page.</td></tr>
        <tr><td>Landsat 8 and 9</td><td>30 m colour, 100 m heat</td><td>${h(cat.landsat.delay_recent)} (free copy)</td><td>Surface temperature. Few extra colour days.</td></tr>
        <tr><td>Sentinel-1 radar</td><td>10 m</td><td>about ${Math.round(d.delay_at_source_published_h.cdse_s1_grd.median_h)} hour at Copernicus (account needed); the free copy was ${Math.round(d.freshness_at_search.s1.age_h_at_search)} hours behind on one check</td><td>Surface roughness through cloud. Not colour.</td></tr>
        <tr><td>Sentinel-3 OLCI</td><td>300 m</td><td>${h(d.delay_at_source_published_h.cdse_olci_ntc)} (free copy)</td><td>Nothing at these four: every pixel mixes shore and water.</td></tr>
        <tr><td>MODIS and Sentinel-3 SLSTR</td><td>1 km</td><td>2 days or more (free copy)</td><td>Nothing at these lakes: no whole 1 km pixel fits.</td></tr>
      </tbody></table>`;
    })
    .catch(() => { el.innerHTML = '<p class="note">The observation calendar could not be loaded.</p>'; });
})();
