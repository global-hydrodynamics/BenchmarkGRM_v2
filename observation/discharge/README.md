# Discharge observation products

- `GRDC_2019/`: private full GRDC archive and generated outputs; ignored by Git.
  The production profile uses `GRDC_Day/` for `*_Q_Day.Cmd.txt` raw records,
  `Station_List.csv` as the conversion input, and optionally
  `GRDC_MERIT_v400.xlsx` to build that list. Create these locations locally.
  Conversion writes `processed/discharge.nc`, `processed/stations.csv` and
  `processed/metadata.yaml`. Names and paths are configurable in
  `settings/test_cmf-GRDC.sh` and supported invocation overrides.
- `LamaH/`: reserved for an independent future dataset; no converter is implemented yet.

Shared Python processing stays in `../scripts/`. Product data directories are not Python packages. Keep restricted observations and generated time series out of Git.

See the [Observation reference](../README.md) for formats and
[MANUAL.md Chapter 3](../../MANUAL.md#section-3) for production execution order.
