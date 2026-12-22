# -*- coding: utf-8 -*-
"""引擎自检：python -m unittest discover -s tests（只用标准库）。"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "templates"))

import sim_template as st  # noqa: E402


class TONTests(unittest.TestCase):
    def test_ms_accumulation_reaches_pt_at_100ms(self) -> None:
        timer = st.TON("t", 100)
        self.assertFalse(timer.update(True))  # 上升首拍 ET=0
        self.assertEqual(timer.et_ms, 0)
        for _ in range(9):  # t=10..90ms
            self.assertFalse(timer.update(True))
        self.assertEqual(timer.et_ms, 90)
        self.assertTrue(timer.update(True))  # t=100ms
        self.assertEqual(timer.et_ms, 100)
        self.assertTrue(timer.update(True))  # 保持 Q，ET 封顶
        self.assertEqual(timer.et_ms, 100)

    def test_reset_on_false_and_saturates_non_multiple_pt(self) -> None:
        timer = st.TON("t", 35)
        self.assertFalse(timer.update(True))
        for _ in range(3):
            self.assertFalse(timer.update(True))
        self.assertEqual(timer.et_ms, 30)
        self.assertTrue(timer.update(True))
        self.assertEqual(timer.et_ms, 35)
        self.assertFalse(timer.update(False))
        self.assertEqual(timer.et_ms, 0)
        self.assertFalse(timer.q)
        self.assertFalse(timer.update(True))
        self.assertEqual(timer.et_ms, 0)


class EdgeTests(unittest.TestCase):
    def test_rtrig_only_on_rising_edge(self) -> None:
        edge = st.RTrig("e")
        self.assertFalse(edge.update(False))
        self.assertTrue(edge.update(True))
        self.assertFalse(edge.update(True))
        self.assertFalse(edge.update(False))
        self.assertTrue(edge.update(True))

    def test_sim_rtrig_cached_once_per_tick(self) -> None:
        model = st.Model("edge", 1, {1: st.StateSpec("1", "wait")})
        sim = st.Sim(model)
        sim.tick = 0
        self.assertTrue(sim.rtrig("e", True))
        self.assertTrue(sim.rtrig("e", False))  # 同拍第二次调用不得更新边沿历史
        sim.tick = 1
        self.assertFalse(sim.rtrig("e", True))  # CLK 仍为高，不是新上升沿
        sim.tick = 2
        self.assertFalse(sim.rtrig("e", False))
        sim.tick = 3
        self.assertTrue(sim.rtrig("e", True))


class EngineTests(unittest.TestCase):
    def test_one_case_arm_per_tick_and_level_handshake(self) -> None:
        step1 = st.StateSpec(
            "1",
            "等 in=10",
            branches=(
                st.Branch(
                    source="in=10",
                    guard=lambda s: s.hs("in") == 10,
                    next_step=2,
                    effects=(st.Effect("out := 20", lambda s: s.set_hs("out", 20)),),
                ),
            ),
        )
        step2 = st.StateSpec(
            "2",
            "每拍计数并存电平",
            every_scan=(st.Effect("tick_count := tick_count + 1", lambda s: s.set_var("tick_count", s.var("tick_count") + 1)),),
            branches=(st.Branch("TRUE → 3", lambda s: True, next_step=3),),
        )
        model = st.Model(
            "one_arm",
            1,
            {1: step1, 2: step2},
            initial_vars={"tick_count": 0},
            initial_handshake={"in": 0, "out": 0},
            stop_steps=frozenset({3}),
        )
        scenario = st.Scenario.from_dict({"name": "basic", "initial": {"handshake": {"in": 10}}, "max_ms": 100})
        result = st.run_scenario(model, scenario)
        self.assertEqual(result.rows[0].time_ms, 0)
        self.assertEqual((result.rows[0].step_in, result.rows[0].step_out), (1, 2))
        self.assertNotIn("tick_count := tick_count + 1", result.rows[0].actions)  # 同拍没有执行步 2
        self.assertEqual((result.rows[1].time_ms, result.rows[1].step_in, result.rows[1].step_out), (10, 2, 3))
        self.assertEqual(result.rows[1].actions, ("tick_count := tick_count + 1",))
        self.assertEqual(result.final_vars["tick_count"], 1)  # 步 2 只在 t=10ms 执行一次
        self.assertEqual(result.final_step, 3)
        self.assertEqual(result.end_reason, "reached_stop_step:3")
        self.assertEqual(result.final_handshake, {"in": 10, "out": 20})  # 电平保留，不自动消费
        self.assertEqual(result.step_sequence, [1, 2, 3])

    def test_timeout_accumulates_and_fires_at_50ms(self) -> None:
        model = st.Model(
            "timeout",
            10,
            {
                10: st.StateSpec(
                    "10",
                    "timeout state",
                    timeout=st.TimeoutSpec(
                        timer="tm",
                        pt_ms=50,
                        source="tm.Q",
                        effects=(st.Effect("flag := TRUE", lambda s: s.set_var("flag", True)),),
                        next_step=11,
                    ),
                )
            },
            initial_vars={"flag": False},
            stop_steps=frozenset({11}),
        )
        scenario = st.Scenario.from_dict({"name": "timeout", "max_ms": 100})
        result = st.run_scenario(model, scenario)
        self.assertEqual([r.time_ms for r in result.transitions], [50])
        self.assertEqual(result.final_vars["flag"], True)
        self.assertEqual(result.rows[4].timers, "tm: ET=40/50ms Q=FALSE")
        self.assertEqual(result.rows[5].timers, "tm: ET=50/50ms Q=TRUE")

    def test_timeout_disabled_resets_then_restarts(self) -> None:
        model = st.Model(
            "gated_timeout",
            10,
            {
                10: st.StateSpec(
                    "10",
                    "gated",
                    timeout=st.TimeoutSpec(
                        timer="tm",
                        pt_ms=50,
                        source="tm.Q",
                        next_step=11,
                        enabled=lambda s: bool(s.inp("enabled")),
                    ),
                )
            },
            stop_steps=frozenset({11}),
        )
        scenario = st.Scenario.from_dict(
            {
                "name": "gated",
                "initial": {"inputs": {"enabled": True}},
                "events": [
                    {"at_ms": 20, "type": "sensor", "changes": {"enabled": False}},
                    {"at_ms": 40, "type": "sensor", "changes": {"enabled": True}},
                ],
                "max_ms": 200,
            }
        )
        result = st.run_scenario(model, scenario)
        # t0 ET0, t10 ET10；t20/t30 IN=FALSE 清零；t40 重新上升 ET0，再累计 50ms → t90。
        self.assertEqual(result.first_time_at_step(11), 90)
        self.assertEqual(result.rows[2].timers, "tm: ET=0/50ms Q=FALSE")

    def test_explicit_timeout_event_injects_var(self) -> None:
        model = st.Model(
            "inject",
            1,
            {
                1: st.StateSpec(
                    "1",
                    "等外部超时位",
                    branches=(st.Branch("fault", lambda s: bool(s.var("fault")), next_step=2),),
                )
            },
            initial_vars={"fault": False},
            stop_steps=frozenset({2}),
        )
        scenario = st.Scenario.from_dict(
            {
                "name": "inject",
                "events": [{"at_ms": 20, "type": "timeout", "changes": {"fault": True}}],
                "max_ms": 100,
            }
        )
        result = st.run_scenario(model, scenario)
        self.assertEqual(result.first_time_at_step(2), 20)
        self.assertIn("timeout:", result.transitions[0].events[0])

    def test_missing_target_is_not_silently_skipped(self) -> None:
        model = st.Model(
            "bad_target",
            1,
            {1: st.StateSpec("1", "1→9", branches=(st.Branch("TRUE", lambda s: True, next_step=9),))},
        )
        with self.assertRaises(st.SimulationError):
            st.run_scenario(model, st.Scenario.from_dict({"name": "bad", "max_ms": 10}))


class AssertionTests(unittest.TestCase):
    def _result(self) -> st.RunResult:
        model = st.Model(
            "assert",
            1,
            {1: st.StateSpec("1", "go", every_scan=(st.Effect("ping", lambda s: None),), branches=(st.Branch("TRUE", lambda s: True, next_step=2),))},
            initial_vars={"x": 2.5, "flag": False},
            initial_handshake={"out": 0},
            stop_steps=frozenset({2}),
        )
        return st.run_scenario(model, st.Scenario.from_dict({"name": "assert", "max_ms": 10}))

    def test_pass_fail_and_wrong_definition_are_explicit(self) -> None:
        result = self._result()
        checks = st.evaluate_assertions(
            result,
            [
                {"type": "final_step_equals", "value": 2},
                {"type": "final_step_equals", "value": 99},
                {"type": "action_contains", "text": "ping"},
                {"type": "var_equals", "name": "显示名不覆盖变量名", "var": "x", "value": 2.5},
                {"type": "unknown_kind"},
                {"type": "final_step_equals"},
            ],
        )
        self.assertEqual([c.passed for c in checks], [True, False, True, True, False, False])
        self.assertFalse(st.all_passed(checks))
        self.assertFalse(st.all_passed([]))

    def test_transition_absent_and_sequence(self) -> None:
        result = self._result()
        checks = st.evaluate_assertions(
            result,
            [
                {"type": "step_sequence_equals", "steps": [1, 2]},
                {"type": "transition", "from_step": 1, "to_step": 2, "at_ms": 0},
                {"type": "transition_absent", "from_step": 1, "to_step": 2, "min_ms": 10},
                {"type": "reaches_step", "step": 99, "min_ms": 0},
            ],
        )
        self.assertEqual([c.passed for c in checks], [True, True, True, False])


if __name__ == "__main__":
    unittest.main()
