# 工作区与缓存生命周期

本流程复用[回合执行流程](execution-cycle.md)、既有 `Store` 和 `storage.cleanup_snapshot`。Orchestrator 是唯一执行账本写入者；Tech Lead 只读监督并修复机制。回收不是第二个调度循环，也不能为了清理阻塞健康发布批次。

## 创建、收取与终态

| 阶段 | Orchestrator 必须保存的事实 | 允许的回收 |
|---|---|---|
| 领取／建立检查 | Owner、generation、用途、固定 commit、独立 worktree、资源峰值；检查快照登记 `rebuildable_snapshot`，依赖复制登记清单 | 活动或未知执行继续保留；空间不足在启动前拒绝 |
| 收取交付 | 固定提交、实际交付及独立 review 的后继输入；最终产物／日志转存到既有不可变证据位置，保存 hash 和新引用 | 后继仍使用的目录继续 pin；不能先删再补证据 |
| 检查／构建终态 | 实际进程／子进程停止、原始退出码、日志；既有 `finish_operation` 首次尝试回收 | 仅删除明确归属且通过现有保护检查的可重建快照／依赖副本 |
| 收取、失败恢复、发布收尾 | 对先前 retained 项刷新原生执行及后继引用，再有界 retry | 终态不是可删证明；变化后的输入才重试，保留旧失败与回收回执 |

最终产物、设备备份、原始日志和证据不按日期自动删除。仅保留路径字符串不足以保存证据：后继使用的输入必须仍可读并匹配固定身份。临时目录如果继续承载输入，就继续占用物理空间，资源释放不能把这部分空间记成已释放。

## 只读盘点与恢复入口

从实际执行代码版本运行，显式核对 worktree／commit。主工作区存在新文件或隔离测试通过不代表运行侧已经采用。

```sh
python3 scripts/agents/workspace_lifecycle.py inventory
```

此命令通过 SQLite `mode=ro` 查询唯一账本，不初始化数据库，不写状态，不递归扫描全部缓存。输出登记快照、可重试终态、未登记目录、worktree 登记／prunable 数和真实空闲字节；目录枚举有界，截断必须记录。未登记历史目录仅盘点；有完整不可变 check 与唯一已释放 operation 对应关系时，才允许下述显式历史恢复，不能按目录名批量收编。

Orchestrator 在收取、恢复或发布收尾时，为选中的终态 operation 建立十分钟内的新鲜保护文件。文件绑定实际 owner／generation、原生执行与后继引用核对原因，以及每个受保护绝对路径的原因：

```json
{
  "schema_version": 1,
  "owner": "实际 owner",
  "generation": 2,
  "observed_at": "带时区的实际观察时间",
  "reason": "本次真实进程、未完成后继和候选输入核对证据",
  "protected_paths": [
    {"path": "/实际仍在使用的输入", "reason": "具体后继或未知执行"}
  ]
}
```

使用当前实际参数，不复制示例代次。无 pin 时也必须显式给出空列表及核对原因。文件是原生核对的回执，不能用空列表代替核对。账本中的其他路径引用仍独立保护，不因清单漏填而自动释放。

```sh
python3 scripts/agents/workspace_lifecycle.py reclaim \
  --owner OWNER --generation GENERATION \
  --operation OPERATION_ID --protection-file /实际保护文件.json
```

一次最多八项，先完整验证所选项，再在既有 owner／generation 事务内执行。每次写入独立 intent 与不可变结果，更新既有 `storage_cleanup` 观测字段；原始 check 和旧失败不覆盖。调用受同一账本事务保护，有健康写入竞争时缩为单项批次，不能并发启动多个回收者。

代码强制校验终态、登记身份、实际引用、固定 HEAD、干净源码、锁、依赖 hash 以及真实 ps/lsof；信息缺失或不可读就保留。仅自己的已完成 check 的目录来源字段属于 provenance；其日志／产物与其他对象的引用仍保护。任何 `retained`／`protected` 结果都要记录具体原因和下一条件，无新条件不在每次 heartbeat 盲重试。

历史干净源码快照可用 `--legacy-check CHECK_ID` 显式选取，替代 `--operation`。入口校验原始 check 文件 hash、固定 commit、唯一 `operation.result.check_id`、真实终态与 `cleanup_unknown=false`，形成只用于本次清理的归属视图；不回写或补造旧 operation 的登记，证据与结果留在新的不可变回执。缺少任一关系则保留。

历史快照若遗漏依赖登记，可在明确恢复时增加 `--adopt-locked-dependencies`。仅收编该快照固定 Git commit 内锁定、逐文件 hash／大小／数量全部一致的既有两个依赖目录；使用原清理器再次核验，未知 build 输出仍保留。缺锁、变更内容、符号链接或无法确认重建来源时拒绝，不将目录名或 `.gitignore` 当成可删授权。采用前必须核实可用的重建源／保留原件和后继不再依赖这些副本。

## 历史登记、分支和受管工作区

`prunable` 只说明反向 gitdir 失效。目录可能仍有未提交修改、忽略文件和独有提交；不得由此删除源码。整理 Git 登记前，保存 HEAD／index／reflog 等恢复元数据、核对原目录内容和必要的恢复引用；只整理登记时单独报告登记减少，不能冒充磁盘释放。

Codex 受管 worktree 使用官方归档入口。只处理当前聊天附件或获得实际所属聊天配合的工作区；归档前单独处理仍需保留的 ignored 输入。普通临时 worktree 使用 Git 的非 force 移除，先确保干净、无活跃／未知执行且后继不引用。分支仅在不被工作区使用、无未交付提交、可追溯到保留基线时使用 `git branch -d`，不使用 `-D`。

重建缓存采用清单核对后的直接回收，不无限追加同内容 archive。需要恢复的原始输入和设备备份继续保留；相同缓存去重仅保留经核验且仍能重建的一份。清理批次必须报告实际删除的文件／目录、登记和分支数量、按 `st_blocks` 统计的估算，以及清理前后真实空闲差值；APFS 共享 extent 和并行构建会影响差值，不把逻辑字节视为真实释放。

## 运行验收

依次核对固定代码及测试、独立 review、Orchestrator 实际加载的路径／commit／文件 hash、真实终态或收取／恢复调用及不可变回执。fixture 只证明工具边界，不能替代最后两项。未登记历史数据的清理需完成上述显式归属恢复与重建／后继审计，本入口不会自动兜底删除。常态在既有回合收尾处理，低空间先推进可回收的已核实终态；没有安全对象就保留明确阻塞，不能清理未知占用换取准入。
