"""One record shape for official environmental advice and incidents, from whatever source.

Pure functions over data the caller already holds: nothing here makes a request, and nothing here changes a forecast
level. The sources are read elsewhere (scripts/advisories.py for the EA's incidents and the EPA's restrictions,
ingest/flows.py for flood alerts, northern_ireland.py for DAERA and NIEA). docs/OFFICIAL-ADVICE-SOURCES-2026-12.md
says which of them may be read at all.

Two rules hold everywhere. An unknown time, expiry or effect stays None; it is never filled in. And an empty list
means "nothing was read", never "there is no restriction".
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime, timedelta

# event type -> how long after it was last received a record still counts as fresh
MAX_AGE = {
    "advice_against_bathing": timedelta(days=8),    # as official_advice.RECHECK_DAYS
    "restriction": timedelta(days=8),
    "notice": timedelta(days=8),
    "algae": timedelta(days=8),
    "flood_alert": timedelta(hours=3),              # the EA revises these within hours
    "flood_warning": timedelta(hours=3),
}
# verification: who has checked that the record says what its source says, and applies to this place
VERIFICATION = ("reviewed", "source_feed", "unreviewed_page")


@dataclass(frozen=True)
class Incident:
    source: str                  # a short key: "ea-open", "epa-alerts", "ea-flood", ...
    publisher: str
    place_id: str | None         # SwimSignal's spot id; None when it could not be matched to one
    place_name: str | None
    event_type: str              # a key of MAX_AGE
    summary: str                 # our line, or the publisher's title
    link: str | None
    thread: str                  # records of one incident share it
    verification: str            # one of VERIFICATION
    restricts: bool | None       # whether it restricts swimming; None when nobody has said
    published_at: str | None     # the publisher's date or time, as given
    received_at: str | None      # when we last read it at the source, UTC
    expires_at: str | None = None        # only an end the source states
    ended: bool = False                  # only an end read from the source
    readable: bool = True                # False when the last attempt to read the source failed

    def freshness(self, now: datetime) -> str:
        """"ended", "expired", "unverified" (the source could not be read), "unknown" (never received),
        "stale" (older than MAX_AGE) or "fresh". Only "ended" and "expired" may take a record off a page."""
        if self.ended:
            return "ended"
        if self.expires_at and _past(self.expires_at, now):
            return "expired"
        if not self.readable:
            return "unverified"
        at = _time(self.received_at)
        if at is None:
            return "unknown"
        return "stale" if now - at > MAX_AGE[self.event_type] else "fresh"

    def as_dict(self, now: datetime) -> dict:
        return {**asdict(self), "freshness": self.freshness(now)}


def _time(text) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def _past(text: str, now: datetime) -> bool:
    """A day runs to its end; a time is that moment. An unreadable expiry never removes a record."""
    if len(text) == 10:
        try:
            return date.fromisoformat(text) < now.date()
        except ValueError:
            return False
    t = _time(text)
    return t is not None and t < now


def _event(words: str) -> str:
    w = words.lower()
    if "against bathing" in w or "against swimming" in w:
        return "advice_against_bathing"
    if "prohibited" in w or "closed" in w:
        return "restriction"
    return "algae" if "alga" in w else "notice"


def from_draft(d: dict) -> Incident:
    """One of the advisory finder's drafts (scripts/advisories.py): EA and EPA feeds, and the listed pages. A
    draft is nobody's judgement yet, so `restricts` is None."""
    src, flags = d.get("source") or {}, d.get("flags") or []
    feed = str(src.get("kind", "")).endswith("-feed")
    line = d.get("draft_line") or d.get("line") or ""
    return Incident(
        source=src.get("key", ""), publisher=src.get("publisher", ""), place_id=d.get("spot_id"),
        place_name=d.get("spot_name"), event_type=_event(line), summary=line, link=d.get("link"),
        thread=d.get("feed_id") or d.get("draft_id", ""),
        verification="source_feed" if feed else "unreviewed_page", restricts=None,
        published_at=d.get("notice_date"), received_at=d.get("fetched_at"), expires_at=d.get("expiry"),
        # "gone" is a finder's inference from a record leaving a list, not an end the source gave
        ended=d.get("status") in ("withdrawn", "lifted") and "gone" not in flags,
        readable="unverified" not in flags)


def from_approval(a: dict, check: dict | None = None) -> Incident:
    """A reviewed entry of data/advisories/approved.json, with what the finder's last check says of it."""
    d = ((check or {}).get("drafts") or {}).get(a["draft_id"]) or {}
    flags = d.get("flags") or []
    return Incident(
        source="reviewed", publisher=a["publisher"], place_id=a["spot_id"], place_name=None,
        event_type=_event(a["line"]), summary=a["line"], link=a["link"],
        thread=a.get("incident_id") or a["draft_id"], verification="reviewed", restricts=a["restricts"],
        published_at=a["start"], received_at=d.get("fetched_at") or a["fetched_at"], expires_at=a.get("expiry"),
        ended=d.get("status") in ("withdrawn", "lifted") and "gone" not in flags,
        readable="unverified" not in flags and "gone" not in flags)


def from_flood_alert(alert: dict, spot: dict, received_at: str | None) -> Incident:
    """One of flows.flood_alerts' answers as attached to a spot (`flood_alerts`). A flood is its own hazard: it
    restricts nothing here and is never part of the pollution level."""
    severity = alert.get("severity") or "Flood alert"
    return Incident(
        source="ea-flood", publisher="Environment Agency", place_id=spot.get("id"), place_name=spot.get("name"),
        event_type="flood_warning" if "warning" in severity.lower() else "flood_alert",
        summary=f"{severity}: {alert.get('area', '')}".rstrip(": "), link=alert.get("url"),
        thread=f"flood:{alert.get('area', '')}", verification="source_feed", restricts=None,
        published_at=alert.get("changed"), received_at=received_at)


def merge(incidents: list[Incident]) -> list[Incident]:
    """One record for each place and thread: a reviewed one over an unreviewed one, then the latest received.
    A source's end of the thread is carried onto the kept record."""
    groups: dict[tuple, list[Incident]] = {}
    for i in incidents:
        groups.setdefault((i.place_id, i.thread), []).append(i)
    rank = {v: n for n, v in enumerate(reversed(VERIFICATION))}
    out = []
    for g in groups.values():
        best = max(g, key=lambda i: (rank[i.verification], i.received_at or ""))
        out.append(replace(best, ended=any(i.ended for i in g)))
    return out


def conflicts(incidents: list[Incident], now: datetime) -> list[dict]:
    """What a reviewer should look at, as [{kind, place_id, say}]. Nothing here removes or changes a record.

    - unshown: a source has a current record at a spot and no reviewed one covers that spot, so no page says it.
    - disagree: at one spot, one publisher's thread has ended and another is still current.
    - ageing: a reviewed restriction is still shown but has not been re-read within its age limit."""
    merged, out = merge(incidents), []
    live = [i for i in merged if i.place_id and i.event_type[:5] != "flood"]
    by_place: dict[str, list[Incident]] = {}
    for i in live:
        by_place.setdefault(i.place_id, []).append(i)
    for place, items in by_place.items():
        current = [i for i in items if i.freshness(now) not in ("ended", "expired")]
        if current and not any(i.verification == "reviewed" for i in current):
            out.append({"kind": "unshown", "place_id": place,
                        "say": f"{current[0].publisher}: {current[0].summary} (not reviewed, so no page shows it)"})
        if current and any(i.ended for i in items):
            out.append({"kind": "disagree", "place_id": place,
                        "say": f"one record has ended and {current[0].publisher} still has one current"})
        for i in current:
            if i.verification == "reviewed" and i.restricts and i.freshness(now) != "fresh":
                out.append({"kind": "ageing", "place_id": place,
                            "say": f"{i.summary}: {i.freshness(now)}, last read {i.received_at}"})
    return out
