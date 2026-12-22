# LST PLC skills（DeepSeek Harness · CODESYS 现场）

> GitHub: https://github.com/xgswww06-sketch/lst-plc-skills （public）
> 镜像快照仓库: https://github.com/xgswww06-sketch/lst-mirror-git （private）
> 本机 git 走代理 `http://127.0.0.1:7890`（仓库级 `http.proxy` 已配）；`git push` 直接可用。

给 DeepSeek Harness 用的 5 个 skill，来自 2026-12 月 LST 毛巾折叠线现场调试经验的沉淀。

| skill | 用途 |
|---|---|
| `codesys-st-workflow` | 改 ST 的标准流程 + TDCC-MCP 工具坑位 + **严格串行 / 编译自愈闭环** |
| `st-bug-checklist` | 状态机卡步 / 报警自锁 / 握手丢失 / 定时器 / 到位防抖 的排障清单 + **编码约定 + 安全红线** |
| `lst-towel-line` | 工程知识库：步号地图、握手码 10/20/30、传感器映射、TCP 帧、历史改动 |
| `robot-tcp-sim` | 机器人 TCP 模拟器与协议 |
| `st-offline-sim` | 10ms tick 状态机离线仿真 + Mermaid 步序/时序图（DSH 自带 Python，标准库） |

## 安装（本机 DSH）

```powershell
git clone <本仓库地址> E:\Deepseek\lst-plc-skills
powershell -ExecutionPolicy Bypass -File E:\Deepseek\lst-plc-skills\install.ps1
```

`install.ps1` 把 `skills\*` 复制到 `%USERPROFILE%\.dsh\skills\`，重启 DSH 会话后生效。

## 自动化

- `scripts\snapshot-commit.ps1` —— 改完工程后调用：重建 `MANIFEST.md` → `git add/commit` 一条快照
- `scripts\build-manifest.py` —— 从镜像生成 `MANIFEST.md`（POU 类型/行数/步号/VAR 接口/路径），纯标准库
- DSH 每日 18:30 定时任务：`mirror_export` → `snapshot-commit.ps1`（含 MANIFEST 重建）→ `git push`
- 手动快照：
  ```
  powershell -File scripts\snapshot-commit.ps1 -Message "12-22 改上分支步96"
  git -C "E:\Deepseek harness\lst-mirror-git" push origin main
  ```

## 本机编程环境（2026-12-22 已配）

| 组件 | 版本 / 位置 |
|---|---|
| Python | DSH 内置 3.12.14（已加入用户 PATH）`…\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe` |
| pytest | 9.2.0 |
| matplotlib | 3.11.2 |
| Node / npm | v24.19.0 / 11.17.0 |
| @mermaid-js/mermaid-cli | 12.2.0 → `mmdc`（puppeteer + Chrome for Testing 已下载） |
| git | 2.53，代理 `http://127.0.0.1:7890`（仓库级已配），GCM 凭据已存 |

## 注意

- 工程文件 `*.project` 是二进制，**不要进 git**；进 git 的是 `mirror_export` 出来的 `.st` 文本（`E:\Deepseek harness\lst-mirror-git`）
- 文档/现场事实以 mirror 为准；skill 是"地图"，可能滞后
