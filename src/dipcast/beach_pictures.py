"""The satellite picture on a sea water's page, for the arrows of coast_hours.py (docs/COAST-HOURS-2026-12.md, "The picture").

The pictures are in the release named in data/raw/beach_pictures.json, not in git: about 30 MB, made by hand with
scripts/make_beach_pictures.py. The workflow downloads the archive, and unpack() checks it against the checksum kept
here before anything is read from it. place() copies the files into the site. A water whose picture is not there has
none on its page, and no download or archive can stop the build.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import shutil
import sys
import tarfile
from functools import cache
from pathlib import Path

from dipcast import config

log = logging.getLogger(__name__)

TABLE = Path(__file__).resolve().parents[2] / "data" / "raw" / "beach_pictures.json"
FOLDER = "water/pictures"          # in the site
NAME = re.compile(r"[A-Za-z0-9_-]+\.webp")
MAX_FILE = 400_000                 # bytes: the largest made is well under
W, H = 900, 640                    # pixels, 10 m each
_placed: set[str] = set()
_recent: dict[str, str] = {}   # water -> the date of a newer picture on the same frame


def held() -> Path:
    """Where the unpacked pictures are kept between the workflow's step and the build."""
    return config.DATA / "processed" / "beach_pictures"   # not the cache, which every build saves again


@cache
def table(path: Path = TABLE) -> dict:
    """{"release", "file", "sha256", "waters": {id: {date, tilt, at, spots}}}; empty when it cannot be read."""
    try:
        doc = json.loads(path.read_text())
        return doc if isinstance(doc.get("waters"), dict) else {"waters": {}}
    except (OSError, ValueError, AttributeError):
        return {"waters": {}}


def unpack(archive: Path, out: Path, sha256: str) -> int:
    """How many pictures were unpacked. An archive that is not the one named, or holds anything else, is refused whole."""
    if hashlib.sha256(archive.read_bytes()).hexdigest() != sha256:
        raise ValueError("the archive is not the one the table names")
    with tarfile.open(archive) as tar:
        members = tar.getmembers()
        if bad := next((m.name for m in members if not (m.isreg() and NAME.fullmatch(m.name) and m.size <= MAX_FILE)), None):
            raise ValueError(f"not a picture: {bad!r}")
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        for m in members:
            (out / m.name).write_bytes(tar.extractfile(m).read())
    (out / "sha256").write_text(sha256)
    return len(members)


def place(site: Path) -> int:
    """Copy the pictures into the site, and remember which waters have one. None held, or an older archive's: none."""
    _placed.clear()
    _recent.clear()
    out, src, doc = site / FOLDER, held(), table()
    shutil.rmtree(out, ignore_errors=True)
    try:
        if (src / "sha256").read_text() != doc.get("sha256"):
            return 0
        out.mkdir(parents=True, exist_ok=True)
        for water in doc["waters"]:
            if (src / f"{water}.webp").is_file():
                shutil.copy(src / f"{water}.webp", out / f"{water}.webp")
                _placed.add(water)
    except OSError as e:
        log.warning("beach pictures: %s", e)
    return len(_placed)


def use_recent(site: Path, images: Path, waters: dict) -> int:
    """Put a newer picture (scripts/beach_recent.py, same frame) over each placed one. How many were put."""
    _recent.clear()
    for water, w in waters.items():
        new = images / f"{water}.webp"
        if water not in _placed or not new.is_file() or w.get("date", "") <= table()["waters"][water]["date"]:
            continue
        shutil.copyfile(new, site / FOLDER / f"{water}.webp")
        _recent[water] = w["date"]
    return len(_recent)


def of(water: str) -> dict | None:
    """The water's picture, {"date", "tilt", "at", "spots"} and "recent" where a newer one is in its place, or None
    where the site has none."""
    if water not in _placed:
        return None
    p = table()["waters"].get(water)
    return p | {"date": _recent[water], "recent": True} if p and water in _recent else p


def main() -> int:
    """With no archive: print the release and file to download. With one: unpack it. For the workflow."""
    doc = table()
    if len(sys.argv) < 2:
        print(doc.get("release", ""), doc.get("file", ""))
        return 0
    print(unpack(Path(sys.argv[1]), held(), doc.get("sha256", "")), "beach pictures")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
