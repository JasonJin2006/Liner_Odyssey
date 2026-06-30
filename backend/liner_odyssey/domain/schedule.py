"""班期管理领域模型"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional


@dataclass
class VoyageSchedule:
    """航次班期"""
    voyage_id: str
    route_id: str
    vessel_imo: str
    vessel_name: str

    # 港口轮转
    port_sequence: list[str] = field(default_factory=list)
    planned_arrivals: dict[str, datetime] = field(default_factory=dict)
    planned_departures: dict[str, datetime] = field(default_factory=dict)
    actual_arrivals: dict[str, datetime] = field(default_factory=dict)
    actual_departures: dict[str, datetime] = field(default_factory=dict)

    # 状态
    is_active: bool = True
    is_completed: bool = False
    delay_hours: float = 0.0

    # 航次起止
    start_port: str = ""
    end_port: str = ""
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None

    # 运力利用
    total_capacity_teu: float = 0.0
    booked_teu: float = 0.0
    loaded_teu: float = 0.0

    @property
    def utilization_rate(self) -> float:
        """舱位利用率"""
        if self.total_capacity_teu <= 0:
            return 0.0
        return self.loaded_teu / self.total_capacity_teu

    @classmethod
    def from_dict(cls, data: dict) -> "VoyageSchedule":
        planned_arrivals = {k: datetime.fromisoformat(v) for k, v in data.get("planned_arrivals", {}).items()}
        planned_departures = {k: datetime.fromisoformat(v) for k, v in data.get("planned_departures", {}).items()}
        actual_arrivals = {k: datetime.fromisoformat(v) for k, v in data.get("actual_arrivals", {}).items()}
        actual_departures = {k: datetime.fromisoformat(v) for k, v in data.get("actual_departures", {}).items()}
        return cls(
            voyage_id=data["voyage_id"],
            route_id=data["route_id"],
            vessel_imo=data["vessel_imo"],
            vessel_name=data["vessel_name"],
            port_sequence=data.get("port_sequence", []),
            planned_arrivals=planned_arrivals,
            planned_departures=planned_departures,
            actual_arrivals=actual_arrivals,
            actual_departures=actual_departures,
            is_active=data.get("is_active", True),
            is_completed=data.get("is_completed", False),
            delay_hours=data.get("delay_hours", 0.0),
            start_port=data.get("start_port", ""),
            end_port=data.get("end_port", ""),
            start_time=datetime.fromisoformat(data["start_time"]) if data.get("start_time") else None,
            end_time=datetime.fromisoformat(data["end_time"]) if data.get("end_time") else None,
            total_capacity_teu=data.get("total_capacity_teu", 0.0),
            booked_teu=data.get("booked_teu", 0.0),
            loaded_teu=data.get("loaded_teu", 0.0),
        )

    def delay_at_port(self, port_code: str) -> Optional[float]:
        """计算在某港的延误时间（小时，四舍五入到 1 位小数）"""
        if port_code not in self.actual_departures or port_code not in self.planned_departures:
            return None
        actual = self.actual_departures[port_code]
        planned = self.planned_departures[port_code]
        delta = actual - planned
        return round(delta.total_seconds() / 3600, 1)

    def total_delay_hours(self) -> float:
        """总延误小时数（遍历所有港口，无实际值则视为 0 延误）"""
        total = 0.0
        for p in self.port_sequence:
            planned = self.planned_departures.get(p)
            if planned is None:
                continue
            actual = self.actual_departures.get(p, planned)
            delta = actual - planned
            total += delta.total_seconds() / 3600
        return round(total, 1)

    def to_dict(self) -> dict:
        return {
            "voyage_id": self.voyage_id,
            "route_id": self.route_id,
            "vessel_imo": self.vessel_imo,
            "vessel_name": self.vessel_name,
            "rotation": " → ".join(self.port_sequence) if self.port_sequence else "",
            "port_sequence": self.port_sequence,
            "planned_arrivals": {k: v.isoformat() for k, v in self.planned_arrivals.items()},
            "planned_departures": {k: v.isoformat() for k, v in self.planned_departures.items()},
            "actual_arrivals": {k: v.isoformat() for k, v in self.actual_arrivals.items()},
            "actual_departures": {k: v.isoformat() for k, v in self.actual_departures.items()},
            "is_active": self.is_active,
            "is_completed": self.is_completed,
            "delay_hours": round(self.total_delay_hours(), 1),
            "start_port": self.start_port,
            "end_port": self.end_port,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "total_capacity_teu": self.total_capacity_teu,
            "booked_teu": self.booked_teu,
            "loaded_teu": self.loaded_teu,
            "utilization": round(self.utilization_rate * 100, 1),
            "status": "completed" if self.is_completed else "active",
        }


@dataclass
class ScheduleManager:
    """班期管理器"""
    schedules: dict[str, VoyageSchedule] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict) -> "ScheduleManager":
        raw = data.get("schedules", {})
        schedules = {}
        for vid, sdata in raw.items():
            if isinstance(sdata, dict):
                schedules[vid] = VoyageSchedule.from_dict(sdata)
            else:
                schedules[vid] = sdata
        return cls(schedules=schedules)

    def add_schedule(self, schedule: VoyageSchedule):
        self.schedules[schedule.voyage_id] = schedule

    def get_vessel_schedule(self, vessel_imo: str) -> list[VoyageSchedule]:
        """获取某船舶所有班期"""
        return [s for s in self.schedules.values() if s.vessel_imo == vessel_imo]

    def get_active_schedules(self) -> list[VoyageSchedule]:
        """获取活跃班期"""
        return [s for s in self.schedules.values() if s.is_active and not s.is_completed]

    def detect_schedule_deviation(self, voyage_id: str, threshold_hours: float = 4.0) -> Optional[str]:
        """
        检测班期偏离

        如果实际时间与计划偏差超过阈值，返回原因描述
        """
        sched = self.schedules.get(voyage_id)
        if not sched:
            return None
        for port in sched.port_sequence:
            delay = sched.delay_at_port(port)
            if delay and delay > threshold_hours:
                return f"{port}: 延误 {delay:.1f} 小时"
        return None

    def to_dict(self) -> dict:
        return {
            "schedule_count": len(self.schedules),
            "schedules": {vid: s.to_dict() for vid, s in self.schedules.items()},
        }
