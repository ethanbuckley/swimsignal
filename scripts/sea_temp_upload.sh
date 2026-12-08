#!/bin/zsh
# Option A of docs/SEA-TEMP-DAILY-FETCH.md: make today's sea temperature file on this Mac and put it on the repository's
# `sea-temp` release, where the site build reads it (sea_temp.DEFAULT_URL). Run daily by launchd.
set -euo pipefail
REPO="${0:A:h:h}"
OUT="$(mktemp -d)/sea_temp.json"
cd "$REPO"
uvx --with xarray --with netCDF4 python scripts/make_sea_temp.py --out "$OUT"
gh release upload sea-temp "$OUT" --clobber --repo ethanbuckley/swimsignal
echo "uploaded $(date -u +%FT%TZ)"
