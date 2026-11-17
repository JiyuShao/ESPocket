# 单份旧观察报告缺失例外：用户批准

决定编号：`accept-single-missing-observer-release-20261103-01`。

用户已阅读[固定单项方案](2026-11-03-single-missing-observer-release-proposal.md)，明确答复“接受这一项例外，实施并复验”，随后再次答复“接受这一份缺失，继续实现和复验”。两次答复属于同一决定，不重复实施或释放。此前原受控释放批准继续有效；本决定仅增加下面这一项明确例外。

允许保留 `device-historical-unknown-ef1a5b31125b4690bc88b62c5bb4eeb5`／event seq3384 的原报告为 missing。原报告路径 `/private/tmp/device-unknown-passive-observation-20261029-post-bc20-build/report.json`，期望7899 bytes／SHA256 `5c65f2d9b2a2c2f6c0bb6b3651970f5042d15da8de9722154e95bb913cc4baca`；不生成替代原报告，不记为通过，不证明历史闭包。

实现绑定此决定、固定84成员完整清单、该成员／event／immutable row和record／native／原生成来源与执行者字段投影，保留全部82项attempt、83份现存报告和83个已知PID的完整约束。任何其他缺失、漂移、成员变化、来源或字段不符拒绝；原缺失路径出现文件、目录或链接时必须重新核对，不能自动采用。来源诊断 `/private/tmp/espocket-post-observer-release-admission-diagnosis-20261103/diagnosis.json` SHA256 `b98247ad10cd45d7b9b0e110e24842d8082a62be7759bd193f87a8b6e44db4df`。

collect、原子释放、幂等回读与下一次预约应用同一固定条件。其余用户决定、同一设备／token／lease／operation／owner代次、当前USB身份／串口／锁／已知执行者结束、精确成功恢复／备份／候选／清理证据和检查后完整重核均保留。实现、负控、独立审查、完整组合和实际受管回读通过后才解除占用；默认release／recover不得放宽。

旧FAIL／UNKNOWN保持，物理验收、业务票状态和用户最终merge不变。不会刷写或擦除设备，不扩大已批准的两处宠物进度例外。本决定不表示实现完成、设备已经空闲或已解锁。原票剩余设备工作由[039/05](../issues/05-unified-acceptance-pilot.md)及[023/04](../../023-owner-seam-remediation/issues/04-phased-app-start.md)持有，长期Device Lab票不重开。
