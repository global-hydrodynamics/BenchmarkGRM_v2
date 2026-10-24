#!/usr/bin/env python3
"""Station-score empirical CDFs from saved daily Metrics and saved s12 IMI."""
import argparse
from collections import Counter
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
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np
from netCDF4 import Dataset

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from metrics.scripts.calc_improvement import read_metrics, read_rows, numeric, source_digest, validate_experiments
from metrics.scripts.improvement_functions import VERSION as IMI_VERSION, registry_metadata
from metrics.scripts.output_writers import validate_product
from metrics.scripts.align_timeseries import evaluation_dates
from analysis.scripts.select_stations import select_station, validate_filter
from map.scripts.calc_subbasin import check_targets, publish_files

VERSION = 'daily-metrics-ecdf-v1'
LABELS = dict(kge='kge', NS='NS', correlation='Corr', rmse_nor='RMSE_nor', pc_bias='pbias(mean)',
    pc_max='pbias(max)', pc_min='pbias(min)', pc_amplitude='pbias(ampli)', rv='pbias(std)',
    corr_RM='Corr_RM', NS_RM='NS_RM', kge_RM='kge_RM')
ALIASES = {alias.casefold(): name for name, label in LABELS.items() for alias in (name, label)}
DEFAULT_RANGES = {name: ((0., 2.) if name == 'rmse_nor' else (-2., 2.) if name.startswith('pc_') or name == 'rv' else (-1., 1.)) for name in LABELS}
DEFAULT_METRICS = ('kge', 'NS', 'correlation', 'rmse_nor', 'pc_bias')
STATUSES = {'ok', 'partial_metrics', 'insufficient_pairs', 'no_valid_pairs', 'missing_model_station'}


def metric_name(value):
    try:
        return ALIASES[value.casefold()]
    except KeyError:
        raise ValueError(f'Unsupported metric {value!r}; use '+', '.join(LABELS)) from None


def metric_list(values):
    names = [metric_name(value) for value in values]
    if not names or len(names) != len(set(names)):
        raise ValueError('Metrics must be nonempty and unique after alias resolution')
    return names


def finite_values(values):
    data = np.ma.asarray(values, dtype='f8').filled(np.nan)
    if data.ndim != 1:
        raise ValueError('One-dimensional station values required')
    return data[np.isfinite(data)]


def ecdf(values):
    """Exact right-continuous ECDF, aggregating ties into a single jump (percent)."""
    data = finite_values(values)
    if not len(data):
        return np.array([]), np.array([])
    x, counts = np.unique(data, return_counts=True)
    return x, np.cumsum(counts)/len(data)*100.


def percentiles(values):
    data = finite_values(values)
    return np.percentile(data, [33, 50, 68], method='linear') if len(data) else np.full(3, np.nan)


def limits(value):
    if value == 'auto' or value is None:
        return None
    try:
        lo, hi = map(float, value.split(':'))
    except (ValueError, AttributeError):
        raise ValueError('Axis range must be MIN:MAX or auto') from None
    if not np.isfinite([lo, hi]).all() or lo >= hi:
        raise ValueError('Axis limits must be finite and increasing')
    return lo, hi


def absolute_ranges(specifications):
    result, seen = dict(DEFAULT_RANGES), set()
    for specification in specifications:
        name, _, value = specification.partition(':')
        name = metric_name(name)
        if name in seen or not value:
            raise ValueError('Duplicate or malformed metric axis range')
        seen.add(name)
        result[name] = limits(value)
    return result


def count(value):
    result = numeric(value)
    if not np.isfinite(result) or result < 0 or result != int(result):
        raise ValueError(f'Invalid count {value!r}')
    return int(result)


def load_metrics(metrics_root, dataset, product, baseline, compare, start, end):
    validate_product(dataset); validate_product(product); validate_experiments(baseline, compare)
    tables, sources, attrs = {}, [], {}
    dates = evaluation_dates(start, end)
    for name in (baseline, *compare):
        path = Path(metrics_root)/name/f'{product}_daily_metrics.csv'
        table, attributes = read_metrics(path, name, product)
        if (attributes['start_date'], attributes['end_date'], attributes.get('model_dataset')) != (start, end, dataset):
            raise ValueError(f'Metrics period/dataset mismatch: {name}')
        if attrs:
            for key in ('variable', 'metric_definition_version', 'time_alignment_policy_version', 'missing_value_policy'):
                if attributes.get(key) != attrs[baseline].get(key):
                    raise ValueError(f'Incompatible Metrics {key}: {name}')
        for row in table.values():
            if row['status'] not in STATUSES:
                raise ValueError('Unknown model matching status')
            total, valid = count(row['n_expected']), count(row['n_valid_obs'])
            if total != len(dates) or valid > total:
                raise ValueError('Invalid Metrics observation counts')
            if not np.isclose(numeric(row['missing_rate_obs']), 1-valid/total, rtol=0, atol=1e-12):
                raise ValueError('Metrics observation count/missing fraction mismatch')
        tables[name], attrs[name] = table, attributes
        sources.extend((path, path.with_suffix('.nc')))
    return tables, attrs, sources


def select_sets(tables, baseline, compare, *, mode, filter_mode, max_missing_frac, min_valid_years):
    """Apply the existing v2 observation rule to saved Metrics, then match models."""
    validate_filter(filter_mode, max_missing_frac, min_valid_years)
    if mode not in ('all_common', 'pairwise', 'per_model'):
        raise ValueError('Unknown station-set mode')
    diagnostics, selected, reasons = {}, [], {}
    for table in tables.values():
        for ident, row in table.items():
            diagnostic = count(row['n_expected']), count(row['n_valid_obs'])
            if ident in diagnostics and diagnostics[ident] != diagnostic:
                raise ValueError(f'Conflicting observation diagnostics across experiments: {ident}')
            if ident in diagnostics:
                continue
            diagnostics[ident] = diagnostic
            keep, reason = select_station(dict(n_expected=diagnostic[0], n_valid_obs=diagnostic[1]),
                filter_mode=filter_mode, max_missing_rate=max_missing_frac, min_valid_years=min_valid_years)
            reasons[ident] = reason
            if keep:
                selected.append(ident)
    matched = {name: {i for i in selected if i in table and table[i]['status'] != 'missing_model_station'}
               for name, table in tables.items()}
    if mode == 'all_common':
        common = set(selected).intersection(*matched.values())
        absolute = {name: common for name in tables}
        paired = {name: common for name in compare}
    else:
        paired = {name: matched[baseline] & matched[name] for name in compare}
        absolute = ({baseline: set().union(*paired.values()), **paired} if mode == 'pairwise' else matched)
    ordered = lambda ids: [i for i in selected if i in ids]
    return dict(candidate_count=len(diagnostics), availability_selected=selected, exclusion_reasons=dict(Counter(reasons.values())),
        matched={name: ordered(ids) for name, ids in matched.items()},
        absolute={name: ordered(ids) for name, ids in absolute.items()},
        comparison={name: ordered(ids) for name, ids in paired.items()})


def read_saved_imi(root, tables, baseline, compare, product, metrics_root, metrics, start, end):
    """Validate saved s12 provenance. Do not call improvement() or recompute IMI."""
    results, sources = {}, []
    for name in compare:
        path = Path(root)/f'{name}_vs_{baseline}.csv'
        expected = dict(imi_definition_version=IMI_VERSION, baseline_experiment=baseline, comparison_experiment=name,
            observation_product=product, start_date=start, end_date=end,
            baseline_csv_sha256=source_digest(Path(metrics_root)/baseline/f'{product}_daily_metrics.csv'),
            comparison_csv_sha256=source_digest(Path(metrics_root)/name/f'{product}_daily_metrics.csv'))
        with Dataset(path.with_suffix('.nc')) as ds:
            if any(getattr(ds, key, None) != value for key, value in expected.items()):
                raise ValueError('Saved IMI provenance is stale/incompatible; rerun metrics s12')
            nc_ids = [str(ident) for ident in ds['station_id'][:]]
            if len(set(nc_ids)) != len(nc_ids):
                raise ValueError('Duplicate saved IMI NetCDF IDs')
            nc_values = {m: np.ma.asarray(ds[m+'_imi'][:], dtype='f8').filled(np.nan) for m in metrics}
            nc_statuses = {m: list(ds[m+'_imi_status'][:]) for m in metrics}
        table = read_rows(path, ('station_id', 'baseline_experiment', 'comparison_experiment', 'observation_product',
            'start_date', 'end_date', *(m+'_imi' for m in metrics), *(m+'_imi_status' for m in metrics)))
        if set(table) != set(tables[baseline]) or set(table) != set(nc_ids):
            raise ValueError('Saved IMI station IDs differ from baseline Metrics')
        for ident, row in table.items():
            if any(row[key] != expected[key] for key in ('baseline_experiment', 'comparison_experiment', 'observation_product', 'start_date', 'end_date')):
                raise ValueError('Saved IMI CSV pair/period mismatch')
        for index, ident in enumerate(nc_ids):
            for metric in metrics:
                csv_value, nc_value = numeric(table[ident][metric+'_imi']), nc_values[metric][index]
                if (not (csv_value == nc_value or (np.isnan(csv_value) and np.isnan(nc_value))) or
                        table[ident][metric+'_imi_status'] != nc_statuses[metric][index]):
                    raise ValueError('Saved IMI CSV/NetCDF values or statuses disagree')
        results[name] = table
        sources.extend((path, path.with_suffix('.nc')))
    return results, sources


def distributions(tables, saved_imi, sets, metrics, baseline, compare, mode, improvement_mode):
    curves = {}
    for metric in metrics:
        absolute = {name: {i: numeric(table[i][metric]) for i in sets['absolute'][name]
                           if np.isfinite(numeric(table[i][metric]))} for name, table in tables.items()}
        if mode == 'all_common':
            common = set.intersection(*(set(values) for values in absolute.values()))
            absolute = {name: {i: value for i, value in values.items() if i in common} for name, values in absolute.items()}
        improvement = {}
        for name in compare:
            values = {}
            for ident in sets['comparison'][name]:
                if improvement_mode == 'imi':
                    row = saved_imi[name].get(ident, {})
                    value = numeric(row.get(metric+'_imi')) if row.get(metric+'_imi_status') == 'ok' else np.nan
                else:
                    b, c = numeric(tables[baseline][ident][metric]), numeric(tables[name][ident][metric])
                    with np.errstate(over='ignore', invalid='ignore'):
                        value = c-b if np.isfinite(b) and np.isfinite(c) else np.nan
                if np.isfinite(value):
                    values[ident] = value
            improvement[name] = values
        if mode == 'all_common':
            common = set.intersection(*(set(values) for values in improvement.values()))
            improvement = {name: {i: value for i, value in values.items() if i in common} for name, values in improvement.items()}
        curves.update({('absolute', metric, name): values for name, values in absolute.items()})
        curves.update({('improvement', metric, name): values for name, values in improvement.items()})
    return curves


def curve_range(values, configured):
    if configured is not None:
        return tuple(configured)
    finite = finite_values(values)
    if not len(finite):
        return -1., 1.
    lo, hi = float(np.min(finite)), float(np.max(finite))
    pad = (hi-lo)*.05 if hi != lo else max(abs(lo)*.05, .1)
    return lo-pad, hi+pad


def statistics(curves, ranges, improvement_range, sets, mode, weighting=None):
    rows, axis_ranges = [], {}
    for page, metric, name in curves:
        key = f'{page}/{metric}'
        if key not in axis_ranges:
            pooled = [v for (p,m,n), values in curves.items() if (p,m)==(page,metric) for v in values.values()]
            axis_ranges[key] = curve_range(pooled, ranges[metric] if page == 'absolute' else improvement_range)
        values = finite_values(list(curves[page,metric,name].values()))
        if weighting is None:
            p33,p50,p68 = percentiles(values)
        else:
            from analysis.scripts import area_weights as aw
            mapping = curves[page,metric,name]
            valid, weights, _ = aw.population(list(mapping), list(mapping.values()), weighting['assignments'])
            p33,p50,p68 = aw.weighted_quantiles(values, weights[valid], [.33,.5,.68])
        lo,hi = axis_ranges[key]
        rows.append(dict(page=page,metric=metric,metric_label=LABELS[metric],experiment=name,n=len(values),
            p33=p33,median=p50,p50=p50,p68=p68,n_below_range=int(np.sum(values<lo)),n_above_range=int(np.sum(values>hi)),
            x_min=lo,x_max=hi,station_set_mode=mode,n_availability_selected=len(sets['availability_selected']),
            n_matched=len(sets['absolute'][name] if page=='absolute' else sets['comparison'][name])))
    return rows,axis_ranges


def draw_pdf(curves, rows, metadata, path, metrics, baseline, compare, columns):
    colors = ['#2166ac','#b2182b','#1b7837','#762a83','#e08214','#008b8b']
    names = [baseline,*compare]
    records = {(r['page'],r['metric'],r['experiment']): r for r in rows}
    nrows = math.ceil(len(metrics)/columns)
    with PdfPages(path, metadata={'Title':'Metrics and Improvement empirical CDFs'}) as pdf:
        for page in ('absolute','improvement'):
            fig, axes = plt.subplots(nrows,columns,figsize=(10.5,max(5.,2.55*nrows+1.6)),squeeze=False)
            title = 'Absolute metrics CDF' if page=='absolute' else 'Improvement CDF | '+metadata['improvement_mode'].upper()
            weighting = metadata.get('weighting')
            heading = ('Daily discharge metrics | Area-class-balanced weighted ECDF' if weighting else
                       'Daily discharge metrics | Unweighted empirical CDF')
            fig.suptitle(heading,fontsize=14,fontweight='bold',y=.985)
            fig.text(.5,.955,title,ha='center',fontsize=10)
            fig.text(.5,.935,f'{metadata["observation_product"]} | {metadata["dataset"]} | {metadata["start_date"]} to {metadata["end_date"]}',ha='center',fontsize=10)
            filter_text = (f'observation missing fraction <= {metadata["max_missing_frac"]:g}' if metadata['filter_mode']=='missing_rate' else
                           f'valid observation years >= {metadata["min_valid_years"]:g}' if metadata['filter_mode']=='min_years' else 'no observation-availability filter')
            counts = {name:len(ids) for name,ids in metadata['station_sets']['matched'].items()}
            if metadata['station_set_mode']=='all_common':
                count_text = f'{len(metadata["station_sets"]["absolute"][baseline])} common matched'
            else:
                count_text = 'matched per experiment '+', '.join(str(v) for v in counts.values())
            fig.text(.5,.903,f'{len(metadata["station_sets"]["availability_selected"])} availability-selected | {count_text} | '
                     f'{metadata["station_set_mode"]} | {filter_text}',ha='center',fontsize=9)
            for panel,(ax,metric) in enumerate(zip(axes.flat,metrics)):
                ax.set_title(f'({chr(97+panel)}) {LABELS[metric]}',loc='left',fontsize=11)
                for percent in (33,50,68):
                    ax.axhline(percent,color='#ababab',ls='--',lw=.65,zorder=0)
                ax.axvline(0,color='#8b8b8b',ls=':',lw=.9,zorder=0)
                lo,hi = metadata['axis_ranges'][f'{page}/{metric}']
                curve_names = names if page=='absolute' else compare
                for position,name in enumerate(curve_names):
                    values = list(curves[page,metric,name].values())
                    row = records[page,metric,name]
                    color = colors[names.index(name)%len(colors)] if page=='absolute' else colors[(position if len(compare)>1 else 0)%len(colors)]
                    if weighting:
                        from analysis.scripts import area_weights as aw
                        mapping = curves[page,metric,name]
                        valid, weights, _ = aw.population(list(mapping), values, weighting['assignments'])
                        x,y = aw.weighted_ecdf(np.asarray(values)[valid], weights[valid])
                    else:
                        x,y = ecdf(values)
                    short = name.removeprefix('glb_15min_').upper() if name.startswith('glb_15min_') else name
                    label = short if page=='absolute' else short+' vs '+(baseline.removeprefix('glb_15min_').upper() if baseline.startswith('glb_15min_') else baseline)
                    ax.plot([],[],color=color,lw=1.6,label=f'{label} (n={row["n"]})')
                    if len(x):
                        # Include a zero tail before the first jump; keep the true
                        # denominator when fixed axes hide either distribution tail.
                        left = min(lo,float(np.nextafter(x[0],-np.inf)))
                        ax.step(np.r_[left,x,max(hi,x[-1])],np.r_[0,y,100],where='post',color=color,lw=1.7)
                        for p,value in zip((33,50,68),(row['p33'],row['p50'],row['p68'])):
                            if lo <= value <= hi:
                                ax.vlines(value,0,p,color=color,ls='--',lw=.65,alpha=.5)
                    else:
                        ax.text(.5,.48,'No finite values',transform=ax.transAxes,ha='center',color='#666666',fontsize=9)
                ax.set(xlim=(lo,hi),ylim=(0,100),yticks=[0,33,50,68,100],ylabel='CDF (%)',
                       xlabel=LABELS[metric]+' (original metric)' if page=='absolute' else 'IMI (saved s12)' if metadata['improvement_mode']=='imi' else 'Raw delta (compare - baseline)')
                ax.tick_params(labelsize=8)
                ax.legend(loc='lower right',fontsize=8,framealpha=.93)
                ax.grid(axis='x',alpha=.13)
            for ax in list(axes.flat)[len(metrics):]:
                ax.set_visible(False)
            note = 'Exact ECDF: finite station values, equal station weights; gray guides: 33 / 50 / 68%. Quantiles: linear interpolation.'
            if weighting:
                note = ('Area-class-balanced (equal class weights); lower weighted quantiles. '
                        f"Area: {weighting['area_source']}; lower edges km²: {weighting['area_bins']}.")
            else:
                note += ' Each eligible station contributes equally.'
            tail = 'Fixed axes hide tails without clipping samples or renormalizing the CDF; tail counts and all quantiles are saved in CSV.'
            direction = ('Saved v2 s12 IMI: positive = improvement. Undefined or unsupported values are omitted only for their metric.' if metadata['improvement_mode']=='imi' else
                         'Raw delta = compare - baseline; positive does not necessarily mean improvement for error metrics.')
            fig.text(.075,.022,note+'\n'+tail+('\n'+direction if page=='improvement' else ''),fontsize=7.5,linespacing=1.4)
            fig.subplots_adjust(left=.075,right=.975,top=.84,bottom=.13,hspace=.48,wspace=.26)
            pdf.savefig(fig);plt.close(fig)


def provenance_path(path):
    path = Path(path).resolve()
    try:return path.relative_to(ROOT).as_posix()
    except ValueError:return str(path)


def run(*,metrics_root,dataset,obs_product,baseline,compare,output_dir,start_date='1990-01-01',end_date='1990-12-31',
        metrics=DEFAULT_METRICS,station_set_mode='all_common',filter_mode='missing_rate',max_missing_frac=.2,
        min_valid_years=2.,improvement_mode='imi',improvement_root=None,x_ranges=(),improvement_range='-1:1',columns=2,overwrite=False, weighting=None, selection_file=None, selection_summary=None):
    metrics = metric_list(metrics)
    ranges, irange = absolute_ranges(x_ranges), limits(improvement_range)
    if improvement_mode not in ('imi','delta') or columns not in (1,2,3):
        raise ValueError('Improvement mode must be imi/delta; columns must be 1, 2 or 3')
    validate_experiments(baseline, compare)
    validate_product(dataset); validate_product(obs_product)
    imi_root = improvement_root or Path(metrics_root)/'comparison'/f'{obs_product}_daily'
    source_paths = [p for name in (baseline, *compare) for p in
                    (Path(metrics_root)/name/f'{obs_product}_daily_metrics.csv', Path(metrics_root)/name/f'{obs_product}_daily_metrics.nc')]
    if improvement_mode == 'imi':
        source_paths.extend(p for name in compare for p in
                            (Path(imi_root)/f'{name}_vs_{baseline}.csv', Path(imi_root)/f'{name}_vs_{baseline}.nc'))
    if (selection_file is None) != (selection_summary is None):
        raise ValueError('Both selection CSV and summary are required')
    if weighting is not None and selection_file is None:
        raise ValueError('Weighted CDF requires saved observation selection')
    selection_paths = [Path(selection_file), Path(selection_summary)] if selection_file is not None else []
    weight_paths = [Path(record['path']) for record in weighting['inputs']] if weighting is not None else []
    source_paths.extend([*selection_paths, *weight_paths])
    inputs = [dict(path=provenance_path(path),sha256=source_digest(path)) for path in source_paths]
    tables,attrs,sources = load_metrics(metrics_root,dataset,obs_product,baseline,compare,start_date,end_date)
    sets = select_sets(tables,baseline,compare,mode=station_set_mode,filter_mode=filter_mode,
                       max_missing_frac=max_missing_frac,min_valid_years=min_valid_years)
    if selection_file is not None:
        from analysis.scripts.score_table_summary import read_selection, station_sets, integer
        selection, settings, selected = read_selection(selection_file, selection_summary)
        expected = dict(dataset=dataset, observation_product=obs_product, start_date=start_date, end_date=end_date,
                        filter_mode=filter_mode, max_missing_rate=max_missing_frac, min_valid_years=min_valid_years)
        if any(settings.get(key) != value for key, value in expected.items()):
            raise ValueError('Saved selection does not match configured CDF settings')
        for table in tables.values():
            if not set(table) <= set(selection):
                raise ValueError('Metrics IDs absent from saved selection')
            for ident, row in table.items():
                if any(integer(row[key]) != integer(selection[ident][key]) for key in ('n_expected','n_valid_obs')):
                    raise ValueError('Saved observation diagnostics disagree with selection')
        absolute, paired, matched = station_sets(selected, tables, baseline, compare, station_set_mode)
        sets.update(availability_selected=selected, absolute=absolute, comparison=paired, matched=matched)
    saved = {}
    if improvement_mode=='imi':
        saved,extra = read_saved_imi(imi_root,tables,
                                    baseline,compare,obs_product,metrics_root,metrics,start_date,end_date)
        sources.extend(extra)
    sources.extend([*selection_paths, *weight_paths])
    if sources != source_paths:
        raise RuntimeError('Input provenance order mismatch')
    curves = distributions(tables,saved,sets,metrics,baseline,compare,station_set_mode,improvement_mode)
    if weighting is not None:
        curves = {key: {ident: value for ident,value in mapping.items() if ident in weighting['assignments']}
                  for key,mapping in curves.items()}
    rows,axis_ranges = statistics(curves,ranges,irange,sets,station_set_mode,weighting)
    diagnostics = []
    if weighting is not None:
        from analysis.scripts import area_weights as aw
        for row in rows:
            mapping = curves[row['page'],row['metric'],row['experiment']]
            values = np.asarray(list(mapping.values()), dtype='f8')
            valid, weights, effective = aw.population(list(mapping), values, weighting['assignments'])
            row['n_represented_classes'] = len(effective)
            if row['page'] == 'improvement':
                row.update(aw.improvement_fractions(values[valid],weights[valid]))
            else:
                row.update(dict.fromkeys(('fraction_improved','fraction_tied','fraction_deteriorated'),float('nan')))
            for record in effective or [dict(area_class='',n_valid=0,class_total_weight=0.,station_weight=0.,n_represented_classes=0)]:
                diagnostics.append(dict(metric=row['metric'],experiment_or_comparison=row['experiment'],
                    statistic_or_panel='cdf/'+row['page']+('/'+improvement_mode if row['page']=='improvement' else ''),**record))
    for row in rows:
        row.update(baseline_experiment=baseline, improvement_mode=improvement_mode)
    try:commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    except (OSError,subprocess.CalledProcessError):commit=None
    metadata = dict(schema_version=VERSION,dataset=dataset,observation_product=obs_product,metric_profile='daily',
        baseline_experiment=baseline,comparison_experiments=compare,start_date=start_date,end_date=end_date,
        station_set_mode=station_set_mode,filter_mode=filter_mode,max_missing_frac=max_missing_frac,min_valid_years=min_valid_years,
        station_sets=sets,metrics=metrics,metric_labels={m:LABELS[m] for m in metrics},improvement_mode=improvement_mode,
        station_ids_per_curve={f'{p}/{m}/{n}':list(values) for (p,m,n),values in curves.items()},
        matching_policy='Metric table presence and status != missing_model_station; no geographic, score-threshold or extra pair-count filter',
        finite_policy='all_common: finite intersection independently within each metric/page; pairwise/per_model: per-curve finite values; no across-metric complete-case filter',
        selection_source='saved Metrics observation counts with existing analysis.select_station rule; no observation files read',
        ecdf='F(x)=100*count(finite station score <= x)/n; equal station weights; right-continuous; ties are one jump',
        percentiles='NumPy percentile([33,50,68], method=linear) on all finite scores, before display range limits',
        improvement_definition='Read saved v2 s12 IMI (no recalculation)' if improvement_mode=='imi' else 'original metric comparison - original metric baseline; not s12 transformed delta or Score table C1',
        imi_definition_version=IMI_VERSION if improvement_mode=='imi' else None,
        imi_transformations=registry_metadata() if improvement_mode=='imi' else None,
        methodological_notes=['Exact ECDF replaces Legacy sub_dis_visual.get_cumsum 50-bin histogram approximation; samples outside display limits stay in denominator.',
            'Absolute curves retain original signed metrics; do not apply Legacy pair-plot exponential error transformations.',
            'Saved s12 IMI uses the versioned Legacy pair-score transformation profile, distinct from analysis Score table C2.',
            '33/50/68 guides implement the requested quantiles; not asserted as a published Score table CDF layout. Score table itself is a median heatmap.',
            'Common station IDs and equal pair counts do not establish common valid-day sets.'],
        axis_ranges=axis_ranges,columns=columns,inputs=inputs,source_commit=commit,
        implementation_sha256=source_digest(Path(__file__)),
        software=dict(python=platform.python_version(),**{n:importlib.metadata.version(n) for n in ('numpy','matplotlib','netCDF4')}))
    metadata.update(weighting_scheme='area_class_balanced' if weighting is not None else 'equal_station',
                    aggregation='weighted_ecdf' if weighting is not None else 'unweighted_ecdf')
    if selection_file is not None:
        metadata['selection_source'] = provenance_path(selection_file)
    if weighting is not None:
        metadata.update(weighting=weighting, weight_diagnostics=diagnostics,
                        percentiles='Lower weighted quantile: inf{x: F_w(x)>=q}',
                        ecdf='100 * sum(w_i * I(S_i <= x)) / sum(w_i); right-continuous, ties one jump')
    directory = Path(output_dir)
    suffix = 'area_class_balanced' if weighting is not None else 'unweighted'
    targets = [directory/f'metrics_cdf_{suffix}_summary.csv',directory/f'metrics_cdf_{suffix}_metadata.json',directory/f'figure/metrics_cdf_{suffix}.pdf']
    if (directory/'figure').is_symlink() or any(t.resolve()==p.resolve() for t in targets for p in sources):
        raise ValueError('Output overlaps input or figure directory is a symlink')
    check_targets(targets,overwrite);directory.mkdir(parents=True,exist_ok=True)
    lock=directory/'.metrics-cdf.lock';lock.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix='.metrics-cdf-',dir=directory) as temporary:
            staging=[Path(temporary)/p.name for p in targets]
            draw_pdf(curves,rows,metadata,staging[2],metrics,baseline,compare,columns)
            with staging[0].open('w',encoding='utf-8',newline='') as stream:
                writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader()
                writer.writerows({k:'' if isinstance(v,(float,np.floating)) and not np.isfinite(v) else v for k,v in row.items()} for row in rows)
            staging[1].write_text(json.dumps(metadata,indent=2,allow_nan=False)+'\n')
            if any(source_digest(p)!=r['sha256'] for p,r in zip(sources,inputs)):
                raise ValueError('CDF input changed while plotting')
            publish_files(list(zip(staging,targets)),overwrite)
    finally:lock.rmdir()
    print(f'Availability-selected: {len(sets["availability_selected"])}; matched: '+str({n:len(ids) for n,ids in sets['matched'].items()}))
    for path in targets:print(path)
    return rows,metadata


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('metrics-root','output-dir'):parser.add_argument('--'+name,type=Path,required=True)
    for name in ('dataset','obs-product','baseline'):parser.add_argument('--'+name,required=True)
    parser.add_argument('--compare',nargs='+',required=True)
    parser.add_argument('--metrics',nargs='+',default=DEFAULT_METRICS)
    parser.add_argument('--start-date',default='1990-01-01');parser.add_argument('--end-date',default='1990-12-31')
    parser.add_argument('--station-set-mode',choices=('all_common','pairwise','per_model'),default='all_common')
    parser.add_argument('--filter-mode',choices=('missing_rate','min_years','none'),default='missing_rate')
    parser.add_argument('--max-missing-frac',type=float,default=.2);parser.add_argument('--min-valid-years',type=float,default=2.)
    parser.add_argument('--improvement-mode',choices=('imi','delta'),default='imi')
    parser.add_argument('--improvement-root',type=Path);parser.add_argument('--x-ranges',nargs='*',default=[])
    parser.add_argument('--improvement-range',default='-1:1');parser.add_argument('--columns',type=int,choices=(1,2,3),default=2)
    parser.add_argument('--overwrite',choices=('true','false'),default='false')
    args=vars(parser.parse_args(argv));args['overwrite']=args['overwrite']=='true'
    try:run(**args)
    except (ValueError,OSError,KeyError,RuntimeError,TypeError) as exc:
        print(f'ERROR: {exc}',file=sys.stderr);return 1
    return 0


if __name__=='__main__':sys.exit(main())
