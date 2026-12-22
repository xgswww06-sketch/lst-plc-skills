# 断言结果 — FB_Up_LINE_ZY_2 / 95→96→100→110(入口) / downcomm_timeout_95_to_110

> 离线模型断言，不是真机验收。

- 结论：**全部通过（13/13）**

| # | 断言 | 结果 | 证据（模型内实测） |
|---:|---|---|---|
| 1 | 超时/掉料兜底最终仍到步 110 入口 | PASS | final_step=110，期望 110 |
| 2 | 超时路径步序列仍为 95→96→100→110 | PASS | 实际步序列 [95, 96, 100, 110]，期望 [95, 96, 100, 110] |
| 3 | ton_95 从 t=0 累计到 t=10000ms 才由 Q 触发 95→96 | PASS | 跳转 95→96 实测时刻 [10000] ms，期望 ==10000 |
| 4 | ton_95 超时后 Datasize 被置为 3（按掉料处理） | PASS | vars[Datasize]=3，期望 3 |
| 5 | ton_95 超时后 xDownCommTimeout 锁存为 TRUE | PASS | vars[xDownCommTimeout]=true，期望 true |
| 6 | 超时分支仍记下降目标 630.0-100.0=530.0 | PASS | vars[UpLine_Z_Descend_Target]=530.0，期望 530.0 |
| 7 | 超时分支同样下降到目标且停稳后在 t=10800ms 进 100 | PASS | 首次到达步 100 = 10800 ms，期望窗口 [10800, 10800] ms |
| 8 | 掉料/超时时步 100 不向通道 0 发 20 | PASS | 禁止动作片段 'InOut_Station_commun.iTo_NextStaion[0] := 20' 执行 0 次，要求 0 |
| 9 | 掉料/超时时步 100 也不向通道 1 发 20 | PASS | 禁止动作片段 'InOut_Station_commun.iTo_NextStaion[1] := 20' 执行 0 次，要求 0 |
| 10 | 未发 20，通道 0 的电平握手码仍是原先的 10 | PASS | handshake[InOut_Station_commun.iTo_NextStaion[0]]=10，期望 10 |
| 11 | 即使按掉料处理，步 100 仍松两路电缸回原位 | PASS | 动作片段 'ELectricCtrl.xAuto_ExeToHome := TRUE' 执行 220 次，要求 >= 2 |
| 12 | 仅电缸 1 在 t=11450ms 到位时不能提前进 110 | PASS | 跳转 100→110 全部实测时刻 [11900] ms；禁用窗口 [11450, 11890] ms 内出现 [] |
| 13 | 两个电缸 xAtHome 都为真才在 t=11900ms 进 110 | PASS | 首次到达步 110 = 11900 ms，期望窗口 [11900, 11900] ms |
