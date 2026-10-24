# Cross-stage defaults. Production wrappers load this through load.sh.
PYTHON="python3"
# Maximum concurrent workers used by any one production script. Individual
# stages may use fewer workers when there are fewer independent tasks.
MAX_PARALLEL_JOBS=4
OVERWRITE=true
MODEL_MAP="glb_15min"
VIS_MAP="cama_glb_15min"
# Standard production input is precomputed NetCDF; GrADS is an explicit alternative.
MODEL_FORMAT="netcdf"
# Used only for GrADS input.
CTL_FILE="outflw.ctl"
TIME_CONVENTION="cama-end"
