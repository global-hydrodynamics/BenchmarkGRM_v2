# Analysis workflows

Start with [MANUAL.md](../MANUAL.md) for execution order and output examples.
This reference retains input contracts, filter/aggregation definitions,
plot controls and advanced individual Python operations.

## Configuration

Sample `s*.sh` entrypoints keep all editable values in **USER SETTINGS** and
remain self-contained. Production `t*.sh` entrypoints load `settings/common.sh`
and `settings/test_cmf-GRDC.sh`, then apply **LOCAL OVERRIDES** and explicit
`BENCHMARK_*` invocation overrides, in that order. Paths derive after overrides;
relative paths are repository-relative and scripts work from other directories.
See [settings/README.md](../settings/README.md) for supported overrides, date
semantics, independent stage reruns and successful-run settings manifests.


Use these consolidated entrypoints. Edit sample USER SETTINGS or production
settings and LOCAL OVERRIDES as described above:

| Recommended entrypoint | Dataset | Steps |
| --- | --- | --- |
| `s11-GRDC_dummy_unweighted.sh` | sample_cmf_v430 / GRDC_dummy, 1990 | Selection, unweighted Score Table, unweighted CDF, scatter, area-grouped diagnostics |
| `s12-GRDC_dummy_weighted.sh` | Same sample | Saved selection, area eligibility/weights, weighted Score Tables and CDF, weight diagnostics |
| `t11-GRDC_2019_unweighted.sh` | test_cmf_v430 / GRDC_2019, 1990–2020 | Same unweighted methodology |
| `t12-GRDC_2019_weighted.sh` | Same production dataset | Same weighted methodology |

```bash
bash analysis/s11-GRDC_dummy_unweighted.sh
bash analysis/s12-GRDC_dummy_weighted.sh
# On an installation with the production inputs:
bash analysis/t11-GRDC_2019_unweighted.sh
bash analysis/t12-GRDC_2019_weighted.sh
```

Both datasets use `scripts/run_analysis.py` and the same scientific modules.
Kinematic (`glb_15min_kine`) remains the baseline; Full and NoFLD are comparisons.
Paths resolve from the repository root independently of the invoking directory.
The shell wrappers remain macOS Bash 3.2 compatible and introduce no dependencies.
The current working tree uses the consolidated shell entrypoints above. Earlier
individual shell entrypoints have already been removed; the historical step
mapping is:

| Historical entrypoint (s or t) | Current consolidated replacement |
| --- | --- |
| `11-*_station_selection.sh` | `11-*_unweighted.sh`, step 1 |
| `12-*_score_table.sh` | `11-*_unweighted.sh`, step 2 |
| `13-*-metrics_cdf.sh` | `11-*_unweighted.sh`, step 3 |
| `14-*-metrics_scatter.sh` | `11-*_unweighted.sh`, step 4 |
| `15-*-metrics_area.sh` | `11-*_unweighted.sh`, step 5 |

The consolidated unweighted wrapper exposes the existing visualization settings
for each step, including the selection map, CDF axes, scatter axes, area bins and
outliers. Sample defaults and existing figure configurations are retained.
Saved Metrics and saved IMI are validated for product, dataset, experiments,
period, definitions and provenance. Station selection publishes before its
consumers; a failed step stops subsequent steps. Each existing step retains its
own lock and atomic publication/rollback. This unweighted sequence is not a
single transaction across all five steps. No Metrics or IMI is recalculated.

### One-year sample selection and required inputs

The current s11 default is `FILTER_MODE="missing_rate"` with
`MAX_MISSING_FRAC=0.20`; `MIN_VALID_YEARS=2.0` is inactive in this mode.
These are alternative filters, not cumulative requirements. For 1990, at least
292 valid observation days out of 365 satisfy the default. Switching to
`min_years` with 2.0 years cannot select any station in a one-year window;
review the intended period/filter explicitly rather than silently lowering it.
s12 inherits the saved filter and mask from `station_selection.csv` and
`station_selection_summary.json`, then applies area eligibility and finite-value
requirements. Thus the nominal observation selection is shared, but effective
aggregate populations can differ from unweighted results.

Production t11 currently uses the same `FILTER_MODE="missing_rate"` and
`MAX_MISSING_FRAC=0.20`, evaluated over 1990–2020. Its `MIN_VALID_YEARS=2.0`
is inactive unless `FILTER_MODE="min_years"` is selected. Run t11 before t12;
t12 inherits the saved selection rather than reapplying independent thresholds.
Both write under `analysis/test_cmf_v430/GRDC_2019_daily/`. Mean and Median
weighted tables remain available; MANUAL.md illustrates only the Median table.

Consolidated s11 requires standardized observations (`discharge.nc` and
`stations.csv`), saved Metrics CSV/NetCDF and saved IMI for the configured
experiments/period. It validates saved results before publishing the observation
selection. The selection map uses `map/visualization/<VIS_MAP>/`, not model-map
inputs. SciPy is required for Score Table percentiles; default Robinson maps
also require the system PROJ executable. No package installation occurs in wrappers.
Score Table C2 uses its explicit `C2_PROFILE`; CDF improvement pages instead
read saved Metrics s12 IMI. These are distinct definitions.

## Explicitly unweighted products

Each eligible station contributes equally. The Score Table remains the NumPy
median of finite **station-level** values, including C1/C2/C3 calculated before
aggregation. It is not an arithmetic mean. The CDF retains the exact unweighted
ECDF and NumPy linearly interpolated 33/50/68 percentiles. Titles now state
`Daily discharge performance | Unweighted station median` and
`Daily discharge metrics | Unweighted empirical CDF`.

Under `analysis/<DATASET>/<OBS_PRODUCT>_daily/`:

```text
score_table_summary_unweighted.csv
score_table_summary_unweighted_metadata.json
figure/score_table_performance_summary_unweighted.pdf
metrics_cdf_unweighted_summary.csv
metrics_cdf_unweighted_metadata.json
figure/metrics_cdf_unweighted.pdf
```

JSON records `weighting_scheme="equal_station"`, with
`aggregation="unweighted_median"` or `"unweighted_ecdf"`. Historical products with
unsuffixed filenames are retained; running the new or individual commands writes
the explicitly named outputs. Station-selection, scatter and grouped-area
products retain their existing filenames and numerical definitions.

## Area-class-balanced (equal class weights)

The weighted entrypoints consume the corresponding saved station-selection
CSV/JSON. They inherit its observation-filter settings, validate its dataset and
dates, and never rerun selection or change its mask. Edit these USER SETTINGS:

```bash
STATION_SET_MODE="all_common"  # all_common / pairwise / per_model
AREA_SOURCE="grdc"             # grdc / model / grdc_with_model_fallback
AREA_BINS=(1000 10000 100000 1000000)
WEIGHT_MODE="area_class_balanced"
WEIGHT_AGGREGATION="both"      # mean / median / both
C2_PROFILE="paper_signed"      # or legacy_score_table_abs
```

`area_weights.py` reuses `plot_metrics_by_area_pdf.resolve_areas` and its fixed-log
binning. `grdc` uses the original reported GRDC area carried in the selection's
`area_km2`; `model` uses Matchup `allocation_area_CaMa` in km² and requires
consistent allocation identity and area across every configured experiment.
`grdc_with_model_fallback` uses a valid GRDC area first and otherwise explicitly
uses the existing model-area fallback. No MERIT field is silently substituted
when GRDC area is requested. Inputs must retain the documented meaning of the
selection's `area_km2`; the weighting code does not infer a different area source
from other columns. Model modes require saved Matchup station summaries.

The default lower edges define A1 = [1,000, 10,000), A2 = [10,000, 100,000),
A3 = [100,000, 1,000,000), and A4 = [1,000,000, infinity), in km². Custom positive,
strictly increasing lower edges are supported. Missing, invalid, nonfinite,
nonpositive areas and areas below the first edge are excluded **only from the
weighted population**, with reasons recorded. Counts are computed from the
current selected inventory, never from historical reference counts.

For each metric/panel/model population, retain finite contributions, count n_k
in each represented class, and assign `w_i = 1 / (K * n_k)`. Every represented
class then contributes 1/K; weights sum to 1. Empty classes are omitted and the
remaining classes renormalized. Missing metrics are never replaced with zero.
The same functions implement:

- Weighted mean: `sum(w_i * S_i)` for normalized weights.
- Lower weighted quantile: `inf{x: F_w(x) >= q}`; median uses q = 0.5. Even with
  equal station weights this can differ from NumPy's interpolated median.
- Weighted ECDF: `100 * sum(w_i * I(S_i <= x)) / sum(w_i)`. Ties form one
  right-continuous jump; the curve reaches 100%. Signed biases and extreme valid
  values remain unchanged. Axis limits hide tails without clipping samples.
- Saved-IMI fractions: weighted mass with IMI > 0, = 0 and < 0, plus its weighted
  median. Zero is shown as a reference line. For optional raw-delta mode the
  fractions indicate the sign of delta; positive is not necessarily improvement
  for error metrics.

Score Table absolute/C1/C2/C3 station contributions and palettes remain shared
with the unweighted implementation. Area weights apply **after** C1/C2/C3
calculation. C3 still ranks against the existing **unweighted baseline reference
population** (which can include stations ineligible for weighted aggregation).
It does not use weighted baseline percentile ranks. Saved Metrics s12 IMI used
by CDFs is a separate definition from Score Table C2; neither is substituted for
the other.

Observation availability, extraction matching, area eligibility and metric
validity remain distinct. `all_common`, `pairwise` and `per_model` retain their
existing model-matching rules. Score Table cells retain their own finite
contributors; the existing CDF `all_common` mode additionally intersects finite
values across curves separately per metric/page. Consequently effective
populations can differ; metadata records their exact IDs. Whenever metric values
and contributing IDs agree, the Score Table lower weighted median equals the
weighted ECDF's 50th percentile, using the same shared functions. This comparison
applies to matching absolute definitions, not Score Table C2 versus saved IMI.

## Weighted products and diagnostics

All products remain under `analysis/<DATASET>/<OBS_PRODUCT>_daily/`:

```text
score_table_area_class_balanced_mean.csv
score_table_area_class_balanced_median.csv
score_table_area_class_balanced_metadata.json
figure/score_table_area_class_balanced_mean.pdf
figure/score_table_area_class_balanced_median.pdf
metrics_cdf_area_class_balanced_summary.csv
metrics_cdf_area_class_balanced_metadata.json
figure/metrics_cdf_area_class_balanced.pdf
area_class_weights.csv
area_class_weight_summary.csv
```

`WEIGHT_AGGREGATION=mean` or `median` generates only that table; `both` writes
separate tables and figures. Previously generated files for an unrequested
statistic are retained. The CDF keeps separate absolute and improvement pages.
Metadata and figure captions record the weighting scheme, area source/bounds,
finite contributor counts and represented class counts/weights. Exact per-cell
contributing IDs and effective-weight diagnostics are saved in metadata.

`area_class_weights.csv` records nominal observation-selected station eligibility:
`station_id, area_km2, area_source, area_class, included, exclusion_reason`.
This is not a model matching or metric validity mask. Leading-zero IDs remain
strings. `area_class_weight_summary.csv` records effective weighting per metric,
experiment/comparison and panel/statistic:
`metric, experiment_or_comparison, statistic_or_panel, area_class, n_valid,
class_total_weight, station_weight, n_represented_classes`. A result without
finite contributions has an explicit zero-count row. Source-resolution failures
and below-threshold exclusions follow the existing grouped-area rules.

The weighted workflow stages all tables, figures, metadata and diagnostics,
checks source hashes again, and publishes them together under a workflow lock.
Overwrite refusal, symlink/input-overlap checks and ordinary-error rollback
protect existing outputs. Weighted and unweighted filenames do not collide;
unrelated/historical products are retained. As with existing publication,
sudden process/machine termination is not a multi-file transaction guarantee.

This scheme gives equal mass to logarithmic area classes, not drainage-area,
river-length, independent-basin or flood-risk weights. Small represented classes
can strongly influence an aggregate: report their sample counts and assess
sensitivity before interpreting differences. Weights are independent of model
skill and do not establish statistical significance. Common stations also do
not imply common valid observation/model days.

Focused synthetic validation:

```bash
python3 -m pytest -q tests/test_area_weights.py tests/test_score_table_summary.py tests/test_metrics_cdf_pdf.py tests/test_metrics_by_area_pdf.py tests/test_metrics_scatter_pdf.py
```

## Individual operations and scientific definitions

The following sections describe the Python operations used by the consolidated
workflows above. Old individual shell wrappers are no longer entrypoints; their
mapping is retained in the historical table. Use the current s11/t11 and s12/t12,
or inspect an individual Python module's CLI for an advanced independent run.
Historical numerical validation records below remain generation-time evidence.

### Observation-station selection

`scripts/select_stations.py`, the first publishing step in unweighted s11/t11,
creates a reusable observation availability mask and two-page global PDF.
It does not alter observations, Matchup, Metrics or IMI. The subsequent Analysis
steps use this mask; upstream workflows do not.

For individual-operation options from the repository root:

```bash
python3 analysis/scripts/select_stations.py --help
```

The defaults evaluate **1990-01-01 through 1990-12-31 inclusive**, using standardized `observation/sample_discharge/GRDC_dummy/processed/` inputs. Set `PYTHON` to an interpreter with the existing project dependencies (`numpy`, `netCDF4`, `matplotlib`). Robinson needs the **PROJ `proj` executable on PATH**; `MAP_PROJECTION="platecarree"` is the alternative. The distributed visualization sample includes `map/visualization/cama_glb_15min/subbasin.bin` and matching JSON; `map/s11-subbasin_map.sh` is optional regeneration. The native map inputs/CTL files are required.


The current three-experiment workflow uses 1990 saved Metrics/IMI: `kine` is the
baseline and `full`/`nofld` are the two comparisons (all with the `glb_15min_`
prefix). With the current consolidated entrypoints, run unweighted s11 and
then weighted s12. The observation-selection operation itself is model-independent,
but consolidated s11 first validates saved Metrics/IMI and then runs all five
unweighted steps. Both wrappers explicitly request the same evaluation period;
s12 also validates and inherits the saved selection. Older individual s11/s12/s13
references below describe the historical operation mapping, not current commands.
Earlier sample figures/counts below are historical validations. Existing outputs are replaced
only when you run the wrappers with `OVERWRITE=true`.

## Selection rules

| `FILTER_MODE` | Inclusive selection criterion |
| --- | --- |
| `missing_rate` (default) | `missing_rate_obs <= MAX_MISSING_FRAC` (default 0.20) |
| `min_years` | `n_valid_obs >= MIN_VALID_YEARS * 365.2425` (default 2.0) |
| `none` | All observation stations retained, including those without valid observations |

`n_expected` counts all calendar days in the requested interval, including leap days and dates absent from the source time axis. `n_valid_obs` reuses s11's evaluation-only validity: finite, unmasked daily discharge in **[0, 1e9] m³/s**, with **zero valid**. Negative/out-of-range values remain untouched in the source, but are unavailable for this analysis. `missing_rate_obs = 1 - n_valid_obs / n_expected`. No interpolation, subdaily aggregation, simulation pairing or adjacent-date search is performed. The existing daily calendar-date-label interpretation is reused and recorded.

In the default non-leap year 1990, the threshold includes **292 of 365 valid days**, excludes 291, and excludes zero valid days. Threshold comparisons use decimal count arithmetic so exact boundaries remain inclusive. All parameters are validated even when inactive: maximum missing rate must be finite in [0,1]; minimum years finite and nonnegative. At the explicit permissive thresholds `MAX_MISSING_FRAC=1` or `MIN_VALID_YEARS=0`, zero-valid-day stations also satisfy the configured rule. The Python selection CLI names this threshold `--max-missing-rate`; saved JSON retains the key `max_missing_rate`.

`min_years` means **cumulative valid observation days**, inspired by the two-year criterion described for Zhou et al. (2025), JAMES. This is not claimed to reproduce the paper's precise selection implementation. No model-performance, river-area, paired-data, geographic or metric-validity filters are applied. The default one-year period cannot satisfy a two-year `min_years` threshold; extend the dates or change that threshold when using this mode.

## Inputs and independence

The source of truth is standardized observations. The workflow reuses the validated s11 observation reader and validity function, reading discharge only for the requested period. This small observation-only pass avoids depending on a baseline, stale model output or model-specific status. `stations.csv` is joined by exact string ID; duplicates, conflicting metadata and mismatched ID sets fail explicitly. NetCDF station order and leading zeros are preserved.

Consolidated s11/t11 passes the configured experiments' saved Metrics CSVs to
the selection operation for observation-count consistency checks: IDs, dates,
expected counts, valid observation counts and missing fractions must agree.
Model status, paired samples and skill do not define the observation mask.
The consolidated workflow requires compatible saved Metrics/IMI before selection;
it cannot disable this prerequisite by clearing the former `METRICS_CHECK_DIR`.
The standalone Python selection CLI accepts explicit optional `--metrics-csv`
inputs for an observation-only diagnostic.

`DATASET` groups outputs; `BASELINE` separately identifies the reference.
Configure `OBS_INPUT_DIR`, `METRICS_ROOT` and `OUTPUT_DIR` for other locations
(absolute or repository-relative). Blank `OUTPUT_DIR` derives the dataset/product
path. Unweighted selection publishes its CSV/JSON/PDF first; each subsequent
step replaces only its own outputs when `OVERWRITE=true`.

## Products

```text
analysis/sample_cmf_v430/GRDC_dummy_daily/
  station_selection.csv
  station_selection_summary.json
  figure/station_selection.pdf
```

The CSV retains **one row for every observation station**, including excluded stations, names when available, coordinates, observed area, counts and missing fraction. `selected` is written as `True`/`False`. Reasons are `included`, `excessive_missing_data`, `insufficient_observation_years`, or `no_valid_observations`. Station metadata do not introduce an independent selection criterion; unusable coordinates are reported as unmappable and omitted only from the maps, while their mask rows remain intact.

The deterministic JSON records configuration, dates, definitions, selected/excluded/reason counts, map framing, and SHA-256 provenance with repository-relative paths (or basenames for external inputs). The three files are staged and published with rollback on ordinary errors and a concurrent-run lock. Interrupted runs may require inspection of the local lock/backup. `OVERWRITE=false` preserves existing products.

The PDF pages share the **same projected extent** and cached native background: log full outlet upstream area in 30–70% grayscale, light unassigned land, white ocean and thin black rivers (default ≥50,000 km²). Page 1 shows green included, orange/red missing-observation exclusions, and gray other exclusions; legend counts refer to the full table. Page 2 shows all located stations on a 0–1 missing-rate scale, marking the active threshold; undefined rates have gray crosses rather than zero-rate colors. Compact equal-aspect axes protect land and station locations without extra zoom.

`plot_station_selection.py` can redraw an existing CSV/summary with `--selection-csv`, `--summary-json`, `--vis-map-dir` and `--output`; it checks the Boolean mask and counts before plotting. No downstream filtering is applied automatically. Production analysis directories are ignored; scripts and designated `sample_*/` products follow the repository sample tracking policy.

## Score table median performance summary

The **score table** operation uses `score_table_summary.py` and
`plot_score_table.py`, called by the consolidated unweighted and weighted
workflows. The explicit Legacy profile
is `legacy_score_table_abs`; its previous token remains accepted as an input alias.
Existing sample CSV/JSON/PDF files were renamed only, without regeneration.
Saved metadata retain original schema/profile labels, source paths/hashes and
bibliographic references as generation-time provenance. New runs use the new
names; do not interpret renamed historical metadata as newly generated results.


The unweighted score table runs after station selection within Analysis s11/t11;
the weighted version runs in s12/t12 using that saved selection.
It reads saved Metrics CSVs and their definition/unit
NetCDF companions; it never reads hydrographs or recalculates daily statistics or
existing s12 IMI. Requirements are the existing project packages **plus SciPy**
(`scipy.stats.percentileofscore`); install into the chosen project environment.
Set `PYTHON` to that interpreter. The score-table Python operation itself needs
no map inputs or PROJ; the complete unweighted workflow also draws the selection map.

The defaults compare `glb_15min_kine` (baseline) with `glb_15min_full` and
`glb_15min_nofld` for
`sample_cmf_v430/GRDC_dummy_daily`. Paths resolve from the wrapper, so invocation
from another working directory works. Outputs beside the selection products are:

```text
analysis/sample_cmf_v430/GRDC_dummy_daily/
  score_table_summary_unweighted.csv
  score_table_summary_unweighted_metadata.json
  figure/score_table_performance_summary_unweighted.pdf
```

### Inherit selection, then match models

The CSV Boolean mask is authoritative. Its accompanying selection summary verifies
its counts, period, dataset/product and existing observation-only filter settings:
`missing_rate`, `min_years`, or `none`. Rerun selection s11 to change these settings;
weighted s12/t12 does not redefine the thresholds. Saved Metrics observation counts/rates must
agree with the mask. Joins use exact string `station_id`, preserving leading zeros
and tolerating reordered inputs. Duplicate IDs, incompatible metric definitions,
units, periods or datasets fail before publication.

The existing observation selection does **not** implement model-set modes. Score table
adds these explicitly in its downstream consumer, using CSV row presence and the
existing `status=missing_model_station` extraction diagnostic:

| `SELECTION_MODE` | Absolute panel | C1/C2/C3 panels |
| --- | --- | --- |
| `all_common` (default) | Selected stations matched to every configured model | Same common stations |
| `pairwise` | Each comparison's baseline/comparison intersection; baseline column uses the union of pair intersections | That comparison's baseline/comparison intersection |
| `per_model` | Each model's independent matched selected stations | Baseline/comparison intersection |

A matched row with `partial_metrics`, `insufficient_pairs` or `no_valid_pairs` stays
in the station set. No NSE/KGE threshold, minimum pair count, complete-case filter
or Legacy `<-990` sentinel filter is added. Finite very negative efficiencies remain
valid. Undefined metrics affect only their aggregation cells. Shared stations do
not establish identical jointly valid **day sets** across saved model metrics.

### Definitions and explicit reference differences

Reference: [Zhou et al. (2025), JAMES](https://doi.org/10.1029/2024MS004379),
Figure 6, Sections 2.2.2 and 4.2.2, and
`legacy/bench_v1/src/{sub_summary.py,modules/visual.py,modules/newcolors.py}`.
The repository PDF in `docs/references/` was inspected, including Figure 6 on page 14.

Score table uses **medians across stations**, reducing the influence of extreme
station values. C1/C2/C3 first compare station-level values, then take their
median; this is generally different from applying a formula to model medians.
The 12 named metrics follow Legacy indices `[0,1,4,2,7,6,8,9,10,11,12,13]`:
`pc_max, pc_min, pc_bias, pc_amplitude, rv, rmse_nor, correlation, NS, kge,
corr_RM, NS_RM, kge_RM`. Raw dimensional Bias and RMSE are excluded. The first six
are zero-optimum error metrics; the remaining six are one-optimum performance
metrics. Labels retain the Score table aliases, and relative errors remain ratios,
not multiplied by 100.

For baseline `b` and comparison `c`:

| Panel | Error metrics | Performance metrics |
| --- | --- | --- |
| (a) Absolute | Median original signed value | Median original signed value |
| (b) C1 internal | `abs(b)-abs(c)` | `c-b` |
| (c) C2, default `paper_signed` | `(abs(c)-abs(b))/(0-abs(b))` | `(c-b)/(1-b)` |
| (d) C3 | `-(rank(abs(c), abs(baseline_distribution))-50)` | `rank(c, baseline_distribution)-50` |

**C2 has three distinct conventions.** The requested equations/paper Eq.8 retain
signed performance metrics (`C2_PROFILE="paper_signed"`, default). The archived
Score table implementation also takes absolute values for **performance** metrics:
`(abs(c)-abs(b))/(1-abs(b))`; choose `legacy_score_table_abs` to reproduce that behavior.
For example, NSE `-1 -> 0` yields 0.5 with `paper_signed`, but is undefined under
the archived absolute-value formula. Neither profile consumes the current v2 s12
IMI: that workflow transforms errors using `exp(-abs(x))`, with optimum 1, which
is not equivalent to Score table's raw absolute error and optimum 0. Score table C2
uses an **exact zero** denominator check; the separate v2 IMI has a `1e-12`
tolerance. No clipping or replacement of negative efficiencies is performed.

C3 uses SciPy `percentileofscore(..., kind="rank")`, the Legacy default average
rank for ties, on finite baseline values within the relevant matched station set.
Each finite comparison value is queried, even if its own station's baseline metric
is unavailable; that baseline value is not needed for a distribution query. The
baseline distribution size is recorded separately from the query count. Empty
baseline distributions yield undefined C3. Results remain **percentage points**.
This matches Score table `get_percentile`, not paper Eq.9's location-by-location
`q'_i-q_i`. Consequently an unchanged distribution can have a nonzero summary:
with unique values at n stations its median is +50/n points for performance
metrics, -50/n for errors. Ties can change this offset. The reference column is
omitted from comparison panels (Legacy forces C2/C3 reference display to zero,
then hides it). Ranks use float64; Legacy stores them in float32.

C1 `aggregate_value` is improvement-positive. To follow Legacy's plotting-time
sign reversal, `display_value` negates the first six C1 error rows; the plot shows
that same displayed sign in both text and color. The archived plot reverses colors
but annotates the un-reversed numbers, an inconsistency intentionally corrected
here. Thus **negative displayed C1 errors mean improvement**, whereas positive
performance C1 and all C2/C3 values mean improvement. The paper's generic
blue-improvement caption does not describe the archived error-row C1 reversal.

The exact nine-color Legacy `p9`/`t9` palettes and boundaries are retained:
absolute -0.9 to 0.9 by 0.2; C1/C2 -0.45 to 0.45 by 0.1; C3 -18 to 18 by 4.
Only colors saturate. The separator follows Legacy code after the six error rows
(including normalized RMSE); published Score table places its line above RMSE_nor.
The compact layout adapts to the number of experiments. Each cell displays its
median and finite contribution count; no-contributor cells show N/A and n=0.

The tidy CSV has one row per panel/metric/experiment, including internal and
displayed values, `n_stations`, matched-set size, baseline distribution size,
selection source/mode and C2 profile. JSON records formulas, source hashes and
paths, selection settings, exact matched/contributing station IDs, metric mapping,
software versions, source commit and hashes of the new calculation/plot scripts.
These hashes identify the implementation even before a commit. Repository inputs
use repository-relative paths; explicitly supplied external inputs use resolved
absolute paths. Three-product publication uses staging, a run lock and ordinary
error rollback; `OVERWRITE=false` preserves existing files. Abrupt interruption
may require manual lock/backup inspection. Other analysis products stay intact.

### Historical 2001 sample validation

For 2001 and the default 20% missing-observation threshold, 62 of 100 stations are
selected and all 62 match NAT and LEV. Each panel uses 62 finite contributors for
11 metrics; `pc_min` uses 57 because five observation minima are zero, making that
ratio undefined. No additional stations are removed. The CSV contains 60 rows.
This small sample is a demonstration, not the paper's experiment/numerical results
or proof of statistically significant differences. The paper recommends at least
100 gauges for the percentile comparison.

### Three-experiment 1990 validation

With the unchanged 20% missing-observation threshold, 77 of 100 stations pass
availability selection in 1990 and match all three experiments (`kine`, `full`,
`nofld`). Score table produced 108 summary rows; the five-metric CDF produced 25
curve summaries. These counts do not imply every metric is finite at every
station. Validation products were written to a temporary directory with a
Plate Carree selection map; existing repository analysis products were retained.
Run the current unweighted s11 and then weighted s12 to generate products for the
configured sample; do not interpret these historical counts as current outputs.

## Metrics CDF analysis

`scripts/plot_metrics_cdf_pdf.py` writes a two-page multi-panel PDF of station
score distributions: page 1 original absolute Metrics, page 2 saved s12 IMI
(default) or optional raw differences. This complements the Score table median
heatmap; it is not a claim that Zhou et al.'s Score table itself is a CDF figure.
No observation files, model grids, map assets or PROJ are required.

CDFs are included in both consolidated workflows. For individual CLI options:

```bash
python3 analysis/scripts/plot_metrics_cdf_pdf.py --help
```

Set `PYTHON` to the existing project interpreter with NumPy, Matplotlib and
netCDF4. No additional package is introduced for this workflow. `DATASET` is the
model dataset (`sample_cmf_v430`), while `OBS_PRODUCT` is the station product
(`GRDC_dummy`). The default baseline is `glb_15min_kine`, with
`COMPARISONS=("glb_15min_full" "glb_15min_nofld")`; additional experiments may be appended.
Default Metrics are `kge`, `NS`, `Corr`, `RMSE_nor`, `pbias(mean)`. Both aliases and
canonical saved column names are accepted. The weighted wrappers additionally
include `pbias(max)` by default. All twelve Score table dimensionless
metrics, including the other pbias and _RM aliases, are supported; edit `METRICS`
to change the list/order in the standalone operation. Consolidated wrappers name
this list `CDF_METRICS`. Duplicate aliases for one canonical metric are rejected.

### Inputs, filtering and station sets

`METRICS_ROOT` defaults to `metrics/<DATASET>/`. Each experiment needs
`<EXPERIMENT>/<OBS_PRODUCT>_daily_metrics.csv` and its `.nc` companion, which
verifies units, definitions, product, experiment, dataset and period. Saved IMI
requires `comparison/<OBS_PRODUCT>_daily/<COMPARE>_vs_<BASELINE>.csv` and `.nc`.
`IMPROVEMENT_ROOT` can override that location. Saved s12 source hashes, version,
pair/period, exact station IDs and requested CSV/NetCDF IMI values/statuses must
agree. Stale/inconsistent IMI fails with a request to regenerate metrics s12.
CSV row ordering may differ. Neither daily metrics nor IMI are recalculated.

With consolidated s11/t11 and s12/t12, the saved observation selection CSV/JSON
is authoritative and checked against Metrics. The standalone unweighted CDF can
also derive availability from **Metrics**, using its saved `n_expected`, `n_valid_obs`,
`missing_rate_obs` and model matching status, joined by exact string station ID.
The internal filter reuses the existing analysis `select_station` function rather
than opening observations or duplicating the selection definition. Observation
counts and fractions must agree across experiments wherever IDs overlap.

Defaults are 1990-01-01 to 1990-12-31 inclusive and
`FILTER_MODE="missing_rate"`, `MAX_MISSING_FRAC=0.20`. The inclusive decimal count
rule is the same as analysis s11 (292/365 valid days pass; 291 do not). `min_years`
and `none` retain their existing meanings, including cumulative valid days and
valid zeros. Changing dates requires Metrics generated for that exact period;
this plotter does not subset or recompute previously aggregated statistics.
Model matching excludes absent rows and `missing_model_station`; it adds no
area, geographic, skill threshold or extra pair-count criterion.

- `STATION_SET_MODE="all_common"` (default): availability-selected IDs matched to
  every included experiment. **Within each metric/page**, intersect finite scores
  across all displayed curves, so curves on that panel use identical station IDs.
  Page 2 additionally requires saved per-metric IMI status `ok`. An undefined IMI
  does not remove an otherwise usable page-1 value. No across-metric complete-case
  filter is applied.
- `pairwise`: each comparison uses its baseline/comparison matched intersection;
  the absolute baseline column/curve uses the union of pair intersections.
  Finite values are then selected independently for each displayed curve.
- `per_model`: independent matched sets for absolute curves; paired intersections
  for improvement curves, followed by per-curve finite values.

The page subtitle reports availability-selected and matched counts, mode, period
and filter. Legends report finite n per curve. JSON records **the exact station IDs
for every curve**, so metric/page differences remain explicit. Coordinates are not
required and do not exclude otherwise valid stations. Common stations or equal
valid-pair counts do not establish identical evaluated daily samples.

### CDF, percentiles and improvement definitions

The right-continuous empirical CDF is `100 * count(score <= x) / n`, using finite
station scores and equal station weights. Ties appear as one jump. No binning,
interpolation of observations, averaging across stations or score transformations
are applied to absolute Metrics. NaN and infinity are omitted for that curve only;
zero and negative efficiency values remain valid. Empty curves show n=0 with no
fabricated percentile or CDF.

Gray horizontal guides mark 33/50/68%; curve-colored dashed vertical guides mark
their score values when visible. The CSV always records the full p33/p50/p68,
using NumPy's linear-interpolation percentiles on all finite station scores; p50
is the median. This follows the legacy code's ordinary NumPy percentile convention,
with the explicitly requested 33/50/68 levels. It does not estimate the curve from
three quantiles. Unlike the legacy `sub_dis_visual.py:get_cumsum` 50-bin histogram
approximation, this implementation uses exact sorted station values.

`IMPROVEMENT_MODE="imi"` reads the existing **v2 metrics s12** values, including its
versioned exponential-error score transformations and denominator tolerance.
Positive IMI means improvement. It does **not** substitute analysis Score table's
raw-error C2 or recompute IMI from Metrics. `IMPROVEMENT_MODE="delta"` instead
computes original `compare - baseline` per exact matched station. That is neither
the saved transformed-score delta nor improvement-positive Score table C1; positive
raw error changes need not indicate improvement. The standalone CDF in delta
mode needs no Metrics s12 files. Consolidated unweighted s11/t11 still requires
saved IMI because its grouped-area diagnostic consumes it.

### Display limits and outputs

`X_RANGES` accepts editable `metric:MIN:MAX` or `metric:auto` settings, for example
`"NS:-1:1"`, `"RMSE_nor:0:2"`, `"pbias(mean):-2:2"` or `"kge:auto"`.
Unlisted metrics default to [-1,1] for signed performance metrics, [0,2] for
RMSE_nor, [-2,2] for relative errors. `X_RANGES=()` uses these defaults.
`IMPROVEMENT_RANGE="-1:1"` sets a common IMI/delta display range, or use `auto`.
Auto ranges pool all displayed curves for a metric; empty/constant cases have
explicit safe limits. `CDF_COLUMNS` in the wrappers (`--columns` in Python)
accepts 1, 2 or 3; the row count adapts to the list.

Display limits **never clip, filter or renormalize the underlying distribution**.
Thus a restricted plot can start above 0% or end below 100%. CSV tail counts show
how many values are outside the displayed range; out-of-view percentile values
remain in the CSV. Absolute-curve colors follow configured baseline/comparison
order; improvement curves use comparison order, starting with blue. A single
improvement curve is blue. Multiple comparisons get distinct colors.

Outputs follow the existing analysis dataset/product convention:

```text
analysis/sample_cmf_v430/GRDC_dummy_daily/
  figure/metrics_cdf_unweighted.pdf       # two pages: absolute and improvement
  metrics_cdf_unweighted_summary.csv      # per curve: n, p33, median/p50, p68, display/tail counts
  metrics_cdf_unweighted_metadata.json    # filters, exact station sets, formulas, input hashes, versions
```

Historical NAT/LEV sample validation used 62 availability-selected/common matched stations;
all five metrics have n=62 for both absolute and saved IMI curves. Most NAT/LEV
changes are very small, so their IMI CDF is concentrated near zero. Fixed limits
hide some absolute tails (for example low NS); those samples remain in quantiles
and the denominator. This sample illustrates the method, not the published
experiments or statistical significance.

Only these three products are replaced when `OVERWRITE=true`; station-selection,
Score table and other analysis products remain intact. `OVERWRITE=false` refuses
existing outputs. Staging, a run lock and ordinary-error rollback protect
publication; abrupt interruption may require lock/backup inspection. Temporary
CDF directories are ignored, and designated `sample_*/` products follow the
existing sample tracking policy. No commit or push is performed by the workflow.

## Station-level Metrics scatter comparisons

Scatter plots run within unweighted s11/t11 after the saved observation
selection and daily Metrics have been prepared. The individual implementation
is `scripts/plot_metrics_scatter_pdf.py`. Edit the consolidated wrapper's settings; paths may
be absolute or repository-relative. The wrapper works from another working
directory and uses Bash 3.2-compatible arrays. It never reruns CaMa-Flood, reads
observation flows, recalculates Metrics, or consumes/transforms IMI scores.

The default is one landscape PDF, six panels in three columns and two rows:
KGE, NSE, Corr, normalized RMSE, absolute peak bias and absolute mean bias.
Kinematic (`glb_15min_kine`) deliberately remains the X-axis baseline. Full
(`glb_15min_full`, blue circles) and NoFLD (`glb_15min_nofld`, red triangles)
appear together on each Y axis. NoFLD → Kinematic represents introducing
floodplain storage/inundation; Kinematic → Full represents introducing
local-inertial flow dynamics, a shallow-water approximation. Full is **not** an
unrestricted full two-dimensional shallow-water solver. NoFLD being plotted
against Kinematic reverses the direction of the first physical transition:
"improved" in the plot always means the Y experiment performs better than the
Kinematic baseline, not that the floodplain treatment was added.

Selection is inherited from `station_selection.csv` and
`station_selection_summary.json`. Their product, dataset, period, daily profile,
filter settings and diagnostics must agree with the requested analysis and
Metrics. Defaults are GRDC_dummy, 1990, maximum missing fraction 0.20, and
`all_common`. IDs are exact strings; input row positions are irrelevant.

- `all_common`: observation-selected stations must be present in every requested
  experiment. Within each metric, all experiments must have finite values, so
  both comparisons use exactly the same IDs. There is no complete-case filter
  across different metrics, and negative NSE/large errors are not quality filters.
- `pairwise`: each comparison uses its finite baseline/comparison intersection.
- `per_model`: presence is tracked per experiment, but a scatter point always
  needs a baseline/comparison pair. It consequently has the same scatter
  membership as `pairwise`; it cannot show an unpaired model value.

The central display registry resolves existing Metrics aliases and supports all
14 Metrics, including dimensional RMSE and bias. `pbias(*)`, `pbias(std)` and
raw dimensional bias use absolute values **for display only**; RMSE and
normalized RMSE retain their values. Correlation/efficiency metrics retain their
original signed values. Original files and signed CSV input values are preserved.
No exponential score, IMI, normalization, or extra performance filter is applied.

The green side of the 1:1 line indicates improvement: above it for higher-is-better
metrics; below it for errors. Raw improvement-oriented difference is comparison
minus baseline for higher-is-better, or baseline minus comparison for
lower-is-better, **after the stated display transform**. Positive/negative/exact
zero differences are improved/deteriorated/tied. Ties remain in the denominator
and do not count as improvements. Medians are medians of paired station
changes, not changes of distribution medians. The station CSV also records the
untransformed signed `raw_delta = comparison_raw_value - baseline_raw_value`.
Common stations do not establish identical underlying valid-day sets; this
workflow compares the saved Metrics and does not recompute them on shared days.

### Axis settings and visibility

Every main panel and inset uses identical X/Y limits and equal physical aspect.

- `SCATTER_AXIS_MODE="auto"` (default) includes all finite paired values, with a 4%
  margin. Constant/empty sets receive a finite nondegenerate range. Where the
  central pooled 5–95% span is less than 20% of the main span and at least ten
  experiment/station values exist, an inset makes the dense central cloud
  readable while the main panel still includes every point. Inset limits and
  outside-inset counts are recorded separately in JSON.
- `SCATTER_AXIS_MODE="fixed"` requires `SCATTER_RANGES` entries for every requested metric,
  e.g. `"NS:-1:1" "pbias(mean):0:2"`. Bias limits refer to absolute display values.
- `SCATTER_AXIS_MODE="percentile"` uses `AXIS_PERCENTILES="1:99"` (editable) without
  filtering statistical inputs. Each experiment/station value is pooled once;
  the baseline is not duplicated for multiple comparisons. Auto insets use the
  same pooling rule.

Fixed/percentile modes may hide points. `n_outside_axis` counts pairs where
**either** coordinate is outside the main view. Counts appear in annotations,
CSV and JSON; N, fractions, medians and means still include every finite paired
point. No numeric clipping is applied. `SHOW_IMPROVED_FRACTION` and
`SHOW_MEDIAN_DELTA` control annotations; `SCATTER_COLUMNS` and `METRICS` are editable.

### Products and reproducibility

Defaults write only these four files under
`analysis/sample_cmf_v430/GRDC_dummy_daily/`:

```text
figure/metrics_scatter.pdf
metrics_scatter_summary.csv
metrics_scatter_station_values.csv
metrics_scatter_metadata.json
```

The summary has one row per metric/comparison with counts, improved/deteriorated/
tied fractions, baseline/comparison medians, mean/median paired improvement,
axis limits and off-axis counts. The station table preserves original and plotted
scores, raw and improvement-oriented differences, exact IDs, tie classification
and visibility, sufficient to reconstruct the points and statistics. Unavailable
statistics are blank, not numeric sentinels.

JSON records selection settings/provenance, all source CSV/NetCDF and selection
hashes, exact per-metric IDs, transforms/directions, tie/axis conventions, source
Git commit, implementation hashes and software versions. Outputs are staged
under a lock and published together with ordinary-error rollback. Overwrite
controls only these four owned outputs; input changes during generation abort
publication. Existing inputs and Score table/CDF/selection products are retained.
As with existing publication utilities, abrupt process interruption may leave
staging/locks/backups that require inspection before recovery.

Score table summarizes performance across stations; CDF shows score distributions;
scatter compares each station against the baseline; maps show geographic
patterns; hydrographs show individual station time series. Scatter's raw paired
differences are distinct from Score table C2/C3 and the saved s12 IMI definition.

Focused tests: `python -m pytest -q tests/test_metrics_scatter_pdf.py`.
The supplied 1990 sample uses 77 selected stations for all six default panels,
12 summary rows and 924 paired-point rows. Auto-axis insets preserve the extreme
scores visible in the main panels. Scientific interpretation and significance
still require scrutiny of the experiment design and underlying observations.

## Drainage-area-dependent Metrics and saved IMI

Unweighted s11/t11 runs `scripts/plot_metrics_by_area_pdf.py` using its saved
selection, Metrics and Metrics s12 IMI. Sample defaults evaluate 1990 GRDC_dummy;
production uses the shared 1990–2020 profile. The default output is exactly
**one landscape 16 × 11 inch page**: three rows × two metric groups, each with
adjacent Absolute and IMI axes (12 axes total). No background count bars or
secondary axes are added. No model, hydrograph, Metrics or IMI is recalculated.

Kinematic remains the baseline. NoFLD vs Kinematic tests removing floodplain
storage; Full vs Kinematic tests adding local-inertial dynamics. Full represents
a shallow-water approximation, not an unrestricted full 2D shallow-water solver.
Kinematic is gray, Full blue and NoFLD red throughout the page. Absolute panels
show all three; IMI panels show the two comparisons and the zero reference line.

The six defaults are KGE, NSE, Corr, normalized RMSE, absolute peak bias and
absolute mean bias. Metrics aliases/display rules are shared with scatter plots. Signed
KGE/NSE/correlation remain signed. Bias `abs()` applies only to Absolute values;
IMI values come unchanged from saved `<metric>_imi` fields with `status=ok`.
The existing CDF saved-IMI loader checks CSV/NetCDF values/statuses, baseline,
comparisons, product, period, definition version and source Metrics hashes.
Missing/stale inputs fail with an error, rather than substituting raw deltas or
recomputing improvement. Undefined IMI is omitted only from its own metric and
comparison box; its status and original value remain auditable in station CSV.

### Selection, area sources and fixed membership

The saved observation-selection CSV/summary must match dataset, observation
product, period and filter settings (1990, missing fraction <=0.20 by default).
Station IDs remain exact strings and row order is not used for joining. Existing
model-presence set rules are reused: `all_common` requires every experiment;
`pairwise` uses baseline/comparison presence intersections; `per_model` allows
independent Absolute presence sets but still requires paired presence for IMI.
Within an Absolute metric, `all_common` uses the finite-score intersection of all
three experiments. No complete-case filter crosses metrics or IMI comparisons.

Area is determined once for the matched inventory, before any metric-specific
finite filtering, and is shared by all experiments and panels:

| AREA_SOURCE | Source and policy |
| --- | --- |
| `grdc` (default) | `area_km2` from saved selection CSV; no model-area substitution. |
| `model` | `allocation_area_CaMa` in `<MATCHUP_ROOT>/<experiment>/<OBS_PRODUCT>_station_summary.csv`, in km². |
| `grdc_with_model_fallback` | GRDC when valid; otherwise explicitly use the model rule. |

Nonfinite, malformed, zero, negative or missing areas are invalid. Their station
IDs/reasons are recorded and they are excluded only from this analysis. Model
area requires extracted metadata in every requested experiment, with the same
station/allocation ID, map name, primary/secondary indices and reported area.
Conflicting allocations/areas fail; unavailable/invalid model areas are recorded
as exclusions. This conservative requirement also applies to explicit fallback.
The reported `allocation_area_CaMa` is used directly; the script does not infer
or recalculate area from cells or sum component-area fields. Original observations,
allocations, extracted series, Metrics and IMI remain unchanged.

`BIN_MODE="fixed_log"` treats `AREA_BINS=(1000 10000 100000 1000000)` as lower
edges: `[1000,10000)`, `[10000,100000)`, `[100000,1000000)`, `[1000000,+∞)` km².
The final bin is always open-ended. Areas below the first edge are explicitly
excluded and listed; no other cutoff is inferred. Edges are configurable, finite,
nonnegative and strictly increasing; use a lower first edge if smaller stations
should be included.

`BIN_MODE="quantile"` uses `QUANTILE_BINS` linear quantiles of the area-valid
matched inventory. Duplicate lower edges collapse rather than splitting equal
areas arbitrarily, so ties can reduce bin count or prevent exactly equal counts.
An empty quantile inventory produces no invented bins and labels empty panels explicitly.
Bins are never recomputed per metric or experiment. JSON records actual edges,
exact membership, area sources, invalid areas, outside-bin IDs and unmatched IDs.

### Boxes, sparse samples and display limits

Every station has equal weight; drainage area only selects a class. Quartiles
are NumPy linear 25/50/75 percentiles. Whiskers are the most extreme observed
values inside 1.5-IQR fences; remaining values are outliers. Three or more valid
values produce a box; one or two produce only their actual points; zero leaves
an empty slot. `MIN_BIN_COUNT=5` flags low counts but never excludes them.

Eligible class counts appear once above the plotting grid. Per-box `n` appears
when below the minimum or when the valid-count deficit is at least
`max(2, ceil(20% × eligible))`. An asterisk marks nonempty groups below the
minimum. Every eligible/valid count is recorded in CSV regardless of annotation.

Absolute and IMI Y ranges are independent. `AREA_ABS_AXIS_MODE` and `AREA_IMI_AXIS_MODE`
accept `auto`, `fixed` and `percentile`:

- Auto uses the envelope of all group whiskers with a 4% margin, making central
  boxes readable despite extreme outliers. It does not necessarily include every
  outlier; off-axis counts are shown on the panel and stored per box in CSV.
- Fixed uses metric-specific `AREA_ABS_RANGES` / `AREA_IMI_RANGES`, with the same alias syntax
  as scatter plots. Fixed IMI limits must contain zero.
- Percentile uses pooled finite plotted values and editable `AXIS_PERCENTILES`.
  IMI still includes zero. `IMI_SYMMETRIC=true` optionally makes its limits symmetric.

No display choice clips numerical statistical inputs. Negative efficiencies,
large errors and off-axis values still determine quartiles, whiskers, means and
IMI fractions. `SHOW_OUTLIERS=false` hides outlier markers only; CSV still records
them. Positive/negative/exact-zero finite IMI yields improved/deteriorated/tied
fractions; no tolerance or absolute value is introduced.

### Products and use

Edit the wrapper's USER SETTINGS to change metrics, area/bin sources, filters,
axes, count flags or paths. Paths may be absolute or repository-relative and
contain spaces; the wrapper resolves its own root and can run from any working
directory. Empty optional range arrays use the existing Bash 3.2-compatible
pattern. The default saved IMI root is
`metrics/<DATASET>/comparison/<OBS_PRODUCT>_daily/`. Matchup metadata are read
only in model/fallback area modes.

Four owned products are written under
`analysis/sample_cmf_v430/GRDC_dummy_daily/`:

```text
figure/metrics_by_area.pdf
metrics_by_area_summary.csv
metrics_by_area_station_values.csv
metrics_by_area_metadata.json
```

The summary contains one row per area class/metric/panel/experiment, including
empty groups, class bounds, eligible/valid counts, mean, quartiles, whiskers,
outliers, view limits/counts and IMI fractions. An empty CSV upper bound means
open-ended, not a missing area. The station CSV retains station name/ID, area and
actual source, fixed bin assignment, signed raw Metric, raw saved IMI, plotted
value and status. A finite raw value excluded by a common-finite or IMI status
rule remains identifiable; only `status=ok` contributes to a box. JSON records
all source hashes, per-box IDs, selection/area/bin definitions, score and IMI
versions, plotting conventions, software, base commit and implementation hashes.

Only these four grouped-area outputs are replaced by this operation when
OVERWRITE is enabled. Selection, score-table, CDF and scatter products are
retained; inputs are hashed before reading and
checked again before publication. Staging, locking and ordinary-error rollback
reuse the existing publication utility. Abrupt interruption may require inspection
of retained lock/staging/backup directories before recovery.

Historical 1990 GRDC-area validation had 77 observation-selected stations, 76 valid areas
and **40 / 20 / 10 / 6** binned stations. One invalid GRDC area is explicitly
recorded, without silent model substitution. Alternative real-data checks found
77 valid model areas and four quantile classes of 19 GRDC-area stations each.
These counts are calculated, not configuration constants.

Focused tests: `python -m pytest -q tests/test_metrics_by_area_pdf.py`.
Area-dependent boxes complement the existing scatter (station pairs), CDF
(distributions), Score table (aggregate performance), maps (location) and hydrographs
(individual behavior). They show stratified distributions, not area-weighted
statistics or proof of a causal/significant improvement.

### Independent visualization map

Geographical backgrounds use `VIS_MAP="cama_glb_15min"` and
`VIS_MAP_DIR="map/visualization/cama_glb_15min"`. The validated sub-basin mask,
JSON and native river/area inputs are distributed through an exact-file Git
allowlist; normal benchmark runs do not need to regenerate them. All background
files must belong to the same visualization grid. Station values are plotted by
longitude/latitude without model-grid index conversion or interpolation.
Changing `MODEL_MAP` or `MODEL_MAP_DIR` does not change this background.
Changing `VIS_MAP_DIR` does not affect gauge allocation, Metrics or IMI values.
Missing visualization resources cause an error without model-map fallback.
