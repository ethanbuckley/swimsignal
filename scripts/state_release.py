"""Put the build's state on the rolling `state` release, and take it back (site.yml).

    python scripts/state_release.py publish FILE...       # each file replaces its copy only once checked
    python scripts/state_release.py restore DIR [NAME...]  # everything, or the names given, checked, into DIR

Why this exists (31 Dec 2026). A release file must be under 2 GiB, and the forecast log (dipcast.duckdb) was 1.1 GB
and growing by about 25 MB a day. `gh release upload --clobber` also deletes the old file before it uploads the new one.

A database (*.duckdb) goes up as zstd-compressed parts under 2 GiB, named after the database's own checksum, and a
small manifest (NAME.manifest.json) that lists them with the whole file's checksum and each table's row count. The
parts go up first and each is checked against GitHub's own digest. Only then does the manifest swap, by rename. The
snapshot before this one stays on the release. A database with fewer rows in any table than the release's copy is
refused: the logs only grow, so that means a lost or partial state.

Any other file goes up as NAME.next, is checked, and is renamed into place (as scripts/sea_temp_upload.sh does); one
the release already has, byte for byte, is left alone.

A failure leaves the old copy, puts state-publish-failed.json on the release (monitoring/launch_monitor.py alerts on
it) and exits 1.

`restore` needs no token: the release is public. It puts the database back byte for byte and checks it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

REPO = os.environ.get("RELEASE_REPO") or os.environ.get("GITHUB_REPOSITORY") or "ethanbuckley/swimsignal"
TAG = os.environ.get("RELEASE_TAG") or "state"
PART_BYTES = 1024 ** 3                  # GitHub's limit is "under 2 GiB" a file
FAILED = "state-publish-failed.json"
LOCKED = ".cms"                         # encrypted copies (state_backup_scotland.sh): never restored into a build
MANIFEST = ".manifest.json"
LEGACY = ".before-parts"                # the single-file database copy from before this script, kept
TRIES, WAIT = 3, 10.0
PART_RE = re.compile(r"^(?P<db>.+\.duckdb)\.[0-9a-f]{12}\.zst\.\d{3}$")


class Refused(RuntimeError):
    """The release is left as it was."""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


class Release:
    """The release's files, through `gh api` (REST) to list and change, plain HTTPS to read."""

    def __init__(self, repo: str = REPO, tag: str = TAG):
        self.repo, self.tag = repo, tag
        self._id = self._listed = None   # one listing serves until something on the release changes

    def forget(self) -> None:
        self._listed = None

    def _gh(self, *args: str) -> str:
        return subprocess.run(["gh", *args], check=True, capture_output=True, text=True, timeout=900).stdout

    def assets(self) -> dict[str, dict]:
        if self._listed is not None:
            return self._listed
        self._id = self._id or json.loads(self._gh("api", f"repos/{self.repo}/releases/tags/{self.tag}"))["id"]
        found, page = {}, 1
        while True:     # 100 a page: the monthly files add up
            batch = json.loads(self._gh("api", f"repos/{self.repo}/releases/{self._id}/assets?per_page=100&page={page}"))
            found.update({a["name"]: a for a in batch})
            if len(batch) < 100:
                self._listed = found
                return found
            page += 1

    def _change(self, *args: str) -> None:
        try:
            self._gh(*args)
        finally:
            self.forget()

    def upload(self, path: Path) -> None:
        self._change("release", "upload", self.tag, str(path), "--repo", self.repo)

    def rename(self, asset: dict, name: str) -> None:
        self._change("api", "-X", "PATCH", f"repos/{self.repo}/releases/assets/{asset['id']}", "-f", f"name={name}")

    def delete(self, asset: dict) -> None:
        self._change("api", "-X", "DELETE", f"repos/{self.repo}/releases/assets/{asset['id']}")

    def fetch(self, asset: dict, dest: Path) -> None:
        with urllib.request.urlopen(asset["browser_download_url"], timeout=120) as r, open(dest, "wb") as f:
            while block := r.read(1 << 20):
                f.write(block)


def _retry(rel, what: str, do, done) -> None:
    """Call do() until done() says the release has what was asked for. A request can succeed on GitHub and still
    report a dropped connection, so done() is asked after every try, failed or not."""
    last = None
    for i in range(TRIES):
        try:
            do()
        except Exception as e:  # noqa: BLE001 - checked below, whatever it was
            last = getattr(e, "stderr", None) or str(e)
        try:
            if done():
                return
        except Exception as e:  # noqa: BLE001
            last = str(e)
        if i < TRIES - 1:
            time.sleep(WAIT)
            getattr(rel, "forget", lambda: None)()   # ask GitHub again, not the listing from before the wait
    raise Refused(f"{what} failed: {(last or 'the release does not show it').strip()[:300]}")


def download(rel, asset: dict, dest: Path) -> Path:
    """The asset into `dest`, the size and digest GitHub gives checked."""
    def whole():
        if not dest.is_file() or dest.stat().st_size != asset["size"]:
            return False
        return not asset.get("digest") or asset["digest"] == f"sha256:{sha256(dest)}"
    _retry(rel, f"download of {asset['name']}", lambda: rel.fetch(asset, dest), whole)
    return dest


def remove(rel, name: str) -> None:
    if name not in rel.assets():
        return

    def do():
        a = rel.assets().get(name)
        if a:
            rel.delete(a)
    _retry(rel, f"delete of {name}", do, lambda: name not in rel.assets())


def rename(rel, name: str, new: str) -> None:
    def do():
        a = rel.assets().get(name)
        if a:
            rel.rename(a, new)
    def done():
        have = rel.assets()
        return new in have and name not in have
    _retry(rel, f"rename of {name} to {new}", do, done)


def upload(rel, path: Path) -> None:
    """Upload `path` under its own name and check what arrived. A wrong or half file of that name is removed first."""
    size, digest = path.stat().st_size, f"sha256:{sha256(path)}"

    def arrived():
        a = rel.assets().get(path.name)
        if not a or a["size"] != size or a.get("state", "uploaded") != "uploaded":
            return False
        if a.get("digest"):
            return a["digest"] == digest
        with tempfile.TemporaryDirectory() as tmp:   # no digest from GitHub: read it back
            return f"sha256:{sha256(download(rel, a, Path(tmp) / 'back'))}" == digest

    if path.name in rel.assets() and arrived():
        return

    def do():
        if path.name in rel.assets():
            remove(rel, path.name)
        rel.upload(path)
    _retry(rel, f"upload of {path.name}", do, arrived)


def replace(rel, path: Path, name: str, keep_prev: bool = False) -> None:
    """Make `path` the release's `name`. The old one goes only after the new one is on the release and checked."""
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp) / f"{name}.next"
        staged.write_bytes(path.read_bytes())
        upload(rel, staged)
    had = name in rel.assets()
    if had:
        remove(rel, f"{name}.prev")
        rename(rel, name, f"{name}.prev")
    try:
        rename(rel, f"{name}.next", name)
    except Refused:
        if had:
            rename(rel, f"{name}.prev", name)
        raise
    if had and not keep_prev:
        try:
            remove(rel, f"{name}.prev")
        except Refused as e:
            print(f"::warning title=state release::{e}")


def table_rows(path: Path) -> dict[str, int]:
    import duckdb

    if Path(f"{path}.wal").exists():     # a build stopped mid-write: put the log's tail into the file that is copied
        con = duckdb.connect(str(path))
        con.execute("CHECKPOINT")
        con.close()
    con = duckdb.connect(str(path), read_only=True)
    try:
        return {t: con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
                for (t,) in con.execute("SHOW TABLES").fetchall()}
    finally:
        con.close()


def read_manifest(rel, assets: dict, name: str, tmp: Path) -> dict | None:
    a = assets.get(name + MANIFEST) or assets.get(name + MANIFEST + ".prev")   # .prev: between the two renames
    if not a:
        return None
    return json.loads(download(rel, a, tmp / "manifest.json").read_text())


def pack(path: Path, out: Path, digest: str) -> list[Path]:
    """`path` compressed with zstd into parts of at most PART_BYTES, after checking it decompresses to the same."""
    import pyarrow as pa

    packed = out / "packed.zst"
    with open(path, "rb") as src, pa.OSFile(str(packed), "wb") as raw, pa.CompressedOutputStream(raw, "zstd") as z:
        while block := src.read(1 << 22):
            z.write(block)
    back = hashlib.sha256()
    with pa.OSFile(str(packed), "rb") as raw, pa.CompressedInputStream(raw, "zstd") as z:
        while block := z.read(1 << 22):
            back.update(block)
    if back.hexdigest() != digest:
        raise Refused(f"{path.name} does not decompress to itself; not uploaded")
    parts = []
    with open(packed, "rb") as src:
        while True:
            part = out / f"{path.name}.{digest[:12]}.zst.{len(parts):03d}"
            left = PART_BYTES
            with open(part, "wb") as f:
                while left and (block := src.read(min(left, 1 << 22))):
                    f.write(block)
                    left -= len(block)
            if part.stat().st_size == 0:
                part.unlink()
                break
            parts.append(part)
    packed.unlink()
    return parts


def publish_database(rel, path: Path) -> None:
    name = path.name
    rows = table_rows(path)
    with tempfile.TemporaryDirectory(dir=os.environ.get("RUNNER_TEMP")) as t:
        tmp = Path(t)
        assets = rel.assets()
        old = read_manifest(rel, assets, name, tmp)
        if old:
            old_rows = old["tables"]
        elif name in assets:             # the release still has the single file from before this script
            old_rows = table_rows(download(rel, assets[name], tmp / "release.duckdb"))
            (tmp / "release.duckdb").unlink()
        else:
            old_rows = {}
        less = [f"{t_} {rows.get(t_, 'missing')} < {n}" for t_, n in old_rows.items() if rows.get(t_, -1) < n]
        if less:
            raise Refused(f"this run's {name} holds less than the release's ({', '.join(less)}); not replacing it")
        print(f"{name}: {sum(rows.values())} rows in {len(rows)} tables (release {sum(old_rows.values())})")

        digest = sha256(path)
        parts = pack(path, tmp, digest)
        for p in parts:
            upload(rel, p)
        doc = {"name": name, "sha256": digest, "bytes": path.stat().st_size, "compression": "zstd",
               "made_at": datetime.now(UTC).isoformat(timespec="seconds"), "tables": rows,
               "parts": [{"name": p.name, "bytes": p.stat().st_size, "sha256": sha256(p)} for p in parts]}
        manifest = tmp / (name + MANIFEST)
        manifest.write_text(json.dumps(doc, indent=1) + "\n")
        replace(rel, manifest, name + MANIFEST, keep_prev=True)
        total = sum(p["bytes"] for p in doc["parts"])
        print(f"{name}: {len(parts)} part(s), {total} bytes, checked; manifest in place")

    # Tidying. The new copy is in place, so a failure here is a warning, not a failed publish.
    try:
        keep = {p["name"] for d in (doc, old or {}) for p in d.get("parts", [])}
        for n in rel.assets():
            m = PART_RE.match(n)
            if m and m["db"] == name and n not in keep:
                remove(rel, n)
        have = rel.assets()
        if name in have and name + LEGACY not in have:   # or a script would go on reading a copy that never changes
            rename(rel, name, name + LEGACY)
    except Exception as e:  # noqa: BLE001
        print(f"::warning title=state release::old files of {name} not tidied: {e}")


def publish(rel, files: list[Path]) -> None:
    """Each file in the order given; the first failure stops the rest (coverage must never pass the history)."""
    missing = [str(f) for f in files if not f.is_file()]
    if missing:
        raise Refused(f"not in this build's state: {', '.join(missing)}")
    for f in files:
        if f.suffix == ".duckdb":
            publish_database(rel, f)
        elif (have := rel.assets().get(f.name)) and have.get("digest") == f"sha256:{sha256(f)}":
            print(f"{f.name}: unchanged, already on the release")   # past months: 17 files and counting
        else:
            replace(rel, f, f.name)
            print(f"{f.name}: replaced")


def mark_failed(rel, why: str | None) -> None:
    """Put or clear the marker the monitor alerts on. Best effort: its age check covers what this cannot."""
    try:
        if why is None:
            if FAILED in rel.assets():
                remove(rel, FAILED)
            return
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / FAILED
            p.write_text(json.dumps({"at": datetime.now(UTC).isoformat(timespec="seconds"), "why": why[:500]}) + "\n")
            if FAILED in rel.assets():
                remove(rel, FAILED)
            upload(rel, p)
    except Exception as e:  # noqa: BLE001
        print(f"::warning title=state release::could not {'clear' if why is None else 'set'} {FAILED}: {e}")


def restore_database(rel, assets: dict, name: str, dest: Path) -> None:
    import pyarrow as pa

    with tempfile.TemporaryDirectory(dir=dest) as t:
        tmp = Path(t)
        doc = read_manifest(rel, assets, name, tmp)
        packed = tmp / "packed.zst"
        with open(packed, "wb") as whole:
            for p in doc["parts"]:
                if p["name"] not in assets:
                    raise Refused(f"{name}: the manifest lists {p['name']}, which the release does not have")
                got = download(rel, assets[p["name"]], tmp / "part")
                if sha256(got) != p["sha256"]:
                    raise Refused(f"{name}: {p['name']} is not the file the manifest lists")
                with open(got, "rb") as f:
                    while block := f.read(1 << 22):
                        whole.write(block)
                got.unlink()
        out = tmp / name
        with pa.OSFile(str(packed), "rb") as raw, pa.CompressedInputStream(raw, "zstd") as z, open(out, "wb") as f:
            while block := z.read(1 << 22):
                f.write(block)
        if sha256(out) != doc["sha256"]:
            raise Refused(f"{name}: the restored file does not match the manifest's checksum")
        Path(dest / f"{name}.wal").unlink(missing_ok=True)
        os.replace(out, dest / name)
    print(f"{name}: restored, {doc['bytes']} bytes, checksum ok")


def restore(rel, dest: Path, names: list[str] | None = None) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    assets = rel.assets()
    databases = {n.removesuffix(".prev").removesuffix(MANIFEST) for n in assets
                 if n.endswith((MANIFEST, MANIFEST + ".prev"))}
    plain = {}
    for n, a in assets.items():
        base = n.removesuffix(".prev")   # NAME.prev alone: the run stopped between the two renames
        if (PART_RE.match(n) or MANIFEST in n or base == FAILED or n.endswith((".next", LEGACY))
                or base.endswith(LOCKED) or base in databases or (n.endswith(".prev") and base in assets)):
            continue
        plain[base] = a
    wanted = names or sorted(databases | set(plain))
    unknown = [n for n in wanted if n not in databases and n not in plain]
    if unknown:
        raise Refused(f"the release has no {', '.join(unknown)}")
    for n in wanted:
        if Path(n).name != n:
            raise Refused(f"not a file name: {n!r}")
        if n in databases:
            restore_database(rel, assets, n, dest)
        else:
            with tempfile.TemporaryDirectory(dir=dest) as t:
                os.replace(download(rel, plain[n], Path(t) / n), dest / n)
            print(f"{n}: restored")


def main(argv: list[str] | None = None, rel=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("publish")
    p.add_argument("files", nargs="+", type=Path)
    r = sub.add_parser("restore")
    r.add_argument("dest", type=Path)
    r.add_argument("names", nargs="*")
    a = ap.parse_args(argv)
    rel = rel or Release()
    try:
        if a.cmd == "restore":
            restore(rel, a.dest, a.names)
        else:
            publish(rel, a.files)
            mark_failed(rel, None)
    except Exception as e:  # noqa: BLE001 - say why, mark it, fail
        print(f"::error title=state release::{e}")
        if a.cmd == "publish":
            mark_failed(rel, str(e))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
