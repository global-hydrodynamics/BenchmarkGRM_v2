"""Load the current daily schemas and align by exact station IDs and physical dates."""
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
import csv
import json
import re
import warnings

import numpy as np
from netCDF4 import Dataset, chartostring, num2date

METADATA_NAMES = ("station_name", "river_name", "country", "latitude", "longitude", "area_km2")
NUMERIC_METADATA = {"latitude", "longitude", "area_km2"}
OBS_DATE_INTERPRETATION = "Daily date labels from source; exact averaging interval/time zone not assumed"


def parse_date(value: str) -> np.datetime64:
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Dates must use YYYY-MM-DD")
    return np.datetime64(date.fromisoformat(value), "D")


def evaluation_dates(start_date: str, end_date: str):
    start, end = parse_date(start_date), parse_date(end_date)
    if end < start:
        raise ValueError("END_DATE must not precede START_DATE")
    return np.arange(start, end + np.timedelta64(1, "D"), dtype="datetime64[D]")


def strings(variable):
    values = variable[:]
    if variable.ndim == 2 and variable.dtype == np.dtype("S1"):
        # NetCDF3 fixed-width strings may mask NUL padding. Auto-decoding with
        # _Encoding can already have converted the underlying character array.
        if np.asarray(values).ndim == 2:
            values = chartostring(np.ma.asarray(values).filled(b"\x00"))
    elif np.ma.getmaskarray(values).any():
        values = np.ma.asarray(values).filled("")
    if np.asarray(values).ndim != 1:
        raise ValueError(f"Expected station strings: {variable.name}")
    result = []
    for value in values:
        if isinstance(value, bytes):
            value = value.decode("utf-8")
        if not isinstance(value, str):
            raise ValueError("Station IDs and labels must be strings; numeric IDs can lose leading zeros")
        result.append(value)
    return result


def station_ids(ds):
    variable = ds["station_id"]
    if not variable.dimensions or variable.dimensions[0] != "station":
        raise ValueError("station_id must use the station dimension")
    ids = strings(variable)
    if len(ids) != len(ds.dimensions["station"]):
        raise ValueError("Station ID dimension mismatch")
    if any(not ident or ident != ident.strip() for ident in ids):
        raise ValueError("Station IDs must be nonempty exact strings without outer whitespace")
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate station IDs are ambiguous")
    return tuple(ids)


def physical_dates(ds, role):
    t = ds["time"]
    if t.dimensions != ("time",) or not t.size:
        raise ValueError("A nonempty time(time) coordinate is required")
    raw = t[:]
    if np.ma.getmaskarray(raw).any() or not np.isfinite(raw).all():
        raise ValueError("Time coordinate contains missing/nonfinite values")
    calendar = getattr(t, "calendar", None)
    if calendar != "proleptic_gregorian":
        raise ValueError("Daily metrics require explicit proleptic_gregorian calendar")
    assumed_label = False
    if role == "observation":
        if getattr(ds, "data_profile", None) != "daily":
            raise ValueError("Observation daily data_profile is required")
        assumed_label = getattr(ds, "time_interpretation", None) != OBS_DATE_INTERPRETATION
        shift = 0
        rule = "Source daily calendar-date label; no day shift"
    elif role == "simulation":
        convention = getattr(ds, "time_stamp_convention", None)
        if convention == "cama-end":
            shift = 1
            rule = "cama-end timestamp minus exactly 1 day, then daily calendar-date label"
        elif convention in (None, "", "not_provided", "ctl", "daily-date"):
            shift = 0
            assumed_label = convention != "daily-date"
            rule = ("Explicit daily-date calendar-date label; no day shift" if convention == "daily-date"
                    else "Source daily calendar-date label; no day shift inferred from ctl/absent convention")
        else:
            raise ValueError(f"Unsupported explicit simulation time convention: {convention!r}")
    else:
        raise ValueError(f"Unknown input role: {role}")
    decoded = num2date(raw, getattr(t, "units", ""), calendar)
    result = []
    non_midnight = 0
    for stamp in decoded:
        # Daily comparison permits unconfirmed clock/timezone differences strictly
        # shorter than a day. Keep the resulting date label; never search adjacent
        # days or infer a full-day correction from discharge values.
        non_midnight += bool(any((stamp.hour, stamp.minute, stamp.second, stamp.microsecond)))
        physical = date(stamp.year, stamp.month, stamp.day) - timedelta(days=shift)
        result.append(np.datetime64(physical, "D"))
    dates = np.asarray(result, dtype="datetime64[D]")
    if np.any(np.diff(dates).astype("i8") <= 0):
        raise ValueError("Duplicate or nonchronological physical daily dates; multiple subdaily records cannot be aggregated")
    if assumed_label or non_midnight:
        warnings.warn(f"{role}: daily date-label tolerance applied; unconfirmed clock/timezone "
                      f"differences <24 hours within a date label are accepted. {rule}. "
                      "No adjacent-day matching is inferred.", UserWarning, stacklevel=2)
    info = dict(daily_alignment_rule=rule, daily_alignment_assumed_date_label=int(assumed_label),
                daily_alignment_non_midnight_records=non_midnight,
                daily_alignment_tolerance="Strictly <24-hour clock differences within the resulting calendar-date label; no adjacent-day search")
    # Missing whole dates are gaps, not interpolated/resampled values.
    return dates, info


@dataclass
class DailySeries:
    station_ids: tuple[str, ...]
    dates: np.ndarray
    values: np.ndarray
    metadata: list[dict]
    provenance: dict


def read_daily(path: Path, role: str, dates: np.ndarray) -> DailySeries:
    """Validate the full date axis, then read only records in the evaluation period."""
    with Dataset(path) as ds:
        if not {"station_id", "time", "discharge"} <= set(ds.variables):
            raise ValueError(f"Missing station_id/time/discharge variables: {path}")
        ids = station_ids(ds)
        if role == "observation" and not ids:
            raise ValueError("Observation dataset has no stations")
        q = ds["discharge"]
        if q.dimensions != ("time", "station") or np.dtype(q.dtype).kind not in "fiu":
            raise ValueError("Expected numeric discharge(time, station)")
        if getattr(q, "units", None) not in ("m3 s-1", "m3/s"):
            raise ValueError("Unsupported discharge units; no implicit unit conversion")
        if role == "observation" and (getattr(ds, "product", None) != "GRDC"
                                      or getattr(ds, "schema_version", None) != "0.1"):
            raise ValueError("Initial metrics loader supports standardized GRDC schema 0.1 only")
        if role == "simulation" and getattr(q, "cell_method", None) != "time: mean":
            raise ValueError("Simulation discharge must declare cell_method 'time: mean'")
        physical, alignment_info = physical_dates(ds, role)
        selected = np.flatnonzero((physical >= dates[0]) & (physical <= dates[-1]))
        values = (np.ma.asarray(q[selected, :], dtype="f8").filled(np.nan) if selected.size
                  else np.empty((0, len(ids)), dtype="f8"))
        metadata = [dict() for _ in ids]
        if role == "observation":
            for name in METADATA_NAMES:
                if name not in ds.variables:
                    continue
                v = ds[name]
                if v.dimensions != ("station",) and not (name not in NUMERIC_METADATA and v.dimensions and v.dimensions[0] == "station"):
                    raise ValueError(f"Invalid observation metadata dimensions: {name}")
                entries = (np.ma.asarray(v[:], dtype="f8").filled(np.nan) if name in NUMERIC_METADATA else strings(v))
                for row, value in zip(metadata, entries):
                    row[name] = float(value) if name in NUMERIC_METADATA else value
        provenance = {name: ds.getncattr(name) for name in ds.ncattrs()}
        provenance.update(source_time_units=ds["time"].units, source_calendar=ds["time"].calendar,
                          discharge_units=q.units, **alignment_info)
    return DailySeries(ids, physical[selected], values, metadata, provenance)


def add_station_metadata(series: DailySeries, path: Path | None):
    """Join a supplied standard station CSV by exact ID, never by row position."""
    if path is None:
        return
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames or []
        if "station_id" not in columns or len(columns) != len(set(columns)):
            raise ValueError("Station metadata CSV needs unique columns including station_id")
        rows = {}
        for row in reader:
            if None in row or any(v is None for v in row.values()):
                raise ValueError("Malformed observation metadata CSV")
            ident = row.pop("station_id")
            if ident in rows:
                raise ValueError("Duplicate station IDs in observation metadata CSV")
            rows[ident] = row
    if set(rows) != set(series.station_ids):
        raise ValueError("Observation metadata CSV station IDs differ from observation NetCDF")
    for ident, metadata in zip(series.station_ids, series.metadata):
        for name, value in rows[ident].items():
            if name in NUMERIC_METADATA:
                value = float(value) if value else np.nan
                old = metadata.get(name, np.nan)
                if np.isfinite(old) and np.isfinite(value) and not np.isclose(old, value, rtol=1e-7, atol=1e-8):
                    raise ValueError(f"Conflicting {name} for observation station {ident}")
                if np.isfinite(old):
                    value = old
            elif name in metadata:
                if value and metadata[name] and metadata[name] != value:
                    raise ValueError(f"Conflicting {name} for observation station {ident}")
                if not value:
                    value = metadata[name]
            metadata[name] = value


@dataclass
class AlignedDaily:
    dates: np.ndarray
    station_ids: tuple[str, ...]
    observation: np.ndarray
    simulation: np.ndarray
    model_station_present: np.ndarray
    metadata: list[dict]


def align_daily(observation: DailySeries, simulation: DailySeries, dates: np.ndarray) -> AlignedDaily:
    """Full requested date/station axes; unrepresented samples stay missing."""
    obs = np.full((len(dates), len(observation.station_ids)), np.nan, dtype="f8")
    sim = np.full_like(obs, np.nan)
    _, output_rows, input_rows = np.intersect1d(dates, observation.dates, return_indices=True)
    obs[output_rows] = observation.values[input_rows]
    lookup = {ident: i for i, ident in enumerate(simulation.station_ids)}
    output_columns = [i for i, ident in enumerate(observation.station_ids) if ident in lookup]
    input_columns = [lookup[observation.station_ids[i]] for i in output_columns]
    _, output_rows, input_rows = np.intersect1d(dates, simulation.dates, return_indices=True)
    if output_columns and len(output_rows):
        sim[np.ix_(output_rows, output_columns)] = simulation.values[np.ix_(input_rows, input_columns)]
    return AlignedDaily(dates, observation.station_ids, obs, sim,
                        np.asarray([ident in lookup for ident in observation.station_ids]), observation.metadata)


def metadata_json(metadata):
    extras = {k: v for k, v in metadata.items() if k not in METADATA_NAMES}
    return json.dumps(extras, ensure_ascii=False, sort_keys=True)
