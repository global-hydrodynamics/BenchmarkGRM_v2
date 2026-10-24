# CaMa-Flood sub-basin generation and maps

See [MANUAL.md](../MANUAL.md#section-3) for the preparation tutorial. This
reference documents map roles, required files and optional sub-basin generation.

## Model maps and visualization maps

`MODEL_MAP="glb_15min"` / `MODEL_MAP_DIR="map/cama-flood/glb_15min"` identify the
simulation grid and allocation resources. `VIS_MAP="cama_glb_15min"` /
`VIS_MAP_DIR="map/visualization/cama_glb_15min"` identify an independent benchmark
background. The initial copies have identical geometry, but grid indices must
never be exchanged. Metrics/Analysis plot station longitude/latitude on the
visualization background; they do not regrid model results. Observation maps
use Cartopy/Natural Earth and require neither map dataset.

All shell entrypoints stay directly under `map/`; implementations stay under
`map/scripts/`. No separate production wrapper is needed for the independent
preparation utility.

For Matchup, a model map must supply consistent `params.txt`, `mapdim.txt` and
`GRDC_alloc.txt`, including every station intended for extraction. The supplied
`glb_15min` resources can be reused only when they match the actual simulation
grid and cover the requested stations. A different resolution or river network
requires the corresponding map and gauge allocation. Matchup currently accepts
regular global longitude/latitude grids spanning −180–180° and −90–90°;
regional and unstructured extraction grids and automatic regridding are not supported.

AllocRiverGauge can prepare GRDC allocations for CaMa-Flood; consult its
[manual](../legacy/AllocRiverGauge/doc/Manual.md) and the
[Matchup allocation contract](../matchup/README.md#preparing-custom-gauge-allocations).
Place the checked table in the model-map directory or set `ALLOCATION_TABLE`.
Confirm column meanings, grid indices and station identity before use; newly
generated upstream tables are not automatically compatible with Matchup.

## Configuration

`s11-subbasin_map.sh` is an independent map utility. Its USER SETTINGS and CLI
options remain self-contained; it does not load a dataset-specific production
profile. Thresholds and segmentation are unchanged; paths now select visualization maps. Other
production workflows configure the two map identities and paths independently through
[settings/README.md](../settings/README.md).


`map/s11-subbasin_map.sh` calculates Fortran-compatible primary sub-basins,
adds small independent terminal drainage systems, and draws two global PNGs.
The calculation and plotter adapt the owner-supplied
`CaMa_simple_subbasin_10000_2000.zip`. The unchanged scientific reference is
`legacy/cama/get_subbasin.F90`; its provenance and checksum are recorded alongside it.
No tributary merging, station assignment, Metrics/IMI aggregation or changes to
model/observation processing are included.

## Run

Dependencies: Python 3, NumPy and Matplotlib. Fortran is only needed for the
optional compiled-reference test, not for this workflow.

```bash
bash map/s11-subbasin_map.sh --help
# Optional regeneration of the distributed reference (explicit overwrite):
bash map/s11-subbasin_map.sh --vis-map cama_glb_15min --split-threshold-km2 10000 \
  --independent-min-uparea-km2 2000 --overwrite true --python python3
bash map/s11-subbasin_map.sh --subbasin-file custom_subbasin.bin --overwrite true
```

The wrapper can be invoked by its absolute path from any working directory.
`--vis-map NAME` selects `map/visualization/NAME`. `--vis-map-dir PATH` overrides that location;
relative explicit paths resolve from the repository root. Absolute paths and
paths containing spaces are supported. Settings at the top of the wrapper are:

```bash
VIS_MAP="cama_glb_15min"
VIS_MAP_DIR=""
SUBBASIN_FILE="subbasin.bin"
SPLIT_THRESHOLD_KM2=10000
INDEPENDENT_MIN_UPAREA_KM2=2000
OVERWRITE=true
PYTHON="python3"
```

Require finite, float32-representable thresholds with
`0 < independent_min <= split`. `SUBBASIN_FILE` (or `--subbasin-file NAME`)
must be a `.bin` filename directly inside the selected map directory and must not
overwrite a map input. The calculator accepts `--vis-map-dir`, `--subbasin-file`
(basename or absolute path), `--figure-dir`, thresholds, `--overwrite` and `--plot`.
Figures go in `figure/` under the map directory. To redraw without recalculating:

```bash
python3 map/scripts/plot_subbasin.py --vis-map-dir map/visualization/cama_glb_15min \
  --subbasin-file custom_subbasin.bin --overwrite true
```

The plotter also accepts `--figure-dir` and `--dpi`. Its overwrite default is false.

## Input layout and algorithm

The selected map must contain `params.txt`, `nextxy.bin`, `nextxy.ctl`,
`uparea.bin` and `uparea.ctl`. Inputs are read without modification. Supported
CTLs describe native static, little-endian, `yrev` grids; their dimensions,
cell centers, resolution, data types and binary lengths must agree with params.
Unsupported layouts fail explicitly. `nextxy.bin` contains two int32 planes,
first X then Y, with Fortran one-based coordinates. `uparea.bin` is float32 m².
Raw rows run north to south: **do not flip them**. CTL YDEF starts at the
southern cell center and `yrev` describes the north-first binary storage.

1. Convert positive upstream areas to km² by float32 multiplication by
   float32(1e-6), matching the original Fortran REAL arithmetic.
2. Cut current → downstream **only when both** `Acurrent > split` and
   `Adownstream > Acurrent + split`. Ordinary confluences are not automatically cut.
3. A terminal with paired nextxy markers -9 or -10 seeds a primary basin when
   its area is **>= split**. Assign primary IDs by north-first row order,
   X changing fastest. All upstream cells inherit the nearest downstream
   outlet ID, including cells smaller than the threshold.
4. Add only previously unassigned independent terminal systems with terminal
   area **>= independent_min and < split**. Append their IDs in the same scan
   order, preserving every primary ID. Do not subdivide or merge these systems.

ID 0 denotes unassigned cells. Land is finite positive upstream area; other
cells are ocean/no-data. Invalid links, terminal marker pairs, self-links,
ocean targets and cycles in the original network fail before publication.
The output area is the **full accumulated upstream area at the sub-basin
outlet**, not the incremental area enclosed by that segment.

## Outputs

The default layout is:

```text
map/visualization/cama_glb_15min/
  subbasin.bin
  subbasin.ctl
  subbasin.json
  figure/
    subbasin_outlet_area.png
    subbasin_ids.png
```

The mask is little-endian int32 with north-first rows and ID 0 unassigned.
The CTL describes that mask using integer descriptors. The JSON sidecar stores
settings, input/mask hashes, counts and outlet areas indexed by ID (`null` at
index 0); plotting expands this small area table in memory, so no extra area
raster or outlet CSV is needed. Primary IDs precede small-independent IDs; the
primary count in JSON marks the boundary. Changing the mask filename also changes
its `.ctl`/`.json` names consistently.

Only two final figures are generated: logarithmic outlet area and deterministic
ID hues with size prominence. Gray denotes unassigned land and white denotes
ocean/no-data. Color classes/HSV constants remain editable in `plot_subbasin.py`.
The ID legend illustrates size prominence, not a one-color-per-basin lookup.

Calculation and rendering finish in temporary staging before publishing these
owned files. A shared workflow lock protects wrapper reruns. Overwrite false
refuses any existing target; overwrite true replaces the selected mask/sidecars
and the fixed pair of figures, preserving other files. Different mask names can
coexist, but their figures share the same two filenames. Ordinary publication
failures roll back replaced files; interruption or failed recovery can leave a
lock/backup requiring inspection. File publication is not one atomic transaction.

Compatibility: the previous `--output-dir` interface and permanent nested result
directories are removed. Stage-1 rasters, area rasters and outlet CSVs are no longer
written. Existing nested outputs are left untouched; remove obsolete products
manually if desired. Temporary staging directories are cleaned after normal runs.

## Git policy and distributed data

Both sample maps use exact-file allowlists in `.gitignore`; new files, figures,
backups and other map datasets remain ignored. The former `map/glb_15min/`
directory is not present in the current checkout; migration provenance is
recorded in `docs/map_migration_inventory.json`. No symlinks are used.

- `map/cama-flood/glb_15min/`: `params.txt`, `mapdim.txt`, `GRDC_alloc.txt`,
  `GRanD_river.txt`, `GRanD_small.txt`, `nextxy.bin`, `nextxy.ctl`, `uparea.bin`, `uparea.ctl`.
- `map/visualization/cama_glb_15min/`: `params.txt`, `nextxy.bin`, `nextxy.ctl`,
  `uparea.bin`, `uparea.ctl`, `subbasin.bin`, `subbasin.ctl`, `subbasin.json`.

GRanD tables retain the original auxiliary CaMa-Flood allocations; current
discharge extraction does not read them.

The existing validated mask is distributed; benchmark users can plot immediately.
Regeneration is optional and explicit. The current wrapper defaults to
`OVERWRITE=true`; running it replaces the selected mask/sidecars and the final
figures. Inspect USER SETTINGS before invoking it. Use `--overwrite false` to
refuse replacement and preserve existing outputs. Model-map directories in this repository are rejected as preparation or
benchmark-background inputs. The five input hashes and mask hash in the JSON are
validated before plotting; an incomplete map causes an error without fallback.
The binary/CTL/JSON formats and segmentation rules are unchanged.

The migration inventory in `docs/map_migration_inventory.json` records original
sizes, SHA-256 digests, prior tracking status and exact copy destinations. Only
existing approved sample files are distributed in the model-map and
visualization-map directories listed above. References to the original source
directory in the inventory describe the migration, not a current input path.

## Validation and limits

For the supplied glb_15min map (1440 × 720), split 10000 / independent 2000:
**6352 primary + 3086 small independent = 9438 sub-basins**;
220648 of 252383 land cells are assigned and 31735 remain unassigned.
Primary IDs exactly match a compiled, unmodified original Fortran run after
normalizing its nonpositive labels to 0. Primary and final IDs also exactly
match the supplied ZIP's reference rasters. These comparisons were performed
during the initial implementation, before the layout refactor. The calculation
rules are unchanged; the flat mask and both figures match the previous outputs
byte-for-byte on glb_15min.

The original Fortran accesses negative terminal indices and also uses negative
small-basin labels as array indices. Its bounds-checked build fails at the
terminal area lookup. This source is archived unchanged. A second comparison
uses the original primary statements with a positive-index guard, omitting the
unrelated basin-size/color routines; that driver passes bounds checking on both
synthetic and actual grids and reproduces the Python primary IDs. This establishes
primary segmentation agreement on tested inputs, not safety of the original
program or equivalence to its random color raster.

The supplied Python ZIP converted areas using float64 division. This version
uses Fortran-compatible float32 multiplication: outlet areas can differ by
float32 rounding (5668 assigned raster cells differ, maximum 0.5 km²), although
all actual-map IDs agree. Threshold boundaries may
therefore differ from the ZIP on other inputs; the Fortran arithmetic is the
reference. Synthetic tests cover strict/equal thresholds, terminal types,
headwaters, ID stability, independent systems, cycles/bad links, CTLs, orientation,
sidecar metadata, plotting, overwrite recovery and wrapper portability. Run
`python -m pytest tests/test_subbasin.py` (compiler comparison skips
when gfortran is unavailable). No claim of cross-map scientific validation is made.
