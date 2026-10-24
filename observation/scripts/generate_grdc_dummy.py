"""Deterministic GRDC-format artificial discharge; original files are read-only."""
from __future__ import annotations

import argparse
from datetime import date, timedelta
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import tempfile

import numpy as np

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.converters.grdc import read_station
from scripts.convert import read_selection

VERSION = 'grdc-dummy-10day-v1'
NOTICE = 'Artificial test discharge derived from GRDC observations; not suitable for scientific evaluation.'
SUMMARY = 'generation_summary.json'
DAYS = tuple(date(1990, 1, 1) + timedelta(days=i) for i in range(365))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def valid(value):
    return np.isfinite(value) and value >= 0


def annual_values(gauge, year):
    # Month/day mapping drops February 29 without shifting March--December.
    return np.asarray([gauge.values.get(date(year, d.month, d.day), np.nan)
                       for d in DAYS], dtype='f8')


def generate_values(gauge, seed, noise, min_fraction):
    years = sorted({d.year for d in gauge.values})
    counts = {y: int(sum(valid(v) for v in annual_values(gauge, y))) for y in years}
    eligible = [y for y in years if counts[y] >= max(1, math.ceil(365 * min_fraction))]
    chosen = min(eligible, key=lambda y: (-counts[y], y != 1990, y)) if eligible else None
    if 1990 in years:
        mask_values, mask_source = annual_values(gauge, 1990), 'original_1990'
    elif chosen is not None:
        mask_values, mask_source = annual_values(gauge, chosen), 'selected_source_year_month_day'
    else:
        mask_values, mask_source = np.full(365, np.nan), 'no_usable_source_year'
    available = np.asarray([valid(v) for v in mask_values])
    values = np.full(365, np.nan)
    # ID-dependent streams are stable under changes to station order/subsets.
    words = np.frombuffer(hashlib.sha256(gauge.station_id.encode('ascii')).digest(), dtype='<u4')
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, *map(int, words)])))
    sigma = math.sqrt(math.log1p(noise * noise))
    source = annual_values(gauge, chosen) if chosen is not None else np.full(365, np.nan)
    blocks = 0
    for start in range(0, 365, 10):
        stop = min(start + 10, 365)
        candidates = source[start:stop]
        candidates = candidates[np.isfinite(candidates) & (candidates >= 0)]
        if not len(candidates) or not available[start:stop].any():
            continue
        value = float(rng.choice(candidates)) * float(rng.lognormal(-sigma * sigma / 2, sigma))
        if not np.isfinite(value) or value < 0 or value > np.finfo('f4').max:
            raise ValueError(f'Unrepresentable dummy discharge: station {gauge.station_id}, block {start // 10 + 1}')
        values[start:stop] = np.where(available[start:stop], value, np.nan)
        blocks += 1
    result = dict(source_year=chosen, source_year_valid_days=counts.get(chosen, 0),
                  mask_source=mask_source, total_blocks=37, generated_blocks=blocks,
                  available_mask_days=int(available.sum()), valid_days=int(np.isfinite(values).sum()),
                  missing_days=int((~np.isfinite(values)).sum()),
                  additional_missing_days=int((available & ~np.isfinite(values)).sum()),
                  status='generated' if chosen is not None else 'insufficient_source_year')
    return values, result


def write_raw(source, destination, values, result):
    original = source.read_bytes().decode('latin-1')
    newline = '\r\n' if '\r\n' in original else '\n'
    lines = original.splitlines()
    header_end = next(i for i, line in enumerate(lines) if line.strip().lower().startswith('yyyy-mm-dd;'))
    header = lines[:header_end]
    replacements = {'title': 'ARTIFICIAL GRDC-FORMAT TEST DISCHARGE',
                    'time series': '1990-01 - 1990-12', 'no. of years': '1', 'data lines': '365'}
    for i, line in enumerate(header):
        m = re.match(r'^(#\s*([^:]+):\s*).*$', line)
        if m and m[2].strip().lower() in replacements:
            header[i] = m[1] + replacements[m[2].strip().lower()]
    missing = re.search(r'missing values are indicated by\s*:?\s*(-?\d+(?:\.\d+)?)', original[:original.index(lines[header_end])], re.I)
    sentinel = missing[1] if missing else '-999.000'
    if float(sentinel) >= 0 or not np.isfinite(float(sentinel)):
        raise ValueError('Dummy output requires a finite negative GRDC missing sentinel')
    header.extend([f'# Dummy data notice: {NOTICE}', f'# Dummy generation method: {VERSION}',
                   f'# Dummy selected source year: {result["source_year"]}', lines[header_end]])
    clock = next((line.split(';')[1] for line in lines[header_end + 1:]
                  if line.strip() and not line.lstrip().startswith('#')), '--:--')
    records = [f'{d.isoformat()};{clock}; {v:.6f}' if np.isfinite(v)
               else f'{d.isoformat()};{clock}; {sentinel}' for d, v in zip(DAYS, values)]
    destination.write_bytes((newline.join([*header, *records]) + newline).encode('latin-1'))


def generate(input_dir, output_dir, station_list, *, seed=1990, noise=.15,
             min_valid_fraction=.8, overwrite=False):
    input_dir, output_dir = Path(input_dir).resolve(), Path(output_dir).absolute()
    if output_dir.is_symlink():
        raise ValueError('Refusing a symlink dummy output directory')
    output = output_dir.resolve()
    if input_dir == output or input_dir in output.parents or output in input_dir.parents:
        raise ValueError('Original and dummy directories must be separate, non-nested paths')
    if seed < 0 or not np.isfinite(noise) or noise < 0 or not 0 <= min_valid_fraction <= 1:
        raise ValueError('Require nonnegative seed/noise and minimum valid fraction in [0,1]')
    if not input_dir.is_dir():
        raise FileNotFoundError(f'Original raw directory is unavailable: {input_dir}')
    selection_hash = digest(station_list)
    selection = read_selection(station_list)
    ids = [row['station_id'] for row in selection]
    sources = {ident: input_dir / f'{ident}_Q_Day.Cmd.txt' for ident in ids}
    if not any(p.is_file() for p in sources.values()):
        raise ValueError('No requested source files are available')
    if any(p.is_symlink() for p in sources.values()):
        raise ValueError('Symlink source files are not supported')
    if output_dir.exists():
        if not overwrite:
            raise FileExistsError(f'Dummy output exists: {output_dir}')
        previous = json.loads((output_dir / SUMMARY).read_text())
        allowed = {SUMMARY, *previous['output_sha256']}
        if any(p.is_symlink() or not p.is_file() or p.name not in allowed for p in output_dir.iterdir()):
            raise ValueError('Refusing to replace foreign artifacts in dummy output')
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    lock = output_dir.parent / f'.dummy-generate-{output_dir.name}.lock'
    lock.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix='.dummy-stage-', dir=output_dir.parent) as temporary:
            staged = Path(temporary) / 'dummy_raw'
            staged.mkdir()
            stats, hashes, outputs = {}, {}, {}
            for ident, path in sources.items():
                if not path.is_file():
                    stats[ident] = dict(status='missing_source_file', source_year=None, mask_source='no_source_file',
                                        total_blocks=37, generated_blocks=0, valid_days=0, missing_days=365,
                                        available_mask_days=0, additional_missing_days=0)
                    continue
                hashes[path.name] = digest(path)
                gauge = read_station(path)
                if gauge.station_id != ident:
                    raise ValueError(f'Station ID differs from selected filename: {path.name}')
                values, stats[ident] = generate_values(gauge, seed, noise, min_valid_fraction)
                write_raw(path, staged / path.name, values, stats[ident])
                outputs[path.name] = digest(staged / path.name)
            if any(digest(input_dir / name) != value for name, value in hashes.items()):
                raise ValueError('An original source changed during generation')
            if digest(station_list) != selection_hash:
                raise ValueError('The station selection changed during generation')
            summary = dict(method=VERSION, notice=NOTICE, seed=seed, rng='PCG64; per-station SHA256/SeedSequence',
                           numpy_version=np.__version__, noise_cv=noise, noise_distribution='mean-one lognormal',
                           block_days=10, target_year=1990, min_valid_fraction=min_valid_fraction,
                           input_dir=str(input_dir), output_dir=str(output_dir),
                           station_order=ids, stations=stats, input_sha256=hashes, output_sha256=outputs,
                           selection_sha256=selection_hash, redistribution_clearance='not established')
            (staged / SUMMARY).write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n', encoding='utf-8')
            backup = Path(temporary) / 'previous'
            if output_dir.exists():
                output_dir.rename(backup)
            try:
                staged.rename(output_dir)
            except BaseException:
                if backup.exists():
                    backup.rename(output_dir)
                raise
            return summary
    finally:
        lock.rmdir()


def main(argv=None):
    parser = argparse.ArgumentParser(description=NOTICE)
    for name in ('input-dir', 'output-dir', 'station-list'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--seed', type=int, default=1990)
    parser.add_argument('--noise', type=float, default=.15)
    parser.add_argument('--min-valid-fraction', type=float, default=.8)
    parser.add_argument('--overwrite', choices=['true', 'false'], default='false')
    args = parser.parse_args(argv)
    try:
        summary = generate(args.input_dir, args.output_dir, args.station_list, seed=args.seed,
                           noise=args.noise, min_valid_fraction=args.min_valid_fraction,
                           overwrite=args.overwrite == 'true')
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f'ERROR: {exc}\n')
    stats = summary['stations'].values()
    print(f'Artificial stations={len(summary["stations"])}; files={len(summary["output_sha256"])}; '
          f'valid days={sum(s["valid_days"] for s in stats)}; output={args.output_dir}')


if __name__ == '__main__':
    main()
