// One block for "what does the official source say here?", for every spot, whatever the answer. A prototype for the
// redesign's owner: nothing on the site loads it. It reads a spot's record as spots.json has it and asks for nothing.
//
// Four states, and no fifth. There is no "no restrictions" state: SwimSignal cannot read any nation's full, current
// list of notices, so it never says there are none.
//   restriction   a reviewed notice that restricts swimming
//   notice        a reviewed notice that does not (or does not say)
//   unavailable   a designated bathing water: an official source exists and SwimSignal has not read it
//   no-programme  not a designated bathing water: no official bathing-water checks to read
'use strict';
(function (root) {
  const EA = typeof module === 'object' && module.exports ? require('../../src/dipcast/site/eatoday.js')
    : { eaTodayAdvice, eaTodayRestricts, eaTodayChecked, eaTodayId };   // eatoday.js's page globals: half are consts, not on window
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  const https = u => /^https:\/\/[^\s"<>]+$/.test(u || '') ? u : null;

  // The source for a designated bathing water, by what the record says about it; null if it is not designated.
  function source(s) {
    const id = EA.eaTodayId(s);
    if (id) return { agency: 'Environment Agency', link: https(s.classification.url) || `https://environment.data.gov.uk/bwq/profiles/profile.html?site=${id}` };
    if (s && s.sepa) return { agency: 'SEPA', link: https(s.sepa.page) || 'https://bathingwaters.sepa.org.uk/' };
    const n = s && s.nation;   // for the coverage directory's waters, which the caller labels
    if (n === 'wales') return { agency: 'Natural Resources Wales', link: 'https://environment.data.gov.uk/wales/bathing-waters/profiles/' };
    if (n === 'northern-ireland') return { agency: 'DAERA', link: 'https://www.daera-ni.gov.uk/articles/bathing-water-quality-dashboard' };
    if (n === 'ireland') return { agency: 'EPA', link: https(s.page) || 'https://www.beaches.ie/' };
    return null;
  }

  function officialStatus(s) {
    const items = EA.eaTodayAdvice(s);
    if (items.length) {
      const r = EA.eaTodayRestricts(s);
      return { state: r ? 'restriction' : 'notice', title: r ? 'Official advice against bathing' : 'Official notice',
        items: items.map(o => ({ publisher: o.publisher, line: o.line, checked: EA.eaTodayChecked(o), link: https(o.link),
          // anything but a check that confirmed it says it may have changed, in either direction
          caveat: o.state === 'checked' ? '' : 'It may have changed or ended since. Check the source.' })) };
    }
    const src = source(s);
    return src ? { state: 'unavailable', title: 'Official advice not checked', ...src }
      : { state: 'no-programme', title: 'No official water checks here', agency: null, link: null };
  }

  const the = a => /Agency|^EPA$/.test(a) ? `the ${a}` : a;
  function officialStatusHtml(s) {
    const v = officialStatus(s);
    const out = [`<section class="os os-${v.state}" aria-label="Official advice"><h2>${esc(v.title)}</h2>`];
    if (v.items) {
      for (const i of v.items) out.push(`<p>${esc(i.line)}</p><p class="os-src">${esc(i.checked)}${i.caveat ? ` ${esc(i.caveat)}` : ''}`
        + `${i.link ? ` <a href="${esc(i.link)}">Read the ${esc(i.publisher)} notice</a>` : ''}</p>`);
    } else if (v.state === 'unavailable') {
      out.push(`<p>SwimSignal has not checked today's advice from ${esc(the(v.agency))}. There may be a warning in place.</p>`
        + `<p class="os-src"><a href="${esc(v.link)}">Check with ${esc(the(v.agency))}</a></p>`);
    } else {
      out.push('<p>This is not a designated bathing water, so it has no official bathing-water testing. Read the signs at the water and check with whoever manages it.</p>');
    }
    return out.join('') + '</section>';
  }

  const api = { officialStatus, officialStatusHtml, source };
  if (typeof module === 'object' && module.exports) module.exports = api; else Object.assign(root, api);
})(this);
