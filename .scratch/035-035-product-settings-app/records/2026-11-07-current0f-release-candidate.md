# 固定0f生产终态与 Release Candidate

[生产启动记录](2026-11-07-current0f-normal-production.md)的后继终态：原七命令完整 gate `check-591be4c5218b40edad294087efc68869` 已通过，normal production `build-68738e77e28945b6a9be22b1f432d817` 实际 raw0、`built_candidate`、`cleanup_unknown=false`；构建占用已安全释放。源码仍为 `0f66580049ed3b3214310742dc0c7a16cbb975bc`，未混入后续 Weather。

构建不可变记录 SHA256 `e3b0cd8ddb534ca49468a5a36c40a794b7815c6eb9735c781a560ccf15d5b38d`，候选 manifest SHA256 `fb5f1cbedb29a072a0875a1b18068ade8925b271ae23aed1c8d19a1a32e51f48`，输入 fingerprint `8871c04cf421e496b7efb586ac99aac8d2c1b43de86af8668757db217d31a6fb`。产物位于 `/private/tmp/espocket-current0f-normal-production-20261107-fresh-1/candidate`。

另一作者独立核验175产物、7冻结输入、ELF描述／配置／分区与flash跨度、输入fingerprint和44,569符号，normal诊断关闭。报告 `/private/tmp/current0f-normal-production-manifest-independent-review-1107/review.md` SHA256 `0483dc1e9d57ad8bf7ae79823c2d295b956d39364ef55ead611d6f10673f7002`，manifest SHA256 `fa275385aff07cbf04fcca2f6692d49b141ff2fb8f9e8d20702517f4fc883a9c`。App为14,331,472字节，factory剩余348,592字节；这不表示运行时内存或真机通过。

实际 `release-freeze` raw0：`release-fe352817d5254d0bbf2af92ebcc54fd0`，record SHA256 `3491a8fa6ff6abf26ec1b1b783d96e17a2eb1a44f77aa5fe9b038d5dd80b7c0b`，binding `cd8fea59470a2aa4e647e9bd4fa43b42c1ec09a09af74f0749fe62a471126cdd`。独立release worktree `/private/tmp/espocket-current0f-release-20261107`，分支 `release/current0f-closure-20261107`，带原60条款映射与vertical-slice closure。

候选已冻结，`physical_validation=false`；191原子义务仍按实际证据分别持有，不把冻结提升为原票完成。没有刷写、设备验收、release publish或main PR；后续仍需可信完整32MiB双读备份、独立核验及原数据／预检门槛。设备预约退役另按[一次性用户决定](2026-11-07-reservation-retirement-approved.md)执行，最终设置UNKNOWN和`restore_ok=false`不因候选冻结改变。云CI保持`user_disabled`／`ci_passed=false`。
