---
name: robot-tcp-sim
description: 机器人 TCP 模拟器与握手调试 —— 桌面 PowerShell 模拟脚本的用法、TD,A,B,C,D 帧格式、端口 58000 连接问题（单客户端无 keepalive → 僵尸连接）、发送日志怎么读。当要模拟机器人发握手码（10/20/30）、排查连不上 / 收发不到帧时使用。
agent_created: true
---

# 机器人 TCP 模拟器（LST 线）

## 在哪

桌面（`[Environment]::GetFolderPath('Desktop')`）：

- `机器人模拟_发30.bat` → 调用同目录 `robot_sim_send30.ps1`（PowerShell）
- 交互：输入 `1` / `2` / `b`，回车 = 重复上一次，`q` 退出

## 协议

- PLC 侧：`ST105TCP_Sever`，监听 **192.168.1.100:58000**，ISO-on-TCP（`CAA NET BASE Services`）
- **单客户端、无 keepalive**：客户端异常断开后服务器可能仍 `xActive=TRUE`、`hServer=0`，新连接被拒
  - 处理：重启 RTE 服务 / runtime（会清 `Station.Alarm` 等非保持变量，要重新复位）
- 帧（ASCII）：`TD,A,B,C,D\r\n`
  - PLC 解析：`RECIVE[1]=A`、`[2]=B`、`[3]=C`、`[4]=D`

## 发送方（PLC → 机器人）帧的含义

| 帧 | 触发 | 含义 |
|---|---|---|
| `TD,10,<型号>,0,0` | `DetectSentExcute`（Z1）/`DetectSentZ2Excute`（Z2），源 3 / 4 | 测量完成，B=产品型号 1..5 |
| `TD,0,0,<safe>,<station>` | `UpTcpSentExcute`(1) / `DownTcpSentExcute`(2) | 上下分支握手，**B=0 正常**（没有型号） |

> 用户曾问"发给机器人的产品信息为 0"：查 `sSendLog[0..49]`，所有 `TD,10,*,0,0` 帧的 B 都是 2/3/5，**没有 0**。B=0 的那些是 `TD,0,0,1,10/20` 握手帧 —— 解析要看 A 字段，A=0 的帧本来就不带型号。
> 另：同一型号连续发 2~3 次（CeLian 步 30 清 0 后若 iFrom 还是 10 会再走一遍）→ 重复帧。

## 接收方（机器人 → PLC）语义

`ACT_DataProcess` 解析（详见 lst-towel-line skill）：

- `B ∈ {1,2}` → `GVL_Productsize[1]:=B`，并写 **上分支** `Station_commun_UP[0].iFrom_LastStaion[0] := C`
- `B ∈ {3,4}` → `GVL_Productsize[2]:=B`，并写 **下分支** `Station_commun_Down[0].iFrom_LastStaion[0] := C`
- `D=1` → `Robot[0].iFrom`；`D=2/0` → `Robot[1].iFrom`
- `TD,0,0,0,0`（全零）→ 清 UP/Down 的 iFrom 为 0
- **握手码**：10=请求/允许下料，20=到位/已夹紧/已松开，30=完成/已离开

模拟一次典型下行：机器人发 `TD,0,<1|2>,10,0`（→ 上分支步 50 收到 10）→ 等上分支回帧 → 再发 C=20 → C=30 …

## 看 PLC 侧状态

| 变量 | 说明 |
|---|---|
| `ST105TCP_Sever.RECIVE[1..4]` | 最近一帧的 A/B/C/D |
| `ST105TCP_Sever.sSendLog[0..49]` / `iSendLogSrc[i]` | 最近 50 条发送（1 上分支 2 下分支 3 DetectZ1 4 DetectZ2） |
| `ST105TCP_Sever.sSendLogLast` / `iSendLogIdx` / `iSendLogCnt` | 最新一条 / 写指针 / 计数 |
| `GVL.iRobotMsgCnt` | 上电以来收到多少帧（=0 → 还没收到过帧） |
| `Station_commun_UP[0].iFrom_LastStaion[0]` | 上分支当前"上级来的码"（= 最近一帧的 C） |

## 已知坑

- 之前出现 `TCP_Server_0.xError=TRUE, hServer=0` → 重启 RTE 服务后恢复
- 端口"主动拒绝" = 上一个实例（或僵尸连接）还占着 → 关掉旧模拟器/重启 runtime
- `CeLian` 在步 30 会把 `iFrom_LastStaion[0]` 清回 0 → 模拟发 30 后读到的可能已是 0
- 模拟器是本机跑的，目标 IP 192.168.1.100 要是本机就在本机连；跨机要确认防火墙
