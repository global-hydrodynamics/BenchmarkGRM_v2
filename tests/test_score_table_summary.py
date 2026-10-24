"""Scientific regression and synthetic integration for the analysis-only Score table."""
import ast
import csv
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np
from netCDF4 import Dataset
import pytest
from scipy.stats import percentileofscore

from analysis.scripts import score_table_summary as score_table
from analysis.scripts import plot_score_table as plot
from metrics.scripts.improvement_functions import improvement
from test_improvement import evaluation, edit_csv

ROOT = Path(__file__).resolve().parents[1]


def table(ids, values, **changes):
    return {ident: dict(station_id=ident, status='ok', **dict.fromkeys(score_table.METRICS, value), **changes)
            for ident, value in zip(ids, values)}


def cell(rows, panel, metric='NS', experiment='lev'):
    return next(row for row in rows if (row['panel'], row['metric'], row['experiment']) == (panel, metric, experiment))


def test_median_of_station_changes_not_means_or_change_of_medians():
    tables = dict(nat=table(['001', '002', '003'], [0., .9, 1.]),
                  lev=table(['001', '002', '003'], [.5, .5, 10.]))
    rows, _ = score_table.summarize(tables, ['001', '002', '003'], baseline='nat', comparisons=['lev'])
    assert cell(rows, 'absolute')['aggregate_value'] == .5
    assert cell(rows, 'C1')['aggregate_value'] == pytest.approx(.5)
    assert cell(rows, 'C1')['aggregate_value'] != pytest.approx(.5-.9)
    assert cell(rows, 'C1')['aggregate_value'] != pytest.approx(np.mean([.5, -.4, 9.]))


@pytest.mark.parametrize('name', score_table.METRICS)
def test_c1_direction_and_display(name):
    b, c = [-.6, -.2], [-.3, -.1]
    result = score_table.comparison_values(name, b, c)[0]
    expected = np.abs(b)-np.abs(c) if name in score_table.ERROR_METRICS else np.subtract(c, b)
    np.testing.assert_allclose(result, expected)
    rows, _ = score_table.summarize(dict(nat=table(['0','1'], b), lev=table(['0','1'], c)),
                           ['0','1'], baseline='nat', comparisons=['lev'])
    row = cell(rows, 'C1', metric=name)
    assert row['display_value'] == pytest.approx((-1 if name in score_table.ERROR_METRICS else 1)*np.median(expected))


def test_c2_signed_negative_zero_denominator_nonfinite_and_no_clipping():
    b = [1., -1., -2., .9, np.nan, .5, np.inf, 1.-1e-14]
    c = [.5, 0., 1., -.5, .3, np.inf, .4, .9]
    got = score_table.comparison_values('NS', b, c)[1]
    np.testing.assert_allclose(got[:4], [np.nan, .5, 1., -14.], equal_nan=True)
    assert np.isnan(got[4:7]).all()
    assert np.isfinite(got[7]) and got[7] < -1e12  # exact zero, not v2 IMI tolerance
    legacy = score_table.comparison_values('NS', b, c, 'legacy_score_table_abs')[1]
    assert np.isnan(legacy[1])
    assert legacy[2] == 1.
    assert legacy[3] == pytest.approx(-4.)
    error = score_table.comparison_values('pc_bias', [0., -.5, np.nan], [.2, -.25, .1])[1]
    np.testing.assert_allclose(error, [np.nan, .5, np.nan], equal_nan=True)
    assert error[1] != pytest.approx(improvement('pc_bias', -.5, -.25)['imi'])


def test_c3_rank_ties_percentage_points_and_baseline_missing_at_query():
    b, c = [1., 1., 3., 5.], [1., 2., 3., 6.]
    np.testing.assert_allclose(score_table.comparison_values('NS', b, c)[2], [-12.5, 0., 25., 50.])
    np.testing.assert_allclose(score_table.comparison_values('pc_bias', b, c)[2], [12.5, 0., -25., -50.])
    np.testing.assert_allclose(score_table.comparison_values('NS', [1., np.nan], [1., 2.])[2], [50., 50.])
    assert np.isnan(score_table.comparison_values('NS', [np.nan], [.5])[2]).all()
    unchanged = score_table.comparison_values('NS', [1,2,3,4], [1,2,3,4])[2]
    assert np.median(unchanged) == 12.5  # Legacy midpoint convention, not rank_i subtraction


def test_mapping_order_and_dimensional_exclusion():
    assert score_table.LEGACY_INDEX == (0,1,4,2,7,6,8,9,10,11,12,13)
    assert score_table.METRICS == tuple(score_table.METRIC_NAMES[i] for i in score_table.LEGACY_INDEX)
    assert score_table.METRICS[:6] == ('pc_max','pc_min','pc_bias','pc_amplitude','rv','rmse_nor')
    assert 'bias' not in score_table.METRICS and 'rmse' not in score_table.METRICS


def test_legacy_helpers_extracted_without_running_legacy_driver():
    tree = ast.parse((ROOT/'legacy/bench_v1/src/modules/visual.py').read_text())
    namespace = dict(np=np, percentileofscore=percentileofscore)
    helpers = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in ('get_imi','get_percentile')]
    exec(compile(ast.Module(body=helpers, type_ignores=[]), 'legacy_helpers', 'exec'), namespace)
    b, c = np.array([.3,.7,.9]), np.array([.5,.6,.95])
    for metric in ('NS', 'pc_bias'):
        _, c2, c3 = score_table.comparison_values(metric, b, c, 'legacy_score_table_abs')
        np.testing.assert_allclose(c2, namespace['get_imi'](abs(b), abs(c), 0 if metric == 'pc_bias' else 1), rtol=1e-7)
        ref = namespace['get_percentile'](b, c)*(-1 if metric == 'pc_bias' else 1)
        np.testing.assert_allclose(c3, ref, atol=2e-6)
    # Exact archived RGB palettes, independently evaluated without importing legacy package.
    color_tree = ast.parse((ROOT/'legacy/bench_v1/src/modules/newcolors.py').read_text())
    from matplotlib.colors import ListedColormap, to_hex
    colors = dict(ListedColormap=ListedColormap, rgb=lambda r,g,b: (r/255.,g/255.,b/255.))
    exec(compile(ast.Module(body=[n for n in color_tree.body if isinstance(n,ast.FunctionDef) and n.name in ('p9','t9')], type_ignores=[]), 'legacy_colors', 'exec'), colors)
    assert tuple(map(to_hex, colors['p9']().colors)) == plot.P9
    assert tuple(map(to_hex, colors['t9']().colors)) == plot.T9


def test_id_matching_mask_not_legacy_complete_case_and_per_cell_counts():
    ids = ['001','002','003','004']
    tables = dict(nat=table(ids, [.2,.5,.8,.9]), lev=table(ids[::-1], [.95,np.nan,.6,.4]))
    tables['nat']['002']['pc_min'] = 'nan'
    tables['lev']['003']['status'] = 'partial_metrics'
    rows, sets = score_table.summarize(tables, ids[:3], baseline='nat', comparisons=['lev'])
    assert sets['absolute']['nat'] == ids[:3]  # excluded 004 stays excluded
    assert cell(rows,'C1')['aggregate_value'] == pytest.approx(.15)  # ID pairs .2->.4, .5->.6
    assert cell(rows,'absolute',experiment='nat')['n_stations'] == 3
    assert cell(rows,'absolute',metric='pc_min',experiment='nat')['n_stations'] == 2
    assert cell(rows,'C1')['n_stations'] == 2
    assert cell(rows,'C3')['n_baseline_distribution'] == 3
    assert cell(rows,'C3')['n_stations'] == 2
    # Valid very negative efficiencies must not be turned into Legacy <-990 sentinel.
    tables['nat']['001']['NS'] = -1200
    assert cell(score_table.summarize(tables, ids[:3], baseline='nat', comparisons=['lev'])[0],
                'absolute',experiment='nat')['n_stations'] == 3


@pytest.mark.parametrize('mode,absolute,paired', [
    ('all_common', {'nat':['002'],'lev':['002'],'new':['002']}, {'lev':['002'],'new':['002']}),
    ('pairwise', {'nat':['001','002'],'lev':['001','002'],'new':['002']}, {'lev':['001','002'],'new':['002']}),
    ('per_model', {'nat':['001','002'],'lev':['001','002','003'],'new':['002','003']}, {'lev':['001','002'],'new':['002']})])
def test_station_set_modes_do_not_filter_no_pairs_or_partial(mode, absolute, paired):
    ids = ['001','002','003']
    tables = {name:table(ids, [.2,.4,.6]) for name in ('nat','lev','new')}
    tables['nat']['003']['status'] = 'missing_model_station'
    tables['new']['001']['status'] = 'missing_model_station'
    tables['lev']['002']['status'] = 'no_valid_pairs'
    a,p,_ = score_table.station_sets(ids, tables, 'nat', ['lev','new'], mode)
    assert a == absolute and p == paired


@pytest.fixture
def inputs(evaluation):
    root = evaluation['root']
    source = score_table.read_rows(evaluation['metrics'][0])
    rows = [dict(station_id=ident, selected='True', n_expected=row['n_expected'],
                 n_valid_obs=row['n_valid_obs'], missing_rate_obs=row['missing_rate_obs']) for ident,row in source.items()]
    selection = root/'mask.csv'
    with selection.open('w',newline='') as stream:
        writer = csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader();writer.writerows(rows)
    summary = root/'mask.json'
    summary.write_text(json.dumps(dict(schema_version='observation-availability-v1', metric_profile='daily',
        dataset='synthetic', observation_product='GRDC_test', start_date='2001-01-01', end_date='2001-01-04',
        n_expected=4, filter_mode='none', max_missing_rate=.2, min_valid_years=2.,
        counts=dict(total=3,included=3,excluded=0))))
    return dict(selection_file=selection,selection_summary=summary,metrics_root=root,dataset='synthetic',
                obs_product='GRDC_test',baseline='nat',compare=['lev','new'],output_dir=root/'output')


@pytest.mark.parametrize('mode', ('missing_rate','min_years','none'))
def test_existing_selection_modes_inherited(inputs, mode):
    summary = json.loads(inputs['selection_summary'].read_text())
    summary.update(filter_mode=mode, min_valid_years=0)
    if mode == 'missing_rate':
        edit_csv(inputs['selection_file'], lambda rows: [dict(row,selected='False') if row['station_id']=='003' else row for row in rows])
        summary['counts'].update(included=2,excluded=1)
    inputs['selection_summary'].write_text(json.dumps(summary))
    rows, _, selected = score_table.read_selection(inputs['selection_file'],inputs['selection_summary'])
    assert selected == (['002','001'] if mode == 'missing_rate' else ['002','001','003'])


def test_workflow_pdf_csv_provenance_overwrite_and_source_protection(inputs):
    paths = list(inputs['metrics_root'].glob('*/GRDC_test_daily_metrics.*'))+[inputs['selection_file'],inputs['selection_summary']]
    before = {path:path.read_bytes() for path in paths}
    rows, metadata = score_table.run(**inputs)
    assert len(rows) == 12*(3+3*2)
    assert metadata['station_sets']['absolute']['nat'] == ['002','001']
    assert metadata['n_observation_selected'] == 3
    assert len(metadata['inputs']) == 8
    assert metadata['percentile_policy'].startswith('SciPy rank')
    out = inputs['output_dir']
    with (out/'score_table_summary_unweighted.csv').open() as stream:
        saved = list(csv.DictReader(stream))
    assert len(saved) == len(rows) and b'\r' not in (out/'score_table_summary_unweighted.csv').read_bytes()
    json.loads((out/'score_table_summary_unweighted_metadata.json').read_text())
    assert (out/'figure/score_table_performance_summary_unweighted.pdf').read_bytes().startswith(b'%PDF')
    products = {path:path.read_bytes() for path in out.rglob('*') if path.is_file()}
    with pytest.raises(FileExistsError):
        score_table.run(**inputs)
    assert all(path.read_bytes() == value for path,value in products.items())
    score_table.run(**dict(inputs,overwrite=True))
    assert all(path.read_bytes() == value for path,value in before.items())


@pytest.mark.parametrize('error', ('mask','count','duplicate','period','units','diagnostics','dataset'))
def test_invalid_or_stale_inputs_refused(inputs,error):
    if error == 'mask':
        edit_csv(inputs['selection_file'],lambda rows:[dict(r,selected='yes') for r in rows])
    elif error == 'count':
        settings=json.loads(inputs['selection_summary'].read_text());settings['counts']['included']=2
        inputs['selection_summary'].write_text(json.dumps(settings))
    elif error == 'duplicate':
        edit_csv(inputs['selection_file'],lambda rows:rows+[rows[0]])
    elif error == 'diagnostics':
        edit_csv(inputs['metrics_root']/'lev/GRDC_test_daily_metrics.csv',lambda rows:[dict(r,n_valid_obs='1') for r in rows])
    else:
        with Dataset(inputs['metrics_root']/'lev/GRDC_test_daily_metrics.nc','a') as ds:
            if error == 'units':ds['pc_max'].units='m'
            else:ds.setncattr('start_date' if error == 'period' else 'model_dataset', '2000-01-01' if error == 'period' else 'other')
    with pytest.raises((ValueError,KeyError)):
        score_table.run(**inputs)
    assert not inputs['output_dir'].exists()


def test_empty_sets_report_nan_and_zero_counts():
    rows,_ = score_table.summarize(dict(nat=table(['001'],[.2]),lev=table(['001'],[.4])),[],baseline='nat',comparisons=['lev'])
    assert all(row['n_stations']==0 and np.isnan(row['aggregate_value']) for row in rows)


def test_publication_failure_restores_products(inputs,monkeypatch):
    score_table.run(**inputs)
    products = {path:path.read_bytes() for path in inputs['output_dir'].rglob('*') if path.is_file()}
    from map.scripts import calc_subbasin
    original = calc_subbasin.os.replace
    def fail(source,target):
        if str(source).endswith('score_table_summary_unweighted_metadata.json'):
            raise OSError('injected publication failure')
        return original(source,target)
    monkeypatch.setattr(calc_subbasin.os,'replace',fail)
    with pytest.raises(OSError, match='injected'):
        score_table.run(**dict(inputs,overwrite=True))
    assert all(path.read_bytes()==value for path,value in products.items())
    assert not (inputs['output_dir']/'.score_table.lock').exists()


@pytest.mark.parametrize('unrelated', (False,True))
def test_wrapper_from_both_directories_with_spaces(inputs,tmp_path,unrelated):
    # Test a temporary wrapper inside analysis/ so its own-directory contract is real.
    text = (ROOT/'analysis/s12-GRDC_dummy_score_table.sh').read_text()
    settings=dict(DATASET='synthetic',OBS_PRODUCT='GRDC_test',BASELINE='nat',PYTHON=sys.executable,
        STATION_SELECTION_FILE=str(inputs['selection_file']),STATION_SELECTION_SUMMARY=str(inputs['selection_summary']),
        METRICS_ROOT=str(inputs['metrics_root']),OUTPUT_DIR=str(tmp_path/'space output'))
    for key,value in settings.items():
        text=re.sub(r'^'+key+r'="[^"]*"',lambda m:key+'="'+value+'"',text,flags=re.M)
    text,count=re.subn(r'^COMPARISONS=.*$', 'COMPARISONS=("lev" "new")', text, count=1, flags=re.M)
    assert count == 1
    import tempfile
    with tempfile.NamedTemporaryFile(mode='w',suffix='.sh',prefix='.score_table-test-',dir=ROOT/'analysis',delete=False) as stream:
        stream.write(text);wrapper=Path(stream.name)
    try:
        subprocess.run(['bash',str(wrapper)],cwd=tmp_path if unrelated else ROOT,check=True,capture_output=True,text=True)
        assert (tmp_path/'space output/figure/score_table_performance_summary_unweighted.pdf').is_file()
    finally:
        wrapper.unlink()
