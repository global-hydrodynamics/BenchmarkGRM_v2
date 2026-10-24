#!/usr/bin/env python3
"""Paired station Metrics scatter plots; no metric or IMI recalculation."""
import argparse
import csv
from dataclasses import dataclass, asdict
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
from matplotlib.lines import Line2D
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from analysis.scripts.score_table_summary import read_selection, station_sets, integer, provenance_path
from analysis.scripts.plot_metrics_cdf_pdf import load_metrics, LABELS, ALIASES
from metrics.scripts.calc_improvement import numeric, source_digest
from metrics.scripts.improvement_functions import REGISTRY
from map.scripts.calc_subbasin import check_targets, publish_files

VERSION = 'station-metrics-scatter-v1'
DEFAULT_METRICS = ('kge', 'NS', 'correlation', 'rmse_nor', 'pc_max', 'pc_bias')


@dataclass(frozen=True)
class DisplayRule:
    label: str
    transform: str
    direction: str


# Reuse the Metrics registry/aliases, but never its IMI score transformation.
DISPLAY_RULES = {
    name: DisplayRule(LABELS.get(name, name),
        'abs' if name.startswith('pc_') or name in ('rv', 'bias') else 'identity',
        'lower' if rule.transformation != 'identity' else 'higher')
    for name, rule in REGISTRY.items()
}
DISPLAY_RULES['kge'] = DisplayRule('KGE', 'identity', 'higher')
DISPLAY_RULES['NS'] = DisplayRule('NSE', 'identity', 'higher')
DISPLAY_RULES['rmse'] = DisplayRule('RMSE', 'identity', 'lower')
SCATTER_ALIASES = {'nse': 'NS', **ALIASES, **{n.casefold(): n for n in DISPLAY_RULES}, 'rmse': 'rmse'}
SUMMARY_FIELDS = ('metric metric_label metric_transform improvement_direction baseline_experiment '
    'comparison_experiment n_paired n_improved n_deteriorated n_tied fraction_improved '
    'fraction_deteriorated fraction_tied median_baseline median_comparison '
    'median_delta_improvement mean_delta_improvement axis_min axis_max n_outside_axis').split()
STATION_FIELDS = ('station_id metric baseline_experiment comparison_experiment baseline_raw_value '
    'comparison_raw_value baseline_plotted_value comparison_plotted_value raw_delta '
    'delta_improvement improvement_status within_plot_range').split()


def metric_list(values):
    try:
        names = [SCATTER_ALIASES[v.casefold()] for v in values]
    except KeyError as exc:
        raise ValueError(f'Unknown Metrics name: {exc.args[0]}') from None
    if not names or len(set(names)) != len(names):
        raise ValueError('Metrics must be nonempty and unique after alias resolution')
    return names


def limits(spec):
    try:
        lo, hi = map(float, spec.split(':'))
    except (ValueError, AttributeError):
        raise ValueError('Axis bounds must be finite min:max') from None
    if not np.isfinite([lo, hi]).all() or lo >= hi:
        raise ValueError('Axis bounds must be finite and increasing')
    return lo, hi


def fixed_ranges(specs):
    result = {}
    for spec in specs:
        alias, bounds = spec.split(':', 1)
        name = metric_list([alias])[0]
        if name in result:
            raise ValueError('Duplicate fixed range after alias resolution')
        result[name] = limits(bounds)
    return result


def axis_limits(values, mode='auto', fixed=None, percentiles=(1., 99.)):
    values = np.asarray(values, dtype='f8')
    values = values[np.isfinite(values)]
    if mode == 'fixed':
        if fixed is None:
            raise ValueError('Fixed mode requires bounds for every requested metric')
        return limits(':'.join(map(str, fixed)))
    if mode not in ('auto', 'percentile'):
        raise ValueError('Unknown axis mode')
    if mode == 'percentile' and not (0 <= percentiles[0] < percentiles[1] <= 100):
        raise ValueError('Axis percentiles must satisfy 0 <= low < high <= 100')
    if not len(values):
        return -1., 1.
    lo, hi = np.percentile(values, percentiles) if mode == 'percentile' else (values.min(), values.max())
    if lo == hi:
        pad = max(abs(float(lo))*.05, .1)
    else:
        pad = (np.longdouble(hi)-np.longdouble(lo))*.04 if mode == 'auto' else 0
    bound = np.longdouble(np.finfo('f8').max)
    result = float(max(-bound, np.longdouble(lo)-pad)), float(min(bound, np.longdouble(hi)+pad))
    if result[0] >= result[1]:
        raise ValueError('Unrepresentable axis range')
    return result


def transformed(metric, value):
    return abs(value) if DISPLAY_RULES[metric].transform == 'abs' else value


def summarize(tables, selected, *, baseline, compare, metrics, mode='all_common',
              axis_mode='auto', ranges=None, percentiles=(1., 99.)):
    _, paired, matched = station_sets(selected, tables, baseline, compare, mode)
    summary, station_rows, panels = [], [], {}
    for metric in metrics:
        rule = DISPLAY_RULES[metric]
        ids_by_model = {name: [i for i in paired[name]
            if np.isfinite(numeric(tables[baseline][i][metric])) and np.isfinite(numeric(tables[name][i][metric]))]
            for name in compare}
        if mode == 'all_common':
            common = set.intersection(*(set(ids) for ids in ids_by_model.values()))
            ids_by_model = {name: [i for i in selected if i in common] for name in compare}
        # Pool each (experiment, station) once: baseline is not weighted twice.
        pool = {(baseline, i): transformed(metric, numeric(tables[baseline][i][metric]))
                for ids in ids_by_model.values() for i in ids}
        pool.update({(name, i): transformed(metric, numeric(tables[name][i][metric]))
                     for name, ids in ids_by_model.items() for i in ids})
        lo, hi = axis_limits(list(pool.values()), axis_mode, (ranges or {}).get(metric), percentiles)
        panels[metric] = dict(axis_min=lo, axis_max=hi, station_ids=ids_by_model)
        # Preserve inclusive auto axes while making a dense central cloud legible.
        if axis_mode == 'auto' and len(pool) >= 10:
            zlo, zhi = axis_limits(list(pool.values()), 'percentile', percentiles=(5.,95.))
            if zhi-zlo < .2*(hi-lo):
                panels[metric]['zoom_view'] = dict(axis_min=zlo, axis_max=zhi, percentiles=[5,95],
                                                   n_outside_axis={})
        for name, ids in ids_by_model.items():
            braw = np.array([numeric(tables[baseline][i][metric]) for i in ids])
            craw = np.array([numeric(tables[name][i][metric]) for i in ids])
            b = np.abs(braw) if rule.transform == 'abs' else braw.copy()
            c = np.abs(craw) if rule.transform == 'abs' else craw.copy()
            with np.errstate(over='ignore', invalid='ignore'):
                raw_delta = craw-braw
                delta = c-b if rule.direction == 'higher' else b-c
            if not np.isfinite(delta).all() or not np.isfinite(raw_delta).all():
                raise ValueError('Paired score differences overflow float64; no scores were clipped')
            inside = (b >= lo) & (b <= hi) & (c >= lo) & (c <= hi)
            if 'zoom_view' in panels[metric]:
                zoom = panels[metric]['zoom_view']
                zoom['n_outside_axis'][name] = int(np.sum((b<zoom['axis_min']) | (b>zoom['axis_max']) |
                                                          (c<zoom['axis_min']) | (c>zoom['axis_max'])))
            n = len(ids)
            positive, negative, tied = (int(np.sum(delta > 0)), int(np.sum(delta < 0)), int(np.sum(delta == 0)))
            med = lambda a: float(np.median(a)) if n else float('nan')
            summary.append(dict(metric=metric, metric_label=rule.label, metric_transform=rule.transform,
                improvement_direction=rule.direction, baseline_experiment=baseline, comparison_experiment=name,
                n_paired=n, n_improved=positive, n_deteriorated=negative, n_tied=tied,
                fraction_improved=positive/n if n else float('nan'),
                fraction_deteriorated=negative/n if n else float('nan'), fraction_tied=tied/n if n else float('nan'),
                median_baseline=med(b), median_comparison=med(c), median_delta_improvement=med(delta),
                mean_delta_improvement=float(np.mean(delta)) if n else float('nan'),
                axis_min=lo, axis_max=hi, n_outside_axis=int(np.sum(~inside))))
            for j, ident in enumerate(ids):
                station_rows.append(dict(station_id=ident, metric=metric, baseline_experiment=baseline,
                    comparison_experiment=name, baseline_raw_value=braw[j], comparison_raw_value=craw[j],
                    baseline_plotted_value=b[j], comparison_plotted_value=c[j], raw_delta=raw_delta[j],
                    delta_improvement=delta[j], improvement_status='improved' if delta[j]>0 else 'deteriorated' if delta[j]<0 else 'tied',
                    within_plot_range=bool(inside[j])))
    return summary, station_rows, dict(panels=panels, matched=matched)


def short_name(name):
    return {'glb_15min_kine': 'Kinematic', 'glb_15min_full': 'Full', 'glb_15min_nofld': 'NoFLD'}.get(name, name)


def style(name, position):
    index = {'glb_15min_full': 0, 'glb_15min_nofld': 1}.get(name, position % 4)
    return ['#2878b5', '#c64747', '#339966', '#8855aa'][index], ['o', '^', 's', 'D'][index]


def draw_pdf(summary, values, metadata, path, *, metrics, baseline, compare, columns=3,
             show_fraction=True, show_median=False):
    nrows = math.ceil(len(metrics)/columns)
    fig, axes = plt.subplots(nrows, columns, figsize=(12.6, 3.45*nrows+1.55), squeeze=False)
    fig.suptitle('Daily discharge performance | Station-level comparisons', fontsize=16, y=.978)
    fig.text(.5, .932, f'{metadata["observation_product"]} | {metadata["start_date"]} to {metadata["end_date"]} | '
             f'{short_name(baseline)} baseline | {metadata["n_observation_selected"]} observation-selected stations',
             ha='center', fontsize=10)
    handles = [Line2D([], [], color=style(name,j)[0], marker=style(name,j)[1], linestyle='', markersize=6,
                      label=short_name(name)) for j, name in enumerate(compare)]
    fig.legend(handles=handles, loc='upper center', bbox_to_anchor=(.5,.914), ncol=len(compare), frameon=False, fontsize=10)
    for panel, (ax, metric) in enumerate(zip(axes.flat, metrics)):
        rule = DISPLAY_RULES[metric]
        lo, hi = metadata['station_sets']['panels'][metric]['axis_min'], metadata['station_sets']['panels'][metric]['axis_max']
        ax.fill_between([lo,hi], [lo,hi] if rule.direction=='higher' else [lo,lo],
                        [hi,hi] if rule.direction=='higher' else [lo,hi], color='#eaf3ea', zorder=0)
        ax.plot([lo,hi], [lo,hi], color='#777777', lw=.9, zorder=1)
        notes = []
        for j, name in enumerate(compare):
            points = [r for r in values if r['metric']==metric and r['comparison_experiment']==name]
            row = next(r for r in summary if r['metric']==metric and r['comparison_experiment']==name)
            ax.scatter([r['baseline_plotted_value'] for r in points], [r['comparison_plotted_value'] for r in points],
                       s=23, color=style(name,j)[0], marker=style(name,j)[1], alpha=.58, linewidths=.3, zorder=3)
            note = f'{short_name(name)}: N={row["n_paired"]}'
            if show_fraction:
                note += f', improved {row["fraction_improved"]:.0%}' if row['n_paired'] else ', improved n/a'
            if show_median:
                note += f', median Δ={row["median_delta_improvement"]:.3g}'
            if row['n_outside_axis']:
                note += f' ({row["n_outside_axis"]} outside)'
            notes.append(note)
        ax.set_xlim(lo,hi); ax.set_ylim(lo,hi); ax.set_aspect('equal', adjustable='box')
        label = f'|{rule.label}|' if rule.transform=='abs' else rule.label
        ax.set_title(f'({chr(97+panel)}) {label} '+(r'$\uparrow$' if rule.direction=='higher' else r'$\downarrow$'), loc='left', fontsize=11)
        ax.text(.025,.975,'\n'.join(notes), transform=ax.transAxes, va='top', fontsize=8,
                bbox=dict(facecolor='white', alpha=.83, edgecolor='none', pad=2), zorder=5)
        zoom = metadata['station_sets']['panels'][metric].get('zoom_view')
        if zoom:
            za = ax.inset_axes([.48,.08,.47,.47])
            zl, zh = zoom['axis_min'], zoom['axis_max']
            za.fill_between([zl,zh], [zl,zh] if rule.direction=='higher' else [zl,zl],
                            [zh,zh] if rule.direction=='higher' else [zl,zh], color='#eaf3ea')
            za.plot([zl,zh],[zl,zh],color='#777777',lw=.6)
            for j,name in enumerate(compare):
                points=[r for r in values if r['metric']==metric and r['comparison_experiment']==name]
                color,marker=style(name,j)
                za.scatter([r['baseline_plotted_value'] for r in points], [r['comparison_plotted_value'] for r in points],
                           s=10,color=color,marker=marker,alpha=.58,linewidths=.2)
            za.set_xlim(zl,zh);za.set_ylim(zl,zh);za.set_aspect('equal',adjustable='box')
            za.tick_params(labelsize=6,width=.5,pad=1)
            za.locator_params(axis='both',nbins=3)
            za.set_title('5–95% zoom', fontsize=6, pad=3)
            for spine in za.spines.values():spine.set_linewidth(.5)
        ax.tick_params(labelsize=8, width=.6)
        for spine in ax.spines.values(): spine.set_linewidth(.6)
    for ax in axes.flat[len(metrics):]: ax.set_visible(False)
    fig.text(.5,.036, f'X = {short_name(baseline)} (baseline); Y = comparison experiment. '
             'Green: improvement; arrows: better score direction. Ties are not improvements.', ha='center', fontsize=9)
    if any('zoom_view' in panel for panel in metadata['station_sets']['panels'].values()):
        fig.text(.5,.016,'Insets show central pooled 5–95% limits only; all paired points remain in statistics and on main axes.',
                 ha='center',fontsize=8,color='#555555')
    fig.subplots_adjust(left=.06, right=.98, bottom=.10, top=.845, wspace=.30, hspace=.27)
    fig.savefig(path, format='pdf', metadata={'Title':'Station-level Metrics scatter comparisons'})
    plt.close(fig)


def write_csv(path, rows, fields):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n'); writer.writeheader()
        writer.writerows({k: '' if isinstance(v,(float,np.floating)) and not np.isfinite(v) else v for k,v in row.items()} for row in rows)


def run(*, selection_file, selection_summary, metrics_root, dataset, obs_product, baseline, compare, output_dir,
        start='1990-01-01', end='1990-12-31', metrics=DEFAULT_METRICS, mode='all_common',
        filter_mode='missing_rate', max_missing_frac=.2, min_valid_years=2., axis_mode='auto',
        ranges=None, percentiles=(1.,99.), columns=3, show_fraction=True, show_median=False, overwrite=False):
    if columns < 1 or columns > 6:
        raise ValueError('Columns must be between 1 and 6')
    metrics = metric_list(metrics)
    # Validate percentiles even when another axis mode is selected.
    if not (len(percentiles)==2 and 0<=percentiles[0]<percentiles[1]<=100):
        raise ValueError('Percentiles must satisfy 0 <= low < high <= 100')
    ranges = ranges or {}
    if axis_mode=='fixed' and not set(metrics)<=set(ranges):
        raise ValueError('Fixed mode requires bounds for every requested metric')
    paths = [Path(selection_file),Path(selection_summary),
             *(Path(metrics_root)/n/f'{obs_product}_daily_metrics{suffix}' for n in [baseline,*compare] for suffix in ('.csv','.nc'))]
    inputs = [dict(path=provenance_path(p),sha256=source_digest(p)) for p in paths]
    tables, attrs, sources = load_metrics(metrics_root, dataset, obs_product, baseline, compare, start, end)
    selection, settings, selected = read_selection(selection_file, selection_summary)
    expected = dict(dataset=dataset, observation_product=obs_product, start_date=start, end_date=end,
                    filter_mode=filter_mode, max_missing_rate=max_missing_frac, min_valid_years=min_valid_years)
    if any(settings.get(k)!=v for k,v in expected.items()):
        raise ValueError('Saved station selection does not match requested product/period/filter settings')
    for table in tables.values():
        if not set(table)<=set(selection):
            raise ValueError('Metrics IDs absent from saved station selection')
        for ident,row in table.items():
            source = selection[ident]
            if (integer(row['n_expected']),integer(row['n_valid_obs'])) != (integer(source['n_expected']),integer(source['n_valid_obs'])):
                raise ValueError('Metrics observation counts disagree with station selection')
    rows, values, sets = summarize(tables,selected,baseline=baseline,compare=compare,metrics=metrics,mode=mode,
                                  axis_mode=axis_mode,ranges=ranges,percentiles=percentiles)
    for metric, panel in sets['panels'].items():
        panel['n_outside_axis'] = {r['comparison_experiment']:r['n_outside_axis'] for r in rows if r['metric']==metric}
    try:
        commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    except (OSError,subprocess.CalledProcessError): commit=None
    metadata=dict(schema_version=VERSION,dataset=dataset,observation_product=obs_product,metric_profile='daily',
        start_date=start,end_date=end,baseline_experiment=baseline,comparison_experiments=list(compare),
        station_set_mode=mode,n_observation_selected=len(selected),selected_station_ids=selected,
        selection_settings=settings,station_sets=sets,inputs=inputs,metrics_attributes=attrs,
        metric_definitions={m:asdict(DISPLAY_RULES[m]) for m in metrics},
        improvement_policy='higher: comparison-baseline; lower: baseline-comparison, after display transform; no IMI',
        tie_policy='Exact zero difference; no tolerance, ties included in denominator',
        axis_configuration=dict(mode=axis_mode,fixed=ranges,percentiles=list(percentiles),
            pooling='Each finite experiment/station plotted value once; baseline not duplicated across comparisons',
            clipping='Display only; all paired finite points remain in statistics'),
        sample_day_policy='Saved per-experiment metrics; common station IDs do not establish identical valid-day sets',
        display=dict(columns=columns,show_improved_fraction=show_fraction,show_median_delta=show_median,
                     styles={name:dict(color=style(name,j)[0],marker=style(name,j)[1]) for j,name in enumerate(compare)}),
        source_commit=commit,implementation_sha256={provenance_path(p):source_digest(p) for p in
            (Path(__file__),ROOT/'analysis/scripts/score_table_summary.py',ROOT/'analysis/scripts/plot_metrics_cdf_pdf.py',ROOT/'metrics/scripts/calc_improvement.py')},
        software=dict(python=platform.python_version(),**{n:importlib.metadata.version(n) for n in ('numpy','matplotlib','scipy','netCDF4')}))
    out=Path(output_dir)
    targets=[out/'metrics_scatter_summary.csv',out/'metrics_scatter_station_values.csv',out/'metrics_scatter_metadata.json',out/'figure/metrics_scatter.pdf']
    if any(t.resolve()==p.resolve() for t in targets for p in paths):
        raise ValueError('Output overlaps an input')
    if (out/'figure').is_symlink(): raise ValueError('Symlinked figure directory refused')
    check_targets(targets,overwrite)
    out.mkdir(parents=True,exist_ok=True)
    lock=out/'.scatter.lock';lock.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix='.scatter-',dir=out) as directory:
            staging=[Path(directory)/p.name for p in targets]
            write_csv(staging[0],rows,SUMMARY_FIELDS);write_csv(staging[1],values,STATION_FIELDS)
            staging[2].write_text(json.dumps(metadata,indent=2,allow_nan=False)+'\n')
            draw_pdf(rows,values,metadata,staging[3],metrics=metrics,baseline=baseline,compare=compare,
                     columns=columns,show_fraction=show_fraction,show_median=show_median)
            if any(source_digest(p)!=record['sha256'] for p,record in zip(paths,inputs)):
                raise ValueError('An input changed during scatter generation')
            publish_files(list(zip(staging,targets)),overwrite)
    finally: lock.rmdir()
    print(f'Scatter: {len(selected)} observation-selected; {len(rows)} summaries; {len(values)} paired points')
    return targets


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ('selection-file','selection-summary','metrics-root','output-dir'):p.add_argument('--'+flag,type=Path,required=True)
    p.add_argument('--dataset',required=True);p.add_argument('--obs-product',required=True)
    p.add_argument('--metric-profile',choices=['daily'],default='daily')
    p.add_argument('--baseline',default='glb_15min_kine');p.add_argument('--compare',nargs='+',required=True)
    p.add_argument('--start',default='1990-01-01');p.add_argument('--end',default='1990-12-31')
    p.add_argument('--metrics',nargs='+',default=list(DEFAULT_METRICS));p.add_argument('--mode',choices=['all_common','pairwise','per_model'],default='all_common')
    p.add_argument('--filter-mode',choices=['missing_rate','min_years','none'],default='missing_rate')
    p.add_argument('--max-missing-frac',type=float,default=.2);p.add_argument('--min-valid-years',type=float,default=2.)
    p.add_argument('--axis-mode',choices=['auto','fixed','percentile'],default='auto')
    p.add_argument('--axis-ranges',nargs='*',default=[]);p.add_argument('--axis-percentiles',default='1:99')
    p.add_argument('--columns',type=int,default=3)
    p.add_argument('--show-fraction',choices=['true','false'],default='true');p.add_argument('--show-median',choices=['true','false'],default='false')
    p.add_argument('--overwrite',action='store_true')
    a=vars(p.parse_args(argv));a.pop('metric_profile')
    try:
        a['metrics']=metric_list(a['metrics']);a['ranges']=fixed_ranges(a.pop('axis_ranges'))
        a['percentiles']=limits(a.pop('axis_percentiles'));a['show_fraction']=a['show_fraction']=='true';a['show_median']=a['show_median']=='true'
        run(**a)
    except (ValueError,OSError,KeyError,RuntimeError) as e:p.exit(1,f'ERROR: {e}\n')
    return 0


if __name__=='__main__':sys.exit(main())
