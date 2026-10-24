#!/usr/bin/env bash
# Source only. Bash 3.2; no eval, arbitrary profile files, or scientific processing.

benchmark_fail() { echo "ERROR: settings: $*" >&2; return 1; }
benchmark_effective_workers() {
    local stage_limit="$1" available_tasks="${2:-$MAX_PARALLEL_JOBS}" workers value
    for value in "$MAX_PARALLEL_JOBS" "$stage_limit" "$available_tasks"; do
        [[ "$value" =~ ^[1-9][0-9]*$ ]] || {
            benchmark_fail "worker limits and available task count must be positive integers"
            return 1
        }
    done
    workers="$MAX_PARALLEL_JOBS"
    if (( stage_limit < workers )); then workers="$stage_limit"; fi
    if (( available_tasks < workers )); then workers="$available_tasks"; fi
    printf '%s\n' "$workers"
}
benchmark_path() {
    case "$1" in /*) printf '%s\n' "$1" ;; *) printf '%s/%s\n' "$REPO_DIR" "$1" ;; esac
}

benchmark_load_settings() {
    # Capture the calling wrapper while its original working directory is still
    # active. Production wrappers may cd to the repository root before they
    # write their settings manifest.
    local wrapper="${BASH_SOURCE[1]}"
    if [[ "$wrapper" != /* ]]; then
        wrapper="$(cd "$(dirname "$wrapper")" && pwd)/$(basename "$wrapper")"
    fi
    SETTINGS_WRAPPER_PATH="$wrapper"
    BENCHMARK_SETTINGS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    REPO_DIR="$(cd "${BENCHMARK_SETTINGS_DIR}/.." && pwd)"
    SETTINGS_PROFILE="$1"
    SETTINGS_STAGE="$2"
    # All supported BENCHMARK_<NAME> overrides. Lists use whitespace, never eval.
    settings_names=(PYTHON MAX_PARALLEL_JOBS OVERWRITE DATASET OBS_PRODUCT
        OBSERVATION_ROOT PRODUCT_VERSION MODEL_MAP VIS_MAP MODEL_FORMAT CTL_FILE TIME_CONVENTION
        BASELINE COMPARISONS RUN_EXPERIMENTS EVAL_START_DATE EVAL_END_DATE
        MODEL_RECORD_START_DATE MODEL_RECORD_END_DATE NETCDF_DATASET
        OBS_RAW_SUBDIR OBS_CATALOGUE_NAME STATION_LIST_NAME
        OBS_RAW_DIR OBS_INPUT_DIR OBS_FILE OBS_STATIONS_FILE STATION_LIST
        OBS_CATALOGUE_FILE OBS_STATION_LIST_OUTPUT OBS_FIGURES_DIR
        MODEL_MAP_DIR VIS_MAP_DIR MODEL_MAP_PARAMS ALLOCATION_TABLE MODEL_OUTPUT_ROOT MODEL_DATASET_DIR
        NETCDF_OUTPUT_ROOT MATCHUP_ROOT METRICS_ROOT IMPROVEMENT_ROOT ANALYSIS_OUTPUT_DIR
        OUTPUT_FILE OUTPUT_DIR OUTPUT_ROOT STATION_SELECTION_FILE STATION_SELECTION_SUMMARY
        MAX_EXPERIMENT_JOBS MAX_JOBS PDF_WORKERS SETTINGS_MANIFEST_DIR)
    settings_env_names=()
    settings_env_values=()
    local name suffix allowed item
    # Capture invocation-time settings before common/profile assignments.
    for name in $(compgen -A variable BENCHMARK_); do
        [[ "$name" == BENCHMARK_SETTINGS_DIR ]] && continue
        suffix="${name#BENCHMARK_}"
        allowed=false
        for item in "${settings_names[@]}"; do
            [[ "$suffix" != "$item" ]] || allowed=true
        done
        [[ "$allowed" == true ]] || { benchmark_fail "unsupported override $name"; return 1; }
        settings_env_names+=("$suffix")
        settings_env_values+=("${!name}")
    done
    # Profiles are trusted, explicitly selected repository files, not user paths.
    case "$SETTINGS_PROFILE" in test_cmf-GRDC) ;; *) benchmark_fail "unknown profile $SETTINGS_PROFILE"; return 1 ;; esac
    # Clear previously derived shell values: each load starts a new configuration.
    for name in "${settings_names[@]}"; do unset "$name"; done
    source "${BENCHMARK_SETTINGS_DIR}/common.sh"
    source "${BENCHMARK_SETTINGS_DIR}/${SETTINGS_PROFILE}.sh"
    settings_loaded_names=()
    settings_loaded_values=()
    for name in "${settings_names[@]}"; do
        settings_loaded_names+=("$name")
        settings_loaded_values+=("$(benchmark_value "$name")")
    done
}

benchmark_value() {
    local reference="${1}[*]"
    printf '%s' "${!reference-}"
}

benchmark_finalize_settings() {
    local name value i experiment seen found
    settings_explicit=()
    # Stage aliases must see these already resolved and downstream paths must
    # follow an output-root override (unless individually overridden).

    for ((i=0; i<${#settings_loaded_names[@]}; i++)); do
        name="${settings_loaded_names[$i]}"
        value="$(benchmark_value "$name")"
        if [[ "$value" != "${settings_loaded_values[$i]}" ]]; then
            settings_explicit+=("local:$name=$value")
        fi
    done
    for ((i=0; i<${#settings_env_names[@]}; i++)); do
        name="${settings_env_names[$i]}"
        value="${settings_env_values[$i]}"
        case "$name" in
            COMPARISONS|RUN_EXPERIMENTS)
                [[ -n "${value//[[:space:]]/}" && "$value" != *$'\n'* ]] || { benchmark_fail "$name cannot be empty"; return 1; }
                # read -a is safe, does not expand globs or execute shell text.
                IFS=$' \t\n' read -r -a "$name" <<< "$value" ;;
            *) printf -v "$name" '%s' "$value" ;;
        esac
        settings_explicit+=("invocation:$name=$value")
    done
    # NetCDF input already lives in DATASET; only GrADS conversion needs a
    # distinct derived destination unless DATASET ends in _bin.
    if [[ -z "${NETCDF_DATASET:-}" ]]; then
        if [[ "$MODEL_FORMAT" == "netcdf" ]]; then
            NETCDF_DATASET="$DATASET"
        else
            case "$DATASET" in *_bin) NETCDF_DATASET="${DATASET%_bin}" ;; *) NETCDF_DATASET="${DATASET}_nc" ;; esac
        fi
    fi
    for name in DATASET OBS_PRODUCT MODEL_MAP VIS_MAP NETCDF_DATASET BASELINE; do
        value="${!name}"
        [[ "$value" =~ ^[A-Za-z0-9][A-Za-z0-9_.-]*$ && "$value" != *..* ]] || { benchmark_fail "invalid $name: $value (use a path override for external storage)"; return 1; }
    done
    [[ -n "${COMPARISONS[*]-}" ]] || { benchmark_fail "at least one comparison is required"; return 1; }
    EXPERIMENTS=("$BASELINE" "${COMPARISONS[@]}")
    seen=" "
    for experiment in "${EXPERIMENTS[@]}"; do
        [[ "$experiment" =~ ^[A-Za-z0-9][A-Za-z0-9_.-]*$ && "$experiment" != *..* ]] || { benchmark_fail "invalid experiment $experiment"; return 1; }
        [[ "$seen" != *" $experiment "* ]] || { benchmark_fail "duplicate experiment $experiment"; return 1; }
        seen+="$experiment "
    done
    if ! declare -p RUN_EXPERIMENTS >/dev/null 2>&1; then RUN_EXPERIMENTS=("${EXPERIMENTS[@]}"); fi
    [[ -n "${RUN_EXPERIMENTS[*]-}" ]] || { benchmark_fail "RUN_EXPERIMENTS cannot be empty"; return 1; }
    seen=" "
    for experiment in "${RUN_EXPERIMENTS[@]}"; do
        found=false
        for value in "${EXPERIMENTS[@]}"; do [[ "$experiment" != "$value" ]] || found=true; done
        [[ "$found" == true && "$seen" != *" $experiment "* ]] || { benchmark_fail "invalid/duplicate run experiment $experiment"; return 1; }
        seen+="$experiment "
    done
    case "$MODEL_FORMAT" in grads|netcdf) ;; *) benchmark_fail "MODEL_FORMAT must be grads or netcdf"; return 1 ;; esac
    case "$TIME_CONVENTION" in cama-end|ctl) ;; *) benchmark_fail "TIME_CONVENTION must be cama-end or ctl"; return 1 ;; esac
    case "$OVERWRITE" in true|false) ;; *) benchmark_fail "OVERWRITE must be true or false"; return 1 ;; esac
    : "${MAX_JOBS:=$MAX_PARALLEL_JOBS}" "${MAX_EXPERIMENT_JOBS:=$MAX_PARALLEL_JOBS}" "${PDF_WORKERS:=$MAX_PARALLEL_JOBS}"
    for name in MAX_PARALLEL_JOBS MAX_JOBS MAX_EXPERIMENT_JOBS PDF_WORKERS; do
        [[ "${!name}" =~ ^[1-9][0-9]*$ ]] || { benchmark_fail "$name must be a positive integer"; return 1; }
    done
    "$PYTHON" "${BENCHMARK_SETTINGS_DIR}/record_settings.py" validate \
        "$EVAL_START_DATE" "$EVAL_END_DATE" "$MODEL_RECORD_START_DATE" "$MODEL_RECORD_END_DATE" || return 1
    # Full raw label years: do not infer them from physical evaluation dates.
    YEARS=()
    for ((i=10#${MODEL_RECORD_START_DATE:0:4}; i<=10#${MODEL_RECORD_END_DATE:0:4}; i++)); do YEARS+=("$i"); done
    for name in OUTPUT_FILE OUTPUT_DIR OUTPUT_ROOT SETTINGS_MANIFEST_DIR; do
        if [[ -n "${!name-}" ]]; then printf -v "$name" '%s' "$(benchmark_path "${!name}")"; fi
    done
    case "$SETTINGS_STAGE" in analysis-*)
        ANALYSIS_OUTPUT_DIR="${OUTPUT_DIR:-${ANALYSIS_OUTPUT_DIR:-analysis/${DATASET}/${OBS_PRODUCT}_${METRIC_PROFILE:-daily}}}" ;;
    esac
    # Derive only after all overrides. Unset path variables derive; explicit
    # absolute/repository-relative values win. Empty optional paths derive.
    : "${OBS_RAW_DIR:=${OBSERVATION_ROOT}/${OBS_PRODUCT}/${OBS_RAW_SUBDIR}}"
    : "${OBS_INPUT_DIR:=${OBSERVATION_ROOT}/${OBS_PRODUCT}/processed}"
    : "${OBS_FILE:=${OBS_INPUT_DIR}/discharge.nc}" "${OBS_STATIONS_FILE:=${OBS_INPUT_DIR}/stations.csv}"
    # STATION_LIST is only the optional s11 output / s12 input catalogue.
    # Downstream stages use OBS_STATIONS_FILE; Analysis masks remain separate.
    : "${STATION_LIST:=${OBSERVATION_ROOT}/${OBS_PRODUCT}/${STATION_LIST_NAME}}"
    : "${OBS_CATALOGUE_FILE:=${OBSERVATION_ROOT}/${OBS_PRODUCT}/${OBS_CATALOGUE_NAME}}"
    : "${OBS_STATION_LIST_OUTPUT:=$STATION_LIST}" "${OBS_FIGURES_DIR:=${OBSERVATION_ROOT}/${OBS_PRODUCT}/figures}"
    : "${VIS_MAP_DIR:=map/visualization/${VIS_MAP}}"
    : "${MODEL_MAP_DIR:=map/cama-flood/${MODEL_MAP}}" "${MODEL_MAP_PARAMS:=${MODEL_MAP_DIR}/params.txt}" "${ALLOCATION_TABLE:=${MODEL_MAP_DIR}/GRDC_alloc.txt}"
    : "${MODEL_OUTPUT_ROOT:=models/${DATASET}}" "${MODEL_DATASET_DIR:=$MODEL_OUTPUT_ROOT}"
    : "${NETCDF_OUTPUT_ROOT:=models/${NETCDF_DATASET}}" "${MATCHUP_ROOT:=matchup/${DATASET}}"
    : "${METRICS_ROOT:=metrics/${DATASET}}" "${IMPROVEMENT_ROOT:=${METRICS_ROOT}/comparison/${OBS_PRODUCT}_${METRIC_PROFILE:-daily}}"
    : "${ANALYSIS_OUTPUT_DIR:=analysis/${DATASET}/${OBS_PRODUCT}_${METRIC_PROFILE:-daily}}"
    : "${STATION_SELECTION_FILE:=${ANALYSIS_OUTPUT_DIR}/station_selection.csv}"
    : "${STATION_SELECTION_SUMMARY:=${ANALYSIS_OUTPUT_DIR}/station_selection_summary.json}"
    for name in OBSERVATION_ROOT OBS_RAW_DIR OBS_INPUT_DIR OBS_FILE OBS_STATIONS_FILE STATION_LIST
    do printf -v "$name" '%s' "$(benchmark_path "${!name}")"; done
    for name in OBS_CATALOGUE_FILE OBS_STATION_LIST_OUTPUT OBS_FIGURES_DIR MODEL_MAP_DIR VIS_MAP_DIR MODEL_MAP_PARAMS ALLOCATION_TABLE MODEL_OUTPUT_ROOT MODEL_DATASET_DIR NETCDF_OUTPUT_ROOT MATCHUP_ROOT METRICS_ROOT IMPROVEMENT_ROOT ANALYSIS_OUTPUT_DIR STATION_SELECTION_FILE STATION_SELECTION_SUMMARY; do
        printf -v "$name" '%s' "$(benchmark_path "${!name}")"
    done
    # Comparison consumers always include the reference. A subset filters only
    # comparisons; it never reassigns the baseline. Canonical definitions survive.
    STAGE_COMPARISONS=()
    for experiment in "${COMPARISONS[@]}"; do
        for value in "${RUN_EXPERIMENTS[@]}"; do
            [[ "$experiment" != "$value" ]] || STAGE_COMPARISONS+=("$experiment")
        done
    done
    case "$SETTINGS_STAGE" in
        metrics-improvement|metrics-hydrograph|metrics-map|analysis-*)
            [[ -n "${STAGE_COMPARISONS[*]-}" ]] || { benchmark_fail "this stage needs at least one comparison in RUN_EXPERIMENTS"; return 1; } ;;
    esac
    printf 'Benchmark_v2 settings | profile=%s | stage=%s\n' "$SETTINGS_PROFILE" "$SETTINGS_STAGE"
    printf '  Dataset: %s | observation: %s | model map: %s\n' "$DATASET" "$OBS_PRODUCT" "$MODEL_MAP"
    printf '  Visualization map: %s | directory: %s\n' "$VIS_MAP" "$VIS_MAP_DIR"
    printf '  Baseline: %s | comparisons: %s | run: %s\n' "$BASELINE" "${COMPARISONS[*]}" "${RUN_EXPERIMENTS[*]}"
    printf '  Evaluation: %s to %s | raw labels: %s to %s\n' "$EVAL_START_DATE" "$EVAL_END_DATE" "$MODEL_RECORD_START_DATE" "$MODEL_RECORD_END_DATE"
    printf '  Model: %s (%s) | parallel default: %s | overwrite: %s\n' "$MODEL_FORMAT" "$TIME_CONVENTION" "$MAX_PARALLEL_JOBS" "$OVERWRITE"
    case "$SETTINGS_STAGE" in metrics-improvement|metrics-map)
        echo "  Period source: saved Metrics; EVAL_* does not crop this stage's inputs." ;;
    esac
}

benchmark_record_settings() {
    # Called only after the stage has succeeded. Independent, immutable manifests;
    # no existing scientific metadata schema or output publication is modified.
    local name directory
    local args=("profile=$SETTINGS_PROFILE" "stage=$SETTINGS_STAGE" "repo_dir=$REPO_DIR"
        "wrapper=$SETTINGS_WRAPPER_PATH" "canonical_experiments=${EXPERIMENTS[*]}" "executed_comparisons=${STAGE_COMPARISONS[*]-}")
    for name in "${settings_names[@]}"; do args+=("$name=$(benchmark_value "$name")"); done
    if [[ -n "${settings_stage_names[*]-}" ]]; then
        for name in "${settings_stage_names[@]}"; do args+=("$name=$(benchmark_value "$name")"); done
    fi
    if [[ -n "${settings_explicit[*]-}" ]]; then
        for name in "${settings_explicit[@]}"; do args+=("override=$name"); done
    fi
    case "$SETTINGS_STAGE" in
        observation-station-list) directory="$(dirname "$OUTPUT_FILE")" ;;
        observation-convert) directory="$OUT_DIR" ;;
        observation-map) directory="$(dirname "$OUTPUT_PNG")" ;;
        models-ctl) directory="$MODEL_DATASET_DIR" ;;
        models-convert) directory="$OUTPUT_DIR" ;;
        matchup-extract) directory="$MATCHUP_OUTPUT_ROOT" ;;
        metrics-daily) directory="$OUTPUT_ROOT" ;;
        metrics-improvement) directory="$OUTPUT_DIR" ;;
        metrics-hydrograph|metrics-map) directory="$(dirname "$OUTPUT_FILE")" ;;
        analysis-*) directory="$OUTPUT_DIR" ;;
        *) directory="$REPO_DIR" ;;
    esac
    directory="${SETTINGS_MANIFEST_DIR:-${directory}/settings_provenance/${SETTINGS_STAGE}}"
    directory="$(benchmark_path "$directory")"
    "$PYTHON" "${BENCHMARK_SETTINGS_DIR}/record_settings.py" record \
        "$directory" "${args[@]}"
}
