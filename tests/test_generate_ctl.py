"""Small synthetic CaMa grids; no production binaries are needed."""
from datetime import datetime
from pathlib import Path
import subprocess
import sys

from netCDF4 import Dataset, num2date
import numpy as np
import pytest

from models.scripts import generate_ctl as gen
from models.scripts.grads_to_netcdf import read_ctl, convert, plan_records

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def map_dir(tmp_path):
    root = tmp_path / 'map with spaces'
    root.mkdir()
    (root / 'params.txt').write_text('2 !! nx\n1 !! ny\n10 !! layers\n0.5\n10\n11\n-1\n-0.5\n')
    (root / 'mapdim.txt').write_text('2 !! nx\n1 !! ny\n10 !! layers\n')
    return root


def generate(map_dir, tmp_path, **options):
    settings = dict(experiments=['full'], variables=['outflw'],
                    start_date='1999-01-01', end_date='2000-12-31')
    settings.update(options)
    return gen.generate(map_dir, tmp_path / 'binary with spaces', **settings)


@pytest.mark.parametrize('step', [0.5, 0.25, 1.0])
@pytest.mark.parametrize('endian,yrev', [('little', True), ('big', False)])
def test_metadata_and_parser(map_dir, tmp_path, step, endian, yrev):
    (map_dir / 'params.txt').write_text(f'2\n1\n10\n{step}\n10\n{10+2*step}\n-1\n{-1+step}\n')
    paths = generate(map_dir, tmp_path, variables=['outflw', 'sfcelv'], endian=endian, yrev=yrev)
    for variable, path in zip(['outflw', 'sfcelv'], paths):
        ctl = read_ctl(path)
        assert (ctl.nx, ctl.ny, ctl.dx, ctl.dy) == (2, 1, step, step)
        assert ctl.x0 == 10 + step / 2 and ctl.y0 == -1 + step / 2
        assert ctl.total_steps == 731 and ctl.start == datetime(1999, 1, 1)
        assert ctl.undef == 1e20 and ctl.variables[0].name == variable
        assert ('yrev' in ctl.options) == yrev
        assert endian + '_endian' in ctl.options
        assert ctl.source_path(datetime(2000, 1, 1)) == path.parent / f'{variable}2000.bin'
        assert 'zdef 1 linear 1 1' in path.read_text()
        assert f'{variable} 0 99' in path.read_text()


def test_long_period(map_dir, tmp_path):
    path, = generate(map_dir, tmp_path, start_date='1990-01-01', end_date='2020-12-31')
    assert 'tdef 11323 linear 00Z01jan1990 1dy' in path.read_text()


@pytest.mark.parametrize('filename,text', [
    ('mapdim.txt', '3\n1\n10\n'), ('mapdim.txt', '2\n1\n9\n'),
    ('mapdim.txt', '2\n1\nnan\n'), ('mapdim.txt', 'broken'),
    ('mapdim.txt', '2\n1\n10\n4\n'),
    ('params.txt', '2\n1\n10\n0.5\n10\n12\n-1\n-0.5\n'),
    ('params.txt', 'bad'), ('params.txt', '2\n1\n10\n-1\n10\n11\n-1\n-0.5\n'),
])
def test_bad_metadata(map_dir, filename, text):
    (map_dir / filename).write_text(text)
    with pytest.raises(ValueError):
        gen.read_grid(map_dir)


def test_missing_metadata(map_dir):
    (map_dir / 'mapdim.txt').unlink()
    with pytest.raises(FileNotFoundError):
        gen.read_grid(map_dir)


@pytest.mark.parametrize('settings', [dict(interval='6hr'), dict(start_date='2000-02-30'),
    dict(start_date='2001-01-01', end_date='2000-01-01'), dict(endian='native'),
    dict(undef='nan'), dict(undef='1e99'), dict(undef='1\ntitle injected'),
    dict(binary_template='%VAR%%m2%y4.bin'), dict(binary_template='field.bin'),
    dict(binary_template='with space%y4.bin'), dict(variables=['unknown'])])
def test_bad_settings_publish_nothing(map_dir, tmp_path, settings):
    with pytest.raises(ValueError):
        generate(map_dir, tmp_path, **settings)
    assert not list((tmp_path / 'binary with spaces').rglob('*.ctl'))
    assert not list((tmp_path / 'binary with spaces').rglob('.generate-ctl-*'))


def test_overwrite_and_validation_failure(map_dir, tmp_path):
    path, = generate(map_dir, tmp_path)
    original = path.read_bytes()
    with pytest.raises(FileExistsError):
        generate(map_dir, tmp_path)
    with pytest.raises(ValueError, match='Missing binary'):
        generate(map_dir, tmp_path, overwrite=True, validate=True)
    assert path.read_bytes() == original
    generate(map_dir, tmp_path, overwrite=True, endian='big')
    assert 'big_endian' in read_ctl(path).options


@pytest.mark.parametrize('delta', [-4, 4])
def test_binary_sizes(map_dir, tmp_path, delta):
    path, = generate(map_dir, tmp_path)
    ctl = read_ctl(path)
    _, counts = plan_records(ctl, [1999, 2000])
    for binary, records in counts.items():
        binary.write_bytes(b'\0' * (records * 8))
    gen.validate_binary(ctl)
    binary.write_bytes(b'\0' * (records * 8 + delta))
    with pytest.raises(ValueError, match='size mismatch'):
        gen.validate_binary(ctl)


@pytest.mark.parametrize('time_mode', ['ctl', 'cama-end'])
def test_generated_ctl_annual_conversion(map_dir, tmp_path, time_mode):
    path, = generate(map_dir, tmp_path)
    ctl = read_ctl(path)
    expected = np.arange(731 * 2, dtype='<f4').reshape(731, 1, 2)
    expected[:365].tofile(path.parent / 'outflw1999.bin')
    expected[365:].tofile(path.parent / 'outflw2000.bin')
    gen.validate_binary(ctl)
    outputs = convert(ctl, [1999, 2000], 'outflw', tmp_path / 'nc',
                      time_convention=time_mode, compression=4)
    assert [p.name for p in outputs] == ['o_outflw1999.nc', 'o_outflw2000.nc']
    for year, output, first, count in zip([1999, 2000], outputs, [0, 365], [365, 366]):
        with Dataset(output) as ds:
            assert len(ds.dimensions['time']) == count
            np.testing.assert_array_equal(ds['outflw'][:], expected[first:first + count])
            dates = num2date(ds['time'][:], ds['time'].units, ds['time'].calendar)
            end = dates[-1]
            assert (end.year, end.month, end.day) == ((year + 1, 1, 1) if time_mode == 'cama-end' else (year, 12, 31))
            assert ds['outflw'].filters()['zlib']
    with pytest.raises(FileExistsError):
        convert(ctl, [1999, 2000], 'outflw', tmp_path / 'nc', time_convention=time_mode)


@pytest.mark.parametrize('cwd', ['repo', 'elsewhere'])
def test_shell_from_any_directory(map_dir, tmp_path, cwd):
    # Copy only the wrapper; point its engine at this checkout.
    script = (REPO / 'models/s01-generate_ctl.sh').read_text()
    output = tmp_path / 'output with spaces'
    script = script.replace('DATASET="sample_cmf_v430_bin"', f'DATASET="{output}"')
    script = script.replace('MODEL_MAP_DIR=""', f'MODEL_MAP_DIR="{map_dir}"')
    script = script.replace('"${SCRIPT_DIR}/scripts/generate_ctl.py"', f'"{REPO}/models/scripts/generate_ctl.py"')
    script = script.replace('PYTHON="python3"', f'PYTHON="{sys.executable}"')
    wrapper = tmp_path / 'wrapper.sh'
    wrapper.write_text(script)
    subprocess.run(['bash', str(wrapper)], cwd=REPO if cwd == 'repo' else tmp_path, check=True, capture_output=True)
    assert len(list(output.rglob('*.ctl'))) == 6


def test_partial_year_counts(map_dir, tmp_path):
    path, = generate(map_dir, tmp_path, start_date='1999-12-31', end_date='2000-03-01')
    ctl = read_ctl(path)
    _, counts = plan_records(ctl, [1999, 2000])
    assert sorted(counts.values()) == [1, 61]


def test_atomic_failure(map_dir, tmp_path, monkeypatch):
    path, = generate(map_dir, tmp_path)
    original = path.read_bytes()
    def fail(*args):
        raise OSError('simulated publication failure')
    monkeypatch.setattr(gen.os, 'replace', fail)
    with pytest.raises(OSError):
        generate(map_dir, tmp_path, overwrite=True)
    assert path.read_bytes() == original
    assert not list(path.parent.glob('.generate-ctl-*'))


@pytest.mark.parametrize('absolute', [False, True])
def test_native_template_tokens(map_dir, tmp_path, absolute):
    template = '%VAR%_%y4_%y2.bin'
    if absolute:
        template = str(tmp_path / template)
    path, = generate(map_dir, tmp_path, binary_template=template)
    ctl = read_ctl(path)
    expected = (tmp_path if absolute else path.parent) / 'outflw_2000_00.bin'
    assert ctl.source_path(datetime(2000, 1, 1)) == expected


def test_validating_generation_preserves_binary(map_dir, tmp_path):
    path, = generate(map_dir, tmp_path)
    ctl = read_ctl(path)
    _, counts = plan_records(ctl, [1999, 2000])
    original = {}
    for binary, count in counts.items():
        original[binary] = np.arange(count * 2, dtype='<f4').tobytes()
        binary.write_bytes(original[binary])
    generate(map_dir, tmp_path, overwrite=True, validate=True)
    assert {p: p.read_bytes() for p in original} == original
