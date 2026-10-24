# CaMa-Flood model output preparation

Use [MANUAL.md](../MANUAL.md#section-3) for the benchmark tutorial. This guide
specifies model inputs and the optional GrADS preparation/conversion utilities.

## Configuration

Sample `s*.sh` entrypoints keep all editable values in **USER SETTINGS** and
remain self-contained. Production `t*.sh` entrypoints load `settings/common.sh`
and `settings/test_cmf-GRDC.sh`, then apply **LOCAL OVERRIDES** and explicit
`BENCHMARK_*` invocation overrides, in that order. Paths derive after overrides;
relative paths are repository-relative and scripts work from other directories.
See [settings/README.md](../settings/README.md) for supported overrides, date
semantics, independent stage reruns and successful-run settings manifests.


NetCDF is the standard model-data format used by Benchmark_v2. Downstream Matchup processing reads standardized NetCDF datasets directly and also supports direct station extraction from CTL-described GrADS binary. Conversion remains optional preparation for workflows needing global NetCDF grids. A model dataset already satisfying the downstream NetCDF contract does not require binary conversion.

## Standard production dataset: `test_cmf_v430`

The long-period GRDC_2019 production profile uses precomputed CaMa-Flood NetCDF
outputs. Download the dataset separately from Dropbox and place the experiment
directories directly under `models/test_cmf_v430/`. The download link and password
are provided in [MANUAL.md Section 3.4](../MANUAL.md#section-3).
The expected naming layout below follows the Matchup reader contract; confirm that the downloaded archive
contains the required experiments and years before running the benchmark.

```text
models/test_cmf_v430/
  glb_15min_full/o_outflw1990.nc ... o_outflw2020.nc
  glb_15min_kine/o_outflw1990.nc ... o_outflw2020.nc
  glb_15min_nofld/o_outflw1990.nc ... o_outflw2020.nc
```

For discharge extraction, each annual file must contain float32
`outflw(time, lat, lon)` in `m3/s` with `cell_method="time: mean"`, daily
timestamps with a `proleptic_gregorian` calendar, and latitude/longitude
coordinates and units matching the selected model map. Files across years must
have consistent metadata and continuous, nonduplicated daily timestamps.
The NetCDF reader uses stored timestamps directly, so no CTL generation or
GrADS-to-NetCDF conversion is needed. See [Matchup](../matchup/README.md) for
the validation contract. These large model files are not tracked by GitHub.

GrADS binary remains an optional alternative. The t01/t02 production utilities
explicitly target a separate `_bin` source dataset and are not part of the normal
`test_cmf_v430` workflow.

This utility converts daily CaMa-Flood float32 map output to compressed annual NetCDF4 without changing scientific values. It does not allocate gauges, compare observations, regrid, interpolate, or calculate metrics. Conversion and direct Matchup extraction share CTL parsing, field/byte-order selection and physical-file size validation; scientific conversion behavior is preserved.

## Organization and dependencies

```text
models/
  README.md
  s01-generate_ctl.sh
  s02-convert_grads_to_netcdf.sh
  scripts/
    generate_ctl.py
    grads_to_netcdf.py
  sample_cmf_v430_bin/          # separately supplied binary dataset
    glb_15min_full/
      outflw.ctl
      sfcelv.ctl
      outflw1990.bin
      sfcelv1990.bin
    glb_15min_kine/             # same naming
    glb_15min_nofld/            # same naming
  sample_cmf_v430/              # standardized NetCDF, when supplied/converted
    glb_15min_full/
      o_outflw1990.nc
      o_sfcelv1990.nc
    glb_15min_kine/             # same naming
    glb_15min_nofld/            # same naming
```

The `_bin` dataset contains original binaries; the dataset without that suffix
holds standardized NetCDF. Both formats support direct Matchup input. The large
`.bin` / `.nc` files are **not distributed by Git**; cloning this repository or
installing Python dependencies does not install model outputs. Git currently
tracks six sample CTLs, two per experiment. Prepare your own CaMa outputs or use
the owner-provided external GrADS sample described in Japanese
[MANUAL.md Section 2.3](../MANUAL.md#section-2). The external archive was not
accessed or verified for this documentation update. Place unpacked experiment
directories directly under the chosen dataset root; check any extra nesting.

The converter requires Python 3.10 or newer, NumPy and netCDF4, declared in the
root `requirements.txt`. Conversion does not create CTLs, run the model,
fabricate sample values, rename archives or migrate existing datasets.

## Required inputs for optional GrADS conversion

CTL files are required only for GrADS reading/conversion, not for the downloaded
NetCDF benchmark dataset. Provide `<VARIABLE>.ctl` in each GrADS input experiment directory. It must describe the actual DSET paths, grid, dates and daily record count, field count/order, missing value, and byte order. Neither the Python converter nor the wrapper infers these from raw bytes. Annual-template TDEF must describe the actual records; selecting a year does not bypass source-file size validation.

The tracked Full/Kine/NoFLD CTLs currently describe 11,323 daily labels from
1990-01-01 through 2020-12-31. The sample wrappers select 1990 only; an annual
template can cover a larger label period than the locally present files.
The inspected local tree has both variables for 1990, but none of these binary
or NetCDF files are tracked. This local availability does not verify the
external sample archive or imply that all years in TDEF are supplied.

## Sample GrADS conversion settings and execution

Edit the wrapper's three readable sections, then run:

```bash
bash models/s02-convert_grads_to_netcdf.sh
```

The command above is repository-relative. From elsewhere, invoke the wrapper using its absolute location; all default dataset paths are based on the wrapper's own `models/` directory.

**1. USER SETTINGS** selects the source and destination dataset independently:

```bash
INPUT_DATASET="sample_cmf_v430_bin"
OUTPUT_DATASET="sample_cmf_v430"
EXPERIMENT="glb_15min_full glb_15min_kine glb_15min_nofld"
VARIABLE="outflw sfcelv"
INPUT_VARIABLE=""
YEARS=(1990)
MAX_JOBS=4
COMPRESSION=4
TIME_CONVENTION="cama-end"
PYTHON="python3"
```

Edit the year array for other available years, for example `YEARS=(1990 1991 1992)`. A blank INPUT_VARIABLE auto-selects the sole CTL field, or the current variable name for multiple fields; a nonempty setting applies to every combination and must match VARS exactly. Compression and time semantics remain as documented below.

**2. DIRECTORY SETTINGS** resolves the sample's optional path settings:

```bash
INPUT_DIR=""   # Empty derives models/<INPUT_DATASET>.
OUTPUT_DIR=""  # Empty derives models/<OUTPUT_DATASET>.
```

INPUT_DIR and OUTPUT_DIR are dataset roots, not experiment leaves. To use external storage, edit those two assignments directly, for example:

```bash
INPUT_DIR="/path/to/source_dataset"
OUTPUT_DIR="/path/to/netcdf_dataset"
```

Use separate directories; they may contain spaces. These sample settings are
edited in the file without the production settings loader. Explicit relative
paths resolve from the repository root, independently of the invoking directory;
absolute paths work for external storage. Production t02 instead uses shared
settings and the supported `BENCHMARK_*` overrides.

**3. RUN CONVERSION** processes each experiment and variable sequentially:

- Source experiment: `${INPUT_DIR}/${CURRENT_EXPERIMENT}/`.
- Required descriptor: `${INPUT_DIR}/${CURRENT_EXPERIMENT}/${CURRENT_VARIABLE}.ctl`.
- Destination experiment: `${OUTPUT_DIR}/${CURRENT_EXPERIMENT}/`.
- Annual file: `o_<variable><year>.nc` (unchanged naming).

The current default batch runs Full, Kinematic, then NoFLD, with outflw and sfcelv for each experiment in 1990. It prints both dataset names and resolved experiment paths. A missing CTL or conversion failure stops the batch; completed outputs remain. Existing NetCDF files are not overwritten. Use the Python CLI deliberately for advanced options; the wrapper has no CLI override interface.

For example, conversion maps:

```text
models/sample_cmf_v430_bin/glb_15min_full/outflw1990.bin
    -> models/sample_cmf_v430/glb_15min_full/o_outflw1990.nc
```

## Parallel annual conversion

The sample `s02-convert_grads_to_netcdf.sh` defaults to `MAX_JOBS=4`. The
production `t02-convert_grads_to_netcdf.sh` loads shared settings, then locally
selects GrADS input from `test_cmf_v430_bin` and NetCDF output to
`test_cmf_v430`, with the Kine/NoFLD subset and `OVERWRITE=false`. Each
experiment/variable pair converts its selected years in bounded parallel batches;
experiments and variables still run sequentially. The production worker count is
`min(MAX_PARALLEL_JOBS, MAX_JOBS, number of selected years)`; the shared maximum
defaults to 4 and can be set for a run with `BENCHMARK_MAX_PARALLEL_JOBS`.
An empty `MAX_JOBS` inherits the effective shared limit after overrides;
`BENCHMARK_MAX_JOBS` is needed only to specify an additional stage cap.
Set `MAX_JOBS=1` for sequential conversion. Use distinct four-digit years, for
example `YEARS=($(seq 1990 2020))`; empty or duplicate years are rejected before
starting a worker.

The wrapper first validates all selected inputs and refuses existing annual
outputs with the converter's `--inspect`. Workers then use the unchanged converter,
each writing its own temporary file and annual NetCDF. A failed worker makes the
wrapper fail after all active workers finish; subsequent batches are not started.
Completed annual outputs remain, and other years are not overwritten. Parent
INT/TERM waits for active workers to finish safely. Per-year progress messages may
interleave. No production data or sample outputs are regenerated by this change.

The wrapper reports the shared maximum, selected year count, stage limit and
effective worker count. More workers use more memory and concurrent disk I/O;
reduce the shared maximum or `MAX_JOBS` if storage becomes the bottleneck. The
plain Python converter remains sequential unless
launched once per year by these wrappers.

## Direct Python CLI

CTL and output paths supplied to Python are relative to the caller. Binary DSET paths, including the GrADS `^` prefix, are resolved relative to the CTL.

Convert outflw for 1990:

```bash
python3 models/scripts/grads_to_netcdf.py \
  --ctl models/sample_cmf_v430_bin/glb_15min_full/outflw.ctl \
  --variable outflw --years 1990 \
  --time-convention cama-end --compression 4 \
  --output-dir models/sample_cmf_v430/glb_15min_full
```

Convert sfcelv for 1990-1992, once those inputs and a matching CTL exist:

```bash
python3 models/scripts/grads_to_netcdf.py \
  --ctl models/sample_cmf_v430_bin/glb_15min_full/sfcelv.ctl \
  --variable sfcelv --years 1990-1992 \
  --time-convention cama-end --compression 4 \
  --output-dir models/sample_cmf_v430/glb_15min_full
```

A single CTL field named `var` is selected automatically. With multiple fields, the field named by `--variable` is selected unless `--input-variable` explicitly chooses another. An explicitly supplied name is validated even for one field.

`--inspect` checks the plan and source sizes without creating NetCDF or output directories. `--overwrite` must be explicitly supplied to replace a file. `--binary-template` remains an advanced Python option only for inputs known to share the descriptor's grid/time/layout; the wrapper always uses the appropriate per-variable CTL. No CTL-free reading is implemented. Compression accepts 0-9; no quantization or scale/offset packing is applied.

## Downstream Matchup inputs

Matchup Step 1 can read the standardized dataset with `MODEL_FORMAT="netcdf"`, for example:

```bash
DATASET="sample_cmf_v430"
MODEL_OUTPUT_ROOT="models/${DATASET}"
```

Each sample experiment reads `models/sample_cmf_v430/<EXPERIMENT>/o_outflw<YEAR>.nc`. For the production `test_cmf_v430` dataset, see the layout above. Edit MODEL_OUTPUT_ROOT in the Matchup wrapper for external storage or another repository-relative root. Extracted station data go to `matchup/<DATASET>/<EXPERIMENT>/`, parallel to model grids, using an explicit `OBS_PRODUCT` prefix. Edit `MATCHUP_OUTPUT_ROOT` for another extraction destination; do not put extracted products under `models/`. Alternatively set `MODEL_FORMAT="grads"`, point MODEL_OUTPUT_ROOT at the binary dataset and supply CTL_FILE, explicit TIME_CONVENTION and consecutive YEARS. Binary filenames come from DSET. No intermediate global NetCDF is created. Shared `binary_layout` and `validate_binary_sources` helpers are reused along with `read_ctl` and `plan_records`; there is one CTL parser. Matchup gathers unique station cells in bounded chunks, with identical allocation and time semantics to converted NetCDF. See [the Matchup guide](../matchup/README.md) for the standard production NetCDF entrypoint, optional direct GrADS alternative, supported CTL subset and verification.

## Git policy and existing local datasets

Model scripts, wrappers, tests, and documentation are tracked. Binary and standardized NetCDF datasets remain untracked under the existing model-data ignore policy. Small CTL descriptors, metadata and configuration files under model sample directories are trackable. All formats under observation and Matchup `sample_*` directories are trackable, with cache, temporary-file and credential exclusions. Production datasets remain ignored; the approved map allowlist is preserved.

Earlier layouts such as `sample_cmf_v430_1yr/`, `sample_cmf_v430_5yr/`, `sample_cmf_v430_1yr_nc/`, and `converted/` may exist in other installations. They are historical layouts, not active defaults. No automatic migration is performed. Point INPUT_DIR at an existing source dataset and OUTPUT_DIR at a new empty standardized dataset root; then validate source/NetCDF equivalence before deciding whether an old copy is redundant. Never merge, overwrite, delete, or blindly rename large archives. For an existing NetCDF dataset, point Matchup's MODEL_OUTPUT_ROOT directly at the directory containing its experiment folders; no reconversion is required if its input contract is already satisfied. Preserve any extra nesting explicitly in that setting.

## Historical validation of the layout change (2026-10-20)

The full suite passed with **120 tests** on 2026-10-20. The Python converter and Matchup extraction engine were unchanged. Synthetic wrapper checks cover separate input/output datasets, directly edited external roots, multiyear output, multiple experiments/variables, invocation from unrelated directories, and unchanged data/metadata/compression compared with direct engine output.

A representative real conversion generated only `sample_cmf_v430/glb_15min_nat/o_outflw2001.nc` at a previously absent destination. All 365 planes and missing masks matched the original binary bit for bit; coordinates, all timestamps, variable metadata and compression were verified. The original archive and committed Matchup sample products were unchanged. At that time, the other three illustrated NAT/LEV 2001 NetCDF files were not generated. These are historical paths, not the current Full/Kine/NoFLD 1990 sample inventory. Use the current settings above for new preparation; existing-output refusal still applies. No comparison to native model-written NetCDF or new actual-data Matchup run is claimed.

## File layout and annual selection

- `DSET ^outflw%y4.bin` plus `OPTIONS template` resolves to `outflw1990.bin`, and so on. `%y2` is also supported. Other template tokens are rejected.
- A DSET without a template may contain multiple years. The converter calculates offsets from TDEF instead of restarting at byte zero each January.
- Each time record contains the single-plane float32 fields in VARS order, longitude varying fastest. Multiple variables in one input are supported; select one output variable per invocation.
- Each selected original CTL label year is written to `o_<variable><year>.nc`. A partial TDEF year produces only its listed records, with the record count printed. No absent dates are invented.
- A referenced source's size must equal its full TDEF-derived record count times `nx * ny * 4 * number_of_variables`. Missing, truncated, oversized, or structurally inconsistent files fail before output begins. Unrequested template files need not be present.
- Memory usage is bounded by a grid plane plus NetCDF buffers, not an entire annual array. A temporary file is replaced into the final name only after that annual file is complete. Failure removes the current temporary file and preserves an existing output. Earlier completed years remain if a later year fails.

## Time coordinates

Time interpretation must be explicit. The Python CLI has no default:

| Option | Meaning |
| --- | --- |
| `--time-convention ctl` | Store the exact TDEF labels. Use when those labels already represent the intended timestamps. |
| `--time-convention cama-end` | Treat each TDEF label as the start label of a standard daily CaMa interval and store label plus 24 hours. |

For standard daily CaMa output with the first label `00Z01jan1990`, `cama-end` writes the first time as 1990-01-02 00:00. The last 1990 record is timestamped 1991-01-01 00:00 but remains in `o_outflw1990.nc`, because filenames and selection follow the original record-label year. Values and their sequence do not shift. Leap years follow the proleptic Gregorian calendar; this is also the explicitly written NetCDF calendar.

The wrapper explicitly selects `cama-end` for its standard CaMa sample configuration. A custom CTL can already use end timestamps; in that case select `ctl` to avoid adding a second interval. CTL alone cannot establish the producer's intended phase or provenance. Initial-state records, unusual averaging schedules, or outputs inconsistent with the supplied CTL require a suitable descriptor and deliberate time choice; the converter does not infer them from values or filenames. No UTC offset or time bounds are invented.

Downstream daily Metrics subtracts exactly one day only for an explicit
`time_stamp_convention="cama-end"`. `ctl` retains the source calendar-date label;
it does not infer that a custom producer's timestamps represent interval ends.
Check the intended physical day before evaluation. Matchup preserves stored
NetCDF timestamps; direct GrADS extraction applies the same selected conversion
rule. Do not add another manual shift to already converted NetCDF.

Metadata-only inspection of six local 1990 NetCDFs found 365 x 720 x 1440 arrays,
float32 data and `cama-end` timestamps from 1990-01-02 to 1991-01-01. `outflw`
uses `m3/s` and `time: mean`; `sfcelv` uses `m` and `time: point`. No flow/elevation
arrays were compared or converted during this documentation review. Current
Matchup discharge extraction accepts `outflw`; conversion support for `sfcelv`
does not constitute an implemented WSE evaluation workflow.


## Grid and NetCDF conventions

The canonical output preserves CaMa's north-first grid convention. Longitude increases according to XDEF. YDEF must increase south-to-north; `yrev` means binary rows are already north-to-south. With `yrev`, rows are kept; without it, both the implied latitude order and data rows are reversed for north-first output. There is no transpose, longitude wrap, regridding, interpolation, gauge allocation, or unit conversion.

The generated NetCDF follows the relevant conventions in official CaMa-Flood v4 [output code](https://github.com/global-hydrodynamics/CaMa-Flood_v4/blob/master/src/cmf_ctrl_output_mod.F90) and [map code](https://github.com/global-hydrodynamics/CaMa-Flood_v4/blob/master/src/cmf_ctrl_maps_mod.F90), reviewed on 2026-10-19:

- NetCDF4; unlimited `time`, fixed `lat` and `lon` dimensions.
- Float32 `lat`/`lon` coordinates and data stored as `(time, lat, lon)` in the Python/NetCDF view.
- Float64 time with units `seconds since YYYY-01-01 00:00`.
- `outflw`/`totout`: `discharge (river+floodplain)`, `m3/s`, `cell_method = "time: mean"`.
- `sfcelv`: `water surface elevation`, `m`, `cell_method = "time: point"`.
- Float32 `_FillValue` derived from CTL UNDEF; missing sentinels are retained in the stored array and are masked by ordinary NetCDF readers. Valid zeros, negative values, and float32 precision are preserved.

Other recognized CaMa variables have explicit native metadata mappings in the script. An unknown variable requires `--long-name`, `--units`, and `--cell-method`; no placeholder units or assumed aggregation are supplied.

Differences from native model-written NetCDF are deliberate: annual reference epochs instead of the model run's start epoch; explicit `proleptic_gregorian` calendar; converter provenance attributes; chosen chunks and shuffle settings; and CTL UNDEF rather than reading the model's RMIS configuration. Annual names omit an experiment tag. Native CaMa's singular `cell_method` spelling is retained. The file is structurally compatible, not byte-for-byte identical to a native file, and a native-run end-to-end comparison has not been performed.

## Numerical checks and tests

Run the modern suite from the repository root:

```bash
python3 -m pytest -q
python3 -m pytest -q tests/test_model_conversion.py
```

`pytest.ini` confines ordinary discovery to `tests/` so archived Python 2 scripts are not accidentally collected. Synthetic fixtures cover both byte orders, yrev/no-yrev, latitude/longitude indexing, leap years, annual/non-template files, interleaved variables, missing sentinels, signed zero, and float32 bit preservation. They also exercise malformed CTLs, missing/truncated/trailing input, atomic failure cleanup, CLI metadata mapping, and shell portability.

Shell tests edit USER SETTINGS in temporary wrapper copies and run from both
the copied project directory and an unrelated directory. They check automatic
single-field selection, explicit multi-field selection, saved-path reporting,
and a clear failure when the required CTL is absent. Python tests also cover
single-field automatic selection and rejection of invalid explicit names.

For an independent check of a real conversion, read the original binary in the explicitly declared byte order. Seek to `(file_time_index * number_of_variables + variable_index) * nx * ny * 4`, read exactly `nx * ny` float32 values, reshape to `(ny, nx)`, and reverse rows only if `yrev` is absent. Disable NetCDF automatic masking/scaling with `variable.set_auto_maskandscale(False)`, then compare that plane to the corresponding NetCDF time slice using `numpy.testing.assert_array_equal` (or compare native-endian float32 `view('uint32')` arrays for valid cells). Check first, middle, and last records, including leap day and year boundaries. Match the recorded time convention and coordinate arrays as well; a matching spatial mean alone cannot detect swapped cells.

## Supported CTL subset and limitations

Supported: daily `TDEF ... LINEAR ... 1dy` with four-digit years and optional hours/minutes; positive LINEAR XDEF/YDEF; optional single-level ZDEF; UNDEF; TITLE; VARS/ENDVARS with unique single-plane fields (`levels` 0 or 1, units code 99); and OPTIONS `template`, `yrev`, `little_endian`, `big_endian`. Multiple OPTIONS lines are combined. An omitted byte order requires `--endian`; a conflicting override is rejected.

Not supported: sequential-record markers, headers/trailers, packed binary formats, multi-level/ensemble/vector/bifurcation output, PDEF, irregular or LEVELS horizontal coordinates, subdaily/monthly/yearly increments, non-Gregorian calendars, byteswapped/native-endian guessing, template tokens other than `%y4`/`%y2`, and whitespace-containing DSET paths. The containing CTL directory and CLI paths may contain spaces. Unsupported constructs fail explicitly rather than being ignored.

## Direct Matchup equivalence (2026-10-23)

At the historical 2026-10-23 equivalence check, the local sample comprised
Full/Kine/NoFLD 1990 discharge binaries and corresponding standardized NetCDF;
the then-used CTLs had 10,000 TDEF labels beginning in 1990. Current tracked CTLs
now have 11,323 labels. Selecting 1990 validates only that year's physical file,
not all unselected years. The following numerical comparisons are historical,
not rerun for this manual update. A full 1990–2020 run requires an appropriate CTL
and all real annual files; the sample is not that production archive.

Direct binary Matchup and existing NetCDF Matchup matched exactly at 100 stations
for all 365 records of each current experiment, including two two-cell allocations,
missing masks, decoded timestamps and original indices. Synthetic tests additionally
compare direct extraction against freshly converted versions of identical binaries
for both endian orders, YREV settings, time conventions, multi-field offsets,
annual and single-file layouts, year boundaries and leap days. Converter tests
continue to exercise the shared helper behavior. No source CTL, binary or existing
sample NetCDF was modified.

## Supplementary automatic CTL generation

`models/s01-generate_ctl.sh` creates descriptors for existing daily surface
float32 binaries. This is a temporary/supplementary preparation tool until
CaMa-Flood itself writes suitable CTLs during simulation. It neither runs the
model nor writes binary data. Keep `s02-convert_grads_to_netcdf.sh` as the
separate conversion workflow.

Reuse existing matching CTLs when available. The sample wrapper defaults to
`OVERWRITE=true` and replaces its CTLs; it defaults to `VALIDATE_BINARY=false`.
Edit **USER SETTINGS**, then run it from any working directory:

```bash
bash /path/to/Benchmark_v2/models/s01-generate_ctl.sh
```

The defaults describe `glb_15min × 1990 × outflw/sfcelv`:

```bash
DATASET="sample_cmf_v430_bin"
EXPERIMENTS=("glb_15min_full" "glb_15min_kine" "glb_15min_nofld")
VARIABLES=("outflw" "sfcelv")
MODEL_MAP="glb_15min"
MODEL_MAP_DIR=""  # Defaults to map/cama-flood/<MODEL_MAP>.
START_DATE="1990-01-01"
END_DATE="1990-12-31"
OUTPUT_INTERVAL="1dy"
ENDIAN="little"
YREV=true
UNDEF="1.e20"
BINARY_TEMPLATE="%VAR%%y4.bin"
VALIDATE_BINARY=false
OVERWRITE=true
```

Experiment/variable lists are Bash arrays. A relative DATASET is based on
`models/`; a relative MODEL_MAP_DIR is based on the repository root. Either may be
an absolute directory, including spaces. The Python CLI resolves relative
`--dataset-dir` and `--model-map-dir` paths from its caller. Its `--experiments` and
`--variables` arguments each accept a list; use `--help` for other settings.

Required map information is the native eight-value `params.txt` and three-value
`mapdim.txt`. The existing map validator checks positive integer dimensions,
resolution and geographic latitude/extent consistency (absolute tolerance
1e-6 degrees). The generator cross-checks dimensions and floodplain-layer counts
between both files. It derives XDEF/YDEF cell centers from west/south edges plus
half a cell. For the committed 15-minute map this gives 1440 × 720 cells,
0.25 degrees, first centers −179.875/−89.875. Floodplain layers are **not** output
vertical levels: ZDEF always describes one surface plane.

Simulation dates, daily interval, variable, float32 byte order, YREV, UNDEF and
filename pattern must be supplied explicitly. They cannot be inferred from
map metadata. Supported variables are `outflw` and `sfcelv`, using the existing
converter's descriptive names and units. Each generated CTL has a single field
named after its variable (`levels=0`, units code 99); the converter's existing
single-field auto-selection needs no INPUT_VARIABLE change. Legacy CTLs with a
sole field named `var` continue to work unchanged.

`%VAR%` is replaced once with the variable name; `%y4` remains a native GrADS
token, e.g. `dset ^outflw%y4.bin`. A yearly `%y4` template is required; the
existing parser also accepts `%y2` when used alongside it. Unknown tokens are
rejected. Relative DSET paths resolve from the CTL directory; absolute templates
are supported. DSET itself cannot contain whitespace, although its containing
directory may. Only regular LINEAR grids, daily Gregorian `1dy`, a single
surface float32 field and OPTIONS template/yrev/little_endian/big_endian are
generated. No sequential markers, headers, packing or multi-level output is
inferred or supported. Every staged descriptor is checked by the unchanged
converter parser before publication.

TDEF labels are the **raw record labels**, inclusive of START_DATE and END_DATE.
The sample s01 defaults produce `tdef 365 linear 00Z01jan1990 1dy`.
For a full 1990-01-01 through 2020-12-31 period, the corresponding descriptor is:

```text
tdef 11323 linear 00Z01jan1990 1dy
```

No `cama-end` offset is applied by this tool. Conversion applies that offset
only when explicitly selected. Multiple-year conversion **always produces one
NetCDF per CTL-label year**, never one multi-year file. In the existing s02
conversion wrapper, select years without manually enumerating the full period:

```bash
YEARS=(1990)                     # Single year
# YEARS=(1990 1991 1992)         # Explicit years
# YEARS=($(seq 1990 2020))       # Inclusive continuous range
```

The resulting files are `o_outflw1990.nc` through `o_outflw2020.nc` (and similarly
for sfcelv). A `cama-end` final timestamp may be January 1 of the following year;
the filename still uses the original CTL-label year. Incremental writing,
compression, metadata and overwrite protection are unchanged.

Descriptors are written to `<DATASET>/<experiment>/<variable>.ctl`. Existing
CTLs are preserved unless OVERWRITE=true. All combinations are preflighted
before publication; each file is published atomically, with no partial CTL and
no-clobber creation when overwrite is disabled. Publication is per file, not a
transaction across the whole batch: already completed CTLs can remain if a
later publication fails. Temporary descriptor files are cleaned up on ordinary
errors. Existing symlink CTL targets are rejected.

With VALIDATE_BINARY=false no binary need exist. With true, the existing CTL
file planner resolves all dates to physical files, counts records per file and
checks `records × nx × ny × 4 × variable_count` bytes using file metadata only.
Missing, truncated and oversized files fail before CTL publication; 365/366-day
years and partial-year TDEFs are respected. Files must contain exactly the
records advertised by TDEF, so a descriptor for a partial year cannot validate
a full-year file. File-size validation does **not** establish byte order, YREV,
physical values or the producer's timing intent. The committed sample CTLs now use
11,323 labels covering 1990-2020; the sample s01 default instead generates 365
labels for 1990. Production t01 uses the shared profile period. Inspect actual
binary coverage before replacing any descriptor: a long TDEF alone does not
prove that all annual files are available. Local binaries are external inputs,
not files installed by cloning Git.

Generated CTLs use ordinary GrADS directives and the converter-supported subset.
The upstream Matchup workflow now also supports direct GrADS input: select
`MODEL_FORMAT="grads"`, the binary dataset root, `CTL_FILE="outflw.ctl"`,
the requested label YEARS and the appropriate TIME_CONVENTION in its wrapper.
Alternatively, use s02 to create annual NetCDF before Matchup. See the Matchup
wrapper for its current settings. This CTL utility adds no Matchup reader code;
the direct-input support was supplied separately by upstream commit de342a3.

Focused checks:

```bash
python3 -m pytest -q tests/test_generate_ctl.py tests/test_model_conversion.py
bash -n models/s01-generate_ctl.sh models/s02-convert_grads_to_netcdf.sh
```

### Model map resources

`MODEL_MAP` identifies the simulation grid; `MODEL_MAP_DIR` defaults to
`map/cama-flood/<MODEL_MAP>/` and accepts an independent repository-relative or
absolute override. Matchup uses its allocation table and `params.txt`/`mapdim.txt`;
CTL generation uses the grid metadata. These must match the simulated grid.
`VIS_MAP_DIR` is used only for benchmark backgrounds and does not affect extraction.
The former `map/glb_15min/` path is historical; operational defaults use the
new model directory. No missing-map fallback is performed.
