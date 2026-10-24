"""Observation-only calendar windows and guarded hydrograph bundle publication."""
from pathlib import Path
import os
import shutil

import numpy as np

if __package__:
    from .metric_functions import valid_discharge
    from .align_timeseries import evaluation_dates
else:
    from metric_functions import valid_discharge
    from align_timeseries import evaluation_dates

CSV_FIELDS = ('station_id', 'station_name', 'river_name', 'area_km2',
              'selection_mode', 'selection_status', 'selected_start_date',
              'selected_end_date', 'selected_years', 'n_expected', 'n_valid_obs',
              'obs_coverage', 'first_year_coverage', 'second_year_coverage',
              'latest_valid_observation_date', 'evaluation_start_date',
              'evaluation_end_date', 'coverage_threshold', 'diagnostic_start_date',
              'diagnostic_end_date', 'detail_years', 'fallback_years')


def complete_years(dates):
    first, last = int(str(dates[0])[:4]), int(str(dates[-1])[:4])
    return [year for year in range(first, last + 1)
            if dates[0] <= np.datetime64(f'{year:04d}-01-01')
            and dates[-1] >= np.datetime64(f'{year:04d}-12-31')]


def date_slice(dates, start, end):
    return slice(int(dates.searchsorted(np.datetime64(start))),
                 int(dates.searchsorted(np.datetime64(end), side='right')))


def overview_period(dates, years):
    if type(years) is not int or years < 0:
        raise ValueError('OVERVIEW_YEARS must be a nonnegative integer')
    if years == 0:
        return str(dates[0]), str(dates[-1]), False
    available = complete_years(dates)
    if not available:
        # No complete year: use the actual evaluation dates, explicitly labeled.
        return str(dates[0]), str(dates[-1]), True
    chosen = available[-years:]
    return f'{chosen[0]:04d}-01-01', f'{chosen[-1]:04d}-12-31', False


def select_periods(dates, observation, stations, *, mode='auto', detail_years=2,
                   fallback_years=1, min_obs_coverage=.8, detail_start_date=None,
                   detail_end_date=None):
    if mode not in {'auto', 'fixed'}:
        raise ValueError('PERIOD_MODE must be auto or fixed')
    if type(detail_years) is not int or type(fallback_years) is not int or (detail_years, fallback_years) != (2, 1):
        raise ValueError('Currently DETAIL_YEARS=2 and FALLBACK_YEARS=1 are supported')
    if not np.isfinite(min_obs_coverage) or not 0 <= min_obs_coverage <= 1:
        raise ValueError('MIN_OBS_COVERAGE must be in 0..1')
    if observation.shape != (len(dates), len(stations)):
        raise ValueError('Observation axes disagree with date/station inventory')
    years = complete_years(dates)
    annual = {}
    for year in years:
        part = date_slice(dates, f'{year:04d}-01-01', f'{year:04d}-12-31')
        # One year-sized validity mask at a time, for all requested stations.
        annual[year] = (valid_discharge(observation[part]).sum(axis=0), part.stop - part.start)
    fixed_start = detail_start_date or str(dates[0])
    fixed_end = detail_end_date or str(dates[-1])
    if mode == 'fixed':
        requested = evaluation_dates(fixed_start, fixed_end)
        if requested[0] < dates[0] or requested[-1] > dates[-1]:
            raise ValueError('Fixed detail dates must be within the evaluation period')
    diagnostic = ((f'{years[-1]:04d}-01-01', f'{years[-1]:04d}-12-31')
                  if years else (str(dates[0]), str(dates[-1])))
    rows = {}
    for column, (ident, metadata) in enumerate(stations.items()):
        coverage = {year: float(counts[column] / days) for year, (counts, days) in annual.items()}
        # Compare counts against the fractional threshold without rounding displays.
        good = {year: counts[column] >= min_obs_coverage * days
                for year, (counts, days) in annual.items()}
        accepted = []
        if mode == 'auto':
            for year in reversed(years):
                if good[year] and good.get(year - 1, False):
                    accepted = [year - 1, year]
                    break
            if not accepted:
                accepted = next(([year] for year in reversed(years) if good[year]), [])
            status = 'two_year' if len(accepted) == 2 else 'one_year' if accepted else 'insufficient_obs'
            start = f'{accepted[0]:04d}-01-01' if accepted else ''
            end = f'{accepted[-1]:04d}-12-31' if accepted else ''
        else:
            status, start, end = 'fixed', fixed_start, fixed_end
            # Fixed dates can be partial years or span >2 years; count touched years.
            accepted = list(range(int(start[:4]), int(end[:4]) + 1))
        valid = valid_discharge(observation[:, column])
        last = np.flatnonzero(valid)
        row = {key: '' for key in CSV_FIELDS}
        row.update(station_id=ident, **{key: metadata.get(key, '') for key in ('station_name', 'river_name', 'area_km2')},
                   selection_mode=mode, selection_status=status, selected_start_date=start,
                   selected_end_date=end, selected_years=len(accepted),
                   latest_valid_observation_date=str(dates[last[-1]]) if last.size else '',
                   evaluation_start_date=str(dates[0]), evaluation_end_date=str(dates[-1]),
                   coverage_threshold=min_obs_coverage, detail_years=detail_years, fallback_years=fallback_years)
        if start:
            part = date_slice(dates, start, end)
            days = part.stop - part.start
            count = int(valid[part].sum())
            row.update(n_expected=days, n_valid_obs=count, obs_coverage=count / days)
            for key, year in zip(('first_year_coverage', 'second_year_coverage'), accepted[:2]):
                row[key] = coverage.get(year, '')
        else:
            row.update(diagnostic_start_date=diagnostic[0], diagnostic_end_date=diagnostic[1])
        rows[ident] = row
    return rows


def check_outputs(targets, inputs, overwrite):
    if len(set(targets)) != len(targets):
        raise ValueError('Hydrograph outputs must be distinct')
    for target in targets:
        if target.resolve() in inputs:
            raise ValueError('Hydrograph output overlaps an input file')
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise ValueError(f'Unsafe output target: {target}')
        if target.exists() and not overwrite:
            raise FileExistsError(f'Output exists and overwrite is disabled: {target}')


def publish_bundle(pairs, overwrite, work, obsolete=()):
    """Roll back ordinary publication errors; retain recovery files if rollback fails."""
    targets = [target for _, target in pairs] + list(obsolete)
    check_outputs(targets, set(), overwrite)
    backup = Path(work) / 'backup'
    backup.mkdir()
    saved, installed = {}, []
    for i, target in enumerate(targets):
        if target.exists():
            saved[target] = backup / str(i)
            shutil.copy2(target, saved[target])
    try:
        for source, target in pairs:
            if overwrite:
                os.replace(source, target)
            else:
                os.link(source, target)
            installed.append(target)
        for target in obsolete:
            if target.exists():
                target.unlink()
                installed.append(target)
    except BaseException:
        try:
            for target in reversed(installed):
                if target in saved:
                    os.replace(saved[target], target)
                else:
                    target.unlink()
        except BaseException as exc:
            # Move outside the temporary workspace before its automatic cleanup.
            recovery = Path(work).parent / (Path(work).name + '-recovery')
            shutil.move(str(backup), recovery)
            raise RuntimeError(f'Rollback failed; originals retained at {recovery}') from exc
        raise
