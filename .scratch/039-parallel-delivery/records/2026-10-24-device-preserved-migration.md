# 2026-10-24 数据保留迁移候选准备

本记录接续[刷机与业务验证授权](2026-10-24-device-flash-validation.md)，仅记录 Tech Lead 离线准备，不代表设备已刷写、验收通过或原票关闭。Orchestrator 保留调度与活动原票写入，Device Lab 保留设备执行职责。

## 固定输入与实际核对

- 完整备份 `.agent-runtime/device-lab/backup-039-11-20261024-03/full-flash.bin`，33554432 bytes，SHA256 `74bd475c9afcdc9c9dc0bc4ac7003423ea3137989ac47a575905ddfd7cec31ee`；独立受管 `verify-flash` 已返回 0，原 attempt 的应用 hello 失败继续保留。
- [生产候选](2026-10-24-device-flash-validation-candidate.md) manifest SHA256 `294bffe8707ed4633e936ed082ac8b1c08bf4156e49800a9c270b4fb4a6ac9ac`；候选 fresh LittleFS SHA256 `8be8a46486428433f72b6f6b08d074867e51d18bf25aefcc860ffb9065eb97fc`。
- 备份 `0x8000` 起 3072 bytes 分区表与候选逐字节相等。NVS、model、App 和 LittleFS 地址及容量无需迁移分区。
- 使用候选构建目录自带 `firmware/build/littlefs_py_venv/bin/python` 挂载两份文件系统；原文件 242 个，候选 136 个，仅 5 个候选成员不同。106 个额外文件含历史、动态安装应用、音乐及 ROM 存档，不能被 fresh 文件系统覆盖。
- 原始比较报告 `/private/tmp/espocket-039-11-offline-filesystem-comparison.json`，SHA256 `871c1e1505ecab35101637aef41354eb001e36132f389e41dde3e766a430dfd3`。

## 离线迁移产物

目录 `/private/tmp/espocket-039-11-preserved-migration/`：

| 文件 | SHA256 |
|---|---|
| `prepare.py` | `4e2fdf61ea46d5a0dfa23ff438995c0d4d0cbbe73606cd71a14fe4a9a685e1a5` |
| `littlefs-preserved.bin` | `51be754834979ba8e35ebc5dbb2dcf8f73e4e0e5d710379dde03931416dcae6b` |
| `report.json` | `79fc0de2865c6d7d8311af7401f137588b6a815f1cbba68eecf7ef9020b9c444` |

脚本无串口访问，仅在完整备份的 LittleFS 副本中更新 Settings `root.json`、`screens/header.json`、`screens/my_device.json`，以及本地 Chat 的 `app/chatbot/lifecycle.js`、`manifest.json`。输入 hash、分区表及精确变更集合均校验；若目标 App 有动态安装 receipt/package 则拒绝替换，不覆盖私有 data/files/cache。

依既有 `migrate_littlefs.py` 规则清除 6 个可重建 `.brookesia-verified.json`，保留安装 receipt/package。其余 231 个原文件摘要全部保留，全部 136 个候选文件一致。输出 18481152 bytes；序列化后重新挂载，重新核对完整文件 inventory，原备份未改变。执行脚本 exit 0。它是 `migrate`，不能伪报为未改文件系统的 `preserve`。

## 接续与限制

已将产物及核对事实交给同一 Orchestrator，要求独立复核后绑定真实设备、运行数据条件及精确迁移产物 hash；不修改历史冻结 batch。建议受管部署仅写 `0x60000` 的固定 App 与 `0xe60000` 的本迁移文件系统，保留相同分区表、bootloader、NVS/model。实际写入命令和应用启动兼容性仍由执行侧核验。

当前尚未刷写。机制修复、独立审查、合法 diagnostic recovery→acceptance 转换、新固件 hello、自动功能检查和原票物理验收仍未完成，不能用本离线产物替代。

## 独立复核与转接回归

Orchestrator 派发的只读 Reviewer 已独立复核迁移产物：242/136/5/6/231 计数与报告相同，39 条 `data/files/cache` 路径全部保留原 SHA，无缺失；全部候选成员精确匹配，未发现阻塞。

Tech Lead 在独立 worktree 的代码上执行临时离线回归，未接触真实串口或运行账本：

- `/private/tmp/espocket-device-transition-repro.py`，SHA256 `f7dcf0734f950dbb181c71b09b433842589f1c84e62bc21225abafe8c2045a81`：真实 `manager.run` 子进程依次运行失败预检、recovery backup、verify、promotion、普通 preflight、deploy。使用旧诊断占位身份、无运行 mode 的冻结数据及独立 migrate 条件；exit 0。不手工制造成功 attempt。
- 在允许进程检查的环境运行 `PYTHONPATH=scripts/agents python3 scripts/agents/tests/test_device.py`：22 tests，7.950 秒，OK，无 skip。该次运行早于下述报告篡改修复，不能将其视为最终提交全套结果。
- 报告篡改探针先复现：成功 verify 后将其 `report_path` 改为 FAIL，promotion 仍接受，exit 1。已交回执行侧修复。
- 修复后 `/private/tmp/espocket-device-report-tamper-check.py` 确认 promotion 拒绝改变的报告，正常完整链同时保持 exit 0。两项重跑时 `device.py` SHA256 `8d8e0983a07dd44145a6adb85c630382dc37e7d99d172fe801e5abee8ecdaf85`。最终固定提交及全部检查仍由 Orchestrator 收件复验。

以上证据证明离线受管路径可接通，不替代设备的新 backup/verify attempt、实际刷机、新固件启动或业务验收。

## 本机实际接通与写入审批阻塞

后续主 checkout 的最终设备入口实际运行 `PYTHONPATH=scripts/agents python3 scripts/agents/tests/test_device.py`：23 tests，8.417 秒，OK，无 skip；固定开发交付提交 `812fe49ae5faf573d7154c25fc9097a1b59d1fa6`，由 Orchestrator 登记交付。

Device Lab 已通过新版入口完成以下真实步骤：

- backup `device-attempt-5119f0bf0cce40349f86479d8e42e5d6` 与 verify `device-attempt-0fe0a4f7eee94cf3aa3b5ff1b44bd257` 均为 `RECORDED`，退出码 0、清理成功。两份独立读取的 32 MiB 文件均为原备份 SHA256，迁移来源仍一致。
- Orchestrator 受管 `promote` 成功，将同一预约转换为 `held / acceptance`；期望镜像 `150d9b5fa`，固定 profile 使用冻结 `input-18`，原占位恢复条件保留审计。
- preflight `device-attempt-38d48bf9b5dd4bb2a991140a54eb9b0a` 为 `RECORDED`；重新读取的 bootloader、分区表、NVS/model 保留区与备份逐字节相等，候选与迁移输入校验通过。

真正启动 deploy 前，自动审批拒绝写入，理由是生产 App 和用户文件系统 Flash 写入有数据损坏／中断风险，未找到该精确操作的可信直接用户授权。Device Lab 保存 `.agent-runtime/device-lab/recovery-readonly-039-11-20261024-05/deploy-approval-blocked.json`，SHA256 `b0611dfbe8f62157c5229153cc60167677dd352da5f7e1ea46472d0384c5cd04`：未启动命令、未产生 deploy attempt、未写入，预约 `held`、`preflight_ok=true`、`command=null`。

Tech Lead 已通过本聊天的原生异步输入请求直接确认：写入 `0x60000` 的固定 App 与 `0xe60000` 的已复核数据保留迁移镜像，然后继续启动和功能验证。在用户实际答复前不重复写入、不换执行者绕过审批；Orchestrator 继续独立 CI 修复和 PR 交付。当前不声称设备已部署或业务验收完成。

## 用户直接确认与恢复执行

用户随后在 Tech Lead 聊天 `01a15926-ac26-7ae3-b4d3-430833763aa8` 的上述原生确认问题中直接答复：**「允许刷写并继续验证」**。授权接续 `team-device-flash-validation-20261024-01`，精确范围是已核验 App（SHA256 `9f7c1a28ac3ad6731c4b2f9c32c856a420ef14d74cb52695b15d1f5e27def39b`）写入 `0x60000`、本记录的保留数据迁移镜像写入 `0xe60000`，随后执行启动及功能验证；保留 bootloader、分区表、NVS 和模型。

Tech Lead 已将用户原话、直接答复所在聊天、固定镜像摘要和原预约信息分别发送至既有 Device Lab 与 Orchestrator，要求继续同一受管执行，不重建预约或再次要求同一授权。消息工具均返回成功；执行回执、实际部署和测试结果仍须以新的 attempt 及原始日志核实。

## 实际刷写与启动协议失败

同一预约实际执行 deploy `device-attempt-eb8087b822e14bf391976b6b3734d7e2`。Tech Lead 只读核对 `.agent-runtime/device-lab/recovery-readonly-039-11-20261024-05/deploy-report.json` 及其原始日志：

- App 与保留迁移镜像均已写入，刷写工具各自的哈希校验通过。
- 随后独立 `verify-flash` 对两个区域均返回 `Verification successful (digest matched)`、exit 0。
- 写前及写后 `0..0x60000` 保护区均与完整备份逐字节一致。
- 正常复位命令 exit 0；但后续 30 秒启动采集 `boot.log` 为 0 bytes，协议日志仅有发出的 hello，请求超时。
- 本次报告保留 `FAIL / DeviceTestError: hello: response timeout / exit_code=1`，串口已关闭；不能记作启动或功能验收通过。

已将实际失败交给同一 Orchestrator 接续诊断，Device Lab 保持唯一设备执行。固定候选 manifest 显示主 console 为 USB Serial/JTAG，与主 checkout 当前配置不同；诊断必须使用固定输入，不能据当前脏 checkout 推断候选。此时尚无 hello/snapshot 通过、自动业务功能结果或物理体验验收。

后续有界受管复位已获取新 App `150d9b5fa` 的真实启动日志，并定位到 `System0` 工作线程创建失败、系统调度器启动失败及 `app_main` 返回；具体资源根因尚未证实。Device Lab 的完整交付、不可变 attempt、证据摘要和最终清理状态见[实际刷写与系统启动失败](2026-10-24-device-deploy-startup-failure.md)。Orchestrator 已接续原授权安排离线修复及独立复验，不能将当前失败候选用于业务验收。
