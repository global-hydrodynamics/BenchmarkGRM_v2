"""Shared writer used by all product adapters."""
from pathlib import Path
import xarray as xr


def write_netcdf(ds: xr.Dataset, output: Path, engine: str = 'h5netcdf'):
    """h5netcdf (NetCDF4+compression) recommended; scipy fallback is NetCDF3."""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    encoding = {'discharge': {'_FillValue': 9.96921e36, 'dtype': 'float32'}}
    if engine != 'scipy':
        encoding['discharge'].update({'zlib': True, 'complevel': 4, 'chunksizes': (min(366, ds.sizes['time']), min(128, ds.sizes['station']))})
    ds.to_netcdf(output, engine=engine, encoding=encoding)
