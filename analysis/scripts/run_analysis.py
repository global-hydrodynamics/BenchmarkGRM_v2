#!/usr/bin/env python3
"""Shared dataset-independent unweighted and area-class-balanced entrypoints."""
import argparse
import csv
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from analysis.scripts import score_table_summary as score
from analysis.scripts import plot_metrics_cdf_pdf as cdf
from analysis.scripts import area_weights as aw
from metrics.scripts.calc_improvement import source_digest
from map.scripts.calc_subbasin import check_targets, publish_files


def write_csv(path, rows, fields):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
        writer.writeheader(); writer.writerows(rows)


def run(*, workflow, dataset, obs_product, baseline, compare, start_date, end_date,
        metrics_root=None, improvement_root=None, output_dir=None, obs_input_dir=None,
        selection_file=None, selection_summary=None, matchup_root=None,
        station_set_mode='all_common', c2_profile='paper_signed',
        area_source='grdc', area_bins=aw.DEFAULT_BINS, weight_mode=aw.SCHEME,
        weight_aggregation='both', filter_mode='missing_rate', max_missing_frac=.2,
        min_valid_years=2., metrics=('kge','NS','Corr','RMSE_nor','pbias(max)','pbias(mean)'),
        cdf_metrics=cdf.DEFAULT_METRICS, improvement_mode='imi', x_ranges=(), improvement_range='-1:1',
        cdf_columns=2, scatter_columns=3, scatter_axis_mode='auto', scatter_ranges=(),
        axis_percentiles=(1.,99.), show_fraction=True, show_median=False,
        bin_mode='fixed_log', quantile_bins=4, min_bin_count=5, area_columns=2,
        show_outliers=True, area_abs_axis_mode='auto', area_imi_axis_mode='auto',
        area_abs_ranges=(), area_imi_ranges=(), symmetric_imi=False,
        map_dir=None, subbasin_file='subbasin.bin', map_projection='robinson',
        map_crop_mode='land_optimized', map_crop_margin=.005, map_central_longitude=0.,
        river_min_uparea_km2=50000., overwrite=False):
    if workflow not in ('unweighted','weighted'):
        raise ValueError('Unknown analysis workflow')
    metrics_root = Path(metrics_root) if metrics_root else ROOT/'metrics'/dataset
    improvement_root = Path(improvement_root) if improvement_root else metrics_root/'comparison'/f'{obs_product}_daily'
    output = Path(output_dir) if output_dir else ROOT/'analysis'/dataset/f'{obs_product}_daily'
    selection_file = Path(selection_file) if selection_file else output/'station_selection.csv'
    selection_summary = Path(selection_summary) if selection_summary else output/'station_selection_summary.json'
    common = dict(dataset=dataset, obs_product=obs_product, baseline=baseline,
                  compare=list(compare), metrics_root=metrics_root, output_dir=output, overwrite=overwrite)
    # Fail early on stale/incompatible saved results; never recalculate Metrics/IMI.
    tables, _, sources = cdf.load_metrics(metrics_root,dataset,obs_product,baseline,compare,start_date,end_date)
    if improvement_mode == 'imi' or workflow == 'unweighted':
        _, more = cdf.read_saved_imi(improvement_root,tables,baseline,compare,obs_product,
                                    metrics_root,cdf.metric_list(list(dict.fromkeys([*metrics,*cdf_metrics]))),start_date,end_date)
        sources.extend(more)
    if workflow == 'unweighted':
        from analysis.scripts import select_stations, plot_metrics_scatter_pdf as scatter, plot_metrics_by_area_pdf as area
        observation = Path(obs_input_dir) if obs_input_dir else ROOT/'observation'/'sample_discharge'/obs_product/'processed'
        # Selection is the first publishing step and all consumers share this mask.
        if selection_file != output/'station_selection.csv' or selection_summary != output/'station_selection_summary.json':
            raise ValueError('Unweighted selection outputs must be inside OUTPUT_DIR')
        select_stations.run(obs_file=observation/'discharge.nc', stations_file=observation/'stations.csv',
            output_dir=output,start_date=start_date,end_date=end_date,dataset=dataset,obs_product=obs_product,
            filter_mode=filter_mode,max_missing_rate=max_missing_frac,min_valid_years=min_valid_years,
            metrics_csv=[Path(metrics_root)/n/f'{obs_product}_daily_metrics.csv' for n in [baseline,*compare]],
            map_dir=map_dir,subbasin_file=subbasin_file,map_projection=map_projection,map_crop_mode=map_crop_mode,
            map_crop_margin=map_crop_margin,map_central_longitude=map_central_longitude,
            river_min_uparea_km2=river_min_uparea_km2,overwrite=overwrite)
    selection, settings, selected = score.read_selection(selection_file,selection_summary)
    if any(settings.get(k) != v for k,v in dict(dataset=dataset,observation_product=obs_product,
                                                start_date=start_date,end_date=end_date).items()):
        raise ValueError('Saved station selection dataset/product/period mismatch')
    # Weighted mode inherits the saved observation filter; never creates a new mask.
    if workflow == 'weighted':
        filter_mode, max_missing_frac, min_valid_years = (settings['filter_mode'],settings['max_missing_rate'],settings['min_valid_years'])
    mask = dict(selection_file=selection_file,selection_summary=selection_summary)
    score_options = dict(**common,**mask,selection_mode=station_set_mode,c2_profile=c2_profile)
    cdf_options = dict(**common,**mask,start_date=start_date,end_date=end_date,metrics=cdf_metrics,
        station_set_mode=station_set_mode,filter_mode=filter_mode,max_missing_frac=max_missing_frac,
        min_valid_years=min_valid_years,improvement_mode=improvement_mode,improvement_root=improvement_root,
        x_ranges=x_ranges,improvement_range=improvement_range,columns=cdf_columns)
    if workflow == 'unweighted':
        score.run(**score_options)
        cdf.run(**cdf_options)
        diagnostics = dict(**common,**mask,start=start_date,end=end_date,metrics=metrics,mode=station_set_mode,
                           filter_mode=filter_mode,max_missing_frac=max_missing_frac,min_valid_years=min_valid_years)
        scatter.run(**diagnostics,axis_mode=scatter_axis_mode,ranges=scatter.fixed_ranges(scatter_ranges),
                    percentiles=axis_percentiles,columns=scatter_columns,show_fraction=show_fraction,show_median=show_median)
        area.run(**diagnostics,improvement_root=improvement_root,area_source=area_source,matchup_root=matchup_root,
            bin_mode=bin_mode,area_bins=area_bins,quantile_bins=quantile_bins,min_bin_count=min_bin_count,
            columns=area_columns,show_outliers=show_outliers,abs_axis_mode=area_abs_axis_mode,
            imi_axis_mode=area_imi_axis_mode,abs_ranges=area.fixed_ranges(area_abs_ranges),
            imi_ranges=area.fixed_ranges(area_imi_ranges),axis_percentiles=axis_percentiles,symmetric_imi=symmetric_imi)
        return
    if weight_mode != aw.SCHEME:
        raise ValueError('WEIGHT_MODE must be area_class_balanced')
    context = aw.prepare(selection,selected,source=area_source,edges=area_bins,matchup_root=matchup_root,
                         experiments=[baseline,*compare],dataset=dataset,obs_product=obs_product)
    if (output/'figure').is_symlink() or output.is_symlink():
        raise ValueError('Symlinked analysis output directories refused')
    output.mkdir(parents=True,exist_ok=True)
    lock = output/'.analysis-weighted.lock'; lock.mkdir()
    try:
        snapshot = {Path(p): source_digest(p) for p in [*sources,selection_file,selection_summary,
                                                      *(r['path'] for r in context['inputs'])]}
        with tempfile.TemporaryDirectory(prefix='.analysis-weighted-',dir=output) as directory:
            work = Path(directory)
            _, score_metadata = score.run(**dict(score_options,output_dir=work,overwrite=False),
                                           weighting=context,weight_aggregation=weight_aggregation)
            _, cdf_metadata = cdf.run(**dict(cdf_options,output_dir=work,overwrite=False),weighting=context)
            write_csv(work/'area_class_weights.csv',context['nominal'],aw.NOMINAL_FIELDS)
            write_csv(work/'area_class_weight_summary.csv',
                      [*score_metadata['weight_diagnostics'],*cdf_metadata['weight_diagnostics']],aw.SUMMARY_FIELDS)
            files = sorted(p for p in work.rglob('*') if p.is_file())
            pairs = [(p,output/p.relative_to(work)) for p in files]
            if any(target.resolve() in {p.resolve() for p in snapshot} for _,target in pairs):
                raise ValueError('Weighted output overlaps input')
            check_targets([target for _,target in pairs],overwrite)
            if any(source_digest(p)!=digest for p,digest in snapshot.items()):
                raise ValueError('An analysis input changed during the weighted workflow')
            publish_files(pairs,overwrite)
    finally:
        lock.rmdir()
    print(f'Weighted analysis: {output}; nominal eligible={len(context["assignments"])}/{len(selected)}')


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workflow',choices=('unweighted','weighted'),required=True)
    for name in ('dataset','obs-product','baseline','start-date','end-date'):
        p.add_argument('--'+name,required=True)
    p.add_argument('--compare',nargs='+',required=True)
    for name in ('metrics-root','improvement-root','output-dir','obs-input-dir','selection-file','selection-summary','matchup-root'):
        p.add_argument('--'+name,type=Path)
    p.add_argument('--vis-map-dir','--map-dir',dest='map_dir',type=Path)
    p.add_argument('--station-set-mode',choices=score.SET_MODES,default='all_common')
    p.add_argument('--c2-profile',choices=score.C2_PROFILES,default='paper_signed')
    p.add_argument('--area-source',choices=('grdc','model','grdc_with_model_fallback'),default='grdc')
    p.add_argument('--area-bins',nargs='+',type=float,default=aw.DEFAULT_BINS)
    p.add_argument('--weight-mode',choices=(aw.SCHEME,),default=aw.SCHEME)
    p.add_argument('--weight-aggregation',choices=('mean','median','both'),default='both')
    p.add_argument('--filter-mode',choices=('missing_rate','min_years','none'),default='missing_rate')
    p.add_argument('--max-missing-frac',type=float,default=.2);p.add_argument('--min-valid-years',type=float,default=2.)
    p.add_argument('--metrics',nargs='+',default=['kge','NS','Corr','RMSE_nor','pbias(max)','pbias(mean)'])
    p.add_argument('--cdf-metrics',nargs='+',default=cdf.DEFAULT_METRICS)
    p.add_argument('--improvement-mode',choices=('imi','delta'),default='imi')
    p.add_argument('--improvement-range',default='-1:1')
    for name in ('x-ranges','scatter-ranges','area-abs-ranges','area-imi-ranges'):
        p.add_argument('--'+name,nargs='*',default=[])
    for name,default in [('cdf-columns',2),('scatter-columns',3),('area-columns',2),('quantile-bins',4),('min-bin-count',5)]:
        p.add_argument('--'+name,type=int,default=default)
    p.add_argument('--axis-percentiles',default='1:99')
    for name in ('scatter-axis-mode','area-abs-axis-mode','area-imi-axis-mode'):
        p.add_argument('--'+name,choices=('auto','fixed','percentile'),default='auto')
    p.add_argument('--bin-mode',choices=('fixed_log','quantile'),default='fixed_log')
    for name,default in [('show-fraction','true'),('show-median','false'),('show-outliers','true'),('symmetric-imi','false'),('overwrite','false')]:
        p.add_argument('--'+name,choices=('true','false'),default=default)
    p.add_argument('--subbasin-file',default='subbasin.bin');p.add_argument('--map-projection',default='robinson',choices=('robinson','platecarree'))
    p.add_argument('--map-crop-mode',default='land_optimized',choices=('land_optimized','full'))
    p.add_argument('--map-crop-margin',type=float,default=.005);p.add_argument('--map-central-longitude',type=float,default=0.)
    p.add_argument('--river-min-uparea-km2',type=float,default=50000.)
    args=vars(p.parse_args(argv))
    for name in ('show_fraction','show_median','show_outliers','symmetric_imi','overwrite'):
        args[name]=args[name]=='true'
    try:
        args['axis_percentiles']=tuple(map(float,args['axis_percentiles'].split(':')))
        run(**args)
    except (ValueError,OSError,KeyError,RuntimeError,TypeError) as exc:
        print(f'ERROR: {exc}',file=sys.stderr);return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
