# 07 — 注册一个 Runtime App capability

**What to build:** 可信 Runtime App 通过 Runtime/HostBridge admission 验证同一语义与 Running Instance lifetime。

**Blocked by:** [06 Native capability](06-register-native-app-capability.md)；[005/03 package trust](../../005-m5-application-ecosystem/issues/03-enforce-core-package-trust.md)；[005/07 Runtime keyboard isolation](../../005-m5-application-ecosystem/issues/07-isolate-runtime-keyboard-results.md)。

**Status:** needs-info

2026-11-09：因 06 Native App capability 按用户决定后置，本票同步暂停，不选择 Runtime Provider、不开放远程 capability；恢复时仍需满足 06、Package Trust 和 Runtime keyboard isolation 前置。

- [ ] Runtime manifest 与 HostBridge permission check 保持有效。
- [ ] Stop failure 不会泄漏 capability 或 keyboard ownership。
- [ ] Capability discovery 前，remote package identity 已受信任。
