# 2026-10-24 Device Lab 配置与接入

## 用户决定与授权

用户接受独立真机验证入口的方案，并要求：「可以，帮我搭建一下，创建一下 Device Lab chat，目前设备已经连接上了」。授权创建本机 ESPocket 普通项目 Device Lab 聊天，接入既有 Orchestrator，自动交换设备任务、反馈、结果和接续消息，并启动满足原票门槛的验证。Tech Lead 负责本次入口配置，Orchestrator 保留唯一调度及活动原票／共享索引写入；Device Lab 承接受派设备执行与独立证据，不新增调度器、账本或 loop。

本次范围由 [039/11](../issues/11-device-lab-chat.md)持有，长期操作由 [Device Lab 协议](../../../docs/agents/device-lab.md)持有。受管设备动作遵循原票、数据保留和固定候选门槛；设备已连接不代表镜像／验收通过。

## 初始只读发现

- 项目：`e4c47816-c2de-49b9-afd6-4ff72de496f5`，本机 `/Users/jiyu/Code/personal/@projects/ESPocket`。
- Tech Lead：`01a15926-ac26-7ae3-b4d3-430833763aa8`；Orchestrator：`01a153ef-5bce-7053-bb82-44315bc10c87`，当前 owner `codex-01a153ef`／generation 2。
- 枚举发现 `/dev/cu.usbmodem2101`；只读 `lsof` 未列出该端口占用，现有账本 device 列表为空。未打开串口，不将端口名作为设备清单 ID。
- 原 staged patch SHA-256：`e8e8f8ed1e861889e3d2470b9cf8a073171e06e7a5d6f421b615495d05c3655d`。既有活动开发和检查继续，不接管或清理其占用。

## 持久接入指令

```agent-control
{
  "schema_version": 1,
  "id": "team-device-lab-setup-20261024-01",
  "action": "execute",
  "host_id": "local",
  "target_thread_id": "01a153ef-5bce-7053-bb82-44315bc10c87",
  "authorization": "用户明确同意并要求搭建、创建 Device Lab chat，设备已连接。授权接入同一 Orchestrator、账本、预算和设备预约，向 Device Lab 交接原票的固定候选与验证任务，自动接收其结果/缺陷并接续修复及回归；配置与首检由039/11持有，业务验收仍属原票，保留候选/数据/设备门槛、既有脏工作与暂存内容，不新增调度器或loop。",
  "tickets": [
    ".scratch/039-parallel-delivery/issues/11-device-lab-chat.md"
  ]
}
```

同号语义保持不变。新聊天绑定与实际回执补充在下文；创建、协议读取、设备预检、正式验收及 PR 交付分别记录。

## 聊天创建

原生 `create_thread` 已返回 Device Lab 聊天 `01a16d72-faa2-7741-9d03-6ad6282a0d12`／host `local`，目标为上述 ESPocket 项目，运行在项目本机目录。沿用用户默认模型与推理设置，未创建额外 worktree 或独立 loop。初始提示要求读取本协议、只读核对现场并向指定 Orchestrator 报到，取得合法设备任务／资源预约后运行；创建成功本身不作为协议读取或设备检查通过。

## 接入回执与恢复

原生 `read_thread` 核实 Device Lab 实际 title `Device Lab`、cwd 与上述主项目一致；首轮实际读取 team／device-lab／executor、CONTEXT、ADR-0025、配置记录及原票。首轮回执确认本聊天 ID 和 `/dev/cu.usbmodem2101`，已通过消息接口向指定 Orchestrator 报到并索取固定设备任务。USB 只读枚举描述为 Espressif JTAG/serial，序列 `A0:F2:62:E3:0B:68`；尚未打开串口，当前镜像与业务验收仍未验证。初次 sandbox 内进程查询曾被拒，后续受控查询完成，未列出目标串口持有者；保留初次失败，不把无输出提升为产品通过。

Device Lab 随后实际向 Tech Lead 返回[独立接入证据](2026-10-24-device-lab-onboarding-01a16d72.md)，文件 SHA-256 独立复核为 `48474081224e829e44edd14b65260d449440c7af3b9427210b9766e54c6eff61`；原始快照保存于 `.agent-runtime/device-lab/20261024T182853+0800`。这是其本人首次读取／报到证据，保持不改写，后续设备尝试另建报告。

2026-10-24 10:28:44 UTC，同一 owner／generation 的账本已实际收取本编号，`receipt: received`。Orchestrator 原生回执确认新聊天 ID，随后在共享 Spec 加入 039/11 与本记录，并保留设备候选／数据门槛。当前处于设备任务准备阶段，尚无设备预约或首个受管检查结果，不将本次接入宣称为设备验收完成。

既有 `espocket-loop` 经原生工具更新并只读回查，仍为 ACTIVE、每十分钟、目标为同一 Orchestrator；提示词已包含新聊天 ID、恢复本记录、任务及结果交接、资源释放后补位、原票回填与修复回归。未新增定时器。持久 `agent-control` 指令已通过实际 `control.discover` 解析。

首轮 Markdown 检查发现本票尚未加入共享 Spec，以及执行侧新 PR 阻塞记录尚未可达；由 Orchestrator 单写补齐链接后复验。后续固定版本、真实设备首检与 PR 交付由 039/11 和执行侧证据继续持有。

补齐新票、记录及 Device Lab 独立报到证据的引用后，`python3 scripts/docs/check.py --markdown` 实际通过 573 文件，`git diff --check` 通过；再次核对原 staged patch SHA-256 保持上述值。入口配置与真实聊天接入已核实，首个受管设备检查和本批 PR 仍待执行侧交付。

用户随后明确要求立即启动两线并行，实施指令与实际回执另见 [Device Lab 并行启动](2026-10-24-device-lab-parallel-start.md)。

## 2026-10-24 Device Lab 退役交接

用户通过 Tech Lead 撤销独立 Device Lab 长期聊天，控制指令 `team-device-lab-retire-20261024-01` 已接收。Device Lab `01a16d72-faa2-7741-9d03-6ad6282a0d12` 已到安全点：无新领取、无设备 runner/串口进程，`ps` 与 `lsof` 观察为空；原 recovery lease、备份、失败 attempt 和恢复责任保留在同一账本，不因聊天归档释放或清空。交接证据见 `.agent-runtime/device-lab/retire-20261024-01/`。

后续设备工作由 Orchestrator 按需派发 Device Operator 原生子 Agent；用户设备反馈经 Tech Lead。历史 Device Lab 文档和证据链接保留供设备契约与追溯使用，`espocket-loop` 继续作为唯一后台唤醒入口。
