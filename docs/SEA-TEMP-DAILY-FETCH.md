# The daily sea temperature file: two ways to run it

The site shows the Copernicus sea model's temperature at 368 English beaches (`src/dipcast/sea_temp.py`; why, in
[DESIGN.md](DESIGN.md), "Sea temperature on an English beach"). The build reads one small file (about 50 kB) from the
repository's `sea-temp` release, `https://github.com/ethanbuckley/swimsignal/releases/download/sea-temp/sea_temp.json`
(`sea_temp.DEFAULT_URL`). `DIPCAST_SEA_TEMP` set to a path or an https URL reads that instead; set to `off`, nothing.
When the file is missing, over 48 hours old or without today, the provisional line shows.

`scripts/make_sea_temp.py` makes the file: one Copernicus request over England (about 36 MB, 7 s on 8 Dec 2026), today
and the next five UK days. It needs the Copernicus Marine login. It makes no Open-Meteo call.

A is the one in use, from 8 December 2026. Since 14 December 2026 the job's script also keeps a dated copy of each day's file in
`~/swimsignal-jobs/sea-temp-issues/` (for the SEA-LEADS checks, [SEA-TEMP-LEADS-2026-12](SEA-TEMP-LEADS-2026-12.md)) and
retries the upload three times, because `--clobber` deletes the old file first and a dropped connection left the site
without one on 14 December. The Mac's sparse clone needs `git -C ~/swimsignal-jobs/sea-temp pull` to pick this up. It needs no change to `.github/workflows/site.yml`. B would, and only Ethan
can push that file (the `gh` token here has no workflow scope).

## A. A daily job on the Mac, uploading to a release

The login stays on the Mac. The model updates once a day and the file holds six days, so one run a day is enough;
the 48-hour rule covers a missed day.

1. Make the release once:

   ```bash
   gh release create sea-temp --repo ethanbuckley/swimsignal --prerelease --title "Sea temperature (daily file)" --notes "Written daily by scripts/sea_temp_upload.sh. Not a software release."
   ```

   It worked if `gh release view sea-temp --repo ethanbuckley/swimsignal` prints the release. Done on 8 December 2026.

2. Try the job by hand: `scripts/sea_temp_upload.sh`. It worked if it prints "368 waters, 368 with today" and
   "uploaded". This URL then gives the file:
   `https://github.com/ethanbuckley/swimsignal/releases/download/sea-temp/sea_temp.json`

3. Run it daily at 06:30. Save as `~/Library/LaunchAgents/uk.swimsignal.sea-temp.plist`, with the path to a checkout
   of main that nothing else switches to another branch (the script reads `src/dipcast/sea_temp.py` and
   `data/raw/sea_temp_waters.json` from it):

   ```xml
   <?xml version="1.0" encoding="UTF-8"?>
   <!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
   <plist version="1.0"><dict>
     <key>Label</key><string>uk.swimsignal.sea-temp</string>
     <key>ProgramArguments</key><array><string>/Users/ethanbuckley/Documents/GitHub/dipcast/scripts/sea_temp_upload.sh</string></array>
     <key>StartCalendarInterval</key><dict><key>Hour</key><integer>6</integer><key>Minute</key><integer>30</integer></dict>
     <key>EnvironmentVariables</key><dict><key>PATH</key><string>/Users/ethanbuckley/.local/bin:/opt/homebrew/bin:/usr/bin:/bin</string></dict>
     <key>StandardOutPath</key><string>/tmp/swimsignal-sea-temp.log</string>
     <key>StandardErrorPath</key><string>/tmp/swimsignal-sea-temp.log</string>
   </dict></plist>
   ```

   Then: `launchctl load ~/Library/LaunchAgents/uk.swimsignal.sea-temp.plist`. A Mac that is asleep at 06:30 runs it on
   waking.

4. Nothing to set in the build: it reads that URL by default. The next build's `health.json` shows
   `"sea_temperature": {"state": "shown", ..., "shown": 368}`. `"state": "unavailable"` means the build could not read
   the file; `"stale"` means the job has not run for over 48 hours.

Most likely mistake: the launchd job cannot find `uvx` or `gh`, because launchd does not read your shell profile. The
log in `/tmp/swimsignal-sea-temp.log` then says "command not found"; fix the PATH line.

## The wave file, added 15 December 2026

The same job also makes `waves.json` (`scripts/make_waves.py`, [WAVES-AHEAD-2026-12](WAVES-AHEAD-2026-12.md)): one more
Copernicus request (36 MB, 9 s on 15 Dec 2026), the wave model's daytime wave height at 368 beaches and 36 buoys for six
days, a 58 kB file. It uploads it to the same release and keeps a dated copy in `~/swimsignal-jobs/sea-temp-issues/`.
Those dated copies are the data for the check of the days ahead, read on or after 16 February 2027. A wave failure never
stops the sea temperature upload.

The Mac's clone is sparse, so the two new paths must be added once. In Terminal:

1. Add the paths:

   ```bash
   git -C ~/swimsignal-jobs/sea-temp sparse-checkout add /scripts/make_waves.py /data/research/waves/points.v1.json
   ```

2. Bring the clone up to date:

   ```bash
   git -C ~/swimsignal-jobs/sea-temp pull
   ```

3. Check it worked:

   ```bash
   ls ~/swimsignal-jobs/sea-temp/scripts/make_waves.py ~/swimsignal-jobs/sea-temp/data/research/waves/points.v1.json
   ```

   Both paths print. After the next 06:30 run, `/tmp/swimsignal-sea-temp.log` has a line starting "waves: 368 beaches"
   and "uploaded waves.json", and `~/swimsignal-jobs/sea-temp-issues/` holds a `waves_` file for the day.

Most likely mistake: running only the `pull`. On a sparse clone a pull does not bring new files outside the sparse
list, so the job then logs "waves: no file today" every morning while the sea temperature still works.

## B. Two repository secrets and a step in the build

The login is stored in GitHub. Every build (eight a day) downloads about 36 MB; nothing runs on the Mac.

1. Add repository secrets `COPERNICUSMARINE_SERVICE_USERNAME` and `COPERNICUSMARINE_SERVICE_PASSWORD` (the Copernicus
   toolbox reads these names; checked in `copernicusmarine login --help` on 8 Dec 2026).
2. In `site.yml`, before "Build forecasts and site", add:

   ```yaml
         - name: Sea temperature file (Copernicus Marine)
           continue-on-error: true   # no file means the provisional line, never a failed build
           env:
             COPERNICUSMARINE_SERVICE_USERNAME: ${{ secrets.COPERNICUSMARINE_SERVICE_USERNAME }}
             COPERNICUSMARINE_SERVICE_PASSWORD: ${{ secrets.COPERNICUSMARINE_SERVICE_PASSWORD }}
           run: uvx --with xarray --with netCDF4 python scripts/make_sea_temp.py --out "$RUNNER_TEMP/sea_temp.json"
   ```

   and on the build step's `env:`: `DIPCAST_SEA_TEMP: ${{ runner.temp }}/sea_temp.json`. Then stop the Mac's job
   (`launchctl unload ~/Library/LaunchAgents/uk.swimsignal.sea-temp.plist`).
3. It worked if the step's log says "368 waters, 368 with today" and `health.json` shows `"shown": 368`.

Most likely mistake: putting the two secrets on the build step rather than the new step. The build never needs them.
