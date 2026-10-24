#!/usr/bin/env bash
# Spatial extraction of simulated discharge only; no observation time matching.
set -euo pipefail

# ------------------------------------------------------------
# 1. USER SETTINGS
# ------------------------------------------------------------
DATASET="sample_cmf_v430"
EXPERIMENT="glb_15min_full  glb_15min_kine  glb_15min_nofld"  # Space-separated; processed in order
OBS_PRODUCT="GRDC_dummy"
OBSERVATION_ROOT="observation/sample_discharge"

MODEL_MAP="glb_15min"
MODEL_MAP_DIR=""  # Empty derives map/cama-flood/<MODEL_MAP>.
VARIABLE="outflw"
MODEL_FORMAT="netcdf"           # "netcdf" (existing sample) or "grads"
CTL_FILE="outflw.ctl"            # GrADS: relative to each experiment, or absolute
INPUT_VARIABLE=""              # Empty: sole CTL field, otherwise VARIABLE
TIME_CONVENTION="cama-end"       # GrADS only: "ctl" or "cama-end"
ENDIAN=""                       # Optional "little"/"big" if CTL omits byte order

# Simulation label years; order is normalized, duplicates/gaps are errors.
YEARS=(1990)                     # Single available sample year
# YEARS=(1990 1991 1992)         # Explicit consecutive years
# YEARS=($(seq 1990 2020))       # Inclusive range (requires matching real inputs)
# YEARS=($(seq 2000 2010))       # Another continuous range
WRITE_STATION_TEXT=false         # Recommended for large station networks
OVERWRITE=true
PROGRESS_INTERVAL=10           # Seconds; year completion always reports
MAX_EXPERIMENT_JOBS=1          # 1: sequential; 2/3: independent experiments in parallel
PYTHON="python3"

MODEL_OUTPUT_ROOT=""  # Empty derives from the settings above; or absolute/repo-relative path.
MATCHUP_OUTPUT_ROOT=""  # Empty derives from the settings above; or absolute/repo-relative path.
STATION_LIST=""  # s12 standardized metadata CSV; empty derives processed/stations.csv.
ALLOCATION_TABLE=""  # Empty derives from the settings above; or absolute/repo-relative path.
MODEL_MAP_PARAMS=""  # Empty derives from the settings above; or absolute/repo-relative path.

# ------------------------------------------------------------
# 2. DIRECTORY SETTINGS
# ------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
if [[ "$OBSERVATION_ROOT" != /* ]]; then OBSERVATION_ROOT="${REPO_DIR}/${OBSERVATION_ROOT}"; fi

# Paths relative to the repository root; absolute paths are also accepted.
if [[ -z "$MODEL_MAP_DIR" ]]; then MODEL_MAP_DIR="map/cama-flood/${MODEL_MAP}"; fi
if [[ "$MODEL_MAP_DIR" != /* ]]; then MODEL_MAP_DIR="${REPO_DIR}/${MODEL_MAP_DIR}"; fi
# Model input: annual NetCDF or CTL-described GrADS under the configured dataset.
# Each experiment is a subdirectory of this configurable model-output root.
if [[ -z "$MODEL_OUTPUT_ROOT" ]]; then MODEL_OUTPUT_ROOT="models/${DATASET}"; fi
if [[ -z "$MATCHUP_OUTPUT_ROOT" ]]; then MATCHUP_OUTPUT_ROOT="matchup/${DATASET}"; fi
if [[ -z "$STATION_LIST" ]]; then STATION_LIST="${OBSERVATION_ROOT}/${OBS_PRODUCT}/processed/stations.csv"; fi
if [[ -z "$ALLOCATION_TABLE" ]]; then ALLOCATION_TABLE="${MODEL_MAP_DIR}/GRDC_alloc.txt"; fi
if [[ -z "$MODEL_MAP_PARAMS" ]]; then MODEL_MAP_PARAMS="${MODEL_MAP_DIR}/params.txt"; fi


if [[ "$MODEL_OUTPUT_ROOT" != /* ]]; then MODEL_OUTPUT_ROOT="${REPO_DIR}/${MODEL_OUTPUT_ROOT}"; fi
if [[ "$MATCHUP_OUTPUT_ROOT" != /* ]]; then MATCHUP_OUTPUT_ROOT="${REPO_DIR}/${MATCHUP_OUTPUT_ROOT}"; fi
if [[ "$STATION_LIST" != /* ]]; then STATION_LIST="${REPO_DIR}/${STATION_LIST}"; fi
if [[ "$ALLOCATION_TABLE" != /* ]]; then ALLOCATION_TABLE="${REPO_DIR}/${ALLOCATION_TABLE}"; fi
if [[ "$MODEL_MAP_PARAMS" != /* ]]; then MODEL_MAP_PARAMS="${REPO_DIR}/${MODEL_MAP_PARAMS}"; fi

# ------------------------------------------------------------
# 3. RUN EXTRACTION
# ------------------------------------------------------------
if [[ -z "${EXPERIMENT//[[:space:]]/}" ]]; then
    echo "ERROR: Set at least one EXPERIMENT." >&2
    exit 1
fi
if [[ -z "${YEARS[*]-}" ]]; then
    echo "ERROR: Set at least one simulation year." >&2
    exit 1
fi
if [[ "$MODEL_FORMAT" != "netcdf" && "$MODEL_FORMAT" != "grads" ]]; then
    echo 'ERROR: MODEL_FORMAT must be netcdf or grads.' >&2
    exit 1
fi
IFS=$' \t' read -r -a EXPERIMENTS <<< "$EXPERIMENT"

if [[ ! "$MAX_EXPERIMENT_JOBS" =~ ^[1-9][0-9]*$ ]]; then
    echo "ERROR: MAX_EXPERIMENT_JOBS must be a positive integer." >&2
    exit 1
fi
SEEN_EXPERIMENTS=" "
for NAME in "${EXPERIMENTS[@]}"; do
    if [[ "$SEEN_EXPERIMENTS" == *" $NAME "* ]]; then
        echo "ERROR: Duplicate experiment: $NAME" >&2
        exit 1
    fi
    SEEN_EXPERIMENTS="${SEEN_EXPERIMENTS}${NAME} "
done

wait_for_experiments() {
    FAILED=0
    for ((JOB=0; JOB<${#PIDS[@]}; JOB++)); do
        if wait "${PIDS[$JOB]}"; then
            echo "Extraction completed: ${JOB_EXPERIMENTS[$JOB]}. Saved to: ${MATCHUP_OUTPUT_ROOT}/${JOB_EXPERIMENTS[$JOB]}"
        else
            echo "ERROR: Extraction failed: ${JOB_EXPERIMENTS[$JOB]}" >&2
            FAILED=1
        fi
    done
    PIDS=()
    JOB_EXPERIMENTS=()
    if [[ "$FAILED" == 1 ]]; then return 1; fi
}

# Independent processes own different experiment leaves. Wait on every active
# worker before returning, including source validation failures in later jobs.
trap 'wait || true' EXIT
trap 'trap "" INT TERM; wait || true; exit 130' INT
trap 'trap "" INT TERM; wait || true; exit 143' TERM
PIDS=()
JOB_EXPERIMENTS=()

for CURRENT_EXPERIMENT in "${EXPERIMENTS[@]}"; do
    MODEL_OUTPUT_DIR="${MODEL_OUTPUT_ROOT}/${CURRENT_EXPERIMENT}"
    OUTPUT_DIR="${MATCHUP_OUTPUT_ROOT}/${CURRENT_EXPERIMENT}"
    if [[ "$MODEL_FORMAT" == "netcdf" ]]; then
        MODEL_FILES=()
        for YEAR in "${YEARS[@]}"; do
            MODEL_FILES+=("${MODEL_OUTPUT_DIR}/o_${VARIABLE}${YEAR}.nc")
        done
        SOURCE_ARGS=(--model-files "${MODEL_FILES[@]}")
        echo "Model files: ${MODEL_FILES[*]}"
    else
        CTL="$CTL_FILE"
        if [[ "$CTL" != /* ]]; then CTL="${MODEL_OUTPUT_DIR}/${CTL}"; fi
        SOURCE_ARGS=(--ctl "$CTL" --time-convention "$TIME_CONVENTION" --input-variable "$INPUT_VARIABLE")
        if [[ -n "$ENDIAN" ]]; then SOURCE_ARGS+=(--endian "$ENDIAN"); fi
        echo "CTL: ${CTL}; field: ${INPUT_VARIABLE:-auto}; time convention: ${TIME_CONVENTION}"
    fi

    echo "Dataset: ${DATASET}; experiment: ${CURRENT_EXPERIMENT}; map: ${MODEL_MAP}; variable: ${VARIABLE}"
    echo "Observation product: ${OBS_PRODUCT}"
    echo "Years: ${YEARS[*]}; station text: ${WRITE_STATION_TEXT}"
    echo "Observation metadata (s12): ${STATION_LIST}"
    echo "Allocation table: ${ALLOCATION_TABLE}"
    echo "Map params: ${MODEL_MAP_PARAMS}"
    echo "Format: ${MODEL_FORMAT}"
    echo "Output: ${OUTPUT_DIR}; overwrite: ${OVERWRITE}"

    "$PYTHON" "${SCRIPT_DIR}/scripts/extract_discharge.py" \
        --station-list "$STATION_LIST" \
        --allocation-table "$ALLOCATION_TABLE" \
        --model-map-params "$MODEL_MAP_PARAMS" \
        --model-format "$MODEL_FORMAT" --years "${YEARS[@]}" \
        "${SOURCE_ARGS[@]}" \
        --output-dir "$OUTPUT_DIR" \
        --dataset "$DATASET" \
        --obs-product "$OBS_PRODUCT" \
        --experiment "$CURRENT_EXPERIMENT" \
        --map-name "$MODEL_MAP" \
        --variable "$VARIABLE" \
        --write-station-text "$WRITE_STATION_TEXT" \
        --overwrite "$OVERWRITE" \
        --progress-interval "$PROGRESS_INTERVAL" &

    PIDS+=("$!")
    JOB_EXPERIMENTS+=("$CURRENT_EXPERIMENT")
    if [[ ${#PIDS[@]} -ge "$MAX_EXPERIMENT_JOBS" ]]; then
        wait_for_experiments
    fi

done
if [[ -n "${PIDS[*]-}" ]]; then wait_for_experiments; fi


echo "All requested extractions completed."
