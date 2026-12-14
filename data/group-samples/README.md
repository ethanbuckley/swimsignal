# River groups' published samples

One file per group, in the format of [the contract](../../docs/GROUP-SAMPLES-CONTRACT-v1.md). The build matches each
sampling point to a listed place on the same river within 1 km and shows the results on that place's page under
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
4. Run `pytest tests/test_group_samples.py`. `test_the_committed_group_files_all_read` fails if any row here is left out.
5. Open a pull request. The results show from the first scheduled site build after it merges (a change here alone
   does not start a build: `site.yml`'s push paths do not list this folder).

The mistake most likely here is placing a point by its name rather than its published position: two groups can call
different bridges "Old Bridge". Use the group's own coordinates, or leave the file out until the group gives them.
