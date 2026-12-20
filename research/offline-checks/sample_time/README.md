# Sample time audit

`python3 audit.py FILE...` counts how each sample timestamp is written: date only, clock time with no offset,
explicit offset, missing or invalid. Files are CSVs with a `sampled_at` column or bathing-water JSON exports.
Only timing metadata is read. No concentrations enter the analysis.

Never impute midnight as a known collection time. A timezone column cannot recover an absent hour. Treat collection
time, result availability and forecast issue as three separate timestamps. For an issue-time feature, require a
verified availability time no later than issue. Date-only records can still support daily retrospective summaries.
For a sensitivity check, compare UTC and London readings on verified development data and report how many records
change their relation to issue time. Do not use the better score to decide what the source meant.

Test: `python3 -m unittest discover -s research/offline-checks/sample_time`
