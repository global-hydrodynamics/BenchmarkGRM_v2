#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${REPO_DIR}/settings/load.sh"
benchmark_load_settings "test_cmf-GRDC" "metrics-daily"

# ------------------------------------------------------------
# 1. LOCAL OVERRIDES (common/profile < local < BENCHMARK_* invocation)
# ------------------------------------------------------------
VARIABLE="discharge"

# Physical daily flow dates, inclusive (not raw model timestamps).
WRITE_MATCHED_TIMESERIES=false

# ------------------------------------------------------------

# Examples: EVAL_START_DATE="2000-01-01"; RUN_EXPERIMENTS=("glb_15min_full")

# 2. DIRECTORY SETTINGS
benchmark_finalize_settings
START_DATE="$EVAL_START_DATE"
END_DATE="$EVAL_END_DATE"
EXPERIMENT="${RUN_EXPERIMENTS[*]}"
OUTPUT_ROOT="${OUTPUT_ROOT:-$METRICS_ROOT}"

# ------------------------------------------------------------

# Edit these paths directly for external storage. Absolute paths are supported;
# any relative path is resolved from the repository root.

if [[ "$OBS_FILE" != /* ]]; then OBS_FILE="${REPO_DIR}/${OBS_FILE}"; fi
if [[ -n "$OBS_STATIONS_FILE" && "$OBS_STATIONS_FILE" != /* ]]; then OBS_STATIONS_FILE="${REPO_DIR}/${OBS_STATIONS_FILE}"; fi
if [[ "$MATCHUP_ROOT" != /* ]]; then MATCHUP_ROOT="${REPO_DIR}/${MATCHUP_ROOT}"; fi
if [[ "$OUTPUT_ROOT" != /* ]]; then OUTPUT_ROOT="${REPO_DIR}/${OUTPUT_ROOT}"; fi

# ------------------------------------------------------------
# 3. RUN METRICS
# ------------------------------------------------------------
if [[ -z "${EXPERIMENT//[[:space:]]/}" ]]; then
    echo "ERROR: Set at least one EXPERIMENT." >&2
    exit 1
fi
METADATA_ARGS=()
if [[ -n "$OBS_STATIONS_FILE" ]]; then
    METADATA_ARGS+=(--obs-stations-file "$OBS_STATIONS_FILE")
fi
for CURRENT_EXPERIMENT in "${RUN_EXPERIMENTS[@]}"; do
    MATCHUP_FILE="${MATCHUP_ROOT}/${CURRENT_EXPERIMENT}/${OBS_PRODUCT}_discharge.nc"
    OUTPUT_DIR="${OUTPUT_ROOT}/${CURRENT_EXPERIMENT}"
    echo "Dataset: ${DATASET}; experiment: ${CURRENT_EXPERIMENT}; product: ${OBS_PRODUCT}; variable: ${VARIABLE}"
    echo "Physical daily period: ${START_DATE} through ${END_DATE} (inclusive)"
    echo "Observations: ${OBS_FILE}"
    echo "Observation metadata: ${OBS_STATIONS_FILE}"
    echo "Model extraction: ${MATCHUP_FILE}"
    echo "Outputs: ${OUTPUT_DIR}/${OBS_PRODUCT}_daily_metrics.csv and .nc"
    echo "Matched time series: ${WRITE_MATCHED_TIMESERIES}; overwrite: ${OVERWRITE}"
    "$PYTHON" "${SCRIPT_DIR}/scripts/calc_daily.py" \
        --obs-file "$OBS_FILE" \
        "${METADATA_ARGS[@]}" \
        --matchup-file "$MATCHUP_FILE" \
        --output-dir "$OUTPUT_DIR" \
        --dataset "$DATASET" \
        --experiment "$CURRENT_EXPERIMENT" \
        --obs-product "$OBS_PRODUCT" \
        --variable "$VARIABLE" \
        --start-date "$START_DATE" \
        --end-date "$END_DATE" \
        --write-matched-timeseries "$WRITE_MATCHED_TIMESERIES" \
        --overwrite "$OVERWRITE"
    echo "Daily metrics completed: ${CURRENT_EXPERIMENT}"
done
echo "All requested daily metrics completed."

settings_stage_names=(
    END_DATE METADATA_ARGS OUTPUT_ROOT START_DATE VARIABLE WRITE_MATCHED_TIMESERIES
)
benchmark_record_settings
