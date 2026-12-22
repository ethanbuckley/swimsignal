"""May a build's poll files replace the release's copies? Used by scripts/state_polls_upload.sh.

    uv run python scripts/state_polls_check.py <folder of the release's files> <this build's state folder>

The spill history and the poll log only grow, so fewer rows or an older last poll than the release's means this build
started from a lost or partial state. Exit 0: go ahead. Exit 1: do not. A file the release does not have is not compared.
"""

import sys
from pathlib import Path

import pandas as pd

GROWING = ("live_history.parquet", "poll_log.parquet")


def problems(old: Path, new: Path) -> list[str]:
    out = []
    for name in GROWING:
        if not (old / name).exists():
            continue
        a, b = (pd.to_datetime(pd.read_parquet(d / name, columns=["fetched_at"])["fetched_at"], utc=True) for d in (old, new))
        print(f"{name}: release {len(a)} rows, last poll {a.max()}; this build {len(b)} rows, last poll {b.max()}")
        if len(b) < len(a):
            out.append(f"{name} has {len(b)} rows, the release's {len(a)}")
        elif len(a) and not b.max() >= a.max():
            out.append(f"{name}'s last poll is {b.max()}, the release's {a.max()}")
    return out


if __name__ == "__main__":
    bad = problems(Path(sys.argv[1]), Path(sys.argv[2]))
    print("\n".join(bad))
    sys.exit(1 if bad else 0)
