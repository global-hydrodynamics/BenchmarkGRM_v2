# AGENTS.md — Development guidance for Benchmark_v2

This file provides standing instructions for AI coding agents working in this repository. Read only the source and documentation directly relevant to the requested change; apply the risk-based workflow in Sections 7–8. If an instruction conflicts with an explicit request from the repository owner, ask for clarification when the conflict could affect scientific results, data integrity, or redistribution rights.

## 1. Project purpose and scope

Benchmark_v2 is being developed as a portable, reproducible framework for evaluating large-scale river hydrodynamic models against observations of river discharge (Q), water surface elevation (WSE), and water surface area (WSA). Its scientific basis is Zhou et al. (2025), *Benchmark framework for global river models*, JAMES, DOI: 10.1029/2024MS004379.

The present repository primarily implements **observation preparation for GRDC daily discharge**. The legacy end-to-end benchmarking system and other observation products have not yet been fully migrated. Never describe an unimplemented or untested workflow as working.

The overarching aim is to modernize paths, packaging, reproducibility, tests, and dependencies **without silently changing published scientific definitions or numerical results**.

## 2. Architectural boundaries

Keep these concerns distinct:

1. **Observations:** source-specific parsing, metadata, normalization, diagnostics, and validation, independent of CaMa-Flood and any river-network grid.
2. **Model preparation and gauge allocation:** matching gauges to model cells and extracting model time series. This is a separate future/legacy workflow.
3. **Benchmark evaluation:** station selection, observational/model comparison, statistics, figures, and L1/L2/L3 aggregation based on the published benchmark methodology.

Do not insert model-grid indices, model-specific station allocation, or study-specific station filters into standardized observation datasets. Do not silently combine stations that appear in multiple observation products.

## 3. Agreed target directory layout

**The following is the target for the upcoming refactor, not a claim that the current checkout already has this structure:**

```text
Benchmark_v2/
  AGENTS.md
  README.md
  requirements.txt
  s00-python_setup.sh
  observation/
    README.md
    s11-GRDC_dummy_convert.sh
    v11-show_map_grdc.sh
    scripts/                  # Python package, currently imported as `scripts`
      convert.py
      show_map_grdc.py
      converters/
      common/
    assets/
      world_land.geojson
    discharge/
      GRDC_2019/
        raw_day/              # private, not tracked
        processed/            # generated, not tracked
      LamaH/                  # future independent source dataset
    sample_discharge/
      GRDC_sample/
        README.md
        grdc_ids.txt
        stations_selected.csv
        stations_selected.xlsx
        copy_grdc_sample.py
        raw_day/              # 20 real GRDC sample files: owner-approved repository inclusion
        processed/            # approved sample products, trackable
        figures/              # approved sample figures, trackable
  tests/
```

For this layout refactor, move the current `observation/GRDC_sample/` folder to `observation/sample_discharge/GRDC_sample/`. Keep the shell wrappers under `observation/` and the Python package under `observation/scripts/`, unless explicitly instructed otherwise. `observation/discharge/GRDC_2019/` and `observation/discharge/LamaH/` are data locations, not Python packages.

Update **all** affected relative/absolute paths in scripts, tests, comments, READMEs, examples, and configuration. Shell scripts must resolve their own location and work when invoked from a different current working directory. Prefer user-editable paths/configuration over hard-coded workstation-specific paths. Avoid creating extra nested `observation/observation/` packages.

## 4. Observation data contract (v0.1)

Treat the current GRDC daily profile as an interface that must remain backward-compatible unless a schema change is explicitly approved:

- Each observation product independently produces `discharge.nc`, `stations.csv`, and `metadata.yaml`.
- NetCDF `discharge(time, station)` contains daily river discharge as float32 in `m3 s-1`; `station_id(station)` retains original station IDs as strings, including leading zeros. `time` is a calendar/date coordinate encoded in a CF-compatible manner. `latitude(station)`, `longitude(station)`, and `area_km2(station)` carry station information.
- The CSV supplies one unique row per station, in an order consistent with the NetCDF, with source metadata, dates, observed-value counts, and provenance. Product-specific fields may supplement the common fields.
- GRDC's documented `-999.000` sentinel is missing. **Zero discharge is a valid measurement.** Other negative values are not silently filtered: preserve and flag/review as appropriate to the existing converter contract.
- Preserve actual source dates and all available observations. Do not interpolate, adjust timestamps, invent time bounds, or exclude stations on catchment area, missing fraction, or overlap duration during conversion.
- Do not implicitly change metadata meanings, units, naming, station ordering, quality-control policy, or NetCDF encoding.

Future LamaH and CAMELS support should use independent source parsers with shared writing/validation interfaces. Satellite/irregular time series require a separately specified profile preserving actual observation times; do not force them into the daily schema or implement an unreviewed ragged-array layout.

## 5. Scientific invariants and metrics

- Preserve the existing benchmark science from Zhou et al. (2025), including the distinction between L1 time series, L2 statistics, and L3 cross-model comparisons. Do not invent or alter metric definitions without explicit approval.
- For the existing `v11` GRDC observation diagnostic, restrict all statistics to the inclusive configured year range; valid-day availability is `n_valid_days / 365.2425`; first and last valid dates are decimal Gregorian years; average discharge uses only valid values; actual zeros remain valid.
- **Owner-approved daily alignment policy (20 October 2026):** daily metrics may ignore unconfirmed clock/timezone differences strictly shorter than 24 hours within the same resulting calendar-date label. Apply known `cama-end` interval-end correction first; retain source daily date labels for `ctl` or absent timing details and record the assumption. Do not infer an extra full-day shift or search neighboring dates. Duplicate resulting daily labels and true subdaily aggregation remain errors. This evaluation policy does not alter observation conversion or source timestamps.
- Refactoring should change **where files are found**, not their numeric contents or scientific interpretation. Preserve outputs within expected floating-point tolerances. Document intentional numerical changes separately and request approval.

## 6. Data privacy, licensing, and Git hygiene

**GRDC raw observations and derived station time series are restricted.** Do not add, stage, commit, push, publish, or package them into public examples without permission. This restriction applies even when a tiny sample is selected and even when the working repository is private.

**Owner-approved Git policy (20 October 2026):** designated observation, matchup and metrics sample directories are approved for tracking recursively, including raw records, NetCDF, CSV, text, configuration, and figures. This supersedes the earlier exception limited to 20 GRDC raw files and three standardized sample products. Retain source, provenance, license, and reuse notices. This policy does not authorize an automatic commit or push, or inclusion of production datasets.

- Track source code, scripts, configuration templates, documentation, and required software assets. Shared `scripts/`, `assets/`, `docs/`, `config/`, `configs/`, and `templates/` directories under `observation/`, `models/`, `matchup/`, and `metrics/` are explicitly allowed; review `.gitignore` when adding another software directory.
- Track all data formats recursively under `observation/sample_*/`, `matchup/sample_*/`, and `metrics/sample_*/`. Caches, temporary files, credentials, and in-progress extraction directories remain excluded everywhere.
- Under `models/sample_*/`, track CTL files and small metadata/configuration/documentation files only. Model `.bin` and `.nc` files remain ignored recursively in both `sample_cmf_v430_bin/` and `sample_cmf_v430/`; other large binary formats remain excluded. Git cannot enforce metadata file sizes, so review them before staging.
- Ignore production dataset directories under all four roots, including `observation/discharge/`, and production processed data, figures, and large outputs outside designated samples. Root-level utilities and small configuration files remain trackable. Existing `observation/discharge/README.md` and `observation/discharge/LamaH/.gitkeep` are explicit documentation/placeholder exceptions; production records remain excluded. Do not put production records in a sample or shared software directory to bypass exclusions.
- Keep model grids under `models/` and extracted station data under `matchup/`; do not move extracted products into `models/`.
- Map resources are separate: `MODEL_MAP_DIR` (`map/cama-flood/glb_15min/`) serves model grids/allocation; `VIS_MAP_DIR` (`map/visualization/cama_glb_15min/`) serves benchmark maps. Observation maps use Cartopy. Preserve exact-file Git allowlists: nine original/model inputs and eight visualization inputs/reference products, as inventoried in `docs/map_migration_inventory.json`. The owner approved distributing these existing sample files, including the validated sub-basin binary/CTL/JSON. Retain the original `map/glb_15min/` directory. User additions, other maps, figures, caches and temporary products stay ignored. Keep shell entrypoints directly under `map/`; sub-basin regeneration is optional and must not write into model-map directories.
- Inspect `git ls-files` as well as `git check-ignore --no-index -v`, `git status`, and, where useful, `git add -n` before staging. Ignore rules do not remove tracked files. Report tracked production records without deleting or untracking them; obtain explicit authorization for either action. Never use `git add -f` to bypass these exclusions.
- **Important repository fact as of October 2026:** the GitHub repository initially contained 20 genuine GRDC files in `observation/GRDC_sample/raw_day/`. Before moving directories or staging changes, inspect what Git already tracks (e.g., `git ls-files`). Adding `.gitignore` does not untrack committed data. The owner later authorized copying these files to the new sample path and including that specific sample in the repository upload. Preserve the legacy originals until their removal is separately authorized.
- Removal of tracked data from the current tree and permanent history rewriting are distinct operations. Do not rewrite Git history or force-push without explicit approval and a backup/recovery plan.
- The owner approved ordinary-file tracking of upstream `legacy/CaMa-Flood_v4/` and `legacy/AllocRiverGauge/` reference snapshots on 21 October 2026, including their upstream-tracked support/example assets. Preserve LICENSE files, source commits and provenance in `legacy/README.md`. Do not stage nested `.git/` metadata or gitlinks. This exception does not authorize production data or private GRDC discharge additions; retain other data-root policies.
- Keep genuine observation data on authorized local storage. Use synthetic fixtures for automated tests and examples that may be shared.
- Do not commit credentials, personal tokens, license-restricted maps, or private infrastructure paths.

## 7. Risk-based development workflow

**Optimize for rapid, scientifically safe iteration. Apply validation effort in proportion to the risk of the change, not the size or complexity of the repository.**

Use **FAST by default**, escalating when the actual impact requires it, even for a one-line change:

| Level | Scope | Investigation and validation |
| --- | --- | --- |
| **FAST (default)** | Small refactoring, visualization, shell wrappers, configuration, documentation and minor fixes without scientific or data-contract changes. | Inspect relevant files, make minimal edits, run focused checks only. No full test suite; documentation-only changes need document/diff checks, not runtime tests. |
| **STANDARD** | New functionality or changes to existing workflows without STRICT risks. | Run relevant unit tests and representative integration tests. Avoid unrelated investigation and tests. |
| **STRICT** | Scientific algorithms or numerical definitions (including Zhou/CaMa-Flood rules), observation schemas, date alignment, spatial indexing, or potentially destructive data operations. | Thoroughly validate affected behavior with regression tests, reproducibility checks and reference comparisons where appropriate. Check data protection and recovery before destructive operations; existing approval requirements still apply. |

1. **Check scope and branch:** follow Section 12 before edits. Read only directly relevant code, tests and documentation; inspect `.gitignore`/tracked files when paths or data tracking are affected. Do not repeatedly inspect unchanged code or project history.
2. **Proceed with minimal edits:** FAST tasks need no lengthy preliminary plan. For broader changes, briefly explain the approach and material risks. Ask questions only when unresolved ambiguity could materially affect scientific results, data integrity, licensing or requested behavior, or an explicit approval is required. Avoid unrelated refactoring, dependency upgrades or improvements.
3. **Validate by risk:** use Section 8 and stop when the relevant checks pass. Report checks actually run, unavailable inputs and untested scientific behavior; never infer success from earlier results.
4. **Communicate briefly:** keep progress concise. At completion summarize changed files, relevant validation and remaining issues; omit routine implementation detail and unnecessary manual checklists.
5. **Maintain documentation proportionately:** update interfaces, user instructions, scientific assumptions and reproducibility information when they change. Before every commit, review `docs/development_status.md` and make a brief incremental update if needed, including the date and actual validation. Do not rewrite large sections or add redundant documents for minor changes. Already accurate documentation needs no meaningless edit. Distinguish historical tests from newly executed checks; use repository-relative paths without private records, credentials or machine-specific details.
6. **Preserve safeguards:** Sections 4–6 and 12 remain mandatory at every level. Do not automatically commit, push, create PRs, merge, delete branches/data or rewrite history without explicit authorization. Prefer `git mv` for tracked source/docs when useful; never use it to relocate tracked real GRDC data without authorization. If observation restrictions are uncertain, resolve them before including the files in a commit.

### Quick Edit Policy

For small, low-risk changes, prioritize execution speed and minimal modifications.
Examples include editing shell USER SETTINGS; changing filenames, paths, variable
values or comments; updating README text; minor formatting or visualization
adjustments; and small changes explicitly requested by the repository owner.

For Quick Edit tasks:

1. Read only the directly relevant file or section.
2. Make the smallest possible change.
3. Do not run pytest, full test suites or integration tests by default.
4. Do not regenerate sample datasets, figures or benchmark outputs.
5. Do not perform repository-wide investigations or unrelated refactoring.
6. A brief syntax check is optional if the change could introduce a syntax error.
7. Report the changed files and state that tests were skipped.
8. Do not automatically commit or push; explicit owner authorization is required.

Escalate to STANDARD or STRICT when a change affects scientific calculations,
time alignment, binary interpretation, spatial allocation, data integrity or
public interfaces. Explicit requests such as "quick edit", "no tests",
"サクッと修正" or "テスト不要" select Quick Edit whenever the change is low-risk.
Do not run tests merely because tests exist. Do not expand the requested scope.
For qualifying Quick Edits, this policy takes precedence over the default test
and investigation guidance in Sections 7–8; standing data and Git safeguards remain.

## 8. Targeted validation and acceptance criteria

- Run targeted tests first, such as `python3 -m pytest -q tests/test_<affected_module>.py`. Reuse passed results unless subsequent edits could affect them; broaden testing only for failures, new evidence or material compatibility risk.
- Run the full suite (`python3 -m pytest -q`) only for STRICT changes where warranted, material cross-module compatibility changes, or an explicit request. Observation-related changes do **not** automatically require it. Do not extensively test edge cases for purely cosmetic changes.
- Select checks for the actual change: syntax/path checks for wrappers, a representative rendering for visual layout, focused unit/integration tests for workflow behavior, and regression/reference comparisons for scientific changes. A wrapper/configuration edit that alters scientific behavior is STRICT, regardless of its file type.
- When observation processing is affected, retain coverage for gaps, zero flow, missing sentinels, preserved negative values, leading-zero IDs, duplicate dates and aligned metadata. Use synthetic fixtures; run converter/map integration only when those paths are affected. Do not fabricate or expose restricted data for testing.
- When wrapper paths change, verify invocation from the repository and an unrelated directory. Search affected consumers/documentation for stale paths/imports; extend to a repository-wide search for shared path changes or evidence of wider impact. Do not repeat whole-repository audits for unrelated edits.
- For structural changes affecting scientific I/O, compare representative pre/post decoded outputs or deterministic results, excluding nondeterministic timestamps. For purely cosmetic/documentation changes, do not regenerate scientific outputs.
- Before an authorized commit, review `git status --short`, `git diff --check`, staged scope and the development status summary. Apply Section 6 to affected data/ignore rules; do not repeat unrelated data inventories. Preserve original archive bytes when recording inherited whitespace issues. Report tracked production files encountered without untracking or deleting them automatically.

A successful converter, map or focused test does **not** validate the entire Q/WSE/WSA benchmark. Never claim tests passed unless executed, and state the limits of scientific validation explicitly.

## 9. Environment and portability

Primary development is on macOS with Python 3 in a Conda environment; the code should remain reasonably portable to Linux. Avoid HPC-specific absolute paths and deprecated Python-2/Basemap dependencies. Prefer `pathlib` in Python and properly quoted shell paths. Keep dependency declarations and setup instructions accurate. Never install or upgrade packages in the user's environment without authorization.

## 10. Communication and documentation

Write code and repository documentation in clear English unless requested otherwise. The project owner may communicate task instructions in Japanese. Keep README examples executable and consistent with the actual repository rather than describing planned features as existing features. Update guidance and relevant README/test contracts only when the requested change affects them; avoid redundant documentation and approval rounds for routine edits.

## 11. Shell-script coding guidelines

**Shell scripts must prioritize human readability and editability over excessive generalization.** Researchers and students should be able to read a script, edit its settings directly, and understand what it will execute.

- Organize scripts into clearly labeled sections, in this order: **1. USER SETTINGS**, **2. DIRECTORY SETTINGS**, and **3. RUN / EXECUTION** (or a specific execution label such as **RUN CONVERSION**).
- Put all frequently changed parameters near the beginning, under **USER SETTINGS**. Define each parameter separately with a descriptive uppercase variable name and a brief explanatory comment.
- Use explicit default values such as `VARIABLE="outflw"`, rather than environment-variable override expressions such as `${VARIABLE:-outflw}`. Users should select datasets, experiments, variables, years, and similar settings by editing the values at the top of the script.
- Use Bash arrays for lists of years or other multiple values; pass array elements with `"${YEARS[@]}"` so that each value remains a separate argument.
- Under **DIRECTORY SETTINGS**, resolve the script's own directory and derive input and output paths from the user settings wherever reasonable. Keep path construction simple and transparent, and make repository-relative paths independent of the calling directory.
- Under **RUN / EXECUTION**, print key settings and resolved paths before running the command so users can verify what will run. Keep the Python invocation explicit and easy to follow.
- Prefer straightforward Bash syntax familiar to non-specialists. Avoid unnecessary abstraction, complex argument processing, indirect variable expansion, and configuration machinery.
- Quote paths and variable expansions appropriately, and retain `set -euo pipefail` for basic error handling.
- Treat shell scripts as readable configuration files and execution wrappers. Keep scientific processing in Python modules; do not change scientific behavior while simplifying a shell wrapper.

### Production and sample configuration

- Sample `s*.sh` wrappers retain self-contained USER SETTINGS; never make them
  depend on the production loader. Derive dataset/product paths afterward and
  expose independently configurable paths at the top. Keep existing defaults.
- Applicable production `t*.sh` wrappers use `settings/common.sh` and
  `settings/test_cmf-GRDC.sh`, then LOCAL OVERRIDES and allowlisted `BENCHMARK_*`
  invocation overrides. Finalize before deriving paths. This production interface
  is the explicit exception to the sample-only direct-edit convention above.
- Keep canonical BASELINE/COMPARISONS independent of RUN_EXPERIMENTS. Keep
  physical EVAL_* dates distinct from raw MODEL_RECORD_* labels; never introduce
  time shifts through configuration. Observation diagnostic windows remain local.
- Follow `settings/README.md`; maintain scoped settings manifests separately from
  scientific provenance and retain existing publication/rollback safeguards.
- Independent map utilities keep their own settings; do not force them through
  an observation-product profile. Preserve current script filenames.

For the current GRDC daily test, `s` means small sample, `11` identifies the
workflow, and all three wrappers use `GRDC_dummy`: `observation/s12-GRDC_dummy_convert.sh`,
`matchup/s11-GRDC_dummy_extract.sh`, and `metrics/s11-GRDC_dummy_daily.sh`. Reserve
`t` for production workflows; the GRDC_2019 wrappers are implemented. GRDC_dummy currently
contains real copied GRDC observations. Missing raw files are skipped without
inventing flows, while requested station placeholders remain available to metrics.
These wrappers default to `OVERWRITE=true`, replacing only their current generated
product after staging, with rollback/backups; never modify raw/model inputs or
other products. `OVERWRITE=false` disables replacement.

The daily comparison sequence is now s11 absolute metrics, s12 Improvement Index
(`metrics/s12-GRDC_dummy_improvement.sh`), then s13 hydrographs
(`metrics/s13-GRDC_dummy_hydrograph.sh`). Keep one baseline and multiple comparison
experiments supported. Reuse the versioned transformation registry, preserve
signed efficiencies, and document paper/Legacy convention differences. The current
Legacy pair-score profile supports 12 metrics; raw dimensional Bias/RMSE remain
unsupported. Never recalculate s11 metrics in s12 or saved IMI in s13. Equal valid-pair
counts do not establish equal day sets. Preserve original inputs and all stations.

Apply these conventions to future shell scripts and shell-wrapper revisions throughout the repository, not only to a particular conversion script. Do not rewrite unrelated existing scripts solely to enforce this policy.

## 12. Git branch management policy

- Use `codex/observation-refactor` as the default, persistent development branch for Benchmark_v2. Keep subsequent development tasks on the same working branch unless the user instructs otherwise.
- Before making changes, check the current Git branch. If it is not `codex/observation-refactor`, report the actual branch and ask how to proceed before editing. Do not silently create or switch branches. Follow any explicit user instruction allowing work on another branch for the current task.
- Do not create new branches unless the user explicitly requests one. Do not automatically create task-specific branches such as `codex/task-*`, `feature/*`, or similar.
- Do not merge into `master` unless explicitly requested.
- Do not commit, push, or create pull requests without explicit user permission for the corresponding action.
- Never delete existing branches without the user's approval. Do not rename branches without explicit user instructions.

### Codex Cloud platform limitations

If Codex Cloud automatically creates an isolated task branch as part of its platform workflow, do not attempt unsafe workarounds to bypass that behavior.

1. Explain the platform limitation and distinguish a platform-created task branch from an agent-created development branch.
2. Use `codex/observation-refactor` as the base branch whenever the platform permits it. This does not authorize silently switching an existing task's branch; follow the branch check and user-confirmation rule above.
3. Clearly report the actual branch being used and the branch where changes will be delivered. Do not claim changes are on the persistent development branch when they remain on an isolated task branch.
4. Do not create additional branches beyond those required by the platform. Any platform-required branch does not authorize a commit, push, pull request, merge, or branch deletion.
