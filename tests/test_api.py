"""API 端到端集成测试"""

import pytest
from httpx import AsyncClient, ASGITransport
from liner_odyssey.api.app import create_app, reset_state


@pytest.fixture(autouse=True)
def reset_global_state():
    """每个测试前重置全局状态，确保测试隔离"""
    reset_state()


@pytest.fixture
def app():
    return create_app()


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


class TestHealthAPI:
    """健康检查 API"""

    @pytest.mark.asyncio
    async def test_health_check(self, client):
        resp = await client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert "version" in data


class TestSimulationAPI:
    """仿真控制 API 集成测试"""

    @pytest.mark.asyncio
    async def test_initial_state(self, client):
        """仿真未初始化时返回 not_initialized"""
        resp = await client.get("/api/v1/simulation/state")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "not_initialized"

    @pytest.mark.asyncio
    async def test_start_simulation(self, client):
        """启动仿真应返回 running 状态"""
        resp = await client.post("/api/v1/simulation/start", json={
            "duration_days": 1,
            "initial_speed": 100,
        })
        assert resp.status_code == 200, f"启动失败: {resp.text}"
        data = resp.json()
        assert data["status"] == "running"
        assert data["process_count"] > 0
        assert "metrics" in data

    @pytest.mark.asyncio
    async def test_double_start(self, client):
        """重复启动应返回 400"""
        await client.post("/api/v1/simulation/start", json={
            "duration_days": 1,
            "initial_speed": 100,
        })
        resp = await client.post("/api/v1/simulation/start", json={
            "duration_days": 1,
            "initial_speed": 100,
        })
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_pause_resume(self, client):
        """暂停和恢复仿真"""
        await client.post("/api/v1/simulation/start", json={
            "duration_days": 30,
            "initial_speed": 50,
        })

        # 暂停
        resp = await client.post("/api/v1/simulation/pause")
        assert resp.status_code == 200
        assert resp.json()["status"] == "paused"

        # 恢复
        resp = await client.post("/api/v1/simulation/resume")
        assert resp.status_code == 200
        assert resp.json()["status"] == "running"

    @pytest.mark.asyncio
    async def test_stop_simulation(self, client):
        """停止仿真"""
        await client.post("/api/v1/simulation/start", json={
            "duration_days": 30,
            "initial_speed": 50,
        })

        resp = await client.post("/api/v1/simulation/stop")
        assert resp.status_code == 200
        assert resp.json()["status"] == "stopped"

    @pytest.mark.asyncio
    async def test_set_speed(self, client):
        """调速"""
        await client.post("/api/v1/simulation/start", json={
            "duration_days": 30,
            "initial_speed": 1,
        })

        resp = await client.post("/api/v1/simulation/speed", json={"speed": 50})
        assert resp.status_code == 200
        assert resp.json()["sim_time"]["speed"] == 50.0

    @pytest.mark.asyncio
    async def test_get_state_during_simulation(self, client):
        """运行中获取状态"""
        await client.post("/api/v1/simulation/start", json={
            "duration_days": 30,
            "initial_speed": 50,
        })

        resp = await client.get("/api/v1/simulation/state")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "running"
        assert "config" in data
        assert "process_count" in data
        assert data["process_count"] >= 20

    @pytest.mark.asyncio
    async def test_pause_before_start(self, client):
        """未启动时暂停应返回 400"""
        resp = await client.post("/api/v1/simulation/pause")
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_stop_before_start(self, client):
        """未启动时停止应返回 400"""
        resp = await client.post("/api/v1/simulation/stop")
        assert resp.status_code == 400


class TestVesselAPI:
    """船舶 API 测试"""

    @pytest.mark.asyncio
    async def test_vessel_list(self, client):
        """获取船舶列表（依赖于 DataLoader 默认数据）"""
        # 注意：路由器注册为 prefix="/api/v1/vessels" + route=""
        # 使用无尾随斜杠的路径
        resp = await client.get("/api/v1/vessels")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] > 0
        assert len(data["vessels"]) > 0


class TestStatisticsAPI:
    """统计 API 测试"""

    @pytest.mark.asyncio
    async def test_global_statistics(self, client):
        """全局统计"""
        resp = await client.get("/api/v1/statistics/global")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_vessels"] > 0
        assert data["total_ports"] > 0
        assert data["total_routes"] > 0
