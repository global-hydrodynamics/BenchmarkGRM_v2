"""Numerical and synthetic integration checks for Metrics-based CDF analysis."""
import csv
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np
from netCDF4 import Dataset
import pytest
from analysis.scripts import plot_metrics_cdf_pdf as cdf
from metrics.scripts import calc_improvement
from test_improvement import evaluation, options, edit_csv

ROOT = Path(__file__).resolve().parents[1]


def test_exact_ecdf_finite_ties_and_empirical_denominator():
    x,y = cdf.ecdf([2,1,1,np.nan,np.inf,-np.inf])
    np.testing.assert_array_equal(x,[1,2])
    np.testing.assert_allclose(y,[200/3,100])
    np.testing.assert_array_equal(cdf.ecdf([7,7])[1],[100])
    assert not len(cdf.ecdf([np.nan])[0])
    np.testing.assert_array_equal(cdf.ecdf(np.ma.array([1,2],mask=[True,False]))[0],[2])
    with pytest.raises(ValueError):cdf.ecdf([[1,2]])


def test_quantiles_are_linear_all_finite_station_values_not_mean():
    result=cdf.percentiles([0,1,2,3,100,np.nan])
    np.testing.assert_allclose(result,[1.32,2.,2.72])
    assert result[1] != np.mean([0,1,2,3,100])
    assert np.isnan(cdf.percentiles([])).all()
    np.testing.assert_array_equal(cdf.percentiles([9]),[9,9,9])


def test_aliases_default_and_all_candidate_metrics():
    assert cdf.metric_list(['kge','NS','Corr','RMSE_nor','pbias(mean)'])==list(cdf.DEFAULT_METRICS)
    assert len(cdf.metric_list(list(cdf.LABELS.values())))==12
    with pytest.raises(ValueError):cdf.metric_list(['Corr','correlation'])
    with pytest.raises(ValueError):cdf.metric_list(['nonsense'])
    with pytest.raises(ValueError):cdf.metric_list([])


@pytest.mark.parametrize('spec', ['1:1','2:1','nan:1','0:inf','bad'])
def test_bad_ranges(spec):
    with pytest.raises(ValueError):cdf.limits(spec)


def test_fixed_and_auto_ranges_and_tail_counts_no_clipping():
    ranges=cdf.absolute_ranges(['NS:-.5:.5','Corr:auto'])
    assert ranges['NS']==(-.5,.5) and ranges['correlation'] is None
    assert cdf.curve_range([],None)==(-1,1)
    assert cdf.curve_range([0],None)==(-.1,.1)
    with pytest.raises(ValueError):cdf.absolute_ranges(['Corr:0:1','correlation:0:2'])
    curves={('absolute','NS','nat'):{'001':-10,'002':0,'003':10}}
    rows,_=cdf.statistics(curves,ranges,(-1,1),dict(availability_selected=['001','002','003'],absolute={'nat':['001','002','003']}),'all_common')
    row=rows[0]
    assert row['n']==3 and row['n_below_range']==row['n_above_range']==1
    assert row['median']==0 and row['p33']==pytest.approx(-3.4)
    x,y=cdf.ecdf(list(curves['absolute','NS','nat'].values()))
    assert y[np.searchsorted(x,0)]==pytest.approx(200/3)


def tables():
    return {name:{ident:dict(station_id=ident,n_expected='365',n_valid_obs=n,missing_rate_obs=str(1-int(n)/365),
                    status='partial_metrics' if ident=='002' else 'ok',kge=str(v),NS=str(v))
                  for ident,n,v in [('001','292',.2),('002','365',.4),('003','291',.6),('004','0',.8)]}
            for name in ('nat','lev','new')}


def test_metrics_based_filter_decimal_boundary_zero_no_observation_inputs():
    data=tables()
    sets=cdf.select_sets(data,'nat',['lev','new'],mode='all_common',filter_mode='missing_rate',max_missing_frac=.2,min_valid_years=2)
    assert sets['availability_selected']==['001','002']
    assert sets['absolute']['nat']==['001','002']
    assert sets['exclusion_reasons']=={'included':2,'excessive_missing_data':1,'no_valid_observations':1}
    for mode,years,expected in [('none',2,4),('min_years',0,4),('min_years',2,0)]:
        selected=cdf.select_sets(data,'nat',['lev','new'],mode='all_common',filter_mode=mode,max_missing_frac=.2,min_valid_years=years)
        assert len(selected['availability_selected'])==expected
    data['lev']['001']['n_valid_obs']='293'
    with pytest.raises(ValueError,match='Conflicting'):cdf.select_sets(data,'nat',['lev','new'],mode='all_common',filter_mode='none',max_missing_frac=.2,min_valid_years=0)


@pytest.mark.parametrize('mode,nat,lev,new', [('all_common',1,1,1),('pairwise',2,2,1),('per_model',2,2,1)])
def test_model_presence_sets(mode,nat,lev,new):
    data=tables();data['new']['001']['status']='missing_model_station'
    sets=cdf.select_sets(data,'nat',['lev','new'],mode=mode,filter_mode='missing_rate',max_missing_frac=.2,min_valid_years=2)
    assert [len(sets['absolute'][name]) for name in ('nat','lev','new')]==[nat,lev,new]
    assert sets['comparison']['new']==['002']
    # Status partial_metrics does not reject all that station's other metrics.
    assert '002' in sets['matched']['lev']


def test_finite_common_sets_are_per_metric_and_page_saved_imi_not_recalculated():
    data=tables();data['lev']['001']['NS']='nan'
    sets=cdf.select_sets(data,'nat',['lev','new'],mode='all_common',filter_mode='missing_rate',max_missing_frac=.2,min_valid_years=2)
    saved={name:{i:{'NS_imi':'0.99','NS_imi_status':'ok','kge_imi':'0.777','kge_imi_status':'ok'} for i in ['001','002']} for name in ('lev','new')}
    saved['new']['002']['kge_imi_status']='baseline_at_optimum'
    curves=cdf.distributions(data,saved,sets,['NS','kge'],'nat',['lev','new'],'all_common','imi')
    assert set(curves['absolute','NS','nat'])=={'002'}
    assert set(curves['absolute','kge','nat'])=={'001','002'}
    assert curves['improvement','kge','lev']=={'001':.777}
    assert curves['improvement','NS','lev']=={'001':.99,'002':.99}
    assert curves['absolute','NS','nat']!=curves['improvement','NS','lev']


def test_delta_is_original_compare_minus_baseline_not_transformed_or_error_abs():
    data=tables();data['nat']['001']['NS']='-.3';data['lev']['001']['NS']='.1'
    sets=cdf.select_sets(data,'nat',['lev'],mode='all_common',filter_mode='missing_rate',max_missing_frac=.2,min_valid_years=2)
    curves=cdf.distributions({n:data[n] for n in ('nat','lev')},{},sets,['NS'],'nat',['lev'],'all_common','delta')
    assert curves['improvement','NS','lev']['001']==pytest.approx(.4)


@pytest.fixture
def inputs(evaluation):
    settings=options(evaluation);settings['output_dir']=evaluation['root']/'comparison/GRDC_test_daily'
    calc_improvement.run(**settings)
    return dict(metrics_root=evaluation['root'],dataset='synthetic',obs_product='GRDC_test',baseline='nat',
        compare=['lev','new'],start_date='2001-01-01',end_date='2001-01-04',output_dir=evaluation['root']/'cdf')


def pdf_pages(path):
    text=subprocess.check_output(['pdfinfo',str(path)],text=True)
    return int(re.search(r'^Pages:\s+(\d+)',text,re.M).group(1))


def test_full_saved_workflow_id_join_two_pages_quantiles_provenance_and_protection(inputs,monkeypatch):
    original={p:p.read_bytes() for p in inputs['metrics_root'].glob('**/*') if p.is_file()}
    monkeypatch.setattr(calc_improvement,'run',lambda **kw:pytest.fail('Must read, not recompute IMI'))
    # Reorder saved IMI CSV only; exact IDs must match the NetCDF independently.
    path=inputs['metrics_root']/'comparison/GRDC_test_daily/lev_vs_nat.csv'
    edit_csv(path,lambda rows:list(reversed(rows)))
    original[path]=path.read_bytes()
    rows,meta=cdf.run(**inputs)
    assert len(rows)==25 and all(row['n']==2 for row in rows)
    assert meta['station_sets']['availability_selected']==['002','001']
    assert meta['station_ids_per_curve']['absolute/kge/nat']==['002','001']
    assert meta['improvement_definition']=='Read saved v2 s12 IMI (no recalculation)'
    assert len(meta['inputs'])==10
    out=inputs['output_dir']
    assert pdf_pages(out/'figure/metrics_cdf_unweighted.pdf')==2
    assert b'\r' not in (out/'metrics_cdf_unweighted_summary.csv').read_bytes()
    summary=list(csv.DictReader((out/'metrics_cdf_unweighted_summary.csv').open()))
    assert len(summary)==25 and summary[0]['baseline_experiment']=='nat'
    assert json.loads((out/'metrics_cdf_unweighted_metadata.json').read_text())['schema_version']==cdf.VERSION
    assert all(p.read_bytes()==content for p,content in original.items())
    before={p:p.read_bytes() for p in out.rglob('*') if p.is_file()}
    with pytest.raises(FileExistsError):cdf.run(**inputs)
    assert all(p.read_bytes()==content for p,content in before.items())
    cdf.run(**dict(inputs,overwrite=True))
    assert all(p.read_bytes()==content for p,content in original.items())


def test_delta_does_not_require_improvement_files(inputs):
    inputs['improvement_root']=inputs['metrics_root']/'does-not-exist'
    rows,meta=cdf.run(**dict(inputs,improvement_mode='delta',metrics=['pc_bias','NS']))
    assert len(rows)==10 and len(meta['inputs'])==6
    assert meta['improvement_mode']=='delta'
    assert pdf_pages(inputs['output_dir']/'figure/metrics_cdf_unweighted.pdf')==2


def test_empty_sets_and_all_optional_metrics(inputs):
    rows,meta=cdf.run(**dict(inputs,filter_mode='min_years',min_valid_years=2,metrics=list(cdf.LABELS),columns=3))
    assert all(row['n']==0 and np.isnan(row['median']) for row in rows)
    assert not meta['station_sets']['availability_selected']
    assert pdf_pages(inputs['output_dir']/'figure/metrics_cdf_unweighted.pdf')==2


@pytest.mark.parametrize('error', ('period','dataset','observation_counts','stale_imi','imi_csv_values','imi_ids','duplicate'))
def test_invalid_inputs_fail_before_outputs(inputs,error):
    root=inputs['metrics_root'];m=root/'lev/GRDC_test_daily_metrics.csv';i=root/'comparison/GRDC_test_daily/lev_vs_nat.csv'
    if error=='period':inputs['start_date']='2000-01-01'
    elif error=='dataset':inputs['dataset']='wrong'
    elif error=='observation_counts':edit_csv(m,lambda rows:[dict(r,n_valid_obs='1') for r in rows])
    elif error=='stale_imi':
        with Dataset(i.with_suffix('.nc'),'a') as ds:ds.baseline_csv_sha256='wrong'
    elif error=='imi_csv_values':edit_csv(i,lambda rows:[dict(r,kge_imi='.123456') for r in rows])
    elif error=='imi_ids':edit_csv(i,lambda rows:rows[:-1])
    elif error=='duplicate':edit_csv(m,lambda rows:rows+[rows[0]])
    with pytest.raises((ValueError,KeyError)):cdf.run(**inputs)
    assert not inputs['output_dir'].exists()


def test_publication_failure_rollback(inputs,monkeypatch):
    cdf.run(**inputs)
    before={p:p.read_bytes() for p in inputs['output_dir'].rglob('*') if p.is_file()}
    from map.scripts import calc_subbasin
    original=calc_subbasin.os.replace
    def fail(source,target):
        if str(source).endswith('metrics_cdf_unweighted_summary.csv'):raise OSError('Injected CDF failure')
        return original(source,target)
    monkeypatch.setattr(calc_subbasin.os,'replace',fail)
    with pytest.raises(OSError,match='Injected'):cdf.run(**dict(inputs,overwrite=True))
    assert all(p.read_bytes()==content for p,content in before.items())
    assert not (inputs['output_dir']/'.metrics-cdf.lock').exists()


@pytest.mark.parametrize('unrelated,empty_ranges', [(False,False),(True,True)])
def test_wrapper_portability_and_empty_range_array_bash32(inputs,tmp_path,unrelated,empty_ranges):
    text=(ROOT/'analysis/s13-GRDC_dummy-metrics_cdf.sh').read_text()
    for key,value in dict(DATASET='synthetic',OBS_PRODUCT='GRDC_test',PYTHON=sys.executable,BASELINE_EXPERIMENT='nat',
        START_DATE='2001-01-01',END_DATE='2001-01-04',METRICS_ROOT=str(inputs['metrics_root']),OUTPUT_DIR=str(tmp_path/'cdf output')).items():
        text=re.sub(r'^'+key+'="[^"]*"',lambda m:key+'="'+value+'"',text,flags=re.M)
    text,count=re.subn(r'^COMPARE_EXPERIMENTS=.*$', 'COMPARE_EXPERIMENTS=("lev" "new")', text, count=1, flags=re.M)
    assert count == 1
    if empty_ranges:text=re.sub(r'^X_RANGES=.*$', 'X_RANGES=()',text,flags=re.M)
    with tempfile.NamedTemporaryFile(mode='w',dir=ROOT/'analysis',prefix='.cdf-test-',suffix='.sh',delete=False) as stream:
        stream.write(text);path=Path(stream.name)
    try:
        subprocess.run(['/bin/bash',str(path)],cwd=tmp_path if unrelated else ROOT,check=True,capture_output=True,text=True)
        assert pdf_pages(tmp_path/'cdf output/figure/metrics_cdf_unweighted.pdf')==2
    finally:path.unlink()


def test_cli_default_period_matches_1990_sample(monkeypatch, tmp_path):
    captured = {}
    monkeypatch.setattr(cdf, 'run', lambda **kwargs: captured.update(kwargs))
    assert cdf.main(['--metrics-root', str(tmp_path/'metrics'), '--output-dir', str(tmp_path/'out'),
                     '--dataset', 'sample_cmf_v430', '--obs-product', 'GRDC_dummy',
                     '--baseline', 'glb_15min_kine', '--compare', 'glb_15min_full', 'glb_15min_nofld']) == 0
    assert captured['start_date'] == '1990-01-01'
    assert captured['end_date'] == '1990-12-31'
    assert captured['compare'] == ['glb_15min_full', 'glb_15min_nofld']
