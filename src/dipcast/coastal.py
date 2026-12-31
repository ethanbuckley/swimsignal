"""Official English coastal observations, kept separate from our inland forecast."""

from datetime import datetime, timedelta
from html import escape
import json
from pathlib import Path
import re
import time
from zoneinfo import ZoneInfo

import httpx
import pandas as pd

CATALOGUE = "https://environment.data.gov.uk/doc/bathing-water.json"
PREDICTIONS = "https://environment.data.gov.uk/doc/bathing-water-quality/stp-risk-prediction.json"
LICENCE = "https://environment.data.gov.uk/bwq/"
CREDIT = "Environment Agency copyright and/or database right, Open Government Licence v3.0."
TZ = ZoneInfo("Europe/London")
FALLBACK = Path(__file__).resolve().parents[2] / "data" / "raw" / "coastal_catalogue.json"
ID = re.compile(r"uk[a-z0-9]+-\d{5}\Z")
KINDS = {"CoastalBathingWater": "coast", "TransitionalBathingWater": "estuary"}


def value(x):
    return x.get("_value") if isinstance(x, dict) else x


def uri(x):
    return x.get("_about", "") if isinstance(x, dict) else x or ""


def instant(x):
    stamp = pd.Timestamp(value(x))
    if pd.isna(stamp):
        raise ValueError("missing time")
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("Europe/London", ambiguous="raise", nonexistent="raise")
    return stamp.to_pydatetime()


def parse(catalogue, predictions, now, advice_available=True):
    """A normal NON_PRF_SITE record does not establish an official forecast or clean water.

    An "increased" record in force is the EA advising against bathing, whatever its origin: the
    notice the EA posts after a pollution incident has no `prfOriginType` (Plymouth Hoe East and
    West, 15:08 on 1 Oct 2026, beside that morning's "normal" forecast). It wins over a normal
    record in force at the same time; other disagreements are unavailable, never an all-clear."""
    by_site = {}
    for p in predictions:
        key = uri(p.get("stp_bathingWater")).rsplit("/", 1)[-1]
        by_site.setdefault(key, []).append(p)
    sites = []
    seen = set()
    for item in catalogue:
        kinds = [KINDS[t.rsplit("/", 1)[-1]] for t in item.get("type", [])
                 if t.rsplit("/", 1)[-1] in KINDS]
        if not kinds:
            continue
        key = item.get("eubwidNotation", "")
        name = value(item.get("name"))
        name = name.replace("`", "'") if isinstance(name, str) else name   # "Norman`s Bay" as the Agency has it
        if not ID.fullmatch(key) or not isinstance(name, str) or not name.strip() or key in seen:
            raise ValueError("invalid or duplicate bathing water")
        seen.add(key)
        assessment = item.get("latestComplianceAssessment", {})
        classification = value(assessment.get("complianceClassification", {}).get("name"))
        year = re.search(r"/year/(\d{4})\Z", uri(assessment))
        rating = {"value": classification, "year": int(year[1]), "source": uri(assessment)} \
            if classification in {"Excellent", "Good", "Sufficient", "Poor", "Closed"} and year else None
        advice = {"state": "unavailable" if not advice_available else "no_current_advice"}
        current = []
        for p in by_site.get(key, []):
            try:
                published, predicted, expires = (instant(p.get(k)) for k in ("publishedAt", "predictedAt", "expiresAt"))
                day = value(p.get("predictedOn"))
                level = uri(p.get("riskLevel")).rsplit("/", 1)[-1]
                origin = p.get("prfOriginType")
                if (predicted <= published <= now < expires and expires - predicted <= timedelta(hours=36)
                        and day == predicted.astimezone(TZ).date().isoformat()
                        and (level == "increased" or level == "normal" and origin in {"PRF_PROVIDED", "NON_PRF_SITE"})):
                    current.append({"state": "increased" if level == "increased" else
                                    "no_increased_risk" if origin == "PRF_PROVIDED" else "no_forecast",
                                    "origin": origin, "predicted_at": predicted.isoformat(),
                                    "published_at": published.isoformat(), "expires_at": expires.isoformat(),
                                    "source": uri(p)})
            except (ValueError, TypeError, OverflowError):
                continue
        if advice_available and current:
            # A warning in force stands; otherwise overlapping records must agree, and conflicting
            # ones are not an all-clear.
            warnings = [p for p in current if p["state"] == "increased"]
            if warnings:
                current = warnings
            if len({p["state"] for p in current}) > 1:
                advice = {"state": "unavailable"}
            else:
                advice = max(current, key=lambda p: datetime.fromisoformat(p["published_at"]))
        sites.append({"id": key, "name": name.strip(), "kind": kinds[0], "rating": rating,
                      "advice": advice, "profile": f"https://environment.data.gov.uk/bwq/profiles/profile.html?site={key}"})
    return sorted(sites, key=lambda s: s["name"].casefold())


def fetch(now=None, client=None):
    """At most six requests; a shared request budget; failures publish unavailability."""
    now = now or datetime.now(TZ)
    snapshot = {"fetched_at": now.isoformat(), "source": CATALOGUE, "licence": LICENCE,
                "credit": CREDIT, "status": "unavailable", "catalogue_state": "unavailable", "sites": []}
    deadline = time.monotonic() + 40
    own = client is None
    client = client or httpx.Client(follow_redirects=False)

    def items(url, params=None):
        rows = []
        for page in range(2):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("coastal source deadline")
            with client.stream("GET", url, params={**(params or {}), "_pageSize": 500, "_page": page},
                               timeout=min(12, remaining)) as response:
                response.raise_for_status()
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if time.monotonic() > deadline or len(body) > 4_000_000:
                        raise ValueError("source exceeded time or size budget")
            batch = json.loads(body)["result"]["items"]
            if not isinstance(batch, list) or any(not isinstance(x, dict) for x in batch):
                raise ValueError("invalid source rows")
            rows.extend(batch)
            if len(batch) < 500:
                return rows
        raise ValueError("source exceeded bounded page count")

    try:
        blocked = False
        try:
            catalogue = items(CATALOGUE)
            if not parse(catalogue, [], now):
                raise ValueError("empty catalogue")
            snapshot.update(catalogue_state="live", catalogue_fetched_at=now.isoformat())
        except Exception as exc:
            # Stable names and historical ratings can be kept; advice is never cached here.
            blocked = isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in {401, 403, 429}
            snapshot["catalogue_error"] = (f"HTTP {exc.response.status_code}" if isinstance(exc, httpx.HTTPStatusError)
                                            else type(exc).__name__)
            seed = json.loads(FALLBACK.read_text())
            catalogue = seed["items"]
            if seed["source"] != CATALOGUE or not parse(catalogue, [], now) or instant(seed["fetched_at"]) > now:
                raise ValueError("invalid catalogue fallback")
            snapshot.update(catalogue_state="cached", catalogue_fetched_at=seed["fetched_at"])
        predictions, available = [], True
        try:
            if blocked:
                raise ValueError("source refused this build; do not retry")
            # Yesterday can remain valid before this morning's issue; never show expired advice.
            for day in (now.astimezone(TZ).date(), now.astimezone(TZ).date() - timedelta(days=1)):
                predictions.extend(items(PREDICTIONS, {"predictedOn": day.isoformat()}))
        except Exception:
            available = False
        snapshot["sites"] = parse(catalogue, predictions, now, available)
        if not snapshot["sites"]:
            raise ValueError("no coastal sites")
        snapshot["status"] = ("ok" if snapshot["catalogue_state"] == "live" else "catalogue_cached") if available else "advice_unavailable"
    except Exception:
        snapshot["sites"] = []
    finally:
        if own:
            client.close()
    return snapshot


# ------------------------------------------------------------------------------ dated samples
# The latest statutory sample at each site, from the EA Water Quality Archive: the bathing-water
# service refuses GitHub's runners (ingest/wqa.py), the archive does not. It lags the official
# profile by days, so each result keeps its own sampling time and the page says so.
POINTS = Path(__file__).resolve().parents[2] / "data" / "raw" / "coastal_wqa_points.json"
SAMPLES_SOURCE = "https://environment.data.gov.uk/water-quality"
DETERMINANDS = {"2348": "ecoli", "3723": "enterococci"}   # E. coli and intestinal enterococci, confirmed, by membrane filtration
SAMPLES_TTL_S = 6 * 3600     # the archive is asked at most every six hours ...
SAMPLES_KEEP_S = 3 * 86400   # ... and an older answer is shown, dated, for three days while it does not answer


def sample_window(now):
    """Where to look for the latest sample: the last 35 days in May to October (weekly sampling),
    otherwise from 1 August of the last season, so that a winter page shows September's sample."""
    local = now.astimezone(TZ)
    if 5 <= local.month <= 10:
        return (local - timedelta(days=35)).date()
    return local.date().replace(year=local.year if local.month >= 11 else local.year - 1, month=8, day=1)


def _result(text):
    """'45' -> {"value": 45.0, "qualifier": "="}; '<10' -> {"value": 10.0, "qualifier": "<"}; None if unreadable."""
    t = str(text or "").strip()
    q = t[0] if t[:1] in ("<", ">") else "="
    try:
        v = float(t.lstrip("<>= "))
    except ValueError:
        return None
    return {"value": v, "qualifier": q} if v >= 0 else None


def latest_samples(points, since, observations=None):
    """{bathing water id: its latest statutory (MS) sample}: the sampling time, E. coli and, from the
    same sample, intestinal enterococci (None if that sample has none). Only samples with an E. coli
    result count. A site with no sample since `since` is left out. Raises if the archive fails."""
    from dipcast.ingest import wqa
    observations = observations or wqa._observations
    site_of = {v["point"]: k for k, v in points.items()}
    by = {}
    for code, field in DETERMINANDS.items():
        for o in observations(sorted(site_of), f"{since.isoformat()}T00:00:00", code, wqa.BATHING_PURPOSES, batch=25):
            point = (o.get("hasSamplingPoint") or {}).get("notation")
            r = _result(o.get("hasSimpleResult"))
            if point not in site_of or r is None:
                continue
            try:
                taken = instant(o.get("phenomenonTime"))
            except (ValueError, TypeError):
                continue
            by.setdefault((site_of[point], taken), {})[field] = r
    out = {}
    for (site, taken), results in by.items():
        if "ecoli" in results and (site not in out or taken > out[site][0]):
            out[site] = (taken, results)
    return {site: {"taken_at": t.isoformat(), "ecoli": r["ecoli"], "enterococci": r.get("enterococci"),
                   "point": points[site]["point"]} for site, (t, r) in out.items()}


def attach_samples(snapshot, now=None, points_file=None, cache=None, fetch=None):
    """Each site's `sample`: {"state": "ok", ...latest_samples} or "none" (no sample in the window),
    "unmapped" (no archive point matched, scripts/map_coastal_wqa.py) or "unavailable" (the archive
    did not answer and nothing it said in the last SAMPLES_KEEP_S is kept). The snapshot's `samples`
    says where they came from and when. Never raises: samples sit beside the directory."""
    now = now or datetime.now(TZ)
    fetch = fetch or latest_samples
    info = {"source": SAMPLES_SOURCE, "state": "unavailable"}
    try:
        mapping = json.loads(Path(points_file or POINTS).read_text())
        points = {k: v for k, v in mapping["points"].items() if ID.fullmatch(k) and isinstance(v, dict) and v.get("point")}
        info["points_checked_at"] = mapping.get("checked_at")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        points = {}
    since = sample_window(now)
    info["since"] = since.isoformat()
    found = None
    kept = None
    if cache:
        try:
            kept = json.loads(Path(cache).read_text())
            age = (now - instant(kept["fetched_at"])).total_seconds()
            if not 0 <= age <= SAMPLES_KEEP_S or not isinstance(kept["samples"], dict):
                kept = None
            else:   # the window moves daily: a kept sample from before it is no longer the latest in it
                kept["samples"] = {k: v for k, v in kept["samples"].items()
                                   if instant(v["taken_at"]).astimezone(TZ).date() >= since}
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            kept = None
    if kept and (now - instant(kept["fetched_at"])).total_seconds() <= SAMPLES_TTL_S:
        found, info["fetched_at"], info["state"] = kept["samples"], kept["fetched_at"], "ok"
    elif points:
        try:
            found = fetch(points, since)
            info.update(state="ok", fetched_at=now.isoformat())
            if cache:
                Path(cache).parent.mkdir(parents=True, exist_ok=True)
                Path(cache).write_text(json.dumps({"fetched_at": now.isoformat(), "since": since.isoformat(), "samples": found}))
        except Exception as e:  # noqa: BLE001 - samples beside the directory must not stop it
            info["error"] = f"HTTP {e.response.status_code}" if isinstance(e, httpx.HTTPStatusError) else type(e).__name__
            if kept:
                found, info["fetched_at"], info["state"] = kept["samples"], kept["fetched_at"], "cached"
    for site in snapshot.get("sites", []):
        if site["id"] not in points:
            site["sample"] = {"state": "unmapped"}
        elif found is None:
            site["sample"] = {"state": "unavailable"}
        elif site["id"] in found:
            site["sample"] = {"state": "ok", **found[site["id"]]}
        else:
            site["sample"] = {"state": "none"}
    snapshot["samples"] = info
    return snapshot


def attach_typical(snapshot, path=None):
    """Each site's `typical`: what its own EA samples read (typical.attach, a committed file: no request)."""
    from dipcast import typical
    return typical.attach(snapshot, "england_coast", path)


RATINGS = Path(__file__).resolve().parents[2] / "data" / "raw" / "coastal_rating_history.json"


WALES_RATINGS = RATINGS.with_name("wales_rating_history.json")


def attach_rating_history(snapshot, path=None):
    """Each site's `rating_history`: [[year, class]], newest first, its statutory rating in every year the EA (or,
    with Wales's file, NRW) holds one (scripts/refresh_coastal_catalogue.py, committed files: no request). A missing
    or unreadable file adds nothing. Returns how many sites got one."""
    try:
        sites = json.loads(Path(path or RATINGS).read_text())["sites"]
    except (OSError, ValueError, KeyError):
        return 0
    n = 0
    for site in (snapshot or {}).get("sites") or []:
        rows = [r for r in sites.get(site.get("id")) or [] if isinstance(r, list) and len(r) == 2
                and isinstance(r[0], int) and r[1] in {"Excellent", "Good", "Sufficient", "Poor"}]
        if rows:
            site["rating_history"] = sorted(rows, reverse=True)
            n += 1
    return n


def rating_history_line(rows):
    """The ratings before the newest one as runs of years, newest first: "Earlier ratings: Good 2021–2022, Good
    2015–2019. None for 2020". None with fewer than two rated years: the line above already gives the newest."""
    if not rows or len(rows) < 2:
        return None
    runs = []
    for year, name in rows[1:]:
        if runs and runs[-1][0] == name and runs[-1][1] == year + 1:
            runs[-1][1] = year
        else:
            runs.append([name, year, year])
    parts = [f"{name} {lo}–{hi}" if lo != hi else f"{name} {hi}" for name, lo, hi in runs]
    have = {y for y, _ in rows}
    gaps = [str(y) for y in range(rows[-1][0], rows[0][0]) if y not in have]
    return "Earlier ratings: " + ", ".join(parts) + (f'. None for {", ".join(gaps)}' if gaps else "")


def stale_ratings(snapshot, today):
    """The newest rating year in a directory when it is behind: from 10 December no water has this year's rating
    (they come out in late November). None when the ratings are current, or the directory has none at all. The
    build says so, because the official services refuse its runners and the ratings then come from a committed copy
    that someone has to refresh (scripts/refresh_coastal_catalogue.py, fetch_classifications.py, fetch_wales.py)."""
    years = [s["rating"]["year"] for s in (snapshot or {}).get("sites") or [] if s.get("rating")]
    if not years or (today.month, today.day) < (12, 10):
        return None
    return max(years) if max(years) < today.year else None


POOR_LINE = ("Advice against bathing applies here while the rating is Poor, from 15 May to 30 September, and should "
             "be shown on signs at the water")   # levels.js's words for a river or lake rated poor (POOR_NOTE)
# The season in Wales has started on 1 May since 2026 (Welsh Government, summary of responses, Bathing Water Designation
# 2026: "The bathing season in Wales will be extended by two weeks, starting on 1 May 2026"; read 25 Dec 2026).
POOR_LINE_WALES = POOR_LINE.replace("15 May", "1 May")


def poor_line(site: dict) -> str:
    """What a Poor rating means, with the season of the water's own nation: Welsh ids start "ukl" (NUTS)."""
    return POOR_LINE_WALES if str(site.get("id") or "").startswith("ukl") else POOR_LINE


def earlier_ratings(site):
    """The escaped lines a card prints under its rating: what a Poor rating means for a swimmer, then the earlier
    ratings as runs of years (only when the history's newest year is the rating's)."""
    rating, rows = site.get("rating"), site.get("rating_history")
    line = rating_history_line(rows) if rating and rows and rows[0][0] == rating["year"] else None
    poor = [f"<b>{escape(poor_line(site))}</b>"] if rating and rating.get("value") == "Poor" else []
    return poor + ([escape(line)] if line else [])


def _count(r):
    return escape(f'{"" if r["qualifier"] == "=" else r["qualifier"]}{r["value"]:,.0f}')


def sample_line(sample, since):
    """One line under a site: its latest sample with both results, or why there is none."""
    state = (sample or {}).get("state")
    if state == "ok":
        ent = sample.get("enterococci")
        both = f'E. coli {_count(sample["ecoli"])}' + (f', intestinal enterococci {_count(ent)}' if ent else '')
        return f'Latest archived EA sample {when(sample["taken_at"])}: {both} per 100 ml'
    if state == "none":
        return f'No EA sample in the archive since {when(since + "T00:00") if since else "this season began"}'
    if state == "unavailable":
        return 'EA sample results unavailable in this update'
    return 'Sample results: see the official profile'


def water_line(site):
    """One line under a site: the provisional sea-surface estimate on its day (build_site.attach_directory_water_temp),
    dated so a page that stops updating never passes it off as today's, or why there is none. Empty for a snapshot
    built without estimates."""
    if site.get("sea_temp"):   # the Copernicus sea model's figure, at the checked English coastal waters (sea_temp.py)
        from dipcast import sea_temp
        return sea_temp.line(site["sea_temp"])
    e, miss = site.get("water_temp_est"), site.get("water_temp_est_missing")
    if e:
        day = pd.Timestamp(e["date"])
        water = e["route"].split("_")[0]   # sea, estuary, lake or river
        where = ("this beach's square" if water in ("sea", "estuary") else "this water's square") if not e.get("air_km") \
            else f'a point {e["air_km"]} km away'
        points = {"sea": "sea points", "lake": "lakes", "river": "rivers"}.get(water)
        how = (f'typical error {e["typical_c"]:.1f} °C at {points} in a test on past winters'
               if e.get("typical_c") is not None and e.get("test") == "winter"
               else f'typical error {e["typical_c"]:.1f} °C at {points} in a summer test' if e.get("typical_c") is not None
               else "estuaries were not in the test" if water == "estuary"
               else "not yet checked in these months")
        return (f'Water about {e["temp_c"]} °C on {day.day} {day:%b}: estimated from the last 7 days\' air temperature '
                f'at {where}, not measured. Provisional: {how}')
    if miss:
        return ('No water temperature estimate: what kind of water this is has not been confirmed' if miss.get("why") == "kind"
                else 'No water temperature estimate in this update')
    return ''


def spills_line(site):
    """The sewage overflows near the site's sampling point (coastal_spills.line), or ''."""
    from dipcast import coastal_spills
    return coastal_spills.line(site)


def spills_note():
    from dipcast import coastal_spills
    return coastal_spills.NOTE


def when(iso):
    """A source time as people read it, in UK time ("3 Oct 2026, 21:45"), in a <time> element that
    keeps the exact value. Unreadable values are shown as they came."""
    try:
        t = instant(iso)
    except (ValueError, TypeError):
        return escape(str(iso))
    t = t.astimezone(TZ)
    return f'<time datetime="{escape(t.isoformat(), quote=True)}">{t.day} {t:%b %Y, %H:%M}</time>'


def own_page(site):
    """A directory row's last line: the link to the water's own page on SwimSignal (water_pages.py), as a list of
    one, or none for an id that cannot be a folder name. The row's name stays the link to the official page."""
    from dipcast import water_pages
    return water_pages.row_link(site)


MESSAGES = {"increased": "EA: increased pollution risk",
            "no_increased_risk": "EA: no increased pollution risk forecast. Not a water test",
            "no_forecast": "No EA pollution risk forecast at this site",
            "no_current_advice": "No current EA advice in this snapshot",
            "unavailable": "Current EA advice unavailable"}


def advice_unavailable(snapshot):
    """Advice unavailable at every site (the source refused the build, or failed) is said once, above the list:
    on 11 Oct 2026 all 426 cards repeated "Current EA advice unavailable"."""
    return all(s["advice"]["state"] == "unavailable" for s in snapshot["sites"])


def card_lines(site, snapshot, none=False):
    """One site's lines, as HTML, in the card's order: its kind and rating, the EA's advice at the snapshot with its
    dates (left out when `none`: no site has any), the latest sample, the past samples, the rain lines, the water
    temperature and the overflows nearby. The coverage page's row and the water's own page (water_pages.py) both
    print these, so the two cannot differ."""
    from dipcast import rain_history, sample_history, typical
    rating, advice = site["rating"], site["advice"]
    historical = f'{rating["year"]} rating: {rating["value"]}' if rating else "Historical rating unavailable"
    lines = [f'{escape(site["kind"].title())} · {escape(historical)}']
    lines += earlier_ratings(site)
    if not none:
        expiry = f' data-advice-expires="{escape(advice["expires_at"], quote=True)}"' if advice.get("expires_at") else ''
        lines.append(f'<span{expiry}>At snapshot: {MESSAGES[advice["state"]]}</span>')
        if advice.get("expires_at"):
            lines.append(f'Issued {when(advice["published_at"])}; expires {when(advice["expires_at"])}')
    if "sample" in site:
        lines.append(sample_line(site["sample"], (snapshot.get("samples") or {}).get("since")))
    if site.get("typical"):
        lines.append(escape(typical.line(site["typical"])))
    lines += rain_history.card_lines(site, snapshot)
    if site.get("history"):   # every sample since 2012 on the shared sample viewer (sample_history.py)
        lines.append(f'<a href="samples.html#coast={escape(site["id"], quote=True)}">'
                     f'{escape(sample_history.history_line(site["history"]))}</a>')
    water = water_line(site)
    if water and site.get("sea_temp"):   # said again from the reader's day by the water page's script (sea_temp.day_data)
        from dipcast import sea_temp
        lines.append(f'<span data-sea="{escape(sea_temp.day_data(site["sea_temp"]), quote=True)}">{escape(water)}</span>')
    elif water:
        lines.append(escape(water))
    spills = spills_line(site)   # carries its own <time> element, escaped inside
    if spills:
        lines.append(spills)
    return lines


def samples_note(snapshot):
    """What the sample lines are and when the archive was read, or '' without samples. HTML."""
    if not snapshot.get("samples"):
        return ''
    return ('<p class="small">Sample results are the latest statutory samples in the EA Water Quality Archive'
            + (f', checked {when(snapshot["samples"]["fetched_at"])}' if snapshot["samples"].get("fetched_at") else '')
            + '. The archive can lag the official profile by several days. A sample describes the water when '
            'it was taken, not today. The rating uses four seasons of samples.</p>')


CREDIT_HTML = ('<p class="small">Contains Environment Agency data, © Environment Agency copyright and/or '
               'database right, <a href="https://environment.data.gov.uk/bwq/">Open Government Licence v3.0</a>. '
               'The EA does not endorse SwimSignal.</p>')


def render(snapshot):
    """Server-rendered list works without JavaScript; dates are always visible."""
    from dipcast import rain_history, typical
    if not snapshot or not snapshot.get("sites"):
        return '<p>The official directory could not be loaded for this build. Use the EA link above.</p>'
    none = advice_unavailable(snapshot)
    cards = []
    for site in snapshot["sites"]:
        profile = escape(site["profile"], quote=True)
        # Today's advice, from the EA itself: coverage.html's script loads the EA's own panel for the
        # site into this fold when it is first opened. Without the script, the fold points to the profile.
        today = (f'<details class="ea-today" data-site="{escape(site["id"], quote=True)}"><summary>Today\'s EA advice</summary>'
                 f'<p class="small">Open the <a href="{profile}">official profile</a> for today\'s advice.</p></details>')
        cards.append(f'<li class="coastal-site"><a href="{profile}">{escape(site["name"])}</a>'
                     f'<p class="small">{"<br>".join(card_lines(site, snapshot, none) + own_page(site))}</p>{today}</li>')
    return (f'<p class="small">{len(cards)} designated coastal and estuary bathing waters. Snapshot '
            f'{when(snapshot["fetched_at"])}. Advice can change after this snapshot: open the official profile '
            'and check the signs before swimming. Missing advice does not mean clean water.</p>'
            + ('<p class="small">The Environment Agency\'s current advice could not be fetched for this snapshot, so no site '
               'below shows it. Open a site\'s "Today\'s EA advice" to load the Agency\'s own panel, or its official profile.</p>'
               if none else '')
            + (f'<p class="small">The live catalogue could not be retrieved; names and historical ratings use '
               f'the official catalogue retrieved {when(snapshot["catalogue_fetched_at"])}. '
               'New designations or changed ratings may not be included.</p>' if snapshot.get("catalogue_state") == "cached" else '')
            + samples_note(snapshot)
            + typical.note(snapshot)
            + rain_history.note(snapshot)
            + (spills_note() if any(s.get("spills_nearby") for s in snapshot["sites"]) else '') +
            '<label for="coastal-search">Find a beach or estuary</label> '
            '<input type="search" id="coastal-search" placeholder="Bathing-water name">'
            f'<p id="coastal-count" class="small" aria-live="polite">{len(cards)} sites</p>'
            '<ul id="coastal-sites">' + ''.join(cards) + '</ul>'
            + CREDIT_HTML + rain_history.credit(snapshot))
