"""AISStream.io realtime AIS client.

The service keeps a small in-memory snapshot of the latest AIS positions.
It is intentionally optional: missing API keys or websocket dependencies do
not prevent the simulator from running.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

logger = logging.getLogger(__name__)

AISSTREAM_URL = "wss://stream.aisstream.io/v0/stream"


@dataclass
class AISStreamPosition:
    mmsi: str
    name: str
    latitude: float
    longitude: float
    speed: float
    course: float
    heading: float
    timestamp: str
    source: str = "aisstream"

    def to_vessel_dict(self) -> dict[str, Any]:
        return {
            "id": f"ais-{self.mmsi}",
            "imo": self.mmsi,
            "mmsi": self.mmsi,
            "name": self.name or f"MMSI {self.mmsi}",
            "vessel_type": "AIS",
            "capacity_teu": 0,
            "capacity_ton": 0,
            "length_m": 0,
            "beam_m": 0,
            "draft_m": 0,
            "design_speed_knots": 0,
            "max_speed_knots": 0,
            "min_speed_knots": 0,
            "fuel_consumption_at_design": 0,
            "fuel_consumption_at_berth": 0,
            "fuel_consumption_at_idle": 0,
            "status": "AT_SEA" if self.speed > 0.2 else "IN_PORT",
            "current_port_code": None,
            "current_lat": self.latitude,
            "current_lon": self.longitude,
            "current_speed": self.speed,
            "heading": self.heading or self.course,
            "ais_timestamp": self.timestamp,
            "position_source": self.source,
        }


class AISStreamService:
    def __init__(
        self,
        api_key: str,
        bounding_boxes: list,
        message_types: list[str] | None = None,
        enabled: bool = False,
        max_positions: int = 300,
        max_position_age_seconds: int = 1800,
    ):
        self.api_key = api_key
        self.bounding_boxes = bounding_boxes
        self.message_types = message_types or ["PositionReport"]
        self.enabled = enabled and bool(api_key)
        self.max_positions = max_positions
        self.max_position_age_seconds = max_position_age_seconds
        self.positions: dict[str, AISStreamPosition] = {}
        self.task: asyncio.Task | None = None
        self.running = False
        self.connected = False
        self.last_error: str | None = None
        self.last_message_at: str | None = None

    def start(self) -> None:
        if not self.enabled or self.task is not None:
            return
        self.running = True
        self.task = asyncio.create_task(self._run(), name="aisstream-client")

    async def stop(self) -> None:
        self.running = False
        if self.task is None:
            return
        self.task.cancel()
        try:
            await self.task
        except asyncio.CancelledError:
            pass
        self.task = None
        self.connected = False

    def status(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "configured": bool(self.api_key),
            "running": self.running,
            "connected": self.connected,
            "positions": len(self.positions),
            "max_positions": self.max_positions,
            "max_position_age_seconds": self.max_position_age_seconds,
            "last_message_at": self.last_message_at,
            "last_error": self.last_error,
            "bounding_boxes": self.bounding_boxes,
            "message_types": self.message_types,
        }

    def vessel_dicts(self) -> list[dict[str, Any]]:
        self._prune_positions()
        return [position.to_vessel_dict() for position in self.positions.values()]

    async def _run(self) -> None:
        try:
            import websockets
        except ImportError:
            self.last_error = "Python package `websockets` is not installed."
            self.running = False
            return

        while self.running:
            try:
                async with websockets.connect(AISSTREAM_URL, ping_interval=20, ping_timeout=20) as websocket:
                    self.connected = True
                    self.last_error = None
                    await websocket.send(json.dumps(self._subscription()))
                    async for frame in websocket:
                        if not self.running:
                            break
                        self._handle_message(frame)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # pragma: no cover - network edge
                self.connected = False
                self.last_error = str(exc)
                logger.warning("AISStream connection error: %s", exc)
                await asyncio.sleep(8)

    def _subscription(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "APIKey": self.api_key,
            "BoundingBoxes": self.bounding_boxes,
        }
        if self.message_types:
            payload["FilterMessageTypes"] = self.message_types
        return payload

    def _handle_message(self, frame: str | bytes) -> None:
        try:
            payload = json.loads(frame)
        except (TypeError, json.JSONDecodeError):
            return
        position = self._extract_position(payload)
        if position is None:
            return
        self.positions[position.mmsi] = position
        self.last_message_at = position.timestamp
        self._prune_positions()

    def _extract_position(self, payload: dict[str, Any]) -> AISStreamPosition | None:
        message = payload.get("Message") if isinstance(payload.get("Message"), dict) else {}
        report = message.get("PositionReport") or message.get("StandardClassBPositionReport") or {}
        metadata = payload.get("MetaData") if isinstance(payload.get("MetaData"), dict) else {}

        mmsi = str(report.get("UserID") or metadata.get("MMSI") or payload.get("MMSI") or "").strip()
        lat = _float(report.get("Latitude") or metadata.get("latitude") or metadata.get("Latitude"))
        lon = _float(report.get("Longitude") or metadata.get("longitude") or metadata.get("Longitude"))
        if not mmsi or lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return None

        timestamp = (
            metadata.get("time_utc")
            or metadata.get("Time_UTC")
            or payload.get("Timestamp")
            or datetime.now(timezone.utc).isoformat()
        )
        return AISStreamPosition(
            mmsi=mmsi,
            name=str(metadata.get("ShipName") or metadata.get("ship_name") or "").strip(),
            latitude=lat,
            longitude=lon,
            speed=_float(report.get("Sog") or report.get("SpeedOverGround"), 0.0) or 0.0,
            course=_float(report.get("Cog") or report.get("CourseOverGround"), 0.0) or 0.0,
            heading=_float(report.get("TrueHeading"), 0.0) or 0.0,
            timestamp=str(timestamp),
        )

    def snapshot(self) -> list[dict[str, Any]]:
        self._prune_positions()
        return [asdict(position) for position in self.positions.values()]

    def _prune_positions(self) -> None:
        if not self.positions:
            return

        cutoff = datetime.now(timezone.utc) - timedelta(seconds=self.max_position_age_seconds)
        stale_keys = [
            key
            for key, position in self.positions.items()
            if (_parse_datetime(position.timestamp) or datetime.now(timezone.utc)) < cutoff
        ]
        for key in stale_keys:
            self.positions.pop(key, None)

        if len(self.positions) <= self.max_positions:
            return
        ordered = sorted(
            self.positions.items(),
            key=lambda item: _parse_datetime(item[1].timestamp) or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )
        self.positions = dict(ordered[: self.max_positions])


def _float(value: Any, default: float | None = None) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _parse_datetime(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def parse_json_setting(value: str, fallback: Any) -> Any:
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return fallback
