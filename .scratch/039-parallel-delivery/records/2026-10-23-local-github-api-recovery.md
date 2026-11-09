# 本机 GitHub API 路径恢复

## 用户授权与范围

用户明确要求保持 Codex GitHub 禁用，并在核实历史 PR 创建路径后要求“帮我修复啊，愣着干啥”。修复对象是团队错误依赖不可用 GitHub 插件、未沿用已验证本机 API 路径的问题。沿用既有 Orchestrator 与账本，作为 [039/10](../issues/10-autonomous-repair-and-acceptance.md) 的同范围运行回归处理；不重新启用连接器，不扩大历史产品任务、设备或发布授权。

## 实际验证

2026-10-23，Tech Lead 核对历史原生命令：2026-10-20 03:16:36 UTC 执行 `python3 /private/tmp/espocket-batch-github.py publish`，返回 PR #1 的 open 回执。脚本用 Python 标准库 urllib、环境变量 `GITHUB_TOKEN` 调用 GitHub REST API；代码推送走本机 Git/SSH。插件附加 PR 到聊天是后续展示动作，不是创建入口。GitHub MCP 插件当时也曾返回 404。

本轮现有 `GITHUB_TOKEN` 存在，未输出其值。sandbox 内请求因 DNS/网络限制失败；随后受控权限入口实际完成以下只读请求，均成功：

| 请求 | 实际结果 |
| --- | --- |
| 仓库根目录 | `JiyuShao/ESPocket-Private`，private=true，default_branch=main，permissions.push=true |
| PR #1 | state=closed，merged=true，merge SHA=`6937a6a0e452ebcf8685fa837d734b305897b52a` |
| PR 列表 | 返回 PR #1；本次查询的最新五条中只有这一条 |
| 分支列表 | main=`6937a6a0e452ebcf8685fa837d734b305897b52a`；未返回 develop |

因此当前凭据和本机 API 可访问性可用，插件 404 不能作为仓库或全部远端不可用的依据。本轮未创建、更新或合并 PR，未建立 develop；只读权限和 permissions.push 不冒充实际写入验收。

## 交给既有 Orchestrator 的修复要求

1. 安全点收件；核对现有活动并按同范围回归恢复 039/10 的必要执行，保留已通过历史证据，不重复实现旧交付。
2. 将本机 Git/SSH 与 Python GitHub REST API 作为本项目当前可用路径，使用现有环境变量凭据，禁止写入仓库、日志或消息。用户明确禁用的插件不再作为前置或重试对象。缺少工具不等于缺少 API 能力；网络权限失败使用宿主受控权限入口并准确区分失败原因。
3. 将历史临时脚本所需能力整理成可恢复、可获取的项目入口及使用约定，避免依赖 `/private/tmp`、旧固定 main/head 和旧 PR 正文。至少提供只读仓库/PR/CI 核对与受保护的同批次 PR 创建/更新：参数显式绑定 base/head 完整 SHA、正文及现有批次，版本漂移拒绝写入，复用已有 PR，不自动合并或绕过规则。已有合适入口时修复复用，不新增调度器。
4. 先读取当前实际 head 的 CI、远端规则和分支；核对 039/07 等既有授权边界，按已有明确授权处理可执行工作。此次修复不自行授权完整远端迁移、保护策略变更或无关发布；只在具体未授权写入步骤停下，其余修复继续。
5. 为版本漂移、重复 PR、认证缺失及网络/HTTP 错误提供必要回归；固定交付、独立复验、适用检查并串行集成，回执实际入口、命令、版本、测试和剩余限制。实际写入能力只随下一获授权且满足门槛的批次验证，不制造测试 PR。

```agent-control
{
  "schema_version": 1,
  "id": "team-local-github-api-repair-20261023-01",
  "action": "execute",
  "host_id": "local",
  "target_thread_id": "01a153ef-5bce-7053-bb82-44315bc10c87",
  "authorization": "用户明确保持 Codex GitHub 禁用，并要求修复现有自动 PR 工作路径。授权在 039/10 同范围回归内恢复并持久化本机 Git/SSH 与现有 GITHUB_TOKEN 的 GitHub REST API 路径、必要错误处理和回归验证，交给同一 Orchestrator 自动接续；不重新启用插件，不扩大远端迁移、产品、设备、合并或保护规则授权。",
  "tickets": [
    ".scratch/039-parallel-delivery/issues/10-autonomous-repair-and-acceptance.md"
  ]
}
```

消息、收件和实际固定交付分别核验；本记录创建时尚无执行侧修复完成回执。

## 后续真实核对

2026-10-23 14:27（Asia/Shanghai），本机 API 读取既有 PR #1 的固定 head `27483b24767828234e7ebec9768dbbcdbce63763`：四个 check-runs 均 completed/success（两个 build、两个 validate）。main protection 与 rulesets 请求均返回 403，明确原因是当前私有仓库需升级 GitHub Pro 或改为公开才支持该功能；此为套餐门槛，与凭据失效、插件禁用分别处理，不自行改变套餐或仓库可见性。只读证据保存在被忽略的 `.agent-runtime/github-api-recovery-20261023/remote-checks.json`，不包含凭据。

原生消息已成功发送到既有 Orchestrator，其新回合 `01a16770-8b2d-7f11-91d1-85f8fb82c251` 实际开始执行，已回执按持久记录修复、独立复验且保持插件禁用。此为执行开始证据，不是固定交付完成。

## 项目入口交付与独立验收

- 固定提交：`a35ca3425da40e92f097bfa31c62206532608d84`，保存在本机 `feature/039-10-local-github-api-recovery`。精确五文件为 `scripts/github_api.py`、其单测、[使用说明](../../../docs/development/github-api.md)及两个入口 README；主 HEAD 和原 index 的 SHA 核对均未改变。未推送此提交。
- 实现由既有 Orchestrator 写入，Tech Lead 独立审阅，发现并修正了写前版本复查、未标记重复 PR、批次 marker 前缀混淆、已关闭或其他仓库 PR 复用、重定向及分页问题。凭据只从环境读取，PR 正文通过文件传入；写入需要显式完整 base/head SHA 与批次标识，默认只做计划。
- Orchestrator 运行 Agent 回归：133 tests，结果 OK，15 项因环境条件 skipped；跳过项不计为实际通过。新模块有 8 项离线测试。
- Tech Lead 使用新模块真实读取私有仓库、PR 列表与既有固定 head 的四项 CI，全部成功；另以 fake transport 独立验证写前版本漂移、closed PR、外仓 PR、跨域重定向与 101 项 PR 分页，五项通过。证据分别为 `.agent-runtime/github-api-recovery-20261023/project-entry-smoke.json` 与 `independent-regressions.json`，绑定脚本 SHA-256 `6d0ac9381cd18ebae0696fdb1766cdd75501b8f0ffd6603e5d776bb8cd0554cb`，与固定提交完全一致。
- [Orchestrator 必读协议](../../../docs/agents/coordinator.md)已补上用户禁用插件时使用本机 API 入口的明确指针。后续唤醒复用本项目入口；不以被禁用插件的状态作为本机 API 的前置。
- Markdown 检查实际通过：566 files。本轮未新建测试 PR、未改远端分支、未启用插件；创建/更新的离线保护逻辑已验，真实写入留给下一已授权且满足既有门槛的批次。远端套餐保护限制保持原结论。

## 2026-10-23 15:09 — 固定交付与独立复验回执

- 固定交付：`a35ca3425da40e92f097bfa31c62206532608d84`，tree `ab634bb1e64087d8e4d6767c2073ec9a7ce8e2a1`，分支 `feature/039-10-local-github-api-recovery`；精确五文件交付见 `.agent-runtime/github-api-recovery-20261023/fixed-delivery.json`。主 HEAD、主 index 未改变，无远端写入。
- 独立真实 smoke：`.agent-runtime/github-api-recovery-20261023/project-entry-smoke.json`；`repository`、全量 PR 读取及指定 SHA check-runs 成功，四项 checks 均 success；插件未启用。
- 独立 fake-transport 回归：`.agent-runtime/github-api-recovery-20261023/independent-regressions.json`；PR 列表后 ref 漂移拒绝且零写入、closed PR 拒绝、外仓同名 PR 拒绝、跨域 redirect 拒绝、101 项 PR 分页完整均 PASS。脚本 SHA-256：`6d0ac9381cd18ebae0696fdb1766cdd75501b8f0ffd6603e5d776bb8cd0554cb`。
- 本机测试：`python3 -m unittest discover -s scripts/agents/tests -p 'test_*.py'`，133 tests passed，15 skips；跳过项属于既有硬件/环境条件，未因本票改写为通过。Markdown 检查：`python3 scripts/docs/check.py --markdown`，566 files passed。
- 协议入口已在 `docs/agents/coordinator.md` 明确：用户禁用 Codex GitHub 插件时统一使用 `scripts/github_api.py` 与 `GITHUB_TOKEN`；实现与使用约定见 `docs/development/github-api.md`。此协议变更保留当前工作树，未重写无关混合修改。
- 限制：本票未执行 PR 创建、更新或合并；保护/rulesets 403 为套餐能力限制，未改仓库可见性或绕过规则。
