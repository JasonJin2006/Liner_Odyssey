"""求解器工厂——封装常用优化求解器"""
import logging
from typing import Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


class SolverNotAvailableError(Exception):
    """求解器不可用"""
    pass


def get_available_solvers() -> list[str]:
    """检查可用的求解器"""
    available = ["bruteforce", "greedy"]
    try:
        import scipy
        available.append("scipy")
    except ImportError:
        pass
    try:
        import pulp
        available.append("pulp")
    except ImportError:
        pass
    try:
        import ortools
        available.append("ortools")
    except ImportError:
        pass
    try:
        import cvxpy
        available.append("cvxpy")
    except ImportError:
        pass
    return available
