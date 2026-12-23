"""Weather squares whose air temperature is no guide to the water in them.

Kept out of model/water_temp.py on purpose: that file is frozen, and the tests of the water forecasts check its contents.
"""

# The forecast's temperature is for the height of the square's centre, here a Lake District fell top (metres, Copernicus
# DEM, 22 December 2026). Coniston Water (45 m), Grasmere (62 m) and Blea Tarn (187 m) are in or beside them. No water
# estimate is made from one (build_site.py, build_any_point.py, anypoint.js). Three squares found by comparison with the
# lakes in them, not a survey of every hill.
HILL_SQUARES = {(54.4, -3.1): 734, (54.5, -3.1): 669, (54.5, -3.0): 588}
