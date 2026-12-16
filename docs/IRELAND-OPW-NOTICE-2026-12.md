# OPW courtesy notice: what SwimSignal would tell OPW, and the facts behind it

Written 15 December 2026, after Ethan's message of the same day: "Prepare the notification and integration using
the documented pre-generated endpoints. Establish the correct server and IP information before sending." **Not
sent at the time of writing.** Sent 15 December 2026 at 19:39, from hello@swimsignal.co.uk to waterlevel@opw.ie (see "After it is sent"). Until Ethan says otherwise, `DIPCAST_OPW_LEVELS` stays unset and `scripts/opw_levels.py`
makes no request (a test checks this).

## What OPW asks for

From https://waterlevel.ie/page/api/ (read 15 Dec 2026): CC BY 4.0, with OPW's attribution sentence and a reference to
waterlevel.ie and its disclaimer. Automated users should use only the pre-generated files, should "as a courtesy"
tell waterlevel@opw.ie of the intended access with their server IP addresses and URLs, should not take a bulk download
more often than every 15 minutes, and should republish only stations 00001 to 41000. Ethan's reading, which I share:
this is a notice, not an application for permission. The reuse right comes from CC BY 4.0.

## The server and IP facts

| Question | Answer | Basis |
|---|---|---|
| Which machine would read the file | The site build on GitHub-hosted runners (`.github/workflows/site.yml`, `runs-on: ubuntu-latest`) | [checked] |
| How often | The build runs every 30 minutes (`cron: "*/30 * * * *"`); the reader keeps its copy for at least 15 minutes, so at most one request per build and never more than OPW's limit | [checked]; `opw_levels.MIN_INTERVAL_S` and its test |
| Which file | `https://waterlevel.ie/geojson/latest/` only, about 745 KB | [checked] |
| IP addresses | **No fixed address.** GitHub says its hosted runners use "dynamically assigned IP addresses from shared infrastructure" and that it changes its addresses "from time to time". Since 28 October 2026 Linux runners can run on AWS as well as Azure. The current ranges are the `actions` list at `https://api.github.com/meta` | [checked] GitHub docs and changelog |
| A fixed-address option at £0 | None found. GitHub's static-IP ranges are for paid larger runners. Running the request from Ethan's Mac would give his home broadband address, which is personal and usually changes; not recommended | [search; inferred] |
| User agent | `swimsignal-build (+https://swimsignal.co.uk)` | `opw_levels.fetch_latest` |
| URL where the data would appear | `https://swimsignal.co.uk` (Irish water pages) | Site address |

So the honest answer to "your server IP address" is: GitHub Actions' shared ranges, published at
`api.github.com/meta`, with no fixed address. The notice says so and offers to change the route if OPW prefers.

## What the reader found first (15 Dec 2026)

Under the lake rule used for England and Scotland, none of the Republic's 20 inland bathing points has a gauge on its
own lake: 44 republishable gauges within 15 km, none named for the lake (`opw_levels.scout`;
`tests/test_opw_levels.py`). The pre-generated files also hold no usual range, without which the site gives no
"Usual level / High" word. So the notice asks two questions that decide whether a page row is worth building: which
lakes OPW gauges under a non-lake station name, and whether Hydro-Data may be used for a usual range.

## The draft

To: waterlevel@opw.ie (the address on OPW's API page)
Subject: Automated access to waterlevel.ie: SwimSignal, a free swimming website

> Hello,
>
> Your API page asks automated users to let you know, so I am writing before we start.
>
> I'm a third-year Natural Sciences student at University College London, developing SwimSignal
> (https://swimsignal.co.uk) independently alongside my studies. It gives open-water swimmers water-quality and
> conditions information. It is currently free to use. I'm exploring possible future commercial services for
> swimming venues and event organisers.
>
> What we plan to do:
>
> - Read `https://waterlevel.ie/geojson/latest/` only, at most once every 15 minutes and normally once every 30
>   minutes, from our site build.
> - Show the latest level at gauges near Irish swimming places, credited with your CC BY 4.0 attribution sentence, a
>   link to waterlevel.ie and its disclaimer, and only for stations numbered 00001 to 41000.
> - Not use the temperature sensor, given the note on your API page.
>
> Server and address: the build runs on GitHub Actions, which has no fixed IP address. Its current ranges are
> published in the `actions` list at https://api.github.com/meta. Requests carry the user agent
> "swimsignal-build (+https://swimsignal.co.uk)". If you would prefer a different arrangement, please say and we will
> change it.
>
> Two questions, if you have time:
>
> 1. To say whether a level is usual or high, we need a typical range for each station. May an automated process use
>    Hydro-Data for the daily records that would come from, or should that be a one-off download?
> 2. Do any of your stations measure the level of Lough Derg, Lough Ennell, Lough Owel, Lough Lene, Loughrea Lake,
>    Ballyallia Lake, Keeldra Lough or Lough Muckno under a station name that does not include the lake's name?
>
> Thank you,
> Ethan Buckley
> SwimSignal

## After it is sent

1. Record the date sent here, and any answer. **Sent 15 Dec 2026, 19:39, from hello@swimsignal.co.uk to
   waterlevel@opw.ie. No answer yet.** The reader stays off until Ethan says to switch it on.
2. Set `DIPCAST_OPW_LEVELS=1` in `site.yml` only when a page uses the reader. Today no page does: see above.
3. If OPW allows Hydro-Data, compute a usual range as `fetch_sepa_levels.usual_range` does (5th to 95th percentile of
   five years of daily means), and only then propose a "Lake level" or "River level" row for Irish pages, recorded in
   DESIGN.md as **new**.
