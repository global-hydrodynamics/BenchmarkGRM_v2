#!/usr/bin/env python3
"""Paginated diagnostic hydrographs; reuse daily alignment and saved metrics."""
import argparse
import csv
from collections import Counter
from dataclasses import dataclass
import os
from pathlib import Path
import sys
import tempfile
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from netCDF4 import Dataset
import numpy as np

if __package__:
    from .align_timeseries import add_station_metadata, align_daily, evaluation_dates, read_daily
    from .metric_functions import valid_discharge
    from .improvement_functions import REGISTRY, VERSION
    from .calc_improvement import validate_experiments, source_digest
    from .hydrograph_periods import (select_periods, overview_period, date_slice,
                                     CSV_FIELDS, check_outputs, publish_bundle)
    from .output_writers import validate_product
else:
    from align_timeseries import add_station_metadata, align_daily, evaluation_dates, read_daily
    from metric_functions import valid_discharge
    from improvement_functions import REGISTRY, VERSION
    from calc_improvement import validate_experiments, source_digest
    from hydrograph_periods import (select_periods, overview_period, date_slice,
                                    CSV_FIELDS, check_outputs, publish_bundle)
    from output_writers import validate_product

METRIC_ROWS = (("Bias (m³/s)", "bias"), ("RMSE (m³/s)", "rmse"),
               ("Correlation (r)", "correlation"), ("NSE", "NS"), ("KGE", "kge"),
               ("Valid paired days", "n_valid_pairs"),
               ("Observation missing fraction", "missing_rate_obs"))
COLORS = ("#666666", "#0072B2", "#C43C39")
LABELS = ("GRDC Observation", "NAT", "LEV")
LAYOUTS = {1: (1, 1), 2: (2, 1), 4: (2, 2), 6: (3, 2), 12: (4, 3)}
PERFORMANCE_SORTS = {"nse": "NS", "kge": "kge", "rmse": "rmse", "bias": "bias"}
SORT_KEYS = ("original", "area", *PERFORMANCE_SORTS, "missing", "imi")


def validate_options(stations_per_page, sort_by, sort_order, sort_experiment, experiments=None, sort_metric="NS"):
    if type(stations_per_page) is not int or stations_per_page not in LAYOUTS:
        raise ValueError("STATIONS_PER_PAGE must be one of 1, 2, 4, 6, 12")
    if sort_by not in SORT_KEYS:
        raise ValueError("SORT_BY must be original, area, nse, kge, rmse, bias, missing or imi")
    if sort_order not in ("asc", "desc"):
        raise ValueError("SORT_ORDER must be asc or desc")
    if sort_experiment not in (experiments or ("nat", "lev")):
        raise ValueError("SORT_EXPERIMENT must name a configured experiment")
    if sort_by == "imi" and (sort_metric not in REGISTRY or not REGISTRY[sort_metric].supported):
        raise ValueError("SORT_METRIC must be a supported IMI metric")
    if sort_by == "imi" and experiments and sort_experiment == experiments[0]:
        raise ValueError("IMI sorting requires a comparison experiment")


def sort_stations(data, sort_by="original", sort_order="asc", sort_experiment="nat", sort_metric="NS"):
    validate_options(1, sort_by, sort_order, sort_experiment, data.experiments or None, sort_metric)
    if sort_by == "original":
        return list(data.stations)
    source_index = data.experiments.index(sort_experiment) if data.experiments else (0 if sort_experiment == "nat" else 1)
    source = data.metrics[source_index]
    if sort_by == "imi" and not data.improvements:
        raise ValueError("Saved comparison results required for IMI sorting; run s12 first")

    def key(ident):
        if sort_by == "area":
            value = number(data.stations[ident].get("area_km2"))
        elif sort_by == "missing":
            # Observation missing fraction is experiment-independent. Prefer the
            # NAT CSV, falling back to LEV only when the NAT value is unavailable.
            value = number(data.metrics[0].get(ident, {}).get("missing_rate_obs"))
            if not np.isfinite(value):
                value = number(data.metrics[1].get(ident, {}).get("missing_rate_obs"))
        elif sort_by == "imi":
            value = number(data.improvements[source_index-1].get(ident, {}).get(sort_metric+'_imi')) if source_index else np.nan
        else:
            value = number(source.get(ident, {}).get(PERFORMANCE_SORTS[sort_by]))
            if sort_by == "bias": value = abs(value)
        missing = not np.isfinite(value)
        return missing, 0 if missing else (-value if sort_order == "desc" else value), ident

    return sorted(data.stations, key=key)


def configuration_suffix(stations_per_page, sort_by, sort_order, sort_experiment, sort_metric="NS", experiments=None):
    validate_options(stations_per_page, sort_by, sort_order, sort_experiment, experiments, sort_metric)
    suffix = f"{stations_per_page}pp_{sort_by}"
    if sort_by in PERFORMANCE_SORTS or sort_by == "imi": suffix += f"_{sort_experiment}"
    if sort_by == "imi": suffix += f"_{sort_metric}"
    if sort_by != "original": suffix += f"_{sort_order}"
    return suffix


def read_rows(path, required):
    """Read named fields in standard/legacy Station Lists or other station CSVs.

    Column order and optional metadata do not affect exact IDs or row order;
    never let type inference drop leading zeros.
    """
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not set(required) <= set(fields):
            raise ValueError(f"CSV requires unique columns including {required}: {path}")
        rows = {}
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Malformed CSV: {path}")
            ident = row["station_id"]
            if not ident or ident != ident.strip() or ident in rows:
                raise ValueError(f"Empty, duplicate or ambiguous station ID in {path}: {ident!r}")
            rows[ident] = row
    if not rows:
        raise ValueError(f"Empty station CSV: {path}")
    return rows


def number(value):
    try:
        result = float(value)
        return result if np.isfinite(result) else np.nan
    except (ValueError, TypeError):
        return np.nan


def display(value, integer=False):
    value = number(value)
    if not np.isfinite(value):
        return "N/A"
    return str(int(value)) if integer else f"{value:,.3g}"


def coordinate(value):
    value = number(value)
    return f"{value:.4f}" if np.isfinite(value) else "N/A"


def label(value):
    return str(value) if value is not None and str(value).strip() else "N/A"


@dataclass
class Hydrographs:
    dates: np.ndarray
    stations: dict
    values: np.ndarray  # (series: observation/NAT/LEV, date, requested station)
    metrics: tuple
    alignment: tuple
    experiments: tuple = ()
    improvements: tuple = ()
    colors: tuple = ()


def prepare(*, obs_file, obs_stations_file, station_list, start_date, end_date, obs_product,
            nat_file=None, lev_file=None, nat_metrics=None, lev_metrics=None,
            nat_experiment=None, lev_experiment=None, baseline=None, compare=None,
            model_files=None, metrics_files=None, improvement_files=None, values_file=None):
    legacy = baseline is None
    if legacy:
        experiments=(nat_experiment, lev_experiment)
        model_files=(nat_file, lev_file); metrics_files=(nat_metrics, lev_metrics)
    else:
        validate_experiments(baseline, compare)
        experiments=(baseline,*compare)
        if len(model_files or [])!=len(experiments) or len(metrics_files or [])!=len(experiments):
            raise ValueError('One model and Metrics file per configured experiment is required')
        if len(improvement_files or [])!=len(compare):
            raise ValueError('Saved comparison results required; run s12 Improvement first')
    dates=evaluation_dates(start_date,end_date);selection=read_rows(station_list,('station_id',))
    metrics=[]
    for name,path in zip(experiments,metrics_files):
        if not Path(path).is_file():raise FileNotFoundError(f'{name} Metrics CSV missing: {path}; run daily Metrics first')
        rows=read_rows(path,('station_id','start_date','end_date','n_expected',*(key for _,key in METRIC_ROWS)))
        for row in rows.values():
            if (row['start_date'],row['end_date'])!=(start_date,end_date) or number(row['n_expected'])!=len(dates):
                raise ValueError('Metrics period differs from requested plot period; rerun daily Metrics')
        metrics.append(rows)
    improvements=[]
    if not legacy:
        for index,path in enumerate(improvement_files):
            path=Path(path)
            if not path.is_file() or not path.with_suffix('.nc').is_file():
                raise FileNotFoundError(f'Saved comparison results missing: {path}; run s12 Improvement first')
            with Dataset(path.with_suffix('.nc')) as ds:
                expected=dict(baseline_experiment=baseline,comparison_experiment=compare[index],observation_product=obs_product,
                              start_date=start_date,end_date=end_date,imi_definition_version=VERSION,
                              baseline_csv_sha256=source_digest(metrics_files[0]),comparison_csv_sha256=source_digest(metrics_files[index+1]))
                if any(getattr(ds,key,None)!=value for key,value in expected.items()):
                    raise ValueError('Saved IMI provenance is incompatible or stale; run s12 Improvement first')
            rows=read_rows(path,('station_id',*(name+'_imi' for name in REGISTRY)))
            if set(rows)!=set(metrics[0]):raise ValueError('IMI station IDs differ from baseline Metrics')
            for row in rows.values():
                if any(row.get(key)!=value for key,value in dict(baseline_experiment=baseline,comparison_experiment=compare[index],observation_product=obs_product,start_date=start_date,end_date=end_date).items()):
                    raise ValueError('Saved IMI CSV pair/period metadata mismatch; run s12 first')
            improvements.append(rows)
    observation=read_daily(obs_file,'observation',dates);add_station_metadata(observation,obs_stations_file)
    obs_lookup={ident:i for i,ident in enumerate(observation.station_ids)}
    shape = (1 + len(experiments), len(dates), len(selection))
    values = (np.memmap(values_file, dtype='f8', mode='w+', shape=shape)
              if values_file is not None else np.empty(shape, dtype='f8'))
    values[:] = np.nan
    alignment=[observation.provenance['daily_alignment_rule']]

    def store(series, role):
        # read_daily owns the approved physical-date correction. Join exact IDs
        # once per source and copy in modest time blocks, without full align arrays.
        lookup = {ident: i for i, ident in enumerate(series.station_ids)}
        output_columns = [i for i, ident in enumerate(selection) if ident in lookup]
        input_columns = [lookup[ident] for ident in selection if ident in lookup]
        _, out_rows, in_rows = np.intersect1d(dates, series.dates, return_indices=True)
        for first in range(0, len(out_rows), 64):
            outgoing, incoming = out_rows[first:first+64], in_rows[first:first+64]
            block = series.values[np.ix_(incoming, input_columns)]
            block[~valid_discharge(block)] = np.nan
            values[role][np.ix_(outgoing, output_columns)] = block

    store(observation, 0)
    # Metadata is retained, but release the full observation buffer before models.
    observation.values = np.empty((0, 0))
    for role,(path,experiment) in enumerate(zip(model_files,experiments),start=1):
        simulation=read_daily(path,'simulation',dates)
        if simulation.provenance.get('model_experiment',experiment)!=experiment:raise ValueError('experiment disagrees with extraction metadata')
        if simulation.provenance.get('observation_product',obs_product)!=obs_product:raise ValueError('observation product disagrees with extraction metadata')
        store(simulation, role)
        alignment.append(simulation.provenance['daily_alignment_rule'])
        del simulation
    stations={}
    for ident,selected in selection.items():
        # The optional plot list controls IDs/order only. Names, coordinates and
        # area must come from s12 metadata, including its missing values; never
        # fill missing GRDC metadata with catalogue/MERIT fields from that list.
        metadata = dict(observation.metadata[obs_lookup[ident]]) if ident in obs_lookup else {}
        metadata['station_id'] = ident
        if ident not in obs_lookup:
            metadata['metadata_status'] = 'missing_observation_station'
        stations[ident]=metadata
    palette=('#009E73','#CC79A7','#E69F00','#6A51A3','#56B4E9')
    colors=[COLORS[0],COLORS[1]]
    red=next((name for name in experiments[1:] if name in ('lev','glb_15min_lev')),experiments[1])
    extra=sorted(name for name in experiments[1:] if name!=red)
    for name in experiments[1:]:
        colors.append(COLORS[2] if name==red else palette[extra.index(name)%len(palette)])
    return Hydrographs(dates,stations,values,tuple(metrics),tuple(alignment),
                       () if legacy else tuple(experiments),tuple(improvements),() if legacy else tuple(colors))


def labels(data):
    return ('GRDC Observation',*(f'{alias}: {name}' for alias,name in zip(metric_labels(data),data.experiments))) if data.experiments else LABELS


def metric_labels(data):
    return ('B',*(f'C{i+1}' for i in range(len(data.metrics)-1))) if data.experiments else ('NAT','LEV')


def signed(value, dense=False):
    value=number(value)
    return (f'{value:+.2g}' if dense else f'{value:+.3g}') if np.isfinite(value) else 'N/A'


def table_cells(data, ident):
    rows=[]
    for title,key in (*METRIC_ROWS, *((('Normalized RMSE','rmse_nor'),) if data.improvements else ())):
        cells=[title,display(data.metrics[0].get(ident,{}).get(key),integer=key=='n_valid_pairs')]
        for index,source in enumerate(data.metrics[1:]):
            cells.append(display(source.get(ident,{}).get(key),integer=key=='n_valid_pairs'))
            if data.improvements:cells.append(signed(data.improvements[index].get(ident,{}).get(key+'_imi')))
        rows.append(cells)
    return rows


def window(data, period=None):
    if period is None:
        return data.dates, slice(None), ''
    diagnostic = period['selection_status'] == 'insufficient_obs'
    start = period['diagnostic_start_date'] if diagnostic else period['selected_start_date']
    end = period['diagnostic_end_date'] if diagnostic else period['selected_end_date']
    part = date_slice(data.dates, start, end)
    note = ('No qualifying observation period; diagnostic ' if diagnostic else 'Hydrograph: ')
    return data.dates[part], part, f'{note}{start} to {end}'


def draw_page(data, column, ident, period=None):
    metadata = data.stations[ident]
    dates, part, period_label = window(data, period)
    fig = Figure(figsize=(297 / 25.4, 210 / 25.4))
    # TrueType text remains selectable, and plotted curves remain vector paths.
    title = f"GRDC {ident}  |  {label(metadata.get('station_name'))}"
    fig.text(.06, .945, textwrap.fill(title, 86), fontsize=15, weight='bold', va='top')
    basin = metadata.get('basin_name') or metadata.get('basin_group') or metadata.get('basin')
    river = textwrap.shorten(label(metadata.get('river_name')), width=57, placeholder='...')
    lines = [f"River: {river}", f"Basin / group: {textwrap.shorten(label(basin), width=57, placeholder='...')}",
             f"Latitude: {coordinate(metadata.get('latitude'))}°   Longitude: {coordinate(metadata.get('longitude'))}°",
             f"Upstream area: {display(metadata.get('area_km2'))} km²",
             f"Observation period: {label(metadata.get('start_time'))} to {label(metadata.get('end_time'))}",
             f"Metrics / IMI: {data.dates[0]} to {data.dates[-1]}"]
    fig.text(.06, .845, '\n'.join(lines), fontsize=9.5, va='top', linespacing=1.6)
    table_ax = fig.add_axes([.50 if data.improvements else .575, .635, .44 if data.improvements else .365, .225]); table_ax.axis('off')
    table = table_ax.table(cellText=table_cells(data, ident), colLabels=(['Metric',metric_labels(data)[0]] + [label for i,name in enumerate(metric_labels(data)[1:]) for label in ((name,'IMI '+name) if data.improvements else (name,))]),
                           colWidths=([.38]+[.62/(len(table_cells(data,ident)[0])-1)]*(len(table_cells(data,ident)[0])-1)), cellLoc='right', loc='center', bbox=[0, 0, 1, 1])
    table.auto_set_font_size(False); table.set_fontsize((7 if len(data.metrics)<=3 else 6) if data.improvements else 8.5)
    for (row, col), cell in table.get_celld().items():
        cell.set_edgecolor('#D0D5DA'); cell.set_linewidth(.5)
        if row == 0:
            cell.set_facecolor('#EAF0F5'); cell.set_text_props(weight='bold')
        if col == 0: cell.set_text_props(ha='left')
    statuses = [f"{name}: {rows.get(ident, {}).get('status') or 'Metrics unavailable'}"
                for name, rows in zip(metric_labels(data), data.metrics)]
    fig.text(.50 if data.improvements else .575, .608, '\n'.join(statuses), fontsize=8.2, va='top')
    ax = fig.add_axes([.09, .14, .85, .395])
    series = data.values[:, part, column]
    for curve, color, name in zip(series, data.colors or COLORS, labels(data)):
        ax.plot(dates, curve, color=color, label=name, linewidth=1.2)
    maximum = np.nanmax(series) if np.isfinite(series).any() else 0
    ax.set_ylim(0, maximum * 1.05 if maximum > 0 else 1)
    ax.set_xlim(dates[0], dates[-1] if len(dates) > 1 else dates[0] + np.timedelta64(1, 'D'))
    locator = mdates.MonthLocator(interval=2 if len(dates) > 366 else 1) if len(dates) <= 740 else mdates.AutoDateLocator(minticks=5, maxticks=12)
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b' if len(dates) <= 366 else '%b\n%Y'))
    if period_label:
        ax.set_title(period_label, fontsize=9)
    ax.set_ylabel('Discharge (m³/s)', fontsize=10)
    ax.set_xlabel('Physical daily date', fontsize=9)
    ax.tick_params(labelsize=9); ax.grid(True, color='#D9DDE0', linewidth=.5)
    if data.improvements:
        fig.legend(handles=[Line2D([],[],color=color,label=name) for color,name in zip(data.colors,labels(data))],
                   loc='upper center',bbox_to_anchor=(.5,.905),ncol=min(3,len(labels(data))),frameon=False,fontsize=8)
    else:
        ax.legend(loc='lower left',bbox_to_anchor=(0,1.02),ncol=3,frameon=False,fontsize=9)
    unavailable = [f"{'Observation' if i == 0 else labels(data)[i]} unavailable"
                   for i, curve in enumerate(series) if not np.isfinite(curve).any()]
    if unavailable:
        ax.text(.99, .97, '\n'.join(unavailable), transform=ax.transAxes, ha='right', va='top',
                fontsize=9, bbox=dict(facecolor='white', alpha=.9, edgecolor='none'))
    fig.text(.06, .055, 'Daily Metrics alignment and validity reused; gaps retained; no interpolation.', fontsize=8, color='#555555')
    fig.text(.94, .055, f'{column + 1} / {len(data.stations)}', ha='right', fontsize=8)
    return fig


def compact(value):
    value = number(value)
    return f"{value:.2g}" if np.isfinite(value) else "N/A"


def draw_grid_page(data, station_page, columns, stations_per_page, page, pages, configuration, periods=None):
    """All panel elements occupy explicit grid rows; one legend per page."""
    nrows, ncols = LAYOUTS[stations_per_page]
    fig = Figure(figsize=(297 / 25.4, 210 / 25.4))
    dense = stations_per_page >= 6
    smallest = stations_per_page == 12
    title_font = 6.8 if smallest else (8.3 if dense else 10)
    tick_font = 6 if smallest else (7 if dense else 8)
    metric_font = 5.8 if smallest else (6.8 if dense else 8)
    fig.text(.055, .965, f"Daily discharge | {'Metrics / IMI: ' if periods else ''}{data.dates[0]} to {data.dates[-1]}", fontsize=11, weight='bold', va='top')
    fig.text(.98, .965, configuration, fontsize=8, ha='right', va='top')
    fig.legend(handles=[Line2D([], [], color=color, linewidth=1.3, label=name)
                        for color, name in zip(data.colors or COLORS, labels(data))],
               loc='upper center', bbox_to_anchor=(.5, .945), ncol=min(4,len(labels(data))), frameon=False, fontsize=9)
    grid = fig.add_gridspec(nrows, ncols, left=.065, right=.975, bottom=.075, top=.875,
                           wspace=.23, hspace=.30 if dense else .25)
    for position, ident in enumerate(station_page):
        row, col = divmod(position, ncols)
        metric_height=min(.45,max(.19,.095*len(data.metrics)))
        ratios = ([.18,metric_height,.82-metric_height] if smallest else [.16,metric_height,.84-metric_height]) if dense else [.20,max(.20,metric_height),.80-max(.20,metric_height)]
        if periods:
            # A dedicated period row prevents diagnostic labels overlapping scores.
            ratios = [ratios[0], ratios[1], .13, ratios[2] - .13]
        cell = grid[row, col].subgridspec(len(ratios), 1, height_ratios=ratios, hspace=.05)
        heading = fig.add_subplot(cell[0]); heading.axis('off')
        dates, part, period_label = window(data, periods[ident] if periods else None)
        metadata = data.stations[ident]
        title = f"GRDC {ident} | {label(metadata.get('station_name'))}"
        width = 47 if smallest else (65 if ncols == 2 else 125)
        heading_title = (textwrap.shorten(title, width=width, placeholder='...') +
                         f"\nArea: {display(metadata.get('area_km2'))} km²") if dense else textwrap.fill(title, width)
        heading.text(0, 1, heading_title, fontsize=title_font, weight='bold', va='top')
        if not dense:
            river = textwrap.shorten(label(metadata.get('river_name')), width=50 if ncols == 2 else 85, placeholder='...')
            heading.text(0, .05, f"River: {river}  |  Area: {display(metadata.get('area_km2'))} km²", fontsize=7.5, va='bottom')
        metrics_ax = fig.add_subplot(cell[1]); metrics_ax.axis('off')
        for index, (name, rows) in enumerate(zip(metric_labels(data), data.metrics)):
            values = rows.get(ident, {})
            content = (f"{name}  NSE {compact(values.get('NS'))}  KGE {compact(values.get('kge'))}"
                       f"  RMSE {compact(values.get('rmse'))}  Bias {compact(values.get('bias'))}")
            if data.improvements:
                content=f"{name} NSE {compact(values.get('NS'))} KGE {compact(values.get('kge'))}"
                if index:
                    imi=data.improvements[index-1].get(ident,{})
                    content+=f"  IMI NSE {signed(imi.get('NS_imi'),True)} KGE {signed(imi.get('kge_imi'),True)}"
                if not dense:content+=f" RMSE {compact(values.get('rmse'))}"
            elif not dense:content+=f"  Pairs {display(values.get('n_valid_pairs'), integer=True)}"
            metrics_ax.text(0,1-index/len(data.metrics),content,fontsize=metric_font,va='top')
        if periods:
            period_ax = fig.add_subplot(cell[2]); period_ax.axis('off')
            period_text = period_label.replace('No qualifying observation period; diagnostic ',
                                                'No qualifying observation period\nDiagnostic: ')
            period_ax.text(.5, .5, period_text, ha='center', va='center',
                           fontsize=5.3 if smallest else (6 if dense else 7))
        ax = fig.add_subplot(cell[3] if periods else cell[2])
        series = data.values[:, part, columns[ident]]
        for curve, color in zip(series, data.colors or COLORS):
            ax.plot(dates, curve, color=color, linewidth=.75 if smallest else 1)
        maximum = np.nanmax(series) if np.isfinite(series).any() else 0
        ax.set_ylim(0, maximum * 1.05 if maximum > 0 else 1)
        ax.set_xlim(dates[0], dates[-1] if len(dates) > 1 else dates[0] + np.timedelta64(1, 'D'))
        if len(dates) <= 740:
            interval = (6 if smallest else (4 if dense else 2)) if len(dates) > 366 else (3 if smallest else (2 if dense else 1))
            ax.xaxis.set_major_locator(mdates.MonthLocator(interval=interval))
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%b' if len(dates) <= 366 else '%b\n%Y'))
        else:
            ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=3, maxticks=4 if smallest else 6))
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %Y'))
        ax.tick_params(labelsize=tick_font, length=2, pad=2)
        ax.yaxis.get_offset_text().set_fontsize(tick_font)
        ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(nbins=3 if smallest else 4))
        ax.grid(True, color='#D9DDE0', linewidth=.4)
        unavailable = [f"{'Observation' if i == 0 else labels(data)[i]} unavailable"
                       for i, curve in enumerate(series) if not np.isfinite(curve).any()]
        if data.improvements:
            unavailable=['Observation unavailable'] if not np.isfinite(series[0]).any() else []
            missing_models=[alias for alias,curve in zip(metric_labels(data),series[1:]) if not np.isfinite(curve).any()]
            if missing_models:unavailable.append('Unavailable: '+', '.join(missing_models))
        statuses = [rows.get(ident, {}).get('status') or 'Metrics unavailable' for rows in data.metrics]
        if len(set(statuses))==1 and statuses[0]!='ok':
            unavailable.append('/'.join(metric_labels(data))+': '+statuses[0])
        elif len(set(statuses))>1:
            unavailable.extend(f"{name}: {status}" for name, status in zip(metric_labels(data), statuses) if status != 'ok')
        if unavailable:
            ax.text(.99, .97, '\n'.join(unavailable), transform=ax.transAxes, ha='right', va='top',
                    fontsize=5.8 if smallest else 7,
                    bbox=dict(facecolor='white', alpha=.9, edgecolor='none'))
    fig.text(.065, .025, 'Physical daily dates; discharge, RMSE and Bias: m³/s. Missing values remain gaps.',
             fontsize=7, color='#555555')
    fig.text(.975, .025, f'{page} / {pages}', ha='right', fontsize=8)
    return fig


def draw_overview_page(data, station_page, columns, stations_per_page, page, pages,
                       configuration, start, end, partial_fallback=False):
    """Vector hydrographs and one raster validity strip per station; no score table."""
    from matplotlib.colors import ListedColormap
    nrows, ncols = LAYOUTS[stations_per_page]
    fig = Figure(figsize=(297 / 25.4, 210 / 25.4))
    dense = stations_per_page >= 6
    font = 6 if stations_per_page == 12 else (7 if dense else 9)
    span = f'Overview: {start} to {end}'
    if partial_fallback:
        span += ' (no complete calendar year; evaluation span)'
    fig.text(.055, .965, span, fontsize=10, weight='bold', va='top')
    fig.text(.975, .965, configuration, fontsize=7, ha='right', va='top')
    fig.legend(handles=[Line2D([], [], color=color, label=name)
                        for color, name in zip(data.colors or COLORS, labels(data))],
               loc='upper center', bbox_to_anchor=(.5, .94),
               ncol=min(4, len(labels(data))), frameon=False, fontsize=8)
    grid = fig.add_gridspec(nrows, ncols, left=.065, right=.975, bottom=.075,
                           top=.865, wspace=.23, hspace=.35)
    part = date_slice(data.dates, start, end)
    dates = data.dates[part]
    left = mdates.date2num(dates[0])
    right = mdates.date2num(dates[-1] + np.timedelta64(1, 'D'))
    for position, ident in enumerate(station_page):
        row, col = divmod(position, ncols)
        cell = grid[row, col].subgridspec(4, 1, height_ratios=[.14, .68, .12, .06], hspace=.02)
        heading = fig.add_subplot(cell[0]); heading.axis('off')
        title = f"GRDC {ident} | {label(data.stations[ident].get('station_name'))}"
        heading.text(0, 1, textwrap.shorten(title, width=43 if ncols > 2 else 70, placeholder='...'),
                     va='top', fontsize=font, weight='bold')
        heading.text(1, .15, f"Area: {display(data.stations[ident].get('area_km2'))} km²",
                     ha='right', va='bottom', fontsize=max(5, font - 1))
        ax = fig.add_subplot(cell[1])
        series = data.values[:, part, columns[ident]]
        for curve, color in zip(series, data.colors or COLORS):
            ax.plot(dates, curve, color=color, linewidth=.55 if dense else .8)
        maximum = np.nanmax(series) if np.isfinite(series).any() else 0
        ax.set_ylim(0, maximum * 1.05 if maximum > 0 else 1)
        ax.set_xlim(left, right)
        year_span = int(end[:4]) - int(start[:4]) + 1
        year_interval = max(1, int(np.ceil(year_span / (4 if dense else 8))))
        ax.xaxis.set_major_locator(mdates.YearLocator(base=year_interval))
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
        ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(nbins=3))
        ax.tick_params(labelsize=font, length=2, pad=2)
        ax.yaxis.get_offset_text().set_fontsize(font)
        ax.grid(True, color='#D9DDE0', linewidth=.4)
        absent = [name for name, curve in zip(('Observation', *metric_labels(data)), series)
                  if not np.isfinite(curve).any()]
        if absent:
            ax.text(.99, .97, 'Unavailable: ' + ', '.join(absent), transform=ax.transAxes,
                    ha='right', va='top', fontsize=font - 1,
                    bbox=dict(facecolor='white', alpha=.9, edgecolor='none'), wrap=True)
        strip = fig.add_subplot(cell[3], sharex=ax)
        valid = valid_discharge(series[0]).astype('uint8')[None, :]
        strip.imshow(valid, aspect='auto', interpolation='nearest',
                     extent=(left, right, 0, 1), cmap=ListedColormap(['white', '#4C9B98']),
                     vmin=0, vmax=1, rasterized=True)
        strip.set_xlim(left, right)
        strip.tick_params(axis='x', bottom=False, labelbottom=False)
        strip.set_yticks([])
        for spine in strip.spines.values():
            spine.set_color('#BBBBBB'); spine.set_linewidth(.3)
    fig.text(.065, .025, 'Discharge: m³/s. Observation strip: colored = valid daily value (including zero); white = missing. No interpolation.', fontsize=6.5)
    fig.text(.975, .025, f'{page} / {pages}', ha='right', fontsize=8)
    return fig


def run_period_workflow(*, output_file, overwrite, stations_per_page, sort_by,
                        sort_order, sort_experiment, sort_metric, period_mode,
                        detail_years, fallback_years, min_obs_coverage,
                        detail_start_date, detail_end_date, write_overview,
                        overview_years, write_period_csv, **inputs):
    experiments = (inputs['baseline'], *inputs.get('compare', [])) if inputs.get('baseline') else None
    validate_options(stations_per_page, sort_by, sort_order, sort_experiment, experiments, sort_metric)
    output = Path(output_file).expanduser().absolute()
    if output.suffix.lower() != '.pdf':
        raise ValueError('Detailed hydrograph output must have a .pdf suffix')
    overview = output.with_name(output.stem + '_overview.pdf')
    report = output.with_name(output.stem + '_period_selection.csv')
    targets = [output] + ([overview] if write_overview else []) + ([report] if write_period_csv else [])
    sources = [Path(value).expanduser().resolve() for key, value in inputs.items()
               if value is not None and (key.endswith(('_file', '_metrics')) or key == 'station_list')]
    sources.extend(Path(value).resolve() for key in ('model_files', 'metrics_files', 'improvement_files')
                   for value in inputs.get(key, []) or [])
    sources.extend(path.with_suffix('.nc') for path in sources if path.suffix == '.csv')
    check_outputs(targets, set(sources), overwrite)
    output.parent.mkdir(parents=True, exist_ok=True)
    lock = output.parent / f'.metrics-hydrograph-{output.name}.lock'
    lock.mkdir()
    data = None
    try:
        with tempfile.TemporaryDirectory(prefix='.metrics-hydrograph-bundle-', dir=output.parent) as directory:
            work = Path(directory)
            try:
                # One load per source. Disk-backed aligned values retain float64 precision.
                data = prepare(**inputs, values_file=work / 'aligned.dat')
                periods = select_periods(data.dates, data.values[0], data.stations,
                    mode=period_mode, detail_years=detail_years, fallback_years=fallback_years,
                    min_obs_coverage=min_obs_coverage, detail_start_date=detail_start_date,
                    detail_end_date=detail_end_date)
                overview_start, overview_end, partial = overview_period(data.dates, overview_years)
                order = sort_stations(data, sort_by, sort_order, sort_experiment, sort_metric)
                columns = {ident: i for i, ident in enumerate(data.stations)}
                pages = (len(order) + stations_per_page - 1) // stations_per_page
                configuration = configuration_suffix(stations_per_page, sort_by, sort_order,
                                                       sort_experiment, sort_metric, experiments)
                pairs = []
                for kind, target in [('detail', output)] + ([('overview', overview)] if write_overview else []):
                    staged = work / target.name
                    with matplotlib.rc_context({'pdf.fonttype': 42, 'font.family': 'DejaVu Sans'}):
                        with PdfPages(staged, metadata={'Title': f"{inputs['obs_product']} {kind} hydrographs",
                                      'Subject': configuration + '; ' + '; '.join(data.alignment),
                                      'Author': 'Benchmark_v2'}) as pdf:
                            for first in range(0, len(order), stations_per_page):
                                station_page = order[first:first + stations_per_page]
                                page = first // stations_per_page + 1
                                figure = None
                                try:
                                    if kind == 'overview':
                                        figure = draw_overview_page(data, station_page, columns,
                                            stations_per_page, page, pages, configuration,
                                            overview_start, overview_end, partial)
                                    elif stations_per_page == 1:
                                        ident = station_page[0]
                                        figure = draw_page(data, columns[ident], ident, periods[ident])
                                        figure.texts[-1].set_text(f'{page} / {pages}')
                                        figure.text(.94, .985, configuration, fontsize=7, ha='right', va='top')
                                    else:
                                        figure = draw_grid_page(data, station_page, columns,
                                            stations_per_page, page, pages, configuration, periods)
                                    pdf.savefig(figure)
                                finally:
                                    if figure is not None:
                                        figure.clear()
                    pairs.append((staged, target))
                if write_period_csv:
                    staged = work / report.name
                    with staged.open('w', encoding='utf-8', newline='') as stream:
                        writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS, lineterminator='\n')
                        writer.writeheader()
                        writer.writerows(periods[ident] for ident in order)
                    pairs.append((staged, report))
                publish_bundle(pairs, overwrite, work)
            finally:
                if data is not None and isinstance(data.values, np.memmap):
                    data.values._mmap.close()
    finally:
        lock.rmdir()
    counts = dict(Counter(row['selection_status'] for row in periods.values()))
    print(f'Stations requested={len(order)}; PDF pages={pages}; selection={counts}', flush=True)
    for target in targets:
        print(f'Output: {target}', flush=True)
    return dict(requested=len(order), pages=pages, selection_statuses=counts,
                overview_period=[overview_start, overview_end] if write_overview else None,
                outputs=[str(target) for target in targets])


def run(*, output_file, overwrite=False, stations_per_page=1, sort_by="original",
        sort_order="asc", sort_experiment="nat", sort_metric="NS", period_mode=None,
        detail_years=2, fallback_years=1, min_obs_coverage=.8,
        detail_start_date=None, detail_end_date=None, write_overview=False,
        overview_years=30, write_period_csv=False, split_by_area=None,
        area_thresholds="1000 10000 100000", max_pages_per_pdf=100,
        pdf_workers=1, pages_per_job=20, **inputs):
    if split_by_area is not None:
        if __package__:
            from .hydrograph_bundle import run_bundle
        else:
            from hydrograph_bundle import run_bundle
        return run_bundle(output_file=output_file, overwrite=overwrite,
            stations_per_page=stations_per_page, sort_by=sort_by, sort_order=sort_order,
            sort_experiment=sort_experiment, sort_metric=sort_metric,
            period_mode=period_mode or 'fixed', detail_years=detail_years,
            fallback_years=fallback_years, min_obs_coverage=min_obs_coverage,
            detail_start_date=detail_start_date, detail_end_date=detail_end_date,
            write_overview=write_overview, overview_years=overview_years,
            write_period_csv=write_period_csv, split_by_area=split_by_area,
            area_thresholds=area_thresholds, max_pages_per_pdf=max_pages_per_pdf,
            pdf_workers=pdf_workers, pages_per_job=pages_per_job, **inputs)
    if period_mode is not None or write_overview or write_period_csv:
        return run_period_workflow(output_file=output_file, overwrite=overwrite,
            stations_per_page=stations_per_page, sort_by=sort_by, sort_order=sort_order,
            sort_experiment=sort_experiment, sort_metric=sort_metric,
            period_mode=period_mode or 'fixed', detail_years=detail_years,
            fallback_years=fallback_years, min_obs_coverage=min_obs_coverage,
            detail_start_date=detail_start_date, detail_end_date=detail_end_date,
            write_overview=write_overview, overview_years=overview_years,
            write_period_csv=write_period_csv, **inputs)
    experiments=(inputs["baseline"],*inputs.get("compare",[])) if inputs.get("baseline") else None
    validate_options(stations_per_page, sort_by, sort_order, sort_experiment, experiments, sort_metric)
    output = Path(output_file)
    sources = [Path(value).resolve() for key, value in inputs.items()
               if value is not None and (key.endswith(('_file', '_metrics')) or key == 'station_list')]
    sources.extend(Path(value).resolve() for key in ('model_files','metrics_files','improvement_files') for value in inputs.get(key,[]) or [])
    if output.resolve() in sources:
        raise ValueError('PDF output overlaps an input file')
    if output.is_symlink() or (output.exists() and not output.is_file()):
        raise ValueError('Unsafe PDF output target')
    if output.exists() and not overwrite:
        raise FileExistsError(f'PDF exists and overwrite is disabled: {output}')
    data = prepare(**inputs)
    order = sort_stations(data, sort_by, sort_order, sort_experiment, sort_metric)
    columns = {ident: index for index, ident in enumerate(data.stations)}
    pages = (len(order) + stations_per_page - 1) // stations_per_page
    configuration = configuration_suffix(stations_per_page, sort_by, sort_order, sort_experiment, sort_metric, experiments)
    output.parent.mkdir(parents=True, exist_ok=True)
    lock = output.parent / f'.metrics-hydrograph-{output.name}.lock'
    lock.mkdir()
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(prefix='.metrics-hydrograph-', suffix='.pdf', dir=output.parent, delete=False) as stream:
            temporary = Path(stream.name)
        with matplotlib.rc_context({'pdf.fonttype': 42, 'font.family': 'DejaVu Sans'}):
            with PdfPages(temporary, metadata={'Title': f"{inputs['obs_product']} daily discharge hydrographs",
                         'Subject': configuration + '; Real GRDC observations; ' + '; '.join(data.alignment),
                         'Author': 'Benchmark_v2'}) as pdf:
                for start in range(0, len(order), stations_per_page):
                    station_page = order[start:start + stations_per_page]
                    page = start // stations_per_page + 1
                    if stations_per_page == 1:
                        ident = station_page[0]
                        figure = draw_page(data, columns[ident], ident)
                        figure.texts[-1].set_text(f"{page} / {pages}")
                        figure.text(.94, .985, configuration, fontsize=7, ha='right', va='top')
                    else:
                        figure = draw_grid_page(data, station_page, columns, stations_per_page, page, pages, configuration)
                    try:
                        pdf.savefig(figure)
                    finally:
                        figure.clear()
        if output.is_symlink() or (output.exists() and not output.is_file()):
            raise ValueError('Unsafe PDF output target appeared during generation')
        if overwrite:
            os.replace(temporary, output)
        else:
            os.link(temporary, output)
    finally:
        if temporary is not None: temporary.unlink(missing_ok=True)
        lock.rmdir()
    available = np.isfinite(data.values).any(axis=1)
    pairs = np.isfinite(data.values[0])[None, :, :] & np.isfinite(data.values[1:])
    summary = dict(requested=len(data.stations), pages=pages, observation=int(available[0].sum()),
                   nat=int(available[1].sum()), lev=int(available[2].sum()),
                   insufficient_pairs=int((pairs.sum(axis=1) < 2).any(axis=0).sum()))
    if not data.experiments:
        print('Stations requested={requested}; PDF pages={pages}; observations={observation}; NAT={nat}; LEV={lev}; '
              'insufficient paired data (either experiment, <2 days)={insufficient_pairs}'.format(**summary),flush=True)
    else:
        summary.pop('nat');summary.pop('lev')
        summary['model_availability']={name:int(available[i+1].sum()) for i,name in enumerate(data.experiments)}
        print(f'Stations requested={len(order)}; PDF pages={pages}; observations={summary["observation"]}; insufficient pairs={summary["insufficient_pairs"]}',flush=True)
    print(f'PDF: {output}', flush=True)
    if data.experiments:
        print('Series availability: '+', '.join(f'{name}={int(available[i+1].sum())}' for i,name in enumerate(data.experiments)),flush=True)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('obs-file','obs-stations-file','station-list','output-file'):
        parser.add_argument('--'+name,type=Path,required=True)
    for name in ('start-date','end-date','obs-product','baseline'):parser.add_argument('--'+name,required=True)
    parser.add_argument('--compare',nargs='+',required=True)
    for name in ('model-files','metrics-files','improvement-files'):parser.add_argument('--'+name,nargs='+',type=Path,required=True)
    parser.add_argument('--stations-per-page',type=int,choices=tuple(LAYOUTS),default=1)
    parser.add_argument('--sort-by',choices=SORT_KEYS,default='original')
    parser.add_argument('--sort-order',choices=('asc','desc'),default='asc')
    parser.add_argument('--sort-experiment',required=True);parser.add_argument('--sort-metric',default='NS')
    parser.add_argument('--period-mode', choices=('auto', 'fixed'))
    parser.add_argument('--detail-years', type=int, default=2)
    parser.add_argument('--fallback-years', type=int, default=1)
    parser.add_argument('--min-obs-coverage', type=float, default=.8)
    parser.add_argument('--detail-start-date')
    parser.add_argument('--detail-end-date')
    parser.add_argument('--overview-years', type=int, default=30)
    parser.add_argument('--write-overview', choices=('true', 'false'), default='false')
    parser.add_argument('--write-period-csv', choices=('true', 'false'), default='false')
    parser.add_argument('--split-by-area', choices=('true', 'false'))
    parser.add_argument('--area-thresholds', nargs='+', default=['1000', '10000', '100000'])
    parser.add_argument('--max-pages-per-pdf', type=int, default=100)
    parser.add_argument('--pdf-workers', type=int, default=1)
    parser.add_argument('--pages-per-job', type=int, default=20)
    parser.add_argument('--overwrite',choices=('true','false'),default='false')
    args = vars(parser.parse_args(argv)); args['overwrite'] = args['overwrite'] == 'true'
    for key in ('write_overview', 'write_period_csv'): args[key] = args[key] == 'true'
    if args['split_by_area'] is not None:
        args['split_by_area'] = args['split_by_area'] == 'true'
    try:
        run(**args)
    except (ValueError, OSError, KeyError, RuntimeError, TypeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
