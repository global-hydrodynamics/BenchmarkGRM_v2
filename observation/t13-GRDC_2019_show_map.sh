#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
source "${REPO_DIR}/settings/load.sh"
benchmark_load_settings "test_cmf-GRDC" "observation-map"

# 1. LOCAL OVERRIDES (common/profile < local < BENCHMARK_* invocation)
START_YEAR=1970
END_YEAR=2020
MAP_PROJECTION="robinson"  # or platecarree; Cartopy caches Natural Earth backgrounds
MAP_CENTRAL_LONGITUDE=0
MARKER_SIZE=18
MARKER_EDGE_WIDTH=0.25
LAYOUT_COLUMNS=2  # 1, 2 (2x2), or 4
PANEL_GAP=-0.5  # Inches; negative values are clamped to compact non-overlapping spacing
ANNOTATE=false

# Examples: EVAL_START_DATE="2000-01-01"; RUN_EXPERIMENTS=("glb_15min_full")

# 2. DIRECTORY SETTINGS
benchmark_finalize_settings
INPUT_DIR="$OBS_INPUT_DIR"
OUTPUT_PNG="${OUTPUT_FILE:-${OBS_FIGURES_DIR}/grdc_station_maps_${START_YEAR}_${END_YEAR}.png}"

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

settings_stage_names=(
    ANNOTATE END_YEAR INPUT_DIR LAYOUT_COLUMNS MAP_CENTRAL_LONGITUDE MAP_PROJECTION
    MARKER_EDGE_WIDTH MARKER_SIZE OUTPUT_PNG PANEL_GAP START_YEAR
)
benchmark_record_settings
