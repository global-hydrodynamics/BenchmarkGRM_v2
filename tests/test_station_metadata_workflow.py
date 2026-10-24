"""s12 metadata authority, optional catalogues and unchanged numeric evaluation."""
import csv
from datetime import datetime
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd
import pytest
import xarray as xr
from netCDF4 import Dataset

from scripts.convert import convert_grdc
from scripts.build_station_list import build_station_list
from scripts.common.schema import STATION_COLUMNS
from scripts.common.validation import validate
from metrics.scripts import calc_daily, metric_functions
from metrics.scripts import plot_hydrograph_pdf as hydrograph
from test_grdc import make_file
from test_matchup_extraction import make_inputs, extractor
from test_settings import sandbox, calls
from test_hydrograph_pdf import inputs


def write_catalogue(path, rows):
    fields=['station_id','latitude','longitude','area_km2','station_name','river_name','lat_GRDC','lon_GRDC','area_GRDC']
    with path.open('w',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader();writer.writerows(rows)


def test_existing_catalogue_or_optional_s11_same_ids_data_and_original_definitions(tmp_path):
    raw=tmp_path/'raw';raw.mkdir()
    make_file(raw/'002_Q_Day.Cmd.txt','002',[('2001-01-01','0'),('2001-01-03','10')])
    make_file(raw/'001_Q_Day.Cmd.txt','001',[('2001-01-01','2'),('2001-01-03','-1.5')])
    source=tmp_path/'existing.csv'
    rows=[dict(station_id=ident,latitude=10,longitude=20,area_km2=200,
               station_name='MERIT input',river_name='Input river',lat_GRDC=35.5,lon_GRDC=139.5,area_GRDC=12345)
          for ident in ['002','003','001']]
    write_catalogue(source,rows)
    prepared=tmp_path/'Station_List.csv'
    build_station_list(input_file=source,output_file=prepared,
                       columns={key:i+1 for i,key in enumerate(rows[0])},data_start_row=2)
    for name,catalogue in [('direct',source),('prepared',prepared)]:
        output=tmp_path/name
        with pytest.warns(UserWarning,match='003'):
            convert_grdc(raw,output,engine='scipy',station_list=catalogue)
        table=pd.read_csv(output/'stations.csv',dtype={'station_id':str})
        with xr.open_dataset(output/'discharge.nc',engine='scipy') as ds:
            assert table.station_id.tolist()==ds.station_id.values.tolist()==['002','003','001']
            validate(ds,table)
        assert float(table.iloc[0].latitude)==35.5  # s12 raw GRDC, not MERIT catalogue 10
        assert float(table.iloc[0].area_km2)==12345
        original=json.loads(table.iloc[0].input_station_metadata)
        assert float(original['latitude'])==10 and float(original['area_km2'])==200
        assert float(original['lat_GRDC'])==35.5 and float(original['area_GRDC'])==12345
        assert table.iloc[0].observation_metadata_source=='GRDC raw header'
        assert table.iloc[1].observation_metadata_source=='input station list; missing raw file'
    with xr.open_dataset(tmp_path/'direct/discharge.nc') as direct,xr.open_dataset(tmp_path/'prepared/discharge.nc') as built:
        direct.attrs.pop('created_at');built.attrs.pop('created_at');xr.testing.assert_identical(direct,built)
    first=pd.read_csv(tmp_path/'direct/stations.csv',dtype={'station_id':str})
    second=pd.read_csv(tmp_path/'prepared/stations.csv',dtype={'station_id':str})
    pd.testing.assert_frame_equal(first[STATION_COLUMNS],second[STATION_COLUMNS])
    # The converter contract rejects a CSV that has the same IDs but wrong order.
    with xr.open_dataset(tmp_path/'direct/discharge.nc') as ds:
        with pytest.raises(ValueError,match='same order'):validate(ds,first.iloc[::-1])


def test_s12_to_matchup_metrics_and_analysis_missing_raw_metadata_do_not_change_flows(tmp_path):
    kwargs,grid_values=make_inputs(tmp_path/'model')
    raw=tmp_path/'raw';raw.mkdir()
    make_file(raw/'001_Q_Day.Cmd.txt','001',[('2001-12-30','0'),('2001-12-31','5')])
    # Existing list used directly, without s11; station 002 has no raw/coordinate metadata.
    catalogue=tmp_path/'existing.csv';catalogue.write_text('station_id\n002\n001\n')
    processed=tmp_path/'processed'
    with pytest.warns(UserWarning,match='002'):
        convert_grdc(raw,processed,engine='scipy',station_list=catalogue)
    legacy=extractor.extract(**dict(kwargs,output_dir=tmp_path/'legacy-extraction'))
    with pytest.warns(UserWarning,match='Missing observation coordinates for 002'):
        output=extractor.extract(**dict(kwargs,station_list=processed/'stations.csv',output_dir=tmp_path/'standard-extraction'))
    with Dataset(legacy) as old,Dataset(output) as new:
        assert new['station_id'][:].tolist()==['002','001']
        np.testing.assert_equal(old['discharge'][:],new['discharge'][:])
        for name in ('ix1','iy1','ix2','iy2'):np.testing.assert_equal(old[name][:],new[name][:])
        assert np.isnan(new['latitude'][0])  # Never use allocation latitude -20 as a substitute.
        assert float(new['latitude'][1])==35.5
        assert new.observation_station_metadata_source.endswith('processed/stations.csv')
    rows=calc_daily.run(obs_file=processed/'discharge.nc',obs_stations_file=processed/'stations.csv',
                       matchup_file=output,output_dir=tmp_path/'metrics',dataset='synthetic',experiment='nat',
                       obs_product='TestGauge',start_date='2001-12-30',end_date='2001-12-31')
    assert [row['station_id'] for row in rows]==['002','001']
    assert rows[0]['n_valid_obs']==0 and rows[0]['n_valid_pairs']==0
    assert rows[1]['latitude']==35.5 and rows[1]['area_km2']==12345
    expected=metric_functions.calculate_metrics([0,5],grid_values[:,0,0]+grid_values[:,0,1]).values
    for key,value in expected.items():
        assert rows[1][key]==pytest.approx(value,nan_ok=True),key
    from analysis.scripts.select_stations import observation_rows
    selected,_=observation_rows(processed/'discharge.nc',processed/'stations.csv','2001-12-30','2001-12-31')
    assert [row['station_id'] for row in selected]==['002','001']
    assert [row['n_valid_obs'] for row in selected]==[0,2]
    with (output.parent/'TestGauge_station_summary.csv').open() as stream:summary=list(csv.DictReader(stream))
    assert float(summary[1]['latitude'])==35.5 and float(summary[1]['allocation_lat'])==20
    # A missing standardized metadata row is an explicit contract error, not a raw-list fallback.
    broken=tmp_path/'broken.csv';broken.write_text('station_id\n001\n')
    from metrics.scripts.align_timeseries import read_daily,add_station_metadata,evaluation_dates
    series=read_daily(processed/'discharge.nc','observation',evaluation_dates('2001-12-30','2001-12-31'))
    with pytest.raises(ValueError,match='IDs differ'):add_station_metadata(series,broken)


def test_hydrograph_id_list_cannot_fill_missing_standardized_metadata(inputs):
    # read_daily supplies coordinates/area for each actual observation; remove the area for 002.
    with Dataset(inputs['obs_file'],'a') as ds:
        values=ds['area_km2'][:];values[0]=np.nan;ds['area_km2'][:]=values
    inputs['station_list'].write_text('station_id,station_name,area_km2,latitude\n'
        '004,Invented catalogue label,999,80\n002,MERIT catalogue name,123456,90\n003,,888,80\n001,,777,80\n')
    with pytest.warns(UserWarning,match='daily date-label tolerance'):
        data=hydrograph.prepare(**inputs)
    assert list(data.stations)==['004','002','003','001']
    assert np.isnan(data.stations['002']['area_km2'])
    assert data.stations['002']['latitude']==0  # NetCDF standardized metadata, not plot-list 90.
    assert not data.stations['002'].get('station_name')
    assert data.stations['004']==dict(station_id='004',metadata_status='missing_observation_station')
    assert np.isnan(data.values[0,:,0]).all()  # Retain a diagnostic row rather than inventing observations.


@pytest.mark.parametrize('relative',[
    'matchup/s11-GRDC_dummy_extract.sh','matchup/t11-GRDC_2019_extract.sh',
    'metrics/s12-GRDC_dummy_improvement.sh','metrics/t12-GRDC_2019_improvement.sh',
    'metrics/s13-GRDC_dummy_hydrograph.sh','metrics/t13-GRDC_2019_hydrograph.sh',
])
def test_sample_and_production_downstream_need_only_s12_metadata(sandbox,relative):
    repo,env,_=sandbox
    for source in repo.glob('observation/*/*/*.csv'):source.unlink()
    env['BENCHMARK_MODEL_RECORD_END_DATE']='1990-12-31'
    result=subprocess.run(['/bin/bash',str(repo/relative)],cwd=repo.parent,env=env,text=True,capture_output=True)
    assert result.returncode==0,result.stdout+result.stderr
    argv=calls(env)
    assert argv
    for command in argv:
        path=command[command.index('--station-list')+1]
        assert path.endswith('/processed/stations.csv'),command
        if '--obs-stations-file' in command:
            assert path==command[command.index('--obs-stations-file')+1]


def test_production_converter_catalogue_and_metadata_overrides_stay_independent(sandbox):
    from test_settings import load
    repo,env,_=sandbox
    env.update(BENCHMARK_STATION_LIST='custom/input.csv',BENCHMARK_OBS_STATIONS_FILE='custom/processed/stations.csv')
    result=load(repo,env,body='echo RESULT="$STATION_LIST|$OBS_STATIONS_FILE"',stage='observation-convert')
    assert result.returncode==0,result.stderr
    assert f'RESULT={repo}/custom/input.csv|{repo}/custom/processed/stations.csv' in result.stdout
