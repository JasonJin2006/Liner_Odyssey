"""Vessel 和 Voyage 领域模型的单元测试"""

from datetime import datetime

import pytest

from liner_odyssey.domain.vessel import (
    Vessel,
    VesselType,
    VesselStatus,
    Voyage,
    VoyageStatus,
)


# ============================================================
# Vessel 基础构造
# ============================================================

class TestVesselConstruction:
    """Vessel 构造和默认值"""

    def test_basic_vessel_construction(self):
        vessel = Vessel(
            imo="IMO1234567",
            name="Test Voyager",
            vessel_type=VesselType.NEW_PANAMAX,
            capacity_teu=14000,
            capacity_ton=160000,
            length_m=366,
            beam_m=48,
            draft_m=15.5,
            design_speed_knots=22,
            max_speed_knots=25,
            min_speed_knots=12,
            fuel_consumption_at_design=150,
            fuel_consumption_at_berth=15,
            fuel_consumption_at_idle=5,
        )
        assert vessel.imo == "IMO1234567"
        assert vessel.name == "Test Voyager"
        assert vessel.vessel_type == VesselType.NEW_PANAMAX
        assert vessel.status == VesselStatus.IN_PORT  # 默认值
        assert vessel.current_speed == 0.0
        assert vessel.total_voyages == 0
        assert vessel.total_distance_nm == 0.0

    def test_vessel_default_slots_from_teu(self):
        """total_slots 未指定时自动推导"""
        vessel = Vessel(
            imo="IMO1", name="T1", vessel_type=VesselType.FEEDER,
            capacity_teu=1000, capacity_ton=10000,
            length_m=100, beam_m=20, draft_m=8,
            design_speed_knots=15, max_speed_knots=18, min_speed_knots=10,
            fuel_consumption_at_design=30, fuel_consumption_at_berth=3,
            fuel_consumption_at_idle=1,
        )
        assert vessel.total_slots == int(1000 * 1.0)  # __post_init__ 推导，默认等于 TEU 容量

    def test_vessel_explicit_slots_kept(self):
        """total_slots 显式传入时不覆盖"""
        vessel = Vessel(
            imo="IMO2", name="T2", vessel_type=VesselType.PANAMAX,
            capacity_teu=5000, capacity_ton=65000,
            length_m=294, beam_m=32.3, draft_m=12,
            design_speed_knots=21, max_speed_knots=24, min_speed_knots=14,
            fuel_consumption_at_design=85, fuel_consumption_at_berth=6,
            fuel_consumption_at_idle=2.5,
            total_slots=6000,
        )
        assert vessel.total_slots == 6000  # 不推导


# ============================================================
# fuel_consumption_at_speed
# ============================================================

class TestFuelConsumption:
    """油耗计算"""

    def test_idle_consumption_at_zero_speed(self):
        vessel = _make_test_vessel()
        assert vessel.fuel_consumption_at_speed(0) == vessel.fuel_consumption_at_idle

    def test_idle_consumption_at_negative_speed(self):
        vessel = _make_test_vessel()
        assert vessel.fuel_consumption_at_speed(-5) == vessel.fuel_consumption_at_idle

    def test_design_speed_consumption(self):
        """设计航速下油耗应该等于design油耗"""
        vessel = _make_test_vessel()
        expected = vessel.fuel_consumption_at_design
        result = vessel.fuel_consumption_at_speed(vessel.design_speed_knots)
        assert result == pytest.approx(expected)

    def test_half_speed_one_eighth_fuel(self):
        """半速航行油耗应该是1/8"""
        vessel = _make_test_vessel()
        result = vessel.fuel_consumption_at_speed(vessel.design_speed_knots / 2)
        expected = vessel.fuel_consumption_at_design / 8
        assert result == pytest.approx(expected)

    def test_cubic_law_exact(self):
        """精确验证立方定律"""
        vessel = _make_test_vessel()
        speed = 15.0
        ratio = (speed / vessel.design_speed_knots) ** 3
        expected = vessel.fuel_consumption_at_design * ratio
        assert vessel.fuel_consumption_at_speed(speed) == pytest.approx(expected)

    def test_very_low_speed_floor_at_idle(self):
        """极低速时油耗不应低于 idle 油耗"""
        vessel = _make_test_vessel()
        speed = 1.0
        # 立方定律: 150*(1/22)^3 ≈ 0.014, 远低于 idle=5
        result = vessel.fuel_consumption_at_speed(speed)
        assert result == vessel.fuel_consumption_at_idle

    def test_speed_higher_than_idle_uses_cubic(self):
        """中高速时立方定律结果 > idle，使用立方结果"""
        vessel = _make_test_vessel()
        speed = vessel.design_speed_knots
        result = vessel.fuel_consumption_at_speed(speed)
        assert result == pytest.approx(vessel.fuel_consumption_at_design)
        assert result > vessel.fuel_consumption_at_idle

    def test_over_max_speed_warns(self, caplog):
        """超过最大航速应发出警告"""
        import logging
        caplog.set_level(logging.WARNING)
        vessel = _make_test_vessel()
        vessel.fuel_consumption_at_speed(vessel.max_speed_knots + 5)
        assert "超过" in caplog.text
        assert vessel.name in caplog.text

    def test_over_max_speed_warn_disabled(self, caplog):
        """关闭超速警告时不应输出"""
        import logging
        caplog.set_level(logging.WARNING)
        vessel = _make_test_vessel()
        vessel.fuel_consumption_at_speed(vessel.max_speed_knots + 5, warn_on_excess=False)
        assert caplog.text == ""


# ============================================================
# transit_time_hours
# ============================================================

class TestTransitTime:
    """航程时间计算"""

    def test_basic_transit_time(self):
        vessel = _make_test_vessel()
        hours = vessel.transit_time_hours(1000, 20)
        assert hours == 50.0

    def test_zero_distance(self):
        vessel = _make_test_vessel()
        assert vessel.transit_time_hours(0, 20) == 0.0

    def test_negative_speed_raises(self):
        vessel = _make_test_vessel()
        with pytest.raises(ValueError, match="航速必须大于 0"):
            vessel.transit_time_hours(100, -5)

    def test_zero_speed_raises(self):
        vessel = _make_test_vessel()
        with pytest.raises(ValueError, match="航速必须大于 0"):
            vessel.transit_time_hours(100, 0)


# ============================================================
# get_effective_capacity
# ============================================================

class TestEffectiveCapacity:
    """有效运力计算"""

    def test_normal_capacity(self):
        vessel = _make_test_vessel()
        assert vessel.get_effective_capacity() == vessel.capacity_teu

    def test_with_season_factor(self):
        vessel = _make_test_vessel()
        result = vessel.get_effective_capacity(season_factor=0.85)
        assert result == pytest.approx(vessel.capacity_teu * 0.85)

    def test_maintenance_reduces_5_percent(self):
        vessel = _make_test_vessel()
        vessel.status = VesselStatus.MAINTENANCE
        result = vessel.get_effective_capacity()
        # 维修时不受季节波动影响，仅减 5%
        assert result == pytest.approx(vessel.capacity_teu * 0.95)

    def test_maintenance_with_season_factor_ignored(self):
        """维修状态忽略 season_factor"""
        vessel = _make_test_vessel()
        vessel.status = VesselStatus.MAINTENANCE
        result = vessel.get_effective_capacity(season_factor=0.5)
        assert result == pytest.approx(vessel.capacity_teu * 0.95)

    def test_laid_up_returns_zero(self):
        vessel = _make_test_vessel()
        vessel.status = VesselStatus.LAID_UP
        assert vessel.get_effective_capacity() == 0.0

    def test_chartered_out_returns_zero(self):
        vessel = _make_test_vessel()
        vessel.status = VesselStatus.CHARTERED_OUT
        assert vessel.get_effective_capacity() == 0.0

    def test_chartered_in_normal(self):
        vessel = _make_test_vessel()
        vessel.status = VesselStatus.CHARTERED_IN
        # CHARTERED_IN 不应该减少运力（租来的船也是运力）
        assert vessel.get_effective_capacity() == vessel.capacity_teu


# ============================================================
# to_dict
# ============================================================

class TestToDict:
    """to_dict 序列化"""

    def test_to_dict_contains_all_required_fields(self):
        vessel = _make_test_vessel()
        d = vessel.to_dict()

        expected_keys = {
            "imo", "name", "vessel_type", "capacity_teu", "capacity_ton",
            "length_m", "beam_m", "draft_m",
            "design_speed_knots", "max_speed_knots", "min_speed_knots",
            "fuel_consumption_at_design", "fuel_consumption_at_berth",
            "fuel_consumption_at_idle",
            "status", "current_port_code", "current_lat", "current_lon",
            "current_speed",
            "total_slots", "reefer_plugs", "total_voyages", "total_distance_nm",
            "charter_rate_per_day",
        }
        assert expected_keys.issubset(d.keys()), f"缺少字段: {expected_keys - d.keys()}"

    def test_to_dict_values_match_vessel(self):
        vessel = _make_test_vessel()
        d = vessel.to_dict()
        assert d["imo"] == vessel.imo
        assert d["vessel_type"] == vessel.vessel_type.value
        assert d["status"] == vessel.status.name
        assert d["total_distance_nm"] == round(vessel.total_distance_nm, 1)


# ============================================================
# Voyage
# ============================================================

class TestVoyage:
    """航次模型"""

    def test_default_status_is_planned(self):
        voyage = Voyage(
            vessel_imo="IMO1234567",
            route_id="AE1",
            voyage_number="V001",
            departure_port="CNSHA",
            departure_time=datetime(2024, 1, 1),
            arrival_port="NLRTM",
        )
        assert voyage.status == VoyageStatus.PLANNED

    def test_is_active_true_when_in_progress(self):
        voyage = Voyage(
            vessel_imo="IMO1", route_id="R1", voyage_number="V1",
            departure_port="CNSHA", departure_time=datetime.now(),
            arrival_port="NLRTM", status=VoyageStatus.IN_PROGRESS,
        )
        assert voyage.is_active
        assert not voyage.is_closed

    def test_is_closed_when_completed(self):
        voyage = Voyage(
            vessel_imo="IMO1", route_id="R1", voyage_number="V1",
            departure_port="CNSHA", departure_time=datetime.now(),
            arrival_port="NLRTM", status=VoyageStatus.COMPLETED,
        )
        assert voyage.is_closed
        assert not voyage.is_active

    def test_is_closed_when_cancelled(self):
        voyage = Voyage(
            vessel_imo="IMO1", route_id="R1", voyage_number="V1",
            departure_port="CNSHA", departure_time=datetime.now(),
            arrival_port="NLRTM", status=VoyageStatus.CANCELLED,
        )
        assert voyage.is_closed
        assert not voyage.is_active

    def test_to_dict(self):
        voyage = Voyage(
            vessel_imo="IMO1", route_id="R1", voyage_number="V1",
            departure_port="CNSHA", departure_time=datetime(2024, 1, 1),
            arrival_port="NLRTM", status=VoyageStatus.COMPLETED,
            loaded_teu=5000, voyage_revenue=1e6, delay_hours=12,
        )
        d = voyage.to_dict()
        assert d["status"] == "COMPLETED"
        assert d["voyage_number"] == "V1"
        assert d["delay_hours"] == 12


# ============================================================
# Speed Strategy
# ============================================================

class TestSpeedStrategy:
    """航速策略管理"""

    def test_default_speed(self):
        """未设置策略时应返回默认值 18.0"""
        vessel = _make_test_vessel()
        assert vessel.get_speed_for_leg(0) == 18.0
        assert vessel.get_speed_for_leg(5) == 18.0

    def test_custom_default_speed(self):
        """get_speed_for_leg 支持自定义默认值"""
        vessel = _make_test_vessel()
        assert vessel.get_speed_for_leg(0, default_speed=20.0) == 20.0

    def test_set_and_get_single_leg(self):
        """设置并获取单个航段的航速"""
        vessel = _make_test_vessel()
        vessel.set_speed_for_leg(2, 22.0)
        assert vessel.get_speed_for_leg(2) == 22.0

    def test_set_and_get_multiple_legs(self):
        """设置多个航段的不同航速"""
        vessel = _make_test_vessel()
        vessel.set_speed_for_leg(0, 20.0)
        vessel.set_speed_for_leg(1, 22.0)
        vessel.set_speed_for_leg(2, 18.5)
        assert vessel.get_speed_for_leg(0) == 20.0
        assert vessel.get_speed_for_leg(1) == 22.0
        assert vessel.get_speed_for_leg(2) == 18.5

    def test_unspecified_leg_returns_default(self):
        """未设置的航段仍然返回默认值"""
        vessel = _make_test_vessel()
        vessel.set_speed_for_leg(0, 20.0)
        # 航段 3 未设置，应返回默认值
        assert vessel.get_speed_for_leg(1) == 18.0
        assert vessel.get_speed_for_leg(3) == 18.0

    def test_clear_speed_strategy(self):
        """清除策略后所有航段恢复默认值"""
        vessel = _make_test_vessel()
        vessel.set_speed_for_leg(0, 22.0)
        vessel.set_speed_for_leg(1, 20.0)
        vessel.clear_speed_strategy()
        assert vessel.get_speed_for_leg(0) == 18.0
        assert vessel.get_speed_for_leg(1) == 18.0
        assert vessel.speed_strategy == {}

    def test_speed_strategy_field_default_empty(self):
        """新创建的 Vessel 的 speed_strategy 应为空字典"""
        vessel = _make_test_vessel()
        assert vessel.speed_strategy == {}

    def test_overwrite_existing_leg_speed(self):
        """覆盖已设置的航段航速"""
        vessel = _make_test_vessel()
        vessel.set_speed_for_leg(0, 20.0)
        assert vessel.get_speed_for_leg(0) == 20.0
        vessel.set_speed_for_leg(0, 24.0)
        assert vessel.get_speed_for_leg(0) == 24.0


# ============================================================
# 辅助函数
# ============================================================

def _make_test_vessel() -> Vessel:
    return Vessel(
        imo="IMO9999999",
        name="Test Vessel",
        vessel_type=VesselType.NEW_PANAMAX,
        capacity_teu=14000,
        capacity_ton=160000,
        length_m=366,
        beam_m=48,
        draft_m=15.5,
        design_speed_knots=22,
        max_speed_knots=25,
        min_speed_knots=12,
        fuel_consumption_at_design=150,
        fuel_consumption_at_berth=15,
        fuel_consumption_at_idle=5,
        total_slots=21000,
        reefer_plugs=800,
    )
