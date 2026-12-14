// Research Lab exhibit 9, section 3: algae from space, week by week (docs/LAKE-ALGAE-WEEKLY-2026-12.md). Every figure
// is read from space.json (scripts/lake_algae_weekly.py lab). A week with no clear image is drawn as a gap and said as
// missing. A week below the threshold is no call, never "clear".
(() => {
  'use strict';
  const $ = id => document.getElementById(id), esc = LAB.esc;
  const day = d => new Date(d + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
  let S = null;
  const WANT = new URLSearchParams(location.hash.slice(1)).get('space');   // read now: section 2 rewrites the hash on load

  const line = w => w.image === null
    ? 'No clear satellite image this week.'
    : w.likely
      ? `Satellite image of ${day(w.image)}: algae is likely here. The water looked green from space.`
      : `Satellite image of ${day(w.image)}: no call. The water was not green enough from space to say algae is likely. That does not mean there is none.`;
  const state = w => w.image === null ? 'gap' : w.likely ? 'likely' : 'nocall';

  function show(i) {
    const p = S.places[i];
    $('space-place').value = String(i);
    if (!p.weeks.length) {
      $('space-now').textContent = `${p.name}: ${p.why}.`;
      $('space-strip').innerHTML = '';
      $('space-list').innerHTML = '';
      return;
    }
    const seen = p.weeks.filter(w => w.image !== null), likely = seen.filter(w => w.likely);
    const last = [...p.weeks].reverse().find(w => w.image !== null);
    $('space-now').innerHTML = `<b>${esc(p.name)}, ${S.season}.</b> A clear image in ${seen.length} of ${p.weeks.length} weeks; `
      + `algae likely in ${likely.length} of them.` + (last ? ` Last image of the summer: ${esc(line(last))}` : '');
    $('space-strip').innerHTML = p.weeks.map(w => `<li class="sp-${state(w)}" title="${esc(`Week to ${day(w.week_to)}. ${line(w)}`)}">`
      + `<span class="sp-cell" aria-hidden="true"></span><span class="sp-day">${esc(day(w.week_to))}</span>`
      + `<span class="sr">${esc(`Week to ${day(w.week_to)}: ${line(w)}`)}</span></li>`).join('');
    $('space-list').innerHTML = `<ul>${p.weeks.map(w => `<li><b>Week to ${esc(day(w.week_to))}.</b> ${esc(line(w))}</li>`).join('')}</ul>`;
    const h = new URLSearchParams(location.hash.slice(1));   // keep section 2's lake and season
    h.set('space', p.id);
    history.replaceState(null, '', `#${h}`);
  }

  function test() {
    const t = S.test;
    $('space-test').innerHTML = `<p><b>How it was tested.</b> The rule was fixed before the test: the latest clear image in the seven days
      to the day, and "algae likely" when the index (NDCI) is at least ${S.candidate.threshold_ndci}, the level that relates to
      ${S.candidate.label_ugl} µg/l of chlorophyll on 2021 to 2026 samples. It was then checked once against the Environment Agency's
      lab chlorophyll at ${t.water_bodies} English lakes in ${t.years.join(' and ')}, summers that played no part in building it.</p>
      <p><b>What it found.</b> Of ${t.samples} lab samples, ${t.pairs} had a clear image in the week before. When the rule said "algae
      likely", the lab found ${S.candidate.label_ugl} µg/l or more ${t.right} times in ${t.flagged}. It said so for ${t.caught} of the
      ${t.positive} high-chlorophyll weeks that had an image. ${t.flagged_broads} of the ${t.flagged} calls were at the Norfolk Broads. At deep
      lakes, such as those in the Lake District, the test had only ${t.deep.positive} high-chlorophyll weeks and the rule caught
      ${t.deep.caught} of them, so here the line rests mostly on shallow lowland lakes.</p>
      <p><b>What it cannot tell you.</b> It sees chlorophyll, which all algae carry. It cannot tell blue-green algae from other
      kinds and says nothing about toxins. It reads open water away from the shore, so scum blown onto one bank can be
      missed. A week with no clear image is missing, not clear. Environment Agency algae notices and signs at the water come
      first.</p>`;
  }

  fetch('space.json').then(r => { if (!r.ok) throw new Error(`space.json ${r.status}`); return r.json(); }).then(d => {
    S = d;
    $('space-place').innerHTML = S.places.map((p, i) => `<option value="${i}">${esc(p.name)}</option>`).join('');
    $('space-place').onchange = e => show(+e.target.value);
    const i = S.places.findIndex(p => p.id === WANT);
    show(i < 0 ? 0 : i);
    test();
    $('space-credit').textContent = S.credit;
  }).catch(e => LAB.failed($('space-now'), e));
})();
