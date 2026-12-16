"""The Galileo forecast engine, shadow prototype (docs/FORECAST-ENGINE-2026-12.md).

A modular engine that issues E. coli forecasts from several competing models at once, from inputs whose issue-time
availability is checked, and logs every issue to its own monthly files in the state folder for the verification
archive to copy. It never changes a public forecast: no page, alert, level or published score reads its files, and
the build runs it only when
DIPCAST_ENGINE_SHADOW=1, inside a guard that logs and carries on if it fails.

  inputs    one input value with the time it describes and the time SwimSignal held it; the checks (missing, stale,
            not yet available at issue, inconsistent); as-of selection from a series for replay
  features  the versioned feature pipeline: inputs that passed their checks, turned into model features
  models    the model registry (data/research/engine/models.v1.json): versioned, hash-stamped model specs
  engine    one issue: every model at every place, with fallback to production when a model's inputs fail
  schedule  which models are due at an issue time (cadence, inputs changed) and what a cadence costs in runner time
  storage   the log: monthly Parquet files of rows, and each distinct set of inputs once a month
  replay    re-run a logged issue from its stored inputs and check the result is identical
  monitor   prospective scores per model on unsealed records, input health, and drift alarms
  build     the adapter that reads one build's own forecast rows into snapshots (the only part that knows the build)
"""

ENGINE_VERSION = "engine-0.3.0"   # 0.2.0: monthly files, build and input times, row kinds; 0.3.0: recipe models, GFS, window_end
