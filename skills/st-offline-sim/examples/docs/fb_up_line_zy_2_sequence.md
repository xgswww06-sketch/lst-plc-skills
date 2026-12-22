# 握手时序图样例：`FB_Up_LINE_ZY_2` 与下工位（10/20/30）

> 本文件是 `templates/mermaid_sequence.md` 的已填样例。正常路径的 95→96→100→110 入口与 `ton_95` 超时兜底已由离线模型覆盖；步 110 之后的 20→30 仅按原码画作后续示意，样例进入 110 就停止，**未执行** 110 的动作。虚线返回全为占位 delay；不是抓包、在线 Trace 或真机依据。

```mermaid
sequenceDiagram
    autonumber
    participant N as 下工位（NextStation）
    participant U as FB_Up_LINE_ZY_2
    participant Z as Z轴 / 两路电缸（占位反馈）

    Note over U: 步90 已发接料请求 10<br/>iTo_NextStaion[通道] := 10
    U->>N: 10 请求/允许下料
    Note over U,N: 步95 等 下工位回 10 且本工位 iTo 仍为 10（同通道）

    alt 正常：下工位已夹到料并回 10
        N->>U: 10 已夹到料
        Note over U: 步95→96<br/>UpLine_Z_Descend_Target := lrActPos - UpLine_Z_Descend_Offset
    else 等不到下工位 10：ton_95.Q（PT 10s）
        Note over U: Datasize:=3 / xDownCommTimeout:=TRUE（按掉料处理）<br/>仍记目标并进 96，但之后不发 20
    end

    U->>Z: 步96 绝对运动到目标（lAbsTargetPos / xMoveAbs:=TRUE）
    Z-->>U: 占位 delay：lrActPos 到目标且 xAxis_Standstill=TRUE
    Note over U: 步96→100

    U->>U: 步100 两路 xAuto_ExeToWork:=FALSE<br/>两路 xAuto_ExeToHome:=TRUE（松电缸）
    alt 非掉料且非超时：按 InOut_UpProductsize 选通道
        U->>N: 20 已松开/到位（通道 0 或 1）
    else Datasize=3 或 xDownCommTimeout
        Note over U: 步100 不发送 20
    end

    par 两路回原位独立到达，离开条件需 AND
        Z-->>U: 占位 delay：UpGrip1 xAtHome=TRUE
    and
        Z-->>U: 占位 delay：UpGrip2 xAtHome=TRUE
    end
    Note over U: 两路 xAtHome 都为 TRUE 后 步100→110

    opt 正常路径的后续握手（原码步110；离线样例止于110入口，未执行）
        N->>U: 20 已离开取料位/确认（iFrom_NextStation[ch]）
        U->>N: 30 完成（iTo_NextStaion[ch] := 30）
        Note over U: 后续转步120；掉料/超时或 tonStep110.Q（PT 10s）则不经 20/30 转 120
    end
```

## 读图要点

- **10**：上分支步 90 先给下工位 `iTo_NextStaion[0/1]:=10`；步 95 要求下工位同通道回 `iFrom_NextStation=10` 且本工位 `iTo` 也仍为 10。正常样例初始 `iTo[0]=10`，t=0ms 注入 `iFrom[0]=10` 后 95→96。
- **20**：步 100 **同拍**松电缸并发 20，不等待 `xAtHome`；`InOut_UpProductsize=1→[0]`、`2→[1]`，掉料/超时（`Datasize=3 OR xDownCommTimeout`）不发。正常样例通道 0 最终为 20、通道 1 未发；超时样例仍为原先请求 10，未置 20。
- **30**：步 110 收到下工位同通道 20 后回 30 再转 120；这一步在样例中只建模到入口。
- **占位**：正常样例中 Z 轴 t=10ms 接收命令、t=900ms 到位停稳；电缸 1/2 分别 t=1250/1600ms 回原位。超时样例 t=10000ms 由 `ton_95.Q` 触发，后续到位/回原位时刻同样是占位。唯一来自原码的精确时间是 TON 的 PT（10s）；实际处理时刻仍取决于模型 tick 与 automode。
- **电平残留**：仿真握手字典不自动清零；20/30 是否被清除由外部站间搬运/通讯代码决定，本 FB 样例范围不假设自动清除。
