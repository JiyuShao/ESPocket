# PR 检查与交付

PR 是代码交付、Review 和合并事实的唯一代码入口。云 CI 当前关闭，必须记录本地检查、独立 Review、适用构建和设备结果。

## 合并前检查

- base/head ref 和完整 SHA 与本地固定 commit 一致
- PR 当前没有文本冲突
- 变更范围符合 Issue
- 适用的本地检查已经完成
- 固件任务具备候选镜像和 manifest 证据
- 设备任务具备设备身份、端口、原始报告及所需的备份与恢复证据
- 用户完成人工审核

Git 无文本冲突只说明当前 base/head 可以进行文本合并。它不代表测试、Review、语义验收或设备验收完成。

检查 GitHub 上当前 base/head 的文本合并状态可使用只读入口 `python3 scripts/agents/pr_checks.py observe --help`。head 或 base 变化后重新核对适用证据。

## 本地命令

Markdown 修改：

```bash
python3 scripts/docs/check.py --markdown
```

固件、资源、架构或跨模块修改：

```bash
python3 scripts/check.py
```

云 CI 停用时不执行付费远端检查，也不把旧的云检查结果当作当前通过证据。
