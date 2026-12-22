#!/bin/bash
# Copy this build's spill poll files to the `state` release, after every full build (site.yml).
#
# The release's full copy (site.yml, "Publish state to the rolling release") is up to 12 hours old, because it holds the
# forecast log, about 880 MB. The poll files are about 6 MB together, so they can go up every time. Then a lost
# Actions cache loses no polls, and anything that reads the release sees the spills the last build saw.
#
# - publish() of scripts/sea_temp_upload.sh puts each file up under a temporary name, then renames it, so a failed
#   upload leaves the old file in place. `gh release upload --clobber` deletes first.
# - Nothing goes up if this build's history or poll log has fewer rows, or an older last poll, than the release's:
#   these files only grow, so that means a lost or partial state.
# - The coverage file goes last, and the first failure stops the rest. Coverage says which days were watched, and a
#   watched day with no spill in the history counts as dry, so coverage must never be newer than the history.
#
# Needs GH_TOKEN and `uv`. RELEASE_REPO and RELEASE_TAG name the release (the test uses a stand-in `gh`).
set -euo pipefail
cd "$(dirname "$0")/.."
export RELEASE_TAG="${RELEASE_TAG:-state}" RETRY_WAIT="${RETRY_WAIT:-10}"
STATE="${DIPCAST_STATE:-state}"
SEA_TEMP_LIB=1 . scripts/sea_temp_upload.sh

FILES=(live_history.parquet live_latest.parquet poll_log.parquet live_coverage.parquet)
for f in "${FILES[@]}"; do
  if [ ! -f "$STATE/$f" ]; then echo "::error title=spill history copy::no $f in this build's state; nothing copied"; exit 1; fi
done

old="$(mktemp -d)"
for f in live_history.parquet poll_log.parquet; do
  id="$(asset_id "$f")"   # on its own line, so a list that cannot be read stops the script here
  if [ -n "$id" ]; then
    gh release download "$RELEASE_TAG" --repo "$RELEASE_REPO" -p "$f" -D "$old"
  fi
done
if ! uv run python scripts/state_polls_check.py "$old" "$STATE"; then
  echo "::error title=spill history copy::this build's poll files hold less than the release's, or could not be read; nothing copied"
  exit 1
fi

for f in "${FILES[@]}"; do
  publish "$STATE/$f" "$f"
  delete_asset "$f.prev" || true   # a cold cache downloads every file on the release; the next run clears a leftover
done
