/* SwimSignal stage 2 prototype: start the map and join it to the pages. If anything here fails, the pages already
 * hold every forecast, and the map area says so. Prototype only. */
(function () {
  const App = window.App, S = App.S, SS = window.SS, esc = window.SSC.esc;
  const $ = s => document.querySelector(s);
  const fail = why => {
    const el = $('#mapfail');
    el.hidden = false;
    el.innerHTML = `<div><b>The map could not load here.</b>${esc(why)} Every forecast is in the list${App.isPhone() ? ' under Today' : ' beside the map'}, and nothing in it depends on the map.</div>`;
    $('#timeline').hidden = false;
    $('#themebtn').hidden = true;
  };
  const panelPad = () => App.isPhone() ? { left: 20, right: 20, top: 60, bottom: 140 } : { left: 40, right: 70, top: 40, bottom: 150 };

  window.SSMap2.create($('#map'), { theme: document.documentElement.dataset.theme, font: document.documentElement.dataset.type, padding: panelPad() })
    .then(api => {
      S.map = api;
      const map = api.map;
      api.setTime({ day: S.day, place: S.place });
      $('#themebtn').setAttribute('aria-pressed', document.documentElement.dataset.theme === 'dark');
      $('#themebtn').addEventListener('click', () => {
        const dark = document.documentElement.dataset.theme !== 'dark';
        document.documentElement.dataset.theme = dark ? 'dark' : 'light';
        try { localStorage.setItem('ss2-theme', dark ? 'dark' : 'light'); } catch (e) {}
        $('#themebtn').setAttribute('aria-pressed', dark);
        api.setTheme(dark ? 'dark' : 'light');
      });
      S.focusPlace = id => {
        const p = SS.byId[id]; if (!p) return;
        const pts = [[p.lon, p.lat], ...(SS.D.contributors[id] || []).filter(o => o.lat && o.w >= 0.02).map(o => [o.lon, o.lat])];
        // Bounds of the place and its main overflows, made symmetric about the place so the place sits in the middle.
        const dx = Math.max(0.03, ...pts.map(c => Math.abs(c[0] - p.lon))), dy = Math.max(0.02, ...pts.map(c => Math.abs(c[1] - p.lat)));
        const cam = map.cameraForBounds([[p.lon - dx, p.lat - dy], [p.lon + dx, p.lat + dy]], { padding: panelPad(), maxZoom: 13 });
        const zoom = Math.min(Math.max(cam ? cam.zoom : 11, 9), 13);
        const pad = panelPad();
        map.flyTo({ center: [p.lon, p.lat], zoom, padding: { top: pad.top, bottom: pad.bottom, left: 0, right: 0 }, duration: App.reduced ? 0 : 1600, essential: true });
      };
      S.focusArea = name => {
        const ps = SS.places.filter(p => p.area === name); if (!ps.length) return;
        const lons = ps.map(p => p.lon), lats = ps.map(p => p.lat);
        map.fitBounds([[Math.min(...lons) - 0.05, Math.min(...lats) - 0.04], [Math.max(...lons) + 0.05, Math.max(...lats) + 0.04]],
          { padding: panelPad(), maxZoom: 11, duration: App.reduced ? 0 : 1200 });
      };
      if (S.place) map.once('load', () => S.focusPlace(S.place));
      else if (S.route === 'area') map.once('load', () => S.focusArea(S.area));
      // Places in view, for the panel's list (AllTrails: the map and the list are one result).
      const inView = () => {
        const b = map.getBounds();
        S.inView = SS.places.filter(p => b.contains([p.lon, p.lat]));
        if (S.route === 'home') App.renderView(true);
      };
      map.on('moveend', inView);
      map.once('idle', inView);
      // Hover and click on places.
      const tip = $('#tip');
      map.on('mousemove', 'places', e => {
        const f = e.features[0]; map.getCanvas().style.cursor = 'pointer';
        const p = SS.byId[f.properties.id], l = SS.level(p, S.day);
        tip.hidden = false; const cw = map.getContainer().clientWidth, ch = map.getContainer().clientHeight;
        tip.style.left = (e.point.x + 254 > cw ? e.point.x - 254 : e.point.x + 14) + 'px'; tip.style.top = (e.point.y + 230 > ch ? Math.max(8, e.point.y - 230) : e.point.y + 14) + 'px';
        const key = p.id + '|' + S.day; if (tip.dataset.k === key) return; tip.dataset.k = key;
        const hi = l === 'high' || l === 'very high';
        tip.innerHTML = `${p.photo ? `<span class="tph${hi ? ' grey' : ''}"><img src="../../../guides/photos/${esc(p.photo.file)}" alt=""></span>` : ''}<b>${esc(p.name)}</b><span class="${window.SSC.lvClass(l)}">${esc(SS.levelWord(l))}</span> ${esc(SS.dayWord(SS.dates[S.day]))}${(() => { const c = App.liveConflict(p, S.day); return c ? `<span class="tcf">${window.SSC.tri(c.dis ? 'dis' : 'none', 11)} ${esc(App.conflictShort(c))}</span>` : ''; })()}${p.photo ? `<small>Photo: ${esc(p.photo.credit)}, ${esc(p.photo.licence_name)}</small>` : ''}`;
      });
      map.on('mouseleave', 'places', () => { map.getCanvas().style.cursor = ''; tip.hidden = true; tip.dataset.k = ''; });
      map.on('click', 'places', e => { tip.hidden = true; location.hash = '#/place/' + e.features[0].properties.id; });
      map.on('error', e => { if (e && e.sourceId === 'osm') console.warn('basemap tiles failed'); });
      App.renderView(true);
    })
    .catch(e => fail(' ' + (e && e.message ? e.message : '')));
})();
