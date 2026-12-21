(function () {
  'use strict';
  const $ = (id) => document.getElementById(id), day = document.body.dataset, now = Date.now();
  // The list is hidden in the page as written. It is shown only between the week's end and its last day, so with an old
  // copy, a wrong clock or no script at all it stays hidden.
  const ok = now >= Date.parse(day.ends) && now < Date.parse(day.until);
  $('list').hidden = !ok; $('older').hidden = ok;
  if (!ok) return;
  const rows = [...$('rivers-table').tBodies[0].rows].map((r) => [r, `${r.cells[0].textContent} ${r.cells[1].textContent}`.toLowerCase(), r.dataset.d]);
  let shown = 50;
  function draw() {
    const q = $('q').value.trim().toLowerCase(), d = $('dd').value; let n = 0;
    rows.forEach(([r, text, where]) => { const hit = text.includes(q) && (!d || where === d); if (hit) n++; r.hidden = !hit || n > shown; });
    $('found').textContent = n ? `Showing ${Math.min(n, shown).toLocaleString('en-GB')} of ${n.toLocaleString('en-GB')} entries.` : 'No discharge was reported on a river with that name. The feeds may use another name for it.';
    $('more').hidden = n <= shown;
  }
  const again = () => { shown = 50; draw(); };
  $('q').oninput = again; $('dd').onchange = again; $('more').onclick = () => { shown += 50; draw(); };
  draw();
})();
