# -*- coding: utf-8 -*-
"""LST CODESYS ST 步进状态机离线仿真模板（仅标准库）。

用法
----
1. 把本文件复制为工作副本（例如 work/sim_fb_xxx.py），不要改镜像工程。
2. 只编辑文件底部的「工程适配区」：build_model() 里逐步填写状态表。
3. 准备事件脚本 scenario.json（握手码 / 传感器 / 超时注入），见 scenario_template.json。
4. 用 DSH 自带 Python 运行：
       python.exe sim_fb_xxx.py --scenario scenario.json --out output

边界
----
* 这是离线验证工具，不是 PLC 运行时，也不是真机依据。PASS 只说明模型在给定事件下
  与断言一致；下载、改工程、动参数仍须用户明确确认。
* 状态表中的条件名、变量名、步号必须逐字保留原 FB；无法从已有代码确认的行为不要补猜。
* 轴运动、电缸回原位等时间由事件脚本的占位 delay 给出，不是实测节拍；必须写入
  scenario 的 placeholders。

时序约定（TICK_MS = 10）
------------------------
* time_ms 从 0 开始，每拍 +10 ms；先应用该拍到期的输入事件，再扫描当前 CASE 分支。
* 每拍最多执行一个状态分支；跳转后新步在下一拍才扫描，同拍不连锁执行。
* TON 按 ms 累计：IN 上升的首拍 ET=0，此后 IN 每拍为真累加 10 ms；ET>=PT 时 Q=TRUE。
  IN=FALSE 立即清 ET/Q。每个 StateSpec.timeout 对应一个独立的 TON 实例。
* R_TRIG 只在 CLK 由 FALSE 变 TRUE 的那一拍输出 TRUE；同名实例每拍只更新一次。
* 握手码是电平字典 handshake；引擎不会自动清零/消费，动作必须显式赋值，残留码要照实建模。
* 状态扫描顺序：推进本步驻留 TON → 首次 Q 到期时执行超时 effects → every_scan → 第一个成立
  的 Branch。TimeoutSpec.next_step 非空时，该拍不再判 Branch，直接完成跳转。
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

TICK_MS = 10


class SimulationError(RuntimeError):
    """状态表/事件脚本无法继续执行。"""


@dataclass
class TON:
    """只累计毫秒的接通延时定时器（不依赖系统墙钟）。"""

    name: str
    pt_ms: int = 0
    in_: bool = False
    et_ms: int = 0
    q: bool = False

    def update(self, in_: bool, pt_ms: int | None = None, dt_ms: int = TICK_MS) -> bool:
        if pt_ms is not None:
            if int(pt_ms) < 0:
                raise ValueError(f"TON {self.name}: PT 不能为负")
            self.pt_ms = int(pt_ms)
        in_ = bool(in_)
        if not in_:
            self.in_ = False
            self.et_ms = 0
            self.q = False
        elif not self.in_:
            # IN 上升沿：本拍只开始计时，ET=0（PT=0 时立即接通）。
            self.in_ = True
            self.et_ms = 0
            self.q = self.pt_ms == 0
        else:
            self.et_ms = min(self.pt_ms, self.et_ms + max(0, int(dt_ms)))
            self.q = self.et_ms >= self.pt_ms
        return self.q

    def reset(self) -> None:
        self.in_ = False
        self.et_ms = 0
        self.q = False

    def snapshot(self) -> str:
        return f"{self.name}: ET={self.et_ms}/{self.pt_ms}ms Q={str(self.q).upper()}"


@dataclass
class RTrig:
    """上升沿检测；在状态表里经 Sim.rtrig(name, clk) 使用（Sim 负责同拍缓存）。"""

    name: str
    clk: bool = False
    q: bool = False

    def update(self, clk: bool) -> bool:
        clk = bool(clk)
        self.q = clk and not self.clk
        self.clk = clk
        return self.q


@dataclass(frozen=True)
class Effect:
    """状态动作；label 写原 ST 语句或忠实摘要，when 可保留 IF 条件。"""

    label: str
    run: Callable[["Sim"], None]
    when: Callable[["Sim"], bool] | None = None


@dataclass(frozen=True)
class Branch:
    """按书写顺序判断的分支。

    source 是原 ST 条件文本，用于轨迹/断言/diff，不要用自造的简称覆盖。
    guard 是等价 Python 判定。按顺序只取第一个 guard 为真的分支（IF/ELSIF 语义），
    命中后本拍不再判断后面的分支；next_step=None 表示该分支只执行 effects、留步不跳转。
    """

    source: str
    guard: Callable[["Sim"], bool]
    next_step: int | None = None
    effects: tuple[Effect, ...] = ()


@dataclass(frozen=True)
class TimeoutSpec:
    """状态驻留期间的 TON 超时。

    超时首次成熟（Q 上升）时执行 effects；next_step 非空则同拍跳转。
    若原 FB 有独立的超时标志/分支，可把 next_step 留空，让 Branch 自己判断 timer_q。
    """

    timer: str
    pt_ms: int
    source: str
    effects: tuple[Effect, ...] = ()
    next_step: int | None = None
    enabled: Callable[["Sim"], bool] | None = None


@dataclass(frozen=True)
class StateSpec:
    step: int
    source: str
    every_scan: tuple[Effect, ...] = ()
    branches: tuple[Branch, ...] = ()
    timeout: TimeoutSpec | None = None


@dataclass(frozen=True)
class Model:
    name: str
    initial_step: int
    states: dict[int, StateSpec]
    initial_vars: dict[str, Any] = field(default_factory=dict)
    initial_handshake: dict[str, int] = field(default_factory=dict)
    stop_steps: frozenset[int] = frozenset()
    source: str = ""
    assumptions: tuple[str, ...] = ()


@dataclass(frozen=True)
class InputEvent:
    at_ms: int
    kind: str
    changes: dict[str, Any]
    note: str = ""

    def describe(self) -> str:
        body = ", ".join(f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in self.changes.items())
        suffix = f" [{self.note}]" if self.note else ""
        return f"{self.kind}: {body}{suffix}"


@dataclass(frozen=True)
class Scenario:
    name: str
    description: str
    initial: dict[str, dict[str, Any]]
    events: tuple[InputEvent, ...]
    max_ms: int = 1000
    placeholders: tuple[Any, ...] = ()
    assertions: tuple[dict[str, Any], ...] = ()

    @classmethod
    def from_file(cls, path: str | Path) -> "Scenario":
        raw = Path(path).read_text(encoding="utf-8")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"事件脚本不是合法 JSON：{path}: {exc}") from exc
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Scenario":
        if not isinstance(data, dict):
            raise ValueError("scenario 顶层必须是对象")
        allowed_kinds = {"handshake", "sensor", "timeout"}
        events: list[InputEvent] = []
        for i, item in enumerate(data.get("events", [])):
            if not isinstance(item, dict):
                raise ValueError(f"events[{i}] 必须是对象")
            at = item.get("at_ms")
            if isinstance(at, bool) or not isinstance(at, int) or at < 0:
                raise ValueError(f"events[{i}].at_ms 必须是 >=0 的整数毫秒")
            if at % TICK_MS:
                raise ValueError(f"events[{i}].at_ms={at} 不是 {TICK_MS}ms 的整数倍")
            kind = item.get("type")
            if kind not in allowed_kinds:
                raise ValueError(f"events[{i}].type 必须是 {sorted(allowed_kinds)} 之一")
            changes = item.get("changes", {})
            if not isinstance(changes, dict):
                raise ValueError(f"events[{i}].changes 必须是对象")
            changes = dict(changes)
            if kind == "handshake":
                for name, value in changes.items():
                    if isinstance(value, bool) or not isinstance(value, int):
                        raise ValueError(f"握手码 {name} 必须是整数，收到 {value!r}")
            events.append(InputEvent(at_ms=at, kind=kind, changes=changes, note=str(item.get("note", ""))))
        events.sort(key=lambda e: e.at_ms)

        max_ms = data.get("max_ms", 1000)
        if isinstance(max_ms, bool) or not isinstance(max_ms, int) or max_ms < 0 or max_ms % TICK_MS:
            raise ValueError(f"max_ms 必须是 >=0 且为 {TICK_MS}ms 整数倍的整数")
        initial = data.get("initial", {})
        if not isinstance(initial, dict):
            raise ValueError("initial 必须是对象")
        for section in ("inputs", "vars", "handshake"):
            if section in initial and not isinstance(initial[section], dict):
                raise ValueError(f"initial.{section} 必须是对象")
        for name, value in initial.get("handshake", {}).items():
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"初始握手码 {name} 必须是整数")
        assertions = data.get("assertions", [])
        if not isinstance(assertions, list) or any(not isinstance(a, dict) for a in assertions):
            raise ValueError("assertions 必须是对象数组")
        placeholders = data.get("placeholders", [])
        if not isinstance(placeholders, list):
            raise ValueError("placeholders 必须是数组")
        return cls(
            name=str(data.get("name", "未命名场景")),
            description=str(data.get("description", "")),
            initial={k: dict(v) for k, v in initial.items() if isinstance(v, dict)},
            events=tuple(events),
            max_ms=max_ms,
            placeholders=tuple(placeholders),
            assertions=tuple(dict(a) for a in assertions),
        )


class Sim:
    """单次运行的上下文。守卫/动作通过它读写字典，不会碰真实工程。"""

    def __init__(self, model: Model, tick_ms: int = TICK_MS):
        self.model = model
        self.tick_ms = tick_ms
        self.now_ms = 0
        self.tick = 0
        self.step = model.initial_step
        self.vars: dict[str, Any] = dict(model.initial_vars)
        self.inputs: dict[str, Any] = {}
        self.handshake: dict[str, int] = dict(model.initial_handshake)
        self._timers: dict[int, TON] = {
            step: TON(spec.timeout.timer, spec.timeout.pt_ms)
            for step, spec in model.states.items()
            if spec.timeout is not None
        }
        self._edges: dict[str, RTrig] = {}
        self._edge_tick: dict[str, int] = {}

    @staticmethod
    def _missing(scope: str, name: str) -> KeyError:
        return KeyError(f"{scope} 中没有 {name!r}；请检查拼写或在 initial/动作中初始化")

    def var(self, name: str) -> Any:
        if name not in self.vars:
            raise self._missing("vars（FB 局部/输出）", name)
        return self.vars[name]

    def set_var(self, name: str, value: Any) -> None:
        self.vars[name] = value

    def inp(self, name: str) -> Any:
        if name not in self.inputs:
            raise self._missing("inputs（传感器/轴/电缸/模式）", name)
        return self.inputs[name]

    def hs(self, name: str) -> int:
        if name not in self.handshake:
            raise self._missing("handshake（握手码字典）", name)
        return int(self.handshake[name])

    def set_hs(self, name: str, value: int) -> None:
        self.handshake[name] = int(value)

    def timer_q(self, timer_name: str) -> bool:
        for timer in self._timers.values():
            if timer.name == timer_name:
                return timer.q
        raise KeyError(f"没有名为 {timer_name!r} 的状态 TON；先在 TimeoutSpec 注册")

    def rtrig(self, name: str, clk: bool) -> bool:
        """读取命名 R_TRIG 的 Q；同名同拍重复调用返回同一结果。"""
        edge = self._edges.get(name)
        if edge is None:
            edge = self._edges[name] = RTrig(name)
        if self._edge_tick.get(name) == self.tick:
            return edge.q
        q = edge.update(clk)
        self._edge_tick[name] = self.tick
        return q

    def _apply_event(self, event: InputEvent) -> None:
        if event.kind == "handshake":
            for name, value in event.changes.items():
                self.handshake[name] = int(value)
        elif event.kind == "sensor":
            self.inputs.update(event.changes)
        elif event.kind == "timeout":
            # 显式注入外部已锁存的超时/异常位；自然 TON 到期不要手写这种事件。
            self.vars.update(event.changes)
        else:  # Scenario.from_dict 已挡住，保留防御
            raise SimulationError(f"未知事件类型 {event.kind!r}")

    def _run_effects(self, effects: Sequence[Effect], log: list[str]) -> None:
        for effect in effects:
            if effect.when is not None and not bool(effect.when(self)):
                continue
            effect.run(self)
            log.append(effect.label)


@dataclass(frozen=True)
class TraceRow:
    time_ms: int
    tick: int
    step_in: int
    step_out: int
    events: tuple[str, ...]
    matched: str
    actions: tuple[str, ...]
    timers: str


@dataclass
class RunResult:
    model: Model
    scenario: Scenario
    tick_ms: int
    rows: list[TraceRow]
    end_reason: str
    end_ms: int
    final_vars: dict[str, Any]
    final_inputs: dict[str, Any]
    final_handshake: dict[str, int]

    @property
    def final_step(self) -> int:
        return self.rows[-1].step_out if self.rows else self.model.initial_step

    @property
    def transitions(self) -> list[TraceRow]:
        return [row for row in self.rows if row.step_in != row.step_out]

    @property
    def step_sequence(self) -> list[int]:
        if not self.rows:
            return [self.model.initial_step]
        seq = [self.rows[0].step_in]
        for row in self.rows:
            if row.step_out != seq[-1]:
                seq.append(row.step_out)
        return seq

    def first_time_at_step(self, step: int) -> int | None:
        for row in self.rows:
            if row.step_in == step or row.step_out == step:
                return row.time_ms
        return None

    def action_count(self, text: str, step: int | None = None) -> int:
        count = 0
        for row in self.rows:
            if step is not None and row.step_in != step:
                continue
            count += sum(1 for label in row.actions if text in label)
        return count


def run_scenario(model: Model, scenario: Scenario, tick_ms: int = TICK_MS) -> RunResult:
    if tick_ms != TICK_MS:
        raise ValueError(f"本模板固定 {TICK_MS}ms tick")
    sim = Sim(model, tick_ms)
    sim.inputs.update(scenario.initial.get("inputs", {}))
    sim.vars.update(scenario.initial.get("vars", {}))
    sim.handshake.update({k: int(v) for k, v in scenario.initial.get("handshake", {}).items()})

    events = list(scenario.events)
    idx = 0
    rows: list[TraceRow] = []
    end_reason = "max_ms_exhausted"
    end_ms = scenario.max_ms

    for now in range(0, scenario.max_ms + tick_ms, tick_ms):
        sim.now_ms = now
        sim.tick = now // tick_ms
        due: list[str] = []
        while idx < len(events) and events[idx].at_ms <= now:
            event = events[idx]
            sim._apply_event(event)
            due.append(event.describe())
            idx += 1

        if sim.step in model.stop_steps:
            end_reason = f"reached_stop_step:{sim.step}"
            end_ms = now
            break

        spec = model.states.get(sim.step)
        if spec is None:
            raise SimulationError(
                f"t={now}ms 处于步 {sim.step}，状态表没有该步；"
                "请补 StateSpec，或把它加入 stop_steps 并注明仿真边界"
            )

        step_in = sim.step
        target: int | None = None
        matched = ""
        actions: list[str] = []
        timers = ""

        # 1) 先推进当前步的驻留 TON；IN=FALSE 会复位。
        fired = False
        if spec.timeout is not None:
            timer = sim._timers[step_in]
            enabled = True if spec.timeout.enabled is None else bool(spec.timeout.enabled(sim))
            was_q = timer.q
            timer.update(enabled, spec.timeout.pt_ms, tick_ms)
            timers = timer.snapshot()
            fired = timer.q and not was_q

        # 2) 超时首次成熟：执行超时动作；若给了 next_step，本拍完成后直接跳转。
        if fired and spec.timeout is not None:
            matched = f"TIMEOUT {spec.timeout.source}"
            sim._run_effects(spec.timeout.effects, actions)
            if spec.timeout.next_step is not None:
                target = spec.timeout.next_step

        # 3) 每拍无条件动作。
        sim._run_effects(spec.every_scan, actions)

        # 4) 按原顺序找第一个成立的分支。
        if target is None:
            for branch in spec.branches:
                if bool(branch.guard(sim)):
                    matched = branch.source
                    sim._run_effects(branch.effects, actions)
                    target = branch.next_step
                    break

        if target is not None and target != step_in:
            if target not in model.states and target not in model.stop_steps:
                raise SimulationError(
                    f"t={now}ms 步 {step_in}→{target}：{target} 既不在状态表也不在 stop_steps；"
                    "不能静默跳过未建模步"
                )
            timer = sim._timers.get(step_in)
            if timer is not None:
                timer.reset()
            sim.step = target

        rows.append(
            TraceRow(
                time_ms=now,
                tick=sim.tick,
                step_in=step_in,
                step_out=sim.step,
                events=tuple(due),
                matched=matched,
                actions=tuple(actions),
                timers=timers,
            )
        )

        if sim.step in model.stop_steps and target is not None:
            end_reason = f"reached_stop_step:{sim.step}"
            end_ms = now
            break

    return RunResult(
        model=model,
        scenario=scenario,
        tick_ms=tick_ms,
        rows=rows,
        end_reason=end_reason,
        end_ms=end_ms,
        final_vars=dict(sim.vars),
        final_inputs=dict(sim.inputs),
        final_handshake=dict(sim.handshake),
    )


# ---------------------------------------------------------------------------
# 断言与输出
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    detail: str = ""


def _same(actual: Any, expected: Any, tolerance: float | None = None) -> bool:
    if tolerance is not None and isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        return abs(float(actual) - float(expected)) <= float(tolerance)
    return actual == expected


def _j(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def evaluate_assertions(result: RunResult, definitions: Sequence[dict[str, Any]]) -> list[Check]:
    checks: list[Check] = []
    for index, rule in enumerate(definitions, 1):
        kind = rule.get("type", "")
        name = str(rule.get("name") or f"断言 {index} ({kind})")
        try:
            passed = False
            detail = ""
            if kind == "final_step_equals":
                expected = int(rule["value"])
                passed = result.final_step == expected
                detail = f"final_step={result.final_step}，期望 {expected}"
            elif kind == "step_sequence_equals":
                expected_seq = [int(v) for v in rule["steps"]]
                actual = result.step_sequence
                passed = actual == expected_seq
                detail = f"实际步序列 {actual}，期望 {expected_seq}"
            elif kind == "reaches_step":
                step = int(rule["step"])
                first = result.first_time_at_step(step)
                lo = int(rule.get("min_ms", 0))
                hi = rule.get("max_ms")
                hi_int = int(hi) if hi is not None else None
                passed = first is not None and first >= lo and (hi_int is None or first <= hi_int)
                window = f"[{lo}, {hi_int if hi_int is not None else '+∞'}] ms"
                detail = f"首次到达步 {step} = {first} ms，期望窗口 {window}"
            elif kind == "transition":
                src, dst = int(rule["from_step"]), int(rule["to_step"])
                times = [r.time_ms for r in result.transitions if r.step_in == src and r.step_out == dst]
                exact = rule.get("at_ms")
                lo = int(rule.get("min_ms", 0))
                hi = rule.get("max_ms")
                hi_int = int(hi) if hi is not None else None
                if exact is not None:
                    ok_times = [t for t in times if t == int(exact)]
                    window = f"=={int(exact)}"
                else:
                    ok_times = [t for t in times if t >= lo and (hi_int is None or t <= hi_int)]
                    window = f"[{lo}, {hi_int if hi_int is not None else '+∞'}] ms"
                passed = bool(ok_times)
                detail = f"跳转 {src}→{dst} 实测时刻 {times} ms，期望 {window}"
            elif kind == "transition_absent":
                src, dst = int(rule["from_step"]), int(rule["to_step"])
                times = [r.time_ms for r in result.transitions if r.step_in == src and r.step_out == dst]
                lo = int(rule.get("min_ms", 0))
                hi = rule.get("max_ms")
                hi_int = int(hi) if hi is not None else None
                forbidden = [t for t in times if t >= lo and (hi_int is None or t <= hi_int)]
                passed = not forbidden
                detail = f"跳转 {src}→{dst} 全部实测时刻 {times} ms；禁用窗口 [{lo}, {hi_int if hi_int is not None else '+∞'}] ms 内出现 {forbidden}"
            elif kind == "action_contains":
                text = str(rule["text"])
                step = rule.get("step")
                count = result.action_count(text, step=int(step) if step is not None else None)
                minimum = int(rule.get("at_least", 1))
                passed = count >= minimum
                detail = f"动作片段 {text!r} 执行 {count} 次，要求 >= {minimum}"
            elif kind == "action_not_contains":
                text = str(rule["text"])
                step = rule.get("step")
                count = result.action_count(text, step=int(step) if step is not None else None)
                passed = count == 0
                detail = f"禁止动作片段 {text!r} 执行 {count} 次，要求 0"
            elif kind == "var_equals":
                # 注意：断言对象里的 "name" 是显示名称；被比较的 FB 变量名放 "var"。
                var_name = str(rule["var"])
                actual = result.final_vars.get(var_name, "<缺失>")
                expected = rule["value"]
                tolerance = rule.get("tolerance")
                passed = _same(actual, expected, tolerance)
                detail = f"vars[{var_name}]={_j(actual)}，期望 {_j(expected)}"
            elif kind == "handshake_equals":
                key = str(rule["key"])
                actual = result.final_handshake.get(key, "<缺失>")
                expected = rule["value"]
                passed = actual == expected
                detail = f"handshake[{key}]={_j(actual)}，期望 {_j(expected)}"
            elif kind == "input_equals":
                input_name = str(rule["input"])
                actual = result.final_inputs.get(input_name, "<缺失>")
                expected = rule["value"]
                tolerance = rule.get("tolerance")
                passed = _same(actual, expected, tolerance)
                detail = f"inputs[{input_name}]={_j(actual)}，期望 {_j(expected)}"
            else:
                passed = False
                detail = f"未知断言类型 {kind!r}"
            checks.append(Check(name=name, passed=bool(passed), detail=detail))
        except Exception as exc:  # 断言写错也必须是 FAIL，而不是伪造通过
            checks.append(Check(name=name, passed=False, detail=f"断言定义错误：{type(exc).__name__}: {exc}"))
    return checks


def _cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\r\n", "<br>").replace("\n", "<br>")


def _placeholder_text(item: Any) -> str:
    if isinstance(item, dict):
        what = str(item.get("what", "未命名占位"))
        bits = [what]
        if "delay_ms" in item:
            bits.append(f"delay={item['delay_ms']} ms")
        if item.get("assumption"):
            bits.append(f"假设：{item['assumption']}")
        return "；".join(bits)
    return str(item)


def _write_text(path: str | Path, text: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text, encoding="utf-8", newline="\n")


def write_trace_csv(result: RunResult, path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with Path(path).open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["time_ms", "tick", "step_in", "step_out", "events", "matched", "actions", "timers"])
        for row in result.rows:
            writer.writerow(
                [
                    row.time_ms,
                    row.tick,
                    row.step_in,
                    row.step_out,
                    " | ".join(row.events),
                    row.matched,
                    "; ".join(row.actions),
                    row.timers,
                ]
            )


def write_trace_md(result: RunResult, path: str | Path) -> None:
    model, scenario = result.model, result.scenario
    lines: list[str] = []
    lines += [
        f"# 步序轨迹 — {model.name} / {scenario.name}",
        "",
        "> 离线仿真记录，不是真机依据；PASS/轨迹不代表 PLC 已按此运行或可以下载。",
        "",
        f"- 场景说明：{scenario.description or '（无）'}",
        f"- tick：{result.tick_ms} ms；仿真推进到 {result.end_ms} ms；结束原因：`{result.end_reason}`",
        f"- 最终步：{result.final_step}；步序列：`{' → '.join(map(str, result.step_sequence))}`",
        "- 约定：每拍最多执行一个 CASE 分支；跳转后的新步下一拍才扫描。",
    ]
    if model.source:
        lines += [f"- 原码基线：{model.source}"]
    if model.assumptions:
        lines += ["", "## 模型假设与边界", ""]
        lines += [f"- {a}" for a in model.assumptions]
    if scenario.placeholders:
        lines += ["", "## 占位时序（非实测，不得当真机依据）", ""]
        lines += [f"- {_placeholder_text(p)}" for p in scenario.placeholders]
    lines += ["", "## 步跳变", "", "| 时间(ms) | tick | 入步 | 出步 | 命中条件 / 超时 | 本拍动作 |", "|---:|---:|---:|---:|---|---|"]
    for row in result.transitions:
        lines.append(
            f"| {row.time_ms} | {row.tick} | {row.step_in} | {row.step_out} | {_cell(row.matched or '—')} | {_cell('<br>'.join(row.actions) or '—')} |"
        )
    if not result.transitions:
        lines.append("| — | — | — | — | 无步跳变 | — |")
    lines += ["", "## 每拍轨迹", "", "| 时间(ms) | 入步 | 出步 | 输入事件 | 命中条件 / 超时 | 执行动作 | TON |", "|---:|---:|---:|---|---|---|---|"]
    for row in result.rows:
        lines.append(
            "| {} | {} | {} | {} | {} | {} | {} |".format(
                row.time_ms,
                row.step_in,
                row.step_out,
                _cell("<br>".join(row.events) or "—"),
                _cell(row.matched or "—"),
                _cell("<br>".join(row.actions) or "—"),
                _cell(row.timers or "—"),
            )
        )
    _write_text(path, "\n".join(lines) + "\n")


def write_assertions_md(result: RunResult, checks: Sequence[Check], path: str | Path) -> None:
    passed_n = sum(1 for c in checks if c.passed)
    verdict = f"**全部通过（{passed_n}/{len(checks)}）**" if checks and passed_n == len(checks) else f"**存在失败（{passed_n}/{len(checks)} 通过）**"
    if not checks:
        verdict = "**没有断言（不算通过）**"
    lines = [
        f"# 断言结果 — {result.model.name} / {result.scenario.name}",
        "",
        "> 离线模型断言，不是真机验收。",
        "",
        f"- 结论：{verdict}",
        "",
        "| # | 断言 | 结果 | 证据（模型内实测） |",
        "|---:|---|---|---|",
    ]
    for i, check in enumerate(checks, 1):
        lines.append(f"| {i} | {_cell(check.name)} | {'PASS' if check.passed else 'FAIL'} | {_cell(check.detail)} |")
    _write_text(path, "\n".join(lines) + "\n")


def write_summary_md(result: RunResult, checks: Sequence[Check], path: str | Path) -> None:
    passed_n = sum(1 for c in checks if c.passed)
    lines = [
        f"# 离线仿真摘要 — {result.model.name}",
        "",
        "> 仅证明该状态表在给定事件脚本下满足断言，不是 CODESYS 编译/在线结果，不是下载或改动的授权依据。",
        "",
        f"- 场景：{result.scenario.name}",
        f"- 场景说明：{result.scenario.description or '（无）'}",
        f"- tick：{result.tick_ms} ms；推进：{result.end_ms} ms；结束：`{result.end_reason}`",
        f"- 最终步：{result.final_step}",
        f"- 步序列：`{' → '.join(map(str, result.step_sequence))}`",
        f"- 断言：{passed_n}/{len(checks)} PASS" + ("（无断言，不算通过）" if not checks else ""),
    ]
    if result.model.source:
        lines += [f"- 原码基线：{result.model.source}"]
    if result.model.assumptions:
        lines += ["", "## 模型假设与边界", ""] + [f"- {a}" for a in result.model.assumptions]
    if result.scenario.placeholders:
        lines += ["", "## 占位时序（非实测）", ""] + [f"- {_placeholder_text(p)}" for p in result.scenario.placeholders]
    final_nonzero_hs = {k: v for k, v in result.final_handshake.items() if v != 0}
    lines += ["", "## 最终握手码（非零项）", ""]
    if final_nonzero_hs:
        lines += [f"- `{k}` = {v}" for k, v in final_nonzero_hs.items()]
    else:
        lines.append("- （全部为 0）")
    _write_text(path, "\n".join(lines) + "\n")


def print_checks(checks: Sequence[Check]) -> None:
    for check in checks:
        print(f"[{'PASS' if check.passed else 'FAIL'}] {check.name} — {check.detail}")
    passed_n = sum(1 for c in checks if c.passed)
    print(f"总计: {passed_n}/{len(checks)} PASS" + ("（无断言，不算通过）" if not checks else ""))


def all_passed(checks: Sequence[Check]) -> bool:
    return bool(checks) and all(c.passed for c in checks)


def write_outputs(out_dir: str | Path, result: RunResult, checks: Sequence[Check]) -> dict[str, str]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {
        "trace_csv": out / "trace.csv",
        "trace_md": out / "trace.md",
        "assertions_md": out / "assertions.md",
        "summary_md": out / "summary.md",
    }
    write_trace_csv(result, paths["trace_csv"])
    write_trace_md(result, paths["trace_md"])
    write_assertions_md(result, checks, paths["assertions_md"])
    write_summary_md(result, checks, paths["summary_md"])
    return {k: str(v) for k, v in paths.items()}


# ===========================================================================
# 工程适配区：复制模板后只改这里（以及需要时补充辅助函数）。
# ===========================================================================


def build_model() -> Model:
    """把原 FB 的 CASE 表逐条翻译成 StateSpec。

    写法提示：
      * Effect(label="原 ST 动作原文", run=函数)；有条件动作加 when=函数。
      * Branch(source="原 ST 等待/分支条件原文", guard=函数, next_step=...)。
      * TimeoutSpec(timer="原 TON 实例名", pt_ms=原 PT 毫秒, source="原超时条件",
                    effects=(...,), next_step=..., enabled=...)。
      * 不在本次验证范围的后续步加入 stop_steps，并写进 assumptions；不要伪造成终态逻辑。
    已填好的 95→96→100→110(入口) 范例见 examples/fb_up_line_zy_2.py。
    """
    raise NotImplementedError("请复制本模板并填写 build_model()；模板本身不含任何真实 FB 逻辑")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="LST ST 状态机离线仿真（10ms tick，仅标准库）")
    parser.add_argument("--scenario", required=True, help="事件脚本 JSON")
    parser.add_argument("--out", default="sim_output", help="输出目录（默认 sim_output）")
    args = parser.parse_args(argv)
    try:
        model = build_model()
        scenario = Scenario.from_file(args.scenario)
        result = run_scenario(model, scenario)
        checks = evaluate_assertions(result, scenario.assertions)
        paths = write_outputs(args.out, result, checks)
    except (NotImplementedError, ValueError, SimulationError, KeyError, OSError) as exc:
        print(f"模拟失败: {exc}", file=sys.stderr)
        return 2
    print_checks(checks)
    print(f"步序列: {' → '.join(map(str, result.step_sequence))}")
    print(f"结束: {result.end_reason} @ {result.end_ms} ms")
    print(f"输出: {paths['trace_csv']}")
    if not checks:
        print("警告: 事件脚本没有 assertions，不能算验证通过。", file=sys.stderr)
        return 1
    return 0 if all_passed(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
