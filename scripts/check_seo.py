"""Check what a search engine reads on SwimSignal's pages (docs/SEARCH-2026-12.md).

    python scripts/check_seo.py site                      # a built site folder
    python scripts/check_seo.py https://swimsignal.co.uk  # the live site (about 3,200 pages, 2 to 3 minutes)

Every page in sitemap.xml is read as served, with no script run. An error is something wrong on any reading: a page
missing, no title or description, a canonical link that is not the page's own address, noindex on a listed page,
structured data that does not parse, or a title or description that calls water safe or clean. A warning is
something to look at: a shared title or description, a caveat that a search result would cut off, or a page that no
other listed page links to. Exit status 1 if there is any error.
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import html
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urldefrag, urljoin

UA = "Mozilla/5.0 (compatible; SwimSignal search check; +https://swimsignal.co.uk/about)"
SNIPPET = 160   # about what a desktop result shows of a description
CAVEAT = re.compile(r"not a (?:forecast|water test)", re.I)
CLAIM = re.compile(r"\bsafe to swim\b|\b(?:is|are) (?:safe|clean)\b|\bclean (?:water|today)\b", re.I)


def _one(pattern: str, text: str) -> str:
    m = re.search(pattern, text, re.S)
    return html.unescape(m.group(1)).strip() if m else ""


def read(url: str, text: str) -> dict:
    """What the checks need from one page. url: the address the sitemap gives for it."""
    head = text.split("</head>", 1)[0]
    body = re.sub(r"<(script|style|svg|template)\b.*?</\1>", "", text[len(head):], flags=re.S)
    base = urljoin(url, _one(r'<base href="([^"]*)"', head) or "")
    links = {urldefrag(urljoin(base, html.unescape(h)))[0].removesuffix("index.html")
             for h in re.findall(r'<a\s[^>]*?href="([^"]*)"', body)}
    bad_json = 0
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
        try:
            json.loads(block)
        except ValueError:
            bad_json += 1
    return {"url": url, "title": _one(r"<title>(.*?)</title>", head),
            "description": _one(r'<meta name="description" content="([^"]*)"', head),
            "canonical": _one(r'<link rel="canonical" href="([^"]*)"', head),
            "noindex": bool(re.search(r'<meta name="robots" content="[^"]*noindex', head)),
            "h1": len(re.findall(r"<h1[\s>]", body)), "bad_json": bad_json, "links": links - {url}}


def check(pages: list[dict], missing: list[str]) -> tuple[list[str], list[str]]:
    """(errors, warnings) over every listed page."""
    errors, warnings = [f"{u}: listed in the sitemap, not found" for u in missing], []
    linked = set().union(*(p["links"] for p in pages)) if pages else set()
    shared = {k: collections.Counter(p[k] for p in pages if p[k]) for k in ("title", "description")}
    for p in pages:
        u = p["url"]
        for key in ("title", "description"):
            if not p[key]:
                errors.append(f"{u}: no {key}")
            elif shared[key][p[key]] > 1:
                warnings.append(f"{u}: shares its {key} with {shared[key][p[key]] - 1} other page(s)")
            if CLAIM.search(p[key]):
                errors.append(f"{u}: the {key} calls water safe or clean: {p[key]!r}")
        if p["canonical"] != u:
            errors.append(f"{u}: canonical link is {p['canonical'] or 'missing'}")
        if p["noindex"]:
            errors.append(f"{u}: noindex, but listed in the sitemap")
        if p["bad_json"]:
            errors.append(f"{u}: structured data does not parse")
        if p["h1"] != 1:
            warnings.append(f"{u}: {p['h1']} main headings")
        m = CAVEAT.search(p["description"])
        if m and m.end() > SNIPPET:
            warnings.append(f"{u}: the caveat ends at character {m.end()} of the description, past a search result's cut")
        if u not in linked:
            warnings.append(f"{u}: no other listed page links to it")
    return errors, warnings


def _fetch(url: str) -> str | None:
    for wait in (0, 2, 6):   # the host answers 503 to a few requests in a few thousand
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return None
        except (OSError, http.client.HTTPException):   # a reset, or a page cut off part way
            pass
    return None


def load(where: str) -> tuple[list[dict], list[str]]:
    """(pages, missing) from a live address or a built folder. A folder's sitemap names the published addresses; each
    is read from the file at the same path under the sitemap's first address, which is the site's root."""
    live = where.startswith(("http://", "https://"))
    xml = _fetch(where.rstrip("/") + "/sitemap.xml") if live else (Path(where) / "sitemap.xml").read_text()
    urls = [html.unescape(u) for u in re.findall(r"<loc>(.*?)</loc>", xml or "")]
    if not urls:
        raise SystemExit(f"no sitemap at {where}")

    def text(url: str) -> str | None:
        if live:
            return _fetch(url)
        rel = url.removeprefix(urls[0])
        f = Path(where) / (rel + "index.html" if not rel or rel.endswith("/") else rel)
        return f.read_text() if f.is_file() else None
    with cf.ThreadPoolExecutor(6) as pool:
        got = list(pool.map(text, urls))
    return ([read(u, t) for u, t in zip(urls, got) if t is not None], [u for u, t in zip(urls, got) if t is None])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("where", help="a built site folder, or the live site's address")
    ap.add_argument("--show", type=int, default=15, help="how many of each kind to print")
    args = ap.parse_args(argv)
    pages, missing = load(args.where)
    errors, warnings = check(pages, missing)
    print(f"{len(pages)} pages read, {len(errors)} errors, {len(warnings)} warnings")
    for name, lines in (("error", errors), ("warning", warnings)):
        kinds: dict[str, list[str]] = collections.defaultdict(list)
        for line in lines:
            kinds[re.sub(r"\d+|'.*'|https?://\S+", "#", line.split(": ", 1)[1])].append(line)
        for group in sorted(kinds.values(), key=len, reverse=True):
            print(f"\n{len(group)} {name}(s), for example:")
            print("\n".join("  " + x for x in group[:args.show]))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
