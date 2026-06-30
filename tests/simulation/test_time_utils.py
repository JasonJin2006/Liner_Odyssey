"""SimTime / ContinuousTimeSimulator 单元测试"""

import math
from datetime import datetime, timedelta

from liner_odyssey.simulation.time_utils import SimTime, ContinuousTimeSimulator
import pytest


class TestSimTime:
    """仿真时间管理测试"""

    def test_initial_state(self):
        """初始状态"""
        t = SimTime()
        assert t.hours == 0.0
        assert t.speed == 1.0
        assert not t.is_paused

    def test_advance_normal(self):
        """正常推进"""
        t = SimTime()
        t.advance(3600)  # 1 小时真实时间
        assert t.hours == 1.0

    def test_advance_with_speed(self):
        """推进受速度倍率影响"""
        t = SimTime(speed=2.0)
        t.advance(3600)  # 1 小时真实时间 * 2 倍 = 2 小时仿真时间
        assert t.hours == 2.0

    def test_advance_paused(self):
        """暂停时不推进"""
        t = SimTime()
        t.is_paused = True
        t.advance(3600)
        assert t.hours == 0.0

    def test_advance_zero_speed(self):
        """速度为 0 时不推进"""
        t = SimTime(speed=0.0)
        t.advance(3600)
        assert t.hours == 0.0

    def test_days_property(self):
        """天数换算"""
        t = SimTime(hours=48.0)
        assert t.days == 2.0

    def test_weeks_property(self):
        """周数换算"""
        t = SimTime(hours=168.0)
        assert t.weeks == 1.0

    def test_to_datetime(self):
        """转换真实时间"""
        t = SimTime(hours=24.0)
        base = datetime(2024, 1, 1)
        result = t.to_datetime(base)
        expected = datetime(2024, 1, 2)
        assert result == expected

    def test_reset(self):
        """重置时间"""
        t = SimTime(hours=100.0, speed=2.0)
        t.is_paused = True
        t.reset()
        assert t.hours == 0.0
        assert not t.is_paused
        # speed 不应该被重置
        assert t.speed == 2.0

    def test_to_dict(self):
        """序列化"""
        t = SimTime(hours=12.5, speed=3.0)
        d = t.to_dict()
        assert d["hours"] == 12.5
        assert d["days"] == pytest.approx(12.5 / 24, rel=1e-2)
        assert d["speed"] == 3.0
        assert not d["is_paused"]


class TestContinuousTimeSimulator:
    """连续时间模拟器测试"""

    def test_initial_state(self):
        """初始状态"""
        sim = ContinuousTimeSimulator(SimTime())
        assert sim.tick_interval == 1.0 / 60.0
        assert sim._processes == {}
        assert sim._last_tick is None

    def test_first_tick_returns_empty(self):
        """第一次 tick 返回空（初始化 last_tick）"""
        sim = ContinuousTimeSimulator(SimTime(hours=0.0))
        result = sim.tick(1.0)
        assert result == []
        assert sim._last_tick == 1.0

    def test_tick_zero_delta(self):
        """无时间差时不执行"""
        sim = ContinuousTimeSimulator(SimTime(hours=0.0))
        sim.tick(1.0)
        result = sim.tick(1.0)  # 相同时间
        assert result == []

    def test_register_and_tick(self):
        """注册进程并执行 tick"""
        sim = ContinuousTimeSimulator(SimTime(hours=0.0))
        results_list = []

        def my_process(delta):
            results_list.append(delta)
            return {"processed": True}

        sim.register_process("test", my_process)
        sim.tick(0.0)  # 初始化
        result = sim.tick(1.0)
        assert len(results_list) == 1
        assert results_list[0] == 1.0
        assert result[0]["process"] == "test"

    def test_remove_process(self):
        """移除进程"""
        sim = ContinuousTimeSimulator(SimTime(hours=0.0))
        sim.register_process("test", lambda d: None)
        sim.remove_process("test")
        assert "test" not in sim._processes

    def test_process_error_handling(self):
        """进程异常时返回错误结果"""
        sim = ContinuousTimeSimulator(SimTime(hours=0.0))

        def broken_process(delta):
            raise ValueError("process error")

        sim.register_process("broken", broken_process)
        sim.tick(0.0)
        result = sim.tick(1.0)
        assert result[0]["error"] == "process error"

    def test_get_position_at_time_before(self):
        """当前位置在开始时间之前"""
        sim = ContinuousTimeSimulator(SimTime())
        pos = sim.get_position_at_time(0, 0, 10, 10, 10, 20, 5, 15)
        assert pos == (0, 0)

    def test_get_position_at_time_after(self):
        """当前位置在结束时间之后"""
        sim = ContinuousTimeSimulator(SimTime())
        pos = sim.get_position_at_time(0, 0, 10, 10, 10, 20, 25, 15)
        assert pos == (10, 10)

    def test_get_position_at_time_mid(self):
        """当前位置在航程中间"""
        sim = ContinuousTimeSimulator(SimTime())
        pos = sim.get_position_at_time(0, 0, 10, 10, 10, 20, 15, 15)
        assert pos == (5, 5)

    def test_get_position_at_time_partial(self):
        """当前位置在 1/4 处"""
        sim = ContinuousTimeSimulator(SimTime())
        pos = sim.get_position_at_time(0, 0, 100, 200, 0, 100, 25, 20)
        assert pos == (25, 50)

    def test_haversine_distance(self):
        """大圆距离计算：同一点为 0"""
        d = ContinuousTimeSimulator.haversine_distance(0, 0, 0, 0)
        assert d == 0.0

    def test_haversine_distance_known(self):
        """大圆距离计算：已知两点"""
        # 从赤道到北极 = 1/4 地球周长 = 5400 海里，允许 4 海里误差
        d = ContinuousTimeSimulator.haversine_distance(0, 0, 90, 0)
        assert abs(d - 5400) < 5

    def test_reset(self):
        """重置"""
        sim = ContinuousTimeSimulator(SimTime(hours=0.0))
        sim.tick(1.0)
        sim.reset()
        assert sim._last_tick is None
        result = sim.tick(1.0)
        assert result == []

    def test_tick_paused(self):
        """暂停时不执行 tick"""
        sim_time = SimTime(hours=0.0)
        sim_time.is_paused = True
        sim = ContinuousTimeSimulator(sim_time)
        sim.tick(0.0)
        result = sim.tick(1.0)
        assert result == []
