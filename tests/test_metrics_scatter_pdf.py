"""Paired Metrics science and isolated publication/rendering checks."""
import csv
import json
from pathlib import Path
import subprocess
import sys

import matplotlib.pyplot as plt
import numpy as np
import pytest
from analysis.scripts import plot_metrics_scatter_pdf as scatter
from test_improvement import evaluation, edit_csv
from test_score_table_summary import inputs

ROOT = Path(__file__).resolve().parents[1]


def table(ids, values):
    return {i: dict(station_id=i, status='partial_metrics', **dict.fromkeys(scatter.DISPLAY_RULES, str(v)))
            for i,v in zip(ids,values)}


def summarize(tables, **options):
    kwargs=dict(baseline='b',compare=['c','d'],metrics=['NS'],mode='all_common')
    kwargs.update(options)
    return scatter.summarize(tables,['001','002','003'],**kwargs)


def test_aliases_registry_all_fourteen_and_no_imi():
    assert scatter.metric_list(['KGE','NSE','Corr','RMSE_nor','pbias(max)','pbias(mean)'])==list(scatter.DEFAULT_METRICS)
    assert len(scatter.metric_list(list(scatter.DISPLAY_RULES)))==14
    for values in ([],['Corr','correlation'],['wrong']):
        with pytest.raises(ValueError):scatter.metric_list(values)
    assert scatter.transformed('pc_bias',-2)==2  # no exp(-abs(x))
    assert scatter.transformed('NS',-3)==-3


def test_exact_ids_reordered_rows_and_median_of_pairs_not_medians():
    tables=dict(b=table(['001','002','003'],[0,.9,1]),c=table(['003','001','002'],[10,.5,.5]),
                d=table(['002','003','001'],[.9,1,0]))
    rows,points,sets=summarize(tables)
    row=rows[0]
    assert row['median_delta_improvement']==pytest.approx(.5)
    assert row['median_delta_improvement']!=row['median_comparison']-row['median_baseline']
    assert row['n_paired']==3 and row['n_improved']==2 and row['n_deteriorated']==1
    assert [r['station_id'] for r in points[:3]]==['001','002','003']
    assert points[2]['comparison_raw_value']==10
    assert sets['panels']['NS']['station_ids']['d']==['001','002','003']


@pytest.mark.parametrize('mode,counts',[('all_common',[1,1]),('pairwise',[3,1]),('per_model',[3,1])])
def test_matching_missing_rows_nan_and_per_metric_not_complete_case(mode,counts):
    data={name:table(['001','002','003'],[.1,.2,.3]) for name in ['b','c','d']}
    del data['d']['001'];data['d']['002']['NS']='nan'
    rows,_,sets=summarize(data,mode=mode,metrics=['NS','kge'])
    assert [r['n_paired'] for r in rows[:2]]==counts
    assert rows[2]['n_paired']==(2 if mode=='all_common' else 3)
    if mode=='all_common':assert sets['panels']['NS']['station_ids']=={'c':['003'],'d':['003']}
    # A distinct leading-zero ID is never matched by numeric normalization.
    data['d']['1']=data['d'].pop('003')
    rows,_,_=summarize(data)
    assert rows[0]['n_paired']==0


@pytest.mark.parametrize('metric,b,c,delta,raw,transform',[
    ('NS',-.9,-.2,.7,.7,'identity'),
    ('rmse_nor',2,1,1,-1,'identity'),
    ('pc_max',-2,1,1,3,'abs'),
    ('pc_bias',-2,-1,1,1,'abs'),
    ('bias',-5,3,2,8,'abs'),
    ('rmse',3,1,2,-2,'identity'),
])
def test_directions_abs_and_raw_deltas(metric,b,c,delta,raw,transform):
    data=dict(b=table(['001'],[b]),c=table(['001'],[c]),d=table(['001'],[b]))
    rows,points,_=summarize(data,metrics=[metric])
    assert points[0]['delta_improvement']==pytest.approx(delta)
    assert points[0]['raw_delta']==pytest.approx(raw)
    assert points[0]['baseline_raw_value']==b
    assert rows[0]['metric_transform']==transform and rows[0]['fraction_improved']==1
    assert rows[1]['n_tied']==1 and rows[1]['fraction_improved']==0


def test_ties_deterioration_denominator_and_no_score_filter():
    data=dict(b=table(['001','002','003'],[-1000,0,10]),c=table(['001','002','003'],[-999,0,9]),
              d=table(['001','002','003'],[-1000,0,10]))
    rows,_,_=summarize(data)
    r=rows[0]
    assert r['n_paired']==3
    assert (r['fraction_improved'],r['fraction_deteriorated'],r['fraction_tied'])==pytest.approx((1/3,1/3,1/3))


@pytest.mark.parametrize('axis_mode',['auto','fixed','percentile'])
def test_axis_modes_joint_limits_outlier_statistics_unchanged(axis_mode):
    data=dict(b=table(['001','002','003'],[-1e12,0,1]),c=table(['001','002','003'],[-1e11,.1,2]),d=table(['001','002','003'],[-1e10,.2,3]))
    rows,points,sets=summarize(data,axis_mode=axis_mode,ranges={'NS':(-1,1)},percentiles=(20,80))
    lo,hi=rows[0]['axis_min'],rows[0]['axis_max']
    assert lo<hi
    assert all(r['axis_min']==lo and r['axis_max']==hi for r in rows)
    assert rows[0]['n_improved']==3 and rows[0]['n_paired']==3
    if axis_mode=='auto':assert lo< -1e12 and hi>3 and rows[0]['n_outside_axis']==0
    else: assert rows[0]['n_outside_axis']>0
    assert sum(not r['within_plot_range'] for r in points[:3])==rows[0]['n_outside_axis']
    assert sets['panels']['NS']['axis_min']==lo


def test_constant_empty_fixed_missing_and_invalid_ranges():
    assert scatter.axis_limits([0,0])==(-.1,.1)
    assert scatter.axis_limits([])==(-1,1)
    for spec in ('1:1','1:0','nan:1','0:inf','bad'):
        with pytest.raises(ValueError):scatter.limits(spec)
    with pytest.raises(ValueError):scatter.fixed_ranges(['NS:0:1','NSE:0:2'])
    with pytest.raises(ValueError):scatter.axis_limits([1],mode='fixed')
    with pytest.raises(ValueError):scatter.axis_limits([1],mode='percentile',percentiles=(-1,101))
    data={name:table(['001'],[np.nan]) for name in ['b','c','d']}
    rows,points,_=summarize(data)
    assert not points and rows[0]['n_paired']==0 and np.isnan(rows[0]['fraction_improved'])


def options(inputs):
    return dict(**inputs,start='2001-01-01',end='2001-01-04',filter_mode='none')


def test_workflow_csv_hashes_exact_ids_pdf_page_and_equal_axes(inputs,monkeypatch):
    opts=options(inputs)
    # Reorder comparison rows without modifying numerical values.
    edit_csv(inputs['metrics_root']/'lev/GRDC_test_daily_metrics.csv',lambda r:list(reversed(r)))
    captured=[]
    original=plt.close
    def close(fig=None):
        if hasattr(fig,'axes'):captured.append(fig)
        original(fig)
    monkeypatch.setattr(plt,'close',close)
    paths=scatter.run(**opts)
    assert len(paths)==4
    metadata=json.loads(paths[2].read_text())
    assert metadata['n_observation_selected']==3 and len(metadata['inputs'])==8
    assert metadata['tie_policy'].startswith('Exact zero') and metadata['source_commit']
    for record in metadata['inputs']:
        source=Path(record['path']);source=source if source.is_absolute() else ROOT/source
        assert scatter.source_digest(source)==record['sha256']
    for ax in captured[-1].axes:
        assert ax.get_xlim()==ax.get_ylim() and ax.get_aspect()==1
    assert len(captured[-1].axes)==6
    assert 'Pages:           1' in subprocess.check_output(['pdfinfo',str(paths[3])],text=True)
    with paths[0].open() as f:rows=list(csv.DictReader(f))
    assert len(rows)==12
    with paths[1].open() as f:points=list(csv.DictReader(f))
    assert points and set(points[0])==set(scatter.STATION_FIELDS)
    before={p:p.read_bytes() for p in paths}
    with pytest.raises(FileExistsError):scatter.run(**opts)
    assert all(p.read_bytes()==before[p] for p in paths)
    scatter.run(**dict(opts,overwrite=True))


@pytest.mark.parametrize('key,value',[('start','2000-01-01'),('obs_product','wrong'),('max_missing_frac',.1),('filter_mode','missing_rate')])
def test_reject_stale_selection(inputs,key,value):
    opts=options(inputs);opts[key]=value
    with pytest.raises((ValueError,FileNotFoundError)):
        scatter.run(**opts)
    assert not inputs['output_dir'].exists()


def test_empty_pdf_and_atomic_failure_preserves_prior_outputs(inputs,monkeypatch):
    opts=options(inputs);opts.update(metrics=['NS'])
    for name in ('nat','lev','new'):
        edit_csv(inputs['metrics_root']/name/'GRDC_test_daily_metrics.csv',lambda rows:[dict(r,NS='nan') for r in rows])
    paths=scatter.run(**opts)
    with paths[1].open() as f:assert len(list(csv.DictReader(f)))==0
    before={p:p.read_bytes() for p in paths}
    def fail(*a,**kw):raise OSError('synthetic render failure')
    monkeypatch.setattr(scatter,'draw_pdf',fail)
    with pytest.raises(OSError,match='synthetic'):scatter.run(**dict(opts,overwrite=True))
    assert all(p.read_bytes()==before[p] for p in paths)
    assert not list(inputs['output_dir'].glob('.scatter*'))


@pytest.mark.parametrize('cwd_name',['root','unrelated'])
def test_wrapper_settings_paths_with_spaces(inputs,tmp_path,cwd_name):
    script=(ROOT/'analysis/s14-GRDC_dummy-metrics_scatter.sh').read_text()
    replacements={'DATASET="sample_cmf_v430"':'DATASET="synthetic"','OBS_PRODUCT="GRDC_dummy"':'OBS_PRODUCT="GRDC_test"',
        'BASELINE="glb_15min_kine"':'BASELINE="nat"','COMPARISONS=("glb_15min_full" "glb_15min_nofld")':'COMPARISONS=("lev" "new")',
        'START_DATE="1990-01-01"':'START_DATE="2001-01-01"','END_DATE="1990-12-31"':'END_DATE="2001-01-04"',
        'FILTER_MODE="missing_rate"':'FILTER_MODE="none"','PYTHON="python3"':f'PYTHON="{sys.executable}"',
        'STATION_SELECTION_FILE=""':f'STATION_SELECTION_FILE="{inputs["selection_file"]}"',
        'STATION_SELECTION_SUMMARY=""':f'STATION_SELECTION_SUMMARY="{inputs["selection_summary"]}"',
        'METRICS_ROOT=""':f'METRICS_ROOT="{inputs["metrics_root"]}"',
        'OUTPUT_DIR=""':f'OUTPUT_DIR="{tmp_path / "scatter output"}"','AXIS_RANGES=(':'AXIS_RANGES=('}
    for old,new in replacements.items():script=script.replace(old,new)
    if cwd_name=='unrelated':
        import re
        script=re.sub(r'^AXIS_RANGES=.*$', 'AXIS_RANGES=()', script, flags=re.M)
    # Keep script/repository location derivation intact using an isolated layout.
    base=tmp_path/'repo with spaces';analysis=base/'analysis';analysis.mkdir(parents=True)
    (analysis/'scripts').symlink_to(ROOT/'analysis/scripts',target_is_directory=True)
    wrapper=analysis/'scatter.sh';wrapper.write_text(script)
    subprocess.run(['bash',str(wrapper)],cwd=ROOT if cwd_name=='root' else tmp_path,check=True,capture_output=True,text=True)
    assert (tmp_path/'scatter output/figure/metrics_scatter.pdf').exists()


def test_auto_zoom_records_view_only_no_station_loss_and_stable_styles():
    ids=[f'{i:03d}' for i in range(10)]
    data=dict(b=table(ids,list(range(10))),c=table(ids,list(range(1,11))),d=table(ids,[-1e12,*range(1,10)]))
    rows,points,sets=scatter.summarize(data,ids,baseline='b',compare=['c','d'],metrics=['NS'])
    zoom=sets['panels']['NS']['zoom_view']
    assert zoom['percentiles']==[5,95] and zoom['n_outside_axis']['d']>0
    assert rows[1]['n_paired']==10 and rows[1]['n_outside_axis']==0 and len(points)==20
    assert scatter.style('glb_15min_full',1)[1]=='o'
    assert scatter.style('glb_15min_nofld',0)[1]=='^'


@pytest.mark.parametrize('axis_mode',['fixed','percentile'])
def test_render_other_axis_modes(inputs,axis_mode):
    opts=options(inputs)
    opts.update(axis_mode=axis_mode,metrics=['NS'],ranges={'NS':(-1,1)},percentiles=(10,90))
    paths=scatter.run(**opts)
    assert paths[3].read_bytes().startswith(b'%PDF')
    metadata=json.loads(paths[2].read_text())
    assert metadata['axis_configuration']['mode']==axis_mode
