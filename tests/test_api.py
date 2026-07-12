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


class TestAnalysisAPI:
    """优化与 ML 分析 API 测试"""

    @pytest.mark.asyncio
    async def test_optimization_results_expose_world_scenario_defaults(self, client):
        """优化结果列表应暴露当前世界模型和可调场景默认值"""
        resp = await client.get("/api/v1/optimization/results")

        assert resp.status_code == 200
        data = resp.json()
        world = data["world"]

        assert data["total"] >= 10
        assert world["data_mode"] == "sample_with_wpi_ports_and_ais_file"
        assert world["analysis_truth_level"]["production_ready"] is False
        assert world["scenario_defaults"] == {
            "fuel_price_per_ton": 600.0,
            "carbon_price": 90.0,
            "demand_growth_pct": 4.2,
            "congestion_multiplier": 1.0,
            "reliability_target": 0.9,
        }

    @pytest.mark.asyncio
    async def test_run_optimization_accepts_scenario_parameters(self, client):
        """单个优化问题应使用请求体中的场景参数并返回 lineage"""
        scenario = {
            "fuel_price_per_ton": 720,
            "carbon_price": 125,
            "demand_growth_pct": 8.5,
            "congestion_multiplier": 1.4,
            "reliability_target": 0.95,
        }

        resp = await client.post(
            "/api/v1/optimization/run/speed_optimization",
            json={"parameters": scenario},
        )

        assert resp.status_code == 200, resp.text
        data = resp.json()

        assert data["problem"] == "speed_optimization"
        assert data["success"] is True
        assert data["scenario"]["fuel_price_per_ton"] == 720.0
        assert data["scenario"]["carbon_price"] == 125.0
        assert data["scenario"]["demand_growth_pct"] == 8.5
        assert data["scenario"]["congestion_multiplier"] == 1.4
        assert data["scenario"]["reliability_target"] == 0.95
        assert data["scenario"]["demand_multiplier"] == pytest.approx(1.085)
        assert data["lineage"]["scenario"] == data["scenario"]
        assert data["lineage"]["model_class"] == "optimization_solver"
        assert data["world"]["scenario_defaults"]["fuel_price_per_ton"] == 600.0

    @pytest.mark.asyncio
    async def test_run_ml_accepts_scenario_parameters(self, client):
        """单个 ML 预测器应使用同一套场景参数并返回 lineage"""
        scenario = {
            "fuel_price_per_ton": 680,
            "carbon_price": 110,
            "demand_growth_pct": 6,
            "congestion_multiplier": 1.25,
            "reliability_target": 0.92,
        }

        resp = await client.post(
            "/api/v1/ml/run/demand_forecast",
            json={"parameters": scenario},
        )

        assert resp.status_code == 200, resp.text
        data = resp.json()

        assert data["predictor"] == "demand_forecast"
        assert data["success"] is True
        assert data["scenario"]["fuel_price_per_ton"] == 680.0
        assert data["scenario"]["carbon_price"] == 110.0
        assert data["scenario"]["demand_growth_pct"] == 6.0
        assert data["scenario"]["congestion_multiplier"] == 1.25
        assert data["scenario"]["reliability_target"] == 0.92
        assert data["scenario"]["demand_multiplier"] == pytest.approx(1.06)
        assert data["lineage"]["scenario"] == data["scenario"]
        assert data["lineage"]["model_class"] == "lightweight_predictor"

    @pytest.mark.asyncio
    async def test_invalid_scenario_values_fall_back_to_defaults(self, client):
        """无法转为数值的场景参数不应污染默认场景"""
        resp = await client.post(
            "/api/v1/optimization/run/speed_optimization",
            json={"parameters": {"fuel_price_per_ton": "bad", "demand_growth_pct": "7.5"}},
        )

        assert resp.status_code == 200, resp.text
        scenario = resp.json()["scenario"]
        assert scenario["fuel_price_per_ton"] == 600.0
        assert scenario["demand_growth_pct"] == 7.5
        assert scenario["demand_multiplier"] == pytest.approx(1.075)


class TestDataSourceAPI:
    """数据源状态 API 测试"""

    @pytest.mark.asyncio
    async def test_data_source_status_reports_active_sample_loader(self, client):
        """数据源状态应明确当前仍是内置样例，不是生产数据库"""
        resp = await client.get("/api/v1/data-sources")

        assert resp.status_code == 200
        data = resp.json()

        assert data["active_mode"] == "simulation"
        assert data["available_modes"] == ["simulation", "live_ais"]
        assert data["production_ready"] is False
        assert data["active_loader"] == "DataLoader.load_default()"
        assert data["counts"]["ports"] > 0
        assert data["counts"]["vessels"] > 0
        assert data["counts"]["routes"] > 0
        assert data["database"]["configured"] is True
        assert data["database"]["status"] == "configured_not_active"
        assert "<redacted>" in data["database"]["url"]
        assert "raw" in data["external_files"]
        assert "processed" in data["external_files"]
        assert len(data["next_steps"]) >= 3
