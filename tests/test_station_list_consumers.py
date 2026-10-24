"""Station List column-order compatibility across Observation/Matchup/Metrics."""
import csv
from pathlib import Path

import numpy as np
import pytest
import xarray as xr
from netCDF4 import Dataset

from scripts.convert import convert_grdc, read_selection
from matchup.scripts.extract_discharge import read_stations
from metrics.scripts.calc_improvement import read_rows as improvement_rows
from metrics.scripts.plot_hydrograph_pdf import read_rows as hydrograph_rows
from test_grdc import make_file
from test_matchup_extraction import make_inputs, extractor

STANDARD = ('station_id', 'latitude', 'longitude', 'area_km2', 'station_name', 'river_name')
LEGACY = ('station_id', 'station_name', 'river_name', 'country', 'latitude', 'longitude',
          'area_km2', 'metadata_source', 'raw_file_status')
EXTRAS = ('country', 'metadata_source', 'raw_file_status')


def station(ident, latitude, longitude, area='1234'):
    return dict(station_id=ident, latitude=latitude, longitude=longitude, area_km2=area,
                station_name='Gauge, 観測点 ' + ident, river_name='Rivière', country='ZZ',
                metadata_source='synthetic selection', raw_file_status='available')


def write_list(path, columns, rows):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)


@pytest.mark.parametrize('order', ['standard', 'legacy', 'reversed'])
@pytest.mark.parametrize('optional', [False, True])
def test_all_station_list_readers_use_names_and_preserve_ids_and_metadata(tmp_path, order, optional):
    columns = STANDARD + (EXTRAS if optional else ())
    if order == 'legacy':
        columns = tuple(name for name in LEGACY if name in columns)
    elif order == 'reversed':
        columns = columns[::-1]
    originals = [station('002', '-20', '100'), station('001', '20', '-100', area='')]
    path = tmp_path/'Station_List.csv'
    write_list(path, columns, originals)
    expected = [{name: row[name] for name in columns} for row in originals]
    assert read_selection(path) == expected
    assert list(improvement_rows(path).values()) == expected
    assert list(hydrograph_rows(path, ('station_id',)).values()) == expected
    stations = read_stations(path)
    assert [s.id for s in stations] == ['002', '001']
    assert [(s.latitude, s.longitude) for s in stations] == [(-20, 100), (20, -100)]
    assert [s.metadata for s in stations] == expected


def test_converter_standard_and_legacy_lists_produce_identical_decoded_outputs(tmp_path):
    raw = tmp_path/'raw'
    raw.mkdir()
    make_file(raw/'001_Q_Day.Cmd.txt', '001',
              [('2001-01-01', '0'), ('2001-01-03', '-999.000'), ('2001-01-04', '-1.5')])
    make_file(raw/'002_Q_Day.Cmd.txt', '002', [('2001-01-02', '10')])
    rows = [station('002', '10', '20'), station('003', '11', '21'), station('001', '10', '20')]
    rows[1]['raw_file_status'] = 'missing_raw_file'
    outputs = []
    for name, columns in [('legacy', LEGACY), ('standard', STANDARD + EXTRAS)]:
        selection, output = tmp_path/f'{name}.csv', tmp_path/name
        write_list(selection, columns, rows)
        with pytest.warns(UserWarning, match='003'):
            convert_grdc(raw, output, engine='scipy', station_list=selection)
        outputs.append(output)
    for name in ('stations.csv', 'metadata.yaml'):
        assert (outputs[0]/name).read_bytes() == (outputs[1]/name).read_bytes()
    with xr.open_dataset(outputs[0]/'discharge.nc', engine='scipy') as old, \
            xr.open_dataset(outputs[1]/'discharge.nc', engine='scipy') as new:
        old.attrs.pop('created_at')
        new.attrs.pop('created_at')
        xr.testing.assert_identical(old, new)
        assert new.station_id.values.tolist() == ['002', '003', '001']
        assert np.isnan(new.discharge.values[:, 1]).all()
        assert new.discharge.sel(time='2001-01-01').values[2] == 0
        assert new.discharge.sel(time='2001-01-04').values[2] == -1.5
        assert np.isnan(new.discharge.sel(time='2001-01-03').values[2])
    with (outputs[1]/'stations.csv').open(newline='') as stream:
        missing = list(csv.DictReader(stream))[1]
    assert missing['station_name'] == rows[1]['station_name']
    assert missing['river_name'] == rows[1]['river_name']
    assert float(missing['area_km2']) == 1234
    assert float(missing['latitude']) == 11 and float(missing['longitude']) == 21


def test_extraction_standard_and_legacy_lists_preserve_values_and_summary_metadata(tmp_path):
    kwargs, values = make_inputs(tmp_path)
    rows = [station('002', '-20', '100'), station('001', '20', '-100')]
    outputs, summaries = [], []
    for name, columns in [('legacy', LEGACY), ('standard', STANDARD + EXTRAS)]:
        selection = tmp_path/f'{name}.csv'
        write_list(selection, columns, rows)
        path = extractor.extract(**dict(kwargs, station_list=selection, output_dir=tmp_path/name))
        outputs.append(path)
        with (path.parent/'TestGauge_station_summary.csv').open(newline='') as stream:
            reader = csv.DictReader(stream)
            assert reader.fieldnames[:len(columns)] == list(columns)
            summaries.append(list(reader))
    assert summaries[0] == summaries[1]
    with Dataset(outputs[0]) as old, Dataset(outputs[1]) as new:
        assert set(old.variables) == set(new.variables)
        for name in old.variables:
            np.testing.assert_equal(old[name][:], new[name][:])
        np.testing.assert_equal(new['discharge'][:],
                                np.column_stack((values[:, 1, 3], values[:, 0, 0] + values[:, 0, 1])))
    assert [row['station_id'] for row in summaries[1]] == ['002', '001']
    for result, original in zip(summaries[1], rows):
        assert {name: result[name] for name in original} == original
