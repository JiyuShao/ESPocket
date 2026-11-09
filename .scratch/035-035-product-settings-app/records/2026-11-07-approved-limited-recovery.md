# gen11 有限无刷写恢复收尾授权

指令 `GOAL-035-LIMITED-CLOSURE-APPROVED-20261107`：用户选择「批准有限收尾（推荐）」，批准固定决定包 B。决定包 `/private/tmp/gen11-035-decision-pack-1107/decision.md` SHA256 `ce08da03ffc1b338985ed79e6186d6110460136d08cb7fc0c84d479c0850b67e`，manifest SHA256 `2030d162371249ae2c3b9ed9ce93eea6674d41b399826fed21aa984d16b2b999`。原包待决定文字保留为历史，本记录保存后续批准。

仅适用于设备 `espocket-s3-a0f262e30b68`、lease generation11、owner `codex-01a153ef`／coordinator generation2、operation `operation-5de789ebd4444feca0175f29a0de5db4`。修正前 latest 必须仍为 `device-attempt-53b3c0c2563649db9d55ce4b9652523f`，record SHA256 `8580f509326585a9d6540653d97ba0aa41a4760dc51c6a97ab22b3034f5a761a`，report SHA256 `b96400b60fcf686ecc0c80854cb53c3ddce0cb789c1a9503b3c68422501ebf6c`，旧诊断目标为 `current-readonly`。绑定变化必须拒绝。

批准一次性、审计留痕且独立审查的窄业务条件修正，保持当前正常启动 hello `dfe600f18`。该值仅为运行时身份标签，不是完整镜像哈希；空 candidate/profile 不替换成未经证明的候选。禁止手改 SQLite、通用绕过、套用历史 accepted-release 或重启已取消的039体系工作。

数据仅保留已固定 AudioPlayback.Mute／Volume 精确差异：`/private/tmp/gen11-full-samefd-package-v2-1107/current-NVS-calibration-difference.json` SHA256 `21c912957d631a3a46f614ca18ca030a493457d9413c1ed53a78e7e3acc77396`。继续八条 Pet 正常进度非下降／固定 first_utc 规则，其余设置和数据严格核对。新鲜读回出现新值或新差异即停止，不自动回写旧 NVS；正常应用自主持久化影响如实记录。

禁止 firmware flash／erase、stub upload、原始 NVS 或回退写入。先准备并独立审查实现，再执行同一 fence 下新的受管 stage=restore，实际核验 input_cleared、screenshot_released、settings_restored、serial_closed、cleanup_verified 五项。另一作者核对新鲜 OS、fence、原始数据和报告后，才可标准 recover／release。失败或 UNKNOWN 保留占用；旧 immutable FAIL 不修改。

本批准不代表产品、物理体验或完整备份通过。可信完整32MiB备份仍是未来刷写前提，当前稀疏读回 alias UNKNOWN 不提升为通过。不抢占 Weather、不并发串口；新增证据重新核算现有256MiB预算，不扩大上限或遗漏旧载荷。
