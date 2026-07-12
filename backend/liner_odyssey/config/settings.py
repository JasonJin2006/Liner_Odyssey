from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    # 应用配置
    APP_NAME: str = "Liner Odyssey"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True

    # 数据库
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/liner_odyssey"
    REDIS_URL: str = "redis://localhost:6379/0"

    # RabbitMQ
    RABBITMQ_URL: str = "amqp://guest:guest@localhost:5672/"

    # gRPC
    GRPC_PORT: int = 50051
    GRPC_MAX_WORKERS: int = 10

    # 仿真
    SIM_DEFAULT_SPEED: float = 1.0  # 默认仿真速度（1=实时）
    SIM_TIME_STEP: float = 1.0 / 60.0  # 连续模拟时间步（小时）
    SIM_EVENT_BUS_SIZE: int = 1000  # 事件总线容量

    # API
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    CORS_ORIGINS: list[str] = ["http://localhost:5173"]

    # 数据路径
    DATA_DIR: Path = Path(__file__).parent.parent.parent.parent / "data"

    # AISStream.io realtime feed
    AISSTREAM_ENABLED: bool = False
    AISSTREAM_API_KEY: str = ""
    AISSTREAM_BOUNDING_BOXES: str = "[[[-90.0, -180.0], [90.0, 180.0]]]"
    AISSTREAM_MESSAGE_TYPES: str = '["PositionReport"]'
    AISSTREAM_MAX_POSITIONS: int = 300
    AISSTREAM_MAX_POSITION_AGE_SECONDS: int = 1800

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}
