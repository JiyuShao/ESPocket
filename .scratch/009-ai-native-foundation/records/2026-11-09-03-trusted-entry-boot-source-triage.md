# 009/03 trusted entry and BOOT source triage

日期：2026-11-09  
范围：仅 `009/03` 的 source-only triage；不改 firmware API、不注册 Assistant capability、不操作设备、不选择 Provider、不开放 remote write。

## 已确认的契约

- `docs/development/ai-capability-contract.md` 将调用关联建立在可信 System 入口：实际 caller、session/interaction/provider 代次、request ID、用户目标或 Grant、截止时间与取消关联均由可信入口建立，不能由模型参数自报。
- 写操作必须经过 Owner 的类型化准备、System 的 Allow/RequireConfirmation/Deny/Unavailable 判断，以及提交前重新校验；不能把 `confirmed=true` 或唤起 Assistant 视为授权。
- `docs/adr/0023-assistant-uses-dedicated-runtime-key.md` 已接受产品方向：正常运行时复用 BOOT 作为 AI 键，PWR 保留 Home/息屏/唤醒/硬件长按关机；启动/复位时 BOOT 仍保留下载恢复用途。该 ADR 明确写着“本板 BOOT 接线仍需核实”，因此产品决定不是 firmware 已实现的证据。

## 当前实现核对

- `firmware/components/espocket_semantics/include/espocket/brightness.hpp` 与 `src/brightness.cpp` 当前 `Brightness` Owner 是 `brookesia.display` Service，`read`/`set` 走真实 `read_` 回调；没有缓存回读。写入后会再次 observe，观察失败或写入结果不确定时返回 `Uncertain`，现有生命周期与取消语义可复用。
- 当前 API 仍使用 `double percent`；`BrightnessResult` 只有 `observed` context，没有契约要求的独立 `requested/effective/observed` 三元事实。当前 `set` 成功结果也只携带最终 observed 值。因此 009/03 不能直接标记 ready，必须先决定并实现 trusted-entry boundary 与整数输入/三元结果的 bounded contract。
- `firmware/components/espocket_semantics/README.md` 当前仍说明 Assistant/App 入口 denied，未接通 Assistant entry；这与 009/03 的 `needs-triage` 状态一致。
- `firmware/components/espocket_system/src/power_key_monitor.cpp` 仅固定了 1.75C PWR 的 `GPIO_NUM_3`，日志写明 “BOOT remains reserved”。产品代码没有给出 BOOT 的运行时采样、System 入口接线或 AI dispatch 证据。
- `firmware/native_apps/badge/upstream/main/port_esp.c` 中的 `GPIO0`/BOOT 代码属于 badge upstream 适配层，不能直接当作当前 ESPocket 产品路径的板级事实；它可作为待核对的 source lead，不能代替本板原理图、锁定 board component 或真机采样。

## 结论与后继

`009/03` 保持 `needs-triage`。最小可信入口的下一步是：

1. 从当前锁定 board component、板级原理图/官方资料和现有 input Owner 中补齐 BOOT source mapping（正常运行采样、启动/复位下载边界、PWR 分离）；不把 upstream badge 的 GPIO0 假设提升为本产品事实。
2. 在 source-only 设计记录中固定 Assistant brightness 的整数百分比输入、越界拒绝、查询失败 `Unavailable`、设置后 `requested/effective/observed` 读回以及无法确认 `Uncertain` 的映射。
3. 只有上述输入被 Tech Lead 接受后，才为 009/04 与 009/05 形成 bounded implementation contract；在此之前不改 API、不注册 capability、不派发设备任务。

证据：`docs/development/ai-capability-contract.md`；`docs/adr/0023-assistant-uses-dedicated-runtime-key.md`；`firmware/components/espocket_semantics/include/espocket/brightness.hpp`；`firmware/components/espocket_semantics/src/brightness.cpp`；`firmware/components/espocket_system/src/power_key_monitor.cpp`；`firmware/native_apps/badge/upstream/main/port_esp.c`。
