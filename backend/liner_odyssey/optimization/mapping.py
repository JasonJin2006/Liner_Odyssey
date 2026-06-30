"""仿真参数映射工具"""
from dataclasses import dataclass
from typing import Any, Optional
from ..domain.vessel import Vessel
from ..domain.route import Route, Leg


@dataclass
class SimInputBuilder:
    """仿真输入构建器——将求解结果应用到仿真实体上"""

    @staticmethod
    def apply_speed_strategy(
        vessel: Vessel,
        route: Route,
        leg_speeds: dict[int, float],
    ) -> dict[str, Any]:
        """
        将航速策略应用到船舶上

        Args:
            vessel: 目标船舶
            route: 目标航线
            leg_speeds: {leg_index: speed_knots} 映射

        Returns:
            应用的详情
        """
        vessel.clear_speed_strategy()
        for leg_idx, speed in leg_speeds.items():
            vessel.set_speed_for_leg(leg_idx, speed)

        return {
            "vessel_imo": vessel.imo,
            "route_id": route.id,
            "applied_speeds": {
                str(leg_idx): {
                    "speed": speed,
                    "leg": f"{route.legs[leg_idx].origin_port}->{route.legs[leg_idx].destination_port}"
                }
                for leg_idx, speed in leg_speeds.items()
                if leg_idx < len(route.legs)
            }
        }
