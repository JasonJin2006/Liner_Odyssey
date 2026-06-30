"""Revenue 领域模型单元测试"""

import pytest
from liner_odyssey.domain.revenue import (
    RevenueBreakdown, RevenueCalculator,
)


class TestRevenueBreakdownConstruction:
    """RevenueBreakdown 构造测试"""

    def test_minimal_construction(self):
        rb = RevenueBreakdown()
        assert rb.ocean_freight == 0.0
        assert rb.total_revenue == 0.0

    def test_full_construction(self):
        rb = RevenueBreakdown(
            ocean_freight=50000,
            thc_origin=5000,
            thc_destination=5000,
            bunker_surcharge=3000,
            currency_surcharge=1000,
            peak_season_surcharge=2000,
            congestion_surcharge=1500,
            war_risk_surcharge=500,
            security_surcharge=300,
            demurrage_income=2000,
            detention_income=1000,
            documentation_fee=500,
        )
        assert rb.ocean_freight == 50000
        assert rb.war_risk_surcharge == 500


class TestRevenueBreakdownProperties:
    """RevenueBreakdown 属性测试"""

    @pytest.fixture
    def rb(self):
        return RevenueBreakdown(
            ocean_freight=50000,
            thc_origin=5000,
            thc_destination=5000,
            bunker_surcharge=3000,
            currency_surcharge=1000,
            peak_season_surcharge=2000,
            congestion_surcharge=1500,
            war_risk_surcharge=500,
            security_surcharge=300,
            demurrage_income=2000,
            detention_income=1000,
            documentation_fee=500,
        )

    def test_total_freight(self, rb):
        expected = (50000 + 5000 + 5000 + 3000 + 1000 + 2000 + 1500 + 500 + 300)
        assert rb.total_freight == expected

    def test_total_revenue(self, rb):
        expected = (50000 + 5000 + 5000 + 3000 + 1000 + 2000 + 1500 + 500 + 300
                    + 2000 + 1000 + 500)
        assert rb.total_revenue == expected

    def test_total_revenue_with_only_freight(self):
        rb = RevenueBreakdown(ocean_freight=10000)
        assert rb.total_revenue == 10000

    def test_total_freight_larger_than_total_revenue(self):
        """如果 demurrage/detention 为负，total_freight 可能大于 total_revenue"""
        rb = RevenueBreakdown(ocean_freight=10000, demurrage_income=-500)
        assert rb.total_freight == 10000
        assert rb.total_revenue == 9500


class TestRevenueBreakdownToDict:
    """RevenueBreakdown.to_dict 测试"""

    def test_to_dict_basic(self):
        rb = RevenueBreakdown(ocean_freight=50000, thc_origin=5000, thc_destination=5000)
        d = rb.to_dict()
        assert d["ocean_freight"] == 50000
        assert d["total_freight"] == 60000
        assert d["total_revenue"] == 60000

    def test_to_dict_surcharges_nested(self):
        rb = RevenueBreakdown(
            bunker_surcharge=3000, war_risk_surcharge=500, security_surcharge=300,
        )
        d = rb.to_dict()
        assert d["surcharges"]["baf"] == 3000
        assert d["surcharges"]["war_risk"] == 500
        assert d["surcharges"]["security"] == 300

    def test_to_dict_other_nested(self):
        rb = RevenueBreakdown(
            demurrage_income=2000, detention_income=1000, documentation_fee=500,
        )
        d = rb.to_dict()
        assert d["other"]["demurrage"] == 2000
        assert d["other"]["documentation_fee"] == 500

    def test_to_dict_all_keys_present(self):
        rb = RevenueBreakdown()
        d = rb.to_dict()
        expected_keys = {
            "ocean_freight", "thc_origin", "thc_destination",
            "surcharges", "other",
            "total_freight", "total_revenue",
        }
        assert set(d.keys()) == expected_keys
        assert "baf" in d["surcharges"]
        assert "war_risk" in d["surcharges"]
        assert "demurrage" in d["other"]
        assert "documentation_fee" in d["other"]


class TestCalculateOceanFreight:
    """RevenueCalculator.calculate_ocean_freight 测试"""

    def test_normal(self):
        freight = RevenueCalculator.calculate_ocean_freight(teu=100, rate_per_teu=1500)
        assert freight == 150000

    def test_with_contract_discount(self):
        freight = RevenueCalculator.calculate_ocean_freight(
            teu=100, rate_per_teu=1500, contract_discount=0.1,
        )
        assert freight == 135000

    def test_zero_teu(self):
        freight = RevenueCalculator.calculate_ocean_freight(teu=0, rate_per_teu=1500)
        assert freight == 0.0

    def test_negative_teu(self):
        freight = RevenueCalculator.calculate_ocean_freight(teu=-100, rate_per_teu=1500)
        assert freight == 0.0

    def test_zero_rate(self):
        freight = RevenueCalculator.calculate_ocean_freight(teu=100, rate_per_teu=0)
        assert freight == 0.0

    def test_full_discount(self):
        freight = RevenueCalculator.calculate_ocean_freight(
            teu=100, rate_per_teu=1500, contract_discount=1.0,
        )
        assert freight == 0.0

    def test_discount_capped_at_1(self):
        freight = RevenueCalculator.calculate_ocean_freight(
            teu=100, rate_per_teu=1500, contract_discount=1.5,
        )
        assert freight == 0.0

    def test_discount_floor_at_0(self):
        freight = RevenueCalculator.calculate_ocean_freight(
            teu=100, rate_per_teu=1500, contract_discount=-0.5,
        )
        assert freight == 150000  # 等同于 0 discount

    def test_base_rates_defined(self):
        assert "ASIA_EUROPE" in RevenueCalculator.BASE_FREIGHT_RATES
        assert RevenueCalculator.BASE_FREIGHT_RATES["ASIA_EUROPE"] == 1500


class TestCalculateBunkerSurcharge:
    """RevenueCalculator.calculate_bunker_surcharge 测试"""

    def test_normal_increase(self):
        surcharge = RevenueCalculator.calculate_bunker_surcharge(
            teu=100, base_bunker_price=400, current_bunker_price=600,
        )
        # ratio = 1.5, surcharge = 100 * 100 * (1.5 - 1.0) = 5000
        assert surcharge == 5000.0

    def test_no_increase(self):
        surcharge = RevenueCalculator.calculate_bunker_surcharge(
            teu=100, base_bunker_price=400, current_bunker_price=400,
        )
        assert surcharge == 0.0

    def test_price_decrease(self):
        surcharge = RevenueCalculator.calculate_bunker_surcharge(
            teu=100, base_bunker_price=400, current_bunker_price=300,
        )
        assert surcharge == 0.0

    def test_zero_base_price(self):
        surcharge = RevenueCalculator.calculate_bunker_surcharge(
            teu=100, base_bunker_price=0, current_bunker_price=600,
        )
        assert surcharge == 0.0

    def test_negative_base_price(self):
        surcharge = RevenueCalculator.calculate_bunker_surcharge(
            teu=100, base_bunker_price=-100, current_bunker_price=600,
        )
        assert surcharge == 0.0

    def test_zero_current_price(self):
        surcharge = RevenueCalculator.calculate_bunker_surcharge(
            teu=100, base_bunker_price=400, current_bunker_price=0,
        )
        assert surcharge == 0.0

    def test_negative_current_price(self):
        surcharge = RevenueCalculator.calculate_bunker_surcharge(
            teu=100, base_bunker_price=400, current_bunker_price=-100,
        )
        assert surcharge == 0.0

    def test_custom_rate(self):
        surcharge = RevenueCalculator.calculate_bunker_surcharge(
            teu=100, base_bunker_price=400, current_bunker_price=600,
            surcharge_base_rate=200,
        )
        # ratio = 1.5, surcharge = 100 * 200 * (1.5 - 1.0) = 10000
        assert surcharge == 10000.0

    def test_zero_teu(self):
        surcharge = RevenueCalculator.calculate_bunker_surcharge(
            teu=0, base_bunker_price=400, current_bunker_price=600,
        )
        assert surcharge == 0.0


class TestCalculatePeakSeasonSurcharge:
    """RevenueCalculator.calculate_peak_season_surcharge 测试"""

    def test_peak_season(self):
        surcharge = RevenueCalculator.calculate_peak_season_surcharge(
            teu=100, is_peak_season=True,
        )
        assert surcharge == 30000.0

    def test_not_peak_season(self):
        surcharge = RevenueCalculator.calculate_peak_season_surcharge(
            teu=100, is_peak_season=False,
        )
        assert surcharge == 0.0

    def test_custom_rate(self):
        surcharge = RevenueCalculator.calculate_peak_season_surcharge(
            teu=100, is_peak_season=True, pss_rate=500,
        )
        assert surcharge == 50000.0

    def test_zero_teu(self):
        surcharge = RevenueCalculator.calculate_peak_season_surcharge(
            teu=0, is_peak_season=True,
        )
        assert surcharge == 0.0


class TestCalculatePortCongestionSurcharge:
    """RevenueCalculator.calculate_port_congestion_surcharge 测试"""

    def test_congested(self):
        surcharge = RevenueCalculator.calculate_port_congestion_surcharge(
            teu=100, congestion_factor=2.0,
        )
        assert surcharge == 100 * (2.0 - 1.0) * 100  # 10000

    def test_normal_factor(self):
        surcharge = RevenueCalculator.calculate_port_congestion_surcharge(
            teu=100, congestion_factor=1.0,
        )
        assert surcharge == 0.0

    def test_below_normal(self):
        surcharge = RevenueCalculator.calculate_port_congestion_surcharge(
            teu=100, congestion_factor=0.5,
        )
        assert surcharge == 0.0

    def test_negative_base_rate(self):
        surcharge = RevenueCalculator.calculate_port_congestion_surcharge(
            teu=100, congestion_factor=2.0, base_rate=-100,
        )
        assert surcharge == 0.0

    def test_zero_base_rate(self):
        surcharge = RevenueCalculator.calculate_port_congestion_surcharge(
            teu=100, congestion_factor=2.0, base_rate=0,
        )
        assert surcharge == 0.0

    def test_custom_base_rate(self):
        surcharge = RevenueCalculator.calculate_port_congestion_surcharge(
            teu=100, congestion_factor=2.0, base_rate=200,
        )
        assert surcharge == 100 * (2.0 - 1.0) * 200


class TestCalculateVoyageRevenue:
    """RevenueCalculator.calculate_voyage_revenue 测试"""

    class MockCargo:
        def __init__(self, teu_required, freight_rate_per_teu):
            self.teu_required = teu_required
            self.freight_rate_per_teu = freight_rate_per_teu

    class MockBooking:
        def __init__(self, teu, rate):
            self.cargo = TestCalculateVoyageRevenue.MockCargo(teu, rate)

    @pytest.fixture
    def bookings(self):
        return [
            self.MockBooking(100, 1500),
            self.MockBooking(50, 2000),
        ]

    def test_calculates_ocean_freight(self, bookings):
        revenue = RevenueCalculator.calculate_voyage_revenue(bookings)
        assert revenue.ocean_freight == 100 * 1500 + 50 * 2000

    def test_calculates_thc(self, bookings):
        revenue = RevenueCalculator.calculate_voyage_revenue(bookings)
        total_teu = 100 + 50
        assert revenue.thc_origin == total_teu * 200
        assert revenue.thc_destination == total_teu * 200

    def test_custom_thc_rate(self, bookings):
        revenue = RevenueCalculator.calculate_voyage_revenue(
            bookings, thc_rate_per_teu=300,
        )
        assert revenue.thc_origin == 150 * 300
        assert revenue.thc_destination == 150 * 300

    def test_peak_season_adds_pss(self, bookings):
        revenue = RevenueCalculator.calculate_voyage_revenue(bookings, is_peak_season=True)
        assert revenue.peak_season_surcharge > 0

    def test_not_peak_season_no_pss(self, bookings):
        revenue = RevenueCalculator.calculate_voyage_revenue(bookings, is_peak_season=False)
        assert revenue.peak_season_surcharge == 0.0

    def test_calculates_baf(self, bookings):
        revenue = RevenueCalculator.calculate_voyage_revenue(
            bookings, current_bunker_price=600, base_bunker_price=400,
        )
        assert revenue.bunker_surcharge > 0

    def test_empty_bookings(self):
        revenue = RevenueCalculator.calculate_voyage_revenue([])
        assert revenue.ocean_freight == 0.0
        assert revenue.total_revenue == 0.0


class TestCalculateProfit:
    """RevenueCalculator.calculate_profit 测试"""

    class MockCost:
        total_cost = 100000

    def test_profitable(self):
        revenue = RevenueBreakdown(ocean_freight=200000)
        result = RevenueCalculator.calculate_profit(revenue, self.MockCost())
        assert result["revenue"] == 200000
        assert result["cost"] == 100000
        assert result["profit"] == 100000
        assert result["margin_percent"] == 50.0

    def test_break_even(self):
        revenue = RevenueBreakdown(ocean_freight=100000)
        cost = self.MockCost()
        cost.total_cost = 100000
        result = RevenueCalculator.calculate_profit(revenue, cost)
        assert result["profit"] == 0.0
        assert result["margin_percent"] == 0.0

    def test_loss(self):
        revenue = RevenueBreakdown(ocean_freight=50000)
        result = RevenueCalculator.calculate_profit(revenue, self.MockCost())
        assert result["profit"] == -50000
        assert result["margin_percent"] == -100.0

    def test_zero_revenue(self):
        revenue = RevenueBreakdown()
        cost = self.MockCost()
        cost.total_cost = 50000
        result = RevenueCalculator.calculate_profit(revenue, cost)
        assert result["profit"] == -50000
        assert result["margin_percent"] == 0.0  # 0 revenue → 0 margin

    def test_zero_cost(self):
        revenue = RevenueBreakdown(ocean_freight=100000)
        cost = self.MockCost()
        cost.total_cost = 0
        result = RevenueCalculator.calculate_profit(revenue, cost)
        assert result["profit"] == 100000
        assert result["margin_percent"] == 100.0

    def test_result_keys(self):
        revenue = RevenueBreakdown(ocean_freight=100000)
        result = RevenueCalculator.calculate_profit(revenue, self.MockCost())
        assert set(result.keys()) == {"revenue", "cost", "profit", "margin_percent"}
