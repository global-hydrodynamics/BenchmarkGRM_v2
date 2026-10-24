"""Synthetic Step 1 tests; no real observations are needed."""
from datetime import datetime
import csv
import importlib.util
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from netCDF4 import Dataset, date2num, num2date
import pytest

REPO = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("matchup_extractor", REPO / "matchup/scripts/extract_discharge.py")
extractor = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = extractor
SPEC.loader.exec_module(extractor)


def write_model(path, dates, values=None, *, convention="ctl", units=None):
    units = units or f"seconds since {dates[0].year}-01-01 00:00:00"
    values = np.arange(len(dates) * 8, dtype="f4").reshape(len(dates), 2, 4) if values is None else values
    with Dataset(path, "w", format="NETCDF4") as ds:
        for name, count in (("time", len(dates)), ("lat", 2), ("lon", 4)):
            ds.createDimension(name, count)
        lat = ds.createVariable("lat", "f4", ("lat",))
        lon = ds.createVariable("lon", "f4", ("lon",))
        lat[:], lon[:] = [45, -45], [-135, -45, 45, 135]
        lat.units, lon.units = "degrees_north", "degrees_east"
        t = ds.createVariable("time", "f8", ("time",))
        t.units, t.calendar = units, "proleptic_gregorian"
        t[:] = date2num(dates, units, t.calendar)
        v = ds.createVariable("outflw", "f4", ("time", "lat", "lon"), fill_value=np.float32(1e20))
        v.units, v.cell_method, v.long_name = "m3/s", "time: mean", "discharge (river+floodplain)"
        v[:] = values
        ds.time_stamp_convention, ds.latitude_order = convention, "north_to_south"
    return path, values


def make_inputs(tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    params = tmp_path / "params.txt"
    params.write_text("4 !! nx\n2 !! ny\n10 !! layers\n90\n-180\n180\n-90\n90\n")
    params.with_name("mapdim.txt").write_text("4 !! nx\n2 !! ny\n10 !! layers\n")
    stations = tmp_path / "stations.csv"
    stations.write_text("grdc_no,latitude,longitude\n002,-20,100\n001,20,-100\n")
    alloc = tmp_path / "alloc.txt"
    alloc.write_text(" ".join(extractor.ALLOCATION_COLUMNS) + "\n"
                     "001 20 -100 0 1 1 0 2 1 1 2 1 1 1\n"
                     "002 -20 100 0 1 1 0 0 4 2 -9999 -9999 1 -999\n")
    model, values = write_model(tmp_path / "o_outflw2001.nc", [datetime(2001, 12, 30), datetime(2001, 12, 31)])
    kwargs = dict(station_list=stations, allocation_table=alloc, map_params=params,
                  model_files=[model], output_dir=tmp_path / "output", dataset="synthetic",
                  experiment="nat", map_name="global_test", obs_product="TestGauge")
    return kwargs, values


def test_single_and_two_cell_index_order_and_text(tmp_path):
    kwargs, values = make_inputs(tmp_path)
    path = extractor.extract(**kwargs)
    expected = np.column_stack((values[:, 1, 3], values[:, 0, 0] + values[:, 0, 1]))
    with Dataset(path) as ds:
        assert ds.data_model == "NETCDF4"
        assert ds["station_id"][:].tolist() == ["002", "001"]
        assert ds["discharge"].dtype == np.dtype("f4")
        assert ds["discharge"].units == "m3/s"
        np.testing.assert_array_equal(ds["discharge"][:], expected)
        np.testing.assert_array_equal(ds["latitude"][:], [-20, 20])
        np.testing.assert_array_equal(ds["longitude"][:], [100, -100])
        np.testing.assert_array_equal(ds["ix1"][:], [4, 1])
        assert ds["ix1"].index_base == 1
        ds["ix2"].set_auto_mask(False)
        np.testing.assert_array_equal(ds["ix2"][:], [-9999, 2])
        assert ds.requested_station_count == ds.extracted_station_count == 2
        assert len(json.loads(ds.input_model_files)) == 1
    for j, ident in enumerate(("002", "001")):
        text = (path.parent / "TestGauge" / f"{ident}.txt").read_text()
        assert f"# GRDC_ID: {ident}" in text
        rows = [line.split() for line in text.splitlines() if not line.startswith("#")][1:]
        assert rows[0][0] == "2001-12-30T00:00:00"
        np.testing.assert_array_equal(np.asarray([row[1] for row in rows], dtype="f4"), expected[:, j])


@pytest.mark.parametrize("indices", ["0 1 -9999 -9999", "5 1 -9999 -9999",
                                     "1 3 -9999 -9999", "1 1 -9999 1",
                                     "1 1 2 3", "1 1 1 1", "1 1 0 0"])
def test_invalid_allocations_rejected(tmp_path, indices):
    kwargs, _ = make_inputs(tmp_path)
    alloc = kwargs["allocation_table"]
    alloc.write_text(alloc.read_text().replace("1 1 2 1 1 1", f"{indices} 1 1"))
    with pytest.raises(ValueError, match="indices|Repeated"):
        extractor.extract(**kwargs)
    assert not kwargs["output_dir"].exists()


def test_missing_station_is_reported_and_order_preserved(tmp_path):
    kwargs, _ = make_inputs(tmp_path)
    with kwargs["station_list"].open("a") as stream:
        stream.write("999,0,0\n")
    with pytest.warns(UserWarning, match="999"):
        path = extractor.extract(**kwargs)
    with Dataset(path) as ds:
        assert ds["station_id"][:].tolist() == ["002", "001"]
        assert ds.requested_station_count == 3
        assert json.loads(ds.excluded_station_ids) == ["999"]


@pytest.mark.parametrize("source", ["station", "allocation"])
def test_duplicate_ids_rejected(tmp_path, source):
    kwargs, _ = make_inputs(tmp_path)
    file = kwargs["station_list" if source == "station" else "allocation_table"]
    lines = file.read_text().splitlines()
    file.write_text("\n".join(lines + [lines[1]]) + "\n")
    with pytest.raises(ValueError, match="Duplicate station ID"):
        extractor.extract(**kwargs)


@pytest.mark.parametrize("bad_id", ["1.0", "abc", "1e3", "", "-9999", " 001"])
def test_malformed_station_ids(tmp_path, bad_id):
    kwargs, _ = make_inputs(tmp_path)
    kwargs["station_list"].write_text(f"grdc_no,latitude,longitude\n{bad_id},0,0\n")
    with pytest.raises(ValueError, match="Malformed station ID"):
        extractor.extract(**kwargs)


def test_standardized_station_csv_id_column(tmp_path):
    kwargs, _ = make_inputs(tmp_path)
    path = kwargs["station_list"]
    path.write_text(path.read_text().replace("grdc_no", "station_id"))
    extractor.extract(**kwargs)


@pytest.mark.parametrize("axis", ["lat", "lon"])
def test_wrong_grid_orientation_rejected(tmp_path, axis):
    kwargs, _ = make_inputs(tmp_path)
    with Dataset(kwargs["model_files"][0], "a") as ds:
        ds[axis][:] = ds[axis][:][::-1]
    with pytest.raises(ValueError, match="coordinates incompatible"):
        extractor.extract(**kwargs)


def test_regional_map_not_inferred(tmp_path):
    kwargs, _ = make_inputs(tmp_path)
    file = kwargs["map_params"]
    file.write_text(file.read_text().replace("-180\n", "-90\n"))
    with pytest.raises(ValueError, match="Regional grids"):
        extractor.extract(**kwargs)


def test_mapdim_mismatch(tmp_path):
    kwargs, _ = make_inputs(tmp_path)
    kwargs["map_params"].with_name("mapdim.txt").write_text("2\n2\n10\n")
    with pytest.raises(ValueError, match="mapdim"):
        extractor.extract(**kwargs)


def test_multiple_files_sorted_without_time_shift(tmp_path):
    kwargs, _ = make_inputs(tmp_path)
    second, _ = write_model(tmp_path / "o_outflw2002.nc", [datetime(2002, 1, 1), datetime(2002, 1, 2)])
    # Use interval-end metadata but do not shift those actual dates a second time.
    for path in (kwargs["model_files"][0], second):
        with Dataset(path, "a") as ds:
            ds.time_stamp_convention = "cama-end"
    kwargs["model_files"].insert(0, second)
    path = extractor.extract(**kwargs)
    with Dataset(path) as ds:
        dates = num2date(ds["time"][:], ds["time"].units, ds["time"].calendar)
        assert [date.isoformat() for date in dates] == [
            "2001-12-30T00:00:00", "2001-12-31T00:00:00",
            "2002-01-01T00:00:00", "2002-01-02T00:00:00"]
        assert ds.time_stamp_convention == "cama-end"


@pytest.mark.parametrize("dates, message", [
    ([datetime(2001, 12, 31), datetime(2002, 1, 1)], "Duplicated"),
    ([datetime(2002, 1, 2), datetime(2002, 1, 3)], "Missing"),
])
def test_duplicate_or_missing_dates_across_files(tmp_path, dates, message):
    kwargs, _ = make_inputs(tmp_path)
    second, _ = write_model(tmp_path / "second.nc", dates)
    kwargs["model_files"].append(second)
    with pytest.raises(ValueError, match=message):
        extractor.extract(**kwargs)


@pytest.mark.parametrize("times", [[0, 0], [86400, 0], [0, 172800], [0, 43200]])
def test_invalid_dates_within_file(tmp_path, times):
    kwargs, _ = make_inputs(tmp_path)
    with Dataset(kwargs["model_files"][0], "a") as ds:
        ds["time"][:] = times
    with pytest.raises(ValueError, match="timestamps"):
        extractor.extract(**kwargs)


@pytest.mark.parametrize("change", ["units", "convention", "coords", "calendar", "method"])
def test_inconsistent_model_metadata(tmp_path, change):
    kwargs, _ = make_inputs(tmp_path)
    second, _ = write_model(tmp_path / "second.nc", [datetime(2002, 1, 1)])
    with Dataset(second, "a") as ds:
        if change == "units":
            ds["outflw"].units = "m3 s-1"
        elif change == "convention":
            ds.time_stamp_convention = "cama-end"
        elif change == "coords":
            ds["lon"][0] = -134
        elif change == "calendar":
            ds["time"].calendar = "noleap"
        else:
            ds["outflw"].cell_method = "time: point"
    kwargs["model_files"].append(second)
    with pytest.raises(ValueError):
        extractor.extract(**kwargs)


def test_text_on_off_and_float32_values(tmp_path):
    kwargs, _ = make_inputs(tmp_path)
    with Dataset(kwargs["model_files"][0], "a") as ds:
        ds["outflw"][0, 1, 3] = np.float32(-0.0)
        ds["outflw"][1, 1, 3] = np.float32(-0.12345679)
    first = extractor.extract(**kwargs)
    kwargs["write_station_text"] = False
    kwargs["output_dir"] = tmp_path / "text_off"
    second = extractor.extract(**kwargs)
    assert not (second.parent / "TestGauge").exists()
    assert (first.parent / "TestGauge_station_summary.csv").read_bytes() == (second.parent / "TestGauge_station_summary.csv").read_bytes()
    with Dataset(first) as a, Dataset(second) as b:
        for name in ("discharge", "time", "station_id"):
            np.testing.assert_array_equal(a[name][:], b[name][:])
        assert np.signbit(a["discharge"][0, 0])
        assert a["discharge"][1, 0] == np.float32(-0.12345679)


def test_missing_cell_propagates_through_sum(tmp_path):
    kwargs, _ = make_inputs(tmp_path)
    with Dataset(kwargs["model_files"][0], "a") as ds:
        ds["outflw"][0, 0, 1] = np.float32(1e20)
        ds["outflw"][1, 1, 3] = np.nan
    path = extractor.extract(**kwargs)
    with Dataset(path) as ds:
        mask = np.ma.getmaskarray(ds["discharge"][:])
        np.testing.assert_array_equal(mask, [[False, True], [True, False]])
    assert "nan" in (path.parent / "TestGauge/001.txt").read_text()


def test_existing_outputs_preserved(tmp_path):
    kwargs, _ = make_inputs(tmp_path)
    first = extractor.extract(**kwargs)
    contents = first.read_bytes()
    with pytest.raises(FileExistsError):
        extractor.extract(**kwargs)
    assert first.read_bytes() == contents


def test_failure_cleans_temporary_output(tmp_path, monkeypatch):
    kwargs, _ = make_inputs(tmp_path)
    def fail(*args):
        raise OSError("synthetic read failure")
    monkeypatch.setattr(extractor, "extract_values", fail)
    with pytest.raises(OSError, match="synthetic"):
        extractor.extract(**kwargs)
    assert not kwargs["output_dir"].exists()
    assert not list(tmp_path.glob(".extract-*"))


def make_shell_batch(tmp_path, text_flag):
    kwargs, values = make_inputs(tmp_path / "inputs")
    repo = tmp_path / "copied project with spaces"
    scripts = repo / "matchup/scripts"
    scripts.mkdir(parents=True)
    shutil.copy2(REPO / "matchup/scripts/extract_discharge.py", scripts)
    models = repo / "models/synthetic"
    for experiment, offset in (("nat", 0), ("lev", 100)):
        folder = models / experiment
        folder.mkdir(parents=True)
        write_model(folder / "o_outflw2001.nc", [datetime(2001, 12, 30), datetime(2001, 12, 31)],
                    values=values + np.float32(offset))
    text = (REPO / "matchup/s11-GRDC_dummy_extract.sh").read_text()
    settings = dict(DATASET="synthetic", EXPERIMENT="nat  lev", MODEL_MAP="global_test", OBS_PRODUCT="TestGauge", PYTHON=sys.executable,
                    STATION_LIST=str(kwargs["station_list"]), ALLOCATION_TABLE=str(kwargs["allocation_table"]),
                    MODEL_MAP_PARAMS=str(kwargs["map_params"]))
    import re
    for name, value in settings.items():
        text, count = re.subn(rf"^{name}=.*$", lambda match: f'{name}="{value}"', text, count=1, flags=re.MULTILINE)
        assert count == 1
    text, count = re.subn(r"^YEARS=.*$", "YEARS=(2001)", text, count=1, flags=re.MULTILINE)
    assert count == 1
    text = re.sub(r"^MODEL_FORMAT=.*$", 'MODEL_FORMAT="netcdf"', text, count=1, flags=re.MULTILINE)
    text = re.sub(r"^WRITE_STATION_TEXT=.*$", f"WRITE_STATION_TEXT={text_flag}", text, count=1, flags=re.MULTILINE)
    wrapper = repo / "matchup/s11-GRDC_dummy_extract.sh"
    wrapper.write_text(text)
    return repo, wrapper, values


@pytest.mark.parametrize("cwd_name", ["root", "unrelated"])
@pytest.mark.parametrize("text_flag", ["true", "false"])
def test_shell_multiple_experiments_and_working_directory(tmp_path, cwd_name, text_flag):
    repo, wrapper, values = make_shell_batch(tmp_path, text_flag)
    cwd = repo if cwd_name == "root" else tmp_path
    result = subprocess.run(["bash", str(wrapper)], cwd=cwd, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    for experiment, offset in (("nat", 0), ("lev", 100)):
        output = repo / "matchup/synthetic" / experiment
        assert str(output) in result.stdout
        assert (output / "TestGauge").exists() == (text_flag == "true")
        with Dataset(output / "TestGauge_discharge.nc") as ds:
            assert ds.model_experiment == experiment
            expected = values + np.float32(offset)
            np.testing.assert_array_equal(ds["discharge"][:, 0], expected[:, 1, 3])
            np.testing.assert_array_equal(ds["discharge"][:, 1], expected[:, 0, 0] + expected[:, 0, 1])
        with (output / "TestGauge_station_summary.csv").open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        assert [row["matchup_station_id"] for row in rows] == ["002", "001"]
        assert [row["matchup_cell_count"] for row in rows] == ["1", "2"]
        assert all(row["matchup_experiment"] == experiment for row in rows)
    assert result.stdout.index("Extraction completed: nat") < result.stdout.index("Extraction completed: lev")
    assert result.stdout.rstrip().endswith("All requested extractions completed.")
    assert not (repo / "matchup/output").exists()


def test_shell_batch_stops_on_failed_experiment(tmp_path):
    repo, wrapper, _ = make_shell_batch(tmp_path, "true")
    (repo / "models/synthetic/lev/o_outflw2001.nc").unlink()
    result = subprocess.run(["bash", str(wrapper)], cwd=tmp_path, text=True, capture_output=True)
    assert result.returncode != 0
    output = repo / "matchup/synthetic"
    assert (output / "nat/TestGauge_discharge.nc").exists()
    assert (output / "nat/TestGauge_station_summary.csv").exists()
    assert not (output / "lev").exists()
    assert "All requested extractions completed." not in result.stdout


@pytest.mark.parametrize("text_flag", [True, False])
def test_station_summary_retains_all_metadata_and_missing_stations(tmp_path, text_flag):
    kwargs, _ = make_inputs(tmp_path)
    originals = [
        {"grdc_no": "002", "latitude": "-20", "longitude": "100", "river": "A, B", "note": ""},
        {"grdc_no": "999", "latitude": "0", "longitude": "0", "river": "Missing", "note": "unallocated"},
        {"grdc_no": "001", "latitude": "20", "longitude": "-100", "river": "C", "note": "two cells"},
    ]
    with kwargs["station_list"].open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(originals[0]))
        writer.writeheader()
        writer.writerows(originals)
    kwargs["write_station_text"] = text_flag
    with pytest.warns(UserWarning, match="999"):
        path = extractor.extract(**kwargs)
    with (path.parent / "TestGauge_station_summary.csv").open(newline="") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames[:5] == list(originals[0])
        rows = list(reader)
    assert len(rows) == 3
    for row, original in zip(rows, originals):
        assert {name: row[name] for name in original} == original
    assert [row["matchup_status"] for row in rows] == ["extracted", "missing_allocation", "extracted"]
    assert [row["matchup_cell_count"] for row in rows] == ["1", "0", "2"]
    assert rows[1]["matchup_exclusion_reason"] == "not_in_allocation_table"
    assert rows[1]["allocation_ix1"] == ""
    assert rows[0]["allocation_ix1"] == "4"
    assert rows[0]["allocation_ix2"] == "-9999"
    assert rows[2]["allocation_ix2"] == "2"
    assert rows[2]["allocation_ups_num"] == "2"
    assert rows[0]["matchup_n_records"] == rows[0]["matchup_n_valid"] == "2"
    assert rows[1]["matchup_n_records"] == rows[1]["matchup_n_valid"] == "0"
    assert rows[0]["matchup_start_time"] == "2001-12-30T00:00:00"
    assert (path.parent / "TestGauge").exists() == text_flag


def test_station_summary_valid_counts_with_missing_cells(tmp_path):
    kwargs, _ = make_inputs(tmp_path)
    with Dataset(kwargs["model_files"][0], "a") as ds:
        ds["outflw"][0, 0, 1] = np.float32(1e20)
    path = extractor.extract(**kwargs)
    with (path.parent / "TestGauge_station_summary.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert [row["matchup_n_valid"] for row in rows] == ["2", "1"]


def test_two_cell_sum_across_rows(tmp_path):
    kwargs, values = make_inputs(tmp_path)
    alloc = kwargs["allocation_table"]
    alloc.write_text(alloc.read_text().replace("2 1 1 1\n", "2 2 1 1\n"))
    path = extractor.extract(**kwargs)
    with Dataset(path) as ds:
        np.testing.assert_array_equal(ds["discharge"][:, 1], values[:, 0, 0] + values[:, 1, 1])
    with (path.parent / "TestGauge_station_summary.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert rows[1]["allocation_iy2"] == "2"
    assert rows[1]["matchup_cell_count"] == "2"


@pytest.mark.parametrize("experiment", ["glb_15min_nat", "glb_15min_lev"])
def test_repository_sample_outputs_are_portable(experiment):
    # GitHub/CI can verify the approved outputs without private model archives.
    output = REPO / "matchup/sample_cmf_v430" / experiment
    with (REPO / "observation/sample_discharge/GRDC_sample/stations_selected.csv").open(newline="") as stream:
        original = list(csv.DictReader(stream))
    with (output / "GRDC_sample_station_summary.csv").open(newline="") as stream:
        summary = list(csv.DictReader(stream))
    assert len(summary) == len(original) == 20
    for row, source in zip(summary, original):
        assert {name: row[name] for name in source} == source
    extracted = [row for row in summary if row["matchup_status"] == "extracted"]
    missing = [row for row in summary if row["matchup_status"] == "missing_allocation"]
    assert len(extracted) == 19 and len(missing) == 1
    assert missing[0]["grdc_no"] == "2260700"
    with Dataset(output / "GRDC_sample_discharge.nc") as ds:
        assert ds["station_id"][:].tolist() == [row["grdc_no"] for row in extracted]
        assert ds["discharge"].shape == (365, 19)
        assert ds.model_experiment == experiment
        for key in ("input_model_files", "station_list_source", "allocation_table", "map_params"):
            paths = json.loads(ds.getncattr(key)) if key == "input_model_files" else [ds.getncattr(key)]
            assert all(not Path(path).is_absolute() for path in paths)
        dates = num2date(ds["time"][:], ds["time"].units, ds["time"].calendar)
        for j, station in enumerate(extracted):
            text = (output / "GRDC_sample" / f"{station['grdc_no']}.txt").read_text()
            rows = [line.split() for line in text.splitlines() if not line.startswith("#")][1:]
            assert [row[0] for row in rows] == [date.isoformat() for date in dates]
            values = np.asarray([row[1] for row in rows], dtype="f4")
            expected = ds["discharge"][:, j]
            mask = np.ma.getmaskarray(expected)
            np.testing.assert_array_equal(np.isnan(values), mask)
            np.testing.assert_array_equal(values[~mask].view("u4"), expected.data[~mask].view("u4"))
            assert station["matchup_n_valid"] == str(int(expected.count()))


def test_shell_external_model_root_remains_supported(tmp_path):
    repo, wrapper, values = make_shell_batch(tmp_path, "false")
    external = tmp_path / "external standardized NetCDF"
    shutil.copytree(repo / "models/synthetic", external)
    text = wrapper.read_text().replace('MODEL_OUTPUT_ROOT="models/${DATASET}"',
                                       f'MODEL_OUTPUT_ROOT="{external}"', 1)
    assert text != wrapper.read_text()
    wrapper.write_text(text)
    result = subprocess.run(["bash", str(wrapper)], cwd=tmp_path, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    for experiment, offset in [("nat", 0), ("lev", 100)]:
        with Dataset(repo / "matchup/synthetic" / experiment / "TestGauge_discharge.nc") as ds:
            expected = values + np.float32(offset)
            np.testing.assert_array_equal(ds["discharge"][:, 0], expected[:, 1, 3])
            np.testing.assert_array_equal(ds["discharge"][:, 1], expected[:, 0, 0] + expected[:, 0, 1])


def output_snapshot(directory):
    return {str(path.relative_to(directory)): path.read_bytes()
            for path in directory.rglob('*') if path.is_file()}


def test_multiple_observation_products_coexist(tmp_path):
    kwargs, _ = make_inputs(tmp_path)
    first = extractor.extract(**kwargs)
    before = output_snapshot(first.parent)
    # Same list and allocation format; this tests independent product identities,
    # not a new observation parser or an additional scientific product.
    kwargs['obs_product'] = 'OtherGauge'
    second = extractor.extract(**kwargs)
    for name, contents in before.items():
        assert (first.parent / name).read_bytes() == contents
    assert second.name == 'OtherGauge_discharge.nc'
    assert (second.parent / 'OtherGauge_station_summary.csv').exists()
    assert (second.parent / 'OtherGauge/001.txt').exists()
    with Dataset(first) as a, Dataset(second) as b:
        np.testing.assert_array_equal(a['discharge'][:], b['discharge'][:])
        assert a.observation_product == 'TestGauge'
        assert b.observation_product == 'OtherGauge'
        assert b.station_summary == 'OtherGauge_station_summary.csv'
    assert not list(first.parent.glob('.extract-*'))


@pytest.mark.parametrize('bad_name', ['', '.', '..', '../escape', '/absolute', 'a/b',
                                     'a\\b', 'a b', 'a.nc', '-a', '_a', 'a\n',
                                     'a' * 101, 'CON', 'nul', 'COM1', 'LPT9', '観測'])
def test_unsafe_product_names_rejected_before_reading(tmp_path, bad_name, monkeypatch):
    kwargs, _ = make_inputs(tmp_path)
    kwargs['obs_product'] = bad_name
    def unexpected(*args):
        raise AssertionError('Product validation must precede reading input')
    monkeypatch.setattr(extractor, 'read_grid', unexpected)
    with pytest.raises(ValueError, match='product'):
        extractor.extract(**kwargs)
    assert not kwargs['output_dir'].exists()


@pytest.mark.parametrize('target', ['TestGauge_discharge.nc', 'TestGauge_station_summary.csv', 'TestGauge'])
@pytest.mark.parametrize('text_flag', [True, False])
def test_partial_product_blocks_rerun_without_touching_anything(tmp_path, target, text_flag):
    kwargs, _ = make_inputs(tmp_path)
    output = kwargs['output_dir']
    output.mkdir()
    (output / 'unrelated.txt').write_bytes(b'keep')
    if target == 'TestGauge':
        (output / target).mkdir()  # Even an empty/stale station directory blocks a rerun.
    else:
        (output / target).write_bytes(b'previous run')
    before = output_snapshot(output)
    kwargs['write_station_text'] = text_flag
    with pytest.raises(FileExistsError):
        extractor.extract(**kwargs)
    assert output_snapshot(output) == before
    assert (output / target).exists()


def test_dangling_product_symlink_is_not_replaced(tmp_path):
    kwargs, _ = make_inputs(tmp_path)
    output = kwargs['output_dir']
    output.mkdir()
    link = output / 'TestGauge_discharge.nc'
    link.symlink_to(output / 'missing-target')
    with pytest.raises(FileExistsError):
        extractor.extract(**kwargs)
    assert link.is_symlink() and not link.exists()


@pytest.mark.parametrize('failure', ['text', 'summary', 'netcdf'])
def test_publish_failure_rolls_back_only_this_product(tmp_path, monkeypatch, failure):
    kwargs, _ = make_inputs(tmp_path)
    extractor.extract(**kwargs)
    before = output_snapshot(kwargs['output_dir'])
    kwargs['obs_product'] = 'OtherGauge'
    original_link = extractor.os.link
    def fail(source, target):
        target = Path(target)
        selected = ((failure == 'text' and target.suffix == '.txt')
                    or (failure == 'summary' and target.suffix == '.csv')
                    or (failure == 'netcdf' and target.suffix == '.nc'))
        if selected:
            raise OSError('synthetic publication failure')
        return original_link(source, target)
    monkeypatch.setattr(extractor.os, 'link', fail)
    with pytest.raises(OSError, match='publication'):
        extractor.extract(**kwargs)
    assert output_snapshot(kwargs['output_dir']) == before
    assert not (kwargs['output_dir'] / 'OtherGauge').exists()
    assert not list(kwargs['output_dir'].glob('.extract-*'))


def test_publication_collision_does_not_overwrite_competing_file(tmp_path, monkeypatch):
    kwargs, _ = make_inputs(tmp_path)
    original_link = extractor.os.link
    def compete(source, target):
        if Path(target).suffix == '.nc':
            Path(target).write_bytes(b'competing writer')
        return original_link(source, target)
    monkeypatch.setattr(extractor.os, 'link', compete)
    with pytest.raises(FileExistsError):
        extractor.extract(**kwargs)
    assert output_snapshot(kwargs['output_dir']) == {'TestGauge_discharge.nc': b'competing writer'}
    assert not (kwargs['output_dir'] / 'TestGauge').exists()
    assert not list(kwargs['output_dir'].glob('.extract-*'))


def test_same_product_concurrent_writer_is_rejected(tmp_path, monkeypatch):
    kwargs, _ = make_inputs(tmp_path)
    original = extractor.extract_values
    attempted = []
    def nested(*args):
        with pytest.raises(FileExistsError):
            extractor.extract(**kwargs)
        attempted.append(True)
        return original(*args)
    monkeypatch.setattr(extractor, 'extract_values', nested)
    assert extractor.extract(**kwargs).exists()
    assert attempted
    assert not list(kwargs['output_dir'].glob('.extract-*'))


def test_reader_failure_preserves_other_product(tmp_path, monkeypatch):
    kwargs, _ = make_inputs(tmp_path)
    extractor.extract(**kwargs)
    before = output_snapshot(kwargs['output_dir'])
    kwargs['obs_product'] = 'OtherGauge'
    def fail(*args):
        raise OSError('synthetic reader failure')
    monkeypatch.setattr(extractor, 'extract_values', fail)
    with pytest.raises(OSError, match='reader'):
        extractor.extract(**kwargs)
    assert output_snapshot(kwargs['output_dir']) == before
    assert not list(kwargs['output_dir'].glob('.extract-*'))


@pytest.mark.parametrize('absolute', [True, False])
def test_shell_explicit_output_root_and_multiple_years(tmp_path, absolute):
    repo, wrapper, _ = make_shell_batch(tmp_path, 'true')
    output_root = tmp_path / 'external station products' if absolute else Path('custom station products')
    text = wrapper.read_text().replace('MATCHUP_OUTPUT_ROOT="matchup/${DATASET}"',
                                       f'MATCHUP_OUTPUT_ROOT="{output_root}"', 1)
    assert text != wrapper.read_text()
    wrapper.write_text(text.replace('YEARS=(2001)', 'YEARS=(2001 2002)', 1))
    for experiment in ('nat', 'lev'):
        write_model(repo / 'models/synthetic' / experiment / 'o_outflw2002.nc',
                    [datetime(2002, 1, 1), datetime(2002, 1, 2)])
    result = subprocess.run(['bash', str(wrapper)], cwd=tmp_path, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    expected_root = output_root if absolute else repo / output_root
    for experiment in ('nat', 'lev'):
        with Dataset(expected_root / experiment / 'TestGauge_discharge.nc') as ds:
            assert ds['discharge'].shape == (4, 2)
            dates = num2date(ds['time'][:], ds['time'].units, ds['time'].calendar)
            assert dates[-1].isoformat() == '2002-01-02T00:00:00'
    assert not (repo / 'matchup/synthetic').exists()


def test_cli_requires_explicit_observation_product(tmp_path, capsys):
    kwargs, _ = make_inputs(tmp_path)
    args = []
    for name in ('station_list', 'allocation_table', 'map_params', 'output_dir', 'dataset', 'experiment', 'map_name'):
        args.extend(['--' + name.replace('_', '-'), str(kwargs[name])])
    args.extend(['--model-files', str(kwargs['model_files'][0])])
    with pytest.raises(SystemExit) as exc:
        extractor.main(args)
    assert exc.value.code == 2
    assert '--obs-product' in capsys.readouterr().err
    assert not kwargs['output_dir'].exists()


def test_sample_migration_preserves_all_original_bytes():
    manifest = json.loads((REPO / 'tests/fixtures/matchup_sample_migration.json').read_text())
    assert len(manifest) == 42
    for item in manifest:
        path = REPO / item['new_path']
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item['sha256']
        assert not (REPO / item['old_path']).exists()
    for experiment in ('glb_15min_nat', 'glb_15min_lev'):
        with Dataset(REPO / 'matchup/sample_cmf_v430' / experiment / 'GRDC_sample_discharge.nc') as ds:
            # Folder label changed; original extraction provenance was not rewritten.
            assert ds.model_dataset == 'sample_cmf_v430_1yr'
            assert ds.station_summary == 'station_summary.csv'


@pytest.mark.parametrize('path,ignored', [
    ('matchup/sample_cmf_v430/glb_15min_nat/GRDC_sample_discharge.nc', False),
    ('matchup/sample_cmf_v430/glb_15min_nat/GRDC_sample_station_summary.csv', False),
    ('matchup/sample_cmf_v430/glb_15min_nat/GRDC_sample/1147010.txt', False),
    ('matchup/production_cmf/glb_15min_nat/Product_discharge.nc', True),
    ('matchup/production_cmf/glb_15min_nat/Product_station_summary.csv', True),
    ('matchup/sample_cmf_v430/glb_15min_nat/.extract-TestGauge.lock/owner', True),
    ('models/sample_cmf_v430/glb_15min_nat/o_outflw2001.nc', True),
    ('models/sample_cmf_v430_bin/glb_15min_nat/outflw2001.bin', True),
    ('observation/sample_discharge/GRDC_sample/processed/discharge.nc', False),
    ('map/glb_15min/nextxy.bin', False),
])
def test_git_policy_for_extracted_products(tmp_path, path, ignored):
    # Isolated Git repository: test committed samples even after future commits,
    # independently of a user's global exclusions and current index contents.
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True)
    shutil.copy2(REPO / '.gitignore', tmp_path / '.gitignore')
    result = subprocess.run(['git', '-c', 'core.excludesFile=/dev/null', 'check-ignore',
                             '--no-index', '-q', path], cwd=tmp_path)
    assert result.returncode == (0 if ignored else 1)


def test_archive_one_product_then_rerun_without_stale_text(tmp_path):
    kwargs, _ = make_inputs(tmp_path)
    first = extractor.extract(**kwargs)
    first_bytes = output_snapshot(first.parent)
    kwargs['obs_product'] = 'OtherGauge'
    extractor.extract(**kwargs)
    other_before = {name: data for name, data in output_snapshot(first.parent).items()
                    if name.startswith('OtherGauge')}
    archive = tmp_path / 'archived product'
    archive.mkdir()
    for path in extractor.product_paths(first.parent, 'TestGauge'):
        shutil.move(str(path), archive / path.name)
    assert output_snapshot(archive) == first_bytes
    kwargs.update(obs_product='TestGauge', write_station_text=False)
    rerun = extractor.extract(**kwargs)
    assert not (rerun.parent / 'TestGauge').exists()
    with Dataset(archive / first.name) as a, Dataset(rerun) as b:
        np.testing.assert_array_equal(a['discharge'][:], b['discharge'][:])
    for name, data in other_before.items():
        assert (rerun.parent / name).read_bytes() == data
    assert output_snapshot(archive) == first_bytes


def test_netcdf_full_plane_matches_previous_rowwise_extraction(tmp_path):
    kwargs, _ = make_inputs(tmp_path)
    model_path = kwargs["model_files"][0]
    dates = [datetime(2001, 12, day) for day in (29, 30, 31)]
    values = np.asarray([
        [[1.25, 2.5, 3, 4], [5, 6, 7, 8]],
        [[1e20, 2.5, 3, 4], [5, 6, 7, np.nan]],
        [[1.0, 2.0, 3, 4], [5, 6, 7, np.inf]],
    ], dtype="f4")
    model_path.unlink()
    write_model(model_path, dates, values)

    grid = extractor.read_grid(kwargs["map_params"])
    stations = extractor.read_stations(kwargs["station_list"])
    allocations, _ = extractor.select_allocations(kwargs["allocation_table"], stations, grid)
    model_file = extractor.plan_models([model_path], grid, "outflw")[0]
    chunks = list(extractor.extract_values(model_file, allocations))
    actual = np.ma.concatenate([block for _, block in chunks], axis=0)

    # Reference the former row-wise NetCDF reads, including NetCDF fill masks
    # and explicit masking of NaN/Inf before the existing two-cell sum.
    unique, primary, second, secondary = extractor.cell_plan(allocations, grid.nx)
    groups = [(np.flatnonzero(unique // grid.nx == y), int(y))
              for y in np.unique(unique // grid.nx)]
    expected_rows = []
    with Dataset(model_path) as ds:
        variable = ds["outflw"]
        for t in range(len(model_file.seconds)):
            cells = np.ma.masked_all(len(unique), dtype="f4")
            for positions, y in groups:
                cells[positions] = np.ma.masked_invalid(
                    variable[t, y, unique[positions] % grid.nx]
                )
            expected_rows.append(extractor.sum_cells(cells, primary, second, secondary))
    expected = np.ma.stack(expected_rows)

    np.testing.assert_array_equal(np.ma.getmaskarray(actual), np.ma.getmaskarray(expected))
    np.testing.assert_array_equal(actual.filled(-999), expected.filled(-999))
    assert actual.dtype == np.dtype("f4")
    assert actual[0, 1] == np.float32(3.75)  # primary + secondary cell
    assert np.ma.is_masked(actual[1, 1])  # fill-value propagation through two-cell sum
    assert np.ma.is_masked(actual[1, 0]) and np.ma.is_masked(actual[2, 0])  # NaN and Inf
