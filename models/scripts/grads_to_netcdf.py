#!/usr/bin/env python3
"""Stream daily CaMa-Flood GrADS map output into annual NetCDF4 files."""
from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
import os
from pathlib import Path
import re
import sys
import tempfile

import numpy as np

# Names, units and aggregation from CaMa-Flood cmf_ctrl_output_mod.F90.
VARIABLE_METADATA = {
    "outflw": ("discharge (river+floodplain)", "m3/s", "mean"),
    "totout": ("discharge (river+floodplain)", "m3/s", "mean"),
    "rivout": ("river discharge", "m3/s", "mean"),
    "fldout": ("floodplain discharge", "m3/s", "mean"),
    "sfcelv": ("water surface elevation", "m", "point"),
    "rivdph": ("river depth", "m", "point"),
    "flddph": ("floodplain depth", "m", "point"),
    "rivsto": ("river storage", "m3", "point"),
    "fldsto": ("floodplain storage", "m3", "point"),
    "fldare": ("flooded area", "m2", "point"),
    "fldfrc": ("flooded fraction", "0-1", "point"),
    "maxflw": ("daily maximum discharge", "m3/s", "maximum"),
}
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")
MONTHS = {m: n for n, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


@dataclass(frozen=True)
class Variable:
    name: str
    description: str


@dataclass(frozen=True)
class GradsCtl:
    path: Path
    dset: str
    nx: int
    ny: int
    x0: float
    dx: float
    y0: float
    dy: float
    start: datetime
    total_steps: int
    undef: float
    options: frozenset[str]
    variables: tuple[Variable, ...]

    def source_path(self, when: datetime, template: str | None = None) -> Path:
        name = self.dset if template is None else template
        if "template" in self.options:
            name = name.replace("%y4", f"{when.year:04d}").replace("%y2", f"{when.year % 100:02d}")
        if "%" in name:
            raise ValueError(f"Unsupported DSET template or missing OPTIONS template: {name}")
        if name.startswith("^"):
            return (self.path.parent / name[1:]).resolve()
        path = Path(name).expanduser()
        return path.resolve() if path.is_absolute() else (self.path.parent / path).resolve()


def parse_start(token: str) -> datetime:
    match = re.fullmatch(r"(?:(\d{1,2})(?::(\d{2}))?[zZ])?(\d{1,2})([A-Za-z]{3})(\d{4})", token)
    if not match or match[4].lower() not in MONTHS:
        raise ValueError(f"Unsupported TDEF start time: {token}")
    hour, minute, day, month, year = match.groups()
    return datetime(int(year), MONTHS[month.lower()], int(day), int(hour or 0), int(minute or 0))


def read_ctl(path: Path) -> GradsCtl:
    path = Path(path).expanduser().resolve()
    # Leading '*' denotes a GrADS comment; inline metadata remains intact.
    lines = [(i, s.strip()) for i, s in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1)
             if s.strip() and not s.lstrip().startswith("*")]
    definitions = {}
    options = set()
    variables = []
    in_vars = False
    ended = False
    declared = None
    for line_no, line in lines:
        fields = line.split()
        key = fields[0].lower()
        try:
            if in_vars:
                if key == "endvars":
                    if len(fields) != 1 or len(variables) != declared:
                        raise ValueError("VARS count does not match variable entries")
                    in_vars, ended = False, True
                    continue
                if len(fields) < 4 or not NAME.fullmatch(fields[0]):
                    raise ValueError("Expected VARS entry: name levels 99 description")
                if int(fields[1]) not in (0, 1) or fields[2] != "99":
                    raise ValueError("Only single-plane float32 VARS entries (levels 0/1, units 99) are supported")
                variables.append(Variable(fields[0], " ".join(fields[3:])))
                continue
            if ended:
                raise ValueError("Unexpected content after ENDVARS")
            if key == "options":
                options.update(s.lower() for s in fields[1:])
                continue
            if key not in {"dset", "undef", "title", "xdef", "ydef", "zdef", "tdef", "vars"}:
                raise ValueError(f"Unsupported CTL directive: {fields[0]}")
            if key in definitions:
                raise ValueError(f"Duplicate CTL directive: {fields[0]}")
            definitions[key] = fields[1:]
            if key == "vars":
                if len(fields) != 2 or int(fields[1]) < 1:
                    raise ValueError("VARS must specify a positive variable count")
                declared, in_vars = int(fields[1]), True
        except (ValueError, IndexError) as exc:
            raise ValueError(f"{path.name}:{line_no}: {exc}") from exc
    required = {"dset", "undef", "xdef", "ydef", "tdef", "vars"}
    missing = required - definitions.keys()
    if missing:
        raise ValueError(f"Missing CTL definitions: {', '.join(sorted(missing))}")
    if in_vars or not ended:
        raise ValueError("Missing ENDVARS")
    if len({v.name for v in variables}) != len(variables):
        raise ValueError("Duplicate variable names in VARS")
    unsupported = options - {"template", "yrev", "little_endian", "big_endian"}
    if unsupported:
        raise ValueError(f"Unsupported OPTIONS: {', '.join(sorted(unsupported))}")
    if {"little_endian", "big_endian"} <= options:
        raise ValueError("Conflicting endianness in OPTIONS")

    def axis(key):
        f = definitions[key]
        if len(f) != 4 or f[1].lower() != "linear":
            raise ValueError(f"Only {key.upper()} count LINEAR start increment is supported")
        count, start, step = int(f[0]), float(f[2]), float(f[3])
        if count < 1 or not np.isfinite([start, step]).all() or step <= 0:
            raise ValueError(f"Invalid {key.upper()} grid: positive count and increment required")
        end = start + (count - 1) * step
        if not np.isfinite(end) or not np.isfinite(np.asarray([start, end], dtype="float32")).all():
            raise ValueError(f"{key.upper()} coordinate exceeds float32 range")
        return count, start, step

    nx, x0, dx = axis("xdef")
    ny, y0, dy = axis("ydef")
    if not -90 <= y0 <= y0 + (ny - 1) * dy <= 90:
        raise ValueError("YDEF latitude must be within -90..90")
    if "zdef" in definitions:
        z = definitions["zdef"]
        if not ((len(z) == 4 and z[0] == "1" and z[1].lower() == "linear") or
                (len(z) == 3 and z[0] == "1" and z[1].lower() == "levels")):
            raise ValueError("Only a single-level ZDEF is supported")
        if not np.isfinite([float(x) for x in z[2:]]).all():
            raise ValueError("Invalid ZDEF")
    t = definitions["tdef"]
    if len(t) != 4 or t[1].lower() != "linear" or t[3].lower() != "1dy":
        raise ValueError("Only daily TDEF count LINEAR start 1dy is supported")
    count, start = int(t[0]), parse_start(t[2])
    if count < 1:
        raise ValueError("TDEF count must be positive")
    try:
        start + timedelta(days=count)  # includes the final possible endpoint
    except OverflowError as exc:
        raise ValueError("TDEF date range exceeds supported Gregorian dates") from exc
    if len(definitions["dset"]) != 1 or len(definitions["undef"]) != 1:
        raise ValueError("DSET and UNDEF each require exactly one value (no spaces in DSET)")
    undef = float(definitions["undef"][0])
    with np.errstate(over="ignore", invalid="ignore"):
        if not np.isfinite(np.float32(undef)):
            raise ValueError("UNDEF must be a finite float32 value")
    ctl = GradsCtl(path, definitions["dset"][0], nx, ny, x0, dx, y0, dy,
                   start, count, undef, frozenset(options), tuple(variables))
    ctl.source_path(start)  # reject unsupported template tokens before any output
    return ctl


def parse_years(tokens: list[str]) -> list[int]:
    years = set()
    for token in tokens:
        if not re.fullmatch(r"\d{4}(?:-\d{4})?", token):
            raise ValueError(f"Invalid year or year range: {token}")
        parts = token.split("-")
        first, last = int(parts[0]), int(parts[-1])
        if not 1 <= first <= last <= 9998:
            raise ValueError(f"Invalid year range: {token}")
        years.update(range(first, last + 1))
    if not years:
        raise ValueError("At least one year is required")
    return sorted(years)


@dataclass(frozen=True)
class Record:
    label: datetime
    source: Path
    file_step: int


def plan_records(ctl: GradsCtl, years: list[int], template: str | None = None):
    # Count time records per physical file, including unselected dates. This
    # supplies correct offsets for both yearly templates and a multi-year file.
    counts = defaultdict(int)
    annual = {year: [] for year in years}
    for step in range(ctl.total_steps):
        label = ctl.start + timedelta(days=step)
        source = ctl.source_path(label, template)
        file_step = counts[source]
        counts[source] += 1
        if label.year in annual:
            annual[label.year].append(Record(label, source, file_step))
    for year, records in annual.items():
        if not records:
            raise ValueError(f"Year {year} is outside the CTL TDEF range")
    return annual, counts


def binary_layout(ctl: GradsCtl, variable: str, input_variable: str | None = None,
                  endian: str | None = None):
    """Shared source-field and byte-order validation for conversion/extraction."""
    names = [v.name for v in ctl.variables]
    # A single field is unambiguous even when CTL uses a placeholder name.
    source_name = input_variable or (names[0] if len(names) == 1 else variable)
    if source_name not in names:
        raise ValueError(f"Variable {source_name!r} not in VARS {names}; use --input-variable to map a generic CTL name")
    var_index = names.index(source_name)
    declared_endian = ("little" if "little_endian" in ctl.options else
                       "big" if "big_endian" in ctl.options else None)
    if endian not in {None, "little", "big"}:
        raise ValueError("endian must be little or big")
    if endian and declared_endian and endian != declared_endian:
        raise ValueError("Explicit endian conflicts with CTL OPTIONS")
    byte_order = endian or declared_endian
    if byte_order is None:
        raise ValueError("Missing byte order: specify CTL OPTIONS or --endian")
    return source_name, var_index, np.dtype("<f4" if byte_order == "little" else ">f4"), byte_order


def validate_binary_sources(ctl: GradsCtl, annual, counts):
    """Validate whole physical files against TDEF, including unselected dates."""
    step_bytes = ctl.nx * ctl.ny * 4 * len(ctl.variables)
    sources = {r.source for records in annual.values() for r in records}
    for source in sorted(sources):
        if not source.is_file():
            raise FileNotFoundError(f"Missing binary input: {source}")
        expected = counts[source] * step_bytes
        actual = source.stat().st_size
        if actual != expected:
            raise ValueError(f"Binary size mismatch for {source.name}: expected {expected} bytes "
                             f"({counts[source]} time records, {len(ctl.variables)} variables), got {actual}")
    return sources


def convert(ctl: GradsCtl, years: list[int], variable: str, output_dir: Path, *,
            time_convention: str, input_variable: str | None = None,
            binary_template: str | None = None, endian: str | None = None,
            compression: int = 4, overwrite: bool = False, inspect: bool = False,
            long_name: str | None = None, units: str | None = None,
            cell_method: str | None = None) -> list[Path]:
    """Convert selected CTL label years; memory use is bounded by one grid plane."""
    if not NAME.fullmatch(variable) or variable in {"time", "lat", "lon"}:
        raise ValueError(f"Invalid output variable name: {variable}")
    source_name, var_index, dtype, byte_order = binary_layout(ctl, variable, input_variable, endian)
    metadata = VARIABLE_METADATA.get(variable)
    if metadata is None and not all([long_name, units, cell_method]):
        raise ValueError("Unknown CaMa variable: supply --long-name, --units and --cell-method explicitly")
    metadata = metadata or (long_name, units, cell_method)
    long_name, units, method = long_name or metadata[0], units or metadata[1], cell_method or metadata[2]
    if method not in {"point", "mean", "maximum"}:
        raise ValueError("cell-method must be point, mean or maximum")
    if time_convention not in {"ctl", "cama-end"}:
        raise ValueError("time-convention must be explicitly ctl or cama-end")
    if not isinstance(compression, int) or not 0 <= compression <= 9:
        raise ValueError("Compression must be an integer in 0..9")
    if not years or len(set(years)) != len(years) or any(not 1 <= y <= 9998 for y in years):
        raise ValueError("years must be unique integers in 1..9998")
    annual, counts = plan_records(ctl, years, binary_template)
    plane_values = ctl.nx * ctl.ny
    sources = validate_binary_sources(ctl, annual, counts)
    output_dir = Path(output_dir).expanduser().resolve()
    outputs = [output_dir / f"o_{variable}{year:04d}.nc" for year in years]
    for output in outputs:
        if output in sources or output == ctl.path:
            raise ValueError("Output would overwrite an input file")
        if output.exists() and not overwrite:
            raise FileExistsError(f"Output exists (use --overwrite): {output}")
    for year, output in zip(years, outputs):
        print(f"{year}: {len(annual[year])} records -> {output}", flush=True)
    if inspect:
        print(f"grid={ctl.nx}x{ctl.ny}; endian={byte_order}; yrev={'yrev' in ctl.options}; "
              f"input_variable={source_name}; time_convention={time_convention}")
        return outputs
    try:
        from netCDF4 import Dataset
    except ImportError as exc:
        raise RuntimeError("netCDF4 is required; install the project requirements") from exc
    output_dir.mkdir(parents=True, exist_ok=True)
    lon = (ctl.x0 + ctl.dx * np.arange(ctl.nx, dtype="float64")).astype("float32")
    # GrADS YDEF is increasing; yrev means the stored binary rows are north-first.
    lat = (ctl.y0 + ctl.dy * np.arange(ctl.ny, dtype="float64"))[::-1].astype("float32")
    for year, output in zip(years, outputs):
        fd, temp_name = tempfile.mkstemp(prefix=output.name + ".", suffix=".partial", dir=output_dir)
        os.close(fd)
        temp = Path(temp_name)
        try:
            with Dataset(temp, "w", format="NETCDF4") as ds:
                ds.createDimension("time", None)
                ds.createDimension("lat", ctl.ny)
                ds.createDimension("lon", ctl.nx)
                y = ds.createVariable("lat", "f4", ("lat",))
                x = ds.createVariable("lon", "f4", ("lon",))
                t = ds.createVariable("time", "f8", ("time",))
                y.long_name, y.units = "latitude", "degrees_north"
                x.long_name, x.units = "longitude", "degrees_east"
                y[:], x[:] = lat, lon
                epoch = datetime(year, 1, 1)
                t.long_name = "time"
                t.units = f"seconds since {year:04d}-01-01 00:00"
                t.calendar = "proleptic_gregorian"
                v = ds.createVariable(variable, "f4", ("time", "lat", "lon"),
                                      zlib=compression > 0, complevel=compression,
                                      shuffle=compression > 0,
                                      chunksizes=(1, min(180, ctl.ny), min(360, ctl.nx)),
                                      fill_value=np.float32(ctl.undef))
                v.set_auto_maskandscale(False)
                v.long_name, v.units = long_name, units
                v.cell_method = f"time: {method}"  # native CaMa singular spelling
                ds.source_format = "CaMa-Flood GrADS plain float32 map binary"
                ds.source_ctl = ctl.path.name
                ds.source_variable = source_name
                ds.source_binaries = "\n".join(sorted({r.source.name for r in annual[year]}))
                ds.time_stamp_convention = time_convention
                ds.time_year_partition = "year of original CTL record label"
                ds.latitude_order = "north_to_south"
                ds.original_undef = ctl.undef
                ds.input_byte_order = byte_order
                if binary_template is not None:
                    ds.input_template_overridden = "true"
                stream, current_source = None, None
                try:
                    for i, record in enumerate(annual[year]):
                        if record.source != current_source:
                            if stream is not None:
                                stream.close()
                            stream = record.source.open("rb")
                            current_source = record.source
                        offset = (record.file_step * len(ctl.variables) + var_index) * plane_values * 4
                        stream.seek(offset)
                        data = np.fromfile(stream, dtype=dtype, count=plane_values)
                        if data.size != plane_values:
                            raise EOFError(f"Unexpected EOF in {record.source.name}, time record {record.file_step + 1}")
                        data = data.reshape(ctl.ny, ctl.nx)
                        if "yrev" not in ctl.options:
                            data = data[::-1, :]
                        v[i] = data.astype("float32", copy=False)
                        when = record.label + (timedelta(days=1) if time_convention == "cama-end" else timedelta())
                        t[i] = (when - epoch).total_seconds()
                        if (i + 1) % 50 == 0 or i + 1 == len(annual[year]):
                            print(f"  {year}: {i + 1}/{len(annual[year])} records", flush=True)
                finally:
                    if stream is not None:
                        stream.close()
            if not overwrite and output.exists():
                raise FileExistsError(f"Output appeared during conversion: {output}")
            temp.replace(output)
        finally:
            temp.unlink(missing_ok=True)
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ctl", type=Path, required=True)
    parser.add_argument("--variable", required=True, help="Output CaMa variable name")
    parser.add_argument("--input-variable", help="Optional CTL field name; defaults to the sole field, or --variable for multiple fields")
    parser.add_argument("--years", nargs="+", required=True, help="CTL label years, e.g. 2001 2003-2005")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--time-convention", choices=["ctl", "cama-end"], required=True,
                        help="ctl: preserve TDEF times; cama-end: add one daily interval")
    parser.add_argument("--binary-template", help="Explicit DSET replacement; relative to CTL directory")
    parser.add_argument("--endian", choices=["little", "big"], help="Required if CTL omits byte order")
    parser.add_argument("--compression", type=int, default=4)
    parser.add_argument("--long-name")
    parser.add_argument("--units")
    parser.add_argument("--cell-method", choices=["point", "mean", "maximum"])
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--inspect", action="store_true", help="Validate the plan and file sizes without writing")
    args = parser.parse_args(argv)
    try:
        convert(read_ctl(args.ctl), parse_years(args.years), args.variable, args.output_dir,
                time_convention=args.time_convention, input_variable=args.input_variable,
                binary_template=args.binary_template, endian=args.endian,
                compression=args.compression, overwrite=args.overwrite, inspect=args.inspect,
                long_name=args.long_name, units=args.units, cell_method=args.cell_method)
    except (OSError, ValueError, RuntimeError, OverflowError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
