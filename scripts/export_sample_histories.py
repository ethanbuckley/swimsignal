"""Past-sample histories for the Republic of Ireland and Wales (docs/SAMPLE-HISTORY-CONTRACT-v1.md): every published
lab sample at a bathing water, dated, from the official body that took it. Observations only: no forecast, no model.
Off CI, by hand, from a home connection (NRW's bathing-water service refuses GitHub's runners). Two steps:

    # 1. fetch: raw answers and a ledger into a directory outside the repo (or data/raw/... for the small Welsh one)
    uv run python scripts/export_sample_histories.py fetch ireland --raw <dir>
    uv run python scripts/export_sample_histories.py fetch wales --raw data/raw/nrw_sample_history \\
        --wqa <dir with NRW's Water Quality Archive zips: Wye and Carmarthen Bay and the Gower, 2020s and 2010s>
    # Northern Ireland (4 Dec 2026): DAERA's list and its ten yearly results pages, 11 requests, cap 14
    uv run python scripts/export_sample_histories.py fetch northern_ireland --raw data/raw/daera_sample_history
    uv run python scripts/export_sample_histories.py export northern_ireland --raw data/raw/daera_sample_history
    # 2. export: the versioned file the site reads, from those raw answers only (no request)
    uv run python scripts/export_sample_histories.py export ireland --raw <dir>
    uv run python scripts/export_sample_histories.py export wales --raw data/raw/nrw_sample_history \\
        --raw-all data/raw/nrw_sample_history_all
    # Every Welsh water (1.1.0): a sizing request, then the pages, into one new directory
    uv run python scripts/export_sample_histories.py size wales_all --raw data/raw/nrw_sample_history_all
    uv run python scripts/export_sample_histories.py fetch wales_all --raw data/raw/nrw_sample_history_all

Fetch rules (the brief of 13 Nov 2026): every request is sized before the run, counted against CAPS, paced PACE_S
apart and written to <raw>/ledger.jsonl with its status, bytes and SHA-256. The first answer that is not HTTP 200 stops
the fetch: nothing is retried and the export refuses a raw directory whose ledger ends in a refusal.

Ireland, sized 13 Nov 2026 15:19 UTC: 25,895 in-season and 1,034 out-of-season results, 5,000 a page, so 6 + 1 pages
and the list of waters (757 KB): 8 requests, about 11 MB, under a minute. Cap 16.
Wales: NRW's bathing-water service answers a filter by bathing water (`bwq_bathingWater.eubwidNotation`): one request
for each of the two waters (30 and 16 samples on 13 Nov). Cap 6. The Water Quality Archive is read from zips already
downloaded (DataMapWales's ShareFile folder has no plain download address): nothing is fetched for it.
Every Welsh water, sized 29 Nov 2026: one page before 2023 was full, so the service holds more than a page a water
(from 2001; its rows before 2012 count faecal coliforms, not E. coli). One calendar year at a time, 1,000 rows a
page, 2026 back to 2012: 30 pages and the sizing request, 31 of a cap of 130, 41.6 MB (docs/WALES-SAMPLE-HISTORY-2026-11.md).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import logging
import sys
import time
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import httpx

from dipcast import config, sample_history as sh

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("export_sample_histories")

CAPS = {"ireland": 16, "wales": 6, "wales_all": 130, "northern_ireland": 14}
PACE_S = 2.0
EPA_PER_PAGE = 5000
NRW_ALL_PAGE = 1000   # asked for; the service serves at most its own limit (wales.PAGE says 200)
NRW_SAMPLES = "https://environment.data.gov.uk/wales/bathing-waters/doc/bathing-water-quality/in-season/sample.json"


class Ledger:
    """Requests against a cap, each logged; the first answer that is not 200 stops the run."""

    def __init__(self, raw: Path, cap: int):
        self.raw, self.cap = raw, cap
        self.path = raw / "ledger.jsonl"
        # A fetch in two steps (sizing, then the pages) counts both against the one cap.
        self.n = len([x for x in self.path.read_text().splitlines() if x.strip()]) if self.path.exists() else 0

    def get(self, c: httpx.Client, url: str, params: dict, name: str) -> bytes:
        if self.n >= self.cap:
            raise RuntimeError(f"stopped at the cap of {self.cap} requests")
        if self.n:
            time.sleep(PACE_S)
        self.n += 1
        at = datetime.now(UTC).isoformat(timespec="seconds")
        r = c.get(url, params=params, timeout=120)
        body = r.content
        entry = {"n": self.n, "at": at, "url": str(r.request.url), "status": r.status_code, "bytes": len(body),
                 "sha256": hashlib.sha256(body).hexdigest(), "file": name if r.status_code == 200 else None}
        with self.path.open("a") as f:
            f.write(json.dumps(entry) + "\n")
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code} from {r.request.url}: stopped, nothing more fetched")
        # A name ending .gz is stored gzipped (no timestamp); the ledger's SHA-256 is of the bytes as received.
        (self.raw / name).write_bytes(gzip.compress(body, mtime=0) if name.endswith(".gz") else body)
        log.info("%d. %s %d bytes", self.n, name, len(body))
        return body


def fetch_ireland(raw: Path) -> None:
    led = Ledger(raw, CAPS["ireland"])
    with httpx.Client(headers={"User-Agent": config.USER_AGENT}) as c:
        led.get(c, sh.EPA_LOCATIONS, {"page": 1, "per_page": EPA_PER_PAGE}, "locations.json")
        for kind, url in (("in", sh.EPA_IN_SEASON), ("out", sh.EPA_OUT_SEASON)):
            first = json.loads(led.get(c, url, {"page": 1, "per_page": EPA_PER_PAGE}, f"{kind}_p1.json"))
            pages = -(-first["count"] // EPA_PER_PAGE)
            for p in range(2, pages + 1):
                led.get(c, url, {"page": p, "per_page": EPA_PER_PAGE}, f"{kind}_p{p}.json")


def fetch_northern_ireland(raw: Path) -> None:
    """DAERA's list of bathing waters (its public layer) and its yearly results pages, 2017 to 2026: 11 requests.
    Sized 4 Dec 2026: the pages for 2017 to 2026 answer 200 and those for 2014 to 2016 answer 404, so 2017 is the first."""
    from dipcast import northern_ireland as ni
    led = Ledger(raw, CAPS["northern_ireland"])
    with httpx.Client(headers={"User-Agent": config.USER_AGENT}, follow_redirects=True) as c:
        led.get(c, ni.LAYER, {"where": "1=1", "outFields": ni.FIELDS, "returnGeometry": "true", "outSR": "4326", "f": "json"},
                "layer.json")
        for year in sh.DAERA_YEARS:
            led.get(c, sh.DAERA_RESULTS.format(year), {}, f"results_{year}.html.gz")


def fetch_wales(raw: Path, wqa: Path) -> None:
    led = Ledger(raw, CAPS["wales"])
    with httpx.Client(headers={"User-Agent": config.USER_AGENT}) as c:
        for w in sh.WALES_WATERS:
            led.get(c, NRW_SAMPLES, {"_pageSize": 200, "bwq_bathingWater.eubwidNotation": w["bw_id"]}, f"bwq_{w['bw_id']}.json")
    # The archive's rows at the two bathing-water stations, every parameter, from the zips as downloaded.
    stations = {w["station"] for w in sh.WALES_WATERS}
    rows, header, zips = [], None, []
    for z in sorted(wqa.glob("*_Water_Quality_Archive.zip")):
        with zipfile.ZipFile(z) as zf:
            name = zf.namelist()[0]
            with zf.open(name) as f:
                for i, line in enumerate(f):
                    text = line.decode("utf-8-sig")
                    if i == 0:
                        header = header or text
                        continue
                    if text.split(",", 1)[0] in stations:
                        rows.append(text)
        zips.append({"file": z.name, "bytes": z.stat().st_size, "sha256": hashlib.sha256(z.read_bytes()).hexdigest(),
                     "csv_modified": "{:04d}-{:02d}-{:02d}".format(*zipfile.ZipFile(z).infolist()[0].date_time[:3])})
    if header is None:
        raise RuntimeError(f"no Water Quality Archive zips in {wqa}")
    (raw / "wqa_rows.csv").write_text(header + "".join(rows))
    (raw / "wqa_zips.json").write_text(json.dumps(zips, indent=1) + "\n")
    log.info("archive: %d rows at %s from %d zips", len(rows), sorted(stations), len(zips))


def size_wales_all(raw: Path) -> None:
    """Sizing for every Welsh water: one page of NRW's in-season samples before 2023. An empty page means the service
    holds nothing older, so paging all of it costs about as many requests as export_typical_readings' 23 from May 2023."""
    led = Ledger(raw, CAPS["wales_all"])
    with httpx.Client(headers={"User-Agent": config.USER_AGENT}) as c:
        res = json.loads(led.get(c, NRW_SAMPLES, {"_pageSize": 200, "max-sampleDateTime.inXSDDateTime": "2023-01-01T00:00:00"},
                                 "size_before_2023.json.gz"))["result"]
    log.info("before 2023: %d samples on the first page, next page: %s", len(res.get("items") or []), bool(res.get("next")))


def fetch_wales_all(raw: Path, first_year: int = 2012, last_year: int = 2026) -> None:
    """Every in-season sample NRW's bathing-water service holds, one calendar year at a time, newest first, until a page
    has no next. E. coli starts in 2012: the sizing page's earlier rows carry faecal coliforms instead. Pages ask for
    NRW_ALL_PAGE samples; the service may serve fewer, and the page numbers follow what it serves. A year starts only
    when the requests left cover the pages the year before took, plus one, so the file ends on a whole year. The cap
    counts the sizing request too."""
    led = Ledger(raw, CAPS["wales_all"])
    need = 3
    with httpx.Client(headers={"User-Agent": config.USER_AGENT}) as c:
        for year in range(last_year, first_year - 1, -1):
            if CAPS["wales_all"] - led.n < need + 1:
                log.info("stopped before %d: %d requests left, the year before took %d", year, CAPS["wales_all"] - led.n, need)
                break
            page = 0
            while True:
                params = {"_pageSize": NRW_ALL_PAGE, "_page": page, "min-sampleDateTime.inXSDDateTime": f"{year}-01-01T00:00:00",
                          "max-sampleDateTime.inXSDDateTime": f"{year}-12-31T23:59:59"}
                res = json.loads(led.get(c, NRW_SAMPLES, params, f"y{year}_p{page:02d}.json.gz"))["result"]
                if not res.get("items") or not res.get("next"):
                    break
                page += 1
            need = page + 1
            log.info("%d: %d pages, %d requests in all", year, page + 1, led.n)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("step", choices=("size", "fetch", "export"))
    ap.add_argument("nation", choices=("ireland", "wales", "wales_all", "northern_ireland"))
    ap.add_argument("--raw", type=Path, required=True)
    ap.add_argument("--wqa", type=Path)
    ap.add_argument("--raw-all", type=Path, help="Wales: the wales_all fetch (every water); without it, the two river waters only")
    ap.add_argument("--out", type=Path, help="default: data/research/sample_history_<nation>.v1.json")
    a = ap.parse_args()
    if a.step == "size":
        if a.nation != "wales_all":
            sys.exit("sizing is a step of its own for wales_all only")
        a.raw.mkdir(parents=True, exist_ok=True)
        if any(a.raw.iterdir()):
            sys.exit(f"{a.raw} is not empty: size into a new directory")
        size_wales_all(a.raw)
        return
    if a.step == "fetch":
        a.raw.mkdir(parents=True, exist_ok=True)
        if a.nation == "wales_all":   # after the sizing step, in the same directory
            if {p.name for p in a.raw.iterdir()} != {"ledger.jsonl", "size_before_2023.json.gz"}:
                sys.exit(f"{a.raw} must hold only the sizing step's ledger and page")
            fetch_wales_all(a.raw)
            return
        if any(a.raw.iterdir()):
            sys.exit(f"{a.raw} is not empty: fetch into a new directory")
        if a.nation == "northern_ireland":
            fetch_northern_ireland(a.raw)
        else:
            fetch_ireland(a.raw) if a.nation == "ireland" else fetch_wales(a.raw, a.wqa)
        return
    if a.nation == "wales_all":
        sys.exit("export wales reads both raw directories: export wales --raw data/raw/nrw_sample_history "
                 "--raw-all data/raw/nrw_sample_history_all")
    doc = (sh.export_northern_ireland(a.raw) if a.nation == "northern_ireland"
           else sh.export_ireland(a.raw) if a.nation == "ireland" else sh.export_wales(a.raw, a.raw_all))
    out = a.out or sh.FILES[a.nation]
    text = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    out.write_text(text + "\n")
    log.info("%s: %d samples at %d waters, %d bytes -> %s", a.nation, doc["coverage"]["samples"],
             doc["coverage"]["waters"], len(text), out)


if __name__ == "__main__":
    main()
