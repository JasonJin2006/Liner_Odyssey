"""Bunker 领域模型单元测试"""

import pytest
from datetime import datetime, timedelta
from liner_odyssey.domain.bunker import (
    FuelType, BunkerPrice, BunkerTank, BunkerManagement,
)


class TestFuelType:
    """FuelType 枚举测试"""

    def test_types_have_values(self):
        assert FuelType.VLSFO.value == "VLSFO"
        assert FuelType.HFO.value == "HFO"
        assert FuelType.MGO.value == "MGO"
        assert FuelType.LNG.value == "LNG"
        assert FuelType.METHANOL.value == "甲醇"

    def test_type_values_are_unique(self):
        values = [t.value for t in FuelType]
        assert len(values) == len(set(values))


class TestBunkerPriceConstruction:
    """BunkerPrice 构造测试"""

    def test_minimal_construction(self):
        bp = BunkerPrice(port_code="SGSIN", fuel_type=FuelType.VLSFO, price_per_ton=600)
        assert bp.port_code == "SGSIN"
        assert bp.fuel_type == FuelType.VLSFO
        assert bp.price_per_ton == 600
        assert bp.available is True
        assert bp.updated_at is not None

    def test_full_construction(self):
        dt = datetime(2026, 6, 26, 12, 0, 0)
        bp = BunkerPrice(
            port_code="NLRTM", fuel_type=FuelType.MGO,
            price_per_ton=850, available=True,
            updated_at=dt,
        )
        assert bp.available is True
        assert bp.updated_at == dt

    def test_unavailable_price(self):
        bp = BunkerPrice(port_code="CNSHA", fuel_type=FuelType.HFO,
                         price_per_ton=0, available=False)
        assert bp.available is False


class TestBunkerPriceToDict:
    """BunkerPrice.to_dict 测试"""

    def test_to_dict_basic(self):
        dt = datetime(2026, 6, 26, 12, 0, 0)
        bp = BunkerPrice(port_code="SGSIN", fuel_type=FuelType.VLSFO,
                         price_per_ton=600, available=True, updated_at=dt)
        d = bp.to_dict()
        assert d["port"] == "SGSIN"
        assert d["fuel_type"] == "VLSFO"
        assert d["price"] == 600
        assert d["available"] is True
        assert d["updated_at"] == "2026-06-26T12:00:00"

    def test_to_dict_all_keys_present(self):
        dt = datetime(2026, 6, 26, 12, 0, 0)
        bp = BunkerPrice(port_code="SGSIN", fuel_type=FuelType.VLSFO,
                         price_per_ton=600, updated_at=dt)
        expected_keys = {"port", "fuel_type", "price", "available", "updated_at"}
        assert set(bp.to_dict().keys()) == expected_keys


class TestBunkerTankConstruction:
    """BunkerTank 构造测试"""

    def test_minimal_construction(self):
        tank = BunkerTank(
            fuel_type=FuelType.VLSFO,
            capacity_tons=2000,
            current_level_tons=1500,
            min_operating_level=200,
        )
        assert tank.fuel_type == FuelType.VLSFO
        assert tank.capacity_tons == 2000
        assert tank.current_level_tons == 1500
        assert tank.min_operating_level == 200

    def test_different_fuel_types(self):
        for ft in FuelType:
            tank = BunkerTank(ft, capacity_tons=1000, current_level_tons=500,
                              min_operating_level=100)
            assert tank.fuel_type == ft


class TestBunkerTankProperties:
    """BunkerTank 属性测试"""

    @pytest.fixture
    def tank(self):
        return BunkerTank(FuelType.VLSFO, 2000, 1500, 200)

    def test_fill_ratio(self, tank):
        assert tank.fill_ratio == 1500 / 2000

    def test_fill_ratio_zero_capacity(self):
        tank = BunkerTank(FuelType.VLSFO, 0, 0, 0)
        assert tank.fill_ratio == 0.0

    def test_can_bunker_true_when_not_full(self, tank):
        assert tank.can_bunker is True

    def test_can_bunker_false_when_full(self):
        tank = BunkerTank(FuelType.VLSFO, 2000, 2000, 200)
        assert tank.can_bunker is False

    def test_bunker_space(self, tank):
        assert tank.bunker_space() == 500

    def test_bunker_space_zero_when_full(self):
        tank = BunkerTank(FuelType.VLSFO, 2000, 2000, 200)
        assert tank.bunker_space() == 0.0


class TestBunkerTankOperations:
    """BunkerTank 操作测试"""

    @pytest.fixture
    def tank(self):
        return BunkerTank(FuelType.VLSFO, 2000, 1500, 200)

    def test_consume_normal(self, tank):
        result = tank.consume(300)
        assert result == 300
        assert tank.current_level_tons == 1200

    def test_consume_exceeds_available(self, tank):
        result = tank.consume(2000)  # 只需要 1500-200=1300
        assert result == 1300
        assert tank.current_level_tons == 200  # 停在最低操作油量

    def test_consume_exact_available(self, tank):
        result = tank.consume(1300)
        assert result == 1300
        assert tank.current_level_tons == 200

    def test_consume_zero(self, tank):
        result = tank.consume(0)
        assert result == 0.0
        assert tank.current_level_tons == 1500

    def test_consume_negative(self, tank):
        """负数消耗量返回0"""
        result = tank.consume(-100)
        assert result == 0.0
        assert tank.current_level_tons == 1500

    def test_consume_below_min_operating_level(self, tank):
        """低于最低操作油量时无法消耗"""
        tank.current_level_tons = 150
        result = tank.consume(100)
        assert result == 0.0  # 150-200 < 0, available = 0
        assert tank.current_level_tons == 150

    def test_refill_normal(self, tank):
        result = tank.refill(300)
        assert result == 300
        assert tank.current_level_tons == 1800

    def test_refill_exceeds_capacity(self, tank):
        result = tank.refill(1000)
        assert result == 500
        assert tank.current_level_tons == 2000

    def test_refill_full_tank(self):
        tank = BunkerTank(FuelType.VLSFO, 2000, 2000, 200)
        result = tank.refill(100)
        assert result == 0.0
        assert tank.current_level_tons == 2000

    def test_consume_and_refill_cycle(self, tank):
        tank.consume(500)
        assert tank.current_level_tons == 1000
        tank.refill(500)
        assert tank.current_level_tons == 1500


class TestBunkerManagementConstruction:
    """BunkerManagement 构造测试"""

    def test_minimal_construction(self):
        mgmt = BunkerManagement(vessel_imo="IMO9876543")
        assert mgmt.vessel_imo == "IMO9876543"
        assert len(mgmt.tanks) == 0
        assert mgmt.last_bunker_port is None

    def test_with_tanks(self):
        tanks = [
            BunkerTank(FuelType.VLSFO, 2000, 1500, 200),
            BunkerTank(FuelType.MGO, 500, 300, 50),
        ]
        mgmt = BunkerManagement(vessel_imo="IMO1", tanks=tanks)
        assert len(mgmt.tanks) == 2

    def test_total_fuel_onboard(self):
        tanks = [
            BunkerTank(FuelType.VLSFO, 2000, 1500, 200),
            BunkerTank(FuelType.MGO, 500, 300, 50),
        ]
        mgmt = BunkerManagement(vessel_imo="IMO1", tanks=tanks)
        assert mgmt.total_fuel_onboard() == 1800

    def test_total_capacity(self):
        tanks = [
            BunkerTank(FuelType.VLSFO, 2000, 1500, 200),
            BunkerTank(FuelType.MGO, 500, 300, 50),
        ]
        mgmt = BunkerManagement(vessel_imo="IMO1", tanks=tanks)
        assert mgmt.total_capacity() == 2500

    def test_total_onboard_empty(self):
        mgmt = BunkerManagement(vessel_imo="IMO1")
        assert mgmt.total_fuel_onboard() == 0.0


class TestBunkerManagementReachability:
    """BunkerManagement.can_reach_next_port 测试"""

    @pytest.fixture
    def mgmt(self):
        tank = BunkerTank(FuelType.VLSFO, 2000, 1500, 200)
        return BunkerManagement(vessel_imo="IMO1", tanks=[tank])

    def consumption_func(self, speed):
        """模拟油耗: 20 knots → 100 tons/day"""
        return 100.0 if speed >= 0 else 0

    def test_can_reach_short_distance(self, mgmt):
        assert mgmt.can_reach_next_port(500, 20, self.consumption_func) is True

    def test_cannot_reach_extreme_distance(self, mgmt):
        assert mgmt.can_reach_next_port(50000, 20, self.consumption_func) is False

    def test_zero_speed_returns_false(self, mgmt):
        assert mgmt.can_reach_next_port(500, 0, self.consumption_func) is False

    def test_negative_speed_returns_false(self, mgmt):
        assert mgmt.can_reach_next_port(500, -10, self.consumption_func) is False

    def test_zero_distance_returns_false(self, mgmt):
        assert mgmt.can_reach_next_port(0, 20, self.consumption_func) is False

    def test_safety_margin_applied(self, mgmt):
        """15% 安全裕度: 能到的距离有限"""
        # 1500吨可用，100吨/天，安全裕度15%
        # max_hours = (1500 / 100 * 24) / 1.15 ≈ 313 小时
        # max_distance = 313 * 20 ≈ 6260 nm
        assert mgmt.can_reach_next_port(6000, 20, self.consumption_func) is True
        assert mgmt.can_reach_next_port(7000, 20, self.consumption_func) is False

    def test_zero_consumption(self, mgmt):
        """无油耗时默认能到"""
        def zero_consumption(speed):
            return 0
        assert mgmt.can_reach_next_port(10000, 20, zero_consumption) is True


class TestBunkerManagementBunkeringDecision:
    """BunkerManagement.bunkering_decision 测试"""

    @pytest.fixture
    def mgmt(self):
        tank = BunkerTank(FuelType.VLSFO, 2000, 400, 200)
        return BunkerManagement(vessel_imo="IMO1", tanks=[tank])

    def test_recommends_bunkering_when_low(self, mgmt):
        """填充率 < 0.3 时建议加油"""
        prices = [BunkerPrice("SGSIN", FuelType.VLSFO, 600)]
        advice = mgmt.bunkering_decision(prices)
        assert len(advice) == 1
        assert advice[0]["recommended_port"] == "SGSIN"
        assert advice[0]["tank_fuel_type"] == "VLSFO"

    def test_no_advice_when_sufficient_fuel(self):
        tank = BunkerTank(FuelType.VLSFO, 2000, 1500, 200)  # fill_ratio=0.75
        mgmt = BunkerManagement(vessel_imo="IMO1", tanks=[tank])
        prices = [BunkerPrice("SGSIN", FuelType.VLSFO, 600)]
        advice = mgmt.bunkering_decision(prices)
        assert len(advice) == 0

    def test_picks_cheapest_port(self):
        tank = BunkerTank(FuelType.VLSFO, 2000, 400, 200)
        mgmt = BunkerManagement(vessel_imo="IMO1", tanks=[tank])
        prices = [
            BunkerPrice("CNSHA", FuelType.VLSFO, 700),
            BunkerPrice("SGSIN", FuelType.VLSFO, 600),
            BunkerPrice("NLRTM", FuelType.VLSFO, 650),
        ]
        advice = mgmt.bunkering_decision(prices)
        assert advice[0]["recommended_port"] == "SGSIN"
        assert advice[0]["price_per_ton"] == 600

    def test_no_matching_fuel_type(self, mgmt):
        """没有匹配的燃油类型时无建议"""
        prices = [BunkerPrice("SGSIN", FuelType.MGO, 800)]
        advice = mgmt.bunkering_decision(prices)
        assert len(advice) == 0

    def test_no_prices_available(self, mgmt):
        advice = mgmt.bunkering_decision([])
        assert len(advice) == 0

    def test_advice_structure(self, mgmt):
        prices = [BunkerPrice("SGSIN", FuelType.VLSFO, 600)]
        advice = mgmt.bunkering_decision(prices)
        expected_keys = {
            "tank_fuel_type", "recommended_port",
            "current_level", "to_bunker", "price_per_ton",
        }
        assert set(advice[0].keys()) == expected_keys
