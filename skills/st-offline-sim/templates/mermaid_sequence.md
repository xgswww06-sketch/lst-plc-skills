# 握手时序图模板（`sequenceDiagram`，10/20/30）

> 用途：说明上分支 `FB_Up_LINE_ZY_2` 与下工位的接料交接。默认**只输出 Mermaid 文本代码块**；它是根据 ST 与离线轨迹整理的时序说明，不是抓包/在线 Trace，也不是真机依据。

## 填写规则

- 参与者写清角色：本 FB、下工位、另可用 `Z`/`电缸` 表示被控对象；物理对象的返回消息统一写“占位 delay”。
- **10 / 20 / 30 是电平码**：10 请求/允许下料（下工位回 10 表示已夹到料）；20 到位/已松夹/已离开；30 完成/已离开。准确语义以手头版原码注释和在线值为准，不凭本模板臆测设备动作。
- 上分支步 90 发 `iTo_NextStaion[ch]:=10`；步 95 同时要 `iFrom_NextStation[ch]=10` 且本工位仍为 10。`InOut_UpProductsize=1` 用通道 `[0]`，`=2` 用 `[1]`。
- **发 20 在步 100，与松电缸同拍开始**；不是等 `xAtHome` 才发。步 110 等到下工位回 20 才发 30；`tonStep110.Q`（PT 10s）或掉料/超时直接转 120。
- 用 `alt/else` 画正常/超时、发 20/不发 20；用 `par` 表示两路回原位独立但需 AND。时间只写事件/占位假设，不写实测节拍。
- 若只验证到 110 入口，在图中用 `opt`/`Note` 明确后续未建模，不把示意当执行结果。

## 通用骨架

```mermaid
sequenceDiagram
    autonumber
    participant N as 下工位 Next
    participant U as 本 FB 状态机
    participant P as 轴/电缸等被控对象
    U->>N: 10 请求接料（动作写 iTo_NextStaion[ch]）
    N->>U: 10 已夹到料（iFrom_NextStation[ch]）
    Note over U: 原等待/记录条件名与目标赋值
    U->>P: 真实输出命令名
    P-->>U: 占位 delay 后的到位/停稳反馈
    alt 正常路径
        U->>N: 20 已松开/到位
        N->>U: 20 已离开/确认
        U->>N: 30 完成
    else 原超时条件（PT 原值）
        Note over U: 原超时置位与兜底分支
    end
```

## 已填参考：正常交接与超时兜底（上分支 ZY_2）

> 正常路径的 95→96→100→110 入口已由离线样例覆盖；步 100 之后的 20→30 交互按原码步 110 写出示意，样例在进入 110 时停止，未执行这些后续动作。虚线返回全部是占位时序。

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

## 握手码速查与易错点

| 码 | 在本交接中的用法 | 原码位置（本基线） |
|---|---|---|
| 10 | 本工位发接料请求；下工位回 10 表示请求已获响应/已夹到料。步 95 还要求本工位 `iTo` 同为 10，且同一通道 | 步 90 赋值；步 95 条件 |
| 20 | 步 100 本工位松夹后发“已松开/到位”；步 110 等下工位回 20 后才发 30 | 步 100 发送条件排除掉料/超时；步 110 分支 |
| 30 | 步 110 收到下工位 20 后回复完成；掉料/超时不走该握手 | 步 110 → 120 |

- **20 不是步 100 才刚松夹就等 `xAtHome` 再发**：松两路电缸和发 20 都在步 100 每拍执行，`xAtHome AND` 只决定何时进 110。
- **残留码是电平**：若机器人/站间搬运层不覆盖，20/30 可留到下一步；这是仿真中必须保留 `handshake` 字典、不得自动清零的原因。
- **掉料/超时兜底**：步 95 的 `ton_95.Q` 或上游已置 `xDownCommTimeout`/`Datasize=3` 仍会下降并松缸回原位，但步 100 的 `NOT (Datasize=3 OR xDownCommTimeout)` 为假，不发送 20。
- 步 110 具体分支（10s `tonStep110`、回 30→120）在本模板只作后续示意，未纳入已跑样例的断言。
