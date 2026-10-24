"""One results table feeds CSV and NetCDF; product-specific no-replace publishing."""
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import csv
import json
import os
import re
import shutil
import tempfile

import numpy as np
from netCDF4 import Dataset

if __package__:
    from .align_timeseries import METADATA_NAMES
    from .metric_functions import METRIC_DEFINITIONS, VALUE_NAMES, valid_discharge
else:
    from align_timeseries import METADATA_NAMES
    from metric_functions import METRIC_DEFINITIONS, VALUE_NAMES, valid_discharge

COUNT_NAMES = ("n_expected", "n_valid_obs", "n_valid_sim", "n_valid_pairs", "n_invalid_obs", "n_invalid_sim")
RATE_NAMES = ("missing_rate_obs", "missing_rate_sim", "missing_rate_pairs")
COLUMNS = ("station_id", *METADATA_NAMES, "observation_metadata", "start_date", "end_date",
           *COUNT_NAMES, *RATE_NAMES, *VALUE_NAMES, "status", "reason")
TEXT_NAMES = {"station_id", "station_name", "river_name", "country", "observation_metadata",
              "start_date", "end_date", "status", "reason"}


def validate_product(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}", name):
        raise ValueError("OBS_PRODUCT must be a safe 1-100 character ASCII filename component")
    if name.upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                       *(f"LPT{i}" for i in range(1, 10))}:
        raise ValueError("OBS_PRODUCT is a reserved device name")


def output_paths(directory, product):
    directory = Path(directory)
    stem = f"{product}_daily"
    return (directory / f"{stem}_metrics.csv", directory / f"{stem}_metrics.nc",
            directory / f"{stem}_matched.nc")


def check_absent(directory, product):
    for path in output_paths(directory, product):
        if path.exists() or path.is_symlink():
            raise FileExistsError(f"Existing daily product output; archive its CSV, metrics NetCDF and matched NetCDF before rerunning: {path}")


def check_replaceable(directory, product):
    for target in output_paths(directory, product):
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise ValueError(f"Unsafe metrics output target: {target}")


def publish_product(work, directory, product, overwrite):
    if not overwrite:
        check_absent(directory, product)
        return publish_new(work, directory, product)
    check_replaceable(directory, product)
    backup = Path(tempfile.mkdtemp(prefix=f".metrics-{product}-daily-backup-", dir=directory))
    saved = []
    try:
        for target in output_paths(directory, product):
            if target.exists():
                target.rename(backup / target.name)
                saved.append(target)
        publish_new(work, directory, product)
    except BaseException:
        try:
            for target in saved:
                if target.exists() or target.is_symlink():
                    raise FileExistsError(f"Recovery destination appeared: {target}")
                (backup / target.name).rename(target)
        except OSError as recovery_error:
            raise RuntimeError(f"Recovery needs inspection; originals retained at {backup}") from recovery_error
        shutil.rmtree(backup)
        raise
    else:
        shutil.rmtree(backup)


def publish_new(work, directory, product):
    sources = output_paths(work, product)
    published = []
    try:
        for source in (sources[0], sources[2], sources[1]):
            if source.exists():
                target = directory / source.name
                os.link(source, target)
                published.append((source, target))
    except BaseException:
        for source, target in reversed(published):
            try:
                if os.path.samestat(source.stat(), target.stat(follow_symlinks=False)):
                    target.unlink()
            except FileNotFoundError:
                pass
        raise


@contextmanager
def staged_product(directory, product, overwrite=False):
    """Lock, stage, then hard-link without overwrite; metrics NetCDF goes last."""
    directory = Path(directory)
    check = check_replaceable if overwrite else check_absent
    check(directory, product)
    created_directory = not directory.exists()
    directory.mkdir(parents=True, exist_ok=True)
    lock = directory / f".metrics-{product}-daily.lock"
    lock.mkdir()
    try:
        check(directory, product)
        with tempfile.TemporaryDirectory(prefix=f".metrics-{product}-daily-", dir=directory) as temporary:
            work = Path(temporary)
            yield work
            check(directory, product)
            publish_product(work, directory, product, overwrite)

    finally:
        lock.rmdir()
        if created_directory:
            try:
                directory.rmdir()
            except OSError:
                pass


def variable_units(name):
    if name == "latitude":
        return "degrees_north"
    if name == "longitude":
        return "degrees_east"
    if name == "area_km2":
        return "km2"
    return "m3 s-1" if name in ("mean_obs", "mean_sim", "bias", "rmse") else "1"


def annotate(ds, provenance):
    for name, value in provenance.items():
        ds.setncattr(name, value)
    ds.schema_version = "daily-discharge-metrics-0.1"
    ds.Conventions = "CF-1.10"
    ds.history = f"{datetime.now(timezone.utc).isoformat()}: daily discharge evaluation; no station filtering"


def write_station_columns(ds, rows, columns):
    ds.createDimension("station", len(rows))
    for name in columns:
        values = [row[name] for row in rows]
        if name in TEXT_NAMES:
            variable = ds.createVariable(name, str, ("station",))
            variable[:] = np.asarray(values, dtype=object)
        elif name in COUNT_NAMES:
            variable = ds.createVariable(name, "i8", ("station",))
            variable[:] = values
            variable.units = "1"
        else:
            variable = ds.createVariable(name, "f8", ("station",), fill_value=np.nan)
            variable[:] = values
            variable.units = variable_units(name)
        variable.long_name = name.replace("_", " ")
        if name in METRIC_DEFINITIONS:
            variable.definition = METRIC_DEFINITIONS[name]
        elif name in VALUE_NAMES:
            variable.definition = "Mean over the jointly valid observation/simulation days"
        elif name in RATE_NAMES:
            variable.definition = f"1 - n_valid_{name.removeprefix('missing_rate_')} / n_expected"
        elif name in ("n_invalid_obs", "n_invalid_sim"):
            variable.definition = "Finite unmasked input values below zero or above 1e9 within the evaluation period"
    ds["station_id"].long_name = "Exact source observation station identifier"


def write_outputs(directory, product, rows, aligned, provenance, write_matched=False, overwrite=False):
    """Every persisted number comes from rows or the same aligned arrays."""
    with staged_product(directory, product, overwrite) as work:
        csv_path, nc_path, matched_path = output_paths(work, product)
        with csv_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        with Dataset(nc_path, "w", format="NETCDF4") as ds:
            annotate(ds, provenance)
            ds.metric_order = json.dumps(list(METRIC_DEFINITIONS))
            ds.table_columns = json.dumps(list(COLUMNS))
            write_station_columns(ds, rows, COLUMNS)
        if write_matched:
            with Dataset(matched_path, "w", format="NETCDF4") as ds:
                annotate(ds, provenance)
                ds.featureType = "timeSeries"
                write_station_columns(ds, rows, ("station_id", *METADATA_NAMES, "observation_metadata"))
                ds["station_id"].cf_role = "timeseries_id"
                ds.createDimension("time", len(aligned.dates))
                time = ds.createVariable("time", "i4", ("time",))
                time.units, time.calendar = "days since 1970-01-01 00:00:00", "proleptic_gregorian"
                time.standard_name = "time"
                time.long_name = "Physical daily evaluation date (no observation timezone assumed)"
                time[:] = (aligned.dates - np.datetime64("1970-01-01", "D")).astype("i8")
                valid_obs, valid_sim = valid_discharge(aligned.observation), valid_discharge(aligned.simulation)
                for name, values, valid in (("observation_discharge", aligned.observation, valid_obs),
                                            ("simulation_discharge", aligned.simulation, valid_sim)):
                    variable = ds.createVariable(name, "f8", ("time", "station"), fill_value=np.nan,
                                                 zlib=True, complevel=4)
                    variable.units, variable.long_name = "m3 s-1", name.replace("_", " ")
                    variable[:] = np.where(valid, values, np.nan)
                for name, values in (("valid_obs", valid_obs), ("valid_sim", valid_sim),
                                     ("valid_pair", valid_obs & valid_sim)):
                    flag = ds.createVariable(name, "u1", ("time", "station"), zlib=True, complevel=4)
                    flag.flag_values = np.asarray([0, 1], dtype="u1")
                    flag.flag_meanings = "invalid valid"
                    flag[:] = values.astype("u1")
                present = ds.createVariable("model_station_present", "u1", ("station",))
                present.flag_values = np.asarray([0, 1], dtype="u1")
                present.flag_meanings = "absent present"
                present[:] = aligned.model_station_present.astype("u1")
    return output_paths(directory, product)
