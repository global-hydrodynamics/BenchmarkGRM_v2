#!/usr/bin/env bash
# Native CaMa subdivision plus small independent basins; no tributary merging.
set -euo pipefail

# 1. USER SETTINGS
VIS_MAP="cama_glb_15min"
VIS_MAP_DIR=""  # Empty uses map/visualization/<VIS_MAP>; absolute paths are supported
SUBBASIN_FILE="subbasin.bin"  # Filename directly under VIS_MAP_DIR
SPLIT_THRESHOLD_KM2=10000
INDEPENDENT_MIN_UPAREA_KM2=2000
OVERWRITE=true
PYTHON="python3"

usage() {
    cat <<EOF
Usage: bash map/s11-subbasin_map.sh [options]
  --vis-map NAME                         default ${VIS_MAP}
  --vis-map-dir PATH                     explicit map directory
  --subbasin-file NAME               default ${SUBBASIN_FILE}
  --split-threshold-km2 N            default ${SPLIT_THRESHOLD_KM2}
  --independent-min-uparea-km2 N      default ${INDEPENDENT_MIN_UPAREA_KM2}
  --overwrite true|false             default ${OVERWRITE}
  --python EXE                       default ${PYTHON}
EOF
}
while [[ $# -gt 0 ]]; do
    case "$1" in -h|--help) usage; exit 0 ;; esac
    if [[ $# -lt 2 ]]; then echo "ERROR: option requires a value: $1" >&2; exit 2; fi
    case "$1" in
        --vis-map|--map) VIS_MAP="$2" ;;
        --vis-map-dir|--map-dir) VIS_MAP_DIR="$2" ;;
        --subbasin-file) SUBBASIN_FILE="$2" ;;
        --split-threshold-km2) SPLIT_THRESHOLD_KM2="$2" ;;
        --independent-min-uparea-km2) INDEPENDENT_MIN_UPAREA_KM2="$2" ;;
        --overwrite) OVERWRITE="$2" ;;
        --python) PYTHON="$2" ;;
        *) echo "ERROR: unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
    shift 2
done

# 2. DIRECTORY SETTINGS
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
if [[ ! "$VIS_MAP" =~ ^[A-Za-z0-9][A-Za-z0-9_-]*$ ]]; then echo "ERROR: invalid map name" >&2; exit 1; fi
if [[ -z "$VIS_MAP_DIR" ]]; then VIS_MAP_DIR="${SCRIPT_DIR}/visualization/${VIS_MAP}"; fi
if [[ "$VIS_MAP_DIR" != /* ]]; then VIS_MAP_DIR="${REPO_DIR}/${VIS_MAP_DIR}"; fi
if [[ -z "$SUBBASIN_FILE" || "$SUBBASIN_FILE" == */* || "$SUBBASIN_FILE" != *.bin ]]; then
    echo "ERROR: --subbasin-file must be a .bin filename, without directories" >&2; exit 1
fi
SUBBASIN_PATH="${VIS_MAP_DIR}/${SUBBASIN_FILE}"
FIGURE_DIR="${VIS_MAP_DIR}/figure"
for INPUT in params.txt nextxy.bin nextxy.ctl uparea.bin uparea.ctl; do
    if [[ ! -f "${VIS_MAP_DIR}/${INPUT}" ]]; then echo "ERROR: missing map input: ${VIS_MAP_DIR}/${INPUT}" >&2; exit 1; fi
done

# 3. RUN CALCULATION AND MAPS
# Optional preparation: distributed sample maps already include a validated mask.
# Calculation and both final figures finish in staging before publishing owned files.
echo "Map: ${VIS_MAP}; directory: ${VIS_MAP_DIR}"
echo "Split threshold: ${SPLIT_THRESHOLD_KM2} km²; independent minimum: ${INDEPENDENT_MIN_UPAREA_KM2} km²"
echo "Mask: ${SUBBASIN_PATH}; figures: ${FIGURE_DIR}"
echo "Overwrite: ${OVERWRITE}; Python: ${PYTHON}"
"$PYTHON" "${SCRIPT_DIR}/scripts/calc_subbasin.py" --vis-map-dir "$VIS_MAP_DIR" \
    --subbasin-file "$SUBBASIN_PATH" --figure-dir "$FIGURE_DIR" \
    --split-threshold-km2 "$SPLIT_THRESHOLD_KM2" \
    --independent-min-uparea-km2 "$INDEPENDENT_MIN_UPAREA_KM2" \
    --overwrite "$OVERWRITE" --plot
