"""问题求解框架"""
from .base import BaseProblem, ProblemConfig, ProblemParameter, ProblemResult, ProblemResult as Result
from .mapping import SimInputBuilder
from .solvers import get_available_solvers, SolverNotAvailableError
from .registry import register_problem, get_problem, list_problems, get_problem_description, _auto_register

# 自动注册所有问题
_auto_register()

__all__ = [
    "BaseProblem",
    "ProblemConfig",
    "ProblemParameter",
    "ProblemResult",
    "Result",
    "SimInputBuilder",
    "get_available_solvers",
    "SolverNotAvailableError",
    "register_problem",
    "get_problem",
    "list_problems",
    "get_problem_description",
    "problems",
]
