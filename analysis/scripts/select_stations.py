#!/usr/bin/env python3
"""Model-independent daily observation availability selection; source data stay unchanged."""
import argparse
from collections import Counter
import csv
from decimal import Decimal
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from metrics.scripts.align_timeseries import read_daily, add_station_metadata, evaluation_dates
from metrics.scripts.metric_functions import valid_discharge, VALIDITY_POLICY
from map.scripts.calc_subbasin import digest, check_targets, publish_files

VERSION = 'observation-availability-v1'
FIELDS = ('station_id', 'station_name', 'river_name', 'latitude', 'longitude', 'area_km2',
          'n_expected', 'n_valid_obs', 'missing_rate_obs', 'selected', 'exclusion_reason')


def validate_filter(filter_mode, max_missing_rate, min_valid_years):
    if filter_mode not in ('missing_rate', 'min_years', 'none'):
        raise ValueError('FILTER_MODE must be missing_rate, min_years or none')
    if not np.isfinite(max_missing_rate) or not 0 <= max_missing_rate <= 1:
        raise ValueError('MAX_MISSING_RATE must be finite and between 0 and 1')
    if not np.isfinite(min_valid_years) or min_valid_years < 0:
        raise ValueError('MIN_VALID_YEARS must be finite and nonnegative')


def select_station(row, *, filter_mode='missing_rate', max_missing_rate=.20, min_valid_years=2.):
    """Return a Boolean mask/reason from observation counts only; inclusive thresholds."""
    validate_filter(filter_mode, max_missing_rate, min_valid_years)
    total, valid = row['n_expected'], row['n_valid_obs']
    if (isinstance(total, bool) or isinstance(valid, bool) or not isinstance(total, (int, np.integer))
            or not isinstance(valid, (int, np.integer)) or total <= 0 or not 0 <= valid <= total):
        raise ValueError('Observation counts must be integers with 0 <= n_valid_obs <= n_expected > 0')
    # Compare counts in decimal arithmetic: binary rounding must not reject exact thresholds.
    if filter_mode == 'none':
        selected = True
    elif filter_mode == 'missing_rate':
        selected = Decimal(int(total-valid)) <= Decimal(str(max_missing_rate))*int(total)
    else:
        selected = Decimal(int(valid)) >= Decimal(str(min_valid_years))*Decimal('365.2425')
    reason = ('included' if selected else 'no_valid_observations' if valid == 0
              else 'excessive_missing_data' if filter_mode == 'missing_rate'
              else 'insufficient_observation_years')
    return bool(selected), reason


def observation_rows(obs_file, stations_file, start_date, end_date):
    """Reuse the validated s11 observation reader and validity; never read simulations."""
    dates = evaluation_dates(start_date, end_date)
    observations = read_daily(Path(obs_file), 'observation', dates)
    add_station_metadata(observations, Path(stations_file) if stations_file else None)
    counts = valid_discharge(observations.values).sum(axis=0)
    rows = []
    for ident, count, metadata in zip(observations.station_ids, counts, observations.metadata):
        row = dict(station_id=ident)
        row.update({name: metadata.get(name, '' if name.endswith('_name') else np.nan)
                    for name in FIELDS[1:6]})
        row.update(n_expected=len(dates), n_valid_obs=int(count), missing_rate_obs=1-int(count)/len(dates))
        rows.append(row)
    return rows, observations.provenance


def verify_saved_diagnostics(paths, rows, start_date, end_date):
    """Check all supplied experiments against observations; ignore model status/scores."""
    expected = {row['station_id']: row for row in rows}
    for path in paths:
        with Path(path).open(encoding='utf-8-sig', newline='') as stream:
            reader = csv.DictReader(stream)
            fields = reader.fieldnames or []
            if len(fields) != len(set(fields)) or not {'station_id', 'start_date', 'end_date', 'n_expected',
                                                       'n_valid_obs', 'missing_rate_obs'} <= set(fields):
                raise ValueError(f'Missing/duplicate observation diagnostic columns: {Path(path).name}')
            saved = {}
            for row in reader:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError('Malformed saved diagnostic row')
                ident = row['station_id']
                if ident in saved:
                    raise ValueError('Duplicate station IDs in saved diagnostics')
                saved[ident] = row
        if set(saved) != set(expected):
            raise ValueError('Saved diagnostic station IDs differ from observations')
        for ident, row in saved.items():
            source = expected[ident]
            if row['start_date'] != start_date or row['end_date'] != end_date:
                raise ValueError('Saved diagnostic evaluation period differs from requested dates')
            if (int(row['n_expected']) != source['n_expected'] or int(row['n_valid_obs']) != source['n_valid_obs']
                    or not np.isclose(float(row['missing_rate_obs']), source['missing_rate_obs'], rtol=0, atol=1e-12)):
                raise ValueError(f'Inconsistent observation counts in saved diagnostics for station {ident}')


def reference(path):
    path = Path(path).resolve()
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.name


def source_record(path, role):
    return dict(path=reference(path), sha256=digest(path), role=role)


def run(*, obs_file, stations_file, output_dir, start_date, end_date, dataset='sample_cmf_v430',
        obs_product='GRDC_dummy', metric_profile='daily', filter_mode='missing_rate',
        max_missing_rate=.20, min_valid_years=2., metrics_csv=(), map_dir=None,
        subbasin_file='subbasin.bin', map_projection='robinson', map_crop_mode='land_optimized',
        map_crop_margin=.005, map_central_longitude=0., river_min_uparea_km2=50000.,
        overwrite=True):
    validate_filter(filter_mode, max_missing_rate, min_valid_years)
    if metric_profile != 'daily':
        raise ValueError('METRIC_PROFILE must be daily; no aggregation is performed')
    evaluation_dates(start_date, end_date)
    inputs = [source_record(obs_file, 'observation_discharge')]
    if stations_file:
        inputs.append(source_record(stations_file, 'observation_station_metadata'))
    inputs.extend(source_record(path, 'observation_diagnostic_check_only') for path in metrics_csv)
    rows, provenance = observation_rows(obs_file, stations_file, start_date, end_date)
    verify_saved_diagnostics(metrics_csv, rows, start_date, end_date)
    for row in rows:
        row['selected'], row['exclusion_reason'] = select_station(row, filter_mode=filter_mode,
            max_missing_rate=max_missing_rate, min_valid_years=min_valid_years)
    # Plotting is imported lazily: the count/selection functions have no map dependency.
    from analysis.scripts.plot_station_selection import prepare_map, write_pdf, mappable
    view, map_sources = prepare_map(rows, map_dir or ROOT/'map/visualization/cama_glb_15min', subbasin_file,
        map_projection, map_crop_mode, map_crop_margin, map_central_longitude, river_min_uparea_km2)
    inputs.extend(source_record(path, 'geographic_background_only') for path in map_sources)
    count = sum(row['selected'] for row in rows)
    summary = dict(schema_version=VERSION, dataset=dataset, observation_product=obs_product,
        metric_profile=metric_profile, start_date=start_date, end_date=end_date,
        n_expected=rows[0]['n_expected'], filter_mode=filter_mode,
        max_missing_rate=max_missing_rate, min_valid_years=min_valid_years,
        min_years_interpretation='Cumulative valid observation days >= MIN_VALID_YEARS * 365.2425; not claimed identical to Zhou et al. implementation',
        missing_rate_definition='1 - n_valid_obs / inclusive_requested_calendar_day_count',
        observation_validity_policy=VALIDITY_POLICY,
        daily_date_interpretation=provenance['daily_alignment_rule'],
        counts=dict(total=len(rows), included=count, excluded=len(rows)-count,
                    unmappable=sum(not mappable(row) for row in rows)),
        exclusion_reasons=dict(Counter(row['exclusion_reason'] for row in rows)),
        map=dict(projection=map_projection, crop_mode=map_crop_mode, crop_margin=map_crop_margin,
                 central_longitude=map_central_longitude, river_min_uparea_km2=river_min_uparea_km2,
                 projected_extent=list(view.extent), subbasin_file=Path(subbasin_file).name),
        source='standardized observations; saved Metrics only checked for agreement; no model-dependent filtering',
        inputs=inputs)
    output_dir = Path(output_dir)
    targets = [output_dir/'station_selection.csv', output_dir/'station_selection_summary.json',
               output_dir/'figure/station_selection.pdf']
    input_paths = {Path(obs_file).resolve(), *(Path(p).resolve() for p in metrics_csv), *map_sources}
    if stations_file:
        input_paths.add(Path(stations_file).resolve())
    if any(p.resolve() in input_paths for p in targets):
        raise ValueError('Selection output overlaps an input')
    check_targets(targets, overwrite)
    output_dir.mkdir(parents=True, exist_ok=True)
    lock = output_dir/'.station-selection.lock'
    lock.mkdir()  # Concurrent runs must not interleave a CSV, summary and PDF.
    try:
        with tempfile.TemporaryDirectory(prefix='.station-selection-', dir=output_dir) as directory:
            staging = [Path(directory)/p.name for p in targets]
            with staging[0].open('w', encoding='utf-8', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator='\n')
                writer.writeheader()
                for row in rows:
                    writer.writerow({key: '' if isinstance(value, (float, np.floating)) and not np.isfinite(value) else value
                                     for key, value in row.items()})
            staging[1].write_text(json.dumps(summary, indent=2, allow_nan=False)+'\n')
            write_pdf(rows, summary, view, staging[2])
            # Refuse to publish a mask derived from changing inputs.
            paths = [Path(obs_file), *([Path(stations_file)] if stations_file else []),
                     *(Path(p) for p in metrics_csv), *map_sources]
            if any(digest(path) != record['sha256'] for path, record in zip(paths, inputs)):
                raise ValueError('An input changed during station selection; rerun')
            publish_files(list(zip(staging, targets)), overwrite)
    finally:
        lock.rmdir()
    print(f'Stations: {len(rows)}; included: {count}; excluded: {len(rows)-count}')
    print(f'Selection table: {targets[0]}\nSummary: {targets[1]}\nPDF: {targets[2]}')
    return rows, summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('obs-file', 'output-dir'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--stations-file', type=Path)
    parser.add_argument('--metrics-csv', type=Path, nargs='*', default=[])
    for name, default in [('dataset','sample_cmf_v430'), ('obs-product','GRDC_dummy'), ('metric-profile','daily'),
                          ('start-date','1990-01-01'), ('end-date','1990-12-31'), ('filter-mode','missing_rate')]:
        parser.add_argument('--'+name, default=default)
    parser.add_argument('--max-missing-rate', type=float, default=.20)
    parser.add_argument('--min-valid-years', type=float, default=2.)
    parser.add_argument('--vis-map-dir', '--map-dir', dest='map_dir', type=Path, default=ROOT/'map/visualization/cama_glb_15min')
    parser.add_argument('--subbasin-file', default='subbasin.bin')
    parser.add_argument('--map-projection', choices=['robinson','platecarree'], default='robinson')
    parser.add_argument('--map-crop-mode', choices=['land_optimized','full'], default='land_optimized')
    parser.add_argument('--map-crop-margin', type=float, default=.005)
    parser.add_argument('--map-central-longitude', type=float, default=0.)
    parser.add_argument('--river-min-uparea-km2', type=float, default=50000.)
    parser.add_argument('--overwrite', choices=['true','false'], default='true')
    options = vars(parser.parse_args(argv)); options['overwrite'] = options['overwrite']=='true'
    try:
        run(**options)
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
