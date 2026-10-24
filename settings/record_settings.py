"""Standard-library configuration validation/manifest helper; no scientific I/O."""
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile


def validate_dates(values):
    dates = []
    for value in values:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError(f"Expected YYYY-MM-DD, got {value!r}")
        dates.append(date.fromisoformat(value))
    if dates[0] > dates[1] or dates[2] > dates[3]:
        raise ValueError("Start date must not follow end date (evaluation/raw labels)")


def record(directory, pairs):
    settings, overrides = {}, []
    for pair in pairs:
        key, value = pair.split("=", 1)
        if key == "override":
            origin, assignment = value.split(":", 1)
            name, explicit_value = assignment.split("=", 1)
            overrides.append(dict(origin=origin, name=name, value=explicit_value))
        else:
            settings[key] = value
    root = Path(settings.pop("repo_dir"))
    hashes = {}
    for relative in ("settings/common.sh", f"settings/{settings['profile']}.sh", "settings/load.sh", "settings/record_settings.py"):
        hashes[relative] = hashlib.sha256((root / relative).read_bytes()).hexdigest()
    wrapper = Path(settings["wrapper"])
    try:
        relative_wrapper = str(wrapper.relative_to(root))
    except ValueError:
        relative_wrapper = wrapper.name
    hashes[relative_wrapper] = hashlib.sha256(wrapper.read_bytes()).hexdigest()
    settings["wrapper"] = relative_wrapper
    for key in ("COMPARISONS", "RUN_EXPERIMENTS", "canonical_experiments", "executed_comparisons", "YEARS", "VARIABLES"):
        if key in settings:
            settings[key] = settings[key].split()
    content = dict(schema_version="benchmark-settings-v1", status="stage_completed",
                   created_at=datetime.now(timezone.utc).isoformat(),
                   settings=settings, explicit_overrides=overrides, configuration_sha256=hashes)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    # Unique file per successful run; never clobber another stage/run's manifest.
    fd, filename = tempfile.mkstemp(prefix="settings-", suffix=".tmp", dir=directory)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(content, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    final = Path(filename).with_suffix(".json")
    os.replace(filename, final)
    print(f"Effective settings manifest: {final}")


if __name__ == "__main__":
    try:
        if sys.argv[1] == "validate":
            validate_dates(sys.argv[2:])
        elif sys.argv[1] == "record":
            record(sys.argv[2], sys.argv[3:])
        else:
            raise ValueError("Unknown settings operation")
    except (ValueError, OSError) as error:
        raise SystemExit(f"ERROR: settings: {error}") from error
