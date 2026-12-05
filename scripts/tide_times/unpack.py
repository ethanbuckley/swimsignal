"""Each downloaded sea level box (.nc, scripts/tide_times/fetch_model.py) as a plain .npz beside it, so the fit and the
score need no netCDF reader. Values are copied unchanged: zos in metres (time, latitude, longitude), times in UTC, the
grid's latitudes and longitudes. The .nc is removed once its .npz is written.

    uvx --with xarray --with netCDF4 python scripts/tide_times/unpack.py <folder>
"""

import sys
from pathlib import Path

import numpy as np
import xarray as xr

n = 0
for f in sorted(Path(sys.argv[1]).glob("ssh_*.nc")):
    out = f.with_suffix(".npz")
    if not out.exists():
        ds = xr.open_dataset(f)
        np.savez_compressed(out, zos=ds["zos"].squeeze("depth", drop=True).to_numpy().astype("float32")
                            if "depth" in ds["zos"].dims else ds["zos"].to_numpy().astype("float32"),
                            time=ds["time"].to_numpy().astype("datetime64[s]"), latitude=ds["latitude"].to_numpy(),
                            longitude=ds["longitude"].to_numpy())
        ds.close()
        n += 1
    f.unlink()
print(f"unpacked {n}")
