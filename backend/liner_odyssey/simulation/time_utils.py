"""时间处理工具（混合仿真时间管理）"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional, Callable
import math


@dataclass
class SimTime:
    """仿真时间"""
    hours: float = 0.0            # 从仿真开始累计小时数
    speed: float = 1.0            # 仿真速度倍率
    is_paused: bool = False

    @property
    def days(self) -> float:
        """天数"""
        return self.hours / 24.0

    @property
    def weeks(self) -> float:
        """周数"""
        return self.hours / (24.0 * 7.0)

    def advance(self, delta_real_seconds: float):
        """推进仿真时间（连续时间模拟用）"""
        if not self.is_paused:
            self.hours += (delta_real_seconds / 3600.0) * self.speed

    def to_datetime(self, base: datetime) -> datetime:
        """转换为真实时间"""
        return base + timedelta(hours=self.hours)

    def reset(self):
        self.hours = 0.0
        self.is_paused = False

    def to_dict(self) -> dict:
        return {
            "hours": round(self.hours, 2),
            "days": round(self.days, 2),
            "speed": self.speed,
            "is_paused": self.is_paused,
        }


class ContinuousTimeSimulator:
    """
    连续时间模拟器

    用于在离散事件之间进行连续模拟（如船舶位置插值、连续油耗计算）。
    与 SimPy 离散事件引擎配合使用。
    """

    def __init__(self, sim_time: SimTime, tick_interval: float = 1.0 / 60.0):
        self.sim_time = sim_time
        self.tick_interval = tick_interval  # 最小时间步（小时）
        self._processes: dict[str, Callable] = {}
        self._last_tick: Optional[float] = None

    def register_process(self, name: str, process_fn: Callable[[float], None]):
        """
        注册连续进程

        Args:
            name: 进程名称
            process_fn: 处理函数，接收 delta_hours 参数
        """
        self._processes[name] = process_fn

    def remove_process(self, name: str):
        self._processes.pop(name, None)

    def tick(self, current_hours: float) -> list[dict]:
        """
        执行一个模拟节拍

        Returns:
            各进程的执行结果
        """
        if self._last_tick is None:
            self._last_tick = current_hours
            return []

        delta = current_hours - self._last_tick
        self._last_tick = current_hours

        if delta <= 0 or self.sim_time.is_paused:
            return []

        results = []
        for name, process_fn in self._processes.items():
            try:
                result = process_fn(delta)
                if result:
                    results.append({"process": name, "result": result})
            except Exception as e:
                results.append({"process": name, "error": str(e)})

        return results

    def reset(self):
        self._last_tick = None

    def get_position_at_time(
        self,
        start_lat: float, start_lon: float,
        end_lat: float, end_lon: float,
        start_time: float, end_time: float,
        current_time: float,
        speed_knots: float,
    ) -> tuple[float, float]:
        """
        插值计算船舶在某一时刻的位置

        使用球面线性插值 (SLERP) 简化实现
        """
        if current_time <= start_time:
            return start_lat, start_lon
        if current_time >= end_time:
            return end_lat, end_lon

        total_duration = end_time - start_time
        elapsed = current_time - start_time
        ratio = elapsed / total_duration

        # 简化线性插值
        lat = start_lat + (end_lat - start_lat) * ratio
        lon = start_lon + (end_lon - start_lon) * ratio

        return lat, lon

    @staticmethod
    def haversine_distance(lat1: float, lon1: float,
                            lat2: float, lon2: float) -> float:
        """计算两点间大圆距离（海里）"""
        R = 3440.065  # 地球半径（海里）
        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
        c = 2 * math.asin(math.sqrt(a))
        return R * c
