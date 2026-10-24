"""Shared structural checks for daily discharge products."""
import numpy as np
import pandas as pd


def validate(ds, stations):
    if ds['discharge'].dims != ('time', 'station'):
        raise ValueError('discharge must have dimensions (time, station)')
    ids = [str(x) for x in ds['station_id'].values]
    if len(ids) != len(set(ids)) or ids != stations['station_id'].astype(str).tolist():
        raise ValueError('NetCDF and CSV station IDs must match uniquely and in the same order')
    if ds['discharge'].attrs.get('units') != 'm3 s-1':
        raise ValueError('Discharge units must be m3 s-1')
    if not bool((np.diff(ds['time'].values) > np.timedelta64(0, 'ns')).all()):
        raise ValueError('Time must be strictly increasing')
    for key, lo, hi in [('latitude', -90, 90), ('longitude', -180, 180)]:
        vals = ds[key].values
        if (np.isfinite(vals) & ((vals < lo) | (vals > hi))).any():
            raise ValueError(f'Invalid {key}')
    counts = np.isfinite(ds['discharge'].values).sum(axis=0)
    expected = stations.set_index('station_id').loc[ids, 'n_observations'].astype(int).to_numpy()
    if not np.array_equal(counts, expected):
        raise ValueError('CSV observation counts disagree with NetCDF')
    return True
