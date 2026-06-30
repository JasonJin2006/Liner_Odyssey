"""运筹学问题求解器实现"""
# 第1批：战略与运营问题
from .lsndp import LinerShippingNetworkDesignProblem
from .vessel_deployment import VesselDeploymentProblem
from .speed_optimization import SpeedOptimizationProblem
from .bunkering_strategy import BunkeringStrategyProblem
from .cargo_routing import CargoRoutingProblem

# 第2批：战术问题
from .slot_allocation import SlotAllocationProblem
from .empty_container import EmptyContainerRepositioningProblem
from .port_calling import PortCallingProblem
from .schedule_buffer import ScheduleBufferProblem
from .emission_control import EmissionControlProblem

# 第3批：专项问题（待实现）
# from .inventory_routing import InventoryRoutingProblem
# from .stowage_planning import StowagePlanningProblem
# from .crew_scheduling import CrewSchedulingProblem
# from .alliance_collaboration import AllianceCollaborationProblem
# from .resilience_management import ResilienceManagementProblem

__all__ = [
    "LinerShippingNetworkDesignProblem",
    "VesselDeploymentProblem",
    "SpeedOptimizationProblem",
    "BunkeringStrategyProblem",
    "CargoRoutingProblem",
    "SlotAllocationProblem",
    "EmptyContainerRepositioningProblem",
    "PortCallingProblem",
    "ScheduleBufferProblem",
    "EmissionControlProblem",
]
