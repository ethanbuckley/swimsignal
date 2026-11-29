# The what-if view in the Research Lab, overflows unnamed

Written 28 November 2026. It publishes CATCH-SIM's what-if view ([CATCH-SIM-2026-12.md](CATCH-SIM-2026-12.md)) at
`lab/workspace/whatif/`. **It changes no forecast, level, model, frozen window or issued prediction.**

## Ethan's decision

On 28 November 2026 Ethan took the recommendation "Lab-only, overflows unnamed". That settles the two questions the
CATCH-SIM record left to him:
1. A scenario view is shown, in the Research Lab only. No swimmer page, home page, spot page or site navigation links
   it.
2. "Remove an overflow" does not name a company's overflow. Each is "overflow A", "overflow B", ... in a fixed order.

## What changed

- **Build** (`scripts/build_site.py`). `LAB_UNPUBLISHED` is empty, so `write_lab` copies `workspace/whatif/` with the
  rest of the Lab. `LAB_SUBPAGES` lists it, so `lab_pages` puts `lab/workspace/whatif/` in the sitemap. A rewrite for
  a page two folders down points it at the site's `page.css`. `refresh.json` has a `whatif` part: dated by the run,
  outcomes to 31 Dec 2025, never called old (one dated run; a new one would be a new version).
- **The only link in** is a new section 5, "What if", in the catchment workspace (exhibit 4). Its old sections 5 and
  6 are now 6 and 7. The Lab bar and the Lab's front page do not list it.
- **The page.** Under the answer, in bold, the label it always had: "The model's answer to a what-if, on days already
  past. Not a prediction of a real upgrade." After it, read from the data file: "Checked first (CATCH-SIM): 0 of 20
  overflows gave fewer expected spill days when the rain went up. Development evidence on 2024 and 2025, days the model
  has already seen. It changes nothing in the forecast." Then a "Data as of" line. "A prototype ... Not published" and
  the `noindex` tag are gone. "What it cannot tell you" gained one line: overflow A is not the worst overflow.
- **Unnamed overflows.** `scripts/lab_whatif_unname.py` replaces every id and name in a place's file (the overflow
  list, the series keys, the summary and storm rows, the non-monotone list) with a letter. `scripts/lab_catch_sim.py`
  calls it before writing, so a rerun is unnamed. The record's CSV tables in `docs/` keep the company's ids and names;
  the site does not publish them.
- **Tests.** `tests/test_catch_sim.py` now checks that the build publishes the view, that only the workspace page links
  it, that no swimmer page or the site header does, that the label and the checked line are in the opening, and that
  the page, script and data (in the repository and in a built site) contain no overflow name and nothing shaped like a
  company id (three capitals and digits, as YWS00176 and UUP00114). `tests/test_lab_build.py` expects the page in
  the sitemap and allows it one more `../` than an exhibit.

## The order of the letters

The order the export already lists them in: the model's weight at the spot in the 5 Nov 2026 build, largest first.
Equal weights go by the company's id, which is not shown. That happens twice at Cromwheel (D and E, both 0.81196; L
and M, both 0.10716). Letters start at A for each place: A to P at Cromwheel, A to D at Waterhead. The script refuses a
file whose order is not this rule.

## Regenerated, not edited

The data files were regenerated offline by `scripts/lab_catch_sim.py` at commit e3a1dd8b, with scratch `DIPCAST_ROOT`
and `DIPCAST_STATE`, a copy of the same forecast log (SHA-256 `3d8e70c9…`) and the main checkout's caches. All 27 shared
inputs and the three committed model files hash as they did on 13 November, and none changed during the run. Nothing
was fetched.

To check the rerun, the committed 13 November files were also unnamed directly with the same function, and the two
results compared. Every figure is equal. Only the run's date, commit, code hash and the forecast log's path differ.
The CSV tables came out byte-identical. The run reproduced 562 of 562 issued levels at both places and found 0 of 20
overflows non-monotone, as before.

## What was checked

- `uv run pytest -q -n auto`, `uv run ruff check .` and the site's JS tests all pass (counts in the PR).
- Served from a scratch build (`write_lab` into a temporary site, the site's `page.css` and fonts beside it) and from
  the repository root, in the app's browser at 375 px. No sideways page scroll. The overflow table scrolls inside its
  own box, as before. No console error on the built page. From the repository, the one 404 is `refresh.json`, which
  only a site build writes (the README says so).
- The rendered page text, the drop-down, map tooltips and labels hold no id or overflow name. The drop-down reads
  "overflow A, weight 1.00". With Waterhead, rain 1.3 times and overflow A taken away, the answer reads "With the rain
  1.3 times as it fell and overflow A taken away, the model would have given Waterhead 0 days at moderate risk or
  above in 2025, against 52 as fitted."
- Not checked: a real phone, Safari, a screen reader, the full site build.

## What it cannot tell you

- **Unnamed here is not anonymous.** The map keeps each overflow's position, and the table keeps its weight. Exhibit 4's
  map, exhibit 2 and each spot page name the same overflows with the same positions and weights. A reader who wants to
  can match a letter to a name. The decision keeps names out of the scenario view, where a name next to "taken away"
  reads as a claim about that company's asset.
- **It is still the model's answer.** Every limit in the CATCH-SIM record stands: past days only, taking an overflow
  away means "had it never spilled", scaled rain is not a climate, two years is the only spread.
- **Calibration sits in two places, not beside every figure.** The README had said the record's observed ÷ expected
  ratios (1.22 to 1.25 at Cromwheel, 0.72 to 0.81 at Waterhead, in sample) should sit beside every figure. The page
  gives them in the answer's fold and in section 5. That was not changed here.
- **Search engines may list it.** Like every Lab page it is in the sitemap and has no `noindex`. A reader from a search
  lands without exhibit 4 around it; the label, the checked line and the limits are on the page itself. To keep it out
  of search, drop it from `LAB_SUBPAGES` and add a `noindex` the build keeps.
- The overflow ledger's season file (`docs/OVERFLOW-LEDGER-SEASON-2026-11.md`) recorded the hashes of the old named
  files as its reproduction targets. It read only the unchanged "nothing removed, rain as it fell" series, so its
  result still holds, but those two hashes no longer match the files.

## Rollback

Add `"whatif"` back to `LAB_UNPUBLISHED`, empty `LAB_SUBPAGES` and remove section 5 from
`prototypes/research-lab/workspace/index.html`.
