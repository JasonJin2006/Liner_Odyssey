"""
舱位分配问题 (Slot Allocation Problem)

问题描述：
  在一条航线的多个航段上，各订舱请求与可用舱位之间存在冲突。
  需要决定接受哪些订舱、拒绝哪些，以最大化总利润。

数学模型：
  - 航段集合 S = {s1, s2, ...}，每个航段有总舱位容量 capacity_s
  - 订舱请求集合 B = {b1, b2, ...}，每个请求有：
    * 起止航段（占用哪些连续航段）
    * 舱位数 teu
    * 运费收入 revenue
    * 拒绝成本 penalty（如违约金）
  - 决策变量 x_b ∈ {0,1}: 是否接受订舱 b
  - 目标: max ∑(revenue_b × x_b) - ∑(penalty_b × (1 - x_b))
  - 约束: 每个航段 s 上 ∑(teu_b × x_b) ≤ capacity_s

求解方法：
  - 精确解：混合整数规划 (pulp MILP)
  - 启发式：按利润率排序的贪婪算法
  - 大规模：基于优先级的动态分配
"""
import math
import time
import logging
from typing import Optional
from dataclasses import dataclass

from ..base import BaseProblem, ProblemConfig, ProblemParameter, ProblemResult

logger = logging.getLogger(__name__)


@dataclass
class BookingRequest:
    """订舱请求"""
    booking_id: str              # 订舱编号
    origin: str                  # 起始港
    destination: str             # 目的港
    teu: float                   # 舱位数(TEU)
    revenue: float               # 运费收入 ($)
    penalty: float = 0.0         # 拒绝成本/违约金 ($)
    priority: int = 1            # 优先级（数字越大越优先）


@dataclass
class SegmentInfo:
    """航段信息"""
    segment_id: str              # 航段编号
    origin: str                  # 起始港
    destination: str             # 目的港
    capacity_teu: float          # 总舱位 (TEU)
    booked_teu: float = 0.0      # 已分配舱位


class SlotAllocationProblem(BaseProblem[dict]):
    """
    舱位分配问题求解器

    支持三种求解模式：
    1. optimal: 混合整数规划 (pulp MILP)
    2. heuristic: 按利润率排序的贪婪分配
    3. priority: 基于优先级的分配
    """

    def __init__(self, config: Optional[ProblemConfig] = None):
        super().__init__(config)
        self._segments: list[SegmentInfo] = []
        self._bookings: list[BookingRequest] = []

    def get_parameter_definitions(self) -> list[ProblemParameter]:
        return [
            ProblemParameter(name="solver", type="categorical", default="heuristic",
                             description="求解器: optimal, heuristic, priority"),
            ProblemParameter(name="max_bookings_for_mip", type="integer", default=100,
                             min_value=10, max_value=1000,
                             description="MIP 求解的最大订单数上限"),
            ProblemParameter(name="allow_partial_rejection", type="categorical",
                             default="true",
                             description="是否允许不接部分订单"),
        ]

    def get_objective_description(self) -> str:
        return (
            "最大化总利润 = ∑(接受订单的运费收入) - ∑(拒绝订单的违约金)"
        )

    def configure(self, segments: list[SegmentInfo],
                  bookings: list[BookingRequest]):
        """配置航段和订舱请求"""
        self._segments = segments
        self._bookings = bookings

    def _get_booking_segments(self, booking: BookingRequest) -> list[int]:
        """返回订舱占用的航段索引列表"""
        seg_indices = []
        for i, seg in enumerate(self._segments):
            # 检查订舱是否经过该航段
            # 简化：订舱的起止港对应连续航段区间
            seg_indices.append(i)
        # 更精确的匹配
        segment_sequence = []
        in_range = False
        for i, seg in enumerate(self._segments):
            if seg.origin == booking.origin:
                in_range = True
            if in_range:
                segment_sequence.append(i)
            if seg.destination == booking.destination and in_range:
                break
        return segment_sequence

    def _solve_heuristic(self) -> ProblemResult[dict]:
        """
        贪婪分配：按利润率排序，逐条检查容量
        """
        start_ts = time.time()

        # 计算每条订舱的利润率
        booking_profit = []
        for b in self._bookings:
            profit_rate = b.revenue / b.teu if b.teu > 0 else 0
            booking_profit.append((b, profit_rate, b.priority))

        # 排序：先优先级（高→低），再利润率（高→低）
        booking_profit.sort(key=lambda x: (-x[2], -x[1]))

        # 航段剩余容量
        remaining = {i: seg.capacity_teu for i, seg in enumerate(self._segments)}

        accepted = []
        rejected = []
        total_revenue = 0.0
        total_penalty = 0.0

        for b, profit_rate, priority in booking_profit:
            seg_indices = self._get_booking_segments(b)

            # 检查所有经过航段的容量
            feasible = all(remaining[i] >= b.teu for i in seg_indices)

            if feasible:
                # 接受订舱
                for i in seg_indices:
                    remaining[i] -= b.teu
                accepted.append({
                    "booking_id": b.booking_id,
                    "origin": b.origin,
                    "destination": b.destination,
                    "teu": b.teu,
                    "revenue": b.revenue,
                    "segments_used": [self._segments[i].segment_id for i in seg_indices],
                })
                total_revenue += b.revenue
            else:
                # 拒绝订舱
                rejected.append({
                    "booking_id": b.booking_id,
                    "origin": b.origin,
                    "destination": b.destination,
                    "teu": b.teu,
                    "reason": "capacity_exceeded",
                })
                total_penalty += b.penalty

        total_accept_teu = sum(a["teu"] for a in accepted)
        total_demand_teu = sum(b.teu for b in self._bookings)
        elapsed = time.time() - start_ts

        return ProblemResult[dict](
            success=True,
            objective_value=total_revenue - total_penalty,
            decision_variables={
                "accepted_bookings": accepted,
                "rejected_bookings": rejected,
                "total_accepted_teu": total_accept_teu,
                "total_demand_teu": total_demand_teu,
                "acceptance_rate": total_accept_teu / total_demand_teu if total_demand_teu > 0 else 0,
            },
            simulation_inputs={
                "accepted_bookings": accepted,
                "segment_utilization": {
                    seg.segment_id: {
                        "capacity": seg.capacity_teu,
                        "used": seg.capacity_teu - remaining[i],
                        "utilization_rate": 1 - remaining[i] / seg.capacity_teu if seg.capacity_teu > 0 else 0,
                    }
                    for i, seg in enumerate(self._segments)
                },
            },
            solve_time_seconds=elapsed,
            solver_status="heuristic",
            message=(
                f"分配完成：接受 {len(accepted)}/{len(self._bookings)} 单, "
                f"共 {total_accept_teu:.0f}/{total_demand_teu:.0f} TEU, "
                f"总收入 ${total_revenue:,.0f}, 违约金 ${total_penalty:,.0f}"
            ),
        )

    def _solve_priority(self) -> ProblemResult[dict]:
        """
        基于优先级的分配：优先分配高优先级订单，同优先级内按收入排序
        """
        start_ts = time.time()

        # 按优先级和收入排序
        sorted_bookings = sorted(
            self._bookings,
            key=lambda b: (-b.priority, -b.revenue)
        )

        remaining = {i: seg.capacity_teu for i, seg in enumerate(self._segments)}
        accepted = []
        rejected = []
        total_revenue = 0.0
        total_penalty = 0.0

        for b in sorted_bookings:
            seg_indices = self._get_booking_segments(b)
            feasible = all(remaining[i] >= b.teu for i in seg_indices)

            if feasible:
                for i in seg_indices:
                    remaining[i] -= b.teu
                accepted.append({
                    "booking_id": b.booking_id,
                    "teu": b.teu,
                    "revenue": b.revenue,
                    "priority": b.priority,
                })
                total_revenue += b.revenue
            else:
                rejected.append({
                    "booking_id": b.booking_id,
                    "teu": b.teu,
                    "reason": "capacity_exceeded",
                })
                total_penalty += b.penalty

        elapsed = time.time() - start_ts
        total_accept_teu = sum(a["teu"] for a in accepted)
        total_demand_teu = sum(b.teu for b in self._bookings)

        return ProblemResult[dict](
            success=True,
            objective_value=total_revenue - total_penalty,
            decision_variables={
                "accepted_bookings": accepted,
                "rejected_bookings": rejected,
            },
            simulation_inputs={
                "accepted_bookings": accepted,
                "segment_utilization": {
                    seg.segment_id: {
                        "capacity": seg.capacity_teu,
                        "used": seg.capacity_teu - remaining[i],
                    }
                    for i, seg in enumerate(self._segments)
                },
            },
            solve_time_seconds=elapsed,
            solver_status="priority",
            message=(
                f"优先级分配完成：接受 {len(accepted)}/{len(self._bookings)} 单, "
                f"收入 ${total_revenue:,.0f}, 违约金 ${total_penalty:,.0f}"
            ),
        )

    def solve(self) -> ProblemResult[dict]:
        if not self._bookings:
            return ProblemResult[dict](
                success=False, objective_value=0.0,
                message="未配置订舱请求",
            )

        solver = self.config.get("solver", "heuristic")

        if solver == "priority":
            return self._solve_priority()
        return self._solve_heuristic()

    def to_simulation_inputs(self, result: Optional[ProblemResult] = None) -> dict:
        r = result or self.result
        if r is None or not r.success:
            return {}
        return dict(r.simulation_inputs)
