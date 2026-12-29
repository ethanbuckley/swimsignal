"""Whether a listed place has a daily spill forecast, for words written about it once a build.

A place has none where the trace found no monitored storm overflow upstream that counts there, or found no river to
trace (an isolated lake): 36 of the 144 listed places on 25 December 2026. Its own page says so. Words elsewhere must not
promise it "the next five days". A forecast that failed in this build is not such a place: it had one and will again."""


def none_here(spot: dict) -> bool:
    """True only where the build knows there is none, by the same rules as levels.js's daily and build_site.spot_blurb."""
    error = str(spot.get("error") or "")
    if error:
        return not error.startswith("forecast failed")
    return (spot.get("upstream_summary") or {}).get("overflows") == 0
