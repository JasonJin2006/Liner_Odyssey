"""MetricsCollector 单元测试"""

from liner_odyssey.simulation.metrics import MetricsCollector


class TestMetricsCollector:
    """指标收集器基础功能测试"""

    def test_initial_state(self, metrics_collector):
        """初始状态指标应为零"""
        metrics = metrics_collector.get_all_metrics()
        assert metrics["global"]["total_vessels"] == 0
        assert metrics["global"]["total_teu_transported"] == 0
        assert not metrics["vessels"]
        assert not metrics["ports"]

    def test_record_vessel_arrival(self, metrics_collector):
        """记录到港自动更新船舶和港口指标"""
        metrics_collector.record_vessel_arrival(
            vessel_imo="IMO123", port_code="CNSHA", cargo_teu=1000,
        )
        metrics = metrics_collector.get_all_metrics()

        assert metrics["vessels"]["IMO123"]["total_cargo_discharged"] == 1000
        assert metrics["ports"]["CNSHA"]["total_calls"] == 1
        assert metrics["ports"]["CNSHA"]["total_teu_handled"] == 1000
        assert metrics["global"]["total_teu_transported"] == 1000

    def test_record_vessel_departure(self, metrics_collector):
        """记录离港自动更新装卸量"""
        metrics_collector.record_vessel_departure(
            vessel_imo="IMO123", port_code="CNSHA", cargo_teu=500,
        )
        metrics = metrics_collector.get_all_metrics()
        assert metrics["vessels"]["IMO123"]["total_cargo_loaded"] == 500

    def test_record_voyage_complete(self, metrics_collector):
        """记录航次完成"""
        metrics_collector.record_voyage_complete(
            vessel_imo="IMO123",
            distance_nm=5000,
            sea_hours=250,
            fuel_tons=1000,
        )
        metrics = metrics_collector.get_all_metrics()
        vm = metrics["vessels"]["IMO123"]
        assert vm["total_voyages"] == 1
        assert vm["total_distance_nm"] == 5000
        assert vm["total_sea_hours"] == 250

    def test_record_financial(self, metrics_collector):
        """记录财务数据"""
        metrics_collector.record_financial(revenue=100000, cost=70000)
        metrics = metrics_collector.get_all_metrics()
        assert metrics["global"]["total_revenue"] == 100000
        assert metrics["global"]["total_cost"] == 70000
        assert metrics["global"]["total_profit"] == 30000  # 100000 - 70000

    def test_accumulate_multiple_events(self, metrics_collector):
        """多次事件应累加"""
        for _ in range(3):
            metrics_collector.record_vessel_arrival(
                vessel_imo="IMO123", port_code="CNSHA", cargo_teu=100,
            )
        metrics = metrics_collector.get_all_metrics()
        assert metrics["global"]["total_teu_transported"] == 300
        assert metrics["ports"]["CNSHA"]["total_calls"] == 3

    def test_multiple_vessels_and_ports(self, metrics_collector):
        """多船多港场景"""
        metrics_collector.record_vessel_arrival("IMO1", "CNSHA", 500)
        metrics_collector.record_vessel_arrival("IMO2", "CNNGB", 300)
        metrics_collector.record_vessel_departure("IMO1", "CNSHA", 400)

        metrics = metrics_collector.get_all_metrics()
        assert len(metrics["vessels"]) == 2
        assert len(metrics["ports"]) == 2
        assert metrics["ports"]["CNSHA"]["total_teu_handled"] == 900  # 500 + 400

    def test_vessel_on_time_performance(self, metrics_collector):
        """准班率计算"""
        # 完成 2 个航次，延误 24 小时 = 1 天 -> 准班率为 (2-1)/2 = 50%
        metrics_collector.record_voyage_complete("IMO1", 1000, 50, 100)
        metrics_collector.record_voyage_complete("IMO1", 1000, 50, 100)
        vm = metrics_collector.vessels["IMO1"]
        vm.total_delay_hours = 24
        metrics = metrics_collector.get_all_metrics()
        assert metrics["vessels"]["IMO1"]["on_time_performance"] == 50.0

    def test_global_profit_margin(self, metrics_collector):
        """利润率计算"""
        metrics_collector.record_financial(revenue=200000, cost=150000)
        metrics = metrics_collector.get_all_metrics()
        assert metrics["global"]["profit_margin"] == 25.0  # (200000-150000)/200000*100

    # ========== 新增方法测试 ==========

    def test_record_cargo_loaded(self, metrics_collector):
        """记录装货量"""
        metrics_collector.record_cargo_loaded(
            vessel_imo="IMO123", port_code="CNSHA", teu=800,
        )
        metrics = metrics_collector.get_all_metrics()
        assert metrics["vessels"]["IMO123"]["total_cargo_loaded"] == 800
        assert metrics["ports"]["CNSHA"]["total_teu_handled"] == 800
        assert metrics["global"]["total_teu_transported"] == 800

    def test_record_cargo_discharged(self, metrics_collector):
        """记录卸货量"""
        metrics_collector.record_cargo_discharged(
            vessel_imo="IMO123", port_code="USLAX", teu=600,
        )
        metrics = metrics_collector.get_all_metrics()
        assert metrics["vessels"]["IMO123"]["total_cargo_discharged"] == 600
        assert metrics["ports"]["USLAX"]["total_teu_handled"] == 600
        assert metrics["global"]["total_teu_transported"] == 600

    def test_record_cargo_loaded_and_discharged_accumulate(self, metrics_collector):
        """装货和卸货分别累加"""
        metrics_collector.record_cargo_loaded("IMO1", "CNSHA", 500)
        metrics_collector.record_cargo_discharged("IMO1", "USLAX", 400)
        metrics = metrics_collector.get_all_metrics()
        vm = metrics["vessels"]["IMO1"]
        assert vm["total_cargo_loaded"] == 500
        assert vm["total_cargo_discharged"] == 400
        assert metrics["global"]["total_teu_transported"] == 900  # 500 + 400

    def test_record_cargo_no_side_effects(self, metrics_collector):
        """空调运不应影响无关指标"""
        metrics_collector.record_cargo_loaded("IMO1", "CNSHA", 200)
        metrics = metrics_collector.get_all_metrics()
        assert metrics["ports"]["CNSHA"]["total_calls"] == 0  # 不增加挂靠次数
        assert metrics["vessels"]["IMO1"]["total_voyages"] == 0
