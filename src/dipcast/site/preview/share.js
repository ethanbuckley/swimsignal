// SwimSignal: what is sent to other people (docs/DESIGN.md, "Sharing and keeping").
//   card(s, day, ...)  a picture of one place on one day, for a chat ("post", 1080 x 1350 at most) or a story (1080 x 1920).
//   mount(x)           the buttons this file adds to a page app.js has drawn: a story-sized picture, and on Saved a link
//                      that puts several places and one day in front of friends.
// Every word about the level is model.js's (pictureOf), so a card and the page cannot disagree. A card gets forwarded
// long after it was made, so it says when its forecast was issued, when the card was made, and where to look now.
// Nothing is sent from the device until the person uses the share sheet.
(function () {
'use strict';
const esc = v => String(v == null ? '' : v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const mph = k => Math.round(k * 0.621371);   // the wind is stored in km/h and said in mph, as on a beach's page
const SIZES = { post: { w: 1080, h: 1350, top: 0, foot: 60 }, story: { w: 1080, h: 1920, top: 0, foot: 250 } };   // a story app lays its own buttons over the top and bottom
const stamp = ms => new Date(ms).toLocaleString('en-GB', { timeZone: 'Europe/London', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
// What CC BY-SA 2.0 asks of a picture that travels on its own: who took the photo, its title, where it was published, the
// licence's address, and that it was changed. A card crops the photo, and that crop stays under the same licence.
const bare = url => String(url).replace(/^https?:\/\/(www\.)?/, '');
function creditLines(p) {
  const taken = p.taken ? `, taken ${new Date(`${p.taken}T12:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })}` : '';
  return [`Photo: ${p.title ? `“${p.title}” by ` : ''}${p.credit}${taken}. Cropped to fit this card.`,
    `The cropped photo is shared under ${p.licence_name}: ${bare(p.licence)}`,
    p.source ? `Original: ${bare(p.source)}` : ''].filter(Boolean);
}

// The address a card or a message carries: the place on the day it speaks of, marked as arriving by a share.
// hour ("09"): the time of the swim, where one was picked. It opens the weather at that hour.
const placeUrl = (s, day, hour = null) => { const u = new URL(`${document.documentElement.dataset.home || ''}spot/${encodeURIComponent(s.id)}/`, document.baseURI);
  u.searchParams.set('day', day); if (hour) u.searchParams.set('hour', hour); u.searchParams.set('via', 'share'); return u.href; };

function lines(g, text, maxW) {
  const out = []; let line = '';
  for (const w of String(text).split(' ')) { const t = line ? `${line} ${w}` : w;
    if (line && g.measureText(t).width > maxW) { out.push(line); line = w; } else line = t; }
  if (line) out.push(line);
  return out;
}
// The words, drawn from y downwards; with draw false only measured. Returns where they end.
function words(g, p, x, y, W, v, draw) {
  const F = v('--font-text'), FD = v('--font-display'), M = 60;
  const put = (text, font, colour, lh, indent = 0) => { g.font = font; g.fillStyle = colour;
    for (const l of lines(g, text, W - 2 * M - indent)) { y += lh; if (draw) g.fillText(l, x + M + indent, y); } };
  // First under the photo, so it reads as the photo's and not as the forecast's.
  for (const line of p.credit) put(line, `500 22px ${F}`, v('--muted'), 30);
  put('SwimSignal', `700 34px ${FD}`, v('--brand'), 52);
  put(p.name, `700 62px ${FD}`, v('--ink'), 74);
  if (p.notice) { const from = y + 14; y += 10; put(p.notice, `600 30px ${F}`, v('--ink'), 40, 24);
    if (draw) { g.fillStyle = v('--notice-line'); g.fillRect(x + M, from, 6, y - from + 8); } }
  y += 12; put(p.when, `600 30px ${F}`, v('--muted'), 40);
  if (p.lead) put(p.lead, `700 36px ${F}`, v('--ink'), 48);
  put(p.head, `700 58px ${F}`, v(`--k-${p.tone}`) || v('--ink'), 68);
  if (p.why.length) put(p.why.join(' '), `500 32px ${F}`, v('--muted'), 42);
  if (p.extra.length) put(p.extra.join(' '), `600 32px ${F}`, v('--ink'), 44);
  if (p.notes.length) put(`${p.notes.join('. ')}.`, `500 28px ${F}`, v('--ink'), 38);
  if (p.days.length) {
    const cw = (W - 2 * M) / p.days.length; y += 28;
    if (draw) p.days.forEach((d, i) => { const lx = x + M + i * cw, mid = lx + cw / 2;
      g.fillStyle = d.level ? v(`--${d.tone}`) : v('--unknown'); g.fillRect(lx + 4, y, cw - 8, 12);
      g.textAlign = 'center'; g.fillStyle = v('--muted'); g.font = `600 28px ${F}`; g.fillText(d.name, mid, y + 52);
      g.fillStyle = d.level ? v(`--k-${d.tone}`) : v('--muted'); g.font = `700 30px ${F}`; g.fillText(d.word, mid, y + 96);
      if (d.risk) g.fillText(d.risk, mid, y + 130);
      g.fillStyle = v('--muted'); g.font = `500 26px ${F}`; g.fillText(d.rain, mid, y + 170); g.textAlign = 'left'; });
    y += 180;
  }
  y += 8;
  if (p.caption) put(p.caption, `500 26px ${F}`, v('--muted'), 34);
  put(p.issued, `500 26px ${F}`, v('--muted'), 34);
  put(`Card made ${p.made}. Conditions change: open the link for the latest.`, `600 26px ${F}`, v('--ink'), 36);
  put(p.url, `700 26px ${F}`, v('--link'), 38);
  return y;
}
const picture = src => new Promise(res => { const i = new Image(); i.onload = () => res(i); i.onerror = () => res(null); i.src = src; });

async function draw(s, day, data, photo, format, nowMs = Date.now()) {
  const P = window.PV, size = SIZES[format] || SIZES.post, p = P.pictureOf(s, day, data, nowMs);
  const w = ((s.weather || {}).days || []).find(d => d.date === day), wt = P.waterTemp(s, day, nowMs);
  p.extra = [wt ? `Water: ${wt.value}.` : '', w && w.tmax != null ? `Air up to ${w.tmax}°.` : '', w && w.wind_kmh != null ? `Wind ${mph(w.wind_kmh)} mph.` : ''].filter(Boolean);
  p.made = stamp(nowMs); p.url = placeUrl(s, day).replace(/^https?:\/\//, '').replace(/[?&]via=share/, '');
  const css = getComputedStyle(document.documentElement), v = n => window.lightToken ? window.lightToken(n) : css.getPropertyValue(n).trim();   // a card is light whoever sends it
  if (document.fonts && document.fonts.load) await Promise.all([document.fonts.load(`700 62px ${v('--font-display')}`), document.fonts.load(`500 30px ${v('--font-text')}`)]).catch(() => {});
  const c = document.createElement('canvas'), g = c.getContext('2d'); c.width = size.w; c.height = size.h;
  // A photo whose licence cannot be named is not put on a card.
  const usable = !!(photo && photo.file && photo.licence && photo.licence_name);
  p.credit = usable ? creditLines(photo) : [];
  let need = words(g, p, 0, 0, size.w, v, false) + 40;
  // The photographer's larger copy where the build holds one (hero_photos `lg`): a card is wider than the 640 px one.
  const at = path => picture(new URL(`guides/photos/${path}`, document.baseURI).href);
  let img = usable && photo.lg ? await at(`sizes/${encodeURIComponent(photo.file.replace(/\.jpe?g$/, ''))}-lg.webp`) : null;
  if (usable && !img) img = await at(encodeURIComponent(photo.file));
  // The photo has whatever height the words leave; under 260 px it is a sliver, and is left out.
  let ph = img ? Math.min(size.h - need - size.foot, format === 'story' ? 900 : 560) : 0;
  if (ph < 260) ph = 0;
  if (!ph) { p.credit = []; need = words(g, p, 0, 0, size.w, v, false) + 40; }
  if (format === 'post') c.height = Math.min(size.h, Math.max(900, Math.ceil(ph + need + size.foot)));
  g.fillStyle = v('--bg'); g.fillRect(0, 0, c.width, c.height);
  if (ph) {
    const k = Math.max(size.w / img.width, ph / img.height), dw = img.width * k, dh = img.height * k;
    g.save(); g.beginPath(); g.rect(0, 0, size.w, ph); g.clip(); g.drawImage(img, (size.w - dw) / 2, (ph - dh) / 2, dw, dh); g.restore();
  }
  // A story with no photo keeps its words clear of the app's own buttons at the top.
  words(g, p, 0, ph || (format === 'story' ? Math.max(200, (size.h - need) / 2) : 0), size.w, v, true);
  return { canvas: c, model: p, photo: !!ph };
}

const said = msg => { const t = document.getElementById('tool-said') || document.getElementById('share-said'); if (t) t.textContent = msg; };
function save(blob, name) { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000); }
// Facebook's and Instagram's own browsers often have neither a share sheet for files nor downloads: the picture is
// shown on the page instead, to be pressed and held.
function show(blob, alt) {
  const d = document.createElement('dialog'); d.className = 'sx-card'; d.setAttribute('aria-label', 'Your picture');
  const r = new FileReader();
  r.onload = () => { d.innerHTML = `<p><b>Press and hold the picture</b> to save or send it.</p><img src="${esc(r.result)}" alt="${esc(alt)}"><form method="dialog"><button class="btn">Close</button></form>`;
    d.addEventListener('close', () => d.remove()); document.body.appendChild(d); if (d.showModal) d.showModal(); else d.setAttribute('open', ''); };
  r.readAsDataURL(blob);
}
async function card(s, day, format, photo, data) {
  const { canvas } = await draw(s, day, data, photo, format);
  const blob = await new Promise(res => canvas.toBlob(res, 'image/png'));
  if (!blob) throw new Error('the browser would not make the image');
  const file = new File([blob], `swimsignal-${s.id}-${day}${format === 'story' ? '-story' : ''}.png`, { type: 'image/png' });
  if (navigator.canShare && navigator.canShare({ files: [file] })) {
    try { await navigator.share({ files: [file], title: `${s.name} · SwimSignal`, text: placeUrl(s, day) }); return; }
    catch (e) { if (e.name === 'AbortError') return; }
  }
  if (window.PVAlerts && window.PVAlerts.where.inApp) return show(blob, `${s.name}: ${format} card`);
  save(blob, file.name); said('The picture has been saved to your downloads.');
}

// ------------------------------------------------------------------------------------------------ a day with friends
// The Saved list shown, on one day, as a link (lists.js shareHash): no account, and nothing kept by anyone.
const dayLong = iso => new Date(`${iso}T12:00:00Z`).toLocaleDateString('en-GB', { timeZone: 'UTC', weekday: 'long', day: 'numeric', month: 'long' });
const nextWeekend = dates => dates.find((d, i) => i > 0 && [6, 0].includes(new Date(`${d}T12:00:00Z`).getUTCDay())) || dates[0];
function tripLink(ids, day) {
  const name = `Swim on ${new Date(`${day}T12:00:00Z`).toLocaleDateString('en-GB', { timeZone: 'UTC', weekday: 'long' })}`;
  const u = new URL(`${document.documentElement.dataset.home ? `${document.documentElement.dataset.home}?view=saved` : 'saved/'}`, document.baseURI);
  return u.href + shareHash(name, ids, day);
}
const tripText = (spots, day) => `Swim on ${dayLong(day)}? ${spots.map(s => s.name).join(', ')}. Compare them here (forecasts, not water tests):`;
let tripDay = null;
function tripBlock(spots, dates) {
  const day = dates.includes(tripDay) ? tripDay : nextWeekend(dates), el = document.createElement('section');
  el.className = 'sx-trip';
  el.innerHTML = `<h2 id="sx-trip-h">Plan a swim together</h2>
    <p class="meta">Send ${spots.length === 1 ? 'this place' : `these ${spots.length} places`} for one day. Friends see each forecast side by side, with no account.</p>
    <p class="sx-row"><label class="sr" for="sx-day">Day</label><select id="sx-day">${dates.map(d => `<option value="${esc(d)}"${d === day ? ' selected' : ''}>${esc(dayLong(d))}</option>`).join('')}</select>
    <button type="button" class="btn" data-sx="trip">${window.PVAlerts && window.PVAlerts.where.touch && navigator.share ? 'Share the plan' : 'Copy the plan'}</button></p>
    <p class="meta" id="share-said" role="status"></p>`;
  el.querySelector('select').addEventListener('change', e => { tripDay = e.target.value; });
  el.querySelector('[data-sx="trip"]').addEventListener('click', async () => {
    const d = el.querySelector('select').value, url = tripLink(spots.map(s => s.id), d), text = tripText(spots, d);
    if (window.PVKeep) window.PVKeep.count('share');
    try { if (window.PVAlerts && window.PVAlerts.where.touch && navigator.share) await navigator.share({ text, url });
      else { await navigator.clipboard.writeText(`${text} ${url}`); said('Copied. Paste it into your group chat.'); } }
    catch (e) { if (e.name !== 'AbortError') said(`${text} ${url}`); }
  });
  return el;
}

// x: what app.js has just drawn (its one call, at the end of draw()).
function mount(x) {
  const app = document.getElementById('app'), main = app && app.querySelector('main'); if (!main || !x.data) return;
  const dates = window.PV.dates(x.data);
  if (x.spot && !x.spot.unlisted) {
    const row = app.querySelector('.pn-sharebtns') || (app.querySelector('[data-do="share-picture"]') || {}).parentElement;
    if (row && !row.querySelector('[data-sx="story"]')) {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'btn'; b.dataset.sx = 'story'; b.textContent = 'For a story';
      b.addEventListener('click', () => { if (window.PVKeep) window.PVKeep.count('share');
        card(x.spot, x.day, 'story', x.photo, x.data).catch(e => said(`Could not make the picture: ${e.message}.`)); });
      const after = row.querySelector('[data-do="share-picture"]'); if (after) after.after(b); else row.appendChild(b);
    }
  }
  if (x.route.view === 'saved' && !x.spot) {
    const sh = typeof readShared === 'function' ? readShared(location.hash, dates) : null;
    // A plan sent for a day the forecast no longer covers says so, rather than showing another day unexplained.
    if (sh && sh.requestedDay && !main.querySelector('.sx-missed')) main.insertAdjacentHTML('afterbegin',
      `<p class="notice sx-missed" role="note"><b>This link was for ${esc(dayLong(sh.requestedDay))}.</b> The forecast does not cover that day, so these are the levels for another day.</p>`);
    const spots = x.list.map(id => x.data.spots.find(s => s.id === id)).filter(Boolean);
    if (!sh && spots.length && !main.querySelector('.sx-trip')) {
      const at = main.querySelector('footer'); main.insertBefore(tripBlock(spots, dates), at && at.parentElement === main ? at : null);
    }
  }
}
window.PVShare = { draw, card, creditLines, mount, tripLink, tripText, nextWeekend, placeUrl };
})();
