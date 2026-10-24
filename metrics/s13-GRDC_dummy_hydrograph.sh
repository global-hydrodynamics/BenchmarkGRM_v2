#!/usr/bin/env bash
# Read saved s11 Metrics and s12 Improvement; never recalculate either.
set -euo pipefail

# 1. USER SETTINGS
DATASET="sample_cmf_v430"
OBS_PRODUCT="GRDC_dummy"
BASELINE="glb_15min_kine"
COMPARE="glb_15min_full glb_15min_nofld"
# Full evaluation dates must match the saved Metrics and IMI.
START_DATE="1990-01-01"
END_DATE="1990-12-31"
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
PDF_WORKERS=4
PAGES_PER_JOB=20
# Observation dataset parent; use observation/discharge for GRDC_2019.
OBSERVATION_ROOT="observation/sample_discharge"
STATIONS_PER_PAGE=6
SORT_BY="area"       # original, area, nse, kge, rmse, bias, missing, imi
SORT_METRIC="NS"     # Supported metric name when SORT_BY=imi
# Experiment whose saved values determine station order for nse/kge/rmse/bias.
# Example: glb_15min_full + SORT_BY="nse" sorts by the full experiment's NSE.
# For SORT_BY="imi", choose a COMPARE experiment: its improvement vs BASELINE
# for SORT_METRIC determines the order. BASELINE itself cannot be used for imi.
# original/area/missing do not use this setting to sort, but it must still name
# BASELINE or one of the experiments listed in COMPARE.
SORT_EXPERIMENT=""  # Empty: use BASELINE
SORT_ORDER="desc"
OVERWRITE=true
PYTHON="python3"

OBS_FILE=""  # Empty derives from the settings above; or absolute/repo-relative path.
OBS_STATIONS_FILE=""  # Empty derives from the settings above; or absolute/repo-relative path.
STATION_LIST=""  # Optional plot ID/order list; empty uses OBS_STATIONS_FILE (s12).
MODEL_ROOT=""  # Empty derives from the settings above; or absolute/repo-relative path.
METRICS_ROOT=""  # Empty derives from the settings above; or absolute/repo-relative path.
IMPROVEMENT_ROOT=""  # Empty derives from the settings above; or absolute/repo-relative path.
# 2. DIRECTORY SETTINGS
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
if [[ "$OBSERVATION_ROOT" != /* ]]; then OBSERVATION_ROOT="${REPO_DIR}/${OBSERVATION_ROOT}"; fi
if [[ -z "$OBS_FILE" ]]; then OBS_FILE="${OBSERVATION_ROOT}/${OBS_PRODUCT}/processed/discharge.nc"; fi
if [[ -z "$OBS_STATIONS_FILE" ]]; then OBS_STATIONS_FILE="${OBSERVATION_ROOT}/${OBS_PRODUCT}/processed/stations.csv"; fi
if [[ -z "$STATION_LIST" ]]; then STATION_LIST="$OBS_STATIONS_FILE"; fi
if [[ -z "$MODEL_ROOT" ]]; then MODEL_ROOT="matchup/${DATASET}"; fi
if [[ -z "$METRICS_ROOT" ]]; then METRICS_ROOT="metrics/${DATASET}"; fi
if [[ -z "$IMPROVEMENT_ROOT" ]]; then IMPROVEMENT_ROOT="${METRICS_ROOT}/comparison/${OBS_PRODUCT}_daily"; fi
IFS=$' \t' read -r -a COMPARISONS <<< "$COMPARE"
IFS=$' \t' read -r -a AREA_LIMITS <<< "$AREA_THRESHOLDS"
EXPERIMENTS=("$BASELINE" "${COMPARISONS[@]}")
MODEL_FILES=()
METRICS_FILES=()
IMPROVEMENT_FILES=()
COMPARE_TAG=""
for EXPERIMENT in "${EXPERIMENTS[@]}"; do
    MODEL_FILES+=("${MODEL_ROOT}/${EXPERIMENT}/${OBS_PRODUCT}_discharge.nc")
    METRICS_FILES+=("${METRICS_ROOT}/${EXPERIMENT}/${OBS_PRODUCT}_daily_metrics.csv")
done
for EXPERIMENT in "${COMPARISONS[@]}"; do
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
for EXPERIMENT in "${EXPERIMENTS[@]}"; do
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
echo "PDF splitting: ${SPLIT_BY_AREA}; area thresholds: ${AREA_THRESHOLDS}; max pages: ${MAX_PAGES_PER_PDF}; workers/jobs: ${PDF_WORKERS}/${PAGES_PER_JOB}"
echo "Layout: ${STATIONS_PER_PAGE}; sort: ${SORT_SUFFIX}; PDF: ${OUTPUT_FILE}; overwrite: ${OVERWRITE}"
"$PYTHON" "${SCRIPT_DIR}/scripts/plot_hydrograph_pdf.py" \
    --obs-file "$OBS_FILE" --obs-stations-file "$OBS_STATIONS_FILE" --station-list "$STATION_LIST" \
    --baseline "$BASELINE" --compare "${COMPARISONS[@]}" \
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
