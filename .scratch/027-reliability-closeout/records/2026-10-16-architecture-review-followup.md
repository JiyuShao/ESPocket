# 2026-10-16 — 架构审查后续离线修复

参考会话「审查 ESPocket 客户端架构」的当前源码复核，确认以下风险仍可在无设备条件下验证：

- BLE 目标切换是异步提交；断连或重新广播失败时，旧连接不能继续被视为可发送。
- Chat 的 Started/Awake 事件可能晚于页面切换到 Settings/Agent Select；事件处理必须重新执行页面暂停策略。
- Agent 首次发现失败后不能让后续轮询永久短路。
- 历史消息视图必须在文字写入成功后才提交 `itemPath`，失败要清理半成品并允许重试。
- CI 交付应上传构建脚本生成的完整 `candidate/`，避免重新拼接而遗漏烧录参数、manifest 或模型镜像。

## 已实施

`BoardEndpoint` 在目标切换失败后保持 `ready=false`，直到后续 reconnect/select 成功；新增故障注入覆盖旧 session 不得发送。Chat 收到 Started/Awake 后会根据当前 Page 再次执行暂停；发现失败增加 500/1000/2000ms 的有限退避重试；历史气泡写入失败会销毁视图并保留空路径；CI 改为上传完整候选目录。

## 验证

- 目标 HID、Chat history、Chat operation ownership、Chat discovery retry 相关测试通过。
- `python3 scripts/check.py` 通过：188 项 host checks，2 项既有条件跳过。
- 未执行完整 IDF 构建或真机验收；BLE 连接听感、触摸、视觉、启动时延和真实设备恢复仍保留设备门槛。
