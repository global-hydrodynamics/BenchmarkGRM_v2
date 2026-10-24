#!/usr/bin/env python3
"""Step 1: extract simulated discharge using an existing GRDC allocation table."""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time
import warnings

import numpy as np
from netCDF4 import Dataset, date2num, num2date

ALLOCATION_COLUMNS = (
    "ID lat lon err area_GRDC area_CaMa diff ups_num ix1 iy1 ix2 iy2 area1 area2"
).split()
INDEX_NAMES = ("ix1", "iy1", "ix2", "iy2")
EPOCH = "seconds since 1970-01-01 00:00:00"
SUMMARY_COLUMNS = [
    "matchup_station_id", "matchup_status", "matchup_exclusion_reason",
    "matchup_cell_count", "matchup_dataset", "matchup_experiment", "matchup_map",
    "matchup_variable", "matchup_units", "matchup_n_records", "matchup_n_valid",
    "matchup_start_time", "matchup_end_time",
]
ALLOCATION_SUMMARY_COLUMNS = [f"allocation_{name}" for name in ALLOCATION_COLUMNS]


def provenance_path(path: Path) -> str:
    """Use portable repository-relative source paths for shareable sample outputs."""
    resolved = path.resolve()
    repo = Path(__file__).resolve().parents[2]
    try:
        return str(resolved.relative_to(repo))
    except ValueError:
        return str(resolved)


def station_id(value: str) -> str:
    """Keep original digits, including leading zeros; never round numeric IDs."""
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+", value):
        raise ValueError(f"Malformed station ID: {value!r}; expected digits only")
    return value


@dataclass(frozen=True)
class Station:
    id: str
    latitude: float
    longitude: float
    metadata: dict[str, str]


@dataclass(frozen=True)
class Allocation:
    station: Station
    ix1: int
    iy1: int
    ix2: int
    iy2: int
    metadata: dict[str, str]

    @property
    def has_second(self):
        return self.ix2 != -9999


@dataclass(frozen=True)
class Grid:
    nx: int
    ny: int
    resolution: float
    west: float
    east: float
    south: float
    north: float

    @property
    def latitudes(self):
        return (self.north - (np.arange(self.ny) + 0.5) * self.resolution).astype("f4")

    @property
    def longitudes(self):
        return (self.west + (np.arange(self.nx) + 0.5) * self.resolution).astype("f4")


def read_grid(params: Path) -> Grid:
    """Read CaMa map metadata; require the verified global allocation domain."""
    for path in (params, params.with_name("mapdim.txt")):
        if not path.is_file():
            raise FileNotFoundError(f"Missing model map resource (MODEL_MAP_DIR): {path}")
    values = [line.split("!!", 1)[0].strip() for line in params.read_text().splitlines()]
    values = [value for value in values if value]
    if len(values) != 8:
        raise ValueError("params.txt must contain nx, ny, layers, resolution, west, east, south, north")
    nx, ny, layers = (int(value) for value in values[:3])
    grid = Grid(nx, ny, *(float(value) for value in values[3:]))
    if min(nx, ny, layers) < 1 or not np.isfinite(list(grid.__dict__.values())).all() or grid.resolution <= 0:
        raise ValueError("Invalid map dimensions or resolution")
    if (grid.west, grid.east, grid.south, grid.north) != (-180., 180., -90., 90.):
        raise ValueError("Regional grids are not supported: allocation indices require the verified global domain")
    if not np.allclose([nx * grid.resolution, ny * grid.resolution], [360, 180], rtol=0, atol=1e-8):
        raise ValueError("Map dimensions and resolution disagree with global extent")
    dimfile = params.with_name("mapdim.txt")
    dims = [int(line.split("!!", 1)[0]) for line in dimfile.read_text().splitlines() if line.strip()]
    if dims != [nx, ny, layers]:
        raise ValueError("mapdim.txt disagrees with params.txt")
    return grid


def read_stations(path: Path) -> list[Station]:
    """Read s12 standardized station metadata, retaining source order and all fields.

    Legacy CSV column orders/IDs remain accepted by the explicit CLI. The
    wrappers default to processed/stations.csv. Allocation indices and areas
    always come from the separate allocation table, never from this metadata.
    """
    with path.open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames or []
        if len(columns) != len(set(columns)):
            raise ValueError("Duplicate station-list columns")
        if set(columns) & set(SUMMARY_COLUMNS + ALLOCATION_SUMMARY_COLUMNS):
            raise ValueError("Station-list columns conflict with reserved summary columns")
        ids = [name for name in ("grdc_no", "station_id") if name in columns]
        if len(ids) != 1 or not {"latitude", "longitude"} <= set(columns):
            raise ValueError("Station CSV requires exactly one of grdc_no/station_id, latitude, longitude")
        stations, seen = [], set()
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Malformed station CSV row at line {reader.line_num}")
            ident = station_id(row[ids[0]])
            if ident in seen:
                raise ValueError(f"Duplicate station ID in station list: {ident}")
            seen.add(ident)
            lat = float(row["latitude"]) if row["latitude"].strip() else np.nan
            lon = float(row["longitude"]) if row["longitude"].strip() else np.nan
            if (np.isinf([lat, lon]).any() or (np.isfinite(lat) and not -90 <= lat <= 90)
                    or (np.isfinite(lon) and not -180 <= lon <= 180)):
                raise ValueError(f"Invalid observed station coordinates: {ident}")
            if np.isnan([lat, lon]).any():
                warnings.warn(f"Missing observation coordinates for {ident}; retained as missing; "
                              "grid extraction uses allocation indices only", stacklevel=2)
            stations.append(Station(ident, lat, lon, dict(row)))
    if not stations:
        raise ValueError("Station list is empty")
    return stations


def select_allocations(path: Path, stations: list[Station], grid: Grid):
    with path.open(encoding="utf-8-sig") as stream:
        if stream.readline().split() != ALLOCATION_COLUMNS:
            raise ValueError("Unexpected allocation header; expected the legacy 14-column GRDC table")
        table = {}
        for line_no, line in enumerate(stream, 2):
            if not line.strip():
                continue
            fields = line.split()
            if len(fields) != len(ALLOCATION_COLUMNS):
                raise ValueError(f"Malformed allocation row at line {line_no}")
            ident = station_id(fields[0])
            if ident in table:
                raise ValueError(f"Duplicate station ID in allocation table: {ident}")
            try:
                table[ident] = (tuple(int(token) for token in fields[8:12]),
                                dict(zip(ALLOCATION_COLUMNS, fields)))
            except ValueError as exc:
                raise ValueError(f"Noninteger allocation indices at line {line_no}") from exc
    selected, missing = [], []
    for station in stations:
        if station.id not in table:
            missing.append(station.id)
            continue
        indices, metadata = table[station.id]
        ix1, iy1, ix2, iy2 = indices
        if not (1 <= ix1 <= grid.nx and 1 <= iy1 <= grid.ny):
            raise ValueError(f"Invalid primary allocation indices for {station.id}: {(ix1, iy1)}")
        if (ix2, iy2) != (-9999, -9999):
            if not (1 <= ix2 <= grid.nx and 1 <= iy2 <= grid.ny):
                raise ValueError(f"Invalid secondary allocation indices for {station.id}: {(ix2, iy2)}")
            if (ix1, iy1) == (ix2, iy2):
                raise ValueError(f"Repeated primary/secondary cell for {station.id}")
        selected.append(Allocation(station, ix1, iy1, ix2, iy2, metadata))
    if missing:
        warnings.warn(f"Stations absent from allocation table (excluded): {', '.join(missing)}", stacklevel=2)
    if not selected:
        raise ValueError("No requested stations have allocations")
    return selected, missing


@dataclass
class ModelFile:
    path: Path
    seconds: np.ndarray
    dates: np.ndarray
    time_units: str
    calendar: str
    metadata: dict
    records: object = None
    ctl: object = None
    dtype: object = None
    var_index: int = 0
    reader: object = None
    timings: object = None


def inspect_model(path: Path, grid: Grid, variable: str) -> ModelFile:
    with Dataset(path) as ds:
        if not {variable, "lat", "lon", "time"} <= set(ds.variables):
            raise ValueError(f"Missing required model variables: {path}")
        for name, expected, units in (("lat", grid.latitudes, "degrees_north"),
                                      ("lon", grid.longitudes, "degrees_east")):
            coord = ds[name]
            if (coord.dimensions != (name,) or np.ma.getmaskarray(coord[:]).any()
                    or not np.array_equal(coord[:], expected) or getattr(coord, "units", None) != units):
                raise ValueError(f"{name} coordinates incompatible with allocation grid: {path}")
        v = ds[variable]
        if v.dimensions != ("time", "lat", "lon") or v.dtype != np.dtype("f4"):
            raise ValueError(f"Expected float32 {variable}(time, lat, lon): {path}")
        if v.shape[1:] != (grid.ny, grid.nx) or any(name in v.ncattrs() for name in ("scale_factor", "add_offset")):
            raise ValueError(f"Unsupported packed data or model dimensions: {path}")
        metadata = {name: getattr(v, name, None) for name in ("units", "long_name", "cell_method", "_FillValue")}
        metadata["time_stamp_convention"] = getattr(ds, "time_stamp_convention", "not_provided")
        if metadata["units"] != "m3/s" or metadata["cell_method"] != "time: mean":
            raise ValueError(f"Expected outflw units m3/s and cell_method time: mean: {path}")
        if metadata["time_stamp_convention"] not in ("ctl", "cama-end", "not_provided"):
            raise ValueError(f"Unsupported time convention: {path}")
        if getattr(ds, "latitude_order", "north_to_south") != "north_to_south":
            raise ValueError(f"Inconsistent latitude_order metadata: {path}")
        t = ds["time"]
        raw = t[:]
        if t.dimensions != ("time",) or raw.size == 0 or np.ma.getmaskarray(raw).any() or not np.isfinite(raw).all():
            raise ValueError(f"Invalid or missing time coordinate: {path}")
        units, calendar = getattr(t, "units", ""), getattr(t, "calendar", "")
        if calendar != "proleptic_gregorian":
            raise ValueError(f"Expected standardized proleptic_gregorian calendar: {path}")
        dates = num2date(raw, units, calendar)
        seconds = np.asarray(date2num(dates, EPOCH, calendar), dtype="f8")
        return ModelFile(path, seconds, dates, units, calendar, metadata)


def plan_models(paths: list[Path], grid: Grid, variable: str):
    if not paths or len({path.resolve() for path in paths}) != len(paths):
        raise ValueError("Supply at least one model file without duplicate paths")
    files = [inspect_model(path, grid, variable) for path in paths]
    files.sort(key=lambda file: file.seconds[0])
    first = files[0]
    for file in files[1:]:
        if file.calendar != first.calendar or file.metadata != first.metadata:
            raise ValueError(f"Inconsistent model variable metadata or timestamp convention: {file.path}")
    validate_daily_files(files)
    return files


def validate_daily_files(files):
    previous = None
    for file in files:
        differences = np.diff(file.seconds)
        if np.any(differences <= 0) or previous is not None and file.seconds[0] <= previous:
            raise ValueError("Duplicated or nonchronological model timestamps")
        if np.any(differences != 86400) or previous is not None and file.seconds[0] - previous != 86400:
            raise ValueError("Missing or inconsistent daily model timestamps (expected 86400-second spacing)")
        previous = file.seconds[-1]


def validate_years(tokens):
    """Sort explicit years/ranges and reject duplicates, empty or discontinuous sets."""
    years = []
    for token in tokens:
        text = str(token)
        if not re.fullmatch(r"[0-9]{4}(?:-[0-9]{4})?", text):
            raise ValueError(f"Invalid simulation year or range: {text}")
        parts = text.split('-')
        first, last = int(parts[0]), int(parts[-1])
        if not 1 <= first <= last <= 9998:
            raise ValueError(f"Invalid simulation year range: {text}")
        years.extend(range(first, last + 1))
    if not years:
        raise ValueError("At least one simulation year is required")
    if len(set(years)) != len(years):
        raise ValueError("Duplicate simulation years are not allowed")
    years.sort()
    if any(b != a + 1 for a, b in zip(years, years[1:])):
        raise ValueError("Simulation years must be consecutive; missing years are not filled")
    return years


def plan_grads(ctl_path, years, grid, variable, time_convention, input_variable=None, endian=None):
    # Import the same parser/layout/size validation used by the model converter.
    # The path insertion also supports this file's existing direct-script CLI.
    root = str(Path(__file__).resolve().parents[2])
    if root not in sys.path:
        sys.path.insert(0, root)
    from models.scripts import grads_to_netcdf as grads
    if time_convention not in ('ctl', 'cama-end'):
        raise ValueError("GrADS input requires explicit time-convention ctl or cama-end")
    ctl = grads.read_ctl(ctl_path)
    lon = (ctl.x0 + ctl.dx * np.arange(ctl.nx, dtype='f8')).astype('f4')
    lat = (ctl.y0 + ctl.dy * np.arange(ctl.ny, dtype='f8'))[::-1].astype('f4')
    if (ctl.nx, ctl.ny) != (grid.nx, grid.ny) or not np.array_equal(lon, grid.longitudes) or not np.array_equal(lat, grid.latitudes):
        raise ValueError("CTL coordinates incompatible with allocation grid")
    source_name, var_index, dtype, byte_order = grads.binary_layout(ctl, variable, input_variable, endian)
    annual, counts = grads.plan_records(ctl, years)
    grads.validate_binary_sources(ctl, annual, counts)
    metadata = dict(units='m3/s', long_name=grads.VARIABLE_METADATA[variable][0],
                    cell_method='time: mean', _FillValue=np.float32(ctl.undef),
                    time_stamp_convention=time_convention)
    files = []
    for year in years:
        records = annual[year]
        dates = np.asarray([r.label + (timedelta(days=1) if time_convention == 'cama-end' else timedelta()) for r in records], dtype=object)
        seconds = np.asarray(date2num(dates, EPOCH, 'proleptic_gregorian'), dtype='f8')
        file = ModelFile(records[0].source, seconds, dates,
                         f'seconds since {year:04d}-01-01 00:00', 'proleptic_gregorian', dict(metadata))
        file.records, file.ctl, file.dtype, file.var_index = records, ctl, dtype, var_index
        files.append(file)
    provenance = dict(source_ctl=provenance_path(ctl.path), source_ctl_dset=ctl.dset,
                      source_ctl_options=json.dumps(sorted(ctl.options)), source_ctl_tdef_start=ctl.start.isoformat(),
                      source_ctl_tdef_steps=ctl.total_steps, source_ctl_undef=ctl.undef,
                      source_ctl_variables=json.dumps([v.name for v in ctl.variables]),
                      source_ctl_variable=source_name, input_byte_order=byte_order)
    return files, provenance


def cell_plan(allocations, nx):
    primary = np.asarray([(a.iy1 - 1) * nx + a.ix1 - 1 for a in allocations])
    second = np.asarray([i for i, a in enumerate(allocations) if a.has_second], dtype=int)
    secondary = np.asarray([(allocations[i].iy2 - 1) * nx + allocations[i].ix2 - 1 for i in second], dtype=int)
    unique, inverse = np.unique(np.concatenate((primary, secondary)), return_inverse=True)
    return unique, inverse[:len(primary)], second, inverse[len(primary):]


def sum_cells(cells, primary, second, secondary):
    row = cells[primary].copy()
    if second.size:
        with np.errstate(over='ignore', invalid='ignore'):
            row[second] = row[second] + cells[secondary]
    if np.any(~np.isfinite(row.compressed())):
        raise ValueError("Nonfinite summed discharge")
    return row


# Fixed time chunks bound data memory independently of simulation duration.
CHUNK_DAYS = 32


class BinaryCellReader:
    """Read one complete daily plane sequentially, reusing one physical-file handle."""
    def __init__(self):
        self.stream = None
        self.path = None
        self.opens = self.planes_read = self.max_plane_bytes = 0

    def __enter__(self):
        return self

    def close(self):
        if self.stream is not None:
            self.stream.close()
            self.stream = None
        self.path = None

    def __exit__(self, *exc):
        self.close()

    def read(self, file, record, offsets):
        if record.source != self.path:
            self.close()
            self.stream = record.source.open('rb')
            self.path = record.source
            self.opens += 1
        plane_values = file.ctl.nx * file.ctl.ny
        start = (record.file_step * len(file.ctl.variables) + file.var_index) * plane_values * 4
        # Consecutive single-variable records are already positioned correctly.
        # Interleaved fields and unselected dates use the existing CTL offsets.
        if self.stream.tell() != start:
            self.stream.seek(start)
        plane = np.fromfile(self.stream, dtype=file.dtype, count=plane_values)
        if plane.size != plane_values:
            raise EOFError(f'Unexpected EOF in {record.source}, record {record.file_step + 1}')
        self.planes_read += 1
        self.max_plane_bytes = max(self.max_plane_bytes, plane.nbytes)
        # offsets already encode YREV and unique station cells. Index all cells
        # together, normalizing only selected values to native float32.
        return np.array(plane[offsets], dtype='f4', copy=True)


def duration_text(seconds):
    seconds = max(0., seconds)
    if seconds < 60:
        return f'{seconds:.1f} s'
    minutes, seconds = divmod(int(seconds), 60)
    if minutes < 60:
        return f'{minutes}m {seconds:02d}s'
    hours, minutes = divmod(minutes, 60)
    return f'{hours}h {minutes:02d}m {seconds:02d}s'


class ProgressReporter:
    """Rate-limited, flushed plain-text progress, also suitable for redirected logs."""
    def __init__(self, experiment, product, model_format, year_totals, requested, allocated,
                 interval, started, clock=None):
        self.clock = clock or time.perf_counter
        self.prefix = f'[{product}/{experiment}]'
        self.year_totals = year_totals
        self.year_done = Counter()
        self.total = sum(year_totals.values())
        self.done = 0
        self.interval, self.started = interval, started
        self.processing_started = self.last_report = self.clock()
        years = sorted(year_totals)
        print(f'{self.prefix} Matchup | Input format: {model_format} | '
              f'Period: {years[0]}-{years[-1]} | Stations: {allocated} allocated / {requested} requested | '
              f'Total records: {self.total}', flush=True)

    def advance(self, year, count):
        self.year_done[year] += count
        self.done += count
        now = self.clock()
        if self.year_done[year] != self.year_totals[year] and now - self.last_report < self.interval:
            return
        elapsed = max(0., now - self.started)
        if self.done == self.total:
            eta = duration_text(0)
        elif self.done >= CHUNK_DAYS and now - self.processing_started >= 1.:
            eta = duration_text((now - self.processing_started) / self.done * (self.total - self.done))
        else:
            eta = 'warming up'
        n, total = self.year_done[year], self.year_totals[year]
        print(f'{self.prefix} [{year}] {n}/{total} days ({100*n/total:.1f}%) | '
              f'Overall: {self.done}/{self.total} ({100*self.done/self.total:.1f}%) | '
              f'Elapsed: {duration_text(elapsed)} | ETA: {eta}', flush=True)
        self.last_report = now


def record_years(file):
    """Progress uses original simulation label years, including cama-end boundaries."""
    if file.ctl is not None:
        return np.asarray([r.label.year for r in file.records])
    shift = timedelta(days=1) if file.metadata['time_stamp_convention'] == 'cama-end' else timedelta()
    return np.asarray([(when - shift).year for when in file.dates])


def extract_values(file: ModelFile, allocations: list[Allocation]):
    """Yield bounded station chunks; read NetCDF one full daily plane at a time."""
    binary = file.ctl is not None
    reader_context = (nullcontext(file.reader) if file.reader is not None else BinaryCellReader()) if binary else nullcontext(None)
    with reader_context as reader, Dataset(file.path) if not binary else nullcontext(None) as ds:
        nx = file.ctl.nx if binary else ds['outflw'].shape[2]
        unique, primary, second, secondary = cell_plan(allocations, nx)
        if binary:
            storage_y = unique // nx if 'yrev' in file.ctl.options else file.ctl.ny - 1 - unique // nx
            offsets = storage_y * nx + unique % nx
        else:
            variable = ds['outflw']
        for start in range(0, len(file.seconds), CHUNK_DAYS):
            count = min(CHUNK_DAYS, len(file.seconds) - start)
            block = np.ma.masked_all((count, len(allocations)), dtype='f4')
            for j in range(count):
                began = time.perf_counter()
                if binary:
                    data = reader.read(file, file.records[start + j], offsets)
                    cells = np.ma.array(data, mask=(~np.isfinite(data)) | (data == np.float32(file.ctl.undef)))
                    read_done = time.perf_counter()
                else:
                    # The model files are chunked by day and spatial tiles. A full
                    # plane uses each spatial chunk once and avoids one NetCDF call
                    # for every occupied station latitude row.
                    plane = variable[start + j, :, :]
                    read_done = time.perf_counter()
                    cells = np.ma.masked_invalid(plane).reshape(-1)[unique]
                block[j] = sum_cells(cells, primary, second, secondary)
                if file.timings is not None:
                    file.timings['source_read'] += read_done - began
                    file.timings['station_mapping'] += time.perf_counter() - read_done
            yield start, block


def write_station_text_from_netcdf(output, text_dir, allocations, variable, convention):
    """Read staged station chunks; keep only one station text handle open."""
    text_dir.mkdir()
    with Dataset(output) as ds:
        t, q = ds['time'], ds['discharge']
        for j, item in enumerate(allocations):
            with (text_dir / f'{item.station.id}.txt').open('w', encoding='utf-8') as stream:
                stream.write(f'# GRDC_ID: {item.station.id}\n# Variable: {variable}\n# Units: m3/s\n')
                stream.write(f'# Allocation indices (1-based): {item.ix1} {item.iy1} {item.ix2} {item.iy2}\n')
                stream.write(f'# Time convention: {convention}\n# Missing: nan\n')
                stream.write('time discharge\n')
                for start in range(0, len(t), CHUNK_DAYS):
                    dates = num2date(t[start:start + CHUNK_DAYS], t.units, t.calendar)
                    values = q[start:start + CHUNK_DAYS, j]
                    for when, value in zip(dates, values):
                        text = 'nan' if np.ma.is_masked(value) else format(float(value), '.9g')
                        stream.write(f'{when.isoformat()} {text}\n')


def write_station_summary(path: Path, stations: list[Station], allocations: list[Allocation],
                          valid_counts, record_count, first_date, last_date, *, dataset: str,
                          experiment: str, map_name: str, variable: str):
    """Report every requested station, including exclusions, without temporal matching."""
    selected = {item.station.id: (j, item) for j, item in enumerate(allocations)}
    fieldnames = list(stations[0].metadata) + SUMMARY_COLUMNS + ALLOCATION_SUMMARY_COLUMNS
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for station in stations:
            row = dict(station.metadata)
            row.update(matchup_station_id=station.id, matchup_dataset=dataset,
                       matchup_experiment=experiment, matchup_map=map_name,
                       matchup_variable=variable, matchup_units="m3/s")
            if station.id in selected:
                j, item = selected[station.id]
                row.update(matchup_status="extracted", matchup_exclusion_reason="",
                           matchup_cell_count=2 if item.has_second else 1,
                           matchup_n_records=record_count, matchup_n_valid=int(valid_counts[j]),
                           matchup_start_time=first_date.isoformat(), matchup_end_time=last_date.isoformat())
                row.update({f"allocation_{name}": item.metadata[name] for name in ALLOCATION_COLUMNS})
            else:
                row.update(matchup_status="missing_allocation",
                           matchup_exclusion_reason="not_in_allocation_table",
                           matchup_cell_count=0, matchup_n_records=0, matchup_n_valid=0)
            writer.writerow(row)


def validate_obs_product(value: str) -> str:
    """Accept one portable filename component, never a path or inferred label."""
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}", value):
        raise ValueError("Observation product must be 1-100 ASCII letters/digits, '_' or '-', starting with a letter/digit")
    if value.upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                                            *(f"LPT{i}" for i in range(1, 10))}:
        raise ValueError("Observation product uses a reserved device name")
    return value


def product_paths(directory: Path, obs_product: str) -> tuple[Path, Path, Path]:
    return (directory / f"{obs_product}_discharge.nc",
            directory / f"{obs_product}_station_summary.csv", directory / obs_product)


def check_product_absent(directory: Path, obs_product: str):
    for path in product_paths(directory, obs_product):
        if path.exists() or path.is_symlink():
            raise FileExistsError(f"Product output already exists; archive all outputs for this product before rerunning: {path}")


def publish_new_product(work: Path, output_dir: Path, obs_product: str):
    """Publish without replacing files; roll back our links if publication fails.

    A product lock excludes cooperating writers. Hard links create files atomically
    without overwriting a competing file. NetCDF is published last as the completion
    marker; the three flat-layout products cannot be renamed in one transaction.
    """
    check_product_absent(output_dir, obs_product)
    source_nc, source_csv, source_text = product_paths(work, obs_product)
    target_nc, target_csv, target_text = product_paths(output_dir, obs_product)
    published = []
    text_created = False
    try:
        if source_text.exists():
            target_text.mkdir()
            text_created = True
            for source in sorted(source_text.iterdir()):
                target = target_text / source.name
                os.link(source, target)
                published.append((source, target))
        for source, target in ((source_csv, target_csv), (source_nc, target_nc)):
            os.link(source, target)
            published.append((source, target))
    except BaseException:
        for source, target in reversed(published):
            try:
                if os.path.samestat(source.stat(), target.stat(follow_symlinks=False)):
                    target.unlink()
            except FileNotFoundError:
                pass
        if text_created:
            try:
                target_text.rmdir()
            except OSError:
                pass  # Never remove files introduced by another writer.
        raise


def check_replaceable_product(output_dir, obs_product):
    targets = product_paths(output_dir, obs_product)
    for target in targets:
        if target.is_symlink():
            raise ValueError(f"Refusing to replace a symlink: {target}")
        if target.exists() and (not target.is_dir() if target == targets[2] else not target.is_file()):
            raise ValueError(f"Unexpected output type: {target}")
    if targets[2].exists():
        for path in targets[2].iterdir():
            if path.is_symlink() or not path.is_file() or (not re.fullmatch(r"[0-9]+\.txt", path.name) and path.name != ".DS_Store"):
                raise ValueError(f"Non-station artifact in product text directory; refusing cleanup: {path}")


def publish_product(work: Path, output_dir: Path, obs_product: str, overwrite=False):
    if not overwrite:
        return publish_new_product(work, output_dir, obs_product)
    check_replaceable_product(output_dir, obs_product)
    backup = Path(tempfile.mkdtemp(prefix=f".extract-{obs_product}-backup-", dir=output_dir))
    saved = []
    try:
        for target in product_paths(output_dir, obs_product):
            if target.exists():
                target.rename(backup / target.name)
                saved.append(target)
        publish_new_product(work, output_dir, obs_product)
    except BaseException:
        try:
            for target in saved:
                if target.exists() or target.is_symlink():
                    raise FileExistsError(f"Recovery destination was created by another writer: {target}")
                (backup / target.name).rename(target)
        except OSError as recovery_error:
            raise RuntimeError(f"Recovery needs inspection; previous product retained at {backup}") from recovery_error
        shutil.rmtree(backup)
        raise
    else:
        shutil.rmtree(backup)


@contextmanager
def product_workspace(output_dir: Path, obs_product: str, overwrite=False):
    """Stage one product beside its targets; unrelated products are untouched."""
    check = check_replaceable_product if overwrite else check_product_absent
    check(output_dir, obs_product)
    created_output_dir = not output_dir.exists()
    output_dir.mkdir(parents=True, exist_ok=True)
    lock = output_dir / f".extract-{obs_product}.lock"
    # mkdir is exclusive, including on case-insensitive filesystems.
    lock.mkdir()
    try:
        check(output_dir, obs_product)
        with tempfile.TemporaryDirectory(prefix=f".extract-{obs_product}-", dir=output_dir) as temporary:
            work = Path(temporary)
            yield work
            publish_product(work, output_dir, obs_product, overwrite)
    finally:
        lock.rmdir()
        if created_output_dir:
            try:
                output_dir.rmdir()
            except OSError:
                pass  # Successful products or unrelated outputs keep the directory.


def extract(*, station_list: Path, allocation_table: Path, map_params: Path,
            model_files: list[Path] | None = None, output_dir: Path, dataset: str, experiment: str,
            map_name: str, obs_product: str, variable: str = "outflw", write_station_text: bool = True,
            overwrite: bool = False, model_format: str = "netcdf", ctl: Path | None = None,
            years=None, time_convention: str | None = None, input_variable: str | None = None,
            endian: str | None = None, progress_interval: float = 10.) -> Path:
    """Extract simulation only; output_dir is the explicit dataset/experiment leaf."""
    started = time.perf_counter()
    if not np.isfinite(progress_interval) or progress_interval <= 0:
        raise ValueError("progress-interval must be a finite positive number of seconds")
    validate_obs_product(obs_product)
    if variable != "outflw":
        raise ValueError("Step 1 supports only outflw discharge")
    grid = read_grid(map_params)
    stations = read_stations(station_list)
    allocations, missing = select_allocations(allocation_table, stations, grid)
    selected_years = validate_years(years) if years is not None else None
    source_metadata = {}
    if model_format == 'netcdf':
        if ctl is not None or input_variable or endian:
            raise ValueError("CTL/input-variable/endian options apply only to GrADS input")
        files = plan_models([Path(path) for path in model_files or []], grid, variable)
        # Stored NetCDF timestamps are authoritative; never apply time_convention.
        if selected_years is not None:
            actual = set()
            for file in files:
                shift = timedelta(days=1) if file.metadata['time_stamp_convention'] == 'cama-end' else timedelta()
                actual.update((when - shift).year for when in file.dates)
            if actual != set(selected_years):
                raise ValueError("Requested simulation years differ from NetCDF record-label years")
    elif model_format == 'grads':
        if ctl is None or selected_years is None or model_files:
            raise ValueError("GrADS input requires --ctl and --years, without --model-files")
        files, source_metadata = plan_grads(ctl, selected_years, grid, variable, time_convention, input_variable, endian)
        validate_daily_files(files)
    else:
        raise ValueError("model-format must be netcdf or grads")
    sources = list(dict.fromkeys(record.source for file in files for record in file.records)) if model_format == 'grads' else [file.path for file in files]
    record_count = sum(len(file.seconds) for file in files)
    first_date, last_date = files[0].dates[0], files[-1].dates[-1]
    output_dir = Path(output_dir)
    text_target = product_paths(output_dir, obs_product)[2].resolve()
    protected = [station_list, allocation_table, map_params, *sources, *([ctl] if ctl is not None else []), Path(__file__)]
    output_nc, output_csv, _ = product_paths(output_dir, obs_product)
    if any(target.resolve() == Path(path).resolve() for target in (output_nc, output_csv) for path in protected):
        raise ValueError("Product outputs overlap input/source files")
    if any(text_target == Path(path).resolve() or text_target in Path(path).resolve().parents for path in protected):
        raise ValueError("Product output directory overlaps input/source files")
    year_labels = [record_years(file) for file in files]
    year_totals = Counter(int(y) for labels in year_labels for y in labels)
    stages = dict(preparation=time.perf_counter() - started, extraction=0., netcdf=0., text=0., summary=0.)
    details = dict(source_read=0., station_mapping=0.)
    progress = ProgressReporter(experiment, obs_product, model_format, year_totals, len(stations),
                                len(allocations), progress_interval, started)
    progress_time = 0.
    with product_workspace(output_dir, obs_product, overwrite) as work:
        first = files[0]
        valid_counts = np.zeros(len(allocations), dtype='i8')
        output, summary, text_dir = product_paths(work, obs_product)
        nc_started = time.perf_counter()
        with Dataset(output, "w", format="NETCDF4") as ds:
            ds.createDimension("time", record_count)
            ds.createDimension("station", len(allocations))
            t = ds.createVariable("time", "f8", ("time",))
            t.units, t.calendar = first.time_units, first.calendar
            t.standard_name = "time"
            ids = ds.createVariable("station_id", str, ("station",))
            ids.cf_role = "timeseries_id"
            ids[:] = np.asarray([item.station.id for item in allocations], dtype=object)
            for name, attr, units in (("latitude", "latitude", "degrees_north"),
                                      ("longitude", "longitude", "degrees_east")):
                coord = ds.createVariable(name, "f8", ("station",))
                coord.units, coord.standard_name = units, name
                coord[:] = [getattr(item.station, attr) for item in allocations]
            for name in INDEX_NAMES:
                index = ds.createVariable(name, "i4", ("station",), fill_value=-9999)
                index.index_base = 1
                index.long_name = f"Original 1-based allocation {name}; -9999 means no secondary cell"
                index[:] = [getattr(item, name) for item in allocations]
            q = ds.createVariable("discharge", "f4", ("time", "station"),
                                  fill_value=np.float32(9.96921e36), zlib=True, complevel=4,
                                  chunksizes=(min(CHUNK_DAYS, record_count), min(1024, len(allocations))))
            q.units, q.long_name = "m3/s", "Simulated river discharge at GRDC stations"
            q.cell_method = "time: mean"
            q.coordinates = "latitude longitude"
            cursor = 0
            with BinaryCellReader() as binary_reader:
                for file, labels in zip(files, year_labels):
                    file.reader = binary_reader if file.ctl is not None else None
                    file.timings = details
                    chunks = iter(extract_values(file, allocations))
                    try:
                        while True:
                            extraction_started = time.perf_counter()
                            try:
                                start, values = next(chunks)
                            except StopIteration:
                                stages['extraction'] += time.perf_counter() - extraction_started
                                break
                            stages['extraction'] += time.perf_counter() - extraction_started
                            count = len(values)
                            destination = slice(cursor + start, cursor + start + count)
                            q[destination] = values
                            t[destination] = date2num(file.dates[start:start + count], first.time_units, first.calendar)
                            valid_counts += values.count(axis=0)
                            report_started = time.perf_counter()
                            chunk_years, sizes = np.unique(labels[start:start + count], return_counts=True)
                            for year, size in zip(chunk_years, sizes):
                                progress.advance(int(year), int(size))
                            progress_time += time.perf_counter() - report_started
                    finally:
                        chunks.close()
                        file.reader = file.timings = None
                    cursor += len(file.seconds)
            ds.Conventions, ds.featureType = "CF-1.8", "timeSeries"
            ds.input_model_files = json.dumps([provenance_path(path) for path in sources])
            ds.allocation_table = provenance_path(allocation_table)
            ds.station_list_source = provenance_path(station_list)
            ds.observation_station_metadata_source = provenance_path(station_list)
            ds.map_params = provenance_path(map_params)
            ds.map_name, ds.model_dataset, ds.model_experiment = map_name, dataset, experiment
            ds.source_variable, ds.source_units = variable, "m3/s"
            ds.time_stamp_convention = first.metadata["time_stamp_convention"]
            ds.input_time_units = json.dumps([file.time_units for file in files])
            ds.allocation_index_convention = "1-based; ix west-to-east, iy north-to-south; missing secondary pair -9999"
            ds.extraction_rule = "primary cell, plus secondary cell when allocated; no averaging"
            ds.missing_data_policy = "Mask missing/nonfinite source values; two-cell sum missing if either cell is missing"
            ds.requested_station_count, ds.extracted_station_count = len(stations), len(allocations)
            ds.excluded_station_ids = json.dumps(missing)
            ds.observation_product = obs_product
            ds.station_summary = summary.name
            ds.input_model_format = model_format
            ds.requested_simulation_years = json.dumps(selected_years if selected_years is not None else [])
            ds.actual_first_timestamp, ds.actual_last_timestamp = first_date.isoformat(), last_date.isoformat()
            ds.extraction_chunk_days = CHUNK_DAYS
            for name, value in source_metadata.items():
                ds.setncattr(name, value)
            ds.history = f"{datetime.now(timezone.utc).isoformat()}: matchup Step 1; source timestamps retained; no observation matching"
        stages['netcdf'] = time.perf_counter() - nc_started - stages['extraction'] - progress_time
        summary_started = time.perf_counter()
        write_station_summary(summary, stations, allocations, valid_counts, record_count, first_date, last_date,
                              dataset=dataset, experiment=experiment, map_name=map_name, variable=variable)
        stages['summary'] = time.perf_counter() - summary_started
        if write_station_text:
            text_started = time.perf_counter()
            write_station_text_from_netcdf(output, text_dir, allocations, variable, first.metadata['time_stamp_convention'])
            stages['text'] = time.perf_counter() - text_started
    output, summary, _ = product_paths(output_dir, obs_product)
    print(f"Requested={len(stations)}; allocated={len(allocations)}; excluded={len(missing)}; "
          f"records={record_count}; saved={output}", flush=True)
    print(f"Station summary saved to: {summary}", flush=True)
    total = time.perf_counter() - started
    stages['other_publication'] = max(0., total - sum(stages.values()))
    prefix = progress.prefix
    print(f'{prefix} Completed {record_count} records in {duration_text(total)}', flush=True)
    print(f'{prefix} Performance summary (seconds; non-overlapping stages)', flush=True)
    for name, seconds in stages.items():
        print(f'{prefix} {name:20s}: {seconds:.6f}', flush=True)
    print(f'{prefix} Total               : {total:.6f}', flush=True)
    print(f"{prefix} Extraction details (included above): source_read={details['source_read']:.6f}, "
          f"station_mapping={details['station_mapping']:.6f}", flush=True)
    if model_format == 'grads':
        print(f'{prefix} Binary access: strategy=sequential_full_plane, opens={binary_reader.opens}, '
              f'planes_read={binary_reader.planes_read}, max_plane_bytes={binary_reader.max_plane_bytes}', flush=True)
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-map-params", "--map-params", dest="map_params", type=Path, required=True)
    for name in ("station-list", "allocation-table", "output-dir"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--model-files", nargs="+", type=Path)
    parser.add_argument("--model-format", choices=['netcdf', 'grads'], default='netcdf')
    parser.add_argument("--ctl", type=Path)
    parser.add_argument("--years", nargs='*', help='Consecutive label years or ranges, e.g. 1990-2020')
    parser.add_argument("--time-convention", choices=['ctl', 'cama-end'])
    parser.add_argument("--input-variable", help='CTL field; default sole field or outflw')
    parser.add_argument("--endian", choices=['little', 'big'])
    for name in ("dataset", "experiment", "map-name", "obs-product"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--variable", default="outflw", choices=["outflw"])
    parser.add_argument("--write-station-text", choices=["true", "false"], default="true")
    parser.add_argument("--overwrite", choices=["true", "false"], default="false")
    parser.add_argument("--progress-interval", type=float, default=10., help="Seconds between updates; year completion always reports")
    args = vars(parser.parse_args(argv))
    args["write_station_text"] = args["write_station_text"] == "true"
    args["overwrite"] = args["overwrite"] == "true"
    try:
        extract(**args)
    except (ValueError, OSError, KeyError, OverflowError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
