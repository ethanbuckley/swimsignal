"""Each downloaded sea temperature box (.nc, check.py fetch-model) as a plain .npz beside it, so the scoring needs no
netCDF reader. Values are copied unchanged: thetao in °C (time, latitude, longitude), the hours in UTC.

    uvx --with xarray --with netCDF4 python scripts/sea_temp_check/unpack.py <folder>
"""

import sys
from pathlib import Path

import numpy as np
import xarray as xr

for f in sorted(Path(sys.argv[1]).glob("sst_*.nc")):
    out = f.with_suffix(".npz")
    if out.exists():
        continue
    ds = xr.open_dataset(f)
    np.savez_compressed(out, thetao=ds["thetao"].squeeze("depth", drop=True).to_numpy().astype("float32")
                        if "depth" in ds["thetao"].dims else ds["thetao"].to_numpy().astype("float32"),
                        time=ds["time"].to_numpy().astype("datetime64[s]"), latitude=ds["latitude"].to_numpy(),
                        longitude=ds["longitude"].to_numpy())
    ds.close()
print("unpacked")
