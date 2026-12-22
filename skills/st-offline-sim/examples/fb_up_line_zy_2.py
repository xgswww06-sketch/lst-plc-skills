# -*- coding: utf-8 -*-
"""已跑通样例：FB_Up_LINE_ZY_2 的 95→96→100→110(入口)。

原码基线：lst-mirror-git @ fb07e26e2968d3026761afb29c09795eb50f4d8a
源文件：Device/Plc Logic/Application/自动流程程序/上分支功能块/FB_Up_LINE_ZY_2.st
相关行：声明 L37-L38、L48、L53、L58；实现 L564-L613（步 110 只作为停止边界）。

只转录了步 95/96/100，以及等待进入的步 110 入口；没有模拟 110 及以后、没有改工程。
事件脚本里的轴/电缸时间是占位值；这是离线模型，不是真机依据。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable, Sequence

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "templates"))

from sim_template import (  # noqa: E402
    Branch,
    Effect,
    Model,
    Scenario,
    Sim,
    StateSpec,
    TimeoutSpec,
    all_passed,
    evaluate_assertions,
    print_checks,
    run_scenario,
    write_outputs,
)

# ---------------------------------------------------------------------------
# 保留原 FB 的标识符拼写（含 iTo_NextStaion 的原拼写错误）。
# ---------------------------------------------------------------------------
COMM = "InOut_Station_commun."
FROM0 = COMM + "iFrom_NextStation[0]"
FROM1 = COMM + "iFrom_NextStation[1]"
TO0 = COMM + "iTo_NextStaion[0]"
TO1 = COMM + "iTo_NextStaion[1]"

Z_POS = "InOut_Axis_Z.AxisStatus.lrActPos"
Z_STANDSTILL = "InOut_Axis_Z.AxisStatus.xAxis_Standstill"
Z_MOVE_STATUS = "InOut_Axis_Z.AxisStatus.iMoveStatus"
Z_TARGET_PARA = "InOut_Axis_Z.AxisPara.lAbsTargetPos"
Z_MOVE_ABS = "InOut_Axis_Z.AxisCmd.xMoveAbs"

GRIP1 = "InOut_Cy_UpGrip1"
GRIP2 = "InOut_Cy_UpGrip2"
GRIP1_HOME = GRIP1 + ".ELectricStatus.xAtHome"
GRIP2_HOME = GRIP2 + ".ELectricStatus.xAtHome"

DESCEND_TARGET = "UpLine_Z_Descend_Target"
DESCEND_OFFSET = "UpLine_Z_Descend_Offset"


def _automode(s: Sim) -> bool:
    return bool(s.inp("Automode"))


def _down_comm_ready(s: Sim) -> bool:
    """步 95 的握手/掉料条件；ton_95.Q 由 TimeoutSpec 单独承接。"""
    return bool(_automode(s)) and (
        (s.hs(FROM0) == 10 and s.hs(TO0) == 10)
        or (s.hs(FROM1) == 10 and s.hs(TO1) == 10)
        or s.var("Datasize") == 3
        or bool(s.var("xDownCommTimeout"))
    )


def _latch_descend_target(s: Sim) -> None:
    # UpLine_Z_Descend_Target := InOut_Axis_Z.AxisStatus.lrActPos - UpLine_Z_Descend_Offset;
    s.set_var(DESCEND_TARGET, float(s.inp(Z_POS)) - float(s.var(DESCEND_OFFSET)))


def _at_descend_target(s: Sim) -> bool:
    return bool(_automode(s)) and (
        abs(float(s.inp(Z_POS)) - float(s.var(DESCEND_TARGET))) <= 0.5 and bool(s.inp(Z_STANDSTILL))
    )


def _move_status_not_30(s: Sim) -> bool:
    return bool(_automode(s)) and int(s.inp(Z_MOVE_STATUS)) != 30


def _command_z_abs(s: Sim) -> None:
    # 不清 xMoveAbs；原 FB 在这一段只负责置目标、置触发。
    s.set_var(Z_TARGET_PARA, float(s.var(DESCEND_TARGET)))
    s.set_var(Z_MOVE_ABS, True)


def _mark_downcomm_timeout(s: Sim) -> None:
    # IF ton_95.Q AND NOT xDownCommTimeout AND Datasize<>3 THEN ...
    if s.timer_q("ton_95") and not bool(s.var("xDownCommTimeout")) and s.var("Datasize") != 3:
        s.set_var("Datasize", 3)
        s.set_var("xDownCommTimeout", True)


def _both_grips_home(s: Sim) -> bool:
    return bool(_automode(s)) and bool(s.inp(GRIP1_HOME)) and bool(s.inp(GRIP2_HOME))


def _may_send_20(s: Sim) -> bool:
    # IF NOT (Datasize=3 OR xDownCommTimeout) THEN ... 只有通道选择不同。
    return not (s.var("Datasize") == 3 or bool(s.var("xDownCommTimeout")))


def _set(name: str, value: object, when: Callable[[Sim], bool] | None = None) -> Effect:
    def apply(s: Sim) -> None:
        s.set_var(name, value)

    literal = ("TRUE" if value else "FALSE") if isinstance(value, bool) else str(value)
    return Effect(label=f"{name} := {literal}", run=apply, when=when)


def _release_and_send_effects() -> tuple[Effect, ...]:
    # 步 100 整段在原码外层 IF automode 内：不自动时连松缸/发码都不能执行。
    # 四条松电缸/回原位输出每拍都写；发 20 受掉料/超时和产品通道共同约束。
    return (
        _set(GRIP1 + ".ELectricCtrl.xAuto_ExeToWork", False, when=_automode),
        _set(GRIP2 + ".ELectricCtrl.xAuto_ExeToWork", False, when=_automode),
        _set(GRIP1 + ".ELectricCtrl.xAuto_ExeToHome", True, when=_automode),
        _set(GRIP2 + ".ELectricCtrl.xAuto_ExeToHome", True, when=_automode),
        Effect(
            label=f"{TO0} := 20",
            run=lambda s: s.set_hs(TO0, 20),
            when=lambda s: _automode(s) and _may_send_20(s) and s.var("InOut_UpProductsize") == 1,
        ),
        Effect(
            label=f"{TO1} := 20",
            run=lambda s: s.set_hs(TO1, 20),
            when=lambda s: _automode(s) and _may_send_20(s) and s.var("InOut_UpProductsize") == 2,
        ),
    )


def build_model() -> Model:
    latch = Effect(label="UpLine_Z_Descend_Target := InOut_Axis_Z.AxisStatus.lrActPos - UpLine_Z_Descend_Offset", run=_latch_descend_target)

    step95 = StateSpec(
        step=95,
        source="95: 等下工位 10（或掉料/超时）→ 记下降目标",
        timeout=TimeoutSpec(
            timer="ton_95",
            pt_ms=10_000,  # ton_95(..., PT:=T#10S)
            source="ton_95 (PT:=T#10S) → ton_95.Q；等不到下工位接料按掉料处理",
            effects=(
                Effect(label="IF ton_95.Q AND NOT xDownCommTimeout AND Datasize<>3 THEN Datasize:=3; xDownCommTimeout:=TRUE", run=_mark_downcomm_timeout),
                latch,
            ),
            next_step=96,
            enabled=_automode,
        ),
        branches=(
            Branch(
                source=(
                    "(InOut_Station_commun.iFrom_NextStation[0]=10 AND InOut_Station_commun.iTo_NextStaion[0]=10) "
                    "OR (InOut_Station_commun.iFrom_NextStation[1]=10 AND InOut_Station_commun.iTo_NextStaion[1]=10) "
                    "OR Datasize=3 OR xDownCommTimeout"
                ),
                guard=_down_comm_ready,
                next_step=96,
                effects=(latch,),
            ),
        ),
    )

    step96 = StateSpec(
        step=96,
        source="96: Z 绝对下降到 UpLine_Z_Descend_Target，到位且停稳后才进 100",
        branches=(
            Branch(
                source="ABS(InOut_Axis_Z.AxisStatus.lrActPos-UpLine_Z_Descend_Target)<=0.5 AND InOut_Axis_Z.AxisStatus.xAxis_Standstill",
                guard=_at_descend_target,
                next_step=100,
            ),
            Branch(
                source="InOut_Axis_Z.AxisStatus.iMoveStatus<>30",
                guard=_move_status_not_30,
                next_step=None,
                effects=(
                    Effect(
                        label="InOut_Axis_Z.AxisPara.lAbsTargetPos := UpLine_Z_Descend_Target; InOut_Axis_Z.AxisCmd.xMoveAbs := TRUE",
                        run=_command_z_abs,
                    ),
                ),
            ),
        ),
    )

    step100 = StateSpec(
        step=100,
        source="100: 松两个电缸，按需发 20；两个电缸 xAtHome 都为真才进 110",
        every_scan=_release_and_send_effects(),
        branches=(
            Branch(
                source="InOut_Cy_UpGrip1.ELectricStatus.xAtHome AND InOut_Cy_UpGrip2.ELectricStatus.xAtHome",
                guard=_both_grips_home,
                next_step=110,
            ),
        ),
    )

    return Model(
        name="FB_Up_LINE_ZY_2 / 95→96→100→110(入口)",
        initial_step=95,
        states={95: step95, 96: step96, 100: step100},
        initial_vars={
            "Datasize": 1,
            "xDownCommTimeout": False,
            "InOut_UpProductsize": 1,
            DESCEND_OFFSET: 100.0,
            DESCEND_TARGET: 0.0,
            Z_TARGET_PARA: 0.0,
            Z_MOVE_ABS: False,
            GRIP1 + ".ELectricCtrl.xAuto_ExeToWork": False,
            GRIP2 + ".ELectricCtrl.xAuto_ExeToWork": False,
            GRIP1 + ".ELectricCtrl.xAuto_ExeToHome": False,
            GRIP2 + ".ELectricCtrl.xAuto_ExeToHome": False,
        },
        stop_steps=frozenset({110}),
        source="lst-mirror-git @ fb07e26e2968d3026761afb29c09795eb50f4d8a · FB_Up_LINE_ZY_2.st L564-L613",
        assumptions=(
            "范围仅步 95、96、100 的实际转移与步 110 入口；110 是停止边界，不执行其后逻辑。",
            "外层 IF automode 合入各 guard / TimeoutSpec.enabled；automode=FALSE 时不动作也不跳转。",
            "ton_95 按“等待下工位接料时 IN=TRUE，累计 10s，离开步 95 复位”的代码意图建模；镜像顶部 ton_95(IN:=,PT:=T#10S) 空实参调用的编译器细节未复刻，真机超时须在线 Trace 核对。",
            "握手码是无锁存语义的电平字典；输出动作只显式写值，引擎不会自动清 10/20/30。",
            "轴 Z、两个电缸的反馈均由 scenario 的 sensor 事件驱动；到位时刻是人为占位，非实测节拍/物理仿真。",
            "Datasize/UpProductsize 初值只是场景输入，用于路径选择；本样例未验证完整 FB 的其他分支。",
        ),
    )


SCENARIOS = (
    ("scenario_normal.json", "normal"),
    ("scenario_timeout.json", "timeout_downcomm"),
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="运行 FB_Up_LINE_ZY_2 95→96→100→110(入口) 离线样例")
    parser.add_argument("--out", default=str(HERE / "output"), help="输出根目录")
    args = parser.parse_args(argv)
    out_root = Path(args.out)
    model = build_model()
    overall = True
    for scenario_name, subdir in SCENARIOS:
        scenario = Scenario.from_file(HERE / scenario_name)
        result = run_scenario(model, scenario)
        checks = evaluate_assertions(result, scenario.assertions)
        paths = write_outputs(out_root / subdir, result, checks)
        print(f"\n=== {scenario.name} ===")
        print_checks(checks)
        print(f"步序列: {' → '.join(map(str, result.step_sequence))}")
        print(f"结束: {result.end_reason} @ {result.end_ms} ms")
        print(f"输出: {paths['trace_csv']}")
        overall = overall and all_passed(checks)
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
