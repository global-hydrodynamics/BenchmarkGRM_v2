"""Focused STANDARD checks for model-independent observation availability selection."""
import csv
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import matplotlib.pyplot as plt
from netCDF4 import Dataset
import numpy as np
import pytest

from analysis.scripts import select_stations as select
from analysis.scripts import plot_station_selection as plot
from test_daily_metrics import write_daily
from test_subbasin import network, write_map
from map.scripts import calc_subbasin
from map.scripts.map_visualization import Background, project_background

ROOT = Path(__file__).resolve().parents[1]


def decision(valid, total=365, **options):
    return select.select_station(dict(n_expected=total, n_valid_obs=valid), **options)


def test_exact_threshold_and_zero_valid_days():
    assert decision(292)==(True,'included')
    assert decision(291)==(False,'excessive_missing_data')
    assert decision(0)==(False,'no_valid_observations')
    # Exact decimal boundary that binary subtraction can round above the threshold.
    assert decision(7,10,max_missing_rate=.3)==(True,'included')
    assert decision(9,10,max_missing_rate=.1)==(True,'included')


def test_min_years_and_none_modes():
    assert decision(731,1000,filter_mode='min_years')==(True,'included')
    assert decision(730,1000,filter_mode='min_years')==(False,'insufficient_observation_years')
    assert decision(146097,146098,filter_mode='min_years',min_valid_years=400)==(True,'included')
    assert decision(146096,146098,filter_mode='min_years',min_valid_years=400)[0] is False
    assert decision(0,filter_mode='none')==(True,'included')
    assert decision(0,max_missing_rate=1)==(True,'included')
    assert decision(0,filter_mode='min_years',min_valid_years=0)==(True,'included')


@pytest.mark.parametrize('options',[
    {'filter_mode':'kge'}, {'max_missing_rate':-.1}, {'max_missing_rate':1.01},
    {'max_missing_rate':np.nan}, {'max_missing_rate':np.inf},
    {'min_valid_years':-1}, {'min_valid_years':np.nan}, {'min_valid_years':np.inf},
])
def test_invalid_filter_parameters(options):
    with pytest.raises(ValueError):decision(300,**options)


@pytest.mark.parametrize('total,valid',[(0,0),(365,-1),(365,366),(365,292.5),(True,1)])
def test_invalid_counts(total,valid):
    with pytest.raises(ValueError):select.select_station(dict(n_expected=total,n_valid_obs=valid))


def test_inclusive_leap_year_sparse_dates_and_validity(tmp_path):
    dates=[datetime(1999,12,31),datetime(2000,1,1),datetime(2000,2,29),datetime(2000,12,31),datetime(2001,1,1)]
    obs=write_daily(tmp_path/'obs.nc',['0001','002'],dates,[[9,9],[0,-1],[2,1e9+1],[3,np.nan],[9,9]],observation=True)
    before=obs.read_bytes()
    rows,_=select.observation_rows(obs,None,'2000-01-01','2000-12-31')
    assert [r['station_id'] for r in rows]==['0001','002']
    assert [r['n_expected'] for r in rows]==[366,366]
    assert [r['n_valid_obs'] for r in rows]==[3,0]
    assert rows[0]['missing_rate_obs']==1-3/366
    assert obs.read_bytes()==before
    # A period outside the source time range has zero valid days, not zero expected days.
    rows,_=select.observation_rows(obs,None,'2002-01-01','2002-01-02')
    assert rows[0]['n_expected']==2 and rows[0]['n_valid_obs']==0
    with pytest.raises(ValueError):select.observation_rows(obs,None,'2001-12-31','2001-01-01')


def saved_file(path,rows,start='2001-01-01',end='2001-12-31'):
    fields=['station_id','n_expected','n_valid_obs','missing_rate_obs','start_date','end_date','status','n_valid_pairs','NS']
    with path.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        for row in reversed(rows):
            writer.writerow({key:row[key] for key in fields[:4]}|dict(start_date=start,end_date=end,
                status='missing_model_station',n_valid_pairs=0,NS=-999))
    return path


def test_saved_diagnostics_status_order_and_cross_experiment_agreement(tmp_path):
    rows=[dict(station_id='0001',n_expected=365,n_valid_obs=292,missing_rate_obs=1-292/365),
          dict(station_id='002',n_expected=365,n_valid_obs=0,missing_rate_obs=1.)]
    first=saved_file(tmp_path/'nat.csv',rows);second=saved_file(tmp_path/'lev.csv',rows)
    select.verify_saved_diagnostics([first,second],rows,'2001-01-01','2001-12-31')
    assert select.select_station(rows[0])==(True,'included')
    second.write_text(second.read_text().replace('365,292,','365,291,'))
    with pytest.raises(ValueError,match='Inconsistent observation counts'):
        select.verify_saved_diagnostics([first,second],rows,'2001-01-01','2001-12-31')
    with pytest.raises(ValueError,match='period'):
        select.verify_saved_diagnostics([first],rows,'2000-01-01','2000-12-31')


@pytest.fixture
def workflow(tmp_path):
    ids=['0001','002','003','004','005']
    dates=[datetime(2001,1,1)+timedelta(days=i) for i in range(365)]
    values=np.full((365,5),np.nan)
    for i,count in enumerate([292,291,0,365,300]):values[:count,i]=0 if i==0 else i
    obs=write_daily(tmp_path/'obs.nc',ids,dates,values,observation=True)
    with Dataset(obs,'a') as ds:
        ds['latitude'][:]=49.875;ds['longitude'][:]=np.arange(5)*.25+10.125
    map_dir=write_map(tmp_path/'map',*network());calc_subbasin.run(map_dir)
    return dict(obs_file=obs,stations_file=None,output_dir=tmp_path/'result',start_date='2001-01-01',
                end_date='2001-12-31',map_dir=map_dir,map_projection='platecarree')


def test_workflow_counts_pdf_and_safe_overwrite(workflow):
    obs=workflow['obs_file'];before=hashlib.sha256(obs.read_bytes()).hexdigest()
    rows,summary=select.run(**workflow)
    root=workflow['output_dir']
    assert b'\r' not in (root/'station_selection.csv').read_bytes()
    with (root/'station_selection.csv').open(newline='') as stream:table=list(csv.DictReader(stream))
    assert [r['station_id'] for r in table]==['0001','002','003','004','005']
    assert [r['selected'] for r in table]==['True','False','False','True','True']
    assert summary['counts']==dict(total=5,included=3,excluded=2,unmappable=0)
    assert summary==json.loads((root/'station_selection_summary.json').read_text())
    info=subprocess.check_output(['pdfinfo',str(root/'figure/station_selection.pdf')],text=True)
    assert re.search(r'Pages:\s+2',info)
    text=subprocess.check_output(['pdftotext',str(root/'figure/station_selection.pdf'),'-'],text=True)
    assert 'Included (3)' in text and 'Missing obs. (2)' in text and 'threshold 20%' in text
    hashes={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
    with pytest.raises(FileExistsError):select.run(**workflow,overwrite=False)
    assert hashes=={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in hashes}
    assert hashlib.sha256(obs.read_bytes()).hexdigest()==before
    assert not (root/'.station-selection.lock').exists()


def test_projected_positions_shared_extent_and_undefined_rate():
    rgba=np.full((4,8,4),255,dtype='uint8');rgba[1:3,1:7,:3]=150
    bg=Background(rgba,(-180,180,-90,90),np.array([[[-100,40],[-90,35]]]),(),rgba[...,0]<255)
    rows=[dict(station_id='001',latitude=40,longitude=-100,selected=True,missing_rate_obs=0.,exclusion_reason='included'),
          dict(station_id='002',latitude=-35,longitude=150,selected=False,missing_rate_obs=1.,exclusion_reason='no_valid_observations'),
          dict(station_id='003',latitude=35,longitude=140,selected=False,missing_rate_obs=np.nan,exclusion_reason='missing_observation_metadata')]
    view=project_background(bg,{r['station_id']:(r['longitude'],r['latitude']) for r in rows},'platecarree')
    summary=dict(observation_product='test',start_date='2001-01-01',end_date='2001-12-31',filter_mode='missing_rate',
                 max_missing_rate=.2,counts=dict(included=1,excluded=2),map=dict(river_min_uparea_km2=50000))
    figs=[plot.draw_page(rows,summary,view,i) for i in (1,2)]
    try:
        axes=[fig.axes[0] for fig in figs]
        assert axes[0].get_xlim()==axes[1].get_xlim()==view.extent[:2]
        assert axes[0].get_ylim()==axes[1].get_ylim()==view.extent[2:]
        np.testing.assert_allclose(axes[0].collections[1].get_offsets(),[[-100,40]])
        np.testing.assert_allclose(axes[1].collections[1].get_offsets(),[[-100,40],[150,-35]])
        np.testing.assert_allclose(axes[1].collections[2].get_offsets(),[[140,35]])
        assert axes[1].collections[1].norm.vmin==0 and axes[1].collections[1].norm.vmax==1
    finally:
        for fig in figs:plt.close(fig)


@pytest.mark.parametrize('cwd',['root','unrelated'])
def test_selection_cli_portability(workflow,tmp_path,cwd):
    # Selection remains a reusable Python CLI; the removed standalone shell
    # wrapper is now part of the consolidated unweighted workflow. Current
    # sample/production shell dispatch is covered by test_settings.
    output=tmp_path/'cli result'
    subprocess.run([sys.executable,str(ROOT/'analysis/scripts/select_stations.py'),
        '--obs-file',str(workflow['obs_file']), '--output-dir',str(output),
        '--start-date',workflow['start_date'], '--end-date',workflow['end_date'],
        '--vis-map-dir',str(workflow['map_dir']), '--map-projection','platecarree'],
        cwd=ROOT if cwd=='root' else tmp_path, check=True,capture_output=True,text=True)
    assert (output/'figure/station_selection.pdf').is_file()
    assert (output/'station_selection.csv').is_file()


def test_standalone_plot_csv_roundtrip_and_map_input_protection(workflow,tmp_path):
    select.run(**workflow)
    root=workflow['output_dir']
    args=['--selection-csv',str(root/'station_selection.csv'),
          '--summary-json',str(root/'station_selection_summary.json'),
          '--map-dir',str(workflow['map_dir'])]
    output=tmp_path/'redrawn.pdf'
    plot.main(args+['--output',str(output)])
    assert re.search(r'Pages:\s+2',subprocess.check_output(['pdfinfo',str(output)],text=True))
    source=workflow['map_dir']/'subbasin.bin';before=source.read_bytes()
    with pytest.raises(SystemExit):plot.main(args+['--output',str(source)])
    assert source.read_bytes()==before


def test_cli_default_period_matches_1990_sample(monkeypatch, tmp_path):
    captured = {}
    monkeypatch.setattr(select, 'run', lambda **kwargs: captured.update(kwargs))
    assert select.main(['--obs-file', str(tmp_path/'obs.nc'), '--output-dir', str(tmp_path/'out')]) == 0
    assert captured['start_date'] == '1990-01-01'
    assert captured['end_date'] == '1990-12-31'
