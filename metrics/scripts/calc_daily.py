#!/usr/bin/env python3
"""Daily discharge evaluation for every observation station; no station filtering."""
from pathlib import Path
import argparse
import json
import sys

import numpy as np

if __package__:
    from .align_timeseries import (METADATA_NAMES, NUMERIC_METADATA, add_station_metadata,
                                   align_daily, evaluation_dates, metadata_json, read_daily)
    from .metric_functions import (DEFINITION_VERSION, VALIDITY_POLICY, calculate_metrics,
                                    valid_discharge)
    from .output_writers import output_paths, validate_product, write_outputs
else:
    from align_timeseries import (METADATA_NAMES, NUMERIC_METADATA, add_station_metadata,
                                 align_daily, evaluation_dates, metadata_json, read_daily)
    from metric_functions import (DEFINITION_VERSION, VALIDITY_POLICY, calculate_metrics,
                                  valid_discharge)
    from output_writers import output_paths, validate_product, write_outputs


def provenance_path(path):
    path = Path(path).resolve()
    try:
        return str(path.relative_to(Path(__file__).resolve().parents[2]))
    except ValueError:
        return str(path)


def calculate_rows(aligned, start_date, end_date):
    valid_obs, valid_sim = valid_discharge(aligned.observation), valid_discharge(aligned.simulation)
    rows = []
    for i, ident in enumerate(aligned.station_ids):
        obs, sim = aligned.observation[:, i], aligned.simulation[:, i]
        pairs = valid_obs[:, i] & valid_sim[:, i]
        result = calculate_metrics(obs, sim)
        n_obs, n_sim, n_pairs = int(valid_obs[:, i].sum()), int(valid_sim[:, i].sum()), int(pairs.sum())
        metadata = aligned.metadata[i]
        row = {"station_id": ident}
        row.update({name: metadata.get(name, np.nan if name in NUMERIC_METADATA else "") for name in METADATA_NAMES})
        row.update(observation_metadata=metadata_json(metadata), start_date=start_date, end_date=end_date,
                   n_expected=len(aligned.dates), n_valid_obs=n_obs, n_valid_sim=n_sim, n_valid_pairs=n_pairs,
                   n_invalid_obs=int((np.isfinite(obs) & ~valid_obs[:, i]).sum()),
                   n_invalid_sim=int((np.isfinite(sim) & ~valid_sim[:, i]).sum()),
                   missing_rate_obs=1 - n_obs / len(aligned.dates),
                   missing_rate_sim=1 - n_sim / len(aligned.dates),
                   missing_rate_pairs=1 - n_pairs / len(aligned.dates))
        row.update(result.values)
        reasons = []
        if metadata.get("qc_status") == "missing_raw_file":
            reasons.append("missing_raw_file")
        if not aligned.model_station_present[i]:
            status = "missing_model_station"
            reasons.append("station_id_absent_from_model_extraction")
        elif n_pairs == 0:
            status = "no_valid_pairs"
            reasons.append("no_jointly_valid_daily_samples")
        elif n_pairs == 1:
            status = "insufficient_pairs"
            reasons.append("only_one_valid_pair")
        elif result.undefined:
            status = "partial_metrics"
        else:
            status = "ok"
        reasons.extend(f"{name}:{why}" for name, why in result.undefined.items())
        row.update(status=status, reason=";".join(reasons))
        rows.append(row)
    return rows


def run(*, obs_file, matchup_file, output_dir, dataset, experiment, obs_product,
        start_date, end_date, obs_stations_file=None, variable="discharge",
        write_matched_timeseries=False, overwrite=False):
    validate_product(obs_product)
    if variable != "discharge":
        raise ValueError("Initial metrics support daily discharge only")
    if not dataset or not experiment:
        raise ValueError("Dataset and experiment labels must be explicit")
    dates = evaluation_dates(start_date, end_date)
    observation = read_daily(obs_file, "observation", dates)
    simulation = read_daily(matchup_file, "simulation", dates)
    add_station_metadata(observation, obs_stations_file)
    source_experiment = simulation.provenance.get("model_experiment")
    if source_experiment is not None and source_experiment != experiment:
        raise ValueError("Requested experiment disagrees with model extraction metadata")
    source_product = simulation.provenance.get("observation_product")
    if source_product is not None and source_product != obs_product:
        raise ValueError("Requested observation product disagrees with model extraction metadata")
    aligned = align_daily(observation, simulation, dates)
    rows = calculate_rows(aligned, start_date, end_date)
    provenance = dict(observation_source_file=provenance_path(obs_file),
                      model_extraction_source_file=provenance_path(matchup_file),
                      observation_station_metadata_file=provenance_path(obs_stations_file) if obs_stations_file else "not_supplied",
                      model_dataset=dataset, model_experiment=experiment, observation_product=obs_product,
                      variable=variable, start_date=start_date, end_date=end_date,
                      time_alignment_policy_version="daily-date-label-sub24h-v1",
                      time_matching_convention=("Observation: " + observation.provenance["daily_alignment_rule"]
                                                + "; simulation: " + simulation.provenance["daily_alignment_rule"]
                                                + "; tolerate unconfirmed clock/timezone differences strictly <24 hours within a daily label; no interpolation or adjacent-day search"),
                      missing_value_policy=VALIDITY_POLICY,
                      missing_rate_definition="1 - valid_day_count / inclusive_requested_period_day_count; invalid flows count as unavailable",
                      metric_definition_version=DEFINITION_VERSION,
                      metric_reference="legacy/bench_v1/src/modules/errlib.py; discharge validity from sub_dis_statis.py",
                      accumulation_precision="float64; legacy output float32 rounding is not replicated",
                      observation_source_metadata=json.dumps(observation.provenance, default=lambda v: v.tolist()),
                      model_extraction_source_metadata=json.dumps(simulation.provenance, default=lambda v: v.tolist()))
    if any(target.resolve() == Path(source).resolve()
           for target in output_paths(output_dir, obs_product)
           for source in (obs_file, matchup_file, *([obs_stations_file] if obs_stations_file else []))):
        raise ValueError("Metrics outputs overlap an input file")
    paths = write_outputs(output_dir, obs_product, rows, aligned, provenance, write_matched_timeseries, overwrite)
    present = int(aligned.model_station_present.sum())
    with_pairs = sum(row["n_valid_pairs"] > 0 for row in rows)
    print(f"Observation stations={len(rows)}; model station matches={present}; "
          f"missing model stations={len(rows)-present}; stations with valid pairs={with_pairs}", flush=True)
    print(f"Metrics CSV: {paths[0]}\nMetrics NetCDF: {paths[1]}", flush=True)
    if write_matched_timeseries:
        print(f"Matched time series: {paths[2]}", flush=True)
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("obs-file", "matchup-file", "output-dir"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--obs-stations-file", type=Path)
    for name in ("dataset", "experiment", "obs-product", "start-date", "end-date"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--variable", choices=["discharge"], default="discharge")
    parser.add_argument("--write-matched-timeseries", choices=["true", "false"], default="false")
    parser.add_argument("--overwrite", choices=["true", "false"], default="false")
    args = vars(parser.parse_args(argv))
    args["write_matched_timeseries"] = args["write_matched_timeseries"] == "true"
    args["overwrite"] = args["overwrite"] == "true"
    try:
        run(**args)
    except (ValueError, OSError, KeyError, OverflowError, RuntimeError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
