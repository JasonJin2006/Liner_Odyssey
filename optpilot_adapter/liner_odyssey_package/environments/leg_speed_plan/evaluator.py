"""OptPilot protocol wrapper for independent leg-speed plan scoring."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from speed_model import evaluate_leg_speed_plan


JsonDict = dict[str, Any]


def evaluate(candidate_runtime: JsonDict, context: JsonDict) -> JsonDict:
    settings = context.get("settings", {})
    case_path = Path(str(settings.get("case_path", "case_ae1.json")))
    if not case_path.is_absolute():
        case_path = Path(__file__).resolve().parent / case_path
    case = json.loads(case_path.read_text(encoding="utf-8"))
    result = evaluate_leg_speed_plan(candidate_runtime, case)
    workspace = Path(candidate_runtime.get("workspace") or context["workspace"]).resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    output_path = workspace / "liner_leg_speed_plan.json"
    output_path.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    return {
        "status": "success",
        "metric_values": result["metrics"],
        "constraint_results": result["constraint_results"],
        "output_files": [
            {"type": "json", "name": "liner_leg_speed_plan", "path": str(output_path)}
        ],
        "event_summary": {
            "adapter": "liner_odyssey.leg_speed_plan",
            "case_id": result["case_id"],
            "leg_count": result["scope"]["leg_count"],
        },
    }

