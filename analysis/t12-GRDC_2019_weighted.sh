#!/usr/bin/env bash
# Shared Python analysis workflow; configure production settings below.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${REPO_DIR}/settings/load.sh"
benchmark_load_settings "test_cmf-GRDC" "analysis-weighted"

# 1. LOCAL OVERRIDES (common/profile < local < BENCHMARK_* invocation)
STATION_SET_MODE="all_common"  # all_common / pairwise / per_model
C2_PROFILE="paper_signed"
AREA_SOURCE="grdc"  # Existing selection area_km2; never substitute MERIT/model area.
AREA_BINS=(1000 10000 100000 1000000)
# Consume the saved s11/t11 mask and its observation-filter settings.
WEIGHT_MODE="area_class_balanced"
WEIGHT_AGGREGATION="both"  # mean / median / both
CDF_METRICS=("kge" "NS" "Corr" "RMSE_nor" "pbias(max)" "pbias(mean)")
IMPROVEMENT_MODE="imi"
CDF_COLUMNS=2
X_RANGES=("kge:-1:1" "NS:-1:1" "Corr:-1:1" "RMSE_nor:0:2" "pbias(max):-2:2" "pbias(mean):-2:2")
IMPROVEMENT_RANGE="-1:1"

# Examples: EVAL_START_DATE="2000-01-01"; RUN_EXPERIMENTS=("glb_15min_full")

# 2. DIRECTORY SETTINGS
benchmark_finalize_settings
START_DATE="$EVAL_START_DATE"
END_DATE="$EVAL_END_DATE"
OUTPUT_DIR="${OUTPUT_DIR:-$ANALYSIS_OUTPUT_DIR}"

cd "$REPO_DIR"

# 3. RUN / EXECUTION
"$PYTHON" "${SCRIPT_DIR}/scripts/run_analysis.py" --workflow weighted \
    --dataset "$DATASET" --obs-product "$OBS_PRODUCT" --baseline "$BASELINE" --compare "${STAGE_COMPARISONS[@]}" \
    --start-date "$START_DATE" --end-date "$END_DATE" --station-set-mode "$STATION_SET_MODE" \
    --c2-profile "$C2_PROFILE" --area-source "$AREA_SOURCE" --area-bins "${AREA_BINS[@]}" \
    --metrics-root "$METRICS_ROOT" --improvement-root "$IMPROVEMENT_ROOT" --matchup-root "$MATCHUP_ROOT" \
    --output-dir "$OUTPUT_DIR" --overwrite "$OVERWRITE" --cdf-metrics "${CDF_METRICS[@]}" \
    --improvement-mode "$IMPROVEMENT_MODE" --improvement-range="$IMPROVEMENT_RANGE" \
    --cdf-columns "$CDF_COLUMNS" --x-ranges "${X_RANGES[@]}" \
    --selection-file "$STATION_SELECTION_FILE" --selection-summary "$STATION_SELECTION_SUMMARY" \
    --weight-mode "$WEIGHT_MODE" --weight-aggregation "$WEIGHT_AGGREGATION"

settings_stage_names=(
    AREA_BINS AREA_SOURCE C2_PROFILE CDF_COLUMNS CDF_METRICS END_DATE IMPROVEMENT_MODE
    IMPROVEMENT_RANGE OUTPUT_DIR START_DATE STATION_SET_MODE WEIGHT_AGGREGATION
    WEIGHT_MODE X_RANGES
)
benchmark_record_settings
