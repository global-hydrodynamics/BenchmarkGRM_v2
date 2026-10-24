"""Direct binary/converted-NetCDF scientific equivalence and streaming contracts."""
from datetime import datetime, timedelta
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

import numpy as np
from netCDF4 import Dataset, num2date
import pytest

from models.scripts import grads_to_netcdf as grads
from test_matchup_extraction import extractor, make_inputs, write_model, output_snapshot

REPO = Path(__file__).resolve().parents[1]


def fixture(tmp_path, *, endian='little', yrev=True, template=True,
            start=datetime(1999, 12, 30), steps=64, names=('other', 'outflw')):
    tmp_path.mkdir(parents=True, exist_ok=True)
    params = tmp_path/'params.txt'
    params.write_text('4\n2\n1\n90\n-180\n180\n-90\n90\n')
    params.with_name('mapdim.txt').write_text('4\n2\n1\n')
    station_list = tmp_path/'stations.csv'
    station_list.write_text('station_id,latitude,longitude,area_km2,station_name,river_name\n'
                            '003,-20,100,10,Shared,Synthetic\n002,-20,100,10,Single,Synthetic\n'
                            '001,20,-100,20,Two,Synthetic\n999,0,0,30,Excluded,Synthetic\n')
    alloc = tmp_path/'alloc.txt'
    alloc.write_text(' '.join(extractor.ALLOCATION_COLUMNS)+'\n'
                     '001 20 -100 0 1 1 0 2 1 1 2 1 1 1\n'
                     '002 -20 100 0 1 1 0 0 4 2 -9999 -9999 1 -999\n'
                     '003 -20 100 0 1 1 0 0 4 2 -9999 -9999 1 -999\n')
    ctl_path = tmp_path/'flow.ctl'
    dset = '^unusual-%y4.data' if template else '^whole.dat'
    ctl_path.write_text(f'DSET {dset}\nUNDEF 1e20\nOPTIONS {endian}_endian '
                        + ('yrev ' if yrev else '')+('template' if template else '')
                        + '\nXDEF 4 LINEAR -135 90\nYDEF 2 LINEAR -45 90\n'
                        + f'TDEF {steps} LINEAR {start.strftime("%HZ%d%b%Y")} 1dy\nVARS {len(names)}\n'
                        + ''.join(f'{name} 1 99 synthetic\n' for name in names)+'ENDVARS\n')
    ctl = grads.read_ctl(ctl_path)
    values = np.arange(steps*len(names)*8, dtype='f4').reshape(steps, len(names), 2, 4)/np.float32(10)
    field = names.index('outflw') if 'outflw' in names else 0
    values[0, field, 0, 1] = np.float32(1e20)  # missing secondary
    if steps > 1:
        values[1, field, 1, 3] = np.nan
        values[1, field, 0, 0] = -0.
        values[1, field, 0, 1] = -2.5
    if steps > 2:
        values[2, field, 1, 3] = np.inf
    current, stream = None, None
    try:
        for i, planes in enumerate(values):
            path = ctl.source_path(start+timedelta(days=i))
            if path != current:
                if stream is not None:
                    stream.close()
                stream, current = path.open('wb'), path
            stored = planes if yrev else planes[:, ::-1]
            stored.astype('<f4' if endian == 'little' else '>f4').tofile(stream)
    finally:
        if stream is not None:
            stream.close()
    options = dict(station_list=station_list, allocation_table=alloc, map_params=params,
                   output_dir=tmp_path/'binary-output', dataset='synthetic', experiment='test',
                   map_name='global_test', obs_product='TestGauge', write_station_text=True)
    return ctl, values[:, field], options


def run_binary(ctl, options, years, **kwargs):
    with pytest.warns(UserWarning, match='999'):
        return extractor.extract(**dict(options, model_format='grads', ctl=ctl.path,
                                        years=years, time_convention='ctl', **kwargs))


def compare_outputs(binary, netcdf):
    with Dataset(binary) as a, Dataset(netcdf) as b:
        assert set(a.variables) == set(b.variables)
        for name in ('station_id', 'latitude', 'longitude', *extractor.INDEX_NAMES, 'discharge'):
            av, bv = a[name][:], b[name][:]
            np.testing.assert_array_equal(np.ma.getmaskarray(av), np.ma.getmaskarray(bv))
            np.testing.assert_array_equal(av, bv)
        np.testing.assert_array_equal(num2date(a['time'][:], a['time'].units, a['time'].calendar),
                                      num2date(b['time'][:], b['time'].units, b['time'].calendar))
        assert a.time_stamp_convention == b.time_stamp_convention
    for path in (binary, netcdf):
        with path.with_name('TestGauge_station_summary.csv').open(newline='') as stream:
            rows = list(csv.DictReader(stream))
        assert [r['station_id'] for r in rows] == ['003', '002', '001', '999']
        assert rows[-1]['matchup_status'] == 'missing_allocation'
    assert binary.with_name('TestGauge_station_summary.csv').read_bytes() == netcdf.with_name('TestGauge_station_summary.csv').read_bytes()
    for ident in ('001', '002', '003'):
        assert (binary.parent/'TestGauge'/f'{ident}.txt').read_bytes() == (netcdf.parent/'TestGauge'/f'{ident}.txt').read_bytes()


@pytest.mark.parametrize('endian', ['little', 'big'])
@pytest.mark.parametrize('yrev', [False, True])
@pytest.mark.parametrize('convention', ['ctl', 'cama-end'])
@pytest.mark.parametrize('template', [False, True])
def test_direct_binary_exactly_matches_converter_then_netcdf(tmp_path, endian, yrev, convention, template):
    ctl, values, options = fixture(tmp_path, endian=endian, yrev=yrev, template=template)
    years = [2000, 1999]  # explicit order independent, including year boundary/leap day
    files = grads.convert(ctl, [1999, 2000], 'outflw', tmp_path/'converted', time_convention=convention)
    with pytest.warns(UserWarning, match='999'):
        binary = extractor.extract(**dict(options, model_format='grads', ctl=ctl.path, years=years, time_convention=convention))
        netcdf = extractor.extract(**dict(options, model_files=files[::-1], years=years, output_dir=tmp_path/'netcdf-output'))
    compare_outputs(binary, netcdf)
    with Dataset(binary) as ds:
        dates = num2date(ds['time'][:], ds['time'].units, ds['time'].calendar)
        assert any((d.month, d.day) == (2, 29) for d in dates)
        assert len(dates) == len(values) == 64
        q = ds['discharge'][:]
        np.testing.assert_equal(q[:, 0], q[:, 1])  # repeated allocations retain both IDs
        assert q.mask[0, 2] and q.mask[1, 0] and q.mask[2, 0]
        assert q[1, 2] == np.float32(-2.5)
        assert ds.input_model_format == 'grads'
        assert json.loads(ds.requested_simulation_years) == [1999, 2000]
        assert ds.source_ctl_variable == 'outflw'


@pytest.mark.parametrize('years,match', [([], 'At least'), ([1990,1990], 'Duplicate'),
    ([1990,1992], 'consecutive'), (['1990-1992','1991'], 'Duplicate'),
    (['nineteen'], 'Invalid'), (['1990.0'], 'Invalid'), (['0000'], 'Invalid'), (['2000-1990'], 'Invalid')])
def test_year_validation(years, match):
    with pytest.raises(ValueError, match=match):
        extractor.validate_years(years)


def test_year_range_and_order():
    assert extractor.validate_years(['2001', '1999-2000']) == [1999, 2000, 2001]


@pytest.mark.parametrize('problem', ['missing', 'truncated', 'oversized', 'grid', 'time', 'field', 'endian', 'unsupported', 'year'])
def test_invalid_grads_inputs_do_not_publish(tmp_path, problem):
    ctl, _, options = fixture(tmp_path)
    kwargs = dict(time_convention='ctl')
    if problem in ('missing', 'truncated', 'oversized'):
        source = ctl.source_path(datetime(2000, 1, 1))
        if problem == 'missing':
            source.unlink()
        else:
            data = source.read_bytes()
            source.write_bytes(data[:-4] if problem == 'truncated' else data+b'xxxx')
    elif problem == 'grid':
        ctl.path.write_text(ctl.path.read_text().replace('-135 90', '-134 90'))
    elif problem == 'time':
        kwargs['time_convention'] = None
    elif problem == 'field':
        kwargs['input_variable'] = 'absent'
    elif problem == 'endian':
        kwargs['endian'] = 'big'
    elif problem == 'unsupported':
        ctl.path.write_text(ctl.path.read_text().replace('little_endian', 'sequential little_endian'))
    with pytest.warns(UserWarning, match='999'), pytest.raises((ValueError, FileNotFoundError)):
        extractor.extract(**dict(options, model_format='grads', ctl=ctl.path,
                                 years=[1998] if problem == 'year' else [1999,2000], **kwargs))
    assert not options['output_dir'].exists()


@pytest.mark.parametrize('input_variable', [None, 'var'])
def test_single_placeholder_field_is_selected_without_name(tmp_path, input_variable):
    ctl, _, options = fixture(tmp_path, names=('var',))
    run_binary(ctl, options, [1999, 2000], input_variable=input_variable)


def test_absent_byte_order_requires_explicit_override(tmp_path):
    ctl, _, options = fixture(tmp_path)
    ctl.path.write_text(ctl.path.read_text().replace('little_endian', ''))
    with pytest.warns(UserWarning), pytest.raises(ValueError, match='byte order'):
        extractor.extract(**dict(options, model_format='grads', ctl=ctl.path, years=[1999,2000], time_convention='ctl'))
    run_binary(ctl, options, [1999,2000], endian='little')


def test_stream_failure_preserves_existing_product(tmp_path, monkeypatch):
    ctl, _, options = fixture(tmp_path)
    run_binary(ctl, options, [1999,2000])
    before = output_snapshot(options['output_dir'])
    original = extractor.extract_values
    def fail(*args):
        for start, block in original(*args):
            yield start, block
            raise OSError('synthetic mid-stream failure')
    monkeypatch.setattr(extractor, 'extract_values', fail)
    with pytest.raises(OSError, match='mid-stream'):
        run_binary(ctl, dict(options, overwrite=True), [1999,2000])
    assert output_snapshot(options['output_dir']) == before
    assert not list(options['output_dir'].glob('.extract-*'))


@pytest.mark.parametrize('format', ['netcdf', 'grads'])
def test_full_1990_2020_streaming_is_bounded_and_metrics_can_read(tmp_path, monkeypatch, format):
    steps = (datetime(2021,1,1)-datetime(1990,1,1)).days
    ctl, _, options = fixture(tmp_path, start=datetime(1990,1,1), steps=steps, template=format != 'grads')
    options['write_station_text'] = False
    observed = dict(max_rows=0, records=0)
    original = extractor.extract_values
    def bounded(*args):
        for start, block in original(*args):
            assert block.shape[0] <= extractor.CHUNK_DAYS
            observed['max_rows'] = max(observed['max_rows'], len(block))
            observed['records'] += len(block)
            yield start, block
    monkeypatch.setattr(extractor, 'extract_values', bounded)
    if format == 'grads':
        output = run_binary(ctl, options, list(range(1990,2021)))
    else:
        files = grads.convert(ctl, list(range(1990,2021)), 'outflw', tmp_path/'converted', time_convention='ctl')
        with pytest.warns(UserWarning, match='999'):
            output = extractor.extract(**dict(options, model_files=files[::-1], years=['1990-2020']))
    assert observed == dict(max_rows=extractor.CHUNK_DAYS, records=11323)
    assert not (output.parent/'TestGauge').exists()
    with Dataset(output) as ds:
        assert len(ds['time']) == 11323
        assert ds['discharge'].chunking()[0] <= extractor.CHUNK_DAYS
    from metrics.scripts.align_timeseries import read_daily, evaluation_dates
    with pytest.warns(UserWarning, match='daily date-label tolerance'):
        loaded = read_daily(output, 'simulation', evaluation_dates('1990-01-01', '2020-12-31'))
    assert loaded.station_ids == ('003', '002', '001')
    assert loaded.values.shape == (11323, 3)


@pytest.mark.parametrize('cwd_name', ['root', 'unrelated'])
@pytest.mark.parametrize('format', ['netcdf', 'grads'])
@pytest.mark.parametrize('relative_ctl', [False, True])
def test_wrapper_formats_absolute_roots_and_year_range(tmp_path, cwd_name, format, relative_ctl):
    ctl, _, options = fixture(tmp_path/'input with spaces')
    repo = tmp_path/'copied project'
    (repo/'matchup/scripts').mkdir(parents=True)
    shutil.copyfile(REPO/'matchup/scripts/extract_discharge.py', repo/'matchup/scripts/extract_discharge.py')
    (repo/'models/scripts').mkdir(parents=True)
    shutil.copyfile(REPO/'models/scripts/grads_to_netcdf.py', repo/'models/scripts/grads_to_netcdf.py')
    model_root = tmp_path/'model root'
    (model_root/'experiment').mkdir(parents=True)
    if format == 'netcdf':
        grads.convert(ctl, [1999,2000], 'outflw', model_root/'experiment', time_convention='ctl')
    elif relative_ctl:
        for path in ctl.path.parent.iterdir():
            if path.is_file():
                shutil.copyfile(path, model_root/'experiment'/path.name)
    text = (REPO/'matchup/s11-GRDC_dummy_extract.sh').read_text()
    settings = dict(DATASET='synthetic', EXPERIMENT='experiment', MODEL_FORMAT=format, CTL_FILE='flow.ctl' if relative_ctl else str(ctl.path),
                    STATION_LIST=str(options['station_list']), ALLOCATION_TABLE=str(options['allocation_table']),
                    MODEL_MAP_PARAMS=str(options['map_params']), MODEL_OUTPUT_ROOT=str(model_root),
                    MATCHUP_OUTPUT_ROOT=str(tmp_path/'output with spaces'), OBS_PRODUCT='TestGauge', MODEL_MAP='global_test',
                    PYTHON=sys.executable, TIME_CONVENTION='ctl')
    for name, value in settings.items():
        text = re.sub(rf'^{name}=.*$', lambda _: f'{name}="{value}"', text, count=1, flags=re.MULTILINE)
    text = re.sub(r'^YEARS=.*$', 'YEARS=($(seq 1999 2000))', text, count=1, flags=re.MULTILINE)
    wrapper = repo/'matchup/s11-GRDC_dummy_extract.sh'
    wrapper.write_text(text)
    subprocess.run(['/bin/bash', str(wrapper)], cwd=repo if cwd_name == 'root' else tmp_path,
                   check=True, capture_output=True, text=True)
    assert (tmp_path/'output with spaces/experiment/TestGauge_discharge.nc').exists()


def test_thousands_of_stations_share_unique_binary_reads(tmp_path, monkeypatch):
    ctl, _, options = fixture(tmp_path, steps=3)
    n = 6000
    with options['station_list'].open('w') as stream:
        stream.write('station_id,latitude,longitude\n')
        for i in range(n):
            stream.write(f'{100000+i},0,0\n')
    with options['allocation_table'].open('w') as stream:
        stream.write(' '.join(extractor.ALLOCATION_COLUMNS)+'\n')
        for i in range(n):
            indices = '1 1 2 1' if i == n-1 else '4 2 -9999 -9999'
            stream.write(f'{100000+i} 0 0 0 1 1 0 0 {indices} 1 -999\n')
    calls = []
    original = extractor.BinaryCellReader.read
    def tracked(self, file, record, offsets):
        assert offsets.shape == (3,) and len(np.unique(offsets)) == 3
        calls.append(len(offsets))
        return original(self, file, record, offsets)
    monkeypatch.setattr(extractor.BinaryCellReader, 'read', tracked)
    output = extractor.extract(**dict(options, model_format='grads', ctl=ctl.path,
                                      years=[1999,2000], time_convention='ctl', write_station_text=False))
    assert calls == [3]*3
    with Dataset(output) as ds:
        assert ds['discharge'].shape == (3,n)
        np.testing.assert_array_equal(ds['discharge'][:,0], ds['discharge'][:,n-2])
