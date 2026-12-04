// A long page's sections as folds, on a phone only (docs/DESIGN.md, "Method and Accuracy fold their sections on a
// phone", 4 December 2026). The build puts this script in a page whose <main> says data-sections="fold"
// (build_site.with_phone_nav). Without it, and from 620 px, every section is open as written.
// Each section's heading becomes a button that opens it. A link to anything inside a section opens that section first,
// whether it is the address the page was opened at or a link pressed on the page. "Open every section" is for a search
// of the page, which cannot see inside a closed section in every browser.
(function () {
  var main = document.querySelector('main[data-sections="fold"]');
  if (!main || !window.matchMedia || !matchMedia('(max-width: 619px)').matches) return;
  var open = new Set(), all = false;
  var key = function (s) { return s.id || (s.querySelector('h2') || {}).textContent || ''; };
  var heads = function () { return [].filter.call(main.querySelectorAll('section > h2:first-child'), function (h) {
    return !h.parentElement.classList.contains('summary') && !h.closest('#top'); }); };
  function dress() {
    heads().forEach(function (h) {
      var s = h.parentElement, on = all || open.has(key(s)), b = h.firstElementChild;
      if (!b || b.className !== 'sec-h') { b = document.createElement('button'); b.type = 'button'; b.className = 'sec-h';
        while (h.firstChild) b.appendChild(h.firstChild); h.appendChild(b); }
      s.classList.add('sec'); s.classList.toggle('open', on); b.setAttribute('aria-expanded', String(on));
    });
    var first = main.querySelector('section.sec');
    if (first && !main.querySelector('.sec-all')) { var p = document.createElement('p'); p.className = 'sec-all';
      p.innerHTML = '<button type="button">Open every section</button>'; first.parentNode.insertBefore(p, first); }
  }
  // Open the sections around an element, the outermost first. True if one of them was shut.
  function reveal(el) {
    var did = false;
    for (var s = el && el.closest && el.closest('section.sec'); s; s = s.parentElement && s.parentElement.closest('section.sec'))
      if (!open.has(key(s))) { open.add(key(s)); did = true; }
    if (did) dress();
    return did;
  }
  function toHash() {
    var id = decodeURIComponent(location.hash.slice(1)), el = id && document.getElementById(id);
    if (el && reveal(el)) el.scrollIntoView();
  }
  main.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('button');
    if (b && b.className === 'sec-h') { var s = b.closest('section'), k = key(s);
      if (all) { all = false; heads().forEach(function (h) { open.add(key(h.parentElement)); }); }
      if (open.has(k)) open.delete(k); else open.add(k); dress(); return; }
    if (b && b.parentElement.className === 'sec-all') { all = true; dress(); b.parentElement.hidden = true; return; }
    var a = e.target.closest && e.target.closest('a[href^="#"]');
    if (a) { var el = document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1))); if (el && reveal(el)) el.scrollIntoView(); }
  });
  window.addEventListener('hashchange', toHash);
  // A page that draws itself (Accuracy) writes its sections after this runs, and again when its figures arrive.
  var busy = false;
  new MutationObserver(function () { if (busy) return; busy = true; dress(); toHash(); busy = false; }).observe(main, { childList: true, subtree: true });
  dress(); toHash();
})();
