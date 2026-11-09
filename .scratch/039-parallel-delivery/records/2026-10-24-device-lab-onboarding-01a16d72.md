# 2026-10-24 Device Lab 首次读取与报到

本记录是 Device Lab 自身的首次接入证据快照，记录时刻 `2026-10-24T18:28:53.873054+08:00`。原任务为 [039/11](../issues/11-device-lab-chat.md)，交接号 `team-device-lab-setup-20261024-01`；用户授权沿用[配置记录](2026-10-24-device-lab-setup.md)。后续尝试另建证据，不覆盖此记录。

## 实际绑定与读取

- 本机普通项目聊天 `Device Lab`：`01a16d72-faa2-7741-9d03-6ad6282a0d12`，原生聊天列表与 `CODEX_THREAD_ID`／`CODEX_SESSION_ID` 一致。
- 项目 `e4c47816-c2de-49b9-afd6-4ff72de496f5`，宿主 `local`，cwd `/Users/jiyu/Code/personal/@projects/ESPocket`。
- 已读根 AGENTS、team、device-lab、executor、CONTEXT、ADR-0025、Firmware README 的产品候选／迁移／设备入口要求、039 Spec、039/11、039/05 及配置授权记录。
- 只读核对协调者仍为 `codex-01a153ef`／generation `2`，未停止；Orchestrator 聊天 `01a153ef-5bce-7053-bb82-44315bc10c87`，Tech Lead `01a15926-ac26-7ae3-b4d3-430833763aa8`。
- 保留现有代码及暂存区。观测 staged patch SHA-256 为 `e8e8f8ed1e861889e3d2470b9cf8a073171e06e7a5d6f421b615495d05c3655d`，与配置记录一致。未接管协调者，未写原票、共享 Spec、产品代码或调度状态。

## 设备与资源快照

- 端口枚举发现 `/dev/cu.usbmodem2101`。USB registry 文本枚举见 Espressif USB JTAG/serial，VID `12346`、PID `4097`、USB 序列 `A0:F2:62:E3:0B:68`；这是连接描述，尚未确认为设备清单身份或实际镜像身份。
- `device status` 返回空列表；本次尚无预约。未打开串口、刷写或更改设备数据。
- sandbox 内 `ps` 被系统拒绝；随后获准进行只读进程检查，`ps` 筛选仅列出本次查询进程，未见 esptool/idf.py/miniterm/openocd/picocom/串口 screen 等匹配执行者。`lsof -n /dev/cu.usbmodem2101 /dev/tty.usbmodem2101` 无输出、退出 1；不把这一瞬时观测当作未来独占保证。
- USB plist 枚举补充尝试 `ioreg -p IOUSB -a -l` 返回 `can't open file`，未产生额外身份结论；前述文本枚举有效。
- 只读账本观测含一个活动 developer claim（019/01），资源 worker 1、CPU 1、memory 1024 MiB、disk 2048 MiB。总预算 runtime 3、workers 2、CPU 2、memory 4096 MiB；占用会变化，准入由 Orchestrator 再核对。
- 原始协调快照：`/Users/jiyu/Code/personal/@projects/ESPocket/.agent-runtime/device-lab/20261024T182853+0800/coordination-status.json`，SHA-256 `173a24423d93a2e8eba262c3bce83b0121c525a334eda99b13d2e97370a5617d`；本机接入元数据：`/Users/jiyu/Code/personal/@projects/ESPocket/.agent-runtime/device-lab/20261024T182853+0800/onboarding.json`。原始证据位于 ignored runtime，不提交源码。

## 报到与等待

已通过原生消息向既有 Orchestrator 发送报到与任务请求，工具确认消息已发送；尚待其真实接收／任务包回执。请求包含原票验收、完整源码 SHA、batch/build、manifest/hash、inventory ID/port、profile/expected-image、备份恢复、精确命令、证据路径和当代预约 token；缺生产候选时请求明确 diagnostic 身份／健康任务。

当前阻塞是未收到固定设备任务、预算与合法预约，设备与镜像身份未验证。不会以连接存在或聊天创建宣称物理验收通过。由同一 Orchestrator 在现有预算释放时自动补位并沿既有 espocket-loop 接续，不新增 loop。Device Lab 收到合法任务后执行受管命令，另存不可变尝试并回传；此记录不替代首次受管检查或清理恢复证据。
