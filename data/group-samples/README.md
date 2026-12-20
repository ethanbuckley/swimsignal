# River groups' published samples

One file per group, in the format of [the contract](../../docs/GROUP-SAMPLES-CONTRACT-v1.md). The build matches each
sampling point to a listed place on the same river within 1 km, once a network check has found the same storm
overflows upstream of both and none between, and shows the results on that place's page under
"Samples here by river groups". Points with no place are kept for the river pages.

Only files whose licence allows republishing the numbers go here. A group with no stated licence gets a request first
(drafts in `swimsignal-private/outreach/`, sent by Ethan from hello@swimsignal.co.uk).

## Adding a group

1. Read the group's licence on its own page. Note the exact words and the date you read them in the file's commit
   message and in [the inventory](../../docs/GROUP-SAMPLES-INVENTORY-2026-12.md).
2. Write the file from the group's published data, with the columns of
   [`docs/group-samples-template-v1.csv`](../../docs/group-samples-template-v1.csv). Keep each count as published,
   including `<` and `>`. Name it from the group: "Example River Group" is `example-river-group.csv`.
3. Check it:

   ```
   PYTHONPATH=src python -c "from dipcast import group_samples as g; rows, w = g.load(); print(len(rows)); print(*w, sep='\n')"
   ```

   It prints how many results read and the reason for each row left out. Fix the rows, not the checks.
4. Place the points on the river network (reads a scratch copy of the network and overflow table; see the script's
   docstring), which rewrites `placements.json`:

   ```
   DIPCAST_ROOT=<scratch> DIPCAST_STATE=<scratch>/state PYTHONPATH=src python scripts/group_samples/place_points.py data/group-samples spots.csv spots-osm.csv
   ```

   It prints each candidate place with LINK or the check that failed.
5. Run `pytest tests/test_group_samples.py`. `test_the_committed_group_files_all_read` fails if any row here is left out.
6. Open a pull request. The results show from the first scheduled site build after it merges (a change here alone
   does not start a build: `site.yml`'s push paths do not list this folder).

The mistake most likely here is placing a point by its name rather than its published position: two groups can call
different bridges "Old Bridge". Use the group's own coordinates, or leave the file out until the group gives them.

## River level and rain for the community notebook

`context/<group>.json` holds the EA river level and rain around a group's sampling dates, for `notebook/<group>/`
(docs/NOTEBOOK-2026-12.md). After adding a group or new results, add the group's two gauges to `GAUGES` in
`scripts/notebook/context.py` and run it (two requests a group). A group with no context file still gets a notebook
page, which says no river level or rain was fetched.
