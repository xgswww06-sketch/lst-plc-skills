---
name: lst-towel-line
description: LST 毛巾折叠线 PLC 工程知识库 —— 工位拓扑、各 FB 的步号地图、握手码 10/20/30 语义、传感器映射、机器人 TCP 帧、关键变量与历史改动。当要读 LST20261220AAA（或后续版本）工程的 ST、查某个步号/变量的含义、分析输送线/料斗/上分支/下分支流程时使用。
agent_created: true
---

# LST 毛巾折叠线 PLC 工程知识（截至 2026-12-22）

> 以 `E:\Deepseek harness\lst-mirror-git` 的最新 mirror 为准；本文是"地图"，细节去 mirror 核对。
> 工程：`E:\TD-CODESYS\CODESYS-WORK\20261209\LST20261220AAA.project`（每天可能换名，看窗口标题）

## 目录结构

```
Device\Plc Logic\Application\
  c_PRG\PRG_Main_1\            动作列表：ACT00_MachineSystem / ACT06_MainLine / ACT09_UpLine / ACT10_DownLine …
  c_PRG\PRG_Main_1.st          PRG_Main_1 声明（含 MainLine_ZY1/2_Auto_Step、b_Zx_Packing、各 FB 实例）
  自动流程程序\ZX功能块（ABS）\  Main_Z1_ABS / Main_Z2_ABS（料斗 Z1/Z2）…
  自动流程程序\上分支功能块\      FB_Up_LINE_ZY_2（上理边，实例 PRG_Main_1.FB_UpLine_ZY）、FB_Up_LINE_X1/X2/X3、ZY_1
  自动流程程序\下分支功能块\      FB_DOWN_LINE_ZY_2 …
  自动流程程序\输送线功能块\      FB_MoveFeed（料斗 Z1/Z2 线）
  TCPIP_DUT\TCP\…\ST105TCP_Sever\  ACT_ToolTeach（发帧）、ACT_DataProcess（收帧解析）
  文件保存：DataSave\DataSave    DataSave_Process（配方/保存，别加字段）
  GVL / GVL_HMI / GVL_Productsize …（全局）
```

## 料斗 Main_Z1_ABS / Main_Z2_ABS

步地图：`0 → 5 → 10 → 15 → 20 → 30 → (32|31→10) → 33 → 34 → 44 → 45 → (46|47) → 48/49 → 50 → 55 → 56 → 57 → 60 → 0`

- **10**：取料条件 `(X114 OR haveFeed) AND NOT X119 AND NOT X120 AND NOT 对方Packing AND NOT fb_ZxConveyor.OUT_MoveFeeding`（2026-12-12 删了 `bZxLineBusy` 与 `ProductNum` 条件）
- **33/34**：测量停位 → `recodstoppos := lrActPos - lPosition[PickZ1_zreo_Pos]`；`bigfeed := TRUE`（到测量位 1320 且有测量信号）
- **45**：`posDone[Measure] AND bIN_Sensor_Mearsure`（且对方不忙）→ **46**（提升交接），否则 **47**（自己放料）
- **46 路径**：发 20 → 等 `iFrom_NextStation=20` → 49 下降到 Place → 50 松夹（此时夹爪是空的，提升取走了料）
- **47 路径**：`Inout_start_conveyon:=TRUE`、吹气 1300ms、`xPosGo[Place]` → 50 松夹 → 55 → 56 → 57 → 60
- **50 松夹（2026-12-12 起）**：`IF DelayPackFeedTON.Q THEN … 松夹`（到位后 2 s；`DelayPackFeedTON(IN:=,PT:=T#2S)`）。原来的 `bigfeed` / `recodstoppos<1000` 两个互斥分支已删除。
- **56**：夹爪 `xAthome` 后 `InOut_Blow.BlowCtrl.xAuto_Blow := FALSE`（吹气改到这一步才断；原来在步 50 松夹前就断气）
- **步 50 超时指示**：`tonStep50`（5 s）→ `bOut_Step50Tout`，**不进 Station.Alarm**，离开步 50 自动清。
- 吹气：`Fb_BlowControl.xBlowOut := (xHMI_Blow OR xAuto_Blow) AND (xModeSelect OR tpBlow.Q)`，`xAuto_Blow:=FALSE` 立即断气。
- **出料锁(GVL_DischgLock / b_Zx_Dischg / DischgTout) 已于 2026-12-12 全部删除**，不要再引用。

### 传感器（DIVar）
| 位 | 含义 |
|---|---|
| X114 | 料仓有料（`bIn_Sensor_Hopper_Lower` 的主要项） |
| X115 / X116 | Z1 / Z2 测量光栅（`bIN_Sensor_Mearsure := NOT X115` → 取反后 TRUE=有料） |
| X117 / X118 | Z1 / Z2 夹爪空夹到位（TRUE=空夹） |
| X119 / X120 | Z1 / Z2 输送线线尾 |
| X201 / X202 | 上理边 Y2 / Y1 激光（ACT09 中 `IN_Y1_Senson:=X202`, `IN_Y2_Senson:=X201`） |
| X205 | 上分支长度激光 |

## 上分支 FB_Up_LINE_ZY_2（实例 PRG_Main_1.FB_UpLine_ZY）

步：`0,7,10,15,20,30,40,50,56,55,58,60,65,70,75,80,82,83,85,88,90,95,96,100,110,120,125,130`

| 步 | 做什么 |
|---|---|
| 50 | 等机器人 10 (`iFrom_LastStaion[0]=10`) → `ton_1.IN:=TRUE` → 0.2s → `UpTcpSentExcute:=TRUE` → 56 |
| 56 | 等"允许下料"报文发出 → 55 |
| 55 | 等机器人 20（到交接位）→ 58 → 60 |
| 60 | 等 30（或 10）→ 挂同步 (`Axis_*_CAMInSlice_FBMode:=1`) → 65；6s 超时兜底 |
| 70 | 展开，夹紧（电缸 ToWork）→ 75 → 80… |
| 88 | 浴巾(Datasize=1) 且 `Y_Travel_Sum>=Y_Travel_Min` → Z 伸到 `UpLine_Z_TowelUp_Pos`=630 |
| **95** | 收到下工位 10（X1 已夹到料）或 Datasize=3/超时 → 记录 `UpLine_Z_Descend_Target := lrActPos - UpLine_Z_Descend_Offset(100)` → 96 |
| **96** | (2026-12-14 新增) Z 绝对下降到目标，`ABS(位置-目标)<=0.5 AND xAxis_Standstill` → 100 |
| **100** | 松电缸（`UpGrip1/2.ELectricCtrl.xAuto_ExeToHome:=TRUE`）+ 给下工位发 20；两个 `ELectricStatus.xAtHome` 才 → 110（掉料/超时 Don't send 20） |
| 110 | 等 X1 回 20 → 回 30 → 120；10 s 超时 |
| 120 | 浴巾：Z 退到 `UpLine_Z_Retract_Pos`=450 → 125 |
| 125/130 | Y1、Z、Y2 去取料位 → 回 0 |

- Z 轴运动写法：`Axis_Z.AxisPara.lAbsTargetPos := 目标; Axis_Z.AxisCmd.xMoveAbs := TRUE;`；到位判定 `ABS(lrActPos-目标)<=0.5 AND xAxis_Standstill`；`iMoveStatus<>30` 才下发。
- 上分支电缸：`InOut_Cy_UpGrip1/2 : DUT_ELectricVar`，`ELectricCtrl.xAuto_ExeToHome/ToWork`，状态 `ELectricStatus.xAtHome/xAtWork`。
- Z 位置参数：`UpLine_Z_InSyncEnd_Pos:=240`、`UpLine_Z_TowelUp_Pos:=630`、`UpLine_Z_Retract_Pos:=450`、`UpLine_Z_Descend_Offset:=100`、`UpLine_Z_Descend_Target`；`Y_Travel_Min:=400`、`xYFixedStroke:=TRUE`。
- 有谓词 `tonStep55/56/60/110/70`、`xStep55Tout/xStep60Tout/xSyncTimeout/xDownCommTimeout` 等超时兜底与 `GVL.xUpRobotHsTimeout`。

### X1（FB_Up_LINE_X1）
- 步 40：X1 夹到料 → `iTo_LastStaion[0] := 10`（这就是上分支步 95 等的 10）
- 步 50：收到上工位 20 → `iTo_LastStaion[0] := 20`
- 步 100 左右：`iTo_NextStaion[0] := 10` 请求下工位；`iTo_NextStaion[0]:=0` 收尾
- 实例：`PRG_Main_1.FB_UpLine_X1`，步变量 `PRG_Main_1.UpLine_X1_Auto_Step`

## 握手协议

- `Station_commun_UP[0]`（上分支主站）/ `Station_commun_Down[0]` / `Station_commun_Robot[0..1]` / `Station_commun_Z1UP` …
- `iFrom_LastStaion[0]` = 上级（机器人）发来的码；`iTo_LastStaion[0]` = 本工位回给上级
- `iFrom_NextStation[0/1]` = 下工位发来；`iTo_NextStaion[0/1]` = 发给下工位（[0]/[1] 分别对应 Productsize 1 / 2 通道）
- **码义**：10 = 请求/允许下料（X1 夹到料 / 机器人请求）；20 = 到位 / 已夹紧 / 已松开；30 = 完成 / 已离开
- 写 iFrom 的地方：`ACT_DataProcess`（机器人帧，见下）；`ACT09_UpLine` 第 91/109/124 行做站间搬运（`UP[1].iFrom := UP[0].iTo_NextStaion[0]` 等）
- `ACT_DataProcess` 关键行：`RECIVE[1]` → Robot iFrom（D=1→Robot[0]，D=2/0→Robot[1]）；`RECIVE[2]=1|2` → `GVL_Productsize[1]:=RECIVE[2]`、`UP[0].iFrom_LastStaion[0]:=RECIVE[3]`；`RECIVE[2]=3|4` → 下分支；**全零帧 `TD,0,0,0,0` 会把 UP/Down 的 iFrom 清 0**
- 历史坑：30 消费后没人清 → 残留 30 卡在步 50（等 10）；改法见 `st-bug-checklist`

## 机器人 TCP

- `ST105TCP_Sever`：`192.168.1.100:58000`，ISO-on-TCP；**单客户端、无 keepalive**（客户端死了服务器可能卡在 xActive）
- 帧：`TD,A,B,C,D\r\n`（`RECIVE[1]=A, [2]=B, [3]=C, [4]=D`）
- `ACT_ToolTeach`：`iLeftToolState` 10 → 20 → 30；`Send[1..4]`；`UpTcpSentExcute/DownTcpSentExcute/DetectSentExcute/DetectSentZ2Excute` 为触发源
  - `iSendSrc`：1=上分支(Up)、2=下分支(Down)、3=Detect Z1、4=Detect Z2
  - Detect 帧：`TD,10,<型号>,0,0`（B 字段 = `iTo_LastStaion[1]`，由 `CeLian` 按 `ProductNum_Z1/Z2` 写 1..5 后步 20 才置 DetectSentExcute）
  - Up/Down 帧：`TD,0,0,<safe>,<station>`（B=0 是正常的！）
- 发送环形日志：`ST105TCP_Sever.sSendLog[0..49]`、`iSendLogSrc[i]`、`sSendLogLast`、`iSendLogIdx`、`iSendLogCnt`

## 其它

- `GVL_HMI.xReset / xStart / xStop / xManualAuto / bSingleStep_Enable / bSingleStepActive`
- `Control.State_Out.Execute` → 自动模式；`automode := Execute AND (bSingleStep_Enable=FALSE OR bSingleStepActive)`
- `Station.Alarm` 汇总在 `ACT00_MachineSystem`（轴报警 OR 气缸报警 OR …）
- `DataSave_Process` 用 `ADR+SIZEOF` 保存 → **不要往它里加字段**（会让 `C:/Datamaintain` 配方失效）
- `GVL_Productsize[1..2]`、`GVL.ProductNum[]`、`PRG_Main_1.RECODPRODUCT[]`、`PRG_Main_1.b_Z1_Packing / b_Z2_Packing`
- 周界：`ACT09_UpLine` 调 FB_UpLine_ZY、FB_UpLine_X1/X2/X3、fb_celian 等；`ACT06_MainLine` 调 Z1RUN/Z2RUN

## 历史改动（重要节点）

| 日期 | 内容 |
|---|---|
| 12-11~12 | 料斗出料锁（GVL_DischgLock）实现→ 反复修正 → **12-12 全部删除** |
| 12-12 | 步 50 松夹条件简化（去掉 bigfeed/recodstoppos）；`bOut_Step50Tout` 保留（不进 Alarm） |
| 12-12 | `FB_MoveFeed` 步 100 改为无条件复位回 0（原来 In_start/In_NGstart 卡 TRUE 会自锁） |
| 12-14 | 上分支 ZY：新增步 96（Z 先下降 100），步 100 才松电缸并发 20 |
| 12-14 后 | `FB_Up_LINE_ZY_2` 步 60 增加"也认 10"兜底、`tonStep60` 6s 超时等（见 mirror 注释） |
| 12-20~21 | 工程换为 `LST20261220AAA`（各种修：X1 死锁、吹气/拨料重试、尾部时间、产品 5 超时… —— 以 git 历史为准） |

**每次改完**：`mirror_export` 到 `E:\Deepseek harness\lst-mirror-git` → `git commit`（脚本：`lst-plc-skills\scripts\snapshot-commit.ps1`）。
