"""Small synthetic checks of area/part planning, shared rendering and publication."""
import csv
import hashlib
from pathlib import Path
import re
import shutil
import subprocess

import numpy as np
import pytest

from metrics.scripts import hydrograph_bundle as bundle
from metrics.scripts import hydrograph_periods as periods
from metrics.scripts import plot_hydrograph_pdf as plot
from test_hydrograph_periods import long_inputs, options


def read_csv(path):
    with Path(path).open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def text(path):
    return subprocess.check_output(['pdftotext', '-layout', str(path), '-'], text=True)


def test_area_boundaries_unknown_and_stable_partition():
    values = [100000, None, 999.9, 1000, 10000, 0, -1, 'bad', np.nan, np.inf, 1]
    stations = {f'{i:03d}': {'area_km2': value, 'grdc_area': 99999} for i, value in enumerate(values)}
    order = list(reversed(stations))
    groups = bundle.area_groups(order, stations, bundle.thresholds('1000 10000 100000'), True)
    assert {name: ids for name, _, _, ids in groups} == {
        'small': ['010', '002'], 'medium': ['003'], 'large': ['004'],
        'very_large': ['000'], 'unknown': ['009','008','007','006','005','001']}
    assert sorted(ident for *_, ids in groups for ident in ids) == sorted(order)
    assert bundle.area_groups(order, stations, (5.,), False)[0][3] == order
    custom = bundle.area_groups(order, stations, bundle.thresholds([1, 1000]), True)
    assert custom[1][3] == ['010', '002']  # Lower bound inclusive.
    for bad in ('', '1 1', '-1 2', '2 1', 'nan', 'inf', 'x'):
        with pytest.raises(ValueError):
            bundle.thresholds(bad)


def test_area_filenames_encode_dynamic_bounds_and_are_unique():
    def filenames(limits, values):
        ids = [f'{i:03d}' for i in range(len(values))]
        stations = {ident: {'area_km2': value} for ident, value in zip(ids, values)}
        groups = bundle.area_groups(ids, stations, limits, True)
        parts = bundle.plan(groups, ['detail', 'overview'], 1, 1)
        names = [f"{part['kind']}/GRDC_2019_hydrograph"
                 f"{'_overview' if part['kind'] == 'overview' else ''}"
                 f"{part['filename_suffix']}.pdf" for part in parts]
        return groups, parts, names

    groups, parts, names = filenames(bundle.thresholds('1000 10000 100000'),
                                     [999, 1000, 10000, 100000, None])
    assert [p['filename_suffix'] for p in parts if p['kind'] == 'detail'] == [
        '_lt1000km2', '_1000-10000km2', '_10000-100000km2', '_ge100000km2', '_unknown']
    assert len(names) == len(set(names))

    custom_groups, custom_parts, custom_names = filenames(bundle.thresholds('250 2500.5 5000'),
                                                           [249, 250, 2500.5, 5000, None])
    assert [p['filename_suffix'] for p in custom_parts if p['kind'] == 'detail'] == [
        '_lt250km2', '_250-2500.5km2', '_2500.5-5000km2', '_ge5000km2', '_unknown']
    assert len(custom_names) == len(set(custom_names))
    assert names != custom_names
    assert [len(group[3]) for group in groups] == [1, 1, 1, 1, 1]
    assert [len(group[3]) for group in custom_groups] == [1, 1, 1, 1, 1]


def test_planner_no_empty_parts_limit_and_type_separation():
    ids = [f'{i:04d}' for i in range(13)]
    groups = [('small', 0, 1000, ids), ('unknown', '', '', [])]
    for limit, sizes in [(2, [2, 2, 1]), (0, [5])]:
        parts = bundle.plan(groups, ['detail', 'overview'], 3, limit)
        for kind in ('detail', 'overview'):
            selected = [p for p in parts if p['kind'] == kind]
            assert [len(p['pages']) for p in selected] == sizes
            assert [i for p in selected for page in p['pages'] for i in page] == ids
            assert [p['part'] for p in selected] == list(range(1, len(sizes) + 1))
            assert all(p['filename_suffix'] == '_lt1000km2' for p in selected)
            assert all(p['multiple_parts'] for p in selected)
            assert [f"hydrograph{p['filename_suffix']}_part{p['part']:02d}.pdf"
                    for p in selected] == [
                        'hydrograph_lt1000km2_part01.pdf',
                        'hydrograph_lt1000km2_part02.pdf',
                        'hydrograph_lt1000km2_part03.pdf']
        assert not any(p['area_class'] == 'unknown' for p in parts)


def test_parallel_equivalence_index_period_csv_and_overwrite(long_inputs, tmp_path, monkeypatch, capsys):
    if not all(shutil.which(x) for x in ('pdfunite', 'pdftotext', 'pdftoppm')):
        pytest.skip('PDF merge/text/pixel comparison requires Poppler')
    # The old workflow defines the unchanged period CSV and metadata precedence.
    legacy = plot.run(**long_inputs, **options(tmp_path))
    expected_csv = Path(legacy['outputs'][-1]).read_bytes()
    calls = []
    read = plot.read_daily
    def count(*args, **kwargs):
        calls.append(args[0]); return read(*args, **kwargs)
    monkeypatch.setattr(plot, 'read_daily', count)
    config = dict(period_mode='auto', write_overview=True, write_period_csv=True,
                  sort_by='original', sort_experiment='nat', stations_per_page=1,
                  split_by_area=False, max_pages_per_pdf=2, pages_per_job=1)
    results = []
    for workers in (1, 2):
        output = tmp_path / f'workers-{workers}' / 'synthetic.pdf'
        result = plot.run(**long_inputs, **config, output_file=output, pdf_workers=workers)
        assert len(calls) == 4 * workers  # prepare in parent only, once/source/run.
        rows = read_csv(result['index'])
        assert len(rows) == 4
        actual = {}
        for row in rows:
            path = Path(result['index']).parent / row['pdf_filename']
            assert path.is_file() and path.parent.name == row['plot_type']
            content = text(path)
            assert content.count('\f') == int(row['page_count']) == 2
            ids = re.findall(r'GRDC (\d{3})', content)
            assert len(ids) == int(row['station_count']) == 2
            assert (ids[0], ids[-1]) == (row['first_station_id'], row['last_station_id'])
            assert all(x in content for x in ('Baseline: nat', 'comparisons: lev, new', 'Part', 'Page', 'Evaluation:'))
            actual.setdefault(row['plot_type'], []).extend(ids)
            assert row['evaluation_start_date'] == '2000-01-01'
            subprocess.run(['pdftoppm', '-r', '30', '-png', str(path), str(path.with_suffix(''))], check=True, capture_output=True)
        assert actual == {'detail': ['004','002','001','003'], 'overview': ['004','002','001','003']}
        report = next(Path(p) for p in result['outputs'] if p.endswith('_period_selection.csv'))
        assert report.name == 'synthetic_period_selection.csv'
        assert report.read_bytes() == expected_csv
        names = [Path(path).relative_to(Path(result['index']).parent).as_posix()
                 for path in result['outputs']]
        assert len(names) == len(set(names))
        assert set(names) == {
            'detail/synthetic_part01.pdf', 'detail/synthetic_part02.pdf',
            'overview/synthetic_overview_part01.pdf', 'overview/synthetic_overview_part02.pdf',
            'synthetic_pdf_index.csv', 'synthetic_period_selection.csv'}
        results.append((result, rows))
    progress = capsys.readouterr().out
    assert 'Rendering 4 jobs into 4 PDFs; effective workers=1' in progress
    assert 'Rendering 4 jobs into 4 PDFs; effective workers=2' in progress
    # Same content, station order and raster pixels, independent of worker count.
    a, b = results
    assert a[1] == b[1]
    for row in a[1]:
        first = Path(a[0]['index']).parent / row['pdf_filename']
        second = Path(b[0]['index']).parent / row['pdf_filename']
        assert text(first) == text(second)
        assert [hashlib.sha256(p.read_bytes()).digest() for p in sorted(first.parent.glob(first.stem+'-*.png'))] == [
                hashlib.sha256(p.read_bytes()).digest() for p in sorted(second.parent.glob(second.stem+'-*.png'))]
    seq, rows = a
    output = tmp_path/'workers-1'/'synthetic.pdf'
    with pytest.raises(FileExistsError):
        plot.run(**long_inputs, **config, output_file=output)
    before = {Path(p): Path(p).read_bytes() for p in seq['outputs']}
    def fail(*args, **kwargs):
        raise OSError('synthetic rendering failure')
    with monkeypatch.context() as patch:
        patch.setattr(bundle, 'render_job', fail)
        with pytest.raises(OSError, match='synthetic rendering failure'):
            plot.run(**long_inputs, **config, output_file=output, overwrite=True)
    assert all(p.read_bytes() == value for p, value in before.items())
    unrelated = output.parent/'detail'/'another_config_part01.pdf'
    unrelated.write_bytes(b'keep')
    config.update(max_pages_per_pdf=0, write_overview=False)
    replacement = plot.run(**long_inputs, **config, output_file=output, overwrite=True)
    assert len(read_csv(replacement['index'])) == 1
    assert all(not p.exists() for p in before if p.suffix == '.pdf' and p.name.endswith('part02.pdf'))
    assert all(not p.exists() for p in before if p.parent.name == 'overview')
    assert unrelated.read_bytes() == b'keep'


def test_actual_area_outputs_keep_metadata_precedence(long_inputs, tmp_path):
    result = plot.run(**long_inputs, **options(tmp_path), split_by_area=True,
                      area_thresholds='101 102', max_pages_per_pdf=1)
    rows = read_csv(result['index'])
    # NetCDF standardized areas (100/101/102) take precedence over Station List
    # values (30/20/10). The observation-absent station keeps its listed area 40.
    for kind in ('detail', 'overview'):
        chosen = [row for row in rows if row['plot_type'] == kind]
        assert [(r['area_class'], int(r['station_count'])) for r in chosen] == [
            ('area_01', 2), ('area_02', 1), ('area_03', 1)]
        assert [r['first_station_id'] for r in chosen] == ['004', '001', '003']
        assert [Path(r['pdf_filename']).name for r in chosen] == [
            'detail_lt101km2.pdf' if kind == 'detail' else 'detail_overview_lt101km2.pdf',
            'detail_101-102km2.pdf' if kind == 'detail' else 'detail_overview_101-102km2.pdf',
            'detail_ge102km2.pdf' if kind == 'detail' else 'detail_overview_ge102km2.pdf']


def test_publication_rolls_back_deleted_obsolete_part(tmp_path, monkeypatch):
    work = tmp_path/'work'; work.mkdir()
    source = work/'new.pdf'; source.write_bytes(b'new')
    target = tmp_path/'part001.pdf'; target.write_bytes(b'old1')
    stale = [tmp_path/'part002.pdf', tmp_path/'part003.pdf']
    for i, path in enumerate(stale):
        path.write_bytes(f'old{i+2}'.encode())
    original = Path.unlink
    def fail(path, *args, **kwargs):
        if path == stale[1]:
            raise OSError('synthetic deletion failure')
        return original(path, *args, **kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Path, 'unlink', fail)
        with pytest.raises(OSError, match='synthetic deletion failure'):
            periods.publish_bundle([(source, target)], True, work, obsolete=stale)
    assert [p.read_bytes() for p in [target, *stale]] == [b'old1', b'old2', b'old3']


def test_manifest_and_symlink_guards(tmp_path):
    manifest = tmp_path/'manifest.json'
    manifest.write_text('{"version":1,"prefix":"x","files":["../outside.pdf"]}')
    with pytest.raises(ValueError, match='Unsafe'):
        bundle.owned_files(manifest, 'x')
    manifest.write_text('{"version":1,"prefix":"x","files":["detail/another_part001.pdf"]}')
    with pytest.raises(ValueError, match='does not belong'):
        bundle.owned_files(manifest, 'x')
    manifest.unlink(); manifest.symlink_to(tmp_path/'absent')
    with pytest.raises(ValueError, match='Unsafe'):
        bundle.owned_files(manifest, 'x')
