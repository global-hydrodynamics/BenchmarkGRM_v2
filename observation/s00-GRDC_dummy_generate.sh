#!/usr/bin/env bash
# Original raw_day is read-only. Generated data remain GRDC-derived/restricted.
set -euo pipefail

# 1. USER SETTINGS
OBS_PRODUCT="GRDC_dummy"
OBSERVATION_ROOT="observation/sample_discharge"
STATION_LIST_FILE="stations_selected.csv"
SEED=1990
NOISE=0.15                    # Coefficient of variation; one factor per 10-day block.
MIN_VALID_FRACTION=0.80        # Source-year eligibility on the 365-day month/day axis.
OVERWRITE=true
PYTHON="python3"
INPUT_DIR=""                 # Empty: <product>/raw_day; never modified.
OUTPUT_DIR=""                # Empty: <product>/dummy_raw.
STATION_LIST=""

# 2. DIRECTORY SETTINGS
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
if [[ "$OBSERVATION_ROOT" != /* ]]; then OBSERVATION_ROOT="${REPO_DIR}/${OBSERVATION_ROOT}"; fi
if [[ -z "$INPUT_DIR" ]]; then INPUT_DIR="${OBSERVATION_ROOT}/${OBS_PRODUCT}/raw_day"; fi
if [[ -z "$OUTPUT_DIR" ]]; then OUTPUT_DIR="${OBSERVATION_ROOT}/${OBS_PRODUCT}/dummy_raw"; fi
if [[ -z "$STATION_LIST" ]]; then STATION_LIST="${OBSERVATION_ROOT}/${OBS_PRODUCT}/${STATION_LIST_FILE}"; fi
if [[ "$INPUT_DIR" != /* ]]; then INPUT_DIR="${REPO_DIR}/${INPUT_DIR}"; fi
if [[ "$OUTPUT_DIR" != /* ]]; then OUTPUT_DIR="${REPO_DIR}/${OUTPUT_DIR}"; fi
if [[ "$STATION_LIST" != /* ]]; then STATION_LIST="${REPO_DIR}/${STATION_LIST}"; fi

# 3. GENERATE ARTIFICIAL DATA
echo 'Artificial test discharge derived from GRDC observations; not suitable for scientific evaluation.'
cd "$SCRIPT_DIR"
"$PYTHON" -m scripts.generate_grdc_dummy --input-dir "$INPUT_DIR" --output-dir "$OUTPUT_DIR" \
    --station-list "$STATION_LIST" --seed "$SEED" --noise "$NOISE" \
    --min-valid-fraction "$MIN_VALID_FRACTION" --overwrite "$OVERWRITE"
