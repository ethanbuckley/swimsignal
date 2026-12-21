// What four lake buoys measured against what the shapes said, by wind direction (docs/LAKE-WIND-EXPOSURE-2026-12.md).
const Buoys = (() => {
  const NAMES = ['north', 'north north east', 'north east', 'east north east', 'east', 'east south east', 'south east', 'south south east', 'south', 'south south west', 'south west', 'west south west', 'west', 'west north west', 'north west', 'north north west'];
  const R = 92, MAX = 2, at = (v, i) => { const a = i * Math.PI / 8, r = Math.min(v, MAX) / MAX * R; return [Math.sin(a) * r, -Math.cos(a) * r]; };
  const ring = vs => `${vs.map((v, i) => (v === null ? '' : `${at(v, i).map(n => n.toFixed(1)).join(' ')}`)).filter(Boolean).map((p, i) => `${i ? 'L' : 'M'}${p}`).join('')}Z`;
  function said(l) {
    const v = l.seen.map((x, i) => [x, i]).filter(x => x[0] !== null), hi = v.reduce((a, b) => (b[0] > a[0] ? b : a)), lo = v.reduce((a, b) => (b[0] < a[0] ? b : a)), pc = x => `${Math.round(x * 100)}%`;
    return `The buoy read ${pc(lo[0])} of the area’s wind when it blew from the ${NAMES[lo[1]]}, and ${pc(hi[0])} from the ${NAMES[hi[1]]}.`;
  }
  const verdict = l => (l.explained > 0.5 ? 'The shapes followed it well.' : l.explained > 0 ? 'The shapes followed it a little.' : 'The shapes got it the wrong way round.');
  function mount(el, doc) {
    el.classList.add('sw', 'sw-buoys');
    el.innerHTML = `<div class="by-grid">${doc.lakes.map(l => `<figure><svg viewBox="-112 -108 224 216" role="img" aria-label="${l.name}. ${said(l)} ${verdict(l)}">
      ${[0.5, 1, 1.5, 2].map(v => `<circle class="by-ring${v === 1 ? ' by-one' : ''}" r="${v / MAX * R}"/>`).join('')}${['N', 'E', 'S', 'W'].map((t, i) => `<text x="${[0, 102, 0, -102][i]}" y="${[-97, 4, 106, 4][i]}" text-anchor="middle">${t}</text>`).join('')}
      <text class="by-pc" x="3" y="${-R / 2 - 3}">100%</text><path class="by-seen" d="${ring(l.seen)}"/><path class="by-shape" d="${ring(l.shape)}"/>${l.seen.map((v, i) => { if (v === null) return ''; const [x, y] = at(v, i); return `<circle class="by-dot" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="3"><title>From the ${NAMES[i]}: buoy ${Math.round(v * 100)}%, shapes ${Math.round(l.shape[i] * 100)}%</title></circle>`; }).join('')}</svg>
      <figcaption><b>${l.name}</b><span>${l.hours.toLocaleString('en-GB')} hours, ${doc.years[l.name]}</span>${said(l)} <strong>${verdict(l)}</strong></figcaption></figure>`).join('')}</div>
      <p class="sw-key"><span class="k-seen"></span>Measured by the buoy <span class="k-shape"></span>Estimated from shapes alone. Further from the centre is windier; the darker ring is the area’s own wind.</p>
      <details class="sw-table"><summary>The figures as a table</summary><div class="sw-scroll" tabindex="0" role="region" aria-label="Buoy wind as a share of the area's wind"><table><thead><tr><th scope="col">Wind from</th>${doc.lakes.map(l => `<th scope="col">${l.name}</th>`).join('')}</tr></thead><tbody>${NAMES.map((n, i) => `<tr><th scope="row">${n}</th>${doc.lakes.map(l => `<td>${l.seen[i] === null ? 'too few hours' : `${Math.round(l.seen[i] * 100)}% (shapes ${Math.round(l.shape[i] * 100)}%)`}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;
  }
  return { mount, said, verdict };
})();
if (typeof module === 'object' && module.exports) module.exports = Buoys;
