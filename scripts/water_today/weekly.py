"""Build Water Today's fixed weekly page: one Monday to Sunday (UK days), kept for good at its own address.

    uv run python -m scripts.water_today.weekly --fetch DIR            # the four overflow files (about 6 MB)
    uv run python -m scripts.water_today.weekly DIR [--week 2026-12-20]  # the last full week, or the one ending that Sunday

Nothing is written unless `problems` finds nothing: a late, thin or stopped feed gives no page rather than an old or
partial one. A page already written is never changed without `--correct "what changed"`, which is printed on it.
Nothing here publishes: it writes under prototypes/, and no site build runs it. docs/WATER-TODAY-2026-12.md has the
rules and why.
"""

from __future__ import annotations

import argparse
import base64
import csv
import html
import io
import json
import sys
from pathlib import Path

import pandas as pd

from dipcast.ingest.live import data_states
from scripts.water_today import briefing, build, rules

OUT = build.PROTO / "weekly"
FILES = tuple(f"{n}.parquet" for n in build.STATE_FILES)
COMPANIES = 9
SETTLE_H = 12           # start and end times can arrive late: read again at least this long after the week ends
BUILD_WITHIN_D = 7      # a page for an older week is not made: by then the next week is due
SHOW_LIST_D = 9         # the list of discharges is shown for this long after the week ends
NOW_H = 6               # the last reading must be at most this old when the page is built
GAP_H = 6               # and no gap between readings in the two weeks compared may be longer
SHARE = rules.COMPARE_SHARE


def week_of(now: pd.Timestamp, sunday: str | None = None) -> tuple[pd.Timestamp, pd.Timestamp]:
    """The week's first moment and the first moment after it. Without `sunday`, the last week that is over."""
    today = now.tz_convert(rules.LONDON).normalize()
    last = pd.Timestamp(sunday, tz=rules.LONDON) if sunday else today - pd.DateOffset(days=today.weekday() + 1)
    if last.weekday() != 6:
        raise ValueError(f"{last:%Y-%m-%d} is not a Sunday")
    return last - pd.DateOffset(days=6), last + pd.DateOffset(days=1)


def days(a: pd.Timestamp, b: pd.Timestamp) -> list[str]:
    return pd.date_range(a, b, freq="D", inclusive="left").strftime("%Y-%m-%d").tolist()


def problems(latest: pd.DataFrame, cov: pd.DataFrame, polls: pd.DataFrame, hist: pd.DataFrame, a: pd.Timestamp, b: pd.Timestamp, now: pd.Timestamp) -> list[str]:
    """Why the page for [a, b) must not be made now. Empty: it may be."""
    out = []
    hours = lambda x: x.total_seconds() / 3600
    read = polls[(polls["n_rows"] > 0) & (polls["fetched_at"] <= now)]
    if (polls["fetched_at"] > now).any():
        out.append("A reading is dated later than now, so a clock is wrong.")
    if now > b + pd.Timedelta(days=BUILD_WITHIN_D):
        out.append(f"The week ended more than {BUILD_WITHIN_D} days ago.")
    last = read.groupby("company")["fetched_at"].max()
    if len(last) < COMPANIES or set(last.index) != set(latest["company"]):
        out.append(f"{len(last)} company feeds have been read, not {COMPANIES}.")
    for c, t in last.items():
        if t < b + pd.Timedelta(hours=SETTLE_H):
            out.append(f"{c}: not read again {SETTLE_H} hours after the week ended.")
        if hours(now - t) > NOW_H:
            out.append(f"{c}: last read {hours(now - t):.0f} hours ago.")
        inside = read.loc[read["company"].eq(c) & read["fetched_at"].between(a - pd.DateOffset(days=7), b), "fetched_at"].drop_duplicates().sort_values()
        edges = pd.Series(pd.to_datetime([a - pd.DateOffset(days=7), *inside, b], utc=True))
        gap = hours(edges.diff().max())
        if gap > GAP_H:
            out.append(f"{c}: a gap of {gap:.0f} hours between readings.")
    states = data_states(latest)["data_state"]
    share = states.eq("live").groupby(latest["company"]).mean()
    out += [f"{c}: only {s:.0%} of its overflows have a current reading." for c, s in share.items() if s < SHARE]
    size = latest.groupby("company")["site_id"].nunique()
    want = days(a - pd.DateOffset(days=7), b)
    ok = cov[(cov["n_known"] > cov["n_stale"]) & cov["day"].isin(pd.to_datetime(want))].merge(latest[["site_id", "company"]], on="site_id")
    n = ok.groupby(["company", "day"])["site_id"].nunique().unstack(fill_value=0).reindex(index=size.index, columns=pd.to_datetime(want), fill_value=0)
    for c, row in n.div(size, axis=0).iterrows():
        bad = [f"{d.day} {d:%B}" for d, s in row.items() if s < SHARE]
        if bad:
            out.append(f"{c}: under {SHARE:.0%} of its overflows had a current reading on {', '.join(bad)}.")
    if (hist["latest_event_start"] > now + pd.Timedelta(minutes=10)).any():
        out.append("A discharge is dated later than now.")
    return out


def figures(latest: pd.DataFrame, hist: pd.DataFrame, cov: pd.DataFrame, polls: pd.DataFrame, places: build.Places, a: pd.Timestamp, b: pd.Timestamp) -> dict:
    """Everything on the page. No overflow, no company and no position is in it."""
    t = pd.to_datetime(polls["fetched_at"], utc=True).max()
    lat = latest.reset_index(drop=True)
    lat["data_state"] = data_states(lat)["data_state"]
    lat["cat"] = places.find(lat["lon"], lat["lat"])
    lat["water"] = lat["receiving_watercourse"].map(build.water)
    known, one = set(lat["site_id"]), pd.Timedelta(microseconds=1)
    sp = rules.spells(hist[hist["site_id"].isin(known)])
    before = a - pd.DateOffset(days=7)
    steady = rules.steady_reporters(cov, days(before, b)) & known
    wk, prev = rules.started(sp, a - one, b - one) & steady, rules.started(sp, before - one, a - one) & steady
    for k, ids in (("steady", steady), ("wk", wk), ("prev", prev)):
        lat[k] = lat["site_id"].isin(ids)
    count = lambda g: {"overflows": len(g), "steady": int(g["steady"].sum()), "week": int(g["wk"].sum()), "before": int(g["prev"].sum())}
    dist = lat["cat"].map(lambda i: places.cat[i]["district"] if i >= 0 else None)
    districts = [{"name": n, **count(lat[dist == n])} for n in sorted(dist.dropna().unique())]
    for r in districts:
        r["comparable"] = rules.comparable(r["steady"], r["overflows"])

    # The list: for each water in each catchment, the last discharge that began in the week.
    now_on = set(lat.loc[rules.running(lat), "site_id"])
    x = sp[(sp["start"] >= a) & (sp["start"] < b)].merge(lat[["site_id", "water", "cat"]], on="site_id")
    newest = sp.groupby("site_id")["start"].max()
    x["on"] = x["site_id"].isin(now_on) & x["start"].eq(x["site_id"].map(newest))
    x["key"] = x["water"].str.casefold()
    unnamed = int(x.loc[x["water"].eq(""), "site_id"].nunique())
    x = x[x["water"].ne("")].sort_values(["start", "key", "site_id"], ascending=[False, True, True], kind="stable").drop_duplicates(["key", "cat"])
    iso = lambda v: v.isoformat(timespec="minutes")
    rivers = [{"water": r.water, "catchment": places.cat[r.cat]["name"] if r.cat >= 0 else None, "district": places.cat[r.cat]["district"] if r.cat >= 0 else None,
               "began": iso(r.start), "ended": None if r.on or pd.isna(r.end) else iso(r.end), "state": "running" if r.on else "not given" if pd.isna(r.end) else "ended"}
              for r in x.itertuples()]
    p = pd.Series(pd.to_datetime(polls["fetched_at"], utc=True).unique())
    daily = rules.by_day(sp, cov, p, a.strftime("%Y-%m-%d"), (b - one).strftime("%Y-%m-%d"))
    return {"schema": "swimsignal.water-today-week", "version": 1, "status": "prototype, not published",
            "week": {"first": a.strftime("%Y-%m-%d"), "last": (b - one).strftime("%Y-%m-%d"), "ends": b.isoformat(), "list_until": (b + pd.Timedelta(days=SHOW_LIST_D)).isoformat()},
            "read_at": t.isoformat(), "nation": count(lat), "districts": districts, "daily": daily, "rivers": rivers, "unnamed": unnamed,
            "source": briefing.FEED, "caveat": briefing.CAVEAT, "corrections": []}


# ---- the page ------------------------------------------------------------------------------------------------------
# Rows are written here with every feed name escaped, so the page's script never handles feed text as markup.

E = html.escape
num = briefing.n


def _when(iso: str) -> str:
    return pd.Timestamp(iso).tz_convert(rules.LONDON).strftime("%a %-d %b, %H:%M")


def table(caption: str, head: list[tuple[str, bool]], rows: list[tuple[str, list[str]]], ident: str = "") -> str:
    """`rows` are (attributes, cells): the cells are markup, so a caller escapes what it puts in them."""
    c = lambda right: ' class="n"' if right else ""
    th = "".join(f'<th scope="col"{c(r)}>{E(h)}</th>' for h, r in head)
    tr = "".join(f'<tr{attr}><th scope="row">{cells[0]}</th>' + "".join(f'<td data-l="{E(h)}"{c(r)}><div>{v}</div></td>' for v, (h, r) in zip(cells[1:], head[1:])) + "</tr>" for attr, cells in rows)
    return f'<table{ident}><caption class="vh">{E(caption)}</caption><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>'


def page(d: dict) -> str:
    w, x = d["week"], d["nation"]
    last, first = briefing.day(w["last"]), pd.Timestamp(w["first"]).strftime("%-d %B")
    end = {"running": f"Still discharging at {_when(d['read_at'])}", "not given": "End not reported"}
    top = max([max(r["week"], r["before"]) / r["steady"] for r in d["districts"] if r["comparable"]] or [1]) or 1
    bar = lambda v, k="": f'<span class="bar{k}" style="width:{100 * v / top:.1f}%"></span>'
    dist = [("", [E(r["name"]), *(["Too few reporting to compare", "-", "-"] if not r["comparable"] else
             [f"{briefing.pct(r['week'], r['steady'])}, before {briefing.pct(r['before'], r['steady'])}{bar(r['week'] / r['steady'])}{bar(r['before'] / r['steady'], ' b')}", num(r["week"]), num(r["before"])]),
             f"{num(r['steady'])}<small>of {num(r['overflows'])}</small>"]) for r in d["districts"]]
    day_rows = [("", [pd.Timestamp(q["day"]).strftime("%A %-d %B"), num(q["n"]), num(q["of"]), num(q["polls"])]) for q in d["daily"]]
    rivers = [(f' data-d="{E(r["district"] or "")}"', [E(r["water"]), E(r["catchment"] or "Off the coast"), _when(r["began"]), _when(r["ended"]) if r["ended"] else end[r["state"]]]) for r in d["rivers"]]
    fill = {
        "TITLE": f"Water Today, week to {last} (prototype)", "RANGE": f"{first} to {last}",
        "HEAD": f"A discharge began at {num(x['week'])} of {num(x['steady'])} storm overflows in the week to {last}",
        "LEAD": f"In the week before, it was {num(x['before'])} of the same overflows. {E(d['caveat'])}",
        "FIXED": f"The feeds were last read for this page at {briefing.when(d['read_at'])}. The page covers one week and does not change, apart from corrections listed on it.",
        "CORRECTIONS": "".join(f"<p><b>Corrected {briefing.day(c['on'])}.</b> {E(c['what'])}</p>" for c in d["corrections"]) or "<p>None.</p>",
        "DAYS": table("Overflows where a discharge began, by day", [("Day", 0), ("Overflows where a discharge began", 1), ("Overflows with a current reading", 1), ("Times the feeds were read", 1)], day_rows),
        "DISTRICTS": table("The two weeks in each river basin district", [("District", 0), ("Share where a discharge began", 0), ("This week", 1), ("Week before", 1), ("Same overflows both weeks", 1)], dist),
        "OPTIONS": "".join(f'<option>{E(n)}</option>' for n in sorted({r["district"] for r in d["rivers"] if r["district"]})),
        "RIVERS": table("The latest discharge reported on each river in the week", [("River or other water", 0), ("Catchment", 0), ("Latest began", 0), ("Ended", 0)], rivers, ' id="rivers-table"'),
        "UNNAMED": f"{num(d['unnamed'])} more overflows where a discharge began have no usable water name in the feed, so they are not in the list." if d["unnamed"] else "",
        "STEADY": f"{num(x['steady'])} of {num(x['overflows'])} overflows had a current reading on every day of both weeks. Only those are in the comparison.",
        "SOURCE": E(d["source"]), "UNTIL": E(w["list_until"]), "ENDS": E(w["ends"]),
        "CSS": (build.PROTO / "src" / "page.css").read_text().replace("FIGTREE", "data:font/woff2;base64," + base64.b64encode((build.ROOT / "src/dipcast/pages/fonts/Figtree-latin.woff2").read_bytes()).decode()),
        "JS": (build.PROTO / "src" / "weekly.js").read_text(),
    }
    parts = (build.PROTO / "src" / "weekly.html").read_text().split("%%")       # %%NAME%%: every second part is a name
    return "".join(fill[s] if i % 2 else s for i, s in enumerate(parts))


def rivers_csv(d: dict) -> str:
    out = io.StringIO()
    safe = lambda v: "" if v is None else "'" + v if v[:1] in "=+-@\t\r" else v       # a spreadsheet must not run a name as a formula
    c = csv.writer(out)
    c.writerow(["PROTOTYPE, not for quotation", f"Week {d['week']['first']} to {d['week']['last']}", f"Read at {d['read_at']}", d["source"]])
    c.writerow(["water", "catchment", "district", "latest_began", "ended", "state"])
    c.writerows([safe(r[k]) for k in ("water", "catchment", "district", "began", "ended", "state")] for r in d["rivers"])
    return out.getvalue()


def write(d: dict, out: Path, correct: str | None = None, on: str = "") -> Path:
    """Write the week's folder. A week already written with other figures needs `correct`."""
    f = out / d["week"]["last"]
    old = json.loads((f / "data.json").read_text()) if (f / "data.json").exists() else None
    if old:
        d = {**d, "corrections": old["corrections"]}
        if old != d:
            if not correct:
                raise FileExistsError(f"{f} is already written with other figures. Say what changed with --correct.")
            d["corrections"] = [*old["corrections"], {"on": on, "what": correct}]
    f.mkdir(parents=True, exist_ok=True)
    (f / "data.json").write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False) + "\n")
    (f / "index.html").write_text(page(d))
    (f / "rivers.csv").write_text(rivers_csv(d), newline="")
    return f


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dir", type=Path)
    ap.add_argument("--fetch", action="store_true", help="download the four overflow files into DIR and stop")
    ap.add_argument("--week", help="the Sunday the week ends on; the last full week if left out")
    ap.add_argument("--correct", help="what changed, for a week already written")
    ap.add_argument("--now", help="act as if it were this time (tests, and rebuilding the prototype)")
    ap.add_argument("--out", type=Path, default=OUT)
    o = ap.parse_args(argv)
    if o.fetch:
        build.fetch(o.dir, FILES)
        return 0
    now = pd.Timestamp(o.now) if o.now else pd.Timestamp.now(tz="UTC")
    latest, hist, cov, polls = (pd.read_parquet(o.dir / f) for f in FILES)
    a, b = week_of(now, o.week)
    why = ["The week is not over."] if b > now else problems(latest, cov, polls, hist, a, b, now)
    if why:
        print(f"No page for the week to {b - pd.Timedelta(days=1):%-d %B %Y}:", *why, sep="\n- ", file=sys.stderr)
        return 1
    places = build.Places(json.loads((build.PROTO / "data" / "catchments.json").read_text()))
    print(write(figures(latest, hist, cov, polls, places, a, b), o.out, o.correct, now.strftime("%Y-%m-%d")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
