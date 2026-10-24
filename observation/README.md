# Observation data preparation

For the sample and production tutorial, see [MANUAL.md](../MANUAL.md).
This guide covers source requirements, station-list preparation, observation
schemas, diagnostics and supported formats.

## Configuration

Sample `s*.sh` entrypoints keep all editable values in **USER SETTINGS** and
remain self-contained. Production `t*.sh` entrypoints load `settings/common.sh`
and `settings/test_cmf-GRDC.sh`, then apply **LOCAL OVERRIDES** and explicit
`BENCHMARK_*` invocation overrides, in that order. Paths derive after overrides;
relative paths are repository-relative and scripts work from other directories.
See [settings/README.md](../settings/README.md) for supported overrides, date
semantics, independent stage reruns and successful-run settings manifests.


> **Draft (October 2026)** — Current working example: GRDC daily discharge. This directory prepares observation datasets only; it does **not** perform gauge allocation, model-data extraction, benchmark statistics, or inter-product merging.

## s00: artificial 1990 sample discharge

The sample pipeline is `raw_day/ -> s00 -> dummy_raw/ -> s12 -> processed/`.
`raw_day/` contains original restricted GRDC records and is never modified.
`dummy_raw/` contains transformed GRDC-format test data, not genuine observations.
The sample converter refuses inputs without the s00 manifest and matching hashes.
Production t*.sh and the generic GRDC converter retain their original behavior.

```bash
bash observation/s00-GRDC_dummy_generate.sh
bash observation/s12-GRDC_dummy_convert.sh
bash observation/s13-GRDC_dummy_show_map.sh
```

Generation uses the same `stations_selected.csv` as s12 (100 requested IDs).
Optional s11 builds catalogue metadata only and reads no discharge values; it
does not switch the sample selection automatically. Ordinary sample users can
skip s00 when permitted prepared dummy data are supplied, and skip s12 when
the corresponding processed products are supplied. They need not possess the
restricted originals; missing prepared data must be obtained from an authorized
provider. Do not silently substitute old real-observation products.

### Generation algorithm and missingness

`scripts/generate_grdc_dummy.py` writes exactly 365 daily records for 1990 in
each available requested source file. Eligible years have at least
`ceil(MIN_VALID_FRACTION * 365)` usable days (default 80%); choose the highest
count, then prefer 1990, then the earliest year. Usable values are finite and
nonnegative; zero is valid. Calendar month/day mapping removes February 29
without shifting the remainder of leap years.

Consecutive target blocks contain 10 days (the final block contains 5). For each
block, sample one usable value from the corresponding source-year month/day
window and multiply it by one mean-one lognormal factor with coefficient of
variation `NOISE=0.15`. Every available day in that block receives the same value,
written to six decimal places. PCG64 streams use fixed `SEED=1990` plus a stable
SHA256-derived station-ID seed, independently of selection ordering.

If any original 1990 record exists, its finite/nonnegative availability mask
is authoritative; unlisted dates, missing sentinels, NaN/Inf and negative values
stay unavailable. Otherwise use the selected year's month/day mask and record
that fallback. No eligible year means an all-missing output. No donor in a
window means additional missing days, explicitly counted; no other window is
used to invent coverage. Missing source files remain missing-file placeholders
after conversion. No interpolation or missing-to-zero replacement occurs.

Station IDs, coordinates, areas, units and GRDC column/header conventions are
preserved. Date-range/count fields describe 1990, and headers identify artificial
test data. The deterministic `dummy_raw/generation_summary.json` records method
version, seed/RNG, noise, eligibility threshold, each selected year/mask source,
block/valid/missing/additional-missing counts, input/output paths and file hashes.
It contains no original discharge values. Source hashes are checked again before
publication; scoped locking, staging and rollback protect previous dummy outputs.

s12 uses `scripts.convert_dummy` around the unchanged Observation converter.
It validates the generated files, annotates staged NetCDF/CSV/YAML products as
artificial, and publishes the existing three-file schema with overwrite safeguards.
The notice is: **Artificial test discharge derived from GRDC observations; not
suitable for scientific evaluation.** Model and Matchup inputs are not regenerated.

Sampling and perturbing GRDC measurements does not establish redistribution
permission. Original `raw_day/` and new `dummy_raw/` are ignored; historical Git
tracking is a separate concern. Confirm applicable GRDC permission before
publishing dummy raw, processed data or derived benchmark figures/results.

## Purpose

Original river-discharge datasets use different storage layouts and station identifiers. The goal of `observation/` is to convert each source product (GRDC, later LamaH/CAMELS and satellite-derived products) into a common, documented representation:

- `discharge.nc`: discharge time series, with timestamps and essential numeric station coordinates;
- `stations.csv`: one metadata row per station;
- `metadata.yaml`: source version, processing details, and redistribution status.

Keep products separate. Potentially duplicate gauges between products will be identified by a later module, **not automatically merged**.

## t11: build the GRDC_2019 Station List

From the repository root, run `bash observation/t11-GRDC_2019_station_list.sh`.
Use the wrapper's absolute path when invoking it from another working directory.
The production wrapper loads catalogue/output paths from shared settings and
exposes sheet, header/data rows and **1-based** column mappings in LOCAL OVERRIDES.
The sample s11 keeps all editable settings in USER SETTINGS. XLSX requires
`openpyxl>=3.1`; CSV/TSV use only the standard library.
Sample wrapper paths are repository-relative or absolute. Production paths follow
the shared settings. Relative paths passed directly to the Station List Python
CLI are based on `observation/`. Normal Station List preparation does not modify
the source workbook or existing discharge products.

Verified input: `discharge/GRDC_2019/GRDC_MERIT_v400.xlsx`, **Sheet1**, header row 1,
blank row 2, data beginning at row 3. The actual columns are ID=1, lat_MERIT=2,
lon_MERIT=3, area_MERIT=4, river=7, station=8, country=9, lat_GRDC=10,
lon_GRDC=11, area_GRDC=12. Sheet2 has a different layout and is not used.
Sheet1 contains formatted empty rows to Excel's last row; these are counted
separately from the 5,921 nonblank station records. The actual run retained all
5,921 unique IDs: MERIT coordinates/area and original GRDC coordinates/area
were complete; country was missing for 40 stations. Every generated field was
compared with its source cell, and the source SHA-256 remained unchanged.

The fixed first five CSV columns are `station_id,latitude,longitude,area_km2,station_name`.
Optional columns follow in order: `river_name,country,lat_GRDC,lon_GRDC,area_GRDC`.
The original-coordinate field names are `lat_GRDC` and `lon_GRDC`; metadata
records `original_coordinate_source="GRDC"` and schema `station-list-v2`.
Use `COL_LAT_GRDC` / `COL_LON_GRDC` in the wrapper or `--col-lat-grdc` /
`--col-lon-grdc` in Python. Column numbers and coordinate values are unchanged.
Previously generated local CSV/JSON products are not rewritten automatically;
rerun t11 (or sample s11) with the intended input and explicit overwrite when updating them.
The bundled GRDC_dummy catalogue has corrected labels. Separately stored
production catalogues must be updated locally; numeric column mappings still
read their original-coordinate columns regardless of their header spelling.

Primary coordinates/area represent **MERIT Hydro allocation**, not original gauge
metadata. GRDC coordinates and area remain separate, with valid numerical
meaning preserved. Optional column 0 or an empty setting omits that output column;
its absence is recorded in provenance. Unrelated columns are never added.
Explicit mappings accept arbitrary header names; actual selected headers are
recorded. Station names retain supplied text and Unicode.

IDs stay strings. Integral numeric IDs have no `.0`; text leading zeros and
simple Excel zero-padding formats are retained. Leading zeros lost before a
numeric ID was stored cannot be reconstructed and are reported as a limitation.
Text identifiers may be alphanumeric for generic catalogues; current downstream
GRDC conversion separately requires digit-only IDs. Empty, duplicate, nonintegral,
formula/error and otherwise ambiguous IDs fail the whole build, with source rows
reported. Blank source rows are skipped, never used as synthetic station IDs.
Source order is retained; only an explicit Python `--sort-ids` sorts it.

Blank/NA/null/nonfinite values and -999/-9999/-99999 normalize to blank. Coordinates
outside latitude [-90,90] or longitude [-180,180], and nonpositive areas, become
blank with per-field/source-row issues in JSON. Primary invalid values never fall
back to GRDC. With a valid ID, missing required values retain the row by
default; `STRICT_VALIDATION=true` instead fails on missing/invalid primary numeric
values or station names. Optional metadata errors do not fail strict mode.
Selected Excel formulas/errors are not evaluated: numeric/name fields become
blank with a recorded issue, while ID formulas/errors fail. IDs/columns are always
validated, regardless of strict mode.

Outputs are `discharge/GRDC_2019/Station_List.csv` and
`Station_List_metadata.json`; another output basename derives its companion JSON
as `<stem>_metadata.json`. JSON includes the source SHA-256, sheet/row/column/header
mapping, counts, normalization, validation issues, coordinate/area sources and
script/timestamp. `total_source_rows` counts nonblank data rows; scanned and blank
rows are separate. CSV/TSV row numbers count logical records (quoted multiline
fields are one record). The CSV is deterministic for unchanged input/settings;
JSON's generation timestamp intentionally changes. Both outputs publish together
with rollback and a concurrent-run lock. `OVERWRITE=false` preserves prior outputs.

The catalogue and generated full GRDC_2019 metadata remain local under the
existing production-data ignore policy. This task does not expand Git tracking.
Use the same CLI mappings for CSV/TSV, with the appropriate header/data rows;
`--sheet-name` applies only to XLSX. Run focused synthetic checks with
`python3 -m unittest discover -s tests -p test_station_list_builder.py`.

**Downstream metadata:** conversion writes `processed/stations.csv` and
`processed/discharge.nc` as the standardized observation inputs. Current Matchup,
IMI and hydrograph wrapper defaults use this standardized CSV, not the input
catalogue. For available raw files, primary metadata still come from GRDC raw
headers; catalogue fields are retained separately in `input_station_metadata`.
`observation_metadata_source` distinguishes raw-header values from missing-raw
placeholders, which retain supplied input-list metadata. No automatic switch to
MERIT primary coordinates/area is implemented.

## Production inputs and outputs

The shared profile selects `observation/discharge/GRDC_2019/GRDC_Day/`
for `*_Q_Day.Cmd.txt` records and `Station_List.csv` for the requested stations.
Prepare a suitable existing list or optionally build it with
`bash observation/t11-GRDC_2019_station_list.sh` from `GRDC_MERIT_v400.xlsx`.
Conversion uses `bash observation/t12-GRDC_2019_convert.sh`; its outputs are
`processed/discharge.nc`, `processed/stations.csv` and `processed/metadata.yaml`
under the product directory. It preserves all source dates, independently of
the 1990–2020 Metrics evaluation period. The production converter currently
uses `ENGINE="h5netcdf"`.

`bash observation/t13-GRDC_2019_show_map.sh` reads those processed products
for observation diagnostics. Model grids and gauge-allocation files are not
observation inputs. Production observations must be obtained separately and
remain local; configuration does not supply the underlying records.

## Directory layout

The current sample has 100 requested IDs. The optional s11 catalogue preparation
and required s12 conversion have different output lists:

```text
observation/
  s11-GRDC_dummy_station_list.sh    # optional catalogue preparation
  s12-GRDC_dummy_convert.sh         # required standardized observations
  s13-GRDC_dummy_show_map.sh        # recommended observation diagnostics
  t11-GRDC_2019_station_list.sh
  t12-GRDC_2019_convert.sh
  t13-GRDC_2019_show_map.sh
  scripts/                         # Python package named scripts
  sample_discharge/GRDC_dummy/
    GRDC_MERIT_v400.xlsx
    Station_List.csv               # s11 output: currently 5,921 catalogue rows
    Station_List_metadata.json
    stations_selected.csv          # s12 default: 100 requested sample IDs
    grdc_ids.txt
    raw_day/                       # original restricted records; read-only
    dummy_raw/                     # artificial 1990 records + generation_summary.json
    processed/                     # discharge.nc, stations.csv, metadata.yaml
    figures/                       # diagnostic PNG and statistics CSV
  discharge/GRDC_2019/             # private production data, ignored by Git
    GRDC_MERIT_v400.xlsx
    Station_List.csv
    GRDC_Day/
    processed/
```

The former 20-station GRDC_sample tree is not present in the current checkout.
The code is product-specific but independent of any CaMa-Flood grid. See
[MANUAL.md Section 2.1](../MANUAL.md) for the Japanese observation walkthrough.

## 1. Prepare GRDC raw daily files

GRDC mean-daily-discharge files follow the `*_Q_Day.Cmd.txt` naming pattern. Their headers include station ID, river/station names, longitude/latitude, upstream area, and record information, followed by semicolon-delimited rows:

```text
YYYY-MM-DD;hh:mm; Value
1978-09-01;--:--;      0.890
...
1981-07-01;--:--;   -999.000
```

The documented raw-file missing value is `-999.000`, and discharge is provided in m³/s. Header date ranges **do not establish** that all intervening dates have valid discharge.

GRDC data retain their source and reuse restrictions. The dummy workflow adds
explicit Git exclusions for original `raw_day/` and generated `dummy_raw/`.
Neither perturbation nor an older sample-tracking exception establishes clearance
to redistribute this new dataset or derived results. Retain provenance and reuse
notices; automated parser and overwrite tests use synthetic fixtures.

## 2. Optional: prepare a sample station list

```bash
bash observation/s11-GRDC_dummy_station_list.sh
```

This reads the bundled GRDC_MERIT_v400.xlsx using the same column mapping as
t11 and writes Station_List.csv / Station_List_metadata.json beside it. The
current catalogue has 5,921 stations. s12 does **not** automatically consume this
full list: its default remains the supplied 100-row stations_selected.csv.
An appropriate existing list makes s11 unnecessary. Change s12's
STATION_LIST_FILE or explicit STATION_LIST only when intentionally changing the
requested inventory. Never confuse either input list with processed/stations.csv.

## 3. Run the 100-station daily GRDC test

Activate the existing project environment, edit USER SETTINGS in
`observation/s12-GRDC_dummy_convert.sh`, then run from the repository root:

```bash
bash observation/s12-GRDC_dummy_convert.sh
```

The wrapper resolves relative paths from the repository root, independently of the calling
directory, and has the standard USER SETTINGS / DIRECTORY SETTINGS / RUN layout:

```bash
OBS_PRODUCT="GRDC_dummy"
OBSERVATION_ROOT="observation/sample_discharge"
RAW_SUBDIR="dummy_raw"
STATION_LIST_FILE="stations_selected.csv"
INP_DIR=""       # Derive from the settings above, or set a path explicitly
OUT_DIR=""
STATION_LIST=""
PRODUCT_VERSION="dummy"
ENGINE="h5netcdf"
OVERWRITE=true
PYTHON="python3"
```

Edit settings directly; absolute paths and paths with spaces are supported.
`GRDC_dummy/raw_day/` retains original observations; sample conversion reads only
the artificial `dummy_raw/` generated by s00.
Its 100-row selection CSV is authoritative, uses exact string IDs, and preserves
its requested order. Like the s11/t11 Station List when river metadata are selected,
its first six columns are `station_id,latitude,longitude,area_km2,station_name,river_name`.
The remaining columns are `country,metadata_source,raw_file_status`. The filename
remains `stations_selected.csv`. The converter reads by column name and supports
legacy order and optional fields. Current downstream wrappers use the resulting
processed/stations.csv as their observation metadata instead of this input list. The CSV was built from `grdc_ids.txt` and actual headers;
metadata provenance identifies the allocation-table station coordinate used for
the one unavailable raw file. No model cell indices enter observation products.

The converter accepts `--station-list` as a standard CSV (`station_id` or
`grdc_no`) or ID text file. It reads only the requested raw filenames, reports
available/missing counts, rejects duplicate/ambiguous IDs and header-ID mismatch,
and reports parser failures rather than silently substituting stations. Missing
raw files are skipped with a warning; their requested columns remain entirely
NaN, with `n_observations=0`, no invented source dates, and
`qc_status=missing_raw_file`. Available selection metadata are retained. If no
raw file is available, a source date axis cannot be established and conversion
fails explicitly. The generic parser remains unchanged; the sample wrapper
validates s00 provenance and labels the standardized data artificial.

`OVERWRITE=true` regenerates only `discharge.nc`, `stations.csv`, and
`metadata.yaml` under the configured processed directory. All files are staged
before replacement; the previous three products are restored on ordinary
publication failure. Other files in processed/ are untouched. Symlink targets
and output/input overlaps are rejected. Set `OVERWRITE=false` to preserve existing
products without replacement. `.convert.lock/` excludes simultaneous conversion;
`.convert-*` backups/temporary directories are ignored. Check that no writer is
active before inspecting/recovering interrupted runs; retained backups must not
be deleted without verifying recovery.

For direct conversion of the same sample (from `observation/`):

```bash
python3 -m scripts.convert_dummy --input sample_discharge/GRDC_dummy/dummy_raw \
  --output sample_discharge/GRDC_dummy/processed --product-version dummy \
  --station-list sample_discharge/GRDC_dummy/stations_selected.csv \
  --engine h5netcdf --overwrite false
```

The sample inputs generated by s00 cover only 1990, so s12 writes 365 days.
The generic production converter still retains the full source-date span without
cropping; it is not changed by dummy generation.

For the generic production `scripts.convert`, omit `--station-list` for all files;
provide an explicit list to limit a full archive. `h5netcdf`/`netcdf4` write
compressed NetCDF4; `scipy` remains available for NetCDF3 checks.

## 4. Common daily NetCDF v0.1

A single product is represented by a dense time-by-station array. The current v0.1 representation is:

| NetCDF name | Dimensions | Content |
| --- | --- | --- |
| `discharge` | `(time, station)` | Daily river discharge, `float32`, units `m3 s-1` |
| `time` | `(time)` | Calendar date coordinate with CF-style units/calendar |
| `station_id` | `(station)` | Source station IDs as strings; preserve leading zeros |
| `latitude` | `(station)` | Latitude (degrees north) |
| `longitude` | `(station)` | Longitude (degrees east) |
| `area_km2` | `(station)` | Source-reported upstream catchment area (km²), if available |

Important rules:

- Retain actual calendar dates. Do not infer observation times from row numbers.
- Preserve **zero discharge as a valid observation**; it is not a missing value.
- GRDC `-999.000` is mapped to a NetCDF missing value (`_FillValue`; decoded as NaN in xarray).
- No automatic interpolation, station selection, or suspect-value filtering is performed. Other negative values should be flagged for review rather than silently discarded.
- A daily date is a **date label**; it does not prove a known UTC observation-averaging window. Do not fabricate time bounds.
- Global dense arrays may have many gaps; NetCDF4 compression is recommended.

## 5. `stations.csv` v0.1

The GRDC converter's common and provenance columns include:

| Column | Meaning |
| --- | --- |
| `station_id` | Product-specific station ID (string) |
| `station_name`, `river_name`, `country` | Source station labels |
| `latitude`, `longitude` | Location, decimal degrees |
| `area_km2`, `elevation_m` | Source catchment area and elevation, where given |
| `start_time`, `end_time` | First and last **listed** dates (may be missing observations) |
| `n_observations` | Count of finite valid observed values, **including zero** |
| `n_expected` | Number of calendar dates between record endpoints, inclusive |
| `source_id` | Original station identifier |
| `qc_status` | Conversion/validation status |
| `grdc_next_station`, `grdc_file_generation_date`, `grdc_last_update`, `source_file` | GRDC-specific provenance |

The `station_id` values in the CSV and NetCDF must correspond in the same order. Study-specific cutoffs such as drainage area > 10,000 km² or minimum observed years are **not** applied at the data preparation stage.

## 6. `metadata.yaml` v0.1

This file records product/version, daily profile, schema version, variable/units,
license and processing policies. With a requested station list it also records
requested/available counts and missing raw IDs. NetCDF global attributes retain
source/date interpretation and creation details; CSV rows retain source filenames
and station metadata provenance. No model-grid indexing is added.

## 7. Visualize GRDC station coverage (`s13` / `t13`)

For standardized `processed/discharge.nc` and `stations.csv`, the `s13`/`t13` wrappers plot station locations and data availability. This is an **observation-data diagnostic**, not a CaMa-Flood model benchmark or gauge-allocation step. It uses Cartopy with Natural Earth 1:110m land, ocean, and coastlines; optional country borders can be enabled in the Python CLI. No CaMa-Flood map, allocation, CTL, or sub-basin files are read.

Dependencies include `numpy`, `pandas`, `xarray`, `matplotlib`, a NetCDF reader, and `cartopy` (declared in the repository `requirements.txt`). Cartopy uses its Natural Earth data cache and downloads the small 1:110m datasets on first use when they are not already cached. Subsequent runs work offline from that cache. For a shared or non-default cache, set `CARTOPY_DATA_DIR` to a writable directory; for example, `export CARTOPY_DATA_DIR="$HOME/.cache/cartopy"`. If Natural Earth files are unavailable, the script reports the cache setting and access needed. Robinson is the default projection; `platecarree` is an alternative. Cartopy's PROJ dependency is installed with Cartopy through Conda/pip packaging on supported macOS and Linux environments.

### Configure and run

Sample USER SETTINGS in `observation/s13-GRDC_dummy_show_map.sh` include:

```bash
OBS_PRODUCT="GRDC_dummy"
OBSERVATION_ROOT="observation/sample_discharge"
START_YEAR=1990
END_YEAR=1990
MAP_PROJECTION="robinson"
MAP_CENTRAL_LONGITUDE=0
MARKER_SIZE=18
MARKER_EDGE_WIDTH=0.25
LAYOUT_COLUMNS=2               # 2x2; also supports 1 or 4 columns
PANEL_GAP=-0.5                 # inches; negative values use compact safe spacing
ANNOTATE=false
OVERWRITE=true
PYTHON="python3"
```

Run `bash observation/s13-GRDC_dummy_show_map.sh` from the repository root, or invoke its absolute path from any directory. Sample settings are edited in the script; production t13 follows the shared-settings precedence. `INPUT_DIR` and `OUTPUT_PNG` derive from OBSERVATION_ROOT, product and years; explicit relative paths are repository-relative and absolute paths are supported.

Production t13 currently uses diagnostic years 1970–2020, independently of the
1990–2020 benchmark evaluation window, and writes
`observation/discharge/GRDC_2019/figures/grdc_station_maps_1970_2020.png` plus
`grdc_station_maps_1970_2020_statistics.csv`.

All panels share the same global projection and Natural Earth background. `N` counts finite values per diagnostic, including valid zero discharge. Undefined values have red crosses; zero means have light gray circles and negative means dark gray triangles. The statistics calculations and variable-specific sequential color scales are unchanged. `PANEL_GAP` controls compact spacing; country borders are an optional `--show-borders` Python CLI switch. The PNG/CSV pair is staged together with rollback on ordinary publication errors; `OVERWRITE=false` preserves existing outputs.

### Output and metric definitions

One PNG contains **four maps**. All statistics are calculated from *finite daily discharge values within the inclusive calendar years* `START_YEAR` to `END_YEAR` (not from the station catalogue's original record dates):

| Map panel | Definition | Units / display |
| --- | --- | --- |
| Available observation duration | Number of valid daily values divided by **365.2425**; days with true zero discharge count as valid | Decimal years |
| Data start year | Date of **first valid discharge** in the selected interval, expressed as a decimal Gregorian year (actual year length, including leap years) | Decimal year |
| Data end year | Date of **last valid discharge** in the selected interval, expressed as a decimal Gregorian year | Decimal year |
| Mean discharge | Arithmetic mean over valid daily values in the selected interval | m³/s; logarithmic color scaling for positive means |

Stations without any valid discharge in the selected period appear as red `X` markers where the statistic is undefined. Stations with zero mean discharge appear in gray on the mean-discharge map. The plotting code does **not** interpolate data, filter stations, change the NetCDF, or calculate model-performance metrics.

The output files are:

```text
observation/sample_discharge/GRDC_dummy/figures/
├── grdc_station_maps_1990_1990.png
└── grdc_station_maps_1990_1990_statistics.csv
```

The existing sample PNG is embedded in Japanese `MANUAL.md` Section 2.1.3 at the
owner's request. This documentation update did not regenerate or edit the image.
The current Python entrypoint uses `sys.exit(main())`, so an error return from
`main` reaches the shell. Check the success message and that both output files
were actually updated when running the visualization.

The companion CSV records station IDs, coordinates, valid-day counts, available years, first/last valid decimal years, and mean discharge; river/station names are included when provided by `stations.csv`.

**Interpretation:** `available_years` is the sum of valid-day durations, **not** the continuous interval between first and last observations. For example, 5 valid years distributed across 2000–2010 will give approximately 5.0 available years even though the overall record spans 11 calendar years.

## 8. Future profiles and products

| Profile | Storage model | Status |
| --- | --- | --- |
| `daily` | `discharge(time, station)` on a shared daily calendar | Implemented for GRDC |
| `irregular` | One observation per record, with `time(observation)` and station association | Planned for satellite-based discharge; detailed CF-compliant representation not finalized |

LamaH and CAMELS source parsers are not implemented. Adding another source
requires a parser compatible with the shared NetCDF/CSV contract, writer and
validation routines; changing an observation product name is insufficient.
Irregular satellite observations require a separate representation preserving
actual observation times. Duplicate-station matching is also not implemented.

## 9. Quick validation checklist

- [ ] The converter exits successfully and produces all three files.
- [ ] Every CSV `station_id` corresponds to one NetCDF `station_id`.
- [ ] Sample record's first/last dates match the source ASCII.
- [ ] GRDC `-999.000` appears as missing, not as a numerical flow.
- [ ] Actual 0 m³/s values remain present and count toward `n_observations`.
- [ ] Discharge values match the source within float32 precision.
- [ ] Sample 1990 valid-data coverage matches the recorded dummy mask; production diagnostic years remain independently configured.
- [ ] `s13-GRDC_dummy_show_map.sh` or `t13-GRDC_2019_show_map.sh` produces a four-panel PNG and matching statistics CSV for the selected product.
- [ ] Source ownership and redistribution permissions are respected.

## Scope boundary

This workflow prepares **observations only**. Gauge Allocation/river-network matching, comparison with CaMa-Flood discharge (`outflw`), statistical skill metrics, and **model-performance** plots belong to subsequent Benchmark modules. The `s13`/`t13` map is a diagnostic of the observations themselves.

## Developer checks

Use focused synthetic checks from the repository root, for example
`python3 -m unittest discover -s tests -p test_station_list_builder.py` for
catalogue preparation, or `python3 -m pytest -q tests/test_grdc.py` for the GRDC
parser. Conversion tests require `scipy` in addition to the declared base
dependencies. Observation map checks require Cartopy and Natural Earth data
(the first uncached run may download them). Tests use synthetic observations
and temporary outputs; a documentation audit does not require processing real data.
