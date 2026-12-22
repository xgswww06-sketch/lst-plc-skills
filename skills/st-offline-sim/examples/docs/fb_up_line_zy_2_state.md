# 步序说明书样例：`FB_Up_LINE_ZY_2` 的 95→96→100→110(入口)

> 本文件是 `templates/mermaid_state.md` 的已填样例，依据 `lst-mirror-git @ fb07e26e2968d3026761afb29c09795eb50f4d8a` 与离线轨迹整理。**仅离线验证，不是 CODESYS 编译/在线结果，不是真机或下载依据。** 轴、电缸毫秒数都是场景占位。

## 步序图

```mermaid
stateDiagram-v2
    direction LR

    state "95 等接料握手 / 记下降目标" as S95
    state "96 Z 绝对下降到目标并停稳" as S96
    state "100 松电缸并发 20 / 等两路回原位" as S100
    state "110 入口（仅停止边界）" as S110

    [*] --> S95
    S95 --> S96: 下工位回 10 且本工位已发 10（同通道）<br/>或 Datasize=3 / xDownCommTimeout<br/>UpLine_Z_Descend_Target := lrActPos - UpLine_Z_Descend_Offset
    S95 --> S96: ton_95.Q 超时（PT 10s）<br/>Datasize:=3 / xDownCommTimeout:=TRUE<br/>仍记目标并下降
    S96 --> S96: iMoveStatus ≠ 30<br/>lAbsTargetPos := UpLine_Z_Descend_Target<br/>xMoveAbs := TRUE
    S96 --> S100: ABS(lrActPos - UpLine_Z_Descend_Target) ≤ 0.5<br/>AND xAxis_Standstill
    S100 --> S100: 两路 xAtHome 尚未同时为真<br/>两路 xAuto_ExeToWork:=FALSE / xAuto_ExeToHome:=TRUE<br/>非掉料/超时按产品通道发 20
    S100 --> S110: UpGrip1 xAtHome AND UpGrip2 xAtHome
    S110 --> [*]

    note right of S110
        110 仅作本模型停止边界，不执行 110 及以后
        轨迹里的毫秒数来自占位事件，不是实测节拍
        离线仿真说明，不是真机依据
    end note
```

## 逐步说明

| 步号 | 等待/分支（真实条件名） | 动作 | 下一状态 | 超时 |
|---:|---|---|---:|---|
| 95 | 外层 `IF automode`。`(InOut_Station_commun.iFrom_NextStation[0]=10 AND InOut_Station_commun.iTo_NextStaion[0]=10) OR (…[1]…=10 …[1]=10) OR Datasize=3 OR xDownCommTimeout`；否则把 `ton_95.IN` 置真 | 命中后 `UpLine_Z_Descend_Target := InOut_Axis_Z.AxisStatus.lrActPos - UpLine_Z_Descend_Offset`，离开到 96 | 96 | `ton_95` PT=`T#10S`；首次 Q 时若 `NOT xDownCommTimeout AND Datasize<>3` 则 `Datasize:=3; xDownCommTimeout:=TRUE`；仍记目标并去 96 |
| 96 | 外层 `IF automode`。先判 `ABS(InOut_Axis_Z.AxisStatus.lrActPos-UpLine_Z_Descend_Target)<=0.5 AND InOut_Axis_Z.AxisStatus.xAxis_Standstill` | 命中直接去 100；ELSIF `InOut_Axis_Z.AxisStatus.iMoveStatus<>30` 则 `lAbsTargetPos:=UpLine_Z_Descend_Target; xMoveAbs:=TRUE`，留 96 等 | 100（到位且停稳） | 原 FB 本步无超时 |
| 100 | 外层 `IF automode`。每拍：两路 `xAuto_ExeToWork:=FALSE`、`xAuto_ExeToHome:=TRUE`；若 `NOT (Datasize=3 OR xDownCommTimeout)` 则 `InOut_UpProductsize=1` 写 `iTo_NextStaion[0]:=20`，`=2` 写 `[1]:=20`。等待 `InOut_Cy_UpGrip1.ELectricStatus.xAtHome AND InOut_Cy_UpGrip2.ELectricStatus.xAtHome` | 松电缸/按需发 20 每拍执行；只有两路 `xAtHome AND` 才离开 | 110 | 原 FB 本步无超时 |
| 110 | 停止边界，未执行 | 原码后续：收 `iFrom_NextStation[0/1]=20` → 回 `iTo_NextStaion[0/1]:=30` → 120；`Datasize=3 OR xDownCommTimeout` 直接 120；`tonStep110.Q`（PT=`T#10S`）则 `Datasize:=3` 后 120 | 120（不在本样例模型） | `tonStep110` PT=`T#10S`，仅列提纲 |

## 离线轨迹要点（对应 `examples/output/`）

| 场景 | 步序列 | 首次到达（ms） | 关键断言 |
|---|---|---|---|
| 正常握手 `normal` | 95→96→100→110 | 96@0，100@900，110@1600 | 记目标 430.0=530.0-100.0；t=10ms 置 `xMoveAbs`；步 100 发通道 0 的 20；仅电缸 1 到位不能离开 100；14/14 PASS |
| 下工位接料超时 `timeout_downcomm` | 95→96→100→110 | 96@10000，100@10800，110@11900 | `ton_95.Q` 置 `Datasize=3`、`xDownCommTimeout=TRUE`；仍记目标 530.0=630.0-100.0 并松缸；不发 20，通道 0 电平仍为 10；13/13 PASS |

- **所有 900/1600/10800/11900 等反馈时刻均为占位 delay**，仅用于验证“命令→等待反馈→再跳转”的顺序与 AND 条件；不能用来承诺真机节拍。
- 模型只执行步 95/96/100 的转移，进入 110 即停；110 之后的握手只在上表/时序模板中作原码提纲。
- `ton_95` 按“等待下工位接料时计时、满 PT 触发、离开复位”的意图建模；镜像顶部空实参 `ton_95(IN:=,PT:=T#10S)` 的编译器细节未复刻，真机超时须在线 Trace 验证。
