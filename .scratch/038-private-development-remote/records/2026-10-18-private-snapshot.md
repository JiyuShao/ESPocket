# 完整开发版私有快照 — 2026-10-18

所属 [038/01](../issues/01-private-snapshot.md)。

## 授权与边界

用户明确选择“替换远程地址，提交并推送当前完整开发版到私库”。目标为 `git@github.com:JiyuShao/ESPocket-Private.git`；公开仓库 `git@github.com:JiyuShao/ESPocket.git` 保留为 public，不向其推送本次快照。

此次迁移保存既有开发状态与历史，不执行公开版裁剪，不授予第三方素材任何新许可；公开历史中已经出现的代码也不会因本次迁移自动消失。

## 迁移前状态

- 本地 main 为 `d02b58f`，比本地保存的 origin/main 超前 6 个提交。
- 工作树有大量未提交的系统、Shell、设置、游戏、素材、文档和许可工作；主索引无已暂存改动。
- SSH `git ls-remote` 成功且未返回分支／标签，目标当前为空。
- GitHub 匿名仓库 API 返回 404，结合 SSH 可访问事实，确认该目标未公开仓库元数据。未修改远程仓库可见性。
- GitHub CLI 未安装；通过 Git SSH 和公开 REST 读取完成核对。

## 检查与迁移结果

- origin 已指向用户指定私有仓库；public 保留原公开地址；`remote.pushDefault=origin`，main 的 remote 为 origin。
- 已通过 SSH 读取公开仓库 main，实际 SHA 为 `0a53c9680cfc2c96deb6bdb1ed368bd8f44a0c5a`，与本地 public/main 一致，且为当前 main 的祖先。无需重建或重写历史。
- 暂存快照为 1,479 个文件，约 16.3 MB 的工作树文件内容；未意外包含 build、managed_components、node_modules、Python 缓存或设备 LittleFS 目录。
- 本次新增迁移文档的 diff 空白检查通过。完整暂存快照仍有上游许可证 612 处、补丁上下文 51 处、锁定转换器 8 处及两个原有文件各一处空白提示。为保持许可原文字节、补丁可应用性、锁定源码哈希和完整快照，本轮不为消除提示改写这些内容；不将全量 diff 检查表述为通过。
- `python3 scripts/licenses/collect.py --check` 通过，230 份许可副本及依赖输入哈希一致。
- Markdown 独立检查通过，共 507 个文件。仓库 host checks 的最终结果仍待记录。

推送执行中；最终 SHA 通过本地及远程 Git refs 查询，避免提交记录自引用提交哈希。
