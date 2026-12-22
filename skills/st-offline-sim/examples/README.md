# 已跑通样例：`FB_Up_LINE_ZY_2` 的 95→96→100→110(入口)

> **仅离线验证，不是真机依据。** 本目录没有修改 `.project`、没有调用 CODESYS、没有下载；所有轴/电缸时序是事件脚本里的占位 delay，不是实测节拍。

## 复现

用 DSH 自带 Python（绝对路径，无需激活虚拟环境，无第三方依赖）：

```powershell
$py = 'C:\Users\30475\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py -X utf8 'C:\Users\30475\.dsh\skills\st-offline-sim\examples\fb_up_line_zy_2.py'
```

已验证环境：Python 3.12.14。退出码 0 表示两个场景所有断言 PASS；输出会重写 `examples/output/` 下的文件。

引擎自检（TON 毫秒累计、R_TRIG 上升沿、每拍只执行一个 CASE 分支、握手电平保留、超时复位、断言 FAIL 等）：

```powershell
Set-Location 'C:\Users\30475\.dsh\skills\st-offline-sim'
& $py -X utf8 -m unittest discover -s tests -v
```

## 已生成结果

| 场景 | 文件 | 结果 | 步序列（模型内） |
|---|---|---|---|
| 正常握手 | `scenario_normal.json` → `output/normal/` | **14/14 PASS**，最终步 110，结束于 1600 ms | `95 → 96 → 100 → 110` |
| 等不到下工位 10 | `scenario_timeout.json` → `output/timeout_downcomm/` | **13/13 PASS**，最终步 110，结束于 11900 ms | `95 → 96 → 100 → 110` |

每个输出目录都有：`trace.csv`（每拍）、`trace.md`（跳变+每拍+占位标注）、`assertions.md`（逐条 PASS/FAIL+证据）、`summary.md`（范围/假设）。时间 1600/11900 ms 只是场景推进到的时刻，不是真机节拍承诺。

## 模型实际验证的链条

1. **95**：本工位 `iTo_NextStaion[0]=10`；收到下工位 `iFrom_NextStation[0]=10` → 同拍 `UpLine_Z_Descend_Target := lrActPos - UpLine_Z_Descend_Offset`（正常 530.0−100.0=430.0；超时场景 630.0−100.0=530.0）→ 96。
2. **96**：位置偏差不在 ±0.5 或未停稳时不提前进 100；`iMoveStatus<>30` 时写 `lAbsTargetPos`、置 `xMoveAbs:=TRUE`。占位反馈使位置到目标且 `xAxis_Standstill=TRUE` 的当拍才进 100。
3. **100**：下一拍起每拍两路 `xAuto_ExeToWork:=FALSE`、`xAuto_ExeToHome:=TRUE`；正常非掉料/非超时按 `InOut_UpProductsize=1` 向通道 `[0]` 写 20。只有一路电缸先回原位仍留 100，两路 `ELectricStatus.xAtHome AND` 的当拍才进 110。
4. **超时兜底**：无下工位 10 时 `ton_95` 累计满 `T#10S`（t=10000ms）置 `Datasize:=3; xDownCommTimeout:=TRUE`，仍记目标并进 96/100、松缸回原位；步 100 不发送 20，最终也到 110 入口。

## 边界（必须一起读）

- 只建模步 **95/96/100** 的转移及步 **110 入口**；110 是 `stop_steps` 停止边界，110 及以后没有执行或断言。正常场景未模拟 110→120/30 的握手，后续只在 `docs/` 时序图按原码写示意。
- 基线：`lst-mirror-git @ fb07e26e2968d3026761afb29c09795eb50f4d8a`，`FB_Up_LINE_ZY_2.st` L564–L613 附近。mirror 更新后要先重新对照原码，不能把此历史样例直接当新版本结论。
- `ton_95` 按“等待下工位接料时累计、满 10s 触发、离开复位”的意图建模；镜像顶部空实参 `ton_95(IN:=,PT:=T#10S)` 的编译器细节未复刻，真机超时须在线 Trace 核对。
- 事件脚本中的 Z 轴驱动器接收/运动、电缸回原位 delay 均为占位值；改这些值只做敏感性测试，不能倒推出真机快慢，也不能为了让断言变绿而改。
- 未编译 CODESYS、未改工程、未下载/复位/读写 PLC。任何后续改动仍按用户确认和 `codesys-st-workflow` 执行。

## 文件导航

- `fb_up_line_zy_2.py`：完整填好的状态表（`build_model`）与运行入口，引用 `templates/sim_template.py` 的引擎。
- `scenario_normal.json` / `scenario_timeout.json`：事件序列、占位注释、声明式断言。
- `docs/fb_up_line_zy_2_state.md`：已填 `stateDiagram-v2` 步序说明书。
- `docs/fb_up_line_zy_2_sequence.md`：已填 `sequenceDiagram` 握手时序图（10/20/30）。
- `output/`：最近一次实际运行生成的四类输出，两个场景。
