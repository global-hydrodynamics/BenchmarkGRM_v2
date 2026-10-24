"""Synthetic tests for CaMa map conversion; no model archives are required."""
from datetime import datetime, timedelta
import importlib.util
from pathlib import Path
import subprocess
import sys

from netCDF4 import Dataset, num2date
import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("cama_model_converter", REPO / "models/scripts/grads_to_netcdf.py")
converter = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = converter
SPEC.loader.exec_module(converter)


def make_input(tmp_path, *, start="00Z01jan2001", steps=3, endian="little",
               yrev=True, template=False, names=("outflw",), nx=3, ny=2):
    root = tmp_path / "input with spaces"
    root.mkdir()
    dset = "^field%y4.bin" if template else "^all.bin"
    options = ([f"{endian}_endian"] if endian else []) + (["yrev"] if yrev else []) + (["template"] if template else [])
    text = f"""* Synthetic fixture only
DSET {dset}
UNDEF 1.e20
TITLE SYNTHETIC
OPTIONS {' '.join(options)}
XDEF {nx} LINEAR 10 0.25
YDEF {ny} LINEAR -1 0.5
ZDEF 1 LINEAR 1 1
TDEF {steps} LINEAR {start} 1dy
VARS {len(names)}
""" + "".join(f"{name} 1 99 synthetic field\n" for name in names) + "ENDVARS\n"
    ctl_path = root / "field.ctl"
    ctl_path.write_text(text)
    ctl = converter.read_ctl(ctl_path)
    # Values are unique per date, variable, row, and column. Include subtle f4 bits.
    values = np.arange(steps * len(names) * ny * nx, dtype="float32").reshape(steps, len(names), ny, nx)
    values += np.float32(0.12345679)
    values[0, 0, 0, 0] = np.float32(1.e20)
    if nx > 1:
        values[0, 0, 0, 1] = -0.0
    streams = {}
    try:
        for step in range(steps):
            when = ctl.start + timedelta(days=step)
            path = ctl.source_path(when)
            if path not in streams:
                streams[path] = path.open("wb")
            for field in values[step]:
                stored = field if yrev else field[::-1]
                stored.astype(">f4" if endian == "big" else "<f4").tofile(streams[path])
    finally:
        for stream in streams.values():
            stream.close()
    return ctl, values


def run(ctl, tmp_path, **kwargs):
    options = dict(years=[ctl.start.year], variable="outflw", time_convention="cama-end")
    options.update(kwargs)
    return converter.convert(ctl, output_dir=tmp_path / "output with spaces", **options)


@pytest.mark.parametrize("endian", ["little", "big"])
@pytest.mark.parametrize("yrev", [False, True])
@pytest.mark.parametrize("compression", [0, 4])
def test_grid_values_encoding_and_missing(tmp_path, endian, yrev, compression):
    ctl, expected = make_input(tmp_path, endian=endian, yrev=yrev)
    output, = run(ctl, tmp_path, compression=compression)
    with Dataset(output) as ds:
        assert ds.data_model == "NETCDF4"
        assert ds.dimensions["time"].isunlimited()
        assert tuple(ds.dimensions) == ("time", "lat", "lon")
        np.testing.assert_array_equal(ds["lat"][:], [-0.5, -1])
        np.testing.assert_array_equal(ds["lon"][:], [10, 10.25, 10.5])
        assert ds["time"].dtype == np.dtype("float64")
        assert ds["lat"].dtype == ds["lon"].dtype == np.dtype("float32")
        np.testing.assert_array_equal(ds["time"][:], [86400, 172800, 259200])
        v = ds["outflw"]
        assert v.dimensions == ("time", "lat", "lon")
        assert v.dtype == np.dtype("float32")
        assert v.units == "m3/s" and v.cell_method == "time: mean"
        assert v.long_name == "discharge (river+floodplain)"
        assert v.filters()["zlib"] == (compression > 0)
        assert v._FillValue == np.float32(1.e20)
        assert np.ma.getmaskarray(v[:])[0, 0, 0]
        v.set_auto_maskandscale(False)
        # Bitwise comparison includes sentinel, signed zero and valid float32 values.
        np.testing.assert_array_equal(v[:].view("u4"), expected[:, 0].view("u4"))
        assert not hasattr(v, "scale_factor") and not hasattr(v, "least_significant_digit")


@pytest.mark.parametrize("template", [False, True])
def test_leap_year_multiple_variables_and_offsets(tmp_path, template):
    ctl, expected = make_input(tmp_path, start="00Z01jan1999", steps=731,
                               template=template, names=("outflw", "sfcelv"), nx=2, ny=1)
    outputs = run(ctl, tmp_path, years=[1999, 2000], variable="sfcelv")
    for year, output, first, length in zip([1999, 2000], outputs, [0, 365], [365, 366]):
        with Dataset(output) as ds:
            v = ds["sfcelv"]
            v.set_auto_maskandscale(False)
            np.testing.assert_array_equal(v[:], expected[first:first + length, 1])
            assert v.units == "m" and v.cell_method == "time: point"
            assert len(ds.dimensions["time"]) == length
            dates = num2date(ds["time"][:], ds["time"].units, ds["time"].calendar)
            assert (dates[0].year, dates[0].month, dates[0].day) == (year, 1, 2)
            assert (dates[-1].year, dates[-1].month, dates[-1].day) == (year + 1, 1, 1)
            if year == 2000:
                assert (dates[58].month, dates[58].day) == (2, 29)
    # Selecting only the second year must not read the beginning of a multi-year file.
    with pytest.raises(FileExistsError):
        run(ctl, tmp_path, years=[2000], variable="sfcelv")
    run(ctl, tmp_path, years=[2000], variable="sfcelv", overwrite=True)
    with Dataset(outputs[1]) as ds:
        ds["sfcelv"].set_auto_maskandscale(False)
        np.testing.assert_array_equal(ds["sfcelv"][:], expected[365:, 1])


def test_partial_year_and_literal_ctl_timestamps(tmp_path):
    ctl, _ = make_input(tmp_path, start="06:30Z28feb2000", steps=3)
    output, = run(ctl, tmp_path, time_convention="ctl")
    with Dataset(output) as ds:
        np.testing.assert_array_equal(ds["time"][:], [58 * 86400 + 23400, 59 * 86400 + 23400, 60 * 86400 + 23400])
        assert ds.time_stamp_convention == "ctl"


def test_generic_variable_mapping_and_template_override(tmp_path):
    ctl, expected = make_input(tmp_path, names=("var",), template=True)
    source = ctl.source_path(ctl.start)
    source.rename(source.with_name("sfcelv2001.bin"))
    output, = run(ctl, tmp_path, variable="sfcelv", binary_template="^sfcelv%y4.bin")
    with Dataset(output) as ds:
        assert ds.source_variable == "var" and ds.input_template_overridden == "true"
        ds["sfcelv"].set_auto_maskandscale(False)
        np.testing.assert_array_equal(ds["sfcelv"][:], expected[:, 0])


def test_explicit_single_field_selection_and_invalid_name(tmp_path):
    ctl, expected = make_input(tmp_path, names=("var",))
    with pytest.raises(ValueError, match="input-variable"):
        run(ctl, tmp_path, input_variable="missing")
    output, = run(ctl, tmp_path, input_variable="var")
    with Dataset(output) as ds:
        ds["outflw"].set_auto_maskandscale(False)
        np.testing.assert_array_equal(ds["outflw"][:], expected[:, 0])


def test_multiple_generic_fields_require_selection(tmp_path):
    ctl, expected = make_input(tmp_path, names=("first", "second"))
    with pytest.raises(ValueError, match="input-variable"):
        run(ctl, tmp_path)
    output, = run(ctl, tmp_path, input_variable="second")
    with Dataset(output) as ds:
        ds["outflw"].set_auto_maskandscale(False)
        np.testing.assert_array_equal(ds["outflw"][:], expected[:, 1])
        assert ds.source_variable == "second"


@pytest.mark.parametrize("change, message", [
    (lambda s: s.replace("UNDEF 1.e20\n", ""), "Missing CTL"),
    (lambda s: s.replace("ENDVARS", ""), "Missing ENDVARS"),
    (lambda s: s.replace("VARS 1", "VARS 2"), "VARS count"),
    (lambda s: s.replace("outflw 1 99", "outflw 2 99"), "single-plane"),
    (lambda s: s.replace("outflw 1 99", "outflw 1 -1"), "single-plane"),
    (lambda s: s.replace("ZDEF 1", "ZDEF 2"), "ZDEF"),
    (lambda s: s.replace("1dy", "6hr"), "daily TDEF"),
    (lambda s: s.replace("LINEAR 10", "LEVELS 10"), "XDEF"),
    (lambda s: s.replace("-1 0.5", "-1 -0.5"), "YDEF"),
    (lambda s: s.replace("little_endian", "little_endian big_endian"), "Conflicting"),
    (lambda s: s.replace("little_endian", "sequential"), "Unsupported OPTIONS"),
    (lambda s: s.replace("little_endian", "365_day_calendar"), "Unsupported OPTIONS"),
    (lambda s: s.replace("little_endian", "byteswapped"), "Unsupported OPTIONS"),
    (lambda s: s.replace("DSET ^all.bin", "DSET ^field%y4.bin"), "template"),
    (lambda s: s.replace("DSET ^all.bin", "DSET ^field%m2.bin").replace("OPTIONS", "OPTIONS template"), "template"),
    (lambda s: s.replace("TITLE SYNTHETIC", "FILEHEADER 4"), "Unsupported CTL"),
    (lambda s: s.replace("UNDEF 1.e20", "UNDEF nan"), "finite float32"),
])
def test_malformed_or_unsupported_ctl(tmp_path, change, message):
    ctl, _ = make_input(tmp_path)
    ctl.path.write_text(change(ctl.path.read_text()))
    with pytest.raises(ValueError, match=message):
        converter.read_ctl(ctl.path)


@pytest.mark.parametrize("failure", ["missing", "short", "trailing"])
def test_source_failures_do_not_create_outputs(tmp_path, failure):
    ctl, _ = make_input(tmp_path)
    source = ctl.source_path(ctl.start)
    if failure == "missing":
        source.unlink()
    elif failure == "short":
        source.write_bytes(source.read_bytes()[:-4])
    else:
        with source.open("ab") as stream:
            stream.write(b"xxxx")
    with pytest.raises((FileNotFoundError, ValueError), match="Missing binary|size mismatch"):
        run(ctl, tmp_path)
    assert not (tmp_path / "output with spaces").exists()


def test_explicit_byte_order_required(tmp_path):
    ctl, _ = make_input(tmp_path, endian=None)
    with pytest.raises(ValueError, match="Missing byte order"):
        run(ctl, tmp_path)
    run(ctl, tmp_path, endian="little")


@pytest.mark.parametrize("options, message", [
    ({"compression": 10}, "Compression"),
    ({"years": [2002]}, "outside"),
    ({"endian": "big"}, "conflicts"),
    ({"time_convention": None}, "explicitly"),
    ({"variable": "lat"}, "Invalid output"),
    ({"variable": "custom", "input_variable": "outflw"}, "Unknown CaMa"),
])
def test_invalid_conversion_options(tmp_path, options, message):
    ctl, _ = make_input(tmp_path)
    with pytest.raises(ValueError, match=message):
        run(ctl, tmp_path, **options)


def test_custom_metadata_and_inspect(tmp_path):
    ctl, _ = make_input(tmp_path)
    opts = dict(variable="custom", input_variable="outflw", long_name="Custom measurement", units="m", cell_method="point")
    run(ctl, tmp_path, inspect=True, **opts)
    assert not (tmp_path / "output with spaces").exists()
    output, = run(ctl, tmp_path, **opts)
    with Dataset(output) as ds:
        assert ds["custom"].long_name == "Custom measurement"


def test_atomic_failure_keeps_existing_output_and_cleans_temp(tmp_path, monkeypatch):
    ctl, _ = make_input(tmp_path)
    output, = run(ctl, tmp_path)
    before = output.read_bytes()
    def fail(*args, **kwargs):
        raise OSError("synthetic read failure")
    monkeypatch.setattr(converter.np, "fromfile", fail)
    with pytest.raises(OSError, match="synthetic read failure"):
        run(ctl, tmp_path, overwrite=True)
    assert output.read_bytes() == before
    assert not list(output.parent.glob("*.partial"))


@pytest.mark.parametrize("tokens", [["2005-2001"], ["2000foo"], ["0000"], []])
def test_invalid_years(tokens):
    with pytest.raises(ValueError):
        converter.parse_years(tokens)


def test_year_ranges():
    assert converter.parse_years(["2001", "1999-2001"]) == [1999, 2000, 2001]


def make_wrapper(tmp_path, ctl, input_variable="", wrapper_name="s01-convert_grads_to_netcdf.sh"):
    import shutil

    models = tmp_path / "project with spaces" / "models"
    scripts = models / "scripts"
    scripts.mkdir(parents=True)
    shutil.copy2(REPO / "models/scripts/grads_to_netcdf.py", scripts)
    input_dir = models / "synthetic_bin" / "experiment"
    shutil.copytree(ctl.path.parent, input_dir)
    (input_dir / "field.ctl").rename(input_dir / "outflw.ctl")
    text = (REPO / "models" / wrapper_name).read_text()
    # Match assignment names so editable USER SETTINGS need not retain defaults.
    import re

    settings = {
        "INPUT_DATASET": "synthetic_bin",
        "OUTPUT_DATASET": "synthetic",
        "EXPERIMENT": "experiment",
        "VARIABLE": "outflw",
        "INPUT_VARIABLE": input_variable,
        "COMPRESSION": "1",
        "TIME_CONVENTION": "ctl",
        "PYTHON": sys.executable,
    }
    for name, value in settings.items():
        text, count = re.subn(
            rf"^{name}=.*$", lambda match: f'{name}="{value}"',
            text, count=1, flags=re.MULTILINE,
        )
        assert count == 1, name

    # Synthetic fixtures use 2001 independently of the user-editable default.
    text, count = re.subn(r"^YEARS=.*$", "YEARS=(2001)", text, count=1, flags=re.MULTILINE)
    assert count == 1
    wrapper = models / wrapper_name
    wrapper.write_text(text)
    return wrapper, models / "synthetic" / "experiment"


@pytest.mark.parametrize("cwd_name", ["root", "unrelated"])
@pytest.mark.parametrize("explicit", [False, True])
def test_shell_settings_and_working_directory(tmp_path, cwd_name, explicit):
    names = ("first", "second") if explicit else ("var",)
    ctl, expected = make_input(tmp_path, names=names)
    wrapper, output = make_wrapper(tmp_path, ctl, "second" if explicit else "")
    cwd = wrapper.parent.parent if cwd_name == "root" else tmp_path
    result = subprocess.run(["bash", str(wrapper)], cwd=cwd, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert f"Converted data saved to: {output}" in result.stdout
    assert str(output / "o_outflw2001.nc") in result.stdout
    with Dataset(output / "o_outflw2001.nc") as ds:
        assert ds["time"][0] == 0
        assert ds["outflw"].filters()["complevel"] == 1
        ds["outflw"].set_auto_maskandscale(False)
        np.testing.assert_array_equal(ds["outflw"][:], expected[:, 1 if explicit else 0])


def test_shell_requires_ctl_before_creating_output(tmp_path):
    ctl, _ = make_input(tmp_path)
    wrapper, output = make_wrapper(tmp_path, ctl)
    (wrapper.parent / "synthetic_bin" / "experiment" / "outflw.ctl").unlink()
    result = subprocess.run(["bash", str(wrapper)], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode != 0
    assert "Required CTL file not found" in result.stderr
    assert "Converted data saved to:" not in result.stdout
    assert not output.exists()


@pytest.mark.parametrize("cwd_name", ["root", "unrelated"])
def test_shell_multiple_experiments_and_variables(tmp_path, cwd_name):
    import shutil

    ctl, expected = make_input(tmp_path, names=("var",))
    wrapper, output = make_wrapper(tmp_path, ctl)
    input_root = wrapper.parent / "synthetic_bin"
    first = input_root / "experiment"
    (first / "sfcelv.ctl").write_text((first / "outflw.ctl").read_text())
    second = input_root / "second"
    shutil.copytree(first, second)
    # Distinct second-experiment values detect accidental reuse of the first.
    second_values = expected + np.float32(10)
    second_values.astype("<f4").tofile(second / "all.bin")
    text = wrapper.read_text().replace('EXPERIMENT="experiment"', 'EXPERIMENT="experiment  second"')
    text = text.replace('VARIABLE="outflw"', 'VARIABLE="outflw  sfcelv"', 1)
    wrapper.write_text(text)
    cwd = wrapper.parent.parent if cwd_name == "root" else tmp_path
    result = subprocess.run(["bash", str(wrapper)], cwd=cwd, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    positions = []
    for experiment, values in [("experiment", expected), ("second", second_values)]:
        for variable in ("outflw", "sfcelv"):
            path = output.parent / experiment / f"o_{variable}2001.nc"
            assert str(path) in result.stdout
            positions.append(result.stdout.index(f"Conversion completed: {experiment} / {variable}"))
            with Dataset(path) as ds:
                ds[variable].set_auto_maskandscale(False)
                np.testing.assert_array_equal(ds[variable][:], values[:, 0])
                assert ds[variable].units == ("m3/s" if variable == "outflw" else "m")
    assert positions == sorted(positions)
    assert result.stdout.rstrip().endswith("All requested conversions completed.")


def test_shell_batch_stops_at_missing_ctl(tmp_path):
    ctl, _ = make_input(tmp_path, names=("var",))
    wrapper, output = make_wrapper(tmp_path, ctl)
    text = wrapper.read_text().replace('VARIABLE="outflw"', 'VARIABLE="outflw sfcelv"', 1)
    wrapper.write_text(text)
    result = subprocess.run(["bash", str(wrapper)], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode != 0
    assert "Required CTL file not found" in result.stderr
    assert "sfcelv.ctl" in result.stderr
    assert (output / "o_outflw2001.nc").is_file()
    assert not (output / "o_sfcelv2001.nc").exists()
    assert "All requested conversions completed." not in result.stdout


def test_cli_requires_time_convention(tmp_path):
    ctl, _ = make_input(tmp_path)
    assert converter.main(["--ctl", str(ctl.path), "--variable", "outflw", "--years", "2001",
                           "--output-dir", str(tmp_path / "cli"), "--time-convention", "ctl"]) == 0
    with pytest.raises(SystemExit) as exc:
        converter.main(["--ctl", str(ctl.path), "--variable", "outflw", "--years", "2001", "--output-dir", str(tmp_path)])
    assert exc.value.code == 2


def test_reads_one_plane_at_a_time(tmp_path, monkeypatch):
    ctl, _ = make_input(tmp_path, steps=20, names=("outflw", "sfcelv"))
    original = converter.np.fromfile
    counts = []
    def read(*args, **kwargs):
        counts.append(kwargs["count"])
        return original(*args, **kwargs)
    monkeypatch.setattr(converter.np, "fromfile", read)
    run(ctl, tmp_path, variable="sfcelv")
    assert counts == [ctl.nx * ctl.ny] * 20


def test_template_unrequested_year_may_be_missing(tmp_path):
    ctl, _ = make_input(tmp_path, start="00Z31dec2000", steps=2, template=True)
    ctl.source_path(datetime(2001, 1, 1)).unlink()
    run(ctl, tmp_path, years=[2000])


def test_shell_explicit_external_dataset_roots(tmp_path):
    """Direct DIRECTORY SETTINGS edits must work without any environment overrides."""
    import re
    import shutil

    ctl, expected = make_input(tmp_path, names=("var",), endian="big", yrev=False)
    wrapper, default_output = make_wrapper(tmp_path, ctl)
    external_input = tmp_path / "external binary dataset"
    external_output = tmp_path / "external NetCDF dataset"
    shutil.copytree(wrapper.parent / "synthetic_bin" / "experiment", external_input / "experiment")
    original = {p.name: p.read_bytes() for p in (external_input / "experiment").iterdir()}
    text = wrapper.read_text()
    for key, path in [("INPUT_DIR", external_input), ("OUTPUT_DIR", external_output)]:
        text, count = re.subn(rf"^{key}=.*$", lambda m: f'{key}="{path}"', text, count=1, flags=re.MULTILINE)
        assert count == 1
    wrapper.write_text(text)
    result = subprocess.run(["bash", str(wrapper)], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    output = external_output / "experiment/o_outflw2001.nc"
    assert str(output) in result.stdout
    assert not default_output.exists()
    assert {p.name: p.read_bytes() for p in (external_input / "experiment").iterdir()} == original
    with Dataset(output) as ds:
        ds["outflw"].set_auto_maskandscale(False)
        np.testing.assert_array_equal(ds["outflw"][:].view("u4"), expected[:, 0].view("u4"))
        assert ds["time"][0] == 0
        assert ds["outflw"].filters()["complevel"] == 1
    # The new location retains existing-output protection.
    before = output.read_bytes()
    result = subprocess.run(["bash", str(wrapper)], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode != 0 and "Output exists" in result.stderr
    assert output.read_bytes() == before


@pytest.mark.parametrize("year_setting", ["(1999 2000)", "($(seq 1999 2000))"])
def test_shell_multiple_years_matches_direct_engine(tmp_path, year_setting):
    ctl, _ = make_input(tmp_path, start="00Z31dec1999", steps=2, template=True, names=("var",))
    wrapper, output = make_wrapper(tmp_path, ctl)
    wrapper.write_text(wrapper.read_text().replace("YEARS=(2001)", f"YEARS={year_setting}", 1))
    source_ctl = converter.read_ctl(wrapper.parent / "synthetic_bin/experiment/outflw.ctl")
    reference = converter.convert(source_ctl, [1999, 2000], "outflw", tmp_path / "direct engine",
                                  time_convention="ctl", compression=1)
    result = subprocess.run(["bash", str(wrapper)], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in output.glob("*.nc")) == ["o_outflw1999.nc", "o_outflw2000.nc"]
    for path in reference:
        with Dataset(path) as a, Dataset(output / path.name) as b:
            assert a.ncattrs() == b.ncattrs()
            for attr in a.ncattrs():
                assert a.getncattr(attr) == b.getncattr(attr)
            for name in a.variables:
                va, vb = a[name], b[name]
                assert va.dimensions == vb.dimensions and va.dtype == vb.dtype
                assert va.filters() == vb.filters() and va.chunking() == vb.chunking()
                for attr in va.ncattrs():
                    np.testing.assert_equal(va.getncattr(attr), vb.getncattr(attr))
                va.set_auto_maskandscale(False)
                vb.set_auto_maskandscale(False)
                np.testing.assert_array_equal(va[:], vb[:])
