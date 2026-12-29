// Dark colours, when the reader has asked for them (docs/DESIGN.md, "Dark, by a switch"). build_site.with_dark puts
// this in every page's head, last, so the choice is read before anything is painted and a dark page never flashes a
// light one. Light is the default, and a light page never asks for dark.css. The switch is the header's button
// ([data-theme]), shown only where this has run (html.th). The choice is kept in this browser, under KEY.
(function (d) {
  var KEY = 'dipcast.theme', HREF = '__DARK_CSS__', html = d.documentElement, on = false, sheet = null, paper = {};
  var NAMES = ['font-text', 'font-display', 'bg', 'card', 'ink', 'muted', 'line', 'hair', 'track', 'brand', 'brand-deep', 'link', 'deep', 'deeper', 'notice-bg', 'notice-line', 'on-fill',
    'low', 'moderate', 'high', 'veryhigh', 'unknown', 'clear', 'k-low', 'k-moderate', 'k-high', 'k-veryhigh', 'k-na', 'k-clear'];
  try { on = localStorage.getItem(KEY) === 'dark'; } catch (e) { /* no storage: light */ }
  function show() {
    html.classList.toggle('dk', on);
    var m = d.querySelector('meta[name="theme-color"]'); if (m) m.content = on ? '#071d24' : '#edf4f3';
    d.querySelectorAll('[data-theme]').forEach(function (b) { b.setAttribute('aria-pressed', String(on)); });
  }
  function forget() { try { localStorage.removeItem(KEY); } catch (e) { /* nothing kept */ } }
  html.classList.add('th');
  if (on) { d.write('<link rel="stylesheet" id="dark-css" href="' + HREF + '">'); show(); }
  // The stylesheet asked for could not be had (no signal, say): say light, as the page is. The choice is kept.
  d.addEventListener('DOMContentLoaded', function () {
    var l = d.getElementById('dark-css'); if (on && l && !l.sheet) { on = false; l.remove(); }
    show();
  });
  d.addEventListener('click', function (e) {
    if (!e.target.closest || !e.target.closest('[data-theme]')) return;
    on = !on;
    if (on) { try { localStorage.setItem(KEY, 'dark'); } catch (err) { /* lasts until the page closes */ } } else forget();
    sheet = sheet || d.getElementById('dark-css');
    if (sheet || !on) return show();
    // The colours change when the stylesheet is in, all at once. If it cannot be had, the page stays light.
    sheet = d.createElement('link'); sheet.rel = 'stylesheet'; sheet.href = HREF;
    sheet.onload = show; sheet.onerror = function () { on = false; sheet.remove(); sheet = null; forget(); show(); };
    d.head.appendChild(sheet);
  });
  // A colour as the light page has it, for what is drawn to leave the page (a picture to share) or on a light street map.
  window.lightToken = function (name) {
    var n = name.replace(/^--/, ''), was = html.classList.contains('dk');
    if (!(n in paper)) {
      if (was) html.classList.remove('dk');
      var css = getComputedStyle(html); NAMES.concat(n).forEach(function (k) { paper[k] = css.getPropertyValue('--' + k).trim(); });
      if (was) html.classList.add('dk');
    }
    return paper[n];
  };
})(document);
