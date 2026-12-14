"""Posts for the SwimSignal Facebook Page from the issued-forecast history (src/dipcast/autopost.py, docs/AUTOPOST.md).

Dry run over past days, nothing posted:
    PYTHONPATH=src python scripts/autopost.py dry-run --issued <folder with issued-YYYY-MM.parquet> \
        --from 2026-12-01 --to 2026-12-14 --out <folder>
writes, for each UK day, the post the rules would have made (<day>-<kind>-<region>.png and .txt), a log of them
(log.json) and a contact sheet (index.html) that also lists what was passed over and why.

One day (what a build would run after its evening issue):
    PYTHONPATH=src python scripts/autopost.py today --issued $DIPCAST_STATE --log $DIPCAST_STATE/autopost-log.json \
        --out <folder> --photos <folder> --fetch-photo [--post]
--fetch-photo asks Geograph for the larger copy of the one photo the post uses (scripts/fetch_post_photos.py), into
--photos; if that fails the picture uses the guide's 640 px copy.
--post posts only when DIPCAST_AUTOPOST=page, FB_PAGE_ID and FB_PAGE_TOKEN are all set (autopost.posting_on);
without them it is a dry run whatever the flag says.
"""

from __future__ import annotations

import argparse
import html
import io
import json
import os
import sys
import urllib.error
from datetime import date, datetime, timedelta
from pathlib import Path

from dipcast import autopost as ap


def write_post(post: ap.Post, out: Path, photos: Path | None = None) -> str:
    stem = f"{post.day}-{post.kind}-{post.region.lower().replace(' ', '-')}"
    img = ap.draw(post, large_dir=photos)
    img.save(out / f"{stem}.png", "PNG", optimize=True)
    (out / f"{stem}.txt").write_text(post.caption + "\n")
    return f"{stem}.png"


def sheet(out: Path, days: list[dict], title: str) -> None:
    rows = []
    for d in days:
        p = d.get("post")
        passed = "".join(f"<li>{html.escape(x['kind'])}, {html.escape(x['region'])} ({html.escape(x['spot'])}): "
                         f"{html.escape(x['why'])}</li>" for x in d["passed"])
        if p:
            cap = html.escape(p["caption"]).replace("\n", "<br>")
            rows.append(f"<section><h2>{d['day']} <small>{html.escape(p['kind'])}, {html.escape(p['region'])}, "
                        f"issue {html.escape(p['issue_id'])}</small></h2><div class=row><img src='{p['image']}' alt=''>"
                        f"<div><p class=cap>{cap}</p><p class=n>{len(p['caption'].split())} words</p>"
                        f"{'<details><summary>Passed over</summary><ul>' + passed + '</ul></details>' if passed else ''}"
                        f"</div></div></section>")
        else:
            rows.append(f"<section><h2>{d['day']} <small>no post{', issue ' + html.escape(d['issue']) if d['issue'] else ', no evening issue'}"
                        f"</small></h2>{'<ul>' + passed + '</ul>' if passed else '<p>Nothing worth a post.</p>'}</section>")
    (out / "index.html").write_text(f"""<!doctype html><meta charset=utf-8><title>{html.escape(title)}</title>
<style>body{{font:16px/1.45 -apple-system,sans-serif;max-width:1100px;margin:32px auto;padding:0 20px;color:#0f1c23}}
h2{{font-size:20px;margin:40px 0 10px}}small{{font-weight:400;color:#56666f}}.row{{display:flex;gap:28px;align-items:flex-start}}
img{{width:380px;border:1px solid #dde4e7}}.cap{{white-space:normal;max-width:560px}}.n{{color:#56666f}}li{{color:#56666f}}</style>
<h1>{html.escape(title)}</h1>
<p>What the automatic Page posts would have been, one UK day at a time, from each day's first issue between
{ap.POST_FROM_HOUR}:00 and {ap.POST_TO_HOUR}:00. Nothing was posted. Levels are the pages' own, as issued.</p>
{''.join(rows)}""")


def dry_run(a) -> int:
    places = ap.load_places()
    issues = ap.load_issues(a.issued, since=date.fromisoformat(a.start) - timedelta(days=2))
    a.out.mkdir(parents=True, exist_ok=True)
    posts: list[dict] = []
    days = []
    d, end = date.fromisoformat(a.start), date.fromisoformat(a.end)
    while d <= end:
        issue = ap.evening_issue(issues, d)
        entry = {"day": d.isoformat(), "issue": issue.issue_id if issue else "", "passed": []}
        if issue:
            post, entry["passed"] = ap.make_post(issue, ap.issue_before(issues, issue), places, posts)
            if post:
                e = ap.log_entry(post, "dry-run", write_post(post, a.out, a.photos))
                posts.append(e)
                entry["post"] = e
        days.append(entry)
        d += timedelta(days=1)
    ap.save_log(a.out / "log.json", posts)
    sheet(a.out, days, f"Automatic Page posts, dry run {a.start} to {a.end}")
    print(f"{len(posts)} posts over {len(days)} days -> {a.out / 'index.html'}")
    return 0


def today(a) -> int:
    places = ap.load_places()
    issues = ap.load_issues(a.issued, since=date.today() - timedelta(days=3))
    day = date.fromisoformat(a.day) if a.day else datetime.now(ap.LONDON).date()
    issue = ap.evening_issue(issues, day)
    if not issue:
        print(f"no issue from {ap.POST_FROM_HOUR}:00 UK on {day}: no post")
        return 0
    posts = ap.load_log(a.log)
    for other in a.also_log or []:   # e.g. the state release's copy: a lost cache must not mean a second post today
        known = {(e["day"], e["issue_id"]) for e in posts}
        posts += [e for e in ap.load_log(other) if (e["day"], e["issue_id"]) not in known]
    posts.sort(key=lambda e: e["day"])
    post, passed = ap.make_post(issue, ap.issue_before(issues, issue), places, posts)
    for x in passed:
        print(f"passed over: {x['kind']} {x['region']} {x['spot']}: {x['why']}")
    if not post:
        print("no post today")
        return 0
    a.out.mkdir(parents=True, exist_ok=True)
    if a.fetch_photo and a.photos and post.photo:
        a.photos.mkdir(parents=True, exist_ok=True)
        try:
            import fetch_post_photos as fp   # scripts/ is on the path when this runs as a script

            fp.fetch_one(post.spot, post.photo, a.photos, fp.load_manifest(a.photos))
        except Exception as e:  # noqa: BLE001 - a missing larger copy is never worth missing the post
            print(f"larger photo not fetched ({e}); using the guide's copy")
    name = write_post(post, a.out, a.photos)
    status, pid = "dry-run", ""
    if a.post and ap.posting_on():
        buf = io.BytesIO()
        ap.draw(post, large_dir=a.photos).save(buf, "PNG", optimize=True)
        try:
            pid = ap.post_photo(buf.getvalue(), post.caption, os.environ["FB_PAGE_ID"], os.environ["FB_PAGE_TOKEN"],
                                published=not a.unpublished)
        except urllib.error.HTTPError as e:   # Meta's own message: an expired or withdrawn token says so here
            print(f"post refused: {e.code} {e.read().decode(errors='replace')[:500]}")
            return 1
        status = "unpublished-test" if a.unpublished else "posted"
    elif a.post:
        print("--post given but posting is off (DIPCAST_AUTOPOST, FB_PAGE_ID, FB_PAGE_TOKEN): dry run")
    posts.append(ap.log_entry(post, status, name, pid))
    ap.save_log(a.log, posts)
    print(json.dumps({"status": status, "post_id": pid, "kind": post.kind, "region": post.region, "image": name}))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dry-run")
    d.add_argument("--issued", type=Path, required=True)
    d.add_argument("--from", dest="start", required=True)
    d.add_argument("--to", dest="end", required=True)
    d.add_argument("--out", type=Path, required=True)
    d.add_argument("--photos", type=Path, help="the larger photos (scripts/fetch_post_photos.py); else the guides' own")
    t = sub.add_parser("today")
    t.add_argument("--issued", type=Path, required=True)
    t.add_argument("--log", type=Path, required=True)
    t.add_argument("--also-log", type=Path, action="append", help="another copy of the log to read, never written")
    t.add_argument("--out", type=Path, required=True)
    t.add_argument("--photos", type=Path, help="the larger photos (scripts/fetch_post_photos.py); else the guides' own")
    t.add_argument("--fetch-photo", action="store_true", help="fetch the larger copy of today's photo into --photos")
    t.add_argument("--day", help="UK day, default today")
    t.add_argument("--post", action="store_true")
    t.add_argument("--unpublished", action="store_true", help="with --post: a photo only the Page's admins see")
    a = p.parse_args(argv)
    return dry_run(a) if a.cmd == "dry-run" else today(a)


if __name__ == "__main__":
    sys.exit(main())
