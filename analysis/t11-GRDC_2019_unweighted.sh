#!/usr/bin/env bash
# Shared Python analysis workflow; configure production settings below.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${REPO_DIR}/settings/load.sh"
benchmark_load_settings "test_cmf-GRDC" "analysis-unweighted"

# 1. LOCAL OVERRIDES (common/profile < local < BENCHMARK_* invocation)
STATION_SET_MODE="all_common"  # all_common / pairwise / per_model
C2_PROFILE="paper_signed"
AREA_SOURCE="grdc"  # Existing selection area_km2; never substitute MERIT/model area.
AREA_BINS=(1000 10000 100000 1000000)
FILTER_MODE="missing_rate"
MAX_MISSING_FRAC=0.20
MIN_VALID_YEARS=2.0
METRICS=("kge" "NS" "Corr" "RMSE_nor" "pbias(max)" "pbias(mean)")
CDF_METRICS=("kge" "NS" "Corr" "RMSE_nor" "pbias(mean)")
IMPROVEMENT_MODE="imi"
CDF_COLUMNS=2
X_RANGES=("kge:-1:1" "NS:-1:1" "Corr:-1:1" "RMSE_nor:0:2" "pbias(mean):-2:2")
IMPROVEMENT_RANGE="-1:1"
SCATTER_COLUMNS=3
SCATTER_AXIS_MODE="auto"
AXIS_PERCENTILES="1:99"
SCATTER_RANGES=("kge:-1:1" "NS:-1:1" "Corr:-1:1" "RMSE_nor:0:2" "pbias(max):0:2" "pbias(mean):0:2")
SHOW_IMPROVED_FRACTION=true
SHOW_MEDIAN_DELTA=false
BIN_MODE="fixed_log"
QUANTILE_BINS=4
MIN_BIN_COUNT=5
AREA_COLUMNS=2
SHOW_OUTLIERS=true
AREA_ABS_AXIS_MODE="auto"
AREA_IMI_AXIS_MODE="auto"
IMI_SYMMETRIC=false
AREA_ABS_RANGES=("kge:-1:1" "NS:-1:1" "Corr:-1:1" "RMSE_nor:0:2" "pbias(max):0:2" "pbias(mean):0:2")
AREA_IMI_RANGES=("kge:-1:1" "NS:-1:1" "Corr:-1:1" "RMSE_nor:-1:1" "pbias(max):-1:1" "pbias(mean):-1:1")
SUBBASIN_FILE="subbasin.bin"
MAP_PROJECTION="robinson"
MAP_CROP_MODE="land_optimized"
MAP_CROP_MARGIN=0.005
MAP_CENTRAL_LONGITUDE=0
RIVER_MIN_UPAREA_KM2=50000

# Examples: EVAL_START_DATE="2000-01-01"; RUN_EXPERIMENTS=("glb_15min_full")

# 2. DIRECTORY SETTINGS
benchmark_finalize_settings
START_DATE="$EVAL_START_DATE"
END_DATE="$EVAL_END_DATE"
OUTPUT_DIR="${OUTPUT_DIR:-$ANALYSIS_OUTPUT_DIR}"

cd "$REPO_DIR"

# 3. RUN / EXECUTION
"$PYTHON" "${SCRIPT_DIR}/scripts/run_analysis.py" --workflow unweighted \
    --dataset "$DATASET" --obs-product "$OBS_PRODUCT" --baseline "$BASELINE" --compare "${STAGE_COMPARISONS[@]}" \
    --start-date "$START_DATE" --end-date "$END_DATE" --station-set-mode "$STATION_SET_MODE" \
    --c2-profile "$C2_PROFILE" --area-source "$AREA_SOURCE" --area-bins "${AREA_BINS[@]}" \
    --metrics-root "$METRICS_ROOT" --improvement-root "$IMPROVEMENT_ROOT" --matchup-root "$MATCHUP_ROOT" \
    --output-dir "$OUTPUT_DIR" --overwrite "$OVERWRITE" --cdf-metrics "${CDF_METRICS[@]}" \
    --improvement-mode "$IMPROVEMENT_MODE" --improvement-range="$IMPROVEMENT_RANGE" \
    --cdf-columns "$CDF_COLUMNS" --x-ranges "${X_RANGES[@]}" \
    --obs-input-dir "$OBS_INPUT_DIR" --filter-mode "$FILTER_MODE" --max-missing-frac "$MAX_MISSING_FRAC" \
    --min-valid-years "$MIN_VALID_YEARS" --metrics "${METRICS[@]}" --scatter-columns "$SCATTER_COLUMNS" \
    --scatter-axis-mode "$SCATTER_AXIS_MODE" --scatter-ranges "${SCATTER_RANGES[@]}" \
    --axis-percentiles "$AXIS_PERCENTILES" --show-fraction "$SHOW_IMPROVED_FRACTION" --show-median "$SHOW_MEDIAN_DELTA" \
    --bin-mode "$BIN_MODE" --quantile-bins "$QUANTILE_BINS" --min-bin-count "$MIN_BIN_COUNT" \
    --area-columns "$AREA_COLUMNS" --show-outliers "$SHOW_OUTLIERS" --area-abs-axis-mode "$AREA_ABS_AXIS_MODE" \
    --area-imi-axis-mode "$AREA_IMI_AXIS_MODE" --area-abs-ranges "${AREA_ABS_RANGES[@]}" \
    --area-imi-ranges "${AREA_IMI_RANGES[@]}" --symmetric-imi "$IMI_SYMMETRIC" \
    --vis-map-dir "$VIS_MAP_DIR" --subbasin-file "$SUBBASIN_FILE" --map-projection "$MAP_PROJECTION" \
    --map-crop-mode "$MAP_CROP_MODE" --map-crop-margin "$MAP_CROP_MARGIN" \
    --map-central-longitude "$MAP_CENTRAL_LONGITUDE" --river-min-uparea-km2 "$RIVER_MIN_UPAREA_KM2"

settings_stage_names=(
    AREA_ABS_AXIS_MODE AREA_ABS_RANGES AREA_BINS AREA_COLUMNS AREA_IMI_AXIS_MODE
    AREA_IMI_RANGES AREA_SOURCE AXIS_PERCENTILES BIN_MODE C2_PROFILE CDF_COLUMNS
    CDF_METRICS END_DATE FILTER_MODE IMI_SYMMETRIC IMPROVEMENT_MODE IMPROVEMENT_RANGE
    MAP_CENTRAL_LONGITUDE MAP_CROP_MARGIN MAP_CROP_MODE VIS_MAP MAP_PROJECTION
    MAX_MISSING_FRAC METRICS MIN_BIN_COUNT MIN_VALID_YEARS OUTPUT_DIR QUANTILE_BINS
    RIVER_MIN_UPAREA_KM2 SCATTER_AXIS_MODE SCATTER_COLUMNS SCATTER_RANGES
    SHOW_IMPROVED_FRACTION SHOW_MEDIAN_DELTA SHOW_OUTLIERS START_DATE STATION_SET_MODE
    SUBBASIN_FILE X_RANGES
)
benchmark_record_settings
