"""Distributed-map integrity and independent model/visualization configuration."""
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess

import numpy as np
import pytest
import matplotlib.pyplot as plt

from map.scripts import calc_subbasin as calc
from map.scripts import plot_subbasin as subbasin_plot
from map.scripts.map_visualization import load_background
from matchup.scripts.extract_discharge import read_grid
from models.scripts.generate_ctl import read_grid as ctl_grid
from test_settings import sandbox, load, calls
from test_improvement import evaluation
from test_metrics_map_pdf import results
from metrics.scripts import plot_metrics_map_pdf as metric_plot

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'map/cama-flood/glb_15min'
VIS = ROOT / 'map/visualization/cama_glb_15min'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_migration_hashes_sizes_and_native_layout():
    inventory = json.loads((ROOT/'docs/map_migration_inventory.json').read_text())
    copied = 0
    for entry in inventory['files']:
        source = ROOT/entry['source']
        assert source.stat().st_size == entry['size_bytes']
        assert sha(source) == entry['sha256']
        for name in entry['destinations']:
            destination = ROOT/name
            assert not destination.is_symlink()
            assert destination.stat().st_size == entry['size_bytes']
            assert sha(destination) == entry['sha256']
            copied += 1
    assert copied == 17
    assert read_grid(MODEL/'params.txt') == read_grid(ROOT/'map/glb_15min/params.txt')
    assert ctl_grid(MODEL) == ctl_grid(ROOT/'map/glb_15min')
    grid = calc.params(VIS/'params.txt')
    for name, integer in [('nextxy.ctl', True), ('uparea.ctl', False)]:
        calc.verify_ctl(VIS/name, grid, integer=integer)
    background = load_background(VIS)
    assert background.rgba.shape[:2] == (grid[1], grid[0])
    metadata = json.loads((VIS/'subbasin.json').read_text())
    assert metadata['subbasin_sha256'] == sha(VIS/'subbasin.bin')
    assert (VIS/'subbasin.bin').stat().st_size == 4*grid[0]*grid[1]
    # Validate the mask CTL against the established writer without changing it.
    ctl = (VIS/'subbasin.ctl').read_text().lower()
    for expected in ['dset ^subbasin.bin', 'options yrev little_endian',
                     f'xdef {grid[0]} linear', f'ydef {grid[1]} linear',
                     'vars 1', 'subid 1 -1,40,4,-1', 'undef 0']:
        assert expected in ctl


def ignored(path):
    result = subprocess.run(['git','check-ignore','--no-index','-q',str(path)], cwd=ROOT)
    assert result.returncode in (0, 1)
    return result.returncode == 0


def test_exact_allowlists_and_future_user_files():
    manifest = json.loads((ROOT/'docs/map_migration_inventory.json').read_text())
    for entry in manifest['files']:
        for path in entry['destinations']:
            assert not ignored(path), path
    for directory in (MODEL, VIS):
        # Exclusive creation and finally cleanup affect only this test's files.
        for suffix in ('.bin', '.ctl', '.json', '.txt', '.png'):
            path = directory / ('.map-refactor-user-test-' + os.urandom(8).hex() + suffix)
            try:
                with path.open('x') as stream:
                    stream.write('temporary ignore-policy probe\n')
                assert ignored(path.relative_to(ROOT))
            finally:
                path.unlink(missing_ok=True)
    for path in ('map/cama-flood/future_map/params.txt',
                 'map/visualization/future_map/subbasin.bin',
                 'map/visualization/cama_glb_15min/figure/subbasin_ids.png'):
        assert ignored(path)


def test_preparation_refuses_model_namespace_and_missing_maps(tmp_path):
    before = {p.name: sha(p) for p in MODEL.iterdir() if p.is_file()}
    with pytest.raises(ValueError, match='Model map directory'):
        calc.run(MODEL)
    with pytest.raises(ValueError, match='Model map directory'):
        load_background(MODEL)
    with pytest.raises(ValueError, match='Model map directory'):
        subbasin_plot.render(VIS, figure_dir=MODEL/'figure')
    with pytest.raises(ValueError, match='Model map directory'):
        load_background(VIS, subbasin_file=MODEL/'subbasin.bin')
    assert before == {p.name: sha(p) for p in MODEL.iterdir() if p.is_file()}
    with pytest.raises(FileNotFoundError, match='VIS_MAP_DIR'):
        load_background(tmp_path/'missing-visualization')
    with pytest.raises(FileNotFoundError, match='MODEL_MAP_DIR'):
        read_grid(tmp_path/'missing-model/params.txt')


def test_map_overrides_are_independent(sandbox):
    repo, env, _ = sandbox
    env.update(BENCHMARK_MODEL_MAP='other_model', BENCHMARK_VIS_MAP='other_background')
    body='echo RESULT="$MODEL_MAP_DIR|$MODEL_MAP_PARAMS|$ALLOCATION_TABLE|$VIS_MAP_DIR"'
    result=load(repo,env,body=body)
    assert result.returncode==0, result.stderr
    assert f'RESULT={repo}/map/cama-flood/other_model|{repo}/map/cama-flood/other_model/params.txt|{repo}/map/cama-flood/other_model/GRDC_alloc.txt|{repo}/map/visualization/other_background' in result.stdout
    env['BENCHMARK_MODEL_MAP_DIR']='/external model map'
    result=load(repo,env,body=body)
    assert 'RESULT=/external model map|/external model map/params.txt|/external model map/GRDC_alloc.txt|' in result.stdout
    assert f'|{repo}/map/visualization/other_background' in result.stdout
    env['BENCHMARK_VIS_MAP_DIR']='/external visualization map'
    result=load(repo,env,body=body)
    assert 'RESULT=/external model map|/external model map/params.txt|/external model map/GRDC_alloc.txt|/external visualization map' in result.stdout


@pytest.mark.parametrize('wrapper, option, directory', [
    ('models/t01-generate_ctl.sh','--model-map-dir','model'),
    ('matchup/t11-GRDC_2019_extract.sh','--model-map-params','model'),
    ('metrics/t14-GRDC_2019_map.sh','--vis-map-dir','visualization'),
    ('analysis/t11-GRDC_2019_unweighted.sh','--vis-map-dir','visualization'),
])
def test_production_dispatch_uses_correct_map(sandbox, wrapper, option, directory):
    repo,env,_=sandbox
    model=repo/'map/cama-flood/glb_15min'
    visual=repo.parent/'independent visualization'
    env.update(BENCHMARK_MODEL_MAP_DIR=str(model), BENCHMARK_VIS_MAP_DIR=str(visual),
               BENCHMARK_MODEL_RECORD_END_DATE='1990-12-31')
    result=subprocess.run(['bash',str(repo/wrapper)],cwd=repo.parent,env=env,capture_output=True,text=True)
    assert result.returncode==0, result.stdout+result.stderr
    command=calls(env)[0]
    value=command[command.index(option)+1]
    expected=model/'params.txt' if option=='--model-map-params' else model if directory=='model' else visual
    assert value==str(expected)


def test_observation_dispatch_requires_neither_map(sandbox):
    repo,env,_=sandbox
    env.update(BENCHMARK_MODEL_MAP_DIR='/unavailable/model', BENCHMARK_VIS_MAP_DIR='/unavailable/visualization')
    result=subprocess.run(['bash',str(repo/'observation/t13-GRDC_2019_show_map.sh')],cwd=repo.parent,env=env,capture_output=True,text=True)
    assert result.returncode==0, result.stdout+result.stderr
    assert not any('map-dir' in arg or 'subbasin' in arg for arg in calls(env)[0])


@pytest.mark.parametrize('projection', ['platecarree', 'robinson'])
def test_migrated_background_preserves_benchmark_rendering(results, tmp_path, projection):
    if projection=='robinson' and not shutil.which('proj'):
        pytest.skip('Robinson requires the optional PROJ executable')
    data=metric_plot.prepare(results['root'], 'nat', ['lev'], 'GRDC_test')
    values=metric_plot.panel_values(data, 'NS', 'common_valid')
    style=metric_plot.absolute_style(data, 'NS')
    group=metric_plot.page_groups(data.experiments)[0]
    images=[]
    for directory in (ROOT/'map/glb_15min', VIS):
        background=load_background(directory)
        view=metric_plot.project_background(background, data.coordinates, projection)
        figure=metric_plot.draw_page(data, view, 'NS', group, values, style)
        try:
            figure.canvas.draw()
            images.append(np.asarray(figure.canvas.buffer_rgba()).copy())
            if directory==VIS:
                figure.savefig(tmp_path/'migrated_visualization.pdf')
        finally:
            plt.close(figure)
    np.testing.assert_array_equal(*images)
    assert (tmp_path/'migrated_visualization.pdf').read_bytes().startswith(b'%PDF')
