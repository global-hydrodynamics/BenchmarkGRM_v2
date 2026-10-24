# Benchmark configuration

For execution order and required inputs, start with
[MANUAL.md](../MANUAL.md#section-3). This reference covers configuration
precedence, path derivation, overrides and saved settings provenance.

Sample `s*.sh` wrappers are self-contained: edit their **USER SETTINGS** directly.
They never source this directory. Paths derive from those settings in **DIRECTORY
SETTINGS**, and relative paths resolve from the repository, regardless of caller
working directory. Model sample CTL generation retains its documented shorthand
for dataset paths relative to `models/` and map names relative to `map/`.

Production `t*.sh` wrappers use these files:

- `common.sh`: genuine cross-stage defaults (Python, overwrite, map, input format,
  CTL filename, time convention and default parallel limit).
- `test_cmf-GRDC.sh`: production identity, observations, baseline/comparisons, physical
  evaluation dates and independent model record labels/source conventions.
- `load.sh`: Bash 3.2 loader, explicit override validation, late path derivation,
  effective summary, and successful-run manifest dispatch.
- `record_settings.py`: standard-library date validation and JSON manifest writing;
  no observation/model processing or scientific calculations.

The profile name describes a CaMa-Flood benchmark using GRDC observations;
`OBS_PRODUCT="GRDC_2019"`, dataset identifiers, data directories and existing
`t*-GRDC_2019*.sh` entrypoint names are unchanged. The accepted loader identifier
is `test_cmf-GRDC`; the former profile filename/identifier has no compatibility
alias. Update external commands that directly source or select the old profile.
Edit the profile's dataset/product, map, experiment, evaluation-period and
observation-input sections; use `common.sh` for shared format/runtime defaults.

`MAX_PARALLEL_JOBS` in `common.sh` is the maximum number of workers any one
production stage may use (default `4`). Set `BENCHMARK_MAX_PARALLEL_JOBS` to
change that shared ceiling for a run. A stage's `MAX_JOBS`,
`MAX_EXPERIMENT_JOBS` or `PDF_WORKERS` setting can lower its worker count, and
the number of available years, experiments or render jobs lowers it further.
Stage-specific limits never raise the shared maximum. Sequential stages remain
sequential.

Parallel wrappers leave their stage cap empty by default. The loader resolves
it from the effective shared limit after all local and invocation overrides,
so changing only the shared ceiling is sufficient, for example:

```bash
BENCHMARK_MAX_PARALLEL_JOBS=8 \
  bash models/t02-convert_grads_to_netcdf.sh
```

Explicit local stage caps and `BENCHMARK_MAX_JOBS`,
`BENCHMARK_MAX_EXPERIMENT_JOBS` or `BENCHMARK_PDF_WORKERS` invocation overrides
remain additional caps; effective concurrency never exceeds the shared ceiling.
The ceiling applies to each script
execution separately, not to several independently launched scripts combined.

## Precedence

Lowest to highest: **common → profile → LOCAL OVERRIDES → BENCHMARK_* invocation**.
The loader captures invocation overrides before loading either settings file.
Supported values are assigned directly with `printf -v` or split into Bash arrays
with `read -a`; they are never evaluated as shell code. Unknown `BENCHMARK_*`
variables fail. Lists must be nonempty single-line whitespace-separated names;
experiment names cannot contain spaces, paths or shell syntax. All arrays work
with macOS Bash 3.2. Only the explicitly selected, trusted repository profile
`test_cmf-GRDC` is currently supported; arbitrary external files are never sourced.
To add another benchmark configuration, review its source-specific paths, add a repository profile
and explicitly extend the loader's profile case and relevant wrappers.
See [MANUAL.md Chapter 4](../MANUAL.md#section-4) for the short custom-profile
workflow. Copying a profile does not add unsupported input formats or variables.

```bash
# A physical evaluation-period override; doesn't change raw model record labels.
BENCHMARK_EVAL_START_DATE=2000-01-01 \
BENCHMARK_EVAL_END_DATE=2010-12-31 \
bash metrics/t11-GRDC_2019_daily.sh

# Extract Full only; Kine remains the scientific baseline in the configuration.
BENCHMARK_RUN_EXPERIMENTS="glb_15min_full" \
bash matchup/t11-GRDC_2019_extract.sh

# Independent saved-result plotting; upstream stages are never run automatically.
BENCHMARK_PDF_WORKERS=2 bash metrics/t13-GRDC_2019_hydrograph.sh

# Independent output directory for a different evaluation population/period.
BENCHMARK_OUTPUT_DIR="analysis/test_cmf_v430/alternate_selection" \
bash analysis/t11-GRDC_2019_unweighted.sh
```

Put persistent per-script differences in **LOCAL OVERRIDES** before
`benchmark_finalize_settings`. Dataset/product/map names and all dependent paths
are finalized afterward. Blank optional paths derive; explicit absolute or
repository-relative paths win. Identity variables such as DATASET are names;
use path overrides rather than storing an external directory in DATASET.

## Supported invocation overrides

Prefix each name below with `BENCHMARK_`. Other scientific/plotting options remain
visible local settings in the relevant wrapper.

| Purpose | Names |
| --- | --- |
| Identity | `DATASET`, `OBS_PRODUCT`, `MODEL_MAP`, `VIS_MAP`, `NETCDF_DATASET` |
| Comparisons | `BASELINE`, `COMPARISONS`, `RUN_EXPERIMENTS` |
| Physical dates | `EVAL_START_DATE`, `EVAL_END_DATE` |
| Raw model labels | `MODEL_RECORD_START_DATE`, `MODEL_RECORD_END_DATE` |
| Shared input defaults | `MODEL_FORMAT`, `CTL_FILE`, `TIME_CONVENTION` |
| Runtime | `PYTHON`, `OVERWRITE`, `MAX_PARALLEL_JOBS`, `MAX_EXPERIMENT_JOBS`, `MAX_JOBS`, `PDF_WORKERS` |
| Observation conventions | `OBSERVATION_ROOT`, `PRODUCT_VERSION`, `OBS_RAW_SUBDIR`, `OBS_CATALOGUE_NAME`, `STATION_LIST_NAME` |
| Observation paths | `OBS_RAW_DIR`, `OBS_INPUT_DIR`, `OBS_FILE`, `OBS_STATIONS_FILE`, `STATION_LIST`, `OBS_CATALOGUE_FILE`, `OBS_STATION_LIST_OUTPUT`, `OBS_FIGURES_DIR` |
| Map resources | `MODEL_MAP_DIR`, `MODEL_MAP_PARAMS`, `ALLOCATION_TABLE`, `VIS_MAP_DIR` |
| Dataset roots | `MODEL_OUTPUT_ROOT`, `MODEL_DATASET_DIR`, `NETCDF_OUTPUT_ROOT`, `MATCHUP_ROOT`, `METRICS_ROOT`, `IMPROVEMENT_ROOT`, `ANALYSIS_OUTPUT_DIR` |
| Stage-specific outputs | `OUTPUT_FILE`, `OUTPUT_DIR`, `OUTPUT_ROOT` |
| Saved Analysis mask | `STATION_SELECTION_FILE`, `STATION_SELECTION_SUMMARY` |
| Manifest destination | `SETTINGS_MANIFEST_DIR` |

An allowed variable is used only by stages for which it is relevant. Output
aliases are: `OUTPUT_FILE` for station-list/map/hydrograph files; `OUTPUT_DIR` for
observation conversion, model conversion, IMI and Analysis directories; and
`OUTPUT_ROOT` for Matchup and daily Metrics roots. Prefer the named root variables
for input/output clarity. Analysis `OUTPUT_DIR` also updates derived mask paths;
explicit mask-file overrides remain independent. Override the same Analysis output
root in the subsequent weighted run to reuse that selection.

For example, changing DATASET updates model, Matchup, Metrics, IMI and Analysis
roots. With the standard `MODEL_FORMAT="netcdf"`, NETCDF_DATASET defaults to
DATASET, so no `_nc` directory is introduced. For optional GrADS conversion,
the destination derives by stripping `_bin`, or appending `_nc` when the binary
source has no `_bin` suffix; an explicit NETCDF_DATASET or output path wins.
OBS_PRODUCT/OBSERVATION_ROOT update all derived observation paths;
MODEL_MAP updates map parameters and allocation paths. Independently specified paths
are intentional exceptions, so check them when changing a parent setting.

## Experiment and date semantics

`EXPERIMENTS` is the canonical baseline-first collection derived from BASELINE and
COMPARISONS after overrides. `RUN_EXPERIMENTS` is a validated subset; it never
changes BASELINE or canonical COMPARISONS. Extraction/conversion/daily Metrics
execute only that subset. Comparison consumers filter comparisons in canonical
order and also read the baseline inputs; a baseline-only subset is invalid for
these stages. Observation preparation has no experiment subset. This refactor
may dispatch independent model experiments in canonical baseline-first order;
figure ordering and comparison/reference definitions are preserved.

`EVAL_*` dates describe physical daily evaluation dates for Metrics and Analysis.
Observation conversion still preserves **all source dates**. IMI calculation
and global Metrics maps have no date-cropping CLI: saved Metrics dates remain
authoritative, existing inter-input consistency checks remain in force, and
these stages explicitly report that EVAL_* does not crop their inputs. Regenerate
Metrics for the intended period before these downstream stages; a configuration
manifest records settings and does not certify that saved data were recomputed. Observation-map
START_YEAR/END_YEAR remain independent diagnostic settings (production defaults
1970–2020). `MODEL_RECORD_*` selects the inclusive model record years for CTL
generation, annual conversion and extraction; NetCDF extraction selects the
matching annual files. YEARS derives from these bounds, not the evaluation
period. Conversion/extraction operate on full available label years, including
when configured endpoints lie inside a year; CTL generation uses the exact raw
endpoints. No new date shifts, clipping or time alignment are introduced.
Existing `cama-end`, CTL-authoritative byte order/YREV and NetCDF source timestamps
retain their existing interpretation. Changing the evaluation window alone
intentionally does not reduce model extraction years.

Production identity is test_cmf_v430 / GRDC_2019 / glb_15min with NetCDF input,
Kine as baseline and Full/NoFLD comparisons, 1990–2020. Retained explicit local
exceptions: optional annual GrADS conversion uses
the `_bin` source dataset, Kine/NoFLD and OVERWRITE=false (the previous converter
refusal behavior). Conversion, Matchup and hydrograph rendering all obey the
shared worker ceiling; an explicit `BENCHMARK_MAX_JOBS`,
`BENCHMARK_MAX_EXPERIMENT_JOBS` or `BENCHMARK_PDF_WORKERS` sets an additional
stage cap and cannot raise concurrency above that ceiling. Station-list preparation currently uses
`OVERWRITE=true`; it replaces its CSV/JSON pair, not the source catalogue. Layout,
thresholds, catalogue columns, observation engine, CTL-generation storage layout,
NetCDF compression and variable names remain local.

## Settings provenance and output safety

Every production wrapper prints effective identity, reference/comparisons, subset,
both periods, model convention and runtime defaults. Existing stage messages show
actual file paths and per-stage parallelism. After successful processing it writes
a **unique** `settings-*.json` under the stage output's
`settings_provenance/<stage>/`. SETTINGS_MANIFEST_DIR can override that location.
Production dataset ignore rules keep these manifests local by default.

Manifests include schema version `benchmark-settings-v1`, effective paths/local
parameters, baseline/comparisons/subset, both periods, active profile, changed
local shared values and explicit invocation overrides, plus hashes of settings,
helper and wrapper sources. Lists of experiments/years/variables are JSON arrays;
other Bash values are strings. A failed stage writes no success manifest. Settings
reporting is separate from existing scientific provenance schemas and publication
transactions: if manifest writing fails after processing, the stage reports an
error but its scientific outputs have already been published. No shared mutable
settings file is overwritten. Manifests do not enforce new compatibility rules;
existing downstream metadata/provenance checks and rollback safeguards remain.

OVERWRITE and the existing output filenames retain their semantics. Temporary
period/subset changes can replace owned products when OVERWRITE=true. Use an
independent output location or OVERWRITE=false to preserve another result. The
loader does not silently merge results, reinterpret saved metadata, run upstream
stages, or add a scheduler.

## Audited entrypoints and focused checks

Production: observation t11/t12/t13; models t01/t02; Matchup t11; Metrics
t11/t12/t13/t14; Analysis t11/t12 (12 current wrappers). Samples: observation
s11/s12/s13; models s01/s02; Matchup s11; Metrics s11/s12/s13/s14; Analysis s11/s12
(12 self-contained wrappers), plus the independent map/s11 utility (13 audited).
Already removed legacy entrypoints were not restored or renamed.

Sample observation conversion/Matchup/Metrics retain `stations_selected.csv`,
while the sample catalogue builder writes `Station_List.csv`; both filenames are
now visible settings where relevant. This preserves existing input selection.
Sample dates remain 1990 evaluation, the observation-map 1990–2010 diagnostic,
and the existing one-year model records. Paths, allocation files and sort
reference defaults derive from the visible USER SETTINGS.

```bash
python3 -m pytest -q tests/test_settings.py
# Tests use synthetic empty files and a Python argument-capture stub only.
```

### Independent map identities and overrides

```bash
MODEL_MAP="glb_15min"
MODEL_MAP_DIR=""  # Derives map/cama-flood/<MODEL_MAP>.
VIS_MAP="cama_glb_15min"
VIS_MAP_DIR=""    # Derives map/visualization/<VIS_MAP>.
```

Model preparation and Matchup use `MODEL_MAP_DIR`; `MODEL_MAP_PARAMS` and
`ALLOCATION_TABLE` derive from it unless explicitly overridden. Benchmark maps
in Metrics/Analysis use `VIS_MAP_DIR`. The two paths derive independently after
local and `BENCHMARK_*` overrides. External directories and paths with spaces
are supported. Use `BENCHMARK_MODEL_MAP_DIR` and `BENCHMARK_VIS_MAP_DIR` for
independent invocation overrides. Generic `MAP`, `MAP_DIR`, `MAP_PARAMS` and
`BENCHMARK_MAP*` settings have been replaced; update old configuration edits.
Python CLIs retain `--map-dir` / `--map-params` aliases for existing callers,
but current wrappers use `--model-map-dir`, `--model-map-params`, or `--vis-map-dir`.
Neither resource directory falls back to the other. Observation diagnostics use
Cartopy and do not read either map, even though the shared profile records both
identities in the settings manifest. New map datasets and user-added files are
ignored by default; only existing approved sample files have exact exceptions.
