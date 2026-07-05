"""Data source status API."""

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
    ]
    processed_files = [
        _file_entry(paths.processed, DataPaths.PORT_GEOJSON),
        _file_entry(paths.processed, DataPaths.ROUTE_NETWORK),
    ]

    return {
        "active_mode": "built_in_sample",
        "production_ready": False,
        "active_loader": "DataLoader.load_default()",
        "counts": {
            "ports": len(loader.ports),
            "vessels": len(loader.vessels),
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
        "next_steps": [
            "Add a database-backed DataLoader implementation.",
            "Seed database tables from built-in fixtures or raw files.",
            "Switch API endpoints through a data-source strategy instead of direct in-memory reads.",
            "Add freshness/version metadata to every analysis result.",
        ],
    }
