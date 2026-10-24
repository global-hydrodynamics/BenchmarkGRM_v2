"""GRDC daily ASCII -> common discharge.nc + stations.csv + metadata.yaml."""
from __future__ import annotations

import argparse
from datetime import date, timedelta, datetime, timezone
from pathlib import Path
import csv
import json
import re
import tempfile
import warnings
import sys

import numpy as np
import pandas as pd
import xarray as xr

from scripts.converters.grdc import read_station
from scripts.common.schema import SCHEMA_VERSION, STATION_COLUMNS
from scripts.common.writer import write_netcdf
from scripts.common.validation import validate
from scripts.common.publication import publish


def _number(metadata: dict, key: str) -> float:
    value = metadata.get(key, '').strip()
    if not value or value in ('-', '--'):
        return float('nan')
    try:
        return float(value)
    except ValueError:
        return float('nan')


def read_selection(path):
    """Read exact requested IDs from a Station List CSV or ID text file.

    Standard CSV columns start with station_id, latitude, longitude, area_km2,
    station_name, river_name; read by name so legacy order and optional
    provenance columns remain supported. s11 preparation is optional.
    Available raw headers still supply
    converted metadata; selection metadata supply missing-raw placeholders.
    """
    path = Path(path)
    if path.suffix.lower() == '.csv':
        with path.open(encoding='utf-8-sig', newline='') as stream:
            reader = csv.DictReader(stream)
            fields = reader.fieldnames or []
            keys = [k for k in ('station_id', 'grdc_no') if k in fields]
            if len(keys) != 1 or len(fields) != len(set(fields)):
                raise ValueError('Selection CSV requires unique columns and exactly one station_id/grdc_no')
            rows = []
            for row in reader:
                if None in row or any(v is None for v in row.values()):
                    raise ValueError('Malformed station selection CSV')
                rows.append(dict(row, station_id=row[keys[0]]))
    else:
        rows = [dict(station_id=ident) for ident in path.read_text(encoding='utf-8-sig').split()]
    ids = [row['station_id'] for row in rows]
    if not ids or any(not re.fullmatch(r'[0-9]+', ident) for ident in ids):
        raise ValueError('Selection must contain nonempty exact digit-string station IDs')
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate station IDs in selection list')
    return rows


def convert_grdc(raw_directory: Path, output_directory: Path, engine='h5netcdf', product_version='unknown',
                 station_list=None, overwrite=True):
    raw_directory = Path(raw_directory)
    output_directory = Path(output_directory)
    selection = read_selection(station_list) if station_list else None
    if selection:
        paths = [raw_directory / f"{row['station_id']}_Q_Day.Cmd.txt" for row in selection]
    else:
        paths = sorted(raw_directory.glob('*_Q_Day.Cmd.txt'))
    if not paths:
        raise FileNotFoundError(f'No GRDC *_Q_Day.Cmd.txt files in {raw_directory}')
    missing = [row['station_id'] for row, path in zip(selection or [], paths) if not path.is_file()]
    if missing:
        warnings.warn(f"Missing raw files skipped (retained as all-missing requested stations): {', '.join(missing)}", stacklevel=2)
    gauges, failures = [], []
    for path in paths:
        if not path.is_file():
            gauges.append(None)
            continue
        try:
            gauges.append(read_station(path))
        except (ValueError, OSError) as exc:
            failures.append(f'{path.name}: {exc}')
    if failures:
        raise ValueError('Conversion failures: ' + '; '.join(failures))
    present = [g for g in gauges if g is not None]
    if not present:
        raise ValueError('No available raw observations; cannot establish a source date axis')
    available_ids = [g.station_id for g in present]
    if len(available_ids) != len(set(available_ids)):
        raise ValueError('Duplicate GRDC IDs among input files')
    if selection:
        ids = [row['station_id'] for row in selection]
        for path, gauge, ident in zip(paths, gauges, ids):
            if gauge is not None and gauge.station_id != ident:
                raise ValueError(f'Raw header station ID differs from requested filename: {path.name}')
        print(f'Requested={len(ids)}; available raw={len(present)}; missing raw={len(missing)}', flush=True)
    else:
        ids = available_ids
    owned = [output_directory / name for name in ('discharge.nc', 'stations.csv', 'metadata.yaml')]
    protected = [*paths, *([Path(station_list)] if station_list else [])]
    if any(target.resolve() == source.resolve() for target in owned for source in protected):
        raise ValueError('Observation outputs overlap an input file')
    first = min(g.first_record for g in present)
    last = max(g.last_record for g in present)
    days = (last - first).days + 1
    # Float32 preserves normal discharge values; fill NaNs are encoded by writer.
    array = np.full((days, len(gauges)), np.nan, dtype='float32')
    rows = []
    for column, (path, gauge) in enumerate(zip(paths, gauges)):
        if gauge is None:
            requested = selection[column]
            row = dict.fromkeys(STATION_COLUMNS, '')
            row.update(station_id=ids[column], source_id=ids[column], qc_status='missing_raw_file',
                       n_observations=0, n_expected=0)
            for name in ('station_name', 'river_name', 'country', 'latitude', 'longitude', 'area_km2'):
                row[name] = (_number(requested, name) if name in ('latitude', 'longitude', 'area_km2')
                             else requested.get(name, ''))
            rows.append(row)
            continue
        m = gauge.metadata
        for when, value in gauge.values.items():
            array[(when-first).days, column] = value
        rows.append({
            'station_id': gauge.station_id,
            'station_name': m.get('station', ''), 'river_name': m.get('river', ''),
            'country': m.get('country', ''),
            'latitude': _number(m, 'latitude (dd)'), 'longitude': _number(m, 'longitude (dd)'),
            'area_km2': _number(m, 'catchment area (km²)') if 'catchment area (km²)' in m else
                        _number(m, next((k for k in m if k.startswith('catchment area')), '')),
            'elevation_m': _number(m, next((k for k in m if k.startswith('altitude')), '')),
            'start_time': gauge.first_record.isoformat(), 'end_time': gauge.last_record.isoformat(),
            'n_observations': sum(np.isfinite(v) for v in gauge.values.values()),
            'n_expected': days if False else (gauge.last_record-gauge.first_record).days+1,
            'source_id': gauge.station_id, 'qc_status': 'raw_preserved',
            'grdc_next_station': m.get('next downstream station', ''),
            'grdc_file_generation_date': m.get('file generation date', ''),
            'grdc_last_update': m.get('last update', ''), 'source_file': path.name,
        })
    stations = pd.DataFrame(rows, columns=STATION_COLUMNS)
    if selection:
        stations['raw_file_status'] = ['available' if gauge is not None else 'missing_raw_file' for gauge in gauges]
        stations['metadata_source'] = [row.get('metadata_source', 'selection list') for row in selection]
        # Keep catalogue fields (including MERIT primary and optional original GRDC
        # coordinates/areas) separate. Never substitute them for available raw
        # header metadata. Missing-raw placeholders retain their existing values.
        stations['input_station_metadata'] = [json.dumps(row, ensure_ascii=False, sort_keys=True)
                                               for row in selection]
        stations['observation_metadata_source'] = ['GRDC raw header' if gauge is not None
                                                   else 'input station list; missing raw file'
                                                   for gauge in gauges]

    times = np.array([np.datetime64(first.isoformat()) + np.timedelta64(i, 'D') for i in range(days)], dtype='datetime64[ns]')
    ds = xr.Dataset(
        data_vars={
            'discharge': (('time','station'), array, {
                'units': 'm3 s-1', 'long_name': 'Mean daily river discharge',
                'standard_name': 'water_volume_transport_in_river_channel',
            }),
            'latitude': ('station', stations['latitude'].to_numpy(dtype='float64'), {'units': 'degrees_north'}),
            'longitude': ('station', stations['longitude'].to_numpy(dtype='float64'), {'units': 'degrees_east'}),
            'area_km2': ('station', stations['area_km2'].to_numpy(dtype='float64'), {'units': 'km2'}),
        },
        coords={'time': times, 'station': np.arange(len(gauges), dtype='int32'), 'station_id': ('station', ids)},
        attrs={
            'title': 'GRDC mean daily discharge - standardized observations',
            'Conventions': 'CF-1.10', 'product': 'GRDC', 'product_version': str(product_version),
            'schema_version': SCHEMA_VERSION, 'data_profile': 'daily',
            'source': 'GRDC daily DOS-ASCII files supplied by data licensee',
            'history': 'ASCII parsing, exact-date alignment, missing sentinel to fill; no quality filtering',
            'license': 'Restricted: respect GRDC redistribution terms',
            'created_at': datetime.now(timezone.utc).isoformat(),
            'time_interpretation': 'Daily date labels from source; exact averaging interval/time zone not assumed',
        },
    )
    validate(ds, stations)
    if selection:
        ds.attrs.update(requested_station_count=len(ids), available_raw_station_count=len(present),
                        missing_raw_station_ids=json.dumps(missing))
    output_directory.mkdir(parents=True, exist_ok=True)
    lock = output_directory / '.convert.lock'
    lock.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix='.convert-', dir=output_directory) as temporary:
            work = Path(temporary)
            write_netcdf(ds, work/'discharge.nc', engine=engine)
            stations.to_csv(work/'stations.csv', index=False, encoding='utf-8')
            (work/'metadata.yaml').write_text(
                'product: GRDC\nproduct_version: '+str(product_version)+'\ndata_profile: daily\n'
                'schema_version: "'+SCHEMA_VERSION+'"\nvariable: discharge\nunits: m3 s-1\n'
                'license: restricted\nprocessing:\n  temporal_aggregation: none\n'
                '  missing_value_policy: only_GRDC_sentinel_to_missing\n  qc_filtering: none\n', encoding='utf-8')
            if selection:
                with (work/'metadata.yaml').open('a', encoding='utf-8') as stream:
                    stream.write('requested_station_count: '+str(len(ids))+'\navailable_raw_station_count: '+str(len(present))+
                                 '\nmissing_raw_station_ids: '+json.dumps(missing)+'\n')
            publish(work, output_directory, ('discharge.nc', 'stations.csv', 'metadata.yaml'), overwrite)
    finally:
        lock.rmdir()
    return len(gauges), days


def main(argv=None):
    parser = argparse.ArgumentParser(description='Convert GRDC daily ASCII files into common discharge observations')
    parser.add_argument('--input', required=True, type=Path, help='Folder containing *_Q_Day.Cmd.txt')
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--product-version', default='unknown')
    parser.add_argument('--engine', choices=['h5netcdf','netcdf4','scipy'], default='h5netcdf')
    parser.add_argument('--station-list', type=Path, help='Input station CSV or ID list; existing lists or optional s11 output are accepted')
    parser.add_argument('--overwrite', choices=['true', 'false'], default='true')
    args = parser.parse_args(argv)
    try:
        n, days = convert_grdc(args.input, args.output, args.engine, args.product_version,
                               args.station_list, args.overwrite == 'true')
    except (ValueError, OSError, RuntimeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    print(f'Wrote {n} requested GRDC station columns across {days} days to {args.output}')


if __name__ == '__main__':
    sys.exit(main())
