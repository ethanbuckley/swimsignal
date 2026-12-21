# Official advice: what can be read, and where the site can contradict itself (21 December 2026)

Follows docs/ADVISORY-FINDER-2026-10.md, which has the rules for showing a notice. Nothing here changes a level.

## The short answer

The build cannot read a full, current list of official notices for any of the five nations. So no page may say there
are none. A notice reaches a spot's page only through a person: the finder drafts it, a reviewer approves it.

## Source matrix

"Build" means the GitHub runner that builds the site. Its results below are from the live site's `data/spots.json`,
built at 21:39 UTC on 21 December 2026 (field `build`).

| Source | Licence | Can the build read it? | What SwimSignal should do |
| --- | --- | --- | --- |
| EA bathing-water incidents and risk forecasts (England) | OGL v3 (read 26 Oct) | No. Refused since 28 Sep. Today: coastal advice unavailable at all 426 waters. One request from a cloud session on 21 Dec got HTTP 429; no retry | Finder, run by hand on the Mac; EA panel in the reader's browser; link |
| EA flood alerts and warnings | OGL v3 (in the answer) | Yes. HTTP 200 from a cloud session on 21 Dec | Already shown. A flood is its own hazard, not a bathing notice |
| Natural Resources Wales bathing waters | OGL (stated on [the data page](https://environment.data.gov.uk/wales/bathing-waters/)) | No. HTTP 429; the list is a copy from 4 Dec | Link. I found no incident endpoint in the first 100,000 of 120,000 characters of the [API reference](http://nrw-dev-app.epimorphics.net/wales/bathing-waters/documentation/api-reference.html) (it documents risk forecasts) |
| SEPA notices and daily predictions (Scotland) | [SEPA data terms](https://www.sepa.org.uk/about-sepa/access-to-information/guide-to-information/terms-and-conditions-of-use-of-data): non-commercial only, and publishing is a prohibited use | Not tried: the terms rule it out | Link only. The points layer with ratings is separate (OGL v2) and stays |
| DAERA and NIEA (Northern Ireland) | Crown copyright, [OGL v3](https://www.daera-ni.gov.uk/articles/crown-copyright-daera) | Yes: list and algae confirmations are live | Already shown on the coverage pages. Short-notice advice, published as news items, is not read: manual |
| Irish EPA restrictions | CC BY 4.0 (read 26 Oct) | No. Today: HTTP 403 for locations, samples and alerts. The finder read it from the Mac on 26 Oct | Keep the adapter. The pages already say the list could not be read |
| Council notices | Copyright, no open licence on those checked | Not by design | Manual: link and our own line, reviewed |
| Water company announcements | Not reviewed | Not tried | Manual. The spill feeds are already used |
| EA algae table for Cumbria and Lancashire | No licence stated (docs/DATA-SOURCES-2026-12.md, row 9) | Not tried | Ask the EA before reuse (Ethan's step, nothing sent) |
| Surfers Against Sewage | Third party, not an official source; terms not reviewed | Not tried | Do not ingest |

Flood warnings for Wales need a free key and for Scotland a request to SEPA (docs/DATA-SCOUT-2026-12.md). Neither
was applied for.

## Contradictions found and fixed

1. **River pages** listed each place's five levels with no notice. They now show it above the levels.
2. **The organiser briefing** (`scripts/briefing.py`) gave "Low risk" in its email text with no notice. It now puts
   the notice above the level and reports when one appears or goes. The attached PDF already had it.

Neither was visible on 21 December: the one notice is at Frensham Great Pond, a pond on no river page.

`scripts/check_official_consistency.py` checks alerts, feeds, spot pages, the lite file and river pages of a built or
live site. Run on the live site on 21 December: 1 spot with a notice, 0 problems. It is not in any workflow.

## Still open

- **The one live notice is old.** Frensham's was last checked on 26 October, and the page says so. The finder is
  run "weekly in season". The EA listed incidents as open out of season, so run it monthly in winter too:
  `uv run python scripts/advisory_finder.py --dry-run --previous data/cache/advisory_drafts.json`
- **Not covered:** the colours on a river page's drawing and time control, and the forecast for a tapped point on a
  river, take no account of a nearby notice.
- **The build's refusals** are the publishers' decision. Asking the EA and the EPA for access is the permitted next
  step. Do not route the build around them.

## What else is in this change

- `src/dipcast/incidents.py`: one record shape (source, place, event type, publication, receipt, expiry,
  verification, freshness), converters from finder drafts, reviewed approvals and flood alerts, and a list of
  conflicts for a reviewer. Nothing on the site uses it yet. No new network code.
- `prototypes/official-advice-2026-12/`: a block with four states (restriction, notice, not checked, not a
  designated water). There is no "no restrictions" state. It is for the redesign's owner; nothing loads it.
  Coverage-directory waters need a `nation` field from the caller.
