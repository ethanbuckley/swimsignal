# Location intelligence: data contract and preview

A preview for review. Nothing here is built into the site.

- `uv run python scripts/location_coverage.py` makes `records.json`, `preview.html` (both not committed) and
  `docs/location-coverage/`.
- Open `preview.html` in a browser. It needs no server and makes no request.
- `scripts/make_facilities.py` adds cafés, changing rooms, showers, drinking water and swimming clubs from
  OpenStreetMap, as `data/raw/facilities.json`. Run it, then run the coverage script again.

## One place in `records.json`

```json
{"id": "...", "group": "spots", "name": "...", "area": "...", "kind": "river", "lat": 0, "lon": 0,
 "access": {"status": "not_assessed", "text": "...", "source": "https://...", "checked": "2026-12-21"},
 "attributes": {"toilets": {"value": "yes", "items": [
     {"name": "...", "metres": 120, "lat": 0, "lon": 0, "evidence": "mapped", "source": "https://...",
      "licence": "...", "read": "2026-12-17"}]},
   "cafe": {"value": "unknown", "items": []}},
 "guide_topics": ["parking"]}
```

`value` is `yes` or `unknown`. It is never `no`.

`evidence` says how far to trust an item (the confidence), and `read` says how old it is:

| `evidence` | Means |
|---|---|
| `published` | A landowner, operator or authority page says so |
| `register` | A government register (bus stops and stations). It is not a timetable |
| `boundary` | Inside or near a mapped legal boundary. It gives no right to swim |
| `mapped` | OpenStreetMap volunteers mapped it. Not checked |
| `records` | Wildlife sighting records |
| `historical`, `confirmed`, `suggested` | A photo's status, as `guides/README.md` defines it |

`access.status`: `not_assessed`, `unconfirmed`, `restricted_guidance`, `statutory_access` or
`designated_bathing_water`. None of them says a swimmer may get in at this point.

## Adding it to the site

The redesign owns the shared frontend files. A hook there would be one line that loads a separate script and
stylesheet. This preview does not add it.
