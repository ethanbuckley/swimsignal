"""Scottish Water's overflow monitors near each Scottish bathing water, and which indicated an overflow in the last 48 hours.

An observation from Scottish Water's near-real-time API (ingest.scottish_water), shown on SEPA's directory rows and on
each Scottish water's page. It is not a forecast, not a water test and not SEPA's advice. SwimSignal publishes no
prediction for a Scottish beach: that waits for a review of forecasting performance and how uncertainty is shown
(Ethan, 15 Dec 2026). Showing what the monitors reported was approved the same day.

Scottish Water's own words are kept: its monitors "do not confirm overflow events, they only indicate them" (the API
page, read 4 Oct 2026). So a monitor here "indicated an overflow"; it never "spilled" or "discharged".

Which monitors count is England's rule (coastal_spills.link): within NEAR_KM of the water's point in a straight line,
or on a river from which the network runs downstream, within RIVER_MAX_KM, to a node within RIVER_NODE_KM of it. Two
differences, both because the Scottish data differ:

- The point is SEPA's map point for the bathing water (scotland.parse), not a sampling point: SEPA's layer gives no
  sampling point.
- Every asset in the snapshot counts, marine outfalls and emergency overflows included. The forecast leaves these out
  (scottish_shadow.overflow_table: it cannot route them down a river), but at a beach the outfalls into the sea are
  the ones nearest the water. Marine assets join by distance alone.

Missing data never reads as quiet (the five-nation sewage floor): a monitor that is not reporting live is counted as
able to have overflowed unseen, and a build without a current snapshot says the monitors could not be read, rather
than printing nothing."""

from __future__ import annotations

from html import escape

import pandas as pd

from dipcast import coastal_spills
from dipcast.coastal_spills import WINDOW_H

SNAPSHOT_MAX_AGE_H = 6.0   # the API is asked about every 3 hours (ingest.scottish_water); older reads as unavailable
NATION = "scotland"
ABOUT = "https://www.scottishwater.co.uk/Your-Home/Your-Waste-Water/Overflows/Overflow-Event-Data"
CREDIT_HTML = (f'<p class="small"><b>Overflow monitoring: Scottish Water.</b> Contains data from Scottish Water\'s '
               f'<a href="{ABOUT}">overflow event monitoring</a> (near-real-time API), provided under an open licence '
               'for reuse. Scottish Water does not endorse SwimSignal.</p>')


def table(snap: pd.DataFrame, net=None) -> pd.DataFrame:
    """Every asset in the snapshot with a position, one row each, with link_id and snap_confidence from Scotland's
    snapping rules (marine assets get no link, so they join by distance alone). Without `net`, no links."""
    ov = snap.dropna(subset=["lat", "lon"]).drop_duplicates("site_id").reset_index(drop=True)
    if net is None or ov.empty:
        return ov.assign(link_id=None, snap_confidence=None)
    from dipcast.scottish_shadow import overflow_table
    snapped, _ = overflow_table(net, ov)
    where = snapped.set_index("site_id")
    ov["link_id"] = ov["site_id"].map(where["link_id"])
    ov["snap_confidence"] = ov["site_id"].map(where["snap_confidence"])
    return ov


def attach(sites: list[dict], snap: pd.DataFrame | None, net, now: pd.Timestamp) -> dict:
    """Each Scottish site with a position gets `spills_nearby` ({nation, window_h, to, overflows, reporting, spilled,
    running, spilled_ids, spilled_list}). The window ends at the snapshot's own fetch time, since it knows nothing
    after. With no snapshot, or one older than SNAPSHOT_MAX_AGE_H, every site gets {nation, unavailable: True}, which
    the line says plainly. Returns the build's health entry."""
    fetched = (pd.to_datetime(snap["fetched_at"], utc=True, errors="coerce").max()
               if snap is not None and len(snap) and "fetched_at" in snap else pd.NaT)
    placed = [s for s in sites if s.get("lat") is not None and s.get("lon") is not None]
    if pd.isna(fetched) or now - fetched > pd.Timedelta(hours=SNAPSHOT_MAX_AGE_H):
        for s in placed:
            s["spills_nearby"] = {"nation": NATION, "unavailable": True}
        return {"sites": len(placed), "unavailable": True,
                "snapshot_fetched_at": None if pd.isna(fetched) else fetched.isoformat()}
    ov = table(snap, net)
    pts = {s["id"]: (float(s["lat"]), float(s["lon"])) for s in placed}
    groups = coastal_spills.link(pts, ov, net)
    out = {"sites": 0, "with_overflows": 0, "with_indication": 0, "no_point": len(sites) - len(placed),
           "snapshot_fetched_at": fetched.isoformat()}
    for s in placed:
        summary = coastal_spills.summarise(ov.loc[groups[s["id"]]], fetched, pts[s["id"]])
        s["spills_nearby"] = {"nation": NATION, "window_h": WINDOW_H, "to": fetched.isoformat(), **summary}
        out["sites"] += 1
        out["with_overflows"] += summary["overflows"] > 0
        out["with_indication"] += summary["spilled"] > 0
    return out


UNAVAILABLE = ("Scottish Water's overflow monitors could not be read for this update, so overflows near this water "
               "are not shown. That does not mean none overflowed")


coverage = coastal_spills.coverage   # "7 of 10 monitors reporting", the same words in every nation


def line(site: dict) -> str:
    """One line under a Scottish water, as HTML (its time is a <time>), or '' when the build attached nothing.

    The headline never says "none" unqualified (Ethan's review, 15 Dec 2026): a quiet result is "No overflows
    indicated by reporting monitors", always followed by how many of the monitors were reporting, and with no
    monitor reporting it says the overflows are unavailable."""
    from dipcast.coastal import when
    s = site.get("spills_nearby")
    if not s:
        return ''
    if s.get("unavailable"):
        return UNAVAILABLE
    n, k, rep = s["overflows"], s["spilled"], s["reporting"]
    if not n:
        return 'No Scottish Water overflow monitor on our map near or upstream of this water'
    to, h = when(s["to"]), s["window_h"]
    if not rep:   # k is 0 too: a monitor that indicated an overflow counts as reporting
        who = ("the Scottish Water monitor near or upstream of this water is not reporting live" if n == 1 else
               f"none of the {n} Scottish Water monitors near or upstream of this water is reporting live")
        return f'Overflows unavailable: {who}, so an overflow could have gone unseen'
    if not k:
        return (f'No overflows indicated by reporting monitors in the {h} hours to {to}. {coverage(s)}, near or '
                'upstream of this water')
    ran = (f' ({"still indicating one" if n == 1 else str(s["running"]) + " still indicating one"} at the last update)'
           if s["running"] else '')
    who = "The Scottish Water monitor" if n == 1 else f'{k} of {n} Scottish Water monitors'
    return (f'{who} near or upstream of this water indicated an overflow in the {h} hours to {to}{ran}. '
            f'{coverage(s)}')


NOTE = ('<p class="small">"Near or upstream of this water" means Scottish Water overflow monitors within 2 km of '
        'SEPA\'s map point for the bathing water, or upstream on a river that reaches within 2 km of it, up to 30 km '
        'along the river. SEPA\'s map point is where SEPA places the water, not necessarily where it takes samples. '
        'Outfalls into the sea count by distance alone. A sewage overflow is a pipe that lets untreated sewage, mixed '
        'with rainwater, out when the sewers fill. Scottish Water says its monitors "do not confirm overflow events, '
        'they only indicate them". The counts say when a monitor indicated an overflow, not how much came out or '
        'where it went. Not every overflow counted drains towards the beach, and some further away can matter. This '
        'is not a water test, a forecast or SEPA\'s advice.</p>')


def facts(site: dict) -> list[str]:
    """One line of HTML for each listed monitor that indicated an overflow, nearest first."""
    from dipcast.coastal import when
    out = []
    for x in (site.get("spills_nearby") or {}).get("spilled_list") or []:
        name = escape(x.get("name") or "An overflow with no name on record")
        if x.get("running"):
            said = ('indicating an overflow at the last update' + (f', since {when(x["start"])}' if x.get("start") else '')
                    + coastal_spills.long_note(x, site["spills_nearby"]))
        elif x.get("end_unknown"):
            said = f'indicated an overflow that began {when(x["start"])}. When it stopped is not known'
        else:
            lasted = coastal_spills._lasted(x.get("start"), x.get("end"))
            said = (f'indicated an overflow for {lasted}, ending {when(x["end"])}' if lasted and x.get("end")
                    else f'indicated an overflow that ended {when(x["end"])}' if x.get("end") else 'indicated an overflow')
        out.append(f'<b>{name}</b>, {x["km"]:g} km from SEPA\'s point in a straight line: {said}')
    return out


def section(site: dict, heading: bool = True) -> list[str]:
    """The water's own page: the monitors near it as their own section, the ones that indicated an overflow named,
    the note and Scottish Water's credit. [] when the build attached nothing."""
    s = site.get("spills_nearby")
    if not s:
        return []
    out = ['<h2>Sewage overflows near this water</h2>'] if heading else []
    out.append(f'<p>{line(site)}.</p>')
    rows = facts(site)
    if rows:
        out.append('<ul class="lines">' + "".join(f"<li>{x}</li>" for x in rows) + '</ul>')
        more = (s.get("spilled") or 0) - len(rows)
        if more > 0:
            out.append(f'<p class="small">{more} more indicated an overflow; these are the nearest {len(rows)}.</p>')
    return out + [NOTE, CREDIT_HTML]
