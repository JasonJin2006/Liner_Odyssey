"""ML 预测器 API"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import app as app_mod
from ..analysis_world import run_predictor_from_world, world_snapshot
from ...ml.registry import list_predictors, get_prediction_description

router = APIRouter()


class PredictionRunRequest(BaseModel):
    parameters: dict = {}


@router.get("/predictions")
async def get_ml_predictions():
    """获取所有注册 ML 预测器的描述和可运行状态"""
    predictors = list_predictors()
    predictions = []

    for name in predictors:
        desc = get_prediction_description(name)
        predictions.append({
            "predictor": name,
            "description": desc["description"] if desc else "",
            "prediction": 0.0,
            "confidence": 0.5,
            "timestamp": "",
            "features": desc.get("parameters", []) if desc else [],
            "runnable": True,
            "world_model": "ports-routes-vessels-statistical-samples",
        })

    return {
        "predictions": predictions,
        "total": len(predictions),
        "world": world_snapshot(app_mod.data_loader),
    }


@router.post("/run/{predictor_name}")
async def run_ml_predictor(predictor_name: str, req: PredictionRunRequest | None = None):
    """基于当前世界模型运行单个 ML 预测器"""
    if predictor_name not in list_predictors():
        raise HTTPException(404, f"未注册 ML 预测器 {predictor_name}")
    try:
        return run_predictor_from_world(predictor_name, app_mod.data_loader, (req.parameters if req else {}))
    except Exception as exc:
        raise HTTPException(500, f"ML 预测器运行失败: {exc}") from exc


@router.post("/run-all")
async def run_all_ml_predictors(req: PredictionRunRequest | None = None):
    """基于当前世界模型运行所有 ML 预测器"""
    predictions = []
    for name in list_predictors():
        try:
            predictions.append(run_predictor_from_world(name, app_mod.data_loader, (req.parameters if req else {})))
        except Exception as exc:
            predictions.append({
                "predictor": name,
                "success": False,
                "prediction": 0,
                "confidence": 0,
                "predictions": {},
                "message": str(exc),
            })
    return {"predictions": predictions, "total": len(predictions), "world": world_snapshot(app_mod.data_loader)}
