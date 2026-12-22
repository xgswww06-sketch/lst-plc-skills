# 步序图模板（`stateDiagram-v2`）

> 用途：把已经过离线仿真核对的 CASE 步序写成可评审的说明书。默认**只交付 Mermaid 文本代码块**，不自动装渲染器、不声称已出图。离线仿真和本图都不是真机依据，不构成下载/改动授权。

## 填写规则

- 步号直接用原 FB 的 `CASE` 步号，状态 alias 用 `S<步号>`；一状态一行，标出该步主要等待/动作。
- 实线标签 = 真实转移条件名 + 动作摘要；自环 = 留在本步的轮询/置位。优先保留原标识符（含原拼写错误，如 `iTo_NextStaion`）。
- `ton_xxx.Q` 超时与正常握手分开画，超时动作/掉料标志要标出。
- 不在本次范围的下游步画成边界并加 `note`，不要凭想象补后续箭头。
- Mermaid 标签中的 `<`、`>` 容易出解析问题，可用 `≤`、`≥`、`≠`；精确原条件文本另放步序表。
- 若要生成 PNG/SVG，另行经用户同意安装 `@mermaid-js/mermaid-cli` 后用 `mmdc`；不要把装包与仿真混在一起。

## 通用骨架（替换占位名后使用）

```mermaid
stateDiagram-v2
    direction LR
    [*] --> S_A
    state "A 步号 短说明" as S_A
    state "B 步号 短说明" as S_B
    state "边界步 短说明（不展开）" as S_BOUNDARY

    S_A --> S_B: 真实等待条件<br/>动作摘要
    S_A --> S_B: 原定时器.Q 超时（原 PT 值）<br/>超时置位/掉料处理
    S_B --> S_B: 原轮询条件不满足时的置位动作
    S_B --> S_BOUNDARY: 真实到位/停稳条件
    S_BOUNDARY --> [*]

    note right of S_BOUNDARY
        本图止于边界步入口，后续未建模
        占位时序和模型假设见仿真输出
    end note
```

## 已填参考：`FB_Up_LINE_ZY_2` 的 95→96→100→110(入口)

> 依据 `lst-mirror-git @ fb07e26e2968d3026761afb29c09795eb50f4d8a` 的步 95/96/100 实现和步 110 入口。110 之后不在此图范围。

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

## 配套步序表（写入说明书时放在图后）

| 步号 | 等待/分支（原条件名） | 每拍或命中动作 | 下一状态 | 超时 |
|---:|---|---|---:|---|
| 95 | 同通道 `iFrom_NextStation[ch]=10 AND iTo_NextStaion[ch]=10`；或 `Datasize=3 OR xDownCommTimeout` | `UpLine_Z_Descend_Target := lrActPos - UpLine_Z_Descend_Offset` | 96 | `ton_95`，PT=`T#10S`；`Datasize:=3; xDownCommTimeout:=TRUE` 后仍去 96 |
| 96 | `ABS(lrActPos-UpLine_Z_Descend_Target)<=0.5 AND xAxis_Standstill` | 命中直接离开；否则 `iMoveStatus<>30` 时置 `lAbsTargetPos`、`xMoveAbs:=TRUE` | 100（否则留 96） | 原 FB 本步无超时 |
| 100 | 每拍松两路电缸回原位；`NOT (Datasize=3 OR xDownCommTimeout)` 时按 `InOut_UpProductsize` 选 `[0]`/`[1]` 发 20；等待两路 `ELectricStatus.xAtHome` | 见左；离开条件为两路 `xAtHome AND` | 110 | 原 FB 本步无超时 |
| 110 | `iFrom_NextStation[0/1]=20` → 回 `iTo_NextStaion[0/1]:=30` → 120；掉料/超时直接 120；`tonStep110.Q`→`Datasize:=3`→120 | 未在本样例建模，仅按原码列提纲 | 120 | `tonStep110`，PT=`T#10S`；属后续步 |

**边界**：上表步 110 行只是供后续建模的原码提纲；已运行样例只断言 95→96→100→110 入口。轴/电缸的毫秒时刻全为占位假设，见 `examples/scenario_normal.json`、`examples/scenario_timeout.json` 与输出里的“占位时序”节。
