#!/usr/bin/env bash
set -euo pipefail

# 1. USER SETTINGS
DATASET="sample_cmf_v430"
OBS_PRODUCT="GRDC_dummy"
OBSERVATION_ROOT="observation/sample_discharge"
METRIC_PROFILE="daily"
BASELINE="glb_15min_kine"
COMPARE="glb_15min_full glb_15min_nofld"  # One or more space-separated experiments; baseline excluded
OVERWRITE=true
PYTHON="python3"

METRICS_ROOT=""  # Empty derives from the settings above; or absolute/repo-relative path.
STATION_LIST=""  # s12 standardized metadata CSV; empty derives processed/stations.csv.
# 2. DIRECTORY SETTINGS
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
if [[ "$OBSERVATION_ROOT" != /* ]]; then OBSERVATION_ROOT="${REPO_DIR}/${OBSERVATION_ROOT}"; fi
if [[ -z "$METRICS_ROOT" ]]; then METRICS_ROOT="${REPO_DIR}/metrics/${DATASET}"; fi
if [[ -z "$STATION_LIST" ]]; then STATION_LIST="${OBSERVATION_ROOT}/${OBS_PRODUCT}/processed/stations.csv"; fi
OUTPUT_DIR="${METRICS_ROOT}/comparison/${OBS_PRODUCT}_${METRIC_PROFILE}"
BASELINE_FILE="${METRICS_ROOT}/${BASELINE}/${OBS_PRODUCT}_${METRIC_PROFILE}_metrics.csv"
IFS=$' \t' read -r -a EXPERIMENTS <<< "$COMPARE"
COMPARE_FILES=()
for EXPERIMENT in "${EXPERIMENTS[@]}"; do
    COMPARE_FILES+=("${METRICS_ROOT}/${EXPERIMENT}/${OBS_PRODUCT}_${METRIC_PROFILE}_metrics.csv")
done

# 3. RUN IMPROVEMENT
cd "$REPO_DIR"
echo "Baseline: ${BASELINE}; comparisons: ${COMPARE}; product: ${OBS_PRODUCT}; profile: ${METRIC_PROFILE}"
echo "Metrics: ${METRICS_ROOT}; observation metadata (s12): ${STATION_LIST}; output: ${OUTPUT_DIR}; overwrite: ${OVERWRITE}"
"$PYTHON" "${SCRIPT_DIR}/scripts/calc_improvement.py" \
    --baseline-file "$BASELINE_FILE" --compare-files "${COMPARE_FILES[@]}" \
    --baseline "$BASELINE" --compare "${EXPERIMENTS[@]}" --obs-product "$OBS_PRODUCT" \
    --metric-profile "$METRIC_PROFILE" --station-list "$STATION_LIST" \
    --output-dir "$OUTPUT_DIR" --overwrite "$OVERWRITE"
