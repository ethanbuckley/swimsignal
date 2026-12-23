"""The forecast scorecard, scorecard.html: what the forecast said the day before at each swim place, and what the spills
then gave, day by day, with each miss and false alarm of the last DAYS_LISTED days named.

It works nothing out that is not already public. Its place figures are counts of the rows of
data/verification_spots_live.csv, which the build has just published (or a page-only build has beside it), at LEAD, the
lead the place pages' own record uses (spot_record.LEAD), and its overflow figures are verification.json's. "What the
spills gave" is that file's `observed`: the same score, with the spills the monitors reported in place of the forecast ones.

May to September 2027, the window of the 2027 primary evaluation, is left out of the place figures until that evaluation
is read, as in spot_record. Forecasts whose test has a read date still to come have a row in OTHERS with the date and
no score: this module reads none of their logs. A date that has passed says the score is due, never that it is in.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from html import escape
from pathlib import Path

import pandas as pd

from dipcast.forecast_log import SPOT_BANDS, SPOTS_CSV, spot_levels
from dipcast.spot_record import HELD_BACK, LEAD, SUMMER

HIGH = SPOT_BANDS.index("high")
DAYS_LISTED = 28   # calendar days given one by one; earlier ones are in the table of months
REPO = "https://github.com/ethanbuckley/swimsignal/blob/main/docs/"

# The site's other forecasts: what each is, what a finished test on past data found, and when the forecasts the site has
# issued since are scored. `due` is the day that score is read, on or after the first day the record named allows.
OTHERS = (
    {"name": "River level, next 3 days", "due": date(2027, 6, 10), "record": "RIVER-LEVEL-AHEAD-2026-12.md",
     "past": "On past data at 44 gauges it was closer than assuming no change, on each of the 3 days. At 10 of the 44 it was "
             "worse on the first day."},
    {"name": "River temperature, October to December", "due": date(2028, 4, 1), "record": "WATER-TEMP-DAYS-2026-12.md",
     "past": "Against Environment Agency readings from autumn 2026, 9 in 10 estimates were within about 2.4 °C, today and up to "
             "4 days ahead."},
    {"name": "Sea temperature, today and 2 days", "due": date(2027, 2, 1), "record": "SEA-TEMP-LEADS-2026-12.md",
     "past": "Against beach readings, mostly from summer, figures read 1 or 2 days early were within 2 °C about 8 times in 10."},
    {"name": "Wave height, today and tomorrow", "due": date(2027, 2, 16), "record": "WAVES-AHEAD-2026-12.md",
     "past": "Against 36 wave buoys near English beaches, the day's highest wave was within 0.3 m or 25% on 90% of days for today "
             "and 86% for tomorrow."},
)
ECOLI_READ = date(2027, 10, 31)


def _day(d, year: bool = False) -> str:
    return pd.Timestamp(d).strftime("%-d %b %Y" if year else "%a %-d %b")


def _n(n: int, one: str, many: str | None = None) -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"


def read_rows(path: Path) -> pd.DataFrame:
    """The published rows at LEAD that were checked, with the two level indexes and what the pair came to."""
    r = pd.read_csv(path, comment="#", parse_dates=["day"], dtype={"spot_id": str})
    r = r[r["lead"] == LEAD]
    held = r["day"].between(*HELD_BACK)
    r = r[~held].copy()
    r.attrs["held_back"] = bool(held.any())
    r["checked"] = r["forecast"].notna() & r["observed"].notna()
    r["said"], r["came"] = spot_levels(r["forecast"]), spot_levels(r["observed"])
    said, came = r["said"] >= HIGH, r["came"] >= HIGH
    r["result"] = "quiet"
    r.loc[said & came, "result"] = "hit"
    r.loc[~said & came, "result"] = "miss"
    r.loc[said & ~came, "result"] = "false"
    return r


def counts(g: pd.DataFrame) -> dict:
    v = g.loc[g["checked"], "result"].value_counts()
    return {"checked": int(g["checked"].sum()), **{k: int(v.get(k, 0)) for k in ("hit", "miss", "false", "quiet")}}


def simple_guess(g: pd.DataFrame) -> dict:
    """The same count for a guess that knows no weather: each overflow's long-run spill rate for the month."""
    g = g[g["checked"] & g["climatology"].notna()]
    said, came = spot_levels(g["climatology"]) >= HIGH, (g["came"] >= HIGH).to_numpy()
    return {"hit": int((said & came).sum()), "false": int((said & ~came).sum())}


def _marks(c: dict) -> str:
    return ('<span class="fs-marks" aria-hidden="true">' + '<i class="miss"></i>' * c["miss"] + '<i class="hit"></i>' * c["hit"]
            + '<i class="false"></i>' * c["false"] + "</span>")


def _summary(rows: pd.DataFrame) -> str:
    done = rows[rows["checked"]]
    c, high = counts(rows), int((done["came"] >= HIGH).sum())
    first, last = done["day"].min(), done["day"].max()
    share = round(100 * c["checked"] / int(rows["forecast"].notna().sum()))
    summer = "" if done["day"].dt.month.isin(SUMMER).any() else " No summer is in it yet: these are autumn and winter days."
    held = (" May to September 2027 is left out, because it is kept back for a planned test." if rows.attrs.get("held_back") else "")
    guess = simple_guess(rows)
    said = c["hit"] + c["false"]
    figs = [(c["hit"], "Warned, and it happened"), (c["miss"], "Missed: no High risk warning"),
            (c["false"], "False alarm: warned, and it did not happen"), (c["quiet"], "No warning, and none needed")]
    lead = (f"Since {_day(first, True)}, spills put a place at High risk {_n(high, 'time')}. The forecast made the day before had warned of {c['hit']} "
            f"and missed {c['miss']}." if high else "Spills have not yet put a checked place at High risk.")
    return (f'<p class="lead">{lead}</p>\n<dl class="figs">'
            + "".join(f"<div><dt>{n:,}</dt><dd>{t}</dd></div>" for n, t in figs) + "</dl>\n"
            f"<p>It gave {_n(said, 'High risk warning')}, and {c['false']:,} of them were false alarms. Each count is one place on one day: "
            f"{c['checked']:,} in all, at {done['spot_id'].nunique()} river and lake places on {done['day'].nunique()} days from "
            f"{_day(first, True)} to {_day(last, True)}. Places on one river often share the same spills, so one storm can count many times.{summer}{held}</p>\n"
            f"<p>A guess that ignores the weather, and uses only how often each overflow spills at that time of year, would have "
            f"warned of {guess['hit']:,} of the {high:,}, with {_n(guess['false'], 'false alarm')}.</p>\n"
            '<h2 id="what-counts">What counts as "happened"</h2>\n'
            "<p>Nobody tests the water at every place every day. So this page checks the forecast against sewage spills. We take the "
            "spills the water companies' monitors reported, and work out the place's sewage spill risk again from those. High risk "
            "here is a score of 40 or more out of 100, whether forecast or worked out from the spills.</p>\n"
            "<p>It is not a check of the water. A place at High risk may have had cleaner water than the level suggests, and a place at Low risk may "
            "have had dirty water from farms, roads or wildlife, or from spills that no monitor reported.</p>\n"
            f"<p>We could check {share}% of the forecasts made for these days. The rest are left out, mostly because the site did not "
            "read the monitors often enough that day to be sure. The days left out may not be like the days counted.</p>")


LEVEL = [b.capitalize() for b in SPOT_BANDS]   # under a column heading that says risk
RESULT = {"miss": "Missed", "false": "False alarm", "hit": "Warned, and it happened"}


def _place(sid: str, names: dict[str, str], pages: set[str]) -> str:
    name = escape(names.get(sid, sid))
    return f'<a href="spot/{escape(sid)}/">{name}</a>' if sid in pages else name


def _day_block(d: pd.Timestamp, g: pd.DataFrame, names: dict, pages: set, opened: bool) -> str:
    c = counts(g)
    said = ", ".join(x for x in (f"{c['miss']} missed" if c["miss"] else "", f"{c['hit']} warned" if c["hit"] else "",
                                 _n(c["false"], "false alarm") if c["false"] else "") if x)
    of = f"{_n(c['checked'], 'place')} checked"
    if not said:
        return f'<div class="fs-quiet"><b>{_day(d)}</b><span>No High risk, and no warnings. {of}.</span></div>'
    g = g[g["checked"] & (g["result"] != "quiet")]
    g = g.assign(n=g["spot_id"].map(lambda s: names.get(s, s))).sort_values("n")
    body = ""
    for kind, word in RESULT.items():
        mine = g[g["result"] == kind]
        if len(mine):
            body += f'<tr class="fs-group"><th scope="rowgroup" colspan="3"><i class="fs-k {kind}" aria-hidden="true"></i>{word}</th></tr>' + "".join(
                f'<tr><th scope="row">{_place(x.spot_id, names, pages)}</th><td>{LEVEL[x.said]}</td><td>{LEVEL[x.came]}</td></tr>'
                for x in mine.itertuples())
    return (f'<details class="fold fs-day"{" open" if opened else ""}><summary><span><b>{_day(d)}</b> {_marks(c)}'
            f'<small>{said}. {of}.</small></span></summary><table><thead><tr><th scope="col">Place</th><th scope="col">Risk forecast the day before</th>'
            f'<th scope="col">Risk from the spills</th></tr></thead><tbody>{body}</tbody></table></details>')


def _days(rows: pd.DataFrame, names: dict, pages: set) -> str:
    done = {d: g for d, g in rows.groupby("day") if g["checked"].any()}
    last = max(done)
    start = max(min(done), last - timedelta(days=DAYS_LISTED - 1))
    out, gap, opened = [], [], False

    def close():
        if gap:
            a, b = gap[-1], gap[0]
            out.append(f'<div class="fs-quiet"><b>{_day(a)}{"" if a == b else " to " + _day(b)}</b><span>Not checked: too few readings of the '
                       "monitors.</span></div>")
            gap.clear()
    for d in pd.date_range(start, last)[::-1]:
        if d not in done:
            gap.append(d)
            continue
        close()
        first = not opened and (done[d].loc[done[d]["checked"], "result"] != "quiet").any()
        out.append(_day_block(d, done[d], names, pages, first))
        opened = opened or first
    close()
    months = ""
    done_rows = rows[rows["checked"]]
    for m, g in done_rows.groupby(done_rows["day"].dt.to_period("M")):
        c = counts(g)
        months += (f'<tr><th scope="row">{m.strftime("%b %Y")}</th><td class="num">{g["day"].nunique()}</td><td class="num">{c["checked"]:,}</td>'
                   f'<td class="num">{c["miss"]}</td><td class="num">{c["hit"]}</td><td class="num">{c["false"]}</td></tr>')
    return ('<h2 id="days">Day by day</h2>\n'
            '<p class="fs-key"><span><i class="fs-k miss"></i>Missed</span><span><i class="fs-k hit"></i>Warned, and it happened</span>'
            '<span><i class="fs-k false"></i>False alarm</span></p>\n<div class="fs-days">' + "\n".join(out) + "</div>\n"
            '<h3 id="months">Every month so far</h3>\n<div class="tw" tabindex="0" role="region" aria-label="Every month so far, scrolls sideways"><table>'
            '<thead><tr><th scope="col">Month</th><th scope="col" class="num">Days</th><th scope="col" class="num">Checks</th>'
            '<th scope="col" class="num">Missed</th><th scope="col" class="num">Warned</th><th scope="col" class="num">False alarms</th></tr></thead>'
            f"<tbody>{months}</tbody></table></div>\n"
            "<p>A place's own record is on its page, under \"How reliable is this forecast?\" "
            f'Every forecast is in <a href="data/{SPOTS_CSV}">one file</a>, with the ones that could not be checked.</p>')


def _overflows(live: dict) -> str:
    t = live.get("warning_table") or {}
    leads = [x for x in t.get("by_lead") or [] if x.get("hit_rate") is not None]
    if not leads:
        return ""
    when = {0: "That morning", 1: "The day before"}
    body = "".join(f'<tr><th scope="row">{when.get(x["lead"], str(x["lead"]) + " days before")}</th><td class="num">{100 * x["hit_rate"]:.0f}%</td>'
                   f'<td class="num">{"–" if x.get("warnings_true") is None else format(100 * x["warnings_true"], ".0f") + "%"}</td></tr>' for x in leads)
    cell = next((c for c in (live.get("simple_refs") or {}).get("cells") or [] if c.get("company") == "All companies" and c.get("leads") == "0"), {})
    v = (cell.get("verdict") or {}).get("persistence")
    rule = {"unclear": "is not shown to do better or worse than", "beats": "does better than", "worse": "does worse than"}.get(v)
    rule = (f" For the same day, it {rule} a rule anyone could use: an overflow that spilled in the last 48 hours will spill today." if rule else "")
    most = "At single overflows it misses most spills. " if all(x["hit_rate"] < 0.5 for x in leads) else ""
    return ('<h2 id="overflows">At the overflows themselves</h2>\n'
            f"<p>The forecast starts from the chance that each storm overflow spills. {most}From "
            f"{_day(t['first_day'], True)} to {_day(t['last_day'], True)}, {t['n_spill_overflow_days']:,} of the {t['n_overflow_days']:,} "
            "overflow days we could check had a spill.</p>\n"
            '<div class="tw"><table><thead><tr><th scope="col">Forecast made</th><th scope="col" class="num">Spills warned of</th>'
            f'<th scope="col" class="num">Warnings that came true</th></tr></thead><tbody>{body}</tbody></table></div>\n'
            f'<p>A warning is a spill chance of 40% or more.{rule} The <a href="verification.html">Accuracy page</a> has every score, by company '
            "and by week.</p>")


def _due(d: date, today: date) -> str:
    return f"Due from {_day(d, True)}" if today < d else f"Was due from {_day(d, True)}. It is not on this page yet"


def _others(live: dict, today: date) -> str:
    e = (live.get("ecoli_live") or {}).get("warning_table") or {}
    rows = []
    if e.get("n"):
        over = e["hits"] + e["misses"]
        few = " That is too few to judge." if e.get("too_few_to_judge") else ""
        when = (f"Samples are taken from May to September. The first full season is scored after {_day(ECOLI_READ, True)}" if today <= ECOLI_READ
                else f"The first full season was due to be scored after {_day(ECOLI_READ, True)}. It is not on this page yet")
        rows.append(("E. coli estimate, on rivers", f"{_n(e['n'], 'lab sample')} so far, {over} of them over 900 E. coli per 100 ml. "
                     f"The estimate warned of {e['hits'] or 'none'} of those {over} and gave {_n(e['false_alarms'], 'false alarm')}.{few}", when,
                     "verification.html#ecoli-live"))
    rows += [(o["name"], o["past"], _due(o["due"], today), REPO + o["record"]) for o in OTHERS]
    body = "".join(f'<dt>{escape(n)}</dt><dd><p>{escape(p)}</p><p class="fs-due">Live score: {escape(w[0].lower() + w[1:])}. '
                   f'<a href="{u}">{"The scores so far" if u.startswith("ver") else "The test"}<span class="sr">: {escape(n)}</span></a></p></dd>'
                   for n, p, w, u in rows)
    return ('<h2 id="others">The other forecasts</h2>\n'
            "<p>These have no fair live score yet. Each date was set before the score is worked out, so that nobody can choose a "
            "flattering day to stop. What is given here for all but E. coli is a finished test on past data, not a record of what this site told people.</p>\n"
            f'<dl class="fields fs-others">{body}</dl>\n'
            "<p>The weather, wind and rain figures are other people's forecasts, mostly the Met Office's. We do not score them here.</p>\n"
            '<p>Changes being tried out are on the <a href="models.html">model scorecard</a>, with the date each is scored.</p>')


def body(spots_csv: Path, verification: Path, names: dict[str, str], pages: set[str], today: date) -> str:
    """The page's content below its title, or the notice when this build has no scores to show. A file that cannot be read
    is treated as missing, so a broken one costs its part of the page and never the build."""
    try:
        live = json.loads(verification.read_text()).get("live") or {}
    except (OSError, ValueError):
        live = {}
    try:
        rows = read_rows(spots_csv)
    except (OSError, ValueError):   # pandas' parser errors are ValueErrors
        rows = None
    parts = ([_summary(rows), _days(rows, names, pages)] if rows is not None and rows["checked"].any()
             else ['<p class="notice">The day-by-day record is not in this update of the site.</p>'])
    return "\n".join(x for x in (*parts, _overflows(live), _others(live, today)) if x)
