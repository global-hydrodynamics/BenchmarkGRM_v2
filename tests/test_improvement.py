"""Scientific and integration checks independent of Legacy plotting dependencies."""
import ast
import csv
from datetime import datetime,timedelta
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from netCDF4 import Dataset
import pytest
from metrics.scripts import improvement_functions as science
from metrics.scripts import calc_improvement as calc
from metrics.scripts import calc_daily as daily
from test_daily_metrics import write_daily


@pytest.mark.parametrize('baseline,compare,expected',[(.8,.9,.5),(0.,.1,.1),(.4,.4,0.),(.8,.6,-1.),(.9,-.5,-14.),(-2.,1.,1.)])
def test_equation_and_no_clipping(baseline,compare,expected):
    result=science.improvement('NS',baseline,compare)
    assert result['imi']==pytest.approx(expected)
    assert result['delta']==pytest.approx(compare-baseline)


@pytest.mark.parametrize('name',list(science.REGISTRY))
def test_registry_transforms_all_fourteen_metrics(name):
    assert len(science.REGISTRY)==14
    rule=science.REGISTRY[name]
    value=-.5 if name!='rmse_nor' else .5
    result=science.improvement(name,value,.2)
    if name in ('bias','rmse'):
        assert not rule.supported and np.isnan(result['imi'])
        assert result['baseline']==value and result['compare']==.2
        assert result['imi_status']=='unsupported_dimensional_metric'
    elif name in ('pc_max','pc_min','pc_amplitude','pc_bias','rmse_nor','rv'):
        assert result['score_baseline']==pytest.approx(np.exp(-.5))
        assert result['score_compare']==pytest.approx(np.exp(-.2))
        assert result['imi']==pytest.approx((np.exp(-.2)-np.exp(-.5))/(1-np.exp(-.5)))
    else:
        assert result['score_baseline']==value  # negative efficiencies must not be absolutized
        assert result['imi']==pytest.approx((.2-value)/(1-value))


@pytest.mark.parametrize('name,baseline,compare,status',[
    ('NS',1.,.9,'baseline_at_optimum'),('NS',1.-1e-14,.9,'baseline_at_optimum'),
    ('pc_bias',0.,.1,'baseline_at_optimum'),('NS',np.nan,.1,'baseline_metric_unavailable'),
    ('NS',.2,np.nan,'comparison_metric_unavailable'),('rmse_nor',-.2,.1,'transformation_undefined')])
def test_undefined_is_nan(name,baseline,compare,status):
    result=science.improvement(name,baseline,compare)
    assert np.isnan(result['imi']) and result['imi_status']==status


@pytest.fixture
def evaluation(tmp_path):
    dates=[datetime(2001,1,1)+timedelta(days=i) for i in range(4)]
    obs=write_daily(tmp_path/'obs.nc',['002','001','003'],dates,
                    [[2,1,np.nan],[4,3,np.nan],[8,5,np.nan],[6,7,np.nan]],observation=True)
    models=[];metrics=[]
    for experiment,increment in [('nat',0),('lev',1),('new',2)]:
        model=write_daily(tmp_path/f'{experiment}.nc',['001','002'],[d+timedelta(days=1) for d in dates],
                          [[1+increment,3+increment],[2+increment,4+increment],[6+increment,7+increment],[8+increment,5+increment]],experiment=experiment)
        daily.run(obs_file=obs,matchup_file=model,output_dir=tmp_path/experiment,dataset='synthetic',experiment=experiment,
                  obs_product='GRDC_test',start_date='2001-01-01',end_date='2001-01-04')
        models.append(model);metrics.append(tmp_path/experiment/'GRDC_test_daily_metrics.csv')
    selection=tmp_path/'selection.csv';selection.write_text('station_id\n002\n001\n003\n')
    stations=tmp_path/'stations.csv';stations.write_text('station_id\n002\n001\n003\n')
    return dict(models=models,metrics=metrics,selection=selection,stations=stations,obs=obs,root=tmp_path)


def options(evaluation):
    return dict(baseline_file=evaluation['metrics'][0],compare_files=evaluation['metrics'][1:],baseline='nat',
                compare=['lev','new'],obs_product='GRDC_test',output_dir=evaluation['root']/'comparison',
                station_list=evaluation['selection'],overwrite=True)


def edit_csv(path,transform):
    with path.open() as stream:
        reader=csv.DictReader(stream);fields=reader.fieldnames;rows=list(reader)
    rows=transform(rows)
    with path.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,lineterminator='\n');writer.writeheader();writer.writerows(rows)


def test_exact_id_join_missing_station_multiple_outputs_and_equivalence(evaluation):
    edit_csv(evaluation['metrics'][1],lambda rows: [row for row in rows[::-1] if row['station_id']!='001'])
    before={path:path.read_bytes() for path in evaluation['metrics']}
    outputs=calc.run(**options(evaluation));assert len(outputs)==2
    with outputs[0][0].open() as stream: rows=list(csv.DictReader(stream))
    assert [r['station_id'] for r in rows]==['002','001','003']
    assert rows[1]['status_compare']=='missing_comparison_station' and np.isnan(float(rows[1]['NS_imi']))
    assert 'sample_dates_unverified' in rows[0]['comparison_validity']
    for csv_path,nc_path in outputs:
        with csv_path.open() as stream: table=list(csv.DictReader(stream))
        with Dataset(nc_path) as ds:
            assert ds['station_id'][:].tolist()==['002','001','003']
            assert ds.sample_dates_verified=='false'
            for key in table[0]:
                values=ds[key][:]
                if values.dtype.kind in 'OUS':assert list(values)==[row[key] for row in table]
                else:np.testing.assert_allclose(np.ma.asarray(values).filled(np.nan),[float(row[key]) if row[key] else np.nan for row in table],equal_nan=True)
    assert all(path.read_bytes()==data for path,data in before.items())
    other=outputs[1][0].read_bytes();single=options(evaluation);single.update(compare=['lev'],compare_files=[evaluation['metrics'][1]])
    calc.run(**single);assert outputs[1][0].read_bytes()==other
    with pytest.raises(FileExistsError):calc.run(**dict(single,overwrite=False))


def test_different_counts_warn_equal_counts_not_identical_dates(evaluation):
    edit_csv(evaluation['metrics'][1],lambda rows:[dict(row,n_valid_pairs='2') if row['station_id']=='002' else row for row in rows])
    with pytest.warns(UserWarning,match='different valid-pair counts'):outputs=calc.run(**options(evaluation))
    rows=calc.read_rows(outputs[0][0]);assert rows['002']['comparison_validity']=='pair_counts_differ;sample_dates_unverified'
    assert rows['001']['comparison_validity']=='pair_counts_equal;sample_dates_unverified'


@pytest.mark.parametrize('change',['period','product','variable','definition','units'])
def test_incompatible_evaluations_rejected(evaluation,change):
    with Dataset(evaluation['metrics'][1].with_suffix('.nc'),'a') as ds:
        if change=='units':ds['bias'].units='kg'
        else:ds.setncattr({'period':'start_date','product':'observation_product','variable':'variable','definition':'metric_definition_version'}[change],
                         '2000-01-01' if change=='period' else 'incompatible')
    with pytest.raises(ValueError,match='[Ii]ncompatible|mismatch'):calc.run(**options(evaluation))
    assert not list(evaluation['root'].glob('comparison/*.csv'))


@pytest.mark.parametrize('compare',[[],['nat'],['lev','lev'],['../lev']])
def test_invalid_experiments(compare):
    with pytest.raises(ValueError):calc.validate_experiments('nat',compare)


def test_failed_pair_publication_restores_outputs(evaluation,monkeypatch):
    args=options(evaluation);outputs=calc.run(**args)
    before={p:p.read_bytes() for pair in outputs for p in pair}
    original=calc.os.link
    def fail(source,target):
        if str(target).endswith('.nc'):raise OSError('synthetic publish failure')
        return original(source,target)
    monkeypatch.setattr(calc.os,'link',fail)
    with pytest.raises(OSError,match='synthetic publish'):calc.run(**args)
    assert all(p.read_bytes()==content for p,content in before.items())
    assert not list(args['output_dir'].glob('.metrics-*'))


def test_legacy_get_imi_independent_reference():
    source=Path(__file__).parents[1]/'legacy/bench_v1/src/modules/visual.py'
    text=source.read_text();start=text.index('def get_imi(');end=text.index('\ndef check_novalue',start)
    node=ast.parse(text[start:end]).body[0]
    namespace={'np':np};exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),namespace)
    baseline=np.array([.1,.5,-1.]);compare=np.array([.2,.7,-2.])
    expected=namespace['get_imi'](baseline,compare,1)
    np.testing.assert_allclose([science.improvement('NS',b,c)['imi'] for b,c in zip(baseline,compare)],expected,rtol=1e-6)


@pytest.mark.parametrize('case',['duplicate_csv','manifest_mismatch','missing_metadata'])
def test_manifest_and_csv_metadata_validation(evaluation,case):
    if case=='duplicate_csv':edit_csv(evaluation['metrics'][1],lambda rows:rows+[rows[0]])
    elif case=='manifest_mismatch':evaluation['selection'].write_text('station_id\n002\n001\n')
    else:evaluation['metrics'][1].with_suffix('.nc').unlink()
    with pytest.raises((ValueError,FileNotFoundError)):calc.run(**options(evaluation))


def test_s12_wrapper_multiple_compares_portable(evaluation,tmp_path):
    root=tmp_path/'portable repo';module=root/'metrics';module.mkdir(parents=True)
    source=Path(__file__).parents[1]/'metrics'
    shutil.copytree(source/'scripts',module/'scripts',ignore=shutil.ignore_patterns('__pycache__'))
    script=(source/'s12-GRDC_dummy_improvement.sh').read_text()
    mapping={'BASELINE':'nat','COMPARE':'lev new','OBS_PRODUCT':'GRDC_test','PYTHON':sys.executable,
             'METRICS_ROOT':evaluation['root'],'STATION_LIST':evaluation['selection'],'OUTPUT_DIR':root/'out with spaces'}
    import re
    for key,value in mapping.items():script=re.sub(rf'^{key}=.*$',f'{key}="{value}"',script,flags=re.MULTILINE)
    wrapper=module/'s12-GRDC_dummy_improvement.sh';wrapper.write_text(script)
    done=subprocess.run(['bash',str(wrapper)],cwd=tmp_path,capture_output=True,text=True)
    assert done.returncode==0,done.stderr
    assert (root/'out with spaces/lev_vs_nat.csv').is_file()
    assert (root/'out with spaces/new_vs_nat.nc').is_file()
