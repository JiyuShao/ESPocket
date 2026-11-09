# 安全入口索引别名失败与后继

2026-11-08 独立review固定source `067321747991950dc97d39efe872d75119ab710f`（delivery-cb1f1481c7344042b4cacde798f8cfbb）得到NEEDS_FIX，不接受、不集成。原56项测试通过但未覆盖索引别名，不能以绿灯替代故障证据。

## 实际故障

隔离真实Store中插入一个损坏索引key，其payload借用真实planned记录的id、record_path和hash，另改execution_id/status；真实overview CLI返回0并误报succeeded。不可变原文件仍为planned，旧行与文件均未被查询改动。独立报告SHA256 `057d468d6232a1c8bef29d3afecc264a416794a268f5856d25900ace302a168b`。

父任务使用同一fixture独立在 `run.py execution-status history` 复现同样raw0伪终态，证明需要修复共享history校验；不能只在概览遮挡。原始证据保留在本机 `/private/tmp/espocket-safe-cli-overview-independent-review-20261108/` 及 `/private/tmp/espocket-042-shared-history-alias-proof-20261108.log`。

## 恢复边界

[02](../issues/02-safe-cli-overview.md)在源码写入前扩入execution_status及其测试，不改state.py／状态语义／旧记录。仅overview范围的未绑定无写claim取消后，按当前票据重新claim-b4edcc9ba1a94d7d891410b23e29a403并原生绑定。

实际原Host执行观测追加blocked，票据变更后再追加stale并指向新execution `042-safe-entry-shared-fix-20261108`；新execution在当前票哈希和claim下planned→ready→running。所有历史记录保留，不释放资源、不宣称修复成功。修复须固定新累计源码、保留原覆盖和两入口负控，再独立复验与唯一集成。
