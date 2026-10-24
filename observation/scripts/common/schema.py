"""River discharge v0.1: daily profile schema identifiers."""
SCHEMA_VERSION = '0.1'
DATA_PROFILE = 'daily'
VARIABLE_NAME = 'discharge'
VARIABLE_UNITS = 'm3 s-1'
STATION_COLUMNS = [
    'station_id', 'station_name', 'river_name', 'country',
    'latitude', 'longitude', 'area_km2', 'elevation_m',
    'start_time', 'end_time', 'n_observations', 'n_expected',
    'source_id', 'qc_status', 'grdc_next_station',
    'grdc_file_generation_date', 'grdc_last_update', 'source_file',
]
