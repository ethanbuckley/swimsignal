#!/usr/bin/env bash
# A locked copy of the Scottish shadow's files, which the state release cannot carry in the open (the live feed's
# licence is unconfirmed, docs/SCOTLAND-MAP-SHADOW-ARM-2026-11.md). Until this, their only copy was the Actions cache.
# The copy is encrypted to .github/state-backup.pem; the private key is not in this repository or in CI, so nothing
# here and nobody downloading the release can open it. One copy a weekday, so seven are kept. To open one:
#   openssl cms -decrypt -binary -inform DER -in FILE -recip .github/state-backup.pem -inkey private.pem | tar --zstd -x
set -euo pipefail
cert=$PWD/.github/state-backup.pem
cd "${1:-state}"
shopt -s nullglob
files=(scottish_water_*.{duckdb,parquet,json,csv})   # globs only: nullglob drops what is not there
if [ ! -f scottish_water_forecasts.duckdb ]; then echo "no Scottish forecast log here: nothing to copy"; exit 0; fi

asset="scotland-shadow-$(date -u +%a).tar.zst.cms"
# name, size and age in hours of the copies already there
there=$(gh api "repos/{owner}/{repo}/releases/tags/state" --jq \
  '.assets[] | select(.name | startswith("scotland-shadow-")) | "\(.name) \(.size) \((now - (.updated_at | fromdate)) / 3600 | floor)"')
if awk -v n="$asset" '$1 == n && $3 < 20 { found = 1 } END { exit !found }' <<<"$there"; then
  echo "today's copy is already there"; exit 0
fi

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
tar -cf - "${files[@]}" | zstd -q -o "$tmp/plain.tar.zst"
openssl cms -encrypt -binary -stream -aes-256-cbc -outform DER -in "$tmp/plain.tar.zst" -out "$tmp/$asset" "$cert"

size=$(stat -c %s "$tmp/$asset")
largest=$(awk '$2 > m { m = $2 } END { print m + 0 }' <<<"$there")
if [ $((size * 2)) -lt "$largest" ]; then
  echo "::error title=Scotland copy::$size bytes against $largest before: the log may have been lost. Not uploaded."
  exit 1
fi
gh release upload state "$tmp/$asset" --clobber
echo "uploaded $asset, $size bytes, ${#files[@]} files"
