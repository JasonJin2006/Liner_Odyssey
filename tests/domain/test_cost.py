"""Cost 领域模型单元测试"""

import pytest
from liner_odyssey.domain.cost import (
    CostBreakdown, CostCalculator,
)


class TestCostBreakdownConstruction:
    """CostBreakdown 构造测试"""

    def test_minimal_construction(self):
        cb = CostBreakdown()
        assert cb.bunker_cost == 0.0
        assert cb.port_charges == 0.0
        assert cb.total_cost == 0.0

    def test_full_construction(self):
        cb = CostBreakdown(
            bunker_cost=50000,
            port_charges=15000,
            canal_dues=10000,
            cargo_handling=8000,
            container_lease=12000,
            vessel_operating=30000,
            charter_hire=20000,
            maintenance=5000,
            administrative=3000,
            insurance=4000,
            overhead=2000,
        )
        assert cb.bunker_cost == 50000
        assert cb.canal_dues == 10000


class TestCostBreakdownProperties:
    """CostBreakdown 属性计算测试"""

    @pytest.fixture
    def cb(self):
        return CostBreakdown(
            bunker_cost=50000,
            port_charges=15000,
            canal_dues=10000,
            cargo_handling=8000,
            container_lease=12000,
            vessel_operating=30000,
            charter_hire=20000,
            maintenance=5000,
            administrative=3000,
            insurance=4000,
            overhead=2000,
        )

    def test_total_voyage_cost(self, cb):
        assert cb.total_voyage_cost == 50000 + 15000 + 10000 + 8000 + 12000

    def test_total_fixed_cost(self, cb):
        assert cb.total_fixed_cost == 30000 + 20000 + 5000

    def test_total_cost(self, cb):
        expected = (50000 + 15000 + 10000 + 8000 + 12000 +
                    30000 + 20000 + 5000 +
                    3000 + 4000 + 2000)
        assert cb.total_cost == expected

    def test_cost_per_teu(self, cb):
        assert cb.cost_per_teu(100) == cb.total_cost / 100

    def test_cost_per_teu_zero_teu(self, cb):
        assert cb.cost_per_teu(0) == 0.0

    def test_cost_per_teu_negative_teu(self, cb):
        assert cb.cost_per_teu(-10) == 0.0

    def test_cost_per_teu_single_teu(self, cb):
        assert cb.cost_per_teu(1) == cb.total_cost

    def test_total_cost_zero(self):
        cb = CostBreakdown()
        assert cb.total_cost == 0.0
        assert cb.cost_per_teu(100) == 0.0

    def test_total_voyage_cost_zero(self):
        cb = CostBreakdown(vessel_operating=50000)
        assert cb.total_voyage_cost == 0.0
        assert cb.total_fixed_cost == 50000

    def test_total_fixed_cost_zero(self):
        cb = CostBreakdown(bunker_cost=50000)
        assert cb.total_fixed_cost == 0.0


class TestCostBreakdownToDict:
    """CostBreakdown.to_dict 测试"""

    def test_to_dict_basic_fields(self):
        cb = CostBreakdown(
            bunker_cost=50000,
            port_charges=15000,
            vessel_operating=30000,
        )
        d = cb.to_dict()
        assert d["bunker"] == 50000
        assert d["total_voyage_cost"] == 65000
        assert d["total_cost"] == 95000

    def test_to_dict_all_keys_present(self):
        cb = CostBreakdown()
        expected_keys = {
            "bunker", "port_charges", "canal_dues",
            "cargo_handling", "container_lease",
            "vessel_operating", "charter_hire", "maintenance",
            "administrative", "insurance", "overhead",
            "total_voyage_cost", "total_fixed_cost", "total_cost",
        }
        assert set(cb.to_dict().keys()) == expected_keys


class TestCalculateVoyageBunkerCost:
    """CostCalculator.calculate_voyage_bunker_cost 测试"""

    def consumption_func(self, speed):
        return 100.0  # tons/day

    def test_normal_case(self):
        cost = CostCalculator.calculate_voyage_bunker_cost(
            distance_nm=4800, speed_knots=20,
            consumption_func=self.consumption_func,
            fuel_price_per_ton=600,
        )
        # 4800nm / 20 knots = 240h = 10 days * 1.1 buffer = 11 days
        # 11 * 100 = 1100 tons * $600 = $660,000
        assert cost == pytest.approx(660000.0, rel=1e-9)

    def test_zero_speed(self):
        cost = CostCalculator.calculate_voyage_bunker_cost(
            distance_nm=4800, speed_knots=0,
            consumption_func=self.consumption_func,
            fuel_price_per_ton=600,
        )
        assert cost == 0.0

    def test_negative_speed(self):
        cost = CostCalculator.calculate_voyage_bunker_cost(
            distance_nm=4800, speed_knots=-10,
            consumption_func=self.consumption_func,
            fuel_price_per_ton=600,
        )
        assert cost == 0.0

    def test_zero_distance(self):
        cost = CostCalculator.calculate_voyage_bunker_cost(
            distance_nm=0, speed_knots=20,
            consumption_func=self.consumption_func,
            fuel_price_per_ton=600,
        )
        assert cost == 0.0

    def test_zero_fuel_price(self):
        cost = CostCalculator.calculate_voyage_bunker_cost(
            distance_nm=4800, speed_knots=20,
            consumption_func=self.consumption_func,
            fuel_price_per_ton=0,
        )
        assert cost == 0.0

    def test_zero_consumption(self):
        def zero_consumption(speed):
            return 0
        cost = CostCalculator.calculate_voyage_bunker_cost(
            distance_nm=4800, speed_knots=20,
            consumption_func=zero_consumption,
            fuel_price_per_ton=600,
        )
        assert cost == 0.0

    def test_custom_buffer(self):
        cost = CostCalculator.calculate_voyage_bunker_cost(
            distance_nm=4800, speed_knots=20,
            consumption_func=self.consumption_func,
            fuel_price_per_ton=600,
            sea_days_buffer=0.2,
        )
        # 10 days * 1.2 = 12 days * 100 * 600 = $720,000
        assert cost == pytest.approx(720000.0, rel=1e-9)

    def test_short_distance(self):
        cost = CostCalculator.calculate_voyage_bunker_cost(
            distance_nm=240, speed_knots=20,
            consumption_func=self.consumption_func,
            fuel_price_per_ton=600,
        )
        # 240nm / 20 = 12h = 0.5 days * 1.1 = 0.55 days
        # 0.55 * 100 * 600 = $33,000
        assert cost == pytest.approx(33000.0, rel=1e-9)


class TestCalculatePortCharges:
    """CostCalculator.calculate_port_charges 测试"""

    def test_normal(self):
        cost = CostCalculator.calculate_port_charges(
            moves=1000, port_charge_per_move=150,
            hours_at_berth=24, berth_charge_per_hour=500,
        )
        assert cost == 1000 * 150 + 24 * 500

    def test_with_pilotage_towage(self):
        cost = CostCalculator.calculate_port_charges(
            moves=500, port_charge_per_move=150,
            hours_at_berth=12, berth_charge_per_hour=500,
            pilotage=2000, towage=3000,
        )
        assert cost == 500 * 150 + 12 * 500 + 2000 + 3000

    def test_zero_moves(self):
        cost = CostCalculator.calculate_port_charges(
            moves=0, port_charge_per_move=150,
            hours_at_berth=24, berth_charge_per_hour=500,
        )
        assert cost == 24 * 500

    def test_zero_hours(self):
        cost = CostCalculator.calculate_port_charges(
            moves=1000, port_charge_per_move=150,
            hours_at_berth=0, berth_charge_per_hour=500,
        )
        assert cost == 1000 * 150

    def test_negative_moves_returns_zero(self):
        cost = CostCalculator.calculate_port_charges(
            moves=-100, port_charge_per_move=150,
            hours_at_berth=24, berth_charge_per_hour=500,
        )
        assert cost == 0.0

    def test_negative_hours_returns_zero(self):
        cost = CostCalculator.calculate_port_charges(
            moves=1000, port_charge_per_move=150,
            hours_at_berth=-10, berth_charge_per_hour=500,
        )
        assert cost == 0.0

    def test_all_zero(self):
        cost = CostCalculator.calculate_port_charges(
            moves=0, port_charge_per_move=150,
            hours_at_berth=0, berth_charge_per_hour=500,
        )
        assert cost == 0.0


class TestCalculateCharterCost:
    """CostCalculator.calculate_charter_cost 测试"""

    def test_normal(self):
        cost = CostCalculator.calculate_charter_cost(daily_rate=20000, days=30)
        assert cost == 600000

    def test_zero_days(self):
        cost = CostCalculator.calculate_charter_cost(daily_rate=20000, days=0)
        assert cost == 0.0

    def test_zero_rate(self):
        cost = CostCalculator.calculate_charter_cost(daily_rate=0, days=30)
        assert cost == 0.0


class TestCalculateVoyageCostBreakdown:
    """CostCalculator.calculate_voyage_cost_breakdown 测试"""

    def consumption_func(self, speed):
        return 100.0

    def test_full_breakdown(self):
        cb = CostCalculator.calculate_voyage_cost_breakdown(
            voyage_days=30,
            distance_nm=9600,
            speed_knots=20,
            moves_count=2000,
            port_hours=48,
            fuel_price=600,
            charter_rate=20000,
            consumption_func=self.consumption_func,
        )
        assert isinstance(cb, CostBreakdown)
        assert cb.bunker_cost > 0
        assert cb.port_charges > 0
        assert cb.charter_hire == 600000
        assert cb.vessel_operating > 0
        assert cb.insurance > 0
        assert cb.overhead > 0

    def test_returns_costbreakdown_type(self):
        cb = CostCalculator.calculate_voyage_cost_breakdown(
            voyage_days=10,
            distance_nm=4800,
            speed_knots=20,
            moves_count=500,
            port_hours=24,
            fuel_price=600,
            charter_rate=20000,
            consumption_func=self.consumption_func,
        )
        assert isinstance(cb, CostBreakdown)

    def test_all_components_present(self):
        cb = CostCalculator.calculate_voyage_cost_breakdown(
            voyage_days=10,
            distance_nm=4800,
            speed_knots=20,
            moves_count=500,
            port_hours=24,
            fuel_price=600,
            charter_rate=20000,
            consumption_func=self.consumption_func,
        )
        assert cb.bunker_cost > 0
        assert cb.port_charges > 0
        assert cb.charter_hire > 0
        assert cb.vessel_operating > 0
