"""OptPilot evaluator for the Liner Odyssey shipping world model."""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path
from typing import Any, Dict


JsonDict = Dict[str, Any]


MINIMIZE_PROBLEMS = {
    "lsndp",
    "vessel_deployment",
    "speed_optimization",
    "bunkering_strategy",
    "empty_container_repositioning",
    "schedule_buffer",
    "emission_control",
}

MAXIMIZE_PROBLEMS = {
    "cargo_routing",
    "slot_allocation",
    "port_calling",
}

SCENARIO_KEYS = (
    "fuel_price_per_ton",
    "carbon_price",
    "demand_growth_pct",
    "congestion_multiplier",
    "reliability_target",
)

_BASELINE_CACHE: Dict[str, JsonDict] = {}


def evaluate(candidate_runtime: JsonDict, context: JsonDict) -> JsonDict:
    settings = dict(context.get("settings") or {})
    workspace = Path(candidate_runtime.get("workspace") or context.get("workspace") or ".").resolve()
    workspace.mkdir(parents=True, exist_ok=True)

    liner_root = _resolve_liner_root(settings, workspace)
    _install_liner_paths(liner_root)

    from liner_odyssey.api.analysis_world import (  # pylint: disable=import-outside-toplevel
        run_predictor_from_world,
        run_problem_from_world,
        world_snapshot,
    )
    from liner_odyssey.data.loader import DataLoader  # pylint: disable=import-outside-toplevel

    loader = DataLoader()
    loader.load_default()

    problem = str(candidate_runtime.get("problem") or settings.get("defaultProblem") or "speed_optimization")
    predictor = str(candidate_runtime.get("predictor") or settings.get("defaultPredictor") or "none")
    scenario = _scenario_from_candidate(candidate_runtime, settings)

    optimization = None
    baseline = None
    quality_index = 1.0
    if problem and problem != "none":
        optimization = run_problem_from_world(problem, loader, scenario)
        baseline = _baseline_for(problem, loader, settings, run_problem_from_world)
        quality_index = _quality_index(problem, optimization.get("objective"), baseline.get("objective"))

    ml_result = None
    if predictor and predictor != "none":
        ml_result = run_predictor_from_world(predictor, loader, scenario)

    snapshot = world_snapshot(loader)
    if optimization:
        score = quality_index
    elif ml_result:
        score = 1.0 - _safe_float(ml_result.get("confidence"), fallback=0.0)
    else:
        score = 1000.0
    if optimization and not optimization.get("success"):
        score += 1000.0
    if ml_result and not ml_result.get("success", True):
        score += 100.0

    metrics = {
        "score": float(score),
        "quality_index": float(quality_index),
        "raw_objective": _safe_float((optimization or {}).get("objective")),
        "baseline_objective": _safe_float((baseline or {}).get("objective")),
        "solve_time_seconds": _safe_float((optimization or {}).get("solve_time_seconds")),
        "solver_success": 1.0 if (optimization and optimization.get("success")) else 0.0,
        "ml_success": 1.0 if (ml_result and ml_result.get("success")) else 0.0,
        "ml_prediction": _safe_float((ml_result or {}).get("prediction")),
        "ml_confidence": _safe_float((ml_result or {}).get("confidence")),
        "ports": float(snapshot.get("ports") or 0),
        "routes": float(snapshot.get("routes") or 0),
        "vessels": float(snapshot.get("vessels") or 0),
    }

    result_payload = {
        "candidate": candidate_runtime,
        "scenario": scenario,
        "optimization": optimization,
        "ml": ml_result,
        "metrics": metrics,
    }
    result_path = workspace / "liner_odyssey_result.json"
    lineage_path = workspace / "liner_odyssey_lineage.json"
    result_path.write_text(json.dumps(result_payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    lineage_path.write_text(
        json.dumps(
            {
                "liner_odyssey_root": str(liner_root),
                "world": snapshot,
                "optimization_lineage": (optimization or {}).get("lineage"),
                "ml_lineage": (ml_result or {}).get("lineage"),
            },
            indent=2,
            ensure_ascii=False,
            default=str,
        ),
        encoding="utf-8",
    )

    return {
        "status": "success" if _trial_success(optimization, ml_result) else "failed",
        "metric_values": metrics,
        "output_files": [
            {"type": "json", "name": "liner_odyssey_result", "path": str(result_path)},
            {"type": "json", "name": "liner_odyssey_lineage", "path": str(lineage_path)},
        ],
        "event_summary": {
            "adapter": "liner_odyssey_optpilot_evaluator",
            "problem": problem,
            "predictor": predictor,
            "data_mode": snapshot.get("data_mode"),
            "world_scope": (optimization or ml_result or {}).get("world_scope"),
        },
    }


def _resolve_liner_root(settings: JsonDict, workspace: Path) -> Path:
    raw = settings.get("linerOdysseyRoot") or "../../.."
    candidates = []
    configured = Path(str(raw))
    if configured.is_absolute():
        candidates.append(configured)
    else:
        candidates.append((Path(__file__).resolve().parent / configured).resolve())
        candidates.append((Path.cwd() / configured).resolve())
    user_profile = os.environ.get("USERPROFILE")
    if user_profile:
        candidates.append(Path(user_profile) / "Desktop" / "Liner_Odyssey")

    for base in (workspace, Path.cwd(), Path(__file__).resolve().parent):
        candidates.extend([base, *base.parents])

    seen = set()
    for root in candidates:
        root = root.resolve()
        if root in seen:
            continue
        seen.add(root)
        if (root / "backend" / "liner_odyssey").is_dir():
            return root

    checked = ", ".join(str(path.resolve()) for path in candidates)
    raise FileNotFoundError(f"Could not find Liner Odyssey backend. Checked: {checked}")


def _install_liner_paths(root: Path) -> None:
    backend = root / "backend"
    for path in (backend, root):
        path_str = str(path)
        if path_str not in sys.path:
            sys.path.insert(0, path_str)


def _scenario_from_candidate(candidate: JsonDict, settings: JsonDict) -> JsonDict:
    baseline = dict(settings.get("baselineScenario") or {})
    scenario = {}
    for key in SCENARIO_KEYS:
        value = candidate.get(key, baseline.get(key))
        scenario[key] = _safe_float(value, fallback=_safe_float(baseline.get(key), 0.0))
    return scenario


def _baseline_for(problem: str, loader: Any, settings: JsonDict, run_problem_from_world) -> JsonDict:
    if problem not in _BASELINE_CACHE:
        baseline = dict(settings.get("baselineScenario") or {})
        _BASELINE_CACHE[problem] = run_problem_from_world(problem, loader, baseline)
    return _BASELINE_CACHE[problem]


def _trial_success(optimization: JsonDict | None, ml_result: JsonDict | None) -> bool:
    if optimization is None and ml_result is None:
        return False
    if optimization is not None and not optimization.get("success"):
        return False
    if ml_result is not None and not ml_result.get("success"):
        return False
    return True


def _quality_index(problem: str, objective: Any, baseline_objective: Any) -> float:
    value = abs(_safe_float(objective, fallback=0.0))
    baseline = abs(_safe_float(baseline_objective, fallback=0.0))
    if baseline <= 0 or value <= 0:
        return math.log10(max(value, 1.0))
    if problem in MAXIMIZE_PROBLEMS:
        return baseline / value
    if problem in MINIMIZE_PROBLEMS:
        return value / baseline
    return value / baseline


def _safe_float(value: Any, fallback: float = 0.0) -> float:
    try:
        if value is None:
            return fallback
        return float(value)
    except (TypeError, ValueError):
        return fallback
