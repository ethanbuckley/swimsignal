"""Swap the river mark for the swimmer mark in every page header. Not run in the PR that added the
icons: src/dipcast/site/preview/app.js was being edited by the redesign session at the time.

Run from the repository root once that work has landed:
    python3 assets/brand/swimmer-2026-12/swap_header_mark.py
It replaces the one inline river SVG wherever it appears whole (app.js line 147 `const MARK`, the
static pages in src/dipcast/site and src/dipcast/pages), and the split string literals in
scripts/build_site.py (`MARK`) and src/dipcast/river_pages.py. It prints each file changed and
fails if any copy of the old drawing is left.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
NEW = (Path(__file__).parent / "header-mark.inline.svg").read_text().strip()
OLD = ('<svg viewBox="0 0 512 512" aria-hidden="true"><rect width="512" height="512" fill="#0f5a61"/>'
       '<path d="M430-20C330 110 470 230 300 290S110 380 190 540" fill="none" stroke="#5CC2B5" stroke-width="70" stroke-linecap="round"/>'
       '<circle cx="318" cy="138" r="38" fill="#F08A4B"/><circle cx="165" cy="358" r="46" fill="none" stroke="#fff" stroke-width="22"/></svg>')
# The same drawing as adjacent Python string literals over several lines.
SPLIT = re.compile(r"'<svg viewBox=\"0 0 512 512\" aria-hidden=\"true\">.*?</svg>'", re.DOTALL)

changed = []
for p in [*ROOT.glob("src/dipcast/site/**/*.html"), *ROOT.glob("src/dipcast/pages/*.html"),
          ROOT / "src/dipcast/site/preview/app.js"]:
    s = p.read_text()
    if OLD in s:
        p.write_text(s.replace(OLD, NEW))
        changed.append(p)
for p in (ROOT / "scripts/build_site.py", ROOT / "src/dipcast/river_pages.py"):
    s = p.read_text()
    t = SPLIT.sub(lambda m: repr(NEW) if "M430-20" in m.group(0) else m.group(0), s)
    if t != s:
        p.write_text(t)
        changed.append(p)
for p in changed:
    print(p.relative_to(ROOT))
left = [str(p.relative_to(ROOT)) for p in ROOT.glob("src/**/*") if p.is_file() and p.suffix in {".html", ".js", ".py"}
        and "M430-20" in p.read_text(errors="ignore")] + [s for s in ["scripts/build_site.py"] if "M430-20" in (ROOT / s).read_text()]
assert not left, left
