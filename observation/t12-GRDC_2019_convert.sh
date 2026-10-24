#!/usr/bin/env bash
# Production GRDC observation conversion; preserve original observation dates.
set -euo pipefail

# Supply any suitable existing station list; running s11 is optional.
# This input catalogue selects observations. Downstream metadata are the s12
# outputs processed/stations.csv and processed/discharge.nc.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${REPO_DIR}/settings/load.sh"
benchmark_load_settings "test_cmf-GRDC" "observation-convert"

# ------------------------------------------------------------
# 1. LOCAL OVERRIDES (common/profile < local < BENCHMARK_* invocation)
# ------------------------------------------------------------
ENGINE="h5netcdf"

# ------------------------------------------------------------

# Examples: EVAL_START_DATE="2000-01-01"; RUN_EXPERIMENTS=("glb_15min_full")

# 2. DIRECTORY SETTINGS
benchmark_finalize_settings
INP_DIR="$OBS_RAW_DIR"
OUT_DIR="${OUTPUT_DIR:-$OBS_INPUT_DIR}"

# ------------------------------------------------------------
cd "$SCRIPT_DIR"
if [[ ! -d "$INP_DIR" || ! -f "$STATION_LIST" ]]; then
    echo "ERROR: Provide the raw directory and requested station selection CSV." >&2
    exit 1
fi

# ------------------------------------------------------------
# 3. RUN CONVERSION
# ------------------------------------------------------------
echo "Observation product: ${OBS_PRODUCT}; real GRDC observations"
echo "Input: ${INP_DIR}"
echo "Requested stations: ${STATION_LIST}"
echo "Output: ${OUT_DIR}; overwrite: ${OVERWRITE}"
echo "Python: ${PYTHON}; engine: ${ENGINE}; product version: ${PRODUCT_VERSION}"
"$PYTHON" -m scripts.convert \
    --input "$INP_DIR" \
    --output "$OUT_DIR" \
    --station-list "$STATION_LIST" \
    --product-version "$PRODUCT_VERSION" \
    --engine "$ENGINE" \
    --overwrite "$OVERWRITE"
echo 'Conversion finished successfully.'

settings_stage_names=(
    ENGINE INP_DIR OUT_DIR
)
benchmark_record_settings
