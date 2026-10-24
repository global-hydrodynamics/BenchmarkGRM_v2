"""Area-partitioned hydrograph planning, bounded rendering and owned publication."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import csv
import json
import multiprocessing
from pathlib import Path
import shutil
import subprocess
import tempfile

import matplotlib
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np

if __package__:
    from . import plot_hydrograph_pdf as plot
    from .hydrograph_periods import CSV_FIELDS, check_outputs, publish_bundle
else:
    import plot_hydrograph_pdf as plot
    from hydrograph_periods import CSV_FIELDS, check_outputs, publish_bundle

INDEX_FIELDS = ('plot_type', 'area_class', 'area_min_km2', 'area_max_km2',
                'part_number', 'pdf_filename', 'station_count', 'page_count',
                'first_station_id', 'last_station_id',
                'evaluation_start_date', 'evaluation_end_date')
_RENDER = None


def thresholds(values):
    values = values.split() if isinstance(values, str) else values
    try:
        result = tuple(float(value) for value in values)
    except (TypeError, ValueError) as exc:
        raise ValueError('AREA_THRESHOLDS must be increasing positive numbers') from exc
    if not result or any(not np.isfinite(v) or v <= 0 for v in result) or any(
            a >= b for a, b in zip(result, result[1:])):
        raise ValueError('AREA_THRESHOLDS must be strictly increasing positive numbers')
    return result


def area_groups(order, stations, limits, split):
    """Stable partition AFTER global sorting; never substitute another area field."""
    if not split:
        return [('combined', '', '', list(order))]
    names = (('small', 'medium', 'large', 'very_large') if limits == (1000., 10000., 100000.)
             else tuple(f'area_{i + 1:02d}' for i in range(len(limits) + 1)))
    bounds = (0., *limits, '')
    groups = [(name, bounds[i], bounds[i + 1], []) for i, name in enumerate(names)]
    groups.append(('unknown', '', '', []))
    for ident in order:
        value = plot.number(stations[ident].get('area_km2'))
        index = int(np.searchsorted(limits, value, side='right')) if np.isfinite(value) and value > 0 else -1
        groups[index][3].append(ident)
    return groups


def _threshold_label(value):
    """Return a compact, round-trip-safe numeric token for output filenames."""
    label = repr(float(value))
    return label[:-2] if label.endswith('.0') else label


def area_filename_suffix(name, lower, upper):
    """Describe the existing half-open class bounds in km2 filename labels."""
    if name == 'combined':
        return ''
    if name == 'unknown':
        return '_unknown'
    if upper == '':
        return f'_ge{_threshold_label(lower)}km2'
    if float(lower) == 0:
        return f'_lt{_threshold_label(upper)}km2'
    return f'_{_threshold_label(lower)}-{_threshold_label(upper)}km2'


def plan(groups, kinds, stations_per_page, max_pages):
    parts = []
    for kind in kinds:
        for name, lower, upper, order in groups:
            pages = [order[i:i + stations_per_page] for i in range(0, len(order), stations_per_page)]
            size = max_pages or len(pages) or 1
            chunks = [pages[first:first + size] for first in range(0, len(pages), size)]
            filename_suffix = area_filename_suffix(name, lower, upper)
            for index, chunk in enumerate(chunks, 1):
                parts.append(dict(kind=kind, area_class=name, lower=lower, upper=upper,
                                  part=index, multiple_parts=len(chunks) > 1,
                                  filename_suffix=filename_suffix, pages=chunk))
    return parts


def initialize_renderer(metadata, aligned, shape, periods, overview, settings):
    global _RENDER
    data = replace(metadata, values=np.memmap(aligned, dtype=np.float64, mode='r', shape=shape))
    _RENDER = (data, periods, overview, settings,
               {ident: i for i, ident in enumerate(data.stations)})


def close_renderer():
    global _RENDER
    if _RENDER is not None:
        _RENDER[0].values._mmap.close()
        _RENDER = None


def area_label(part):
    lower, upper = part['lower'], part['upper']
    if part['area_class'] == 'unknown':
        span = 'missing/invalid/nonpositive area'
    elif part['area_class'] == 'combined':
        span = 'all drainage areas'
    elif upper == '':
        span = f'area >= {lower:g} km²'
    elif lower == 0:
        span = f'0 < area < {upper:g} km²'
    else:
        span = f'{lower:g} <= area < {upper:g} km²'
    return f"{part['area_class']} ({span})"


def render_job(job):
    """A job never crosses plot-type, area-class or final-part boundaries."""
    data, periods, overview, settings, columns = _RENDER
    part, first, stop, destination = job
    configuration, spp, product, experiments = settings
    with matplotlib.rc_context({'pdf.fonttype': 42, 'font.family': 'DejaVu Sans'}):
        with PdfPages(destination, metadata={'Title': f"{product} {part['kind']} {area_label(part)}",
                      'Subject': configuration + '; ' + '; '.join(data.alignment),
                      'Author': 'Benchmark_v2'}) as pdf:
            for index in range(first, stop):
                ids = part['pages'][index]
                figure = None
                try:
                    if part['kind'] == 'overview':
                        figure = plot.draw_overview_page(data, ids, columns, spp, index + 1,
                            len(part['pages']), configuration, *overview)
                    elif spp == 1:
                        ident = ids[0]
                        figure = plot.draw_page(data, columns[ident], ident, periods[ident])
                        figure.texts[-1].set_text(f"{index + 1} / {len(part['pages'])}")
                        figure.text(.94, .985, configuration, fontsize=7, ha='right', va='top')
                    else:
                        figure = plot.draw_grid_page(data, ids, columns, spp, index + 1,
                            len(part['pages']), configuration, periods)
                    # Separate from the existing legends, metrics and scientific labels.
                    heading = f"{product} | {part['kind'].title()} | {area_label(part)} | Part {part['part']} | Page {index + 1}/{len(part['pages'])}"
                    figure.text(.055, .007, heading, fontsize=6, va='bottom')
                    if part['kind'] == 'overview' or spp != 1:
                        figure.texts[0].set_text(heading.rsplit(' | Page ', 1)[0])
                        figure.texts[0].set_fontsize(9)
                    evaluation = f'Evaluation: {data.dates[0]} to {data.dates[-1]} | {experiments}'
                    if part['kind'] == 'overview':
                        evaluation += f'\nOverview: {overview[0]} to {overview[1]}'
                        if overview[2]:
                            evaluation += ' (no complete calendar year; evaluation span)'
                    elif spp != 1:
                        evaluation = 'Metrics / IMI | ' + evaluation
                    figure.text(.055, .888, evaluation, fontsize=6, va='bottom')
                    pdf.savefig(figure)
                finally:
                    if figure is not None:
                        figure.clear()
    return str(destination)


def merge_pdfs(paths, destination, work):
    """Bound file descriptors/argument size, even when page limiting is disabled."""
    paths = list(paths)
    if len(paths) > 1 and shutil.which('pdfunite') is None:
        raise RuntimeError('Merging PDF jobs requires Poppler pdfunite on PATH')
    level = 0
    while len(paths) > 1:
        merged = []
        for first in range(0, len(paths), 32):
            chunk = paths[first:first + 32]
            if len(chunk) == 1:
                merged.extend(chunk)
                continue
            target = work / f'merge-{destination.stem}-{level}-{first}.pdf'
            subprocess.run(['pdfunite', *map(str, chunk), str(target)], check=True, capture_output=True)
            merged.append(target)
        paths = merged
        level += 1
    shutil.copyfile(paths[0], destination)


def owned_files(manifest, prefix):
    check_outputs([manifest], set(), True)
    if not manifest.exists():
        return set()
    payload = json.loads(manifest.read_text(encoding='utf-8'))
    if payload.get('version') != 1 or payload.get('prefix') != prefix:
        raise ValueError('Invalid hydrograph bundle manifest')
    result = set()
    for value in payload['files']:
        path = Path(value)
        if path.as_posix() != value or path.is_absolute() or '..' in path.parts:
            raise ValueError('Unsafe hydrograph manifest path')
        valid_name = path.name == f'{prefix}.pdf' or path.name.startswith(prefix + '_')
        if path.parent.as_posix() not in ('.', 'detail', 'overview') or not valid_name:
            raise ValueError('Manifest file does not belong to this hydrograph output base')
        result.add(path)
    return result


def write_csv(path, fields, rows):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def run_bundle(*, output_file, overwrite, stations_per_page, sort_by, sort_order,
               sort_experiment, sort_metric, period_mode, detail_years, fallback_years,
               min_obs_coverage, detail_start_date, detail_end_date, write_overview,
               overview_years, write_period_csv, split_by_area, area_thresholds,
               max_pages_per_pdf, pdf_workers, pages_per_job, **inputs):
    if type(split_by_area) is not bool:
        raise ValueError('SPLIT_BY_AREA must be a boolean')
    limits = thresholds(area_thresholds)
    for name, value, minimum in [('MAX_PAGES_PER_PDF', max_pages_per_pdf, 0),
                                  ('PDF_WORKERS', pdf_workers, 1), ('PAGES_PER_JOB', pages_per_job, 1)]:
        if type(value) is not int or value < minimum:
            raise ValueError(f'{name} must be an integer >= {minimum}')
    experiments = (inputs['baseline'], *inputs['compare'])
    plot.validate_options(stations_per_page, sort_by, sort_order, sort_experiment, experiments, sort_metric)
    output = Path(output_file)
    if output.suffix.lower() != '.pdf':
        raise ValueError('Hydrograph output must have a .pdf suffix')
    # The base stem is the stable product/type name. Configuration provenance
    # is recorded separately; users choose another base or directory to retain
    # multiple configurations side by side.
    prefix = output.stem.encode('utf-8')[:180].decode('utf-8', errors='ignore')
    root = output.parent
    manifest = root / f'.{prefix}_manifest.json'
    root.mkdir(parents=True, exist_ok=True)
    for directory in (root, root / 'detail', root / 'overview'):
        if directory.is_symlink() or (directory.exists() and not directory.is_dir()):
            raise ValueError(f'Unsafe hydrograph output directory: {directory}')
    sources = {Path(value).resolve() for key, value in inputs.items()
               if value is not None and (key.endswith(('_file', '_metrics')) or key == 'station_list')}
    sources.update(Path(value).resolve() for key in ('model_files', 'metrics_files', 'improvement_files')
                   for value in inputs.get(key, []) or [])
    sources.update(path.with_suffix('.nc') for path in list(sources) if path.suffix == '.csv')
    check_outputs([output, manifest], sources, overwrite)
    lock = root / f'.metrics-hydrograph-{prefix}.lock'
    lock.mkdir()
    data = None
    try:
        old = owned_files(manifest, prefix)
        check_outputs([root / path for path in old], sources, overwrite)
        with tempfile.TemporaryDirectory(prefix='.metrics-hydrograph-bundle-', dir=root) as directory:
            work = Path(directory)
            data = plot.prepare(**inputs, values_file=work / 'aligned.dat')
            periods = plot.select_periods(data.dates, data.values[0], data.stations,
                mode=period_mode, detail_years=detail_years, fallback_years=fallback_years,
                min_obs_coverage=min_obs_coverage, detail_start_date=detail_start_date,
                detail_end_date=detail_end_date)
            overview = plot.overview_period(data.dates, overview_years)
            order = plot.sort_stations(data, sort_by, sort_order, sort_experiment, sort_metric)
            parts = plan(area_groups(order, data.stations, limits, split_by_area),
                         ['detail', 'overview'] if write_overview else ['detail'],
                         stations_per_page, max_pages_per_pdf)
            configuration = plot.configuration_suffix(stations_per_page, sort_by, sort_order,
                                                       sort_experiment, sort_metric, experiments)
            settings = (configuration, stations_per_page, inputs['obs_product'],
                        f"Baseline: {experiments[0]}; comparisons: {', '.join(experiments[1:])}")
            jobs, groups, rows, pairs = [], [], [], []
            for part in parts:
                part_suffix = f"_part{part['part']:02d}" if part['multiple_parts'] else ''
                kind_suffix = '_overview' if part['kind'] == 'overview' else ''
                relative = Path(part['kind']) / (
                    f"{prefix}{kind_suffix}{part['filename_suffix']}{part_suffix}.pdf")
                staged = work / relative
                staged.parent.mkdir(exist_ok=True)
                partials = []
                for first in range(0, len(part['pages']), pages_per_job):
                    partial = work / f'job-{len(jobs):06d}.pdf'
                    jobs.append((part, first, min(first + pages_per_job, len(part['pages'])), partial))
                    partials.append(partial)
                groups.append((partials, staged))
                ids = [ident for page in part['pages'] for ident in page]
                rows.append(dict(plot_type=part['kind'], area_class=part['area_class'],
                    area_min_km2=part['lower'], area_max_km2=part['upper'], part_number=part['part'],
                    pdf_filename=relative.as_posix(), station_count=len(ids), page_count=len(part['pages']),
                    first_station_id=ids[0], last_station_id=ids[-1],
                    evaluation_start_date=str(data.dates[0]), evaluation_end_date=str(data.dates[-1])))
                pairs.append((staged, root / relative))
            index = work / f'{prefix}_pdf_index.csv'
            write_csv(index, INDEX_FIELDS, rows)
            pairs.append((index, root / index.name))
            if write_period_csv:
                report = work / f'{prefix}_period_selection.csv'
                write_csv(report, CSV_FIELDS, (periods[ident] for ident in order))
                pairs.append((report, root / report.name))
            new = {target.relative_to(root) for _, target in pairs}
            targets = [target for _, target in pairs]
            check_outputs(targets, sources, overwrite)
            for path in new - old:
                if (root / path).exists():
                    raise FileExistsError(f'Refusing to replace an unowned hydrograph output: {root / path}')
            if any(len(paths) > 1 for paths, _ in groups) and shutil.which('pdfunite') is None:
                raise RuntimeError('Merging PDF jobs requires Poppler pdfunite on PATH')
            data.values.flush()
            initargs = (replace(data, values=None), work / 'aligned.dat', data.values.shape,
                        periods, overview, settings)
            effective_workers = min(pdf_workers, len(jobs))
            print(f'Rendering {len(jobs)} jobs into {len(parts)} PDFs; effective workers={effective_workers}', flush=True)
            if effective_workers == 1:
                initialize_renderer(*initargs)
                try:
                    for job in jobs:
                        render_job(job)
                finally:
                    close_renderer()
            elif effective_workers > 1:
                with ProcessPoolExecutor(max_workers=effective_workers,
                        mp_context=multiprocessing.get_context('spawn'),
                        initializer=initialize_renderer, initargs=initargs) as executor:
                    for _ in executor.map(render_job, jobs, chunksize=1):
                        pass
            for partials, staged in groups:
                merge_pdfs(partials, staged, work)
            staged_manifest = work / manifest.name
            staged_manifest.write_text(json.dumps(dict(version=1, prefix=prefix,
                files=sorted(path.as_posix() for path in new)), indent=2) + '\n', encoding='utf-8')
            for target in targets:
                if target.parent.is_symlink() or (target.parent.exists() and not target.parent.is_dir()):
                    raise ValueError(f'Unsafe hydrograph output directory: {target.parent}')
                target.parent.mkdir(exist_ok=True)
            pairs.append((staged_manifest, manifest))
            # Only paths explicitly owned by the prior manifest can be removed.
            publish_bundle(pairs, overwrite, work, obsolete=[root / path for path in old - new])
            outputs = [str(target) for _, target in pairs if target != manifest]
    finally:
        if data is not None and isinstance(data.values, np.memmap):
            data.values._mmap.close()
        lock.rmdir()
    print(f'Stations={len(order)}; PDFs={len(parts)}; index: {root / index.name}', flush=True)
    return dict(requested=len(order), pages=sum(len(part['pages']) for part in parts),
                outputs=outputs, index=str(root / index.name))
