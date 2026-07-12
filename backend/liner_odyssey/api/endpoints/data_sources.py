"""Data source status API."""

import json
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from fastapi import APIRouter

from ...config import settings
from ...config.data_paths import DataPaths
from .. import app as app_mod

router = APIRouter()


def _redact_url(url: str) -> str:
    """Return a connection URL with credentials removed."""
    try:
        parsed = urlsplit(url)
    except ValueError:
        return "<invalid>"

    host = parsed.hostname or ""
    if parsed.port:
        host = f"{host}:{parsed.port}"
    if parsed.username:
        host = f"<user>:<redacted>@{host}"
    return urlunsplit((parsed.scheme, host, parsed.path, parsed.query, parsed.fragment))


def _file_entry(root: Path, filename: str) -> dict:
    path = root / filename
    return {
        "name": filename,
        "path": str(path),
        "exists": path.exists(),
        "size_bytes": path.stat().st_size if path.exists() else 0,
    }


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"error": "invalid_json"}


@router.get("")
async def get_data_source_status():
    """Return the active world-model data source and integration readiness."""
    loader = app_mod.data_loader
    paths = DataPaths(settings.DATA_DIR)
    raw_files = [
        _file_entry(paths.raw, DataPaths.PORTS_CSV),
        _file_entry(paths.raw, DataPaths.ROUTES_CSV),
        _file_entry(paths.raw, DataPaths.VESSELS_CSV),
        _file_entry(paths.raw, DataPaths.TRADE_LANES_CSV),
        _file_entry(paths.raw, DataPaths.AIS_DATA),
        _file_entry(paths.raw, DataPaths.WORLD_PORT_INDEX_JSON),
    ]
    processed_files = [
        _file_entry(paths.processed, DataPaths.PORT_GEOJSON),
        _file_entry(paths.processed, DataPaths.ROUTE_NETWORK),
        _file_entry(paths.processed, DataPaths.PORT_COORDINATE_CACHE),
    ]
    wpi_cache_path = paths.processed / DataPaths.PORT_COORDINATE_CACHE
    wpi_cache = _read_json(wpi_cache_path)
    wpi_ports = wpi_cache.get("ports") if isinstance(wpi_cache.get("ports"), dict) else {}
    wpi_ready = bool(wpi_ports)
    ais_overlay = loader.ais_overlay
    aisstream_status = app_mod.aisstream_service.status() if app_mod.aisstream_service else None
    aisstream_ready = bool(aisstream_status and aisstream_status.get("positions", 0) > 0)
    ais_ready = aisstream_ready or bool(ais_overlay and ais_overlay.ready and ais_overlay.matched > 0)
    active_mode = app_mod.world_mode if app_mod.world_mode in {"simulation", "live_ais"} else "simulation"
    app_mod.world_mode = active_mode

    return {
        "active_mode": active_mode,
        "available_modes": ["simulation", "live_ais"],
        "production_ready": False,
        "active_loader": "DataLoader.load_default()",
        "truth_mix": {
            "port_coordinates": "NGA WPI matched records + terminal display-coordinate overrides",
            "vessel_positions": (
                "AIS view selected; AISStream live positions"
                if active_mode == "live_ais" and aisstream_ready
                else "AIS view selected; local AIS CSV positions"
                if active_mode == "live_ais" and ais_ready
                else "simulation view selected; built-in sample positions"
            ),
            "routes": "built-in sample route rotations and waypoints",
            "berth_economics": "built-in sample or estimated parameters",
        },
        "verified_public_sources": [
            {
                "name": "NGA World Port Index (Pub 150)",
                "status": "identified_for_import",
                "usage": "Authoritative public harbor/terminal attributes and coordinates; current app only uses terminal-focused display-coordinate overrides.",
                "url": "https://msi.nga.mil/Publications/WPI",
            },
            {
                "name": "UNECE UN/LOCODE",
                "status": "identified_for_import",
                "usage": "Official location codes for ports and transport nodes; useful for matching current internal port codes to external records.",
                "url": "https://unece.org/trade/uncefact/unlocode",
            },
            {
                "name": "AIS providers",
                "status": "requires_key_or_feed",
                "usage": "Live vessel positions require a licensed AIS stream or configured NMEA/AIS file feed.",
            },
        ],
        "counts": {
            "ports": len(loader.ports),
            "vessels": len(loader.ais_vessels if active_mode == "live_ais" and ais_ready else loader.vessels),
            "routes": len(loader.routes),
        },
        "database": {
            "configured": bool(settings.DATABASE_URL),
            "url": _redact_url(settings.DATABASE_URL),
            "status": "configured_not_active",
            "usage": "ORM models and migrations exist, but API reads still use the in-memory DataLoader.",
        },
        "external_files": {
            "data_dir": str(settings.DATA_DIR),
            "raw": raw_files,
            "processed": processed_files,
            "ready": all(item["exists"] for item in raw_files),
        },
        "world_port_index": {
            "ready": wpi_ready,
            "cache_path": str(wpi_cache_path),
            "source": wpi_cache.get("source") or "NGA World Port Index Pub 150",
            "source_url": wpi_cache.get("source_url") or "https://msi.nga.mil/Publications/WPI",
            "generated_at": wpi_cache.get("generated_at"),
            "records_fetched": wpi_cache.get("records_fetched", 0),
            "matched": wpi_cache.get("matched", 0),
            "fallback": wpi_cache.get("fallback", 0),
            "total": wpi_cache.get("total", 0),
            "misses": wpi_cache.get("misses", []),
        },
        "ais_file": {
            "ready": ais_overlay.ready if ais_overlay else False,
            "path": ais_overlay.path if ais_overlay else str(paths.raw / DataPaths.AIS_DATA),
            "records": ais_overlay.records if ais_overlay else 0,
            "matched": ais_overlay.matched if ais_overlay else 0,
            "unmatched": ais_overlay.unmatched if ais_overlay else 0,
            "latest_timestamp": ais_overlay.latest_timestamp if ais_overlay else None,
            "unmatched_keys": ais_overlay.unmatched_keys if ais_overlay else [],
        },
        "aisstream": aisstream_status,
        "next_steps": [
            "Run `python -m liner_odyssey.data.importers.world_port_index` to refresh the local WPI cache.",
            "Replace data/raw/ais_sample.csv with an exported AIS CSV to refresh vessel positions.",
            "Keep berth/economic parameters in a versioned seed file until verified commercial/authority data is available.",
            "Configure an AIS provider or raw AIS/NMEA file feed for live vessel positions.",
            "Switch API endpoints through a data-source strategy instead of direct in-memory reads.",
            "Add source, version, and freshness metadata to every analysis result.",
        ],
    }
