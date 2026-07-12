"""Import NGA World Port Index records into a local coordinate cache.

This importer uses a public ArcGIS Feature Service mirror of NGA Pub 150
World Port Index. It deliberately writes local JSON files instead of making
runtime API calls from the application path, so the simulator remains usable
offline and failures do not block startup.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from ...config import settings
from ...config.data_paths import DataPaths
from ..ports import TERMINAL_DISPLAY_COORDINATES, load_default_ports

ARCGIS_WPI_LAYER_URL = (
    "https://services6.arcgis.com/62zavqsrcK71xG8O/arcgis/rest/services/"
    "World_Port_Index/FeatureServer/0/query"
)

PORT_NAME_HINTS: dict[str, list[str]] = {
    "AEJEA": ["JABAL ALI", "JEBEL ALI"],
    "ARBUE": ["BUENOS AIRES"],
    "BEANR": ["ANTWERPEN", "ANTWERP"],
    "CABCT": ["VANCOUVER"],
    "CIVRI": ["ABIDJAN"],
    "CNGZQ": ["GUANGZHOU", "NANSHA", "HUANGPU"],
    "CNNGB": ["NINGBO", "CHUANSHAN", "BEILUN"],
    "CNQDG": ["QINGDAO", "QINGDAO GANG"],
    "CNSHA": ["SHANGHAI", "YANGSHAN"],
    "CNSNZ": ["YANTIAN", "SHEKOU", "SHENZHEN"],
    "CNTNG": ["TIANJIN XIN GANG", "TIANJIN"],
    "DEHAM": ["HAMBURG"],
    "GBLON": ["LONDON GATEWAY", "LONDON"],
    "GRPIR": ["PIRAIEVS", "PIRAEUS"],
    "HKHKG": ["HONG KONG"],
    "IDJKT": ["JAKARTA", "TANJUNG PRIOK"],
    "ITGOA": ["GENOVA", "GENOA"],
    "JPTYO": ["TOKYO KO", "TOKYO"],
    "JPYOK": ["YOKOHAMA KO", "YOKOHAMA"],
    "KRPUS": ["PUSAN", "BUSAN"],
    "MYPKG": ["PORT KLANG", "KLANG"],
    "MYTPP": ["TANJUNG PELEPAS"],
    "NLRTM": ["ROTTERDAM", "MAASVLAKTE"],
    "OMSLD": ["MINA RAYSUT", "SALALAH"],
    "PEBUE": ["CALLAO"],
    "SAAWB": ["KING ABDULLAH"],
    "SAJED": ["JIDDAH", "JEDDAH"],
    "SGSIN": ["KEPPEL", "SINGAPORE", "PASIR PANJANG"],
    "TRISK": ["AMBARLI"],
    "USNYC": ["NEW YORK", "NEWARK", "ELIZABETH"],
    "VNHPH": ["HAI PHONG"],
    "ZADUR": ["DURBAN"],
}


@dataclass
class WpiMatch:
    code: str
    internal_name: str
    latitude: float
    longitude: float
    source: str
    matched_name: str
    country: str
    method: str
    score: float
    fallback: bool = False
    wpi_latitude: float | None = None
    wpi_longitude: float | None = None
    display_coordinate_source: str = "wpi"


def _normalize(value: str) -> str:
    value = value.upper()
    value = re.sub(r"\b(PORT|OF|THE|KO|GANG|HANG|HARBOU?R)\b", " ", value)
    value = re.sub(r"[^A-Z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def _country_for_code(code: str) -> str:
    return code[:2].upper()


def _record_name(record: dict[str, Any]) -> str:
    return str(record.get("PORT_NAME") or "").strip()


def _record_country(record: dict[str, Any]) -> str:
    return str(record.get("COUNTRY") or "").strip().upper()


def _record_coordinates(record: dict[str, Any]) -> tuple[float, float] | None:
    try:
        lat = float(record["LATITUDE"])
        lon = float(record["LONGITUDE"])
    except (KeyError, TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon


def fetch_wpi_records(url: str = ARCGIS_WPI_LAYER_URL) -> list[dict[str, Any]]:
    """Fetch WPI features from ArcGIS REST with pagination."""
    records: list[dict[str, Any]] = []
    offset = 0
    page_size = 1000

    with httpx.Client(timeout=60.0, trust_env=False) as client:
        while True:
            response = client.get(
                url,
                params={
                    "f": "json",
                    "where": "1=1",
                    "outFields": "INDEX_NO,PORT_NAME,COUNTRY,LATITUDE,LONGITUDE,HARBORSIZE,HARBORTYPE,MAX_VESSEL,CHAN_DEPTH,CARGODEPTH,TUG_ASSIST,PILOT_REQD",
                    "returnGeometry": "false",
                    "resultOffset": offset,
                    "resultRecordCount": page_size,
                    "orderByFields": "INDEX_NO",
                },
            )
            response.raise_for_status()
            payload = response.json()
            features = payload.get("features") or []
            records.extend(feature.get("attributes", {}) for feature in features)
            if not payload.get("exceededTransferLimit") and len(features) < page_size:
                break
            offset += len(features)
            if not features:
                break

    return records


def _score_record(port_code: str, port_name: str, record: dict[str, Any]) -> tuple[float, str]:
    wpi_name = _record_name(record)
    normalized_internal = _normalize(port_name)
    normalized_wpi = _normalize(wpi_name)
    hints = [_normalize(item) for item in PORT_NAME_HINTS.get(port_code, [])]

    if normalized_wpi in hints:
        return 1.0, "hint_exact"
    if any(hint and (hint in normalized_wpi or normalized_wpi in hint) for hint in hints):
        return 0.92, "hint_partial"
    if normalized_internal and normalized_internal == normalized_wpi:
        return 0.86, "name_exact"
    if normalized_internal and (
        normalized_internal in normalized_wpi or normalized_wpi in normalized_internal
    ):
        return 0.72, "name_partial"

    internal_tokens = set(normalized_internal.split())
    wpi_tokens = set(normalized_wpi.split())
    overlap = len(internal_tokens & wpi_tokens)
    if overlap:
        return overlap / max(len(internal_tokens), len(wpi_tokens), 1) * 0.55, "token_overlap"
    return 0.0, "none"


def match_ports(records: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Match built-in ports to WPI records and return cache payload plus misses."""
    by_country: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        if _record_coordinates(record) is None:
            continue
        by_country.setdefault(_record_country(record), []).append(record)

    matches: dict[str, WpiMatch] = {}
    misses: list[dict[str, Any]] = []

    for port in load_default_ports():
        country = _country_for_code(port.code)
        candidates = by_country.get(country, [])
        best_record: dict[str, Any] | None = None
        best_score = 0.0
        best_method = "none"

        for record in candidates:
            score, method = _score_record(port.code, port.name, record)
            if score > best_score:
                best_record = record
                best_score = score
                best_method = method

        coordinates = _record_coordinates(best_record or {})
        if best_record is not None and coordinates is not None and best_score >= 0.5:
            wpi_lat, wpi_lon = coordinates
            lat, lon = TERMINAL_DISPLAY_COORDINATES.get(port.code, (wpi_lat, wpi_lon))
            display_source = (
                "local_terminal_display_coordinate"
                if port.code in TERMINAL_DISPLAY_COORDINATES
                else "wpi"
            )
            matches[port.code] = WpiMatch(
                code=port.code,
                internal_name=port.name,
                latitude=lat,
                longitude=lon,
                source="NGA World Port Index Pub 150 via ArcGIS Feature Service",
                matched_name=_record_name(best_record),
                country=_record_country(best_record),
                method=best_method,
                score=round(best_score, 3),
                wpi_latitude=wpi_lat,
                wpi_longitude=wpi_lon,
                display_coordinate_source=display_source,
            )
            continue

        fallback_coordinates = TERMINAL_DISPLAY_COORDINATES.get(port.code)
        if fallback_coordinates:
            lat, lon = fallback_coordinates
            matches[port.code] = WpiMatch(
                code=port.code,
                internal_name=port.name,
                latitude=lat,
                longitude=lon,
                source="local_terminal_display_coordinate_fallback",
                matched_name="",
                country=country,
                method="fallback_override",
                score=0.0,
                fallback=True,
                display_coordinate_source="local_terminal_display_coordinate_fallback",
            )
        misses.append(
            {
                "code": port.code,
                "name": port.name,
                "country": country,
                "best_candidate": _record_name(best_record) if best_record else None,
                "best_score": round(best_score, 3),
            }
        )

    payload = {
        "source": "NGA World Port Index Pub 150 via ArcGIS Feature Service",
        "source_url": ARCGIS_WPI_LAYER_URL,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "records_fetched": len(records),
        "matched": sum(1 for item in matches.values() if not item.fallback),
        "fallback": sum(1 for item in matches.values() if item.fallback),
        "total": len(matches),
        "ports": {code: asdict(match) for code, match in sorted(matches.items())},
        "misses": misses,
    }
    return payload, misses


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _read_cached_raw_records(path: Path) -> list[dict[str, Any]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    records = payload.get("records")
    return records if isinstance(records, list) else []


def import_world_port_index(
    data_dir: Path | None = None,
    url: str = ARCGIS_WPI_LAYER_URL,
    offline: bool = False,
) -> dict[str, Any]:
    paths = DataPaths(data_dir or settings.DATA_DIR)
    raw_path = paths.raw / DataPaths.WORLD_PORT_INDEX_JSON
    records = _read_cached_raw_records(raw_path) if offline else []
    if not records:
        records = fetch_wpi_records(url)
    cache, _ = match_ports(records)
    write_json(raw_path, {
        "source": "NGA World Port Index Pub 150 via ArcGIS Feature Service",
        "source_url": url,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "records": records,
    })
    write_json(paths.processed / DataPaths.PORT_COORDINATE_CACHE, cache)
    return cache


def main() -> None:
    parser = argparse.ArgumentParser(description="Import World Port Index coordinate cache")
    parser.add_argument("--data-dir", type=Path, default=settings.DATA_DIR)
    parser.add_argument("--url", default=ARCGIS_WPI_LAYER_URL)
    parser.add_argument("--offline", action="store_true", help="Use data/raw/world_port_index.json")
    args = parser.parse_args()

    cache = import_world_port_index(args.data_dir, args.url, args.offline)
    print(
        "Imported WPI cache: "
        f"{cache['matched']} matched, {cache['fallback']} fallback, "
        f"{len(cache['misses'])} misses"
    )


if __name__ == "__main__":
    main()
