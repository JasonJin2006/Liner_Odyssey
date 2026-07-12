"""World mode API.

The app has two vessel-position views:
- simulation: planned/parameterized simulation state
- live_ais: observed positions from AIS feeds/files
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import app as app_mod

router = APIRouter()

WORLD_MODES = {"simulation", "live_ais"}


class WorldModeUpdate(BaseModel):
    mode: str


def _ais_ready() -> bool:
    overlay = app_mod.data_loader.ais_overlay
    stream_available = bool(
        app_mod.aisstream_service
        and app_mod.aisstream_service.enabled
    )
    return stream_available or bool(overlay and overlay.ready and overlay.matched > 0)


def world_mode_status() -> dict:
    if app_mod.world_mode not in WORLD_MODES:
        app_mod.world_mode = "simulation"
    return {
        "mode": app_mod.world_mode,
        "available_modes": sorted(WORLD_MODES),
        "ais_ready": _ais_ready(),
        "aisstream": app_mod.aisstream_service.status() if app_mod.aisstream_service else None,
        "semantics": {
            "simulation": "Parameterized simulation world using built-in fleet/simulation state.",
            "live_ais": "Observed vessel positions from AIS files or a live AIS feed.",
        },
    }


@router.get("/mode")
async def get_world_mode():
    return world_mode_status()


@router.post("/mode")
async def set_world_mode(update: WorldModeUpdate):
    mode = update.mode
    if mode not in WORLD_MODES:
        raise HTTPException(400, f"Unsupported world mode: {mode}")
    if mode == "live_ais" and not _ais_ready():
        raise HTTPException(409, "AIS data is not ready; keep simulation mode or provide AIS data.")
    app_mod.world_mode = mode
    if app_mod.aisstream_service:
        if mode == "live_ais":
            app_mod.aisstream_service.start()
        else:
            await app_mod.aisstream_service.stop()
    return world_mode_status()
