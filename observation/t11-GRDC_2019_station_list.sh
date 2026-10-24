#!/usr/bin/env bash
# Build metadata only. Never modify the catalogue or convert discharge here.
set -euo pipefail

# Optional: run only when a suitable s12 input station list is not already available.
# This catalogue is not downstream benchmark metadata; s12 writes processed/stations.csv.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${REPO_DIR}/settings/load.sh"
benchmark_load_settings "test_cmf-GRDC" "observation-station-list"

# ------------------------------------------------------------
# 1. LOCAL OVERRIDES (common/profile < local < BENCHMARK_* invocation)
# ------------------------------------------------------------
SHEET_NAME="Sheet1"
HEADER_ROW=1
DATA_START_ROW=3

# Required standardized fields: 1-based source columns.
COL_ID=1
COL_LAT=2
COL_LON=3
COL_AREA=4
COL_STATION_NAME=8

# Optional fields: use 0 or "" if unavailable.
COL_RIVER_NAME=7
COL_COUNTRY=9
COL_LAT_GRDC=10
COL_LON_GRDC=11
COL_AREA_GRDC=12

STRICT_VALIDATION=false          # true fails on missing/invalid required values
OVERWRITE=true                   # true replaces only CSV and companion JSON

# ------------------------------------------------------------

# Examples: EVAL_START_DATE="2000-01-01"; RUN_EXPERIMENTS=("glb_15min_full")

# 2. DIRECTORY SETTINGS
benchmark_finalize_settings
INPUT_FILE="$OBS_CATALOGUE_FILE"
OUTPUT_FILE="${OUTPUT_FILE:-$OBS_STATION_LIST_OUTPUT}"
PRODUCT="$OBS_PRODUCT"

# ------------------------------------------------------------

# ------------------------------------------------------------
# 3. RUN STATION LIST BUILDER
# ------------------------------------------------------------
echo "Input: ${INPUT_FILE}; sheet: ${SHEET_NAME}; header: ${HEADER_ROW}; data start: ${DATA_START_ROW}"
echo "Primary coordinates/area: MERIT Hydro; originals: GRDC"
echo "Output: ${OUTPUT_FILE}; strict: ${STRICT_VALIDATION}; overwrite: ${OVERWRITE}; Python: ${PYTHON}"
"$PYTHON" "${SCRIPT_DIR}/scripts/build_station_list.py" \
    --input "$INPUT_FILE" --sheet-name "$SHEET_NAME" \
    --header-row "$HEADER_ROW" --data-start-row "$DATA_START_ROW" \
    --product "$PRODUCT" --output "$OUTPUT_FILE" \
    --col-id "$COL_ID" --col-lat "$COL_LAT" --col-lon "$COL_LON" \
    --col-area "$COL_AREA" --col-station-name "$COL_STATION_NAME" \
    --col-river-name "$COL_RIVER_NAME" --col-country "$COL_COUNTRY" \
    --col-lat-grdc "$COL_LAT_GRDC" --col-lon-grdc "$COL_LON_GRDC" --col-area-grdc "$COL_AREA_GRDC" \
    --strict-validation "$STRICT_VALIDATION" --overwrite "$OVERWRITE"

settings_stage_names=(
    COL_AREA COL_AREA_GRDC COL_COUNTRY COL_ID COL_LAT COL_LAT_SHEDS COL_LON
    COL_LON_SHEDS COL_RIVER_NAME COL_STATION_NAME DATA_START_ROW HEADER_ROW INPUT_FILE
    OUTPUT_FILE OVERWRITE PRODUCT SHEET_NAME STRICT_VALIDATION
)
benchmark_record_settings
