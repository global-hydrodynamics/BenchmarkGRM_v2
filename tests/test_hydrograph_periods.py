"""Observation-only calendar selection and staged long-term hydrograph products."""
import csv
from datetime import datetime, timedelta
import hashlib
import re
from pathlib import Path
import shutil
import subprocess

import numpy as np
import pytest

from metrics.scripts import hydrograph_periods as periods
from metrics.scripts import plot_hydrograph_pdf as plot
from metrics.scripts import calc_daily, calc_improvement
from test_daily_metrics import write_daily


def dates(start='2000-01-01', end='2002-12-31'):
    return np.arange(np.datetime64(start), np.datetime64(end) + np.timedelta64(1, 'D'), dtype='datetime64[D]')


def select(q, axis=None, **settings):
    axis = dates() if axis is None else axis
    if q.ndim == 1:
        q = q[:, None]
    stations = {f'{i:03d}': {} for i in range(q.shape[1])}
    return periods.select_periods(axis, q, stations, **settings)


def test_latest_pair_not_best_and_each_year_separately():
    axis = dates()
    q = np.ones(len(axis))
    q[:366] = 0  # Valid zero discharge counts in the leap year.
    row = select(q)['000']
    assert (row['selected_start_date'], row['selected_end_date']) == ('2001-01-01', '2002-12-31')
    # Newest year's 40% cannot be rescued by 100% in the preceding year.
    q[periods.date_slice(axis, '2002-05-27', '2002-12-31')] = np.nan
    row = select(q)['000']
    assert row['selection_status'] == 'two_year'
    assert row['selected_start_date'] == '2000-01-01'
    assert row['first_year_coverage'] == row['second_year_coverage'] == 1
    assert row['n_expected'] == row['n_valid_obs'] == 731


def test_single_year_fallback_and_absent_years():
    axis = dates()
    q = np.full(len(axis), np.nan)
    q[:366] = 1
    q[-365:] = 1
    row = select(q)['000']
    assert row['selection_status'] == 'one_year' and row['selected_start_date'] == '2002-01-01'
    assert row['n_expected'] == 365 and row['second_year_coverage'] == ''


def test_missing_invalid_and_masked_values():
    q = np.ma.array([0, np.nan, -999, 1e20, -1, 1e9 + 1, 12, 5], mask=[0,0,0,0,0,0,1,0])
    row = select(q, dates('2000-01-01', '2000-01-08'), mode='fixed')['000']
    assert row['n_valid_obs'] == 2 and row['obs_coverage'] == .25
    assert row['latest_valid_observation_date'] == '2000-01-08'


@pytest.mark.parametrize('valid_count,accepted', [(292, False), (293, True)])
def test_leap_denominator_threshold(valid_count, accepted):
    axis = dates('2000-01-01', '2000-12-31')
    q = np.full(366, np.nan); q[:valid_count] = 0
    row = select(q, axis)['000']
    assert (row['selection_status'] == 'one_year') == accepted
    if accepted:
        assert row['obs_coverage'] == valid_count / 366
    else:
        assert row['selected_start_date'] == row['obs_coverage'] == ''
        assert row['selected_years'] == 0


def test_partial_years_excluded_and_diagnostic_axis():
    axis = dates('2000-02-01', '2002-11-30')
    row = select(np.ones(len(axis)), axis)['000']
    assert row['selection_status'] == 'one_year' and row['selected_start_date'] == '2001-01-01'
    row = select(np.full(len(axis), np.nan), axis)['000']
    assert row['diagnostic_start_date'] == '2001-01-01'
    assert row['latest_valid_observation_date'] == ''
    short = dates('2000-02-01', '2000-03-01')
    row = select(np.ones(len(short)), short)['000']
    assert row['selection_status'] == 'insufficient_obs'
    assert row['diagnostic_start_date'] == '2000-02-01'


def test_fixed_arbitrary_window_ignores_coverage():
    row = select(np.full(len(dates()), np.nan), mode='fixed',
                 detail_start_date='2000-02-29', detail_end_date='2000-03-01')['000']
    assert row['selection_status'] == 'fixed' and row['n_expected'] == 2
    assert row['n_valid_obs'] == row['obs_coverage'] == 0
    with pytest.raises(ValueError, match='within'):
        select(np.ones(len(dates())), mode='fixed', detail_end_date='2003-01-01')


@pytest.mark.parametrize('settings', [dict(min_obs_coverage=-.1), dict(min_obs_coverage=np.nan),
    dict(min_obs_coverage=1.1), dict(detail_years=3), dict(fallback_years=0), dict(mode='unknown')])
def test_bad_settings(settings):
    with pytest.raises(ValueError):
        select(np.ones(len(dates())), **settings)


def test_overview_complete_years_and_full_range():
    axis = dates('1990-01-01', '2020-12-31')
    assert periods.overview_period(axis, 30) == ('1991-01-01', '2020-12-31', False)
    assert periods.overview_period(axis, 0) == ('1990-01-01', '2020-12-31', False)
    assert periods.overview_period(dates('2000-02-01', '2002-11-30'), 30) == ('2001-01-01', '2001-12-31', False)
    assert periods.overview_period(dates('2000-02-01', '2000-03-01'), 30)[2]
    with pytest.raises(ValueError):
        periods.overview_period(axis, -1)


@pytest.fixture
def long_inputs(tmp_path):
    axis = dates()
    times = [datetime(2000, 1, 1) + timedelta(days=i) for i in range(len(axis))]
    q = np.full((len(axis), 3), np.nan)
    q[:731, 0] = np.arange(731) % 17  # station 002: older qualifying pair
    q[-365:, 1] = np.arange(365) % 13  # station 001: latest single year
    obs = write_daily(tmp_path/'obs.nc', ['002', '001', '003'], times, q, observation=True)
    stations = tmp_path/'stations.csv'; stations.write_text('station_id\n002\n001\n003\n')
    selection = tmp_path/'selection.csv'
    selection.write_text('station_id,station_name,area_km2\n004,Absent observation,40\n002,Pair gauge,30\n001,Single gauge,20\n003,Missing gauge,10\n')
    models, metrics = [], []
    for experiment, offset in [('nat', 1), ('lev', 2), ('new', 3)]:
        model = write_daily(tmp_path/f'{experiment}.nc', ['001', '002', '004'],
                            [t + timedelta(days=1) for t in times],
                            np.tile(np.arange(len(axis))[:, None] % 19 + offset, (1, 3)), experiment=experiment)
        calc_daily.run(obs_file=obs, matchup_file=model, output_dir=tmp_path/experiment,
                       dataset='synthetic', experiment=experiment, obs_product='GRDC_test',
                       start_date='2000-01-01', end_date='2002-12-31')
        models.append(model); metrics.append(tmp_path/experiment/'GRDC_test_daily_metrics.csv')
    products = calc_improvement.run(baseline_file=metrics[0], compare_files=metrics[1:], baseline='nat',
                                   compare=['lev', 'new'], obs_product='GRDC_test', output_dir=tmp_path/'imi')
    return dict(obs_file=obs, obs_stations_file=stations, station_list=selection,
                model_files=models, metrics_files=metrics, improvement_files=[p[0] for p in products],
                baseline='nat', compare=['lev', 'new'], obs_product='GRDC_test',
                start_date='2000-01-01', end_date='2002-12-31')


def options(tmp_path):
    return dict(output_file=tmp_path/'detail.pdf', period_mode='auto', write_overview=True,
                write_period_csv=True, sort_by='original', sort_experiment='nat', stations_per_page=6)


def test_bundle_csv_saved_metrics_and_single_load(long_inputs, tmp_path, monkeypatch):
    paths = [long_inputs['obs_file'], *long_inputs['model_files'], *long_inputs['metrics_files'],
             *long_inputs['improvement_files']]
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    def forbidden(**kwargs):
        pytest.fail('Plotting must not recalculate scores')
    monkeypatch.setattr(calc_daily, 'run', forbidden)
    monkeypatch.setattr(calc_improvement, 'run', forbidden)
    original = plot.read_daily
    calls = []
    def counted(*args, **kwargs):
        calls.append(args[0]); return original(*args, **kwargs)
    monkeypatch.setattr(plot, 'read_daily', counted)
    result = plot.run(**long_inputs, **options(tmp_path))
    assert len(calls) == 4 and len(set(calls)) == 4
    assert result['selection_statuses'] == {'two_year': 1, 'one_year': 1, 'insufficient_obs': 2}
    assert [Path(path).name for path in result['outputs']] == [
        'detail.pdf', 'detail_overview.pdf', 'detail_period_selection.csv']
    with Path(result['outputs'][-1]).open() as stream:
        reader = csv.DictReader(stream); rows = list(reader)
        assert tuple(reader.fieldnames) == periods.CSV_FIELDS
    assert [row['station_id'] for row in rows] == ['004', '002', '001', '003']
    assert rows[0]['selected_years'] == '0' and rows[0]['n_expected'] == ''
    assert rows[1]['selected_start_date'] == '2000-01-01' and rows[1]['n_expected'] == '731'
    assert rows[2]['selected_start_date'] == '2002-01-01' and rows[2]['n_expected'] == '365'
    assert before == {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    if shutil.which('pdftotext'):
        text = subprocess.check_output(['pdftotext', '-layout', result['outputs'][0], '-'], text=True)
        page_count = text.count('\f')
        text = ' '.join(text.split())
        assert all(word in text for word in ('2000-01-01', '2001-12-31', '2002-01-01', '2002-12-31', 'No qualifying observation period', 'Metrics / IMI'))
        assert len(re.findall(r'GRDC \d{3}', text)) == 4
        assert page_count == 1
        text = subprocess.check_output(['pdftotext', '-layout', result['outputs'][1], '-'], text=True)
        assert 'Observation strip' in text and len(re.findall(r'GRDC \d{3}', text)) == 4
        assert 'IMI NSE' not in text
    assert not list(tmp_path.glob('.metrics-hydrograph-*'))


@pytest.mark.parametrize('count', [1, 2, 4, 6, 12])
def test_station_windows_layout_and_overview_strip(long_inputs, count):
    data = plot.prepare(**long_inputs)
    selected = periods.select_periods(data.dates, data.values[0], data.stations)
    columns = {ident: i for i, ident in enumerate(data.stations)}
    group = list(data.stations)[:count]
    if count == 1:
        figure = plot.draw_page(data, 0, group[0], selected[group[0]])
    else:
        figure = plot.draw_grid_page(data, group, columns, count, 1, 1, 'test', selected)
    curves = [ax for ax in figure.axes if ax.lines]
    assert len(curves) == len(group)
    for ident, ax in zip(group, curves):
        expected, _, _ = plot.window(data, selected[ident])
        np.testing.assert_array_equal(ax.lines[0].get_xdata(), expected)
        assert '2000-01-01' in '\n'.join(text.get_text() for text in figure.texts)
    figure.clear()
    figure = plot.draw_overview_page(data, group, columns, count, 1, 1, 'test',
                                     '2000-01-01', '2002-12-31')
    images = [im for ax in figure.axes for im in ax.images]
    assert len(images) == len(group)
    for ident, image in zip(group, images):
        np.testing.assert_array_equal(image.get_array()[0],
                                     periods.valid_discharge(data.values[0, :, columns[ident]]))
    figure.clear()


def test_missing_model_does_not_change_selection(long_inputs):
    data = plot.prepare(**long_inputs)
    a = periods.select_periods(data.dates, data.values[0], data.stations)
    data.values[1:] = np.nan
    b = periods.select_periods(data.dates, data.values[0], data.stations)
    assert a == b


def test_bundle_failure_preserves_all_outputs(long_inputs, tmp_path, monkeypatch):
    config = options(tmp_path)
    result = plot.run(**long_inputs, **config)
    original = {Path(p): Path(p).read_bytes() for p in result['outputs']}
    with pytest.raises(FileExistsError):
        plot.run(**long_inputs, **config)
    def fail(*args, **kwargs):
        raise OSError('render failed')
    monkeypatch.setattr(plot, 'draw_overview_page', fail)
    with pytest.raises(OSError, match='render failed'):
        plot.run(**long_inputs, **config, overwrite=True)
    assert original == {p: p.read_bytes() for p in original}
    assert not list(tmp_path.glob('.metrics-hydrograph-*'))


def test_bundle_rollback_on_publish_failure(tmp_path, monkeypatch):
    work = tmp_path/'work'; work.mkdir()
    pairs = []
    for name in ('detail.pdf', 'overview.pdf', 'period.csv'):
        source, target = work/name, tmp_path/name
        source.write_text('new'); target.write_text('old')
        pairs.append((source, target))
    original = periods.os.replace
    count = 0
    def fail(source, target):
        nonlocal count
        count += 1
        if count == 2:
            raise OSError('publish failed')
        return original(source, target)
    monkeypatch.setattr(periods.os, 'replace', fail)
    with pytest.raises(OSError, match='publish failed'):
        periods.publish_bundle(pairs, True, work)
    assert all(target.read_text() == 'old' for _, target in pairs)


def test_fixed_bundle_sorting_and_output_switches(long_inputs, tmp_path):
    result = plot.run(**long_inputs, output_file=tmp_path/'fixed.pdf', period_mode='fixed',
        detail_start_date='2002-02-01', detail_end_date='2002-03-01',
        write_period_csv=True, write_overview=False, sort_by='area', sort_order='desc',
        sort_experiment='nat', stations_per_page=1)
    assert result['pages'] == 4 and result['overview_period'] is None
    assert len(result['outputs']) == 2
    with Path(result['outputs'][-1]).open() as stream:
        rows = list(csv.DictReader(stream))
    assert [row['station_id'] for row in rows] == ['003', '001', '002', '004']
    assert all(row['selection_status'] == 'fixed' and row['n_expected'] == '29' for row in rows)
    assert {row['station_id']: row for row in rows}['004']['n_valid_obs'] == '0'
    if shutil.which('pdftotext'):
        text = subprocess.check_output(['pdftotext', '-layout', result['outputs'][0], '-'], text=True)
        assert text.count('\f') == 4
        assert 'Hydrograph: 2002-02-01 to 2002-03-01' in text
        assert 'Metrics / IMI: 2000-01-01 to 2002-12-31' in text


def test_disk_backed_alignment_matches_legacy_arrays(long_inputs, tmp_path):
    normal = plot.prepare(**long_inputs)
    mapped = plot.prepare(**long_inputs, values_file=tmp_path/'values.dat')
    try:
        assert isinstance(mapped.values, np.memmap)
        np.testing.assert_array_equal(normal.values, mapped.values)
        assert normal.metrics == mapped.metrics and normal.improvements == mapped.improvements
    finally:
        mapped.values._mmap.close()


def test_unsafe_companion_and_input_overlap_rejected(long_inputs, tmp_path):
    config = options(tmp_path)
    csv_file = tmp_path/'detail_period_selection.csv'
    csv_file.symlink_to(long_inputs['station_list'])
    with pytest.raises(ValueError, match='Unsafe|overlaps'):
        plot.run(**long_inputs, **config, overwrite=True)
    assert not (tmp_path/'detail.pdf').exists()
    with pytest.raises(ValueError, match='overlaps'):
        periods.check_outputs([long_inputs['obs_file']], {long_inputs['obs_file'].resolve()}, True)
