"""OptPilot evaluator entrypoint for the Liner Odyssey service-cycle case."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from service_model import evaluate_service_cycle


JsonDict = dict[str, Any]


def evaluate(candidate_runtime: JsonDict, context: JsonDict) -> JsonDict:
    """Score a method-produced operating decision and emit auditable artifacts."""
    result = evaluate_service_cycle(candidate_runtime, context.get("settings", {}))
    workspace = Path(candidate_runtime.get("workspace") or context["workspace"]).resolve()
    workspace.mkdir(parents=True, exist_ok=True)

    summary_path = workspace / "liner_service_cycle_metrics.json"
    cases_path = workspace / "liner_service_cycle_cases.jsonl"
    summary_path.write_text(json.dumps(result, indent=2, sort_keys=True), encoding="utf-8")
    cases_path.write_text(
        "".join(json.dumps(case, sort_keys=True) + "\n" for case in result["cases"]),
        encoding="utf-8",
    )
    return {
        "status": "success",
        "metric_values": result["metrics"],
        "constraint_results": result["constraint_results"],
        "output_files": [
            {"type": "json", "name": "liner_service_cycle_metrics", "path": str(summary_path)},
            {"type": "jsonl", "name": "liner_service_cycle_cases", "path": str(cases_path)},
        ],
        "event_summary": {
            "adapter": "liner_odyssey.service_cycle",
            "model_id": result["model"]["id"],
            "case_count": len(result["cases"]),
            "route_id": result["scope"]["route_id"],
            "vessel_imo": result["scope"]["vessel_imo"],
        },
    }

