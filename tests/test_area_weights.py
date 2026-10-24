"""Deterministic scientific checks of shared area-class weighting and workflows."""
import csv
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np
import pytest
from analysis.scripts import area_weights as aw, run_analysis as workflow
from analysis.scripts import score_table_summary as score, plot_metrics_cdf_pdf as cdf
from analysis.scripts import plot_metrics_by_area_pdf as area, plot_metrics_scatter_pdf as scatter, select_stations
from metrics.scripts import calc_improvement, calc_daily
from test_improvement import evaluation
from test_score_table_summary import inputs, table, cell
from test_metrics_by_area_pdf import area_inputs

ROOT=Path(__file__).resolve().parents[1]


def test_area_eligibility_boundaries_and_exclusions():
    values=['',float('nan'),float('inf'),0,-1,999,1000,10000,100000,1000000]
    selection={f'{i:03d}':dict(area_km2=value,area_merit_km2=99999) for i,value in enumerate(values)}
    context=aw.prepare(selection,list(selection))
    assert context['assignments']=={'006':'A1','007':'A2','008':'A3','009':'A4'}
    assert [r['included'] for r in context['nominal']]==[False]*6+[True]*4
    assert context['nominal'][5]['exclusion_reason']=='below_first_area_edge'
    assert all(r['exclusion_reason'] for r in context['nominal'][:6])
    assert context['nominal'][6]['station_id']=='006'
    for edges in ([],[0,1],[1,1],[2,1],[np.nan],[np.inf]):
        with pytest.raises(ValueError):aw.prepare(selection,list(selection),edges=edges)


def test_metric_specific_normalization_empty_classes_and_weights():
    ids=['001','002','003','004','005']
    classes=dict(zip(ids,['A1','A1','A2','A3','A4']))
    valid,w,diagnostic=aw.population(ids,[1,2,3,np.nan,np.inf],classes)
    np.testing.assert_array_equal(valid,[1,1,1,0,0])
    np.testing.assert_allclose(w,[.25,.25,.5,0,0])
    assert sum(w)==1
    assert [r['n_valid'] for r in diagnostic]==[2,1]
    assert [r['class_total_weight'] for r in diagnostic]==[.5,.5]
    valid,w,diagnostic=aw.population(ids,[np.nan]*5,classes)
    assert not valid.any() and not w.any() and diagnostic==[]
    assert aw.population([],[],classes)[2]==[]


def test_weighted_statistics_ties_right_continuity_and_lower_quantile():
    values=np.array([-1200,1,1,2,1e12]);weights=[.1,.2,.2,.2,.3]
    x,y=aw.weighted_ecdf(values,weights)
    np.testing.assert_array_equal(x,[-1200,1,2,1e12])
    np.testing.assert_allclose(y,[10,50,70,100])
    assert y[-1]==100
    assert aw.weighted_median(values,weights)==1
    assert aw.weighted_mean(values,weights)==pytest.approx(np.dot(values,weights))
    np.testing.assert_array_equal(aw.weighted_quantiles(values,weights,[0,.5,1]),[-1200,1,1e12])
    assert aw.weighted_median([0,10],[.5,.5])==0  # Not NumPy's interpolated 5.
    assert y[np.searchsorted(x,1,side='right')-1]==50
    assert aw.improvement_fractions([-2,0,3],[.2,.3,.5])==pytest.approx(dict(fraction_improved=.5,fraction_tied=.3,fraction_deteriorated=.2))
    assert np.isnan(aw.weighted_mean([],[])) and np.isnan(aw.weighted_median([],[]))
    assert aw.weighted_ecdf([],[])[0].size==0
    for w in ([0,1],[np.nan,1],[-1,1],[np.inf,1]):
        with pytest.raises(ValueError):aw.weighted_ecdf([1,2],w)
    with pytest.raises(ValueError):aw.weighted_mean([np.nan],[1])
    with pytest.raises(ValueError):aw.weighted_quantiles([1],[1],[-.1])


@pytest.mark.parametrize('mode',['all_common','pairwise','per_model'])
def test_stationwise_equations_then_weights_and_cdf_median_consistency(mode):
    ids=['001','002','003','004']
    tables={'nat':table(ids,[-2,.4,.8,1]),'lev':table(ids,[.5,.6,.7,1.2]),'new':table(ids,[.1,.3,np.nan,.7])}
    tables['new']['004']['status']='missing_model_station'
    context=dict(assignments=dict(zip(ids,['A1','A1','A2','A3'])))
    for aggregation in ('mean','median'):
        rows,sets=score.summarize(tables,ids,baseline='nat',comparisons=['lev','new'],
                                selection_mode=mode,weighting=context,aggregation=aggregation)
        chosen=sets['comparison']['lev']
        for panel,values in zip(('C1','C2','C3'),score.comparison_values('NS',
                [tables['nat'][i]['NS'] for i in chosen],[tables['lev'][i]['NS'] for i in chosen])):
            valid,w,_=aw.population(chosen,values,context['assignments'])
            expected=(aw.weighted_mean if aggregation=='mean' else aw.weighted_median)(values[valid],w[valid])
            assert cell(rows,panel)['aggregate_value']==pytest.approx(expected)
        chosen=sets['absolute']['nat'];values=np.array([tables['nat'][i]['NS'] for i in chosen])
        valid,w,_=aw.population(chosen,values,context['assignments'])
        x,y=aw.weighted_ecdf(values[valid],w[valid])
        if aggregation=='median':
            assert cell(rows,'absolute',experiment='nat')['aggregate_value']==x[np.searchsorted(y,50)]
    # The shared C3 function itself retains the full UNWEIGHTED baseline ranks.
    assert score.comparison_values('NS',[1,1,3,5],[1,2,3,6])[2].tolist()==[-12.5,0,25,50]


def weighted_options(area_inputs):
    opts=dict(area_inputs)
    opts.update(workflow='weighted',start_date=opts.pop('start'),end_date=opts.pop('end'),
                cdf_metrics=['kge','NS','Corr','RMSE_nor','pbias(max)','pbias(mean)'])
    return opts


def test_weighted_products_saved_imi_diagnostics_and_rollback(area_inputs,monkeypatch):
    opts=weighted_options(area_inputs)
    def forbidden(*a,**k):raise AssertionError('Must consume saved Metrics and IMI')
    monkeypatch.setattr(calc_improvement,'improvement',forbidden)
    monkeypatch.setattr(calc_daily,'run',forbidden)
    before={p:p.read_bytes() for p in [opts['selection_file'],opts['selection_summary']]}
    workflow.run(**opts)
    out=opts['output_dir']
    expected=['score_table_area_class_balanced_mean.csv','score_table_area_class_balanced_median.csv',
        'score_table_area_class_balanced_metadata.json','figure/score_table_area_class_balanced_mean.pdf',
        'figure/score_table_area_class_balanced_median.pdf','figure/metrics_cdf_area_class_balanced.pdf',
        'metrics_cdf_area_class_balanced_summary.csv','metrics_cdf_area_class_balanced_metadata.json',
        'area_class_weights.csv','area_class_weight_summary.csv']
    assert all((out/p).is_file() for p in expected)
    assert all(p.read_bytes()==data for p,data in before.items())
    effective=list(csv.DictReader((out/'area_class_weight_summary.csv').open()))
    assert {'score_table/absolute/mean','score_table/absolute/median','cdf/improvement/imi'} <= {r['statistic_or_panel'] for r in effective}
    for metric in ['NS','kge','pc_bias']:
        weighted=list(csv.DictReader((out/'score_table_area_class_balanced_median.csv').open()))
        cdf_rows=list(csv.DictReader((out/'metrics_cdf_area_class_balanced_summary.csv').open()))
        for name in ['nat','lev','new']:
            a=next(r for r in weighted if r['panel']=='absolute' and r['metric']==metric and r['experiment']==name)
            b=next(r for r in cdf_rows if r['page']=='absolute' and r['metric']==metric and r['experiment']==name)
            assert float(a['aggregate_value'])==float(b['p50'])
    meta=json.loads((out/'score_table_area_class_balanced_metadata.json').read_text())
    assert meta['c2_profile']=='paper_signed' and 'Unweighted baseline' in meta['c3_weighting']
    original={p:p.read_bytes() for p in out.rglob('*') if p.is_file()}
    with pytest.raises(FileExistsError):workflow.run(**opts)
    with monkeypatch.context() as patch:
        patch.setattr(cdf,'draw_pdf',lambda *a,**k:(_ for _ in ()).throw(OSError('CDF render failure')))
        with pytest.raises(OSError,match='CDF render failure'):workflow.run(**dict(opts,overwrite=True))
    assert all(p.read_bytes()==data for p,data in original.items())
    import map.scripts.calc_subbasin as publication
    replace=publication.os.replace;count=0
    def fail(a,b):
        nonlocal count
        if str(b).startswith(str(out)) and '.analysis-weighted-' not in str(b):
            count+=1
            if count==2:raise OSError('publication failure')
        return replace(a,b)
    with monkeypatch.context() as patch:
        patch.setattr(publication.os,'replace',fail)
        with pytest.raises(OSError,match='publication failure'):workflow.run(**dict(opts,overwrite=True))
    assert all(p.read_bytes()==data for p,data in original.items())
    assert not list(out.glob('.analysis-weighted*'))


def test_consolidated_steps_and_shared_configuration(area_inputs,monkeypatch):
    opts=weighted_options(area_inputs);opts['workflow']='unweighted'
    calls=[]
    for module,name in [(select_stations,'selection'),(score,'score'),(cdf,'cdf'),(scatter,'scatter'),(area,'area')]:
        monkeypatch.setattr(module,'run',lambda _name=name,**kw:calls.append((_name,kw)))
    # Saved selection is already supplied by the fixture, so selection stub can
    # leave it in place while verifying ordering and shared inputs.
    output=opts['output_dir'];output.mkdir()
    import shutil
    shutil.copyfile(opts.pop('selection_file'),output/'station_selection.csv')
    shutil.copyfile(opts.pop('selection_summary'),output/'station_selection_summary.json')
    workflow.run(**opts)
    assert [name for name,_ in calls]==['selection','score','cdf','scatter','area']
    assert calls[0][1]['start_date']=='2001-01-01'
    assert all(kw['selection_file']==output/'station_selection.csv' for _,kw in calls[1:])


@pytest.mark.parametrize('prefix,product,workflow_name',[('s','GRDC_dummy','unweighted'),('t','GRDC_2019','unweighted'),('s','GRDC_dummy','weighted'),('t','GRDC_2019','weighted')])
def test_four_entrypoints_bash32_and_paths(tmp_path,prefix,product,workflow_name):
    number='11' if workflow_name=='unweighted' else '12'
    source=ROOT/f'analysis/{prefix}{number}-{product}_{workflow_name}.sh'
    text=source.read_text()
    assert ('END_DATE="2020-12-31"' in text)==(prefix=='t')
    fake=tmp_path/'capture.py'
    fake.write_text('import json,sys\nfrom pathlib import Path\nPath('+repr(str(tmp_path/'args.json'))+').write_text(json.dumps(sys.argv[1:]))\n')
    text=text.replace('"${SCRIPT_DIR}/scripts/run_analysis.py"', '"'+str(fake)+'"')
    text=re.sub(r'^PYTHON=.*$', 'PYTHON="'+sys.executable+'"',text,flags=re.M)
    wrapper=tmp_path/'space repo'/'analysis'/source.name;wrapper.parent.mkdir(parents=True);wrapper.write_text(text)
    subprocess.run(['/bin/bash',str(wrapper)],cwd='/private/tmp',check=True)
    args=json.loads((tmp_path/'args.json').read_text())
    assert args[args.index('--workflow')+1]==workflow_name
    assert args[args.index('--baseline')+1]=='glb_15min_kine'
    assert args[args.index('--dataset')+1]==('test_cmf_v430_bin' if prefix=='t' else 'sample_cmf_v430')


def test_shared_area_sources_and_cross_experiment_consistency(tmp_path):
    from test_metrics_by_area_pdf import model_table
    selected=['001','002']
    selection={'001':{'area_km2':2000},'002':{'area_km2':''}}
    for experiment in ['b','c']:
        rows=model_table(selected,[20000,200000])
        for row in rows.values():
            row.update(matchup_dataset='synthetic',matchup_experiment=experiment)
        path=tmp_path/experiment/'GRDC_test_station_summary.csv';path.parent.mkdir()
        with path.open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows['001']));writer.writeheader();writer.writerows(rows.values())
    settings=dict(matchup_root=tmp_path,experiments=['b','c'],dataset='synthetic',obs_product='GRDC_test')
    observed=aw.prepare(selection,selected,source='grdc',**settings)
    assert observed['assignments']=={'001':'A1'} and not observed['inputs']
    model=aw.prepare(selection,selected,source='model',**settings)
    assert model['assignments']=={'001':'A2','002':'A3'}
    fallback=aw.prepare(selection,selected,source='grdc_with_model_fallback',**settings)
    assert fallback['assignments']=={'001':'A1','002':'A3'}
    assert [r['area_source'] for r in fallback['nominal']]==['grdc','model']
    path=tmp_path/'c/GRDC_test_station_summary.csv'
    path.write_text(path.read_text().replace('200000','300000'))
    with pytest.raises(ValueError,match='Inconsistent model area'):
        aw.prepare(selection,selected,source='model',**settings)


def test_unweighted_numerical_reference_and_metadata(area_inputs):
    opts=dict(area_inputs)
    for key in ('improvement_root','start','end','filter_mode'):opts.pop(key)
    rows,metadata=score.run(**opts)
    selected=score.read_selection(opts['selection_file'],opts['selection_summary'])[2]
    tables={n:cdf.read_metrics(opts['metrics_root']/n/'GRDC_test_daily_metrics.csv',n,'GRDC_test')[0] for n in ['nat','lev','new']}
    expected,_=score.summarize(tables,selected,baseline='nat',comparisons=['lev','new'])
    for got,want in zip(rows,expected):
        np.testing.assert_equal(got['aggregate_value'],want['aggregate_value'])
        assert got['n_stations']==want['n_stations']
    assert metadata['weighting_scheme']=='equal_station' and metadata['aggregation']=='unweighted_median'
    result=cdf.run(metrics_root=opts['metrics_root'],dataset='synthetic',obs_product='GRDC_test',baseline='nat',compare=['lev','new'],
        output_dir=opts['output_dir'],start_date='2001-01-01',end_date='2001-01-04',filter_mode='none',
        improvement_root=area_inputs['improvement_root'])
    assert result[1]['weighting_scheme']=='equal_station' and result[1]['aggregation']=='unweighted_ecdf'
    for row in result[0]:
        curve=result[1]['station_ids_per_curve'][f"{row['page']}/{row['metric']}/{row['experiment']}"]
        assert row['n']==len(curve)


def test_class_boundary_median_uses_accurate_tied_mass():
    counts=[874,458,96,14]  # Synthetic unequal class sizes; no dataset count assertion.
    values=np.repeat(np.arange(4),counts)
    ids=list(map(str,range(len(values))))
    _,weights,_=aw.population(ids,values,{ident:str(value) for ident,value in zip(ids,values)})
    x,y=aw.weighted_ecdf(values,weights)
    np.testing.assert_array_equal(y,[25,50,75,100])
    assert aw.weighted_median(values,weights)==1


def test_empty_weighted_population_retains_mask_and_writes_diagnostics(area_inputs):
    opts=weighted_options(area_inputs);opts['area_bins']=[1e12]
    workflow.run(**opts)
    out=opts['output_dir']
    rows=list(csv.DictReader((out/'score_table_area_class_balanced_mean.csv').open()))
    assert all(r['aggregate_value']=='' and r['n_stations']=='0' for r in rows)
    nominal=list(csv.DictReader((out/'area_class_weights.csv').open()))
    assert len(nominal)==3 and all(r['included']=='False' for r in nominal)
    effective=list(csv.DictReader((out/'area_class_weight_summary.csv').open()))
    assert effective and all(r['n_valid']=='0' and r['n_represented_classes']=='0' for r in effective)


@pytest.mark.parametrize('prefix,product',[('s','GRDC_dummy'),('t','GRDC_2019')])
def test_weighted_shell_entrypoints_generate_products(area_inputs,tmp_path,prefix,product):
    source=ROOT/f'analysis/{prefix}12-{product}_weighted.sh'
    text=source.read_text().replace('"${SCRIPT_DIR}/scripts/run_analysis.py"','"'+str(ROOT/'analysis/scripts/run_analysis.py')+'"')
    values=dict(DATASET='synthetic',OBS_PRODUCT='GRDC_test',BASELINE='nat',START_DATE='2001-01-01',END_DATE='2001-01-04',
        METRICS_ROOT=str(area_inputs['metrics_root']),IMPROVEMENT_ROOT=str(area_inputs['improvement_root']),
        STATION_SELECTION_FILE=str(area_inputs['selection_file']),STATION_SELECTION_SUMMARY=str(area_inputs['selection_summary']),
        OUTPUT_DIR=str(tmp_path/'CLI output'),PYTHON=sys.executable)
    for key,value in values.items():
        text=re.sub(r'^'+key+r'="[^"]*"',lambda m:key+'="'+value+'"',text,flags=re.M)
    text=re.sub(r'^COMPARISONS=.*$','COMPARISONS=("lev" "new")',text,flags=re.M)
    script=tmp_path/'space scripts'/'analysis'/source.name;script.parent.mkdir(parents=True);script.write_text(text)
    result=subprocess.run(['/bin/bash',str(script)],cwd='/private/tmp',capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    assert (tmp_path/'CLI output/figure/score_table_area_class_balanced_mean.pdf').is_file()
    assert (tmp_path/'CLI output/figure/score_table_area_class_balanced_median.pdf').is_file()
    assert (tmp_path/'CLI output/figure/metrics_cdf_area_class_balanced.pdf').is_file()
    assert (tmp_path/'CLI output/area_class_weight_summary.csv').is_file()
