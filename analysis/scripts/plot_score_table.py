"""Compact Score table heatmaps with Legacy palettes/bounds and explicit cell counts."""
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap

from analysis.scripts.score_table_summary import METRICS, LABELS

# Exact RGB entries from legacy/bench_v1/src/modules/newcolors.py p9()/t9().
P9 = ('#8c510a', '#bf812d', '#dfc27d', '#f6e8c3', '#f5f5f5', '#c7eae5', '#80cdc1', '#35978f', '#01665e')
T9 = ('#b2182b', '#d6604d', '#f4a582', '#fddbc7', '#f7f7f7', '#d1e5f0', '#92c5de', '#4393c3', '#2166ac')
PANELS = ('absolute', 'C1', 'C2', 'C3')
BOUNDS = (np.linspace(-.9, .9, 10), np.linspace(-.45, .45, 10),
          np.linspace(-.45, .45, 10), np.linspace(-18, 18, 10))


def display_metadata():
    return dict(palettes=dict(absolute=list(P9), comparison=list(T9)),
        boundaries={panel: bounds.tolist() for panel, bounds in zip(PANELS, BOUNDS)},
        saturation='Color saturation only; CSV, annotations and aggregation remain unclipped',
        C1_error_sign='display_value=-aggregate_value for the six error rows; negative display means improved error',
        annotation='display_value, with n_stations below; N/A for no finite contributors',
        group_separator_after='rmse_nor', C3_units='percentage points')


def write_pdf(rows, metadata, path):
    names = [metadata['baseline_experiment'], *metadata['comparison_experiments']]
    columns = [names, names[1:], names[1:], names[1:]]
    ratios = [len(cols) for cols in columns]
    width = max(7.7, 2.2+.94*sum(ratios))
    figure, axes = plt.subplots(1, 4, figsize=(width, 7.2),
        gridspec_kw=dict(width_ratios=ratios, left=1.27/width, right=.985, top=.85, bottom=.26, wspace=.20))
    weighted = metadata.get('weighting_scheme') == 'area_class_balanced'
    aggregation = metadata.get('aggregation', 'unweighted_median')
    title = ('Daily discharge performance | Area-class-balanced weighted '+aggregation.removeprefix('weighted_') if weighted else
             'Daily discharge performance | Unweighted station median')
    figure.suptitle(title, y=.975, fontsize=13, fontweight='bold')
    start, end = metadata['selection_settings']['start_date'], metadata['selection_settings']['end_date']
    figure.text(.5, .932, f'{metadata["observation_product"]} | {start} to {end} | '
                f'{metadata["n_observation_selected"]} observation-selected | {metadata["selection_mode"]}',
                ha='center', fontsize=9)
    titles = ('(a) Absolute score', '(b) C1\nRelative score', '(c) C2\nScore Table\ngap fraction', '(d) C3\nChange in\npercentile')
    cells = {(row['panel'], row['metric'], row['experiment']): row for row in rows}
    for index, (ax, panel, cols, bounds) in enumerate(zip(axes, PANELS, columns, BOUNDS)):
        matrix = np.array([[cells[panel, metric, name]['display_value'] for name in cols] for metric in METRICS])
        cmap = ListedColormap(P9 if index == 0 else T9).with_extremes(bad='#e2e2e2')
        norm = BoundaryNorm(bounds, cmap.N, clip=True)
        image = ax.imshow(np.ma.masked_invalid(matrix), cmap=cmap, norm=norm, aspect='auto', interpolation='nearest')
        ax.set_title(titles[index], fontsize=9.5, pad=12, loc='center')
        labels = [name.removeprefix('glb_15min_').upper() if name.startswith('glb_15min_') else name for name in cols]
        ax.set_xticks(range(len(cols)), labels, fontsize=9)
        ax.tick_params(axis='x', length=0, pad=7)
        ax.set_yticks(range(12), LABELS if index == 0 else ['']*12, fontsize=9)
        ax.tick_params(axis='y', length=0, pad=7)
        ax.set_xticks(np.arange(-.5, len(cols)), minor=True)
        ax.set_yticks(np.arange(-.5, 12), minor=True)
        ax.grid(which='minor', color='white', linewidth=.6)
        ax.tick_params(which='minor', length=0)
        ax.axhline(5.5, color='#303030', lw=1.8)
        for metric_index, metric in enumerate(METRICS):
            for col_index, name in enumerate(cols):
                row = cells[panel, metric, name]
                value = row['display_value']
                color = cmap(norm(value)) if np.isfinite(value) else (1, 1, 1, 1)
                luminance = .2126*color[0]+.7152*color[1]+.0722*color[2]
                foreground = 'white' if luminance < .48 else '#151515'
                text = 'N/A' if not np.isfinite(value) else f'{value:.2f}' if abs(value) < 100 else f'{value:.2g}'
                ax.text(col_index, metric_index-.12, text, ha='center', va='center', color=foreground, fontsize=9)
                ax.text(col_index, metric_index+.22, f'n={row["n_stations"]}', ha='center', va='center', color=foreground, fontsize=6.5)
        box = ax.get_position()
        cax = figure.add_axes([box.x0, .195, box.width, .018])
        bar = figure.colorbar(image, cax=cax, orientation='horizontal', extend='both',
                             ticks=[bounds[0], 0, bounds[-1]])
        bar.ax.tick_params(labelsize=7, length=2)
        bar.set_label(('Original metric', 'Displayed delta', 'Gap fraction', 'Percentage points')[index], fontsize=8)
    profile = 'signed efficiencies (paper Eq. 8)' if metadata['c2_profile'] == 'paper_signed' else 'absolute efficiencies (Legacy score table)'
    note = ('Area-class-balanced (equal class weights); lower weighted quantiles. ' +
            f"Area source: {metadata['weighting']['area_source']}; lower edges (km²): {metadata['weighting']['area_bins']}.\n"
            if weighted else 'Each eligible station contributes equally.\n')
    note += ('Numbers are weighted '+aggregation.removeprefix('weighted_')+'; C3 uses an unweighted baseline reference.\n' if weighted else 'Numbers are medians; ')
    figure.text(.035, .025, note + 'C1 error rows: negative display = improvement; C1 performance rows and C2/C3: positive = improvement.\n'
                f'C2: {profile}. C3: Legacy baseline rank minus 50; ties use SciPy rank.\n'
                'n is the finite contribution count. Colors saturate at Legacy limits; values are not clipped.',
                fontsize=7.5, linespacing=1.5)
    figure.savefig(path, format='pdf', metadata={'Title': 'Score table daily discharge performance summary',
                                               'Subject': metadata['c2_profile']+'; '+aggregation})
    plt.close(figure)
