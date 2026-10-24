#!/usr/bin/env bash
# Visualize saved station Metrics and IMI; do not calculate either.
set -euo pipefail

# 1. USER SETTINGS
DATASET="sample_cmf_v430"
OBS_PRODUCT="GRDC_dummy"
METRIC_PROFILE="daily"
BASELINE="glb_15min_kine"
COMPARE="glb_15min_full glb_15min_nofld"  # Space-separated experiment names
METRICS="all"          # Or space-separated names, e.g. "NS kge pc_bias"
LAYOUT="baseline_comparison_imi"
MAX_COLUMNS=3
VIS_MAP="cama_glb_15min"
VIS_MAP_DIR=""  # Empty: map/visualization/<VIS_MAP>; or absolute/repo-relative path.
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
OVERWRITE=true
PYTHON="python3"

METRICS_ROOT=""  # Empty derives from the settings above; or absolute/repo-relative path.
# 2. DIRECTORY SETTINGS
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
if [[ -z "$METRICS_ROOT" ]]; then METRICS_ROOT="${REPO_DIR}/metrics/${DATASET}"; fi
if [[ -z "$VIS_MAP_DIR" ]]; then VIS_MAP_DIR="${REPO_DIR}/map/visualization/${VIS_MAP}"; fi
if [[ "$VIS_MAP_DIR" != /* ]]; then VIS_MAP_DIR="${REPO_DIR}/${VIS_MAP_DIR}"; fi
OUTPUT_FILE="${METRICS_ROOT}/figure/${OBS_PRODUCT}_${METRIC_PROFILE}_global_metrics.pdf"
IFS=$' \t' read -r -a COMPARISONS <<< "$COMPARE"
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
    --metrics-root "$METRICS_ROOT" --baseline "$BASELINE" --compare "${COMPARISONS[@]}" \
    --obs-product "$OBS_PRODUCT" --profile "$METRIC_PROFILE" --metrics "$METRICS" \
    --layout "$LAYOUT" --max-columns "$MAX_COLUMNS" --station-selection "$STATION_SELECTION" \
    --vis-map-dir "$VIS_MAP_DIR" --subbasin-file "$SUBBASIN_FILE" \
    --river-min-uparea-km2 "$RIVER_MIN_UPAREA_KM2" --river-line-width "$RIVER_LINE_WIDTH" \
    --map-projection "$MAP_PROJECTION" --map-crop-mode "$MAP_CROP_MODE" \
    --map-crop-margin "$MAP_CROP_MARGIN" --map-central-longitude "$MAP_CENTRAL_LONGITUDE" \
    --marker-size "$MARKER_SIZE" --marker-edge-width "$MARKER_EDGE_WIDTH" --gray-min "$GRAY_MIN" --gray-max "$GRAY_MAX" \
    --imi-limit "$IMI_LIMIT" "${DISPLAY_OPTIONS[@]}" \
    --output-file "$OUTPUT_FILE" --overwrite "$OVERWRITE"
