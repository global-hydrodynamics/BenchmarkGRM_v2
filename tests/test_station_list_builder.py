"""Synthetic catalogue tests; runnable with unittest or pytest, no GRDC data."""
import contextlib
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'observation'))
from scripts import build_station_list as builder

HEADERS = ['ID', 'lat_MERIT', 'lon_MERIT', 'area_MERIT', 'unused1', 'unused2',
           'river', 'station', 'country', 'lat_GRDC', 'lon_GRDC', 'area_GRDC']
COLUMNS = dict(zip(builder.FIELDS, [1, 2, 3, 4, 8, 7, 9, 10, 11, 12]))


class StationListTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='station-list-tests-')
        self.root = Path(self.temporary.name)
        self.addCleanup(self.temporary.cleanup)

    def catalogue(self, rows=None, suffix='.xlsx', headers=None):
        rows = rows if rows is not None else [
            ['0002', 10, 20, 123, None, None, 'Rivière', 'Café 測站', 'JP', 11, 21, 120],
            [1001, -10, -20, 456, None, None, 'River2', 'Station2', 'US', -11, -21, 450],
        ]
        headers = headers or HEADERS
        source = self.root / ('catalogue' + suffix)
        if suffix == '.xlsx':
            book = Workbook()
            sheet = book.active
            sheet.title = 'Sheet1'
            sheet.append(headers)
            sheet.append([None] * len(headers))
            for row in rows:
                sheet.append(row)
            book.save(source)
            book.close()
        else:
            with source.open('w', encoding='utf-8-sig', newline='') as stream:
                writer = csv.writer(stream, delimiter='\t' if suffix == '.tsv' else ',')
                writer.writerows([headers, [''] * len(headers), *rows])
        return source

    def run_builder(self, source, **options):
        settings = dict(input_file=source, output_file=self.root/'Station_List.csv', columns=COLUMNS)
        settings.update(options)
        with contextlib.redirect_stdout(io.StringIO()):
            return builder.build_station_list(**settings)

    def csv_rows(self):
        with (self.root/'Station_List.csv').open(newline='', encoding='utf-8') as stream:
            return list(csv.DictReader(stream))

    def test_all_formats_primary_original_mapping_order_unicode(self):
        for suffix in ('.xlsx', '.csv', '.tsv'):
            with self.subTest(format=suffix):
                source = self.catalogue(suffix=suffix)
                rows, metadata = self.run_builder(source, overwrite=True)
                with (self.root/'Station_List.csv').open(encoding='utf-8', newline='') as stream:
                    reader = csv.DictReader(stream)
                    self.assertEqual(reader.fieldnames, list(builder.FIELDS))
                    saved = list(reader)
                self.assertEqual([r['station_id'] for r in saved], ['0002', '1001'])
                self.assertEqual(saved[0]['station_name'], 'Café 測站')
                self.assertEqual(rows[0]['latitude'], 10)
                self.assertEqual(rows[0]['longitude'], 20)
                self.assertEqual(rows[0]['area_km2'], 123)
                self.assertEqual(rows[0]['lat_GRDC'], 11)
                self.assertEqual(rows[0]['lon_GRDC'], 21)
                self.assertEqual(rows[0]['area_GRDC'], 120)
                self.assertEqual(metadata['primary_coordinate_source'], 'MERIT Hydro')
                self.assertEqual(metadata['original_coordinate_source'], 'GRDC')

    def test_explicit_numbers_accept_different_headers(self):
        source = self.catalogue(headers=[f'field_{i}' for i in range(12)])
        rows, metadata = self.run_builder(source)
        self.assertEqual(rows[0]['latitude'], 10)
        self.assertEqual(metadata['source_column_names']['latitude'], 'field_1')
        self.assertEqual(metadata['source_column_numbers']['station_name'], 8)

    def test_column_remapping_is_one_based(self):
        source = self.catalogue(suffix='.csv')
        columns = dict(COLUMNS, latitude=3, longitude=2)
        rows, _ = self.run_builder(source, columns=columns)
        self.assertEqual(rows[0]['latitude'], 20)
        self.assertEqual(rows[0]['longitude'], 10)

    def test_integral_numeric_id_and_zero_formats(self):
        source = self.catalogue()
        from openpyxl import load_workbook
        book = load_workbook(source)
        sheet = book['Sheet1']
        sheet['A3'] = 7
        sheet['A3'].number_format = '00000'
        sheet['A4'] = 2969010.0
        book.save(source)
        book.close()
        rows, metadata = self.run_builder(source)
        self.assertEqual([r['station_id'] for r in rows], ['00007', '2969010'])
        self.assertEqual(metadata['id_normalization_counts']['numeric_without_zero_format'], 1)
        self.assertTrue(metadata['warnings'])

    def test_duplicate_ids_are_fatal_with_source_rows(self):
        source = self.catalogue(rows=[['001', 1, 2, 3, '', '', 'R', 'S', 'JP', 1, 2, 3]] * 2)
        with self.assertRaisesRegex(ValueError, 'duplicate IDs: 1.*row 4.*first row 3'):
            self.run_builder(source)
        self.assertFalse((self.root/'Station_List.csv').exists())

    def test_numeric_and_text_duplicate_ids(self):
        source = self.catalogue(rows=[[7, 1, 2, 3, '', '', '', 'S'], ['7', 1, 2, 3, '', '', '', 'S']])
        with self.assertRaisesRegex(ValueError, 'duplicate IDs: 1'):
            self.run_builder(source)

    def test_invalid_ids_are_fatal_not_omitted(self):
        for value in (None, '', 'NaN', -999, 1.5, True, 'a b', '#N/A', '=1+1'):
            with self.subTest(value=value):
                source = self.catalogue(rows=[[value, 1, 2, 3, '', '', '', 'S']])
                with self.assertRaisesRegex(ValueError, 'Invalid station IDs'):
                    self.run_builder(source)
        self.assertFalse((self.root/'Station_List.csv').exists())

    def test_missing_required_values_retained_without_fallback(self):
        source = self.catalogue(rows=[['001', -999, 181, 0, '', '', 'R', None, 'JP', 11, 21, 120]])
        rows, meta = self.run_builder(source)
        self.assertEqual(len(rows), 1)
        self.assertEqual([rows[0][k] for k in ('latitude', 'longitude', 'area_km2', 'station_name')], [''] * 4)
        self.assertEqual(rows[0]['lat_GRDC'], 11)
        self.assertEqual(rows[0]['area_GRDC'], 120)
        self.assertEqual(meta['rows_missing_merit_coordinates'], 1)
        self.assertEqual(meta['rows_missing_merit_area'], 1)
        self.assertEqual(len(meta['validation_issues']), 4)

    def test_strict_mode_fails_missing_required_but_not_optional(self):
        source = self.catalogue(rows=[['001', None, 20, 10, '', '', '', 'S']])
        with self.assertRaisesRegex(ValueError, 'Strict validation failed'):
            self.run_builder(source, strict_validation=True)
        self.assertFalse((self.root/'Station_List.csv').exists())
        source = self.catalogue(rows=[['001', 10, 20, 10, '', '', '', 'S', '', -999, None, -9999]])
        _, meta = self.run_builder(source, strict_validation=True)
        self.assertEqual(meta['rows_missing_original_metadata'], 1)

    def test_boundaries_and_missing_numeric_rules(self):
        for field, lo, hi in [('latitude', -90, 90), ('longitude', -180, 180)]:
            self.assertEqual(builder.numeric(lo, field), (float(lo), None))
            self.assertEqual(builder.numeric(hi, field), (float(hi), None))
            self.assertEqual(builder.numeric(hi + 1, field)[0], '')
        for value in (None, '', 'NaN', float('nan'), float('inf'), -999, -9999, 0, -1, 'bad'):
            with self.subTest(value=value):
                self.assertEqual(builder.numeric(value, 'area_km2')[0], '')
        self.assertEqual(builder.numeric(0, 'latitude'), (0, None))

    def test_blank_rows_and_header_start(self):
        source = self.catalogue(rows=[[], ['001', 1, 2, 3, '', '', '', 'S'], [], ['002', 1, 2, 3, '', '', '', 'T']])
        rows, meta = self.run_builder(source)
        self.assertEqual([r['station_id'] for r in rows], ['001', '002'])
        self.assertEqual(meta['total_source_rows'], 2)
        self.assertEqual(meta['blank_rows_skipped'], 2)
        self.assertEqual(meta['last_nonblank_source_row'], 6)

    def test_optional_zero_empty_omits_columns(self):
        columns = dict(COLUMNS, **dict.fromkeys(builder.OPTIONAL, 0))
        columns['country'] = ''
        rows, meta = self.run_builder(self.catalogue(), columns=columns)
        self.assertEqual(list(rows[0]), list(builder.REQUIRED))
        self.assertEqual(meta['output_columns'], list(builder.REQUIRED))
        self.assertEqual(meta['rows_missing_original_metadata'], 2)
        self.assertEqual(meta['missing_counts_by_field']['area_GRDC'], 2)

    def test_original_missing_normalization(self):
        source = self.catalogue(rows=[['001', 10, 20, 30, '', '', '', 'S', '', -999, 190, -1]])
        rows, meta = self.run_builder(source)
        self.assertEqual([rows[0][k] for k in ('lat_GRDC', 'lon_GRDC', 'area_GRDC')], ['', '', ''])
        self.assertEqual(meta['rows_missing_original_metadata'], 1)

    def test_provenance_and_workbook_preserved(self):
        source = self.catalogue(rows=[
            [1001, -10, -20, 456, None, None, 'River2', 'Station2', 'US', -11, -21, 450],
            ['0002', 10, 20, 123, None, None, 'Rivière', 'Café 測站', 'JP', 11, 21, 120],
        ])
        original = source.read_bytes()
        _, meta = self.run_builder(source)
        saved = json.loads((self.root/'Station_List_metadata.json').read_text())
        self.assertEqual(saved, meta)
        self.assertEqual(meta['input_sha256'], hashlib.sha256(original).hexdigest())
        self.assertEqual(source.read_bytes(), original)
        self.assertEqual((meta['sheet_name'], meta['header_row'], meta['data_start_row']), ('Sheet1', 1, 3))
        self.assertEqual(meta['source_column_names'], dict(zip(builder.FIELDS,
            ['ID', 'lat_MERIT', 'lon_MERIT', 'area_MERIT', 'station', 'river', 'country', 'lat_GRDC', 'lon_GRDC', 'area_GRDC'])))

    def test_deterministic_csv_and_no_sort_unless_requested(self):
        source = self.catalogue(rows=[
            [1001, -10, -20, 456, None, None, 'River2', 'Station2', 'US', -11, -21, 450],
            ['0002', 10, 20, 123, None, None, 'Rivière', 'Café 測站', 'JP', 11, 21, 120],
        ])
        self.run_builder(source)
        self.assertEqual([r['station_id'] for r in self.csv_rows()], ['1001', '0002'])
        first = (self.root/'Station_List.csv').read_bytes()
        self.run_builder(source, overwrite=True)
        self.assertEqual((self.root/'Station_List.csv').read_bytes(), first)
        self.assertNotIn(b'\r\n', first)
        self.run_builder(source, sort_ids=True, overwrite=True)
        self.assertEqual([r['station_id'] for r in self.csv_rows()], ['0002', '1001'])

    def test_overwrite_disabled_and_publication_failure_preserves_pair(self):
        source = self.catalogue()
        self.run_builder(source)
        csvfile = self.root/'Station_List.csv'
        metadata = self.root/'Station_List_metadata.json'
        before = (csvfile.read_bytes(), metadata.read_bytes())
        with self.assertRaises(FileExistsError):
            self.run_builder(source)
        with patch.object(builder, 'publish', side_effect=OSError('injected failure')):
            with self.assertRaisesRegex(OSError, 'injected failure'):
                self.run_builder(source, overwrite=True)
        self.assertEqual((csvfile.read_bytes(), metadata.read_bytes()), before)
        self.assertFalse(list(self.root.glob('.station-list-*')))
        self.assertFalse(list(self.root.glob('*.lock')))

    def test_mapping_and_input_protection(self):
        source = self.catalogue(suffix='.csv')
        for columns in (dict(COLUMNS, station_id=0), dict(COLUMNS, latitude=99)):
            with self.assertRaises(ValueError):
                self.run_builder(source, columns=columns)
        with self.assertRaisesRegex(ValueError, 'must not overwrite'):
            self.run_builder(source, output_file=source, overwrite=True)
        with self.assertRaisesRegex(ValueError, 'DATA_START_ROW'):
            self.run_builder(source, data_start_row=1)

    def test_sheet_and_formula_validation(self):
        source = self.catalogue()
        with self.assertRaisesRegex(ValueError, 'not found'):
            self.run_builder(source, sheet_name='missing')
        source = self.catalogue(rows=[['001', '=1+1', 20, 30, '', '', '', 'S']])
        rows, metadata = self.run_builder(source)
        self.assertEqual(rows[0]['latitude'], '')
        self.assertEqual(metadata['validation_issues'][0]['reason'], 'formula_or_excel_error_not_evaluated')

    def test_empty_table_and_missing_id_after_blank_row(self):
        with self.assertRaisesRegex(ValueError, 'No nonblank'):
            self.run_builder(self.catalogue(rows=[]))
        with self.assertRaisesRegex(ValueError, 'Invalid station IDs'):
            self.run_builder(self.catalogue(rows=[[], [None, 10, 20, 30, '', '', '', 'S']]))

    def test_cli_and_wrapper_from_unrelated_directory(self):
        source = self.catalogue()
        copied = self.root/'project with spaces/observation'
        (copied/'scripts/common').mkdir(parents=True)
        shutil.copy2(ROOT/'observation/scripts/build_station_list.py', copied/'scripts')
        shutil.copy2(ROOT/'observation/scripts/common/publication.py', copied/'scripts/common')
        text = (ROOT/'observation/t10-GRDC_2019_station_list.sh').read_text()
        import re
        settings = dict(INPUT_FILE=str(source), OUTPUT_FILE=str(self.root/'cli/Station_List.csv'), PYTHON=sys.executable)
        for name, value in settings.items():
            text, count = re.subn(rf'^{name}=.*$', lambda _: f'{name}="{value}"', text, count=1, flags=re.MULTILINE)
            self.assertEqual(count, 1)
        wrapper = copied/'t10-GRDC_2019_station_list.sh'
        wrapper.write_text(text)
        for cwd in (self.root, copied.parent):
            result = subprocess.run(['/bin/bash', str(wrapper)], cwd=cwd, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('Total stations: 2', result.stdout)
            if cwd == self.root:
                text = text.replace('OVERWRITE=false', 'OVERWRITE=true')
                wrapper.write_text(text)
        with (self.root/'cli/Station_List.csv').open(newline='') as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 2)


if __name__ == '__main__':
    unittest.main()
