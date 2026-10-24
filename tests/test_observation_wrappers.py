"""Exercise path portability with synthetic observations only."""
import os
import re
import shutil
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from scripts.convert import convert_grdc

REPO = Path(__file__).resolve().parents[1]
OBSERVATION = REPO / "observation"


def write_synthetic_station(path, station_id="0001"):
    path.write_text(
        f"# GRDC-No.: {station_id}\n"
        "# River: SYNTHETIC\n# Station: TEST\n"
        "# Latitude (DD): 35.5\n# Longitude (DD): 139.5\n"
        "# Catchment area (km2): 12345\n"
        "YYYY-MM-DD;hh:mm; Value\n"
        "1999-12-31;--:--; 100\n"
        "2000-01-01;--:--; 0\n"
        "2000-02-29;--:--; -999.000\n"
        "2000-03-01;--:--; -1.5\n"
        "2001-01-01;--:--; 200\n",
        encoding="latin-1",
    )


@pytest.mark.parametrize("calling_directory", ["root", "observation", "unrelated"])
def test_converter_wrapper_is_independent_of_cwd(tmp_path, calling_directory):
    raw = tmp_path / "synthetic raw"
    raw.mkdir()
    write_synthetic_station(raw / "0001_Q_Day.Cmd.txt")
    output = tmp_path / "wrapper output"
    expected = tmp_path / "direct output"
    cwd = {"root": REPO, "observation": OBSERVATION, "unrelated": tmp_path}[calling_directory]
    # Edit a temporary human-facing wrapper, as researchers do; no env overrides.
    copied = tmp_path / "copied observation"
    shutil.copytree(OBSERVATION / "scripts", copied / "scripts")
    selection = tmp_path / "requested.csv"
    selection.write_text("station_id\n0001\n")
    text = (OBSERVATION / "s11-GRDC_dummy_convert.sh").read_text()
    settings = dict(PYTHON=sys.executable, ENGINE="scipy", PRODUCT_VERSION="synthetic",
                    INP_DIR=str(raw), OUT_DIR=str(output), STATION_LIST=str(selection))
    for key, value in settings.items():
        text, count = re.subn(rf"^{key}=.*$", lambda _: f'{key}="{value}"', text, count=1, flags=re.MULTILINE)
        assert count == 1
    wrapper = copied / "s11-GRDC_dummy_convert.sh"
    wrapper.write_text(text)
    convert_grdc(raw, expected, engine="scipy", product_version="synthetic", station_list=selection)
    subprocess.run(["bash", str(wrapper)], cwd=cwd, check=True, capture_output=True, text=True)
    for name in ["stations.csv", "metadata.yaml"]:
        assert (output / name).read_bytes() == (expected / name).read_bytes()
    with xr.open_dataset(output / "discharge.nc", engine="scipy") as actual, xr.open_dataset(expected / "discharge.nc", engine="scipy") as reference:
        actual.attrs.pop("created_at")
        reference.attrs.pop("created_at")
        xr.testing.assert_identical(actual, reference)
        assert actual.discharge.dtype == np.dtype("float32")
        for key in ["dtype", "_FillValue"]:
            assert actual.discharge.encoding[key] == reference.discharge.encoding[key]


@pytest.mark.parametrize("calling_directory", ["root", "observation", "unrelated"])
def test_map_wrapper_is_independent_of_cwd(tmp_path, calling_directory):
    pytest.importorskip("cartopy")
    raw = tmp_path / "synthetic raw"
    raw.mkdir()
    write_synthetic_station(raw / "0001_Q_Day.Cmd.txt")
    processed = tmp_path / "processed observations"
    convert_grdc(raw, processed, engine="scipy")
    png = tmp_path / "figure output" / "map.png"
    cwd = {"root": REPO, "observation": OBSERVATION, "unrelated": tmp_path}[calling_directory]
    # Edit a temporary readable wrapper, preserving the real source and data.
    copied = tmp_path / "copied observation"
    copied.mkdir()
    (copied / "scripts").symlink_to(OBSERVATION / "scripts", target_is_directory=True)
    text = (OBSERVATION / "s13-GRDC_dummy_show_map.sh").read_text()
    settings = dict(PYTHON=sys.executable, START_YEAR="2000", END_YEAR="2000",
                    INPUT_DIR=str(processed), OUTPUT_PNG=str(png),
                    MAP_PROJECTION="platecarree")
    for key, value in settings.items():
        text, count = re.subn(rf"^{key}=.*$", lambda _: f'{key}="{value}"', text, count=1, flags=re.MULTILINE)
        assert count == 1
    wrapper = copied / "s13-GRDC_dummy_show_map.sh"
    wrapper.write_text(text)
    env = dict(os.environ, MPLCONFIGDIR=str(tmp_path / "matplotlib cache"))
    subprocess.run(["bash", str(wrapper)], cwd=cwd, env=env, check=True, capture_output=True, text=True)
    assert png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    stats = pd.read_csv(png.with_name("map_statistics.csv"), dtype={"station_id": str})
    assert stats.station_id.tolist() == ["0001"]
    row = stats.iloc[0]
    assert row.n_valid_days == 2  # zero and -1.5; sentinel and out-of-period values excluded
    assert row.available_years == pytest.approx(2 / 365.2425)
    assert row.first_valid_year == 2000
    assert row.last_valid_year == pytest.approx(2000 + 60 / 366)
    assert row.mean_discharge_m3s == -0.75


def test_relocated_sample_helper_from_unrelated_cwd(tmp_path):
    sample = OBSERVATION / "sample_discharge" / "GRDC_sample"
    ids = (sample / "grdc_ids.txt").read_text().split()
    source = tmp_path / "synthetic source"
    target = tmp_path / "synthetic target"
    source.mkdir()
    for sid in ids:
        write_synthetic_station(source / f"{sid}_Q_Day.Cmd.txt", sid)
    before = {p.name: p.read_bytes() for p in source.iterdir()}
    subprocess.run([sys.executable, str(sample / "copy_grdc_sample.py"), str(source), str(target)], cwd=tmp_path, check=True, capture_output=True, text=True)
    assert {p.name: p.read_bytes() for p in target.iterdir()} == before
    assert {p.name: p.read_bytes() for p in source.iterdir()} == before
