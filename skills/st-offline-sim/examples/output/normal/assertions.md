# 断言结果 — FB_Up_LINE_ZY_2 / 95→96→100→110(入口) / normal_95_96_100_to_110

> 离线模型断言，不是真机验收。

- 结论：**全部通过（14/14）**

| # | 断言 | 结果 | 证据（模型内实测） |
|---:|---|---|---|
| 1 | 正常路径最终进入步 110 入口 | PASS | final_step=110，期望 110 |
| 2 | 步序列严格为 95→96→100→110（无跳步/回头） | PASS | 实际步序列 [95, 96, 100, 110]，期望 [95, 96, 100, 110] |
| 3 | 步 95 收到下工位 10 的同一拍记目标并进 96 | PASS | 跳转 95→96 实测时刻 [0] ms，期望 ==0 |
| 4 | 步 95 记下降目标 = 当前位置 530.0 - 偏移 100.0 = 430.0 | PASS | vars[UpLine_Z_Descend_Target]=430.0，期望 430.0 |
| 5 | 步 96 下发绝对位置目标并置 xMoveAbs | PASS | 动作片段 'InOut_Axis_Z.AxisPara.lAbsTargetPos := UpLine_Z_Descend_Target; InOut_Axis_Z.AxisCmd.xMoveAbs := TRUE' 执行 1 次，要求 >= 1 |
| 6 | 只有位置到 430.0 且 xAxis_Standstill 为真才在 t=900ms 进 100 | PASS | 首次到达步 100 = 900 ms，期望窗口 [900, 900] ms |
| 7 | 步 100 复位两路 ToWork 且置两路 ToHome | PASS | 动作片段 'ELectricCtrl.xAuto_ExeToHome := TRUE' 执行 140 次，要求 >= 2 |
| 8 | 步 100 两路 xAuto_ExeToWork 均被清 FALSE | PASS | 动作片段 'ELectricCtrl.xAuto_ExeToWork := FALSE' 执行 140 次，要求 >= 2 |
| 9 | 步 100 给下工位通道 0 发 20 | PASS | 动作片段 'InOut_Station_commun.iTo_NextStaion[0] := 20' 执行 70 次，要求 >= 1 |
| 10 | 产品通道 1 未被误发 20 | PASS | 禁止动作片段 'InOut_Station_commun.iTo_NextStaion[1] := 20' 执行 0 次，要求 0 |
| 11 | 最终握手字典保留通道 0 发出的 20（电平） | PASS | handshake[InOut_Station_commun.iTo_NextStaion[0]]=20，期望 20 |
| 12 | 仅电缸 1 在 t=1250ms 到位时不能提前进 110 | PASS | 跳转 100→110 全部实测时刻 [1600] ms；禁用窗口 [1250, 1590] ms 内出现 [] |
| 13 | 两个电缸 xAtHome 都为真才在 t=1600ms 进 110 | PASS | 首次到达步 110 = 1600 ms，期望窗口 [1600, 1600] ms |
| 14 | 正常路径不置掉料/超时标志 | PASS | vars[xDownCommTimeout]=false，期望 false |
