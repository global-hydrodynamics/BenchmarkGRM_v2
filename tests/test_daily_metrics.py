"""Independent synthetic checks of physical-date matching and Zhou daily metrics."""
import ast
import csv
from datetime import datetime, timedelta
import json
import math
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys

import numpy as np
from netCDF4 import Dataset, date2num, num2date
import pytest

from metrics.scripts import align_timeseries as align
from metrics.scripts import calc_daily as daily
from metrics.scripts import metric_functions as mf
from metrics.scripts import output_writers as writers

REPO = Path(__file__).resolve().parents[1]


def write_daily(path, ids, dates, values, *, observation=False, experiment='nat', calendar='proleptic_gregorian'):
    path.parent.mkdir(parents=True, exist_ok=True)
    with Dataset(path, 'w', format='NETCDF4') as ds:
        ds.createDimension('time', len(dates))
        ds.createDimension('station', len(ids))
        station = ds.createVariable('station_id', str, ('station',))
        station[:] = np.asarray(ids, dtype=object)
        time = ds.createVariable('time', 'f8', ('time',))
        time.units, time.calendar = 'days since 2000-01-01 00:00:00', calendar
        time[:] = date2num(dates, time.units, calendar)
        q = ds.createVariable('discharge', 'f8', ('time', 'station'), fill_value=1234567890.)
        q.units = 'm3 s-1' if observation else 'm3/s'
        q[:] = values
        if observation:
            ds.product, ds.schema_version, ds.data_profile = 'GRDC', '0.1', 'daily'
            ds.time_interpretation = 'Daily date labels from source; exact averaging interval/time zone not assumed'
            for name, values in [('latitude', np.arange(len(ids))), ('longitude', np.arange(len(ids)) + 10),
                                 ('area_km2', np.arange(len(ids)) + 100)]:
                ds.createVariable(name, 'f8', ('station',))[:] = values
        else:
            ds.time_stamp_convention = 'cama-end'
            ds.model_dataset, ds.model_experiment = 'synthetic', experiment
            q.cell_method = 'time: mean'
    return path


def inputs(tmp_path):
    # Observation axis is sparse. The requested period includes dates outside it.
    obs_dates = [datetime(2001, 1, day) for day in (2, 3, 4)]
    obs = write_daily(tmp_path / 'obs.nc', ['002', '001', '003'], obs_dates,
                      [[0, 1, 4], [2, np.nan, 5], [-1, 3, 6]], observation=True)
    sim_dates = [datetime(2001, 1, day) for day in (2, 3, 4, 5)]
    sim = write_daily(tmp_path / 'sim.nc', ['001', '002'], sim_dates,
                      [[11, 7], [12, 0], [13, 2], [14, np.nan]])
    return dict(obs_file=obs, matchup_file=sim, output_dir=tmp_path / 'metrics/synthetic/nat',
                dataset='synthetic', experiment='nat', obs_product='GRDC_test',
                start_date='2001-01-01', end_date='2001-01-05')


def independent_reference(obs, sim):
    """Plain-Python definitions independent of numpy/new metric functions."""
    n = len(obs)
    mo, ms = statistics.mean(obs), statistics.mean(sim)
    so, ss = statistics.pstdev(obs), statistics.pstdev(sim)
    delta = [s-o for s, o in zip(sim, obs)]
    rms = math.sqrt(sum(d*d for d in delta) / n)
    corr = sum((o-mo)*(s-ms) for o, s in zip(obs, sim)) / (n * so * ss)
    ns = 1 - sum(d*d for d in delta) / sum((o-mo)**2 for o in obs)
    common = min(min(obs), min(sim))
    kge = 1-math.sqrt((corr-1)**2 + (ss/so-1)**2 + (ms/mo-1)**2)
    kge_rm = 1-math.sqrt((corr-1)**2 + (ss/so-1)**2 + ((ms-common)/(mo-common)-1)**2)
    return {'mean_obs': mo, 'mean_sim': ms,
            'pc_max': (max(sim)-max(obs))/max(obs),
            'pc_min': (min(sim)-min(obs))/min(obs),
            'pc_amplitude': (max(sim)-min(sim))/(max(obs)-min(obs))-1,
            'bias': statistics.mean(delta), 'pc_bias': sum(delta)/sum(obs),
            'rmse': rms, 'rmse_nor': rms/mo, 'rv': ss/so-1,
            'correlation': corr, 'NS': ns, 'kge': kge, 'corr_RM': corr,
            'NS_RM': ns, 'kge_RM': kge_rm}


@pytest.mark.parametrize('obs,sim', [([2., 4., 7., 11.], [1., 6., 5., 15.]),
                                     ([1., 2., 5., 9.], [2., 3., 6., 10.]),
                                     ([4., 1., 3., 8.], [4., 1., 3., 8.])])
def test_all_fourteen_formulas_against_independent_reference(obs, sim):
    actual = mf.calculate_metrics(obs, sim)
    assert not actual.undefined
    expected = independent_reference(obs, sim)
    assert len(mf.METRIC_NAMES) == 14
    for name, value in expected.items():
        assert actual.values[name] == pytest.approx(value, rel=1e-12, abs=1e-12), name
    assert tuple(actual.values)[2:] == mf.METRIC_NAMES


def test_legacy_controlled_nondegenerate_comparison():
    source = ast.parse((REPO / 'legacy/bench_v1/src/modules/errlib.py').read_text())
    # Execute only side-effect-free function definitions, never the legacy driver
    # or imports/plots; the repository reference remains unchanged.
    definitions = [node for node in source.body if isinstance(node, ast.FunctionDef)]
    namespace = {'np': np}
    exec(compile(ast.Module(body=definitions, type_ignores=[]), '<legacy metric definitions>', 'exec'), namespace)
    obs = np.array([2, 4, 7, 11, 9, 3], dtype='f8')
    sim = np.array([1, 6, 5, 15, 10, 2], dtype='f8')
    result = mf.calculate_metrics(obs, sim).values
    mapping = {'pc_amplitude': 'pc_ampli', 'corr_RM': 'correlation_RM'}
    for name in mf.METRIC_NAMES:
        expected = namespace[mapping.get(name, name)](sim, obs)
        assert result[name] == pytest.approx(expected, rel=1e-13, abs=1e-13)


def test_kge_uses_std_and_mean_ratios_and_common_minimum():
    obs, sim = [1., 2., 3., 6.], [4., 5., 8., 11.]
    expected = independent_reference(obs, sim)
    result = mf.calculate_metrics(obs, sim).values
    assert result['rv'] == pytest.approx(statistics.pstdev(sim)/statistics.pstdev(obs)-1)
    assert result['kge'] == pytest.approx(expected['kge'])
    assert result['kge_RM'] == pytest.approx(expected['kge_RM'])
    assert result['kge_RM'] != pytest.approx(result['correlation'])  # Not independent mean correction.
    assert result['pc_bias'] == pytest.approx(sum(s-o for s,o in zip(sim,obs))/sum(obs))
    assert result['NS_RM'] == pytest.approx(result['NS'])


def test_validity_masks_extremes_and_zeros_without_mutating_inputs():
    obs = np.ma.array([-1, 0, 1e9, 1e9+1, np.nan, np.inf, 2], mask=[0,0,0,0,0,0,1], dtype='f8')
    before = obs.copy()
    np.testing.assert_array_equal(mf.valid_discharge(obs), [False,True,True,False,False,False,False])
    result = mf.calculate_metrics(obs, np.zeros(7))
    assert result.values['mean_obs'] == 5e8
    assert result.values['mean_sim'] == 0
    np.testing.assert_array_equal(obs.data, before.data)
    np.testing.assert_array_equal(obs.mask, before.mask)


@pytest.mark.parametrize('obs,sim', [([], []), ([np.nan], [1]), ([1], [-1]), ([1], [np.inf])])
def test_no_pairs_are_nan_not_sentinels(obs, sim):
    result = mf.calculate_metrics(obs, sim)
    assert all(np.isnan(v) for v in result.values.values())
    assert all(reason == 'no_valid_pairs' for reason in result.undefined.values())


def test_one_pair_retains_defined_metrics():
    result = mf.calculate_metrics([2], [3])
    assert result.values['mean_obs'] == 2
    assert result.values['bias'] == result.values['rmse'] == 1
    assert result.values['pc_bias'] == result.values['pc_min'] == 0.5
    assert np.isnan(result.values['correlation']) and np.isnan(result.values['NS'])
    assert np.isnan(result.values['kge']) and np.isnan(result.values['pc_amplitude'])


@pytest.mark.parametrize('obs,sim', [([0,0,0], [1,1,1]), ([2,2,2], [3,3,3]),
                                     ([0,1,2], [0,0,0]), ([1,2,4], [3,3,3])])
def test_degenerate_metrics_only_undefined_values_are_nan(obs, sim):
    result = mf.calculate_metrics(obs, sim)
    assert np.isfinite(result.values['rmse']) and np.isfinite(result.values['bias'])
    assert np.isnan(result.values['correlation']) and np.isnan(result.values['kge'])
    if len(set(obs)) == 1:
        assert np.isnan(result.values['NS']) and np.isnan(result.values['rv'])
    else:
        assert np.isfinite(result.values['NS']) and result.values['rv'] == -1
    assert not any(np.isinf(v) for v in result.values.values())


def test_zero_minimum_and_nonfinite_relative_results():
    assert np.isnan(mf.calculate_metrics([0,1,2], [2,3,4]).values['pc_min'])
    result = mf.calculate_metrics([1e-310,2e-310], [1e9,1e9])
    assert not any(np.isinf(v) for v in result.values.values())
    assert np.isnan(result.values['rmse_nor'])
    with pytest.raises(ValueError):
        mf.calculate_metrics([1,2], [1])


def test_station_order_exact_ids_missing_model_and_known_counts(tmp_path):
    rows = daily.run(**inputs(tmp_path))
    assert [r['station_id'] for r in rows] == ['002','001','003']
    first, second, missing = rows
    assert (first['n_expected'],first['n_valid_obs'],first['n_valid_sim'],first['n_valid_pairs']) == (5,2,3,2)
    assert first['missing_rate_obs'] == first['missing_rate_pairs'] == .6
    assert first['missing_rate_sim'] == .4
    assert first['n_invalid_obs'] == 1 and first['n_invalid_sim'] == 0
    assert first['mean_obs'] == first['mean_sim'] == 1
    assert first['status'] == 'partial_metrics'  # zero observation minimum
    assert second['mean_obs'] == 2 and second['mean_sim'] == 13
    assert second['status'] == 'ok'
    assert missing['status'] == 'missing_model_station'
    assert missing['n_valid_obs'] == 3 and missing['n_valid_sim'] == missing['n_valid_pairs'] == 0
    assert missing['missing_rate_sim'] == missing['missing_rate_pairs'] == 1
    assert np.isnan(missing['mean_obs'])  # Paired mean, not independent obs coverage mean.
    assert all(np.isnan(missing[n]) for n in mf.METRIC_NAMES)


def test_leading_zero_id_is_not_integer_normalized(tmp_path):
    kwargs = inputs(tmp_path)
    with Dataset(kwargs['matchup_file'], 'a') as ds:
        ds['station_id'][1] = '2'
    rows = daily.run(**kwargs)
    assert rows[0]['station_id'] == '002' and rows[0]['status'] == 'missing_model_station'


def test_csv_netcdf_and_optional_matched_outputs_agree(tmp_path):
    kwargs = inputs(tmp_path)
    kwargs['write_matched_timeseries'] = True
    rows = daily.run(**kwargs)
    csv_path,nc_path,matched_path = writers.output_paths(kwargs['output_dir'], kwargs['obs_product'])
    with csv_path.open(newline='') as stream:
        reader = csv.DictReader(stream)
        assert tuple(reader.fieldnames) == writers.COLUMNS
        csv_rows = list(reader)
    with Dataset(nc_path) as ds:
        assert ds['station_id'][:].tolist() == ['002','001','003']
        assert json.loads(ds.metric_order) == list(mf.METRIC_NAMES)
        for i, row in enumerate(rows):
            for name in writers.COLUMNS:
                if name in writers.TEXT_NAMES:
                    assert csv_rows[i][name] == ds[name][i] == row[name]
                else:
                    ds[name].set_auto_mask(False)
                    np.testing.assert_equal(float(csv_rows[i][name]), row[name])
                    np.testing.assert_equal(ds[name][i], row[name])
        assert ds.metric_definition_version == 'zhou-legacy-daily-v1'
        assert ds['bias'].units == 'm3 s-1' and ds['kge'].units == '1'
        assert ds.start_date == '2001-01-01' and 'minus exactly 1 day' in ds.time_matching_convention
    with Dataset(matched_path) as ds:
        dates = num2date(ds['time'][:], ds['time'].units, ds['time'].calendar)
        assert dates[0].isoformat() == '2001-01-01T00:00:00'
        assert dates[-1].isoformat() == '2001-01-05T00:00:00'
        assert ds['model_station_present'][:].tolist() == [1,1,0]
        for i,row in enumerate(rows):
            assert ds['valid_pair'][:,i].sum() == row['n_valid_pairs']
            assert ds['valid_obs'][:,i].sum() == row['n_valid_obs']
            assert ds['valid_sim'][:,i].sum() == row['n_valid_sim']
        assert np.ma.is_masked(ds['observation_discharge'][3,0])  # invalid negative
        assert ds['observation_discharge'][1,0] == ds['simulation_discharge'][1,0] == 0
    assert not list(kwargs['output_dir'].glob('.metrics-*'))


def test_matched_off_and_missing_metadata_stay_unavailable(tmp_path):
    kwargs = inputs(tmp_path)
    rows = daily.run(**kwargs)
    assert not writers.output_paths(kwargs['output_dir'], kwargs['obs_product'])[2].exists()
    assert all(r['station_name'] == r['river_name'] == r['country'] == '' for r in rows)
    assert rows[0]['latitude'] == 0 and rows[0]['area_km2'] == 100


def test_metadata_sidecar_joins_ids_preserves_all_fields(tmp_path):
    kwargs = inputs(tmp_path)
    metadata = tmp_path/'station metadata.csv'
    metadata.write_text('station_id,station_name,river_name,country,n_expected,note\n'
                        '003,Third,River C,CC,90,source field\n'
                        '001,First,River A,AA,100,\n'
                        '002,Second,River B,BB,110,quoted\n')
    kwargs['obs_stations_file'] = metadata
    rows = daily.run(**kwargs)
    assert [r['station_name'] for r in rows] == ['Second','First','Third']
    assert rows[0]['n_expected'] == 5
    assert json.loads(rows[0]['observation_metadata'])['n_expected'] == '110'


@pytest.mark.parametrize('kind', ['duplicate', 'wrong_ids', 'conflicting_latitude'])
def test_ambiguous_metadata_rejected(tmp_path, kind):
    kwargs = inputs(tmp_path)
    p = tmp_path/'stations.csv'
    if kind == 'duplicate':
        p.write_text('station_id,station_name\n002,A\n002,B\n')
    elif kind == 'wrong_ids':
        p.write_text('station_id,station_name\nwrong,A\n')
    else:
        p.write_text('station_id,latitude\n002,80\n001,1\n003,2\n')
    kwargs['obs_stations_file'] = p
    with pytest.raises(ValueError, match='Duplicate|differ|Conflicting'):
        daily.run(**kwargs)
    assert not kwargs['output_dir'].exists()


@pytest.mark.parametrize('role', ['obs_file','matchup_file'])
def test_duplicate_station_ids_rejected(tmp_path, role):
    kwargs = inputs(tmp_path)
    with Dataset(kwargs[role], 'a') as ds:
        ds['station_id'][1] = ds['station_id'][0]
    with pytest.raises(ValueError, match='Duplicate station'):
        daily.run(**kwargs)


@pytest.mark.parametrize('change', ['not_daily','unsupported_convention','calendar',
                                   'no_calendar','duplicate_dates','reversed_dates',
                                   'units','method','experiment','product'])
def test_ambiguous_dates_and_schemas_fail_before_output(tmp_path, change):
    kwargs = inputs(tmp_path)
    obs_changes = {'not_daily'}
    with Dataset(kwargs['obs_file' if change in obs_changes else 'matchup_file'], 'a') as ds:
        if change == 'not_daily': ds.data_profile = 'monthly'
        elif change == 'unsupported_convention': ds.time_stamp_convention = 'monthly-end'
        elif change == 'calendar': ds['time'].calendar = '360_day'
        elif change == 'no_calendar': ds['time'].delncattr('calendar')
        elif change == 'duplicate_dates': ds['time'][1] = ds['time'][0]
        elif change == 'reversed_dates': ds['time'][:] = ds['time'][:][::-1]
        elif change == 'units': ds['discharge'].units = 'mm/day'
        elif change == 'method': ds['discharge'].cell_method = 'time: point'
        elif change == 'experiment': ds.model_experiment = 'lev'
        elif change == 'product': ds.observation_product = 'Other'
    with pytest.raises(ValueError):
        daily.run(**kwargs)
    assert not kwargs['output_dir'].exists()


@pytest.mark.parametrize('start,end', [('2001-1-01','2001-01-05'),('2001-02-29','2001-03-01'),
                                     ('2001-01-06','2001-01-05')])
def test_invalid_evaluation_period(tmp_path, start, end):
    kwargs = inputs(tmp_path)
    kwargs.update(start_date=start,end_date=end)
    with pytest.raises(ValueError): daily.run(**kwargs)


def test_boundary_alignment_leap_day_and_year_end(tmp_path):
    dates = [datetime(2000,2,28),datetime(2000,2,29),datetime(2000,3,1)]
    obs = write_daily(tmp_path/'obs.nc',['01'],dates,[[1],[2],[3]],observation=True)
    sim = write_daily(tmp_path/'sim.nc',['01'],[d+timedelta(days=1) for d in dates],[[1],[2],[3]])
    row = daily.run(obs_file=obs,matchup_file=sim,output_dir=tmp_path/'output',dataset='x',experiment='nat',
                    obs_product='X',start_date='2000-02-29',end_date='2000-02-29')[0]
    assert row['n_expected'] == row['n_valid_pairs'] == 1 and row['mean_obs'] == row['mean_sim'] == 2
    # Timestamp Jan 1 is evaluated as Dec 31 of the preceding year.
    obs = write_daily(tmp_path/'obs2.nc',['01'],[datetime(2001,12,31)],[[5]],observation=True)
    sim = write_daily(tmp_path/'sim2.nc',['01'],[datetime(2002,1,1)],[[7]])
    row = daily.run(obs_file=obs,matchup_file=sim,output_dir=tmp_path/'output2',dataset='x',experiment='nat',
                    obs_product='X',start_date='2001-12-31',end_date='2001-12-31')[0]
    assert row['mean_sim'] == 7 and row['n_valid_pairs'] == 1


def test_no_time_overlap_keeps_every_observation_station(tmp_path):
    kwargs = inputs(tmp_path)
    kwargs.update(start_date='2002-01-01',end_date='2002-01-03')
    rows = daily.run(**kwargs)
    assert len(rows) == 3 and all(r['n_expected'] == 3 and r['n_valid_pairs'] == 0 for r in rows)
    assert [r['status'] for r in rows] == ['no_valid_pairs','no_valid_pairs','missing_model_station']


def snapshots(directory):
    return {str(p.relative_to(directory)): p.read_bytes() for p in directory.rglob('*') if p.is_file()}


def test_products_and_temporal_scales_coexist_and_reruns_refuse_stale_matched(tmp_path):
    kwargs = inputs(tmp_path)
    kwargs['write_matched_timeseries'] = True
    daily.run(**kwargs)
    before = snapshots(kwargs['output_dir'])
    (kwargs['output_dir']/'GRDC_test_monthly_metrics.csv').write_bytes(b'unrelated future scale')
    kwargs.update(obs_product='OtherGauge',write_matched_timeseries=False)
    daily.run(**kwargs)
    for name,data in before.items(): assert (kwargs['output_dir']/name).read_bytes() == data
    assert (kwargs['output_dir']/'GRDC_test_monthly_metrics.csv').read_bytes() == b'unrelated future scale'
    kwargs.update(obs_product='GRDC_test',write_matched_timeseries=False)
    before = snapshots(kwargs['output_dir'])
    with pytest.raises(FileExistsError): daily.run(**kwargs)
    assert snapshots(kwargs['output_dir']) == before


@pytest.mark.parametrize('suffix', ['metrics.csv','metrics.nc','matched.nc'])
def test_any_partial_product_refuses_rerun(tmp_path, suffix):
    kwargs = inputs(tmp_path)
    kwargs['output_dir'].mkdir(parents=True)
    target = kwargs['output_dir']/f"GRDC_test_daily_{suffix}"
    target.write_bytes(b'old')
    with pytest.raises(FileExistsError): daily.run(**kwargs)
    assert snapshots(kwargs['output_dir']) == {target.name:b'old'}


@pytest.mark.parametrize('bad_product', ['', '..','../outside','a/b','a b','x.nc','CON'])
def test_unsafe_product_labels_fail_before_io(tmp_path, bad_product):
    kwargs = inputs(tmp_path)
    kwargs['obs_product'] = bad_product
    with pytest.raises(ValueError): daily.run(**kwargs)
    assert not kwargs['output_dir'].exists()


@pytest.mark.parametrize('failure', ['csv', 'matched', 'metrics'])
def test_failed_publication_rolls_back_only_this_product(tmp_path, monkeypatch, failure):
    kwargs = inputs(tmp_path)
    daily.run(**kwargs)
    before = snapshots(kwargs['output_dir'])
    kwargs.update(obs_product='Other',write_matched_timeseries=True)
    original = writers.os.link
    def fail(source,target):
        selected = (Path(target).suffix == '.csv' if failure == 'csv'
                    else Path(target).name.endswith(f'_{failure}.nc'))
        if selected: raise OSError('synthetic publish failure')
        return original(source,target)
    monkeypatch.setattr(writers.os,'link',fail)
    with pytest.raises(OSError,match='synthetic'): daily.run(**kwargs)
    assert snapshots(kwargs['output_dir']) == before
    assert not list(kwargs['output_dir'].glob('.metrics-*'))


def test_writer_failure_leaves_no_product_or_lock(tmp_path, monkeypatch):
    kwargs = inputs(tmp_path)
    def fail(*args): raise OSError('synthetic write failure')
    monkeypatch.setattr(writers,'write_station_columns',fail)
    with pytest.raises(OSError,match='synthetic'): daily.run(**kwargs)
    assert not kwargs['output_dir'].exists()


def test_publication_collision_preserves_competing_file(tmp_path, monkeypatch):
    kwargs = inputs(tmp_path)
    original = writers.os.link
    def collide(source,target):
        if str(target).endswith('_metrics.nc'): Path(target).write_bytes(b'competing writer')
        return original(source,target)
    monkeypatch.setattr(writers.os,'link',collide)
    with pytest.raises(FileExistsError): daily.run(**kwargs)
    assert snapshots(kwargs['output_dir']) == {'GRDC_test_daily_metrics.nc':b'competing writer'}


def test_active_product_lock_is_not_removed(tmp_path):
    kwargs = inputs(tmp_path)
    lock = kwargs['output_dir']/'.metrics-GRDC_test-daily.lock'
    lock.mkdir(parents=True)
    with pytest.raises(FileExistsError): daily.run(**kwargs)
    assert lock.is_dir() and list(kwargs['output_dir'].iterdir()) == [lock]


def test_model_source_dataset_provenance_not_relabelled(tmp_path):
    kwargs = inputs(tmp_path)
    with Dataset(kwargs['matchup_file'],'a') as ds: ds.model_dataset = 'historical_source_label'
    daily.run(**kwargs)
    with Dataset(writers.output_paths(kwargs['output_dir'],kwargs['obs_product'])[1]) as ds:
        assert ds.model_dataset == 'synthetic'
        assert json.loads(ds.model_extraction_source_metadata)['model_dataset'] == 'historical_source_label'


def test_declared_fill_and_missing_masks_are_not_counted_as_invalid_negative_values(tmp_path):
    kwargs = inputs(tmp_path)
    with Dataset(kwargs['obs_file'],'a') as ds:
        ds['discharge'][0,0] = ds['discharge']._FillValue
    with Dataset(kwargs['matchup_file'],'a') as ds:
        ds['discharge'][0,1] = -10
    first = daily.run(**kwargs)[0]
    assert first['n_valid_obs'] == 1 and first['n_invalid_obs'] == 1
    assert first['n_valid_sim'] == 2 and first['n_invalid_sim'] == 1


def test_fixed_width_netcdf3_station_ids_preserve_leading_zeros(tmp_path):
    from netCDF4 import stringtochar
    path = tmp_path/'characters.nc'
    with Dataset(path,'w',format='NETCDF3_CLASSIC') as ds:
        ds.createDimension('station',2);ds.createDimension('string_length',3)
        ids = ds.createVariable('station_id','S1',('station','string_length'))
        ids[:] = stringtochar(np.asarray(['001','2'],dtype='S3'))
    with Dataset(path) as ds:
        assert align.station_ids(ds) == ('001','2')


def shell_fixture(tmp_path, matched='false'):
    kwargs = inputs(tmp_path/'inputs')
    repo = tmp_path/'copied project with spaces'
    shutil.copytree(REPO/'metrics/scripts',repo/'metrics/scripts')
    for experiment,offset in [('nat',0),('lev',10)]:
        with Dataset(kwargs['matchup_file']) as ds:
            dates = num2date(ds['time'][:],ds['time'].units,ds['time'].calendar,
                             only_use_cftime_datetimes=False,only_use_python_datetimes=True)
            values = np.ma.asarray(ds['discharge'][:]).filled(np.nan)+offset
        write_daily(repo/'matchup/synthetic'/experiment/'GRDC_test_discharge.nc',
                    ['001','002'],dates,values,experiment=experiment)
    metadata = tmp_path/'inputs/stations.csv'
    metadata.write_text('station_id,station_name\n001,One\n003,Three\n002,Two\n')
    wrapper = repo/'metrics/s11-GRDC_dummy_daily.sh'
    text = (REPO/'metrics/s11-GRDC_dummy_daily.sh').read_text()
    settings = dict(DATASET='synthetic',EXPERIMENT='nat  lev',OBS_PRODUCT='GRDC_test',PYTHON=sys.executable,
                    START_DATE='2001-01-01',END_DATE='2001-01-05',
                    OBS_FILE=str(kwargs['obs_file']),OBS_STATIONS_FILE=str(metadata))
    for name,value in settings.items():
        text,count = re.subn(rf'^{name}=.*$',lambda _:f'{name}="{value}"',text,count=1,flags=re.MULTILINE)
        assert count == 1,name
    wrapper.write_text(text.replace('WRITE_MATCHED_TIMESERIES=false',f'WRITE_MATCHED_TIMESERIES={matched}'))
    return repo,wrapper


@pytest.mark.parametrize('cwd_name',['repo','unrelated'])
@pytest.mark.parametrize('matched',['true','false'])
def test_shell_multiple_experiments_and_working_directories(tmp_path,cwd_name,matched):
    repo,wrapper = shell_fixture(tmp_path,matched)
    result = subprocess.run(['bash',str(wrapper)],cwd=repo if cwd_name=='repo' else tmp_path,
                             capture_output=True,text=True)
    assert result.returncode == 0,result.stderr
    for experiment,mean in [('nat',1),('lev',11)]:
        root = repo/'metrics/synthetic'/experiment
        with Dataset(root/'GRDC_test_daily_metrics.nc') as ds:
            assert ds['mean_sim'][0] == mean and ds['station_id'][:].tolist() == ['002','001','003']
        assert (root/'GRDC_test_daily_matched.nc').exists() == (matched=='true')
    assert result.stdout.index('Daily metrics completed: nat') < result.stdout.index('Daily metrics completed: lev')
    assert 'Physical daily period: 2001-01-01 through 2001-01-05' in result.stdout


@pytest.mark.parametrize('absolute',[False,True])
def test_shell_external_and_relative_input_output_roots(tmp_path,absolute):
    repo,wrapper = shell_fixture(tmp_path)
    external = tmp_path/'external extracted inputs' if absolute else Path('relative extracted inputs')
    output = tmp_path/'external metric outputs' if absolute else Path('relative metric outputs')
    expected_input = external if absolute else repo/external
    expected_output = output if absolute else repo/output
    shutil.copytree(repo/'matchup/synthetic',expected_input)
    text = wrapper.read_text()
    for name,value in [('MATCHUP_ROOT',external),('OUTPUT_ROOT',output)]:
        text,count = re.subn(rf'^{name}=.*$',lambda _:f'{name}="{value}"',text,count=1,flags=re.MULTILINE)
        assert count == 1
    wrapper.write_text(text)
    result = subprocess.run(['bash',str(wrapper)],cwd=tmp_path,capture_output=True,text=True)
    assert result.returncode == 0,result.stderr
    assert (expected_output/'nat/GRDC_test_daily_metrics.csv').exists()
    assert (expected_output/'lev/GRDC_test_daily_metrics.nc').exists()
    assert not (repo/'metrics/synthetic').exists()


def test_shell_stops_on_invalid_experiment_and_preserves_previous_outputs(tmp_path):
    repo,wrapper = shell_fixture(tmp_path)
    (repo/'matchup/synthetic/lev/GRDC_test_discharge.nc').unlink()
    result = subprocess.run(['bash',str(wrapper)],cwd=tmp_path,capture_output=True,text=True)
    assert result.returncode != 0 and 'ERROR:' in result.stderr
    assert (repo/'metrics/synthetic/nat/GRDC_test_daily_metrics.nc').exists()
    assert not (repo/'metrics/synthetic/lev').exists()


@pytest.mark.parametrize('experiment',['glb_15min_nat','glb_15min_lev'])
def test_repository_sample_end_to_end_with_independent_pair_counts(tmp_path,experiment):
    obs_file = REPO/'observation/sample_discharge/GRDC_sample/processed/discharge.nc'
    sim_file = REPO/'matchup/sample_cmf_v430'/experiment/'GRDC_sample_discharge.nc'
    rows = daily.run(obs_file=obs_file,matchup_file=sim_file,output_dir=tmp_path/experiment,
                    obs_stations_file=obs_file.with_name('stations.csv'),dataset='sample_cmf_v430',
                    experiment=experiment,obs_product='GRDC_sample',start_date='2001-01-01',end_date='2001-12-31')
    assert len(rows) == 20
    assert sum(r['status']=='missing_model_station' for r in rows) == 1
    assert next(r for r in rows if r['status']=='missing_model_station')['station_id'] == '2260700'
    # Independent selection by decoded physical year and ID, rather than the new loader.
    with Dataset(obs_file) as o, Dataset(sim_file) as s:
        dates = num2date(o['time'][:],o['time'].units,o['time'].calendar)
        indices = [i for i,d in enumerate(dates) if d.year==2001]
        obs_ids,sim_ids = o['station_id'][:].tolist(),s['station_id'][:].tolist()
        assert [r['station_id'] for r in rows] == obs_ids
        s_dates = num2date(s['time'][:],s['time'].units,s['time'].calendar)
        assert (s_dates[0]-timedelta(days=1)).isoformat() == '2001-01-01T00:00:00'
        assert (s_dates[-1]-timedelta(days=1)).isoformat() == '2001-12-31T00:00:00'
        for row in rows:
            obs = np.ma.asarray(o['discharge'][indices,obs_ids.index(row['station_id'])],dtype='f8').filled(np.nan)
            sim = (np.ma.asarray(s['discharge'][:,sim_ids.index(row['station_id'])],dtype='f8').filled(np.nan)
                   if row['station_id'] in sim_ids else np.full(365,np.nan))
            paired = np.isfinite(obs)&np.isfinite(sim)&(obs>=0)&(sim>=0)&(obs<=1e9)&(sim<=1e9)
            assert row['n_expected'] == 365 and row['n_valid_pairs'] == paired.sum()
            if paired.any():
                assert row['bias'] == pytest.approx(float(np.mean(sim[paired]-obs[paired])))


@pytest.mark.parametrize('path,ignored',[
    ('metrics/scripts/calc_daily.py',False),('metrics/s11-GRDC_dummy_daily.sh',False),
    ('metrics/sample_cmf_v430/nat/GRDC_sample_daily_metrics.csv',False),
    ('metrics/sample_cmf_v430/nat/GRDC_sample_daily_matched.nc',False),
    ('metrics/production/nat/Product_daily_metrics.csv',True),
    ('matchup/sample_cmf_v430/nat/GRDC_sample_discharge.nc',False),
    ('map/glb_15min/nextxy.bin',False),
])
def test_generated_metrics_git_policy(path,ignored):
    result = subprocess.run(['git','check-ignore','--no-index','-q',path],cwd=REPO)
    assert result.returncode == (0 if ignored else 1)


def test_blank_sidecar_label_does_not_erase_available_netcdf_metadata(tmp_path):
    kwargs = inputs(tmp_path)
    with Dataset(kwargs['obs_file'],'a') as ds:
        names = ds.createVariable('station_name',str,('station',))
        names[:] = np.asarray(['Available name','Other name','Third name'],dtype=object)
    metadata = tmp_path/'metadata.csv'
    metadata.write_text('station_id,station_name\n002,\n001,Other name\n003,Third name\n')
    kwargs['obs_stations_file'] = metadata
    rows = daily.run(**kwargs)
    assert rows[0]['station_name'] == 'Available name'


def test_legacy_float32_storage_comparison_uses_documented_tolerance():
    tree = ast.parse((REPO/'legacy/bench_v1/src/modules/errlib.py').read_text())
    namespace = {'np':np}
    exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef)],type_ignores=[]),
                 '<legacy definitions>','exec'),namespace)
    obs = np.array([2.1,4.2,7.3,11.5,9.8,3.4],dtype='f4')
    sim = np.array([1.2,6.4,5.1,15.2,10.6,2.4],dtype='f4')
    expected,_ = namespace['metrics_check'](sim,obs)
    result = mf.calculate_metrics(obs,sim)
    np.testing.assert_allclose([result.values[n] for n in mf.METRIC_NAMES],expected,rtol=1e-6,atol=1e-7)


@pytest.mark.parametrize('role', ['obs_file', 'matchup_file'])
@pytest.mark.parametrize('hours', [1/3600, 9, 12, 23+59/60+59/3600])
def test_daily_clock_offsets_strictly_under_24h_keep_labels_and_metrics(tmp_path,role,hours):
    kwargs = inputs(tmp_path)
    baseline = daily.run(**kwargs)
    with Dataset(kwargs[role],'a') as ds:
        ds['time'][:] = ds['time'][:] + hours/24
    kwargs['output_dir'] = tmp_path/'offset output'
    with pytest.warns(UserWarning,match='date-label tolerance'):
        actual = daily.run(**kwargs)
    for before,after in zip(baseline,actual):
        for name in writers.COLUMNS:
            if name in writers.TEXT_NAMES: assert before[name] == after[name]
            else: np.testing.assert_equal(before[name],after[name])
    with Dataset(writers.output_paths(kwargs['output_dir'],kwargs['obs_product'])[1]) as ds:
        key = 'observation_source_metadata' if role=='obs_file' else 'model_extraction_source_metadata'
        metadata = json.loads(ds.getncattr(key))
        assert metadata['daily_alignment_non_midnight_records'] > 0
        assert '<24 hours' in ds.time_matching_convention
        assert ds.time_alignment_policy_version == 'daily-date-label-sub24h-v1'


@pytest.mark.parametrize('role,change', [('obs_file','missing'),('obs_file','unconfirmed'),
                                       ('matchup_file','missing'),('matchup_file','ctl'),
                                       ('matchup_file','not_provided')])
def test_unconfirmed_time_details_use_date_labels_and_record_assumption(tmp_path,role,change):
    kwargs = inputs(tmp_path)
    with Dataset(kwargs[role],'a') as ds:
        name = 'time_interpretation' if role=='obs_file' else 'time_stamp_convention'
        if change=='missing': ds.delncattr(name)
        else: ds.setncattr(name,change)
        if role=='matchup_file':
            # Without a declared endpoint convention, these are date labels.
            ds['time'][:] = ds['time'][:] - 1 + 9/24
    with pytest.warns(UserWarning,match='No adjacent-day matching'):
        rows = daily.run(**kwargs)
    assert rows[0]['n_valid_pairs'] == 2 and rows[0]['mean_sim'] == 1
    with Dataset(writers.output_paths(kwargs['output_dir'],kwargs['obs_product'])[1]) as ds:
        key = 'observation_source_metadata' if role=='obs_file' else 'model_extraction_source_metadata'
        metadata = json.loads(ds.getncattr(key))
        assert metadata['daily_alignment_assumed_date_label'] == 1
        assert 'no day shift' in metadata['daily_alignment_rule']


def test_daily_tolerance_does_not_guess_a_full_day_shift(tmp_path):
    kwargs = inputs(tmp_path)
    # Known endpoints must still be shifted exactly one day.
    known = daily.run(**kwargs)
    assert known[0]['mean_sim'] == 1
    with Dataset(kwargs['matchup_file'],'a') as ds:
        ds.delncattr('time_stamp_convention')
    kwargs['output_dir'] = tmp_path/'date-label output'
    with pytest.warns(UserWarning):
        labelled = daily.run(**kwargs)
    # Same source timestamps now denote their own dates; no nearest-day search.
    assert labelled[0]['mean_sim'] == 3.5
    assert labelled[0]['rmse'] != known[0]['rmse']


def test_true_subdaily_records_with_duplicate_resulting_dates_are_rejected(tmp_path):
    kwargs = inputs(tmp_path)
    with Dataset(kwargs['matchup_file'],'a') as ds:
        ds['time'][1] = ds['time'][0] + .5
    with pytest.raises(ValueError,match='multiple subdaily'):
        daily.run(**kwargs)
    assert not kwargs['output_dir'].exists()


@pytest.mark.parametrize('path,ignored',[
    ('metrics/sample_cmf_v430/nested/GRDC_sample_daily_metrics.nc',False),
    ('metrics/sample_cmf_v430/nested/raw/day.txt',False),
    ('metrics/sample_other/nested/results.csv',False),
    ('metrics/scripts/nested/fixture.nc',False),
    ('metrics/assets/required.bin',False),
    ('metrics/production/nested/results.csv',True),
    ('metrics/production/nested/results.nc',True),
    ('metrics/sample_cmf_v430/nested/.metrics-GRDC_sample-daily.lock/owner',True),
    ('metrics/sample_cmf_v430/nested/__pycache__/module.pyc',True),
    ('metrics/sample_cmf_v430/nested/cache/values.nc',True),
    ('metrics/sample_cmf_v430/nested/result.tmp',True),
    ('metrics/sample_cmf_v430/nested/.env',True),
    ('observation/discharge/GRDC_2019/discharge.nc',True),
    ('models/sample_cmf_v430/nat/o_outflw2001.nc',True),
])
def test_metrics_samples_follow_matchup_policy_with_hygiene_exclusions(path,ignored):
    result = subprocess.run(['git','check-ignore','--no-index','-q',path],cwd=REPO)
    assert result.returncode == (0 if ignored else 1)
