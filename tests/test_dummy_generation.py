"""Synthetic-only coverage of artificial GRDC generation and sample conversion."""
import csv
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
import xarray as xr

from scripts import generate_grdc_dummy as dummy
from scripts.convert_dummy import convert
from scripts.converters.grdc import read_station


def year_rows(year, missing=()):
    first, stop = date(year, 1, 1), date(year + 1, 1, 1)
    days = [first + timedelta(days=i) for i in range((stop - first).days)]
    return [(d, -999 if (d.month, d.day) in missing else d.month * 100 + d.day) for d in days]


def raw_file(path, ident, records):
    text = (f'# Title: GRDC STATION DATA FILE\n# GRDC-No.: {ident}\n'
            '# missing values are indicated by -999.000\n'
            '# Station: Synthetic station\n# River: Synthetic river\n# Country: ZZ\n'
            '# Latitude (DD): 12.5\n# Longitude (DD): 130.5\n# Catchment area (km²): 12345\n'
            '# Unit of measure: m³/s\n# Time series: source period\n# No. of years: 2\n'
            '# Data lines: 999\nYYYY-MM-DD;hh:mm; Value\n')
    path.write_bytes((text + ''.join(f'{d};--:--; {v}\n' for d, v in records)).encode('latin-1'))


def snapshot(directory):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in Path(directory).iterdir() if p.is_file()}


@pytest.fixture
def inputs(tmp_path):
    source = tmp_path / 'original'; source.mkdir()
    rows = year_rows(1990, {(1, 1), (1, 11)}) + year_rows(2000)
    raw_file(source / '0001_Q_Day.Cmd.txt', '0001', rows)
    raw_file(source / '0002_Q_Day.Cmd.txt', '0002', year_rows(1988, {(3, 1), (12, 31)}))
    raw_file(source / '0003_Q_Day.Cmd.txt', '0003', [(d, -999) for d, _ in year_rows(1990)])
    selected = tmp_path / 'selected.csv'
    selected.write_text('station_id,latitude,longitude,area_km2,station_name,river_name\n' +
                        ''.join(f'{i},12.5,130.5,12345,Test,Synthetic\n' for i in ('0001','0002','0003','0004')))
    return source, tmp_path / 'dummy_raw', selected


def test_deterministic_dates_blocks_masks_and_unchanged_originals(inputs):
    source, output, selected = inputs
    before = snapshot(source)
    summary = dummy.generate(source, output, selected)
    assert summary['stations']['0001']['source_year'] == 2000
    assert summary['stations']['0001']['mask_source'] == 'original_1990'
    assert summary['stations']['0002']['source_year'] == 1988
    assert summary['stations']['0002']['mask_source'] == 'selected_source_year_month_day'
    for ident, mask in [('0001', {(1,1),(1,11)}), ('0002', {(3,1),(12,31)})]:
        gauge = read_station(output / f'{ident}_Q_Day.Cmd.txt')
        assert tuple(gauge.values) == dummy.DAYS
        values = np.asarray(list(gauge.values.values()))
        np.testing.assert_array_equal(np.isnan(values), [(d.month,d.day) in mask for d in dummy.DAYS])
        assert (values[np.isfinite(values)] >= 0).all()
        for start in range(0,365,10):
            block = values[start:start+10]
            assert len(set(block[np.isfinite(block)])) <= 1
        assert gauge.metadata['latitude (dd)'] == '12.5'
        assert gauge.metadata['catchment area (km²)'] == '12345'
        assert gauge.metadata['dummy data notice'] == dummy.NOTICE
    assert summary['stations']['0003']['valid_days'] == 0
    assert summary['stations']['0004']['status'] == 'missing_source_file'
    assert not (output / '0004_Q_Day.Cmd.txt').exists()
    after = snapshot(output)
    dummy.generate(source, output, selected, overwrite=True)
    assert snapshot(output) == after
    assert snapshot(source) == before


def test_zero_negative_nonfinite_and_empty_source_windows(tmp_path):
    source=tmp_path/'original'; source.mkdir()
    values=year_rows(2000)
    values=[(d, 0 if d.month == 1 else (np.nan if d.month == 2 else q)) for d,q in values]
    values=[(d, -1 if (d.month,d.day)==(3,1) else np.inf if (d.month,d.day)==(3,2) else q)
            for d,q in values]
    raw_file(source/'001_Q_Day.Cmd.txt','001',values)
    selection=tmp_path/'ids.txt'; selection.write_text('001')
    summary=dummy.generate(source,tmp_path/'dummy',selection,min_valid_fraction=.5)
    result=read_station(tmp_path/'dummy/001_Q_Day.Cmd.txt')
    assert all(result.values[d] == 0 for d in dummy.DAYS if d.month == 1)
    assert all(np.isnan(result.values[d]) for d in dummy.DAYS if d.month == 2)
    assert np.isnan(result.values[date(1990,3,1)]) and np.isnan(result.values[date(1990,3,2)])
    assert summary['stations']['001']['valid_days'] <= 365 - 28


def test_conversion_schema_and_artificial_provenance(inputs):
    source, output, selected=inputs
    dummy.generate(source,output,selected)
    processed=output.parent/'processed'
    with pytest.warns(UserWarning,match='0004'):
        assert convert(output,processed,selected) == (4,365)
    with xr.open_dataset(processed/'discharge.nc') as ds:
        assert ds.station_id.values.tolist() == ['0001','0002','0003','0004']
        assert ds.discharge.dims == ('time','station')
        assert ds.discharge.dtype == np.dtype('f4')
        assert ds.data_origin == 'artificial_test'
        assert ds.source == dummy.NOTICE
        assert str(ds.time.values[0])[:10] == '1990-01-01'
        assert str(ds.time.values[-1])[:10] == '1990-12-31'
        assert np.isnan(ds.discharge.values[:,2:]).all()
    with (processed/'stations.csv').open() as stream:
        rows=list(csv.DictReader(stream))
    assert rows[0]['station_id'] == '0001'
    assert rows[0]['latitude'] == '12.5'
    assert rows[0]['area_km2'] == '12345.0'
    assert rows[0]['qc_status'] == 'artificial_test_discharge'
    assert rows[3]['qc_status'] == 'missing_raw_file'
    assert dummy.NOTICE in (processed/'metadata.yaml').read_text()
    from metrics.scripts.align_timeseries import read_daily, evaluation_dates
    from analysis.scripts.select_stations import observation_rows
    read_daily(processed/'discharge.nc', 'observation', evaluation_dates('1990-01-01','1990-12-31'))
    selected_rows, _ = observation_rows(processed/'discharge.nc', processed/'stations.csv',
                                       '1990-01-01', '1990-12-31')
    assert len(selected_rows) == 4


def test_missing_donor_window_is_reported_and_never_filled_from_other_windows(tmp_path):
    source=tmp_path/'raw'; source.mkdir()
    missing={(1,d) for d in range(1,11)}
    earlier=year_rows(1990, {(m,d) for m in range(2,8) for d in range(1,11)})
    raw_file(source/'001_Q_Day.Cmd.txt','001',earlier+year_rows(2000,missing))
    selection=tmp_path/'ids.txt';selection.write_text('001')
    summary=dummy.generate(source,tmp_path/'dummy',selection)
    stats=summary['stations']['001']
    assert stats['source_year'] == 2000 and stats['additional_missing_days'] == 10
    output=read_station(tmp_path/'dummy/001_Q_Day.Cmd.txt')
    assert all(np.isnan(output.values[date(1990,1,d)]) for d in range(1,11))


def test_refuses_original_inputs_changed_dummy_and_unsafe_overwrite(inputs):
    source, output, selected=inputs
    with pytest.raises(FileNotFoundError):convert(source,source.parent/'processed',selected)
    with pytest.raises(ValueError,match='separate'):dummy.generate(source,source,selected)
    dummy.generate(source,output,selected)
    before=snapshot(output)
    with pytest.raises(FileExistsError):dummy.generate(source,output,selected)
    assert snapshot(output) == before
    (output/'unrelated.txt').write_text('keep')
    with pytest.raises(ValueError,match='foreign'):dummy.generate(source,output,selected,overwrite=True)
    (output/'0001_Q_Day.Cmd.txt').write_text('modified')
    with pytest.raises(ValueError,match='changed'):convert(output,output.parent/'processed',selected)


def test_generation_failure_keeps_previous_outputs(inputs,monkeypatch):
    source,output,selected=inputs
    dummy.generate(source,output,selected)
    before=snapshot(output)
    def fail(*args):raise OSError('synthetic failure')
    monkeypatch.setattr(dummy,'write_raw',fail)
    with pytest.raises(OSError,match='synthetic'):dummy.generate(source,output,selected,overwrite=True)
    assert snapshot(output) == before


def test_downstream_conversion_does_not_need_original_files(inputs):
    source,output,selected=inputs
    dummy.generate(source,output,selected)
    for path in source.iterdir():
        path.unlink()
    source.rmdir()
    with pytest.warns(UserWarning,match='0004'):
        convert(output,output.parent/'processed',selected)
    assert (output.parent/'processed/discharge.nc').is_file()


def test_sample_wrappers_only_generation_reads_original_directory():
    root=Path(__file__).resolve().parents[1]
    conversion=(root/'observation/s12-GRDC_dummy_convert.sh').read_text()
    assert 'RAW_SUBDIR="dummy_raw"' in conversion
    assert '-m scripts.convert_dummy' in conversion
    assert 'read_station' not in (root/'observation/scripts/build_station_list.py').read_text()
    maps=(root/'observation/s13-GRDC_dummy_show_map.sh').read_text()
    assert 'processed' in maps and 'RAW_SUBDIR=' not in maps
