"""问题注册中心"""
from typing import Optional
from .base import BaseProblem


_registry: dict[str, type[BaseProblem]] = {}


def register_problem(name: str, problem_class: type[BaseProblem]):
    """注册问题"""
    _registry[name] = problem_class


def get_problem(name: str) -> Optional[type[BaseProblem]]:
    """获取问题类"""
    return _registry.get(name)


def list_problems() -> list[str]:
    """列出所有已注册问题"""
    return list(_registry.keys())


def get_problem_description(name: str) -> Optional[dict]:
    """获取问题描述"""
    cls = _registry.get(name)
    if cls is None:
        return None
    # 用默认配置实例化以获取描述
    instance = cls()
    return instance.describe()


def _auto_register():
    """自动导入并注册所有问题求解器"""
    # 尝试导入并注册每个问题，按批次顺序
    problems_to_register = [
        # 第1批：战略与运营
        ("lsndp", "LinerShippingNetworkDesignProblem", "lsndp"),
        ("vessel_deployment", "VesselDeploymentProblem", "vessel_deployment"),
        ("speed_optimization", "SpeedOptimizationProblem", "speed_optimization"),
        ("bunkering_strategy", "BunkeringStrategyProblem", "bunkering_strategy"),
        ("cargo_routing", "CargoRoutingProblem", "cargo_routing"),
        # 第2批：战术
        ("slot_allocation", "SlotAllocationProblem", "slot_allocation"),
        ("empty_container_repositioning", "EmptyContainerRepositioningProblem", "empty_container"),
        ("port_calling", "PortCallingProblem", "port_calling"),
        ("schedule_buffer", "ScheduleBufferProblem", "schedule_buffer"),
        ("emission_control", "EmissionControlProblem", "emission_control"),
        # 第3批：专项
        ("inventory_routing", "InventoryRoutingProblem", "inventory_routing"),
        ("stowage_planning", "StowagePlanningProblem", "stowage_planning"),
        ("crew_scheduling", "CrewSchedulingProblem", "crew_scheduling"),
        ("alliance_collaboration", "AllianceCollaborationProblem", "alliance_collaboration"),
        ("resilience_management", "ResilienceManagementProblem", "resilience_management"),
    ]

    import logging
    logger = logging.getLogger(__name__)

    for name, class_name, module_path in problems_to_register:
        try:
            # 使用 importlib 动态导入
            import importlib
            module = importlib.import_module(
                f".problems.{module_path}", package="liner_odyssey.optimization"
            )
            cls = getattr(module, class_name)
            register_problem(name, cls)
        except (ImportError, AttributeError) as e:
            logger.debug(f"Problem '{name}' not registered: {e}")
