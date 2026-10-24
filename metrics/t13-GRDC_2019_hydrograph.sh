#!/usr/bin/env bash
# Read saved s11 Metrics and s12 Improvement; never recalculate either.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${REPO_DIR}/settings/load.sh"
benchmark_load_settings "test_cmf-GRDC" "metrics-hydrograph"

# 1. LOCAL OVERRIDES (common/profile < local < BENCHMARK_* invocation)
# Full evaluation dates must match the saved Metrics and IMI.
# Detail windows use observations only; the saved scores remain full-period.
PERIOD_MODE="auto"                # auto / fixed
DETAIL_YEARS=2                   # Currently supported: 2
FALLBACK_YEARS=1                 # Currently supported: 1
MIN_OBS_COVERAGE=0.80            # Each calendar year independently
# Fixed mode only. Empty means the full evaluation period (legacy behavior).
DETAIL_START_DATE=""
DETAIL_END_DATE=""
WRITE_OVERVIEW=true
OVERVIEW_YEARS=30                # Latest complete calendar years; 0 = full period
WRITE_PERIOD_CSV=true
# PDF splitting uses standardized area_km2; filenames show the class bounds.
SPLIT_BY_AREA=true
AREA_THRESHOLDS="1000 10000 100000"  # Strictly increasing positive km2
MAX_PAGES_PER_PDF=100               # 0 = no additional page limit
PDF_WORKERS=""  # Empty inherits the shared limit after invocation overrides.
PAGES_PER_JOB=20
STATIONS_PER_PAGE=6
SORT_BY="area"       # original, area, nse, kge, rmse, bias, missing, imi
SORT_METRIC="NS"     # Supported metric name when SORT_BY=imi
# Experiment whose saved values determine station order for nse/kge/rmse/bias.
# Example: glb_15min_full + SORT_BY="nse" sorts by the full experiment's NSE.
# For SORT_BY="imi", choose a COMPARE experiment: its improvement vs BASELINE
# for SORT_METRIC determines the order. BASELINE itself cannot be used for imi.
# original/area/missing do not use this setting to sort, but it must still name
# BASELINE or one of the experiments listed in COMPARE.
SORT_EXPERIMENT=""  # Empty: use the effective BASELINE
SORT_ORDER="desc"

# Examples: EVAL_START_DATE="2000-01-01"; RUN_EXPERIMENTS=("glb_15min_full")

# 2. DIRECTORY SETTINGS
benchmark_finalize_settings
PDF_WORKERS_CAP="$PDF_WORKERS"
PDF_WORKERS="$(benchmark_effective_workers "$PDF_WORKERS_CAP" "$MAX_PARALLEL_JOBS")"
COMPARE="${STAGE_COMPARISONS[*]}"
MODEL_ROOT="$MATCHUP_ROOT"
START_DATE="$EVAL_START_DATE"
END_DATE="$EVAL_END_DATE"

IFS=$' \t' read -r -a AREA_LIMITS <<< "$AREA_THRESHOLDS"
PLOT_EXPERIMENTS=("$BASELINE" "${STAGE_COMPARISONS[@]}")
MODEL_FILES=()
METRICS_FILES=()
IMPROVEMENT_FILES=()
COMPARE_TAG=""
for EXPERIMENT in "${PLOT_EXPERIMENTS[@]}"; do
    MODEL_FILES+=("${MODEL_ROOT}/${EXPERIMENT}/${OBS_PRODUCT}_discharge.nc")
    METRICS_FILES+=("${METRICS_ROOT}/${EXPERIMENT}/${OBS_PRODUCT}_daily_metrics.csv")
done
for EXPERIMENT in "${STAGE_COMPARISONS[@]}"; do
    IMPROVEMENT_FILES+=("${IMPROVEMENT_ROOT}/${EXPERIMENT}_vs_${BASELINE}.csv")
    if [[ -n "$COMPARE_TAG" ]]; then COMPARE_TAG+="+"; fi
    COMPARE_TAG+="$EXPERIMENT"
done
PERIOD="${START_DATE}_${END_DATE}"
if [[ "$START_DATE" == "${START_DATE:0:4}-01-01" && "$END_DATE" == "${START_DATE:0:4}-12-31" ]]; then PERIOD="${START_DATE:0:4}"; fi
case "$STATIONS_PER_PAGE" in 1|2|4|6|12) ;; *) echo "ERROR: STATIONS_PER_PAGE must be 1, 2, 4, 6 or 12" >&2; exit 1 ;; esac
case "$SORT_BY" in original|area|nse|kge|rmse|bias|missing|imi) ;; *) echo "ERROR: invalid SORT_BY" >&2; exit 1 ;; esac
case "$SORT_ORDER" in asc|desc) ;; *) echo "ERROR: SORT_ORDER must be asc or desc" >&2; exit 1 ;; esac
if [[ -z "$SORT_EXPERIMENT" ]]; then SORT_EXPERIMENT="$BASELINE"; fi
SORT_FOUND=false
for EXPERIMENT in "${PLOT_EXPERIMENTS[@]}"; do
    if [[ "$SORT_EXPERIMENT" == "$EXPERIMENT" ]]; then SORT_FOUND=true; fi
done
if [[ "$SORT_FOUND" != true ]]; then echo "ERROR: SORT_EXPERIMENT must name a configured experiment" >&2; exit 1; fi
SORT_SUFFIX="$SORT_BY"
case "$SORT_BY" in nse|kge|rmse|bias|imi) SORT_SUFFIX+="_${SORT_EXPERIMENT}" ;; esac
if [[ "$SORT_BY" == "imi" ]]; then SORT_SUFFIX+="_${SORT_METRIC}"; fi
if [[ "$SORT_BY" != "original" ]]; then SORT_SUFFIX+="_${SORT_ORDER}"; fi
case "$PERIOD_MODE" in
    auto) WINDOW_TAG="auto_detail_${DETAIL_YEARS}y${FALLBACK_YEARS}y_cov${MIN_OBS_COVERAGE}" ;;
    fixed) WINDOW_TAG="fixed_detail_${DETAIL_START_DATE}_${DETAIL_END_DATE}" ;;
    *) echo "ERROR: PERIOD_MODE must be auto or fixed" >&2; exit 1 ;;
esac
OUTPUT_FILE="${OUTPUT_FILE:-${METRICS_ROOT}/hydrograph/${OBS_PRODUCT}_hydrograph.pdf}"

# 3. RUN HYDROGRAPH PDF
cd "$REPO_DIR"
echo "Product: ${OBS_PRODUCT}; baseline: ${BASELINE}; compare: ${COMPARE}; dates: ${START_DATE} to ${END_DATE}"
echo "Detail: ${PERIOD_MODE}; yearly coverage >= ${MIN_OBS_COVERAGE}; preferred/fallback: ${DETAIL_YEARS}/${FALLBACK_YEARS} years"
echo "Overview: ${WRITE_OVERVIEW}, latest ${OVERVIEW_YEARS} complete years (0=full); CSV: ${WRITE_PERIOD_CSV}"
echo "Model root: ${MODEL_ROOT}; Metrics: ${METRICS_ROOT}; Improvement: ${IMPROVEMENT_ROOT}"
echo "PDF splitting: ${SPLIT_BY_AREA}; area thresholds: ${AREA_THRESHOLDS}; max pages: ${MAX_PAGES_PER_PDF}"
echo "Configured maximum workers: ${MAX_PARALLEL_JOBS}; PDF worker cap: ${PDF_WORKERS_CAP}; effective worker cap: ${PDF_WORKERS}; pages per job: ${PAGES_PER_JOB}"
echo "Layout: ${STATIONS_PER_PAGE}; sort: ${SORT_SUFFIX}; PDF: ${OUTPUT_FILE}; overwrite: ${OVERWRITE}"
"$PYTHON" "${SCRIPT_DIR}/scripts/plot_hydrograph_pdf.py" \
    --obs-file "$OBS_FILE" --obs-stations-file "$OBS_STATIONS_FILE" --station-list "$OBS_STATIONS_FILE" \
    --baseline "$BASELINE" --compare "${STAGE_COMPARISONS[@]}" \
    --model-files "${MODEL_FILES[@]}" --metrics-files "${METRICS_FILES[@]}" \
    --improvement-files "${IMPROVEMENT_FILES[@]}" --obs-product "$OBS_PRODUCT" \
    --start-date "$START_DATE" --end-date "$END_DATE" \
    --stations-per-page "$STATIONS_PER_PAGE" --sort-by "$SORT_BY" --sort-metric "$SORT_METRIC" \
    --sort-order "$SORT_ORDER" --sort-experiment "$SORT_EXPERIMENT" \
    --period-mode "$PERIOD_MODE" --detail-years "$DETAIL_YEARS" --fallback-years "$FALLBACK_YEARS" \
    --min-obs-coverage "$MIN_OBS_COVERAGE" \
    --detail-start-date "$DETAIL_START_DATE" --detail-end-date "$DETAIL_END_DATE" \
    --write-overview "$WRITE_OVERVIEW" --overview-years "$OVERVIEW_YEARS" \
    --write-period-csv "$WRITE_PERIOD_CSV" \
    --split-by-area "$SPLIT_BY_AREA" --area-thresholds "${AREA_LIMITS[@]}" \
    --max-pages-per-pdf "$MAX_PAGES_PER_PDF" --pdf-workers "$PDF_WORKERS" \
    --pages-per-job "$PAGES_PER_JOB" \
    --output-file "$OUTPUT_FILE" --overwrite "$OVERWRITE"

settings_stage_names=(
    AREA_THRESHOLDS COMPARE DETAIL_END_DATE DETAIL_START_DATE DETAIL_YEARS END_DATE
    FALLBACK_YEARS IFS MAX_PAGES_PER_PDF MIN_OBS_COVERAGE MODEL_ROOT
    OUTPUT_FILE OVERVIEW_YEARS PAGES_PER_JOB PDF_WORKERS PDF_WORKERS_CAP PERIOD PERIOD_MODE
    PLOT_EXPERIMENTS SORT_BY SORT_EXPERIMENT SORT_METRIC SORT_ORDER SORT_SUFFIX
    SPLIT_BY_AREA START_DATE STATIONS_PER_PAGE WRITE_OVERVIEW WRITE_PERIOD_CSV
)
benchmark_record_settings
