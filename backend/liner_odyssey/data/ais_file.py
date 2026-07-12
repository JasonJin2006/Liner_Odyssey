"""Local AIS CSV overlay for vessel positions."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from ..domain.vessel import Vessel, VesselStatus


@dataclass
class AISOverlayReport:
    ready: bool
    path: str
    records: int = 0
    matched: int = 0
    unmatched: int = 0
    latest_timestamp: str | None = None
    unmatched_keys: list[str] | None = None


def _first(row: dict[str, str], *keys: str) -> str:
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return str(value).strip()
    return ""


def _float(value: str, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _normalize(value: str) -> str:
    return " ".join(value.upper().split())


def _parse_timestamp(value: str) -> datetime | None:
    if not value:
        return None
    normalized = value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        return [
            {str(k).strip().lower(): str(v).strip() for k, v in row.items() if k is not None}
            for row in reader
        ]


def apply_ais_csv(vessels: dict[str, Vessel], path: Path) -> AISOverlayReport:
    """Apply latest AIS-like CSV position rows to matching vessels."""
    if not path.exists():
        return AISOverlayReport(ready=False, path=str(path), unmatched_keys=[])

    rows = _read_rows(path)
    by_imo = {v.imo: v for v in vessels.values()}
    by_name = {_normalize(v.name): v for v in vessels.values()}
    latest_by_vessel: dict[str, tuple[datetime | None, dict[str, str]]] = {}
    unmatched_keys: list[str] = []

    for row in rows:
        imo = _first(row, "imo", "vessel_imo")
        name = _first(row, "name", "vessel_name", "ship_name")
        vessel = by_imo.get(imo) if imo else None
        if vessel is None and name:
            vessel = by_name.get(_normalize(name))
        if vessel is None:
            unmatched_keys.append(imo or name or "<unknown>")
            continue

        timestamp = _parse_timestamp(_first(row, "timestamp", "time", "datetime", "last_seen"))
        current = latest_by_vessel.get(vessel.imo)
        if current is None or (timestamp or datetime.min.replace(tzinfo=timezone.utc)) >= (
            current[0] or datetime.min.replace(tzinfo=timezone.utc)
        ):
            latest_by_vessel[vessel.imo] = (timestamp, row)

    latest_timestamp: datetime | None = None
    for imo, (timestamp, row) in latest_by_vessel.items():
        vessel = vessels[imo]
        lat = _float(_first(row, "latitude", "lat"))
        lon = _float(_first(row, "longitude", "lon", "lng"))
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            unmatched_keys.append(imo)
            continue
        vessel.current_lat = lat
        vessel.current_lon = lon
        vessel.current_speed = _float(_first(row, "sog", "speed", "speed_over_ground"))
        vessel.status = VesselStatus.AT_SEA if vessel.current_speed > 0.2 else VesselStatus.IN_PORT
        vessel.current_port_code = None
        if timestamp and (latest_timestamp is None or timestamp > latest_timestamp):
            latest_timestamp = timestamp

    return AISOverlayReport(
        ready=True,
        path=str(path),
        records=len(rows),
        matched=len(latest_by_vessel),
        unmatched=max(0, len(rows) - len(latest_by_vessel)) + len(
            [key for key in unmatched_keys if key in latest_by_vessel]
        ),
        latest_timestamp=latest_timestamp.isoformat() if latest_timestamp else None,
        unmatched_keys=sorted(set(unmatched_keys))[:20],
    )
