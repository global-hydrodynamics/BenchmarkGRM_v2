#!/usr/bin/env bash
# Shared Python analysis workflow; self-contained sample settings.
set -euo pipefail

# 1. USER SETTINGS
DATASET="sample_cmf_v430"
OBS_PRODUCT="GRDC_dummy"
BASELINE="glb_15min_kine"
COMPARISONS=("glb_15min_full" "glb_15min_nofld")
START_DATE="1990-01-01"
END_DATE="1990-12-31"
STATION_SET_MODE="all_common"  # all_common / pairwise / per_model
C2_PROFILE="paper_signed"
AREA_SOURCE="grdc"  # Existing selection area_km2; never substitute MERIT/model area.
AREA_BINS=(1000 10000 100000 1000000)
OVERWRITE=true
PYTHON="python3"
# Blank derives repository paths; explicit paths may be absolute or repo-relative.
METRICS_ROOT=""
IMPROVEMENT_ROOT=""
MATCHUP_ROOT=""
OUTPUT_DIR=""
# Consume the saved s11/t11 mask and its observation-filter settings.
STATION_SELECTION_FILE=""
STATION_SELECTION_SUMMARY=""
WEIGHT_MODE="area_class_balanced"
WEIGHT_AGGREGATION="both"  # mean / median / both
CDF_METRICS=("kge" "NS" "Corr" "RMSE_nor" "pbias(max)" "pbias(mean)")
IMPROVEMENT_MODE="imi"
CDF_COLUMNS=2
X_RANGES=("kge:-1:1" "NS:-1:1" "Corr:-1:1" "RMSE_nor:0:2" "pbias(max):-2:2" "pbias(mean):-2:2")
IMPROVEMENT_RANGE="-1:1"

# 2. DIRECTORY SETTINGS
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "$REPO_DIR"
if [[ -z "$METRICS_ROOT" ]]; then METRICS_ROOT="${REPO_DIR}/metrics/${DATASET}"; fi
if [[ -z "$IMPROVEMENT_ROOT" ]]; then IMPROVEMENT_ROOT="${METRICS_ROOT}/comparison/${OBS_PRODUCT}_daily"; fi
if [[ -z "$MATCHUP_ROOT" ]]; then MATCHUP_ROOT="${REPO_DIR}/matchup/${DATASET}"; fi
if [[ -z "$OUTPUT_DIR" ]]; then OUTPUT_DIR="${SCRIPT_DIR}/${DATASET}/${OBS_PRODUCT}_daily"; fi
if [[ -z "$STATION_SELECTION_FILE" ]]; then STATION_SELECTION_FILE="${OUTPUT_DIR}/station_selection.csv"; fi
if [[ -z "$STATION_SELECTION_SUMMARY" ]]; then STATION_SELECTION_SUMMARY="${OUTPUT_DIR}/station_selection_summary.json"; fi

# 3. RUN / EXECUTION
echo "Sample: ${DATASET}; observation: ${OBS_PRODUCT}; baseline: ${BASELINE}; comparisons: ${COMPARISONS[*]}"
echo "Evaluation: ${START_DATE} to ${END_DATE}; output: ${OUTPUT_DIR}; Python: ${PYTHON}"
"$PYTHON" "${SCRIPT_DIR}/scripts/run_analysis.py" --workflow weighted \
    --dataset "$DATASET" --obs-product "$OBS_PRODUCT" --baseline "$BASELINE" --compare "${COMPARISONS[@]}" \
    --start-date "$START_DATE" --end-date "$END_DATE" --station-set-mode "$STATION_SET_MODE" \
    --c2-profile "$C2_PROFILE" --area-source "$AREA_SOURCE" --area-bins "${AREA_BINS[@]}" \
    --metrics-root "$METRICS_ROOT" --improvement-root "$IMPROVEMENT_ROOT" --matchup-root "$MATCHUP_ROOT" \
    --output-dir "$OUTPUT_DIR" --overwrite "$OVERWRITE" --cdf-metrics "${CDF_METRICS[@]}" \
    --improvement-mode "$IMPROVEMENT_MODE" --improvement-range="$IMPROVEMENT_RANGE" \
    --cdf-columns "$CDF_COLUMNS" --x-ranges "${X_RANGES[@]}" \
    --selection-file "$STATION_SELECTION_FILE" --selection-summary "$STATION_SELECTION_SUMMARY" \
    --weight-mode "$WEIGHT_MODE" --weight-aggregation "$WEIGHT_AGGREGATION"
