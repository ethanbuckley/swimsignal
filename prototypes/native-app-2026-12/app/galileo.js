// Galileo briefings (galileo/app_briefing/v1), which are private and experimental. The app has no Galileo file of its own: it
// looks for private/galileo.json, and shows it only after the developer switch in Settings is turned on. Off by default.
'use strict';
const Galileo = (() => {
  let all = null; const load = () => (all = all || fromNet('private/galileo.json').catch(() => ({})));
  const on = () => !!Store.s.galileo;
  const html = b => { const late = Date.parse(b.valid_until) < NOW(), adv = b.official_read ? (b.official.length ? b.official.map(o => `<p class="advline">${esc(o.text || o.title || 'Official advice')}</p>`).join('') : '') : '<p class="mu small">This briefing has not read official advice. SwimSignal\'s own notice above still applies.</p>';
    return `<section class="gal panel"><p class="gtag">Galileo briefing. Experimental, not checked for swimmers</p>${late ? `<p class="offline">${ic('off')}Out of date since ${stamp(b.valid_until)}.</p>` : ''}${adv}<h3>${esc(b.headline.text)}</h3><ul class="brief">${b.sentences.map(s => `<li><button aria-expanded="false" data-ev><span>${esc(s.text)}</span>${ic('chev')}</button><div class="ev" hidden>${kind(s.relation)}<span>${s.evidence.slice(0, 3).map(e => `${esc(e.source)}: ${esc(e.what)}${C.nil(e.value) || e.unit === '1' ? '' : `, ${Math.round(e.value * 100) / 100} ${esc(e.unit)}`}`).join('. ')}.</span></div></li>`).join('')}</ul>${b.since && b.since.length ? `<p class="mu small">Level since ${stamp(b.since[0].from_issue)}: ${esc(b.since[0].text).toLowerCase()}.</p>` : ''}${b.unread && b.unread.length ? `<p class="mu small">Not read: ${b.unread.slice(0, 3).map(u => esc(u.what)).join('; ')}.</p>` : ''}<p class="mu small">Issued ${stamp(b.issued_at)}.</p></section>`; };
  async function into(box, id, before) { if (!on()) return; const b = (await load())[id]; if (!b || !box.isConnected || $('.gal', box)) return; box.insertBefore(el(html(b)), before || box.firstChild); }
  return { on, load, into };
})();
