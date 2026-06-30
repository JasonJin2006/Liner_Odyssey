"""运算器管理 API"""

from fastapi import APIRouter

router = APIRouter()

SAMPLE_OPERATORS = [
    {
        "name": "Route Optimizer",
        "version": "1.0.0",
        "type": "route_optimizer",
        "capabilities": ["航线优化", "挂港顺序调整"],
        "connected": True,
    },
    {
        "name": "Revenue Manager",
        "version": "1.0.0",
        "type": "revenue_manager",
        "capabilities": ["动态定价", "舱位分配"],
        "connected": False,
    },
]


@router.get("")
async def list_operators():
    """列出所有注册的运算器"""
    return {"operators": SAMPLE_OPERATORS, "total": len(SAMPLE_OPERATORS)}
