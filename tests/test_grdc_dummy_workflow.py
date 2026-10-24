"""Focused selection/overwrite regression checks for the GRDC_dummy workflow."""
from pathlib import Path
import csv
import json
import shutil

import numpy as np
import pandas as pd
import pytest
import xarray as xr
from netCDF4 import Dataset

from scripts.convert import convert_grdc
from scripts.common import publication
from test_matchup_extraction import make_inputs, extractor, output_snapshot
from test_daily_metrics import inputs as metric_inputs, daily, writers, snapshots


def raw_station(path, ident, records):
    path.write_text(f'# GRDC-No.: {ident}\n# Station: Test {ident}\n# River: Synthetic\n'
                    '# Latitude (DD): 10\n# Longitude (DD): 20\n'
                    'YYYY-MM-DD;hh:mm; Value\n'+''.join(f'{day};--:--; {value}\n' for day,value in records),encoding='latin-1')


def test_selection_ignores_unrelated_files_and_retains_missing_requested_station(tmp_path):
    raw=tmp_path/'raw';raw.mkdir()
    raw_station(raw/'001_Q_Day.Cmd.txt','001',[('2001-01-01',0),('2001-01-03',-999),('2001-01-04',-1.5)])
    raw_station(raw/'002_Q_Day.Cmd.txt','002',[('1999-01-01',5),('1999-01-02',7)])
    (raw/'999_Q_Day.Cmd.txt').write_text('unrelated malformed file must never be read')
    selection=tmp_path/'selected.csv'
    selection.write_text('station_id,latitude,longitude,metadata_source\n002,10,20,raw header\n003,11,21,selection metadata\n001,10,20,raw header\n')
    before=snapshots(raw)
    with pytest.warns(UserWarning,match='003'):
        count,_=convert_grdc(raw,tmp_path/'processed',engine='scipy',station_list=selection)
    assert count==3
    with xr.open_dataset(tmp_path/'processed/discharge.nc',engine='scipy') as ds:
        assert ds.station_id.values.tolist()==['002','003','001']
        assert np.isnan(ds.discharge.values[:,1]).all()
        assert ds.discharge.sel(time='2001-01-01').values[2]==0
        assert ds.discharge.sel(time='2001-01-04').values[2]==-1.5
        assert json.loads(ds.missing_raw_station_ids)==['003']
    rows=pd.read_csv(tmp_path/'processed/stations.csv',dtype={'station_id':str}).set_index('station_id')
    assert rows.loc['003','qc_status']=='missing_raw_file' and rows.loc['003','n_observations']==0
    assert rows.loc['003','latitude']==11 and rows.loc['003','longitude']==21
    assert snapshots(raw)==before


@pytest.mark.parametrize('kind',['duplicate','wrong_header','missing_all','bad_id'])
def test_invalid_selection_or_no_source_axis_fails_before_publication(tmp_path,kind):
    raw=tmp_path/'raw';raw.mkdir();selection=tmp_path/'ids.txt'
    raw_station(raw/'001_Q_Day.Cmd.txt','001',[('2001-01-01',2)])
    selection.write_text({'duplicate':'001\n001\n','wrong_header':'002\n','missing_all':'003\n','bad_id':'1.0\n'}[kind])
    if kind=='wrong_header':shutil.copy2(raw/'001_Q_Day.Cmd.txt',raw/'002_Q_Day.Cmd.txt')
    with pytest.raises(ValueError):convert_grdc(raw,tmp_path/'out',engine='scipy',station_list=selection)
    assert not (tmp_path/'out/discharge.nc').exists()


def test_observation_overwrite_off_and_failure_preserve_previous_products(tmp_path,monkeypatch):
    raw=tmp_path/'raw';raw.mkdir();path=raw/'001_Q_Day.Cmd.txt'
    raw_station(path,'001',[('2001-01-01',2)])
    out=tmp_path/'out';convert_grdc(raw,out,engine='scipy')
    (out/'unrelated.txt').write_bytes(b'keep')
    before=snapshots(out)
    with pytest.raises(FileExistsError):convert_grdc(raw,out,engine='scipy',overwrite=False)
    assert snapshots(out)==before
    original=publication.os.link
    calls=[]
    def fail_once(source,target):
        if Path(target).name=='stations.csv' and not calls:
            calls.append(True);raise OSError('synthetic output failure')
        return original(source,target)
    monkeypatch.setattr(publication.os,'link',fail_once)
    with pytest.raises(OSError,match='synthetic'):convert_grdc(raw,out,engine='scipy',overwrite=True)
    assert snapshots(out)==before
    assert not list(out.glob('.convert*'))


def test_observation_successful_overwrite_changes_only_owned_files(tmp_path):
    raw=tmp_path/'raw';raw.mkdir();path=raw/'001_Q_Day.Cmd.txt'
    raw_station(path,'001',[('2001-01-01',2)])
    out=tmp_path/'out';convert_grdc(raw,out,engine='scipy')
    (out/'unrelated.csv').write_bytes(b'keep')
    raw_station(path,'001',[('2001-01-01',3)])
    before=path.read_bytes();convert_grdc(raw,out,engine='scipy',overwrite=True)
    with xr.open_dataset(out/'discharge.nc',engine='scipy') as ds:assert ds.discharge.values[0,0]==3
    assert path.read_bytes()==before and (out/'unrelated.csv').read_bytes()==b'keep'


def test_matchup_overwrite_removes_stale_text_and_preserves_other_product(tmp_path):
    kwargs,_=make_inputs(tmp_path)
    extractor.extract(**kwargs)
    kwargs['obs_product']='Other';extractor.extract(**kwargs)
    other={name:data for name,data in output_snapshot(kwargs['output_dir']).items() if name.startswith('Other')}
    kwargs.update(obs_product='TestGauge',overwrite=True,write_station_text=False)
    extractor.extract(**kwargs)
    assert not (kwargs['output_dir']/'TestGauge').exists()
    for name,data in other.items():assert (kwargs['output_dir']/name).read_bytes()==data
    kwargs['write_station_text']=True
    extractor.extract(**kwargs)
    (kwargs['output_dir']/'TestGauge/999.txt').write_text('stale generated station')
    extractor.extract(**kwargs)
    assert not (kwargs['output_dir']/'TestGauge/999.txt').exists()
    assert not list(kwargs['output_dir'].glob('.extract-*'))


def test_matchup_failed_overwrite_restores_every_previous_byte(tmp_path,monkeypatch):
    kwargs,_=make_inputs(tmp_path);extractor.extract(**kwargs)
    before=output_snapshot(kwargs['output_dir']);kwargs['overwrite']=True
    original=extractor.os.link;failed=[]
    def fail_once(source,target):
        if Path(target).suffix=='.nc' and not failed:
            failed.append(True);raise OSError('synthetic publication failure')
        return original(source,target)
    monkeypatch.setattr(extractor.os,'link',fail_once)
    with pytest.raises(OSError,match='synthetic'):extractor.extract(**kwargs)
    assert output_snapshot(kwargs['output_dir'])==before
    assert not list(kwargs['output_dir'].glob('.extract-*'))


def test_overwrite_refuses_foreign_artifact_inside_station_directory(tmp_path):
    kwargs,_=make_inputs(tmp_path);extractor.extract(**kwargs)
    (kwargs['output_dir']/'TestGauge/unrelated.csv').write_bytes(b'keep')
    before=output_snapshot(kwargs['output_dir']);kwargs['overwrite']=True
    with pytest.raises(ValueError,match='Non-station'):extractor.extract(**kwargs)
    assert output_snapshot(kwargs['output_dir'])==before


def test_metrics_overwrite_removes_stale_optional_matched_and_preserves_other_product(tmp_path):
    kwargs=metric_inputs(tmp_path);kwargs['write_matched_timeseries']=True
    daily.run(**kwargs)
    kwargs.update(obs_product='Other',write_matched_timeseries=False);daily.run(**kwargs)
    other={name:data for name,data in snapshots(kwargs['output_dir']).items() if name.startswith('Other')}
    kwargs.update(obs_product='GRDC_test',overwrite=True)
    daily.run(**kwargs)
    assert not writers.output_paths(kwargs['output_dir'],'GRDC_test')[2].exists()
    for name,data in other.items():assert (kwargs['output_dir']/name).read_bytes()==data
    assert not list(kwargs['output_dir'].glob('.metrics-*'))


def test_metrics_failed_overwrite_restores_previous_outputs(tmp_path,monkeypatch):
    kwargs=metric_inputs(tmp_path);daily.run(**kwargs)
    before=snapshots(kwargs['output_dir']);kwargs['overwrite']=True
    original=writers.os.link;failed=[]
    def fail_once(source,target):
        if str(target).endswith('_metrics.nc') and not failed:
            failed.append(True);raise OSError('synthetic metric publish failure')
        return original(source,target)
    monkeypatch.setattr(writers.os,'link',fail_once)
    with pytest.raises(OSError,match='synthetic'):daily.run(**kwargs)
    assert snapshots(kwargs['output_dir'])==before
    assert not list(kwargs['output_dir'].glob('.metrics-*'))
