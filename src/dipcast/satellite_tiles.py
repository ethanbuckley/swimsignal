"""The satellite background of the site's maps (docs/DESIGN.md, "A satellite map").

The pictures are in the release named in data/raw/satellite_tiles.json, not in git: made by hand with
scripts/make_satellite_tiles.py. The workflow downloads the archive, and unpack() checks it against the checksum kept here
before anything is read from it. place() copies them into the site. Without them the maps have the street map alone, and
nothing here can stop the build.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import shutil
import sys
import tarfile
from pathlib import Path

from dipcast import config

log = logging.getLogger(__name__)

TABLE = Path(__file__).resolve().parents[2] / "data" / "raw" / "satellite_tiles.json"
FOLDER = "preview/satellite"
NAME = re.compile(r"index\.json|\d{1,2}/\d{1,4}/\d{1,4}\.webp")
MAX_FILE = 400_000
CREDIT = ('&copy; <a href="https://esa-worldcover.org/">ESA WorldCover</a> 2021, contains modified Copernicus Sentinel data. '
          'Names: <a href="https://www.geonames.org/">GeoNames</a>')


def held() -> Path:
    """Where the unpacked pictures are kept between the workflow's step and the build."""
    return config.DATA / "processed" / "satellite_tiles"


def table(path: Path = TABLE) -> dict:
    """{"release", "file", "sha256"}; empty when it cannot be read."""
    try:
        doc = json.loads(path.read_text())
        return doc if isinstance(doc, dict) else {}
    except (OSError, ValueError):
        return {}


def unpack(archive: Path, out: Path, sha256: str) -> int:
    """How many files were unpacked. An archive that is not the one named, or holds anything else, is refused whole."""
    digest = hashlib.sha256()
    with archive.open("rb") as f:
        while chunk := f.read(1 << 20):
            digest.update(chunk)
    if digest.hexdigest() != sha256:
        raise ValueError("the archive is not the one the table names")
    with tarfile.open(archive) as tar:
        members = tar.getmembers()
        if bad := next((m.name for m in members if not (m.isreg() and NAME.fullmatch(m.name) and m.size <= MAX_FILE)), None):
            raise ValueError(f"not a map square: {bad!r}")
        shutil.rmtree(out, ignore_errors=True)
        for m in members:
            (out / m.name).parent.mkdir(parents=True, exist_ok=True)
            (out / m.name).write_bytes(tar.extractfile(m).read())
    (out / "sha256").write_text(sha256)
    return len(members)


def place(site: Path) -> bool:
    """Copy the pictures into the site. A page-only build starts from the last published site, which has them already."""
    out, src = site / FOLDER, held()
    try:
        if (src / "sha256").read_text() == table().get("sha256"):
            shutil.rmtree(out, ignore_errors=True)
            shutil.copytree(src, out)
    except OSError as e:
        log.info("satellite pictures: %s", e)
    return (out / "index.json").is_file()


def for_map(site: Path) -> dict | None:
    """What preview/map.json says of them (preview/map.js), or None when the site has none."""
    if not (site / FOLDER / "index.json").is_file():
        return None
    return {"url": FOLDER + "/{z}/{x}/{y}.webp", "index": FOLDER + "/index.json", "towns": "preview/towns.json", "credit": CREDIT}


def main() -> None:
    """No argument: the release and the file to fetch. One: the archive to unpack."""
    doc = table()
    if len(sys.argv) < 2:
        print(doc["release"], doc["file"])
    else:
        print(unpack(Path(sys.argv[1]), held(), doc["sha256"]), "files")


if __name__ == "__main__":
    main()
