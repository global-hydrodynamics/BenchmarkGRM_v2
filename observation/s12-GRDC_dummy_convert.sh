#!/usr/bin/env bash
# Convert only s00-generated artificial GRDC-format data; never original flows.
set -euo pipefail

# Supply any suitable existing station list; running s11 is optional.
# This input catalogue selects observations. Downstream metadata are the s12
# outputs processed/stations.csv and processed/discharge.nc.

# ------------------------------------------------------------
# 1. USER SETTINGS
# ------------------------------------------------------------
OBS_PRODUCT="GRDC_dummy"
OBSERVATION_ROOT="observation/sample_discharge"
RAW_SUBDIR="dummy_raw"
STATION_LIST_FILE="stations_selected.csv"
PRODUCT_VERSION="dummy"
ENGINE="h5netcdf"
OVERWRITE=true
PYTHON="python3"

INP_DIR=""  # Empty derives below; or absolute/repo-relative path.
OUT_DIR=""  # Empty derives below; or absolute/repo-relative path.
STATION_LIST=""  # Empty derives below; or absolute/repo-relative path.

# ------------------------------------------------------------
# 2. DIRECTORY SETTINGS
# ------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
if [[ "$OBSERVATION_ROOT" != /* ]]; then OBSERVATION_ROOT="${REPO_DIR}/${OBSERVATION_ROOT}"; fi
if [[ -z "$INP_DIR" ]]; then INP_DIR="${OBSERVATION_ROOT}/${OBS_PRODUCT}/${RAW_SUBDIR}"; fi
if [[ -z "$OUT_DIR" ]]; then OUT_DIR="${OBSERVATION_ROOT}/${OBS_PRODUCT}/processed"; fi
if [[ -z "$STATION_LIST" ]]; then STATION_LIST="${OBSERVATION_ROOT}/${OBS_PRODUCT}/${STATION_LIST_FILE}"; fi
if [[ "$INP_DIR" != /* ]]; then INP_DIR="${REPO_DIR}/${INP_DIR}"; fi
if [[ "$OUT_DIR" != /* ]]; then OUT_DIR="${REPO_DIR}/${OUT_DIR}"; fi
if [[ "$STATION_LIST" != /* ]]; then STATION_LIST="${REPO_DIR}/${STATION_LIST}"; fi
cd "$SCRIPT_DIR"
if [[ ! -d "$INP_DIR" || ! -f "$STATION_LIST" ]]; then
    echo "ERROR: Provide the raw directory and requested station selection CSV." >&2
    exit 1
fi

# ------------------------------------------------------------
# 3. RUN CONVERSION
# ------------------------------------------------------------
echo "Observation product: ${OBS_PRODUCT}; artificial test discharge (not scientific evaluation)"
echo "Input: ${INP_DIR}"
echo "Requested stations: ${STATION_LIST}"
echo "Output: ${OUT_DIR}; overwrite: ${OVERWRITE}"
echo "Python: ${PYTHON}; engine: ${ENGINE}; product version: ${PRODUCT_VERSION}"
"$PYTHON" -m scripts.convert_dummy \
    --input "$INP_DIR" \
    --output "$OUT_DIR" \
    --station-list "$STATION_LIST" \
    --product-version "$PRODUCT_VERSION" \
    --engine "$ENGINE" \
    --overwrite "$OVERWRITE"
echo 'Conversion finished successfully.'
