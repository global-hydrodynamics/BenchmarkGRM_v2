#!/usr/bin/env bash
# ============================================================
# Convert CaMa-Flood GrADS binary output to NetCDF4
# Prerequisite: create/provide <VARIABLE>.ctl in the input directory before
# running. It must describe the actual binary files, grid, dates/record counts,
# field order, missing value and byte order. This script does not generate CTLs.
# ============================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${REPO_DIR}/settings/load.sh"
benchmark_load_settings "test_cmf-GRDC" "models-convert"

# ------------------------------------------------------------
# 1. LOCAL OVERRIDES (common/profile < local < BENCHMARK_* invocation)
# ------------------------------------------------------------

# Optional utility: explicitly read GrADS binaries and write annual NetCDF.
# This is not required for the standard precomputed test_cmf_v430 dataset.
MODEL_FORMAT="grads"
DATASET="test_cmf_v430_bin"

# Preserve the existing conversion-only experiment subset below.

# Variables (space-separated; each is converted for every experiment)
VARIABLE="outflw  sfcelv"                # e.g. "outflw sfcelv"
INPUT_VARIABLE=""                # Empty: auto-select the sole CTL field
# For multiple fields, empty selects the current variable name.
# A nonempty INPUT_VARIABLE applies to every experiment/variable combination.

# Raw-label years derive from MODEL_RECORD_START_DATE / MODEL_RECORD_END_DATE.

# Empty: inherit MAX_PARALLEL_JOBS after invocation overrides; or set a stage cap.
MAX_JOBS=""

# NetCDF compression (0-9)
COMPRESSION=4

# ------------------------------------------------------------

# Examples: EVAL_START_DATE="2000-01-01"; RUN_EXPERIMENTS=("glb_15min_full")
RUN_EXPERIMENTS=("glb_15min_kine" "glb_15min_nofld")
OVERWRITE=false  # Existing converter default: refuse existing annual outputs.

# 2. DIRECTORY SETTINGS
benchmark_finalize_settings
INPUT_DATASET="$DATASET"
OUTPUT_DATASET="$NETCDF_DATASET"
INPUT_DIR="$MODEL_OUTPUT_ROOT"
OUTPUT_DIR="${OUTPUT_DIR:-$NETCDF_OUTPUT_ROOT}"
EXPERIMENT="${RUN_EXPERIMENTS[*]}"

# ------------------------------------------------------------

CONVERTER="${SCRIPT_DIR}/scripts/grads_to_netcdf.py"
CONVERSION_FLAGS=(--time-convention "$TIME_CONVENTION")
if [[ "$OVERWRITE" == true ]]; then CONVERSION_FLAGS+=(--overwrite); fi

# ------------------------------------------------------------
# 3. RUN CONVERSION
# ------------------------------------------------------------

if [[ -z "${EXPERIMENT//[[:space:]]/}" || -z "${VARIABLE//[[:space:]]/}" ]]; then
    echo "ERROR: Set at least one EXPERIMENT and VARIABLE." >&2
    exit 1
fi

if [[ ! "$MAX_JOBS" =~ ^[1-9][0-9]*$ ]]; then
    echo "ERROR: MAX_JOBS must be a positive integer." >&2
    exit 1
fi
if [[ -z "${YEARS[*]-}" ]]; then
    echo "ERROR: Set at least one year in YEARS." >&2
    exit 1
fi
# Each worker must own a different annual output. Use seq for year ranges.
SEEN_YEARS=" "
for YEAR in "${YEARS[@]}"; do
    if [[ ! "$YEAR" =~ ^[0-9]{4}$ || "$SEEN_YEARS" == *" $YEAR "* ]]; then
        echo "ERROR: YEARS must contain unique four-digit years; use YEARS=(\$(seq 1990 2020))." >&2
        exit 1
    fi
    SEEN_YEARS="${SEEN_YEARS}${YEAR} "
done
MAX_JOBS_CAP="$MAX_JOBS"
MAX_JOBS="$(benchmark_effective_workers "$MAX_JOBS_CAP" "${#YEARS[@]}")"

# Bash 3.2-compatible bounded batches; wait for every active worker on failure.
wait_for_years() {
    FAILED=0
    for ((JOB=0; JOB<${#PIDS[@]}; JOB++)); do
        if ! wait "${PIDS[$JOB]}"; then
            echo "ERROR: Conversion failed for year ${JOB_YEARS[$JOB]}." >&2
            FAILED=1
        fi
    done
    PIDS=()
    JOB_YEARS=()
    if [[ "$FAILED" == 1 ]]; then return 1; fi
}

# Let active conversions finish safely if the parent is interrupted.
trap 'trap "" INT TERM; wait || true; exit 130' INT
trap 'trap "" INT TERM; wait || true; exit 143' TERM

# Split the editable lists into arrays without expanding filename wildcards.
IFS=$' \t' read -r -a VARIABLES <<< "$VARIABLE"

for CURRENT_EXPERIMENT in "${RUN_EXPERIMENTS[@]}"; do
    for CURRENT_VARIABLE in "${VARIABLES[@]}"; do
        EXPERIMENT_INPUT_DIR="${INPUT_DIR}/${CURRENT_EXPERIMENT}"
        EXPERIMENT_OUTPUT_DIR="${OUTPUT_DIR}/${CURRENT_EXPERIMENT}"
        CTL="${EXPERIMENT_INPUT_DIR}/${CURRENT_VARIABLE}.ctl"

        echo "============================================"
        echo " CaMa-Flood Binary to NetCDF Conversion"
        echo "============================================"
        echo " Input dataset : ${INPUT_DATASET}"
        echo " Output dataset: ${OUTPUT_DATASET}"
        echo " Experiment : ${CURRENT_EXPERIMENT}"
        echo " Variable   : ${CURRENT_VARIABLE}"
        echo " CTL field  : ${INPUT_VARIABLE:-auto (sole field, otherwise current variable)}"
        echo " Years      : ${YEARS[*]}"
        echo " Input      : ${EXPERIMENT_INPUT_DIR}"
        echo " CTL        : ${CTL}"
        echo " Output     : ${EXPERIMENT_OUTPUT_DIR}"
        echo " Configured maximum workers: ${MAX_PARALLEL_JOBS}"
        echo " Available annual jobs: ${#YEARS[@]}"
        echo " Stage-specific cap: ${MAX_JOBS_CAP}"
        echo " Effective parallel workers: ${MAX_JOBS}"
        echo " Compression: ${COMPRESSION}"
        echo " Time mode  : ${TIME_CONVENTION}"
        echo " Python     : ${PYTHON}"
        echo "============================================"

        if [[ ! -f "$CTL" ]]; then
            echo "ERROR: Required CTL file not found: $CTL" >&2
            echo "Create a CTL matching the binary output before running this script." >&2
            exit 1
        fi

        # Validate all selected years and existing outputs before launching workers.
        "$PYTHON" "$CONVERTER" \
            --ctl "$CTL" \
            --variable "$CURRENT_VARIABLE" \
            --input-variable "$INPUT_VARIABLE" \
            --years "${YEARS[@]}" \
            --output-dir "$EXPERIMENT_OUTPUT_DIR" \
            --compression "$COMPRESSION" \
            "${CONVERSION_FLAGS[@]}" --inspect

        mkdir -p "$EXPERIMENT_OUTPUT_DIR"
        PIDS=()
        JOB_YEARS=()
        for YEAR in "${YEARS[@]}"; do
            echo "Starting annual conversion: ${CURRENT_EXPERIMENT} / ${CURRENT_VARIABLE} / ${YEAR}"
            "$PYTHON" "$CONVERTER" \
                --ctl "$CTL" \
                --variable "$CURRENT_VARIABLE" \
                --input-variable "$INPUT_VARIABLE" \
                --years "$YEAR" \
                --output-dir "$EXPERIMENT_OUTPUT_DIR" \
                --compression "$COMPRESSION" \
                "${CONVERSION_FLAGS[@]}" &
            PIDS+=("$!")
            JOB_YEARS+=("$YEAR")
            if [[ ${#PIDS[@]} -ge "$MAX_JOBS" ]]; then
                wait_for_years
            fi
        done
        if [[ -n "${PIDS[*]-}" ]]; then wait_for_years; fi

        echo "Conversion completed: ${CURRENT_EXPERIMENT} / ${CURRENT_VARIABLE}"
        echo "Converted data saved to: ${EXPERIMENT_OUTPUT_DIR}"
        for YEAR in "${YEARS[@]}"; do
            echo "  ${EXPERIMENT_OUTPUT_DIR}/o_${CURRENT_VARIABLE}${YEAR}.nc"
        done
    done
done

echo "All requested conversions completed."

settings_stage_names=(
    COMPRESSION CONVERTER IFS INPUT_DATASET INPUT_DIR INPUT_VARIABLE MAX_JOBS MAX_JOBS_CAP
    OUTPUT_DATASET OUTPUT_DIR OVERWRITE RUN_EXPERIMENTS VARIABLE
)
benchmark_record_settings
