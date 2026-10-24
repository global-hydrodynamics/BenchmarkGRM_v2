#!/usr/bin/env bash
set -euo pipefail

# 1. USER SETTINGS
OBS_PRODUCT="GRDC_dummy"
OBSERVATION_ROOT="observation/sample_discharge"
START_YEAR=1990
END_YEAR=1990
MAP_PROJECTION="robinson"  # or platecarree; Cartopy caches Natural Earth backgrounds
MAP_CENTRAL_LONGITUDE=0
MARKER_SIZE=18
MARKER_EDGE_WIDTH=0.25
LAYOUT_COLUMNS=2  # 1, 2 (2x2), or 4
PANEL_GAP=-0.5  # Inches; negative values are clamped to compact non-overlapping spacing
ANNOTATE=false
OVERWRITE=true
PYTHON="python3"

INPUT_DIR=""  # Empty derives below; or absolute/repo-relative path.
OUTPUT_PNG=""  # Empty derives below; or absolute/repo-relative path.

# 2. DIRECTORY SETTINGS
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
if [[ "$OBSERVATION_ROOT" != /* ]]; then OBSERVATION_ROOT="${REPO_DIR}/${OBSERVATION_ROOT}"; fi
if [[ -z "$INPUT_DIR" ]]; then INPUT_DIR="${OBSERVATION_ROOT}/${OBS_PRODUCT}/processed"; fi
if [[ -z "$OUTPUT_PNG" ]]; then OUTPUT_PNG="${OBSERVATION_ROOT}/${OBS_PRODUCT}/figures/grdc_station_maps_${START_YEAR}_${END_YEAR}.png"; fi
if [[ "$INPUT_DIR" != /* ]]; then INPUT_DIR="${REPO_DIR}/${INPUT_DIR}"; fi
if [[ "$OUTPUT_PNG" != /* ]]; then OUTPUT_PNG="${REPO_DIR}/${OUTPUT_PNG}"; fi

ARGS=(--input "$INPUT_DIR" --output "$OUTPUT_PNG" --start-year "$START_YEAR" --end-year "$END_YEAR")
case "$ANNOTATE" in
    true) ARGS+=(--annotate) ;;
    false) ;;
    *) echo "ERROR: ANNOTATE must be true or false" >&2; exit 1 ;;
esac

# 3. RUN / EXECUTION
if [[ ! -f "$INPUT_DIR/discharge.nc" || ! -f "$INPUT_DIR/stations.csv" ]]; then
    echo "ERROR: Expected discharge.nc and stations.csv in $INPUT_DIR" >&2
    exit 1
fi
printf 'GRDC observation map\n  Input: %s\n  Output: %s\n  Period: %s-%s\n' "$INPUT_DIR" "$OUTPUT_PNG" "$START_YEAR" "$END_YEAR"
printf '  Projection: %s (central longitude %s)\n  Columns: %s; gap: %s inches\n' "$MAP_PROJECTION" "$MAP_CENTRAL_LONGITUDE" "$LAYOUT_COLUMNS" "$PANEL_GAP"
"$PYTHON" "${SCRIPT_DIR}/scripts/show_map_grdc.py" "${ARGS[@]}" \
    --map-projection "$MAP_PROJECTION" --map-central-longitude "$MAP_CENTRAL_LONGITUDE" \
    --marker-size "$MARKER_SIZE" --marker-edge-width "$MARKER_EDGE_WIDTH" \
    --layout-columns "$LAYOUT_COLUMNS" --panel-gap "$PANEL_GAP" --overwrite "$OVERWRITE"
