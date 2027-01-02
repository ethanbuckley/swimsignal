// The page: Your map, Lake District, Picture. Swims are read from and kept in this browser only.
(function () {
const $ = (s, e = document) => e.querySelector(s), $$ = (s, e = document) => [...e.querySelectorAll(s)], esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const D = SWIMDATA, A = ACCESS, S = STORE, lakeOf = id => A.LAKES.find(l => l.id === id), P = new Map(D.places.map(p => [p[0], { id: p[0], n: p[1], kind: p[2], E: p[3], N: p[4], lake: p[5], area: p[6] }]));
// "Anywhere on the lake". A lake with one SwimSignal page uses that page's id, so the live journal links to it.
const whole = {}; for (const l of A.LAKES.filter(l => l.in || l.id === 'derwentwater')) { const s = [...P.values()].filter(p => p.lake === l.id); if (s.length === 1) { s[0].whole = 1; s[0].n = l.n; whole[l.id] = s[0].id; } else { whole[l.id] = 'lake-' + l.id; P.set(whole[l.id], { id: whole[l.id], n: l.n, kind: 'lake', lake: l.id, area: 'Lake District', whole: 1 }); } }
const at = id => P.get(id) || null, mem = () => { const o = {}; return { getItem: k => o[k] ?? null, setItem: (k, v) => { o[k] = v; } }; };
let own; try { localStorage.setItem('swimsignal.try', '1'); localStorage.removeItem('swimsignal.try'); own = localStorage; } catch { own = mem(); own.lost = 1; }

// An invented swimmer, kept in memory only, so looking at the example never touches real swims.
const example = mem(); [['wharfe-burnsall', '2024-07'], ['scot-lomond-milarrochy', '2024-09-01'], ['bw-ukj2100-15000', '2023'], ['bw-ukd1203-45650', '2025-06-21'], ['ullswater-glenridding', '2025-07-19'], ['buttermere', '2025-08'], ['crummock-water', '2025-08'], ['wharfe-burnsall', '2025-09-06'],
  ['bw-ukd1203-45700', '2026-05-09'], ['bw-ukd1203-45700', '2026-05-30'], ['wharfe-burnsall', '2026-06-06'], ['rydal-water', '2026-06-13'], ['grasmere', '2026-06-13'], ['loughrigg-tarn', '2026-06-14'], ['wharfe-burnsall', '2026-06-27'], ['bw-ukd1203-45650', '2026-07-04'], ['wharfe-burnsall', '2026-07-11'], ['wastwater', '2026-07-25'], ['buttermere', '2026-07-26'], ['ullswater-glenridding', '2026-07-27'],
  ['barle-tarr-steps', '2026-08-08'], ['dart-sharrah-pool', '2026-08-10'], ['bw-ukj2100-15000', '2026-08-16'], ['wharfe-burnsall', '2026-08-29'], ['bw-ukd1203-45700', '2026-09-05'], ['wharfe-burnsall', '2026-09-19'], ['bw-ukd1203-45700', '2026-10-03']].forEach(([id, when], i) => at(id) && S.add(example, { id, when, name: at(id).n }, new Date(Date.UTC(2026, 11, 20, 12, i))));
window.EXAMPLE_ARGS = () => { const W = S.waters(S.all(example), at, id => lakeOf(id).n); return { ws: W, lakes: S.challenge(W, A.IN), year: S.year(W, 2026), example: true }; };
let ex = new URLSearchParams(location.search).has('example'), where = 'lakes', opt = { kind: 'year', map: 'lakes', show: '', shape: 'story', title: '', photo: 'dusk', year: '' }, names = false, deckAt = 0, deckPhotos = {};
const PARTS = new Set((document.documentElement.dataset.parts || 'map lakes year picture print').split(' '));   // what this copy of the page offers
const SITE = document.documentElement.dataset.site || '/';   // where the live site's own pages are
const box = () => ex ? example : own, ws = () => S.waters(S.all(box()), at, id => lakeOf(id).n);
const plural = (n, a, b = a + 's') => `${n} ${n === 1 ? a : b}`;

// ---- drawings ----
const shape = (id, pad = 1) => { const { b } = PICTURE.centre(id); return `<svg viewBox="${b.x - pad} ${b.y - pad} ${b.width + 2 * pad} ${b.height + 2 * pad}" aria-hidden="true"><path d="${D.lakes[id]}"/></svg>`; };
const icon = w => w.lake ? shape(w.lake).replace('<path', '<path fill="#0b6e78"') : `<svg viewBox="0 0 40 40" aria-hidden="true" fill="none" stroke="#0b6e78" stroke-width="3" stroke-linecap="round"><path d="${w.kind === 'river' ? 'M12 6c16 6-8 14 6 20 6 3 8 5 6 9M22 4c14 7-8 14 6 20 5 3 7 6 6 9' : w.kind === 'sea' ? 'M5 16c5-6 9-6 14 0s10 6 16 0M5 27c5-6 9-6 14 0s10 6 16 0' : 'M20 9c9 0 15 5 15 11s-6 11-15 11S5 26 5 20 11 9 20 9Z'}"/></svg>`;
const NAMES = { bassenthwaite: [-11, 4, 'end'], brothers: [-7, 5, 'end'], buttermere: [13, 10], coniston: [-11, 6, 'end'], crummock: [11, 2], grasmere: [-8, 0, 'end'], loweswater: [9, 2], rydal: [12, 3], ullswater: [-14, -9, 'end'], wastwater: [12, 10], windermere: [20, 0], derwentwater: [12, 4] };
function lakesMap(list) {
  const on = new Map(list.map(w => [w.lake || w.id, w])), show = A.LAKES.filter(l => l.in || on.has(l.id));
  return `<svg viewBox="0 26 420 480" role="group" aria-label="Map of the Lake District. Choose a lake to see it."><image href="img/lakes.webp" width="480" height="580" preserveAspectRatio="none"/>${show.map(l => { const c = PICTURE.centre(l.id), n = NAMES[l.id];
    return `<g role="button" tabindex="0" data-water="${l.id}" aria-label="${esc(l.n)}, ${on.has(l.id) ? 'swum' : 'not yet'}"><circle class="hit" cx="${c.x}" cy="${c.y}" r="20"/><path class="lk in${on.has(l.id) ? ' on' : ''}" d="${D.lakes[l.id]}"/><text class="nm" x="${c.x + n[0]}" y="${c.y + n[1]}" text-anchor="${n[2] || 'start'}">${esc(l.n.replace(' Lake', '').replace(' Water', l.id === 'brothers' ? ' Water' : ''))}</text></g>`; }).join('')}
    ${list.filter(w => !w.lake && w.E > 308 && w.E < 356 && w.N > 478 && w.N < 536).map(w => `<circle class="dot" cx="${(w.E - 308) * 10}" cy="${(536 - w.N) * 10}" r="5" stroke-width="1.6" data-water="${esc(w.id)}"/>`).join('')}</svg>`;
}
const britain = list => `<svg viewBox="0 0 670 1050" role="img" aria-label="Map of Britain with ${plural(list.length, 'place')} marked. The list below has the same places."><path class="land" fill-rule="evenodd" d="${D.land}"/>${list.map(w => { const c = w.lake && PICTURE.centre(w.lake), E = c ? 308 + c.x / 10 : w.E, N = c ? 536 - c.y / 10 : w.N; return E ? `<circle class="dot" cx="${E}" cy="${1050 - N}" r="11" stroke-width="3.4"/>` : ''; }).join('')}</svg>`;

// ---- pages ----
const last = w => { const d = w.swims.map(e => e.when).filter(Boolean); return `${plural(w.swims.length, 'swim')}${d.length ? `, ${w.swims.length > 1 ? 'latest ' : ''}${S.say(d[0])}` : ', day not noted'}`; };
const seg = (name, val, list) => `<div class="seg">${list.map(([v, t]) => `<label><input type="radio" name="${name}" value="${v}"${v === val ? ' checked' : ''}>${t}</label>`).join('')}</div>`;
const fullYears = L => !PARTS.has('year') ? [] : S.years(L).filter(y => y.n >= S.YEAR_FROM).map(y => y.y), theYear = L => { const Y = fullYears(L); return Y.includes(opt.year) ? opt.year : Y[0] || ''; };
const linkBtn = (href, t, go) => `<a class="btn${go ? ' go' : ''}" href="${href}">${t}</a>`;
function map() {
  const L = ws(), f = S.firsts(L), y = theYear(L), Y = y && S.year(L, y);
  return `<div class="two wide"><div class="head big"><div class="head"><h1>${L.length ? `${plural(L.length, 'place')} you have swum` : 'Where have you swum?'}</h1>
    <p>${L.length ? 'Kept in this browser. Nobody else can see it.' : 'Mark a place and it goes on your map. It is kept in this browser, and nobody else can see it.'}</p></div>
    <div class="btns"><button class="btn go" data-mark>Mark a swim</button>${L.length ? linkBtn('#picture', 'Make a picture') : '<button class="btn" data-ex>See an example</button>'}</div>
    ${seg('where', where, [['lakes', 'Lake District'], ['britain', 'Britain']])}<div class="mapbox ${where}">${where === 'lakes' ? lakesMap(L) : britain(L)}</div>
    <p class="small muted">${where === 'lakes' ? 'Tap a lake to see it or mark it. Orange lakes are ones you have swum. White ones are lakes in the challenge that you have not. ' : ''}Contains OS data © Crown copyright and database right 2026.</p></div>
    <div class="head side">${y ? `<a class="tease" href="#year"><span class="serif">Your ${y}</span><span>${plural(Y.swims, 'swim')} in ${plural(Y.ws.length, 'place')}</span><span class="arrow" aria-hidden="true">See it</span></a>` : ''}
    ${L.length ? `<section><h2>Your places</h2><ul class="rows">${L.map((w, i) => `<li${i > 5 ? ' class="more" hidden' : ''}><button class="row" data-water="${esc(w.id)}"><span class="ico">${icon(w)}</span><span><b>${esc(w.n)}</b><span class="n">${last(w)}</span></span><span aria-hidden="true">›</span></button></li>`).join('')}</ul>${L.length > 6 ? `<button class="btn" data-all>Show all ${L.length}</button>` : ''}</section>` : ''}
    ${f.length ? `<section><h2>Your firsts</h2><dl class="firsts">${f.map(x => `<div><dt>${x.t}</dt><dd>${esc(x.n)}<span>${S.say(x.when)}</span></dd></div>`).join('')}</dl><p class="small muted">From the swims you gave a date.</p></section>` : ''}
    ${passport()}${copies(L)}</div></div>`;
}
// The live site's own swim passport, worked out by its own code (passport.js), from the same journal.
function passport() {
  if (typeof passportFrom !== 'function' || typeof journalEntries !== 'function') return '';
  const list = journalEntries(box().getItem(S.SWIMS)); if (!list.length) return '';
  const p = passportFrom(list, id => { const q = /^lake-/.test(id) ? null : at(id); return q && (q.kind === 'lake' || q.kind === 'river') ? q.kind : null; }, ex ? {} : passportNow()), got = PASSPORT_BADGES.filter(b => p.earned[b.id]);
  return `<section><h2>Your swim passport</h2>${got.length ? `<ul class="badges">${got.map(b => `<li><b>${esc(b.name)}</b><span>${S.say(p.earned[b.id])}</span></li>`).join('')}</ul>` : '<p>No badges yet.</p>'}
    <p class="small muted">The same passport as on your Saved page. Swims you gave a day go into your swim journal there too. Swims without a day stay on this map only.</p>${ex ? '' : `<p><a href="${SITE}saved/#journal">Open your journal and passport</a></p>`}</section>`;
}
const copies = L => ex || typeof journalFile !== 'function' ? '' : `<section><h2>Keep a copy</h2><p class="small muted">Clearing this browser's data deletes your swims. Safari can also delete them if you browse for a week without coming back here. A copy is a file of your swims, notes and journal photos, so keep it private. You can add it on another phone or browser.</p><div class="btns">${L.length ? '<button class="btn" data-copy>Save a copy</button>' : ''}<button class="btn" data-load>Add from a copy</button><input type="file" id="copyfile" accept=".json,application/json" hidden></div></section>`;

function lakes() {
  const C = S.challenge(ws(), A.IN), n = C.filter(l => l.done).length;
  return `<div class="two"><div class="head"><h1>${n === C.length ? 'All eleven lakes' : n ? `${n} of ${C.length} lakes` : 'Eleven lakes to explore'}</h1><p>These are the Lake District lakes where the park authority says you may swim. There is no deadline and no order. Each lake counts once, however short the swim. Nothing extra is earned for cold or distance.</p>${n ? `<div class="btns"><button class="btn go" data-pic="lakes">Make a picture of it</button></div>` : ''}</div>
    <p class="care">Allowed does not mean safe on the day. Look at the lake's forecast and the signs at the water before you go in.</p></div>
    <ul class="grid">${C.map(l => `<li><button class="lake${l.done ? ' on' : ''}" data-water="${l.id}">${shape(l.id, .4)}<span class="t"><b>${esc(l.n)}</b><span>${l.done ? (l.first ? S.say(l.first) : 'Swum') : l.held ? 'On your map only' : 'Not yet'}</span></span></button></li>`).join('')}</ul>
    <section><h2>Why these eleven</h2><p>The authority's guide lists sixteen lakes. These five are left out.</p><ul class="why">${A.OUT.map(l => `<li><b>${esc(l.n)}.</b> ${esc(l.why)} <a href="${l.u}" target="_blank" rel="noopener">${l.by || 'Park authority'}</a></li>`).join('')}</ul>
    <p class="small muted">Read on ${A.READ}. Rules change, so the signs at the lake come first. If you have swum in Derwentwater, you can still put it on your map.</p></section>`;
}

// ---- photos: SwimSignal's, the person's own, and those already in their journal. A person's photo is read in this page and never sent. ----
const mine = []; let journalPics = [], picsFor = '';
const allPhotos = () => [...mine, ...(ex ? [] : journalPics), ...PICTURE.PHOTOS], photoOf = id => allPhotos().find(p => p.id === id) || PICTURE.PHOTOS[0];
async function openPhoto(p) {   // gives { src } or { img }, ready to draw
  if (p.img || p.src) return p;
  const r = (await jnPhotoGet([p.key]))[p.key]; if (!r) throw Error('That journal photo could not be opened.'); return Object.assign(p, { img: await shrink(jnBlob(r, 'full')) });
}
async function shrink(b) {   // turned the right way up and no larger than a picture needs. Drawing it again leaves out the location and other details in the file.
  const u = URL.createObjectURL(b), i = new Image(); i.src = u; try { await i.decode(); } catch { URL.revokeObjectURL(u); throw Error('That photo could not be read here. A JPEG or PNG works in any browser.'); }
  const k = Math.min(1, 2400 / Math.max(i.naturalWidth, i.naturalHeight)), c = document.createElement('canvas'); c.width = Math.round(i.naturalWidth * k); c.height = Math.round(i.naturalHeight * k); const g = c.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(i, 0, 0, c.width, c.height); URL.revokeObjectURL(u); return c;
}
const thumbOf = c => { const k = 266 / c.height, t = document.createElement('canvas'); t.width = 150; t.height = 266; const w = c.width * k, m = Math.max(1, 150 / w); t.getContext('2d').drawImage(c, (150 - w * m) / 2, (266 - 266 * m) / 2, w * m, 266 * m); return t.toDataURL('image/jpeg', .8); };
async function findJournalPics() {   // small copies of the latest journal photos, shown once each time the journal changes
  if (ex || typeof jnPhotoGet !== 'function') return; const list = journalNow().filter(e => e.photos).sort((a, b) => (a.date < b.date ? 1 : -1)), tag = list.map(e => e.key + e.photos).join(); if (tag === picsFor) return; picsFor = tag;
  const keys = list.flatMap(e => Array.from({ length: e.photos }, (_, n) => [`${e.key}-${n}`, e])).slice(0, 12); try { const got = await jnPhotoGet(keys.map(k => k[0])); journalPics.forEach(p => URL.revokeObjectURL(p.thumb)); journalPics = keys.filter(([k]) => got[k]).map(([k, e]) => ({ id: 'j:' + k, key: k, own: 1, where: `your journal, ${S.say(e.date)}`, thumb: URL.createObjectURL(jnBlob(got[k], 'thumb')) })); } catch { journalPics = []; }
  if (journalPics.length && $('#photos')) drawPhotos();
}
const strip = () => `<div class="f" id="photobox"><span class="lbl" id="ph-l">Photo behind it</span><div class="photos" id="photos" role="group" aria-labelledby="ph-l"></div><div id="mover"></div><input type="file" id="own" accept="image/*" hidden><p class="small muted">Your photo stays in this browser. It may show people or where you were, so look at it before you share.</p></div>`;
const picked = () => page() === 'year' ? deckPhotos[deckNow()[deckAt]] || DECK_PHOTO[deckNow()[deckAt]] : opt.photo;
function drawPhotos() { const now = picked(), h = $('#photos'); if (!h) return; const x = h.scrollLeft;
  h.innerHTML = `<button type="button" class="ph add" data-own><span aria-hidden="true">+</span>Your photo</button>${allPhotos().map(p => `<button type="button" class="ph" data-photo="${esc(p.id)}" aria-pressed="${p.id === now}" aria-label="${p.own ? 'Your photo' : 'SwimSignal photo'}: ${esc(p.where)}" style="background-image:url('${p.thumb}')"></button>`).join('')}`; h.scrollLeft = x;
  const p = photoOf(now); $('#mover').innerHTML = p.own ? `<label class="lbl" for="move" style="font-weight:500">Move the photo</label><input type="range" id="move" min="0" max="100" value="${Math.round((p.at ?? .5) * 100)}">` : ''; }

// ---- making pictures ----
const args = () => { const L = ws(), y = theYear(L); return { ws: L, lakes: S.challenge(L, A.IN), year: y ? S.year(L, y) : null, example: ex }; };
async function make(o) { const p = o.kind === 'map' && (o.map === 'lakes' || o.shape === 'print') ? { src: '' } : await openPhoto(photoOf(o.photo)), r = await PICTURE.draw({ ...o, photo: { src: p.src, img: p.img, at: p.at ?? .5 } }); return { ...r, shape: o.shape, b: await PICTURE.blob(r.canvas, 'image/jpeg', .92) }; }
const altOf = (o, r) => `${r.text}${o.year && o.kind !== 'map' && o.kind !== 'lakes' ? ` ${plural(o.year.swims, 'swim')} in ${plural(o.year.ws.length, 'place')} in ${o.year.y}.` : ''}`;
const SAYS = { count: 'Shows numbers only, and nothing about where.', marks: 'Anyone who sees it can tell where you swim.', names: 'Anyone who sees it can read where you swim.' }, SHOWN = { count: 'Numbers only', marks: 'Places marked', names: 'Places named' };
const canShare = () => !!(!window.claude && navigator.canShare && navigator.share);   // the private page's frame refuses sharing
const emptyPage = (h, p) => `<div class="head"><h1>${h}</h1><p>${p}</p><div class="btns"><button class="btn go" data-mark>Mark a swim</button></div></div>${ex ? '' : `<button class="tease" data-ex><span class="serif">${PARTS.has('year') ? 'My year in the water' : 'Your swims, in a picture'}</span><span>See an example, with an invented swimmer</span><span class="arrow" aria-hidden="true">See it</span></button>`}`;

const KINDS = L => [...(theYear(L) ? [['year', 'Year']] : []), ...(S.challenge(L, A.IN).some(l => l.done) ? [['lakes', 'Lakes']] : []), ['map', 'Map']];
function tidy(L) { const k = KINDS(L).map(x => x[0]); if (!k.includes(opt.kind)) opt.kind = k[0]; if (opt.kind !== 'map' && opt.shape === 'print') opt.shape = 'story'; opt.show = PICTURE.showOf(opt.kind, opt.show); }
function picture() {
  const L = ws(); if (!L.length) return emptyPage('Make a picture', 'Mark a swim first. Then you can turn your swims into a picture to share.'); tidy(L);
  const night = opt.kind === 'map' && (opt.map === 'lakes' || opt.shape === 'print'), share = canShare() && opt.shape !== 'print';
  return `<div class="two pics"><div class="head"><h1>Make a picture</h1><div class="pic" id="pic"><p class="muted">Drawing the picture.</p></div>
    <div class="btns act">${share ? '<button type="button" class="btn go" data-send>Share</button>' : ''}<button type="button" class="btn${share ? '' : ' go'}" data-save>${opt.shape === 'print' ? 'Save A3 page (PDF)' : 'Save picture'}</button></div><p class="small muted" id="said" role="status"></p></div>
    <form class="head opts" id="opts"><fieldset class="f"><legend>Picture of</legend>${seg('kind', opt.kind, KINDS(L).map(([k, t]) => [k, k === 'year' ? `Your ${theYear(L)}` : k === 'lakes' ? 'Eleven lakes' : 'Your map']))}</fieldset>
    ${opt.kind === 'map' ? `<fieldset class="f"><legend>Map</legend>${seg('map', opt.map, [['lakes', 'Lake District'], ['britain', 'Britain']])}</fieldset>` : ''}
    <fieldset class="f"><legend>What it shows</legend>${seg('show', opt.show, PICTURE.SHOWS[opt.kind].map(v => [v, SHOWN[v]]))}<p class="small muted">${SAYS[opt.show]}</p></fieldset>
    <fieldset class="f"><legend>Shape</legend>${seg('shape', opt.shape, [['story', 'Phone story'], ['post', 'Post'], ...(opt.kind === 'map' && PARTS.has('print') ? [['print', 'A3 print']] : [])])}</fieldset>
    ${night ? '' : strip()}
    <div class="f"><label for="title">Your own words at the top</label><input class="in" id="title" name="title" maxlength="60" autocomplete="off" placeholder="${esc(PICTURE.title({ ...args(), ...opt }).replace('\n', ' '))}" value="${esc(opt.title)}"></div>
    <p class="small muted">The picture is made in this browser. Exact days and your notes are never on it.</p></form></div>`;
}
let turn = 0, made = null, url = '';
async function redraw() {
  const my = ++turn, pic = $('#pic'); if (!pic) return; made = null; const o = { ...args(), ...opt, year: args().year };
  try { const r = await make(o); if (my !== turn) return; made = r; URL.revokeObjectURL(url); url = URL.createObjectURL(r.b); const i = new Image(); i.src = url; i.alt = altOf(o, r); await i.decode().catch(() => {}); if (my !== turn) return; pic.replaceChildren(i);
    $('#said').textContent = `${r.missed ? `${plural(r.missed, 'name')} did not fit, so ${r.missed === 1 ? 'it is' : 'they are'} left off. ` : ''}${matchMedia('(pointer:coarse)').matches && o.shape !== 'print' ? 'You can also press and hold the picture to save it.' : ''}`;
  } catch (e) { if (my === turn) { pic.textContent = ''; $('#said').textContent = e.message; } }
}

// ---- the year: a set of pictures to look through, keep or share ----
const DECK_PHOTO = { cover: 'mist', swims: 'dusk', places: 'ripples', new: 'sea', lakes: 'stream' }, DECK_SAYS = { cover: 'Opening', swims: 'Your swims, month by month', places: 'Lakes, rivers and beaches', new: 'Places new to you', lakes: 'The eleven lakes' };
const upTo = (L, y) => L.map(w => ({ ...w, swims: w.swims.filter(e => !e.when || e.when.slice(0, 4) <= y) })).filter(w => w.swims.length);
const deckNow = () => { const L = ws(), y = theYear(L); if (!y) return []; const Y = S.year(L, y); return ['cover', 'swims', 'places', ...(Y.fresh.length ? ['new'] : []), ...(S.challenge(upTo(L, y), A.IN).some(l => l.done) ? ['lakes'] : [])]; };
function year() {
  const L = ws(), Y = fullYears(L), y = theYear(L); if (!y) { const now = S.years(L)[0]; return emptyPage('Your year in the water', `A yearly summary appears here when a year has ${PICTURE.low(S.YEAR_FROM)} swims marked. ${now ? `You have marked ${PICTURE.low(now.n)} in ${now.y}. ` : ''}Past swims count, so you can add the ones you remember.`); }
  deckAt = Math.min(deckAt, deckNow().length - 1); const share = canShare();
  return `<div class="head"><h1>Your ${y} in the water</h1><p>A set of pictures made from the swims on your map.</p>${Y.length > 1 ? `<div style="max-width:420px">${seg('year', y, Y.slice(0, 4).map(v => [v, v]))}</div>` : ''}</div>
    <div class="deckwrap"><div class="deck" id="deck" tabindex="0" role="group" aria-label="Pictures of your ${y}">${deckNow().map((k, i) => `<button type="button" class="card" data-card="${i}" aria-pressed="${i === deckAt}" aria-label="Picture ${i + 1}: ${DECK_SAYS[k]}"><span class="muted">Drawing</span></button>`).join('')}</div></div>
    <div class="two"><div class="head opts"><p class="lbl" id="which" role="status"></p>${strip()}</div>
    <div class="head opts"><fieldset class="f"><legend>What the set shows</legend>${seg('names', names ? 'names' : 'count', [['count', 'Numbers only'], ['names', 'Places named']])}<p class="small muted" id="says">${SAYS[names ? 'names' : 'count']}</p></fieldset>
    <div class="btns">${share ? '<button type="button" class="btn go" data-send>Share this one</button><button type="button" class="btn" data-sendall>Share the set</button>' : ''}<button type="button" class="btn${share ? '' : ' go'}" data-save>Save this one</button>${share ? '' : '<button type="button" class="btn" data-saveall>Save the set</button>'}</div>
    <p class="small muted">Want it all in one? <button type="button" class="link" data-pic="year">Make a single picture of your year</button>.</p></div></div>`;
}
let deckTurn = 0, deck = [], deckUrls = [];
async function drawDeck(only = -1) {
  const my = ++deckTurn, K = deckNow(), L = ws(), y = theYear(L), base = args(), lk = S.challenge(upTo(L, y), A.IN); if (only < 0) deck = []; nameCard();
  for (const i of only < 0 ? K.map((_, i) => i).sort((a, b) => Math.abs(a - deckAt) - Math.abs(b - deckAt)) : [only]) {
    const k = K[i]; try { const o = { ...base, lakes: lk, kind: k, shape: 'story', show: names ? 'names' : 'count', title: '', photo: deckPhotos[k] || DECK_PHOTO[k] }, r = await make(o); if (my !== deckTurn || page() !== 'year') return; deck[i] = { b: r.b, shape: 'story' }; r.canvas.width = 0; URL.revokeObjectURL(deckUrls[i]); deckUrls[i] = URL.createObjectURL(r.b);
      const im = new Image(); im.src = deckUrls[i]; im.alt = ''; await im.decode().catch(() => {}); const c = $(`[data-card="${i}"]`); if (c) { c.replaceChildren(im); c.setAttribute('aria-label', `Picture ${i + 1}: ${altOf(o, r)}`); }
    } catch (e) { const c = $(`[data-card="${i}"]`); if (c) c.textContent = e.message; } }
}
function nameCard() { const K = deckNow(); $$('.card').forEach((c, i) => c.setAttribute('aria-pressed', i === deckAt)); const w = $('#which'); if (w) w.textContent = `${deckAt + 1} of ${K.length}. ${DECK_SAYS[K[deckAt]]}`; made = deck[deckAt] || null; drawPhotos(); }
const pickCard = i => { deckAt = i; nameCard(); const c = $(`[data-card="${i}"]`), d = $('#deck'); d.scrollTo({ left: c.offsetLeft - (d.clientWidth - c.offsetWidth) / 2, behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth' }); };
const chosen = () => page() === 'year' ? deck[deckAt] : made;
const nameFor = (m, i) => m.shape === 'print' ? 'my-swims-a3.pdf' : page() === 'year' ? `my-year-${theYear(ws())}-${i + 1}.jpg` : 'my-swims.jpg';
const file = async (m, i = deckAt) => m.shape === 'print' ? new File([await PICTURE.pdf(m.canvas)], nameFor(m, i), { type: 'application/pdf' }) : new File([m.b], nameFor(m, i), { type: 'image/jpeg' });
async function save(files, said) {
  if (window.claude) { const host = await window.claude.use('downloads'); if (!host) return toast('Files cannot be saved here. Press and hold the picture instead.'); try { for (const f of files) await host.save({ filename: f.name, data: f }); toast(said); } catch { toast('It was not saved.'); } return; }
  for (const f of files) { const a = document.createElement('a'); a.href = URL.createObjectURL(f); a.download = f.name; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 60000); await new Promise(y => setTimeout(y, 250)); } toast(said);
}
async function send(files) { if (!navigator.canShare({ files })) return toast('This browser cannot share these files. Save them instead.'); try { await navigator.share({ files }); } catch (x) { if (x.name !== 'AbortError') toast('It could not be shared. Save it instead.'); } }

// ---- a copy: the live journal's own file and reader, with the undated swims beside it ----
async function saveCopy() {
  const list = journalNow(), photos = {}; try { for (const [k, r] of Object.entries(await jnPhotoGet(list.flatMap(e => Array.from({ length: e.photos }, (_, n) => `${e.key}-${n}`))))) photos[k] = { type: r.type, full: `data:${r.type};base64,${jnB64(r.full)}`, thumb: `data:${r.type};base64,${jnB64(r.thumb)}` }; } catch { /* the swims without their photos */ }
  const n = `swimsignal-journal-${S.local()}.json`, v = { ...JSON.parse(journalFile(list, photos)), been: S.been(own) }; await save([new File([JSON.stringify(v, null, 1)], n, { type: 'application/json' })], `${plural(list.length + v.been.length, 'swim')} saved in a copy.`);
}
async function loadCopy(f) {
  let text = '', v = {}; try { text = await f.text(); v = JSON.parse(text); } catch { return toast('That file could not be read.'); } const got = journalRead(text); if (!got) return toast('That is not a copy of a SwimSignal journal.');
  const have = journalNow(), r = journalMerge(have, got.swims); let lost = 0; for (const e of r.added) if (e.photos) try { await jnPhotoPut(e.key, got.photos[e.key].slice(0, e.photos).map(p => ({ type: p.type, full: jnUnB64(p.full), thumb: jnUnB64(p.thumb) }))); } catch { lost += e.photos; e.photos = 0; }
  const b = S.addBeen(own, v.been); if (b < 0 || (r.added.length && !journalKeep([...have, ...r.added]))) return toast('This browser could not keep them.'); show(); const n = r.added.length + b; toast(`${n ? plural(n, 'swim') + ' added.' : 'Those swims are already here.'}${lost ? ` ${plural(lost, 'photo')} could not be kept.` : ''}`);
}

const PAGES = { map: ['Map', map], lakes: ['Lakes', lakes], year: ['Year', year], picture: ['Picture', picture] }, ICON = { map: 'M9 4 3 6.5v13.5l6-2.5 6 2.5 6-2.5V4l-6 2.5L9 4ZM9 4v13.5M15 6.5V20', lakes: 'M3 9c3-3 6-3 9 0s6 3 9 0M3 16c3-3 6-3 9 0s6 3 9 0', year: 'M5 5h14v15H5zM5 10h14M9 3v4M15 3v4', picture: 'M4 5h16v14H4zM4 16l5-5 4 4 3-3 4 4' };
for (const k of Object.keys(PAGES)) if (!PARTS.has(k)) delete PAGES[k];
const page = () => PAGES[location.hash.slice(1)] ? location.hash.slice(1) : 'map';
function show(top) {
  const p = page(); $('#nav').style.setProperty('--n', Object.keys(PAGES).length); $('#nav').innerHTML = Object.entries(PAGES).map(([k, [t]]) => `<a href="#${k}"${k === p ? ' aria-current="page"' : ''}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${ICON[k]}"/></svg>${t}</a>`).join('');
  $('#private').innerHTML = ex ? 'Example. The swimmer and the swims are invented. <button data-ex>Use my own swims</button>' : own.lost ? 'This browser is not keeping data, so your swims go when you close the page.' : '';
  $('#main').innerHTML = PAGES[p][1](); document.body.dataset.page = p; document.title = `${{ map: 'Your swims', lakes: 'Eleven lakes', year: 'Your year', picture: 'Make a picture' }[p]} · SwimSignal`; if (p === 'picture') { drawPhotos(); redraw(); } if (p === 'year' && $('#deck')) { watchDeck(); drawDeck(); } if (p === 'picture' || p === 'year') findJournalPics(); if (top) { scrollTo(0, 0); $('#main').focus({ preventScroll: true }); }
}
const again = sel => { const y = scrollY; show(); scrollTo(0, y); const e = $(sel); if (e) e.focus({ preventScroll: true }); };
function watchDeck() { const d = $('#deck'); let t; d.addEventListener('scroll', () => { clearTimeout(t); t = setTimeout(() => { if (d.scrollWidth - d.clientWidth < 40) return; const mid = d.scrollLeft + d.clientWidth / 2, near = $$('.card').map((c, i) => [Math.abs(c.offsetLeft + c.offsetWidth / 2 - mid), i]).sort((a, b) => a[0] - b[0])[0][1]; if (near !== deckAt && matchMedia('(max-width:819px)').matches) { deckAt = near; nameCard(); } }, 90); }, { passive: true }); }

// ---- sheets ----
const sheet = $('#sheet'), open = (html, tall) => { sheet.classList.toggle('tall', !!tall); sheet.innerHTML = `<div class="sh">${html}</div>`; if (!sheet.open) sheet.showModal(); sheet.scrollTop = 0; }, close = () => sheet.open && sheet.close();
const topbar = t => `<div class="top"><h2 id="sheet-h">${t}</h2><button class="x" data-close aria-label="Close">×</button></div>`;
const fold = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^a-z0-9]+/g, ' ').trim();
const idx = [...P.values()].map(p => ({ p, k: fold(`${p.n} ${p.n.replace('Derwent Water', 'Derwentwater')}`) }));
function find(q) { const w = fold(q).split(' ').filter(Boolean); if (!w.length) return [...P.values()].filter(p => p.whole && p.lake !== 'derwentwater'); return idx.filter(x => w.every(t => (' ' + x.k).includes(' ' + t))).sort((a, b) => (b.p.whole || 0) - (a.p.whole || 0) || (b.k.startsWith(w[0]) - a.k.startsWith(w[0])) || a.k.length - b.k.length).slice(0, 25).map(x => x.p); }
const hits = l => l.length ? l.map(p => `<li><button type="button" data-pick="${esc(p.id)}">${esc(p.n)}<span>${p.whole ? 'Anywhere on the lake' : esc({ river: 'River', lake: 'Lake', sea: 'Seaside' }[p.kind] || '') + (p.kind === 'sea' ? '' : ', ' + esc(p.area))}</span></button></li>`).join('') : '<li class="muted" style="padding:14px 0">No place by that name. SwimSignal lists places in Britain only on this map.</li>';
function choose() { open(`${topbar('Where did you swim?')}<div class="f"><label for="q">Lake, river or beach</label><input class="in" id="q" type="search" autocomplete="off" enterkeyhint="search"></div><ul class="hits" id="hits">${hits(find(''))}</ul>`, true); $('#q').focus(); }
function whenSheet(id) {
  const p = at(id), t = S.local(); open(`${topbar(esc(p.n))}<form id="when" class="head" style="gap:18px" data-id="${esc(id)}"><fieldset class="f"><legend>When was it?</legend>${seg('k', 'day', [['day', 'The day'], ['month', 'The month'], ['none', 'Not sure']])}</fieldset>
    <div class="f" id="wf"><label for="w">Day</label><input class="in" id="w" type="date" max="${t}" value="${t}"></div>
    <div class="f"><label for="note">A line to remember it by</label><textarea class="in" id="note" rows="2" maxlength="280"></textarea><p class="small muted">Optional. Only you see it, and it is never on a picture.</p></div>
    <p class="small" id="todaysay"></p><p class="err" id="err" role="alert"></p><button class="btn go">Put it on my map</button></form>`); todaySay();
}
const pageOf = s => `${SITE}${/^bw-/.test(s.id) && s.kind === 'sea' || /^(England|Wales|Scotland)$/.test(s.area) ? 'water/' + s.id.replace(/^bw-/, '') : 'spot/' + s.id}/`;
// A swim logged today on the place's own page keeps that day's forecast with it. This sheet cannot, so it says so.
function todaySay() { const h = $('#todaysay'), f = $('#when'), w = $('#w'); if (!h) return; const p = at(f.dataset.id), on = w && w.type === 'date' && w.value === S.local() && !p.id.startsWith('lake-') && pageOf(p).includes('/spot/'); h.innerHTML = on ? `Swam today? Log it on <a href="${pageOf(p)}" target="_blank" rel="noopener">its own page</a> and the day's forecast is kept with it. It shows here too.` : ''; }
const YEARS = () => { const y = +S.local().slice(0, 4); return Array.from({ length: 60 }, (_, i) => y - i); };
function whenField(k) { const t = S.local(); $('#wf').innerHTML = k === 'day' ? `<label for="w">Day</label><input class="in" id="w" type="date" max="${t}" value="${t}">` : k === 'month' ? `<span class="lbl">Month and year</span><div style="display:grid;grid-template-columns:1fr 1fr;gap:10px"><select class="in" id="m" aria-label="Month"><option value="">Only the year</option>${Array.from({ length: 12 }, (_, i) => `<option value="${String(i + 1).padStart(2, '0')}">${new Date(2000, i, 1).toLocaleDateString('en-GB', { month: 'long' })}</option>`).join('')}</select><select class="in" id="y" aria-label="Year">${YEARS().map(y => `<option>${y}</option>`).join('')}</select></div>` : '<p class="small muted">It goes on your map without a date.</p>'; }
function water(id) {
  const w = ws().find(x => x.id === id), l = lakeOf(id), p = at(id), n = w ? w.n : l ? l.n : p.n, c = l && l.in && S.challenge(ws(), A.IN).find(x => x.id === id), spots = l ? [...P.values()].filter(x => x.lake === id && !x.id.startsWith('lake-')) : p ? [p] : [];
  open(`${topbar(esc(n))}${w ? `<ul class="swims">${w.swims.map(e => { const q = at(e.id), more = [w.lake && q && !q.whole ? q.n.replace(/^[^,]*, /, '') : '', e.note].filter(Boolean).join('. '); return `<li><span>${S.say(e.when).replace(/^d/, 'D')}${more ? `<span class="small muted" style="display:block">${esc(more)}</span>` : ''}</span><button data-del="${esc(e.key)}" aria-label="Remove the swim, ${S.say(e.when)}">Remove</button></li>`; }).join('')}</ul>` : ''}
    ${c && c.held ? '<p>The forecast that day was high risk or above, so this swim is on your map but does not count towards the challenge.</p>' : ''}
    ${l ? `<div class="head"><p>${l.in ? `The park authority's guide says "${esc(l.says)}". ${esc(l.note)}` : esc(l.why)}</p><p class="small muted"><a href="${l.in ? A.GUIDE : l.u}" target="_blank" rel="noopener">${l.in ? 'Lakes activities guide' : 'Source'}</a>, read on ${A.READ}.</p></div>` : ''}
    <button class="btn go" data-pick="${esc(l ? whole[id] : id)}">${w ? 'Mark another swim here' : 'Mark a swim here'}</button>
    ${spots.length ? `<div class="head"><h3>Before you go</h3><ul class="small">${spots.map(s => `<li style="padding:7px 0"><a href="${pageOf(s)}" target="_blank" rel="noopener">${esc(s.n)} on SwimSignal</a></li>`).join('')}</ul></div>` : ''}`);
}
let undo = null, tt; const toast = (t, u) => { undo = u; $('#toast').innerHTML = `<span>${esc(t)}</span>${u ? '<button data-undo>Undo</button>' : ''}`; clearTimeout(tt); tt = setTimeout(() => { $('#toast').innerHTML = ''; }, u ? 9000 : 4500); };

document.addEventListener('click', async e => {
  const b = e.target.closest('button,[data-water]'); if (!b) { if (e.target === sheet) close(); return; } const d = b.dataset;
  if ('mark' in d) choose(); else if ('close' in d) close(); else if (d.pick) whenSheet(d.pick); else if (d.water) water(d.water);
  else if ('ex' in d) { ex = !ex; deckAt = 0; opt.show = ''; show(true); }
  else if ('all' in d) { const first = $('.more'); $$('.more').forEach(x => { x.hidden = false; }); b.remove(); first.querySelector('button').focus(); }
  else if (d.pic) { opt.kind = d.pic; opt.show = ''; location.hash = 'picture'; }
  else if (d.del) { const g = S.remove(box(), d.del); close(); show(); toast('Swim removed.', () => S.restore(box(), g)); }
  else if ('undo' in d && undo) { undo(); show(); toast('Put back.'); }
  else if (d.card) pickCard(+d.card);
  else if ('own' in d) $('#own').click();
  else if (d.photo) { usePhoto(d.photo); $(`[data-photo="${CSS.escape(d.photo)}"]`)?.focus(); }
  else if ('copy' in d) saveCopy(); else if ('load' in d) $('#copyfile').click();
  else if ('save' in d || 'send' in d) { const m = chosen(); if (!m) return toast('The picture is still being drawn.'); const f = await file(m); 'send' in d ? send([f]) : save([f], 'Saved.'); }
  else if ('saveall' in d || 'sendall' in d) { if (deck.filter(Boolean).length < deckNow().length) return toast('The pictures are still being drawn.'); const F = await Promise.all(deck.map((m, i) => file(m, i))); 'sendall' in d ? send(F) : save(F, `${F.length} pictures saved.`); }
});
function usePhoto(id) { if (page() === 'year') { deckPhotos[deckNow()[deckAt]] = id; drawPhotos(); drawDeck(deckAt).then(() => { made = deck[deckAt]; }); } else { opt.photo = id; drawPhotos(); redraw(); } }
document.addEventListener('keydown', e => { const g = e.target.closest && e.target.closest('g[data-water]'); if (g && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); water(g.dataset.water); } if (e.target.closest && e.target.closest('#deck') && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) { e.preventDefault(); pickCard(Math.max(0, Math.min(deckNow().length - 1, deckAt + (e.key === 'ArrowRight' ? 1 : -1)))); } });
let later; const soon = (f, ms) => { clearTimeout(later); later = setTimeout(f, ms); };
document.addEventListener('input', e => { const t = e.target; if (t.id === 'q') $('#hits').innerHTML = hits(find(t.value)); if (t.id === 'title') { opt.title = t.value; soon(redraw, 350); } if (t.id === 'w') todaySay(); if (t.id === 'move') { photoOf(picked()).at = t.value / 100; soon(() => page() === 'year' ? drawDeck(deckAt) : redraw(), 120); } });
document.addEventListener('change', async e => { const t = e.target, { name, value } = t;
  if (t.id === 'own' && t.files[0]) { try { const img = await shrink(t.files[0]), p = { id: 'm' + mine.length, own: 1, where: `added ${mine.length + 1}`, img, thumb: thumbOf(img), at: .5 }; mine.unshift(p); usePhoto(p.id); } catch (x) { toast(x.message); } t.value = ''; return; }
  if (t.id === 'copyfile' && t.files[0]) { const f = t.files[0]; t.value = ''; return loadCopy(f); }
  const back = `input[name=${name}][value="${value}"]`;
  if (name === 'where') { where = value; again(back); } if (name === 'k') { whenField(value); todaySay(); } if (name === 'year') { opt.year = value; deckAt = 0; again(back); } if (name === 'names') { names = value === 'names'; $('#says').textContent = SAYS[value]; drawDeck(); }
  if (['kind', 'map', 'show', 'shape'].includes(name)) { opt[name] = value; if (name === 'kind') { opt.show = ''; opt.title = ''; } again(back); } });
document.addEventListener('submit', e => { e.preventDefault(); if (e.target.id !== 'when') return; const id = e.target.dataset.id, k = $('input[name=k]:checked').value, when = k === 'day' ? $('#w').value || '?' : k === 'none' ? '' : $('#y').value + ($('#m').value ? '-' + $('#m').value : '');
  const p = at(id), before = S.challenge(ws(), A.IN).filter(l => l.done).length, r = S.add(box(), { id, when, name: p.n, note: $('#note').value }); if (!r.ok) { $('#err').textContent = r.say; return; }
  const after = S.challenge(ws(), A.IN).filter(l => l.done).length; close(); show(); toast(r.same ? 'That one is already on your map.' : after > before ? (after === A.IN.length ? 'That is all eleven lakes.' : `${p.n.split(',')[0]} is on your map. ${after} of ${A.IN.length} lakes.`) : `${p.n.split(',')[0]} is on your map.`, r.same ? null : () => S.remove(box(), r.key)); });
addEventListener('hashchange', () => { close(); show(true); }); addEventListener('storage', () => show()); show();
})();
