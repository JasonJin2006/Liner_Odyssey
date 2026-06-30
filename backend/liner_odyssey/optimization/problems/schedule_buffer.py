"""
船期缓冲优化问题 (Schedule Buffer Problem)

问题描述：
  班轮运输中，港口拥堵、恶劣天气等不确定性导致船期延误。
  需要在航线时刻表中加入缓冲时间，以在可靠性和运营效率间取得平衡。
  缓冲太多 = 航速降低、燃油成本增加
  缓冲太少 = 延误风险增加、客户满意度下降

数学模型：
  - 航段集合 S = {s1, s2, ...}，每个航段有：
    * 基础航行时间 base_time_i
    * 延误分布（历史数据拟合）
    * 单位时间成本 cost_per_hour_i
  - 决策变量 b_i ≥ 0：航段 i 的缓冲时间（小时）
  - 目标: min ∑(运营成本 + 延误惩罚)
  - 约束:
    * 总航次时间 ≤ 计划周期
    * 各航段缓冲 ≥ 0
    * 缓冲不能超过安全上限

求解方法：
  - 随机规划 (scipy)：基于分位数
  - 启发式：服务等级约束法
  - 解析解：news vendor 模型
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass

from ..base import BaseProblem, ProblemConfig, ProblemParameter, ProblemResult

logger = logging.getLogger(__name__)


@dataclass
class SegmentDelayProfile:
    """航段延误特征"""
    segment_id: str
    origin: str
    destination: str
    base_transit_hours: float    # 基础航行时间（小时）
    mean_delay_hours: float      # 平均延误
    std_delay_hours: float       # 延误标准差
    cost_per_hour: float         # 运行成本 ($/小时)
    delay_penalty_per_hour: float = 1000.0  # 延误惩罚 ($/小时)


@dataclass
class ScheduleConstraint:
    """船期约束"""
    max_cycle_days: int          # 最大航次周期（天）
    min_schedule_reliability: float = 0.85  # 最小准班率
    max_buffer_per_segment_hours: float = 48  # 航段最大缓冲（小时）


class ScheduleBufferProblem(BaseProblem[dict]):
    """
    船期缓冲优化问题求解器

    支持两种求解模式：
    1. stochastic: 基于延误分布分位数的随机规划
    2. service_level: 基于服务等级的启发式分配
    """

    def __init__(self, config: Optional[ProblemConfig] = None):
        super().__init__(config)
        self._segments: list[SegmentDelayProfile] = []
        self._constraint = ScheduleConstraint(
            max_cycle_days=14,
            min_schedule_reliability=0.85,
        )

    def get_parameter_definitions(self) -> list[ProblemParameter]:
        return [
            ProblemParameter(name="solver", type="categorical", default="service_level",
                             description="求解器: stochastic, service_level"),
            ProblemParameter(name="reliability_target", type="continuous", default=0.90,
                             min_value=0.5, max_value=0.999,
                             description="准班率目标"),
            ProblemParameter(name="max_cycle_days", type="integer", default=14,
                             min_value=1, max_value=60,
                             description="最大航次周期（天）"),
        ]

    def get_objective_description(self) -> str:
        return (
            "最小化总成本 = ∑(缓冲时间成本 + 延误惩罚) "
            "满足航线周期和准班率约束"
        )

    def configure(self, segments: list[SegmentDelayProfile],
                  constraint: Optional[ScheduleConstraint] = None):
        """配置航段延误特征和船期约束"""
        self._segments = segments
        if constraint:
            self._constraint = constraint

    def _solve_stochastic(self) -> ProblemResult[dict]:
        """
        随机规划：基于延误分布，求解最优缓冲时间
        使用：按分位数分配缓冲，通过 scipy 优化总成本
        """
        try:
            import numpy as np
            from scipy.optimize import minimize_scalar
            from scipy.stats import norm
        except ImportError:
            logger.warning("scipy not available, falling back to service_level")
            return self._solve_service_level()

        start_ts = time.time()

        reliability = self.config.get("reliability_target", 0.90)
        max_cycle_hours = self.config.get("max_cycle_days", 14) * 24

        # 使用安全库存公式：buffer = z × std
        z_score = norm.ppf(reliability)

        total_base = sum(s.base_transit_hours for s in self._segments)
        total_std = math.sqrt(sum(s.std_delay_hours ** 2 for s in self._segments))

        # 可用剩余时间
        available_buffer = max(0, max_cycle_hours - total_base)

        # 需要确定整体放大系数 α
        # 使得 ∑(buffer_i) = available_buffer
        # buffer_i = min(α × z × std_i, max_buffer)
        max_buffer_per_seg = self._constraint.max_buffer_per_segment_hours

        def total_buffer_needed(alpha):
            total = 0.0
            for seg in self._segments:
                b = min(alpha * z_score * seg.std_delay_hours, max_buffer_per_seg)
                total += b
            return total

        # 二分查找最优 α
        lo, hi = 0.0, 5.0
        for _ in range(50):
            mid = (lo + hi) / 2
            if total_buffer_needed(mid) < available_buffer:
                lo = mid
            else:
                hi = mid
        alpha = lo

        # 分配缓冲
        buffer_alloc = {}
        total_buffer = 0.0
        total_buffer_cost = 0.0
        for seg in self._segments:
            b = min(alpha * z_score * seg.std_delay_hours, max_buffer_per_seg)
            buffer_alloc[seg.segment_id] = b
            total_buffer += b
            total_buffer_cost += b * seg.cost_per_hour

        # 计算预期延误
        total_planned = total_base + total_buffer
        expected_delay = max(0, total_base + z_score * total_std - total_planned)
        expected_penalty = expected_delay * self._segments[0].delay_penalty_per_hour

        total_cost = total_buffer_cost + expected_penalty

        segment_details = []
        for seg in self._segments:
            b = buffer_alloc[seg.segment_id]
            segment_details.append({
                "segment_id": seg.segment_id,
                "base_hours": seg.base_transit_hours,
                "buffer_hours": b,
                "total_hours": seg.base_transit_hours + b,
                "buffer_cost": b * seg.cost_per_hour,
            })

        schedule_reliability = norm.cdf(
            (total_buffer) / (total_std + 1e-6)
        )

        elapsed = time.time() - start_ts

        return ProblemResult[dict](
            success=True,
            objective_value=total_cost,
            decision_variables={
                "buffer_allocations": buffer_alloc,
                "segment_details": segment_details,
                "total_buffer_hours": total_buffer,
                "total_buffer_cost": total_buffer_cost,
                "expected_delay_hours": expected_delay,
                "expected_penalty": expected_penalty,
                "schedule_reliability": min(schedule_reliability, 1.0),
            },
            simulation_inputs={
                "schedule_plan": {
                    "total_cycle_hours": total_planned,
                    "total_base_hours": total_base,
                    "total_buffer_hours": total_buffer,
                    "segments": {
                        seg.segment_id: {
                            "base_hours": seg.base_transit_hours,
                            "buffer_hours": buffer_alloc[seg.segment_id],
                            "total_hours": seg.base_transit_hours + buffer_alloc[seg.segment_id],
                        }
                        for seg in self._segments
                    },
                },
            },
            solve_time_seconds=elapsed,
            solver_status="stochastic",
            message=(
                f"缓冲优化完成：分配 {total_buffer:.0f}h 缓冲, "
                f"成本 ${total_cost:,.0f}, "
                f"预计准班率 {min(schedule_reliability, 1.0)*100:.1f}%"
            ),
        )

    def _solve_service_level(self) -> ProblemResult[dict]:
        """
        服务等级法：按各航段的延误风险分配缓冲
        """
        start_ts = time.time()

        reliability = self.config.get("reliability_target", 0.90)
        max_cycle_hours = self.config.get("max_cycle_days", 14) * 24

        try:
            from scipy.stats import norm
            z_score = norm.ppf(reliability)
        except ImportError:
            z_score = 1.28  # 90% 对应的近似值

        # 计算总基础时间
        total_base = sum(s.base_transit_hours for s in self._segments)
        total_available = max_cycle_hours - total_base

        if total_available <= 0:
            return ProblemResult[dict](
                success=False, objective_value=0.0,
                message=f"基础航行时间 {total_base:.0f}h 已超周期 {max_cycle_hours:.0f}h",
            )

        max_buffer_per_seg = self._constraint.max_buffer_per_segment_hours

        # 按 delay_std 比例分配缓冲
        total_std = sum(s.std_delay_hours for s in self._segments)
        if total_std <= 0:
            # 无延误风险时均分
            per_seg = total_available / max(1, len(self._segments))
            buffer_alloc = {
                s.segment_id: min(per_seg, max_buffer_per_seg)
                for s in self._segments
            }
        else:
            # 按标准差比例分配
            raw_allocation = {}
            for seg in self._segments:
                raw_allocation[seg.segment_id] = (
                    seg.std_delay_hours / total_std * total_available
                )
            # 缩放到满足 max buffer 约束
            scale = 1.0
            buffer_alloc = {}
            for seg in self._segments:
                b = raw_allocation[seg.segment_id] * scale
                if b > max_buffer_per_seg:
                    scale *= max_buffer_per_seg / b
                    b = max_buffer_per_seg
                buffer_alloc[seg.segment_id] = b

        total_buffer = sum(buffer_alloc.values())
        total_buffer_cost = sum(
            seg.cost_per_hour * buffer_alloc[seg.segment_id]
            for seg in self._segments
        )

        # 估计准班率
        total_std_agg = math.sqrt(
            sum(s.std_delay_hours ** 2 for s in self._segments)
        )
        if total_std_agg > 0:
            schedule_reliability = min(
                norm.cdf(total_buffer / total_std_agg) if 'norm' in dir() else reliability,
                1.0
            )
        else:
            schedule_reliability = 1.0

        segment_details = []
        for seg in self._segments:
            b = buffer_alloc[seg.segment_id]
            segment_details.append({
                "segment_id": seg.segment_id,
                "base_hours": seg.base_transit_hours,
                "buffer_hours": b,
                "total_hours": seg.base_transit_hours + b,
                "buffer_cost": b * seg.cost_per_hour,
                "delay_std": seg.std_delay_hours,
            })

        elapsed = time.time() - start_ts

        return ProblemResult[dict](
            success=True,
            objective_value=total_buffer_cost,
            decision_variables={
                "buffer_allocations": buffer_alloc,
                "segment_details": segment_details,
                "total_buffer_hours": total_buffer,
                "total_buffer_cost": total_buffer_cost,
                "schedule_reliability": schedule_reliability,
            },
            simulation_inputs={
                "schedule_plan": {
                    "total_cycle_hours": total_base + total_buffer,
                    "total_base_hours": total_base,
                    "total_buffer_hours": total_buffer,
                    "segments": {
                        seg.segment_id: {
                            "base_hours": seg.base_transit_hours,
                            "buffer_hours": buffer_alloc[seg.segment_id],
                        }
                        for seg in self._segments
                    },
                },
            },
            solve_time_seconds=elapsed,
            solver_status="service_level",
            message=(
                f"服务等级缓冲分配完成：分配 {total_buffer:.0f}h 缓冲, "
                f"成本 ${total_buffer_cost:,.0f}"
            ),
        )

    def solve(self) -> ProblemResult[dict]:
        if not self._segments:
            return ProblemResult[dict](
                success=False, objective_value=0.0,
                message="未配置航段信息",
            )

        solver = self.config.get("solver", "service_level")
        if solver == "stochastic":
            return self._solve_stochastic()
        return self._solve_service_level()

    def to_simulation_inputs(self, result: Optional[ProblemResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return dict(r.simulation_inputs)
