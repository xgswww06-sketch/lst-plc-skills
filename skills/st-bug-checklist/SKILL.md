---
name: st-bug-checklist
description: LST 工程 ST 代码排障清单 —— 状态机卡步、双料、握手丢失、报警自锁、计时器不走、到位防抖等现场高频缺陷的排查顺序与判据。当用户报"卡在 N 步 / 报警 / 重复取料 / 没动作 / 等不到"时先看这个。
agent_created: true
---

# ST 现场排障清单（LST 毛巾折叠线）

## 三步定位法

1. **读现场**：步号（`PRG_Main_1.<X>_Auto_Step`）+ 关键位 + 传感器 + `Station.Alarm` + `Control.State_Out.Execute`
2. **问三句**：这一版在等什么条件？那个条件现在是什么值？**谁写它**？
3. **去代码**：拿到条件对应的 `IF`，看它有多少分支、有没有 `ELSE`、有没有超时

> 在线监视的"黑框=当前值"是唯一可信；代码注释可能过时。

## 高频缺陷（每条都是真实案例）

### 1. 报警 → 停机 → 状态机自锁（死循环）

```
诊断位 并进 Station.Alarm → Execute=FALSE → automode=FALSE
   → 要退出的那段逻辑在 IF automode 里面 → 永远退不出 → 诊断位永远保持
```
**案例**：步 50 超时位 `b_Z2_Step50Tout` 并入 `Station.Alarm`，停机后步 50 松夹逻辑不执行 → 常态卡死。
**原则**：诊断/提示位不要进 `Station.Alarm`；只有真正的机械故障才进。自检一句："报警置位后，清掉它的路径还走得到吗？"

### 2. 握手码是电平，会被后一帧覆盖、会残留

`ACT_DataProcess` 每次收到机器人帧就 `Station_commun_UP[0].iFrom_LastStaion[0] := RECIVE[3]`。
**案例**：步 60 消费了 30 但没人清它 → 回步 50 还在等 10，读到 30 → `IF =10` 不成立 → 永远等、`ton_1.IN` 连赋值都没执行。
**修法**：进状态时清残留；加超时兜底；根本解法是解析层**锁存** 10（edge latch），状态机消费后清零。
**谁写 iFrom**：`ACT_DataProcess`（上行 C 字段，条件 B=1/2 → 上分支、B=3/4 → 下分支）；站间 `iFrom_NextStation` 由 `ACT09_UpLine` 从上一站的 `iTo_NextStaion` 搬。

### 3. TON 调用把 IN 清掉

`ton_1(IN:=,PT:=T#0.2S);` 这种空实参调用 + 状态里 `ton_1.IN:=TRUE;` 的混搭写法要核对：
- 每次 `ton()` 调用都会按实参更新 IN；
- `IF ton_1.Q` 所在分支被外面的 `IF automode` / `IF 条件` 包住，条件不成立时 CP 计时器根本不动（`ET=0ms`、`IN=FALSE` 就是抓到的铁证）。
- 排查工具：读 `.IN` `.ET` `.Q` 三个字段。

### 4. 到位防抖：电平 150 ms 等不到"一闪而过"

`tonArrive(IN := bOut AND bIn_EndSensor, PT := T#150MS)` —— 薄布/短布经过光电可能只有几十毫秒，电平保持不到 150 ms → 判"没到"→ 超时报警。
**改为只认上升沿**：`rtEndSensor(CLK:=bIn_EndSensor); IF ... rtEndSensor.Q THEN bArrived:=TRUE;`
**不要**同时要求"上升沿 + 电平再保持 150 ms"。（2026-12-12 出料锁就是这样误报了两次）

### 5. 两条互斥分支之间的缝隙

```st
IF (… OR iFrom=10 OR 30) AND bigfeed THEN 松夹 END_IF      // 大毛巾
IF DelayPackFeedTON.Q AND recodstoppos<1000 THEN 松夹 END_IF // 小毛巾
```
`bigfeed=FALSE` 且 `recodstoppos=1014≥1000` → 两条都不成立 → **卡在步 50**。
**修法**：合并成一条不依赖排他标志的条件；`bigfeed` 只留给放料位计算用。

### 6. 自清零 VAR_IN_OUT 的上升沿竞争

`Inout_start_conveyon := TRUE` 被 FB 消费后自己清 0；如果赋值时它本来就是 TRUE（上一次还没跑完），**没有新上升沿** → 不再启动。
**案例**：步 47 先启动皮带、步 50 松夹时再赋 TRUE 不产生边沿 → 布料永远到不了线尾。
**教训**：不要指望"再赋一次 TRUE"能重新触发；要么只在时机到的那一步启动，要么先等它回 FALSE 再置位。**还想清楚定长运动会不会把已在传感器的料顶飞**（反例：松夹后再触发一次 → 料掉线）。

### 7. 定时器被状态门控

`tonDischg(IN := bOut_Dischg AND automode, …)`：一停自动定时就冻结（这是当时有意要的"暂停冻结"）；反过来 `tonStep50(IN := step=50)` 在停机后仍然跑 → 超时位永远 TRUE。
要明确："这个计时器在停机时该不该停？"

### 8. 其它小坑

- 步号 0 用 `InOut_Auto_Step = 0 AND NOT automode` 作复位条件，但步 60 停下时步号不是 0 → 复位条件不成立。
- `iFrom_LastStaion[0]` 全零帧（`TD,0,0,0,0`）会清 0（ACT_DataProcess 51-54 行）。
- `ACT09_UpLine` 第 91 行：`Station_commun_UP[1].iFrom := Station_commun_UP[0].iTo_NextStaion[0]`（站间，不是机器人）。
- 用 `IF automode` 包住"退出/复位"类动作要格外小心（见第 1 条）。
- 改动后如果某状态没跑完就停，**复位后从哪一步继续**要看步号是否归零（在线修改不归零）。

## 验证工具

- `monitor_variables` 1 s × 120 s，6~8 个变量；看变化点。
- 机器人收发：`ST105TCP_Sever.sSendLog[0..49]` + `iSendLogSrc`（1 上分支 / 2 下分支 / 3 DetectZ1 / 4 DetectZ2）、`sSendLogLast`、`iSendLogIdx`。
- `GVL.iRobotMsgCnt`：上电以来收到几帧（=0 说明还没收到过）。
- 时序要精确到 ms：`trace_analyze_variables`。

---

## 附录 A：本项目编码约定（只约束**新增/改动**的代码）

> 现有 188 个文件是历史风格 —— **不要**为了"规范"去重命名/重构旧代码。新写或改动的部分按下面来。

| 前缀 | 含义 | 例 |
|---|---|---|
| `bIN_` / `bIn_` | 输入 BOOL | `bIN_GripSensor` |
| `InOut_` | VAR_IN_OUT 接口 | `InOut_Axis_Z1` |
| `Out_` | 输出 | `Out_PackFeeding` |
| `b` / `x` | BOOL（`x` 多为状态/标志） | `bPath_ToConveyor`、`xAthome` |
| `i` | INT | `iFrom_LastStaion` |
| `lr` / `l` | LREAL | `lrActPos`、`lAbsTargetPos` |
| `ton` / `tonXxx` | TON 实例 | `tonStep50` |
| `rt` / `rtXxx` | R_TRIG | `rtEndSensor` |

- 注释中文；缩进用 **Tab**；改动处标 `//[新增]`、`//[改]`（保留原句再加说明）。
- 成组字段用 DUT/STRUCT（`DUT_*` / `ST_*`）；接口参数成组用 `VAR_IN_OUT` 结构体。**新代码不要平铺复制一大段同名变量**。
- 新 FB 接口参数命名：`bIn_Xxx` / `xIn_Xxx` / `tIn_Xxx` / `bOut_Xxx`（与现有 `InOut_Cy_UpGrip1` 风格并存即可）。
- **绝不改 `DataSave_Process` 的字段**（ADR+SIZEOF 整体保存，加字段会废掉 `C:/Datamaintain` 配方）→ 新参数放独立 GVL / 独立结构体。
- 改动前先看 mirror / git 历史；改完 compile 0 error；不擅自下载。

## 附录 B：工业安全红线（写逻辑前先过一遍）

1. **急停/暂停语义先问清**：定时器若要在暂停时冻结 → `IN := 条件 AND automode`（或 `AND NOT bPause`）；若暂停时也要计时 → 显式注释。绝不能一边 `IF automode` 门控整个分支、一边又指望超时来解套（→ 死锁，见第 1 节）。
2. **报警/诊断不得成为唯一出口**：把某位并入 `Station.Alarm` 前自问："报警置位后，清它的路径还走得到吗？" 状态机里**退出/复位类动作放在 `IF automode` 之外**。
3. **传感器防抖**：先确认硬件滤波；对"一闪而过"的信号（布料经过光电、短脉冲）用**上升沿锁存**（R_TRIG / `bArrived`），不要只用电平 + 长延时。
4. **动作互锁**：两侧动作之间要有交叉条件（`NOT b_Z2_Packing`、`NOT 对方线 Busy`…）；修改取料/放料条件时，检查原本互锁的项是否被删掉。
5. **超时兜底**：每个"等外部信号"的步都要有超时（`tonStepXX` + `xStepXXTout`）+ 明确异常去向（按掉料 / 返回上一步 / 报警），**只执行一次**、可复位。
6. **安全动作不自动化**：不盲目挂同步（可能还夹着料→撕料）；不盲目松夹；不把运动类动作放进"超时自动恢复"。
7. **"所有情况"要问清**：改步序时确认异常路径（`Datasize=3`、超时、掉料）是否也要走新动作 —— 2026-12-14 的"所有情况都降 100"就是例子。
