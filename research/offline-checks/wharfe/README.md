# Wharfe EA timing probe

Run from this folder with Python 3.11 or later.

```sh
python3 wharfe/ea_timing_probe.py
python3 wharfe/ea_timing_probe.py --sequential
python3 -B -m unittest discover -s wharfe -v
```

The first two commands make ten read-only Environment Agency requests. Each
requests the latest 200 readings for one frozen Wharfe twin gauge, with a
15-second socket timeout. The default uses five workers to match SwimSignal #1035.
The probe has no rain, database, or deployment dependencies. The tests run offline.

The reference hour is fixed when the probe starts and covers the last complete
UTC hour. A gauge qualifies with at least two usable readings in that hour.
The report shows each gauge in model order, elapsed time per request, coverage,
and total fetch time. Exit status 1 means a request failed or a gauge had
insufficient coverage.

## Verify rows from a saved build

```sh
python3 wharfe/verify_twin_health.py health.json
python3 wharfe/verify_twin_health.py build.log
```

Supply the saved JSON health document, its `river_twin_log` object, or a build
log containing one `site built:` summary. Use `-` to read the same input from
stdin. The verifier parses locally and uses the fields emitted by SwimSignal
commit `a52134f1`.

Exit status 0 means the build reported `on: true`, `state: ok`, and a
positive integer `rows`. Exit status 1 means the current build has no
confirmed write. `slot done` records that a previous build saved rows for that
slot, while `slot attempts used` records that the retry budget was exhausted.
Exit status 2 means the input lacks usable evidence or contains a conflicting
result. Confirmation is based on the build's report.
