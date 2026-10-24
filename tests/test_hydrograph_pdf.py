"""Synthetic checks of the diagnostic PDF; saved metric values are authoritative."""
import csv
from datetime import datetime, timedelta
from pathlib import Path
import re
import shutil
import subprocess
import sys

import numpy as np
import pytest

pytest.importorskip('matplotlib')
from metrics.scripts import plot_hydrograph_pdf as plot
from metrics.scripts import calc_daily
from test_daily_metrics import write_daily


@pytest.fixture
def inputs(tmp_path):
    obs = write_daily(tmp_path/'obs.nc', ['002', '001', '003'],
                      [datetime(2001, 1, 1), datetime(2001, 1, 3)],
                      [[0, 3, np.nan], [5, 6, np.nan]], observation=True)
    paths = []
    for experiment, offset in [('nat', 10), ('lev', 30)]:
        path = write_daily(tmp_path/f'{experiment}.nc', ['004', '001', '002'],
                           [datetime(2001, 1, 2)+timedelta(days=i, hours=9) for i in range(3)],
                           [[offset+i, offset+i+1, offset+i+2] for i in range(3)], experiment=experiment)
        with pytest.warns(UserWarning, match='daily date-label tolerance'):
            calc_daily.run(obs_file=obs, matchup_file=path, output_dir=tmp_path/experiment,
                           dataset='synthetic', experiment=experiment, obs_product='GRDC_test',
                           start_date='2001-01-01', end_date='2001-01-05')
        paths.append(path)
    stations = tmp_path/'stations.csv'; stations.write_text('station_id\n002\n001\n003\n')
    selection = tmp_path/'selection.csv'
    selection.write_text('station_id,station_name\n004,Missing observation\n002,Gapped gauge\n003,All unavailable\n001,Normal gauge\n')
    return dict(obs_file=obs, obs_stations_file=stations, station_list=selection,
                nat_file=paths[0], lev_file=paths[1],
                nat_metrics=tmp_path/'nat/GRDC_test_daily_metrics.csv',
                lev_metrics=tmp_path/'lev/GRDC_test_daily_metrics.csv',
                start_date='2001-01-01', end_date='2001-01-05',
                nat_experiment='nat', lev_experiment='lev', obs_product='GRDC_test')


def prepare(inputs):
    with pytest.warns(UserWarning, match='daily date-label tolerance'):
        return plot.prepare(**inputs)


def pdf_text(path):
    if not shutil.which('pdftotext'):
        pytest.skip('PDF text validation requires optional Poppler pdftotext')
    return subprocess.check_output(['pdftotext', '-layout', str(path), '-'], text=True)


def test_exact_selection_order_gaps_and_correct_physical_dates(inputs):
    data = prepare(inputs)
    assert list(data.stations) == ['004', '002', '003', '001']
    # Missing whole observation dates remain gaps; zero is retained.
    np.testing.assert_equal(data.values[0, :, 1], [0, np.nan, 5, np.nan, np.nan])
    # cama-end has one shift, with the approved residual 9-hour tolerance.
    np.testing.assert_equal(data.values[1, :, 1], [12, 13, 14, np.nan, np.nan])
    np.testing.assert_equal(data.values[2, :, 1], [32, 33, 34, np.nan, np.nan])
    # Requested station absent from observations still receives its model curve.
    np.testing.assert_equal(data.values[1, :, 0], [10, 11, 12, np.nan, np.nan])
    assert np.isnan(data.values[:, :, 2]).all()
    figure = plot.draw_page(data, 1, '002')
    np.testing.assert_equal(figure.axes[-1].lines[0].get_ydata(), data.values[0, :, 1])
    assert [line.get_label() for line in figure.axes[-1].lines] == list(plot.LABELS)
    assert [line.get_color() for line in figure.axes[-1].lines] == list(plot.COLORS)
    assert plot.coordinate('168.842') == '168.8420'
    assert plot.coordinate('nan') == 'N/A'
    figure.clear()


def test_metric_display_uses_saved_values_and_exact_ns_column(inputs):
    path = inputs['nat_metrics']
    with path.open() as stream:
        reader = csv.DictReader(stream); fields = reader.fieldnames; rows = list(reader)
    for row in rows:
        row.update(bias='123.456', pc_bias='0.987', NS='-7.25', kge='nan')
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields); writer.writeheader(); writer.writerows(rows)
    data = prepare(inputs); cells = plot.table_cells(data, '002')
    assert cells[0][1] == '123' and cells[3][1] == '-7.25' and cells[4][1] == 'N/A'
    assert plot.table_cells(data, '004')[0][1:] == ['N/A', 'N/A']


def test_pdf_all_pages_selectable_text_order_missing_and_repeat(inputs, tmp_path):
    path = tmp_path/'hydrographs.pdf'
    with pytest.warns(UserWarning): summary = plot.run(output_file=path, overwrite=True, **inputs)
    assert summary == dict(requested=4, pages=4, observation=2, nat=3, lev=3, insufficient_pairs=2)
    text = pdf_text(path); pages = text.rstrip('\f\n').split('\f')
    assert len(pages) == 4
    for page, ident in zip(pages, ('004', '002', '003', '001')):
        assert f'GRDC {ident}' in page
    assert 'Observation unavailable' in pages[0]
    assert all(message in pages[2] for message in ('Observation unavailable', 'NAT unavailable', 'LEV unavailable'))
    assert 'N/A' in pages[2] and 'missing_model_station' in pages[2]
    before = path.read_bytes()
    with pytest.raises(FileExistsError, match='overwrite is disabled'):
        plot.run(output_file=path, overwrite=False, **inputs)
    assert path.read_bytes() == before
    with pytest.warns(UserWarning): plot.run(output_file=path, overwrite=True, **inputs)
    assert len(pdf_text(path).rstrip('\f\n').split('\f')) == 4
    assert not list(tmp_path.glob('.metrics-hydrograph-*'))


def test_failed_generation_preserves_existing_pdf_and_cleans_temporary(inputs, tmp_path, monkeypatch):
    path = tmp_path/'existing.pdf'; path.write_bytes(b'previous complete PDF')
    original = plot.draw_page
    def fail(data, column, ident):
        if column == 1: raise RuntimeError('synthetic drawing failure')
        return original(data, column, ident)
    monkeypatch.setattr(plot, 'draw_page', fail)
    with pytest.warns(UserWarning), pytest.raises(RuntimeError, match='synthetic drawing'):
        plot.run(output_file=path, overwrite=True, **inputs)
    assert path.read_bytes() == b'previous complete PDF'
    assert not list(tmp_path.glob('.metrics-hydrograph-*'))


@pytest.mark.parametrize('problem', ['missing_csv', 'wrong_period', 'duplicate', 'wrong_experiment'])
def test_bad_inputs_fail_clearly(inputs, problem):
    if problem == 'missing_csv':
        inputs['nat_metrics'].unlink(); error = 'Metrics CSV missing'
    elif problem == 'wrong_period':
        inputs['end_date'] = '2001-01-06'; error = 'Metrics period differs'
    elif problem == 'duplicate':
        inputs['station_list'].write_text('station_id\n001\n001\n'); error = 'duplicate'
    else:
        inputs['nat_experiment'] = 'lev'; error = 'experiment disagrees'
    if problem == 'wrong_experiment':
        with pytest.warns(UserWarning), pytest.raises(ValueError, match=error): plot.prepare(**inputs)
    else:
        with pytest.raises((ValueError, FileNotFoundError), match=error): plot.prepare(**inputs)


def test_output_cannot_replace_input(inputs):
    with pytest.raises(ValueError, match='overlaps an input'):
        plot.run(output_file=inputs['nat_metrics'], overwrite=True, **inputs)


def test_production_default_output_base_is_product_and_type_only():
    wrapper = Path(plot.__file__).resolve().parents[1] / 't13-GRDC_2019_hydrograph.sh'
    expected = 'OUTPUT_FILE="${OUTPUT_FILE:-${METRICS_ROOT}/hydrograph/${OBS_PRODUCT}_hydrograph.pdf}"'
    assert expected in wrapper.read_text()


def test_wrapper_runs_from_unrelated_directory_with_spaces(inputs, tmp_path):
    root = tmp_path/'portable repo'; module = root/'metrics'; module.mkdir(parents=True)
    source = Path(plot.__file__).resolve().parents[1]
    shutil.copytree(source/'scripts', module/'scripts', ignore=shutil.ignore_patterns('__pycache__'))
    script = (source/'s13-GRDC_dummy_hydrograph.sh').read_text()
    from metrics.scripts import calc_improvement
    model_root=root/'models';metric_root=root/'saved';improvement_root=root/'improvement'
    for name in ('nat','lev'):
        directory=model_root/name;directory.mkdir(parents=True)
        shutil.copy2(inputs[name+'_file'],directory/'GRDC_test_discharge.nc')
        directory=metric_root/name;directory.mkdir(parents=True)
        for suffix in ('.csv','.nc'):
            shutil.copy2(inputs[name+'_metrics'].with_suffix(suffix),directory/('GRDC_test_daily_metrics'+suffix))
    calc_improvement.run(baseline_file=inputs['nat_metrics'],compare_files=[inputs['lev_metrics']],
        baseline='nat',compare=['lev'],obs_product='GRDC_test',output_dir=improvement_root,overwrite=True)
    mapping = {'OBS_FILE': inputs['obs_file'], 'OBS_STATIONS_FILE': inputs['obs_stations_file'],
               'STATION_LIST': inputs['station_list'], 'MODEL_ROOT': model_root, 'METRICS_ROOT': metric_root,
               'IMPROVEMENT_ROOT': improvement_root, 'BASELINE':'nat','COMPARE':'lev',
               'OUTPUT_FILE': root/'output with spaces.pdf', 'START_DATE': inputs['start_date'],
               'END_DATE': inputs['end_date'], 'SORT_EXPERIMENT':'lev',
               'OBS_PRODUCT': 'GRDC_test', 'PYTHON': sys.executable,
               'STATIONS_PER_PAGE': '1', 'SORT_BY': 'original'}
    for key, value in mapping.items():
        script = re.sub(rf'^{key}=.*$', f'{key}="{value}"', script, flags=re.MULTILINE)
    wrapper = module/'s13-GRDC_dummy_hydrograph.sh'; wrapper.write_text(script)
    completed = subprocess.run(['bash', str(wrapper)], cwd=tmp_path, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    assert 'Stations=4; PDFs=' in completed.stdout
    indexes = list(root.glob('*_pdf_index.csv'))
    assert len(indexes) == 1
    assert indexes[0].name == 'output with spaces_pdf_index.csv'
    assert (root/'output with spaces_period_selection.csv').is_file()
    pdfs = [*root.glob('detail/*.pdf'), *root.glob('overview/*.pdf')]
    assert pdfs and all('output with spaces' in path.name for path in pdfs)
    assert len(pdfs) == len(set(pdfs))
    with indexes[0].open() as stream:
        rows = list(csv.DictReader(stream))
    assert {row['plot_type'] for row in rows} == {'detail', 'overview'}
    for kind in ('detail', 'overview'):
        assert sum(int(row['station_count']) for row in rows if row['plot_type'] == kind) == 4
    assert all((root / row['pdf_filename']).is_file() for row in rows)


@pytest.fixture
def sorting_data():
    ids = ['030', '002', '004', '001', '099']
    stations = {ident: dict(station_name='Synthetic gauge', area_km2=area)
                for ident, area in zip(ids, [100, 100, None, 20, np.nan])}
    # Differing permutations ensure the metric key and NAT/LEV source are checked.
    metrics = []
    for experiment in range(2):
        values = ([3, 1, np.nan, 2, np.nan] if experiment == 0 else [1, 3, np.nan, 2, np.nan])
        metrics.append({ident: dict(NS=value, kge=-value, rmse=10-value, bias=-value,
                                   missing_rate_obs=missing)
                        for ident, value, missing in zip(ids, values, [0.1, 0.8, np.nan, 0.1, np.nan])})
    return plot.Hydrographs(np.arange('2001-01-01', '2001-01-04', dtype='datetime64[D]'),
                           stations, np.ones((3, 3, 5)), tuple(metrics), ('synthetic',)*3)


def test_area_missing_original_and_id_ties(sorting_data):
    data = sorting_data
    assert plot.sort_stations(data, 'original', 'desc', 'lev') == ['030', '002', '004', '001', '099']
    assert plot.sort_stations(data, 'area', 'asc') == ['001', '002', '030', '004', '099']
    assert plot.sort_stations(data, 'area', 'desc') == ['002', '030', '001', '004', '099']
    assert plot.sort_stations(data, 'missing', 'asc') == ['001', '030', '002', '004', '099']
    assert plot.sort_stations(data, 'missing', 'desc', 'lev') == ['002', '001', '030', '004', '099']


@pytest.mark.parametrize('metric', ['nse', 'kge', 'rmse', 'bias'])
@pytest.mark.parametrize('experiment', ['nat', 'lev'])
@pytest.mark.parametrize('direction', ['asc', 'desc'])
def test_performance_sort_uses_saved_values_and_absolute_bias(sorting_data, metric, experiment, direction):
    ascending = ['002', '001', '030'] if experiment == 'nat' else ['030', '001', '002']
    # kge and rmse use a deliberately reversed permutation from NSE/Bias.
    if metric in ('kge', 'rmse'): ascending = ascending[::-1]
    expected = (ascending if direction == 'asc' else ascending[::-1]) + ['004', '099']
    assert plot.sort_stations(sorting_data, metric, direction, experiment) == expected


@pytest.mark.parametrize('options,message', [
    ({'stations_per_page':3}, 'STATIONS_PER_PAGE'),
    ({'sort_by':'correlation'}, 'SORT_BY'),
    ({'sort_order':'up'}, 'SORT_ORDER'),
    ({'sort_experiment':'both'}, 'SORT_EXPERIMENT')])
def test_invalid_layout_sort_options_fail_before_reading_inputs(tmp_path, options, message):
    with pytest.raises(ValueError, match=message):
        plot.run(output_file=tmp_path/'no.pdf', **options)
    assert not (tmp_path/'no.pdf').exists()


@pytest.mark.parametrize('count,expected', [(1,100), (6,17), (12,9)])
def test_100_stations_pagination_once_each_and_order(tmp_path, count, expected, monkeypatch):
    ids = [f'{index:07d}' for index in range(100)]
    stations = {ident: dict(station_name='Synthetic gauge', area_km2=index)
                for index, ident in enumerate(ids)}
    values = np.ones((3, 3, 100)); values[0, :, ::3] = np.nan
    metrics = tuple({ident: dict(NS=np.nan if index%3 == 0 else index,
                                 kge=index, rmse=index, bias=-index) for index, ident in enumerate(ids)}
                    for _ in range(2))
    data = plot.Hydrographs(np.arange('2001-01-01','2001-01-04',dtype='datetime64[D]'),
                           stations, values, metrics, ('synthetic',)*3)
    monkeypatch.setattr(plot, 'prepare', lambda **kwargs: data)
    path = tmp_path/f'{count}pp.pdf'
    summary = plot.run(output_file=path, obs_product='synthetic', stations_per_page=count,
                       sort_by='area', sort_order='desc')
    assert summary['requested'] == 100 and summary['pages'] == expected
    text = pdf_text(path)
    assert len(text.rstrip('\f\n').split('\f')) == expected
    matches = re.findall(r'GRDC (\d{7})', text)
    assert len(matches) == len(set(matches)) == 100
    # Poppler layout text may group metric rows across columns, but titles stay row-major.
    assert matches == ids[::-1]


@pytest.mark.parametrize('count', [2,4,6,12])
def test_grid_dimensions_shared_legend_and_no_clipped_text(sorting_data, count):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    data = sorting_data
    data.stations['030']['station_name'] = 'BEAVER ARMY TERMINAL NEAR QUINCY, OR'
    columns = {ident:index for index,ident in enumerate(data.stations)}
    requested = list(data.stations)[:count]
    fig = plot.draw_grid_page(data, requested, columns, count, 1, 1, 'test')
    assert len(fig.legends) == 1
    assert len(fig.axes) == len(requested)*3
    canvas = FigureCanvasAgg(fig); canvas.draw(); renderer = canvas.get_renderer()
    for ax in fig.axes:
        for text in ax.texts:
            box = text.get_window_extent(renderer)
            assert box.x0 >= ax.bbox.x0-1 and box.x1 <= ax.bbox.x1+1
            assert box.y0 >= ax.bbox.y0-1 and box.y1 <= ax.bbox.y1+1
    for legend in fig.legends:
        box = legend.get_window_extent(renderer)
        assert box.x0 >= 0 and box.x1 <= fig.bbox.width
    fig.clear()


def test_configuration_filenames():
    assert plot.configuration_suffix(1, 'original', 'desc', 'lev') == '1pp_original'
    assert plot.configuration_suffix(6, 'area', 'desc', 'lev') == '6pp_area_desc'
    assert plot.configuration_suffix(12, 'nse', 'desc', 'nat') == '12pp_nse_nat_desc'


@pytest.mark.parametrize('setting,value,message', [
    ('STATIONS_PER_PAGE','3','STATIONS_PER_PAGE'), ('SORT_BY','unknown','SORT_BY'),
    ('SORT_ORDER','up','SORT_ORDER'), ('SORT_EXPERIMENT','both','SORT_EXPERIMENT')])
def test_wrapper_rejects_invalid_configuration_without_inputs(tmp_path, setting, value, message):
    source = Path(plot.__file__).resolve().parents[1]/'s13-GRDC_dummy_hydrograph.sh'
    script = re.sub(rf'^{setting}=.*$', f'{setting}="{value}"', source.read_text(), flags=re.MULTILINE)
    wrapper=tmp_path/'wrapper.sh'; wrapper.write_text(script)
    result=subprocess.run(['bash',str(wrapper)],cwd=tmp_path,capture_output=True,text=True)
    assert result.returncode != 0 and message in result.stderr
    assert not list(tmp_path.glob('*.pdf'))
