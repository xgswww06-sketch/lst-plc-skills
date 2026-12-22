---
name: codesys-st-workflow
description: LST 毛巾折叠线 CODESYS ST 工程的标准改动流程与 TDCC-MCP 工具用法 —— attach → mirror_export → 读/搜 → edit_text_lines → compile → 汇报 diff → 下载 → 复位 → 监测。当要读或改 LST 工程的 ST 代码、编译、下载、在线看变量/步号时使用。
agent_created: true
---

# CODESYS ST 改动标准流程（LST 工程）

> 这套流程是 2026-12 月两周现场调试（双料、吹气、出料锁、接料时序）踩出来的，照做可避免大部分返工。

## 环境

- 活工程：`E:\TD-CODESYS\CODESYS-WORK\20261209\<当天工程>.project`（以 CODESYS 窗口标题为准，如 `LST20261220AAA.project`）
- 工程目录里还有同一工程的多份备份；**以窗口标题里带/不带 `*` 的那个为准**
- 宿主目录：`E:\Deepseek harness\`（镜像、文档）
- 镜像（git 仓库）：`E:\Deepseek harness\lst-mirror-git` ← 最新全文，`git log` 看历史
- 老的手工镜像：`_m1211` … `_m1219c` 等（`_m<MMDD>` 命名，可当"改之前"基线）
- DSH skills：`C:\Users\30475\.dsh\skills\`

## 标准步骤

1. **看现场**
   - `Get-Process CODESYS` 拿 PID 和窗口标题；PID 变了要重新 `attach_codesys(pid)`。
   - 标题带 `*` = 有未保存修改 → 先 `save_project`（或提醒用户保存）。
2. **导全文**
   - `mirror_export(projectFilePath=…, mirrorRoot='E:\Deepseek harness\lst-mirror-git')`
   - 然后用 grep / 读文件找对象；别直接在全量 188 个 .st 里通读。
3. **读代码、找根因，再提方案**
   - 用户习惯：**先给结论/证据，再改**；方案没确认不动手。
   - 证据 = 在线读到的值 + 代码行 + 行号。
4. **改代码**：`get_text_lines` 拿准确行号 → `edit_text_lines`
   - 同一批多个操作**按行号降序**写（CODESYS 逐条应用会移位）
   - `part` 只能是 `declaration` 或 `implementation` —— **传错会把声明插进实现里**（踩过：`tonStep50:TON;` 插进了步 5 中间）
   - 改完立刻 `get_text_lines` 回读核对（缩进/END_IF 配对/所在区段）
5. **编译**：`compile_project` → 必须 **0 error**；warning 数与基线比（全量编译约 101 条，多是自带的"不可能执行到"与 INT→UINT 转换）
6. **汇报**：改动表 + 前后 diff 代码块 + 编译结果（用户的固定期望格式）
7. **下载**：**先问用户**（会重启或在线修改）
   - `download_to_device`：通常走"在线修改"→ 应用不重启、**变量值（步号、锁存位）原样保留**
   - 所以下载后要 `write_variable GVL_HMI.xReset TRUE → FALSE` 脉冲复位，再读回确认 `Station.Alarm=FALSE`
   - 若希望变量归零，必须让用户做"完全下载/重启"
8. **验证**：`monitor_variables(..., intervalMs=1000, durationSeconds=120, includeSamples=true)`
   - 一次最多挑 6~8 个关键变量（输出太大会被截断）
   - 或 `trace_analyze_variables` 要精确时序时用
9. **收尾**：`mirror_export` 到 git 仓库 → `git add -A && git commit -m "<改了什么>"`；把关键结论回写 `lst-towel-line` skill 如果有新知识

## 工具坑位（都踩过）

| 现象 | 真相 |
|---|---|
| `check_online_change` 返回 True | 它是"能否在线修改"的能力位，登录运行时本来就 True，**不是**"工程和 PLC 不一致"的证据 |
| 下载后步号/锁存位没变 | 走了在线修改，变量保留；要复位（`GVL_HMI.xReset`） |
| `read_variables` 报 `<read failed: Type 'Reference' is not a literal type>` | 那是 VAR_IN_OUT 形参，不能读；读绑定的实参（如 `PRG_Main_1.UpLine_ZY_Auto_Step`） |
| `delete_object` 报"该对象已经用于当前登录的设备" | 先注销登录再删；或让用户退出监控 |
| `write_variable` 后马上 read 还是旧值 | 隔一拍再读（或等一个周期） |
| `edit_text_lines` 行号对不上 | 用 `get_text_lines` 的"Object: … (implementation), N lines"返回值为准，不要用镜像文件行号（镜像有多 3 行头部） |
| 改了但现场没变化 | 先确认真的下载了（对一下刚改的变量/行）；`download_to_device` 返回成功才算 |

## 回复风格

- 中文；先一句话结论，再证据（变量值/代码行），再方案。
- 一行表格 + 代码块 diff 最受欢迎。
- 不要自作主张扩大改动；一次只改一件事，其余留待验证后再动。

## 附：TDCC-MCP 严格串行 + 编译自愈闭环

- **TDCC-MCP 工具调用必须严格串行**：同一个 CODESYS 实例一次只发一个调用，**同一批 tool_calls 里不要并行两个 TDCC 工具**（`compile_project`、`edit_text_lines`、`read_variables`… 都一样）。CODESYS 是单线程 UI 自动化，并发脚本会导致 IDE 卡死。
- 同一轮里只有"只读的其它工具（文件读写、git）"可以和 TDCC 调用并行，**两个 TDCC 调用之间不能并行**。
- **标准闭环**：`edit_text_lines` → `compile_project` → 读编译消息（**对象名 / 行号 / 原文**）→ 修语法类报错 → 再编译 → … → **0 error 才交回用户**。
  - 只自动修**语法/类型/拼写**类错误（`END_IF` 缺失、变量未声明、名称写错…）。
  - 涉及**逻辑行为**的修改（改条件、改步序、删分支）必须先跟用户确认，不能为了"编译过"偷偷改逻辑。
  - 编译 warning 数与基线比（全量约 101 条自带提示），只接受"无新增"。
- 改完按主流程：给 diff + 编译结果 → 用户确认 → 下载 → 复位 → 监测。
