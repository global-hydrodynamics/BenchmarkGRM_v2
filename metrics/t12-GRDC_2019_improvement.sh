#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${REPO_DIR}/settings/load.sh"
benchmark_load_settings "test_cmf-GRDC" "metrics-improvement"

# 1. LOCAL OVERRIDES (common/profile < local < BENCHMARK_* invocation)
METRIC_PROFILE="daily"

# Examples: EVAL_START_DATE="2000-01-01"; RUN_EXPERIMENTS=("glb_15min_full")

# 2. DIRECTORY SETTINGS
benchmark_finalize_settings
COMPARE="${STAGE_COMPARISONS[*]}"
MODEL_ROOT="$MATCHUP_ROOT"
START_DATE="$EVAL_START_DATE"
END_DATE="$EVAL_END_DATE"

OUTPUT_DIR="${OUTPUT_DIR:-$IMPROVEMENT_ROOT}"
BASELINE_FILE="${METRICS_ROOT}/${BASELINE}/${OBS_PRODUCT}_${METRIC_PROFILE}_metrics.csv"
COMPARE_FILES=()
for EXPERIMENT in "${STAGE_COMPARISONS[@]}"; do
    COMPARE_FILES+=("${METRICS_ROOT}/${EXPERIMENT}/${OBS_PRODUCT}_${METRIC_PROFILE}_metrics.csv")
done

# 3. RUN IMPROVEMENT
cd "$REPO_DIR"
echo "Baseline: ${BASELINE}; comparisons: ${COMPARE}; product: ${OBS_PRODUCT}; profile: ${METRIC_PROFILE}"
echo "Metrics: ${METRICS_ROOT}; observation metadata (s12): ${OBS_STATIONS_FILE}; output: ${OUTPUT_DIR}; overwrite: ${OVERWRITE}"
"$PYTHON" "${SCRIPT_DIR}/scripts/calc_improvement.py" \
    --baseline-file "$BASELINE_FILE" --compare-files "${COMPARE_FILES[@]}" \
    --baseline "$BASELINE" --compare "${STAGE_COMPARISONS[@]}" --obs-product "$OBS_PRODUCT" \
    --metric-profile "$METRIC_PROFILE" --station-list "$OBS_STATIONS_FILE" \
    --output-dir "$OUTPUT_DIR" --overwrite "$OVERWRITE"

settings_stage_names=(
    BASELINE_FILE COMPARE END_DATE METRIC_PROFILE MODEL_ROOT OUTPUT_DIR
    START_DATE
)
benchmark_record_settings
