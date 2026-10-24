#!/usr/bin/env python3
"""Median Score table summaries from saved Metrics and the v2 observation mask."""
import argparse
import csv
import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

import numpy as np
from scipy.stats import percentileofscore

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from metrics.scripts.calc_improvement import (read_rows, read_metrics, numeric,
                                            validate_experiments, source_digest)
from metrics.scripts.metric_functions import METRIC_NAMES
from metrics.scripts.output_writers import validate_product
from analysis.scripts.select_stations import select_station
from map.scripts.calc_subbasin import check_targets, publish_files

VERSION = 'zhou-score_table-median-v1'
LEGACY_INDEX = (0, 1, 4, 2, 7, 6, 8, 9, 10, 11, 12, 13)
METRICS = ('pc_max', 'pc_min', 'pc_bias', 'pc_amplitude', 'rv', 'rmse_nor',
           'correlation', 'NS', 'kge', 'corr_RM', 'NS_RM', 'kge_RM')
LABELS = ('pbias(max)', 'pbias(min)', 'pbias(mean)', 'pbias(ampli)', 'pbias(std)',
          'RMSE_nor', 'Corr', 'NS', 'kge', 'Corr_RM', 'NS_RM', 'kge_RM')
ERROR_METRICS = frozenset(METRICS[:6])
C2_PROFILES = ('paper_signed', 'legacy_score_table_abs')
# Input compatibility for existing saved shell settings; use the new name in outputs.
C2_PROFILE_ALIASES = {'legacy_figure6_abs': 'legacy_score_table_abs'}
SET_MODES = ('all_common', 'pairwise', 'per_model')
STATUSES = {'ok', 'partial_metrics', 'insufficient_pairs', 'no_valid_pairs', 'missing_model_station'}
if tuple(METRIC_NAMES[i] for i in LEGACY_INDEX) != METRICS:
    raise RuntimeError('Score table mapping no longer matches the daily metric registry')


def comparison_values(metric, baseline, comparison, c2_profile='paper_signed'):
    """Return unclipped improvement-positive C1, explicit Score table C2, and Legacy C3.

    C3 queries each finite comparison against all finite baseline values within
    the configured station set; unlike C1/C2, baseline_i is not used by C3.
    """
    c2_profile = C2_PROFILE_ALIASES.get(c2_profile, c2_profile)
    if metric not in METRICS or c2_profile not in C2_PROFILES:
        raise ValueError('Unknown Score table metric or C2 profile')
    b, c = np.asarray(baseline, dtype='f8'), np.asarray(comparison, dtype='f8')
    if b.ndim != 1 or b.shape != c.shape:
        raise ValueError('Equally sized one-dimensional station arrays required')
    lower = metric in ERROR_METRICS
    pair = np.isfinite(b) & np.isfinite(c)
    c1, c2, c3 = (np.full(b.shape, np.nan) for _ in range(3))
    with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
        c1[pair] = (np.abs(b)-np.abs(c))[pair] if lower else (c-b)[pair]
        # Legacy summary applies abs even to signed category-2 efficiencies.
        bb, cc = (np.abs(b), np.abs(c)) if lower or c2_profile == 'legacy_score_table_abs' else (b, c)
        denominator = (0. if lower else 1.)-bb
        valid = pair & (denominator != 0)
        c2[valid] = ((cc-bb)/denominator)[valid]
    distribution = np.abs(b[np.isfinite(b)]) if lower else b[np.isfinite(b)]
    if len(distribution):
        query = np.isfinite(c)
        c3[query] = percentileofscore(distribution, np.abs(c[query]) if lower else c[query],
                                    kind='rank', nan_policy='omit')-50.
        if lower:
            c3 *= -1
    for values in (c1, c2, c3):
        values[~np.isfinite(values)] = np.nan
    return c1, c2, c3


def integer(value):
    number = numeric(value)
    if not np.isfinite(number) or number != int(number) or number < 0:
        raise ValueError(f'Invalid nonnegative count: {value!r}')
    return int(number)


def read_selection(csv_path, summary_path):
    rows = read_rows(csv_path, ('station_id', 'selected', 'n_expected', 'n_valid_obs', 'missing_rate_obs'))
    summary = json.loads(Path(summary_path).read_text())
    if summary['schema_version'] != 'observation-availability-v1' or summary['metric_profile'] != 'daily':
        raise ValueError('Unsupported station selection schema/profile')
    included = []
    for ident, row in rows.items():
        if row['selected'] not in ('True', 'False'):
            raise ValueError('Selection mask must contain True/False')
        total, valid = integer(row['n_expected']), integer(row['n_valid_obs'])
        expected, _ = select_station(dict(n_expected=total, n_valid_obs=valid),
            filter_mode=summary['filter_mode'], max_missing_rate=summary['max_missing_rate'],
            min_valid_years=summary['min_valid_years'])
        if total != summary['n_expected'] or expected != (row['selected'] == 'True'):
            raise ValueError('Mask disagrees with saved selection settings/counts')
        if not np.isclose(numeric(row['missing_rate_obs']), 1-valid/total, rtol=0, atol=1e-12):
            raise ValueError('Selection missing rate disagrees with counts')
        if expected:
            included.append(ident)
    counts = summary['counts']
    if (counts['total'], counts['included'], counts['excluded']) != (len(rows), len(included), len(rows)-len(included)):
        raise ValueError('Selection summary counts disagree with mask')
    return rows, summary, included


def station_sets(selected, tables, baseline, comparisons, mode):
    """Model matching uses saved extraction presence, never a score threshold.

    Metrics retain absent extraction IDs as missing_model_station. No-valid-pair
    and partial-metric rows are still spatially matched and stay in the set.
    """
    if mode not in SET_MODES:
        raise ValueError('Unknown station-set mode')
    matched = {}
    for name, rows in tables.items():
        if any(row['status'] not in STATUSES for row in rows.values()):
            raise ValueError(f'Unknown Metrics status in {name}')
        matched[name] = {ident for ident in selected if ident in rows and rows[ident]['status'] != 'missing_model_station'}
    common = set(selected).intersection(*matched.values())
    if mode == 'all_common':
        absolute = {name: common for name in tables}
        paired = {name: common for name in comparisons}
    else:
        paired = {name: matched[baseline] & matched[name] for name in comparisons}
        # A single absolute panel has one baseline column. In pairwise mode it
        # uses the union of its pair sets; each comparison uses its own pair.
        absolute = ({baseline: set().union(*paired.values()), **paired} if mode == 'pairwise' else matched)
    ordered = lambda values: [ident for ident in selected if ident in values]
    return ({name: ordered(ids) for name, ids in absolute.items()},
            {name: ordered(ids) for name, ids in paired.items()},
            {name: ordered(ids) for name, ids in matched.items()})


def summarize(tables, selected, *, baseline, comparisons, selection_mode='all_common',
              c2_profile='paper_signed', selection_source='station_selection.csv', weighting=None, aggregation='median'):
    absolute, paired, matched = station_sets(selected, tables, baseline, comparisons, selection_mode)
    output, contributors, diagnostics = [], {}, []

    def values(name, ids, metric):
        return np.asarray([numeric(tables[name][ident][metric]) for ident in ids])

    def append(panel, metric, experiment, ids, data, n_reference=0):
        valid = np.isfinite(data)
        effective = []
        if weighting is None:
            aggregate = float(np.median(data[valid])) if valid.any() else float('nan')
        else:
            from analysis.scripts import area_weights as aw
            valid, weights, effective = aw.population(ids, data, weighting['assignments'])
            function = aw.weighted_mean if aggregation == 'mean' else aw.weighted_median
            aggregate = function(data[valid], weights[valid])
            for record in effective or [dict(area_class='', n_valid=0, class_total_weight=0., station_weight=0., n_represented_classes=0)]:
                diagnostics.append(dict(metric=metric, experiment_or_comparison=experiment,
                    statistic_or_panel=f'score_table/{panel}/{aggregation}', **record))
        # Correct the Legacy mismatch: its colors reverse C1 errors, while its
        # text annotations show internal improvement-positive values.
        display = -aggregate if panel == 'C1' and metric in ERROR_METRICS else aggregate
        row = dict(panel=panel, metric=metric, metric_label=LABELS[METRICS.index(metric)],
            experiment=experiment, baseline_experiment=baseline, aggregate_value=aggregate,
            display_value=display, aggregation_method=('weighted_'+aggregation if weighting is not None else 'median'), n_stations=int(valid.sum()),
            n_matched_stations=len(ids), n_baseline_distribution=n_reference,
            selection_mode=selection_mode, station_selection_source=selection_source,
            c2_profile=c2_profile)
        if weighting is not None:
            row['n_represented_classes'] = len(effective)
        output.append(row)
        contributors[f'{panel}/{metric}/{experiment}'] = [ident for ident, keep in zip(ids, valid) if keep]

    for metric in METRICS:
        for name, ids in absolute.items():
            append('absolute', metric, name, ids, values(name, ids, metric))
        for name, ids in paired.items():
            b, c = values(baseline, ids, metric), values(name, ids, metric)
            for panel, data in zip(('C1', 'C2', 'C3'), comparison_values(metric, b, c, c2_profile)):
                append(panel, metric, name, ids, data, int(np.isfinite(b).sum()) if panel == 'C3' else 0)
    return output, dict(absolute=absolute, comparison=paired, matched=matched, contributors=contributors, **(dict(weight_diagnostics=diagnostics) if weighting is not None else {}))


def provenance_path(path):
    path = Path(path).resolve()
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def run(*, selection_file, selection_summary, metrics_root, dataset, obs_product,
        baseline, compare, output_dir, metric_profile='daily', selection_mode='all_common',
        c2_profile='paper_signed', overwrite=False, weighting=None, weight_aggregation='both'):
    c2_profile = C2_PROFILE_ALIASES.get(c2_profile, c2_profile)
    validate_experiments(baseline, compare)
    validate_product(obs_product)
    validate_product(dataset)
    if metric_profile != 'daily' or c2_profile not in C2_PROFILES:
        raise ValueError('Daily profile and a recognized Score table C2 profile required')
    names = [baseline, *compare]
    files = {name: Path(metrics_root)/name/f'{obs_product}_{metric_profile}_metrics.csv' for name in names}
    paths = [Path(selection_file), Path(selection_summary), *files.values(), *(p.with_suffix('.nc') for p in files.values())]
    inputs = [dict(path=provenance_path(path), sha256=source_digest(path)) for path in paths]
    selection, settings, selected = read_selection(selection_file, selection_summary)
    if (settings['dataset'], settings['observation_product']) != (dataset, obs_product):
        raise ValueError('Selection dataset/product mismatch')
    tables, attributes = {}, {}
    reference_attributes = None
    for name, path in files.items():
        rows, attrs = read_metrics(path, name, obs_product)
        if (attrs['start_date'], attrs['end_date']) != (settings['start_date'], settings['end_date']):
            raise ValueError('Selection and Metrics evaluation periods differ')
        if attrs.get('model_dataset') != dataset:
            raise ValueError('Metrics model dataset mismatch')
        compatible = {key: attrs.get(key) for key in ('variable', 'metric_definition_version',
            'time_alignment_policy_version', 'missing_value_policy')}
        if reference_attributes is not None and compatible != reference_attributes:
            raise ValueError('Incompatible Metrics definitions/alignment across experiments')
        reference_attributes = compatible
        if not set(rows) <= set(selection):
            raise ValueError('Metrics contains IDs absent from the observation selection')
        for ident, row in rows.items():
            source = selection[ident]
            if (integer(row['n_valid_obs']) != integer(source['n_valid_obs']) or
                    integer(row['n_expected']) != integer(source['n_expected']) or
                    not np.isclose(numeric(row['missing_rate_obs']), numeric(source['missing_rate_obs']), rtol=0, atol=1e-12)):
                raise ValueError('Saved observation diagnostics disagree with selection')
        tables[name], attributes[name] = rows, attrs
    if weight_aggregation not in ('mean', 'median', 'both'):
        raise ValueError('WEIGHT_AGGREGATION must be mean, median or both')
    aggregates = (['mean','median'] if weight_aggregation == 'both' else [weight_aggregation]) if weighting is not None else ['median']
    products = {aggregation: summarize(tables, selected, baseline=baseline, comparisons=compare,
        selection_mode=selection_mode, c2_profile=c2_profile, selection_source=provenance_path(selection_file),
        weighting=weighting, aggregation=aggregation) for aggregation in aggregates}
    rows, sets = products[aggregates[0]]
    if weighting is not None:
        for record in weighting['inputs']:
            paths.append(Path(record['path'])); inputs.append(record)
    try:
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    software = dict(python=platform.python_version(), **{name: importlib.metadata.version(name)
        for name in ('numpy', 'scipy', 'matplotlib', 'netCDF4')})
    metadata = dict(schema_version=VERSION, reference='Zhou et al. (2025), JAMES, DOI:10.1029/2024MS004379, Fig.6; Eqs.6-9',
        dataset=dataset, observation_product=obs_product, metric_profile=metric_profile,
        baseline_experiment=baseline, comparison_experiments=compare, selection_mode=selection_mode,
        selection_settings={key: value for key, value in settings.items() if key not in ('inputs', 'map')},
        n_observation_selected=len(selected), selected_station_ids=selected, station_sets=sets,
        inputs=inputs, metrics_attributes=attributes, source_commit=commit, software=software,
        implementation_sha256={provenance_path(path): source_digest(path) for path in
            (Path(__file__), Path(__file__).with_name('plot_score_table.py'))},
        metric_mapping=[dict(metric=name, label=label, legacy_index=index, category=1 if name in ERROR_METRICS else 2)
            for name, label, index in zip(METRICS, LABELS, LEGACY_INDEX)],
        aggregation_method='median of finite station values; C1/C2/C3 calculated before aggregation',
        c2_profile=c2_profile, weighting_scheme='equal_station', aggregation='unweighted_median',
        formulas=dict(absolute='median(original signed metric)', C1_error='abs(b)-abs(c)', C1_performance='c-b',
            C2_error='(abs(c)-abs(b))/(0-abs(b))',
            C2_performance='(c-b)/(1-b)' if c2_profile == 'paper_signed' else '(abs(c)-abs(b))/(1-abs(b))',
            C3_error='-(percentileofscore(abs(finite baseline distribution), abs(c), kind=rank)-50)',
            C3_performance='percentileofscore(finite baseline distribution, c, kind=rank)-50'),
        undefined_policy='Only nonfinite values or exact zero C2 denominators excluded from their cell; no imputation, clipping or metric-based station selection',
        matching_policy='Exact station_id; absent row or status=missing_model_station means unmatched; other statuses retained regardless of scores/pairs',
        percentile_policy='SciPy rank ties, percentage points; no subtraction of station baseline percentile; baseline is reference only, omitted from C1/C2/C3 panels',
        sample_day_policy='Saved per-experiment daily metrics; common stations do not establish common valid-day sets',
        methodological_differences=[
            'Legacy filter_nan complete-case/all-model filter and <-990 sentinel replacement are intentionally NOT applied to v2 scores.',
            'Legacy Score table applies abs to category-2 C2; paper Eq.8 and requested paper_signed preserve signed efficiencies. Both profiles are explicit.',
            'Existing v2 s12 IMI uses exp(-abs(x)) with optimum 1 for errors, unlike Score table raw absolute errors with optimum 0. Saved s12 IMI is not consumed.',
            'Legacy Score table C3 ranks comparison against baseline minus 50; paper Eq.9 describes stationwise percentile difference. This implementation follows Score table get_percentile.',
            'SciPy rank ties mean an unchanged distribution need not aggregate to zero (unique n samples: +/-50/n points). Legacy hides reference column rather than estimating reference C3.',
            'C1 error display reverses internal sign to reproduce Legacy colors; annotations and display_value use that same displayed sign, correcting Legacy annotation/color mismatch.',
            'C3 retains float64 ranks; Legacy helper casts ranks to float32. No other intentional precision reduction.',
            'Sample and period differ from published Score table; this is a methodological reproduction, not the paper numerical results.'
        ])
    from analysis.scripts.plot_score_table import write_pdf, display_metadata
    metadata['display'] = display_metadata()
    output_dir = Path(output_dir)
    if weighting is None:
        targets = [output_dir/'score_table_summary_unweighted.csv', output_dir/'score_table_summary_unweighted_metadata.json',
                   output_dir/'figure/score_table_performance_summary_unweighted.pdf']
    else:
        from analysis.scripts.area_weights import LABEL
        metadata.update(weighting_scheme='area_class_balanced', aggregation='weighted_'+weight_aggregation,
            aggregation_method='Area-class-balanced aggregation of finite station-level contributions',
            weighting=weighting, weighting_label=LABEL,
            station_sets_by_aggregation={a: result[1] for a,result in products.items()},
            weight_diagnostics=[row for _, result in products.values() for row in result['weight_diagnostics']],
            c3_weighting='Unweighted baseline percentile distribution; area weights aggregate station-level C3 only')
        metadata['formulas']['absolute'] = 'weighted mean/median(original signed metric)'
        metadata['percentile_policy'] += '; baseline reference remains the original matched population before area eligibility'
        targets = [output_dir/'score_table_area_class_balanced_metadata.json']
        for aggregation in aggregates:
            targets.extend([output_dir/f'score_table_area_class_balanced_{aggregation}.csv',
                            output_dir/f'figure/score_table_area_class_balanced_{aggregation}.pdf'])
    if any(target.resolve() == path.resolve() for target in targets for path in paths):
        raise ValueError('Score table output overlaps an input')
    if (output_dir/'figure').is_symlink():
        raise ValueError('Symlinked figure output directory refused')
    check_targets(targets, overwrite)
    output_dir.mkdir(parents=True, exist_ok=True)
    lock = output_dir/'.score_table.lock'
    lock.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix='.score_table-', dir=output_dir) as directory:
            staging = [Path(directory)/target.name for target in targets]
            def write_rows(path, values):
                with path.open('w', encoding='utf-8', newline='') as stream:
                    writer = csv.DictWriter(stream, fieldnames=list(values[0]), lineterminator='\n')
                    writer.writeheader()
                    writer.writerows({key: '' if isinstance(value, float) and not np.isfinite(value) else value
                                     for key, value in row.items()} for row in values)
            if weighting is None:
                write_rows(staging[0], rows)
                staging[1].write_text(json.dumps(metadata, indent=2, allow_nan=False, default=str)+'\n')
                write_pdf(rows, metadata, staging[2])
            else:
                staging[0].write_text(json.dumps(metadata, indent=2, allow_nan=False, default=str)+'\n')
                for index, aggregation in enumerate(aggregates):
                    write_rows(staging[1+2*index], products[aggregation][0])
                    write_pdf(products[aggregation][0], dict(metadata, aggregation='weighted_'+aggregation), staging[2+2*index])
            if any(source_digest(path) != record['sha256'] for path, record in zip(paths, inputs)):
                raise ValueError('An input changed during aggregation')
            publish_files(list(zip(staging, targets)), overwrite)
    finally:
        lock.rmdir()
    print(f'Observation-selected: {len(selected)}; matched: '+str({name: len(ids) for name, ids in sets['matched'].items()}))
    for target in targets:
        print(target)
    return rows, metadata


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('selection-file', 'selection-summary', 'metrics-root', 'output-dir'):
        parser.add_argument('--'+name, type=Path, required=True)
    for name in ('dataset', 'obs-product', 'baseline'):
        parser.add_argument('--'+name, required=True)
    parser.add_argument('--compare', nargs='+', required=True)
    parser.add_argument('--metric-profile', default='daily', choices=('daily',))
    parser.add_argument('--selection-mode', choices=SET_MODES, default='all_common')
    parser.add_argument('--c2-profile', choices=(*C2_PROFILES, *C2_PROFILE_ALIASES), default='paper_signed')
    parser.add_argument('--overwrite', choices=('true', 'false'), default='false')
    args = vars(parser.parse_args(argv))
    args['overwrite'] = args['overwrite'] == 'true'
    try:
        run(**args)
    except (ValueError, OSError, KeyError, RuntimeError, TypeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
