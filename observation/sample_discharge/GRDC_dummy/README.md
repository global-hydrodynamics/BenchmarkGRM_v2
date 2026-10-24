# GRDC_dummy: 100 requested sample stations

The one-year example evaluates artificial 1990 discharge in GRDC text format:
`raw_day/ -> s00 -> dummy_raw/ -> s12 -> processed/`.
Original restricted records remain unchanged in `raw_day/`. New data and
standardized products carry the notice **Artificial test discharge derived from
GRDC observations; not suitable for scientific evaluation.** This transformation
does not establish redistribution clearance. Do not publish these or derived
sample outputs before checking the applicable GRDC permission.

## Catalogue, requested stations and standardized metadata

- `GRDC_MERIT_v400.xlsx` is the source station catalogue.
- Optional `s11` writes `Station_List.csv` and `Station_List_metadata.json` from
  that catalogue. The current list has 5,921 stations, with MERIT primary fields
  and separate `lat_GRDC,lon_GRDC,area_GRDC` original metadata.
- `grdc_ids.txt` is the supplied 100-ID manifest. `stations_selected.csv` follows
  that order and is the **default s12 input**, even after running s11. Its leading
  columns are `station_id,latitude,longitude,area_km2,station_name,river_name`,
  followed by `country,metadata_source,raw_file_status`.
- `processed/stations.csv` is the **s12 standardized output**, paired with
  `processed/discharge.nc`. Current downstream wrapper defaults use this CSV;
  it is not interchangeable with either input catalogue/list.

The sample selection metadata come from actual raw headers. The unavailable
station's latitude/longitude come from that ID's allocation-table station
coordinates, with explicit provenance; these are not model cell indices.
For available raw files, conversion takes primary metadata from GRDC raw
headers and keeps input-list fields separately. No station is substituted.

Currently 99 requested raw files exist. `2901200_Q_Day.Cmd.txt` is absent.
Generation records the absent file; conversion warns and retains its requested all-missing station column with
zero observation count and `missing_raw_file` status. This is a placeholder,
not a fabricated record. Zero remains a valid donor/value. GRDC missing
sentinels and absent days remain missing without interpolation.

## Observation steps

Run from the repository root in an activated project environment:

```bash
# Only for authorized users rebuilding dummy data from restricted originals
bash observation/s00-GRDC_dummy_generate.sh
# Optional: only if a new catalogue-derived input list is needed
bash observation/s11-GRDC_dummy_station_list.sh
# Required: defaults to the supplied 100-row stations_selected.csv
bash observation/s12-GRDC_dummy_convert.sh
# Recommended: observation diagnostics, not model-performance maps
bash observation/s13-GRDC_dummy_show_map.sh
```

All four have editable USER SETTINGS and default to OVERWRITE=true. Only their
owned outputs are replaced; raw inputs are untouched. OVERWRITE=false refuses
existing products. s11 does not switch s12's input list automatically: edit
STATION_LIST_FILE/STATION_LIST deliberately when changing the requested inventory.

In the sample converter, `STATION_LIST_FILE` selects the supplied input CSV;
downstream scripts instead use the standardized `processed/stations.csv`.
Production conversion uses the profile's `Station_List.csv` by default; it
does not inherit this sample's 100-station selection.

s12 outputs `processed/discharge.nc`, `processed/stations.csv` and
`processed/metadata.yaml`. The standardized daily float32 discharge array has
(time, station) dimensions, original string IDs and m3 s-1 units, covering exactly
1990 with the same station ordering in NetCDF and CSV. s12 rejects unmarked or
modified dummy inputs; it does not read the original restricted observations.

s00 selects a source year with at least 80% usable mapped days, preferring the
highest count, then 1990, then the earliest year. Each 10-day window samples
one donor and one mean-one lognormal factor with 15% variability (seed 1990).
The original 1990 missing mask is retained when present; otherwise the selected
year's month/day mask is used, dropping February 29. Empty donor windows remain
missing and are counted explicitly. `dummy_raw/generation_summary.json` records
source years, masks, block/day counts, RNG/settings and file hashes, not original
discharge values. See the technical Observation guide for eligibility/safety rules.

Users supplied permitted `dummy_raw/` can skip s00; users supplied matching
artificial `processed/` can skip s00 and s12. Ordinary sample use does not require
the original GRDC archive. Do not mix older genuine-observation products with
the regenerated dummy results.

s13 reads those processed files and defaults to Robinson, central longitude 0,
1990 only and a 2×2 layout. Cartopy/Natural Earth backgrounds require no
CaMa-Flood map inputs; Natural Earth may be downloaded/cached on first use.
Outputs are `figures/grdc_station_maps_1990_1990.png` and its accompanying
`grdc_station_maps_1990_1990_statistics.csv`. MANUAL.md reuses this PNG as a
sample output-format example. Earlier visual review noted geographical
rendering artifacts; that caveat remains separate from numerical observation
validation. Sample outputs are regenerated from the artificial observations;
model and Matchup products remain unchanged.

See [MANUAL.md Section 2.1](../../../MANUAL.md) for the Japanese walkthrough and
[the Observation guide](../../README.md) for schemas and configuration details.
