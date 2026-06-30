"""优化求解器 API"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import app as app_mod
from ..analysis_world import run_problem_from_world, world_snapshot
from ...optimization.registry import list_problems, get_problem_description

router = APIRouter()


class AnalysisRunRequest(BaseModel):
    parameters: dict = {}


@router.get("/results")
async def get_optimization_results():
    """获取所有注册优化问题的描述和可运行状态"""
    problems = list_problems()
    results = []

    for name in problems:
        desc = get_problem_description(name)
        results.append({
            "problem": name,
            "description": desc["description"] if desc else "",
            "objective": desc["objective"] if desc else "",
            "parameters": desc["parameters"] if desc else [],
            "status": "registered",
            "solver": desc.get("solver", "default") if desc else "default",
            "runnable": True,
            "world_model": "ports-routes-vessels",
        })

    return {
        "results": results,
        "total": len(results),
        "world": world_snapshot(app_mod.data_loader),
    }


@router.post("/run/{problem_name}")
async def run_optimization_problem(problem_name: str, req: AnalysisRunRequest | None = None):
    """基于当前世界模型运行单个优化问题"""
    if problem_name not in list_problems():
        raise HTTPException(404, f"未注册优化问题 {problem_name}")
    try:
        return run_problem_from_world(problem_name, app_mod.data_loader, (req.parameters if req else {}))
    except Exception as exc:
        raise HTTPException(500, f"优化问题运行失败: {exc}") from exc


@router.post("/run-all")
async def run_all_optimization_problems(req: AnalysisRunRequest | None = None):
    """基于当前世界模型运行所有优化问题"""
    results = []
    for name in list_problems():
        try:
            results.append(run_problem_from_world(name, app_mod.data_loader, (req.parameters if req else {})))
        except Exception as exc:
            results.append({
                "problem": name,
                "success": False,
                "status": "failed",
                "objective": 0,
                "variables": {},
                "message": str(exc),
            })
    return {"results": results, "total": len(results), "world": world_snapshot(app_mod.data_loader)}
