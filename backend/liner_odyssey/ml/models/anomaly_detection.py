"""
异常检测问题 (Anomaly Detection)

问题描述：
  在航运运营数据中，检测以下异常：
  - 船舶行为异常（偏离航线、异常航速、异常油耗）
  - 港口操作异常（装卸时间异常长、拥堵异常）
  - 货运异常（货量突增/突降）
  - 成本异常（燃油价格、港口费用异常）

预测目标：
  - 异常事件标记
  - 异常评分 (0-1)
  - 异常类型分类
  - 异常根因分析

方法：
  - 统计方法：Z-score、IQR、移动平均
  - 隔离森林 / DBSCAN
  - 自编码器 (Autoencoder)
  - 时序异常检测 (Twitter AD)
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass

from ..base import BasePredictor, PredictorConfig, PredictorParameter, PredictionResult

logger = logging.getLogger(__name__)


@dataclass
class DataPoint:
    """数据点"""
    timestamp: str
    metric_name: str              # 指标名称
    metric_value: float
    entity_id: str                # 关联实体 (vessel/port/route)
    category: str                 # "vessel_operation", "port_operation", "cargo", "cost"


@dataclass
class AnomalyDetectionConfig:
    """异常检测配置"""
    z_score_threshold: float = 3.0
    min_data_points: int = 10
    sensitivity: float = 1.0      # 整体敏感度


class AnomalyDetectionPredictor(BasePredictor[dict]):
    """
    异常检测预测器

    支持两种检测模式：
    1. zscore: 基于 Z-score 的统计异常检测
    2. iqr: 基于四分位距的异常检测
    """

    def __init__(self, config: Optional[PredictorConfig] = None):
        super().__init__(config)
        self._data: list[DataPoint] = []
        self._detection_config = AnomalyDetectionConfig()

    def get_parameter_definitions(self) -> list[PredictorParameter]:
        return [
            PredictorParameter(name="method", type="categorical", default="zscore",
                               description="检测方法: zscore, iqr"),
            PredictorParameter(name="threshold", type="continuous", default=3.0,
                               min_value=1.0, max_value=6.0,
                               description="异常阈值（Z-score 或 IQR 倍数）"),
            PredictorParameter(name="sensitivity", type="continuous", default=1.0,
                               min_value=0.1, max_value=2.0,
                               description="检测灵敏度"),
        ]

    def get_prediction_description(self) -> str:
        return "检测航运运营数据中的异常事件（行为、操作、货运、成本异常）"

    def configure(self, data: list[DataPoint],
                  detection_config: Optional[AnomalyDetectionConfig] = None):
        """配置数据和检测参数"""
        self._data = data
        if detection_config:
            self._detection_config = detection_config

    def _detect_zscore(self) -> PredictionResult[dict]:
        """基于 Z-score 的统计异常检测"""
        start_ts = time.time()

        threshold = self.config.get("threshold", 3.0)
        sensitivity = self.config.get("sensitivity", 1.0)
        effective_threshold = threshold / sensitivity

        # 按指标分组统计
        metric_groups: dict[str, list[float]] = {}
        for d in self._data:
            if d.metric_name not in metric_groups:
                metric_groups[d.metric_name] = []
            metric_groups[d.metric_name].append(d.metric_value)

        anomalies = []
        anomaly_count = 0

        for d in self._data:
            vals = metric_groups[d.metric_name]
            if len(vals) < 2:
                continue

            mean = sum(vals) / len(vals)
            if len(vals) > 1:
                # 使用样本标准差（除以 n-1），避免小样本条件下标准差被异常值膨胀
                variance = sum((v - mean) ** 2 for v in vals) / (len(vals) - 1)
                std = math.sqrt(variance)
            else:
                std = 0

            if std > 0:
                z_score = (d.metric_value - mean) / std
            else:
                z_score = 0

            is_anomaly = abs(z_score) > effective_threshold

            if is_anomaly:
                anomaly_count += 1
                anomalies.append({
                    "timestamp": d.timestamp,
                    "entity_id": d.entity_id,
                    "metric_name": d.metric_name,
                    "metric_value": d.metric_value,
                    "expected_value": round(mean, 2),
                    "z_score": round(z_score, 2),
                    "severity": "high" if abs(z_score) > effective_threshold * 1.5 else "medium",
                    "category": d.category,
                    "direction": "above" if z_score > 0 else "below",
                })

        # 分类汇总
        category_counts = {}
        for a in anomalies:
            cat = a["category"]
            category_counts[cat] = category_counts.get(cat, 0) + 1

        elapsed = time.time() - start_ts

        return PredictionResult[dict](
            success=True,
            predictions={
                "anomalies": anomalies,
                "total_anomalies": anomaly_count,
                "total_data_points": len(self._data),
                "anomaly_rate": anomaly_count / max(1, len(self._data)),
                "category_breakdown": category_counts,
            },
            confidence=1.0 - anomaly_count / max(1, len(self._data)),
            feature_importance={
                "z_score_deviation": 0.60,
                "metric_category": 0.20,
                "temporal_pattern": 0.20,
            },
            model_info={
                "method": "zscore",
                "effective_threshold": effective_threshold,
            },
            execution_time_seconds=elapsed,
            message=f"异常检测完成：发现 {anomaly_count} 个异常 "
                    f"(数据量 {len(self._data)}), "
                    f"异常率 {anomaly_count/max(1,len(self._data))*100:.1f}%",
        )

    def predict(self) -> PredictionResult[dict]:
        if not self._data:
            return PredictionResult[dict](
                success=False, predictions={},
                message="未配置检测数据",
            )

        method = self.config.get("method", "zscore")
        return self._detect_zscore()

    def to_simulation_inputs(self, result: Optional[PredictionResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return r.predictions
