#!/usr/bin/env python3
"""Plot saved s11 metrics and s12 IMI; no metric or improvement calculation."""
import argparse
import shutil
import subprocess
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
import tempfile

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap, LogNorm, Normalize, TwoSlopeNorm
from netCDF4 import Dataset
import numpy as np

if __package__:
    from .calc_improvement import read_metrics, read_rows, numeric, source_digest, validate_experiments
    from .improvement_functions import REGISTRY, VERSION
    from .output_writers import validate_product, variable_units
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from metrics.scripts.calc_improvement import read_metrics, read_rows, numeric, source_digest, validate_experiments
    from metrics.scripts.improvement_functions import REGISTRY, VERSION
    from metrics.scripts.output_writers import validate_product, variable_units
from map.scripts.calc_subbasin import publish_files, check_targets
# Re-export shared helpers for existing s14 callers.
from map.scripts.map_visualization import (
    Background, MapView, Projection, load_background, river_segments,
    projected_rivers, project_background, compact_map_axes,
)

# Display settings only. Values remain the original signed s11 metrics.
METRIC_PLOT_STYLES = {
    **{name: dict(limits=(-1., 1.), cmap='RdYlGn')
       for name in ('correlation', 'corr_RM', 'NS', 'NS_RM', 'kge', 'kge_RM')},
    **{name: dict(limits=(-1., 1.), cmap='RdBu', center=0.)
       for name in ('pc_bias', 'pc_max', 'pc_min', 'pc_amplitude', 'rv')},
    'rmse_nor': dict(limits=(0., 2.), cmap='YlOrRd'),
    'bias': dict(limits=None, cmap='RdBu', center=0.),
    'rmse': dict(limits=None, cmap='YlOrRd'),
}
IMI_CMAP = LinearSegmentedColormap.from_list('deterioration_unchanged_improvement',
                                           ['#b2182b', '#ffffff', '#2166ac'], N=257)
LAYOUTS = ('baseline_comparison_imi',)
# Physical layout controls: map boxes own their aspect; bars never resize them.
# Target height drives panel geometry. Cropped projection bounds determine width.
MAP_PANEL_HEIGHT_INCHES = 3.55
MAP_PANEL_WIDTH_INCHES = 5.4  # Maximum nominal map width for landscape pages.
# Horizontal spacing between map axes in inches. Negative values overlap
# transparent ocean margins to pack panels tightly; -0.5 was visually checked
# for the current three-panel layout without overlapping visible map content.
PANEL_GAP_INCHES = -.50
COLORBAR_WIDTH_FRACTION = .68  # Compact bars stay comfortably within the geographic map axes.
DEFAULT_MAP_ZOOM = 1.04  # 1 = complete protected extent; >1 crops outer margins.
ROOT = Path(__file__).resolve().parents[2]


def selected_metrics(value):
    names = list(REGISTRY) if value == 'all' else value.replace(',', ' ').split()
    if not names or len(names) != len(set(names)) or any(n not in METRIC_PLOT_STYLES for n in names):
        raise ValueError('METRICS must be all or unique metric names: ' + ', '.join(REGISTRY))
    return names


@dataclass
class Results:
    experiments: tuple
    metrics: dict
    improvements: dict
    coordinates: dict
    attributes: dict
    sources: tuple


def coordinates(row):
    lat, lon = numeric(row.get('latitude')), numeric(row.get('longitude'))
    if not np.isfinite([lat, lon]).all() or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lon, lat


def prepare(metrics_root, baseline, compare, obs_product, profile='daily'):
    """Read validated saved results, joining exact string IDs, not CSV positions."""
    validate_product(obs_product); validate_experiments(baseline, compare)
    if profile != 'daily': raise ValueError('Only saved daily Metrics/IMI are currently supported')
    root = Path(metrics_root)
    experiments = (baseline, *compare)
    metrics, attrs, sources = {}, {}, []
    for experiment in experiments:
        path = root / experiment / f'{obs_product}_{profile}_metrics.csv'
        metrics[experiment], attrs[experiment] = read_metrics(path, experiment, obs_product)
        sources.extend((path, path.with_suffix('.nc')))
        for field in ('start_date', 'end_date', 'variable', 'metric_definition_version',
                      'time_alignment_policy_version', 'missing_value_policy', 'model_dataset'):
            if attrs[experiment].get(field) != attrs[baseline].get(field):
                raise ValueError(f'Incompatible Metrics {field}: {experiment}')
    station_coordinates = {}
    for table in metrics.values():
        for ident, row in table.items():
            point = coordinates(row)
            if point is not None:
                if ident in station_coordinates and not np.allclose(point, station_coordinates[ident], rtol=0, atol=1e-7):
                    raise ValueError(f'Conflicting observation coordinates for station {ident}')
                station_coordinates[ident] = point
    improvements = {}
    for experiment in compare:
        path = root / 'comparison' / f'{obs_product}_{profile}' / f'{experiment}_vs_{baseline}.csv'
        if not path.is_file() or not path.with_suffix('.nc').is_file():
            raise FileNotFoundError(f'Saved IMI missing; run s12 first: {path}')
        expected = dict(baseline_experiment=baseline, comparison_experiment=experiment,
                        observation_product=obs_product, start_date=attrs[baseline]['start_date'],
                        end_date=attrs[baseline]['end_date'], imi_definition_version=VERSION,
                        baseline_csv_sha256=source_digest(sources[0]),
                        comparison_csv_sha256=source_digest(root/experiment/f'{obs_product}_{profile}_metrics.csv'))
        with Dataset(path.with_suffix('.nc')) as ds:
            if any(getattr(ds, key, None) != value for key, value in expected.items()):
                raise ValueError('Saved IMI provenance is stale/incompatible; run s12 first')
        table = read_rows(path, ('station_id', *(n+'_imi' for n in REGISTRY), *(n+'_imi_status' for n in REGISTRY)))
        if set(table) != set(metrics[baseline]): raise ValueError('IMI IDs differ from baseline Metrics')
        for ident, row in table.items():
            if any(row.get(key) != expected[key] for key in ('baseline_experiment', 'comparison_experiment',
                    'observation_product', 'start_date', 'end_date')):
                raise ValueError('Saved IMI CSV pair/period mismatch; run s12 first')
            point = coordinates(row)
            if point is not None and ident in station_coordinates and not np.allclose(
                    point, station_coordinates[ident], rtol=0, atol=1e-7):
                raise ValueError(f'Conflicting IMI observation coordinates: {ident}')
        improvements[experiment] = table
        sources.extend((path, path.with_suffix('.nc')))
    return Results(experiments, metrics, improvements, station_coordinates, attrs[baseline], tuple(sources))


def valid_values(table, metric, *, imi=False):
    key = metric+'_imi' if imi else metric
    status = metric+'_imi_status' if imi else 'status'
    return {ident: numeric(row.get(key)) for ident, row in table.items()
            if row.get(status) in (('ok',) if imi else ('ok', 'partial_metrics'))
            and np.isfinite(numeric(row.get(key)))}


def panel_values(data, metric, selection):
    absolute = {name: valid_values(data.metrics[name], metric) for name in data.experiments}
    improvements = {name: valid_values(table, metric, imi=True) if REGISTRY[metric].supported else {}
                    for name, table in data.improvements.items()}
    if selection == 'common_valid':
        tables = [*absolute.values(), *(improvements.values() if REGISTRY[metric].supported else [])]
        common = set(data.coordinates).intersection(*(set(t) for t in tables))
        absolute = {name: {i: v for i, v in table.items() if i in common} for name, table in absolute.items()}
        improvements = {name: {i: v for i, v in table.items() if i in common} for name, table in improvements.items()}
    elif selection != 'all_valid': raise ValueError('STATION_SELECTION must be common_valid or all_valid')
    return {('absolute', n): {i: v for i, v in t.items() if i in data.coordinates} for n, t in absolute.items()} | {
            ('imi', n): {i: v for i, v in t.items() if i in data.coordinates} for n, t in improvements.items()}


def absolute_style(data, metric, bias_limit=None, rmse_max=None):
    style = METRIC_PLOT_STYLES[metric]
    limits = style['limits']; strategy = 'fixed metric-specific limits'
    if limits is None:
        values = np.array([v for table in data.metrics.values() for v in valid_values(table, metric).values()])
        maximum = float(np.percentile(np.abs(values), 95)) if values.size else 0.
        if maximum <= 0: maximum = 1.  # Explicit fallback for empty/all-zero data.
        override = bias_limit if metric == 'bias' else rmse_max
        if override is not None: maximum = override
        limits = (-maximum, maximum) if metric == 'bias' else (0., maximum)
        strategy = ('explicit dimensional limit' if override is not None else
                    'pooled finite absolute s11 values, 95th percentile; fallback 1 m3/s for empty/all-zero')
    norm = TwoSlopeNorm(vcenter=0, vmin=limits[0], vmax=limits[1]) if 'center' in style else Normalize(*limits)
    cmap = plt.get_cmap(style['cmap']).copy()
    cmap.set_under(cmap(0.)); cmap.set_over(cmap(1.))
    return norm, cmap, dict(limits=list(limits), cmap=style['cmap'], strategy=strategy, units=variable_units(metric))


def page_groups(experiments, max_columns=3):
    if not isinstance(max_columns, int) or max_columns < 1: raise ValueError('MAX_COLUMNS must be a positive integer')
    columns = min(max_columns, 3)  # Bound physical density, even for a larger requested maximum.
    per_page = max(1, (2*columns-1)//2)
    comparisons = experiments[1:]
    pages = []
    for start in range(0, len(comparisons), per_page):
        panels = [('absolute', experiments[0])]
        for name in comparisons[start:start+per_page]: panels.extend([('absolute', name), ('imi', name)])
        pages.append(panels)
    return pages


def colorbar_extension(values, norm):
    below = any(v < norm.vmin for v in values); above = any(v > norm.vmax for v in values)
    return 'both' if below and above else 'min' if below else 'max' if above else 'neither'


def draw_page(data, background, metric, panels, values, style, *, max_columns=3,
              marker_size=18., river_line_width=.25, imi_limit=.5, page=1, pages=1, selection='common_valid',
              river_min_uparea_km2=50000., gray_min=.3, gray_max=.7, marker_edge_width=.25,
              map_zoom=DEFAULT_MAP_ZOOM):
    norm, cmap, display = style
    if not isinstance(background,MapView):
        background = MapView(background.rgba,background.extent,background.rivers,data.coordinates,
                             Projection('platecarree'),'full')
    columns = min(max_columns, 3, len(panels)); rows = math.ceil(len(panels)/columns)
    # Geometry is derived from the VISIBLE projected bounds, not the original
    # full-globe size. After cropping, the map axes and PDF geometry follow suit.
    if not np.isfinite(map_zoom) or not 1. <= map_zoom <= 1.3:
        raise ValueError('MAP_ZOOM must be finite and between 1 and 1.3')
    full_left, full_right, full_bottom, full_top = background.extent
    cx, cy = (full_left+full_right)/2, (full_bottom+full_top)/2
    visible_width = (full_right-full_left)/map_zoom
    visible_height = (full_top-full_bottom)/map_zoom
    visible_extent = (cx-visible_width/2, cx+visible_width/2,
                      cy-visible_height/2, cy+visible_height/2)
    fig, map_axes, bar_axes = compact_map_axes(
        visible_extent, len(panels), columns, panel_height=MAP_PANEL_HEIGHT_INCHES,
        max_panel_width=MAP_PANEL_WIDTH_INCHES, panel_gap=PANEL_GAP_INCHES,
        colorbar_fraction=COLORBAR_WIDTH_FRACTION)
    height = fig.get_figheight()
    imi_norm = TwoSlopeNorm(vmin=-imi_limit, vcenter=0, vmax=imi_limit)
    try:
        for ax, cax, panel in zip(map_axes, bar_axes, panels):
            mode, experiment = panel; table = values[panel]
            # Oceans/background outside the projected globe are transparent, so
            # a slightly overlapping adjacent panel cannot paint over land.
            image = background.rgba.copy()
            ocean = np.all(image[..., :3] >= 254, axis=-1)
            image[ocean, 3] = 0
            ax.imshow(image, origin='upper', extent=background.extent, interpolation='nearest', zorder=0)
            ax.add_collection(LineCollection(background.rivers, colors='black', linewidths=river_line_width, alpha=.55, zorder=1))
            left,right,bottom,top = visible_extent
            ax.set(xlim=(left,right),ylim=(bottom,top),aspect='equal')
            if background.projection.name == 'platecarree':
                ax.set_xticks(np.arange(-180,181,90));ax.set_yticks([-60,0,60]);ax.tick_params(labelsize=6,length=2)
                ax.set_xlim(left,right);ax.set_ylim(bottom,top)
            else:
                ax.set_xticks([]);ax.set_yticks([])
                for spine in ax.spines.values():spine.set_visible(False)
            title = (experiment + (' [baseline]' if experiment == data.experiments[0] else '') if mode == 'absolute'
                     else f'IMI: {experiment} vs {data.experiments[0]}')
            ax.set_title(title, fontsize=9, pad=3, wrap=True)
            ax.text(.985, .025, f'N = {len(table)}', transform=ax.transAxes,
                    ha='right', va='bottom', fontsize=8,
                    bbox=dict(facecolor='white', alpha=.85, edgecolor='none', pad=1.5), zorder=4)
            if mode == 'imi' and not REGISTRY[metric].supported:
                ax.text(.5, .5, 'N/A: dimensional IMI unsupported', transform=ax.transAxes, ha='center', fontsize=9,
                        bbox=dict(facecolor='white', alpha=.9, edgecolor='none'))
                cax.set_visible(False)
                continue
            panel_norm, panel_cmap = (imi_norm, IMI_CMAP) if mode == 'imi' else (norm, cmap)
            positions = np.array([background.coordinates[ident] for ident in table]).reshape(-1, 2)
            colors = list(table.values())
            artist = ax.scatter(positions[:, 0], positions[:, 1], c=colors, s=marker_size,
                                norm=panel_norm, cmap=panel_cmap, edgecolors='#222222', linewidths=marker_edge_width, alpha=1., clip_on=True, zorder=3)
            bar = fig.colorbar(artist, cax=cax, orientation='horizontal',
                               extend=colorbar_extension(colors, panel_norm), aspect=32)
            bar.ax.tick_params(labelsize=7, length=2)
            bar.set_label('IMI (1)' if mode == 'imi' else f'{metric} ({display["units"]})', fontsize=8)
            if not table: ax.text(.5, .5, 'No valid scores', transform=ax.transAxes, ha='center', fontsize=9)
        fig.suptitle(f'{metric} [{display["units"]}] | {data.attributes["observation_product"]} daily | '
                     f'{data.attributes["start_date"]} to {data.attributes["end_date"]}', fontsize=11, y=1-.025/height)
        fig.text(.5, .025/height, f'Baseline: {data.experiments[0]} | {selection} | IMI: red = deterioration, white = unchanged, blue = improvement\n'
                 f'{background.projection.name} / {background.crop_mode} / central longitude {background.projection.central_longitude:g}°; '
                 f'log outlet area (gray {gray_min:.0%}-{gray_max:.0%}); rivers >= {river_min_uparea_km2:,.0f} km²; '
                 'saved s11/s12, valid-day sets unverified; no spatial aggregation.',
                 ha='center', va='bottom', fontsize=7.2, linespacing=1.25)
        fig.text(.995, 1-.025/height, f'{page}/{pages}', ha='right', va='top', fontsize=8)
        return fig
    except BaseException:
        plt.close(fig); raise


def reference(path):
    path = Path(path).resolve()
    try: return path.relative_to(ROOT).as_posix()
    except ValueError: return path.name


def run(*, metrics_root, map_dir, output_file, baseline, compare, obs_product, profile='daily',
        metrics='all', layout='baseline_comparison_imi', max_columns=3, subbasin_file='subbasin.bin',
        river_min_uparea_km2=50000., river_line_width=.25, marker_size=18., gray_min=.3, gray_max=.7,
        station_selection='common_valid', color_profile='default', imi_limit=.5,
        bias_limit=None, rmse_max=None, overwrite=False, marker_edge_width=.25,
        map_projection='robinson', map_crop_mode='land_optimized', map_crop_margin=.005,
        map_central_longitude=0., map_limits=None, map_zoom=DEFAULT_MAP_ZOOM):
    names = selected_metrics(metrics)
    if layout not in LAYOUTS or color_profile != 'default': raise ValueError('Unknown LAYOUT or COLOR_PROFILE')
    if station_selection not in ('common_valid', 'all_valid'): raise ValueError('Unknown STATION_SELECTION')
    numeric_settings = [river_min_uparea_km2, river_line_width, marker_size, imi_limit, gray_min, gray_max]
    if not np.isfinite(marker_edge_width) or marker_edge_width < 0: raise ValueError('Marker edge width must be finite and nonnegative')
    if not np.isfinite(map_zoom) or not 1. <= map_zoom <= 1.3:
        raise ValueError('MAP_ZOOM must be between 1 and 1.3; a value over 1 crops the map edges')
    if not np.isfinite(numeric_settings).all() or min(numeric_settings[:4]) <= 0 or not 0 <= gray_min < gray_max <= 1:
        raise ValueError('Require positive river/marker/IMI settings and 0 <= GRAY_MIN < GRAY_MAX <= 1')
    if any(value is not None and (not np.isfinite(value) or value <= 0) for value in (bias_limit, rmse_max)):
        raise ValueError('Dimensional display limits must be finite and positive')
    groups = page_groups((baseline, *compare), max_columns)
    output = Path(output_file); targets = [output, output.with_suffix('.json')]
    if output.suffix.lower() != '.pdf': raise ValueError('Output must be a PDF filename')
    check_targets(targets, overwrite)
    data = prepare(metrics_root, baseline, compare, obs_product, profile)
    background = load_background(map_dir, subbasin_file, river_min_uparea_km2, gray_min, gray_max)
    view = project_background(background,data.coordinates,map_projection,map_crop_mode,map_crop_margin,
                              map_central_longitude,map_limits)
    sources = [*data.sources, *background.sources]
    if any(t.resolve() == s.resolve() for t in targets for s in sources): raise ValueError('Output overlaps a source file')
    configuration = dict(baseline=baseline, compare=list(compare), obs_product=obs_product, profile=profile,
        metrics=names, layout=layout, max_columns=max_columns, station_selection=station_selection,
        subbasin_file=Path(subbasin_file).name, river_min_uparea_km2=river_min_uparea_km2,
        river_line_width=river_line_width, marker_size=marker_size, gray_min=gray_min, gray_max=gray_max,
        imi_limit=imi_limit, color_profile=color_profile, bias_limit=bias_limit, rmse_max=rmse_max,
        marker_edge_width=marker_edge_width,map_projection=map_projection,map_crop_mode=map_crop_mode,
        map_crop_margin=map_crop_margin,map_central_longitude=map_central_longitude,
        map_limits=map_limits,map_zoom=map_zoom,effective_projected_limits=list(view.extent),
        projection_units='metres, sphere radius 6371000 m' if map_projection=='robinson' else 'degrees',
        projection_engine=view.projection.version,
        layout_geometry=dict(panel_height_inches=MAP_PANEL_HEIGHT_INCHES, max_panel_width_inches=MAP_PANEL_WIDTH_INCHES, panel_gap_inches=PANEL_GAP_INCHES,
                             colorbar_width_fraction=COLORBAR_WIDTH_FRACTION))
    metadata = dict(schema_version='global-metrics-map-0.1', configuration=configuration,
                    period=[data.attributes['start_date'], data.attributes['end_date']],
                    imi_definition_version=VERSION, sample_dates_verified=False,
                    background='North-first; log full outlet upstream area, not incremental area; linked river segments',
                    sources=[dict(path=reference(p), sha256=source_digest(p)) for p in sources], display={}, pages=[])
    output.parent.mkdir(parents=True, exist_ok=True)
    lock = output.parent/f'.metrics-map-{output.name}.lock'; lock.mkdir()
    try:
        with tempfile.TemporaryDirectory(prefix='.metrics-map-', dir=output.parent) as temporary:
            work = Path(temporary); pdf_path = work/output.name
            with matplotlib.rc_context({'pdf.fonttype': 42, 'font.family': 'DejaVu Sans'}):
                with PdfPages(pdf_path, metadata={'Title': f'{obs_product} daily global Metrics and Improvement',
                             'Author': 'Benchmark_v2', 'Subject': json.dumps(configuration, sort_keys=True)}) as pdf:
                    for metric in names:
                        values = panel_values(data, metric, station_selection)
                        style = absolute_style(data, metric, bias_limit, rmse_max)
                        metadata['display'][metric] = style[2]
                        for group in groups:
                            page = len(metadata['pages'])+1
                            figure = draw_page(data, view, metric, group, values, style, max_columns=max_columns,
                                marker_size=marker_size, river_line_width=river_line_width, imi_limit=imi_limit,
                                page=page, pages=len(names)*len(groups), selection=station_selection,
                                river_min_uparea_km2=river_min_uparea_km2, gray_min=gray_min, gray_max=gray_max,marker_edge_width=marker_edge_width,
                                map_zoom=map_zoom)
                            try: pdf.savefig(figure)
                            finally: plt.close(figure)
                            metadata['pages'].append(dict(metric=metric, panels=[dict(kind=k, experiment=e,
                                n=len(values[(k,e)]), supported=k != 'imi' or REGISTRY[metric].supported) for k,e in group]))
            (work/targets[1].name).write_text(json.dumps(metadata, indent=2)+'\n')
            publish_files([(pdf_path,output),(work/targets[1].name,targets[1])], overwrite)
    finally: lock.rmdir()
    print(f'Generated {output}: {len(metadata["pages"])} pages; station selection {station_selection}', flush=True)
    return metadata


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--vis-map-dir', '--map-dir', dest='map_dir', type=Path, required=True)
    for name in ('metrics-root', 'output-file'): parser.add_argument('--'+name, type=Path, required=True)
    for name in ('baseline', 'obs-product'): parser.add_argument('--'+name, required=True)
    parser.add_argument('--compare', nargs='+', required=True)
    for name, default in [('profile','daily'),('metrics','all'),('layout',LAYOUTS[0]),
                          ('map-projection','robinson'),('map-crop-mode','land_optimized'),
                          ('station-selection','common_valid'),('color-profile','default'),('subbasin-file','subbasin.bin')]:
        parser.add_argument('--'+name, default=default)
    parser.add_argument('--max-columns', type=int, default=3)
    for name, default in [('river-min-uparea-km2',50000.),('river-line-width',.25),('marker-size',18.),('marker-edge-width',.25),
                          ('map-crop-margin',.005),('map-central-longitude',0.),('map-zoom',DEFAULT_MAP_ZOOM),
                          ('gray-min',.3),('gray-max',.7),('imi-limit',.5),('bias-limit',None),('rmse-max',None)]:
        parser.add_argument('--'+name, type=float, default=default)
    parser.add_argument('--map-limits',type=float,nargs=4,metavar=('XMIN','XMAX','YMIN','YMAX'))
    parser.add_argument('--overwrite', choices=('true','false'), default='false')
    args = vars(parser.parse_args(argv)); args['overwrite'] = args['overwrite'] == 'true'
    try: run(**args)
    except (ValueError, OSError, RuntimeError, KeyError, subprocess.CalledProcessError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr); return 1
    return 0


if __name__ == '__main__': sys.exit(main())
