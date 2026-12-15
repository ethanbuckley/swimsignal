#!/bin/zsh
# Option A of docs/SEA-TEMP-DAILY-FETCH.md: make today's sea temperature file on this Mac and put it on the repository's
# `sea-temp` release, where the site build reads it (sea_temp.DEFAULT_URL). Run daily by launchd.
set -euo pipefail
REPO="${0:A:h:h}"
OUT="$(mktemp -d)/sea_temp.json"
cd "$REPO"
uvx --with xarray --with netCDF4 python scripts/make_sea_temp.py --out "$OUT"
# A dated copy of each day's file, for SEA-LEADS monitoring (docs/SEA-TEMP-LEADS-2026-12.md): about 48 kB a day.
KEEP="${SEA_TEMP_KEEP:-$HOME/swimsignal-jobs/sea-temp-issues}"
mkdir -p "$KEEP" && cp "$OUT" "$KEEP/sea_temp_$(date +%F).json"
# --clobber deletes the old file before uploading; a dropped connection then leaves no file (14 Dec 2026), so retry.
upload() {
  for try in 1 2 3; do
    if gh release upload sea-temp "$1" --clobber --repo ethanbuckley/swimsignal; then
      echo "uploaded $(basename "$1") $(date -u +%FT%TZ)"
      return 0
    fi
    echo "upload of $(basename "$1") failed (try $try)"; sleep 60
  done
  return 1
}
upload "$OUT" || STATUS=1
# The wave file (docs/WAVES-AHEAD-2026-12.md): a failure here never stops the sea temperature above.
WAVES="$(mktemp -d)/waves.json"
if uvx --with xarray --with netCDF4 python scripts/make_waves.py --out "$WAVES"; then
  cp "$WAVES" "$KEEP/waves_$(date +%F).json"
  upload "$WAVES" || STATUS=1
else
  echo "waves: no file today"; STATUS=1
fi
exit "${STATUS:-0}"
