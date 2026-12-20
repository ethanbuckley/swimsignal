// Your notes on a community notebook page (src/dipcast/notebook.py; docs/NOTEBOOK-2026-12.md). Kept in this
// browser's local storage under 'swimsignal.notebook.v1.<group slug>' and nowhere else: nothing is sent, shared or
// backed up. Export writes a JSON file; import adds a file's notes, skipping any already here (same id).
(function () {
'use strict';
const KEY = slug => `swimsignal.notebook.v1.${slug}`;
const SCHEMA = 'swimsignal.notebook-notes';
const MAX = 2000, MAX_NOTES = 2000;
const DAY = /^\d{4}-\d{2}-\d{2}$/;

// One note, checked: {id, day, text, made}. null if it is not one.
function clean(n) {
  if (!n || typeof n !== 'object') return null;
  const day = String(n.day || ''), text = String(n.text || '').trim().slice(0, MAX);
  if (!DAY.test(day) || !Number.isFinite(Date.parse(day + 'T12:00:00Z')) || !text) return null;
  const id = String(n.id || '').slice(0, 64) || `${day}-${Math.random().toString(36).slice(2, 10)}`;
  const made = typeof n.made === 'string' && Number.isFinite(Date.parse(n.made)) ? n.made.slice(0, 40) : new Date().toISOString();
  return { id, day, text, made };
}
function read(store, slug) {
  try { const d = JSON.parse(store.getItem(KEY(slug)) || '[]'); return Array.isArray(d) ? d.map(clean).filter(Boolean) : []; }
  catch (e) { return []; }
}
function write(store, slug, notes) { store.setItem(KEY(slug), JSON.stringify(notes.slice(0, MAX_NOTES))); }
// The file export makes, and import reads.
function exported(slug, notes) { return { schema: SCHEMA, version: '1.0', group: slug, exported_at: new Date().toISOString(), notes }; }
// Merge a file's notes into these: {notes, added, skipped, bad}. A file for another group is refused.
function merged(slug, notes, file) {
  if (!file || file.schema !== SCHEMA || !Array.isArray(file.notes)) throw new Error('This file is not a SwimSignal notebook export.');
  if (file.group !== slug) throw new Error(`This file holds notes for another group (${String(file.group).slice(0, 60)}).`);
  const have = new Set(notes.map(n => n.id)), out = notes.slice();
  let added = 0, skipped = 0, bad = 0;
  for (const raw of file.notes) {
    const n = clean(raw);
    if (!n) { bad++; continue; }
    if (have.has(n.id)) { skipped++; continue; }
    have.add(n.id); out.push(n); added++;
  }
  return { notes: out, added, skipped, bad };
}

function mount(doc, store) {
  const main = doc.querySelector('[data-nb]'), box = doc.querySelector('[data-nb-notes]');
  if (!main || !box) return;
  let ok = true;
  try { if (!store) throw new Error('none'); store.setItem('swimsignal.nb.test', '1'); store.removeItem('swimsignal.nb.test'); } catch (e) { ok = false; }
  const said = box.querySelector('[data-nb-said]');
  if (!ok) { box.hidden = false; box.innerHTML = '<p>This browser is not keeping data for this site (private browsing or storage turned off), so notes cannot be kept here.</p>'; return; }
  const slug = main.dataset.nb, list = box.querySelector('[data-nb-list]'), form = box.querySelector('[data-nb-form]');
  const draw = () => {
    const notes = read(store, slug).sort((a, b) => (a.day < b.day ? 1 : a.day > b.day ? -1 : 0));
    list.textContent = '';
    for (const n of notes) {
      const li = doc.createElement('li');
      const b = doc.createElement('b'); b.textContent = n.day + ': ';
      const del = doc.createElement('button'); del.type = 'button'; del.textContent = 'Delete'; del.dataset.nbDel = n.id;
      li.append(b, doc.createTextNode(n.text + ' '), del); list.append(li);
    }
    for (const el of doc.querySelectorAll('.nb-mine')) el.remove();
    for (const n of notes) {
      const day = doc.querySelector(`[data-nb-day="${n.day}"]`);
      if (!day) continue;
      const p = doc.createElement('p'); p.className = 'nb-mine'; p.textContent = `Your note: ${n.text}`; day.append(p);
    }
  };
  box.hidden = false;
  form.addEventListener('submit', ev => {
    ev.preventDefault();
    const n = clean({ day: form.day.value, text: form.text.value });
    if (!n) { said.textContent = 'A note needs a day and some text.'; return; }
    write(store, slug, read(store, slug).concat(n)); form.text.value = ''; said.textContent = 'Note kept in this browser.'; draw();
  });
  list.addEventListener('click', ev => {
    const id = ev.target && ev.target.dataset && ev.target.dataset.nbDel; if (!id) return;
    write(store, slug, read(store, slug).filter(n => n.id !== id)); said.textContent = 'Note deleted.'; draw();
  });
  box.querySelector('[data-nb-export]').addEventListener('click', () => {
    const blob = new Blob([JSON.stringify(exported(slug, read(store, slug)), null, 1)], { type: 'application/json' });
    const a = doc.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `swimsignal-notes-${slug}.json`;
    doc.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    said.textContent = 'Notes exported to a file.';
  });
  box.querySelector('[data-nb-import]').addEventListener('change', ev => {
    const f = ev.target.files && ev.target.files[0]; if (!f) return;
    if (f.size > 2e6) { said.textContent = 'That file is too large to be a notes export.'; return; }
    f.text().then(t => {
      const m = merged(slug, read(store, slug), JSON.parse(t));
      write(store, slug, m.notes);
      said.textContent = `${m.added} note${m.added === 1 ? '' : 's'} added${m.skipped ? `, ${m.skipped} already here` : ''}${m.bad ? `, ${m.bad} not read` : ''}.`;
      draw();
    }).catch(err => { said.textContent = err && err.message && !(err instanceof SyntaxError) ? err.message : 'That file could not be read.'; })
      .finally(() => { ev.target.value = ''; });
  });
  draw();
}

const api = { clean, read, write, exported, merged, mount, KEY, SCHEMA };
if (typeof window !== 'undefined') { window.Notebook = api; if (typeof document !== 'undefined') { let st = null; try { st = window.localStorage; } catch (e) { /* storage blocked */ } mount(document, st); } }
if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
