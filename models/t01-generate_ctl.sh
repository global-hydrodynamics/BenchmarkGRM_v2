#!/usr/bin/env bash
# Generate daily CaMa-Flood surface-output GrADS descriptors.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${REPO_DIR}/settings/load.sh"
benchmark_load_settings "test_cmf-GRDC" "models-ctl"

# ------------------------------------------------------------
# 1. LOCAL OVERRIDES (common/profile < local < BENCHMARK_* invocation)
# ------------------------------------------------------------
# This optional utility prepares GrADS binary input, separate from the standard
# precomputed NetCDF benchmark dataset.
MODEL_FORMAT="grads"
DATASET="test_cmf_v430_bin"

VARIABLES=("outflw" "sfcelv")
# Inclusive raw binary record labels; no cama-end offset here.
OUTPUT_INTERVAL="1dy"
# Simulation storage settings, not inferred from the map.
ENDIAN="little"                  # little / big
YREV=true                       # true / false
UNDEF="1.e20"
# %VAR% expands to the variable; native %y4 is retained.
BINARY_TEMPLATE="%VAR%%y4.bin"
VALIDATE_BINARY=false

# ------------------------------------------------------------

# Examples: EVAL_START_DATE="2000-01-01"; RUN_EXPERIMENTS=("glb_15min_full")

# 2. DIRECTORY SETTINGS
benchmark_finalize_settings
DATASET_DIR="$MODEL_DATASET_DIR"
START_DATE="$MODEL_RECORD_START_DATE"
END_DATE="$MODEL_RECORD_END_DATE"

# 3. RUN / EXECUTION
# ------------------------------------------------------------
echo "Dataset     : $DATASET_DIR"
echo "Map         : $MODEL_MAP_DIR"
echo "Experiments : ${RUN_EXPERIMENTS[*]}"
echo "Variables   : ${VARIABLES[*]}"
echo "Raw labels  : $START_DATE through $END_DATE ($OUTPUT_INTERVAL)"
echo "Layout      : float32, $ENDIAN endian, YREV=$YREV, UNDEF=$UNDEF"
echo "Template    : $BINARY_TEMPLATE"
echo "Validation  : $VALIDATE_BINARY; overwrite=$OVERWRITE"
# Keep this array nonempty for Bash 3.2 with nounset.
ARGS=(--model-map-dir "$MODEL_MAP_DIR" --dataset-dir "$DATASET_DIR")
case "$VALIDATE_BINARY" in
    true) ARGS+=(--validate-binary) ;;
    false) ;;
    *) echo "ERROR: VALIDATE_BINARY must be true or false" >&2; exit 1 ;;
esac
case "$OVERWRITE" in
    true) ARGS+=(--overwrite) ;;
    false) ;;
    *) echo "ERROR: OVERWRITE must be true or false" >&2; exit 1 ;;
esac
"$PYTHON" "${SCRIPT_DIR}/scripts/generate_ctl.py" "${ARGS[@]}" \
    --experiments "${RUN_EXPERIMENTS[@]}" --variables "${VARIABLES[@]}" \
    --start-date "$START_DATE" --end-date "$END_DATE" \
    --interval "$OUTPUT_INTERVAL" --endian "$ENDIAN" --yrev "$YREV" \
    --undef="$UNDEF" --binary-template "$BINARY_TEMPLATE"
echo "CTL generation completed."

settings_stage_names=(
    BINARY_TEMPLATE DATASET_DIR ENDIAN END_DATE OUTPUT_INTERVAL START_DATE UNDEF
    VALIDATE_BINARY VARIABLES YREV
)
benchmark_record_settings
