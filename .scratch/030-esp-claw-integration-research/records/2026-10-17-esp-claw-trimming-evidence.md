# 2026-10-17 — ESP-Claw 裁剪计划的依赖核查

## 范围

用户在完整能力梳理后要求“裁剪一下，给出裁剪计划”。本次交付为 [030/02 裁剪计划](../issues/02-minimal-claw-plan.md)，不是裁剪实现。复查此前取得的乐鑫官方 ESP-Claw commit `cd361ef31f7b6930a69b1ddb684b23ad4885ba96`，不重新以浮动 main 分支推断能力。

## 配置与源码事实

| 核查点 | 已有事实 | 对计划的影响 |
|---|---|---|
| 可注入工具与上下文 | [core Interface][core] 提供 `call_cap`、context providers、request gate、队列、完成通知、取消及轮数配置 | 可以让宿主提供任务工具与上下文，不要求工具必须经过 `claw_cap` |
| core 构建依赖 | [core CMake][core-build] 依赖 HTTP/TLS、http_reuse、utils，并私有依赖 event_router | 不引入完整示例，仍需解决 router 编译依赖 |
| router 依赖 | [router CMake][router-build] 依赖 cap、core、manager、FreeRTOS、console；[cap][cap-build] 继续依赖 skill/core | 形成组件级依赖链，不能把关闭启动视作完成构建裁剪 |
| 事件耦合的位置 | [core events][events] 使用 `claw_event_t`、session policy 和 `claw_event_router_publish`；flags 控制是否发布 | 可选 Adapter 必须处理 include、符号和行为；只把 flags 关掉不能移除编译关系 |
| 完整示例开关 | [app_claw Kconfig][app-config] 提供 memory、IM、MCP、Lua、scheduler、manager 等开关；IM/router manager/scheduler 等会 select 相关配置 | 关闭方案需核对生成的 sdkconfig，不能忽略 select 关系 |
| 条件依赖的范围 | [app_claw manifest][app-deps] 对许多能力条件引入，但 cap/core/router/manager/skill/utils 等仍为直接依赖 | 最小宿主绕开 app_claw 装配，从选择组件目录开始 |
| 模型协议选择 | [core CMake][core-build] 编译三类 backend；[backend registry][registry] 明确引用两个内建后端 | 只设置使用哪种模型协议，不能保证另一种从 ELF 移除 |
| 图像依赖 | [文本后端][backend] 包含 media header，vtable 引用其图像推理实现；core CMake 也编入 media pipeline | 关闭 `supports_vision` 不等于裁掉媒体源码，需要条件编译及 vtable 调整 |
| HTTP 重用 | [reuse CMake][reuse-build] 在配置启用时加入全局 `--wrap`；[Kconfig][reuse-config] 默认开启，并维护 idle client pool | 首轮明确关闭，随后核对 core 是否可移出该构建依赖；保留标准 IDF HTTPS |
| 响应缓冲 | [transport][transport] 从 4096 bytes 起步，在 `response_buffer_append` 中翻倍 realloc，未见总响应字节配额 | 必须新增接收大小/溢出检查；max_tokens 和工具轮数不能代替 RAM 边界 |
| 工具结果累积 | [context 实现][context] 将模型工具调用与工具结果加入 runtime_messages；结果存在 JSON 复制/序列化 | 需要检查工具数量、每项输出与累计上下文，并在大分配前拒绝 |
| 默认配额 | [internal header][internal] 默认任务栈 8 KiB，请求/结果队列各 4，工具轮数 10；[core init][core-init] 将 0 解释为使用默认值 | 计划 queue=1、轮数=6 是新候选值；0 不是关闭队列或禁用轮数，栈不凭感觉缩小 |
| 上下文持久化 | [persist 实现][persist] 在未配置持久回调时跳过持久写入 | 首版可保留任务内上下文，而不引入完整 memory/history 存储模块 |

## 本地基线与未验证项

[Firmware README](../../../firmware/README.md)规定当前 ESP-IDF 6.0.1、esp32s3、`esp32_s3_touch_amoled_1_75c` 目标和独立补丁构建。现有语音、网络、显示与 Store 已存在资源约束，新的模型 HTTPS 和解释器必须使用相同镜像输入进行增量测量。

[主依赖](../../../firmware/main/idf_component.yml)当前声明 JS backend，没有 Lua backend。Brookesia Lua 的固定上游身份、真实实现与异步 native dispatcher 限制见[此前核查](2026-10-17-esp-claw-integration.md)。新增 Lua 的内存/Flash 成本与 core 裁剪成本应分别报告；计划不删除已有 JS App 所需的 JS runtime。

本次没有实际裁剪源码、运行 Claw、测量 RAM/Flash、接入模型或验证 Lua App。计划中的模块选择、起始配额、可选发布 Adapter 和编译开关属于拟实现设计；后续按 P0–P4 的独立门槛验证。

## 文档验证

本轮仅修改调研与计划 Markdown。`python3 scripts/docs/check.py --markdown` 通过，检查 401 个 Markdown 文件；`git diff --check` 通过。本记录 16 个固定源码链接的路径均存在于对应提交快照。未执行固件构建或设备验收。

[core]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/include/claw_core.h
[core-build]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/CMakeLists.txt
[router-build]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_event_router/CMakeLists.txt
[cap-build]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_cap/CMakeLists.txt
[events]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/src/claw_core_events.c
[app-config]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/common/app_claw/Kconfig
[app-deps]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/common/app_claw/idf_component.yml
[registry]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/src/llm/backends/claw_llm_backend_custom.c
[backend]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/src/llm/backends/claw_llm_backend_openai_compatible.c
[reuse-build]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/common/http_reuse/CMakeLists.txt
[reuse-config]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/common/http_reuse/Kconfig.projbuild
[transport]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/src/llm/claw_llm_http_transport.c
[context]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/src/claw_core_context.c
[internal]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/src/claw_core_internal.h
[core-init]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/src/claw_core.c
[persist]: https://github.com/espressif/esp-claw/blob/cd361ef31f7b6930a69b1ddb684b23ad4885ba96/components/claw_modules/claw_core/src/claw_core_context_persist.c
