#!/usr/bin/env python3
"""Drainage-area classes of saved station Metrics and versioned saved IMI."""
import argparse
import csv
import importlib.metadata
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from analysis.scripts.score_table_summary import read_selection, station_sets, integer, provenance_path
from analysis.scripts.plot_metrics_cdf_pdf import load_metrics, read_saved_imi
from analysis.scripts.plot_metrics_scatter_pdf import (DEFAULT_METRICS, DISPLAY_RULES, metric_list,
    transformed, axis_limits, fixed_ranges, short_name)
from metrics.scripts.calc_improvement import read_rows, numeric, source_digest
from metrics.scripts.improvement_functions import VERSION as IMI_VERSION
from map.scripts.calc_subbasin import check_targets, publish_files

VERSION = 'drainage-area-metrics-imi-v1'
SUMMARY_FIELDS = ('area_bin area_min_km2 area_max_km2 metric panel_type experiment baseline_experiment '
    'n_eligible n_valid mean median p25 p75 whisker_low whisker_high n_outliers '
    'fraction_improved fraction_deteriorated fraction_tied axis_min axis_max n_outside_axis').split()
STATION_FIELDS = ('station_id station_name area_km2 area_source area_bin metric experiment panel_type '
    'raw_metric_value raw_imi_value plotted_value status').split()
ALLOCATION_KEYS = ('allocation_ID', 'allocation_ix1', 'allocation_iy1', 'allocation_ix2',
                   'allocation_iy2', 'matchup_map')


def positive_area(value):
    try:
        area = numeric(value)
    except (ValueError, TypeError):
        return None
    return float(area) if np.isfinite(area) and area > 0 else None


def resolve_areas(selection, selected, source='grdc', model_tables=None):
    """Use a single station area, independent of metric or experiment scores."""
    if source not in ('grdc','model','grdc_with_model_fallback'):
        raise ValueError('Unknown area source')
    areas, excluded = {}, {}
    for ident in selected:
        grdc = positive_area(selection[ident].get('area_km2'))
        if source != 'model' and grdc is not None:
            areas[ident] = dict(area_km2=grdc, area_source='grdc')
            continue
        if source == 'grdc':
            excluded[ident] = 'invalid_grdc_area'
            continue
        if not model_tables:
            raise ValueError('Model-area mode requires per-experiment Matchup station summaries')
        rows = [table.get(ident) for table in model_tables.values()]
        if any(not row or row.get('matchup_status')!='extracted' for row in rows):
            excluded[ident] = 'model_allocation_unavailable'
            continue
        if any(row.get('matchup_station_id',ident)!=ident or row.get('allocation_ID')!=ident for row in rows):
            raise ValueError(f'Model allocation station ID mismatch: {ident}')
        if any(not all(row.get(k,'') for k in ALLOCATION_KEYS) for row in rows):
            raise ValueError(f'Incomplete model allocation identity: {ident}')
        first = rows[0]
        if any(any(row[k]!=first[k] for k in ALLOCATION_KEYS) for row in rows[1:]):
            raise ValueError(f'Inconsistent model allocation across experiments: {ident}')
        model_areas = [positive_area(row.get('allocation_area_CaMa')) for row in rows]
        if any(a is None for a in model_areas):
            excluded[ident] = 'invalid_model_area'
            continue
        if any(a!=model_areas[0] for a in model_areas[1:]):
            raise ValueError(f'Inconsistent model area across experiments: {ident}')
        areas[ident] = dict(area_km2=model_areas[0], area_source='model')
    return areas, excluded


def define_bins(areas, *, mode='fixed_log', edges=(1000,10000,100000,1000000), quantile_bins=4):
    values = [r['area_km2'] for r in areas.values()]
    if mode == 'fixed_log':
        lower = np.asarray(edges,dtype='f8')
        if lower.ndim!=1 or not len(lower) or not np.isfinite(lower).all() or (lower<0).any() or (np.diff(lower)<=0).any():
            raise ValueError('Area lower edges must be finite, nonnegative and strictly increasing')
    elif mode == 'quantile':
        if quantile_bins<1 or not isinstance(quantile_bins,int):
            raise ValueError('Quantile bin count must be a positive integer')
        lower = np.unique(np.quantile(values,np.arange(quantile_bins)/quantile_bins)) if values else np.array([])
    else:
        raise ValueError('Unknown bin mode')
    bins = [dict(area_bin=f'bin_{j+1}',area_min_km2=float(lo),
                 area_max_km2=float(lower[j+1]) if j+1<len(lower) else None,station_ids=[])
            for j,lo in enumerate(lower)]
    assignments, outside = {}, {}
    for ident,row in areas.items():
        index = int(np.searchsorted(lower,row['area_km2'],side='right'))-1
        if index<0:
            outside[ident] = 'below_first_area_edge'
        else:
            assignments[ident] = bins[index]['area_bin']
            bins[index]['station_ids'].append(ident)
    return bins, assignments, outside


def box_statistics(values):
    values = np.asarray(values,dtype='f8')
    values = values[np.isfinite(values)]
    empty = dict(n_valid=0,mean=np.nan,median=np.nan,p25=np.nan,p75=np.nan,
                 whisker_low=np.nan,whisker_high=np.nan,n_outliers=0)
    if not len(values): return empty
    q1,med,q3 = np.percentile(values,[25,50,75])
    inside = values[(values>=q1-1.5*(q3-q1)) & (values<=q3+1.5*(q3-q1))]
    return dict(n_valid=len(values),mean=float(np.mean(values)),median=float(med),p25=float(q1),p75=float(q3),
                whisker_low=float(inside.min()),whisker_high=float(inside.max()),
                n_outliers=int(np.sum((values<inside.min()) | (values>inside.max()))))


def summarize(tables, saved, selection, selected, areas, bins, assignments, *, baseline, compare,
              metrics, mode='all_common'):
    absolute, paired, matched = station_sets(selected,tables,baseline,compare,mode)
    inventory = set(assignments)
    output, values, membership = [], [], {}
    for metric in metrics:
        finite = {name:{i for i in ids if np.isfinite(numeric(tables[name][i][metric]))} for name,ids in absolute.items()}
        if mode=='all_common':
            common = set.intersection(*finite.values())
            finite = {name:common for name in absolute}
        for panel,names,sets in [('absolute',[baseline,*compare],absolute),('imi',compare,paired)]:
            membership[f'{panel}/{metric}'] = {}
            for name in names:
                accepted = []
                for ident in selected:
                    if ident not in inventory or ident not in sets[name]: continue
                    raw = numeric(tables[name][ident][metric]) if ident in tables[name] else np.nan
                    imi = numeric(saved[name][ident][metric+'_imi']) if panel=='imi' and ident in saved[name] else np.nan
                    if panel=='absolute':
                        status = 'ok' if ident in finite[name] else 'not_common_finite' if np.isfinite(raw) else 'metric_unavailable'
                        plotted = transformed(metric,raw) if status=='ok' else np.nan
                    else:
                        status = saved[name].get(ident,{}).get(metric+'_imi_status','missing_imi_station')
                        if status=='ok' and not np.isfinite(imi):status='nonfinite_imi'
                        plotted = imi if status=='ok' else np.nan
                    values.append(dict(station_id=ident,station_name=selection[ident].get('station_name',''),
                        **areas[ident],area_bin=assignments[ident],metric=metric,experiment=name,panel_type=panel,
                        raw_metric_value=raw,raw_imi_value=imi if panel=='imi' else np.nan,
                        plotted_value=plotted,status=status))
                    if status=='ok':accepted.append(ident)
                membership[f'{panel}/{metric}'][name] = accepted
                for group in bins:
                    scores = [r['plotted_value'] for r in values if r['metric']==metric and r['experiment']==name
                              and r['panel_type']==panel and r['area_bin']==group['area_bin'] and r['status']=='ok']
                    stats = box_statistics(scores)
                    n = len(scores)
                    fractions = {key:np.nan for key in ('fraction_improved','fraction_deteriorated','fraction_tied')}
                    if panel=='imi' and n:
                        fractions = dict(fraction_improved=sum(v>0 for v in scores)/n,
                            fraction_deteriorated=sum(v<0 for v in scores)/n,fraction_tied=sum(v==0 for v in scores)/n)
                    output.append({k:v for k,v in group.items() if k!='station_ids'} | dict(metric=metric,panel_type=panel,
                        experiment=name,baseline_experiment=baseline,n_eligible=len(group['station_ids']),**stats,**fractions))
    return output, values, dict(metric_station_ids=membership,matched=matched)


def display_ranges(rows,values,metrics,*,abs_mode='auto',imi_mode='auto',abs_ranges=None,imi_ranges=None,
                   percentiles=(1.,99.),symmetric_imi=False):
    result = {}
    for metric in metrics:
        for panel,mode,configured in [('absolute',abs_mode,abs_ranges or {}),('imi',imi_mode,imi_ranges or {})]:
            scores=[r['plotted_value'] for r in values if r['metric']==metric and r['panel_type']==panel and r['status']=='ok']
            if mode=='auto':
                # Robust DISPLAY envelope; all observations still define the boxes/outliers/statistics.
                envelope=[r[k] for r in rows if r['metric']==metric and r['panel_type']==panel and r['n_valid']
                          for k in ('whisker_low','whisker_high')]
                if panel=='imi':envelope.append(0.)
                limits=axis_limits(envelope,'auto')
            else:
                limits=axis_limits(scores,mode,configured.get(metric),percentiles)
                if panel=='imi' and mode=='percentile':limits=min(limits[0],0.),max(limits[1],0.)
            if panel=='imi' and mode=='fixed' and not limits[0]<=0<=limits[1]:
                raise ValueError('Fixed IMI axes must include zero')
            if panel=='imi' and symmetric_imi:
                extent=max(abs(limits[0]),abs(limits[1]));limits=(-extent,extent)
            result[f'{panel}/{metric}']=list(limits)
            for row in rows:
                if (row['metric'],row['panel_type'])!=(metric,panel):continue
                group_scores=[r['plotted_value'] for r in values if r['metric']==metric and r['panel_type']==panel
                              and r['experiment']==row['experiment'] and r['area_bin']==row['area_bin'] and r['status']=='ok']
                row.update(axis_min=limits[0],axis_max=limits[1],
                    n_outside_axis=sum(v<limits[0] or v>limits[1] for v in group_scores))
    return result


def color(name,baseline,j):
    if name==baseline:return '#888888'
    return {'glb_15min_full':'#2878b5','glb_15min_nofld':'#c64747'}.get(name,['#2878b5','#c64747','#339966'][j%3])


def bin_label(group):
    def fmt(x):
        if x>0 and np.log10(x).is_integer():return rf'$10^{{{int(np.log10(x))}}}$'
        return f'{x:g}'
    return fmt(group['area_min_km2'])+'–'+fmt(group['area_max_km2']) if group['area_max_km2'] is not None else '≥'+fmt(group['area_min_km2'])


def draw_pdf(rows,values,metadata,path,*,metrics,baseline,compare,columns=2,show_outliers=True,min_bin_count=5):
    nrows=math.ceil(len(metrics)/columns)
    fig=plt.figure(figsize=(16,11))
    outer=fig.add_gridspec(nrows,columns,left=.055,right=.985,bottom=.12,top=.825,wspace=.20,hspace=.44)
    fig.suptitle('Daily discharge performance and improvement | Upstream drainage area',fontsize=17,y=.976)
    fig.text(.5,.942,f'{metadata["observation_product"]} | {metadata["start_date"]} to {metadata["end_date"]} | '
             f'{short_name(baseline)} baseline | {metadata["n_observation_selected"]} observation-selected; '
             f'{metadata["n_area_valid"]} area-valid; {metadata["n_binned"]} binned',ha='center',fontsize=10)
    names=[baseline,*compare]
    fig.legend(handles=[Patch(facecolor=color(n,baseline,j),alpha=.65,label=short_name(n)) for j,n in enumerate(names)],
               loc='upper center',bbox_to_anchor=(.5,.925),ncol=len(names),frameon=False,fontsize=10)
    groups=metadata['bins']
    fig.text(.5,.874,'Eligible stations by area class: '+ ';  '.join(f'{bin_label(g)}: n={len(g["station_ids"])}' for g in groups),
             ha='center',fontsize=9)
    for k,metric in enumerate(metrics):
        inner=outer[k//columns,k%columns].subgridspec(1,2,wspace=.27)
        axes=[fig.add_subplot(inner[0,i]) for i in range(2)]
        rule=DISPLAY_RULES[metric]
        label=f'|{rule.label}|' if rule.transform=='abs' else rule.label
        axes[0].set_title(f'({chr(97+k)}) {label}',loc='left',fontsize=11,pad=25)
        for ax,panel,experiments in zip(axes,['absolute','imi'],[names,compare]):
            ax.text(.5,1.04,'Absolute '+('↑ better' if rule.direction=='higher' else '↓ better') if panel=='absolute' else 'Saved IMI ↑ better',
                    transform=ax.transAxes,ha='center',fontsize=8)
            limits=metadata['axis_ranges'][f'{panel}/{metric}'];ax.set_ylim(*limits)
            if panel=='imi':ax.axhline(0,color='#555555',ls='--',lw=.7,zorder=0)
            offsets=np.linspace(-.25,.25,len(experiments)) if len(experiments)>1 else [0.]
            outside=0
            for bi,group in enumerate(groups):
                for j,name in enumerate(experiments):
                    row=next(r for r in rows if (r['metric'],r['panel_type'],r['experiment'],r['area_bin'])==(metric,panel,name,group['area_bin']))
                    data=np.array([r['plotted_value'] for r in values if r['metric']==metric and r['panel_type']==panel
                                  and r['experiment']==name and r['area_bin']==group['area_bin'] and r['status']=='ok'])
                    pos=bi+offsets[j];paint=color(name,baseline,names.index(name))
                    outside+=row['n_outside_axis']
                    if len(data)>=3:
                        fliers=data[(data<row['whisker_low']) | (data>row['whisker_high'])]
                        ax.bxp([dict(med=row['median'],q1=row['p25'],q3=row['p75'],whislo=row['whisker_low'],
                                     whishi=row['whisker_high'],fliers=fliers)],positions=[pos],widths=.19,
                            patch_artist=True,showfliers=show_outliers,manage_ticks=False,
                            boxprops=dict(facecolor=paint,alpha=.65,linewidth=.6),medianprops=dict(color='#222222',linewidth=.8),
                            whiskerprops=dict(color=paint,linewidth=.7),capprops=dict(color=paint,linewidth=.7),
                            flierprops=dict(marker='.',markersize=2,markeredgecolor=paint,alpha=.5))
                    elif len(data):
                        ax.scatter(pos+np.linspace(-.025,.025,len(data)),data,s=15,color=paint,zorder=4)
                    if len(data)<min_bin_count or row['n_eligible']-len(data)>=max(2,math.ceil(.2*row['n_eligible'])):
                        ax.text(pos,.025,f'n={len(data)}'+('*' if 0<len(data)<min_bin_count else ''),
                                transform=ax.get_xaxis_transform(),ha='center',fontsize=5.7,color=paint,
                                bbox=dict(facecolor='white',alpha=.8,edgecolor='none',pad=.3))
            ax.set_xticks(range(len(groups)),[bin_label(g) for g in groups],fontsize=7)
            if groups:
                ax.set_xlim(-.6,len(groups)-.4)
            else:
                ax.text(.5,.5,'No area-valid stations',transform=ax.transAxes,ha='center',fontsize=8)
            ax.tick_params(axis='y',labelsize=7,width=.6)
            ax.spines[['top','right']].set_visible(False)
            if outside:ax.text(.98,.98,f'{outside} off-axis',transform=ax.transAxes,ha='right',va='top',fontsize=6.5)
    fig.text(.5,.062,'Upstream drainage area (km²), same classes for every panel. IMI > 0: improvement over Kinematic; IMI = 0: tie.',ha='center',fontsize=9)
    fig.text(.5,.038,f'Equal station weights; boxes: Q25–Q75, median; whiskers: 1.5×IQR. n<3: actual points; * n<{min_bin_count}. '
             'Off-axis values remain in all statistics.',ha='center',fontsize=8)
    fig.savefig(path,format='pdf',metadata={'Title':'Drainage-area-dependent Metrics and saved IMI'})
    plt.close(fig)


def write_csv(path,rows,fields):
    with path.open('w',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,lineterminator='\n');writer.writeheader()
        writer.writerows({k:'' if v is None or isinstance(v,(float,np.floating)) and not np.isfinite(v) else v for k,v in r.items()} for r in rows)


def run(*,selection_file,selection_summary,metrics_root,improvement_root,dataset,obs_product,baseline,compare,output_dir,
        start='1990-01-01',end='1990-12-31',metrics=DEFAULT_METRICS,mode='all_common',
        filter_mode='missing_rate',max_missing_frac=.2,min_valid_years=2.,area_source='grdc',matchup_root=None,
        bin_mode='fixed_log',area_bins=(1000,10000,100000,1000000),quantile_bins=4,min_bin_count=5,
        columns=2,show_outliers=True,abs_axis_mode='auto',imi_axis_mode='auto',abs_ranges=None,imi_ranges=None,
        axis_percentiles=(1.,99.),symmetric_imi=False,overwrite=False):
    metrics=metric_list(metrics)
    if columns<1 or columns>3 or min_bin_count<1:raise ValueError('Columns must be 1–3 and minimum count positive')
    if not 0<=axis_percentiles[0]<axis_percentiles[1]<=100:raise ValueError('Invalid axis percentiles')
    names=[baseline,*compare]
    paths=[Path(selection_file),Path(selection_summary),
           *(Path(metrics_root)/n/f'{obs_product}_daily_metrics{s}' for n in names for s in ('.csv','.nc')),
           *(Path(improvement_root)/f'{n}_vs_{baseline}{s}' for n in compare for s in ('.csv','.nc'))]
    if area_source!='grdc':
        if matchup_root is None:raise ValueError('Model-area source requires matchup_root')
        paths.extend(Path(matchup_root)/n/f'{obs_product}_station_summary.csv' for n in names)
    try:inputs=[dict(path=provenance_path(p),sha256=source_digest(p)) for p in paths]
    except FileNotFoundError as e:raise FileNotFoundError(f'Required saved Metrics/IMI/selection/area input is missing: {e.filename}') from e
    tables,attrs,_=load_metrics(metrics_root,dataset,obs_product,baseline,compare,start,end)
    saved,_=read_saved_imi(improvement_root,tables,baseline,compare,obs_product,metrics_root,metrics,start,end)
    selection,settings,selected=read_selection(selection_file,selection_summary)
    if area_source=='grdc' and not all('area_km2' in row for row in selection.values()):
        raise ValueError('GRDC area source requires area_km2 in the selection CSV')
    expected=dict(dataset=dataset,observation_product=obs_product,start_date=start,end_date=end,
                  filter_mode=filter_mode,max_missing_rate=max_missing_frac,min_valid_years=min_valid_years)
    if any(settings.get(k)!=v for k,v in expected.items()):raise ValueError('Selection settings do not match requested analysis')
    for table in tables.values():
        if not set(table)<=set(selection):raise ValueError('Metrics IDs absent from selection')
        for ident,row in table.items():
            if any(integer(row[k])!=integer(selection[ident][k]) for k in ('n_expected','n_valid_obs')):
                raise ValueError('Observation diagnostics disagree with saved selection')
    absolute,paired,matched=station_sets(selected,tables,baseline,compare,mode)
    inventory=[i for i in selected if any(i in ids for ids in absolute.values())]
    model_tables=None
    if area_source!='grdc':
        model_tables={n:read_rows(Path(matchup_root)/n/f'{obs_product}_station_summary.csv',
            ('station_id','matchup_status','allocation_area_CaMa',*ALLOCATION_KEYS)) for n in names}
        for n,table in model_tables.items():
            if any(r.get('matchup_dataset')!=dataset or r.get('matchup_experiment')!=n for r in table.values()):
                raise ValueError('Matchup area metadata experiment/dataset mismatch')
    areas,excluded=resolve_areas(selection,inventory,area_source,model_tables)
    bins,assignments,outside=define_bins(areas,mode=bin_mode,edges=area_bins,quantile_bins=quantile_bins)
    rows,values,sets=summarize(tables,saved,selection,selected,areas,bins,assignments,
        baseline=baseline,compare=compare,metrics=metrics,mode=mode)
    ranges=display_ranges(rows,values,metrics,abs_mode=abs_axis_mode,imi_mode=imi_axis_mode,
        abs_ranges=abs_ranges,imi_ranges=imi_ranges,percentiles=axis_percentiles,symmetric_imi=symmetric_imi)
    try:commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    except (OSError,subprocess.CalledProcessError):commit=None
    metadata=dict(schema_version=VERSION,dataset=dataset,observation_product=obs_product,start_date=start,end_date=end,
        baseline_experiment=baseline,comparison_experiments=list(compare),station_set_mode=mode,
        n_observation_selected=len(selected),n_matched_inventory=len(inventory),n_area_valid=len(areas),n_binned=len(assignments),
        selected_station_ids=selected,area_eligible_station_ids=inventory,area_assignments=areas,
        excluded_area_station_ids=excluded,outside_bin_station_ids=outside,
        unmatched_station_ids=[i for i in selected if i not in inventory],bins=bins,station_sets=sets,
        selection_settings=settings,inputs=inputs,metrics_attributes=attrs,area_source=area_source,
        area_source_definition='grdc: selection area_km2; model: allocation_area_CaMa (km²), same allocation identity and area in all requested experiments; fallback only when explicitly enabled',
        binning=dict(mode=bin_mode,requested_edges=list(area_bins),requested_quantile_bins=quantile_bins,
            actual_bin_count=len(bins),convention='[lower, upper), final upper open; below first edge excluded and recorded',
            quantiles='NumPy linear quantiles of area-valid matched inventory; duplicate lower edges collapse; equal areas never split'),
        metric_transforms={m:DISPLAY_RULES[m].transform for m in metrics},imi_definition_version=IMI_VERSION,
        imi_policy='Read validated saved IMI; no recalculation or abs; undefined/status!=ok excluded only from that metric/comparison',
        finite_policy='all_common absolute: finite intersection across all experiments within metric; IMI: finite valid saved values per comparison; no across-metric complete cases',
        boxplot=dict(quartiles='NumPy linear Q25/Q50/Q75',whiskers='Extreme observed values within 1.5 IQR fences',
            weighting='Equal per station',small_samples='n=1/2 actual points, n=0 empty; no imputation',
            min_bin_count=min_bin_count,low_count_policy='Flag only, not a station filter',
            count_annotation='Show n if below minimum or deficit >= max(2, ceil(20% eligible))'),
        axis_ranges=ranges,display=dict(abs_axis_mode=abs_axis_mode,imi_axis_mode=imi_axis_mode,
            auto='Pooled group-whisker envelope with 4% margin; hidden outliers counted, never removed from statistics',
            percentiles=list(axis_percentiles),abs_fixed=abs_ranges or {},imi_fixed=imi_ranges or {},
            symmetric_imi=symmetric_imi,columns=columns,show_outliers=show_outliers),
        source_commit=commit,software=dict(python=platform.python_version(),**{n:importlib.metadata.version(n) for n in ('numpy','matplotlib','netCDF4','scipy')}),
        implementation_sha256={provenance_path(p):source_digest(p) for p in (Path(__file__),
            ROOT/'analysis/scripts/plot_metrics_scatter_pdf.py',ROOT/'analysis/scripts/plot_metrics_cdf_pdf.py',
            ROOT/'analysis/scripts/score_table_summary.py',ROOT/'metrics/scripts/calc_improvement.py')})
    out=Path(output_dir)
    targets=[out/'metrics_by_area_summary.csv',out/'metrics_by_area_station_values.csv',out/'metrics_by_area_metadata.json',out/'figure/metrics_by_area.pdf']
    if any(t.resolve()==p.resolve() for t in targets for p in paths):raise ValueError('Area output overlaps an input')
    if (out/'figure').is_symlink():raise ValueError('Symlinked figure directory refused')
    check_targets(targets,overwrite);out.mkdir(parents=True,exist_ok=True)
    lock=out/'.metrics-area.lock';lock.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix='.metrics-area-',dir=out) as directory:
            stage=[Path(directory)/p.name for p in targets]
            write_csv(stage[0],rows,SUMMARY_FIELDS);write_csv(stage[1],values,STATION_FIELDS)
            stage[2].write_text(json.dumps(metadata,indent=2,allow_nan=False)+'\n')
            draw_pdf(rows,values,metadata,stage[3],metrics=metrics,baseline=baseline,compare=compare,
                     columns=columns,show_outliers=show_outliers,min_bin_count=min_bin_count)
            if any(source_digest(p)!=r['sha256'] for p,r in zip(paths,inputs)):raise ValueError('An area analysis input changed during generation')
            publish_files(list(zip(stage,targets)),overwrite)
    finally:lock.rmdir()
    print(f'Area analysis: {len(selected)} selected; {len(areas)} area-valid; {len(assignments)} binned; '+
          ', '.join(f'{b["area_bin"]}={len(b["station_ids"])}' for b in bins))
    print(f'Area exclusions: {len(excluded)} invalid/unavailable; {len(outside)} outside bins; '
          f'{len(selected)-len(inventory)} unmatched in the requested model set. Details: {targets[2]}')
    return targets


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('selection-file','selection-summary','metrics-root','improvement-root','output-dir'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--matchup-root',type=Path)
    p.add_argument('--dataset',required=True);p.add_argument('--obs-product',required=True)
    p.add_argument('--metric-profile',choices=['daily'],default='daily')
    p.add_argument('--baseline',default='glb_15min_kine');p.add_argument('--compare',nargs='+',required=True)
    p.add_argument('--start',default='1990-01-01');p.add_argument('--end',default='1990-12-31')
    p.add_argument('--metrics',nargs='+',default=list(DEFAULT_METRICS));p.add_argument('--mode',choices=['all_common','pairwise','per_model'],default='all_common')
    p.add_argument('--filter-mode',choices=['missing_rate','min_years','none'],default='missing_rate')
    p.add_argument('--max-missing-frac',type=float,default=.2);p.add_argument('--min-valid-years',type=float,default=2.)
    p.add_argument('--area-source',choices=['grdc','model','grdc_with_model_fallback'],default='grdc')
    p.add_argument('--bin-mode',choices=['fixed_log','quantile'],default='fixed_log')
    p.add_argument('--area-bins',nargs='+',type=float,default=[1000,10000,100000,1000000])
    p.add_argument('--quantile-bins',type=int,default=4);p.add_argument('--min-bin-count',type=int,default=5)
    p.add_argument('--columns',type=int,default=2)
    for panel in ('abs','imi'):
        p.add_argument('--'+panel+'-axis-mode',choices=['auto','fixed','percentile'],default='auto')
        p.add_argument('--'+panel+'-ranges',nargs='*',default=[])
    p.add_argument('--axis-percentiles',default='1:99')
    for flag,default in [('show-outliers','true'),('symmetric-imi','false')]:p.add_argument('--'+flag,choices=['true','false'],default=default)
    p.add_argument('--overwrite',action='store_true')
    args=vars(p.parse_args(argv));args.pop('metric_profile')
    try:
        from analysis.scripts.plot_metrics_scatter_pdf import limits
        args['axis_percentiles']=limits(args['axis_percentiles'])
        for panel in ('abs','imi'):args[panel+'_ranges']=fixed_ranges(args[panel+'_ranges'])
        args['show_outliers']=args['show_outliers']=='true';args['symmetric_imi']=args['symmetric_imi']=='true'
        run(**args)
    except (ValueError,OSError,KeyError,RuntimeError) as e:p.exit(1,f'ERROR: {e}\n')
    return 0


if __name__=='__main__':sys.exit(main())
