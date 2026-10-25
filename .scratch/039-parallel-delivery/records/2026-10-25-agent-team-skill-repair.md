# 2026-10-25 Agent Team 技能执行流程修复

本记录保存用户授权修复的两个通用技能及两个参考文件的固定差异。项目命令、绑定与周期留在项目配置；未增加调度器、账本或 Owner。背景和验证见[本次监督记录](2026-10-25-tech-lead-0252-supervision.md#0836-validation-and-failed-live-continuation-retained)，项目映射见[回合执行流程](../../../docs/agents/execution-cycle.md)。

以下 diff 以个人 skills 目录为根。复用前核对 before SHA 并备份，将唯一 diff 代码块提取到临时文件，先 `git apply --check -p1` 再应用；不匹配时合并审阅，不覆盖现有修改。原始备份与安装后版本均已保留并核验。此快照只证明交付内容，不代表真实连续执行已通过验收。

| 文件 | Before SHA-256 | After SHA-256 |
|---|---|---|
| setup-agent-team/SKILL.md | a4b52fda8cd4aab1c2ce00025a54d9fe9c85ea749f36abe5f6150328f08fbbe3 | 7d3ca918dd680d82d6a16ed4c80beb0429d94e899257f2d8ec5eb1501c8dd926 |
| setup-agent-team/references/project-contract.md | 30fa2bc47dc6436f1b5e01d6747a28248675aa5858b86c813795ac7cd6cafe41 | 8744124149d9c5d348346ecdee9e63bc1129e5ba51c97d79cbd0708694cf22b7 |
| start-agent-team/SKILL.md | 71bd6f52e19b6ba5ec2207a9f00e3e7932e16586796c1e4004268df6e74a5c6c | fdc75bd887158d88a5090d5c594bc278147ab294e567d43ca8d16827614fed75 |
| start-agent-team/references/coordination.md | 76a85e1dee0d51ed491a32834476187903572f13d8fe92b24e4f7bc21fa02487 | 371d7a0fdfafba149db6a9a28779c3be433573438f6e147752bd5c25d8bffa64 |

```diff
--- a/setup-agent-team/SKILL.md
+++ b/setup-agent-team/SKILL.md
@@ -39,7 +39,9 @@
 Configure startup as role entry: discover the contract through root instructions,
 recover existing authority and pending work, and run the authorized ready frontier.
 Ticket arguments are optional scope selections, not startup requirements. Existing
-authorization remains valid; ready status alone does not authorize new work. With no
+authorization remains valid. Discover the project's authorization signal: when its
+contract defines ready status as consent, admit those tickets without a second
+per-ticket handoff; otherwise require its existing authorization source. With no
 authorized executable work, report readiness or the actual blocker. Keep one-time
 binding/handoff repair instructions separate from the daily entry prompts.
 
@@ -65,6 +67,17 @@
 it necessary and the user's file conventions permit it. If no root entry exists,
 choose one supported by the target host. Preserve surrounding instructions.
 
+Configure an actionable execution SOP using existing documents rather than adding
+another tracker. Map the backend's plan outcomes (or tracker/native observations when it has no
+planner) to actual native/tool actions:
+receive/admit, dispatch/bind, wait/collect, check/fix/review, integrate/publish, and
+reconcile/escalate. For each branch specify its completion evidence and next step.
+Map stop/finish results to continue, diagnose, or a concrete scoped wait. Include
+PR delivery when selected, resumption after permission failures, and independent
+work while another item is blocked. Link this SOP from the team contract so every
+Orchestrator startup reads it. Keep the generic cycle in `start-agent-team`; store
+project commands, bindings, budgets and cadence in the project.
+
 Keep the selected backend's runtime local and ignored (`.agent-team/` for the bundled
 helper). Store portable decisions,
 recovery pointers, and validation evidence in versioned project docs; runtime
@@ -78,6 +91,18 @@
 ordinary chat bindings, an authorized instruction/receipt, fenced execution,
 completion, and recovery. Record unavailable required capabilities precisely.
 Reuse prior valid evidence when its host and configuration remain applicable.
+
+Exercise the execution SOP, not just setup files: start with multiple independent
+ready tickets and a dependent successor; collect a completion, integrate it and
+start that successor without another human dispatch. Include a failed check with
+repair/recheck, a blocked item alongside executable work, and pending PR delivery
+when selected. Replay a plan-only premature finish: actionable plan/finish output
+must lead to a concrete action, not a final reply. Also exercise true idle, explicit
+pause and unknown execution so recovery does not invent work or duplicate it.
+Record scenario inputs, native actions and resulting fixed evidence. A tabletop or
+fixture is useful development evidence; it cannot stand in for a real active-turn
+run or after-turn wake. Keep live verification inside the existing authorized
+execution line and declare incomplete branches precisely.
 
 For manual mode, the human triggers a run; native tools may still provision the entry
 and forward authorized instructions. Supply exact human steps only for capabilities
--- a/setup-agent-team/references/project-contract.md
+++ b/setup-agent-team/references/project-contract.md
@@ -14,6 +14,8 @@
 Domain/context reading: <existing context and ADR pointers>.
 Acceptance and evidence: <existing project rules>.
 Authorized effort and limits: <spec/ticket or human decision pointer>.
+Execution authorization signal: <existing project rule; state whether a ready label
+itself grants execution or which other authorization it requires>.
 
 ## Chats and responsibilities
 
@@ -48,12 +50,37 @@
 handoff ID is required for routine startup. Orchestrator reconciles existing work and
 continues unpaused authorized ready tasks according to dependencies and priorities.
 Without executable work, report readiness or the actual blocker. A supplied ticket
-list selects scope within its authorization; ready tickets alone grant no authority.
+list selects scope within its authorization. Apply the authorization signal above;
+do not add a second handoff gate when ready status already means consent.
 Pending first-time binding/receipt repair remains separate and is discovered from
 existing project records. Tech Lead starts ready for discussion without a work item.
 When execution is requested, Tech Lead uses permitted native tools to locate or
 provision the Orchestrator and forward the authorized instruction, then checks its
 receipt. Do not make the user switch chats when these actions can be completed here.
+
+## Execution procedure
+
+Execution SOP: <existing workflow document with concrete tool/command mappings>.
+Implement the cycle in `start-agent-team`: reconcile → act → follow outcomes →
+deliver/replenish → account for blockers → check exit. Fill this mapping with the
+selected backend's actual actions and native tools, not guessed commands:
+
+| Observed state | Action and completion evidence | Successor |
+| --- | --- | --- |
+| Authorized ready work | Reserve, dispatch/bind a worker in its worktree | Fill capacity, then follow |
+| Worker or check running | Native bounded wait and fresh outcome | Collect or continue waiting |
+| Fixed delivery | Required checks and independent review | Serial integration |
+| Failed check | Inspect log; scoped repair; new fixed input/check | Review or concrete blocker |
+| Integrated revision | Combined checks and selected publication contract | PR delivery/acceptance |
+| Action required at finish | Perform the indicated action; preserve exit status | Recompute frontier |
+| Permission/dependency wait | Evidence, affected scope, exact unblock action | Continue independent work |
+| All work delivered/paused/externally waiting | Durable checkpoint and truthful report | Selected resume/wake |
+
+Delivery completion: <fixed revision, required checks/review, actual PR URL and
+state if PR delivery is selected, and the tracker closure rule>.
+Retry/escalation: <existing fault identity, bounded retry/backoff and human boundary>.
+The procedure must also cover pending PRs or other obligations absent from the
+backend's plan. Reporting a plan or refreshing status does not execute its actions.
 
 ## Local execution state
 
--- a/start-agent-team/SKILL.md
+++ b/start-agent-team/SKILL.md
@@ -58,38 +58,77 @@
 workflow or skill defects directly; reserve that scope against concurrent writers
 and verify the change. Product execution remains with the Orchestrator.
 
-**Orchestrator:** hold the current fenced ownership generation; admit authorized
-ready tickets, reserve resources, dispatch native professional subagents, verify
-deliveries, integrate serially, and update active tickets/shared execution state.
-Continue routine work within existing authorization without another approval gate.
-Concurrency follows independent ready work and actual capacity, not a fixed count.
+**Orchestrator:** execute the cycle below using the project's concrete command/tool
+mapping. Keep the current fenced ownership generation. Ticket arguments select scope;
+without them, recover existing authorization and pending deliveries, then continue
+unpaused authorized work. Derive authorization from the project contract: a ready
+label grants execution only if that contract defines it as the authorization signal.
+Startup neither expands scope nor overrides a pause.
 
-With no ticket arguments, recover existing authorization and pending deliveries,
-then continue unpaused authorized ready work in dependency/priority order. A supplied
-ticket list selects scope subject to its authorization. Honor pauses and unresolved
-decisions; startup does not grant new scope or override a stop. If nothing can run,
-report readiness or the specific blocker rather than require a ticket as an entry
-condition. Tech Lead can start ready for discussion without a task.
+## 4. Execute to a stopping condition
 
-## 4. Continue and recover
+The unit of work is the authorized **task graph**, including delivery obligations.
+Follow this cycle in manual and automatic modes. Read the project's execution SOP
+for actual commands, resource limits, and delivery rules; use coordination.md for
+native dispatch, fixed deliveries, fencing, and recovery details.
 
-During an active turn, keep processing ready work and completions until the authorized
-frontier is complete, blocked on a real dependency, or explicitly paused. Recompute
-ready work after each delivery or integration. Binding success, dispatching a worker,
-or completing one ticket/batch is not a stopping condition while authorized work can
-advance. Follow running workers through native completion tools when they can advance
-that frontier; a temporary capacity limit alone does not mean all work is blocked.
-This scheduling loop runs in both manual and automatic modes. At the end
-of a manual-mode turn, save state and the exact action for the user to resume.
-Automatic mode uses an explicitly enabled, tested native wake to reconcile and
-continue after the turn ends. Stay quiet when there is no meaningful change;
-notify on completion, failure, or needed action.
+1. **Reconcile.** Receive pending instructions and ready authorization; inspect native
+   workers, processes, claims, fixed deliveries and open PRs. Recover existing work
+   before creating replacements. This step ends with known next actions and explicit
+   unknowns, not with a status report to the human.
+2. **Act on the frontier.** Collect completed workers and unblock deliveries first.
+   Fill available capacity with independent authorized ready tickets in separate
+   worktrees, using native professional subagents. Give each a pointer-based task
+   package and exclusive write scope. Reserve and bind through the existing backend.
+   End this step with an actual dispatch, collection, check, recovery attempt, or
+   other concrete action; a plan listing those actions is still unfinished work.
+3. **Follow outcomes.** Use native waits/results for running work; a wait timeout is
+   an observation boundary, not a stopping condition or proof of termination.
+   Collect a completed worker's fixed revision and checks, then arrange independent
+   review and serial integration. After failure, inspect its concrete log, repair
+   within authorization, and rerun the failed gate on the changed input. Preserve
+   failed evidence. Unknown side effects require reconciliation before retrying.
+4. **Deliver and replenish.** Validate the current combined revision, satisfy the
+   tracker and authorized PR delivery contract, then recompute the frontier. Where
+   PR delivery is selected, create/reuse a draft once there is a reviewable increment,
+   and mark it ready after required checks/review. A local commit alone does not
+   complete PR delivery. Collect, integrate and start successors during the same
+   turn; return to step 2 while independent work can advance.
+5. **Account for remaining work.** Map each remaining action to an actual next tool
+   call or a specific blocker with evidence, affected scope and a resumption condition.
+   For an internal dependency, walk back to its unfinished prerequisites and advance
+   any authorized ready predecessor; a blocked downstream claim does not block the
+   whole task graph. Do not silently authorize an out-of-scope prerequisite.
+   A failed command, unavailable permission or unknown API action needs diagnosis;
+   it is not an empty queue. Use the supported approval path when authorized. If it
+   rejects or requires a human decision, explain the exact action and reason once,
+   retain it as blocked, and continue independent work. Repeated identical plans
+   without new action/evidence trigger bounded recovery through the existing owner,
+   not another plan-only cycle. Preserve the project's retry counts and cooldowns.
+6. **Check the exit.** Use the backend's finish check where it exists and reconcile
+   delivery duties it does not cover. Without a planner/finish API, derive the same
+   frontier and accounting from the tracker, ledger and native outcomes; do not
+   invent a missing command or treat its absence as a startup blocker.
+   Read both structured result and original exit status; do not
+   mask an actionable/error result with a successful trailing command or `exit 0`.
+   If it requires action, return to the corresponding step. End only when work is
+   delivered, explicitly paused, or every remaining item has a concrete external
+   wait/decision/unknown outcome that cannot safely advance here. Follow healthy
+   workers while they can advance this frontier; capacity occupied by them is not
+   an external blocker. Save evidence, blockers and the exact next action. A real
+   host interruption or enforced budget limit requires a durable resume checkpoint,
+   not a claim that work is complete.
+
+Automatic mode resumes this same cycle through an explicitly enabled, tested native
+wake after a turn ends. A timer is a recovery fallback, not a reason to defer an
+available action. In manual mode, save the exact supported resume action when a run
+must end. Native hooks can reinforce continuation when supported and trusted; they
+do not replace this cycle, confer work authorization, or establish end-to-end proof.
 
 If requested automatic wake is unavailable, report that capability's gap and the
-manual fallback. In manual mode, wake is not enabled and does not block startup.
-Starting a team alone does not enable a schedule or resume paused automation.
-Manual mode describes the trigger, not a requirement to switch chats: Tech Lead can
-use permitted messaging to start an authorized run in the bound Orchestrator.
+manual fallback. Starting a team alone does not enable a schedule or resume a paused
+automation. Manual mode describes the trigger, not a requirement to switch chats:
+Tech Lead can send authorized start/resume messages to the bound Orchestrator.
 
 Switching harnesses requires authorized takeover after reconciling/stopping the old
 coordinator and its resources. Fence its generation before the new coordinator writes.
@@ -99,6 +138,8 @@
 
 Report bound roles, accepted instruction IDs and receipt states, work/evidence
 pointers, unresolved reservations, and the next action only when meaningful.
+Keep unchanged/non-actionable automatic wakes quiet; notify on meaningful recovery,
+completion, failure, or a needed decision.
 Distinguish helper correctness, runtime activation, and acceptance for the selected
 mode on the current host. Require after-turn wake evidence only for automatic mode;
 planned hosts and disabled optional capabilities are not current startup blockers.
--- a/start-agent-team/references/coordination.md
+++ b/start-agent-team/references/coordination.md
@@ -81,7 +81,8 @@
 Routine startup discovers the project contract and existing authorization without
 requiring ticket arguments. Continue unpaused authorized work; an optional ticket
 selection limits the request according to its authorization. Do not admit the whole
-ready tracker merely because startup has no arguments. Pending handoffs retain their
+ready tracker merely because startup has no arguments; apply the project's declared
+authorization signal, including ready status itself where explicitly configured. Pending handoffs retain their
 original IDs and outcomes; first-time repair instructions are not daily arguments.
 
 Treat tickets as a dependency graph. Admit the ready authorized frontier after
@@ -105,11 +106,12 @@
 their native agents/processes are finished or have been safely stopped/reconciled.
 Ticket closure follows the project's tracker rules and evidence, not a worker's claim.
 
-Recompute the authorized frontier after completion, failure, or integration. Follow
-running workers and release/reuse confirmed capacity through native tools before
-claiming that work cannot advance. Continue this scheduling loop during the active
-turn in either operating mode. With no executable work, preserve unresolved state
-and report readiness or actual blockers; do not request a fresh ticket each cycle.
+The executable cycle and stopping conditions live in step 4 of `SKILL.md`. Map
+that cycle to concrete project operations through its linked execution SOP. The
+planner chooses the next action; the Orchestrator performs it through native tools
+and the existing backend. A successful planner invocation does not mean its actions
+ran. Check delivery obligations such as PR publication even when the planner does
+not enumerate them. Recompute the frontier after every material outcome.
 
 ## Recovery and handover
 
```
