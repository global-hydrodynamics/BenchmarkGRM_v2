"""Area classification, saved-IMI science and isolated plotting/publication checks."""
import csv
import json
from pathlib import Path
import re
import subprocess
import sys

import matplotlib.pyplot as plt
from matplotlib.cbook import boxplot_stats
import numpy as np
from netCDF4 import Dataset
import pytest

from analysis.scripts import plot_metrics_by_area_pdf as area
from metrics.scripts import calc_improvement
from test_improvement import evaluation, options as imi_options, edit_csv
from test_score_table_summary import inputs

ROOT=Path(__file__).resolve().parents[1]


def selection(ids,values):
    return {i:dict(station_id=i,station_name='Test '+i,area_km2=str(v)) for i,v in zip(ids,values)}


def model_table(ids,values):
    return {i:dict(station_id=i,matchup_station_id=i,matchup_status='extracted',allocation_ID=i,
        allocation_ix1='1',allocation_iy1='2',allocation_ix2='-9999',allocation_iy2='-9999',
        matchup_map='synthetic',allocation_area_CaMa=str(v)) for i,v in zip(ids,values)}


def test_fixed_edges_half_open_and_open_final_bin():
    ids=['000','001','002','003','004','005','006']
    rows=selection(ids,[999,1000,9999,10000,100000,1000000,1e8])
    resolved,invalid=area.resolve_areas(rows,ids)
    bins,assignment,outside=area.define_bins(resolved)
    assert not invalid and outside=={'000':'below_first_area_edge'}
    assert [assignment[i] for i in ids[1:]]==['bin_1','bin_1','bin_2','bin_3','bin_4','bin_4']
    assert bins[-1]['area_max_km2'] is None
    assert sum(len(b['station_ids']) for b in bins)==6


@pytest.mark.parametrize('bad',[None,'',0,-1,np.nan,np.inf,'not a number'])
def test_invalid_grdc_never_implicitly_substituted(bad):
    s=selection(['001'],[bad]);model={'b':model_table(['001'],[5000])}
    resolved,excluded=area.resolve_areas(s,['001'],'grdc',model)
    assert not resolved and excluded=={'001':'invalid_grdc_area'}
    resolved,excluded=area.resolve_areas(s,['001'],'grdc_with_model_fallback',model)
    assert resolved['001']==dict(area_km2=5000,area_source='model') and not excluded


def test_area_modes_exact_ids_consistency_and_no_unneeded_fallback():
    ids=['001','1'];s=selection(ids,[2000,0])
    models={n:model_table(list(reversed(ids)),[5000,4000]) for n in ['b','c','d']}
    resolved,_=area.resolve_areas(s,ids,'grdc_with_model_fallback',models)
    assert resolved['001']['area_km2']==2000 and resolved['1']['area_km2']==5000
    resolved,_=area.resolve_areas(s,ids,'model',models)
    assert resolved['001']['area_km2']==4000  # exact join, not row position
    models['c']['001']['allocation_ix1']='2'
    with pytest.raises(ValueError,match='Inconsistent'):area.resolve_areas(s,ids,'model',models)
    # A valid observed area does not trigger a model lookup or consistency demand.
    assert area.resolve_areas(s,['001'],'grdc_with_model_fallback',models)[0]['001']['area_source']=='grdc'


def test_model_area_missing_invalid_or_conflicting():
    s=selection(['001'],[0]);models={n:model_table(['001'],[10]) for n in ['b','c']}
    models['c']['001']['allocation_area_CaMa']='11'
    with pytest.raises(ValueError,match='Inconsistent model area'):area.resolve_areas(s,['001'],'model',models)
    models['c']['001']['allocation_area_CaMa']='-1'
    assert area.resolve_areas(s,['001'],'model',models)[1]['001']=='invalid_model_area'
    models['c'].clear()
    assert area.resolve_areas(s,['001'],'model',models)[1]['001']=='model_allocation_unavailable'
    with pytest.raises(ValueError,match='requires'):area.resolve_areas(s,['001'],'model')


def test_quantile_bins_ties_and_empty_inventory():
    rows={str(i):dict(area_km2=float(i+1),area_source='grdc') for i in range(8)}
    bins,_,outside=area.define_bins(rows,mode='quantile')
    assert [len(g['station_ids']) for g in bins]==[2,2,2,2] and not outside
    tied={str(i):dict(area_km2=5.,area_source='grdc') for i in range(8)}
    bins,_,_=area.define_bins(tied,mode='quantile')
    assert len(bins)==1 and len(bins[0]['station_ids'])==8
    assert area.define_bins({},mode='quantile')[0]==[]


@pytest.mark.parametrize('edges',[[1000,1000],[1000,0],[np.nan],[np.inf],[-1],[]])
def test_bad_edges(edges):
    with pytest.raises(ValueError):area.define_bins({},edges=edges)


def test_quartiles_whiskers_outliers_reference_and_empty_small_samples():
    scores=[0,1,2,3,100,np.nan]
    result=area.box_statistics(scores);reference=boxplot_stats(scores[:-1])[0]
    for field,key in [('p25','q1'),('median','med'),('p75','q3'),('whisker_low','whislo'),('whisker_high','whishi')]:
        assert result[field]==reference[key]
    assert result['mean']==pytest.approx(21.2) and result['n_outliers']==1
    assert area.box_statistics([1])['median']==1
    assert area.box_statistics([1,2])['p25']==1.25
    assert area.box_statistics([])['n_valid']==0
    assert np.isnan(area.box_statistics([np.nan])['median'])


def tables():
    return {name:{i:dict(status='partial_metrics',NS=str(v),pc_bias=str(-v),kge=str(v))
                  for i,v in zip(['001','002','003'],[.1,.2,.3])} for name in ['b','c','d']}


def saved_tables():
    return {name:{i:dict(NS_imi=str(v),NS_imi_status='ok',pc_bias_imi=str(v),pc_bias_imi_status='ok',
                        kge_imi=str(v),kge_imi_status='ok')
                  for i,v in zip(['001','002','003'],[-.7,0,.9])} for name in ['c','d']}


def summarize(data,saved,mode='all_common'):
    ids=['001','002','003'];s=selection(ids,[1000,10000,1000000]);areas,_=area.resolve_areas(s,ids)
    bins,assignments,_=area.define_bins(areas)
    return area.summarize(data,saved,s,ids,areas,bins,assignments,baseline='b',compare=['c','d'],
                          metrics=['NS','pc_bias'],mode=mode)


def test_common_sets_metric_specific_and_imi_undefined_only_local_group():
    data=tables();saved=saved_tables();data['c']['001']['NS']='nan'
    saved['c']['002']['pc_bias_imi_status']='baseline_at_optimum'
    rows,points,meta=summarize(data,saved)
    assert meta['metric_station_ids']['absolute/NS']['b']==['002','003']
    assert meta['metric_station_ids']['absolute/pc_bias']['b']==['001','002','003']
    assert meta['metric_station_ids']['imi/pc_bias']['c']==['001','003']
    assert meta['metric_station_ids']['imi/pc_bias']['d']==['001','002','003']
    point=next(r for r in points if r['station_id']=='001' and r['metric']=='pc_bias' and r['panel_type']=='absolute')
    assert point['raw_metric_value']==-.1 and point['plotted_value']==.1
    point=next(r for r in points if r['station_id']=='001' and r['metric']=='pc_bias' and r['panel_type']=='imi')
    assert point['plotted_value']==-.7  # saved IMI remains signed, not abs/exp/recalculated
    assert len({r['area_bin'] for r in points if r['station_id']=='001'})==1
    zero=next(r for r in rows if r['area_bin']=='bin_2' and r['metric']=='NS' and r['panel_type']=='imi' and r['experiment']=='c')
    assert zero['fraction_tied']==1 and zero['fraction_improved']==0
    empty=next(r for r in rows if r['area_bin']=='bin_3')
    assert empty['n_eligible']==empty['n_valid']==0


@pytest.mark.parametrize('mode,expected',[('all_common',2),('pairwise',3),('per_model',3)])
def test_presence_sets_missing_station_not_performance_filter(mode,expected):
    data=tables();data['d']['001']['status']='missing_model_station'
    data['b']['003']['NS']='-100000'
    rows,values,meta=summarize(data,saved_tables(),mode)
    assert len(meta['metric_station_ids']['absolute/NS']['b'])==expected
    assert any(r['plotted_value']==-100000 for r in values)


def test_view_limits_do_not_clip_stats_and_imi_zero_in_fixed_ranges():
    rows,values,_=summarize(tables(),saved_tables())
    before=[(r['median'],r['n_valid']) for r in rows]
    limits=area.display_ranges(rows,values,['NS','pc_bias'],abs_mode='fixed',imi_mode='fixed',
                               abs_ranges={'NS':(0,.15),'pc_bias':(0,.15)},imi_ranges={'NS':(-.1,.1),'pc_bias':(-.1,.1)})
    assert before==[(r['median'],r['n_valid']) for r in rows]
    assert sum(r['n_outside_axis'] for r in rows)>0
    assert limits['imi/NS']==[-.1,.1]
    with pytest.raises(ValueError,match='include zero'):
        area.display_ranges(rows,values,['NS'],imi_mode='fixed',imi_ranges={'NS':(1,2)})


@pytest.fixture
def area_inputs(inputs,evaluation):
    path=inputs['selection_file']
    with path.open() as stream:
        reader=csv.DictReader(stream);fields=reader.fieldnames;rows=list(reader)
    with path.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=[*fields,'area_km2','station_name'],lineterminator='\n');writer.writeheader()
        writer.writerows(dict(row,area_km2={'001':'10000','002':'1000','003':'1000000'}[row['station_id']],station_name='Test') for row in rows)
    calc_improvement.run(**imi_options(evaluation))
    return dict(**inputs,improvement_root=evaluation['root']/'comparison',start='2001-01-01',end='2001-01-04',filter_mode='none')


def test_saved_imi_is_used_without_recalculation_pdf_csv_metadata(area_inputs,monkeypatch):
    opts=area_inputs;root=opts['improvement_root'];path=root/'lev_vs_nat.csv'
    edit_csv(path,lambda rows:[dict(r,pc_bias_imi='-.777',pc_bias_imi_status='ok') if r['station_id']=='001' else r for r in rows])
    with Dataset(path.with_suffix('.nc'),'a') as ds:
        index=list(ds['station_id'][:]).index('001');ds['pc_bias_imi'][index]=-.777;ds['pc_bias_imi_status'][index]='ok'
    def forbidden(*a,**k):raise AssertionError('IMI must not be recalculated')
    monkeypatch.setattr(calc_improvement,'improvement',forbidden)
    captured=[];original=plt.close
    def close(fig=None):
        if hasattr(fig,'axes'):captured.append(fig)
        original(fig)
    monkeypatch.setattr(plt,'close',close)
    paths=area.run(**opts)
    assert len(captured[-1].axes)==12 and tuple(captured[-1].get_size_inches())==(16,11)
    # Every eligible synthetic bin has <=2 values: only actual points, no boxes.
    assert all(len(ax.patches)==0 for ax in captured[-1].axes)
    assert 'Pages:           1' in subprocess.check_output(['pdfinfo',str(paths[3])],text=True)
    metadata=json.loads(paths[2].read_text())
    assert metadata['n_observation_selected']==3 and metadata['n_binned']==2
    for record in metadata['inputs']:
        p=Path(record['path']);p=p if p.is_absolute() else ROOT/p
        assert area.source_digest(p)==record['sha256']
    rows=list(csv.DictReader(paths[0].open()));values=list(csv.DictReader(paths[1].open()))
    assert len(rows)==120 and len(values)==60
    item=next(r for r in values if r['station_id']=='001' and r['metric']=='pc_bias' and r['panel_type']=='imi' and r['experiment']=='lev')
    assert float(item['plotted_value'])==-.777
    before={p:p.read_bytes() for p in paths}
    with pytest.raises(FileExistsError):area.run(**opts)
    assert all(p.read_bytes()==v for p,v in before.items())


@pytest.mark.parametrize('failure',['missing','stale','inconsistent_value'])
def test_saved_imi_failures_are_explicit_before_publication(area_inputs,failure):
    path=area_inputs['improvement_root']/'lev_vs_nat.csv'
    if failure=='missing':path.unlink()
    elif failure=='stale':
        with Dataset(path.with_suffix('.nc'),'a') as ds:ds.baseline_csv_sha256='wrong'
    else:edit_csv(path,lambda rows:[dict(r,kge_imi='123') for r in rows])
    with pytest.raises((ValueError,FileNotFoundError),match='missing|stale|disagree'):
        area.run(**area_inputs)
    assert not area_inputs['output_dir'].exists()


@pytest.mark.parametrize('bin_mode',['fixed_log','quantile'])
def test_empty_area_inventory_and_atomic_render_failure(area_inputs,monkeypatch,bin_mode):
    area_inputs['bin_mode']=bin_mode
    edit_csv(area_inputs['selection_file'],lambda rows:[dict(r,area_km2='0') for r in rows])
    paths=area.run(**area_inputs)
    metadata=json.loads(paths[2].read_text());assert metadata['n_binned']==0
    assert list(csv.DictReader(paths[1].open()))==[]
    before={p:p.read_bytes() for p in paths}
    def fail(*a,**k):raise OSError('synthetic render failure')
    monkeypatch.setattr(area,'draw_pdf',fail)
    with pytest.raises(OSError,match='synthetic'):area.run(**dict(area_inputs,overwrite=True))
    assert all(p.read_bytes()==v for p,v in before.items())
    assert not list(area_inputs['output_dir'].glob('.metrics-area*'))


@pytest.mark.parametrize('cwd_name',['root','unrelated'])
def test_wrapper_from_any_directory_external_space_paths(area_inputs,tmp_path,cwd_name):
    script=(ROOT/'analysis/s15-GRDC_dummy-metrics_area.sh').read_text()
    changes={'DATASET="sample_cmf_v430"':'DATASET="synthetic"','OBS_PRODUCT="GRDC_dummy"':'OBS_PRODUCT="GRDC_test"',
        'BASELINE="glb_15min_kine"':'BASELINE="nat"','COMPARISONS=("glb_15min_full" "glb_15min_nofld")':'COMPARISONS=("lev" "new")',
        'START_DATE="1990-01-01"':'START_DATE="2001-01-01"','END_DATE="1990-12-31"':'END_DATE="2001-01-04"',
        'FILTER_MODE="missing_rate"':'FILTER_MODE="none"','PYTHON="python3"':f'PYTHON="{sys.executable}"'}
    for name in ('selection_file','selection_summary','metrics_root','improvement_root'):
        key={'selection_file':'STATION_SELECTION_FILE','selection_summary':'STATION_SELECTION_SUMMARY'}.get(name,name.upper())
        changes[f'{key}=""']=f'{key}="{area_inputs[name]}"'
    changes['OUTPUT_DIR=""']=f'OUTPUT_DIR="{tmp_path / "area output"}"'
    for old,new in changes.items():script=script.replace(old,new)
    if cwd_name=='unrelated':script=re.sub(r'^(ABS|IMI)_RANGES=.*$',r'\1_RANGES=()',script,flags=re.M)
    base=tmp_path/'repo with spaces';folder=base/'analysis';folder.mkdir(parents=True)
    (folder/'scripts').symlink_to(ROOT/'analysis/scripts',target_is_directory=True)
    wrapper=folder/'area.sh';wrapper.write_text(script)
    subprocess.run(['bash',str(wrapper)],cwd=ROOT if cwd_name=='root' else tmp_path,check=True,capture_output=True,text=True)
    assert (tmp_path/'area output/figure/metrics_by_area.pdf').exists()


def test_selection_area_schema_and_requested_settings_are_checked(area_inputs):
    with area_inputs['selection_file'].open() as stream:
        reader=csv.DictReader(stream);rows=list(reader);fields=[k for k in reader.fieldnames if k!='area_km2']
    with area_inputs['selection_file'].open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields);writer.writeheader()
        writer.writerows({k:r[k] for k in fields} for r in rows)
    with pytest.raises(ValueError,match='area_km2'):area.run(**area_inputs)
    assert not area_inputs['output_dir'].exists()
