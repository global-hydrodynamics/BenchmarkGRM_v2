#!/usr/bin/env bash
# Visualize saved station Metrics and IMI; do not calculate either.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${REPO_DIR}/settings/load.sh"
benchmark_load_settings "test_cmf-GRDC" "metrics-map"

# 1. LOCAL OVERRIDES (common/profile < local < BENCHMARK_* invocation)
METRIC_PROFILE="daily"
METRICS="all"          # Or space-separated names, e.g. "NS kge pc_bias"
LAYOUT="baseline_comparison_imi"
MAX_COLUMNS=3
SUBBASIN_FILE="subbasin.bin"
RIVER_MIN_UPAREA_KM2=50000
RIVER_LINE_WIDTH=0.25
MARKER_SIZE=18
MARKER_EDGE_WIDTH=0.25
MAP_PROJECTION="robinson"  # robinson (requires PROJ executable) or platecarree
MAP_CROP_MODE="land_optimized"  # land_optimized or full
MAP_CROP_MARGIN=0.005  # Small safety margin; all land and stations remain protected
MAP_CENTRAL_LONGITUDE=0
MAP_LIMITS=""  # Optional xmin xmax ymin ymax; Robinson metres / Plate Carree degrees
GRAY_MIN=0.3
GRAY_MAX=0.7
STATION_SELECTION="common_valid"  # common_valid or all_valid
COLOR_PROFILE="default"
IMI_LIMIT=0.5
BIAS_LIMIT=""  # Optional symmetric limit in m3/s; empty uses pooled 95th percentile
RMSE_MAX=""    # Optional upper limit in m3/s; empty uses pooled 95th percentile

# Examples: EVAL_START_DATE="2000-01-01"; RUN_EXPERIMENTS=("glb_15min_full")

# 2. DIRECTORY SETTINGS
benchmark_finalize_settings
COMPARE="${STAGE_COMPARISONS[*]}"
MODEL_ROOT="$MATCHUP_ROOT"
START_DATE="$EVAL_START_DATE"
END_DATE="$EVAL_END_DATE"

OUTPUT_FILE="${OUTPUT_FILE:-${METRICS_ROOT}/figure/${OBS_PRODUCT}_${METRIC_PROFILE}_global_metrics.pdf}"
DISPLAY_OPTIONS=(--color-profile "$COLOR_PROFILE")
if [[ -n "$MAP_LIMITS" ]]; then
    read -r -a PROJECTED_LIMITS <<< "$MAP_LIMITS"
    DISPLAY_OPTIONS+=(--map-limits "${PROJECTED_LIMITS[@]}")
fi
if [[ -n "$BIAS_LIMIT" ]]; then DISPLAY_OPTIONS+=(--bias-limit "$BIAS_LIMIT"); fi
if [[ -n "$RMSE_MAX" ]]; then DISPLAY_OPTIONS+=(--rmse-max "$RMSE_MAX"); fi

# 3. RUN GLOBAL METRICS PDF
cd "$REPO_DIR"
echo "Product: ${OBS_PRODUCT} ${METRIC_PROFILE}; baseline: ${BASELINE}; compare: ${COMPARE}"
echo "Metrics: ${METRICS_ROOT}; map: ${VIS_MAP_DIR}/${SUBBASIN_FILE}"
echo "Selection: ${STATION_SELECTION}; layout: ${LAYOUT}; PDF: ${OUTPUT_FILE}; overwrite: ${OVERWRITE}"
"$PYTHON" "${SCRIPT_DIR}/scripts/plot_metrics_map_pdf.py" \
    --metrics-root "$METRICS_ROOT" --baseline "$BASELINE" --compare "${STAGE_COMPARISONS[@]}" \
    --obs-product "$OBS_PRODUCT" --profile "$METRIC_PROFILE" --metrics "$METRICS" \
    --layout "$LAYOUT" --max-columns "$MAX_COLUMNS" --station-selection "$STATION_SELECTION" \
    --vis-map-dir "$VIS_MAP_DIR" --subbasin-file "$SUBBASIN_FILE" \
    --river-min-uparea-km2 "$RIVER_MIN_UPAREA_KM2" --river-line-width "$RIVER_LINE_WIDTH" \
    --map-projection "$MAP_PROJECTION" --map-crop-mode "$MAP_CROP_MODE" \
    --map-crop-margin "$MAP_CROP_MARGIN" --map-central-longitude "$MAP_CENTRAL_LONGITUDE" \
    --marker-size "$MARKER_SIZE" --marker-edge-width "$MARKER_EDGE_WIDTH" --gray-min "$GRAY_MIN" --gray-max "$GRAY_MAX" \
    --imi-limit "$IMI_LIMIT" "${DISPLAY_OPTIONS[@]}" \
    --output-file "$OUTPUT_FILE" --overwrite "$OVERWRITE"

settings_stage_names=(
    BIAS_LIMIT COLOR_PROFILE COMPARE END_DATE GRAY_MAX GRAY_MIN IMI_LIMIT LAYOUT
    MAP_CENTRAL_LONGITUDE MAP_CROP_MARGIN MAP_CROP_MODE MAP_LIMITS VIS_MAP
    MAP_PROJECTION MARKER_EDGE_WIDTH MARKER_SIZE MAX_COLUMNS METRICS METRIC_PROFILE
    MODEL_ROOT OUTPUT_FILE RIVER_LINE_WIDTH RIVER_MIN_UPAREA_KM2 RMSE_MAX START_DATE
    STATION_SELECTION SUBBASIN_FILE
)
benchmark_record_settings
