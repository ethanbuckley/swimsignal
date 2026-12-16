#!/bin/sh
# The OpenStreetMap basemap for the stage 2 prototype: a cut-out of the Protomaps basemap (OpenStreetMap data,
# ODbL; attribution "© OpenStreetMap contributors") for the UK and Ireland, written to stage2/tiles/uk-osm.pmtiles.
# The file is not committed (320 MB to zoom 12, the default; 1.4 GB to zoom 14). Without it the prototype draws its own river map.
#
# Needs the pmtiles tool: https://github.com/protomaps/go-pmtiles/releases (or: go install github.com/protomaps/go-pmtiles@latest)
#   sh prototypes/redesign-2026-12/tools/fetch_basemap.sh [MAXZOOM]
# Measured on 16 Dec 2026 for this box: zoom 12 320 MB, 13 684 MB, 14 1.4 GB, 15 2.8 GB.
# The source is the public mirror of the August 2024 build on Source Cooperative (AWS); a newer daily build is at
# maps.protomaps.com/builds (Protomaps asks that its builds are copied, not hot-linked).
set -e
Z=${1:-12}
HERE=$(cd "$(dirname "$0")/.." && pwd)
PMTILES=${PMTILES:-pmtiles}
command -v "$PMTILES" >/dev/null 2>&1 || PMTILES=go-pmtiles
"$PMTILES" extract "https://s3.us-west-2.amazonaws.com/us-west-2.opendata.source.coop/protomaps/openstreetmap/tiles/v3.pmtiles" \
  "$HERE/stage2/tiles/uk-osm.pmtiles" --bbox=-10.7,49.8,1.9,60.95 --maxzoom="$Z" --download-threads=8
