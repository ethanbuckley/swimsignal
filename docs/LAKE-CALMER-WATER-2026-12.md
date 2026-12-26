# Likely calmer water on the lake map (December 2026)

A third view on the lake map, beside "Water upwind" and "Land upwind". For the wind direction shown, it colours the third
of the lake that is likely calmer and the third likely rougher. It compares parts of one lake with each other.

## How it was checked

Wind raises small ripples, and a radar satellite (Sentinel-1) gets more of its pulse back from rippled water. For each
lake, 120 pictures from 2021 to 2026 were paired with the ERA5 wind direction at the time (winds of 4 to 12 m/s).
Each pass mark was written down before its run. The statements and scripts are not in this repository yet.

- **Water upwind.** At 17 of 18 lakes, water with less open water upwind looked calmer than chance would give (pass
  mark 12). Land height on its own did not (9 of 18).
- **The lake's own record.** A pattern learned from 2021 to 2023, combined with water upwind, matched 2024 to 2026 better
  than water upwind alone at 18 of 18 lakes. The median correlation rose from 0.17 to 0.24, where 1 is a perfect match and 0
  is none. Most of the picture to picture pattern stays unexplained.

## Which lakes show it

A mapped lake shows it where, in pictures of 2024 to 2026 that it had not learned from, the calmer third was darker than
the rougher third in at least 65% of pictures (50% is chance). This mark was set before these figures were computed.

| Shown | % | Not shown | % |
|---|---|---|---|
| Rutland Water | 91 | Rydal Water (also too few points) | 70 |
| Ullswater | 86 | Elter Water | 64 |
| Windermere | 85 | Buttermere | 55 |
| Coniston Water | 84 | Brothers Water | 52 |
| Derwent Water | 80 | Frensham Great Pond | 50 |
| Bassenthwaite Lake | 79 | | |
| Wast Water | 78 | | |
| Semerwater | 77 | | |
| Grasmere | 73 | | |
| Crummock Water | 69 | | |
| Loweswater | 67 | | |

Rydal Water passes 65% but has under 50 radar squares, so it is left off.

## Limits

- The satellite passes near 06:00 and 18:00 UTC. Afternoon breezes are not covered.
- The wind figure is for a 25 km square, not the lake.
- Nobody has checked it from the water.
- For a forecast wind under 9 mph or over 27 mph, nothing is coloured. A direction the reader chooses has no speed.
- It says nothing about safety. Wind off the land still pushes floats and boards away from a calm shore.
- December's earlier buoy test of a joined hills and water figure failed, and this view does not use hills.

Files: `preview/lakes/calm/<lake>.json`, one class for each mapped point and 16 wind directions.
Contains modified Copernicus Sentinel data 2021 to 2026.
