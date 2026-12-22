# LST PLC skills（DeepSeek Harness · CODESYS 现场）

> GitHub: https://github.com/xgswww06-sketch/lst-plc-skills （public）
> 镜像快照仓库: https://github.com/xgswww06-sketch/lst-mirror-git （private）
> 本机 git 走代理 `http://127.0.0.1:7890`（仓库级 `http.proxy` 已配）；`git push` 直接可用。

给 DeepSeek Harness 用的 4 个 skill，来自 2026-12 月 LST 毛巾折叠线现场调试经验的沉淀。

| skill | 用途 |
|---|---|
| `codesys-st-workflow` | 改 ST 的标准流程 + TDCC-MCP 工具坑位 |
| `st-bug-checklist` | 状态机卡步 / 报警自锁 / 握手丢失 / 定时器 / 到位防抖 的排障清单 |
| `lst-towel-line` | 工程知识库：步号地图、握手码 10/20/30、传感器映射、TCP 帧、历史改动 |
| `robot-tcp-sim` | 机器人 TCP 模拟器与协议 |

## 安装（本机 DSH）

```powershell
git clone <本仓库地址> E:\Deepseek\lst-plc-skills
powershell -ExecutionPolicy Bypass -File E:\Deepseek\lst-plc-skills\install.ps1
```

`install.ps1` 把 `skills\*` 复制到 `%USERPROFILE%\.dsh\skills\`，重启 DSH 会话后生效。

## 自动化

- `scripts\snapshot-commit.ps1` —— 把 `lst-mirror-git` 的改动提交成一条 git 快照（改完工程后调用）
- DSH 里已配一个每日定时任务：`mirror_export` 到 `E:\Deepseek harness\lst-mirror-git` 并 `git commit`
- 手动快照：
  ```
  powershell -File scripts\snapshot-commit.ps1 -Message "12-22 改上分支步96"
  ```

## 注意

- 工程文件 `*.project` 是二进制，**不要进 git**；进 git 的是 `mirror_export` 出来的 `.st` 文本（`E:\Deepseek harness\lst-mirror-git`）
- 文档/现场事实以 mirror 为准；skill 是"地图"，可能滞后
