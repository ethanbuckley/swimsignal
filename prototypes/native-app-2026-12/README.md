# Phone app prototype, December 2026

An experiment. Nothing here is built, linked or served by the live website, and no live file is changed.

There are two versions of one app, reading one feed:

- **`app/`**: a complete interactive prototype in HTML and JavaScript. It has My waters, Plan, Map, Journal, a page for each place, settings, alerts, Home Screen widgets, Lock Screen ideas, an Apple Watch idea and seven situations (live, returning after a day, official warning, missing forecast, old forecast, slow signal, no signal).
- **`ios/`**: a SwiftUI project for iOS 18 and later, with the same four tabs, the place page and a WidgetKit extension. No package or service is used. Built in Xcode 27.3 on 26 December. On an iPhone 17 simulator all 29 UI tests passed after fixes; a last full run after one spacing change passed 28, and the other (share) passed 3 of 3 alone.
- **`feed/`**: the script that makes the app feed from published files, and [its contract](feed/FEED.md).
- **`directions/`**: the three looks that were compared. The chosen one is Waterline, with Night Chart's map and dark appearance and Almanac's five-day table.

The data is one real reading of the published files: forecast issued 20:31 on 25 December 2026, read at 20:36, 144 places. It does not refresh. The situations are staged from that reading, and the panel beside the phone says so.

## What it does that the website does not

- It opens on your own waters, with the next swim you are watching first: the level, the hour's weather and the light.
- Widgets show the next swim or your waters without opening anything.
- Alerts follow the swim you chose. The rules are listed in the app, and quiet hours are kept.
- Saved waters open in full with no signal, and every screen says how old the copy is.

The website already has an offline copy and web alerts, which on an iPhone need the site added to the Home Screen first. In this prototype the alerts and the Lock Screen are staged in the web version. The iPhone project has the widgets for your waters. Its next swim face is in the gallery only (`-widgets YES`), because a real widget needs an app group to read the app's own records.

## Run it

```
python3 -m http.server 8123                         # from the root of the repository
open http://localhost:8123/prototypes/native-app-2026-12/app/

node feed/build-feed.cjs <published data> app/data  # only to take a new reading
python3 ios/prepare.py                              # once, then open ios/SwimSignal.xcodeproj
```

The simulator app takes launch arguments, so a screen can be opened directly: `-tab explore -layer Wind -hourAhead 12`, `-place wharfe-burnsall -day 1 -hour 18`, `-water grasmere`, `-widgets YES`.

It also has four of the situations, worded as in the web version: `-scene warning`, `missing`, `stale` or `offline`, or the settings button on the changes sheet, opened from the foot of My waters or with `-tab waters`. They edit a copy of the feed in memory, and nothing saved while one is on is kept. The slow signal and returning after a day are in the web version only.

The app compares the forecast's issue time with the phone's clock. Once it is a day old, every screen says that this is a saved copy and not for deciding on a swim. `-frozen YES` holds the clock at the time of the reading, which the pictures and most tests use. `-hoursOn 60` moves the clock on. `-kept test` keeps saved places, watched swims and the journal in a separate file, and `-fresh YES` starts by emptying it.

## On your own iPhone

`APP_ID` in the project's build settings is the start of every bundle identifier. Set it to one of your own, choose your team for the app and the widget, and run. No capability is used, so a free personal team should be enough. An app signed that way runs for seven days. This has been compiled for a device but not installed on one.

## Check it

```
node --test test/feed.test.cjs
NODE_PATH=<playwright> CHROME=<chrome> node test/journey.cjs
```

The first checks the feed's rules against every place. The second walks the web app with touches.

The iPhone app has UI tests in `ios/UITests`, one for each situation among them. They also cover the shared link, what is kept after a restart, that no permission is asked for, large text, and Apple's accessibility audit in light and dark. In Xcode, choose Product, then Test.

## The idea to keep

The **waterline** joins two different clocks. Above it stand hours: wind, gusts, rain, air. Below it hangs a day: the day's risk level, drawn as one flat block as wide as the whole day. The buoy stays still and the hours slide under it. The weather changes with each hour. The level changes only at midnight, because a level is made for a whole day. The level comes from the sewage spill forecast, and a water's rating, algae, a recent test or a spill reported today can raise it.

## What is not here

- A connection to live data, accounts, push notifications or a server.
- Health data. The journal stays on the device.
- A built Apple Watch app. It is a drawing in the web version only.
- Checks in Safari, on a physical iPhone or by a person using a screen reader.

Experimental briefings from research models can be read from `app/private/`, which git ignores. The switch is in Settings and is off by default. No private output is in this repository.

## Sources

Map: OS Terrain 50, OS Open Rivers, Environment Agency lakes (OGL v3.0) and Natural Earth (public domain). Typeface: Figtree, SIL Open Font License (`ios/Fonts/OFL-Figtree.txt`). Photos: Geograph contributors, CC BY-SA 2.0, credited on each place. Data credits are in `app/data/index.json` and are shown in the app's settings.
