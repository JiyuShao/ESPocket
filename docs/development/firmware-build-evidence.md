## 2026-11-26 本地候选构建

此记录只描述本地验证结果，不表示真机验收或发行授权已经完成。

- 输入：当前核心 commit `c8afee4ebe4dea42e3bdf32e6c2d8cb6e3c4f7f5`、ESP-IDF 6.0.1、ESP32-S3；standalone/private 使用独立 workspace 和锁定 managed-components。
- standalone：构建成功；metadata 为 `profile=standalone`、`count=0`、`redistributable=true`；173 项归档 artifact 的大小和 SHA-256 复核通过。App 为 `13,546,784 B`，14 MiB 分区余量为 `1,133,280 B`（`7.7199%`）。
- private：构建成功；metadata 为 `profile=private`、`count=1`、`redistributable=false`；扩展为 `pokemon_companions@1.0.0`，commit `aa32310c515d8aedd5672ed4437e552a686f8b9f`，manifest SHA-256 为 `defcc35a066cb80da3925c90fe3a0cac3698242aa2d592655f7e06054561ce35`。173 项 artifact 的大小和 SHA-256 复核通过。App 为 `14,541,872 B`，余量为 `138,192 B`（`0.9414%`），低于 5% 软告警线。
- 隔离：standalone 的 bootloader、partition table、SR model、LittleFS、App 和 ELF 未命中私有扩展标记；private 标记仅存在于 App/ELF，未进入其余烧录镜像。私有扩展的 300 项非 manifest 文件与 manifest inventory/hash 一致。
- 门禁：public/private staging allowlist 对 `upload`、`catalog`、`bpk`、`release`、`screenshot` handoff 保持 fail-closed；`redistributable:false` candidate 不得进入公共 handoff。
- 测试：Watch Face Host lifecycle 通过；artifact/candidate/screenshot focused suite 为 `48 tests OK`；Python compile 和 `git diff --check` 通过。完整 integration 中的历史 IDF 外部环境失败仍不标记为通过。

仍需人工完成真机触摸/显示/音频验收、第三方素材和角色声音授权、公开发行许可及私有素材再分发判断；private App 余量低于 5% 的产品决策和 Git 历史清理授权也未完成。