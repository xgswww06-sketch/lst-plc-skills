---
name: st-offline-sim
description: LST 毛巾折叠线 CODESYS ST 步进状态机离线仿真（中文）—— 从 lst-mirror-git 读 CASE 步，按状态表用 DSH 自带 Python 做 10ms tick 仿真（TON 毫秒累计、R_TRIG、握手码字典），以事件脚本验证步序跳转、超时、掉料/异常兜底，输出轨迹 CSV/Markdown、PASS/FAIL 断言、stateDiagram-v2 步序说明书和 10/20/30 sequenceDiagram 握手时序图。当要在改/新增 FB_Up_LINE_ZY_2、Main_Z1_ABS/Main_Z2_ABS 等 CASE 步进状态机前离线验证，或需要输出步序/握手文档时使用。
agent_created: true
---

# ST 离线步进仿真（LST 毛巾折叠线）

> 路径：`C:\Users\30475\.dsh\skills\st-offline-sim\`。本技能只做**离线模型验证和文档**，不会也不得借它改工程、编译下载或操作 PLC。

## 硬规则（先读，违反就不要继续）

1. **离线 ≠ 真机依据。** 仿真 PASS 只表示“按这份状态表和这组事件跑，断言成立”。不是 CODESYS 编译结果、不是在线 Trace、不是设备行为证明，不能据此说现场已会这样、可以下载或可以投产。任何改 ST、编译后下载、复位、写在线变量/参数/配方、在线修改，都**仍须用户明确确认**并按 `codesys-st-workflow` 执行；本技能不擅自触发这些动作。
2. **保留原 FB 的真实条件名与步号。** 状态表 `step` 用原 CASE 步号；`Branch.source`、`TimeoutSpec.source`、动作 label 用原条件/变量/动作文本（含原拼写错误，如 `iTo_NextStaion` 少一个 `t`）。Python 变量名可以另起，但轨迹/断言/说明书中不能把真实条件改成自己编的简称，也不能合并/新增现场不存在的步。
3. **不确定物理时序只能是占位 delay，并写明假设。** 轴绝对运动、停稳、电缸 `xAtHome`、传感器经过等由 scenario 的 sensor 事件人为给时刻；必须在该 scenario 的 `placeholders` 写清延时、假设、非实测，并随输出一起生成。不要伪装成实测节拍/物理仿真；**禁止为了断言变绿而调占位值**。原 FB 的 TON PT 是代码事实，不是占位。
4. **只读镜像。** 仿真输入是 `E:\Deepseek harness\lst-mirror-git` 的最新全文（git 仓库，先看 commit）。不要为此改工程或再导出覆盖 mirror。mirror 更新后，旧的样例/结论必须重新对照原码。
5. **不能确定就标边界。** 未建模的后续步放 `Model.stop_steps` 并写 `assumptions`；引擎遇到既不在状态表也不在 stop_steps 的目标会报错，不要静默跳过。条件有歧义（空实参 TON、被其他任务写的标志、锁存语义等）就写明简化假设，必要时列真机在线 Trace 待验证项。
6. **Mermaid 默认只输出文本代码块。** 不自动安装渲染器、不把“已写代码块”说成“已出图”。只有用户明确要 PNG/SVG 时才另行安装 `@mermaid-js/mermaid-cli`；环境无第三方依赖的要求仅指仿真引擎（纯标准库）。

## 何时用 / 不适用

- **用**：改/新增 LST 的 CASE 步进状态机前，离线核对步序跳转、等待条件、TON 超时、丢料/异常兜底、握手残留；或产出步序说明书、10/20/30 交互时序图。适用 `FB_Up_LINE_ZY_2`、`Main_Z1_ABS`、`Main_Z2_ABS` 及其他同类 `CASE InOut_Auto_Step OF` 的 ST FB。
- **不替代**：CODESYS 编译/类型检查、MC 轴运动/凸轮同步动力学、TCP/PLC 运行时调度、真机节拍/报警验收、在线报警复位。尤其不要用本工具断言实轴一定多久到位。
- 本技能附带样例只验证 `FB_Up_LINE_ZY_2` 的 **95→96→100→110(入口)**，不是全 FB 验证。

## 资产与运行环境

| 资产 | 位置 / 说明 |
|---|---|
| 最新原码 mirror | `E:\Deepseek harness\lst-mirror-git`（git；样例基线 `fb07e26e2968d3026761afb29c09795eb50f4d8a`，2026-12-22） |
| 仿真引擎与填写模板 | `templates/sim_template.py`（纯标准库，10ms tick） |
| 事件脚本模板 | `templates/scenario_template.json` |
| 图文档模板 | `templates/mermaid_state.md`（`stateDiagram-v2`）、`templates/mermaid_sequence.md`（`sequenceDiagram`，10/20/30） |
| 已跑通样例 | `examples/fb_up_line_zy_2.py`、两份 `scenario_*.json`、`examples/output/`、`examples/docs/`、`examples/README.md` |
| 引擎自检 | `tests/test_sim_template.py`（`unittest`，标准库） |
| DSH 自带 Python | `C:\Users\30475\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`（本会话为 3.12.14；勿依赖系统 PATH 的 python） |

无第三方 Python 依赖；可选 pytest，但自带 unittest 足够。不要为仿真创建 venv 或安装包。

## 标准工作流

### 1. 从 mirror 读事实，先记基线

只读操作。先记 git commit / 工作区是否干净，再定位 FB，读声明和 CASE 区：

```powershell
$mirror = 'E:\Deepseek harness\lst-mirror-git'
git -C $mirror log -1 --format='%H%n%ci%n%s'
git -C $mirror status --short
& $py -X utf8 -c "print('python ready')"
```

- 用 `grep` 工具搜 `FB_Up_LINE_ZY_2`、`Main_Z1_ABS`、`Main_Z2_ABS`、`CASE InOut_Auto_Step OF` 等，定位 `.st`；用 `read` 读声明区和目标 CASE 步，不要通读全部 mirror，也不要拿旧知识库代替当前原码。
- 上分支 ZY_2 文件：`Device/Plc Logic/Application/自动流程程序/上分支功能块/FB_Up_LINE_ZY_2.st`；Z1/Z2：`自动流程程序\ZX功能块（ABS）\Main_Z1_ABS.st`、`Main_Z2_ABS.st`。
- 记录：基线 commit、源文件路径、相关行、**真实步号/条件名/动作/定时器实例名与 PT**、变量是 VAR_INPUT / VAR_IN_OUT / FB 局部量 / 握手结构字段。
- 特别核对：`ton_xxx` 是否每拍调用、IN 由谁置位/复位、`R_TRIG` 实例与 CLK、`automode`/`Execute` 门控、哪些握手是电平残留、掉料标志谁锁存/清除、目标参数由谁初始化。注释可能过时，以当前镜像实现为准。

### 2. 建状态表（复制模板，只填工程适配区）

推荐复制为工作副本（不要改模板本身或 mirror）：

```powershell
$skill = 'C:\Users\30475\.dsh\skills\st-offline-sim'
New-Item -ItemType Directory -Force -Path '.\sim_work' | Out-Null
Copy-Item "$skill\templates\sim_template.py" '.\sim_work\sim_fb_xxx.py'
```

打开副本，仅改底部 `build_model()`（可加辅助函数），保持引擎/CLI 不动。完整已填范例：`examples/fb_up_line_zy_2.py`。

| 原 ST | 模板对象 | 要点 |
|---|---|---|
| `CASE InOut_Auto_Step OF 95: ...` | `StateSpec(step=95, source=...)` | 每步一个；`source` 只是人读摘要，真正条件在 `Branch.source` |
| `IF/ELSIF` 等待条件 → 跳转 | `Branch(source="原条件文本", guard=函数, next_step=..., effects=(...))` | 按原顺序放；guard 返回真才命中；外层 `automode` 可合入 guard 并在假设说明 |
| 命中后的赋值/置位 | `Effect(label="原 ST 动作", run=函数)`；条件动作加 `when=` | label 是轨迹/断言证据，必须写真实变量名；run 只改 `Sim` 的字典 |
| 每拍都尝试的写（如步 100 松电缸；发 20 还带条件） | `StateSpec.every_scan=(Effect(...),...)` | 每拍先于分支执行；`Effect.when` 条件为假时**不执行也不记该动作** |
| `ton_95(...,PT:=T#10S)` + `ton_95.Q` | `TimeoutSpec(timer="ton_95", pt_ms=10000, source="...", effects=..., next_step=..., enabled=...)` | 驻留计时，Q 首次上升那拍执行 effects；是否跳转看 `next_step`；未跳转时后续可用 `sim.timer_q("ton_95")` |
| `r_Xxx(CLK:=...); ... r_Xxx.Q` | `guard` 内 `sim.rtrig("r_Xxx", bool(clk))` | 命名 R_TRIG，仅在 FALSE→TRUE 拍为真；同名同拍重复读取返回同一 Q |
| 握手 `iFrom.../iTo...` | `sim.hs("完整键")` / `sim.set_hs("完整键", 码)` | `handshake` 是电平 dict；引擎不会自动消费/清 10/20/30，残留必须照实建模 |
| 传感器/轴/电缸反馈、模式 | `sim.inp("原名")`（外部 inputs，scenario 事件写） | `Automode`、`lrActPos`、`xAxis_Standstill`、`iMoveStatus`、`xAtHome`、`xAtWork` 等 |
| 轴目标、输出命令、`Datasize`/`xDownCommTimeout` 等局部量 | `sim.var("原名")` / `sim.set_var("原名", 值)` | 初值在 `Model.initial_vars` 或 scenario `initial.vars`；未初始化读取报错 |

**填写要求**

- 每个 `source` 尽量直接抄当前 mirror 的条件原文；长表达式可换行排版但标识符/步号不改。动作 label 用 ST 字面量风格（`TRUE/FALSE`、原拼写 `iTo_NextStaion`）。
- 状态表只需覆盖本次范围；下游步进 `stop_steps`，`assumptions` 说明“只执行到入口”。若某步有多分支，`Branch` 按 IF/ELSIF 语义取**第一个 guard 为真的分支**并停止本拍后续条件判断；`next_step=None` 表示该命中分支只做 effects/留步、不跳转（独立 IF 的无条件输出放 `every_scan`，带条件的用 `Effect.when`）。
- 轴/电缸控制动作只写输出/命令变量（如 `lAbsTargetPos`、`xMoveAbs:=TRUE`、`xAuto_ExeToHome:=TRUE`）；到位反馈由 scenario 的 sensor 事件占位，不让动作直接“保证到位”。
- `TimeoutSpec` 是状态驻留 TON 的主通道（每 StateSpec 一个）；R_TRIG 与可复用 `TON` 类是公开的。若原 FB 有多个并行 TON 或每拍重调用/空实参、跨任务写标志等复杂时序，先明确简化假设；复刻不了就用事件注入/人工边界，不要假称逐指令等价。样例的 `ton_95` 空实参调用即已标注此边界。
- `Model` 写 `source`（mirror commit+文件/行）和 `assumptions`；它们会进每个输出。

### 3. 写事件脚本：输入是事件序列

复制 `templates/scenario_template.json`。引擎固定 **10 ms/tick**：`time_ms=0,10,20…`；每拍**先应用该拍到期的输入事件，再扫描当前 CASE 分支**；每拍最多执行一个状态分支，**跳转后新步下一拍才执行**（不连锁）。`at_ms`/`max_ms` 必须是 10 的整数倍；同一时刻事件保持脚本顺序。`max_ms` 到顶仍在运行则结束原因 `max_ms_exhausted`，不是 PASS 的充分条件，靠断言判定。

| JSON 字段 | 作用 |
|---|---|
| `initial.inputs` / `initial.vars` / `initial.handshake` | 起始模式、传感器/轴/电缸反馈、FB 局部量、各握手码（未给的 vars 用 Model 默认） |
| `events[].at_ms` | 事件生效的整数毫秒（0 起，10ms 对齐） |
| `events[].type="handshake"` | `changes` 改握手码电平，值必须整数；10/20/30 不自动清零或消费，后写覆盖前值 |
| `events[].type="sensor"` | 仿外部输入变化：轴位置/停稳/`iMoveStatus`/`xAtHome`/`Automode` 等；进入 `inputs` |
| `events[].type="timeout"` | **仅注入外部已锁存的超时/异常位**，写 `vars`（如已有 `xDownCommTimeout`）。自然 `ton_x.Q` 到期由 `TimeoutSpec` 自动产生，不要手写 timeout 事件假装超时 |
| `events[].note` | 人读说明，进轨迹事件列 |
| `placeholders[]` | 每个不确定物理时序一条 `{what, delay_ms, assumption}`；写清哪个命令→反馈是人为延时、为何这么取 |
| `max_ms` | 仿真推进上界（含端点）；超时用例要大于 PT + 占位动作时间 |
| `assertions[]` | 声明式断言，见下节；每个场景必须有断言 |

**占位写法**：比如“轴命令 t=10ms 发出，t=20ms 才把 `iMoveStatus` 置 30；t=900ms 才令 `lrActPos=目标`、`xAxis_Standstill=TRUE`”。这些数只是脚本布景；请保留“占位/非实测”字样到输出，评审时不要把时间线当设备能力。也可用 `timeout` 事件做负向用例（如注入外部超时标志检查立即兜底），但必须说明是注入。

### 4. 运行、看轨迹与断言

工作副本自带 CLI：

```powershell
$py = 'C:\Users\30475\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py -X utf8 '.\sim_work\sim_fb_xxx.py' --scenario '.\sim_work\scenario_xxx.json' --out '.\sim_work\output\xxx'
```

样例（无需先复制，直接跑）：

```powershell
& $py -X utf8 'C:\Users\30475\.dsh\skills\st-offline-sim\examples\fb_up_line_zy_2.py'
```

每个输出目录生成：

| 文件 | 内容 |
|---|---|
| `trace.csv` | 每拍：`time_ms,tick,step_in,step_out,events,matched,actions,timers`；条件为真实原文、动作 label、TON `ET/PTms/Q` |
| `trace.md` | 摘要、模型假设与边界、占位时序（非实测）、步跳变表、每拍轨迹表 |
| `assertions.md` | 每条断言 `PASS`/`FAIL` + 模型内实测证据；顶部总结（无断言不算通过） |
| `summary.md` | 场景/基线/结束原因/最终步/序列/假设/占位/最终非零握手码 |

- CLI 退出码：`0` = 有断言且全部 PASS；`1` = 有 FAIL 或没有断言；`2` = 脚本/模型/事件错误（如 `at_ms` 不是 10 倍数、状态表缺目标步、未初始化的变量）。**退出码 0 仍只代表离线模型**，含义写在每个输出的顶部。
- 直接看证据：先看 `trace.md` 的步跳变表（哪拍、命中哪个真实条件/超时、执行哪些动作、TON ET/Q），再定位最早失败断言；必要时查 CSV 每拍。`matched` 的 `TIMEOUT ...` 表示该拍 `TimeoutSpec` 成熟并执行超时 effects。
- 断言失败先分清：① 状态表抄错/guard 写错/漏初始值；② 事件时序或占位与预期路径不符；③ 原 FB 真有该行为（如残留码/报警自锁）。只修证据支持的错误；不要把 FAIL 悄悄删掉。若发现疑似现场缺陷，报告“离线反例 + 原码行号 + 复现脚本”，作为待在线/真机核对的假设，不直接改工程。

**内置断言类型**（`evaluate_assertions`；窗口边界含端点，`at_least` 默认 1）：

| type | 字段/含义 |
|---|---|
| `final_step_equals` | `value`：最终步（含 stop_steps 入口） |
| `step_sequence_equals` | `steps`：严格步序列（初始步+每次真实跳转目标） |
| `transition` | `from_step,to_step`；`at_ms` 精确，或 `min_ms`/`max_ms` 窗口；检查存在 |
| `transition_absent` | 同字段，但检查该窗口内**不得出现**该跳转（验证“单个反馈不够”等） |
| `reaches_step` | `step` + 可选 `min_ms`/`max_ms`；首次到达时间（入步或作为跳转目标那拍） |
| `action_contains` / `action_not_contains` | `text` 在动作 label 中做子串匹配；可选 `step`（只统计入步为该步的拍）、`at_least`（用于 contains） |
| `var_equals` | `var,value`，可选 `tolerance`（数值）比较最终 `vars` |
| `handshake_equals` | `key,value` 比较最终握手字典（`key` 用原完整键） |
| `input_equals` | `input,value`，可选 `tolerance` 比较最终外部 inputs |

> 每条断言对象的 `name` 一律是**显示用名称**；被比较的变量/握手/输入分别放 `var`/`key`/`input`，不要混用，否则 JSON 重复键会覆盖。

断言定义错误/未知 type 会记为 `FAIL`，不会抛错冒充通过。Python 脚本也可直接用 `run_scenario()`、`evaluate_assertions()`、`write_outputs()` 或 `Check`；样例是完整示范。

### 5. 出步序说明书 / 交互时序图

- 步序图用 `templates/mermaid_state.md`：`stateDiagram-v2`，真实步号 alias `S95` 等；正常握手与 `ton.Q` 超时分开；动作/等待条件保留原标识符；下游边界 `note` 标明未建模。图后附表：步号、原等待条件、动作、下一状态、超时。
- 时序图用 `templates/mermaid_sequence.md`：`sequenceDiagram`；`alt/else` 画正常与超时、发 20 与不发 20；`par/and` 画两路电缸回原位但离开需 AND。10=请求/允许下料，20=到位/已松开/已离开，30=完成/已离开；精确含义以原码为准。**步 100 松电缸同拍开始按条件发 20，不等 `xAtHome` 才发；两路 `xAtHome AND` 只决定进 110。**
- 已填样例在 `examples/docs/fb_up_line_zy_2_state.md`、`examples/docs/fb_up_line_zy_2_sequence.md`，可复核文本；默认回复只给 Mermaid 代码块/文件，不承诺已渲染。
- 要出图时另行经用户同意安装 `@mermaid-js/mermaid-cli`（例如作为开发依赖）再用其 CLI；未安装就不要声称有 PNG/SVG。仿真引擎本身不需要它。

### 6. 改代码前后怎么衔接

- 本技能通常用于**改前**：把拟改后的状态表先离线跑正常、超时、异常恢复/残留码等脚本，给出 PASS/FAIL、步序图、假设和待真机验证项；结果只是设计评审材料。
- 真要改工程时回到 `codesys-st-workflow`：读取最新 mirror/CODESYS 工程 → 修改 → 编译0 error → 汇报 diff → **征得用户确认才能下载** → 复位/在线监测。改完后再导出 mirror、更新状态表/样例并重跑。不要在本技能中调用 `download_to_device` 或写入在线变量。

## 已跑通样例（证明模板可用，不是设备结论）

`examples/fb_up_line_zy_2.py` 从当前镜像 commit `fb07e26e…` 转录了 `FB_Up_LINE_ZY_2.st` 步 95/96/100；用 DSH Python 3.12.14 实际运行结果：

- **正常握手**（`examples/scenario_normal.json`）：**14/14 PASS**，`95→96→100→110(入口)`。
  - t=0：本工位 `iTo_NextStaion[0]=10`，下工位回 `iFrom_NextStation[0]=10` → 记 `UpLine_Z_Descend_Target=530.0-100.0=430.0`，进 96。
  - t=10：`iMoveStatus` 为 0（`<>30` 成立）→ 写 `lAbsTargetPos=430.0`、`xMoveAbs:=TRUE`。
  - t=900（占位反馈：位置到目标±0.5且 `xAxis_Standstill=TRUE`）→ 100；**下一拍 t=910** 起每拍两路 `xAuto_ExeToWork:=FALSE`/`xAuto_ExeToHome:=TRUE`，按 `InOut_UpProductsize=1` 向通道 0 写 20（通道1未发）。
  - t=1250 仅电缸1 `xAtHome=TRUE` 仍留 100；t=1600 两路都 TRUE → 110（停止边界）。
- **下工位接料超时**（`examples/scenario_timeout.json`）：**13/13 PASS**，同样 `95→96→100→110(入口)`。
  - t=0..9990 留 95 等不到下工位10；`ton_95` 累计到 **t=10000** Q=TRUE → `Datasize:=3; xDownCommTimeout:=TRUE`，仍按当前位置 630.0−100.0=530.0 记目标并进 96。
  - t=10010 下发绝对运动，t=10800 占位到位 → 100；仍松两路电缸，但 `NOT (Datasize=3 OR xDownCommTimeout)` 为假，**不发 20**（输出通道0保持原电平10）；t=11900 两路回原位 → 110。
- 样例所有 20/900/1250/1600/10800/11900ms 等轴/电缸时刻是占位假设；只有 `ton_95` 的 PT `T#10S` 来自原码。模型止于 110 入口；`ton_95` 空实参调用的编译器语义不复刻（已在 `assumptions`/输出标注）。完整结果见 `examples/output/normal/`、`examples/output/timeout_downcomm/` 与 `examples/README.md`。
- 引擎自检 `python -m unittest discover -s tests -v`：11 tests OK（TON 100ms/非整除 PT/复位、R_TRIG 边沿、每拍一分支、电平保留、TON 50ms 到期、门控复位重启、显式超时注入、缺目标报错、断言 PASS/FAIL/错误定义、禁用窗口）。

## 文件地图

```text
st-offline-sim/
├─ SKILL.md
├─ templates/
│  ├─ sim_template.py          # 引擎 + CLI + build_model() 待填适配区
│  ├─ scenario_template.json   # 事件/占位/断言结构模板
│  ├─ mermaid_state.md         # stateDiagram-v2 模板 + 已填 ZY_2 参考
│  └─ mermaid_sequence.md      # sequenceDiagram 10/20/30 模板 + 已填参考
├─ examples/
│  ├─ fb_up_line_zy_2.py       # 完整状态表；可复现的两个场景
│  ├─ scenario_normal.json / scenario_timeout.json
│  ├─ docs/                    # 已填步序说明书、握手时序图（Mermaid 代码块）
│  ├─ output/normal/…          # trace.csv/md、assertions.md、summary.md（14/14 PASS）
│  └─ output/timeout_downcomm/… # 同上（13/13 PASS）
└─ tests/test_sim_template.py  # 纯标准库 unittest，11项
```
