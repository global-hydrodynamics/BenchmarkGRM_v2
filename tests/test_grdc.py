from pathlib import Path
import numpy as np
import pandas as pd
import xarray as xr
import pytest

from scripts.converters.grdc import read_station
from scripts.convert import convert_grdc


def make_file(path, id, records):
    content = f'''# Title: GRDC STATION DATA FILE
# missing values are indicated by -999.000
# GRDC-No.: {id}
# River: TEST RIVER
# Station: TEST STATION
# Country: ZZ
# Latitude (DD): 35.5
# Longitude (DD): 139.5
# Catchment area (km²): 12345.0
# Altitude (m ASL): 20
# Next downstream station: -
# file generation date: 2020-01-01
# Last update: 2019-12-01
YYYY-MM-DD;hh:mm; Value
'''
    path.write_text(content + ''.join(f'{d};--:--; {q}\n' for d,q in records))


def test_convert_with_gaps_zeros_and_missing(tmp_path):
    raw = tmp_path/'raw'; raw.mkdir()
    make_file(raw/'0001_Q_Day.Cmd.txt', '0001', [('2001-01-01','0.0'),('2001-01-03','-999.000'),('2001-01-04','-1.5')])
    make_file(raw/'0002_Q_Day.Cmd.txt', '0002', [('2001-01-02','10.0'),('2001-01-04','20.0')])
    out = tmp_path/'out'
    assert convert_grdc(raw,out,engine='scipy') == (2,4)
    ds=xr.open_dataset(out/'discharge.nc',engine='scipy')
    csv=pd.read_csv(out/'stations.csv',dtype={'station_id':str})
    assert ds['station_id'].values.tolist()==['0001','0002']
    assert ds['discharge'].shape == (4,2)
    assert ds['discharge'].values[0,0] == 0
    assert np.isnan(ds['discharge'].values[1,0])
    assert np.isnan(ds['discharge'].values[2,0])
    assert ds['discharge'].values[3,0] == -1.5
    assert csv['n_observations'].tolist()==[2,2]
    assert csv['area_km2'].tolist()==[12345,12345]
    assert str(ds['time'].values[2])[:10]=='2001-01-03'


def test_duplicate_dates_rejected(tmp_path):
    path=tmp_path/'0001_Q_Day.Cmd.txt'
    make_file(path,'0001',[('2001-01-01','1'),('2001-01-01','2')])
    with pytest.raises(ValueError,match='duplicate date'):
        read_station(path)
