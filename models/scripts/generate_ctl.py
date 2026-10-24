#!/usr/bin/env python3
"""Generate daily surface-output GrADS descriptors from CaMa map metadata."""
from __future__ import annotations

import argparse
from datetime import date
import os
from pathlib import Path
import sys
import tempfile

import numpy as np

# Share the established map validation and the converter's CTL/time/file planner.
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from map.scripts.calc_subbasin import params
from models.scripts.grads_to_netcdf import read_ctl, plan_records, VARIABLE_METADATA

MONTHS = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()


def read_grid(map_dir):
    """Cross-check the native eight-value params and three-value mapdim files."""
    map_dir = Path(map_dir)
    for name in ('params.txt', 'mapdim.txt'):
        if not (map_dir / name).is_file():
            raise FileNotFoundError(f'Missing model map resource (MODEL_MAP_DIR): {map_dir / name}')
    grid = params(map_dir / 'params.txt')
    lines = [line.split('!!', 1)[0].strip()
             for line in (map_dir / 'mapdim.txt').read_text().splitlines()]
    try:
        dimensions = [float(line) for line in lines if line]
        layers = float([line.split('!!', 1)[0].strip()
                        for line in (map_dir / 'params.txt').read_text().splitlines()
                        if line.split('!!', 1)[0].strip()][2])
    except (ValueError, IndexError) as exc:
        raise ValueError('Malformed map metadata: expected one numeric value per line') from exc
    if (len(dimensions) != 3 or not np.isfinite(dimensions).all()
            or any(v < 1 or v != int(v) for v in dimensions)):
        raise ValueError('mapdim.txt must contain three positive integers')
    if dimensions != [grid[0], grid[1], layers]:
        raise ValueError('mapdim.txt disagrees with params.txt dimensions/layers')
    return grid


def ctl_text(grid, variable, start_date, end_date, *, interval='1dy',
             endian='little', yrev=True, undef='1.e20', binary_template='%VAR%%y4.bin'):
    if variable not in {'outflw', 'sfcelv'}:
        raise ValueError(f'Unsupported surface variable: {variable}')
    if interval != '1dy':
        raise ValueError('Only daily OUTPUT_INTERVAL=1dy is supported')
    if endian not in {'little', 'big'} or not isinstance(yrev, bool):
        raise ValueError('Expected endian little/big and boolean yrev')
    start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
    if start > end:
        raise ValueError('START_DATE must not be later than END_DATE')
    dset = binary_template.replace('%VAR%', variable)
    if not dset or any(c.isspace() for c in dset) or '\x00' in dset:
        raise ValueError('Binary template must be nonempty and contain no whitespace/NUL')
    if '%y4' not in dset:
        raise ValueError('Annual binary template must contain %y4')
    # Prevent injected directives in the single-token UNDEF field.
    if len(str(undef).split()) != 1:
        raise ValueError('UNDEF must be one numeric token')
    nx, ny, step, west, east, south, north = grid
    title, units, _ = VARIABLE_METADATA[variable]
    options = (['yrev'] if yrev else []) + [endian + '_endian', 'template']
    stamp = f'00Z{start.day:02d}{MONTHS[start.month - 1]}{start.year:04d}'
    return (f'dset {dset if dset.startswith(("/", "^")) else "^" + dset}\n'
            f'undef {undef}\ntitle {title} [{units}]\n'
            f'options {" ".join(options)}\n'
            f'xdef {nx} linear {west + step / 2:.15g} {step:.15g}\n'
            f'ydef {ny} linear {south + step / 2:.15g} {step:.15g}\n'
            f'zdef 1 linear 1 1\n'
            f'tdef {(end - start).days + 1} linear {stamp} 1dy\n'
            f'vars 1\n{variable} 0 99 {title} [{units}]\nendvars\n')


def validate_binary(ctl):
    last_year = (ctl.start.date().toordinal() + ctl.total_steps - 1)
    years = list(range(ctl.start.year, date.fromordinal(last_year).year + 1))
    _, counts = plan_records(ctl, years)
    failures = []
    for path, records in counts.items():
        expected = records * ctl.nx * ctl.ny * 4 * len(ctl.variables)
        if not path.is_file():
            failures.append(f'Missing binary: {path}')
        elif path.stat().st_size != expected:
            failures.append(f'Binary size mismatch: {path}: expected {expected} bytes '
                            f'({records} records), got {path.stat().st_size}')
    if failures:
        raise ValueError('\n'.join(failures))


def generate(map_dir, dataset_dir, experiments, variables, start_date, end_date, *,
             validate=False, overwrite=False, **settings):
    """Preflight every descriptor, then publish each complete file atomically."""
    grid = read_grid(map_dir)
    root = Path(dataset_dir).expanduser().resolve()
    experiments, variables = list(experiments), list(variables)
    if not experiments or not variables or len(set(experiments)) != len(experiments) or len(set(variables)) != len(variables):
        raise ValueError('Experiments and variables must be nonempty unique lists')
    if any(Path(e).name != e or e in {'.', '..'} for e in experiments):
        raise ValueError('Experiments must be simple directory names')
    prepared = []
    try:
        # Reject all existing targets before staging anything.
        for experiment in experiments:
            for variable in variables:
                if variable not in {'outflw', 'sfcelv'}:
                    raise ValueError(f'Unsupported surface variable: {variable}')
                target = root / experiment / f'{variable}.ctl'
                if target.is_symlink() or (target.exists() and not overwrite):
                    raise FileExistsError(f'CTL exists (set OVERWRITE=true): {target}')
        for experiment in experiments:
            for variable in variables:
                target = root / experiment / f'{variable}.ctl'
                text = ctl_text(grid, variable, start_date, end_date, **settings)
                target.parent.mkdir(parents=True, exist_ok=True)
                fd, name = tempfile.mkstemp(prefix='.generate-ctl-', dir=target.parent)
                temp = Path(name)
                prepared.append((temp, target))
                with os.fdopen(fd, 'w') as stream:
                    stream.write(text)
                ctl = read_ctl(temp)
                # A user-supplied DSET must never identify a descriptor as binary.
                _, sources = plan_records(ctl, [ctl.start.year])
                targets = {root / e / f'{v}.ctl' for e in experiments for v in variables}
                if any(source in targets or source == temp for source in sources):
                    raise ValueError('Binary template conflicts with a CTL output')
                if validate:
                    validate_binary(ctl)
        for temp, target in prepared:
            if overwrite:
                os.replace(temp, target)
            else:
                # Atomic create-without-clobber, including concurrent publishers.
                os.link(temp, target)
                temp.unlink()
            ctl = read_ctl(target)
            print(f'{target}: {ctl.nx}x{ctl.ny}, {ctl.total_steps} daily records; '
                  f'{ctl.dset}; {" ".join(sorted(ctl.options))}; undef={ctl.undef:g}')
        return [target for _, target in prepared]
    finally:
        for temp, _ in prepared:
            temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model-map-dir', '--map-dir', dest='map_dir', required=True, type=Path)
    parser.add_argument('--dataset-dir', required=True, type=Path)
    parser.add_argument('--experiments', required=True, nargs='+')
    parser.add_argument('--variables', required=True, nargs='+')
    parser.add_argument('--start-date', required=True)
    parser.add_argument('--end-date', required=True)
    parser.add_argument('--interval', default='1dy')
    parser.add_argument('--endian', choices=['little', 'big'], default='little')
    parser.add_argument('--yrev', choices=['true', 'false'], default='true')
    parser.add_argument('--undef', default='1.e20')
    parser.add_argument('--binary-template', default='%VAR%%y4.bin')
    parser.add_argument('--validate-binary', action='store_true')
    parser.add_argument('--overwrite', action='store_true')
    args = vars(parser.parse_args())
    args['validate'] = args.pop('validate_binary')
    args['yrev'] = args['yrev'] == 'true'
    try:
        generate(**args)
    except (ValueError, OSError, OverflowError) as exc:
        parser.exit(1, f'ERROR: {exc}\n')


if __name__ == '__main__':
    main()
