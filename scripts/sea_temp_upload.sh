#!/bin/zsh
# Option A of docs/SEA-TEMP-DAILY-FETCH.md: make today's sea temperature file on this Mac and put it on the repository's
# `sea-temp` release, where the site build reads it (sea_temp.DEFAULT_URL). Run daily by launchd.
#
# Never leaves the release without a file (15 Dec 2026). On 14 Dec `gh release upload --clobber` deleted the old
# sea_temp.json and then lost its connection, so the release was empty for a day. `--clobber` deletes before it uploads.
# publish() instead uploads the new file under a temporary name (NAME.next), and only once that is on the release
# renames the old file to NAME.prev and the new one to NAME. A failed upload leaves the old file in place; a failed
# rename puts the old file back. Each step checks what is on the release before it retries, since a request can succeed
# on GitHub and still report a dropped connection.
#
# Written to run under zsh (launchd) and bash (tests/test_release_publish.py runs publish() with a stand-in `gh`).
# SEA_TEMP_LIB=1 defines the functions and runs nothing.
set -euo pipefail
RELEASE_REPO="${RELEASE_REPO:-ethanbuckley/swimsignal}"
RELEASE_TAG="${RELEASE_TAG:-sea-temp}"
RETRY_WAIT="${RETRY_WAIT:-60}"

# The id of the release asset called $1, or nothing.
asset_id() {
  gh api "repos/$RELEASE_REPO/releases/tags/$RELEASE_TAG" --jq '.assets[] | "\(.id) \(.name)"' \
    | while read -r id name; do if [ "$name" = "$1" ]; then echo "$id"; fi; done
}

# Rename asset $1 to $2 ($3: $1's id, when already known, so the first try sends one request). Done when $2 is there
# and $1 is not.
rename_asset() {
  local id="${3:-}" try
  for try in 1 2 3; do
    if [ "$try" -gt 1 ] || [ -z "$id" ]; then id="$(asset_id "$1" || true)"; fi
    if [ -z "$id" ] && [ -n "$(asset_id "$2" || true)" ]; then return 0; fi
    if [ -n "$id" ] && gh api -X PATCH "repos/$RELEASE_REPO/releases/assets/$id" -f "name=$2" >/dev/null; then return 0; fi
    echo "rename of $1 to $2 failed (try $try)"; sleep "$RETRY_WAIT"
  done
  return 1
}

# Delete asset $1 if it is there. Done when it is not.
delete_asset() {
  local id try
  for try in 1 2 3; do
    id="$(asset_id "$1" || true)"
    if [ -z "$id" ]; then return 0; fi
    if gh api -X DELETE "repos/$RELEASE_REPO/releases/assets/$id" >/dev/null; then return 0; fi
    echo "delete of $1 failed (try $try)"; sleep "$RETRY_WAIT"
  done
  return 1
}

# Put file $1 on the release as $2, never leaving the release without a $2 that was there before.
publish() {
  local file="$1" name="$2" dir try next_id
  dir="$(mktemp -d)"
  cp "$file" "$dir/$name.next"
  delete_asset "$name.next" || return 1          # a half-finished run's leftover
  for try in 1 2 3; do
    if [ -n "$(asset_id "$name.next" || true)" ]; then break; fi
    if gh release upload "$RELEASE_TAG" "$dir/$name.next" --repo "$RELEASE_REPO" >/dev/null; then break; fi
    echo "upload of $name failed (try $try)"; sleep "$RETRY_WAIT"
  done
  next_id="$(asset_id "$name.next" || true)"
  if [ -z "$next_id" ]; then
    echo "upload of $name failed; the release keeps its old $name"; return 1
  fi
  if [ -n "$(asset_id "$name" || true)" ]; then
    delete_asset "$name.prev" || { echo "could not clear $name.prev; the release keeps its old $name"; return 1; }
    rename_asset "$name" "$name.prev" || { echo "could not move the old $name aside; it stays"; return 1; }
  fi
  if rename_asset "$name.next" "$name" "$next_id"; then
    echo "uploaded $name $(date -u +%FT%TZ)"; return 0
  fi
  echo "could not rename the new $name into place; putting the old one back"
  rename_asset "$name.prev" "$name" || echo "the old $name could not be put back: the build uses its kept copy"
  return 1
}

[ "${SEA_TEMP_LIB:-}" = 1 ] && return 0 2>/dev/null

REPO="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$(mktemp -d)/sea_temp.json"
cd "$REPO"
uvx --with xarray --with netCDF4 python scripts/make_sea_temp.py --out "$OUT"
# A dated copy of each day's file, for SEA-LEADS monitoring (docs/SEA-TEMP-LEADS-2026-12.md): about 48 kB a day.
KEEP="${SEA_TEMP_KEEP:-$HOME/swimsignal-jobs/sea-temp-issues}"
mkdir -p "$KEEP" && cp "$OUT" "$KEEP/sea_temp_$(date +%F).json"
STATUS=0
publish "$OUT" sea_temp.json || STATUS=1
# The wave file (docs/WAVES-AHEAD-2026-12.md): a failure here never stops the sea temperature above.
WAVES="$(mktemp -d)/waves.json"
if uvx --with xarray --with netCDF4 python scripts/make_waves.py --out "$WAVES"; then
  cp "$WAVES" "$KEEP/waves_$(date +%F).json"
  publish "$WAVES" waves.json || STATUS=1
else
  echo "waves: no file today"; STATUS=1
fi
exit "$STATUS"
