"""Places whose daily sewage level is withheld because it would leave out overflows in Wales.

The rule, written before the per-place counts (2 January 2027): withhold where the site's own right-now reading would
call the place moderate or worse if every left-out overflow upstream were spilling (combined weight 0.145 or more),
at the river speed the site uses there. The forecast is still made and logged; only the page stops showing it.
Ludlow and Shrewsbury are fixed by counting Hafren Dyfrdwy's overflows instead (src/dipcast/hafren.py).
"""

REASONS = {
    "bw-ukd6300-40752": ("We can't give a level here, because most overflows upstream are Welsh Water's and we don't "
                         "have permission to use their data."),
    "wye-hereford": ("We can't give a level here, because some overflows upstream are Welsh Water's and we don't have "
                     "permission to use their data."),
}
KEPT = ("location", "river_state")   # what the page still shows about the water itself


def withhold(spot_id: str, forecast: dict) -> dict:
    """The forecast as the page gets it: unchanged, or for a listed place only the reason and the water's facts."""
    if spot_id not in REASONS:
        return forecast
    return {"error": REASONS[spot_id], "days": [], **{k: forecast[k] for k in KEPT if k in forecast}}   # no days, as an isolated lake
