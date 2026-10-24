# Spatial extraction of model discharge

For the sample and production execution sequence, see
[MANUAL.md](../MANUAL.md). This reference describes extraction inputs,
allocation rules, streaming, provenance and safe reruns.

## Configuration

Sample `s*.sh` entrypoints keep all editable values in **USER SETTINGS** and
remain self-contained. Production `t*.sh` entrypoints load `settings/common.sh`
and `settings/test_cmf-GRDC.sh`, then apply **LOCAL OVERRIDES** and explicit
`BENCHMARK_*` invocation overrides, in that order. Paths derive after overrides;
relative paths are repository-relative and scripts work from other directories.
See [settings/README.md](../settings/README.md) for supported overrides, date
semantics, independent stage reruns and successful-run settings manifests.


`matchup/` extracts model outputs at observation locations using an existing
station CSV and allocation table. It reads station metadata only, never observed
time-series values. Observation/simulation temporal matching, paired missing-data
selection, bias correction, metrics, and plotting belong to downstream modules.
Only the existing global discharge allocation format is supported; another
product name does not implement another observation parser or physical variable.

## Parallel model and extraction directories

```text
models/sample_cmf_v430/
  glb_15min_full/o_outflw1990.nc
  glb_15min_kine/o_outflw1990.nc
  glb_15min_nofld/o_outflw1990.nc
matchup/sample_cmf_v430/
  glb_15min_full/
    GRDC_dummy_discharge.nc
    GRDC_dummy_station_summary.csv
  glb_15min_kine/               # same output names
  glb_15min_nofld/              # same output names
```

The convention is `models/<DATASET>/<EXPERIMENT>/` for model grids and
`matchup/<DATASET>/<EXPERIMENT>/` for extracted station data. Optional
`<OBS_PRODUCT>/<station_id>.txt` files are written only when station text is
enabled; the sample/production wrappers default to `WRITE_STATION_TEXT=false`.
Changing DATASET for GrADS input also changes the derived extraction root.
No extracted products are placed in `models/`.

The standard production profile uses `MODEL_FORMAT="netcdf"` and reads annual
files from `models/test_cmf_v430/<EXPERIMENT>/o_outflw<YEAR>.nc` without CTLs.
Matchup products go to `matchup/test_cmf_v430/<EXPERIMENT>/`; downstream Metrics
and Analysis roots use the same dataset identifier.

Run `bash matchup/t11-GRDC_2019_extract.sh` for this production workflow after
preparing observations, model outputs and matching map/allocation inputs.
The shared profile selects Kine (baseline), Full and NoFLD for 1990–2020.

## Inputs and execution

Requires Python 3.10+, numpy and netCDF4 (declared in root requirements).
Edit the wrapper's USER SETTINGS, then run from the repository root:

```bash
bash matchup/s11-GRDC_dummy_extract.sh
```

From elsewhere, invoke that wrapper using its absolute location. It resolves
repository-relative paths from the repository root regardless of the caller.
Absolute input and output paths, including paths with spaces, are supported.
The three human-editable sections remain USER SETTINGS, DIRECTORY SETTINGS,
and RUN EXTRACTION. The default station metadata are the 100 requested IDs in
s12 `processed/stations.csv`; the original input catalogue is not the downstream
metadata authority. Main settings are:

```bash
DATASET="sample_cmf_v430"
EXPERIMENT="glb_15min_full glb_15min_kine glb_15min_nofld"
OBS_PRODUCT="GRDC_dummy"
MODEL_MAP="glb_15min"
MODEL_MAP_DIR=""  # Defaults to map/cama-flood/<MODEL_MAP>.
VARIABLE="outflw"
MODEL_FORMAT="netcdf"
CTL_FILE="outflw.ctl"
INPUT_VARIABLE=""
TIME_CONVENTION="cama-end"
ENDIAN=""
YEARS=(1990)
WRITE_STATION_TEXT=false
OVERWRITE=true
PYTHON="python3"
MODEL_OUTPUT_ROOT="models/${DATASET}"
MATCHUP_OUTPUT_ROOT="matchup/${DATASET}"
```

For each experiment, NetCDF mode reads
`<MODEL_OUTPUT_ROOT>/<EXPERIMENT>/o_outflw<YEAR>.nc` for every year in the Bash
array. GrADS mode resolves `CTL_FILE` relative to that experiment, unless absolute,
and reads the files specified by CTL DSET. Both write to
`<MATCHUP_OUTPUT_ROOT>/<EXPERIMENT>/`. The sample default runs experiments
sequentially in the listed order. Optional independent experiment processes are
described below. A failed worker makes the wrapper fail; completed earlier
products remain available.
Edit either root for external storage. Station-list, allocation-table and
map-parameter paths also remain directly editable.

Inputs are:

- `observation/sample_discharge/GRDC_dummy/processed/stations.csv`, the s12
  standardized metadata. Required named columns are `station_id`, `latitude`,
  `longitude`; the explicit CLI also accepts legacy `grdc_no` instead of
  `station_id` (not both). Other metadata fields are retained, not required in a
  fixed prefix/order. IDs must be nonempty digit strings, including original
  leading zeros, and unique; input order is preserved. Blank/NaN coordinates
  are warned about and kept, with extraction still using allocation indices.
  Infinite or out-of-range finite coordinates fail. No observation NetCDF/time series
  is read here. The sample setting `STATION_LIST` names this standardized CSV;
  production uses `OBS_STATIONS_FILE`. Observation `Station_List.csv` and
  `stations_selected.csv` are converter input catalogues, not these defaults.
- `map/cama-flood/glb_15min/GRDC_alloc.txt`, the existing 14-column allocation table
  (`ID lat lon err area_GRDC area_CaMa diff ups_num ix1 iy1 ix2 iy2 area1 area2`).
- `map/cama-flood/glb_15min/params.txt` and adjacent `mapdim.txt` for grid compatibility.
- Standardized NetCDF model grids **or** native GrADS plain float32 binaries
  with a valid CTL. GrADS extraction does not create intermediate global NetCDF
  grids; see [models/README.md](../models/README.md) for the shared CTL subset.

Direct Python usage requires an explicit observation product:

```bash
python3 matchup/scripts/extract_discharge.py \
  --station-list observation/sample_discharge/GRDC_dummy/processed/stations.csv \
  --allocation-table map/cama-flood/glb_15min/GRDC_alloc.txt \
  --model-map-params map/cama-flood/glb_15min/params.txt \
  --model-files models/sample_cmf_v430/glb_15min_full/o_outflw1990.nc \
  --dataset sample_cmf_v430 --experiment glb_15min_full --map-name glb_15min \
  --obs-product GRDC_dummy \
  --output-dir matchup/sample_cmf_v430/glb_15min_full
```

## GrADS input and continuous simulation years

Set `MODEL_FORMAT="grads"` and point `MODEL_OUTPUT_ROOT` at the **binary** dataset.
`CTL_FILE="outflw.ctl"` is relative to each experiment directory; an absolute CTL
path is also accepted. DSET resolves relative to the CTL, including its `^` prefix,
using `%y4`/`%y2` when `OPTIONS template` is present. Arbitrary supported DSET
basenames and a single multi-year binary are supported; Matchup never constructs
binary names from `VARIABLE`. CTLs and binaries must already exist and describe
one another accurately. There is no CTL-free inference or source modification.

`INPUT_VARIABLE=""` selects a sole field automatically (including placeholder
`var`); multiple fields default to `outflw`. An explicit name must appear in VARS.
`ENDIAN=""` uses CTL little_endian/big_endian; specify little/big only when needed.
Missing or conflicting byte order is an error. CTL parsing, variable selection,
layout and exact TDEF-derived physical-file size checks are shared with
`models/scripts/grads_to_netcdf.py`, not duplicated in Matchup.

Supported CTL subset: daily `TDEF ... LINEAR ... 1dy`, positive LINEAR XDEF/YDEF,
optional single-level ZDEF, float32 single-plane VARS entries (levels 0/1, units
99), UNDEF, TITLE and OPTIONS template/yrev/little_endian/big_endian. YDEF increases
south-to-north; yrev storage is already north-first. Otherwise binary row offsets
are reversed to match CaMa allocation iy. The implied coordinates must match the
global allocation map exactly. UNDEF and nonfinite values are masked before
float32 one-/two-cell extraction. Both allocated cells must be valid for a sum.

Unsupported: record markers, headers/trailers, packing, multilevel/ensemble data,
PDEF or irregular horizontal coordinates, non-daily/non-Gregorian time axes,
unknown options/directives, other template tokens, and spaces inside DSET itself.
Containing directories and ordinary command-line paths may contain spaces.
Unsupported features fail before publishing an output.

GrADS input requires explicit `TIME_CONVENTION`: `ctl` keeps TDEF labels;
`cama-end` adds exactly one day, identically to the converter. Year selection always
uses original CTL label years, so the last cama-end record can fall on January 1
of the next calendar year. NetCDF mode keeps stored timestamps without an extra
shift, even when the shell setting says cama-end.

Supported shell year examples (macOS Bash 3.2 and Linux Bash):

```bash
YEARS=(1990)                     # One year
YEARS=(1990 1991 1992)           # Explicit consecutive years
YEARS=($(seq 1990 2020))         # Inclusive continuous range
YEARS=($(seq 2000 2010))         # Another inclusive range
```

Order is normalized. Empty, invalid, duplicate or nonconsecutive years are errors;
no missing years are silently filled. Python `--years` also accepts `1990-2020`.
The wrapper uses integer arrays because NetCDF filenames are annual. All selected
physical files must exist, and binary sizes must agree with the complete CTL count
for that file, including unselected records in a shared multi-year binary.
Unselected annual-template files need not exist. Actual records, including leap
days, determine output length. Daily continuity is validated within and across
files; partial first/last years remain allowed as in the existing NetCDF workflow.

### Optional direct GrADS alternative for GRDC_2019

The standard production workflow reads the precomputed NetCDF dataset directly.
Use this alternative only when the matching GrADS binaries and CTLs are available
and `MODEL_FORMAT="grads"` is selected. The example does not describe supplied
production data:

```bash
BENCHMARK_MODEL_FORMAT=grads \
BENCHMARK_DATASET=test_cmf_v430_bin \
BENCHMARK_MODEL_OUTPUT_ROOT="models/test_cmf_v430_bin" \
  bash matchup/t11-GRDC_2019_extract.sh
```

The current profile already selects GRDC_2019, the three Kine/Full/NoFLD
experiments, `glb_15min` and 1990–2020 record years; `common.sh` supplies
`CTL_FILE="outflw.ctl"` and `TIME_CONVENTION="cama-end"`. Source years derive
from `MODEL_RECORD_START_DATE` / `MODEL_RECORD_END_DATE`, not from an independently
edited `YEARS` array in the production wrapper. This example writes to
`matchup/test_cmf_v430_bin/<EXPERIMENT>/`; use the same dataset override for
downstream processing. To keep the standard output identity while reading an
external binary archive, retain DATASET and override only MODEL_OUTPUT_ROOT.

For external storage, set roots and metadata paths to absolute paths. Model format,
years and observation-product identity are independent settings. The source must
include every selected year, and TDEF must cover 1990–2020 (11,323 daily labels
for complete calendar years). Current tracked sample CTLs describe 11,323 labels for 1990-2020, while the
sample wrapper selects only 1990. A long descriptor does not establish that
later annual files exist. Do not extend TDEF or request years without matching
source records. Sample s01 CTL-generation defaults instead describe 1990 only;
see the Models guide for this distinction.

Equivalent direct CLI for one experiment:

```bash
python3 matchup/scripts/extract_discharge.py \
  --model-format grads --ctl models/test_cmf_v430_bin/glb_15min_full/outflw.ctl \
  --years 1990-2020 --time-convention cama-end \
  --station-list observation/discharge/GRDC_2019/processed/stations.csv \
  --allocation-table map/cama-flood/glb_15min/GRDC_alloc.txt --model-map-params map/cama-flood/glb_15min/params.txt \
  --dataset test_cmf_v430_bin --experiment glb_15min_full --map-name glb_15min \
  --obs-product GRDC_2019 --write-station-text false --overwrite true \
  --output-dir matchup/test_cmf_v430_bin/glb_15min_full
```

## Bounded data memory and provenance

Allocated cells are deduplicated and mapped back to all requested station IDs.
GrADS now reuses one open binary handle and reads one complete daily variable
plane sequentially with `numpy.fromfile()`. Vectorized unique-cell indexing then
feeds the unchanged single-/two-cell mapping, masking and chunked writer. CTL
record/variable offsets, endianness and YREV remain authoritative, including a
single physical file spanning multiple years. Only one daily plane plus station
buffers is held, never a year of grids; memory per plane is `nx * ny * 4` bytes.
No memory mapping or per-timestep file reopening is used. Existing extraction
and source-read timings include the complete plane read. Performance improvement
has not been measured for this strategy; use production timing to assess it.
NetCDF keeps each source file open while reading one full daily field with
`variable[day, :, :]`, then extracts all deduplicated station cells with NumPy
indexing. This replaces the previous per-latitude-row reads, which repeatedly
accessed compressed spatial chunks. A daily field, its temporary masks and a
32-day station buffer are held in memory; no multi-day global slice or full
annual grid array is loaded. A float32 global field needs `nx * ny * 4` bytes
before masks and library caches. Both readers yield at most 32 days of station
values to the same compressed/chunked NetCDF writer. No annual station arrays
or multi-decade concatenation are retained. Per-station valid counts are
accumulated as chunks are written. Lightweight time/record planning metadata
scales with record count; discharge buffers remain bounded by chunk size and
station inventory, plus library caches.

Output dimensions, scientific fields, allocation indices, units, missing masks,
station order and summary schema are unchanged. Additional attributes record
`input_model_format`, requested label years, actual first/last timestamps and
chunk size; GrADS also records CTL/DSET/options/TDEF/UNDEF/fields, selected source
field, byte order and resolved binary paths. Existing product-safe locks, staging,
rollback and publication remain shared by both input formats.

## Product identity and filenames

`OBS_PRODUCT` / `--obs-product` is never inferred from the station-list filename.
Use 1–100 ASCII letters, digits, underscores or hyphens, beginning with a letter
or digit. Paths, dots, whitespace and reserved device names are rejected.
Within an experiment directory, each product owns exactly these paths:

```text
<OBS_PRODUCT>_discharge.nc
<OBS_PRODUCT>_station_summary.csv
<OBS_PRODUCT>/<STATION_ID>.txt    # omitted when WRITE_STATION_TEXT=false
```

Select another compatible station list and allocation table, and set a distinct
`OBS_PRODUCT` to keep independently extracted products alongside each other.
For example, `OtherGauge_discharge.nc`, `OtherGauge_station_summary.csv` and
`OtherGauge/` can coexist with the GRDC sample. Names are reusable; support for
additional allocation formats, altimetry, SWOT or other variables is not added.

## Allocation, orientation and missing values

Allocation indices are **1-based**, with ix increasing west-to-east and iy
increasing north-to-south. NetCDF `lat` and `lon`, or the CTL-derived north-first
coordinates, must match the global cell centres described by map metadata exactly. North-first standardized model data
therefore use `Q[:, iy-1, ix-1]`; no flip, interpolation or regridding occurs.

For each requested station:

- Single cell: `Q_sim = Q(ix1, iy1)`.
- Two cells: `Q_sim = Q(ix1, iy1) + Q(ix2, iy2)`, never an average.
- A secondary pair of `(-9999, -9999)` means single-cell allocation, independently
  of `ups_num`. A partial missing pair or any other invalid index is an error.

Both cells must be within the map bounds, including the last row/column.
The legacy Python reader subtracts 1 before indexing. The Fortran reader adds 1
to those Python indices and sums discharge. Its multi-station implementation
has a strict `< nXX/nYY` test that excludes the last row/column; this extractor
uses the full valid bounds, consistent with the legacy Python NetCDF reader.
Legacy area/geographic filters, `>1e10` filtering, and discharge statistics are
not carried into Step 1. Valid zeros, signed zeros and negative flows are kept.

Masked/NaN/infinite model cells produce missing extracted values. A two-cell
sum is missing if either component is missing. No sentinel is added as discharge.
Finite single-cell float32 values are preserved; summation uses float32.

Absent allocation IDs are warned about, recorded in provenance, and excluded.
No additional allocation stations are selected. Duplicate/malformed IDs in
either input, invalid requested allocations, or repeated primary/secondary cells
are errors. Station coordinates come from the station list, not cell centres.

## Time and file consistency

Files are sorted by their actual first timestamps. Each time axis must be finite,
strictly increasing, and daily. Overlaps, duplicates and gaps between records
(within or between files) fail before writing. Only the span supplied by the files
is checked: absent days before the first or after the last supplied record cannot
be diagnosed. Partial annual files are allowed if their records are continuous.

Spatial coordinates, dimensions, discharge units/aggregation, fill value, calendar
and time convention must agree. The initial profile accepts float32
`outflw(time, lat, lon)`, `m3/s`, `time: mean`, and `proleptic_gregorian`.
Packed variables and regional domains are rejected. Different annual reference
epochs are decoded and re-encoded using the first chronological file's time
units; timestamps do not change. `ctl` and `cama-end` are preserved, with no
additional shift. An absent convention is recorded as `not_provided` and must
be absent consistently across inputs.

## Output contents

`<OBS_PRODUCT>_discharge.nc` is NetCDF4 with `time`, string `station_id`, float32
`discharge(time, station)` in `m3/s`, observed-station latitude/longitude, and
`ix1/iy1/ix2/iy2`. Saved indices retain the original **1-based** convention,
with secondary fill value `-9999`. Provenance records source paths, map,
dataset/experiment, time convention, extraction rule, and excluded station IDs.
No observed discharge is stored.

`<OBS_PRODUCT>_station_summary.csv` retains **all original station-list metadata columns and
rows in input order**, including stations not allocated. Added `matchup_*`
columns report the ID, experiment/map, `extracted` or `missing_allocation`
status, exclusion reason, number of allocated cells (0/1/2), record and valid
value counts, and actual first/last timestamps. Prefixed `allocation_*` columns
retain all 14 source allocation fields, including original 1-based indices and
area metadata. Allocation fields are blank for unallocated stations.
`matchup_n_valid` counts unmasked extracted values; status `extracted` alone
does not guarantee valid values on every day. These are Step 1 allocation and
extraction results; observation/simulation temporal matching is not performed.
CSV output is always enabled, even with `WRITE_STATION_TEXT=false`. Station-list
columns that conflict with generated summary names are rejected explicitly.

New NetCDF files also record `observation_product` and the current product-specific
`station_summary` filename. Scientific variable metadata and summary columns
retain their existing definitions.

## Product-safe publication and reruns

The sample wrapper defaults to `WRITE_STATION_TEXT=false` for scalable runs; the
Python API/CLI retains its prior `true` default for compatibility. When enabled,
text retains timestamp/discharge columns, existing headers and `nan` for missing
data. Nine significant digits round-trip finite float32 values. Text is streamed
from the staged NetCDF in bounded chunks, with only one station text file open.

The sample wrapper defaults to `OVERWRITE=true`. After all new files are written,
only the current product's NetCDF, CSV and station-text directory are backed up
and replaced. Old text is removed when station text is disabled, and stale station
IDs do not survive a rerun. Other observation products in the experiment directory
are untouched. Ordinary publication failures restore the previous outputs; an
unrecoverable rollback retains a named backup for manual inspection.

Set `OVERWRITE=false` to refuse an existing product. The generic Python API/CLI
keeps a conservative default; pass `--overwrite true` explicitly for direct reruns.
Symlinks, source-input overlap and foreign non-station artifacts inside the product
text directory are rejected before cleanup. Never clear the shared experiment
folder to rerun one product.

A `.extract-<OBS_PRODUCT>.lock/` directory excludes simultaneous runs of the
same product. Outputs are first written in a temporary directory inside the
experiment directory. Publication creates files without replacing existing
paths; a caught failure removes only this run's published files. The NetCDF is
published last as the completion marker. Consumers should wait for the lock to
be absent and the NetCDF to exist. Publication requires filesystem hard-link
support; all temporary files and destinations are on the same filesystem.
The separate flat-layout paths are not a single atomic directory transaction:
a process kill or power loss can leave partial files or a stale lock. Confirm no
writer is active, inspect and archive that product's partial paths and temporary
files, then remove its stale lock before retrying. Never clear another product's
files or an active lock.

## Historical sample migration

The 42 committed historical sample files were copied and renamed from
`matchup/sample_output/extracted/sample_cmf_v430_1yr/<EXPERIMENT>/` to
`matchup/sample_cmf_v430/<EXPERIMENT>/` for both nat and lev:

| Old relative path | New relative path |
| --- | --- |
| `discharge_sim.nc` | `GRDC_sample_discharge.nc` |
| `station_summary.csv` | `GRDC_sample_station_summary.csv` |
| `stations/<ID>.txt` | `GRDC_sample/<ID>.txt` |

Every source and destination SHA-256 matched before any original was removed.
No sample was regenerated. All bytes, including metadata, remain unchanged;
`tests/fixtures/matchup_sample_migration.json` records the before/after paths and
checksums. Consequently historical NetCDF/CSV retain the original
`sample_cmf_v430_1yr` dataset label, original input-model paths, creation history,
and NetCDF `station_summary="station_summary.csv"`. That attribute records the
old companion name; locate the migrated companion using the new naming rule.
The new folder label reflects the directory convention, not rewritten scientific
provenance. Fresh runs record the actual configured dataset and new companion name.

## Git policy and validation

All formats under `matchup/sample_*/` are trackable recursively, including
NetCDF, CSV and station text. Scripts, configuration templates, documentation
and required assets remain trackable. Production matchup directories, caches,
credentials and temporary/lock directories are ignored. Model `.bin` and `.nc`
files remain excluded even under `models/sample_*/`. Observation sample and map
exceptions are unchanged. Input provenance is repository-relative when possible.

Run `python3 -m pytest -q tests/test_matchup_extraction.py` for synthetic extraction,
product names, independent experiments/products, safe reruns, lock exclusion,
failed-publication cleanup, float32/text consistency, multiple years, external
roots and working-directory portability. Tests also check migrated historical
sample bytes, portable sample contents and Git eligibility without model archives.
Actual prior model-data validation is recorded in `docs/development_status.md`;
fixture checks do not establish a newly executed full-grid scientific validation.

Regional transforms, new allocation workflows/formats and other physical
variables require separate specifications. Temporal observation/simulation
matching and metrics are downstream responsibilities outside this module.

Daily temporal alignment, paired missing-data handling and the 14 discharge
metrics are now provided separately by [metrics/README.md](../metrics/README.md).
The spatial extraction contract and historical sample provenance remain unchanged.

## Direct GrADS validation (2026-10-23)

Focused tests in `tests/test_matchup_grads.py` compare direct extraction against
conversion followed by existing NetCDF extraction, with exact float32 values,
identical missing masks, decoded times, IDs/order, indices, summary and station
text. Coverage includes both byte orders, YREV on/off, shared cells, two-cell
missingness, NaN/infinity, placeholder/multiple fields, annual/non-template DSET,
both time conventions, leap day and year boundaries, invalid inputs, chunk bounds,
rollback and Bash 3.2 wrappers with absolute/relative CTLs and space-containing
roots. Synthetic 1990–2020 processing covers all 11,323 days in both formats and
is read by the unchanged Metrics loader; this is not a production-archive run.

Actual 1990 Full, Kinematic and NoFLD tests each matched at 100 stations × 365
records, including two two-cell stations. All finite float32 bits, masks, times,
indices and station summaries agreed. Original CTLs were used without modification.
The unchanged Metrics daily workflow also produced identical 100-row station
metrics CSVs from both formats for all three experiments.
SHA-256 verified that all 315 source/existing sample-product files were unchanged;
comparison outputs were confined to temporary storage. Full 1990–2020 production
processing remains unverified because that archive was not provided.

Targeted validation: **223 tests passed**, with three absent historical nat/lev
sample checks excluded, followed by **one additional passing 6,000-station test**
that verified only three unique binary cells were gathered each day. This includes
49 new GrADS tests. Existing wrapper test fixtures now explicitly set their
synthetic year rather than inheriting a changing researcher-facing sample default.
No full suite was run; no dependencies were installed.

## Phase 1 progress and performance (2026-10-23)

Both s11 and the local production t11 wrapper expose:

```bash
PROGRESS_INTERVAL=10       # Seconds; year completions always report
MAX_EXPERIMENT_JOBS=1      # Sample default; 1 serial, larger values enable jobs
```

Production t11 uses `MAX_PARALLEL_JOBS` from `settings/common.sh` as the default
ceiling (4). Its effective worker count is the minimum of that ceiling, the
`MAX_EXPERIMENT_JOBS` stage limit and the number of selected experiments. Use
`BENCHMARK_MAX_PARALLEL_JOBS` to change the shared ceiling for a run;
an empty `MAX_EXPERIMENT_JOBS` inherits that effective limit after overrides.
`BENCHMARK_MAX_EXPERIMENT_JOBS` supplies an additional cap. The wrapper
prints the ceiling, selected experiment count, stage limit and effective count.

Python accepts `--progress-interval 10` (finite and positive). A flushed plain-text
header reports observation product, experiment, input format, original simulation
label years, requested/allocated stations and actual input record count. At chunk
boundaries, progress reports current-year/overall records and percentages, elapsed
time and ETA. Interval updates are rate-limited; every year completion is forced.
The initial ETA says warming up until enough processing has been observed. Its
speed estimate excludes preparation time; elapsed time includes it. For cama-end,
year progress follows original labels rather than the shifted January 1 endpoint.
ETA describes the remaining record-extraction work; optional text and publication
follow. Final completion is reported only after successful product publication.
Messages include product/experiment prefixes for noninteractive/redirected and
parallel logs. There is no dependency on a terminal or a progress-bar package.

The final console profile separates preparation, model extraction, NetCDF
setup/writing/closing, station text, station summary and remaining publication/
reporting overhead. Exclusive stage times sum to total runtime. Source reading
(including masking) and station mapping/summation are reported as **subtimings
already included in extraction**, not additional stages. Timings remain console
output; no extra final JSON product or publication/rollback path is introduced.

Independent experiments run in bounded batches of MAX_EXPERIMENT_JOBS; each
process retains the existing single full-period NetCDF/product and lock. Defaults
remain sequential in the sample wrapper. Duplicate experiment names are rejected. A worker failure
waits for all active workers and stops later batches; source-validation errors and
parent interruption also wait for active workers. Successful other experiments
are preserved. Text/performance output may interleave, with experiment prefixes.
More jobs increase disk contention and per-process memory use; a larger setting
is not a promise of higher throughput. This adds **no annual Matchup splitting,
year-level parallelism, checkpoint or restart**. Scientific extraction, time
interpretation, output fields and safe product publication are unchanged.

### Measured I/O comparison (historical sparse-reader implementation)

The following measurements precede the full-plane change and do not establish
its performance. The current GrADS strategy is described above.

The local real 1990 Full binary (365 records) was read using 100 sample stations
(101 unique cells) and the 5,921-station inventory (5,792 unique cells). Separate
processes, explicit warm-up, three balanced-order repetitions per strategy and
exact extracted-byte hashes were used. The table shows median read/gather time
and the largest observed process peak RSS; it includes identical byte-checksum
work in every strategy and excludes NetCDF output.

| Inventory | Strategy | Seconds | Peak RSS (MiB) | Mappings |
| --- | --- | ---: | ---: | ---: |
| 100 | Previous daily NumPy memmap | 0.0935 | 51.8 | 365 |
| 100 | Selected bounded mmap window | 0.0516 | 54.0 | 183 |
| 100 | Whole-file persistent mmap (comparison only) | 0.0234 | 320.5 | 1 |
| 5,921 | Previous daily NumPy memmap | 0.3228 | 61.2 | 365 |
| 5,921 | Selected bounded mmap window | 0.1267 | 66.1 | 183 |
| 5,921 | Whole-file persistent mmap (comparison only) | 0.0739 | 1,023.2 | 1 |

The whole-file strategy was not selected because resident memory increased
substantially. The bounded window reuses a physical handle across label-year
boundaries when DSET points to one file and closes it on a physical-file change;
no private NumPy mmap internals are used. Offsets, fields, byte order, YREV, UNDEF
and unique-cell mapping still follow the shared CTL plan.

A separate real 1990/5,921-station **full pipeline** comparison, with text off,
equal console capture and three alternating-order repetitions, measured median
runtime **1.0111 s before / 0.8743 s after** (about 14% less time). The middle new
run's exclusive profile was preparation 0.4247 s, extraction 0.2007 s, NetCDF
0.1807 s, summary 0.0615 s and other/publication 0.0051 s. Thus preparation and
output still matter; reading alone is not the full runtime. Values, finite float32
bits, masks, timestamps, indices, variable attributes and station-summary CSVs
matched exactly. **311 input/existing-output SHA-256 hashes were unchanged**;
all comparison outputs stayed in temporary storage.

These are local warm-cache measurements, with visible variability at subsecond
scales. They do not establish cold-storage throughput, parallel speedup or runtime
for the full 1990–2020 production archive. Inspect the profile from an actual
production run before increasing concurrency or considering another optimization.

Targeted validation: **143 existing GrADS/Matchup tests passed** (three absent
historical nat/lev saved-sample checks excluded), followed by **20 Phase 1 tests
passed**. Added checks cover progress throttling/flush, ETA warm-up/preparation,
label-year completion, exclusive timing totals, mapping bounds/lifetime and
cleanup, single-file year boundaries, serial/parallel output equivalence, and
Bash 3.2 experiment limits/failure waiting for both wrappers. Existing tests cover
binary/NetCDF equivalence, endian/YREV/fields/UNDEF, two-cell missingness, long
synthetic periods and product safety. No full suite or production archive run was
performed. Observation, Metrics, Analysis, source binaries/CTLs and existing sample
products were not changed by Phase 1.

### Model map resources

`MODEL_MAP` identifies the simulation grid; `MODEL_MAP_DIR` defaults to
`map/cama-flood/<MODEL_MAP>/` and accepts an independent repository-relative or
absolute override. Matchup uses its allocation table and `params.txt`/`mapdim.txt`;
CTL generation uses the grid metadata. These must match the simulated grid.
`VIS_MAP_DIR` is used only for benchmark backgrounds and does not affect extraction.
The former `map/glb_15min/` path is historical; operational defaults use the
new model directory. No missing-map fallback is performed.

### Preparing custom gauge allocations

The bundled sample table is ready for the sample/default long-period CaMa grid.
AllocRiverGauge is a separate preparation tool for new grids or stations. Its
[manual](../legacy/AllocRiverGauge/doc/Manual.md) describes high-resolution
MERIT Hydro allocation and quality checks via
[s01-GRDC_DischargeGauge.sh](../legacy/AllocRiverGauge/s01-GRDC_DischargeGauge.sh),
followed by reallocation onto the simulation grid via the actual archived
[t01-alloc_flow_gauge.sh](../legacy/AllocRiverGauge/map/glb_15min/src_param/t01-alloc_flow_gauge.sh).
These archived scripts are references, not Benchmark_v2 runtime entrypoints.

The archived AllocRiverGauge sample/header differs from the table consumed here:
it writes `area_Input area_CaMa error` in columns 4–6 and `Type` in column 8;
the current strict reader requires `err area_GRDC area_CaMa` in columns 4–6 and
`ups_num` in column 8, with the exact 14-column header listed above. Renaming the
header alone does not resolve the ordering/meaning differences. Preparing a new
table requires an explicitly checked conversion; no such automatic adapter is
implemented. Do not directly substitute the reference package's output.

At migration, the distributed table was verified byte-identical to the original
`map/glb_15min/GRDC_alloc.txt`, but it differs from the archived AllocRiverGauge
sample. That source path is no longer present in the current checkout; migration
hashes are recorded in `docs/map_migration_inventory.json`. A specific upstream allocation run/version for this table is not
established by those files. Current standardized sample IDs all have table rows;
that ID check is not a geographical or discharge-extraction validation.
