"""Each downloaded currents box (.nc, scripts/coastal_c1/currents.py fetch) as a plain .npz beside it, so the scoring
code needs no netCDF reader. Values are copied unchanged: uo and vo in m/s (time, latitude, longitude), the hours in
UTC, the grid's latitudes and longitudes.

    uvx --with xarray --with netCDF4 python scripts/coastal_c1/currents_unpack.py <folder>
"""

import sys
from pathlib import Path

import numpy as np
import xarray as xr

for f in sorted(Path(sys.argv[1]).glob("cur_*.nc")):
    out = f.with_suffix(".npz")
    if out.exists():
        continue
    ds = xr.open_dataset(f)
    np.savez_compressed(out, uo=ds["uo"].squeeze().to_numpy().astype("float32"),
                        vo=ds["vo"].squeeze().to_numpy().astype("float32"),
                        time=ds["time"].to_numpy().astype("datetime64[s]"), latitude=ds["latitude"].to_numpy(),
                        longitude=ds["longitude"].to_numpy())
    ds.close()
print("unpacked")
