"""Use the unchanged GRDC converter, then label staged sample products artificial."""
import argparse
import csv
import json
from pathlib import Path
import tempfile

from netCDF4 import Dataset

from scripts.convert import convert_grdc, read_selection
from scripts.common.publication import publish
from scripts.generate_grdc_dummy import NOTICE, SUMMARY, VERSION, digest


def convert(input_dir, output_dir, station_list, *, engine='h5netcdf', product_version='dummy', overwrite=False):
    if Path(output_dir).is_symlink():
        raise ValueError('Refusing a symlink processed directory')
    input_dir, output_dir = Path(input_dir).resolve(), Path(output_dir).resolve()
    manifest = input_dir / SUMMARY
    summary = json.loads(manifest.read_text())
    manifest_hash, selection_hash = digest(manifest), digest(station_list)
    if summary.get('method') != VERSION or summary.get('notice') != NOTICE or summary.get('target_year') != 1990:
        raise ValueError('Input must be an s00-generated artificial 1990 dataset')
    if [row['station_id'] for row in read_selection(station_list)] != summary['station_order']:
        raise ValueError('s00 and s12 must use the same requested station list/order')
    for name, checksum in summary['output_sha256'].items():
        if Path(name).name != name or digest(input_dir / name) != checksum:
            raise ValueError('Generated dummy raw files have changed; rerun s00')
    if input_dir == output_dir or input_dir in output_dir.parents or output_dir in input_dir.parents:
        raise ValueError('Dummy raw and processed directories must be separate')
    original = Path(summary['input_dir']).resolve()
    if output_dir == original or original in output_dir.parents:
        raise ValueError('Processed outputs must not be written into the original raw directory')
    if any((output_dir / name).resolve() == Path(station_list).resolve()
           for name in ('discharge.nc', 'stations.csv', 'metadata.yaml')):
        raise ValueError('Processed outputs overlap the station-list input')
    output_dir.mkdir(parents=True, exist_ok=True)
    lock = output_dir / '.convert.lock'
    lock.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix='.dummy-convert-', dir=output_dir) as temporary:
            work = Path(temporary) / 'processed'
            result = convert_grdc(input_dir, work, engine=engine, product_version=product_version,
                                  station_list=station_list, overwrite=False)
            with Dataset(work / 'discharge.nc', 'r+') as ds:
                ds.setncatts(dict(title='Artificial GRDC-format test discharge (1990)', source=NOTICE,
                                 history=ds.history + '; ' + NOTICE, data_origin='artificial_test',
                                 dummy_generation_method=VERSION, dummy_seed=summary['seed'],
                                 dummy_generation_summary_sha256=digest(manifest)))
            with (work / 'stations.csv').open(newline='') as stream:
                reader = csv.DictReader(stream)
                fields, rows = reader.fieldnames, list(reader)
            for row in rows:
                if row['qc_status'] != 'missing_raw_file':
                    row['qc_status'] = 'artificial_test_discharge'
                    row['observation_metadata_source'] = 'GRDC-format dummy header; station metadata unchanged'
            with (work / 'stations.csv').open('w', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
                writer.writeheader()
                writer.writerows(rows)
            with (work / 'metadata.yaml').open('a') as stream:
                stream.write('data_origin: artificial_test\nnotice: ' + json.dumps(NOTICE) + '\n'
                             'dummy_generation_method: ' + VERSION + '\ndummy_seed: ' + str(summary['seed']) + '\n'
                             'dummy_generation_summary_sha256: ' + digest(manifest) + '\n'
                             'redistribution_clearance: not_established\n')
            if (digest(manifest) != manifest_hash or digest(station_list) != selection_hash or
                    any(digest(input_dir / name) != checksum for name, checksum in summary['output_sha256'].items())):
                raise ValueError('Dummy inputs or selection changed during conversion')
            publish(work, output_dir, ('discharge.nc', 'stations.csv', 'metadata.yaml'), overwrite)
            return result
    finally:
        lock.rmdir()


def main():
    parser = argparse.ArgumentParser(description=NOTICE)
    for name in ('input', 'output', 'station-list'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--engine', choices=['h5netcdf', 'netcdf4', 'scipy'], default='h5netcdf')
    parser.add_argument('--product-version', default='dummy')
    parser.add_argument('--overwrite', choices=['true', 'false'], default='false')
    args = parser.parse_args()
    try:
        count, days = convert(args.input, args.output, args.station_list, engine=args.engine,
                              product_version=args.product_version,
                              overwrite=args.overwrite == 'true')
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f'ERROR: {exc}\n')
    print(f'Artificial processed observations: {count} stations, {days} days; {args.output}')


if __name__ == '__main__':
    main()
