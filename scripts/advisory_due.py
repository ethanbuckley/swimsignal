"""Which official notices on the site need reading at their source again? Reads the reviewed file and the finder's
last check in this checkout; asks no publisher for anything and writes nothing.

    uv run python scripts/advisory_due.py        # exit 1 when something is due

A notice listed here stays on the site. It comes off only when its source says it has ended
(docs/ADVISORY-FINDER-RUN-SHEET.md).
"""

from __future__ import annotations

from datetime import UTC, datetime

from dipcast import official_advice as oa


def main(now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    items = oa.due(oa.load_approvals(now=now), oa.load_check(), now)
    for d in items:
        print(f"{d['spot_id']}: {d['line']}\n  {d['why']}\n  {d['link']}")
    print(f"{len(items)} notice(s) to re-check" + (". Run the finder (run sheet, weekly steps)." if items else "."))
    return 1 if items else 0


if __name__ == "__main__":
    raise SystemExit(main())
