#!/usr/bin/env bash
set -euo pipefail

# ------------------------------------------------------------
# 1. USER SETTINGS
# ------------------------------------------------------------
DATASET="sample_cmf_v430"
EXPERIMENT="glb_15min_full glb_15min_kine glb_15min_nofld"
OBS_PRODUCT="GRDC_dummy"
OBSERVATION_ROOT="observation/sample_discharge"
VARIABLE="discharge"

# Physical daily flow dates, inclusive (not raw model timestamps).
START_DATE="1990-01-01"
END_DATE="1990-12-31"
WRITE_MATCHED_TIMESERIES=false
OVERWRITE=true
PYTHON="python3"

OBS_FILE=""  # Empty derives from the settings above; or absolute/repo-relative path.
OBS_STATIONS_FILE=""  # Empty derives from the settings above; or absolute/repo-relative path.
MATCHUP_ROOT=""  # Empty derives from the settings above; or absolute/repo-relative path.
OUTPUT_ROOT=""  # Empty derives from the settings above; or absolute/repo-relative path.

# ------------------------------------------------------------
# 2. DIRECTORY SETTINGS
# ------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
if [[ "$OBSERVATION_ROOT" != /* ]]; then OBSERVATION_ROOT="${REPO_DIR}/${OBSERVATION_ROOT}"; fi

# Empty path overrides above derive from the sample settings.
if [[ -z "$OBS_FILE" ]]; then OBS_FILE="${OBSERVATION_ROOT}/${OBS_PRODUCT}/processed/discharge.nc"; fi
if [[ -z "$OBS_STATIONS_FILE" ]]; then OBS_STATIONS_FILE="${OBSERVATION_ROOT}/${OBS_PRODUCT}/processed/stations.csv"; fi
if [[ -z "$MATCHUP_ROOT" ]]; then MATCHUP_ROOT="${REPO_DIR}/matchup/${DATASET}"; fi
if [[ -z "$OUTPUT_ROOT" ]]; then OUTPUT_ROOT="${SCRIPT_DIR}/${DATASET}"; fi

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
IFS=$' \t' read -r -a EXPERIMENTS <<< "$EXPERIMENT"
METADATA_ARGS=()
if [[ -n "$OBS_STATIONS_FILE" ]]; then
    METADATA_ARGS+=(--obs-stations-file "$OBS_STATIONS_FILE")
fi
for CURRENT_EXPERIMENT in "${EXPERIMENTS[@]}"; do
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
