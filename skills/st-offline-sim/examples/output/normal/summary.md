# 离线仿真摘要 — FB_Up_LINE_ZY_2 / 95→96→100→110(入口)

> 仅证明该状态表在给定事件脚本下满足断言，不是 CODESYS 编译/在线结果，不是下载或改动的授权依据。

- 场景：normal_95_96_100_to_110
- 场景说明：正常路径：本工位步 90 已发 10；下工位通道 0 回 10 → 步 95 记目标 430.0 → 步 96 发绝对运动命令 → 到位停稳进 100 → 松电缸并发 20 → 两个电缸 xAtHome 都为真后进 110（停止边界）。
- tick：10 ms；推进：1600 ms；结束：`reached_stop_step:110`
- 最终步：110
- 步序列：`95 → 96 → 100 → 110`
- 断言：14/14 PASS
- 原码基线：lst-mirror-git @ fb07e26e2968d3026761afb29c09795eb50f4d8a · FB_Up_LINE_ZY_2.st L564-L613

## 模型假设与边界

- 范围仅步 95、96、100 的实际转移与步 110 入口；110 是停止边界，不执行其后逻辑。
- 外层 IF automode 合入各 guard / TimeoutSpec.enabled；automode=FALSE 时不动作也不跳转。
- ton_95 按“等待下工位接料时 IN=TRUE，累计 10s，离开步 95 复位”的代码意图建模；镜像顶部 ton_95(IN:=,PT:=T#10S) 空实参调用的编译器细节未复刻，真机超时须在线 Trace 核对。
- 握手码是无锁存语义的电平字典；输出动作只显式写值，引擎不会自动清 10/20/30。
- 轴 Z、两个电缸的反馈均由 scenario 的 sensor 事件驱动；到位时刻是人为占位，非实测节拍/物理仿真。
- Datasize/UpProductsize 初值只是场景输入，用于路径选择；本样例未验证完整 FB 的其他分支。

## 占位时序（非实测）

- Z 轴驱动器接收绝对运动命令：t=10ms 置 xMoveAbs，t=20ms 才把 iMoveStatus 置 30；delay=10 ms；假设：占位：只用于证明命令与反馈分离时步 96 会等待；不是驱动器实测响应时间。
- Z 轴从 530.0 下降到 430.0 并停稳：t=10ms 发令，t=900ms 才给到位反馈；delay=890 ms；假设：占位：人为给 890ms 行程时间，令 lrActPos=430.0、xAxis_Standstill=TRUE；不是轴动力学或真机节拍。
- 电缸 1 从步 100 松夹命令到 xAtHome：t=910ms 首次执行步 100 松夹输出，t=1250ms 回原位；delay=340 ms；假设：占位：仅让电缸 1 先到位，验证单个 xAtHome 不足以离开步 100；不是实测时间。
- 电缸 2 从步 100 松夹命令到 xAtHome：t=910ms 首次执行步 100 松夹输出，t=1600ms 回原位；delay=690 ms；假设：占位：人为晚于电缸 1；不是实测时间。

## 最终握手码（非零项）

- `InOut_Station_commun.iFrom_NextStation[0]` = 10
- `InOut_Station_commun.iTo_NextStaion[0]` = 20
