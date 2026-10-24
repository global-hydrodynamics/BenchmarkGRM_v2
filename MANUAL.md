# Provisional User Manual — Under Development (October 2026)

Benchmark_v2 is under development. This document is a provisional manual for using the current implementation, rather than a finalized technical specification. The Japanese version is reviewed chapter by chapter and updated to reflect actual execution results.

**Scope of the current review:** Chapter 1 is based on cross-checking source code, shell scripts, settings, and documentation. No processing was run when that chapter was written. The procedures and results in Chapters 2 and 3 will be finalized through subsequent execution checks.

## Contents

- [Chapter 1: Overview](#section-1)
- [Chapter 2: Quick Start — A One-Year Sample](#section-2)
- [Chapter 3: Long-Term Test — Approximately 30 Years of Evaluation](#section-3)
- [Chapter 4: Development Notes and Future Directions](#section-4)

<a id="section-1"></a>

## Chapter 1: Overview

### Documentation structure and AI-assisted development

This document (`MANUAL.md`) is a tutorial for understanding the workflow, preparing the required inputs, and running the processing steps. Each module's `README.md` provides details such as technical input/output specifications, settings, algorithms, and limitations. Use this manual for operating procedures and the individual READMEs for detailed specifications.

AI coding agents can consult these documents together with source code and settings throughout the repository to help investigate errors, adjust settings, and extend functionality. When asking questions or requesting changes, specify the processing step, settings in use, and error messages so that they can be checked against the relevant implementation.

AI suggestions may be incorrect. Before applying changes, review the code and run checks appropriate to the affected components to assess impacts on inputs, outputs, scientific definitions, and numerical results.

### 1.1 Purpose and current scope

Benchmark_v2 is a framework for comparing global river model simulations with observations and evaluating performance and improvements across model experiments. Based on Zhou et al. (2025), *Benchmark framework for global river models*, JAMES ([paper](https://doi.org/10.1029/2024MS004379)), it separates observation and model data preparation, station-level comparison, metric calculation, aggregation, and visualization into successive stages.

The current evaluation targets **GRDC daily discharge Q and simulated CaMa-Flood discharge**. Implemented features include comparison by date and observation station, 14 station-level metrics, the Improvement Index (IMI), hydrographs, station selection, analysis plots, and summary tables. Integrated evaluation of water surface elevation (WSE), water surface area (WSA), and other observation products is planned for future extensions.

Distinguish implemented functionality from functionality verified with arbitrary datasets. The complete workflow, including long-term and production data processing, must be checked using the intended inputs and settings. The one-year sample demonstrates functionality and connections between processing stages; it does not establish stable model rankings.

### 1.2 Workflow and the five modules

After preparing observations and model outputs separately, extract model discharge at observation stations and align dates for evaluation. Use the calculated metrics and IMI to select evaluation stations, create comparison plots, and aggregate results.

```mermaid
flowchart TD
    O["Observation: Prepare observations"] -->|Station information| U["Matchup: Extract model discharge at stations"]
    M["Models: Prepare model outputs"] -->|Gridded data| U
    O -->|Observed discharge| T["Metrics: Date alignment, metrics, IMI"]
    U -->|Station-level model discharge| T
    T -->|Saved metrics and IMI| A["Analysis: Station selection, comparison, aggregation"]
```

| Module | Role | Main outputs |
| --- | --- | --- |
| Observation (`observation/`) | Create station lists, convert original GRDC data to a common format, and produce diagnostic plots of observation periods and discharge. | `discharge.nc`, `stations.csv`, `metadata.yaml`, station lists, observation diagnostic plots |
| Models (`models/`) | Prepare CTL files for using CaMa-Flood outputs and, if needed, convert GrADS binaries to annual NetCDF files. Users run model simulations separately. | CTL files, annual gridded NetCDF files |
| Matchup (`matchup/`) | Use existing observation-station-to-grid allocations to extract station-level simulated discharge from the model grid. | `<OBS_PRODUCT>_discharge.nc`, station-level text files, station summary CSV |
| Metrics (`metrics/`) | Match observations and simulations by station ID and date, calculate station-level metrics and IMI relative to a baseline experiment, and create hydrographs and global metric maps. | Metric and IMI CSV/NetCDF files, PDFs |
| Analysis (`analysis/`) | Use saved results for station selection based on observation availability, comparison between experiments, aggregation, and visualization. | Station selection tables, score tables, CDFs, scatter plots, catchment-area diagnostics, summary CSV/JSON files |

Matchup uses map information and existing grid allocation tables in `map/`. Creating a new allocation table is outside this extraction procedure. **Conversion to gridded NetCDF is optional**: Matchup also supports direct extraction from GrADS binaries with corresponding CTL files.

Observation conversion does not exclude observations based on station missing-data fractions or model performance. Metrics retains stations while recording missing values and undefined metrics; Analysis then defines the evaluation subset for the intended use. The default observation selection in Analysis requires a missing-data fraction of at most 20%. Both unweighted analysis and weighted analysis that balances contributions across catchment-area classes are available. Interpret each aggregate after checking the included stations and counts.

### 1.3 Basic directory structure

```text
Benchmark_v2/
├── MANUAL.md       # This manual
├── observation/    # Station lists and observation time series
├── map/            # Maps, grid allocations, and sub-basin information
├── models/         # Gridded model data and format conversion
├── matchup/        # Model time series at observation stations
├── metrics/        # Station-level metrics, IMI, and diagnostic plots
├── analysis/       # Station selection, comparison, and aggregation
├── settings/       # Shared production settings and product profiles
├── docs/           # Development status and reference materials
├── legacy/         # Earlier versions and upstream reference code
└── tests/          # Automated validation code
```

Processing code is in each module's `scripts/` directory, and execution settings are in shell scripts directly under the module directory. Store gridded model data in `models/` and extracted station-level data in `matchup/`. Specify the observation product with `OBS_PRODUCT`, the collection of model data with `DATASET`, and individual simulations by experiment name.

Place observation samples in `observation/sample_discharge/` and production GRDC data in `observation/discharge/GRDC_2019/`. This manual uses **`GRDC_dummy`, a 100-station sample for checking operation with artificial discharge derived from GRDC observations**. Original records remain unchanged in `raw_day/`, and artificial data are generated separately in `dummy_raw/`. Conversion does not remove redistribution restrictions. Metrics derived from artificial discharge are for operational checks and do not represent model performance against real observations.

Even in the sample, stations without source files are retained as missing. Conversion does not interpolate or generate missing discharge. Replacing values with synthetic data is a separate preparation step outside the conversion process.

The GitHub code alone may not provide every required input. Prepare gridded model binaries/NetCDF files and production observations locally.

### 1.4 Sample processing and long-term/production processing

| Item | Sample processing | Long-term/production processing |
| --- | --- | --- |
| Script prefix | `s*.sh` | `t*.sh` |
| Observation product | `GRDC_dummy` | `GRDC_2019` |
| Main model dataset names | `sample_cmf_v430` (NetCDF), `sample_cmf_v430_bin` (GrADS) | `test_cmf_v430` (NetCDF) |
| Current default evaluation period | One year: 1990 | 31 years: 1990–2020, inclusive |
| Main configuration method | Edit each script's `USER SETTINGS` directly | `settings/common.sh`, `settings/test_cmf-GRDC.sh`, and script-specific settings |

`settings/test_cmf-GRDC.sh` configures production experiments combining CaMa-Flood and GRDC. The internal profile name is `test_cmf-GRDC`; the observation product name `GRDC_2019` and existing `t*.sh` filenames remain unchanged.

The default baseline experiment is `glb_15min_kine`, with `glb_15min_full` and `glb_15min_nofld` as comparisons. Keep the roles of baseline and comparison experiments consistent throughout the workflow because they affect the interpretation of improvements and relative comparisons.

Script numbers identify steps within each module. Scripts with the same number can perform different tasks, so numbers alone do not determine the overall execution order. For example, observation conversion uses `observation/s12-GRDC_dummy_convert.sh`, whereas daily discharge metrics use `metrics/s11-GRDC_dummy_daily.sh`. Chapters 2 and 3 give the specific commands and sequence.

Distinguish date labels on original model records from evaluation dates in Metrics and Analysis. Their relationship depends on the input time convention; specifying the same date strings does not guarantee correct date alignment. See the [settings guide](settings/README.md) for detailed configuration and date semantics.

### 1.5 Detailed specifications and verification status

This manual explains the purpose and operation of the workflow. See the [Observation](observation/README.md), [Models](models/README.md), [Matchup](matchup/README.md), [Metrics](metrics/README.md), and [Analysis](analysis/README.md) guides for input/output formats and limitations. Historical validation results and unresolved issues are recorded in the [development status](docs/development_status.md). When preparing each chapter, the relevant READMEs are also checked against the implementation and updated. This manual is maintained as a concise user guide, while module READMEs provide detailed technical documentation in English. Distinguish historical configuration examples and validation records from current defaults; procedures are finalized through execution checks for each chapter.

<a id="section-2"></a>

## Chapter 2: Quick Start — A One-Year Sample

Use `GRDC_dummy` for 1990 and three CaMa-Flood experiments to work through observation preparation through result aggregation. **To understand the workflow, review the processing steps in the order below.** s00 prepares the sample for distribution. Most users can use the supplied artificial data and continue from the next required step.

The evaluated experiments are `glb_15min_kine` (baseline KINE), `glb_15min_full` (FULL), and `glb_15min_nofld` (NOFLD). Unless stated otherwise, review `USER SETTINGS` at the beginning of each script and run commands from the repository root.

| Order | Shell script | Purpose | Main outputs | Can be skipped with supplied data? |
| --- | --- | --- | --- | --- |
| 2.0 | `s00-python_setup.sh` | Prepare Python packages | Runtime environment | Yes, if a suitable environment exists |
| 2.1⓪ | `observation/s00-GRDC_dummy_generate.sh` | Generate artificial discharge from authorized originals | `dummy_raw/` | Yes, if matching dummy/processed data are supplied |
| 2.1① | `observation/s11-GRDC_dummy_station_list.sh` | Create a station list from the catalogue | `Station_List.csv` | Yes: the list is supplied |
| 2.1② | `observation/s12-GRDC_dummy_convert.sh` | Convert observations to the common format | Three files in `processed/` | Yes: processed observations are supplied |
| 2.1③ | `observation/s13-GRDC_dummy_show_map.sh` | Show observation distribution and availability | Diagnostic PNG and CSV | Yes: diagnostic plots are supplied |
| 2.2 | `map/s11-subbasin_map.sh` | Create sub-basins for visualization | `subbasin.bin`, map PNGs | Yes: required maps are supplied |
| 2.3① | `models/s01-generate_ctl.sh` | Prepare GrADS descriptor files | Variable-specific CTLs | Yes: CTLs are supplied |
| 2.3② | `models/s02-convert_grads_to_netcdf.sh` | Convert model binaries to NetCDF | Annual gridded NetCDF files | Yes, when using supplied Matchup outputs or direct GrADS extraction |
| 2.4 | `matchup/s11-GRDC_dummy_extract.sh` | Extract model discharge at observation stations | Station-level NetCDF and summary CSV | Yes: extracted data are supplied |
| 2.5① | `metrics/s11-GRDC_dummy_daily.sh` | Calculate station-level metrics | Metrics CSV and NetCDF | Run after preparing inputs |
| 2.5② | `metrics/s12-GRDC_dummy_improvement.sh` | Calculate IMI relative to KINE | Comparison CSV and NetCDF | Run after Metrics |
| 2.5③ | `metrics/s13-GRDC_dummy_hydrograph.sh` | Compare time series | Hydrograph PDFs | Yes, when viewing saved PDFs |
| 2.5④ | `metrics/s14-GRDC_dummy_map.sh` | Show geographic performance patterns | Global PDF and JSON | Yes, when viewing saved PDFs |
| 2.6① | `analysis/s11-GRDC_dummy_unweighted.sh` | Select stations and aggregate without weights | Selection table, score tables, diagnostic PDFs | Yes, when viewing saved results |
| 2.6② | `analysis/s12-GRDC_dummy_weighted.sh` | Aggregate with balanced area-class contributions | Weighted mean/median tables and CDF | Yes, when viewing saved results |

GitHub includes observation inputs, processed observations, model maps, visualization maps, grid allocation tables, and **precomputed Matchup outputs for all three experiments**. Original gridded model outputs are too large to include and must be downloaded separately. With the supplied Matchup outputs, you can skip obtaining, preparing, and extracting model outputs and proceed to Metrics in Section 2.5.

**Take care with overwriting when rerunning scripts.** Many sample scripts default to `OVERWRITE=true`, replacing supplied processing results, CTLs, and sub-basin files. Back up products you want to retain, or set the corresponding script to `OVERWRITE=false` and skip rerunning it. NetCDF conversion stops if output files already exist; use those outputs if conversion has already been completed.

### 2.0 Preparing the Python environment

Use Python 3.10 or later. For initial setup, a dedicated Conda environment (for example, with Miniforge) is recommended.

```bash
conda create -n benchmark python=3.11
conda activate benchmark
bash s00-python_setup.sh
```

The default benchmark map display also requires PROJ, and merging hydrograph PDFs requires Poppler. To install them with Conda, run:

```bash
conda install -c conda-forge proj poppler
```

Setup is only needed once. Subsequently, activate the environment before processing:

```bash
conda activate benchmark
```

If your current environment already contains the required packages and executables, you can skip creating a new environment and reinstalling them.

### 2.1 Preparing observations (Observation)

`GRDC_dummy` is dummy data derived from GRDC observations for checking operation. Distinguish it from the real observations in `GRDC_2019` used in Chapter 3. The sample covers one year, 1990, and cannot be used for scientific evaluation of model performance.

Directories within `observation/sample_discharge/GRDC_dummy/` have the following roles:

- `raw_day/`: Original GRDC observations. These originals are not intended for public distribution.
- `dummy_raw/`: Artificial daily discharge generated by s00.
- `processed/`: Data for subsequent processing, created by standardizing artificial daily discharge with s12.

#### Generating artificial discharge (only when rebuilding from originals)

Run the following only when rebuilding the distribution sample from original records, after confirming authorization to use them. This step is not required for most users.

```bash
bash observation/s00-GRDC_dummy_generate.sh
```

The originals in `raw_day/` remain unchanged, and artificial discharge for 1990 is generated in `dummy_raw/`. Discharge is held constant in 10-day blocks except on missing days; original gaps are not filled. Generation conditions can introduce additional missing values; see the [Observation README](observation/README.md) for details. Processing does not automatically authorize redistribution.

If generated `dummy_raw/` or matching `processed/` data are supplied, you can continue the tutorial without accessing the originals. When using `processed/`, skip s00 and s12. If neither is supplied, obtain a sample whose conditions of use have been confirmed.

#### Creating the station list

Review the step that creates a station list from the source catalogue:

```bash
bash observation/s11-GRDC_dummy_station_list.sh
```

This writes `Station_List.csv` and `Station_List_metadata.json` to `observation/sample_discharge/GRDC_dummy/`. The input catalogue and station list are already supplied, so this step can be skipped.

**Running s11 does not automatically change the input to s12.** For the sample, retain s12's default `stations_selected.csv` (100 stations). Switching to the full station list from s11 changes the sample's target stations.

#### Converting observations

Convert artificial discharge in `dummy_raw/` to the common format used downstream. s12 checks the generation summary and hashes produced by s00 and never reads the original `raw_day/` directly.

```bash
bash observation/s12-GRDC_dummy_convert.sh
```

The three main outputs are:

```text
observation/sample_discharge/GRDC_dummy/processed/
├── discharge.nc
├── stations.csv
└── metadata.yaml
```

Subsequent processing uses this `stations.csv` as the reference for observation station information. Skip s12 if the three matching artificial-data files are supplied. Check the NetCDF attribute `data_origin="artificial_test"` and the generation summary, and avoid mixing these data with results based on earlier real observations.

#### Observation diagnostic plots

Check station distribution, observation availability, and mean discharge on maps:

```bash
bash observation/s13-GRDC_dummy_show_map.sh
```

Outputs are `figures/grdc_station_maps_1990_1990.png` and `grdc_station_maps_1990_1990_statistics.csv` within the same product directory. These diagnose the artificial data for 1990. Skip redrawing if you are reviewing matching saved plots.

The background uses Cartopy/Natural Earth, without CaMa-Flood maps. Geographic data may be downloaded and cached on first use.

![GRDC_dummy observation diagnostics](observation/sample_discharge/GRDC_dummy/figures/grdc_station_maps_1990_1990.png)

*Figure 2.1. Example diagnostics for artificial discharge in 1990. From the upper left: available years, first valid year, last valid year, and mean discharge. Red crosses mark stations with undefined diagnostic values.*

See the [Observation README](observation/README.md) for details.

### 2.2 Preparing map data (Map)

Model maps and visualization maps are used separately. Both are supplied with the sample.

| Map | Default location | Purpose |
| --- | --- | --- |
| Model (`MODEL_MAP_DIR`) | `map/cama-flood/glb_15min/` | Grid definitions and observation station allocation for Matchup |
| Visualization (`VIS_MAP_DIR`) | `map/visualization/cama_glb_15min/` | Background maps for Metrics and Analysis |

To review the procedure for creating visualization sub-basins, run:

```bash
bash map/s11-subbasin_map.sh
```

The main outputs are `subbasin.bin` in the visualization map directory, plus `figure/subbasin_outlet_area.png` and `figure/subbasin_ids.png`. Required background sub-basins are already supplied, so regeneration can be skipped. If you run it, check the settings that overwrite existing files such as `subbasin.bin`.

CaMa-Flood observation-station-to-grid allocation tables are created externally using tools such as AllocRiverGauge. This procedure uses the supplied `map/cama-flood/glb_15min/GRDC_alloc.txt` and does not create a new allocation table.

See the [Map README](map/README.md) for details.

### 2.3 Preparing model outputs (Models)

To run every step, obtain the one-year GrADS model outputs, which are not included on GitHub.

- [Sample data distribution (Dropbox)](https://www.dropbox.com/scl/fo/0ddm1b3sn9wi9z9a1zrsm/ABmsnldd8sUTNDWE7Ozb5Gk?rlkey=zxztlqrws3iiz8bpxnnx5d33c&st=kbya116z&dl=0)
- Password: `bench_v2`

After unpacking, place the three experiment directories as follows:

```text
models/sample_cmf_v430_bin/
├── glb_15min_full/
│   ├── outflw1990.bin
│   └── sfcelv1990.bin
├── glb_15min_kine/       # Same filenames
└── glb_15min_nofld/      # Same filenames
```

Check the target year and file placement after downloading. **If you use the supplied Matchup outputs, skip both the download and all processing in this section.**

#### Preparing CTLs

Create GrADS CTLs describing how to read the binaries:

```bash
bash models/s01-generate_ctl.sh
```

This writes `outflw.ctl` and `sfcelv.ctl` for each experiment. The default target year is 1990. Matching CTLs are already supplied, so regeneration can be skipped if you use the existing descriptors.

#### Converting to NetCDF

Next, convert to the annual NetCDF format read by Matchup's default configuration:

```bash
bash models/s02-convert_grads_to_netcdf.sh
```

Inputs are in `models/sample_cmf_v430_bin/`; outputs are `models/sample_cmf_v430/<experiment>/o_outflw1990.nc` and `o_sfcelv1990.nc`. Check completion and output files for all three experiments. These gridded NetCDF files are also excluded from GitHub. Skip this step if conversion is complete or if Matchup will read GrADS directly.

#### Matching the Matchup settings

Normally, convert to NetCDF as above and use Matchup's defaults. Only when reading GrADS directly, change the settings at the beginning of `matchup/s11-GRDC_dummy_extract.sh` as shown below.

| Matchup setting | Default NetCDF workflow | Direct extraction from GrADS |
| --- | --- | --- |
| `MODEL_FORMAT` | `"netcdf"` | `"grads"` |
| `DATASET` | `"sample_cmf_v430"` | Keep `"sample_cmf_v430"` |
| `MODEL_OUTPUT_ROOT` | `""` (resolves to `models/sample_cmf_v430`) | Explicitly set `"models/sample_cmf_v430_bin"` |
| `YEARS` | `(1990)` | `(1990)` |

For GrADS, retain `CTL_FILE="outflw.ctl"` and `TIME_CONVENTION="cama-end"`. Only the input location changes; `DATASET` and the Matchup output location remain the same, allowing the default downstream Metrics and Analysis paths to be used. Convert NetCDF using the default `cama-end` convention as well; do not add manual time corrections.

See the [Models README](models/README.md) for format and time-convention details.

### 2.4 Extracting model discharge at stations (Matchup)

Use standardized station information and the supplied grid allocation table to extract model discharge at observation stations. Check the input format and location selected in Section 2.3, then run:

```bash
bash matchup/s11-GRDC_dummy_extract.sh
```

The main outputs are the following two files for each of the three experiments:

```text
matchup/sample_cmf_v430/<experiment>/
├── GRDC_dummy_discharge.nc
└── GRDC_dummy_station_summary.csv
```

**Matchup outputs for all three experiments are included on GitHub.** To use them, skip downloading model outputs, Section 2.3, and execution of this section, then proceed to Section 2.5. To learn the complete workflow, running Matchup after model preparation is recommended.

After execution, check completion messages for all three experiments and `matchup_status` in the summaries. An `extracted` status does not guarantee valid days for comparison with observations. Date alignment and evaluation are performed by Metrics. See the [Matchup README](matchup/README.md) for details.

### 2.5 Metrics: Evaluating daily discharge accuracy

The figures and scores in this section are example outputs using artificial observations, `GRDC_dummy`. Use them to check operation and output formats, not to judge scientific model performance. The model discharge itself has not been modified.

Using supplied or regenerated observations and Matchup outputs, run the following four steps in order. Defaults are the 1990 evaluation period, KINE as baseline, and FULL/NOFLD as comparisons. If you change inputs, also align the product names, experiment names, and evaluation periods in each script.

#### Calculating station-level metrics

```bash
bash metrics/s11-GRDC_dummy_daily.sh
```

Observations and model discharge are matched by station ID and date to calculate NSE, KGE, Bias, RMSE, and other metrics. For each experiment, `GRDC_dummy_daily_metrics.csv` and `.nc` are written to `metrics/sample_cmf_v430/<experiment>/`.

#### Calculating the Improvement Index

```bash
bash metrics/s12-GRDC_dummy_improvement.sh
```

Using saved metrics, calculate IMI for FULL and NOFLD relative to KINE. Outputs in `metrics/sample_cmf_v430/comparison/GRDC_dummy_daily/` are `glb_15min_full_vs_glb_15min_kine.csv` and `.nc`, and the corresponding `glb_15min_nofld_vs_glb_15min_kine.csv` and `.nc`.

Positive IMI indicates improvement; negative IMI indicates deterioration. Undefined values are NaN. IMI for raw Bias and RMSE is unsupported. Also check the number of valid comparison days across experiments.

#### Hydrographs

```bash
bash metrics/s13-GRDC_dummy_hydrograph.sh
```

Display observed/model time series and saved evaluation values for each station. PDFs grouped by area class are written to `metrics/sample_cmf_v430/hydrograph/detail/` and `overview/`; exact PDF filenames are recorded in `*_hydrograph_pdf_index.csv` within the same `hydrograph/` directory.

![Example hydrographs for six stations in 1990](docs/figures/metrics_dummy_hydrograph.png)

*Figure 2.5-1. Discharge comparisons at six stations in 1990. The observation line is artificial discharge from `GRDC_dummy`; blue represents KINE, red FULL, and green NOFLD. Stepwise dummy discharge deliberately holds values constant in 10-day blocks and does not represent real daily variations. B, C1, and C2 in the figure abbreviate the respective experiments.*

#### Geographic performance maps

```bash
bash metrics/s14-GRDC_dummy_map.sh
```

Using saved metrics/IMI and the visualization maps from Section 2.2, create `metrics/sample_cmf_v430/figure/GRDC_dummy_daily_global_metrics.pdf` and a `.json` file with the same stem. Metrics and IMI are not recalculated.

![Example geographic distributions of KGE and IMI relative to KINE](docs/figures/metrics_dummy_kge_map.png)

*Figure 2.5-2. KGE and IMI relative to KINE for 1990. Higher KGE is better; for IMI, blue indicates improvement and red deterioration. Also check the number of displayed stations and the legend in each panel.*

To regenerate calculations, run s11 followed by s12; to visualize them, then run s13 and s14. Skip steps for which you use matching saved results/PDFs. Check the period, `n_valid_pairs`, and `status` in the CSVs, and experiment names, station counts, and missing-data indications in the PDFs. Evaluation may not be possible at every station. See the [Metrics README](metrics/README.md) for details.

### 2.6 Analysis: Aggregating and comparing benchmark results

The score tables, CDFs, and catchment-area diagnostics below also illustrate operational checks and output formats using artificial observations, `GRDC_dummy`. Their values and rankings cannot be used to assess actual model performance.

#### Unweighted analysis

```bash
bash analysis/s11-GRDC_dummy_unweighted.sh
```

Select stations by observation availability and create performance tables, CDFs, scatter plots, and area-class diagnostics treating each station equally. The unweighted performance table reports the **median** of station-level values. The default selection requires an observation missing-data fraction of at most 20%; `MIN_VALID_YEARS=2.0` belongs to a different mode and is not applied to the one-year sample.

The output directory is `analysis/sample_cmf_v430/GRDC_dummy_daily/`. Selection is saved in `station_selection.csv` and `station_selection_summary.json`. Other outputs include `score_table_summary_unweighted.csv`, `figure/score_table_performance_summary_unweighted.pdf`, and `figure/metrics_cdf_unweighted.pdf`.

![Example unweighted performance summary](docs/figures/analysis_dummy_unweighted.png)

*Figure 2.6-1. Unweighted station medians. The left side shows performance for each experiment; the right side shows comparisons relative to KINE. Also check `n` in each cell.*

#### Weighted analysis balancing area-class contributions

```bash
bash analysis/s12-GRDC_dummy_weighted.sh
```

**When regenerating results, run this after unweighted s11.** It reuses the station selection saved by s11. `WEIGHT_MODE="area_class_balanced"` balances contributions across catchment-area classes, preventing classes with many stations from dominating the aggregate. Weights are not proportional to catchment area itself.

The default `WEIGHT_AGGREGATION="both"` calculates and saves both weighted means and weighted medians. Score tables are written to `score_table_area_class_balanced_mean.csv`, `score_table_area_class_balanced_median.csv`, and corresponding PDFs in `figure/`. The weighted median table is shown here. The CDF is saved to `figure/metrics_cdf_area_class_balanced.pdf`; weight diagnostics are saved to `area_class_weights.csv` and `area_class_weight_summary.csv`.

![Example performance distribution with balanced area-class contributions](docs/figures/analysis_dummy_weighted_cdf.png)

*Figure 2.6-2. Weighted CDF. The vertical axis is cumulative weight, showing the performance distribution with balanced area-class contributions.*

![Weighted median score table with balanced area-class contributions](docs/figures/analysis_dummy_weighted_median.png)

*Figure 2.6-3. Example weighted median score table for the one-year sample.*

Both analyses can be skipped when reviewing matching saved results and plots. After regenerating results, check selection-table counts, `n_stations` in each score table, weight diagnostics, and completion of all stages. Unknown catchment areas or missing metrics can cause weighted and unweighted station counts to differ.

#### Performance comparison by catchment area

The `figure/metrics_by_area.pdf` generated by unweighted s11 compares experiment performance and saved IMI within each catchment-area class. This diagnostic treats stations equally within each class and is separate from weighted aggregation that balances contributions across area classes.

![Boxplots of performance and IMI by catchment-area class](docs/figures/analysis_dummy_area_boxplots.png)

*Figure 2.6-4. Performance distributions by catchment area. For each metric, the left side shows the original metric (absolute values for error metrics, as indicated), and the right side shows IMI relative to KINE. Boxes show the 25th–75th percentiles; lines inside boxes indicate medians. Note station counts per class and the presence of values outside the displayed range.*

#### Interpreting results

First compare the original metrics for KINE, FULL, and NOFLD. Higher NSE/KGE and errors closer to zero are better. Use CDFs to examine performance distributions and tails. Weighting changes contributions to the aggregate; it does not improve model discharge or station-level accuracy.

Score-table C2 and the IMI saved by Metrics use different conventions. Follow figure notes and legends for comparison columns instead of interpreting signs uniformly. The examples also show how unweighted and weighted aggregates can differ.

See the [Analysis README](analysis/README.md) for details. This completes the one-year sample workflow.


<a id="section-3"></a>

## Chapter 3: Long-Term Test — Approximately 30 Years of Evaluation

### 3.0 Overview of the long-term benchmark with real data

This chapter compares CaMa-Flood simulated discharge with real GRDC observations to examine how river routing and floodplain representation affect daily discharge performance. It moves from the software execution checks that are the main purpose of Chapter 2 to performance evaluation using real data.

The current example compares three experiments on the same `glb_15min` grid:

- `glb_15min_kine`: Kinematic-wave experiment, used as the comparison baseline (KINE).
- `glb_15min_full`: Configuration using local inertial flow dynamics (FULL). This does not mean a complete two-dimensional shallow-water model.
- `glb_15min_nofld`: Configuration without floodplain storage (NOFLD). Comparison with KINE examines the influence of floodplain storage.

The default evaluation period is **1 January 1990 through 31 December 2020 (31 years, inclusive)**. A long period permits assessment across a wider range of interannual variability and flow conditions than the one-year sample. However, biases in spatial observation coverage and valid periods remain. Duration alone does not guarantee robust results or the superiority of a particular configuration.

| Chapter 2: Sample | Chapter 3: Long-term evaluation with real data |
| --- | --- |
| One year: 1990 | 31 years: 1990–2020 |
| Uses artificial observations, `GRDC_dummy` | Users obtain and prepare real observations, `GRDC_2019` |
| Precomputed Matchup outputs are supplied | Prepare model outputs and run Matchup |
| Uses `s*.sh` | Uses `t*.sh` |
| Edit each script's `USER SETTINGS` | Use shared settings in `settings/` and stage-specific settings |

This chapter compares GRDC observations with CaMa-Flood model outputs. Production GRDC observations are not included because of licensing and redistribution restrictions. Obtain them separately through GRDC's official channels and manage them according to the applicable terms. Availability of the Chapter 2 sample does not mean production observations are available.

The CaMa-Flood NetCDF dataset `test_cmf_v430` for long-term evaluation is distributed separately through Dropbox and is not included on GitHub. See Section 3.4 for the download link and password. It is separate from the one-year sample in Chapter 2.

Before starting, prepare GRDC daily discharge and a station list for the target stations, annual NetCDF outputs for all three experiments, and model maps/grid allocation tables matching the simulation grid. Evaluate the prepared observations and extracted model discharge using consistent periods and experiment settings.

### 3.1 Shared test-experiment settings (settings/)

Processing proceeds through Observation → Models → Matchup → Metrics → Analysis. Production `t*.sh` scripts load shared settings to keep observation products, model experiments, periods, and input/output locations consistent across stages. Configuring these settings does not execute the complete workflow automatically.

#### 3.1.1 Roles of the settings files

Start by reviewing **`settings/test_cmf-GRDC.sh`**, which brings together the experiment settings. The current internal profile name is `test_cmf-GRDC`, distinct from the observation product name `GRDC_2019`.

| File | What users should review |
| --- | --- |
| `settings/common.sh` | Shared defaults for Python, model format, model/visualization maps, time convention, overwriting, parallelism, etc. |
| `settings/test_cmf-GRDC.sh` | Dataset, observation product, baseline/comparison experiments, evaluation period, model record period, and observation input names/locations |
| `settings/load.sh` | Settings loading, validation, and path construction; normally does not require editing |

`MAX_PARALLEL_JOBS` in `settings/common.sh` (default: 4) sets the overall ceiling for production parallel processing. Override it at invocation with `BENCHMARK_MAX_PARALLEL_JOBS`. If fewer year, experiment, or plotting jobs are available, or a stage has a lower limit, concurrency is automatically reduced accordingly. Sequential stages are not parallelized.

Edit the profile to change experiments; review `common.sh` when changing shared behavior. No compatibility alias exists for the old profile name, but existing entrypoint names such as `t11-GRDC_2019_extract.sh` remain unchanged.

#### 3.1.2 Current experiment configuration

The main parts of the current profile are:

```bash
DATASET="test_cmf_v430"
OBS_PRODUCT="GRDC_2019"

MODEL_MAP="glb_15min"
MODEL_FORMAT="netcdf"

BASELINE="glb_15min_kine"
COMPARISONS=("glb_15min_full" "glb_15min_nofld")

EVAL_START_DATE="1990-01-01"
EVAL_END_DATE="2020-12-31"

MODEL_RECORD_START_DATE="1990-01-01"
MODEL_RECORD_END_DATE="2020-12-31"
```

`DATASET` identifies a collection of model data and processing results; it is not an absolute path. By default, NetCDF model data are read from `models/test_cmf_v430/`, and output directories in `matchup/test_cmf_v430/`, `metrics/test_cmf_v430/`, and `analysis/test_cmf_v430/` use the same identifier. For an external disk, change the appropriate path setting rather than the identifier.

`OBS_PRODUCT` identifies the observation product. Combined with the current `OBSERVATION_ROOT="observation/discharge"`, it resolves to `observation/discharge/GRDC_2019/`. The profile also specifies the original observation subdirectory and station-list name; align these with the downloaded file layout.

`MODEL_MAP` specifies the model grid used for station extraction and must match the simulation grid. Figure backgrounds use the independent `VIS_MAP`, whose default in `common.sh` is `cama_glb_15min`. Do not interchange model and visualization maps.

`BASELINE` defines the scientific comparison reference, and `COMPARISONS` lists the experiments evaluated against it. Match these to experiment directory names and avoid unintentionally changing the baseline partway through evaluation.

**`EVAL_*` and `MODEL_RECORD_*` are separate settings.** The former specifies the physical dates of daily discharge being evaluated; the latter specifies record labels in the original model outputs. Their date semantics differ for inputs labeled by interval-end times. Even if the current values are identical, changing one does not automatically change the other.

#### 3.1.3 Applying settings to production scripts

The usual preparation sequence is:

1. Configure the experiment in `settings/test_cmf-GRDC.sh`.
2. Review format, time convention, runtime environment, and related settings in `settings/common.sh`.
3. Prepare input files matching the settings.
4. Run production `t*.sh` scripts in processing order.

For example, after preparing observations and model data, the following commands load settings automatically. You do not need to `source` the settings separately beforehand.

```bash
bash matchup/t11-GRDC_2019_extract.sh
bash metrics/t11-GRDC_2019_daily.sh
```

With the standard `MODEL_FORMAT="netcdf"`, Matchup reads annual NetCDF directly. CTL generation and binary conversion are unnecessary. To use GrADS binaries as an alternative input, select `MODEL_FORMAT="grads"`.

Settings precedence, from lowest to highest, is:

`common.sh → test_cmf-GRDC.sh → LOCAL OVERRIDES → BENCHMARK_*`

Script-specific display/output options remain in `LOCAL OVERRIDES`. Specifying the same setting at a later stage overrides the earlier value.

To temporarily extract only FULL without editing the profile, use:

```bash
BENCHMARK_RUN_EXPERIMENTS="glb_15min_full" \
bash matchup/t11-GRDC_2019_extract.sh
```

This narrows the processing targets for this invocation; the scientific baseline remains KINE.

#### 3.1.4 Preparing a new test

Choose the observation product, model dataset, baseline/comparison experiments, and evaluation period in that order, then check model format, model grid, and input directories. Standard shared defaults are `MODEL_FORMAT="netcdf"` and `TIME_CONVENTION="cama-end"`. For NetCDF, stored times are used as they are. Only when selecting GrADS binaries do you need a matching CTL and `CTL_FILE`.

Confirm that standardized observations (`discharge.nc` and `stations.csv`), model outputs for each experiment, and the corresponding model maps/allocation tables exist at the configured locations. Also review experiment names, periods, and resolved paths printed during execution. Script-level or invocation settings may override shared values.

Changing settings does not automatically regenerate saved Observation, Matchup, Metrics, or Analysis outputs. Rerun affected stages in order and avoid mixing results produced under previous conditions. If you do not want the default `OVERWRITE=true` to replace results, review output locations and overwrite settings before execution.

See the [settings guide](settings/README.md) for configuration details, supported path settings, invocation overrides, and settings records. This section covers shared configuration; the following sections explain data preparation and execution.


### 3.2 Preparing GRDC observations

This section converts previously obtained real GRDC daily discharge to the common format used downstream. The three production `t*.sh` scripts automatically load the shared settings from Section 3.1. Activate the Python environment and run the following commands from the repository root.

#### 3.2.1 Required observations

Production GRDC observations are not included in Benchmark_v2 because of usage and redistribution restrictions. Obtain them through GRDC's official channels and manage them according to the applicable terms. You need daily discharge files and a list of target stations. If you do not have a suitable list, also prepare the GRDC/MERIT station catalogue used to create one.

The input layout corresponding to defaults in `settings/test_cmf-GRDC.sh` is:

```text
observation/discharge/GRDC_2019/
├── GRDC_Day/
│   └── <station_id>_Q_Day.Cmd.txt   # Downloaded daily discharge for each station
├── Station_List.csv               # Existing suitable list or generated by t11
└── GRDC_MERIT_v400.xlsx           # Source catalogue if running t11
```

The product is `OBS_PRODUCT="GRDC_2019"`, with parent directory `OBSERVATION_ROOT="observation/discharge"`. Align `OBS_RAW_SUBDIR="GRDC_Day"`, `OBS_CATALOGUE_NAME="GRDC_MERIT_v400.xlsx"`, and `STATION_LIST_NAME="Station_List.csv"` with the downloaded file locations and names. `PRODUCT_VERSION="2019"` records the product version during conversion; it does not specify the evaluation period.

The source catalogue and input station list are separate from the converted `processed/stations.csv`. See the [Observation README](observation/README.md) for detailed input requirements.

#### 3.2.2 Preparing the station list

Run this when creating a target station list from the GRDC/MERIT station catalogue:

```bash
bash observation/t11-GRDC_2019_station_list.sh
```

By default, this reads the Excel catalogue above and writes `Station_List.csv` and `Station_List_metadata.json` to the same product directory. Skip this step if you already have a suitable station list.

**With production defaults, t12 reads this `Station_List.csv` directly.** If you customize only t11's output location, t12 will not follow automatically; also adjust `STATION_LIST_NAME` or `STATION_LIST` in t12. Check the output location in the completion message and confirm that the list contains the intended target stations.

#### 3.2.3 Converting GRDC observations

Run this after preparing daily discharge files and the station list. Conversion is required when starting from original GRDC files.

```bash
bash observation/t12-GRDC_2019_convert.sh
```

Default inputs are `GRDC_Day/` and `Station_List.csv`; outputs are the following three files:

```text
observation/discharge/GRDC_2019/processed/
├── discharge.nc
├── stations.csv
└── metadata.yaml
```

Conversion preserves the full source period instead of truncating it to the shared evaluation period. Check the logs for requested stations, stations read, and stations missing source files, and confirm all three outputs. Overwriting is enabled by default; review settings before execution if you need to retain existing products.

Downstream Matchup uses standardized `stations.csv` for station information. Metrics and Analysis read observed discharge or station information as required by each operation. Observation conversion itself does not extract model discharge or evaluate performance. Skip reconversion if standardized observations already exist for the same inputs and conditions.

#### 3.2.4 Visualizing and checking observations

```bash
bash observation/t13-GRDC_2019_show_map.sh
```

Using observed discharge and station information in `processed/`, create four maps: available observation years, first valid observation year, last valid observation year, and mean observed discharge. Backgrounds use Cartopy/Natural Earth; model maps are unnecessary.

Default outputs are `observation/discharge/GRDC_2019/figures/grdc_station_maps_1970_2020.png` and `grdc_station_maps_1970_2020_statistics.csv` in the same location. The plotting period is set by `START_YEAR=1970` and `END_YEAR=2020` in t13, independently of the shared evaluation period.

Before continuing, inspect station distribution, observation availability, and missing-data markers in the plots and statistics CSV. Visualization is recommended for checking inputs. Skip redrawing if you are reviewing saved plots for the same conditions.

![GRDC_2019 observation diagnostics](docs/figures/observation_test_station_maps.png)

*Figure 3.1. Station distribution, availability, and mean discharge for real observations, `GRDC_2019`. This production Observation diagnostic covers 1970–2020, which differs from the benchmark evaluation period of 1990–2020.*


### 3.3 Preparing map data

See Section 2.2 for the distinction between model and visualization maps.

#### Using the same CaMa-Flood map

When using the same CaMa-Flood map as the sample, `glb_15min`, you can reuse the supplied map data and station allocation table. However, confirm that the table includes your target observation stations.

#### Changing resolution or river network

If you change resolution or river network, prepare the corresponding CaMa-Flood model map. Matchup also requires an allocation table matching observation stations to model river cells.

#### Allocating GRDC observation stations to grid cells

For CaMa-Flood, **AllocRiverGauge** can allocate GRDC observation stations to the river network. Its output is usually `GRDC_alloc.txt`. Place it in the target model map directory or specify the file with `ALLOCATION_TABLE`.

Before using a newly created allocation table, confirm that Matchup can read its format. Allocations must be consistent with the target observation stations and the model grid actually used.

See the [AllocRiverGauge manual](legacy/AllocRiverGauge/doc/Manual.md) for allocation procedures and the [Map README](map/README.md) for map data requirements.

### 3.4 Preparing CaMa-Flood model outputs

Users normally prepare CaMa-Flood simulation outputs themselves. The Chapter 3 benchmark dataset, `test_cmf_v430`, is available separately from Dropbox in NetCDF format and is not included on GitHub.

- Download: [test_cmf_v430 (Dropbox)](https://www.dropbox.com/scl/fo/0ddm1b3sn9wi9z9a1zrsm/ABmsnldd8sUTNDWE7Ozb5Gk?rlkey=zxztlqrws3iiz8bpxnnx5d33c&st=r962zo9c&dl=0)
- Password: `bench_v2`

This benchmark uses `DATASET="test_cmf_v430"`, `MODEL_FORMAT="netcdf"`, `MODEL_MAP="glb_15min"`, and `OBS_PRODUCT="GRDC_2019"`. Experiments are the baseline `glb_15min_kine` and comparisons `glb_15min_full` and `glb_15min_nofld`.

Place the downloaded annual files under `models/test_cmf_v430/` as follows. Matchup reads each experiment's `o_outflwYYYY.nc` files.

```text
models/test_cmf_v430/
├── glb_15min_kine/
│   ├── o_outflw1990.nc
│   └── ...
├── glb_15min_full/
│   ├── o_outflw1990.nc
│   └── ...
└── glb_15min_nofld/
    ├── o_outflw1990.nc
    └── ...
```

For your own simulations, likewise provide formats, filenames, and locations supported by Matchup, or adjust the relevant settings. The distributed NetCDF data do not require CTL creation or conversion from GrADS. Once observations and other inputs are ready, proceed to Matchup.

The following steps apply only when starting from GrADS binaries. **Do not run them on the downloaded NetCDF data.**

```bash
bash models/t01-generate_ctl.sh
bash models/t02-convert_grads_to_netcdf.sh
```

See the [Models README](models/README.md) for conversion procedures.


### 3.5 Matchup: Extracting model discharge at observation stations

After preparing observations, maps, and model outputs, run Matchup. It uses the prepared station allocation table to extract model river discharge corresponding to GRDC observation stations.

```bash
bash matchup/t11-GRDC_2019_extract.sh
```

Settings load automatically from `settings/test_cmf-GRDC.sh`. The standard configuration reads annual NetCDF files in `models/test_cmf_v430/` and processes KINE (`glb_15min_kine`), FULL (`glb_15min_full`), and NOFLD (`glb_15min_nofld`). If preparation in Sections 3.1–3.4 is complete, additional settings are normally unnecessary.

Station-level extraction results are saved in `matchup/test_cmf_v430/<EXPERIMENT>/`. The main outputs are `GRDC_2019_discharge.nc` and `GRDC_2019_station_summary.csv`.

Matchup performs spatial discharge extraction. Comparison and evaluation against observations occur in the next stage, Metrics.

### 3.6 Metrics: Evaluating discharge simulation accuracy

Metrics evaluates accuracy using GRDC observations and the station-level model discharge produced by Matchup. Each script automatically loads settings from `settings/test_cmf-GRDC.sh`. Run them in the following order:

```bash
bash metrics/t11-GRDC_2019_daily.sh
bash metrics/t12-GRDC_2019_improvement.sh
bash metrics/t13-GRDC_2019_hydrograph.sh
bash metrics/t14-GRDC_2019_map.sh
```

| Script | Function |
| --- | --- |
| `t11-GRDC_2019_daily.sh` | Match daily discharge by station and date and calculate station-level metrics such as NSE, KGE, correlation, and Bias. |
| `t12-GRDC_2019_improvement.sh` | Calculate the Improvement Index (IMI) for FULL and NOFLD relative to KINE. |
| `t13-GRDC_2019_hydrograph.sh` | Create observed/simulated discharge hydrograph PDFs for overview and detail periods. |
| `t14-GRDC_2019_map.sh` | Map the spatial distributions of saved metrics and IMI globally. |

t11 and t12 calculate evaluation results; t13 and t14 visualize saved results. The main output root is `metrics/test_cmf_v430/`.

- t11: Save `GRDC_2019_daily_metrics.csv` and `GRDC_2019_daily_metrics.nc` in each experiment directory.
- t12: Save `<EXPERIMENT>_vs_glb_15min_kine.csv` and `.nc` for FULL and NOFLD in `comparison/GRDC_2019_daily/`.
- t13: Save PDFs in `hydrograph/detail/` and `hydrograph/overview/`. With the default area-class grouping, filenames include `GRDC_2019_hydrograph_lt1000km2.pdf`, `..._1000-10000km2.pdf`, `..._10000-100000km2.pdf`, `..._ge100000km2.pdf`, and `..._unknown.pdf`; overview files add `_overview`. When splitting one class into multiple PDFs, suffixes such as `_part01` follow the range name. The PDF index `GRDC_2019_hydrograph_pdf_index.csv` and period-selection file `GRDC_2019_hydrograph_period_selection.csv` are also written directly under `hydrograph/`.
- t14: Save `figure/GRDC_2019_daily_global_metrics.pdf` and a `.json` file containing settings and page information.

Hydrograph filenames start from the default `GRDC_2019_hydrograph.pdf`, adding area class, overview, and part identifiers. The following are production results for `test_cmf_v430` using real observations, `GRDC_2019`. Metrics cover 1990–2020; detailed hydrograph display periods vary by station.

![GRDC_2019 production benchmark hydrographs](docs/figures/metrics_test_hydrograph.png)

*Figure 3.2. Real observed discharge and KINE/FULL/NOFLD discharge. In row order from the upper left: ROCKY REACH DAM (4115204, 2017–2018), LABREA (3625340, 2008–2009), UBILEYNAYA (2998110, 2006–2007), PICHI MAHUIDA (3275750, 2012–2013), FORT VERMILION (4208452, 2016–2017), and BELOW WELLS DAM (4115205, 2017–2018). Metrics are based on valid comparison days during 1990–2020.*

![Global KGE and IMI distributions for the GRDC_2019 production benchmark](docs/figures/metrics_test_kge_map.png)

*Figure 3.3. KGE for 1990–2020 using real observations, `GRDC_2019`, and IMI for FULL/NOFLD relative to KINE. Each panel displays the same 3,381 valid stations. Higher KGE is better; for IMI, blue indicates improvement, red deterioration, and white no change.*

See [Chapter 2](#section-2) and the [Metrics README](metrics/README.md) for metric details and sample procedures.

### 3.7 Analysis: Aggregating and comparing benchmark results

Analysis aggregates station-level evaluation results and compares CaMa-Flood experiments. First save station selection through unweighted analysis, then run analysis with balanced contributions across area classes. Both scripts automatically load shared settings from `settings/test_cmf-GRDC.sh`.

```bash
bash analysis/t11-GRDC_2019_unweighted.sh
bash analysis/t12-GRDC_2019_weighted.sh
```

| Script | Function |
| --- | --- |
| `t11-GRDC_2019_unweighted.sh` | Select stations by observation availability and create unweighted median performance score tables, CDFs, scatter plots, and catchment-area diagnostics. |
| `t12-GRDC_2019_weighted.sh` | Reuse station selection saved by t11 to create performance aggregates and CDFs with balanced area-class contributions. Review the weighted median score table. |

Outputs are saved in `analysis/test_cmf_v430/GRDC_2019_daily/`. Main t11 outputs are `station_selection.csv`, `score_table_summary_unweighted.csv`, and `figure/score_table_performance_summary_unweighted.pdf`; main t12 outputs are `score_table_area_class_balanced_median.csv`, `figure/score_table_area_class_balanced_median.pdf`, and `figure/metrics_cdf_area_class_balanced.pdf`. Weighted means are also calculated and saved under the default settings.

The following are production results for `test_cmf_v430` during 1990–2020 using real observations, `GRDC_2019`. Observation-availability selection retains 1,452 stations; valid station counts for each metric are shown in the figures.

![Unweighted score table for the GRDC_2019 production benchmark](docs/figures/analysis_test_unweighted.png)

*Figure 3.4. Unweighted station-median score table. It shows absolute scores for each experiment and C1/C2/C3 relative to KINE.*

![Area-class-weighted CDF for the GRDC_2019 production benchmark](docs/figures/analysis_test_weighted_cdf.png)

*Figure 3.5. Weighted CDF with balanced contributions across catchment-area classes. The vertical axis is cumulative weight.*

![Weighted median score table for the GRDC_2019 production benchmark](docs/figures/analysis_test_weighted_median.png)

*Figure 3.6. Weighted median score table with balanced contributions across catchment-area classes. Weighted means are saved separately.*

![Catchment-area diagnostics for the GRDC_2019 production benchmark](docs/figures/analysis_test_area_boxplots.png)

*Figure 3.7. Distributions of metrics and IMI relative to KINE by catchment-area class. This diagnostic treats stations equally within each class.*

See the [Analysis README](analysis/README.md) for details.

<a id="section-4"></a>

## Chapter 4: Development Notes and Future Directions

### 4.1 Adding custom datasets and experiment configurations

When using existing data formats and processing methods, you can run custom datasets or model experiments by adding a settings profile and production scripts.

1. Copy `settings/test_cmf-GRDC.sh` to a new settings filename.
2. Edit the dataset name, observation product, model experiments, baseline experiment, evaluation period, and input paths.
3. Copy the required production `t*.sh` scripts and change the profile name passed to `benchmark_load_settings` in each script to the new name.
4. Register the new name in the allowed-profile list in `settings/load.sh`.
5. Before execution, prepare observations, model outputs, maps, and station-to-grid allocation tables matching the configuration.

For example, in a Matchup script, specify the profile name and retain the processing-stage name:

```bash
benchmark_load_settings "my_benchmark" "matchup-extract"
```

The second argument identifies the processing stage rather than a settings profile. Normally, leave it unchanged when copying an existing script. `settings/common.sh` contains runtime settings shared across stages, including the parallel worker ceiling.

This procedure supports only observation/model formats and processing methods already handled by the code. Supporting new observation formats, model output formats, or evaluation variables may require changes to Python code or other components. Adding a settings file alone does not enable unsupported functionality. See the [settings README](settings/README.md) for configuration details.

### 4.2 Planned development

Benchmark_v2 currently focuses primarily on evaluating CaMa-Flood performance using GRDC daily discharge observations. The following extensions are planned:

- **Multiple observation datasets:** Integrated benchmarking with GRDC, USGS, national observation networks, and other sources.
- **Comparison across different model grids:** Evaluation of model outputs with different resolutions or river networks at common observation stations.
- **Extended temporal resolution:** Support for hourly and subdaily discharge in addition to daily data.
- **Discontinuous satellite observations:** Use of temporally discontinuous but spatially dense observations, such as satellite-derived discharge, in evaluation.
- **Additional evaluation variables:** Benchmarking river water levels, inundation area, inundation extent, and other variables alongside discharge.
- **Observation quality control:** Station selection and evaluation considering observation quality and uncertainty in station information.
- **Additional metrics:** Evaluation of flood peak discharge, peak timing, extreme events, and other characteristics.
- **Automated benchmark execution:** Workflows for efficiently processing and comparing many experiments.

These are candidates for future development and are not all available in the current version. Implementation priorities and specifications will be considered based on user feedback.
