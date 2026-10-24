# Global River Model Benchmarking System

**[日本語の利用マニュアル（開発中）](MANUAL_jp.md)** / **[English user manual (draft)](MANUAL.md)** — 第2章は1年サンプル、第3章は1990–2020年の本番手順、第4章は独自設定と開発予定を説明します。

> **Draft README (October 2026).** Daily GRDC discharge preparation, CaMa-Flood output preparation/extraction, Metrics/IMI and Analysis are implemented. Focused validation is recorded in [development status](docs/development_status.md); complete production execution and the wider Q/WSE/WSA benchmark are not certified by those checks. The Japanese manual is reviewed incrementally; component READMEs retain technical details in English.

## Overview

This repository is being reorganized into a portable benchmark framework for evaluating river discharge (Q), water surface elevation (WSE), and water surface area (WSA) simulated by large-scale river models. The benchmark design follows Zhou et al. (2025), *Benchmark framework for global river models*, JAMES, https://doi.org/10.1029/2024MS004379.

The development objective is to preserve the scientific evaluation definitions while removing dependencies on specific computing clusters, users' home directories, and obsolete Python packages. Observation data preparation is independent of CaMa-Flood and gauge-to-grid allocation.

## Repository organization

```text
Benchmark_v2/
├── README.md                 # this file
├── MANUAL.md                 # concise English user guide
├── MANUAL_jp.md              # original Japanese user guide, reviewed by section
├── requirements.txt         # Python dependencies (check local version)
├── s00-python_setup.sh      # install dependencies in active Conda environment
├── observation/
│   ├── README.md            # observation preparation guide
│   ├── s12-GRDC_dummy_convert.sh   # GRDC daily ASCII → standardized NetCDF + CSV
│   ├── scripts/             # Python package: converters and shared I/O
│   ├── discharge/
│   │   └── GRDC_2019/       # private full GRDC dataset (ignored)
│   └── sample_discharge/
│       └── GRDC_dummy/      # original raw_day, artificial dummy_raw and processed data
├── models/                  # external production NetCDF inputs and conversion utilities
├── matchup/                 # spatial extraction; sample outputs tracked
├── metrics/                 # daily temporal alignment and per-station metrics
├── analysis/                # saved Metrics/IMI summaries and figures
├── map/                     # native map inputs, existing allocations and sub-basin utilities
├── settings/                # production defaults, profile and loader
├── docs/                    # development status and reference documents
├── legacy/                  # archived benchmark and upstream reference code
└── tests/                   # synthetic observation and model tests
```

Directory contents may differ between local installations; `observation/scripts/` is the agreed Python package name (not `observation/observation/`). The original `gosh/`, `src/`, and `inp/` layout is retained under `legacy/bench_v1/` as a historical reference; its complete Q/WSE/WSA workflow has not been migrated.

## Sample and production settings

Samples are self-contained: edit each `s*.sh` script's USER SETTINGS. Production
`t*.sh` scripts inherit `settings/common.sh` → `settings/test_cmf-GRDC.sh` → LOCAL
OVERRIDES → explicit `BENCHMARK_*` invocation overrides. The current production
profile uses precomputed NetCDF dataset test_cmf_v430 with GRDC_2019,
glb_15min, Kine as baseline and Full/NoFLD comparisons, 1990–2020. Derived paths update after overrides; any stage
can run independently from another working directory. Raw model record labels
remain distinct from physical evaluation dates. Successful production stages
write separate settings manifests without changing scientific metadata schemas.

Production parallel stages obey `MAX_PARALLEL_JOBS` in `settings/common.sh`
(default 4); available tasks and optional stage caps can reduce concurrency.
Sequential stages remain sequential. Empty stage caps inherit the effective
shared ceiling after invocation overrides; explicit stage caps can lower it.

```bash
BENCHMARK_RUN_EXPERIMENTS="glb_15min_full" bash matchup/t11-GRDC_2019_extract.sh
BENCHMARK_EVAL_START_DATE=2000-01-01 BENCHMARK_EVAL_END_DATE=2010-12-31 \
  bash metrics/t11-GRDC_2019_daily.sh
```

See [settings/README.md](settings/README.md) for supported overrides, path/date
semantics, retained stage-local defaults and output safety. Configuration changes
do not run upstream stages or regenerate samples automatically.

## Current small-sample workflow: GRDC_dummy (100 requested stations)

Activate the project Python environment and provide the required raw observations,
model inputs and existing allocation/map resources before running the sample
wrappers from the repository root. The extraction default reads NetCDF; prepare
matching model files as described in [Models](models/README.md), or explicitly
configure direct GrADS extraction as described in [Matchup](matchup/README.md).
The current sequence is:

```bash
# Only when rebuilding from authorized original GRDC records:
bash observation/s00-GRDC_dummy_generate.sh
bash observation/s12-GRDC_dummy_convert.sh
bash matchup/s11-GRDC_dummy_extract.sh
bash metrics/s11-GRDC_dummy_daily.sh
bash metrics/s12-GRDC_dummy_improvement.sh
bash metrics/s13-GRDC_dummy_hydrograph.sh
bash metrics/s14-GRDC_dummy_map.sh
bash analysis/s11-GRDC_dummy_unweighted.sh
bash analysis/s12-GRDC_dummy_weighted.sh
```

Each script has editable USER SETTINGS, DIRECTORY SETTINGS and RUN sections and
can be invoked by absolute path from another working directory. `s` denotes a
small-sample workflow; numbers identify steps within each module, and the suffix
identifies the operation. Numbers alone do not define the cross-module order. `t` denotes the implemented GRDC_2019 production wrappers.

**Artificial sample:** s00 reads original `raw_day/` without modifying it and
generates fixed-seed 1990 stepwise flows in `dummy_raw/`. s12 converts only those
verified dummy files to artificial-labeled standardized observations. Prepared
dummy/processed products allow sample users to skip s00/s12 respectively; ordinary
sample use does not require restricted originals. These GRDC-derived test values
and their metrics do not establish scientific model skill or redistribution clearance.

**Original station/source provenance:**
The authoritative selection has 100 IDs. In the inspected local copy 99 raw files
are available; station `2901200` has no raw file. Missing files are warned about
and skipped during parsing, while the requested station remains as all-NaN flow,
zero observation count and `qc_status=missing_raw_file`. No missing station's
discharge is invented. Other artificial series use 10-day constant blocks,
preserving the recorded target availability masks.
The station selection CSV was derived from the existing ID list and raw headers;
that missing station's source coordinates come from its allocation-table lat/lon,
with the metadata source recorded explicitly.

Defaults use `observation/sample_discharge/GRDC_dummy/`, Full/Kine/NoFLD experiments
in `sample_cmf_v430`, and 1990 daily evaluation. Kinematic is the comparison
baseline; Full and NoFLD are comparisons. The sample wrappers set
`OVERWRITE=true`: completed outputs for the current product are regenerated,
stale product text/matched files are removed, and unrelated products are kept.
Set `OVERWRITE=false` to refuse existing products. Old outputs are backed up only
after replacements have been fully written; ordinary publication failures restore
the previous product. Interrupted runs may need documented lock/backup recovery.

The former 20-station `GRDC_sample` layout is historical and is not present in
the current checkout; archived validation references do not identify current inputs.
See [Observation](observation/README.md), [Models](models/README.md),
[Matchup](matchup/README.md), [Metrics](metrics/README.md) and
[Analysis](analysis/README.md) for schemas, individual commands and caveats.

## Sample-data upload policy

Designated observation, Matchup, Metrics and Analysis `sample_*` directories are eligible
for Git tracking recursively under the owner's approved policy. Production
datasets, gridded model binaries/NetCDF, caches, locks and temporary outputs
remain ignored. GRDC_dummy `raw_day/` originals and newly generated `dummy_raw/`
are explicitly excluded. Artificial observations remain GRDC-derived; verify
redistribution permission before publishing these or any derived products;
retain source/provenance/reuse notices. A sample name is not a redistribution
license and does not authorize an automatic commit or push.

## Prepare CaMa-Flood model output

The standard GRDC_2019 long-period benchmark reads precomputed annual NetCDF outputs from the separately distributed `models/test_cmf_v430/` dataset. Place its three experiment directories there; CTL generation and binary conversion are unnecessary. The dataset is available on Dropbox; the download link and password are in [MANUAL.md Chapter 3](MANUAL.md#section-3). See [Models](models/README.md) for the input contract. The existing `models/scripts/grads_to_netcdf.py` and `models/t01-generate_ctl.sh` / `models/t02-convert_grads_to_netcdf.sh` remain optional utilities for GrADS binaries; the corresponding sample utilities are `s01-generate_ctl.sh` and `s02-convert_grads_to_netcdf.sh` under `models/`. Conversion requires a CTL matching binary input. These utilities do not perform gauge allocation or benchmark evaluation.

## Extract simulated discharge at GRDC stations

`matchup/s11-GRDC_dummy_extract.sh` extracts simulated discharge at selected stations
using existing gauge allocations. Model grids and extracted data have parallel
paths: `models/<DATASET>/<EXPERIMENT>/` and `matchup/<DATASET>/<EXPERIMENT>/`.
Defaults use `sample_cmf_v430`; edit `MODEL_OUTPUT_ROOT` and
`MATCHUP_OUTPUT_ROOT` for other locations. The default `OBS_PRODUCT="GRDC_dummy"`
produces `GRDC_dummy_discharge.nc` and `GRDC_dummy_station_summary.csv`.
`GRDC_dummy/<STATION_ID>.txt` is optional (`WRITE_STATION_TEXT=false` by default).
Multiple products coexist; `OVERWRITE=true`
replaces only this product after successful staging.
The wrapper accepts standardized NetCDF and CTL-described GrADS binary, with
multiple experiments and years, preserving model timestamps
and two-cell summation. Matchup performs spatial extraction only: temporal
observation/simulation matching, pair selection and metrics are downstream work.
The 42 historical sample files were migrated byte-for-byte into the new layout,
retaining their original internal provenance. See [matchup/README.md](matchup/README.md)
for settings, safe reruns and historical metadata details.

## Calculate daily discharge metrics

`metrics/s11-GRDC_dummy_daily.sh` joins standardized observations and extracted model
series by exact station ID and physical daily date. Edit the visible dataset,
experiment/product, inclusive date period and input/output roots, then run:

```bash
bash metrics/s11-GRDC_dummy_daily.sh
bash metrics/s12-GRDC_dummy_improvement.sh
bash metrics/s13-GRDC_dummy_hydrograph.sh
```

The default evaluates 1990 for `glb_15min_full`, `glb_15min_kine` and
`glb_15min_nofld`, writing
`metrics/sample_cmf_v430/<EXPERIMENT>/GRDC_dummy_daily_metrics.csv` and `.nc`.
All observation stations remain present, including stations without model
extraction. Fourteen legacy metrics use jointly valid discharge pairs, retain
valid zeros, and report undefined results as NaN. `cama-end` model endpoints
are mapped to the preceding daily date. Unconfirmed clock/timezone differences
strictly under 24 hours are tolerated within each daily date label; `ctl` or
absent timing details use source date labels with a recorded assumption. No
extra full-day shift is guessed. Optional matched-series export is OFF by default.
Metrics `sample_*` outputs are trackable; production datasets and caches remain
ignored by Git. See [metrics/README.md](metrics/README.md) for
formulas, missing rates, input requirements and safe reruns. Observation
availability selection and aggregated comparisons are implemented downstream in
[Analysis](analysis/README.md). Hydrograph/global-map visualization is implemented
in Metrics; these plots do not certify a scientifically robust model ranking.

## Benchmark workflow (legacy; not yet fully modernized)

The benchmark compares model results with Q (GRDC), WSE (e.g., HydroWeb), and WSA (e.g., GIEMS) observations. The legacy version described in `docs/references/` used scripts in `gosh/` and `src/` for preprocessing, model/observation reformatting, station selection, statistics, visualization, and summaries. The published framework describes progressively aggregated output levels: L1 time-series evaluation, L2 performance metrics, and L3 model comparison.

**Important:** Successful GRDC conversion is **not** confirmation that the entire benchmark workflow has been validated on macOS. Daily discharge readers, existing-allocation extraction and diagnostic maps are implemented. New gauge allocation, other observation variables and complete end-to-end comparison against the original benchmark still require separate work. Historical checks and their limits are recorded in [development status](docs/development_status.md).

## Observation data principles

- Convert **each product separately** to a common NetCDF time series and station-metadata CSV.
- Do not include model-grid indices or gauge-allocation information in the observation products.
- Keep original zero-flow values and observation dates; do not silently delete questionable values.
- Apply study-specific filters (catchment size, observation count, overlap period) later, during evaluation.
- Retain product version, source, processing settings, and reuse conditions.
- Do not redistribute GRDC raw or derived records without permission; synthetic examples can be used in public tests.

## Development status / next steps

| Component | Status |
| --- | --- |
| GRDC daily ASCII conversion | Implemented; user-confirmed running |
| Standard daily NetCDF + stations CSV | Initial v0.1 specification and implementation |
| GRDC_dummy sample | s00 generates artificial 1990 10-day-block discharge separately from original records; 100 requested stations; the former GRDC_sample is historical |
| LamaH / CAMELS converters | Planned |
| Irregular-observation (satellite) NetCDF profile | Specified conceptually; not implemented |
| Cross-product duplicate-station matching | Planned |
| CaMa-Flood daily GrADS to NetCDF4 | Implemented with synthetic conversion and portability tests |
| Matchup: simulated discharge at GRDC gauges | Implemented for NetCDF/direct GrADS and long-period streaming; focused synthetic/actual-data equivalence checks are recorded in development status |
| Daily discharge temporal alignment and 14 per-station metrics | Implemented; all observation stations retained, optional matched-series export |
| IMI and diagnostic PDFs | Implemented: one baseline/multiple comparisons, hydrographs and global maps |
| Analysis station selection and summaries | Implemented: unweighted and area-class-balanced Score Tables/CDFs, scatter and area-grouped diagnostics |
| Production configuration | Implemented: shared profile, stage-local overrides and successful-run settings manifests |
| Portable end-to-end Q/WSE/WSA benchmarking | Daily Q workflows implemented; complete production validation and WSE/WSA integration remain open |

## Reference

Zhou, X. et al. (2025), *Benchmark framework for global river models*, *Journal of Advances in Modeling Earth Systems*, https://doi.org/10.1029/2024MS004379.

Daily Metrics supports a baseline and multiple comparisons through s12 Improvement Index, followed by s13 hydrograph PDFs and s14 global maps. See [Metrics](metrics/README.md) for transformation profiles, unsupported dimensional errors and saved-result compatibility; see [Analysis](analysis/README.md) for observation-based selection, station populations and unweighted/area-class-balanced aggregation. Historical validation results are recorded in [development status](docs/development_status.md); no workflows were rerun for this overview documentation review.

## Independent geographical resources

CaMa-Flood model grids and allocation tables live under
`map/cama-flood/<MODEL_MAP>/`; benchmark backgrounds live under
`map/visualization/<VIS_MAP>/`. The distributed samples are `glb_15min` and
`cama_glb_15min`. Configure `MODEL_MAP_DIR` and `VIS_MAP_DIR` independently;
model extraction uses the former and Metrics/Analysis maps use the latter.
Observation availability maps use Cartopy/Natural Earth. The validated sample
sub-basin mask is included, so regeneration is optional. Exact-file Git
allowlists distribute only the approved map resources; new datasets and user
files stay ignored. See [Map resources](map/README.md) and
[Settings](settings/README.md). The former `map/glb_15min/` path is historical;
current resources are in the two directories above.
