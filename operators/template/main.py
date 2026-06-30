"""
运算器模板 - 快速创建新运算器的起点

使用方法：
1. 复制此目录，重命名为你的运算器名称
2. 修改 operator.py 中的业务逻辑
3. 启动后向仿真核心注册即可
"""

import asyncio
import logging

from .operator import TemplateOperator
from operator.base import OperatorInfo

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def main():
    """启动运算器"""
    info = OperatorInfo(
        name="TemplateOperator",
        version="0.1.0",
        description="运算器模板",
        operator_type="template",
        capabilities=["示例能力"],
        endpoint="localhost:50052",
    )

    operator = TemplateOperator(info)
    await operator.initialize()

    logger.info(f"运算器 {info.name} v{info.version} 已启动")
    logger.info(f"类型: {info.operator_type}")
    logger.info(f"能力: {', '.join(info.capabilities)}")

    # 保持运行
    try:
        while True:
            await asyncio.sleep(1)
    except KeyboardInterrupt:
        logger.info("运算器停止")
        await operator.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
