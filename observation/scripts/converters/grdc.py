"""Read GRDC daily DOS-ASCII gauge records without modifying valid values."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
import re

import numpy as np


@dataclass
class Gauge:
    station_id: str
    values: dict[date, float]
    metadata: dict[str, str]
    first_record: date
    last_record: date


def read_station(path: Path) -> Gauge:
    """Parse GRDC *_Q_Day.Cmd.txt (semicolon separated, comment metadata)."""
    metadata: dict[str, str] = {}
    values: dict[date, float] = {}
    header_seen = False
    missing = -999.0
    with Path(path).open('r', encoding='latin-1') as stream:
        for line_no, raw_line in enumerate(stream, 1):
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith('#'):
                match = re.match(r'^#\s*([^:]+):\s*(.*?)\s*$', line)
                if match:
                    key, value = match.groups()
                    metadata[key.strip().lower()] = value.strip()
                    if key.strip().lower() == 'missing values are indicated by':
                        missing = float(value)
                else:
                    m = re.search(r'missing values are indicated by\s+(-?\d+(?:\.\d+)?)', line, re.I)
                    if m:
                        missing = float(m.group(1))
                continue
            if line.lower().startswith('yyyy-mm-dd;'):
                header_seen = True
                continue
            if not header_seen:
                raise ValueError(f'{path}:{line_no}: unexpected line before data header')
            parts = line.split(';')
            if len(parts) != 3:
                raise ValueError(f'{path}:{line_no}: expected three semicolon-separated fields')
            try:
                when = date.fromisoformat(parts[0].strip())
                flow = float(parts[2].strip())
            except ValueError as exc:
                raise ValueError(f'{path}:{line_no}: invalid date/discharge') from exc
            if when in values:
                raise ValueError(f'{path}:{line_no}: duplicate date {when}')
            # GRDC explicitly specifies -999.000; zero discharge is VALID.
            values[when] = np.nan if flow == missing else flow
    if not header_seen or not values:
        raise ValueError(f'{path}: missing header or empty record')
    station_id = metadata.get('grdc-no.', '').strip()
    if not station_id:
        raise ValueError(f'{path}: missing GRDC-No.')
    return Gauge(station_id, values, metadata, min(values), max(values))
