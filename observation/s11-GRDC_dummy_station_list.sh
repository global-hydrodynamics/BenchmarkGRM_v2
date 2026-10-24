#!/usr/bin/env bash
# Build metadata only. Never modify the catalogue or convert discharge here.
# Reads no raw_day or dummy_raw discharge values; s00 and s12 use the selected list.
set -euo pipefail

# Optional: run only when a suitable s12 input station list is not already available.
# This catalogue is not downstream benchmark metadata; s12 writes processed/stations.csv.

# ------------------------------------------------------------
# 1. USER SETTINGS
# ------------------------------------------------------------
CATALOGUE_FILE="GRDC_MERIT_v400.xlsx"
SHEET_NAME="Sheet1"
HEADER_ROW=1
DATA_START_ROW=3
OBS_PRODUCT="GRDC_dummy"
OBSERVATION_ROOT="observation/sample_discharge"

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

STATION_LIST_FILE="Station_List.csv"
STRICT_VALIDATION=false          # true fails on missing/invalid required values
OVERWRITE=true                   # true replaces only CSV and companion JSON
PYTHON="python3"                 # Requires openpyxl for XLSX input

INPUT_FILE=""  # Empty derives below; or absolute/repo-relative path.
OUTPUT_FILE=""  # Empty derives below; or absolute/repo-relative path.

# ------------------------------------------------------------
# 2. DIRECTORY SETTINGS
# ------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
if [[ "$OBSERVATION_ROOT" != /* ]]; then OBSERVATION_ROOT="${REPO_DIR}/${OBSERVATION_ROOT}"; fi
if [[ -z "$INPUT_FILE" ]]; then INPUT_FILE="${OBSERVATION_ROOT}/${OBS_PRODUCT}/${CATALOGUE_FILE}"; fi
if [[ -z "$OUTPUT_FILE" ]]; then OUTPUT_FILE="${OBSERVATION_ROOT}/${OBS_PRODUCT}/${STATION_LIST_FILE}"; fi
if [[ "$INPUT_FILE" != /* ]]; then INPUT_FILE="${REPO_DIR}/${INPUT_FILE}"; fi
if [[ "$OUTPUT_FILE" != /* ]]; then OUTPUT_FILE="${REPO_DIR}/${OUTPUT_FILE}"; fi


# ------------------------------------------------------------
# 3. RUN STATION LIST BUILDER
# ------------------------------------------------------------
echo "Input: ${INPUT_FILE}; sheet: ${SHEET_NAME}; header: ${HEADER_ROW}; data start: ${DATA_START_ROW}"
echo "Primary coordinates/area: MERIT Hydro; originals: GRDC"
echo "Output: ${OUTPUT_FILE}; strict: ${STRICT_VALIDATION}; overwrite: ${OVERWRITE}; Python: ${PYTHON}"
"$PYTHON" "${SCRIPT_DIR}/scripts/build_station_list.py" \
    --input "$INPUT_FILE" --sheet-name "$SHEET_NAME" \
    --header-row "$HEADER_ROW" --data-start-row "$DATA_START_ROW" \
    --product "$OBS_PRODUCT" --output "$OUTPUT_FILE" \
    --col-id "$COL_ID" --col-lat "$COL_LAT" --col-lon "$COL_LON" \
    --col-area "$COL_AREA" --col-station-name "$COL_STATION_NAME" \
    --col-river-name "$COL_RIVER_NAME" --col-country "$COL_COUNTRY" \
    --col-lat-grdc "$COL_LAT_GRDC" --col-lon-grdc "$COL_LON_GRDC" --col-area-grdc "$COL_AREA_GRDC" \
    --strict-validation "$STRICT_VALIDATION" --overwrite "$OVERWRITE"
