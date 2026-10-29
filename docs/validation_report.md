# BenchmarkGRM_v2 migration validation report

Validation date: 2026-10-24 23:09 JST

## Overall assessment

All ten stages of both the 1990 sample and 1990–2020 production daily-discharge workflows completed successfully from the new checkout. All 18 regenerated observation/Matchup/Metrics/IMI NetCDF products matched reference array values exactly. Performance metrics and unweighted/weighted numerical summaries were reproduced; three sample Matchup station-summary CSVs contain stale reference observation metadata. The automated suite is **not passing**: **831 passed, 72 failed, 0 skipped** (903 collected; 8 warnings). A clean migration/release cannot be certified while these failures and the external input dependency remain unresolved.

No source code, configuration, existing datasets, or reference results were intentionally modified. No fixes, dependency installations, downloads, commits, or pushes were performed. Original inputs/reference files were never used as output destinations.

## Environment and package version

- Git commit: `5842bd3f8e274a7668dbd844ad2b3564ecfa4858`; branch: `master`; initial working tree: clean.
- Platform: macOS-13.7.8-arm64-arm-64bit.
- Interpreter: Python 3.11.11 from the existing Conda `dy` environment.
- Shell: macOS `/bin/bash` 3.2.57.
- PROJ, Poppler (`pdfinfo`, `pdfunite`, `pdftotext`, `pdftoppm`), and gfortran were available.

| Package | Installed version |
| --- | --- |
| numpy | 2.3.5 |
| pandas | 3.0.3 |
| xarray | 2026.4.0 |
| h5netcdf | 1.8.1 |
| h5py | 3.16.0 |
| pytest | 9.1.1 |
| netCDF4 | 1.7.4 |
| matplotlib | 3.10.8 |
| cartopy | 0.26.0 |
| scipy | 1.17.1 |
| openpyxl | 3.1.5 |

The login-shell default Python was Homebrew Python 3.12.3 and lacked pytest and most declared scientific dependencies. This is an interpreter-selection issue, not missing packages in `dy`. No environment was changed. Matplotlib ran with the Agg backend; caches and temporary files were redirected to the validation workspace. Existing Natural Earth land/coastline cache files were copied locally and reused offline.

## Scope, inputs, and safeguards

README.md, MANUAL.md, AGENTS.md, configuration documentation, active wrappers, and relevant tests were inspected before approval and execution. The scope is the implemented GRDC daily-discharge Q workflow. It does not certify WSE/WSA, new gauge allocation, or a new CaMa-Flood simulation.

- Sample: `GRDC_dummy`, 100 requested stations, 365 days in 1990, KINE baseline with FULL/NOFLD comparisons. Existing artificial raw data were reused; s00 generation was not rerun.
- Production: `GRDC_2019`, 5,921 requested stations, 1990–2020 inclusive, 11,323 evaluation days. Original observation dates were preserved during conversion.
- All 93 production annual NetCDF files (31 per experiment) and six sample NetCDF files were opened successfully for header inspection.
- Existing sample GrADS binaries/CTLs, model maps, visualization maps, allocation tables, observations, and saved benchmark results were available.
- Production observation preparation found 4,176 requested raw files and 1,745 missing requested files. Missing stations were retained as all-missing placeholders. This is input coverage, not a conversion crash. The sample similarly retains its documented missing source station.
- All workflow commands were launched from an unrelated temporary working directory using absolute entrypoint paths.

### Output isolation

All generated data and logs were written to this chat workspace under `work/validation-20261024/`, with separate `run/sample/` and `run/production/` trees. Existing results were references only. No large gridded model dataset, raw observation dataset, or sub-basin map was regenerated. Six sample CTL/binary conversions were checked with `--inspect`; synthetic conversion coverage came from pytest.

Production wrappers were invoked unchanged with supported `BENCHMARK_*` overrides for the Python interpreter, observation/figure outputs, Matchup, Metrics, Analysis, and settings-manifest directories, with `BENCHMARK_OVERWRITE=false`. Weighted Analysis reused the newly generated unweighted station-selection files.

Sample wrappers are self-contained and do not accept equivalent environment overrides. They were executed unchanged through a temporary `python3` forwarding executable on PATH, which changed only CLI input/output paths to point to the isolated intermediate/output trees and set `--overwrite false`. Scientific options, date windows, experiment identities, and processing code were preserved. The forwarding executable rejected any primary output outside the validation tree. Original and effective argument lists were recorded. Some wrapper console messages still display their original paths before forwarding; these are not the actual output destinations.

### Preservation verification

A pre-run SHA-256 baseline covered **8,815 files (49,006,770,032 bytes)**, including source/configuration, existing inputs, external GRDC records reached through the symlink, and reference results. The final verification found **0 changed files, 0 missing files, and 0 changed symlinks** among those originals. Git commit remained unchanged. The report is the sole intended repository addition.

## Automated tests

Command, with `$PYTHON` set to the `dy` interpreter and `$VALIDATION` to the isolated workspace:

```bash
cd "$REPO"
"$PYTHON" -m pytest -ra --tb=short \
  -o "cache_dir=$VALIDATION/cache/pytest" \
  --basetemp "$VALIDATION/tmp/pytest" \
  --junitxml "$VALIDATION/pytest.xml"
```

Exit code: 1; pytest summary: **72 failed, 831 passed, 8 warnings in 193.20 seconds**. No tests were omitted or repaired. All 29 inspected active/settings shell scripts also passed `bash -n`.

| Failure category | Tests | Interpretation |
| --- | ---: | --- |
| Stale wrapper/default/fixture assumptions | 13 | Tests still patch inline production settings, omit the shared settings directory, assume old defaults, or assume a former invocation structure. |
| Dependency/test-fixture incompatibility (netCDF4 stringtochar) | 1 | The fixture fails inside netCDF4.stringtochar with numpy.bytes_ before reaching package ID-reading logic. |
| Missing historical files / stale migration references | 40 | Removed/renamed wrappers, obsolete GRDC_sample/experiment fixtures, original map migration sources, or the removed Fortran reference. |
| Hydrograph behavior/expectation discrepancies | 3 | Part-planning, legacy split dispatch, and observation-absent station area classification differ from test expectations; require contract review. |
| Loader defect: source from bash -c under nounset | 9 | Direct calls to benchmark_load_settings from bash -c fail at settings/load.sh:26 because BASH_SOURCE[1] is absent. |
| Tests target removed internals or changed message | 6 | Reader.maps, MAX_MAP_BYTES, natural_earth_geometries, or an old exception-message expectation. |

These are classifications of observed failures, not proof that all affected implementations are correct. In particular, wrapper/concurrency tests that fail during fixture preparation do not validate the corresponding behavior. The full real-data runs supply separate functional evidence.

The direct-loader failure was also reproduced against the actual checkout, without modifying it:

```bash
bash -eu -c 'source "$1/settings/load.sh"; benchmark_load_settings test_cmf-GRDC metrics-daily' _ "$REPO"
# settings/load.sh: line 26: BASH_SOURCE[1]: unbound variable
```

Normal production wrapper invocation has a caller script and is assessed independently.

## Workflow execution

| Stage | Sample | Production | Main expected products |
| --- | --- | --- | --- |
| Station list | PASS (15.9 s) | PASS (15.4 s) | Station_List.csv and metadata JSON |
| Observation conversion | PASS (1.1 s) | PASS (105.8 s) | discharge.nc, stations.csv, metadata.yaml |
| Observation diagnostics | PASS (1.9 s) | PASS (5.1 s) | Four-panel PNG and station-statistics CSV |
| Model station extraction / Matchup | PASS (20.2 s) | PASS (185.6 s) | Discharge NetCDF and station-summary CSV for each experiment |
| Daily Metrics | PASS (0.9 s) | PASS (23.9 s) | Metric CSV/NetCDF for each experiment |
| Improvement Index | PASS (0.4 s) | PASS (3.3 s) | FULL/KINE and NOFLD/KINE CSV/NetCDF |
| Hydrographs | PASS (5.6 s) | PASS (243.3 s) | Area-class detail/overview PDFs, index CSV, period-selection CSV |
| Global Metrics maps | PASS (27.3 s) | PASS (34.3 s) | Global metric PDF and JSON |
| Unweighted Analysis | PASS (9.4 s) | PASS (17.0 s) | Selection files, median score table, CDF, scatter/area diagnostics |
| Weighted Analysis | PASS (2.7 s) | PASS (6.8 s) | Area-class weights, weighted mean/median tables, weighted CDF |

GrADS direct extraction succeeded for all three sample experiments. Each generated discharge array matched the independently regenerated NetCDF-input extraction exactly: 36,500 values per experiment, maximum absolute difference 0, with matching dates, station IDs, and missing masks. All six sample CTL/binary `--inspect` checks completed successfully.

### Generated artifact checks

| Dataset | Files | PDFs | PDF pages | Invalid/unreadable files |
| --- | ---: | ---: | ---: | ---: |
| sample | 71 | 19 | 63 | 0 |
| production | 91 | 35 | 2003 | 0 |

NetCDF files were opened and their dimensions/variables inspected; CSV/JSON files were parsed; PNG files were verified; all generated PDFs were checked with Poppler. Representative sample and production hydrograph, global-map, and score-table pages were rendered for visual inspection. Byte identity of PDFs is not required because metadata and generation times can differ.

Independent output consistency checks passed for both datasets: station ID uniqueness/order and retention; expected evaluation days; valid-pair count bounds; finite-invalid versus missing-value count semantics; missing-rate identities and the 20% selection rule; balanced represented-area-class contributions and station-weight normalization; and hydrograph station coverage/page plans. Availability selection retained **89 sample stations** and **1,452 production stations**.

## Numerical comparison with saved references

Comparisons used the existing result directories in the checkout as immutable references. Data arrays were compared after NetCDF decoding; date-unit differences, if present, were compared as decoded dates. Station IDs and other string arrays were compared exactly. Numeric CSV fields were compared by column and row, with exact schemas/order checked. JSON numeric and structural differences were recorded separately from path/provenance strings.

Acceptance tolerances: float32 NetCDF `rtol=1e-6`, `atol=1e-6`; float64 NetCDF/CSV/JSON `rtol=1e-10`, `atol=1e-10`; integer/boolean arrays exact. NaN masks were checked independently. Maximum actual differences and exact equality are recorded below; a tolerance does not conceal exactness.

| NetCDF product | Result | Maximum absolute difference | All compared numeric values exact? |
| --- | --- | ---: | --- |
| `sample/observation/discharge.nc` | PASS | 0 | Yes |
| `sample/matchup/glb_15min_full/GRDC_dummy_discharge.nc` | PASS | 0 | Yes |
| `sample/matchup/glb_15min_kine/GRDC_dummy_discharge.nc` | PASS | 0 | Yes |
| `sample/matchup/glb_15min_nofld/GRDC_dummy_discharge.nc` | PASS | 0 | Yes |
| `sample/metrics/comparison/GRDC_dummy_daily/glb_15min_full_vs_glb_15min_kine.nc` | PASS | 0 | Yes |
| `sample/metrics/comparison/GRDC_dummy_daily/glb_15min_nofld_vs_glb_15min_kine.nc` | PASS | 0 | Yes |
| `sample/metrics/glb_15min_full/GRDC_dummy_daily_metrics.nc` | PASS | 0 | Yes |
| `sample/metrics/glb_15min_kine/GRDC_dummy_daily_metrics.nc` | PASS | 0 | Yes |
| `sample/metrics/glb_15min_nofld/GRDC_dummy_daily_metrics.nc` | PASS | 0 | Yes |
| `production/observation/discharge.nc` | PASS | 0 | Yes |
| `production/matchup/glb_15min_full/GRDC_2019_discharge.nc` | PASS | 0 | Yes |
| `production/matchup/glb_15min_kine/GRDC_2019_discharge.nc` | PASS | 0 | Yes |
| `production/matchup/glb_15min_nofld/GRDC_2019_discharge.nc` | PASS | 0 | Yes |
| `production/metrics/comparison/GRDC_2019_daily/glb_15min_full_vs_glb_15min_kine.nc` | PASS | 0 | Yes |
| `production/metrics/comparison/GRDC_2019_daily/glb_15min_nofld_vs_glb_15min_kine.nc` | PASS | 0 | Yes |
| `production/metrics/glb_15min_full/GRDC_2019_daily_metrics.nc` | PASS | 0 | Yes |
| `production/metrics/glb_15min_kine/GRDC_2019_daily_metrics.nc` | PASS | 0 | Yes |
| `production/metrics/glb_15min_nofld/GRDC_2019_daily_metrics.nc` | PASS | 0 | Yes |

Compared 18 NetCDF products, 50 CSV products, and 20 JSON products with saved references. Full per-variable/per-column differences are retained in comparison JSON evidence.

All 18 NetCDF array comparisons were exact, with maximum absolute difference 0 and matching missing masks. No variable-attribute differences were found. All 20 compared JSON products had matching numeric values and structure. All 50 CSV comparisons matched numerical contents except the observation-count fields in the three sample station summaries described below; all performance metrics, IMI, station selection, weights, and unweighted/weighted scores matched. Both observation metadata YAML files and the sample observation diagnostic PNG were byte-identical to their references. The production observation diagnostic PNG differs in background/layout and dimensions, as described below; its station-statistics CSV matches. All 54 generated PDFs had the same page counts as their corresponding references. Six representative first pages (sample/production hydrograph, global map, and weighted-median score table) were rendered at a 1,600-pixel maximum dimension and were pixel-identical to reference renders. These six pages and the production observation diagnostic PNG were visually inspected with no obvious clipping or missing content. This is representative visual review, not inspection of every PDF page.

The production observation discharge comparison covered **462,299,838 elements**. Changed NetCDF global attributes were inspected separately from arrays; output paths, creation times, history, and nested source-provenance references can change in isolated reruns. Variable-attribute differences are retained in the evidence.

### Reference discrepancies

- `sample/matchup/glb_15min_full/GRDC_dummy_station_summary.csv`:
  Numerical differences: n_observations, n_expected; non-provenance text differences: start_time, end_time, qc_status, observation_metadata_source. Rows: [100, 100]; same columns: True.
- `sample/matchup/glb_15min_kine/GRDC_dummy_station_summary.csv`:
  Numerical differences: n_observations, n_expected; non-provenance text differences: start_time, end_time, qc_status, observation_metadata_source. Rows: [100, 100]; same columns: True.
- `sample/matchup/glb_15min_nofld/GRDC_dummy_station_summary.csv`:
  Numerical differences: n_observations, n_expected; non-provenance text differences: start_time, end_time, qc_status, observation_metadata_source. Rows: [100, 100]; same columns: True.

The production observation diagnostic PNG is 2400 × 1630 pixels, whereas its saved reference is 2082 × 1343. The current output uses the documented Cartopy/Natural Earth background; the saved reference uses the native benchmark map background. Both display the same diagnostic counts and the station-statistics CSV is identical. This is a visual-reference mismatch, without a numerical diagnostic difference.


In the three supplied sample Matchup station-summary CSVs, 99 stations retain pre-artificial observation metadata (`raw_preserved`, long original observation periods/counts). Regeneration from the current artificial processed observations yields `artificial_test_discharge`, the 1990 source period, and corresponding counts. Model discharge arrays themselves match. This is stale/mixed sample-reference metadata, not evidence of changed model flow or changed performance calculations. Reference files were left untouched. Absolute versus relative `station_selection_source` paths in score tables are provenance differences; they do not change numerical scores.

## Portability and external references

- Static inspection found no hard-coded workstation/data absolute paths in active Python and shell source under observation, models, matchup, metrics, analysis, map, and settings.
- Production `observation/discharge/GRDC_2019/GRDC_Day` is an absolute symlink to a shared external-volume dataset reached through the previous local work hierarchy. It was followed read-only with approval. The checkout is therefore **not self-contained with respect to production observations**; moving to a machine without that target will break observation conversion.
- Three directories under `models/_test_cmf_v430_bin/` are also absolute symlinks to external CaMa-Flood outputs. They were inventoried but are not used by the current NetCDF production profile or the sample GrADS validation.
- Obsolete paths such as `map/glb_15min/`, GRDC_sample fixtures, and renamed wrapper filenames are still referenced by tests/migration inventories. These should not be confused with missing current-profile model inputs.
- Recorded old absolute paths in saved metadata/generation summaries are provenance unless the executing code opens them. The current dummy converter checks its stored original path for output-overlap protection but reads the supplied dummy files and summary, rather than reopening the old originals.
- Runtime Python/package dependencies and geographic caches remain external environment prerequisites. They are distinct from previous project source-code dependencies.

## Issues and prioritized recommendations

| Priority | Classification | Finding and impact | Recommended next step |
| --- | --- | --- | --- |
| P1 | Validation / migration | 72 automated failures prevent a clean test-suite acceptance claim. Forty refer to missing historical files; other fixtures assume old wrappers/defaults. | Reconcile tests and migration inventories with current supported entrypoints and fixtures; decide explicitly which historical byte/rendering comparisons must be retained. Rerun affected tests, then the complete suite. |
| P1 | External input dependency | Production raw observations depend on an absolute external symlink. Successful execution here does not demonstrate standalone relocation. | Document/configure the external input root explicitly or arrange an authorized local data layout; verify relocation without the old absolute target. Do not redistribute GRDC data as a shortcut. |
| P2 | Reference provenance | Three sample Matchup station-summary CSVs retain real-observation metadata although the current sample observations are artificial. | After owner review, regenerate only the affected reference metadata/products and record provenance; do not replace them automatically. |
| P2 | Software defect / invocation scope | benchmark_load_settings fails under bash -eu -c with BASH_SOURCE[1] unset; reproduced directly, affecting nine tests. | Handle a missing caller frame or explicitly define and test a wrapper-only API. Preserve the normal-wrapper behavior. |
| P2 | Input coverage | 1,745 of 5,921 requested production stations have no matching raw file. | Review catalogue/source coverage and communicate placeholder/exclusion counts; acquire missing inputs only if required and authorized. |
| P2 | Behavior contract | Three hydrograph tests disagree about splitting/dispatch and observation-absent station area metadata. | Review intended part-planning and area precedence, then correct the implementation or stale expectations based on that decision. |
| P2 | Dependency / test fixture | Fixed-width NetCDF3 ID fixture fails in netCDF4.stringtochar with numpy.bytes_. | Validate a supported fixture-creation method and dependency combination, then rerun the leading-zero ID test; no package-reader regression was established by this fixture failure. |
| P3 | Visual reference | The production observation diagnostic PNG uses a different background/layout and dimensions from the saved reference; the statistics CSV matches. | Review and version the intended observation-map baseline before refreshing the reference image. |
| P3 | Environment setup | The default shell interpreter lacks the required packages; dy works. | Document the required environment activation/interpreter selection; avoid relying on an arbitrary python3 on PATH. |
| P3 | Test coverage maintenance | Six tests target removed internal attributes/functions or an old message. | Prefer current observable contracts where appropriate and restore meaningful coverage without weakening scientific assertions. |

P1 means acceptance/portability must be resolved before declaring a clean migration. P2 means a reproducible defect, inconsistent reference, input limitation, or unresolved behavior contract requiring review. P3 covers setup/documentation/test-maintenance improvements. No fixes were applied.

## Evidence and reproducibility

Detailed local evidence is retained in the chat workspace under `work/validation-20261024/`:

- `environment.json`, `baseline.json`, `integrity_after.json`, `symlinks.json`
- `pytest.xml`, `pytest_failures.json`, `pytest_failure_categories.json`, `logs/pytest.log`
- `stages.jsonl` (commands, environment overrides, working directories, return codes, timings)
- `sample_invocations.jsonl` (sample wrapper original/effective CLI arguments)
- `model_headers.json`, `shell_syntax.json`, `map_integrity.json`, `active_absolute_path_audit.json`
- `comparisons.json`, `grads_netcdf_comparison.json`, `artifact_inventory.json`, `independent_invariants.json`
- `sample_visual_comparison.json`, `production_visual_comparison.json`, `production_observation_visual_comparison.json`
- `logs/` and `visual/` for workflow logs and representative PDF renders

Generated observation/model time series remain local validation data and are not included in this report or staged for Git. Existing references are regression baselines, not independent scientific truth. Exact agreement demonstrates reproducibility of the checked implementation/inputs; it does not establish model-ranking robustness or validate unimplemented observation variables.

## Appendix: all failed pytest cases

| Module | Failed test | Category |
| --- | --- | --- |
| `tests.test_area_weights` | `test_four_entrypoints_bash32_and_paths[t-GRDC_2019-unweighted]` | Stale wrapper/default/fixture assumptions |
| `tests.test_area_weights` | `test_four_entrypoints_bash32_and_paths[t-GRDC_2019-weighted]` | Stale wrapper/default/fixture assumptions |
| `tests.test_area_weights` | `test_weighted_shell_entrypoints_generate_products[t-GRDC_2019]` | Stale wrapper/default/fixture assumptions |
| `tests.test_daily_metrics` | `test_fixed_width_netcdf3_station_ids_preserve_leading_zeros` | Dependency/test-fixture incompatibility (netCDF4 stringtochar) |
| `tests.test_daily_metrics` | `test_repository_sample_end_to_end_with_independent_pair_counts[glb_15min_nat]` | Missing historical files / stale migration references |
| `tests.test_daily_metrics` | `test_repository_sample_end_to_end_with_independent_pair_counts[glb_15min_lev]` | Missing historical files / stale migration references |
| `tests.test_hydrograph_bundle` | `test_planner_no_empty_parts_limit_and_type_separation` | Hydrograph behavior/expectation discrepancies |
| `tests.test_hydrograph_bundle` | `test_parallel_equivalence_index_period_csv_and_overwrite` | Hydrograph behavior/expectation discrepancies |
| `tests.test_hydrograph_bundle` | `test_actual_area_outputs_keep_metadata_precedence` | Hydrograph behavior/expectation discrepancies |
| `tests.test_map_resources` | `test_migration_hashes_sizes_and_native_layout` | Missing historical files / stale migration references |
| `tests.test_map_resources` | `test_map_overrides_are_independent` | Loader defect: source from bash -c under nounset |
| `tests.test_map_resources` | `test_migrated_background_preserves_benchmark_rendering[platecarree]` | Missing historical files / stale migration references |
| `tests.test_map_resources` | `test_migrated_background_preserves_benchmark_rendering[robinson]` | Missing historical files / stale migration references |
| `tests.test_matchup_extraction` | `test_repository_sample_outputs_are_portable[glb_15min_nat]` | Missing historical files / stale migration references |
| `tests.test_matchup_extraction` | `test_repository_sample_outputs_are_portable[glb_15min_lev]` | Missing historical files / stale migration references |
| `tests.test_matchup_extraction` | `test_sample_migration_preserves_all_original_bytes` | Missing historical files / stale migration references |
| `tests.test_matchup_progress` | `test_reader_lifetime_across_label_years_and_progress_timings[False]` | Tests target removed internals or changed message |
| `tests.test_matchup_progress` | `test_reader_lifetime_across_label_years_and_progress_timings[True]` | Tests target removed internals or changed message |
| `tests.test_matchup_progress` | `test_window_remaps_but_handle_is_reused_and_failure_closes_everything` | Tests target removed internals or changed message |
| `tests.test_matchup_progress` | `test_experiment_parallel_limit_and_failure_waiting[False-1-t11-GRDC_2019_extract.sh]` | Stale wrapper/default/fixture assumptions |
| `tests.test_matchup_progress` | `test_experiment_parallel_limit_and_failure_waiting[False-2-t11-GRDC_2019_extract.sh]` | Stale wrapper/default/fixture assumptions |
| `tests.test_matchup_progress` | `test_experiment_parallel_limit_and_failure_waiting[True-1-t11-GRDC_2019_extract.sh]` | Stale wrapper/default/fixture assumptions |
| `tests.test_matchup_progress` | `test_experiment_parallel_limit_and_failure_waiting[True-2-t11-GRDC_2019_extract.sh]` | Stale wrapper/default/fixture assumptions |
| `tests.test_matchup_progress` | `test_parallel_experiments_equal_independent_serial_outputs[t11-GRDC_2019_extract.sh]` | Stale wrapper/default/fixture assumptions |
| `tests.test_metrics_by_area_pdf` | `test_wrapper_from_any_directory_external_space_paths[root]` | Missing historical files / stale migration references |
| `tests.test_metrics_by_area_pdf` | `test_wrapper_from_any_directory_external_space_paths[unrelated]` | Missing historical files / stale migration references |
| `tests.test_metrics_cdf_pdf` | `test_wrapper_portability_and_empty_range_array_bash32[False-False]` | Missing historical files / stale migration references |
| `tests.test_metrics_cdf_pdf` | `test_wrapper_portability_and_empty_range_array_bash32[True-True]` | Missing historical files / stale migration references |
| `tests.test_metrics_scatter_pdf` | `test_wrapper_settings_paths_with_spaces[root]` | Missing historical files / stale migration references |
| `tests.test_metrics_scatter_pdf` | `test_wrapper_settings_paths_with_spaces[unrelated]` | Missing historical files / stale migration references |
| `tests.test_model_conversion` | `test_shell_settings_and_working_directory[False-root]` | Missing historical files / stale migration references |
| `tests.test_model_conversion` | `test_shell_settings_and_working_directory[False-unrelated]` | Missing historical files / stale migration references |
| `tests.test_model_conversion` | `test_shell_settings_and_working_directory[True-root]` | Missing historical files / stale migration references |
| `tests.test_model_conversion` | `test_shell_settings_and_working_directory[True-unrelated]` | Missing historical files / stale migration references |
| `tests.test_model_conversion` | `test_shell_requires_ctl_before_creating_output` | Missing historical files / stale migration references |
| `tests.test_model_conversion` | `test_shell_multiple_experiments_and_variables[root]` | Missing historical files / stale migration references |
| `tests.test_model_conversion` | `test_shell_multiple_experiments_and_variables[unrelated]` | Missing historical files / stale migration references |
| `tests.test_model_conversion` | `test_shell_batch_stops_at_missing_ctl` | Missing historical files / stale migration references |
| `tests.test_model_conversion` | `test_shell_explicit_external_dataset_roots` | Missing historical files / stale migration references |
| `tests.test_model_conversion` | `test_shell_multiple_years_matches_direct_engine[(1999 2000)]` | Missing historical files / stale migration references |
| `tests.test_model_conversion` | `test_shell_multiple_years_matches_direct_engine[($(seq 1999 2000))]` | Missing historical files / stale migration references |
| `tests.test_model_parallel` | `test_parallel_annual_outputs_equal_sequential_converter_and_no_overwrite[s01-convert_grads_to_netcdf.sh]` | Missing historical files / stale migration references |
| `tests.test_model_parallel` | `test_parallel_annual_outputs_equal_sequential_converter_and_no_overwrite[t02-convert_grads_to_netcdf.sh]` | Stale wrapper/default/fixture assumptions |
| `tests.test_model_parallel` | `test_concurrency_limit_and_waiting_on_worker_failure[False-s01-convert_grads_to_netcdf.sh]` | Missing historical files / stale migration references |
| `tests.test_model_parallel` | `test_concurrency_limit_and_waiting_on_worker_failure[False-t02-convert_grads_to_netcdf.sh]` | Stale wrapper/default/fixture assumptions |
| `tests.test_model_parallel` | `test_concurrency_limit_and_waiting_on_worker_failure[True-s01-convert_grads_to_netcdf.sh]` | Missing historical files / stale migration references |
| `tests.test_model_parallel` | `test_concurrency_limit_and_waiting_on_worker_failure[True-t02-convert_grads_to_netcdf.sh]` | Stale wrapper/default/fixture assumptions |
| `tests.test_model_parallel` | `test_invalid_year_or_job_settings_fail_before_workers[()-2]` | Missing historical files / stale migration references |
| `tests.test_model_parallel` | `test_invalid_year_or_job_settings_fail_before_workers[(2000 2000)-2]` | Missing historical files / stale migration references |
| `tests.test_model_parallel` | `test_invalid_year_or_job_settings_fail_before_workers[(2000-2001)-2]` | Missing historical files / stale migration references |
| `tests.test_model_parallel` | `test_invalid_year_or_job_settings_fail_before_workers[(2000)-0]` | Missing historical files / stale migration references |
| `tests.test_observation_map_plot` | `test_compact_panels_zero_negative_missing_and_norms[means0]` | Tests target removed internals or changed message |
| `tests.test_observation_map_plot` | `test_compact_panels_zero_negative_missing_and_norms[means1]` | Tests target removed internals or changed message |
| `tests.test_observation_map_plot` | `test_missing_cartopy_message_is_actionable` | Tests target removed internals or changed message |
| `tests.test_observation_wrappers` | `test_converter_wrapper_is_independent_of_cwd[root]` | Missing historical files / stale migration references |
| `tests.test_observation_wrappers` | `test_converter_wrapper_is_independent_of_cwd[observation]` | Missing historical files / stale migration references |
| `tests.test_observation_wrappers` | `test_converter_wrapper_is_independent_of_cwd[unrelated]` | Missing historical files / stale migration references |
| `tests.test_observation_wrappers` | `test_relocated_sample_helper_from_unrelated_cwd` | Missing historical files / stale migration references |
| `tests.test_score_table_summary` | `test_wrapper_from_both_directories_with_spaces[False]` | Missing historical files / stale migration references |
| `tests.test_score_table_summary` | `test_wrapper_from_both_directories_with_spaces[True]` | Missing historical files / stale migration references |
| `tests.test_settings` | `test_profile_identity_and_defaults` | Loader defect: source from bash -c under nounset |
| `tests.test_settings` | `test_precedence_and_paths` | Loader defect: source from bash -c under nounset |
| `tests.test_settings` | `test_subsets_dates_and_parallel` | Loader defect: source from bash -c under nounset |
| `tests.test_settings` | `test_effective_workers_respect_global_stage_and_task_caps` | Loader defect: source from bash -c under nounset |
| `tests.test_settings` | `test_production_parallel_stages_are_capped_by_global_setting` | Stale wrapper/default/fixture assumptions |
| `tests.test_settings` | `test_analysis_output_override_updates_saved_mask` | Loader defect: source from bash -c under nounset |
| `tests.test_settings` | `test_dataset_override_updates_netcdf_destination` | Loader defect: source from bash -c under nounset |
| `tests.test_settings` | `test_netcdf_default_paths_need_no_conversion_destination_suffix` | Loader defect: source from bash -c under nounset |
| `tests.test_settings` | `test_production_matchup_reads_netcdf_without_ctl` | Stale wrapper/default/fixture assumptions |
| `tests.test_station_list_builder.StationListTests` | `test_cli_and_wrapper_from_unrelated_directory` | Missing historical files / stale migration references |
| `tests.test_station_metadata_workflow` | `test_production_converter_catalogue_and_metadata_overrides_stay_independent` | Loader defect: source from bash -c under nounset |
| `tests.test_subbasin` | `test_primary_against_actual_bounds_checked_fortran` | Missing historical files / stale migration references |
