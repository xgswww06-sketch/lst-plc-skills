# 步序轨迹 — FB_Up_LINE_ZY_2 / 95→96→100→110(入口) / normal_95_96_100_to_110

> 离线仿真记录，不是真机依据；PASS/轨迹不代表 PLC 已按此运行或可以下载。

- 场景说明：正常路径：本工位步 90 已发 10；下工位通道 0 回 10 → 步 95 记目标 430.0 → 步 96 发绝对运动命令 → 到位停稳进 100 → 松电缸并发 20 → 两个电缸 xAtHome 都为真后进 110（停止边界）。
- tick：10 ms；仿真推进到 1600 ms；结束原因：`reached_stop_step:110`
- 最终步：110；步序列：`95 → 96 → 100 → 110`
- 约定：每拍最多执行一个 CASE 分支；跳转后的新步下一拍才扫描。
- 原码基线：lst-mirror-git @ fb07e26e2968d3026761afb29c09795eb50f4d8a · FB_Up_LINE_ZY_2.st L564-L613

## 模型假设与边界

- 范围仅步 95、96、100 的实际转移与步 110 入口；110 是停止边界，不执行其后逻辑。
- 外层 IF automode 合入各 guard / TimeoutSpec.enabled；automode=FALSE 时不动作也不跳转。
- ton_95 按“等待下工位接料时 IN=TRUE，累计 10s，离开步 95 复位”的代码意图建模；镜像顶部 ton_95(IN:=,PT:=T#10S) 空实参调用的编译器细节未复刻，真机超时须在线 Trace 核对。
- 握手码是无锁存语义的电平字典；输出动作只显式写值，引擎不会自动清 10/20/30。
- 轴 Z、两个电缸的反馈均由 scenario 的 sensor 事件驱动；到位时刻是人为占位，非实测节拍/物理仿真。
- Datasize/UpProductsize 初值只是场景输入，用于路径选择；本样例未验证完整 FB 的其他分支。

## 占位时序（非实测，不得当真机依据）

- Z 轴驱动器接收绝对运动命令：t=10ms 置 xMoveAbs，t=20ms 才把 iMoveStatus 置 30；delay=10 ms；假设：占位：只用于证明命令与反馈分离时步 96 会等待；不是驱动器实测响应时间。
- Z 轴从 530.0 下降到 430.0 并停稳：t=10ms 发令，t=900ms 才给到位反馈；delay=890 ms；假设：占位：人为给 890ms 行程时间，令 lrActPos=430.0、xAxis_Standstill=TRUE；不是轴动力学或真机节拍。
- 电缸 1 从步 100 松夹命令到 xAtHome：t=910ms 首次执行步 100 松夹输出，t=1250ms 回原位；delay=340 ms；假设：占位：仅让电缸 1 先到位，验证单个 xAtHome 不足以离开步 100；不是实测时间。
- 电缸 2 从步 100 松夹命令到 xAtHome：t=910ms 首次执行步 100 松夹输出，t=1600ms 回原位；delay=690 ms；假设：占位：人为晚于电缸 1；不是实测时间。

## 步跳变

| 时间(ms) | tick | 入步 | 出步 | 命中条件 / 超时 | 本拍动作 |
|---:|---:|---:|---:|---|---|
| 0 | 0 | 95 | 96 | (InOut_Station_commun.iFrom_NextStation[0]=10 AND InOut_Station_commun.iTo_NextStaion[0]=10) OR (InOut_Station_commun.iFrom_NextStation[1]=10 AND InOut_Station_commun.iTo_NextStaion[1]=10) OR Datasize=3 OR xDownCommTimeout | UpLine_Z_Descend_Target := InOut_Axis_Z.AxisStatus.lrActPos - UpLine_Z_Descend_Offset |
| 900 | 90 | 96 | 100 | ABS(InOut_Axis_Z.AxisStatus.lrActPos-UpLine_Z_Descend_Target)<=0.5 AND InOut_Axis_Z.AxisStatus.xAxis_Standstill | — |
| 1600 | 160 | 100 | 110 | InOut_Cy_UpGrip1.ELectricStatus.xAtHome AND InOut_Cy_UpGrip2.ELectricStatus.xAtHome | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 |

## 每拍轨迹

| 时间(ms) | 入步 | 出步 | 输入事件 | 命中条件 / 超时 | 执行动作 | TON |
|---:|---:|---:|---|---|---|---|
| 0 | 95 | 96 | handshake: InOut_Station_commun.iFrom_NextStation[0]=10 [下工位回 10；本工位 iTo_NextStaion[0] 在 initial 中已是 10] | (InOut_Station_commun.iFrom_NextStation[0]=10 AND InOut_Station_commun.iTo_NextStaion[0]=10) OR (InOut_Station_commun.iFrom_NextStation[1]=10 AND InOut_Station_commun.iTo_NextStaion[1]=10) OR Datasize=3 OR xDownCommTimeout | UpLine_Z_Descend_Target := InOut_Axis_Z.AxisStatus.lrActPos - UpLine_Z_Descend_Offset | ton_95: ET=0/10000ms Q=FALSE |
| 10 | 96 | 96 | — | InOut_Axis_Z.AxisStatus.iMoveStatus<>30 | InOut_Axis_Z.AxisPara.lAbsTargetPos := UpLine_Z_Descend_Target; InOut_Axis_Z.AxisCmd.xMoveAbs := TRUE | — |
| 20 | 96 | 96 | sensor: InOut_Axis_Z.AxisStatus.iMoveStatus=30, InOut_Axis_Z.AxisStatus.xAxis_Standstill=false [占位反馈：t=10ms 下发绝对运动后驱动器才进入运行/离位] | — | — | — |
| 30 | 96 | 96 | — | — | — | — |
| 40 | 96 | 96 | — | — | — | — |
| 50 | 96 | 96 | — | — | — | — |
| 60 | 96 | 96 | — | — | — | — |
| 70 | 96 | 96 | — | — | — | — |
| 80 | 96 | 96 | — | — | — | — |
| 90 | 96 | 96 | — | — | — | — |
| 100 | 96 | 96 | — | — | — | — |
| 110 | 96 | 96 | — | — | — | — |
| 120 | 96 | 96 | — | — | — | — |
| 130 | 96 | 96 | — | — | — | — |
| 140 | 96 | 96 | — | — | — | — |
| 150 | 96 | 96 | — | — | — | — |
| 160 | 96 | 96 | — | — | — | — |
| 170 | 96 | 96 | — | — | — | — |
| 180 | 96 | 96 | — | — | — | — |
| 190 | 96 | 96 | — | — | — | — |
| 200 | 96 | 96 | — | — | — | — |
| 210 | 96 | 96 | — | — | — | — |
| 220 | 96 | 96 | — | — | — | — |
| 230 | 96 | 96 | — | — | — | — |
| 240 | 96 | 96 | — | — | — | — |
| 250 | 96 | 96 | — | — | — | — |
| 260 | 96 | 96 | — | — | — | — |
| 270 | 96 | 96 | — | — | — | — |
| 280 | 96 | 96 | — | — | — | — |
| 290 | 96 | 96 | — | — | — | — |
| 300 | 96 | 96 | — | — | — | — |
| 310 | 96 | 96 | — | — | — | — |
| 320 | 96 | 96 | — | — | — | — |
| 330 | 96 | 96 | — | — | — | — |
| 340 | 96 | 96 | — | — | — | — |
| 350 | 96 | 96 | — | — | — | — |
| 360 | 96 | 96 | — | — | — | — |
| 370 | 96 | 96 | — | — | — | — |
| 380 | 96 | 96 | — | — | — | — |
| 390 | 96 | 96 | — | — | — | — |
| 400 | 96 | 96 | — | — | — | — |
| 410 | 96 | 96 | — | — | — | — |
| 420 | 96 | 96 | — | — | — | — |
| 430 | 96 | 96 | — | — | — | — |
| 440 | 96 | 96 | — | — | — | — |
| 450 | 96 | 96 | — | — | — | — |
| 460 | 96 | 96 | — | — | — | — |
| 470 | 96 | 96 | — | — | — | — |
| 480 | 96 | 96 | — | — | — | — |
| 490 | 96 | 96 | — | — | — | — |
| 500 | 96 | 96 | — | — | — | — |
| 510 | 96 | 96 | — | — | — | — |
| 520 | 96 | 96 | — | — | — | — |
| 530 | 96 | 96 | — | — | — | — |
| 540 | 96 | 96 | — | — | — | — |
| 550 | 96 | 96 | — | — | — | — |
| 560 | 96 | 96 | — | — | — | — |
| 570 | 96 | 96 | — | — | — | — |
| 580 | 96 | 96 | — | — | — | — |
| 590 | 96 | 96 | — | — | — | — |
| 600 | 96 | 96 | — | — | — | — |
| 610 | 96 | 96 | — | — | — | — |
| 620 | 96 | 96 | — | — | — | — |
| 630 | 96 | 96 | — | — | — | — |
| 640 | 96 | 96 | — | — | — | — |
| 650 | 96 | 96 | — | — | — | — |
| 660 | 96 | 96 | — | — | — | — |
| 670 | 96 | 96 | — | — | — | — |
| 680 | 96 | 96 | — | — | — | — |
| 690 | 96 | 96 | — | — | — | — |
| 700 | 96 | 96 | — | — | — | — |
| 710 | 96 | 96 | — | — | — | — |
| 720 | 96 | 96 | — | — | — | — |
| 730 | 96 | 96 | — | — | — | — |
| 740 | 96 | 96 | — | — | — | — |
| 750 | 96 | 96 | — | — | — | — |
| 760 | 96 | 96 | — | — | — | — |
| 770 | 96 | 96 | — | — | — | — |
| 780 | 96 | 96 | — | — | — | — |
| 790 | 96 | 96 | — | — | — | — |
| 800 | 96 | 96 | — | — | — | — |
| 810 | 96 | 96 | — | — | — | — |
| 820 | 96 | 96 | — | — | — | — |
| 830 | 96 | 96 | — | — | — | — |
| 840 | 96 | 96 | — | — | — | — |
| 850 | 96 | 96 | — | — | — | — |
| 860 | 96 | 96 | — | — | — | — |
| 870 | 96 | 96 | — | — | — | — |
| 880 | 96 | 96 | — | — | — | — |
| 890 | 96 | 96 | — | — | — | — |
| 900 | 96 | 100 | sensor: InOut_Axis_Z.AxisStatus.lrActPos=430.0, InOut_Axis_Z.AxisStatus.xAxis_Standstill=true, InOut_Axis_Z.AxisStatus.iMoveStatus=0 [占位到位：绝对位置 530.0-100.0=430.0 且停稳] | ABS(InOut_Axis_Z.AxisStatus.lrActPos-UpLine_Z_Descend_Target)<=0.5 AND InOut_Axis_Z.AxisStatus.xAxis_Standstill | — | — |
| 910 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 920 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 930 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 940 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 950 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 960 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 970 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 980 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 990 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1000 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1010 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1020 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1030 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1040 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1050 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1060 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1070 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1080 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1090 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1100 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1110 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1120 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1130 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1140 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1150 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1160 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1170 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1180 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1190 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1200 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1210 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1220 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1230 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1240 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1250 | 100 | 100 | sensor: InOut_Cy_UpGrip1.ELectricStatus.xAtHome=true, InOut_Cy_UpGrip1.ELectricStatus.xAtWork=false [占位反馈：只有电缸 1 回原位] | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1260 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1270 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1280 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1290 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1300 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1310 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1320 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1330 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1340 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1350 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1360 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1370 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1380 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1390 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1400 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1410 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1420 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1430 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1440 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1450 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1460 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1470 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1480 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1490 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1500 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1510 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1520 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1530 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1540 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1550 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1560 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1570 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1580 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1590 | 100 | 100 | — | — | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
| 1600 | 100 | 110 | sensor: InOut_Cy_UpGrip2.ELectricStatus.xAtHome=true, InOut_Cy_UpGrip2.ELectricStatus.xAtWork=false [占位反馈：电缸 2 也回原位，两路 xAtHome 同时为真] | InOut_Cy_UpGrip1.ELectricStatus.xAtHome AND InOut_Cy_UpGrip2.ELectricStatus.xAtHome | InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToWork := FALSE<br>InOut_Cy_UpGrip1.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Cy_UpGrip2.ELectricCtrl.xAuto_ExeToHome := TRUE<br>InOut_Station_commun.iTo_NextStaion[0] := 20 | — |
