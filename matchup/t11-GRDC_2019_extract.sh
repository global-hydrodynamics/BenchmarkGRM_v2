#!/usr/bin/env bash
# Spatial extraction of simulated discharge only;
# no observation time matching.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${REPO_DIR}/settings/load.sh"
benchmark_load_settings "test_cmf-GRDC" "matchup-extract"

# ------------------------------------------------------------
# 1. LOCAL OVERRIDES (common/profile < local < BENCHMARK_* invocation)
# ------------------------------------------------------------

VARIABLE="outflw"

# Model input format:
#   "netcdf": annual NetCDF files (o_outflwYYYY.nc)
#   "grads" : plain binary files described by a GrADS CTL

# GrADS settings (ignored for NetCDF input)
INPUT_VARIABLE=""          # Empty: auto-select CTL field
ENDIAN=""                  # Empty: read from CTL; or "little"/"big"

# YEARS derives from MODEL_RECORD_* labels, independently of EVAL_* dates.
# ------------------------------------------------------------
# Output settings
# ------------------------------------------------------------

WRITE_STATION_TEXT=false    # Recommended for long simulations

PROGRESS_INTERVAL=10           # Seconds; year completion always reports
MAX_EXPERIMENT_JOBS=""  # Empty inherits the finalized shared limit; 1 is sequential.

# ------------------------------------------------------------

# Examples: EVAL_START_DATE="2000-01-01"; RUN_EXPERIMENTS=("glb_15min_full")

# 2. DIRECTORY SETTINGS
benchmark_finalize_settings
EXPERIMENT="${RUN_EXPERIMENTS[*]}"
MATCHUP_OUTPUT_ROOT="${OUTPUT_ROOT:-$MATCHUP_ROOT}"

# ------------------------------------------------------------

# 3. VALIDATE SETTINGS
# ------------------------------------------------------------

if [[ -z "${EXPERIMENT//[[:space:]]/}" ]]; then
    echo "ERROR: Set at least one EXPERIMENT." >&2
    exit 1
fi

if [[ ${#YEARS[@]} -eq 0 ]]; then
    echo "ERROR: Set at least one simulation year." >&2
    exit 1
fi

if [[ "$MODEL_FORMAT" != "netcdf" &&
      "$MODEL_FORMAT" != "grads" ]]; then
    echo "ERROR: MODEL_FORMAT must be netcdf or grads." >&2
    exit 1
fi

for FILE in "$OBS_STATIONS_FILE" "$ALLOCATION_TABLE" "$MODEL_MAP_PARAMS"; do
    if [[ ! -f "$FILE" ]]; then
        echo "ERROR: Required input not found: $FILE" >&2
        exit 1
    fi
done

# ------------------------------------------------------------
# 4. RUN EXTRACTION
# ------------------------------------------------------------

if [[ ! "$MAX_EXPERIMENT_JOBS" =~ ^[1-9][0-9]*$ ]]; then
    echo "ERROR: MAX_EXPERIMENT_JOBS must be a positive integer." >&2
    exit 1
fi
SEEN_EXPERIMENTS=" "
for NAME in "${RUN_EXPERIMENTS[@]}"; do
    if [[ "$SEEN_EXPERIMENTS" == *" $NAME "* ]]; then
        echo "ERROR: Duplicate experiment: $NAME" >&2
        exit 1
    fi
    SEEN_EXPERIMENTS="${SEEN_EXPERIMENTS}${NAME} "
done
MAX_EXPERIMENT_JOBS_CAP="$MAX_EXPERIMENT_JOBS"
MAX_EXPERIMENT_JOBS="$(benchmark_effective_workers "$MAX_EXPERIMENT_JOBS_CAP" "${#RUN_EXPERIMENTS[@]}")"
echo "Parallel execution: ${MAX_EXPERIMENT_JOBS} workers"
echo "Configured maximum: ${MAX_PARALLEL_JOBS} workers"
echo "Available experiments: ${#RUN_EXPERIMENTS[@]}"
echo "Stage-specific cap: ${MAX_EXPERIMENT_JOBS_CAP}"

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

for CURRENT_EXPERIMENT in "${RUN_EXPERIMENTS[@]}"; do

    MODEL_OUTPUT_DIR="${MODEL_OUTPUT_ROOT}/${CURRENT_EXPERIMENT}"
    OUTPUT_DIR="${MATCHUP_OUTPUT_ROOT}/${CURRENT_EXPERIMENT}"

    echo "=================================================="
    echo " Matchup: Station Discharge Extraction"
    echo "=================================================="
    echo "Dataset      : ${DATASET}"
    echo "Experiment   : ${CURRENT_EXPERIMENT}"
    echo "Obs product  : ${OBS_PRODUCT}"
    echo "Map          : ${MODEL_MAP}"
    echo "Variable     : ${VARIABLE}"
    echo "Model format : ${MODEL_FORMAT}"
    echo "Years        : ${YEARS[0]} - ${YEARS[$((${#YEARS[@]}-1))]}"
    echo "Input root   : ${MODEL_OUTPUT_DIR}"
    echo "Observation metadata (s12): ${OBS_STATIONS_FILE}"
    echo "Allocation   : ${ALLOCATION_TABLE}"
    echo "Map params   : ${MODEL_MAP_PARAMS}"
    echo "Output       : ${OUTPUT_DIR}"
    echo "Station text : ${WRITE_STATION_TEXT}"
    echo "Overwrite    : ${OVERWRITE}"
    echo "=================================================="

    # --------------------------------------------------------
    # Select model input
    # --------------------------------------------------------

    if [[ "$MODEL_FORMAT" == "netcdf" ]]; then

        MODEL_FILES=()

        for YEAR in "${YEARS[@]}"; do
            MODEL_FILE="${MODEL_OUTPUT_DIR}/o_${VARIABLE}${YEAR}.nc"

            if [[ ! -f "$MODEL_FILE" ]]; then
                echo "ERROR: Model file not found: $MODEL_FILE" >&2
                exit 1
            fi

            MODEL_FILES+=("$MODEL_FILE")
        done

        SOURCE_ARGS=(
            --model-files "${MODEL_FILES[@]}"
        )

        echo "NetCDF files: ${#MODEL_FILES[@]}"

    else

        # GrADS binary input
        # The CTL contains DSET, TDEF, grid definition,
        # byte order, YREV and UNDEF information.

        CTL="$CTL_FILE"

        if [[ "$CTL" != /* ]]; then
            CTL="${MODEL_OUTPUT_DIR}/${CTL}"
        fi

        if [[ ! -f "$CTL" ]]; then
            echo "ERROR: CTL file not found: $CTL" >&2
            exit 1
        fi

        SOURCE_ARGS=(
            --ctl "$CTL"
            --time-convention "$TIME_CONVENTION"
        )

        if [[ -n "$INPUT_VARIABLE" ]]; then
            SOURCE_ARGS+=(--input-variable "$INPUT_VARIABLE")
        fi

        if [[ -n "$ENDIAN" ]]; then
            SOURCE_ARGS+=(--endian "$ENDIAN")
        fi

        echo "CTL             : ${CTL}"
        echo "Input variable  : ${INPUT_VARIABLE:-auto}"
        echo "Time convention : ${TIME_CONVENTION}"
        echo "Endian override : ${ENDIAN:-from CTL}"

    fi

    # --------------------------------------------------------
    # Run extraction
    # --------------------------------------------------------

    "$PYTHON" "${SCRIPT_DIR}/scripts/extract_discharge.py" \
        --station-list "$OBS_STATIONS_FILE" \
        --allocation-table "$ALLOCATION_TABLE" \
        --model-map-params "$MODEL_MAP_PARAMS" \
        --model-format "$MODEL_FORMAT" \
        --years "${YEARS[@]}" \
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

echo "=================================================="
echo " All requested Matchup extractions completed."
echo "=================================================="

settings_stage_names=(
    ENDIAN INPUT_VARIABLE MATCHUP_OUTPUT_ROOT MAX_EXPERIMENT_JOBS MAX_EXPERIMENT_JOBS_CAP PROGRESS_INTERVAL
    VARIABLE WRITE_STATION_TEXT
)
benchmark_record_settings
