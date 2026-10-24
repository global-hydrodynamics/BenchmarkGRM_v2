# Development status

Last updated: 2026-10-24

Benchmark_v2 is a portable river-model benchmarking framework based on Zhou et al. (2025), DOI: 10.1029/2024MS004379. The modern implementation currently covers GRDC observation preparation, observation diagnostics, daily CaMa-Flood GrADS-to-NetCDF4 model-format conversion, Step 1 extraction of simulated discharge at GRDC gauges, and daily discharge temporal alignment, station-level metrics and diagnostic hydrograph PDFs. Legacy Q, WSE, and WSA benchmarking code is available for inspection, but has not been migrated or validated end to end.

This document records implemented behavior, agreed decisions, known limitations, and the next work. All paths below are repository-relative. It contains no observation records or machine-specific configuration.

## Pre-commit review of production settings and manual (2026-10-24)

- Owner authorized committing/pushing the production-profile rename, loader and
  12 wrapper references, settings tests/documentation, and MANUAL.md Sections
  3.0–3.3. The user-created untracked MANUAL_v0.md remains excluded.
- Reviewed the changed-file scope and whitespace; prior focused validation was
  67 settings tests passed and identical resolved configuration across 12 stages.
  Subsequent edits were documentation-only and checked as recorded below;
  no scientific processing or unrelated tests rerun. No datasets/maps/allocation
  tables included. Existing allocation-format and regional-grid caveats remain.

## Production map-preparation manual (2026-10-24)

- Added MANUAL.md Section 3.3: reuse supplied glb_15min maps, independent model/
  visualization map settings, grid-specific station allocation and table paths.
  Inspected map README/directories, subbasin wrapper/calculator, profile/loader,
  production Matchup wrapper/parser and archived AllocRiverGauge scripts/manual.
- Verified archived s01 performs high-resolution gauge allocation; the separate
  map/glb_15min/src_param/t01-alloc_flow_gauge.sh reads map/data/GRDC_allocated.csv
  and moves gauge_alloc.txt to the tool-side map/glb_15min/GRDC_alloc.txt.
  Prerequisites include compiled Fortran, matching model maps/high-resolution
  mapping resources and a checked high-resolution-allocated station list.
- Explicit compatibility caveats: archived output starts ID/lat/lon/area_Input/
  area_CaMa/error and uses Type, while current Matchup strictly expects its legacy
  14-column ID/lat/lon/err/area_GRDC/area_CaMa/.../ups_num schema. No automatic
  conversion is implemented in this task; mere header renaming is not validation.
  Current Matchup also rejects regional grids. Neither subbasin regeneration nor
  settings changes perform gauge allocation. Supplied compatible table is reused.
- Checked documentation links/paths, actual input/output names, map/allocation
  setting names, preservation of other manual sections and existing file stats.
  No pytest, map/allocation execution, source/settings/data edits, staging,
  commit or push. Separate compatibility work is required for new table formats.

## Production GRDC observation manual (2026-10-24)

- Added MANUAL.md Section 3.2.1–3.2.4: independently acquired GRDC daily data,
  production input placement, optional catalogue-to-station-list preparation,
  conversion outputs and recommended coverage maps. Sections 3.0–3.1 and all
  earlier chapters are preserved; no Section 3.3 was started.
- Located the prior manual as MANUAL_v0.md, not Manual_v0.sh; inspected its
  observation guidance, current wrappers, profile/common/loader paths,
  converter/list builder/map code and Observation README. Existing README is
  consistent and needs no further change for this section.
- Confirmed t11/t12 default to the same Station_List.csv (unlike the sample
  station-list choice); custom output-only overrides require matching t12 input.
  Conversion preserves source dates; t13 defaults independently to 1970–2020
  and produces figures/grdc_station_maps_1970_2020.png plus statistics CSV.
  The test_cmf-GRDC working-tree profile rename remains complete and uncommitted.
- Documentation checks only: commands, local links/fences, shell-example syntax,
  profile-derived input/output paths and preservation of existing source/settings/
  data/manual backup. No pytest, restricted-data download, processing, scientific
  generation, source/settings edits, staging, commit or push in this task.

## Long-period manual introduction and settings guide (2026-10-24)

- Added MANUAL.md Sections 3.0 and 3.1.1–3.1.4: real-data scientific purpose,
  Kinematic/local-inertial/without-floodplain-storage experiments, 1990–2020,
  separately acquired production observations/model outputs and centralized
  settings, periods, precedence, automatic loading and processing subsets.
  No Section 3.2 onward; sample chapter and Chapter 4 are preserved.
- Confirmed the working-tree profile rename is operational: new file exists,
  old file is absent, loader accepts test_cmf-GRDC and all 12 production wrappers
  select it. These implementation edits remain uncommitted from the prior task.
  Inspected committed/current manual, common/profile/loader/settings README,
  extraction/daily wrappers and experiment definitions in Analysis documentation
  and archived CaMa-Flood options. No settings/source changes in this task.
- Documented planned test_cmf_v430 Dropbox distribution as unavailable/unconfirmed;
  no download link invented and no restricted observations acquired. Production
  data are distinguished from the supplied one-year sample.
- Documentation-only checks: profile excerpt/defaults, command existence and
  shell-example syntax, links/fences, unchanged other chapters and current
  source/settings/data file sizes/mtimes. No project tests, processing, data
  generation, staging, commit or push. Previous 67 settings-test passes were
  historical evidence from the rename task, not rerun for documentation.

## Production profile rename (2026-10-24)

- Renamed settings/GRDC_2019.sh to settings/test_cmf-GRDC.sh; the only accepted
  loader identifier is test_cmf-GRDC. Updated all 12 production wrappers,
  settings tests, root/component READMEs, MANUAL.md and AGENTS.md references.
  Added concise English profile sections for dataset/product, model/visual maps,
  experiments/subsets, physical dates versus record labels, observation inputs,
  and shared format/runtime defaults. No experimental assignments changed.
- Compared all resolved settings and derived experiment/year arrays before/after
  for all 12 production stages: identical values, paths, experiments and dates.
  Profile identity and configuration hashes intentionally use the new filename.
  Observation product GRDC_2019, dataset names, entrypoint filenames, precedence,
  scientific algorithms and data/output formats remain unchanged.
- Executed tests/test_settings.py: 67 passed, including override precedence,
  independent dates, all wrapper dispatch from other directories, new profile
  manifest provenance and explicit rejection of the old profile identifier.
  Shell syntax and active profile references checked; diff whitespace clean.
  Scientific processing/full-suite tests were not run; wrapper tests use stubs.
- No old compatibility alias or duplicate profile remains. External direct source/
  loader calls must select the new profile. Old-name matches remain only in
  this rename record, negative regression tests and the untracked MANUAL_v0.md backup,
  which is preserved. No observation/model edits, staging, commit or push.

## Pre-commit review of tutorial updates (2026-10-24)

- Owner authorized commit/push of the shortened Chapter 2 and the three added
  documentation images. Scope: MANUAL.md, this status log and the three new PNGs
  under docs/figures/. The user-created untracked MANUAL_v0.md backup is excluded.
- Earlier link/syntax/metadata and visual checks remain the validation evidence;
  git diff --check is clean. No scientific processing or project tests rerun.
  Source code, settings, datasets and original PDFs are unchanged.

## Area-class boxplots in the sample tutorial (2026-10-24)

- Added docs/figures/analysis_dummy_area_boxplots.png and a short Japanese
  explanation/caption in MANUAL.md Section 2.6. Source: existing
  analysis/sample_cmf_v430/GRDC_dummy_daily/figure/metrics_by_area.pdf, page 1.
  Rendered with Poppler and visually inspected; preserved all scientific content.
  Clarified equal station weights within classes versus area-class-balanced scoring.
- Checked image reference, unchanged surrounding manual text and original PDF hash.
  No scientific regeneration, code/settings/data edits, pytest, commit or push.

## Metrics tutorial example figures (2026-10-24)

- Added one six-station hydrograph page and one KGE/IMI map page to MANUAL.md
  Section 2.5, with short Japanese captions. Rendered existing PDF pages using
  Poppler and visually inspected full pages; no scientific results regenerated.
- Documentation assets and source pages:
  - docs/figures/metrics_dummy_hydrograph.png: metrics/sample_cmf_v430/hydrograph/detail/GRDC_dummy_1990_daily_6pp_base-glb_15min_kine_cmp-glb_15min_full+glb_15min_nofld_area_desc_auto_detail_2y1y_cov0.80_bundle-e73456598490_very_large_part001.pdf, page 1.
  - docs/figures/metrics_dummy_kge_map.png: metrics/sample_cmf_v430/figure/GRDC_dummy_daily_global_metrics.pdf, page 11.
- Checked image links, unchanged other manual text, original PDF hashes and
  whitespace. No code/settings/data edits or project tests; no staging/commit/push.

## Concise complete sample tutorial (2026-10-24)

- Rewrote only MANUAL.md Chapter 2 as one sequential tutorial, with all 14
  setup/workflow shell commands, a compact purpose/output/skip table, essential
  GrADS/NetCDF input settings and four unchanged figure references. Full execution
  remains recommended; prepared observation/maps/Matchup allow starting at Metrics.
  Chapters 1, 3 and 4, the existing manual backup and all result assets are preserved.
- Confirmed the committed manual and current branch before editing. Git tracks
  standardized observations, both map sets, allocation inputs and all six sample
  Matchup files. HEAD equals the locally recorded origin development branch;
  no new fetch or external sample archive download/content verification performed.
- Clarified s11 catalogue output does not change s12's 100-station input. For direct
  GrADS extraction, keep DATASET=sample_cmf_v430 and explicitly set
  MODEL_OUTPUT_ROOT=models/sample_cmf_v430_bin, so downstream defaults still match.
  Retained overwrite precautions, optional conversion, inactive min_years filter,
  weighted mean/median distinction and Score Table C2 versus saved IMI distinction.
- Technical details remain in component READMEs; no README rewrite was needed.
  Checked documented commands, shell syntax, local links/figures, Git inclusion,
  unchanged other chapters and tracked source/data/figure file sizes/mtimes.
  Read-only Matchup metadata checks confirm all three experiments have 365 x 100
  discharge arrays, matching observation IDs and cama-end/product/experiment labels.
  No pytest, processing execution, regeneration, source/settings/dataset edits,
  staging, commit or push. Existing weighted CDF heading crowding remains unchanged.

## Japanese Analysis manual (2026-10-24)

- Added MANUAL.md Sections 2.6.0–2.6.3 only: consolidated unweighted then
  area-class-balanced analysis, shared saved selection, output checks, mean vs
  median, CDF interpretation and Score Table C2 vs saved IMI distinctions.
  Preserved earlier manual drafts and Chapter 3/4 placeholders.
- Confirmed missing_rate is the active filter; the configured 2.0 valid years
  is inactive. It would exclude every station only in explicit min_years mode
  for the one-year period. No blocking default configuration inconsistency found.
  Existing selection has 77/100 stations, weighted area eligibility 76, with
  A1/A2/A3/A4 counts 40/20/10/6. These are existing results, not a rerun.
- Inspected consolidated wrappers, orchestration, selection, shared area weights,
  Score Table/CDF readers, source metadata and saved tables. Verified recorded
  input hashes for selection (12), unweighted/weighted Score Tables (8 each),
  weighted CDF (12), and their recorded implementation hashes where available.
  Updated English Analysis README on active filters, inputs and current command
  sequence; retained historical scientific definitions.
- Rendered existing PDF first pages with Poppler, visually reviewed them and
  copied documentation images into docs/figures/: analysis_dummy_unweighted.png
  from score_table_performance_summary_unweighted.pdf;
  analysis_dummy_weighted_cdf.png from metrics_cdf_area_class_balanced.pdf;
  analysis_dummy_weighted_mean_median.png stacks the unchanged first pages of
  score_table_area_class_balanced_mean.pdf and median.pdf (same filename prefix).
  All source PDFs are under analysis/sample_cmf_v430/GRDC_dummy_daily/figure/.
  Weighted CDF has a pre-existing tight/overlapping heading; retained as supplied.
- Documentation/link/example syntax, diff and source/output preservation checks
  only. No pytest, analysis execution, result regeneration, scientific/settings
  edits, station-selection edits, staging, commit or push. Existing untracked
  Analysis/Matchup/Metrics outputs are preserved. Review before continuing.

## Japanese Metrics manual (2026-10-24)

- Added MANUAL.md Sections 2.5.0–2.5.4: daily metrics, Kinematic-baseline IMI,
  saved-result hydrographs and common-visualization-map PDFs. Documented 1990
  defaults, required inputs, output checks, IMI signs/undefined cases, actual
  split-PDF/index outputs and essential settings. Earlier manual sections and
  Chapter 3/4 placeholders are preserved; no Analysis section was added.
- Reviewed sample s11–s14 wrappers, calculation/IMI registry, output writers,
  hydrograph bundle/period readers, map readers and relevant settings. Updated
  English Metrics README active NAT/LEV/2001 examples to Full/Kine/NoFLD/1990,
  clarified derived standardized metadata paths and default bundle publication.
- Documentation/diff, command/path, Markdown/example syntax and protected-file
  checks only; no pytest or scientific execution. Local sample Metrics outputs
  are absent, so no CSV values/PDF rendering or end-to-end evaluation was verified.
  No results regenerated or scientific source, settings or data edited.
- Existing IMI limitations remain: raw dimensional Bias/RMSE unsupported;
  equal pair counts do not establish equal valid-day sets; dimensionless-error
  scores explicitly follow the Legacy pair-plot convention. Review before
  continuing the manual. No staging, commit or push.

## Japanese Matchup manual (2026-10-24)

- Added MANUAL.md Sections 2.4.0–2.4.2: spatial model-discharge extraction,
  standardized station metadata/model-map inputs, sample settings, GrADS/NetCDF
  choice, ID joins and missing allocations, output schemas and read-only checks.
  Earlier sections, including the uncommitted Section 2.3 draft, are preserved;
  no Section 2.5 was started.
- Inspected both Matchup wrappers, extraction/grid/time/publication helpers,
  shared settings and the model-format reader. Corrected English Matchup README
  examples from input catalogues to processed/stations.csv, documented the three
  required metadata columns and missing-coordinate policy, made optional text
  outputs explicit, and aligned the production example with t11/shared settings.
  Current CTLs have 11,323 labels; removed the stale 10,000-label current claim.
- Read existing local outputs only: all three 1990 experiments have 100 summary
  rows marked extracted, valid counts of 365 and discharge arrays of 365 x 100.
  Saved NetCDF IDs match summary extracted-row order; times are cama-end
  1990-01-02 to 1991-01-01. No observation/model flow values were compared and no
  extraction correctness or generic station-allocation success is inferred.
- Verified paths/defaults, output names, local links/fences, Python CLI help,
  shell/example syntax and unchanged other manual sections. Source hashes and
  existing model/Matchup file sizes/mtimes are unchanged. Existing untracked
  Matchup outputs and prior Models documentation edits are preserved.
  No pytest, extraction, regeneration, algorithm/data edit, commit or push.
  Review this section before continuing the Metrics manual.

- Pre-commit review (2026-10-24): the owner authorized committing and pushing
  the Section 2.3/2.4 documentation, related Models/Matchup READMEs and this log.
  The supplied sample-download access information remains marked for review
  before public manual distribution. Earlier read-only checks were not rerun
  as scientific tests. Only these four documentation files are included;
  existing untracked Matchup sample outputs are excluded. No datasets/code edits.

## Japanese model-output manual (2026-10-24)

- Added MANUAL.md Sections 2.3.0–2.3.4 only: externally supplied GrADS/NetCDF
  data, experiment layout, optional CTL generation and NetCDF conversion,
  explicit time conventions, metadata checks and preparation for Matchup.
  Preserved Sections 2.1/2.2 and did not start 2.4. The supplied Dropbox link
  could not be accessed through the browsing tool; no sample was downloaded.
  The draft flags owner approval before public disclosure of the access details.
- Inspected all four Models wrappers, both Python implementations, Matchup
  readers/wrappers, settings and Git rules. Git tracks six sample CTLs and no
  model binary/NetCDF files. Local files exist for Full/Kine/NoFLD in 1990;
  metadata-only reads found six NetCDFs with 365 x 720 x 1440 arrays and cama-end
  times 1990-01-02 to 1991-01-01. No flow/elevation array comparison was performed.
- Updated English Models README active examples/defaults and corrected stale
  converter script names, parallel-job settings and cloud-checkout claims.
  Current tracked CTLs describe 11,323 labels for 1990-2020; sample s01 defaults
  generate 365 labels for 1990. The historical 10,000-label verification remains
  explicitly historical. Long CTLs do not prove availability of later binaries.
- Explicit cama-end applies +1 day during conversion/direct GrADS extraction;
  daily Metrics applies its known -1-day correction. ctl retains source labels
  and does not infer custom interval-end semantics. The manual documents this
  boundary without adding time shifts or claiming generic NetCDF compatibility.
- Validation is limited to current metadata/file inspection, Python CLI help,
  shell syntax, local links/fences, unchanged other manual sections and diff
  checks. No pytest, CTL generation, conversion, allocation, model execution,
  dependency installation or sample regeneration was performed. Source/config
  hashes and model-file size/mtime records were preserved. No commit/push.

## Japanese map-preparation manual (2026-10-24)

- Added Japanese MANUAL.md Sections 2.2.0–2.2.4 after inspecting current map files,
  wrappers, Python readers, shared settings and archived upstream allocation
  documentation/scripts. Defaults for both sample and long-period map resources
  are present; ordinary users can use the distributed mask/allocation table.
  Added the owner-specified existing observation PNG to Section 2.1.3 by a
  relative Markdown reference, with its diagnostic counts and log-flow caption.
  No new Section 2.3 or other manual section was written.
- Updated map/Observation/Matchup English READMEs incrementally. The inspected
  map shell currently uses `OVERWRITE=true`; corrected the README's false value
  and emphasized optional regeneration and how to preserve outputs. The current
  observation entrypoint propagates `main()` through `sys.exit`, so removed its
  obsolete zero-exit warning and the superseded rejection of the supplied figure.
  These are documentation corrections; no source changes were made.
- AllocRiverGauge references confirm high-resolution allocation/QA and subsequent
  CaMa-grid reallocation. The actual coarse-grid wrapper is
  `legacy/AllocRiverGauge/map/glb_15min/src_param/t01-alloc_flow_gauge.sh`.
  Its archived output header/order differs from the current strict Matchup
  format; a header-only rename is insufficient, and no automatic adapter exists.
  The distributed allocation table equals the retained original map table but
  differs from the archived tool's sample; its exact historical producing run
  is not established. Custom allocations require explicit format verification.
- Read-only inspection found allocation rows for all 100 standardized sample
  IDs; this is not a validation of geographical allocation or model extraction.
  Checked file existence, current defaults, references, unchanged other manual
  sections, Markdown fences and whitespace. No test suite, allocation, sub-basin
  regeneration, observation processing or plotting was run. The existing PNG,
  source code, CTLs and geographical resources were not edited by this task.
- Next: review Section 2.2 and the embedded observation figure. Continue Section
  2.3 only after review; custom-allocation format support remains separate work.
  No staging, commit or push was requested or performed.

## Independent model and visualization map resources (2026-10-24)

- Model grids/allocation now use `MODEL_MAP` / `MODEL_MAP_DIR`, defaulting to
  `map/cama-flood/glb_15min/`. Benchmark backgrounds use `VIS_MAP` / `VIS_MAP_DIR`,
  defaulting to `map/visualization/cama_glb_15min/`. Sample and production
  wrappers follow these roles; explicit directory overrides remain independent.
  `MODEL_MAP_PARAMS` replaces the generic settings name `MAP_PARAMS`. Existing
  Python `--map-dir` / `--map-params` aliases and output schemas are retained.
- Copied nine existing model-map files and eight visualization files, including
  the validated sub-basin binary/CTL/JSON. All 17 destination byte counts and
  SHA-256 hashes match their sources; native binary dimensions, CTLs and mask
  metadata are verified. `docs/map_migration_inventory.json` records exact names,
  hashes, sizes, previous tracking status and destinations. Original
  `map/glb_15min/` files are retained; no reference sub-basin regeneration occurred.
- Exact-file `.gitignore` exceptions make both approved maps trackable, including
  the visualization reference mask. User-added files, new maps, figures, backups
  and caches remain ignored. Temporary probes in both directories confirmed this
  and were removed. The largest file is 8,294,400 bytes. Dry-run staging showed
  exactly the 17 map copies; the Git index remains unchanged.
- Map preparation stays at `map/s11-subbasin_map.sh`; regeneration is optional,
  defaults to overwrite disabled, and repository model-map directories are
  rejected as preparation/background/figure targets. Observation diagnostics
  retain Cartopy/Natural Earth and require neither map dataset.
- Metric functions, extraction/allocation arithmetic, selection/weighting and
  sub-basin segmentation are unchanged. Robinson and Plate Carree rendering of
  synthetic station results over the original versus migrated real background
  is pixel-identical; temporary PDFs were generated without changing existing
  benchmark outputs. All 128 protected original-map, observation and manual
  files match their task-start hashes, including pre-existing owner edits.
- Test maintenance points the CTL test at the actual sample wrapper and replaces
  removed station-selection shell references with the supported Python CLI.
  Full-extent layout tests explicitly disable optional zoom and test the current
  68% colorbar width including extension tips. Global wrapper smoke tests use the
  distributed map. The existing negative panel gap and all plot settings are
  unchanged. The previous tiny-regional-fixture layout failure and old extent
  expectations were reproduced against unmodified HEAD before test updates.
- Final targeted run: **338 passed, 3 deselected**, with one expected daily
  date-label-tolerance warning. Executed modules: `test_settings`,
  `test_map_resources`, `test_station_metadata_workflow`, `test_subbasin`,
  `test_generate_ctl`, `test_matchup_extraction`, `test_matchup_grads`,
  `test_metrics_map_pdf`, and `test_station_selection`. The three historical
  sample-fixture cases failed on missing files in the initial run and were
  explicitly excluded from the final run, not claimed to pass. Initial obsolete
  wrapper/layout test failures were corrected as described above. Shell syntax,
  Python AST, tracked-source whitespace and exact-file ignore/dry-run checks
  passed. Original CTL whitespace is preserved with the input bytes.
- Remaining limits: historical GRDC_sample/NAT/LEV fixture files are unavailable
  for three legacy tests. Actual long-period production runs were not executed.
  Model extraction retains its verified-global-domain restriction. Very narrow
  regional visualization extents can still conflict with the existing negative
  global panel spacing; no new regridding or layout algorithm was introduced.
- Next: review this refactor before publication or continuing the Japanese
  manual. No manual sections, source observation records, or existing scientific
  products were regenerated; no staging, commit or push was performed.

## Current implementation

| Component | Status |
| --- | --- |
| GRDC daily ASCII parser and converter | Implemented in `observation/scripts/`; produces `discharge.nc`, `stations.csv`, and `metadata.yaml` per product. |
| Shared daily schema, writer, and validation | Implemented as v0.1; further validation gaps are listed below. |
| GRDC observation diagnostics | Implemented: four coverage/discharge maps and a station-statistics CSV; this is not model-performance evaluation. |
| Observation directory refactor | Completed for code, sample support files, wrappers, and documentation. Shared Python code remains in its original location. |
| GRDC sample | Default GRDC_dummy workflow retains 100 requested stations with 99 available real raw files; the missing raw file is reported. The existing 20-station GRDC_sample is preserved. Designated sample files are trackable subject to hygiene exclusions. |
| LamaH and CAMELS converters | Not implemented. LamaH has a reserved data location. |
| Irregular satellite-observation profile | Planned; detailed storage and validation contract not finalized. |
| Cross-product duplicate-station matching | Planned; products are not automatically merged. |
| CaMa-Flood model format conversion | Implemented with explicit source/destination dataset roots. NetCDF is the standard downstream model format; binary input conversion remains optional preparation. |
| Gauge allocation and observation-space model extraction | Spatial discharge extraction using existing global allocations is implemented, with parallel dataset/experiment paths, explicit observation-product filenames and independent product-safe reruns. New allocation, regional transforms and downstream temporal matching are not implemented. |
| Daily discharge temporal alignment and metrics | Implemented: all observation stations retained, 14 legacy metrics, coverage counts/rates, shared CSV/NetCDF results and optional matched series. |
| Station Improvement Index | Implemented in s12: one baseline, multiple comparisons, exact station joins and versioned Legacy score transformations; 12 supported metrics, two dimensional errors explicitly unsupported. |
| Daily hydrograph PDF | Implemented in s13: multiple simulations, saved absolute metrics/IMI, 1/2/4/6/12 layouts, metadata/metric/IMI sorting and shared daily alignment. |
| CaMa-Flood sub-basin maps | Implemented: independent visualization grid, validated int32 mask/CTL/JSON with outlet areas and two final PNGs; no station assignment or metric aggregation. |
| Global Metrics/IMI PDF | Implemented in s14: saved station results, shared map background/scales, multiple comparisons and common/all-valid display; no spatial aggregation. |
| Metrics/IMI empirical CDFs | Implemented in analysis s21: Metrics-based v2 availability/model selection, per-metric common finite sets, two-page PDF, saved s12 IMI or raw delta, 33/50/68 percentiles and exact station provenance. |
| Drainage-area Metrics/IMI boxplots | Implemented in analysis s23: observed/model/fallback areas, fixed/quantile classes, saved IMI and one landscape 12-axis page with auditable box statistics. |
| Station-level Metrics scatter | Implemented in analysis s22: six paired-score panels, shared finite station sets, raw improvement statistics, three axis modes and reconstructable CSV/JSON. |
| Score table performance summary | Implemented in analysis s12: inherited observation selection, model-presence sets, 12 metrics, stationwise C1/C2/C3 and finite-value medians with per-cell counts. |
| Portable L1/L2/L3 benchmark evaluation | Daily metrics, observation selection and score table medians are implemented; spatial aggregation, rankings and a full Q/WSE/WSA workflow remain unimplemented. |
| Development status maintenance | This summary is maintained in `docs/development_status.md`; `AGENTS.md` requires review and updates before every commit. |

The agreed data locations are:

```text
observation/
  discharge/
    GRDC_2019/                 # private full dataset, ignored
    LamaH/                     # future independent source
  sample_discharge/
    GRDC_dummy/                # default: 100 requested, 99 available real raw files
      grdc_ids.txt             # requested station IDs
      stations_selected.csv    # explicit selection and metadata provenance
      raw_day/                 # unchanged real source records
      processed/               # standardized observation products
    GRDC_sample/               # preserved 20-station sample and helper
      raw_day/                 # owner-approved raw sample
      processed/               # three owner-approved standardized sample files
      figures/                 # approved sample diagnostics, trackable
  scripts/                     # shared processing package
```

Full data directories are local storage locations, not Python packages. `.gitignore` excludes production records under `observation/discharge/`; its existing README and LamaH placeholder are explicit exceptions.

## Agreed decisions

- Separate observation preparation, model preparation/allocation, spatial extraction and benchmark evaluation. `matchup/` performs spatial extraction only; `metrics/` implements daily temporal matching, paired validity and station metrics. Station filtering and cross-model evaluation remain downstream. Keep model-grid indices and study-specific selection filters out of standardized observation products.
- Preserve the daily v0.1 contract: `discharge(time, station)` as float32 in `m3 s-1`, original station IDs as strings, actual dates, and station metadata aligned with NetCDF station order. Preserve leading zeros in identifiers.
- Treat the GRDC missing sentinel as missing, retain genuine zero discharge, and preserve other negative values during conversion. Do not interpolate, fabricate time bounds, or silently filter records.
- Keep products independent. Future source parsers should share writing and validation interfaces without merging potentially duplicate stations implicitly.
- Keep `observation/scripts/` and its existing `scripts` package name. Shell wrappers stay directly under `observation/`.
- Resolve wrapper-relative paths from the wrapper directory before checking inputs. Edit explicit settings at the top of the current workflow wrappers. Absolute paths and paths containing spaces are supported.
- Preserve scientific calculations and output encoding during structural refactoring. Separate numerical corrections from compatibility changes and obtain explicit approval for scientific changes.
- Treat the legacy implementation as a comparison reference, not as proof that every route or metric is correct. Distinguish L1 observation-space time series, L2 location-level performance metrics, and L3 model comparisons.
- On 2026-10-19, the owner approved repository upload of the existing 20-file raw GRDC sample at the new sample location. The owner subsequently extended approval to the same sample's standardized `processed/discharge.nc`, `processed/stations.csv`, and `processed/metadata.yaml`. That initial narrow exception was superseded by the owner-approved recursive observation, matchup and metrics sample policy on 2026-10-20. Production archives remain excluded. Retain GRDC provenance and reuse notices. Automated parser and overwrite tests use synthetic observations.
- Copying replaced the earlier local-symlink approach. Do not remove data or rewrite history as part of ordinary refactoring. Commit, push, and merge require explicit instructions.

## Validation completed

The following results were obtained during the observation refactor, before this documentation update:

| Check | Result and scope |
| --- | --- |
| Existing converter tests | 2 passed: gaps, zero flow, missing sentinel, preserved negative flow, string IDs, metadata checks, and duplicate dates. |
| Added portability tests | 7 passed: converter/map wrappers from the repository root, observation directory, and an unrelated directory, plus the relocated sample helper. Inputs and outputs were synthetic and included paths with spaces. |
| Complete observation test suite | 9 passed. Pytest was supplied in a separate task directory; the existing Python environment was not modified. |
| Pre/post output comparison | Synthetic results matched for scipy NetCDF3 and netcdf4 NetCDF4: decoded data, deterministic attributes, discharge encoding, station CSV, YAML, and diagnostic statistics. Creation timestamps were excluded. |
| Protected-content comparison | Processing Python modules and the original raw records were unchanged during the refactor. Sample copies matched their sources by SHA-256. |
| Shell syntax and whitespace | Observation wrappers and setup script passed shell syntax checks; `git diff --check` passed. |
| Legacy static inspection | 23 of 28 Python files parsed under Python 3; 5 had syntax errors, including 1 in `src/tmp/`. All 8 legacy shell files passed syntax checks. |
| Legacy metric spot check | A synthetic test confirmed that the current `_RM` transformation leaves a mean offset between series. |

The preferred `h5netcdf` backend was unavailable during that validation and was not tested. Passing observation tests does not validate model extraction, legacy metrics as a whole, or end-to-end Q/WSE/WSA evaluation. For that earlier documentation-only update, required sections, absence of machine-specific paths and observation records, and `git diff --check` were checked. Numerical tests were not rerun for that earlier update because no runtime code changed; subsequent cloud checks are recorded below.

## Codex Cloud work log (2026-10-19)

### Environment setup on the original master revision

- Initial cloud onboarding used `master` at `93ddd2764fb28abc6395b2a5e5ac07a67e9a92f1`, before switching to `codex/observation-refactor`. Results from that revision must not be confused with validation of the refactored branch.
- Created an isolated Python 3.12 virtual environment in the ignored `.venv/` directory. Installed the declared requirements plus scipy for the existing NetCDF3 tests and matplotlib for observation diagnostics. `python -m pip check` passed. The Conda-only setup helper was not modified; cloud installation used the virtual environment directly.
- Verified read-only GitHub access using the platform's existing authentication. No additional credential was requested.
- On that original revision, ordinary pytest collection failed on obsolete observation imports. With explicit import aliases confined to a separate validation process, both existing tests passed. Synthetic two-station checks also verified compressed h5netcdf output, CSV and YAML generation, string IDs, gaps, missing sentinels, retained zero and negative flow, offline map generation, and diagnostic statistics.
- Confirmed that the original converter wrapper required the observation working directory. This finding applies to the original master revision; the refactor subsequently corrected the wrapper paths and test imports.
- Repeated the installation successfully and saved complete `install_script` and `start_skill` instructions in the cloud environment configuration draft, including the tested dependency versions. Those saved instructions and auxiliary validation helpers were prepared against the original layout and must be updated before reuse with the refactored layout. Draft persistence does not establish publication or restoration in a new task.
- Setup helpers, version constraints, writable caches, and synthetic validation outputs were kept outside tracked source files. Temporary synthetic records were removed after checks. No genuine GRDC records were used for these checks, and no tracked repository files were changed during onboarding.

### Refactored branch review and current validation

- Switched to `codex/observation-refactor` at `8e294f2` and reviewed this development summary and the branch's `AGENTS.md`. The branch includes the observation layout refactor, portability tests, and legacy reference implementation.
- In the prepared cloud virtual environment, `python -m pytest -q tests` completed with **9 passed**. Unlike the earlier master-only checks, this run used the branch's normal test imports without compatibility aliases. It exercised the existing synthetic converter and wrapper tests, including conversion and plotting with the installed dependencies.
- An unrestricted `python -m pytest -q` failed during collection because it also discovered `legacy/bench_v1/src/tmp/sub_visual_dis_test.py`, which contains Python 2 `print` syntax. Use the explicit `tests` target for the modern observation suite until test discovery is configured separately. No legacy code or test configuration was changed for this documentation task.
- The documentation update was checked with `git diff --check` and a review of the staged file list. Only this work log was edited; no application logic, tests, dependency declarations, raw observations, generated data, or figures were added.
- Cloud validation does not establish full-sample coverage, legacy model extraction or metrics, or an operational end-to-end Q/WSE/WSA benchmark. The unresolved issues and scientific review requirements below remain in effect.

## Approved standardized GRDC sample (2026-10-19)

- The owner requested GitHub upload of the converted observation sample in addition to its existing raw data. Extended the explicit inclusion policy in `AGENTS.md` and README files to the same 20 gauges' `observation/sample_discharge/GRDC_sample/processed/discharge.nc`, `stations.csv`, and `metadata.yaml`. Retained source/reuse restrictions and limited approval to these three outputs. Other products, full archives, figures and auxiliary processed files remain ignored.
- No existing converted observation NetCDF was present. Generated the three outputs with the unchanged `scripts.convert` module, h5netcdf backend and product version `sample`. All original dates/observations are retained, rather than limiting data to the catalogue selection period.
- NetCDF4 contains 20 stations over 52,817 daily labels from 1874-11-01 to 2019-06-10, with float32 discharge in `m3 s-1` and compression level 4. The valid-observation count is 534,288. This common time span does not imply every station has data on every date.
- Independently parsed all 20 original ASCII files and compared every valid float32 value bit-for-bit and every missing mask with NetCDF. Confirmed unique IDs, exact CSV/NetCDF station ordering, counts, sample-list membership, retained license notices and no workstation paths in output metadata. Generated file sizes: `discharge.nc` 1,980,473 bytes; `stations.csv` 3,653 bytes; `metadata.yaml` 250 bytes.
- Validation: **9 observation tests passed**, followed by the **full suite with 117 tests passed**, using the existing development environment and `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`. Ignore-rule/candidate checks allowed exactly the three standardized sample files and kept full archives, other samples, auxiliary outputs and figures excluded. Whitespace checks passed. No converter code, raw observations, model/map data or matchup results were modified.

## Model format converter (2026-10-19)

- Added `models/scripts/grads_to_netcdf.py`, `models/s01-convert_grads_to_netcdf.sh`, and `models/README.md`. Existing model samples were not reorganized or converted.
- The converter parses the supported daily CTL subset, including VARS offsets, LINEAR grids, UNDEF, annual templates, byte order, and yrev. It handles a single multi-year binary as well as yearly files and interleaved single-plane variables. Unsupported constructs, unknown variable metadata, and ambiguous byte order fail explicitly.
- Float32 planes are streamed without quantization. Output uses unlimited time, north-first latitudes, increasing longitudes, native-style variable metadata and `cell_method`, configurable DEFLATE, and annual names. Temporary-file replacement protects existing outputs on failure.
- The Python CLI requires an explicit time interpretation: literal CTL labels or the CaMa interval end one daily step later. Selection and annual filenames follow original CTL label years; year-end timestamps may belong to the next calendar year. The wrapper explicitly selects interval-end timestamps for its standard sample defaults.
- Single-field CTLs are automatically selected when no input name is supplied. Multi-field CTLs default to the output variable name and require an explicit mapping when names differ. A user-supplied binary-template override supports another variable only when the shared grid/time/layout is known to be appropriate. The supplied local sample has only an outflw CTL and one year of data; no five-year sample was found.
- `.gitignore` now allows model utility code and documentation while keeping sample archives and generated products excluded. Added netCDF4 to the declared dependencies; no package installation was needed for this implementation.
- Added `pytest.ini` with `testpaths = tests`, resolving accidental discovery of archived Python 2 scripts during ordinary root-level pytest runs. Archived scripts remain unchanged.
- Historical validation before the simplified wrapper interface: **60 tests passed** (51 model-converter cases plus the existing 9 observation tests). Tests cover endian/yrev combinations, float32 bits and signed zero, missing sentinels, leap years and year boundaries, multi-variable and multi-year offsets, explicit metadata/time choices, invalid CTLs and file sizes, bounded reads, atomic failure cleanup, and wrapper CLI overrides from multiple working directories. Shell syntax and whitespace checks passed.
- The real local outflw sample passed inspect-only CTL/file-size validation for its 2001 1440-by-720 daily grid. Full sample conversion and comparisons against native model-written NetCDF were not performed. Tests use synthetic inputs and no restricted observations.
- Differences from native output are documented: annual reference epochs, explicit proleptic Gregorian calendar, provenance, chunk/shuffle settings, CTL-derived fill value, and filenames without an experiment tag. No model-performance metrics or observation algorithms were changed.

### Shell readability and guidelines (2026-10-19)

- Added general shell-script conventions to `AGENTS.md`: researcher-editable explicit settings, labeled USER SETTINGS / DIRECTORY SETTINGS / RUN sections, descriptive uppercase variables, arrays, quoted paths, basic error handling, and scientific work in Python.
- The updated branch already contained the requested editable-settings wrapper. Supplemented its settings display with the CTL field/path, compression, time convention, and Python executable; updated `models/README.md` to remove obsolete shell CLI/environment override instructions. The Python converter, tests, observation processing, and legacy code were unchanged.
- Historical cloud validation after the shell readability update: `bash -n models/s01-convert_grads_to_netcdf.sh` and `git diff --check` passed. The existing suite completed with **58 passed and 2 failed**. Both failures are parameterizations of `test_shell_cli_overrides_and_working_directory`, which still pass obsolete shell overrides and consequently reference the absent default sample CTL. These tests were updated in the subsequent single-field selection change below; the historical 60-pass result above is not the current result.
- Separate synthetic checks edited only the USER SETTINGS in temporary wrapper copies, exercised single-year outflw with `cama-end` and multi-year sfcelv with `ctl`, and verified derived paths containing spaces from different working directories. Output data, coordinates, times, and variable metadata matched direct Python CLI output. No actual sample archive was available in this cloud checkout.

### Single-field selection and CTL prerequisites (2026-10-19)

- The converter automatically selects the sole CTL field when the input name is omitted or empty. Explicit names are still validated; multiple fields still require a matching output name or an explicit input mapping.
- The wrapper defaults to an empty INPUT_VARIABLE, documents the mandatory pre-existing CTL, and checks its existence before creating output directories. Successful conversion prints the output directory and annual NetCDF paths.
- Updated the root and model READMEs and replaced obsolete shell override tests with temporary USER SETTINGS copies. Tests exercise automatic and explicit selection, multiple fields, both working directories, paths with spaces, and missing CTLs. No model archives were converted or changed.
- Local validation in the existing development environment: the full suite passed with **65 passed** using `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`; shell syntax and `git diff --check` also passed. Outputs were synthetic. Native model-output comparison remains outstanding.

### Sequential experiment/variable batches (2026-10-19)

- The shell wrapper accepts space-separated EXPERIMENT and VARIABLE settings and converts their Cartesian product sequentially, with experiment order first and variable order second. Single-name settings remain supported. Each combination resolves its own CTL and output directory and reports saved paths.
- All combinations share INPUT_VARIABLE, years, compression, and time convention. Missing CTLs or conversion errors stop the batch, preserving earlier completed files; overwrite protection is unchanged.
- Updated the model README with batch settings and required per-variable CTLs. Synthetic integration tests verify two experiments by two variables, actual values and units, execution order, paths with spaces, multiple separating spaces, both working directories, and stopping after a successful first item when the next CTL is missing.
- Current validation: **59 model-converter tests passed** with `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider tests/test_model_conversion.py` in the existing development environment. Shell syntax and `git diff --check` passed. The full-suite 65-pass result above predates this batch update; observation tests were not rerun for this shell-only behavior change. Actual model archives were not converted.

### Local conversion verification and commit preparation (2026-10-19)

- The current wrapper settings select `glb_15min_nat glb_15min_lev` and `outflw sfcelv`. Synthetic wrapper tests now match setting names rather than particular defaults, preserving researcher-editable settings.
- Inspected four local NetCDF4 outputs under `models/sample_cmf_v430_1yr_nc/sample_cmf_v430_1yr/`, covering both experiments and variables. Each contains 365 float32 planes on a 720-by-1440 grid, with native discharge/water-level units and `cama-end` timestamps from 2001-01-02 through 2002-01-01.
- For every output, compared all grid cells on records 0, 182, and 364 against the corresponding original binary plane using the CTL field order, byte order, and row orientation. All twelve planes matched bit for bit. This sampled comparison does not establish equality of every daily record or equivalence to native model-written NetCDF.
- Commit-preparation validation after adapting tests to the current batch settings: **59 model-converter tests passed**; shell syntax and whitespace checks passed. The observation suite was not rerun.
- Source archives and generated NetCDF remain ignored and are excluded from the commit. No observation data are added or modified.

## Selected CaMa-Flood map tracking (2026-10-19)

- Replaced the blanket `map/` exclusion with a default-deny contents rule and an explicit allowlist for `map/glb_15min/`: `params.txt`, `mapdim.txt`, `GRDC_alloc.txt`, `GRanD_river.txt`, `GRanD_small.txt`, `nextxy.bin`, and `nextxy.ctl`. The owner authorized including these seven files and subsequently requested commit and push.
- The exceptions follow global binary exclusions, so `nextxy.bin` is eligible. It is 8,294,400 bytes (7.91 MiB). Other map files, auxiliary subdirectories, and future maps remain ignored until explicitly approved. Model and observation ignore rules are unchanged.
- Validation: inspected 14,254 map files and verified exactly seven eligible paths, with all 14,247 remaining files ignored. Checked `git check-ignore`, untracked candidates, file sizes, and the staged-file list; confirmed model data, private/generated observations, secrets, and unapproved future-map paths remain ignored. Configuration/documentation whitespace checks passed. Imported map text retains original trailing whitespace; all seven staged map files were verified byte-for-byte against local originals. No scientific code or map contents were modified; application tests were not rerun for this tracking-only change.

## Matchup Step 1: discharge extraction (2026-10-19)

- Added `matchup/scripts/extract_discharge.py`, the researcher-editable `matchup/s11-GRDC_dummy_extract.sh`, `matchup/README.md`, and `tests/test_matchup_extraction.py`. Updated the root README and ignored all generated `matchup/output/` products. The matched directory is reserved and remains empty.
- Station selection uses `stations_selected.csv` (`grdc_no`, latitude, longitude); standardized `station_id` CSVs also work. Original digit strings and order are retained. Missing allocation IDs are reported and excluded; duplicates, malformed IDs, invalid requested cells and ambiguous secondary pairs fail explicitly. No area, availability or geographic filtering is introduced.
- Verified that the current 14-column allocation table matches the legacy table byte-for-byte. Allocation indices are 1-based, west-to-east/north-to-south. Two allocated discharge cells are summed, following the legacy Python/Fortran rule. Full valid grid bounds include the last row/column, consistent with the legacy Python NetCDF reader; the Fortran multi-station strict-boundary bug is not replicated. Legacy statistical, geographic and large-value filters are not applied.
- Global model coordinates must match `params.txt` and `mapdim.txt`; reversed/shifted coordinates and regional grids are rejected rather than inferred or transformed. Files are ordered by actual model time and checked for metadata consistency, duplicates and daily gaps. Annual epochs may differ; timestamps are re-encoded without a shift. Source masks/nonfinite cells remain missing; a two-cell sum needs both cells.
- Output is `matchup/output/extracted/<DATASET>/<EXPERIMENT>/discharge_sim.nc`, with float32 discharge, string IDs, station coordinates, original allocation indices, input paths and experiment/time provenance. Default-on station text is written from the same extracted array. Existing nonempty output directories are refused; a temporary directory prevents publication of incomplete runs. No observation discharge is read or stored.
- Validation in the existing development environment: **40 new synthetic tests passed; the full suite passed with 108 tests** using `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`. Shell syntax and whitespace checks passed. Coverage includes single/two-cell rules, both boundary indices, invalid/missing/duplicate allocations and IDs, coordinate orientation, multiyear epochs, time gaps/overlaps, metadata differences, missing-data propagation, float32/text parity, cleanup and separate shell experiment outputs from different working directories.
- Actual local end-to-end run: invoked the wrapper from an unrelated working directory against converted 2001 `glb_15min_nat` discharge and the existing 20-station list. Found and extracted **19 stations**, excluding one absent allocation ID, for **365 records**. All **6,935 station/day values** matched original binary float32 bits with identical missing masks in an independent read-only comparison. All station text values round-tripped; numeric time coordinates, epoch and calendar matched the input NetCDF. Generated NetCDF/text remain ignored. This validates the supplied sample only, not a full benchmark or the lev experiment's Step 1 extraction.
- Remaining before Step 2: specify observation/simulation temporal alignment and any downstream station-selection policy. Regional transformation, new gauge allocation, additional formats/variables, WSE/WSA and metrics remain separate work. Existing observation conversion, model conversion and map datasets were not changed. This initial implementation preceded the sample batch update below.

### Sample batch extraction and approved outputs (2026-10-19)

- Supersedes the initial wrapper output location above: `EXPERIMENT="glb_15min_nat glb_15min_lev"` now extracts both experiments sequentially. `MODEL_OUTPUT_ROOT` is the configurable parent containing experiment directories. Results are separated under `matchup/sample_output/extracted/<DATASET>/<EXPERIMENT>/`. Earlier `matchup/output/` products are unchanged and remain ignored.
- Added an always-written `station_summary.csv` containing all requested station rows and original metadata in source order, even for missing allocations. `matchup_*` columns record extraction status, exclusion reason, 0/1/2 allocated cells, valid/total record counts, timestamps and experiment provenance; `allocation_*` columns retain all 14 allocation-table fields. This is allocation/extraction reporting, not Step 2 temporal matching. Reserved column-name conflicts fail rather than overwrite source metadata.
- Confirmed and retained two-cell discharge summation. Tests exercise distinct primary/secondary cells, including different rows, secondary missing data and CSV cell counts. Default-on station text, NetCDF and CSV are generated together from the same extracted values.
- The owner explicitly authorized including the small sample outputs for GitHub verification and requested commit/push. `.gitignore` allows only the consolidated sample NetCDF, station summary CSV and station text, while keeping temporary/auxiliary files, full model archives and old outputs excluded. Repository-relative provenance avoids committing local workstation paths.
- Both real 2001 nat and lev batches completed: each requested 20 stations, extracted 19 for 365 days, and reported one missing allocation. All 20 original metadata rows were preserved in each CSV. Independent read-only checks against the corresponding original binaries confirmed all **13,870 float32 values** and missing masks; all text values and actual model timestamps matched. The 42 approved sample files total **539,942 bytes**, with the largest file **45,101 bytes**.
- Final validation: **117 tests passed** in the full suite, including **49 matchup tests** (47 synthetic cases and two portable repository-sample checks), using `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`. The sample checks use the included NetCDF/CSV/text and existing station metadata without private model archives, for GitHub/CI verification. Shell syntax and whitespace checks passed. Candidate-file and ignore-rule checks confirmed exactly the 42 approved sample products are eligible, with temporary/auxiliary outputs excluded. Scientific input data, map data, existing observation/model converters and old generated outputs were not modified. Regional extraction, temporal observation matching and metrics remain future work.

## Model dataset layout and NetCDF input standard (2026-10-20)

- NetCDF is the standard model-data format for Benchmark_v2. CaMa-Flood binary archives are source datasets; compliant NetCDF can be supplied directly without binary conversion. Default source and destination are separate: `models/sample_cmf_v430_bin/` and `models/sample_cmf_v430/`.
- The conversion wrapper now has independent INPUT_DATASET and OUTPUT_DATASET settings plus editable INPUT_DIR and OUTPUT_DIR dataset roots. Each experiment is resolved beneath those roots, with an appropriate per-variable CTL. Human-readable USER SETTINGS / DIRECTORY SETTINGS / RUN sections, year arrays, multiple experiments/variables, and existing validation/overwrite behavior are retained. No environment overrides or new configuration framework were introduced.
- Matchup defaults to DATASET `sample_cmf_v430` and MODEL_OUTPUT_ROOT `models/${DATASET}`, reading `<EXPERIMENT>/o_outflw<YEAR>.nc`. Repository-relative and external absolute roots remain configurable. The new default dataset label produces a different extraction destination from the committed historical fixtures; none of those fixtures was regenerated or overwritten.
- Updated root/model/Matchup READMEs and wrapper integration tests. Old model-output directory names occur only in historical development records and the explicit migration guidance; old Matchup sample-output names remain in immutable fixtures and their tests. There is no active special model conversion-output directory.
- Both Python scientific engines are byte-for-byte unchanged. Protected map, observation, and committed Matchup sample products also retain their SHA-256 hashes. All original local binary/CTL files retain their identity, size, and modification time; no source archives were renamed, moved, deleted, or overwritten.
- Ignore rules required no change: model datasets, generated NetCDF, and local CTLs remain ignored; reusable utilities remain tracked. Map, observation and Matchup sample-output tracking policies are unchanged.
- Synthetic validation: **59 existing model conversion tests passed before editing**; after refactoring and adding external-root/multiyear checks, **111 model/Matchup tests passed**, followed by **120 tests passed in the full suite** using `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`. Added checks cover direct external INPUT_DIR/OUTPUT_DIR edits with spaces, unchanged source files and overwrite rejection, multiyear wrapper/direct-engine parity including values/metadata/compression, and an external Matchup model root. Existing assertions and two committed-sample checks were retained. Shell syntax and `git diff --check` passed.
- Actual-data validation: the new output destination was absent before converting natural-condition outflw for 2001 into `models/sample_cmf_v430/glb_15min_nat/o_outflw2001.nc`. Compared all 365 grid planes (378,432,000 float32 cells) independently against the original binary: all bits and missing masks matched. Coordinates, every numeric timestamp, aggregation/units, fill value, and DEFLATE level 4 matched the existing conversion contract. The output is 345,706,969 bytes and remains ignored. This validates that representative conversion, not native-run equivalence or a new actual-data Matchup run.
- Local data state: the binary archive was already under the target `_bin` name. No migration was required or attempted. Only nat/outflw was generated for this task; nat/sfcelv and both lev NetCDF files still need preparation if desired. Existing-output protection will refuse the completed combination; select missing experiment/variable combinations rather than overwriting it. Other installations can point INPUT_DIR at existing originals and OUTPUT_DIR at a new destination, or use existing compliant NetCDF through MODEL_OUTPUT_ROOT. Preserve originals and validate before any separately authorized cleanup.
- Work remains on `codex/observation-refactor`. No branch creation/switch, staging, commit, push, merge, or PR creation was performed for this task. Observation processing, allocation, metrics, and new formats are outside this change.

## Unified data tracking policy (2026-10-20)

- Supersedes the narrower sample rules in the historical entries above. Shared source, scripts, configuration templates, documentation and required assets are trackable. Production dataset directories under `observation/`, `models/`, and `matchup/` are ignored by default.
- All data formats recursively under `observation/sample_*/` and `matchup/sample_*/` are eligible for tracking. Model sample directories allow small CTL, metadata, configuration and documentation files; `.bin`, `.nc` and other large binary files remain excluded. Cache, credential, temporary-file and in-progress extraction exclusions take precedence over sample exceptions.
- The seven approved `map/glb_15min/` file exceptions are unchanged. Existing `observation/discharge/README.md` and `observation/discharge/LamaH/.gitkeep` remain explicit non-data exceptions. Inspection found no tracked production data violating the policy; ignore rules did not remove any tracked files.
- Newly eligible sample artifacts are four CTL descriptors for nat/lev outflw/sfcelv and the observation sample diagnostic PNG and statistics CSV. No dataset directories, scientific algorithms, or numerical outputs were moved or altered. Model grid data and extracted station products remain separate under `models/` and `matchup/`; historical extraction fixtures retain their current names.
- Validation: all **100 Git policy checks passed**, covering the nine requested paths, recursive sample exceptions, production exclusion for each root, shared software, cache/credential exclusions and map rules. All eight actual model binary/NetCDF files remain ignored. `git add -n`, tracked-file inspection, and whitespace checks passed before staging. The index and pre-existing tracked contents outside the two policy files were unchanged during the policy task.
- Before the requested commit, this summary was updated as required by `AGENTS.md`. Existing model-layout wrapper, documentation and test changes are included alongside the tracking policy and approved sample artifacts. Current pre-commit validation: **120 tests passed** using `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`; shell syntax checks passed. Existing CTLs are included byte-for-byte, preserving their original trailing whitespace. The staged whitespace check reports eight pre-existing trailing-whitespace lines in those four CTLs; all other staged files pass.

## Matchup product layout and naming refactor (2026-10-20)

- Supersedes the historical extraction paths above. Model input and extracted output use parallel dataset/experiment hierarchies: `models/<DATASET>/<EXPERIMENT>/` and `matchup/<DATASET>/<EXPERIMENT>/`. The wrapper defaults to `sample_cmf_v430`, both nat/lev experiments and `OBS_PRODUCT="GRDC_sample"`; editable `MODEL_OUTPUT_ROOT` and `MATCHUP_OUTPUT_ROOT` support repository-relative and absolute roots, multiple experiments/years and invocation from other working directories.
- Required `obs_product` / `--obs-product` explicitly identifies output names: `<OBS_PRODUCT>_discharge.nc`, `<OBS_PRODUCT>_station_summary.csv` and `<OBS_PRODUCT>/<STATION_ID>.txt`. Names are validated as safe portable components. New NetCDF adds product identity and points to the new summary name. Existing scientific variable metadata, CSV columns and station-text headers are preserved. Changing a label alone does not add support for another observation format or variable.
- Multiple independently extracted products can coexist in one experiment directory. Any existing path owned by the requested product blocks a rerun, including stale text when text output is disabled. Reruns require a new output root or verified archival of all three product paths. Other products remain unchanged. Product-specific locks, temporary staging, no-replace file publication and rollback of this run's files handle ordinary failures. NetCDF is published last; consumers wait for completion and lock removal. Hard-link support is required. A process kill/power loss may leave partial files or a stale lock requiring inspection and manual recovery; flat-layout products cannot be published by one directory rename.
- Migrated all **42 historical files** from `matchup/sample_output/extracted/sample_cmf_v430_1yr/<EXPERIMENT>/` into `matchup/sample_cmf_v430/<EXPERIMENT>/`: `discharge_sim.nc` became `GRDC_sample_discharge.nc`, `station_summary.csv` became `GRDC_sample_station_summary.csv`, and `stations/` became `GRDC_sample/`. All copied and original SHA-256 hashes matched before any originals were removed. No extracted results were regenerated; metadata and numerical contents are byte-for-byte unchanged. The permanent migration checksum manifest is `tests/fixtures/matchup_sample_migration.json`.
- Historical files intentionally retain `model_dataset="sample_cmf_v430_1yr"`, original model-input paths, creation history, and the old NetCDF `station_summary="station_summary.csv"` attribute. This preserves truthful provenance; locate the migrated CSV using the current product naming convention rather than that historical attribute. Fresh runs use the configured dataset and new summary name.
- All original station/grid readers, allocation logic, time validation, extraction calculation and CSV-writing functions remain AST-identical. An independent synthetic before/after comparison with signed zero and missing two-cell input preserved all stored numeric bytes, masks, dimensions, variable metadata/encoding, CSV bytes and station text bytes. Only new-run product identity, summary filename linkage and creation history differ. Protected map/observation files and all eight local model binary/NetCDF files were unchanged. This task did not run a new real full-grid extraction or native-model validation.
- Baseline: **50 existing Matchup tests passed** before editing. Updated tests cover product naming, one/two-cell values and text consistency, independent nat/lev outputs, product coexistence, unsafe names, partial-output and symlink rejection, concurrent same-product exclusion, reader/publication failures and rollback, publication collisions, external roots, multiple years, verified sample bytes and Git eligibility. Final full-suite validation: **167 tests passed**, including **97 Matchup tests**, using `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`. Shell syntax and whitespace checks passed. Ten Git-policy cases verify sample eligibility, production exclusion, model binary/NetCDF exclusion and unchanged observation/map exceptions.
- Updated `matchup/README.md`, root/model references, the shell wrapper, extraction writer and tests. `.gitignore` required no changes: all new sample products are trackable, production matchup directories and temporary locks are ignored, model grid data stay excluded, and observation/map rules are unchanged. Stale runtime output references were removed; old paths remain only as documented history, preserved sample provenance and migration verification records.
- Pre-commit review confirmed all 42 migrated files match the original Git blobs, all expected samples are trackable, no production/model-grid data are included, and there are no unexpected changes. The owner subsequently authorized staging, commit and push of this refactor on `codex/observation-refactor`; the implementation-stage tests above were reviewed rather than rerun for this documentation-only pre-commit update. Temporal matching, metrics, plotting, new allocation workflows and extra physical variables remain outside this module and this refactor.

## Daily discharge metrics (2026-10-20)

- Added `metrics/s11-GRDC_dummy_daily.sh`, `metrics/README.md`, the package initializers, and reusable `align_timeseries.py`, `metric_functions.py`, `output_writers.py` and `calc_daily.py` under `metrics/scripts/`. Added `tests/test_daily_metrics.py`; updated root/Matchup documentation and Git exclusions. Existing observation, model, spatial extraction and legacy algorithms and their datasets were not modified.
- Inputs are the current standardized GRDC schema 0.1 observation NetCDF and spatially extracted discharge NetCDF, with an editable optional standard observation station CSV. Station IDs are exact strings, observation order is preserved, and every observation station remains in outputs. Metadata are joined by ID, with ambiguous IDs, duplicate rows, incompatible schemas or conflicting values rejected. Available metadata are preserved; absent labels remain empty and absent numeric metadata are NaN.
- The evaluation period uses inclusive daily date labels. Declared `cama-end` endpoints map to the previous day. The owner-approved daily tolerance accepts unconfirmed clock/timezone differences strictly under 24 hours within the same resulting date label; `ctl` or absent details use original calendar-date labels with a recorded assumption. No adjacent-day search or guessed full-day correction occurs. Duplicate resulting daily labels, reversed axes, unsupported explicit conventions and non-`proleptic_gregorian` calendars still fail. No common UTC averaging window is fabricated and no subdaily resampling is added.
- Central evaluation validity is finite, unmasked `0 <= Q <= 1e9`, preserving zero. Negative or larger finite values are invalid only for evaluation and separately counted. Fill values/masks and nonfinite values remain missing. Every metric and both means use the same jointly valid daily samples. Counts and missing rates use the complete requested date denominator, independently for observations, simulations and pairs; absent model stations have zero valid simulation/pair counts and explicit status.
- All 14 legacy mathematical definitions and their ordering are implemented, including ratio-valued pc/rv metrics, observation-mean normalized RMSE, population standard deviations, original 2009 KGE, and the common-minimum RM shift. Float64 accumulation/output avoids reproducing legacy float32 result rounding. Zero denominators, constants, no pairs, one pair and nonfinite intermediate results produce NaN only for undefined statistics; defined values remain available. No -999 result sentinel or station-level zero-mean rejection is used. Status/reason fields distinguish missing model stations, no pairs, insufficient pairs and partially undefined metrics.
- Outputs mirror the model/Matchup dataset and experiment hierarchy. For each product, `<OBS_PRODUCT>_daily_metrics.csv` and `.nc` share one calculated station table; metadata, coverage, means, metrics and status agree. Optional `<OBS_PRODUCT>_daily_matched.nc` (OFF by default) stores physical dates, independently valid observations/simulations, paired-valid flags and metadata. Source files, source metadata/licenses, historical dataset identity, evaluation/time/validity policies and definition version are recorded.
- The readable Shell exposes experiment/product/period/Python and input/output roots, supports multiple experiments and external or repository-relative paths, and works from another working directory. Product/scale-specific locks and no-replace publication preserve unrelated products. Existing CSV, metrics NetCDF or matched NetCDF blocks a rerun; use a new root or verified archival of all three product files. Hard-link support is required. Process termination can leave partial files or stale locks requiring inspection and recovery, as documented.
- Actual sample execution: ran the Shell from an unrelated working directory for both `glb_15min_nat` and `glb_15min_lev`, evaluating 2001-01-01 through 2001-12-31. Each produced 20 observation rows, 19 station-ID model matches with valid pairs, and one missing-model station retained with undefined metrics. Each station's expected count is 365. Both CSV/NetCDF pairs are under `metrics/sample_cmf_v430/<EXPERIMENT>/`; no optional matched time-series files were generated. No private gridded model archive was needed and no new spatial extraction was performed.
- Independent real-sample verification decoded source dates and IDs separately and compared all 14 statistics at the 19 paired stations in each experiment with original legacy functions on valid float64 pairs: **532 comparisons passed**, within 1e-12 relative/absolute tolerance, and CSV/NetCDF values agreed. This establishes the supplied sample's daily metrics, not full published benchmark reproducibility, station selection or cross-model aggregation.
- Automated tests cover independent plain-Python formula references, controlled legacy float64 and float32 comparisons, KGE/RM definitions, validity thresholds, masks/zeros, degenerate series, exact IDs/order, duplicate and missing stations, date boundaries/leap days, ambiguity rejection, missing-rate denominators, metadata joins, CSV/NetCDF parity, optional matched output, multiple products/experiments, publication failures, safe reruns and Shell portability. Final validation: **251 tests passed** in the full suite, including **84 new metrics tests** (82 synthetic/configuration/Git-policy cases and two repository-sample cases), using `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`. Controlled float64 legacy calculations matched within 1e-13 and legacy float32 storage matched within 1e-6 relative / 1e-7 absolute tolerance. Shell syntax and whitespace checks passed.
- Git policy (updated by owner): shared code/docs/config/assets and every file recursively under `metrics/sample_*/` are trackable, including CSV, NetCDF and optional matched series. Production metrics directories remain ignored; caches, credentials, temporary files and locks stay excluded within samples. Existing observation/model/Matchup/map exceptions are preserved. No branch creation/switch, staging, commit, push, merge or PR was performed.
- Remaining decisions: specify additional explicit model date conventions/calendars or cross-date alignment beyond the approved sub-24-hour daily-label tolerance; approve scientific changes separately if replacing the legacy RM definition or reconciling paper/code differences. Other temporal scales, station filtering, C1/C2/C3, rankings and plotting remain future work.

## Metrics sample tracking and daily clock tolerance (2026-10-20)

- The owner extended the Matchup Git policy to metrics: track shared software and all `metrics/sample_*/` formats recursively; ignore production datasets and hygiene artifacts. `.gitignore` ordering was checked so sample NetCDF overrides global binary exclusions while locks/caches/secrets remain ignored. `AGENTS.md` and current README guidance reflect this authorization. The four existing nat/lev metric files are now eligible for tracking; their contents were preserved.
- Daily alignment accepts unconfirmed clock/timezone offsets strictly shorter than 24 hours within the same resulting date label. Known `cama-end` correction remains exactly one day. `ctl`, absent/empty or `not_provided` conventions retain source daily labels without guessing a day correction. Missing/unconfirmed observation clock interpretation is tolerated when the GRDC daily schema is valid. Assumptions generate a diagnostic warning and are recorded with alignment rules, non-midnight record counts and policy version in metrics and optional matched provenance.
- The tolerance does not implement nearest-date search, infer extra full-day shifts, or aggregate genuine subdaily records. Duplicate resulting dates, invalid chronology/calendars and unsupported explicit conventions still fail. Existing midnight/cama-end sample numbers and all metric/validity formulas are unchanged.
- Added checks for subday offsets from one second through 23:59:59, missing clock details, ctl/date-label assumptions, full-day non-correction, duplicate daily labels and recursive Git exceptions. Current validation: **275 tests passed** in the full suite, including **108 metrics tests**, using `PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`. Earlier 251-test results above describe the initial implementation. Separate nat/lev reruns in temporary output roots produced CSV files byte-identical to the existing samples and verified the new alignment provenance; existing four sample files were left unchanged. `git check-ignore -v`, `git add -n`, Shell syntax and whitespace checks passed. No staging, commit or push occurred.

- Pre-commit review: the owner authorized committing and pushing the daily metrics implementation, alignment/Git-policy revisions and the four existing nat/lev sample metric files. Verified that runtime/test source hashes match the 275-test validation, samples and protected inputs are unchanged, intended samples are trackable, model grids remain excluded, and no unexpected files are included. Tests were not rerun for this documentation-only pre-commit update.

## GRDC_dummy 100-station workflow (2026-10-20)

- The default sequence is `bash observation/s11-GRDC_dummy_convert.sh`, `bash matchup/s11-GRDC_dummy_extract.sh`, then `bash metrics/s11-GRDC_dummy_daily.sh`. The wrappers resolve paths independently of the calling directory, use editable settings, and default to `OVERWRITE=true`. The `s11` prefix identifies the small GRDC daily workflow; future `t11` workflows remain unimplemented. References to the obsolete wrapper filenames were removed.
- GRDC_dummy currently contains real copied observations, not synthetic discharge. Its authoritative list contains 100 unique requested IDs, with 99 available raw files. As instructed by the owner, the absent raw file for station `2901200` is skipped during parsing. Its requested station column/row remains present with missing discharge, `qc_status=missing_raw_file` and zero observations; no flows or source dates are fabricated. All-unavailable selections fail because no source date axis can be established.
- Created the previously absent `stations_selected.csv` in requested-list order using real raw-header metadata. For the one missing raw file, only source gauge latitude/longitude were recovered from that station's existing allocation-table metadata; unknown fields remain blank and metadata provenance is explicit. Model-grid indices are not included in the observation selection. Unrelated raw files are excluded; duplicate IDs, selection/header mismatches and parsing failures are reported.
- Output replacement stages complete products before publication and backs up previous generated outputs for rollback. Observation replacement owns exactly its three standardized files; Matchup replacement owns its product NetCDF, summary and numeric station-text directory; metrics replacement owns its product metrics and optional matched series. Stale station text and disabled matched-series outputs are removed on successful replacement. Other products and all source inputs remain protected. `OVERWRITE=false` rejects existing products. Ordinary publication failures and rollback are tested; multi-file replacement is not a single filesystem transaction.
- Real-data validation ran all three wrappers twice from an unrelated working directory. Observation output has 100 station columns (99 available raw files and one all-missing placeholder). Both `glb_15min_nat` and `glb_15min_lev` produced 100 extracted stations for 365 days in 2001, with 100 valid allocations, zero invalid/missing allocations, and two double-cell allocations per experiment. Existing invalid-allocation rejection remains unchanged.
- Both experiments retain exactly 100 rows/IDs in metrics CSV and NetCDF: 68 stations have valid observation/model pairs and 32 have no valid pairs. All 14 metrics are NaN for stations without valid pairs, including the missing raw station, whose diagnostic records the reason. No coverage, area or performance filtering was introduced.
- Independently checked every available raw observation against standardized float32 values and missing masks. Compared all 73,000 extracted model values and masks against the original binary grids, including Fortran-to-Python index conversion and double-cell sums. All values matched bit-for-bit. CSV/NetCDF metrics agree, and 206 deterministic CSV/YAML/station-text outputs are byte-identical across repeated runs. Creation-time metadata is excluded from reproducibility comparisons.
- Full validation: **287 tests passed**, with one expected missing-raw warning in the all-unavailable-selection failure test. Twelve added tests cover explicit selection, missing files, overwrite protection, stale-output cleanup, other-product protection and publication rollback. The original raw parser, spatial extraction math, 14 metric definitions and daily alignment implementation remain unchanged.
- Final protection checks confirmed unchanged SHA-256 hashes for all 99 raw GRDC_dummy files and 139 protected tracked files, including GRDC_sample inputs/outputs, map/legacy/model support files and scientific core modules. Size, modification time and inode were unchanged for all 12 model input files. The Git index is unchanged, shell syntax and whitespace checks pass, obsolete wrapper references are absent, ignore exceptions behave as intended, and no temporary publication/backup directories remain.
- Existing GRDC_sample records and outputs, raw GRDC_dummy records, model inputs and map data are protected. Generated GRDC_dummy observation, Matchup and metrics samples are eligible for tracking under the existing policy. The implementation task initially left changes unstaged. The owner subsequently authorized committing and pushing this workflow and its designated sample data on the existing development branch. No branch change or pull request was requested.
- Remaining limitations: the missing raw record remains unavailable; 32 selected stations have no valid pairs for 2001. These are explicitly represented rather than substituted or removed. Synthetic replacement of the current real observations, Analysis, medium-scale workflows and broader scientific changes remain future tasks.

- Pre-commit review: confirmed the index was unchanged before staging, all 99 raw-file hashes and protected tracked contents remain unchanged, model input file statistics match validation, and untracked additions belong to the requested workflow or designated samples. The 287-test result above is the completed implementation validation; tests were not rerun for this documentation-only authorization update.

## Daily hydrograph PDF workflow (2026-10-20)

- Added `metrics/s13-GRDC_dummy_hydrograph.sh` and reusable `metrics/scripts/plot_hydrograph_pdf.py`. The wrapper defaults to the 2001 GRDC_dummy NAT/LEV comparison and works independently of caller directory, including absolute paths with spaces. The initial single-station version generated `metrics/sample_cmf_v430/hydrograph/GRDC_dummy_2001_daily_hydrographs.pdf`; the current configurable filenames and defaults are described below. No t12 or Analysis workflow was added.
- In the one-station original-order layout, each requested station receives a landscape A4 vector page in selection-CSV order, including absent observation/model stations. Metadata comes from selection and standardized observation metadata; unavailable basin/group and other fields display N/A. Observation, NAT and LEV use gray, blue and red. Coordinates retain four decimal places; metric values use three significant digits.
- Plot dates reuse the existing daily reader/alignment, including exactly one cama-end correction and the approved residual subday tolerance. The unchanged evaluation validity function supplies independent curve masks. Missing whole dates and invalid values become NaN gaps without interpolation, station filtering or paired-day restriction on available curves.
- Tables read existing CSV bias, RMSE, correlation, NS (displayed as NSE), KGE, paired-day counts and observation missing fractions; no metrics are recalculated. Undefined values display N/A with existing station statuses. Missing metric rows remain visible. A missing Metrics CSV or mismatched CSV evaluation period fails clearly; model extraction experiment/product metadata prevent source swaps. To change the plot period, first regenerate daily Metrics for that same period.
- OVERWRITE defaults to true in the wrapper. A closed temporary PDF is atomically published on the same filesystem; failed drawing preserves previous outputs. False refuses an existing PDF. Scoped locks/temporary files use the existing ignored `.metrics-*` namespace. Process termination can require inspection of leftover locks/temporaries. Other products, observation/model inputs and s11 outputs are not rewritten.
- Actual sample generation succeeded repeatedly from an unrelated working directory. Independent PDF checks verified exactly **100 pages** in the exact requested order, all 100 page numbers and evaluation periods, embedded selectable TrueType text and no raster images. Availability counts: observations 68, NAT 100, LEV 100; 32 stations have fewer than two valid pairs in at least one experiment. The missing-raw station remains present with its model curves and N/A metrics. Rendered regular and missing-observation pages were visually inspected for layout, readable tables and correct labels.
- Initial single-station validation: **297 full-suite tests passed**, with the existing expected missing-raw warning from the observation all-unavailable failure test. The 10 new hydrograph tests cover ordering/page count, real gaps, daily timestamps with residual subday offsets, source assignment, saved metrics, absent stations/all-unavailable pages, overwrite/recovery, invalid inputs and shell portability. After a final coordinate-format adjustment, all **10 hydrograph tests passed again**, and the actual 100-page PDF was regenerated. Matplotlib was already available; it is now declared in `requirements.txt`. Optional Poppler was available for text, font, raster-image and rendering checks; no required sample data were unavailable.
- Updated `metrics/README.md`, dependency declarations, `.gitignore` for temporary hydrograph PDF files, and this development summary. All pre-existing runtime/scientific modules and datasets remain unchanged; only the requested visualization code, synthetic tests and documentation/dependency additions were introduced. No staging, commit, push or branch change was performed.
- Remaining scope: this is a visual diagnostic, not Analysis, filtering, aggregation or model ranking. The sample observations remain real GRDC records; no synthetic discharge was generated. Broader observation schemas and future medium-scale workflows require separate specifications.

### Flexible layouts and sorting extension (2026-10-20)

- The original visualization wrapper (now renamed s13) initially defaulted to `STATIONS_PER_PAGE=6`, `SORT_BY="area"`, `SORT_ORDER="desc"`, `SORT_EXPERIMENT="nat"`. Both Shell and Python validate all four options before reading data. Supported layouts are one station, two rows, 2×2, 2×3 and 3×4 landscape-A4 panels. Multi-station pages share a single legend; dense panels retain exact IDs, names and saved NAT/LEV NSE, KGE, RMSE and signed Bias, prioritizing plot space. Undefined values and non-ok statuses remain visible.
- Sorting precedes pagination: original selection order, observed upstream area, saved NS/KGE/RMSE, absolute saved Bias, or saved observation missing fraction. Performance sorting selects NAT/LEV. Missing fraction prefers the NAT CSV and falls back to LEV if unavailable; it is independent of experiment selection. Ascending/descending ordering always places nonfinite/missing values last; ascending exact string station IDs break ties. Sorting never drops stations or changes source curves, time alignment or metric calculations.
- Configuration-specific sample filenames include `GRDC_dummy_2001_daily_1pp_original.pdf`, `GRDC_dummy_2001_daily_6pp_area_desc.pdf` and `GRDC_dummy_2001_daily_12pp_nse_nat_desc.pdf`. Performance names include experiment and direction; original order omits ineffective sort settings. Overwrite is scoped to the selected PDF, so different configurations and the earlier single-station PDF coexist. Generic Python calls retain their explicit output path and original-order/one-station defaults.
- Actual sample PDFs were regenerated and independently checked: 100 stations at one per page → **100 pages**; six per page → **17 pages**; twelve per page → **9 pages**. Every requested ID occurs exactly once, including stations with missing raw/2001 observations or undefined metrics. Area/NSE PDF order was independently compared with CSV-derived order. NSE, KGE, RMSE and absolute Bias sorting was separately verified against both existing experiment CSVs in both directions. No metric was recomputed.
- Synthetic validation now contains **43 hydrograph tests**. The **full suite passed 330 tests**, with the same expected missing-raw warning from the unrelated all-unavailable observation test. New coverage includes every layout, 100-station pagination, NaNs/ties, absolute Bias, source selection, invalid Shell/Python options and configuration suffixes. Rendered all real 100-station panels at 2/4/6/12 per page and checked text boundaries. A two-line long-name header in the 12-panel layout needed extra space and was corrected before final validation. Final PDF pages, shared legends, sparse last pages, font embedding and vector content were inspected/checked. No required sample inputs were unavailable.
- Updated the original visualization Shell/Python, hydrograph tests, Metrics README configuration examples and this development log. Existing scientific modules, observation/Matchup/Metrics inputs and raw/model records are unchanged. No staging, commit, push or branch change was performed. Analysis and future t12 remain outside scope.

- Pre-commit review: the owner authorized committing and pushing the s12 hydrograph workflow, flexible layouts/sorting, associated documentation/dependency/ignore updates, synthetic tests and four generated sample PDFs. Confirmed that protected tracked inputs/scientific modules are unchanged and all untracked additions belong to this workflow. The full-suite 330-test result above is the completed implementation validation; tests were not rerun for this documentation-only authorization update.

## Station Improvement and multiple-comparison hydrographs (2026-10-20)

- Added `metrics/s12-GRDC_dummy_improvement.sh`, `metrics/scripts/calc_improvement.py` and `metrics/scripts/improvement_functions.py`. Renamed the visualization wrapper to `metrics/s13-GRDC_dummy_hydrograph.sh`; relevant README/test/command references use the new name. The sequence is s11 absolute daily metrics → s12 station Improvement → s13 saved-result visualization. Existing s11 calculations and daily alignment are unchanged. No station filtering, aggregate Analysis or C3 was added.
- Reviewed the supplied paper (Table 1, Section 2.2.2, Eq. 8 and Figure 2), Legacy `get_imi`, both pair-plot transformations, summary metric names/categories/selected indices, and all 14 `errlib.py` definitions. Formula: `(score_compare-score_baseline)/(optimal_score-score_baseline)`. Positive/zero/negative mean improvement/no change/deterioration; one reaches optimum. No clipping is performed. Missing values, undefined transformations and denominators with absolute magnitude <=1e-12 become NaN with explicit metric status.
- The explicit `zhou-legacy-pair-score-imi-v1` registry supports `pc_max`, `pc_min`, `pc_amplitude`, `pc_bias`, `rmse_nor`, `rv` with `exp(-abs(x))` and optimum 1; normalized RMSE must be nonnegative. `correlation`, `NS`, `kge`, `corr_RM`, `NS_RM`, `kge_RM` retain signed identity scores and optimum 1. Dimensional `bias`/`rmse` originals are retained, while score/delta/IMI are unsupported NaN. Original metrics are never overwritten.
- Scientific distinction: the paper and some Legacy category routes use absolute category-1 errors with optimum 0, whereas pair plots use exponential scores for dimensionless errors. The nonlinear exponential IMI differs from raw-error IMI. This implementation explicitly selects the pair-plot profile, not an invented equivalence with the paper's zero-optimum route. A future raw dimensional zero-optimum profile is scientifically possible but deferred for explicit review. Legacy routes that take absolute signed efficiencies are not copied; the existing RM/paper mean-removal discrepancy is not altered.
- CSV inputs join by exact station ID, retaining baseline order and every baseline station even when comparison rows are absent. Optional selection CSV checks membership/uniqueness. Companion s11 NetCDF metadata verify product, variable, metric version/definitions/units; matching periods, validity and alignment policies are required. Explicit CSV and metadata paths can span datasets. Invalid/duplicate/empty comparison lists and including the baseline fail clearly. All comparisons are validated before output generation.
- Each baseline/comparison pair owns CSV and station-dimension NetCDF under `metrics/<dataset>/comparison/<product>_daily/`. Original values, transformed scores, score differences, IMI and metric-specific statuses are preserved for all 14 metrics, together with metadata, pair counts, station statuses and diagnostics. NetCDF retains formula, registry/version, tolerance, period/product/experiments, source CSV hashes and inherited s11 provenance/license metadata. Differing pair counts warn; equal counts are not presented as identical dates. All results explicitly mark sample dates unverified.
- Pair-specific locks/staging/backups protect outputs and restore previous pairs after ordinary publication failure. Other pairs and inputs remain untouched; overwrite false refuses existing products. Two files are not one atomic filesystem transaction, and interruption can require backup/lock inspection. Existing Git sample/hygiene policy covers comparison outputs.
- s13 reads saved s12 CSV/NetCDF, validates pair/product/period and source CSV hashes, and fails with a run-s12-first message for missing/stale results. No IMI is calculated by the plotter. Full pages show absolute metrics and one IMI column per comparison; dense pages prioritize NSE/KGE plus saved IMI. Named baseline/comparison series replace hard-coded NAT/LEV assumptions. Observation/baseline/LEV colors remain gray/blue/red, with deterministic colors for additional comparisons. Layouts, missing stations, overwrite behavior and exact daily dates remain supported. IMI sorting accepts any supported metric and configured comparison, with missing-last/ID tie order. Filenames include baseline and the full comparison configuration. Old PDFs are preserved.
- Actual NAT-versus-LEV s12 run and rerun produced **100 rows** with byte-identical CSV, zero differing valid-pair counts and explicit unverified dates. Independently checked all 100×14 original metric pairs/IMIs, and every CSV/NetCDF column. Most supported metrics (including NS/KGE) have 67 finite IMIs, pc_min has 61; all 100 stations remain. Missing/degenerate/optimum cases retain NaN. These counts are distinct from the 68 stations with at least one valid daily pair.
- Actual s13 PDFs were generated with **100, 17 and 9 pages** for 1/6/12 stations per page. Every requested station occurs exactly once; saved NS-IMI ordering was independently verified. Rendered full and compact pages, missing-observation pages, vector fonts/content and every real station-panel text boundary in 2/4/6/12 layouts were checked. Only the two provided real experiments were available; multiple comparisons were tested with synthetic fixtures, not fabricated real simulations.
- Final validation: **386 full-suite tests passed**, with one expected missing-raw warning in the existing observation test. This includes 43 new Improvement tests and 13 new multi-comparison hydrograph tests, covering up to three simultaneous comparison experiments and the all-series-missing dense layout. The earlier 383-test run preceded the final three-comparison layout checks. Independent actual-output validation confirmed all 100×14 metric/IMI pairs, complete CSV/NetCDF identity and repeated CSV reproducibility.
- Source protection: SHA-256 confirmed **494 protected tracked files unchanged**, including existing s11 scientific/time-alignment modules, all raw/processed inputs, saved daily metrics and previous PDFs. All 12 model-input file sizes, modification times and inodes were unchanged. Shell syntax, whitespace, sample-vs-production ignore rules, correct branch, empty staging index and absence of publication leftovers were checked. No dependency installation, source-data modification, branch change, staging, commit, push or PR was performed.
- Next scientific decisions: whether to introduce a separate paper zero-optimum profile (including raw dimensional errors), whether/how to verify common valid-day sets, and any future aggregate Analysis. These are explicitly deferred rather than silently inferred from the current results.

- Pre-commit review: the owner authorized committing and pushing the s12 Improvement implementation, s13 rename/multiple-comparison visualization, associated tests/documentation and five generated sample outputs (one comparison CSV/NetCDF pair and three PDFs). Reconfirmed all 494 protected tracked files unchanged and reviewed candidate scope and ignore rules. The 386-test full-suite result above is the completed implementation validation; tests were not rerun for this documentation-only authorization update.

## Fortran-compatible sub-basin workflow (2026-10-21)

- Added `map/s11-subbasin_map.sh`, `map/scripts/calc_subbasin.py` and `map/scripts/plot_subbasin.py`, adapting the owner-supplied simple Python ZIP. Archived the exact original `get_subbasin.F90` under `legacy/cama/` with checksum/provenance. The wrapper runs from any directory with explicit settings and flags; NumPy/Matplotlib are sufficient at runtime. No merging, Metrics/IMI station assignment, aggregation or scientific metric changes were introduced.
- Primary segmentation preserves the original strict area-jump comparisons, terminal >= threshold rule, north-first/X-fast ID ordering and upstream propagation including small headwaters. Append only previously unassigned independent terminal systems with area >= 2000 and < 10000 km² at defaults; primary IDs remain unchanged. Cycles and malformed downstream links fail explicitly. Native int32/float32 little-endian CTLs, dimensions and yrev are validated without flipping rows.
- Original product layout (superseded by the flat-output refactor below): `map/glb_15min/subbasin_split10000_independent2000/`. Three binary/CTL pairs, outlet CSV, summary JSON and two PNGs preserve 0 unassigned IDs and -9999 missing areas. Outlet area means full accumulated upstream area, not incremental segmented area. CSV includes one-based indices, cell-center coordinates, classification and cell counts. PNGs show log outlet area and deterministic ID hues with size prominence; unassigned land is gray and ocean/no-data white.
- The existing seven map-input exceptions are preserved; the owner explicitly approved adding `uparea.bin` and `uparea.ctl` (nine input exceptions). The requested map sources/README are trackable; all derived map products remain ignored. `AGENTS.md` reflects the extended allowlist. The two existing area input files were previously ignored and are included in the owner-authorized commit scope. At that implementation stage, untracked `legacy/AllocRiverGauge/` and `legacy/CaMa-Flood_v4/` were outside scope; their subsequently authorized inclusion is recorded below.
- On the actual 1440×720 glb_15min map: **6352 primary + 3086 small independent = 9438 sub-basins**, **220648 assigned / 31735 unassigned land cells**, out of 252383 land cells. Primary IDs exactly match a compiled unmodified Fortran run after normalizing nonpositive original labels to 0. Both primary and final IDs exactly match the ZIP reference rasters. Independently checked outlet indices, areas, CSV cell counts and downstream continuity. All ten product files repeat byte-for-byte when rerun from an unrelated working directory.
- Scientific caveat: the unmodified Fortran's bounds-checked build fails at a negative terminal index. It also contains negative small-basin indexing in later routines. A bounds-safe primary-only driver retains original segmentation statements, guards positive indices and omits unrelated size/color routines; it passes bounds checking on synthetic and actual maps and agrees exactly with Python. The archived source is unchanged. This is tested primary segmentation agreement, not a claim that the complete original program is safe or its random colors equivalent.
- Positive areas use float32 multiplication by float32(1e-6), matching Fortran REAL rather than the ZIP's float64 division. IDs agree on the actual map; **5668 assigned raster cells** have rounded outlet-area differences versus ZIP, maximum **0.5 km²**. Other threshold-edge inputs may differ from the ZIP for that precision reason. Integer CTLs now correctly describe int32 IDs. Input/source hashes are recorded and checked; no original map input was changed.
- Validation: **29 new sub-basin tests passed; 415 full-suite tests passed**, with the existing expected missing-raw warning only. Coverage includes thresholds/equality, terminals, headwaters, independent systems, deterministic IDs, invalid graphs/layouts, orientation, CSV, PNGs, safe overwrite/recovery, Git exceptions and portable Shell execution. Both actual PNGs were visually inspected. Outputs are staged together before wrapper publication; locks and backups protect ordinary rerun failures. Abrupt interruption can still require manual lock/backup inspection; standalone PNG publication is per file.
- Remaining scope: validate additional map resolutions/regions and upstream provenance/licensing before broader distribution; define any future station-to-subbasin assignment and aggregated evaluation separately. Existing `subbasin_100000km2/` prototype outputs remain untouched. No branch change, staging, commit or push was performed.

- Pre-commit review: the owner authorized committing and pushing the sub-basin workflow, unchanged Fortran reference, tests, documentation, Git policy and two approved area sample inputs. Generated sub-basin products and unrelated legacy additions are excluded. The 415-test result above is the completed implementation validation; runtime code is unchanged since that run, so tests were not rerun for this documentation-only authorization update. Staged whitespace checks identify only pre-existing trailing spaces in the unchanged archival Fortran and original uparea CTL; these are preserved to keep source bytes intact. All other staged text passes the whitespace check.

## Flat sub-basin output layout (2026-10-21)

- The map wrapper now writes `map/<map>/subbasin.bin` directly, with editable `SUBBASIN_FILE` / `--subbasin-file`. Matching `.ctl` and `.json` sidecars describe the mask and retain run provenance, counts and the ID-indexed outlet-area table. Only `figure/subbasin_outlet_area.png` and `figure/subbasin_ids.png` are rendered. No permanent run directory, stage raster, separate area raster or outlet CSV is produced.
- Wrapper, calculator, plotter, Map README and focused output tests now use the same paths. The old Python `--output-dir` interface is removed; old products are not automatically deleted. Custom mask names change both sidecars, while all configurations share the two fixed figure names. Staged file publication replaces only owned targets and rolls back ordinary failures; input files remain protected. Generated products remain ignored.
- FAST validation: **11 focused tests passed** for native I/O/orientation, minimal metadata, rendering, custom filename/portable wrapper, overwrite/recovery, input protection, CTL validation and Git rules. A glb_15min execution from an unrelated directory produced 9438 basins; mask matches the previous HEAD calculation and ZIP reference, both PNGs match saved previous figures byte-for-byte, and JSON outlet areas match the previous calculation exactly. Scientific helper functions are unchanged; map-input hashes are unchanged. No unrelated/full-suite tests, staging, commit or push were performed.

- Pre-commit review: the owner authorized committing and pushing the flat-output refactor and its tests/documentation. The 11-test result above is the completed targeted validation; runtime code has not changed since that run. Generated masks, sidecars and figures remain excluded. No full-suite or repeat runtime tests were run for this authorization update.

## Shared upstream reference snapshots (2026-10-21)

- Owner authorized ordinary-file tracking, commit and push of `legacy/CaMa-Flood_v4/` and `legacy/AllocRiverGauge/`, so other machines receive the source/manual snapshots in a normal clone. These were previously independent, untracked embedded repositories. Their Git metadata was preserved outside this repository and is not committed; no submodules/gitlinks are introduced.
- Baselines: CaMa-Flood `1c7b667d8f23d31a0fb913d7650f969016d704a5` (413 tracked files) and AllocRiverGauge `61657511adc946eb222303d3ef5806d1acc45a10` (113 tracked files). `legacy/README.md` records URLs, versions, license scope and refresh procedure. Preserve upstream Apache-2.0/MIT notices; external data rights remain separate.
- Narrow root ignore exceptions expose both snapshots, including their original tracked support/example assets; nested ignore files receive only individual exceptions needed to retain their original tracked files. OS metadata and Git internals are excluded. No production observation/model/matchup/metrics policy is relaxed. Upstream examples include runoff inputs and gauge metadata/allocation tables; no private discharge series were added.
- Validation before commit passed: the staged snapshot manifests match all 413 + 113 upstream tracked paths, all file modes match, and all 524 non-ignore file contents match their original SHA-256 hashes. Only CaMa-Flood root and validation `.gitignore` files needed individual tracking exceptions. All 530 staged files are within the approved scope; no gitlinks, Git metadata or OS files are included. Production/model/map derived-output exclusions remain effective. The upstream validation README identifies its sample observations as dummy. This is a reference-sharing change; the previous 415-test implementation result remains historical and runtime tests are not rerun. Neither archived project's execution is claimed as validated.
- Next steps: use these pinned references for targeted format/allocation reviews; refresh snapshots only with an explicit provenance update. Integration of their runtime, future station assignment and aggregated scientific evaluation remain separate tasks.

## Legacy implementation inventory

`legacy/bench_v1/` contains 46 files:

| Location | Responsibility |
| --- | --- |
| `gosh/` | CLI driver, configuration, and wrappers for initialization, preliminary visualization, reformatting, statistics, visualization, and summary. |
| `src/` | Gauge selection, model extraction, Q/WSE/WSA evaluation, and summary scripts. |
| `src/modules/` | Fourteen evaluation metrics, comparison/plotting utilities, Fortran readers, and platform-specific compiled libraries. |
| `inp/` | GRDC allocation tables for 6-minute and 15-minute grids. |
| `src/tmp/` | Previous implementations and working copies; not a migration target by default. |

The paper, gauge-allocation manual, and old benchmarking manual are in `docs/references/`. They inform the scientific and interface review; their historical commands do not establish that the present checkout is executable.

## Unresolved issues

### Current observation workflow

1. `requirements.txt` now declares scipy for Figure 6 percentile ranks as well as matplotlib for plotting. A pinned/reproducible environment and optional-backend installation policy remain future work.
2. Validation checks station-ID membership and counts but does not explicitly enforce CSV row order or provide a dedicated duplicate-CSV-ID check. The converter currently writes aligned rows; strengthen checks separately.
3. `metadata.yaml` lacks the provider and converter/version details described in the observation documentation.
4. The map's gray zero-mean markers are omitted when no station has a positive mean. This display issue has not been fixed.
5. Catalogue coverage does not establish actual valid daily coverage. The current 100-requested-station 2001 workflow was validated above; coverage in other periods and products needs separate validation.
6. The root README still describes the legacy directories as absent, although they now exist under `legacy/bench_v1/`. `AGENTS.md` also retains prospective layout wording and statements about the old tracked sample path. The current tracked manifest contains the sample at the new path, not the old one; these historical descriptions need reconciliation.
7. The owner approved recursive observation and matchup sample tracking on 2026-10-20. Review additions for provenance and licensing, avoid placing production records under sample names, and review metadata file sizes because Git ignore rules cannot enforce size limits. Historical work-log entries retain earlier validation scopes; current README policy descriptions follow recursive sample tracking.

### Legacy execution and portability

1. Wrappers and Python import paths depend on the calling directory. Some configuration and analysis scripts contain infrastructure-specific absolute paths.
2. Python 2 syntax remains in climatological discharge extraction and WSA processing. NumPy compatibility, Basemap/seaborn dependencies, and environment specifications also need review.
3. Compiled Fortran libraries target particular operating systems, architectures, and Python versions. They need a reproducible build or an independently verified replacement.
4. `default dis` skips discharge reformatting and statistics. WSA visualization dispatch uses an unmatched flag; its implementation also contains duplicate function definitions.
5. Child-process exit codes are not checked, and the top-level driver catches exceptions without returning a failure status. Later steps may proceed after an earlier failure.
6. WSA reformatting writes observations into model-specific files, while WSA statistics expects a separate observation file. The producer/consumer contract is inconsistent.
7. Basin-output sections are unreachable after explicit exits. Some visualization routes assume a fixed number of models.
8. The legacy GRDC reader expects split NetCDF inputs, older variable names, and integer station IDs. It needs an adapter to the modern observation contract.

### Scientific behavior requiring explicit review

- Legacy discharge station selection counts positive flows rather than all finite valid values, excluding zero flow from availability counts. Preserve the observation-conversion rules and review evaluation selection as a separate policy.
- Legacy `_RM` subtracts a shared minimum from both series; it does not independently remove each series mean as described in the paper. Synthetic confirmation exists, but no correction has been applied.
- The legacy NSE implementation uses the standard observed-variance denominator; the paper's displayed equation requires reconciliation with the code rather than literal transcription.
- Station-level C2 is implemented with the explicit Legacy pair-score profile above. Figure 6 analysis s12 now separately implements raw-error C2, C1 and Legacy percentile C3 with tested ties and medians. Paper/Legacy discrepancies are explicit profiles/caveats; dimensional-error support, alternative percentile definitions and spatially aggregated comparisons still require separate scientific review.
- Preserve single-cell versus two-upstream-cell discharge extraction. Audit Fortran index conversion and boundary checks against the NetCDF reader before replacing either implementation.
- Review WSE offset application, datum handling, and water-level versus depth fallback behavior. Review WSA monthly aggregation, spatial coordinates, missing-value handling, and summary subsampling.
- Allocation-map resolution differs between descriptions in the paper and allocation manual. Record the actual map version, resolution, and allocation method in reproducibility settings.

## Next steps

1. **Extend the scientific baseline.** Daily discharge now has independent references and controlled legacy comparisons for all 14 metrics. Figure 6 C1/C2/C3 now have a separate tested analysis profile, including ties and perfect baselines. Review the documented paper/Legacy differences before extending to other variables/scales or changing existing numerical definitions.
2. **Modernize configuration and execution.** Define portable configuration, explicit input/output locations, safe process execution with failure propagation, and a reproducible dependency/build specification. Separate orchestration fixes from scientific changes.
3. **Build downstream evaluation.** The daily metrics adapter preserves string IDs, physical dates, observation order and provenance. Observation availability selection and Figure 6 medians are now implemented downstream. Extend mask consumers, study-selection policies, spatial aggregation and comparisons without filtering stations in metrics.
4. **Extend allocation and model extraction.** Global discharge Step 1 with existing allocation is implemented; specify regional transforms, new allocation workflows and other variables separately. Keep original and allocated station attributes separate. Test single/two-cell cases, invalid indices, domain edges, leap years, binary/NetCDF parity, and WSE offsets using synthetic model grids.
5. **Migrate evaluation and visualization in stages.** Validate Q first, then WSE and WSA. Compare intermediate L1/L2/L3 results with the reference before replacing plots or aggregations.
6. **Close observation and documentation gaps.** Resolve the dependency, validation, metadata, display, sample-coverage, and documentation issues above in focused changes. Add CI for synthetic tests once the supported environment is agreed.

7. **Validate model conversion against native output.** Compare equivalent native and converted NetCDF from an authorized controlled run, checking decoded timestamps, grid coordinates, valid-cell values, fill values, and temporal aggregation. Extend CTL/calendar support only with explicit specifications and tests; the current converter is daily and map-based.

Each migration step should report the files changed, checks actually run, unavailable inputs/backends, numerical differences, and remaining limitations. Do not present a partial migration as an operational complete benchmark.

## Global Metrics/Improvement maps (s14, 2026-10-21)

- Added `metrics/s14-GRDC_dummy_map.sh`, `metrics/scripts/plot_metrics_map_pdf.py` and focused tests; the Metrics README documents settings, scales and selection. s14 reads saved s11 CSV/NetCDF and s12 CSV/NetCDF, verifies exact string IDs, observation coordinates, metadata and s12 source hashes, and never recalculates metrics or IMI. Existing scientific definitions/outputs are unchanged.
- Background is loaded once from native north-first map inputs and the flat sub-basin mask/JSON: logarithmic full outlet area in configurable gray, light unassigned land, white ocean and thin connected nextxy rivers (default >= 50000 km²). Global dateline links split at map edges. Observation coordinates are never replaced with model-cell centers.
- Per-metric common_valid intersects finite absolute values and supported saved IMIs across all configured experiments; all_valid permits independent panel coverage. Finite values in partial_metrics rows are retained. Dimensional Bias/RMSE show N/A for IMI, using absolute-only common coverage. Shared metric-specific scales preserve signed ratios/efficiencies; default dimensional limits use pooled 95th-percentile magnitudes with explicit overrides/fallback. IMI is red/white/blue for deterioration/zero/improvement, default -0.5 to 0.5; only display colors saturate. JSON records scales, configuration, source hashes and panel counts.
- Landscape pages order baseline/comparison/IMI; at most three columns and two comparison pairs per page, with repeated baseline on continuation pages. The default sample output is `metrics/sample_cmf_v430/figure/GRDC_dummy_daily_global_metrics.pdf` plus JSON, **14 pages**. NS/KGE and most supported metrics plot **67** common stations, pc_min **61**; Bias/RMSE plot **68** absolute stations with unsupported IMI. Every page count was independently checked against source CSVs. The final NS page was rendered and visually inspected for labels, colors, counts and geographic alignment.
- STANDARD validation: **13 focused tests passed**, covering leading-zero IDs/reordered rows, coordinates, stale provenance, partial/missing scores, unsupported IMI, north-first outlet-area/river units, dateline segments, shared norms, dimensional scales and IMI colors, layouts up to six comparisons, PDF generation/overwrite and Shell portability. Actual wrapper execution from an unrelated directory generated the full sample PDF; all **13 Metrics/IMI/map input hashes** were unchanged. No extra dependency installation or unrelated/full-suite tests were needed. The Bash wrapper avoids empty-array expansion under macOS Bash 3.2.
- FAST visualization refinement: default marker area is now 18 points² (75% of 24), with opaque colors and 0.25-point outlines. Added Robinson (default, using the preinstalled PROJ executable) and Plate Carree, configurable central longitude, safe projected-coordinate land cropping and explicit limits. All land-cell boundaries and available observation coordinates guard cropping independently of score selection; rotated seams are split for rivers and protected in the raster. Cached inverse-warped backgrounds, equal projected aspect and separate colorbar rows retain consistent framing and enlarge land use. Six focused projection/layout/PDF/Shell tests passed, including regional controls and shifted seams; no full suite was run. Final NS/Bias pages were visually inspected, retaining Alaska, Siberia, Japan, Australia, New Zealand and South America. At the same 15-inch page width, rendered land footprint increased approximately 14%, while page height decreased from 5.1 to 3.8 inches. All 14 page station counts and metric display scales match the prior PDF; all 13 input hashes are unchanged. README documents the system PROJ dependency and dependency-free Plate Carree alternative; no package was installed.
- Further FAST layout refinement: explicit map boxes now use 5.4-inch widths (previously 4.73), 0.045-inch gutters (previously 0.26) and independently centered colorbar boxes at 76% of actual map width, including extension tips. Reduced optional crop padding to 0.5% while retaining all land/station guards and equal projected aspect. Compact title spacing and two-line footnotes prioritize maps; three focused crop/layout/PDF tests passed. Generated and visually inspected a separate one-page NS example: all three panels retain 67 stations, unchanged scales/source hashes and required continents/edge regions. The prior full 14-page sample PDF was not regenerated for this targeted refinement; rerunning s14 applies the new layout to all metrics. Metric calculations and source data are unchanged; no full-suite tests, staging, commit or push were performed.
- Limitations: current inputs are daily discharge and the real example has NAT/LEV only; additional experiments use synthetic tests. Equal pair counts still do not establish identical valid-day sets. This is visual diagnosis only: no spatial aggregation, weighting, skill/area filtering or rankings. Fixed PDF/JSON names overwrite only that pair; interrupted publication may require lock/backup inspection. Generated outputs follow the approved recursive sample policy. No staging, commit or push was performed.

- Pre-commit review (2026-10-21): the owner authorized committing and pushing the accumulated s14 workflow and visualization changes. Validation results above are historical and were not rerun for publication. The included 14-page sample PDF/JSON records the preceding Robinson layout; the latest compact layout was verified separately on one NS page and applies on the next s14 run. No scientific inputs or calculations changed.

## Observation map modernization (2026-10-21)

- v11 now uses the same native outlet-area grayscale background, river network and Robinson/Plate Carree projection as s14. Geographic helpers and explicit compact map axes are shared in `map/scripts/map_visualization.py` (explicitly allowlisted in `.gitignore` without broadening map-data tracking); no Observation/Metrics dependency cycle was introduced. The 2×2 default preserves all land/station-protected bounds without extra zoom. Small markers, centered horizontal bars, per-panel finite-value counts and editable shell settings replace the polygon background. PNG/CSV names and paths remain unchanged; publication stages both outputs and honors overwrite settings.
- The observation statistics function is unchanged, verified by AST comparison and exact sample DataFrame/CSV comparison. Valid zeros, negative means and missing values retain distinct symbols, including zero-only samples. Seven extracted geographic helpers are AST-identical; a representative Metrics NS page is pixel-identical before/after extraction, preserving the owner's negative panel gap and existing Metrics sample outputs.
- FAST validation: 11 focused checks passed (wrapper invocation from three directories, zero/nonpositive/missing display, normalization, shared background orientation/metadata, projection/seam and protected crop bounds). Generated and visually inspected the 20-station GRDC_sample PNG; its statistics CSV is byte-identical to the prior implementation. Observation processed inputs and pre-existing Metrics PDF/JSON hashes are unchanged. Shell syntax and whitespace checks passed. No full suite, dependency installation, commit or push. Robinson requires PROJ on PATH; Plate Carree remains available. Changes to projection or negative panel spacing should be visually checked.

- Pre-commit review: the owner authorized committing and pushing the observation-map modernization, shared helpers, documentation/tests and regenerated sample PNG, together with the existing owner-adjusted Metrics layout and sample PDF/JSON. The 11 focused checks and pixel/CSV comparisons above are completed implementation validation, not rerun for publication. No scientific inputs or calculations changed.

## Observation-station selection (2026-10-22)

- Added the first `analysis/` workflow: a three-section s11 wrapper, reusable selection function, two-page plotting script and README. Only observation availability filters are supported (`missing_rate`, cumulative `min_years`, `none`), with inclusive decimal count thresholds and exact string IDs. All stations remain in the Boolean-mask CSV, including exclusions. Observation counts reuse the validated s11 daily reader/validity; zero is valid, negative/out-of-range discharge is unavailable for analysis without changing source data. Sparse dates count as missing against the complete inclusive Gregorian period. `none` retains even zero-observation stations; explicit maximum missing rate 1 or minimum years 0 also follows the permissive configured inequality.
- The observation-only source pass checks all supplied saved experiment diagnostics for matching periods/IDs/counts/fractions; model status, pairs, scores and baseline choice never affect selection. JSON records definitions, configuration, counts and SHA-256 provenance. Publication stages the CSV/JSON/PDF together with ordinary-error rollback, overwrite protection and a concurrent-run lock. Analysis production directories are ignored; shared scripts and designated samples are trackable, with temporary directories excluded.
- STANDARD validation: **22 focused tests passed** (21 initial cases plus one targeted standalone-plot case), including 292/365 versus 291/365 thresholds, no observations, exact decimal boundaries, leap-year/sparse/inclusive dates, source validity/zero preservation, min-years/none modes, invalid parameters, leading-zero IDs, cross-experiment disagreements/status independence, CSV/summary counts, geographic coordinates/shared extents, undefined rate colors, two-page PDF generation, overwrite preservation, standalone CSV redraw/map-input protection and shell execution from repository/unrelated directories. The real 2001 GRDC_dummy run retains **62 of 100** stations and excludes **38**: 6 excessive-missing-data and 32 zero-valid-observation stations. NAT and LEV diagnostics agree; all 100 stations have usable coordinates. Both Robinson PDF pages were rendered and visually inspected, including the 20% threshold and counts. All protected observation, Metrics and native map source hashes are unchanged; Shell syntax and whitespace checks passed. No full suite, dependency installation, commit or push.
- Limits/next steps: daily standardized GRDC only; minimum years means cumulative valid days and is not claimed identical to the original paper implementation. Existing Metrics with a different period cause an explicit error unless checks are disabled or regenerated. Missing metadata/coordinates do not add selection criteria; unmappable rows remain in the mask and are reported separately. The mask is ready for later analysis consumers but is not automatically applied to Metrics, IMI or paired-data workflows. No spatial strata, area/performance filters, weighting or aggregation were introduced.

- Pre-commit review (2026-10-22): the owner authorized committing and pushing the station-selection workflow, tests, documentation, ignore rules and the three designated analysis sample products. The 22 focused tests and rendered PDF checks above are completed implementation validation, not rerun for publication. Source datasets and existing scientific calculations remain unchanged; no production data are included.

- Publication follow-up (2026-10-22): staged whitespace inspection identified CRLF line endings in the newly generated selection CSV. Standardized the writer/sample to LF without changing parsed rows or numerical diagnostics; added a newline assertion and reran the focused workflow/PDF/overwrite test (1 passed). The earlier 22-test validation remains historical. This small correction is committed separately before the authorized push.

## Risk-based development policy (2026-10-21)

`AGENTS.md` now defaults to FAST for small changes, STANDARD for workflow functionality, and STRICT for scientific/data-contract/indexing/alignment or destructive operations. Validation targets affected behavior; full-suite runs are reserved for warranted STRICT changes, material cross-module compatibility risks or explicit requests. Investigation, communication and documentation are proportional to scope. Scientific, data/privacy/licensing and Git safeguards remain unchanged. Documentation consistency and whitespace checks passed; no project tests were run for this documentation-only change. The owner authorized commit and push.

## Figure 6 median analysis (2026-10-22)

- Added `analysis/s12-GRDC_dummy_figure6.sh`, `analysis/scripts/figure6_summary.py`, `analysis/scripts/plot_figure6.py` and focused scientific/integration tests. The wrapper exposes baseline/comparisons, selection CSV/summary, model-set mode, C2 profile and output roots. SciPy is now declared for Legacy-compatible rank percentiles; transient analysis locks/staging directories remain ignored. No existing observation, matchup, Metrics or IMI calculation was changed.
- The existing s11 Boolean mask and its `missing_rate`/`min_years`/`none` settings are verified and inherited. New downstream `all_common`, `pairwise`, `per_model` sets use exact string IDs and the existing missing-model-station diagnostic, independently of metric values or valid-pair counts. Pairwise absolute baseline uses the union of pair intersections; per-model absolute sets are independent. All comparisons use their baseline/comparison intersection unless all_common is selected. Undefined values affect only their own cells; Legacy complete-case and <-990 score filters are not applied.
- Twelve named metrics match Legacy indices [0,1,4,2,7,6,8,9,10,11,12,13]. Absolute panels retain original signed values. C1/C2/C3 are calculated per station then aggregated by finite-value median. CSV includes internal/display values and effective counts; JSON includes configuration, hashes/paths, precise station sets/contributors, mappings, formulas, software versions, base commit and implementation hashes. Three outputs are staged/locked and rolled back on ordinary publication failure; abrupt interruption may require recovery inspection.
- Scientific distinctions are explicit: default `paper_signed` C2 follows the requested raw-error/signed-performance equations; `legacy_figure6_abs` reproduces archived summary code's additional absolute value for performance metrics. Current v2 s12 exponential-error IMI is neither read nor substituted. Zero denominators are exact, unlike the separate v2 tolerance. Legacy C3 uses SciPy rank minus 50, not paper Eq.9's individual rank difference; ties and a nonzero unchanged-distribution offset are preserved. C1 error display reverses internal sign as in archived code, with annotations corrected to match displayed colors. The six-error-row separator follows code rather than the published line above RMSE_nor. These discrepancies are documented, not corrections to existing scientific outputs.
- Actual 2001 GRDC_dummy run: 62 observation-selected stations, all 62 matched to NAT and LEV; 60 summary rows. Eleven metrics contribute 62 stations per cell; pc_min contributes 57 because five observation minima are zero. Final four-panel PDF was rendered and visually inspected after layout refinement. An independent scalar recomputation matched all 60 summary cells and counts; the eight selection/Metrics inputs match their committed originals and recorded SHA-256 hashes. The small sample differs from the published experiments and is not evidence of significant improvement; the paper recommends >=100 gauges for percentile comparison.
- STRICT targeted validation: **36 new Figure 6 tests passed; 101 related tests passed** including existing station-selection and IMI regressions. Tests cover medians versus means/differences of medians, both C1 directions and display signs, both C2 profiles, negative/perfect baselines, exact-zero/nonfinite handling, SciPy percentile ties/scale, extracted Legacy helper and palette comparisons, metric ordering, reordered string IDs, per-cell availability/counts, all three observation/model-set modes, incompatible inputs, PDF/CSV/JSON generation, overwrite preservation, ordinary-error rollback, and wrappers from repository/unrelated directories with spaces. Sample wrapper ran from an unrelated directory in an isolated task Python 3.12 environment; existing user Python environments were not modified. Archived Legacy strings produce six existing invalid-escape SyntaxWarnings during AST inspection. No full suite was run because no shared scientific code changed. No staging, commit or push.

## Metrics/IMI station-score CDF analysis (2026-10-22)

- Added `analysis/s21-GRDC_dummy-metrics_cdf.sh`, `analysis/scripts/plot_metrics_cdf_pdf.py` and `tests/test_metrics_cdf_pdf.py`. USER SETTINGS expose dataset/product, baseline/multiple comparisons, named Metrics/aliases, station mode, observation filter/dates, saved IMI or raw delta, display limits, columns and input/output roots. Extended Analysis README and ignored transient CDF staging/locks. The preceding uncommitted Figure 6 implementation is preserved; no existing observation/Matchup/Metrics/IMI scientific code or products were changed.
- Selection reads saved Metrics, not observations or geographic assets, reusing analysis `select_station` for inclusive missing-rate/min-years/none rules. Default missing fraction <=0.20, 2001, GRDC_dummy and all_common. Exact IDs and consistent observation diagnostics determine matched sets; each metric/page's finite intersection makes all_common curves comparable without an across-metric complete-case filter. Optional pairwise/per-model modes retain explicitly documented matched/per-curve semantics. Coordinates and score thresholds are not filters. Per-curve IDs and counts are recorded in JSON.
- Page 1 shows original signed Metrics; page 2 reads validated saved s12 IMI without recalculation (source hashes, definition version, IDs, period and CSV/NetCDF values/statuses checked). Optional delta means raw compare-baseline, not transformed s12 delta or Figure 6 C1/C2. Existing v2 s12 exponential-error IMI remains the default improvement definition. ECDF is exact right-continuous count(score<=x)/n with equal station weights, finite-value extraction and tie jumps. NumPy linear percentiles at the requested 33/50/68 levels are saved; no means are substituted. Legacy's 50-bin CDF approximation and pair-plot absolute-score transformations are intentionally not used. This is a complementary distribution analysis, not a published Figure 6 CDF reproduction.
- Fixed/automatic axis ranges affect display only; hidden tails remain in the denominator, n and percentiles, with tail counts in CSV. Three product files publish with staging/locking and ordinary-error rollback. Defaults write `analysis/sample_cmf_v430/GRDC_dummy_daily/figure/metrics_cdf.pdf`, `metrics_cdf_summary.csv`, `metrics_cdf_metadata.json`; existing analysis products are retained. Inputs, source commit, implementation hash, formula/convention details and software versions are recorded.
- Actual NAT/LEV sample: 62 availability-selected/common matched IDs, exactly matching the existing s11 selection; all five default metrics have n=62 in both pages. CSV has 15 curves (10 absolute plus 5 IMI). Both PDF pages were rendered and visually inspected. NAT/LEV differences are small and IMI curves concentrate near zero. Fixed limits conceal some absolute tails, e.g. 21 NS values below -1 in each experiment; none are removed from statistics.
- STRICT targeted validation: **28 new CDF tests passed; 93 related tests passed** including existing station-selection and IMI regressions. Coverage includes exact ECDF/ties/finite masks, linear quantiles versus means, aliases, fixed/auto/empty ranges, inclusive Metrics filters, leading-zero/reordered IDs, per-metric/page common sets, multiple comparisons, saved-IMI/no-recalculation, raw delta without IMI files, empty sets/all 12 metrics, stale/conflicting inputs, two-page rendering, no-overwrite preservation, publication rollback and Bash 3.2 wrappers from repository/unrelated directories with spaces/empty range arrays. Independent sample recomputation verified all 15 curve station sets, quantiles and tail counts. All six source CSV/NetCDF files match committed originals; six existing station-selection/Figure 6 files retain their pre-run hashes. Final page renders are pixel-identical to the inspected images. Shell syntax and whitespace checks passed. The existing isolated task environment was reused with no new installation. No full suite, staging, commit or push.

## Publication review for Figure 6 and CDF (2026-10-22)

- The owner authorized committing and pushing the accumulated Figure 6 and CDF workflows, focused tests, documentation, dependency/ignore updates and six generated analysis sample products. Reviewed the branch, file scope and sample exclusions; no production records, source observations, gridded models, credentials or temporary files are included.
- The 101 Figure 6-related and 93 CDF-related passed checks above are completed implementation validations, not rerun for this publication-only step. Source scientific code and sample inputs remain unchanged. GitHub publication uses the connected GitHub plugin and a guarded fast-forward update of `codex/observation-refactor`; no merge into master is requested.

## Analysis defaults for three experiments (2026-10-22)

- Updated analysis s11/s21 periods and direct Python date defaults to 1990. s12/s21 use `glb_15min_kine` as baseline and `glb_15min_full`/`glb_15min_nofld` as comparisons. Figure 6 still inherits its period from the selection CSV/JSON; existing 2001 masks must be regenerated by s11. Multi-comparison calculations, station filters, C1/C2/C3 and saved IMI definitions are unchanged.
- Updated README examples and marked older sample counts as historical. Wrapper tests now specify synthetic periods and comparison arrays independently of editable sample defaults; added two CLI default-period checks.
- STANDARD focused validation: **88 related tests passed** across station selection, Figure 6 and CDF. Six existing Legacy invalid-escape warnings remain. All three shell syntax checks and scoped whitespace checks passed; no full-suite run was needed for configuration changes.
- Representative actual-data integration used current 1990 Metrics/IMI and real GRDC_dummy observations, with results in a temporary directory (Plate Carree for the selection map). Availability selection retained 77 of 100 stations, all matched to the three experiments. Figure 6 generated 108 summary rows and the five-metric CDF 25 curve summaries. All 27 protected observation/metrics/existing-analysis files retained their pre-run SHA-256 hashes. Repository sample outputs were not regenerated. No staging, commit or push.

## Station-level Metrics scatter (2026-10-23)

- Added `analysis/s22-GRDC_dummy-metrics_scatter.sh` and `analysis/scripts/plot_metrics_scatter_pdf.py`, focused tests, documentation and the four designated sample PDF/CSV/JSON outputs. Reused existing Metrics loading/validation, saved observation selection, exact-ID presence sets and guarded publication; no Metrics, observation/model data or existing scientific modules were changed. Scatter locks/staging are ignored.
- Kinematic deliberately remains the baseline, with Full blue circles and NoFLD red triangles overlaid in each of six default panels. Full represents local-inertial dynamics, not an unrestricted full 2D shallow-water solver. Bias absolute values are display-only; all 14 existing Metrics are supported through centralized display rules and aliases. No exponential or IMI transformation is used.
- Saved mask/summary product, period, filter settings and observation diagnostics are checked. `all_common` uses the same finite paired IDs across all comparisons within each metric, without cross-metric complete-case filtering. Pairwise/per-model scatter both require finite baseline/comparison pairs. Statistics use improvement-oriented raw differences after display transformation, exact-zero ties and medians of station changes. Signed source values and raw comparison-minus-baseline deltas remain in the station CSV.
- Auto/fixed/pooled-percentile axes are joint X/Y with equal aspect; hidden points remain in statistics and their counts are recorded. Actual extreme sample scores compressed auto-axis clouds; added central 5–95% insets only where needed, retaining inclusive main axes, all paired statistics, and separate inset provenance/counts. The 1990 sample has 77 stations per default metric, 12 summaries and 924 paired-point rows.
- STRICT targeted validation: **27 new scatter tests passed; 115 related tests passed**, including Figure 6, CDF and station-selection regressions. Coverage includes reordered/leading-zero IDs, per-metric common finite sets, missing/NaN/empty sets, ties, both improvement directions, absolute bias versus signed raw delta, paired medians, all three axis modes, extreme scores/off-axis counts, zoom-only semantics, metadata/hashes, one-page PDF/equal scales, no-overwrite and ordinary render-failure preservation, plus wrappers with external/space-containing paths from repository/unrelated directories. Six existing Legacy invalid-escape warnings remain. No full suite was run; shared scientific code was not changed.
- The sample wrapper ran from an unrelated directory. The final one-page PDF was rendered and visually checked after shortening inset titles; six panels, shared legend, 1:1 lines, markers and annotations are legible. Independent recomputation from the committed source Metrics verified all 924 points and all 12 summary rows, including signed/display values, raw/oriented differences, tie fractions, paired medians/means and off-axis counts. All 19 existing Metrics/analysis files retained their pre-run SHA-256 hashes; all eight recorded input hashes agree. The final focused scatter rerun passed 27 tests after display/provenance refinements, including empty fixed-range arrays. Current isolated Python environment was reused; no dependencies were installed. Implementation is on `codex/observation-refactor`; no commit, push, merge or PR was performed.

## Drainage-area-dependent Metrics and IMI (2026-10-23)

- Added `analysis/s23-GRDC_dummy-metrics_area.sh`, `analysis/scripts/plot_metrics_by_area_pdf.py`, focused tests and the designated PDF/two CSV/JSON sample products. Reused saved-selection validation, exact-ID model-presence sets, Metrics readers, saved IMI CSV/NetCDF/hash/version validation and guarded publication. Kinematic remains the baseline; Full means local-inertial dynamics, not an unrestricted full 2D solver. Existing uncommitted s22 work is preserved.
- Default area comes only from the selection CSV's observed `area_km2`. Explicit model/fallback modes use reported `allocation_area_CaMa` and require identical station/allocation IDs, map, cell indices and area in all requested experiments. Invalid/nonpositive areas and unmatched IDs are recorded. No silent fallback or recomputation of model drainage area occurs.
- Bins are determined once from the area-valid matched inventory, before metric filtering: fixed lower edges define half-open intervals with an open final upper edge; below-first-edge IDs are recorded. Quantile classes use linear quantiles with tied edges collapsed; an empty inventory invents neither quantiles nor boxes. All experiments share each station's area/bin. Absolute all_common uses per-metric finite intersections; undefined saved IMI affects only that metric/comparison group. No cross-metric filtering or IMI recalculation is introduced.
- One 16×11 inch landscape page has six paired metric groups and 12 axes. Absolute bias uses display-only abs, while saved IMI remains signed/versioned. Boxes use linear Q25/50/75 and actual extreme values within 1.5-IQR fences, equal station weights and actual points for n=1/2. Minimum count flags sparse groups but does not exclude them. Eligible counts appear once; valid counts are stored for every box. Auto display uses the group-whisker envelope; off-axis/outlier values remain in all statistics and are counted. Fixed/percentile and optional symmetric IMI views are supported; no secondary count axes are added.
- STRICT targeted validation: **87 related tests passed**, including the initial 31 area tests and existing CDF/scatter regressions. After refining the empty-quantile case, **32 focused area tests passed**. Checks cover exact boundaries and IDs, observed/model/fallback area validity and consistency, all three matching modes, finite scores, unchanged saved IMI, stale/missing/inconsistent IMI rejection, quartiles/whiskers/outliers against Matplotlib's reference, sparse/empty classes, counts, reconstruction/provenance, one-page/12-axis layout, no-overwrite/render-failure preservation and wrappers from repository/unrelated directories with external/space paths and empty range arrays. No shared scientific module changed; no full suite or dependency installation was required.
- Actual 1990 sample: **77 observation-selected, 76 valid observed areas, 76 binned**, with **40/20/10/6** stations in the four fixed classes. Station `2469267` has invalid observed area and is explicitly excluded only from this analysis. Generated **120 summary rows and 2,280 station rows**. Independent recomputation verified every plotted value against original Metrics/saved IMI, exact area membership, counts, means/quantiles/whiskers/outliers, IMI sign fractions and off-axis counts. All **23 existing Metrics/IMI/Analysis files**, including the preceding s22 products, retained their pre-run hashes; all 12 recorded input hashes agreed.
- Actual-data optional checks also succeeded: model-area consistency across all three experiments gave 77 valid areas and class counts 42/18/11/6; GRDC quantile mode gave four classes of 19. These optional products were confined to temporary directories. The default PDF was rendered and visually checked across all 12 axes for labels, colors, boxes, zero lines, outliers/count notes and spacing. Bash syntax and whitespace checks passed. macOS Bash 3.2 runtime remains untested; portable array patterns are retained.
- Only four area outputs are published together under the existing sample Analysis leaf, using a lock/staging/rollback and protected-input hash check. Original observations, model files, extraction/selection/Metrics/IMI definitions and existing analysis products were unchanged. Work remains on `codex/observation-refactor`; no commit, push, merge or PR was performed.

- Pre-commit review (2026-10-23): the owner authorized committing and pushing the accumulated s22 scatter and s23 drainage-area workflows, tests, documentation and designated sample products on `codex/observation-refactor`. Validation results above are completed implementation checks and were not rerun for publication. No scientific inputs or definitions changed.

## GRDC_2019 Station List builder (2026-10-23)

- Added `observation/t10-GRDC_2019_station_list.sh`, `observation/scripts/build_station_list.py` and focused synthetic tests. Explicit 1-based mappings support XLSX/CSV/TSV, optional columns, source order and string IDs. The fixed first five columns use MERIT allocation coordinates/area; original GRDC coordinates and area remain separate. Missing non-ID values retain their station by default; strict mode rejects missing required values. Invalid/duplicate IDs are fatal. XLSX requires the declared `openpyxl>=3.1` dependency.
- Local CSV/JSON outputs include source SHA-256, actual headers/mappings, counts, normalization and validation issues. Guarded publication preserves existing outputs unless overwrite is explicit. Source workbooks, production metadata and all existing discharge/scientific processing remain untouched by the builder; full-data outputs remain ignored by Git.
- Targeted validation: **20 new tests passed**, covering mappings/schema, MERIT/original separation, IDs/leading zeros, duplicates, missing/bounded values, optional columns, three formats, strict mode, deterministic CSV/provenance, overwrite/publication failure and wrapper portability including paths with spaces. Bash syntax and whitespace checks passed. Existing bundled Python/openpyxl was used; no dependencies were installed and no full suite was run.
- Actual Sheet1 run produced **5,921 unique stations**, all with valid MERIT coordinates/areas and original GRDC coordinates/areas; country was missing for **40** stations. All ten output fields for all stations were independently compared with the source cells. The workbook SHA-256 remained unchanged. Formatted blank worksheet rows are counted separately from station records. Numeric Excel IDs without zero-padding formats cannot recover leading zeros already lost in the source; this is reported without inventing zeros.
- Follow-up: review converter metadata precedence/schema before using MERIT primary metadata and preserving original fields downstream. The existing converter still takes coordinates/area from available raw headers; the local t11 wrapper also needs a reviewed Station List path update. Neither is changed here. Work remains on `codex/observation-refactor`; no staging, commit or push was performed.

## GRDC_dummy Station List column alignment (2026-10-23)

- Reordered `observation/sample_discharge/GRDC_dummy/stations_selected.csv` to begin with `station_id,latitude,longitude,area_km2,station_name,river_name`; retained `country,metadata_source,raw_file_status` afterward. The filename, all 100 station IDs, requested order and every named-field value are unchanged, independently verified against the prior tracked CSV and ID manifest. Raw observations and existing generated products were not modified.
- Audited repository Station List consumers. Observation conversion, Matchup extraction, Metrics improvement and hydrographs already read by column name, so no parsing or scientific behavior needed changing. Their reader docstrings now state standard/legacy column-order support; sample and observation documentation describe the common prefix and retained provenance. Existing wrappers continue to use the same path.
- Added **8 passing synthetic regression cases** across all four readers, covering standard/legacy/reversed column orders, six-column-only input and optional provenance, leading-zero IDs, Unicode/quoted names and missing area. Converter regression confirms identical decoded NetCDF and byte-identical station CSV/metadata for old/new orders, including missing-raw placeholders, gaps, zero, missing sentinel and negative discharge. Extraction regression confirms identical decoded variables and named summary fields, including one-/two-cell extraction.
- Targeted run across seven related test modules: **198 passed, 11 failed, 3 deselected**. The 11 failures are existing fixture/configuration mismatches: eight shell tests create only 2001 model data but inherit the unchanged wrapper's 1990 setting; three checks require absent old nat/lev GRDC_sample outputs. These tests/settings/data were not rewritten for this column-order change. The three map-wrapper cases were excluded because the owner had already removed/renamed their wrapper. All four readers also read the actual reordered 100-station CSV successfully; whitespace checks passed. No full suite, dependency installation, staging, commit or push.

## Direct GrADS Matchup and long-term streaming (2026-10-23)

- Extended `matchup/scripts/extract_discharge.py` and the existing s11 wrapper with NetCDF/GrADS selection, explicit CTL/source field/byte-order/time settings and consecutive year arrays/ranges. The sample retains NetCDF/1990 defaults; station text defaults off in the wrapper. Original direct NetCDF API/CLI calls remain supported, including their prior text default. Production GRDC_2019 × 1990–2020 settings and supported/unsupported CTL constructs are documented in the Matchup/model guides; no source CTL or binary is generated or modified.
- Reused the model converter's CTL parser and record planner, extracting shared field/byte-order and exact physical-file-size validation helpers. Supported float32 daily LINEAR grids, annual templates/single multi-year DSET, endian options, YREV and UNDEF retain converter semantics. Binary mode gathers deduplicated allocated cells using one-record read-only mappings that are immediately unmapped. NetCDF gathers required cells by row without loading global planes. Both write at most 32 days of station values at once; summary valid counts accumulate incrementally. Optional text streams from staged NetCDF with one station handle open. Lightweight time planning scales with record count; no full-duration discharge buffer remains.
- Preserved station order, 1-based indices, one-/two-cell sum/missingness rules, units, dimensions, scientific fields and station-summary schema. Added backward-compatible input-format, requested-year, actual-time and CTL/binary provenance. GrADS requires explicit ctl/cama-end interpretation; NetCDF retains stored times without another shift. Existing product-safe lock/staging/overwrite/rollback behavior remains shared. Year duplicates/gaps and source/time/grid/layout errors fail without publishing a partial complete product.
- STRICT targeted validation: **223 tests passed**, three absent historical nat/lev sample checks excluded; one additional **6,000-station test passed**, confirming only three distinct cells were read per day despite repeated allocations. This includes **49 new GrADS cases** covering converter/direct equivalence for both endian orders, YREV, time conventions, annual/single files, shared cells, two-cell missingness, nonfinite values, generic/multiple fields, leap day, year ordering/ranges, invalid/truncated/missing sources, bounded chunks, mid-stream failure preservation and Bash 3.2 wrapper portability. Existing model/Matchup wrapper fixtures now set synthetic years explicitly instead of inheriting sample defaults. A complete synthetic 1990–2020 period (**11,323 days**) passed in both input formats, including a single long binary, and was read by the unchanged Metrics loader. No full suite or dependency installation was required.
- Actual 1990 Full/Kinematic/NoFLD: each **100 stations × 365 records**, with **two two-cell stations**. Direct binary and existing converted NetCDF extraction agreed in every finite float32 bit, missing mask, decoded time, coordinate, allocation index and summary row. The unchanged Metrics daily workflow then generated identical 100-row metrics CSVs from both extraction formats for all three experiments. All results were confined to temporary storage; **315 input/existing-output SHA-256 hashes were unchanged**. Observation, Metrics and Analysis calculations were not edited.
- Current sample CTLs describe 10,000 total daily labels with annual templates; this is consistent with the available 365-record 1990 binaries, but does not extend through 2020. Full production processing remains unverified and requires an actual complete archive plus matching CTL coverage. Unsupported CTL options/layouts fail explicitly. HEAD advanced outside this agent to `de342a3` while this task was active, including initial implementation changes; this agent did not stage, commit or push. Subsequent refinements/tests/documentation remain local on `codex/observation-refactor`.

- Pre-commit review (2026-10-23): the owner authorized committing and pushing the remaining GrADS Matchup memory refinement, 49 focused test cases, synthetic-year fixture correction and documentation on `codex/observation-refactor`. The 223-test run plus additional 6,000-station test and actual-data equivalence results above were completed during implementation and were not rerun for publication. Source data and existing scientific outputs are excluded from this commit.

## Supplementary GrADS CTL generation (2026-10-23)

- Added `models/t01-generate_ctl.sh` and `models/scripts/generate_ctl.py`. Editable Bash settings select experiment/variable arrays, map, inclusive daily labels, byte order, YREV, UNDEF and annual DSET template. Relative datasets resolve from models/ and maps from map/; absolute roots and execution from unrelated directories are supported. This is supplementary preparation until the model generates descriptors itself.
- Reused the map params validator and existing converter CTL parser/file planner. Cross-checked mapdim dimensions/layers; derived centers without hardcoding the global grid. Only outflw/sfcelv single float32 surface planes and daily Gregorian labels are generated. Optional file-size validation uses metadata only; it cannot prove endian, row order, physical values or timing intent. Per-file atomic publication preserves existing CTLs by default; completed files may remain after a later batch publication failure.
- The converter engine is unchanged: annual files follow original CTL-label years, with incremental compressed writing and existing metadata/overwrite safety. s01 changes are comments only, including explicit and seq-generated year arrays. Fixed stale synthetic wrapper fixtures to set their own 2001 year independently of the current 1990 default; added continuous-range coverage.
- STRICT focused verification: **101 tests passed** across `tests/test_generate_ctl.py` and `tests/test_model_conversion.py`. Checks include grid resolutions/centers, malformed/missing metadata, leap days and the 11,323-day period, native template tokens, byte orders/YREV, parser compatibility, invalid settings, atomic/no-overwrite behavior, missing/truncated/oversized binaries, binary-byte preservation, wrapper paths, annual 365/366-record NetCDFs and ctl/cama-end year boundaries. Shell syntax and whitespace checks passed. No full suite or dependency installation was needed.
- Generated six review descriptors outside the repository using the committed 15-minute map. Dimensions, centers, DSET, UNDEF, layout and initial label agree with all six existing sample CTLs. Intentional differences: 11,323 instead of 10,000 labels and named sole fields instead of var. All six original sample files retain identical SHA-256 digests. No annual binaries are available in this checkout, so actual model-file size/value validation is not claimed; binary/conversion tests use synthetic data. Native GrADS is unavailable; compatibility was checked with the existing parser, not a GrADS executable.
- At initial implementation, Matchup accepted NetCDF only. During publication, upstream commit de342a3 added GrADS input and shared converter validation helpers. Preserved those upstream changes and updated the Models guide to describe both routes; this change adds no Matchup code. No Observation, Matchup, Metrics, Analysis, CaMa-Flood source, existing sample CTLs or binary products were modified. macOS Bash 3.2 runtime remains untested; portable array syntax is retained. Changes remain uncommitted on codex/observation-refactor for owner review; no push or PR.

- Pre-commit review (2026-10-23): the owner authorized committing and pushing the CTL generator, wrapper, annual-conversion documentation and focused tests on `codex/observation-refactor`. After integrating upstream de342a3, all 101 converter/CTL tests passed again. Subsequently integrated upstream 6bd1d5e, preserving its direct-Matchup documentation and equivalent synthetic-year fixture correction. The Models guide now reflects upstream direct GrADS Matchup support. No sample binaries or existing CTLs are included in this change.

## Quick Edit policy (2026-10-23)

- Added the owner-requested Quick Edit policy to `AGENTS.md`: minimal focused edits, no tests or output regeneration by default, explicit risk escalation and no automatic commit/push. Documentation only; tests were skipped. The owner authorized committing and pushing this policy and its development-status note; unrelated working-tree changes are excluded.

## Matchup Phase 1 progress and performance (2026-10-23)

- Added monotonic-time, flushed progress with product/experiment/format/period/station/record context, rate-limited year/overall counts and percentages, elapsed time and ETA. `PROGRESS_INTERVAL=10` is configurable in s11/t11; year completion and final successful publication always report. ETA warms up and excludes preparation when estimating extraction speed. Original label-year reporting preserves cama-end semantics. Exclusive preparation/extraction/NetCDF/text/summary/publication timings sum to total; source-read/mapping details are explicitly included within extraction. No timing sidecar changes the product contract.
- Replaced daily NumPy memmap/file reopen with a public-mmap bounded window and one active physical handle. Target 8 MiB, or one larger variable plane plus alignment; only unique station cells are copied. Annual-template switches close the prior source, and a single multi-year physical DSET reuses the handle across label years without retaining years of touched pages. Shared CTL interpretation, offsets, float32, endian/YREV/UNDEF, one-/two-cell rules, time/output schema and publication safeguards are preserved.
- s11 and the owner's existing t11 configuration support bounded experiment batches using `MAX_EXPERIMENT_JOBS=1` by default. Duplicate names fail early. All active jobs are waited on after failure, validation exits or parent interruption; other experiment products remain independent. No annual output splitting, year-parallel extraction, checkpoint/restart or scientific changes were added. Prior uncommitted model-conversion parallelization/settings/CTL changes are preserved and are outside this Phase 1 change.
- Measurements used real 1990 Full data, 365 records, 100/5,921 inventories, explicit source-cache warm-up and three balanced-order repetitions per strategy. Median read/gather seconds (daily/window/whole-file) were **0.0935/0.0516/0.0234** for 100 stations and **0.3228/0.1267/0.0739** for 5,921. Largest process peak RSS was **51.8/54.0/320.5 MiB** and **61.2/66.1/1,023.2 MiB**, respectively. All extracted-byte hashes matched. Whole-file mapping was rejected for its memory growth; the bounded implementation mapped 183 windows rather than 365 daily mappings.
- Separate actual 5,921-station full-pipeline comparison (text off, equal console capture, three alternating-order repetitions) measured medians **1.0111 s baseline / 0.8743 s Phase 1**, about 14% less time. The middle Phase 1 profile was preparation 0.4247 s, extraction 0.2007 s, NetCDF 0.1807 s, summary 0.0615 s and other/publication 0.0051 s. Scientific arrays, finite float32 bits, masks, decoded time, indices, variable metadata and station-summary bytes matched. **311 input/existing-product SHA-256 hashes remained unchanged**; comparison outputs stayed in temporary storage. These warm-cache local results do not establish full-archive, cold-storage or parallel speedups.
- STRICT targeted verification: **143 existing GrADS/Matchup tests passed**, with three unavailable historical nat/lev saved-sample checks excluded; **20 new Phase 1 tests passed**. Tests cover progress/ETA/flush/timing attribution, bounded window/handle reuse and failure cleanup, full synthetic long-period regression, binary/NetCDF equivalence and actual serial/parallel experiment output equivalence, Bash 3.2 concurrency limits and waiting on failures. No full suite, production 1990–2020 run or dependency installation. No Observation/Metrics/Analysis calculations, source CTLs/binaries or existing sample outputs were modified. This agent did not stage, commit or push. During the task, HEAD advanced externally to `cd0cca3`, incorporating implementation/tests and prior user changes; the owner subsequently authorized committing and pushing the remaining Phase 1 documentation. The recorded implementation tests and measurements were reviewed, not rerun for this documentation-only publication.

## Automatic hydrograph detail windows and long-term overview (2026-10-23)

- Extended metrics s13 with observation-only per-station auto windows, fixed manual detail dates, separate overview and a UTF-8 selection CSV. Full START_DATE/END_DATE remain the authoritative saved Metrics/IMI evaluation period; all existing saved provenance checks and score-based sorting remain intact. Existing Python calls with no new options retain the original single fixed-period PDF. Sample dataset/product/1990 defaults remain; an editable observation parent supports production GRDC_2019 paths without Python hardcoding.
- Reused daily reading/date correction and centralized discharge validity. Each complete calendar year must independently reach the configured coverage (default 0.80). Choose the newest qualifying consecutive pair, otherwise the newest qualifying single year. Partial endpoint years never qualify; model data/skill and catalogue counts never select periods. All requested exact string IDs remain. Insufficient stations have blank selected dates/counts/coverage and a separately recorded latest-complete-year diagnostic axis (or actual evaluation span if none is complete). Fixed windows ignore the threshold and must lie inside evaluation dates. No interpolation or maximum-consecutive-gap rule was added.
- Detail pages retain all 1/2/4/6/12 layouts, curves/colors/metadata and saved scores, with station-local period rows and explicit full Metrics/IMI dates. Overview pages omit score tables, share an actual date span and have one raster observation-validity strip per station with year ticks. Thirty complete years of a 1990–2020 evaluation means 1991–2020; zero means full evaluation. Fewer complete years use their actual span; no complete year uses an explicitly labeled evaluation-span fallback.
- Added hydrograph_periods.py for deterministic selection/report fields and guarded bundle publication. All enabled files stage before installation; ordinary failures preserve or roll back existing outputs, overwrite=false checks every target and failed rollback retains recovery copies. Filenames carry existing experiment/evaluation/layout/sort identifiers plus detail configuration, with overview/CSV derived from the detailed PDF stem. Unrelated and disabled products are untouched. Process-kill/power-loss atomicity across multiple files is not guaranteed.
- Reworked only s13 preparation to join each daily source once in modest time blocks. New workflows share one float64 disk-backed aligned buffer for both PDFs, using yearly masks and station slices; source scientific precision/definitions are unchanged. Pages are written incrementally and figures cleared. Scratch alignment is about 1.8 GB for 11,323 days × 5,000 stations × four series; the unchanged daily reader still loads one selected source in RAM (~453 MB for that inventory). No parallel plotting, dependency installation or full-production throughput claim.
- STRICT focused verification: **82 hydrograph tests passed**, including 26 new period/bundle cases and the existing 56 fixed-period/IMI/layout regressions. After the final compact missing-series label adjustment, **26 focused tests passed again**. Coverage includes newest pair vs combined coverage, one-year fallback, missing/invalid/masked/zero values, leap denominators, incomplete years, absent observation IDs, per-panel axes, fixed dates, sorted CSV/coverage, complete-year overview bounds/full span, availability pixels, unchanged saved scores, one read per source, mapped/ordinary array identity, pagination, stale IMI and safe failure/rollback cleanup. Bash syntax and whitespace checks passed; no full suite was run. macOS Bash 3.2 runtime remains untested; portable syntax and external/space-path wrapper regression are retained.
- Actual GRDC_dummy wrapper run from an unrelated directory generated both **17-page PDFs and 100 CSV rows** in temporary review storage: **77 one_year, 23 insufficient_obs**. Independently recomputed every station's observation coverage/latest date from source NetCDF and matched all station IDs/order in both PDFs to CSV. All **17 input/existing-output SHA-256 hashes** were unchanged. The 100-station run took about 24 seconds in this cloud environment; this is not a production benchmark. Generated synthetic 31-year examples additionally confirmed 2018–2019 / 2020 / insufficient cases, 1991–2020 overview bounds and readable 6/12-station layouts. PDFs were rendered and visually inspected; fixed earlier score/period overlaps and two-year tick crowding.
- GRDC_2019 processed observation and long-term Matchup inputs are absent in this checkout, so production end-to-end validation remains outstanding. Review PDFs/CSV are outside the repository; no production/sample source, existing PDF, Observation/Matchup extraction, daily alignment, Metrics/IMI definition or saved product was modified. Work remains uncommitted on codex/observation-refactor; no push or PR.

- Pre-commit review (2026-10-23): the owner authorized committing and pushing the automatic hydrograph period selection, overview, CSV, focused tests and documentation on `codex/observation-refactor`. The 82-test related run, final 26-test focused run and actual/synthetic rendering checks above were completed during implementation and were not rerun for publication. Integrated upstream updates through c3f13a0 before publication, preserving both development-log sections; no hydrograph code conflict occurred. Review artifacts and source/scientific products are excluded from this commit.

## Analysis score table naming (2026-10-23)

- Renamed the analysis Figure 6 workflow to score table: Python summary/plot modules, s12/t12 references, output/lock names, C2 profile label, display text, consumers, test names/imports and README. The old explicit C2 profile token remains an input alias. Existing sample CSV/JSON/PDF filenames were changed with payload SHA-256 preserved; historical source paths/hashes, schema/profile values and paper references inside saved metadata remain generation-time provenance. No calculations or results were regenerated. Syntax/import/reference checks only; pytest and integration tests were skipped. No commit or push.


## Area-partitioned parallel hydrograph PDFs (2026-10-23)

- Extended metrics s13 (and the local production t13 wrapper) with SPLIT_BY_AREA, strictly increasing AREA_THRESHOLDS, MAX_PAGES_PER_PDF, PDF_WORKERS and PAGES_PER_JOB. Global sorting precedes stable area partitioning; unknown/nonpositive areas and observation-insufficient stations remain included. Detail and overview write separate class/numbered-part PDFs plus an index CSV. Existing standardized area metadata precedence is unchanged; no GRDC-area substitution, scientific score, date alignment, availability or discharge changes.
- Parent preparation reads/aligned each source once into aligned.dat; spawned workers open it read-only and render bounded page jobs within a single type/class/part. Poppler pdfunite combines only the corresponding final part, using bounded merge fan-in. Bundle filenames retain configuration identifiers and a deterministic settings hash. An owned-file manifest limits obsolete-part/disabled-companion cleanup to the same bundle; publication rollback covers replaced and removed files. Older Python calls without split-by-area preserve their existing single-PDF workflow.
- Validation: all **88 focused hydrograph tests passed** (bundle, periods, PDF and improvement modules). Small synthetic inventories verified area boundaries/unknowns, order/no omissions, page limits, index accuracy, standardized metadata precedence, unchanged period CSV, sequential/parallel text and pixel equality, overwrite refusal and failure recovery. Python AST/Bash syntax and git diff whitespace checks passed; representative synthetic detail/overview pages were rendered and visually reviewed outside the repository. No full suite, production GRDC_2019 run, sample regeneration, dependency installation, commit or push.

## Consolidated and area-class-balanced Analysis workflows (2026-10-23)

- Started from 5729faa189ff3eb3e5567e389c1a57ca60edc8fe on codex/observation-refactor. Added recommended s11/t11 unweighted and s12/t12 weighted entrypoints using shared run_analysis.py. Retained all ten individual entrypoints. Sample 1990 and production test_cmf_v430_bin / GRDC_2019 / 1990–2020 settings remain distinct; Kinematic remains the reference. Unweighted orchestration executes selection, Score Table, CDF, scatter and grouped-area diagnostics with one editable dataset configuration, validating saved Metrics/IMI rather than recalculating them.
- Unweighted Score Tables retain finite station medians and the CDF retains its existing equal-station ECDF/linear quantiles. New filenames carry _unweighted, figure titles identify unweighted aggregation, and JSON records equal_station plus unweighted_median/unweighted_ecdf. Historical products remain. Shared area_weights.py reuses existing source resolution/binning and implements nominal area eligibility, metric-specific class-balanced weights, weighted means, lower weighted quantiles/medians, tied right-continuous ECDFs and signed improvement fractions. Accurate jump/total summation protects exact 50% class boundaries from floating-point accumulation error.
- Weighted entrypoints inherit the saved observation-selection mask/filter settings. Positive areas at or above the configured first lower edge define the nominal eligible subset; defaults are 1,000/10,000/100,000/1,000,000 km². For each finite metric/panel population, represented classes receive equal total mass and each station has weight 1/(K*n_k). Area source/allocation consistency rules are shared with grouped-area diagnostics. C1/C2/C3 equations are unchanged; area weights aggregate station contributions afterwards. C3 keeps its original unweighted matched-baseline reference, including area-ineligible reference stations. Saved Metrics IMI CDFs remain distinct from Score Table C2.
- Weighted mean/median Score Tables, the two-page weighted CDF, metadata and nominal/effective weight CSVs stage together under one workflow lock, with input hashes rechecked before guarded publication and ordinary-error rollback. Effective station IDs/counts, represented classes and class/station weights remain auditable. Score Table per-cell finite populations and CDF all_common finite intersections retain their existing differences; lower medians agree when the absolute values/IDs/populations agree. Small represented classes can strongly influence summaries; no significance or production-performance claim is made.
- Verification: **140 focused synthetic Analysis tests passed**, followed by **2 additional s12/t12 shell-to-Python product-generation tests**. Coverage includes unchanged unweighted results, source/area boundaries and exclusions, missing/empty-class renormalization, normalized weights, mean/lower median/ECDF/ties/extremes/50% consistency, saved IMI fractions, original C1/C2/C3, step ordering/shared settings, Bash 3.2 entrypoints from unrelated directories with spaces, zero eligible stations, overwrite refusal and rollback. Python AST/Bash syntax and whitespace checks passed. Representative synthetic weighted Score Table and absolute/IMI CDF pages were rendered and visually reviewed outside the repository. Six existing deprecation warnings arise from archived Legacy helper strings. No full suite, production analysis, sample-output regeneration, dependency installation, staging, commit or push.

## Production settings and self-contained samples (2026-10-23)

- Started from HEAD `5729faa` on `codex/observation-refactor`; preserved existing
  uncommitted changes, already removed legacy wrappers and sample products.
  Added `settings/common.sh`, the production profile (now `test_cmf-GRDC.sh`), `load.sh`, a standard-library
  validation/manifest helper and settings documentation. Migrated the 12 current
  production wrappers across Observation, Models, Matchup, Metrics and Analysis.
  Audited all 12 sample wrappers plus the independent map utility; sample
  settings remain self-contained and retain their existing defaults.
- Production precedence is common, profile, local, explicit allowlisted
  BENCHMARK_* invocation. Derivation follows overrides; names/subsets/dates and
  runtime limits are validated without eval or arbitrary profile sourcing.
  Canonical baseline/comparisons survive experiment subsets. Raw model labels
  and physical evaluation dates remain independent; existing cama-end/CTL
  interpretation and all scientific Python implementations are unchanged.
  IMI/global Metrics maps explicitly report their saved-input date authority;
  observation conversion retains source dates and diagnostic map years stay local.
- Preserved stage-specific conversion subset/refusal behavior, parallel limits,
  catalogue fields, compression and visualization options. Sample observation
  roots/products and dataset/map/allocation paths derive from visible settings;
  sort-reference defaults follow BASELINE. Independent absolute/repository-relative
  path overrides remain available. Successful production runs write unique,
  scoped settings JSON manifests with settings/profile/wrapper hashes separately
  from existing scientific provenance and guarded publication.
- Focused validation: **66 configuration/mock-wrapper tests passed** (final installed checkout). All 25
  current wrappers launch from an unrelated directory with spaces; sample
  dataset/product/root edits, production precedence/path/subset/date behavior,
  invalid settings, manifests and failure behavior are covered. All 25 wrappers'
  before/after Python arguments matched after path normalization and ignoring
  independent experiment dispatch order; annual dispatch was limited to one
  synthetic year. Actual macOS Bash 3.2 syntax and Python AST checks passed.
  No scientific data processing, full suite, production benchmark, sample output
  regeneration, dependency installation, staging, commit or push was performed.
## Correct original GRDC coordinate labels (2026-10-23)

- Reviewed and fast-forwarded codex/observation-refactor to upstream 5729faa before edits. Corrected original-coordinate names to lat_GRDC/lon_GRDC across Station List output fields, numeric validation/mapping metadata, COL_LAT_GRDC/COL_LON_GRDC shell settings, --col-lat-grdc/--col-lon-grdc CLI flags, tests and documentation. Original coordinate provenance now says GRDC. Schema is station-list-v2 to distinguish the renamed optional fields; primary MERIT coordinates/area and all numerical processing remain unchanged.
- Updated the bundled observation/sample_discharge/GRDC_dummy/GRDC_MERIT_v400.xlsx by replacing only its two shared-string labels. Verified the other 11 archive members are byte-identical after decompression, preserving worksheet values/IDs/order, formulas and formatting. Opened the result with openpyxl and verified Sheet1 columns 10–12 are lat_GRDC, lon_GRDC, area_GRDC. The production GRDC_2019 workbook and generated Station_List products are absent locally; no unavailable external files or derived scientific products were changed. Column-number mapping continues to accept arbitrary input header spellings; separately stored workbooks and existing generated products require a local update/rerun.
- STANDARD interface-change checks: 20 focused Station List tests passed, including XLSX/CSV/TSV mapping, original/primary separation, provenance, missing values and wrapper/CLI portability. Used existing system Python/openpyxl after the project venv lacked openpyxl; no dependency installation. Shell syntax and whitespace checks passed; no full suite or sample regeneration. No commit or push.

- Pre-commit review (2026-10-23): the owner authorized committing and pushing the GRDC coordinate-label correction, bundled sample workbook, schema/CLI changes, focused tests and documentation on `codex/observation-refactor`. The 20-test result and workbook member-integrity/header checks above were completed during implementation and were not rerun for publication. No production records or regenerated scientific products are included.

- GitHub synchronization (2026-10-23): merged upstream `1f4469c` into the local development branch, preserving the concurrent Analysis/settings work and the GRDC coordinate-label update. Resolved the development-log overlap by retaining both entries; updated the observation README to reflect the production t11 integration. Validation: Python AST and Bash syntax checks passed; staged/unstaged whitespace checks passed and no conflict markers remain. Focused Station List tests could not run because pytest and openpyxl are unavailable in this environment; no dependencies were installed.

## Standardized station metadata and interim manual (2026-10-24)

- Downstream sample Matchup/IMI and sample/production hydrograph defaults now use s12 `processed/stations.csv`; production Matchup/IMI use `OBS_STATIONS_FILE`. The input `STATION_LIST` catalogue remains separate, s11 preparation is optional, and Analysis selection masks retain their independent role. Existing ID/order-list CLI names remain compatible. No station lists or observation records were automatically replaced.
- Conversion checks identical CSV/NetCDF ID order and preserves input catalogue fields in optional `input_station_metadata`, with `observation_metadata_source` distinguishing raw headers from missing-raw placeholders. Primary values are unchanged. Matchup retains missing observation coordinates with a warning while using separate allocation indices. Hydrograph plot lists control IDs/order only; missing standardized metadata are not filled from catalogue/MERIT fields. Missing-raw placeholder coordinate/area definitions continue to follow the input catalogue; changing GRDC/MERIT precedence requires a separate decision.
- Implementation validation: **86 focused tests passed**, then **192 regression tests passed and 2 failed** because historical NAT/LEV GRDC_sample extraction files are absent. This is **278 passed / 2 input-unavailable failures**, not a full-suite pass. Checks cover direct-list/optional-s11 equivalence, missing raw/metadata, ID order, sample/production settings, unchanged extraction values/indices, metric references, Analysis handoff and hydrograph metadata authority. AST, shell syntax and whitespace checks passed; 154 protected source/data hashes and the existing 346 worktree deletions were preserved. Existing scientific results were not regenerated.
- Added Japanese `MANUAL.md`: Section 1 overview, the owner-supplied Section 2.1 Python setup, and remaining chapter placeholders. Reviewed component overviews and updated root, Observation and Metrics READMEs for current implementation/defaults and script names. The manual describes the intended GRDC_dummy synthetic demonstration sample; replacing current real observation values remains future owner work. Documentation commands were inspected but environment setup/workflows were not executed for the manual.
- Pre-commit review: the owner authorized committing and pushing these code/configuration, test and documentation changes. The validation above was completed during implementation and was not rerun for publication. Existing sample-product deletions, raw/processed observations, allocation data and generated products are excluded from staging. During pre-commit review, 30 historical GRDC_sample paths additionally became absent, bringing local deletion entries to 376. The 124 remaining protected files match their recorded hashes; no protected file contents changed. All 376 deletions are left untouched and excluded. No merge, branch change or data restoration is included.

## Local development publication (2026-10-24)

- The owner authorized committing and pushing the completed map-resource refactor,
  approved 17 map copies, and local Observation visualization source/image edits.
  The Observation edits predate the map refactor and were preserved throughout it;
  this publication review checks their Python syntax and diff, without claiming
  new runtime/scientific validation. No observation time-series files are included.
- The 338-passed / 3-unavailable-fixture result is the completed map implementation
  validation and was not rerun for publication. Original map and reference-mask
  hashes were rechecked; inherited CTL whitespace is preserved byte-for-byte.
  The existing LamaH placeholder deletion is excluded. Remote Japanese manual
  documentation from `de7c537` is integrated on the same development branch.
  The development-log conflict was resolved by retaining both local and remote
  entries. The manual and both remote Observation README files match the remote
  versions exactly; no master integration or history rewriting was performed.

## Observation manual Section 2.1 (2026-10-24)

- Added Japanese MANUAL.md Sections 2.1.0–2.1.3 after inspecting upstream ee3ec1e: GRDC_dummy provenance, optional catalogue preparation, required full-source-period conversion and Cartopy/Natural Earth diagnostics. Preserved every other manual section. Updated only directly related English Observation/sample README commands, defaults, paths and metadata authority. Distinguished the 5,921-row catalogue, 100-row input selection and standardized processed/stations.csv.
- Documentation checks confirmed existing shell commands, input/output settings, local links, balanced code fences, unchanged other manual sections and clean whitespace. No tests, conversion, drawing, sample regeneration or dependency installation was performed. The saved PNG has geographic rendering artifacts and was not included as a manual figure; map CLI error-exit propagation and stale production t11 manifest coordinate-variable names were reported without code changes.
- Pre-commit review: the owner authorized committing and pushing this documentation update on codex/observation-refactor. Included this brief status entry as required before publication. Source code, scientific definitions and datasets are unchanged.

## Maintenance before every commit

Before creating a commit, review this document and update it to reflect the proposed changes. Keep implementation status, decisions, unresolved issues, next steps, and validation evidence current. Identify previous test results as historical; do not imply they were rerun. Update the date when the status changes and include the relevant status update in the same commit. If the document already reflects the change accurately, verify it without adding a meaningless edit.

Keep this document free of private observations, credentials, personal identifiers, and machine-specific paths. Use repository-relative paths and synthetic examples. Follow `AGENTS.md` for data inclusion and Git authorization rules.

## Production model output defaults (2026-10-24)

- Switched the production profile to the separately distributed precomputed
  `test_cmf_v430` NetCDF dataset. Kept GrADS generation/conversion as explicit
  utilities reading `test_cmf_v430_bin`; the local 30 GB archive is ignored.
  Updated the shared settings loader, wrappers, component documentation and
  MANUAL.md, including the previously reviewed concise Section 3.3.
- Inspected the local annual NetCDF inventory and representative metadata for
  all three experiments; verified settings/path resolution and mocked wrapper
  behavior, including NetCDF Matchup without CTL and optional GrADS conversion.
  Syntax and diff whitespace checks passed. `pytest` was unavailable in the
  environment, so the suite was not run; no long production benchmark ran.
- The Dropbox URL for the separately distributed 1990–2020 NetCDF dataset is
  still unavailable. No data files were staged or modified.

## NetCDF Matchup read optimization (2026-10-24)

- Updated `matchup/scripts/extract_discharge.py` to read one complete daily
  NetCDF plane and gather allocated cells with NumPy; 32-day output streaming,
  missing-value handling, and primary/secondary-cell sums are preserved. Added
  a synthetic regression test against the former row-wise read logic.
- On the 1440 x 720 production-layout sample, a 90-day C NetCDF API proxy took
  1.228 s for row-wise full-row reads (41,220 calls), 1.010 s for daily planes
  (90 calls), and 1.037 s for 32-day planes (3 calls); checksums matched. Input
  buffers were 0.01, 3.96, and 126.56 MiB respectively. The row-wise timing is
  a full-row proxy, not the exact Python fancy-index operation. The Python
  regression test was not run because pytest and netCDF4 are unavailable in this
  environment; both edited Python files passed in-memory syntax checks and the
  targeted diff passed `git diff --check`. The owner reports the optimized
  production extraction runs faster.
