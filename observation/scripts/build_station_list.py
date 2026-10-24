#!/usr/bin/env python3
"""Build a Station List by explicit 1-based column mapping; never infer a fallback."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from numbers import Integral, Real
import os
from pathlib import Path
import re
import sys
import tempfile

if __package__:
    from .common.publication import publish
else:
    from common.publication import publish

VERSION = "station-list-v2"
REQUIRED = ("station_id", "latitude", "longitude", "area_km2", "station_name")
OPTIONAL = ("river_name", "country", "lat_GRDC", "lon_GRDC", "area_GRDC")
FIELDS = REQUIRED + OPTIONAL
NUMERIC = {"latitude": (-90, 90), "longitude": (-180, 180), "area_km2": (0, None),
           "lat_GRDC": (-90, 90), "lon_GRDC": (-180, 180), "area_GRDC": (0, None)}
MISSING_TEXT = {"", "nan", "na", "n/a", "null", "none", "-", "--"}
SENTINELS = {-999., -9999., -99999.}


def empty(value):
    return value is None or isinstance(value, str) and not value.strip()


def identifier(value, number_format="General"):
    """Return (exact ID string, normalization category); reject ambiguous IDs."""
    if isinstance(value, bool) or value is None:
        raise ValueError("empty or boolean station ID")
    if isinstance(value, Integral):
        integer = int(value)
    elif isinstance(value, Real):
        if not math.isfinite(value) or not value.is_integer():
            raise ValueError("nonfinite or nonintegral numeric station ID")
        integer = int(value)
    elif isinstance(value, str):
        text = value.strip()
        if text.casefold() in MISSING_TEXT or text.startswith(("=", "+", "-", "@", "#")):
            raise ValueError("empty, sentinel or invalid station ID")
        if re.fullmatch(r"[0-9]+\.0+", text):
            return text.split(".")[0], "integral_decimal_text"
        if re.fullmatch(r"[0-9]+\.[0-9]+", text):
            raise ValueError("nonintegral numeric station ID")
        if any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in text):
            raise ValueError("station ID contains whitespace/control characters")
        return text, "text"
    else:
        raise ValueError("unsupported station ID type")
    if integer < 0:
        raise ValueError("negative numeric station ID")
    if re.fullmatch(r"0+", number_format):
        return str(integer).zfill(len(number_format)), "numeric_zero_format"
    return str(integer), "numeric_without_zero_format"


def numeric(value, field):
    """Blank invalid/missing numbers; keep valid original numerical meaning."""
    if value is None or isinstance(value, str) and value.strip().casefold() in MISSING_TEXT:
        return "", "missing"
    if isinstance(value, bool):
        return "", "invalid_boolean"
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return "", "invalid_number"
    if not math.isfinite(number) or number in SENTINELS:
        return "", "missing_nonfinite_or_sentinel"
    lower, upper = NUMERIC[field]
    if (upper is None and number <= lower) or (upper is not None and not lower <= number <= upper):
        return "", "out_of_range_or_nonpositive_area"
    return number, None


def provenance_path(path):
    resolved = path.resolve()
    try:
        return resolved.relative_to(Path(__file__).resolve().parents[2]).as_posix()
    except ValueError:
        return str(resolved)


def table_rows(path, sheet_name):
    """Yield (row number, values, number formats, Excel error/formula columns)."""
    suffix = path.suffix.lower()
    if suffix == ".xlsx":
        try:
            from openpyxl import load_workbook
        except ImportError as exc:
            raise RuntimeError("XLSX input requires openpyxl>=3.1 (see requirements.txt)") from exc
        book = load_workbook(path, read_only=True, data_only=False)
        try:
            if sheet_name not in book.sheetnames:
                raise ValueError(f"Sheet {sheet_name!r} not found; available: {book.sheetnames}")
            # Stream all rows, including blank rows. Do not trust a formatted
            # worksheet's max_row as a count of stations or stop at an empty ID.
            for index, cells in enumerate(book[sheet_name].iter_rows(), 1):
                yield (index, [cell.value for cell in cells],
                       [getattr(cell, "number_format", "General") for cell in cells],
                       {i for i, cell in enumerate(cells) if getattr(cell, "data_type", None) in ("f", "e")})
        finally:
            book.close()
    elif suffix in (".csv", ".tsv"):
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for index, row in enumerate(csv.reader(stream, delimiter="\t" if suffix == ".tsv" else ","), 1):
                yield index, row, ["General"] * len(row), set()
    else:
        raise ValueError("Supported input formats: .xlsx, .csv, .tsv")


def build_station_list(*, input_file: Path, output_file: Path, columns: dict,
                       sheet_name="Sheet1", header_row=1, data_start_row=3,
                       product="GRDC_2019", strict_validation=False, overwrite=False,
                       sort_ids=False):
    input_file, output_file = Path(input_file), Path(output_file)
    columns = dict(columns)
    metadata_file = output_file.with_name(output_file.stem + "_metadata.json")
    if not input_file.is_file():
        raise FileNotFoundError(f"Input catalogue not found: {input_file}")
    if output_file.suffix.lower() != ".csv":
        raise ValueError("Output must be a .csv file")
    if any(path.resolve() == input_file.resolve() for path in (output_file, metadata_file)):
        raise ValueError("Station List outputs must not overwrite the source catalogue")
    if header_row < 1 or data_start_row <= header_row:
        raise ValueError("Require HEADER_ROW >= 1 and DATA_START_ROW > HEADER_ROW")
    if set(columns) - set(FIELDS):
        raise ValueError("Unknown output column mapping")
    for field in REQUIRED:
        if not isinstance(columns.get(field), int) or isinstance(columns[field], bool) or columns[field] < 1:
            raise ValueError(f"Required column number must be positive: {field}")
    for field in OPTIONAL:
        if columns.get(field) in (None, "", 0):
            columns[field] = None
        elif not isinstance(columns[field], int) or isinstance(columns[field], bool) or columns[field] < 1:
            raise ValueError(f"Optional column number must be positive, 0 or empty: {field}")
    active = {field: columns[field] for field in FIELDS if columns.get(field)}
    for target in (output_file, metadata_file):
        if target.is_symlink() or target.exists() and not target.is_file():
            raise ValueError(f"Unsafe output target: {target}")
        if target.exists() and not overwrite:
            raise FileExistsError(f"Output exists; enable overwrite explicitly: {target}")
    source_hash = hashlib.sha256(input_file.read_bytes()).hexdigest()
    header, rows, issues, id_errors = None, [], [], []
    seen, id_categories = {}, Counter()
    missing = Counter()
    scanned = blank = nonblank = duplicate = 0
    max_width = last_nonblank = 0
    for row_number, values, formats, unsafe in table_rows(input_file, sheet_name):
        max_width = max(max_width, len(values))
        if row_number == header_row:
            header = values
        if row_number < data_start_row:
            continue
        scanned += 1
        if all(empty(value) for value in values):
            blank += 1
            continue
        nonblank += 1
        last_nonblank = row_number
        output = {}
        for field, column in active.items():
            index = column - 1
            value = values[index] if index < len(values) else None
            if field == "station_id":
                try:
                    if index in unsafe:
                        raise ValueError("formula/error station ID is not evaluated")
                    ident, category = identifier(value, formats[index] if index < len(formats) else "General")
                except ValueError as exc:
                    id_errors.append(dict(source_row=row_number, reason=str(exc)))
                    continue
                id_categories[category] += 1
                if ident in seen:
                    duplicate += 1
                    id_errors.append(dict(source_row=row_number, reason=f"Duplicate station ID {ident!r}; first row {seen[ident]}"))
                else:
                    seen[ident] = row_number
                output[field] = ident
                continue
            if index in unsafe:
                result, reason = "", "formula_or_excel_error_not_evaluated"
            elif field in NUMERIC:
                result, reason = numeric(value, field)
            elif value is None or isinstance(value, str) and value.strip().casefold() in MISSING_TEXT:
                result, reason = "", "missing"
            else:
                result, reason = str(value), None
            output[field] = result
            if reason:
                missing[field] += 1
                issues.append(dict(source_row=row_number, station_id=output.get("station_id", ""),
                                   field=field, reason=reason))
        rows.append(output)
    if header is None:
        raise ValueError(f"Header row {header_row} is absent")
    if not nonblank:
        raise ValueError("No nonblank source data rows")
    if any(column > max_width for column in active.values()):
        raise ValueError(f"Selected column exceeds source table width {max_width}")
    if id_errors:
        detail = "; ".join(f"row {item['source_row']}: {item['reason']}" for item in id_errors[:10])
        raise ValueError(f"Invalid station IDs: {len(id_errors) - duplicate}; duplicate IDs: {duplicate}. {detail}")
    if strict_validation and any(issue["field"] in REQUIRED for issue in issues):
        raise ValueError(f"Strict validation failed: {sum(i['field'] in REQUIRED for i in issues)} missing/invalid required values")
    if hashlib.sha256(input_file.read_bytes()).hexdigest() != source_hash:
        raise ValueError("Source catalogue changed during reading; outputs not published")
    if sort_ids:
        rows.sort(key=lambda row: row["station_id"])
    merit_coordinates = sum(row["latitude"] == "" or row["longitude"] == "" for row in rows)
    original_fields = ("lat_GRDC", "lon_GRDC", "area_GRDC")
    for field in original_fields:
        if field not in active:
            missing[field] = len(rows)
    original_missing = sum(any(row.get(field, "") == "" for field in original_fields) for row in rows)
    warnings = []
    if id_categories["numeric_without_zero_format"]:
        warnings.append("Numeric Excel IDs without a simple zero-padding format cannot recover previously lost leading zeros; no zeros were invented.")
    warnings.extend(f"{field}: {count} missing/invalid values retained as blanks" for field, count in missing.items())
    mapping = {field: dict(column_number=column,
                           source_header=str(header[column - 1]) if column <= len(header) and header[column - 1] is not None else None)
               for field, column in active.items()}
    metadata = dict(
        schema_version=VERSION, script="observation/scripts/build_station_list.py", product=product,
        timestamp_utc=datetime.now(timezone.utc).isoformat(), input_path=provenance_path(input_file),
        input_filename=input_file.name, input_sha256=source_hash,
        sheet_name=sheet_name if input_file.suffix.lower() == ".xlsx" else None,
        header_row=header_row, data_start_row=data_start_row,
        source_column_numbers={field: item["column_number"] for field, item in mapping.items()},
        source_column_names={field: item["source_header"] for field, item in mapping.items()},
        output_column_mapping=mapping, output_columns=list(active), output_csv_filename=output_file.name,
        total_source_rows=nonblank, scanned_data_rows=scanned, blank_rows_skipped=blank,
        last_nonblank_source_row=last_nonblank, output_station_count=len(rows),
        valid_station_id_count=len(rows), unique_station_id_count=len(seen),
        invalid_station_id_count=0, duplicate_station_id_count=0,
        rows_missing_merit_coordinates=merit_coordinates, rows_missing_merit_area=missing["area_km2"],
        rows_missing_original_metadata=original_missing, missing_original_fields=missing.keys() & set(original_fields),
        missing_counts_by_field=dict(missing), id_normalization_counts=dict(id_categories),
        unavailable_optional_columns=[field for field in OPTIONAL if field not in active],
        strict_validation=strict_validation, sorted_station_ids=sort_ids,
        primary_coordinate_source="MERIT Hydro", primary_area_source="MERIT Hydro",
        original_coordinate_source="GRDC", original_area_source="GRDC",
        coordinate_note="Primary latitude/longitude and area describe MERIT Hydro allocation, not original gauge metadata.",
        missing_value_rules=dict(text_tokens=sorted(MISSING_TEXT), numeric_sentinels=sorted(SENTINELS),
                                 nonfinite="blank", coordinates="enforce latitude/longitude bounds",
                                 area="positive only; nonpositive is blank", fallback="none"),
        validation_issues=issues, warnings=warnings,
        row_count_note="total_source_rows counts nonblank data rows; scanned_data_rows includes blank worksheet/table rows",
    )
    metadata["missing_original_fields"] = sorted(metadata["missing_original_fields"])
    output_file.parent.mkdir(parents=True, exist_ok=True)
    lock = output_file.parent / f".{output_file.stem}.station-list.lock"
    descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(descriptor)
    try:
        with tempfile.TemporaryDirectory(prefix=".station-list-", dir=output_file.parent) as folder:
            work = Path(folder)
            with (work / output_file.name).open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(active), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
            (work / metadata_file.name).write_text(json.dumps(metadata, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
            publish(work, output_file.parent, (output_file.name, metadata_file.name), overwrite)
    finally:
        lock.unlink()
    print(f"Station List generation completed\nSource: {input_file.name}\nProduct: {product}\n"
          f"Total stations: {len(rows)}\nUnique station IDs: {len(seen)}\n"
          f"Valid MERIT coordinates: {len(rows) - merit_coordinates}\n"
          f"Valid MERIT drainage areas: {len(rows) - missing['area_km2']}\n"
          f"Missing original GRDC metadata: {original_missing}\n"
          f"Missing original GRDC areas: {missing['area_GRDC']}\nDuplicate station IDs: 0")
    for warning in warnings:
        print(f"WARNING: {warning}")
    print(f"Output:\n  {output_file}\n  {metadata_file}")
    return rows, metadata


def column_number(value):
    if value in ("", "0"):
        return None
    try:
        column = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Column number must be a positive integer, 0 or empty") from exc
    if column < 1:
        raise argparse.ArgumentTypeError("Column number must be positive, 0 or empty")
    return column


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--sheet-name", default="Sheet1")
    parser.add_argument("--header-row", type=int, default=1)
    parser.add_argument("--data-start-row", type=int, default=3)
    parser.add_argument("--product", default="GRDC_2019")
    arguments = dict(station_id="id", latitude="lat", longitude="lon", area_km2="area", station_name="station-name",
                     river_name="river-name", country="country", lat_GRDC="lat-grdc", lon_GRDC="lon-grdc", area_GRDC="area-grdc")
    for field, flag in arguments.items():
        parser.add_argument(f"--col-{flag}", dest=field, type=column_number, required=field in REQUIRED, default=None)
    for flag in ("strict-validation", "overwrite"):
        parser.add_argument(f"--{flag}", choices=("true", "false"), default="false")
    parser.add_argument("--sort-ids", action="store_true")
    options = vars(parser.parse_args(argv))
    columns = {field: options.pop(field) for field in FIELDS}
    base = Path(__file__).resolve().parents[1]
    for flag in ("input", "output"):
        if not options[flag].is_absolute():
            options[flag] = base / options[flag]
    for flag in ("strict_validation", "overwrite"):
        options[flag] = options[flag] == "true"
    try:
        build_station_list(input_file=options.pop("input"), output_file=options.pop("output"), columns=columns, **options)
    except (ValueError, OSError, RuntimeError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
