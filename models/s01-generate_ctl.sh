#!/usr/bin/env bash
# Generate daily CaMa-Flood surface-output GrADS descriptors.
set -euo pipefail

# ------------------------------------------------------------
# 1. USER SETTINGS
# ------------------------------------------------------------
# Dataset directory: relative to models/, or an absolute path.
DATASET="sample_cmf_v430_bin"
# Experiment and variable lists.
EXPERIMENTS=("glb_15min_full" "glb_15min_kine" "glb_15min_nofld")
VARIABLES=("outflw" "sfcelv")
# CaMa-Flood grid identity and independent repository-relative/absolute path.
MODEL_MAP="glb_15min"
MODEL_MAP_DIR=""  # Empty derives map/cama-flood/<MODEL_MAP>.
# Inclusive raw binary record labels; no cama-end offset here.
START_DATE="1990-01-01"
END_DATE="1990-12-31"
OUTPUT_INTERVAL="1dy"
# Simulation storage settings, not inferred from the map.
ENDIAN="little"                  # little / big
YREV=true                       # true / false
UNDEF="1.e20"
# %VAR% expands to the variable; native %y4 is retained.
BINARY_TEMPLATE="%VAR%%y4.bin"
VALIDATE_BINARY=false
OVERWRITE=true
PYTHON="python3"

# ------------------------------------------------------------
# 2. DIRECTORY SETTINGS
# ------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
DATASET_DIR="$DATASET"
if [[ "$DATASET_DIR" != /* ]]; then
    DATASET_DIR="${SCRIPT_DIR}/${DATASET}"
fi
if [[ -z "$MODEL_MAP_DIR" ]]; then MODEL_MAP_DIR="map/cama-flood/${MODEL_MAP}"; fi
if [[ "$MODEL_MAP_DIR" != /* ]]; then MODEL_MAP_DIR="${REPO_ROOT}/${MODEL_MAP_DIR}"; fi

# ------------------------------------------------------------
# 3. RUN / EXECUTION
# ------------------------------------------------------------
echo "Dataset     : $DATASET_DIR"
echo "Map         : $MODEL_MAP_DIR"
echo "Experiments : ${EXPERIMENTS[*]}"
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
    --experiments "${EXPERIMENTS[@]}" --variables "${VARIABLES[@]}" \
    --start-date "$START_DATE" --end-date "$END_DATE" \
    --interval "$OUTPUT_INTERVAL" --endian "$ENDIAN" --yrev "$YREV" \
    --undef="$UNDEF" --binary-template "$BINARY_TEMPLATE"
echo "CTL generation completed."
