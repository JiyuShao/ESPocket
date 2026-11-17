# 06 — 注册一个 Native App capability

**What to build:** 一个真实 Native App capability，只在其 Running Instance 存在期间注册，并使用已验证的 authorization/result contract。

**Blocked by:** [05 原前置票](05-verify-cancellation-and-result-semantics.md)。

**Status:** needs-triage

- [ ] Stop、crash 与 restart 使旧 handle 和 subscription 失效。
- [ ] Relaunch 创建新 capability identity。
- [ ] Persistent behavior 移到 Service，不延长 App lifetime。

### 2026-11-02 用户暂缓决定

用户明确暂缓该 Assistant 范围。该票移出当前派工，不代表已实现或已验收；未来重新启用时恢复具体 triage。

### 2026-11-09 用户范围决定

009 已恢复，但本轮暂不验证 Native App capability。本票进入已暂停，保留依赖和验收条件，待用户或 Tech Lead 明确恢复后再重新分诊；不影响 03–05 主线。
