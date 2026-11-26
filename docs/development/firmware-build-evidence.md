## 2026-11-26 本地候选构建

此记录只描述本地验证结果，不表示真机验收或发行授权已经完成。

- 输入：精确核心 HEAD `038aab33d14312c125689e8653337192c52f67fe`、ESP-IDF 6.0.1、ESP32-S3；standalone/private 使用独立 workspace 和锁定 managed-components。
- standalone：构建成功；metadata 为 `profile=standalone`、`count=0`、`redistributable=true`；173 项归档 artifact 的大小和 SHA-256 复核通过。App 为 `13,548,368 B`，14 MiB 分区余量为 `1,131,696 B`（`7.7091%`），输入 fingerprint 为 `c0b2795975c1e037b5661757110a94c650c6ca03eb3d67fadc2a0e819fbc5429`。
- private：构建成功；metadata 为 `profile=private`、`count=1`、`redistributable=false`；扩展为 `pokemon_companions@1.0.0`，commit `aa32310c515d8aedd5672ed4437e552a686f8b9f`，manifest SHA-256 为 `defcc35a066cb80da3925c90fe3a0cac3698242aa2d592655f7e06054561ce35`。173 项 artifact 的大小和 SHA-256 复核通过。App 为 `14,543,184 B`，余量为 `136,880 B`（`0.9324%`），低于 5% 软告警线；输入 fingerprint 为 `d79f8fdbc77f785fa2494550eb854a9b45193fc4548ae79b6b1b9085ef91122f`。
- 隔离：standalone 的 bootloader、partition table、SR model、LittleFS、App 和 ELF 未命中私有扩展标记；private 标记仅存在于 App/ELF，未进入其余烧录镜像。私有扩展的 300 项非 manifest 文件与 manifest inventory/hash 一致。
- 门禁：public/private staging allowlist 对 `upload`、`catalog`、`bpk`、`release`、`screenshot` handoff 保持 fail-closed；`redistributable:false` candidate 不得进入公共 handoff。截图脚本现在要求 `--candidate-manifest`，并在连接设备前校验公共候选。
- 测试：Watch Face Host lifecycle、composed create-null/create-throw/tick/interact/hit_regions/bindings/display_changed 失败回退负例通过；screenshot focused suite 通过；Python compile 和 `git diff --check` 通过。完整 integration 中的历史 IDF 外部环境失败仍不标记为通过。

仍需人工完成真机触摸/显示/音频验收、第三方素材和角色声音授权、公开发行许可及私有素材再分发判断；private App 余量低于 5% 的产品决策和 Git 历史清理授权也未完成。