# Offline checks

Three small standard-library tools, with tests on synthetic data only:

- `sample_time/`: how sample timestamps are written (date only, no offset, explicit offset).
- `wharfe/`: a timing probe for the ten Wharfe EA gauge reads, and a verifier for a saved river-twin health entry.
- `calibration/`: chronological conformal interval widening, with coverage and high-flow diagnostics.

They come from the local six-next branch (commit dc3ccec3, 16 to 17 December 2026), now preserved privately in
ethanbuckley/ProjectGalileo (PR #25). Only code, tests and READMEs are restored. Report files, result tables, embedded
data pages and the ensemble scorer stay private. The code is MIT like the rest of the repo and uses no third-party code
or data. `ea_timing_probe.py` reads the public Environment Agency flood-monitoring API (OGL v3.0) when run; the tests do
not touch the network.

Run each folder's tests from inside it: `python3 -m unittest discover -s . -p 'test_*.py'`.
