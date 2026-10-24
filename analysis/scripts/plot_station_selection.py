#!/usr/bin/env python3
"""Two-page observation availability maps using the shared native CaMa geography."""
import argparse
import csv
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.colors import Normalize
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from map.scripts.map_visualization import load_background, project_background, compact_map_axes
from map.scripts.calc_subbasin import check_targets, publish_files

MISSING_REASONS = {'no_valid_observations', 'excessive_missing_data', 'insufficient_observation_years'}


def mappable(row):
    try:
        latitude, longitude = float(row['latitude']), float(row['longitude'])
        return bool(np.isfinite([latitude, longitude]).all() and -90 <= latitude <= 90 and -180 <= longitude <= 180)
    except (TypeError, ValueError, KeyError):
        return False


def prepare_map(rows, map_dir, subbasin_file='subbasin.bin', map_projection='robinson',
                crop_mode='land_optimized', crop_margin=.005, central_longitude=0., river_min_uparea_km2=50000.):
    if not np.isfinite(river_min_uparea_km2) or river_min_uparea_km2 < 0:
        raise ValueError('RIVER_MIN_UPAREA_KM2 must be finite and nonnegative')
    coordinates = {row['station_id']: (float(row['longitude']), float(row['latitude']))
                   for row in rows if mappable(row)}
    background = load_background(map_dir, subbasin_file, river_min_uparea_km2, .3, .7)
    return project_background(background, coordinates, map_projection, crop_mode, crop_margin, central_longitude), background.sources


def draw_page(rows, summary, view, page):
    fig, axes, bars = compact_map_axes(view.extent, 1, 1)
    ax, cax = axes[0], bars[0]
    ax.imshow(view.rgba, origin='upper', extent=view.extent, interpolation='nearest', zorder=0)
    ax.add_collection(LineCollection(view.rivers, colors='black', linewidths=.25, alpha=.55, zorder=1))
    ax.set(xlim=view.extent[:2], ylim=view.extent[2:], aspect='equal', xticks=[], yticks=[])
    for spine in ax.spines.values():
        spine.set_visible(False)
    located = [row for row in rows if row['station_id'] in view.coordinates]
    positions = np.array([view.coordinates[row['station_id']] for row in located]).reshape(-1, 2)
    def scatter(mask, **options):
        return ax.scatter(positions[mask,0], positions[mask,1], s=18, linewidths=.25,
                          edgecolors='#222222', zorder=3, **options)
    if page == 1:
        categories = [('Included', '#238b45', lambda r:r['selected']),
                      ('Missing obs.', '#e6550d', lambda r:not r['selected'] and r['exclusion_reason'] in MISSING_REASONS),
                      ('Other', '#888888', lambda r:not r['selected'] and r['exclusion_reason'] not in MISSING_REASONS)]
        handles = []
        for label, color, rule in categories:
            scatter(np.array([rule(row) for row in located], dtype=bool), color=color)
            count = sum(rule(row) for row in rows)
            handles.append(Line2D([], [], marker='o', linestyle='none', markerfacecolor=color,
                                 markeredgecolor='#222222', markeredgewidth=.25, markersize=4,
                                 label=f'{label} ({count})'))
        cax.set_axis_off()
        box = cax.get_position()
        fig.legend(handles=handles, loc='center', bbox_to_anchor=(.5, (box.y0+box.y1)/2),
                   ncol=3, frameon=False, fontsize=7, handletextpad=.35, columnspacing=1.)
        title = 'Included and excluded observation stations'
    else:
        rates = np.array([row['missing_rate_obs'] for row in located], dtype=float)
        finite = np.isfinite(rates)
        artist = scatter(finite, c=rates[finite], cmap='YlOrRd', norm=Normalize(0,1))
        if (~finite).any():
            ax.scatter(positions[~finite,0], positions[~finite,1], marker='x', c='#777777', s=18, zorder=4)
            ax.text(.02,.025,'Gray x: undefined rate',transform=ax.transAxes,fontsize=6)
        bar = fig.colorbar(artist, cax=cax, orientation='horizontal')
        bar.ax.tick_params(labelsize=7, length=2)
        bar.set_label('Observation missing rate', fontsize=7)
        title = 'Observation missing-rate distribution'
        if summary['filter_mode'] == 'missing_rate':
            threshold = summary['max_missing_rate']
            bar.ax.axvline(threshold, color='black', linewidth=1.1)
            title += f' | threshold {threshold:.0%}'
    ax.set_title(title, fontsize=8, pad=3)
    ax.text(.985,.025,f'N = {len(located)}',transform=ax.transAxes,ha='right',va='bottom',fontsize=7,
            bbox=dict(facecolor='white', alpha=.85, edgecolor='none', pad=1.5))
    height = fig.get_figheight()
    fig.suptitle(f'{summary["observation_product"]} | {summary["start_date"]} to {summary["end_date"]}',
                 fontsize=9, y=1-.025/height)
    mode = summary['filter_mode']
    rule = (f'missing rate <= {summary["max_missing_rate"]:.0%}' if mode == 'missing_rate' else
            f'valid days >= {summary["min_valid_years"]:g} x 365.2425' if mode == 'min_years' else 'none: all stations retained')
    unmappable = sum(not mappable(row) for row in rows)
    fig.text(.5,.025/height,f'Filter: {rule}; {summary["counts"]["included"]} included, {summary["counts"]["excluded"]} excluded\n'
             f'{view.projection.name}; log outlet area; rivers >= {summary["map"]["river_min_uparea_km2"]:g} km2; '
             f'{unmappable} without usable coordinates',ha='center',va='bottom',fontsize=6.1,linespacing=1.25)
    fig.text(.99,.99,f'{page}/2',ha='right',va='top',fontsize=6)
    return fig


def write_pdf(rows, summary, view, output):
    """Render all rows, including excluded stations; both pages share one exact view."""
    if len({row['station_id'] for row in rows}) != len(rows):
        raise ValueError('Duplicate selection station IDs')
    included = sum(row['selected'] for row in rows)
    if summary['counts']['included'] != included or summary['counts']['excluded'] != len(rows)-included:
        raise ValueError('Selection CSV counts differ from summary')
    rates = np.asarray([row['missing_rate_obs'] for row in rows], dtype=float)
    if np.any(np.isfinite(rates) & ((rates < 0) | (rates > 1))):
        raise ValueError('Missing rates must be between 0 and 1, or undefined')
    with PdfPages(output, metadata={'Title':'Observation station selection', 'Creator':'Benchmark_v2'}) as pdf:
        for page in (1,2):
            fig = draw_page(rows, summary, view, page)
            try:
                pdf.savefig(fig, dpi=200)
            finally:
                plt.close(fig)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-csv', type=Path, required=True)
    parser.add_argument('--summary-json', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--vis-map-dir', '--map-dir', dest='map_dir', type=Path, default=ROOT/'map/visualization/cama_glb_15min')
    parser.add_argument('--overwrite', choices=['true','false'], default='true')
    args = parser.parse_args(argv)
    with args.selection_csv.open(newline='', encoding='utf-8') as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        if row['selected'] not in ('True', 'False'):
            parser.error('selected must be True or False')
        row['selected'] = row['selected']=='True'
        row['missing_rate_obs'] = float(row['missing_rate_obs']) if row['missing_rate_obs'] else np.nan
    summary = json.loads(args.summary_json.read_text())
    settings = summary['map']
    view, map_sources = prepare_map(rows, args.map_dir, settings['subbasin_file'], settings['projection'],
        settings['crop_mode'], settings['crop_margin'], settings['central_longitude'], settings['river_min_uparea_km2'])
    if args.output.resolve() in {args.selection_csv.resolve(), args.summary_json.resolve(),
                                 *(Path(path).resolve() for path in map_sources)}:
        parser.error('PDF output overlaps a selection or map input')
    check_targets([args.output], args.overwrite=='true')
    import tempfile
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.station-selection-', dir=args.output.parent) as directory:
        staged = Path(directory)/args.output.name
        write_pdf(rows, summary, view, staged)
        publish_files([(staged,args.output)], args.overwrite=='true')


if __name__ == '__main__':
    main()
